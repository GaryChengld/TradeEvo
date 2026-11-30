package com.tradeevo.strategies.odtespx;

import java.time.LocalTime;

/** Status of a required input at an evaluation time (design §4.2). */
enum Quality {
    VALID, MISSING, STALE, INVALID
}

/**
 * One required input at time T.
 *
 * @param value      the value, set only when VALID or STALE/INVALID (for reporting); use only when VALID
 * @param sourceTime the candle label or history time it came from; null when MISSING
 */
record DataPoint(Quality status, Double value, LocalTime sourceTime) {

    static final DataPoint MISSING = new DataPoint(Quality.MISSING, null, null);

    boolean valid() {
        return status == Quality.VALID;
    }
}
