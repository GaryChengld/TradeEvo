package com.tradeevo.strategies.spxv002;

import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;

import com.fasterxml.jackson.databind.SerializationFeature;
import com.tradeevo.store.RunArtifactStore;

/**
 * EXP-V002-A-Q1 F13: with -Dexpaq1.f13=directory every fixture writes what it produced, so that two separate
 * processes can be compared. Without the property nothing is written and no fixture behaves differently.
 */
public final class F13Dump {
    private static final List<V002Journal> OPEN = new ArrayList<>();

    private F13Dump() {}

    static void opened(V002Journal journal) {
        if (System.getProperty("expaq1.f13") != null) OPEN.add(journal);
    }

    /** The full stored journal of every session the test created, under create-only names. */
    static void journals(String testName) throws IOException {
        String directory = System.getProperty("expaq1.f13");
        if (directory == null) return;
        var store = new RunArtifactStore(Path.of(directory), FixedEntry.mapper()
                .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS));
        for (int i = 0; i < OPEN.size(); i++) OPEN.get(i).save(store, testName, "journal-" + i);
        OPEN.clear();
    }

    /** For a fixture without a session: its observed outcomes as text. */
    public static void outcome(String name, Object value) {
        String directory = System.getProperty("expaq1.f13");
        if (directory == null) return;
        try {
            Files.createDirectories(Path.of(directory));
            Files.writeString(Path.of(directory, name + ".txt"), String.valueOf(value),
                    java.nio.file.StandardOpenOption.CREATE_NEW);
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }
}
