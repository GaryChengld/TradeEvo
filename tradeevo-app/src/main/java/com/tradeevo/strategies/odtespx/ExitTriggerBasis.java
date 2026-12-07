package com.tradeevo.strategies.odtespx;

/**
 * What the take-profit and mark-stop thresholds are compared with (E023). The fills are the same for both.
 */
public enum ExitTriggerBasis {

    /** v3 / v25: the (scenario-scaled) model mark against the entry credit; take-profit and stop as before. */
    MARK,

    /**
     * E023 Common Exit Policy: the adjusted exit debit {@code D = mark + slippage}. Take-profit when
     * {@code D <= takeProfitFraction * C}, stop when {@code D >= stopLossMultiple * C}, both inclusive within 1e-12
     * option points, {@code C} being the actual adjusted entry credit.
     */
    ADJUSTED_DEBIT
}
