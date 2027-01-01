package com.tradeevo.strategies.odtespx;

import java.time.LocalDate;
import java.util.List;

/**
 * One replayed day.
 *
 * @param trace     every evaluation of the day, in time order (empty on a data-error day). It lives only as long as
 *                  the day is being processed
 * @param dataError why the day was skipped, or null
 */
record DayResult(LocalDate date, List<Trade> trades, List<Decision> trace, String dataError) {

    DayResult {
        trades = List.copyOf(trades);
        trace = List.copyOf(trace);
    }
}
