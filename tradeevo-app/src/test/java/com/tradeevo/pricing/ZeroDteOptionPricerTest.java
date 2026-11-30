package com.tradeevo.pricing;

import static com.tradeevo.pricing.OptionType.CALL;
import static com.tradeevo.pricing.OptionType.PUT;
import static com.tradeevo.pricing.PricingFixtures.CLOSE;
import static com.tradeevo.pricing.PricingFixtures.NOON;
import static com.tradeevo.pricing.PricingFixtures.OPEN;
import static com.tradeevo.pricing.PricingFixtures.OPTIONS;
import static com.tradeevo.pricing.PricingFixtures.SPX;
import static com.tradeevo.pricing.PricingFixtures.TEN;
import static com.tradeevo.pricing.PricingFixtures.TIME;
import static com.tradeevo.pricing.PricingFixtures.VIX;
import static com.tradeevo.pricing.PricingFixtures.assertWithinTolerance;
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.assertj.core.api.Assertions.within;

import java.time.LocalTime;

import org.junit.jupiter.api.Test;

class ZeroDteOptionPricerTest {

    private static final double PLAN_B_PUT_4950 = 0.05117302280209657;
    private static final double PLAN_B_CALL_5050 = 0.0034567039474042716;
    private static final double PLAN_B_ATM_PUT_VIX25_OPEN = 22.264381032538495;

    @Test
    void atmStraddleAtTheOpenMatchesTheMarketRuleOfThumb() {
        double straddle = OPTIONS.price(SPX, SPX, VIX, TEN, CALL) + OPTIONS.price(SPX, SPX, VIX, TEN, PUT);

        assertWithinTolerance(straddle, 36);
        assertThat(straddle / SPX).as("market rule of thumb: 0.7–1% of SPX").isBetween(0.007, 0.01);
    }

    @Test
    void fromExpirationOnwardsThePriceIsIntrinsic() {
        for (LocalTime now : new LocalTime[] {CLOSE, LocalTime.of(16, 30)}) {
            assertThat(OPTIONS.price(SPX, 4990, VIX, now, CALL)).isEqualTo(10);
            assertThat(OPTIONS.price(SPX, 4990, VIX, now, PUT)).isEqualTo(0);
            assertThat(OPTIONS.price(SPX, SPX, VIX, now, CALL)).isEqualTo(0);
        }
    }

    @Test
    void ivMultiplierScalesVix() {
        ZeroDteOptionPricer unit = new ZeroDteOptionPricer(TIME, PricingFixtures.flat(1.0));
        double sigma = VIX / 100;
        double years = new ZeroDteTime(TIME).years(TEN);
        assertThat(unit.price(SPX, 5010, VIX, TEN, CALL))
                .isEqualTo(BlackScholes.price(SPX, 5010, sigma, years, 0, 0, CALL));

        double previous = 0;
        for (double k : new double[] {0.5, 1.0, 1.15, 2.0}) {
            ZeroDteOptionPricer scaled = new ZeroDteOptionPricer(TIME, PricingFixtures.flat(k));
            double price = scaled.price(SPX, 5010, VIX, TEN, CALL);
            assertThat(price).as("k=%s", k).isCloseTo(unit.price(SPX, 5010, VIX * k, TEN, CALL), within(1e-9));
            assertThat(price).isGreaterThan(previous);
            previous = price;
        }
    }

    @Test
    void skewRaisesVolatilityWithDistanceFromSpot() {
        ZeroDteOptionPricer skewed = new ZeroDteOptionPricer(TIME, PricingFixtures.percentSkew(0.59, 0.21));
        // 1% from spot on either side: sigma = VIX / 100 * 0.59 * (1 + 0.21 * 1)
        ZeroDteOptionPricer flatOnePercent = new ZeroDteOptionPricer(TIME, PricingFixtures.flat(0.59 * 1.21));
        assertThat(skewed.price(SPX, 4950, VIX, TEN, PUT))
                .isCloseTo(flatOnePercent.price(SPX, 4950, VIX, TEN, PUT), within(1e-12));
        assertThat(skewed.price(SPX, 5050, VIX, TEN, CALL))
                .isCloseTo(flatOnePercent.price(SPX, 5050, VIX, TEN, CALL), within(1e-12));

        ZeroDteOptionPricer flat = new ZeroDteOptionPricer(TIME, PricingFixtures.flat(0.59));
        assertThat(skewed.price(SPX, SPX, VIX, TEN, PUT)).as("no skew at the money")
                .isEqualTo(flat.price(SPX, SPX, VIX, TEN, PUT));
        assertThat(skewed.price(SPX, 4950, VIX, TEN, PUT)).isGreaterThan(flat.price(SPX, 4950, VIX, TEN, PUT));
    }

