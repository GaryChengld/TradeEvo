package com.tradeevo.strategies.odtespx;

/**
 * How the short strike is chosen (E023). {@link #DELTA} is the historical rule and the default; {@link #CREDIT} is
 * credit-first: the whole strike universe is valued and the spread whose adjusted entry credit is closest to the target
 * (inside an inclusive band) is chosen, with no delta limit.
 */
public enum StrikeSelection {

    /** v3 / v25: the first strike walking outward whose |delta| is at most {@code shortDelta}. */
    DELTA,

    /** E023: closest adjusted entry credit to {@code targetCredit} within [{@code creditBandLow}, {@code creditBandHigh}]. */
    CREDIT
}
