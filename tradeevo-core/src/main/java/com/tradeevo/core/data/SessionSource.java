package com.tradeevo.core.data;

import java.time.LocalDate;
import java.util.Optional;

/** Single session files by date, for a strategy that needs data from before the range it runs over. */
@FunctionalInterface
public interface SessionSource {

    SessionSource NONE = (dataset, date) -> Optional.empty();

    /** The file of that date (possibly a closed-day marker), or empty if there is none. */
    Optional<DataFile> find(String dataset, LocalDate date);
}