    /** Black-Scholes at an explicit sigma, the reference the plan B tests compare against. */
    private static double atSigma(double strike, double sigma, LocalTime now, OptionType type) {
        return BlackScholes.price(SPX, strike, sigma, new ZeroDteTime(TIME).years(now), 0, 0, type);
    }

    @Test
    void vixRefZeroWithTheNewTermsOffPricesExactlyLikeAFixedMultiplier() {
        ZeroDteOptionPricer off = new ZeroDteOptionPricer(TIME,
                new BlackScholesParams(0.65, 0, 0.35, 1.0, 0, 0, 0, 0, 0, 0));
        for (double vix : new double[] {10, 15, 40}) {
            for (double strike : new double[] {4900, 4990, 5000, 5060}) {
                for (LocalTime now : new LocalTime[] {OPEN, NOON, LocalTime.of(15, 30)}) {
                    for (OptionType type : OptionType.values()) {
                        assertThat(off.price(SPX, strike, vix, now, type))
                                .isEqualTo(BlackScholes.price(SPX, strike, vix / 100 * 0.65,
                                        new ZeroDteTime(TIME).years(now), 0, 0, type));
                    }
                }
            }
        }
    }

    @Test
    void multiplierScalesWithVixAndIsClamped() {
        ZeroDteOptionPricer scaled = new ZeroDteOptionPricer(TIME, PricingFixtures.planB(0.42, 0, 0, 0));
        // m = clamp(0.42 * VIX / 20, 0.35, 1.0)
        double[][] vixAndM = {{20, 0.42}, {30, 0.63}, {16, 0.35}, {10, 0.35}, {50, 1.0}, {80, 1.0}};
        for (double[] row : vixAndM) {
            double vix = row[0];
            assertThat(scaled.price(SPX, SPX, vix, NOON, CALL)).as("VIX %s", vix)
                    .isCloseTo(atSigma(SPX, vix / 100 * row[1], NOON, CALL), within(1e-12));
        }
    }

    @Test
    void timeTermRaisesVolatilityEarlierInTheDay() {
        ZeroDteOptionPricer timed = new ZeroDteOptionPricer(TIME, PricingFixtures.planB(0.42, 0.35, 0, 0));
        double m = 0.42 * 20 / 20;
        // minutes left: 390 at the open (and before it), 240 at noon, 30 at 15:30
        assertThat(timed.price(SPX, SPX, 20, LocalTime.of(9, 0), PUT))
                .isCloseTo(atSigma(SPX, 0.2 * m * (1 + 0.35), OPEN, PUT), within(1e-12));
        assertThat(timed.price(SPX, SPX, 20, NOON, PUT))
                .isCloseTo(atSigma(SPX, 0.2 * m * (1 + 0.35 * 240 / 390), NOON, PUT), within(1e-12));
        LocalTime late = LocalTime.of(15, 30);
        assertThat(timed.price(SPX, SPX, 20, late, PUT))
                .isCloseTo(atSigma(SPX, 0.2 * m * (1 + 0.35 * 30 / 390), late, PUT), within(1e-12));
    }

    @Test
    void putSkewRaisesVolatilityOnlyBelowSpotByStandardDeviations() {
        ZeroDteOptionPricer skewed = new ZeroDteOptionPricer(TIME, PricingFixtures.planB(0.42, 0, 0.23, 0));
        double m = 0.42 * 20 / 20;
        double sd = 0.2 * Math.sqrt(new ZeroDteTime(TIME).years(NOON)); // VIX 20, raw
        double zBelow = -Math.log(4950.0 / SPX) / sd;
        assertThat(skewed.price(SPX, 4950, 20, NOON, PUT))
                .isCloseTo(atSigma(4950, 0.2 * m * (1 + 0.23 * zBelow), NOON, PUT), within(1e-12));
        assertThat(skewed.price(SPX, 4950, 20, NOON, CALL)).as("by strike, not by option type")
                .isCloseTo(atSigma(4950, 0.2 * m * (1 + 0.23 * zBelow), NOON, CALL), within(1e-12));
        assertThat(skewed.price(SPX, 5050, 20, NOON, CALL)).as("no skew above spot with callSkew 0")
                .isCloseTo(atSigma(5050, 0.2 * m, NOON, CALL), within(1e-12));
        assertThat(skewed.price(SPX, SPX, 20, NOON, PUT)).as("no skew at the money")
                .isCloseTo(atSigma(SPX, 0.2 * m, NOON, PUT), within(1e-12));
    }

