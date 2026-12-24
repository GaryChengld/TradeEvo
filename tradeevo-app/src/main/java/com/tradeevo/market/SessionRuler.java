package com.tradeevo.market;

/** Uniform variance scale shared by the SPX credit-spread strategies. */
public final class SessionRuler {
    private SessionRuler() {}

    public static double fiveMinute(double spot, double vix) {
        return spot * (vix / 100) / Math.sqrt(252 * 78);
    }

    /** The original grid scale and V002 fixed-reference scale use the direct variance fraction. */
    public static double remainingFromAnnualPoints(double annualPoints, double remainingSlots) {
        return annualPoints * Math.sqrt(remainingSlots / (252 * 78));
    }

    /** Preserves the existing V001 per-five-minute operation order. */
    public static double remainingFromFiveMinute(double fiveMinutePoints, double remainingSlots) {
        return fiveMinutePoints * Math.sqrt(remainingSlots);
    }
}
