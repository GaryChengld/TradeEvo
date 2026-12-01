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
 * @param mae                  largest mark above the entry fill, in dollars (0 if never adverse)
 * @param mfe                  largest mark below the entry fill, in dollars (0 if never favorable)
 * @param breached             whether SPX touched the short strike during the trade
 * @param exitByDistanceEm     SPX distance from the short strike at exitBy, from the candle the strategy would see then
 *                             (positive = out of the money), in entry EMs; measured even when the trade closed earlier.
 *                             Null when no candle after entry is available by exitBy
 * @param maxMoveTowardShortEm largest SPX move toward the short strike during the trade, in entry EMs
 * @param lateMinutes          minutes after exitBy for a TIME_LATE exit, else 0
 * @param entryEmPts           the entry expected move in SPX points (the EM behind {@code maxMoveTowardShortEm}); every
 *                             EM field of {@code horizon} divides by it
 * @param horizon              the full-horizon observation, independent of when the trade closed; serialized flattened
 *                             into the trade object (v3 design section 5)
 * @param entryFacts           an unmodifiable, insertion-ordered copy of the facts of the OPEN decision
 */
record Trade(LocalDate date, SpreadDirection side, double shortStrike, double longStrike, LocalTime entryTime,
        double entryPrice, double entryFill, LocalTime exitTime, Double exitFill, String exitReason, Double netPnl,
        int callScore, int putScore, Map<String, String> ruleResults, double shortDelta, double spxAtEntry,
        double vixAtEntry, Map<String, Object> entryQuality, boolean belowMinCredit, double mae, double mfe,
        boolean breached, Double exitByDistanceEm, double maxMoveTowardShortEm, int lateMinutes,
        double entryEmPts, Horizon horizon, Map<String, Object> entryFacts) {

    boolean resolved() {
        return netPnl != null;
    }

    long holdMinutes() {
        return Duration.between(entryTime, exitTime).toMinutes();
    }

    /** The score of the side that was opened. */
    int score() {
        return side == SpreadDirection.BEAR_CALL ? callScore : putScore;
    }
}
