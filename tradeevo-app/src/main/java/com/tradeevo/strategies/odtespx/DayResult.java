package com.tradeevo.strategies.odtespx;

import java.time.LocalDate;
import java.time.LocalTime;
import java.util.List;

/**
 * One replayed day.
 *
 * @param trace     every evaluation of the day, in time order (empty on a data-error day)
 * @param dataError why the day was skipped, or null
 * @param summary   null on a data-error day
 */
record DayResult(LocalDate date, List<Trade> trades, List<Decision> trace, String dataError, DaySummary summary) {

    DayResult {
        trades = List.copyOf(trades);
        trace = List.copyOf(trace);
    }

    /**
     * @param mainReason the most frequent NO_TRADE reason code (the text before any ':'), first seen wins a tie;
     *                   null if there was none
     */
    record DaySummary(int maxCallScore, LocalTime maxCallAt, int maxPutScore, LocalTime maxPutAt, boolean opened,
            String mainReason) {
    }
}
