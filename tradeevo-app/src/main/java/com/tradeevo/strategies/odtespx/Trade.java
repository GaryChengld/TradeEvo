package com.tradeevo.strategies.odtespx;

import java.time.Duration;
import java.time.LocalDate;
import java.time.LocalTime;
import java.util.Map;

import com.tradeevo.pricing.SpreadDirection;

/**
 * One simulated trade of a backtest (design §10.2). Prices are model estimates.
 *
 * @param entryPrice           model value of the spread at entry
 * @param entryFill            credit received: entryPrice - slippage
 * @param exitFill             debit paid to close, or the settlement value; null when UNRESOLVED
 * @param exitReason           STOP_LOSS, TAKE_PROFIT, {@code CLOSE_RULE: <rule>}, TIME, TIME_LATE, SETTLED_AT_CLOSE
 *                             or UNRESOLVED
 * @param netPnl               dollars for one spread after commission; null when UNRESOLVED
 * @param lateMinutes          minutes after exitBy for a TIME_LATE exit, else 0
 */
record Trade(LocalDate date, SpreadDirection side, double shortStrike, double longStrike, LocalTime entryTime,
        double entryPrice, double entryFill, LocalTime exitTime, Double exitFill, String exitReason, Double netPnl,
        int callScore, int putScore, Map<String, String> ruleResults, double shortDelta, double spxAtEntry,
        double vixAtEntry, Map<String, Object> entryQuality, boolean belowMinCredit, int lateMinutes) {

    boolean resolved() {
        return netPnl != null;
    }

    long holdMinutes() {
        return Duration.between(entryTime, exitTime).toMinutes();
    }
}
