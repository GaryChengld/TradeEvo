package com.tradeevo.pricing;

import java.time.LocalTime;

/**
 * Black-Scholes price of a single SPX option expiring today, with
 * <pre>
 * sigma = VIX / 100 * m * (1 + skew * |K / S - 1| * 100) * (1 + timeSlope * minutesLeft / sessionMinutes) * skewZ
 * m     = clamp(ivMultiplier * VIX / vixRef, multiplierMin, multiplierMax), or ivMultiplier when vixRef = 0
 * z     = ln(K / S) / (VIX / 100 * sqrt(years))
 * skewZ = 1 + putSkew * -z below spot (z &lt; 0), 1 + callSkew * z above it
 * </pre>
 * The skew follows the strike, not the option type: a call below spot gets {@code putSkew} too. {@code z} uses raw
 * VIX, as the expected move does. With {@code vixRef}, {@code timeSlope}, {@code putSkew}, {@code callSkew} and
 * {@code skew} all 0, this is {@code sigma = VIX / 100 * ivMultiplier}.
 */
public final class ZeroDteOptionPricer {

    private final TimeParams timeParams;
    private final ZeroDteTime time;
    private final BlackScholesParams params;

    public ZeroDteOptionPricer(TimeParams time, BlackScholesParams params) {
        Inputs.requireNonNull("params", params);
        this.time = new ZeroDteTime(time);
        this.timeParams = time;
        this.params = params;
    }

    public double price(double spx, double strike, double vix, LocalTime now, OptionType type) {
        Inputs.requirePositive("spx", spx);
        Inputs.requirePositive("strike", strike);
        Inputs.requirePositive("vix", vix);
        Inputs.requireNonNull("type", type);
        double years = time.years(now);
        return BlackScholes.price(spx, strike, sigma(spx, strike, vix, now, years), years, params.rate(),
                params.dividend(), type);
    }

    /** Black-Scholes delta with the same sigma as {@link #price}. */
    public double delta(double spx, double strike, double vix, LocalTime now, OptionType type) {
        Inputs.requirePositive("spx", spx);
        Inputs.requirePositive("strike", strike);
        Inputs.requirePositive("vix", vix);
        Inputs.requireNonNull("type", type);
        double years = time.years(now);
        return BlackScholes.delta(spx, strike, sigma(spx, strike, vix, now, years), years, params.rate(),
                params.dividend(), type);
    }

    private double sigma(double spx, double strike, double vix, LocalTime now, double years) {
        return vix / 100 * multiplier(vix) * percentSkew(spx, strike) * timeTerm(now) * zSkew(spx, strike, vix, years);
    }

    private double multiplier(double vix) {
        if (params.vixRef() == 0) {
            return params.ivMultiplier();
        }
        double m = params.ivMultiplier() * vix / params.vixRef();
        return Math.min(Math.max(m, params.multiplierMin()), params.multiplierMax());
    }

    private double percentSkew(double spx, double strike) {
        return 1 + params.skew() * Math.abs(strike / spx - 1) * 100;
    }

    private double timeTerm(LocalTime now) {
        return 1 + params.timeSlope() * time.minutesLeft(now) / timeParams.sessionMinutes();
    }

    private double zSkew(double spx, double strike, double vix, double years) {
        if (years <= 0) {
            return 1; // at expiry the price is intrinsic and sigma is unused; avoids dividing by zero
        }
        double z = Math.log(strike / spx) / (vix / 100 * Math.sqrt(years));
        return z < 0 ? 1 - params.putSkew() * z : 1 + params.callSkew() * z;
    }
}
