package com.tradeevo.strategies.odtespx;

/**
 * What triggers the stop-loss of a held spread (M011 X1). Take-profit, TIME, the close rules and their order are the
 * same for both.
 */
public enum StopTrigger {

    /** v3: the (scenario-scaled) model mark reaches {@code stopLossMultiple} times the entry credit. */
    MARK,

    /**
     * X1: a valid bar completed since entry has reached the short strike (call: high at or above it; put: low at or
     * below it). Only bars visible at the evaluation count (labels at or before T − 5), so a touch is acted on at the
     * first evaluation after its bar completes, at the model mark of that evaluation.
     */
    STRIKE_TOUCH
}
