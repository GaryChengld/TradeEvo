package com.tradeevo.pricing;

/**
 * European Black-Scholes price with continuous rate and dividend yield.
 *
 * <p>At or after expiry ({@code years <= 0}) the price is the intrinsic value. With {@code sigma = 0} it is
 * the discounted forward intrinsic value, which equals the intrinsic value when rate and dividend are 0.
 * Results are clamped to the no-arbitrage bounds, so rounding can never put a price below its lower
 * bound (e.g. a deep ITM call below intrinsic) or above its upper bound.
 */
public final class BlackScholes {

    private BlackScholes() {
    }

    public static double price(double spot, double strike, double sigma, double years, double rate, double dividend,
            OptionType type) {
        Inputs.requirePositive("spot", spot);
        Inputs.requirePositive("strike", strike);
        Inputs.requireFinite("years", years);
        Inputs.requireFinite("rate", rate);
        Inputs.requireFinite("dividend", dividend);
        if (!Double.isFinite(sigma) || sigma < 0) {
            throw new IllegalArgumentException("sigma: must be a finite number >= 0, was " + sigma);
        }
        if (years <= 0) {
            return type.intrinsic(spot, strike);
        }
        double forwardSpot = spot * Math.exp(-dividend * years);
        double discountedStrike = strike * Math.exp(-rate * years);
        double lower = type.intrinsic(forwardSpot, discountedStrike);
        double upper = type == OptionType.CALL ? forwardSpot : discountedStrike;
        if (sigma == 0) {
            return lower;
        }
        double volTime = sigma * Math.sqrt(years);
        double d1 = (Math.log(spot / strike) + (rate - dividend + sigma * sigma / 2) * years) / volTime;
        double d2 = d1 - volTime;
        double price = type == OptionType.CALL
                ? forwardSpot * NormalDistribution.cdf(d1) - discountedStrike * NormalDistribution.cdf(d2)
                : discountedStrike * NormalDistribution.cdf(-d2) - forwardSpot * NormalDistribution.cdf(-d1);
        return Math.min(Math.max(price, lower), upper);
    }

    /**
     * Delta (dPrice/dSpot): {@code e^(-q*years) * N(d1)} for a call, {@code e^(-q*years) * (N(d1) - 1)} for a put. At
     * or after expiry, or with {@code sigma = 0}, it is the step of the (forward) intrinsic value: 1 or 0 for a call,
     * -1 or 0 for a put.
     */
    public static double delta(double spot, double strike, double sigma, double years, double rate, double dividend,
            OptionType type) {
        Inputs.requirePositive("spot", spot);
        Inputs.requirePositive("strike", strike);
        Inputs.requireFinite("years", years);
        Inputs.requireFinite("rate", rate);
        Inputs.requireFinite("dividend", dividend);
        if (!Double.isFinite(sigma) || sigma < 0) {
            throw new IllegalArgumentException("sigma: must be a finite number >= 0, was " + sigma);
        }
        if (years <= 0) {
            return step(spot > strike, spot < strike, type);
        }
        double carry = Math.exp(-dividend * years);
        if (sigma == 0) {
            double forwardSpot = spot * carry;
            double discountedStrike = strike * Math.exp(-rate * years);
            return carry * step(forwardSpot > discountedStrike, forwardSpot < discountedStrike, type);
        }
        double d1 = (Math.log(spot / strike) + (rate - dividend + sigma * sigma / 2) * years) / (sigma * Math.sqrt(years));
        double callDelta = NormalDistribution.cdf(d1);
        return carry * (type == OptionType.CALL ? callDelta : callDelta - 1);
    }

    private static double step(boolean callInTheMoney, boolean putInTheMoney, OptionType type) {
        return type == OptionType.CALL ? (callInTheMoney ? 1 : 0) : (putInTheMoney ? -1 : 0);
    }
}
