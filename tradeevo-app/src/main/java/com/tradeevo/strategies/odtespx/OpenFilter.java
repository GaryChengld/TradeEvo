package com.tradeevo.strategies.odtespx;

/**
 * A per-day filter on the evaluator's final decisions on the entry side (M009). One instance serves one day, in the
 * backtest replay and in the real-time path. It may only turn an {@link Decision#OPEN} into a no-trade.
 */
interface OpenFilter {

    Decision apply(Decision d);
}
