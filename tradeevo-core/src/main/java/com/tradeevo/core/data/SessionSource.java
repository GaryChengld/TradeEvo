package com.tradeevo.core.data;

import java.time.Instant;
import java.time.LocalDate;
import java.util.Optional;

/** Single session files by date, for a strategy that needs data from before the range it runs over. */
@FunctionalInterface
public interface SessionSource {

    SessionSource NONE = (dataset, date) -> Optional.empty();

    /** Identifies one version of one file: it changes when the file is rewritten. */
    record Stamp(String location, long size, Instant modified) {
    }

    /** The stamp of that date's file without reading it; empty if there is none or it cannot be stamped. */
    default Optional<Stamp> stamp(String dataset, LocalDate date) {
        return Optional.empty();
    }

    /** The file of that date (possibly a closed-day marker), or empty if there is none. */
    Optional<DataFile> find(String dataset, LocalDate date);
}
