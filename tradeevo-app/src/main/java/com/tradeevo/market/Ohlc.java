package com.tradeevo.market;

import java.time.Instant;
import java.util.Objects;

/** A completed, numerically valid bar. The timestamp is its interval end. */
public record Ohlc(Instant end, double open, double high, double low, double close) {
    public Ohlc {
        Objects.requireNonNull(end);
        if (!valid(open, high, low, close)) {
            throw new IllegalArgumentException("Invalid OHLC");
        }
    }

    public static boolean valid(double open, double high, double low, double close) {
        return positive(open) && positive(high) && positive(low) && positive(close)
                && high >= Math.max(open, close) && low <= Math.min(open, close);
    }

    private static boolean positive(double value) {
        return Double.isFinite(value) && value > 0;
    }
}
