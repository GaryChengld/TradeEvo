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

    private final Map<Key, Slot> slots = new LinkedHashMap<>(16, 0.75f, true) {
        @Override
        protected boolean removeEldestEntry(Map.Entry<Key, Slot> eldest) {
            return size() > CAPACITY;
        }
    };

    /**
     * The levels of that date's file, or empty if there is no file or it is a closed-day marker.
     *
     * @param calculate turns the file into its levels; what it throws reaches every waiting caller
     */
    Optional<Levels> get(SessionSource sessions, String dataset, LocalDate date, boolean earlyClose,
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
            try {
                Optional<Levels> levels = load(sessions, dataset, date, calculate);
                if (levels.isEmpty()) {
                    forget(key, slot);
                }
                slot.result().complete(levels);
            } catch (Throwable e) {
                forget(key, slot);
                slot.result().completeExceptionally(e);
            }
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