    @Test
    void callSkewRaisesVolatilityOnlyAboveSpot() {
        ZeroDteOptionPricer skewed = new ZeroDteOptionPricer(TIME, PricingFixtures.planB(0.42, 0, 0, 0.1));
        double m = 0.42 * 20 / 20;
        double z = Math.log(5050.0 / SPX) / (0.2 * Math.sqrt(new ZeroDteTime(TIME).years(NOON)));
        assertThat(skewed.price(SPX, 5050, 20, NOON, CALL))
                .isCloseTo(atSigma(5050, 0.2 * m * (1 + 0.1 * z), NOON, CALL), within(1e-12));
        assertThat(skewed.price(SPX, 4950, 20, NOON, PUT)).as("no skew below spot with putSkew 0")
                .isCloseTo(atSigma(4950, 0.2 * m, NOON, PUT), within(1e-12));
    }

    @Test
    void shippedPlanBMatchesAnIndependentCalculation() {
        // From a separate Python implementation: VIX 15 (m clamps to 0.35), 12:00, put 4950 and call 5050.
        ZeroDteOptionPricer shipped = new ZeroDteOptionPricer(TIME, PricingFixtures.SHIPPED_BS);
        assertThat(shipped.price(SPX, 4950, VIX, NOON, PUT)).isCloseTo(PLAN_B_PUT_4950, within(1e-12));
        assertThat(shipped.price(SPX, 5050, VIX, NOON, CALL)).isCloseTo(PLAN_B_CALL_5050, within(1e-12));
        assertThat(shipped.price(SPX, 5000, 25, OPEN, PUT)).isCloseTo(PLAN_B_ATM_PUT_VIX25_OPEN, within(1e-12));
    }

    @Test
    void atExpiryWithSkewTheResultIsIntrinsicNotNaN() {
        ZeroDteOptionPricer shipped = new ZeroDteOptionPricer(TIME, PricingFixtures.SHIPPED_BS);
        assertThat(shipped.price(SPX, 4950, VIX, CLOSE, PUT)).isEqualTo(0);
        assertThat(shipped.price(SPX, 4950, VIX, CLOSE, CALL)).isEqualTo(50);
        assertThat(shipped.price(SPX, 5050, VIX, LocalTime.of(16, 30), PUT)).isEqualTo(50);
    }

    @Test
    void zeroSkewLeavesVolatilityFlat() {
        assertThat(OPTIONS.price(SPX, 4900, VIX, TEN, PUT))
                .isEqualTo(BlackScholes.price(SPX, 4900, VIX / 100, new ZeroDteTime(TIME).years(TEN), 0, 0, PUT));
    }

    @Test
    void rejectsInvalidInputs() {
        assertThatThrownBy(() -> OPTIONS.price(Double.NaN, SPX, VIX, TEN, CALL)).hasMessageStartingWith("spx:");
        assertThatThrownBy(() -> OPTIONS.price(SPX, -1, VIX, TEN, CALL)).hasMessageStartingWith("strike:");
        assertThatThrownBy(() -> OPTIONS.price(SPX, SPX, 0, TEN, CALL)).hasMessageStartingWith("vix:");
        assertThatThrownBy(() -> OPTIONS.price(SPX, SPX, VIX, null, CALL)).hasMessageStartingWith("now:");
        assertThatThrownBy(() -> OPTIONS.price(SPX, SPX, VIX, TEN, null)).hasMessageStartingWith("type:");
    }

    @Test
    void deltaUsesTheSameSigmaAsPrice() {
        ZeroDteOptionPricer shipped = new ZeroDteOptionPricer(TIME, PricingFixtures.SHIPPED_BS);
        double years = 240.0 / (252 * 390);
        double price = shipped.price(6000, 6050, 20, NOON, CALL);
        double lo = 1e-4, hi = 3;
        for (int i = 0; i < 200; i++) {
            double mid = (lo + hi) / 2;
            if (BlackScholes.price(6000, 6050, mid, years, 0, 0, CALL) < price) lo = mid; else hi = mid;
        }
        double expected = BlackScholes.delta(6000, 6050, (lo + hi) / 2, years, 0, 0, CALL);
        assertThat(shipped.delta(6000, 6050, 20, NOON, CALL)).isCloseTo(expected, within(1e-6));
        assertThat(shipped.delta(6000, 6050, 20, NOON, CALL)).isGreaterThan(shipped.delta(6000, 6100, 20, NOON, CALL));
    }
}
