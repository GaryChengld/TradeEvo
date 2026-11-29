package com.tradeevo.pricing;

/**
 * Black-Scholes volatility and carry parameters. The volatility formula is in {@link ZeroDteOptionPricer}.
 *
 * @param ivMultiplier  the base multiplier {@code a} on VIX
 * @param vixRef        with {@code vixRef > 0} the multiplier is {@code clamp(a * VIX / vixRef, multiplierMin,
 *                      multiplierMax)}; 0 turns that off and the multiplier is {@code a}
 * @param multiplierMin lower clamp for the VIX-scaled multiplier
 * @param multiplierMax upper clamp for the VIX-scaled multiplier
 * @param timeSlope     raises volatility by {@code timeSlope * minutesLeft / sessionMinutes}; 0 turns it off
 * @param putSkew       raises volatility below spot by this fraction per standard deviation from spot
 * @param callSkew      the same above spot
 * @param skew          the older skew by percent from spot, on either side; 0 turns it off
 * @param rate          continuously compounded interest rate
 * @param dividend      continuous dividend yield
 */
public record BlackScholesParams(double ivMultiplier, double vixRef, double multiplierMin, double multiplierMax,
        double timeSlope, double putSkew, double callSkew, double skew, double rate, double dividend) {

    public BlackScholesParams {
        ParamKind.POSITIVE.require("ivMultiplier", ivMultiplier);
        ParamKind.NON_NEGATIVE.require("vixRef", vixRef);
        ParamKind.POSITIVE.require("multiplierMin", multiplierMin);
        ParamKind.POSITIVE.require("multiplierMax", multiplierMax);
        if (multiplierMin > multiplierMax) {
            throw new IllegalArgumentException("multiplierMin: must be <= multiplierMax, was " + multiplierMin
                    + " > " + multiplierMax);
        }
        ParamKind.NON_NEGATIVE.require("timeSlope", timeSlope);
        ParamKind.NON_NEGATIVE.require("putSkew", putSkew);
        ParamKind.NON_NEGATIVE.require("callSkew", callSkew);
        ParamKind.NON_NEGATIVE.require("skew", skew);
        ParamKind.FINITE.require("rate", rate);
        ParamKind.FINITE.require("dividend", dividend);
    }
}
