package com.tradeevo.strategies.spxv002;

import java.time.LocalDate;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Optional;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.function.Function;

import org.springframework.stereotype.Component;

import com.tradeevo.core.data.DataFile;
import com.tradeevo.core.data.DataRepository;
import com.tradeevo.core.data.SessionSource;
import com.tradeevo.core.error.InvalidDataException;
import com.tradeevo.core.json.CanonicalJson;

/**
 * Process-wide cache of calculated previous-session levels for evaluations. An entry is keyed by file and close
 * type, loaded on first use, shared by concurrent requests, and replaced when the file's stamp changes. Failures are
 * not kept. It holds the most recently used entries only, never the raw data, and nothing is written to disk.
 */
@Component
public class PreviousSessionLevels {

    static final int CAPACITY = 64;

    /** @param sha256 of the source file's content, for the run manifest */
    record Levels(LocalDate date, String sha256, PriorLevels levels) {
    }

    private record Key(String location, boolean earlyClose) {
    }

    private record Slot(SessionSource.Stamp stamp, CompletableFuture<Optional<Levels>> result) {
    }

    /** How often a file that changes while being read is read again. */
    private static final int ATTEMPTS = 3;

    /** The file changed between its stamp and the end of the load: nothing read from it may be used. */
    private static final class SourceChanged extends RuntimeException {
        private SourceChanged() {
            super(null, null, false, false);
        }
    }

    private final Map<Key, Slot> slots = new LinkedHashMap<>(16, 0.75f, true) {
        @Override
        protected boolean removeEldestEntry(Map.Entry<Key, Slot> eldest) {
            return size() > CAPACITY;
        }
    };

    /**
     * The levels of that date's file, or empty if there is no file or it is a closed-day marker. A result is only
     * published under the stamp the file still has after it was read.
     *
     * @param calculate turns the file into its levels; what it throws reaches every waiting caller
     * @throws InvalidDataException if the file keeps changing while it is read
     */
    Optional<Levels> get(SessionSource sessions, String dataset, LocalDate date, boolean earlyClose,
            Function<DataFile, PriorLevels> calculate) {
        for (int attempt = 1; attempt <= ATTEMPTS; attempt++) {
            try {
                return getOnce(sessions, dataset, date, earlyClose, calculate);
            } catch (SourceChanged e) {
                // read it again
            }
        }
        throw new InvalidDataException("V002: " + dataset + "/" + date + ".json kept changing while it was read");
    }

    private Optional<Levels> getOnce(SessionSource sessions, String dataset, LocalDate date, boolean earlyClose,
            Function<DataFile, PriorLevels> calculate) {
        SessionSource.Stamp stamp = sessions.stamp(dataset, date).orElse(null);
        if (stamp == null) {
            return load(sessions, dataset, date, calculate); // no file, or a source that cannot be cached
        }
        Key key = new Key(stamp.location(), earlyClose);
        Slot slot;
        boolean owner;
        synchronized (slots) {
            slot = slots.get(key);
            owner = slot == null || !slot.stamp().equals(stamp);
            if (owner) {
                slot = new Slot(stamp, new CompletableFuture<>());
                slots.put(key, slot);
            }
        }
        if (owner) {
            publish(key, slot, sessions, dataset, date, calculate);
        }
        try {
            return slot.result().join();
        } catch (CompletionException e) {
            if (e.getCause() instanceof RuntimeException cause) {
                throw cause;
            }
            if (e.getCause() instanceof Error cause) {
                throw cause;
            }
            throw e;
        }
    }

    private void publish(Key key, Slot slot, SessionSource sessions, String dataset, LocalDate date,
            Function<DataFile, PriorLevels> calculate) {
        Optional<Levels> levels = Optional.empty();
        Throwable failure = null;
        try {
            levels = load(sessions, dataset, date, calculate);
        } catch (Throwable e) {
            failure = e;
        }
        try {
            if (!sessions.stamp(dataset, date).filter(slot.stamp()::equals).isPresent()) {
                failure = new SourceChanged(); // whatever was read, or failed to be, is not this revision
            }
        } catch (Throwable e) {
            failure = e;
        }
        if (failure != null || levels.isEmpty()) {
            forget(key, slot);
        }
        if (failure != null) {
            slot.result().completeExceptionally(failure);
        } else {
            slot.result().complete(levels);
        }
    }

    private void forget(Key key, Slot slot) {
        synchronized (slots) {
            slots.remove(key, slot);
        }
    }

    int size() {
        synchronized (slots) {
            return slots.size();
        }
    }

    private static Optional<Levels> load(SessionSource sessions, String dataset, LocalDate date,
            Function<DataFile, PriorLevels> calculate) {
        return sessions.find(dataset, date)
                .filter(file -> !DataRepository.isClosedMarker(file.content()))
                .map(file -> new Levels(date, CanonicalJson.sha256(file.content()), calculate.apply(file)));
    }
}
