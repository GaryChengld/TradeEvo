package com.tradeevo.strategies.odtespx;

/**
 * A backtest-only pricing sensitivity (E004): scales the model's entry credit and the model's mark. Settlement at
 * the close is not scaled.
 *
 * @param entryMultiplier a in {@code min(width, a * modelPrice)}
 * @param markMultiplier  b in {@code clamp(I + b * (m - I), 0, width)}, where I is the intrinsic value
 */
public record PriceScenario(double entryMultiplier, double markMultiplier) {

    /** The credit received at entry, before slippage: {@code min(width, a * modelPrice)}. */
    public double entryCredit(double modelPrice, double width) {
        return Math.min(width, entryMultiplier * modelPrice);
    }

    /** The mark of an open spread; the model mark itself when b is 1, else the time value scaled by b. */
    public double mark(double modelMark, double intrinsic, double width) {
        if (markMultiplier == 1.0) {
            return modelMark;
        }
        double scaled = intrinsic + markMultiplier * (modelMark - intrinsic);
        return Math.max(0, Math.min(width, scaled));
    }
}
