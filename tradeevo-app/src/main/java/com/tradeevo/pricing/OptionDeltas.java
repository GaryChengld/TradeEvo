package com.tradeevo.pricing;

import java.time.LocalTime;

/** Single-leg option deltas, from the same model as a pricer's prices. Implemented by the Black-Scholes pricer. */
public interface OptionDeltas {

    /** Delta of one SPX option expiring today: 0 to 1 for a call, -1 to 0 for a put. */
    double delta(double spx, double strike, double vix, LocalTime now, OptionType type);
}
