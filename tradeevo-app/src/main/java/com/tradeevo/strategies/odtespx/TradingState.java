package com.tradeevo.strategies.odtespx;

import java.time.LocalTime;

import com.tradeevo.pricing.SpreadDirection;

/**
 * What the strategy holds at time T.
 *
 * @param position     the open spread, or null when flat
 * @param entriesToday spreads opened today so far, open or closed, in the backtest; always 0 in real time, which
 *                     has no daily count (the user decides whether to open)
 */
record TradingState(Position position, int entriesToday) {

    static final TradingState FLAT = new TradingState(null, 0);

    /**
     * An open credit spread.
     *
     * @param entryCredit the credit received per spread (after slippage in a backtest; the real fill in real time)
     */
    record Position(SpreadDirection direction, double shortStrike, double longStrike, double entryCredit,
            LocalTime entryTime, int quantity) {
    }
}
