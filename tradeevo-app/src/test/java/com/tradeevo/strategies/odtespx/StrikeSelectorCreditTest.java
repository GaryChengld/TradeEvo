package com.tradeevo.strategies.odtespx;

import static com.tradeevo.strategies.odtespx.OdteFixtures.t;
import static org.assertj.core.api.Assertions.assertThat;

import java.time.LocalTime;
import java.util.ArrayList;
import java.util.List;
import java.util.function.DoubleUnaryOperator;

import org.junit.jupiter.api.Test;

import com.tradeevo.pricing.OptionDeltas;
import com.tradeevo.pricing.SpreadDirection;
import com.tradeevo.pricing.SpreadPricer;

/**
 * E023 CREDIT selection with a table-driven pricer. Every expected value below was derived by hand from the frozen
 * definition (universe, band, closest-to-target, tie-break, status), not by calling the production code.
 */
class StrikeSelectorCreditTest {

    private static final LocalTime AT = t("10:30");
    private static final OptionDeltas FLAT_DELTA = (spx, strike, vix, now, type) -> 0.30;

    /** slippage 0 so the adjusted credit equals the table value exactly. */
    private static OdteSettings credit(String extra) {
        return OdteFixtures.settings("{'points':{},'strikeSelection':'CREDIT','targetCredit':1.10,"
                + "'creditBandLow':1.00,'creditBandHigh':1.20,'slippage':0" + extra + "}");
    }

    private static StrikeSelector selector(OdteSettings s, DoubleUnaryOperator grossByShort, List<Double> asked) {
        SpreadPricer pricer = (spx, vix, now, d, shortK, longK) -> {
            if (asked != null) {
                asked.add(shortK);
            }
            return grossByShort.applyAsDouble(shortK);
        };
        return new StrikeSelector(s, pricer, FLAT_DELTA);
    }

    private static StrikeSelector.Selection call(StrikeSelector sel, double spx) {
        return sel.selectDetailed(SpreadDirection.BEAR_CALL, spx, 20, AT);
    }

    private static StrikeSelector.Selection put(StrikeSelector sel, double spx) {
        return sel.selectDetailed(SpreadDirection.BULL_PUT, spx, 20, AT);
    }

    // ---- universe: strictly OTM start, PCV2 outer end, grid alignment ----

    @Test
    void gridAlignedSpotStartsOneFullStepOutAndTheUniverseEndsAtAnchorPlus500() {
        List<Double> asked = new ArrayList<>();
        StrikeSelector sel = selector(credit(""), k -> 2.0, asked);
        call(sel, 6000);
        // CALL: first 6005; anchor ceil((6000+30)/5)*5 = 6030; end 6530 inclusive -> 6005..6530 = 106 strikes
        assertThat(asked).hasSize(106).first().isEqualTo(6005.0);
        assertThat(asked.getLast()).isEqualTo(6530.0);
        asked.clear();
        put(sel, 6000);
        // PUT: first 5995; anchor floor((6000-30)/5)*5 = 5970; end 5470 -> 5995..5470 = 106 strikes
        assertThat(asked).hasSize(106).first().isEqualTo(5995.0);
        assertThat(asked.getLast()).isEqualTo(5470.0);
    }

    @Test
    void offGridSpotUsesTheAdjacentGridStrikeAndTheSpotDependentOuterEnd() {
        List<Double> asked = new ArrayList<>();
        StrikeSelector sel = selector(credit(""), k -> 2.0, asked);
        call(sel, 6003.2);
        // first floor(1200.64)+1 = 1201 -> 6005; anchor ceil(6033.2/5)=1207 -> 6035; end 6535
        assertThat(asked.getFirst()).isEqualTo(6005.0);
        assertThat(asked.getLast()).isEqualTo(6535.0);
        asked.clear();
        put(sel, 6003.2);
        // first ceil(1200.64)-1 = 1200 -> 6000; anchor floor(5973.2/5)=1194 -> 5970; end 5470
        assertThat(asked.getFirst()).isEqualTo(6000.0);
        assertThat(asked.getLast()).isEqualTo(5470.0);
    }

    @Test
    void theNearestStrikesAreNeverAtOrInsideTheMoney() {
        List<Double> asked = new ArrayList<>();
        StrikeSelector sel = selector(credit(""), k -> 2.0, asked);
        call(sel, 6004.99);
        assertThat(asked.getFirst()).isEqualTo(6005.0);
        asked.clear();
        put(sel, 6000.01);
        assertThat(asked.getFirst()).isEqualTo(6000.0);
    }

    @Test
    void everyStrikeOfTheUniverseIsValuedWithNoEarlyStop() {
        List<Double> asked = new ArrayList<>();
        // the very first strike is already in band; the search must still value all 106 strikes
        StrikeSelector sel = selector(credit(""), k -> 1.10, asked);
        StrikeSelector.Selection s = call(sel, 6000);
        assertThat(asked).hasSize(106);
        assertThat(s.status()).isEqualTo(StrikeSelector.Status.FEASIBLE);
    }

    // ---- selection: closest to target, band, non-monotonic ----

    @Test
    void picksTheCreditClosestToTheTargetNotTheNearestOrFarthestStrike() {
        // 6005 -> 1.04 (dev .06), 6010 -> 1.12 (dev .02), 6015 -> 1.17 (dev .07), others out of band
        StrikeSelector sel = selector(credit(""), k -> k == 6005 ? 1.04 : k == 6010 ? 1.12 : k == 6015 ? 1.17 : 3.0, null);
        StrikeSelector.Selection s = call(sel, 6000);
        assertThat(s.candidate().shortStrike()).isEqualTo(6010);
        assertThat(s.candidate().longStrike()).isEqualTo(6020);
        assertThat(s.status()).isEqualTo(StrikeSelector.Status.FEASIBLE);
        assertThat(s.inBand()).isEqualTo(3);
        assertThat(s.candidate().price()).isEqualTo(1.12);
    }

    @Test
    void nonMonotonicCreditsAreSearchedInFull() {
        // credit is rich near the money, falls out of band, and an in-band strike exists far out (6400)
        StrikeSelector sel = selector(credit(""), k -> k < 6100 ? 2.5 : k == 6400 ? 1.10 : 0.30, null);
        StrikeSelector.Selection s = call(sel, 6000);
        assertThat(s.candidate().shortStrike()).isEqualTo(6400);
        assertThat(s.status()).isEqualTo(StrikeSelector.Status.FEASIBLE);
    }

    @Test
    void theCreditBandIsInclusiveAndIsNeverWidenedByTheTolerance() {
        assertThat(call(selector(credit(""), k -> k == 6005 ? 1.00 : 3.0, null), 6000).candidate().shortStrike())
                .isEqualTo(6005);
        assertThat(call(selector(credit(""), k -> k == 6005 ? 1.20 : 3.0, null), 6000).candidate().shortStrike())
                .isEqualTo(6005);
        // 1e-13 outside the band on either side is out of band (the 1e-12 tolerance is for ties only)
        assertThat(call(selector(credit(""), k -> k == 6005 ? 1.0 - 1e-13 : 3.0, null), 6000).candidate()).isNull();
        assertThat(call(selector(credit(""), k -> k == 6005 ? 1.2 + 1e-13 : 3.0, null), 6000).candidate()).isNull();
        // adjusted credit = gross - slippage: gross 1.25 with slippage 0.05 is exactly the upper bound 1.20
        OdteSettings withSlip = OdteFixtures.settings("{'points':{},'strikeSelection':'CREDIT','targetCredit':1.10,"
                + "'creditBandLow':1.00,'creditBandHigh':1.20,'slippage':0.05}");
        StrikeSelector.Selection s = call(selector(withSlip, k -> k == 6005 ? 1.25 : k == 6010 ? 1.151 : 3.0, null), 6000);
        // 6005: adjusted 1.20 (dev .10) in band; 6010: adjusted 1.101 (dev .001) in band -> 6010 wins
        assertThat(s.candidate().shortStrike()).isEqualTo(6010);
        assertThat(s.candidate().price()).isEqualTo(1.151); // the candidate carries the model price, before slippage
    }

    @Test
    void noDeltaLimitAppliesAndDeltaIsOnlyRecorded() {
        StrikeSelector sel = selector(credit(""), k -> k == 6005 ? 1.10 : 3.0, null); // delta stub 0.30 > 0.10
        StrikeSelector.Selection s = call(sel, 6000);
        assertThat(s.candidate().shortStrike()).isEqualTo(6005);
        assertThat(s.candidate().shortDelta()).isEqualTo(0.30);
        assertThat(s.longDelta()).isEqualTo(0.30);
    }

    // ---- tie-break ----

    @Test
    void equalDeviationPrefersTheFartherOutOfTheMoneyStrike() {
        // 1.05 and 1.15 are both exactly 0.05 from 1.10
        StrikeSelector callSel = selector(credit(""), k -> k == 6005 ? 1.05 : k == 6010 ? 1.15 : 3.0, null);
        assertThat(call(callSel, 6000).candidate().shortStrike()).isEqualTo(6010); // CALL: higher is farther
        StrikeSelector putSel = selector(credit(""), k -> k == 5995 ? 1.05 : k == 5990 ? 1.15 : 3.0, null);
        assertThat(put(putSel, 6000).candidate().shortStrike()).isEqualTo(5990); // PUT: lower is farther
    }

    @Test
    void deviationsWithinOneEMinus12OfTheMinimumTieAndOnesBeyondDoNot() {
        // dev(6005) = 0.05; dev(6010) = 0.05 + 5e-13 (tied: farther wins); dev(6015) = 0.05 + 2e-12 (not tied)
        StrikeSelector sel = selector(credit(""),
                k -> k == 6005 ? 1.05 : k == 6010 ? 1.15 + 5e-13 : k == 6015 ? 1.15 + 2e-12 : 3.0, null);
        assertThat(call(sel, 6000).candidate().shortStrike()).isEqualTo(6010);
    }

    @Test
    void theToleranceIsMeasuredFromTheMinimumSoThereIsNoChain() {
        // devs: 6005 .05 ; 6010 .05+8e-13 ; 6015 .05+1.6e-12. 6015 is within 1e-12 of 6010 but NOT of the minimum.
        StrikeSelector sel = selector(credit(""),
                k -> k == 6005 ? 1.05 : k == 6010 ? 1.15 + 8e-13 : k == 6015 ? 1.15 + 1.6e-12 : 3.0, null);
        assertThat(call(sel, 6000).candidate().shortStrike()).isEqualTo(6010); // never the chained 6015
    }

    // ---- statuses ----

    @Test
    void missingMarketData() {
        StrikeSelector sel = selector(credit(""), k -> 1.10, null);
        assertThat(sel.selectDetailed(SpreadDirection.BEAR_CALL, Double.NaN, 20, AT).reason()).isEqualTo("MD1");
        assertThat(sel.selectDetailed(SpreadDirection.BEAR_CALL, 6000, Double.NaN, AT).reason()).isEqualTo("MD2");
        StrikeSelector.Selection s = sel.selectDetailed(SpreadDirection.BEAR_CALL, 6000, 20, null);
        assertThat(s.reason()).isEqualTo("MD3");
        assertThat(s.status()).isEqualTo(StrikeSelector.Status.MISSING_MARKET_DATA);
        assertThat(s.candidate()).isNull();
    }

    @Test
    void invalidPricingWhenNothingCanBeValued() {
        StrikeSelector.Selection ip2 = call(selector(credit(""), k -> Double.NaN, null), 6000);
        assertThat(ip2.status()).isEqualTo(StrikeSelector.Status.INVALID_PRICING);
        assertThat(ip2.reason()).isEqualTo("IP2");
        // a pricer that fails for the whole decision is IP3; some throws among valued strikes stay unresolved quotes
        StrikeSelector thrower = new StrikeSelector(credit(""), (spx, vix, now, d, a, b) -> {
            throw new IllegalArgumentException("no price");
        }, FLAT_DELTA);
        assertThat(call(thrower, 6000).reason()).isEqualTo("IP3");
        // spot 12: shorts 10 and 5 have long legs 0 and -5 (structural), nothing remains to value
        StrikeSelector.Selection ip1 = put(selector(credit(""), k -> 1.10, null), 12);
        assertThat(ip1.status()).isEqualTo(StrikeSelector.Status.INVALID_PRICING);
        assertThat(ip1.reason()).isEqualTo("IP1");
        assertThat(ip1.structural()).isEqualTo(2);
    }

    @Test
    void incompleteSearchWithUnresolvedQuoteAndNoInBandCandidateIsIC1() {
        StrikeSelector.Selection s = call(selector(credit(""), k -> k == 6010 ? Double.NaN : 3.0, null), 6000);
        assertThat(s.status()).isEqualTo(StrikeSelector.Status.INCOMPLETE_SEARCH);
        assertThat(s.reason()).isEqualTo("IC1");
        assertThat(s.candidate()).isNull();
        assertThat(s.unresolved()).isEqualTo(1);
    }

    @Test
    void aCandidateWithAnUnresolvedQuoteIsIC2RecordedButNeverTraded() {
        // 6005 in band (1.12), 6010 unresolved: the unresolved strike could be better, so nothing is proven
        StrikeSelector.Selection s = call(
                selector(credit(""), k -> k == 6005 ? 1.12 : k == 6010 ? Double.NaN : 3.0, null), 6000);
        assertThat(s.status()).isEqualTo(StrikeSelector.Status.INCOMPLETE_SEARCH);
        assertThat(s.reason()).isEqualTo("IC2");
        assertThat(s.candidate()).isNull();
        assertThat(s.provisional().shortStrike()).isEqualTo(6005);
        assertThat(s.facts("call")).containsEntry("callProvisionalShortStrike", 6005.0)
                .containsEntry("callSelectionStatus", "INCOMPLETE_SEARCH").containsEntry("callSelectionReason", "IC2");
        assertThat(call(selector(credit(""), k -> k == 6005 ? 1.12 : k == 6010 ? Double.NaN : 3.0, null), 6000)
                .facts("call")).doesNotContainKey("callLongDelta");
    }

    @Test
    void anUnresolvedQuoteIsNeverTreatedAsOutOfBand() {
        // the only in-band strike is farthest; an unresolved strike in between must block the FEASIBLE claim
        StrikeSelector.Selection s = call(selector(credit(""),
                k -> k == 6530 ? 1.10 : k == 6100 ? Double.NaN : 3.0, null), 6000);
        assertThat(s.status()).isEqualTo(StrikeSelector.Status.INCOMPLETE_SEARCH);
    }

    @Test
    void supportedNoFeasibleOnlyWhenEverythingIsResolvedAndTheOuterEndIsNotRich() {
        StrikeSelector.Selection low = call(selector(credit(""), k -> 0.50, null), 6000);
        assertThat(low.status()).isEqualTo(StrikeSelector.Status.SUPPORTED_NO_FEASIBLE_SPREAD);
        assertThat(low.reason()).isEqualTo("NF1");
        // all resolved, none in band, but the outer end is still above the band: cannot exclude a better strike beyond
        StrikeSelector.Selection rich = call(selector(credit(""), k -> 2.0, null), 6000);
        assertThat(rich.status()).isEqualTo(StrikeSelector.Status.INCOMPLETE_SEARCH);
        assertThat(rich.reason()).isEqualTo("IC3");
        // a priced but invalid credit (>= width) is resolved and out of band, not unresolved
        StrikeSelector.Selection over = call(selector(credit(""), k -> 12.0, null), 6000);
        assertThat(over.unresolved()).isZero();
    }

    // ---- symmetry ----

    @Test
    void callAndPutAreMirrorImages() {
        // a credit that depends only on the distance from the spot, the same curve for both sides
        SpreadPricer pricer = (spx, vix, now, d, shortK, longK) -> {
            double dist = Math.abs(shortK - spx);
            return dist == 45 ? 1.13 : dist == 120 ? 1.10 : 0.40;
        };
        StrikeSelector sel = new StrikeSelector(credit(""), pricer, FLAT_DELTA);
        StrikeSelector.Selection c = call(sel, 6000);
        StrikeSelector.Selection p = put(sel, 6000);
        assertThat(c.candidate().shortStrike() - 6000).isEqualTo(120); // 1.10 is closest to the target
        assertThat(6000 - p.candidate().shortStrike()).isEqualTo(120);
        assertThat(c.candidate().longStrike() - c.candidate().shortStrike()).isEqualTo(10);
        assertThat(p.candidate().shortStrike() - p.candidate().longStrike()).isEqualTo(10);
        assertThat(c.universe()).isEqualTo(p.universe());
    }

    @Test
    void theSelectionIsIndependentOfThePriceScenario() {
        String scenario = ",'priceScenario':{'entryMultiplier':0.6,'markMultiplier':0.6}";
        StrikeSelector base = selector(credit(""), k -> k == 6040 ? 1.10 : 3.0, null);
        StrikeSelector stressed = selector(credit(scenario), k -> k == 6040 ? 1.10 : 3.0, null);
        assertThat(call(stressed, 6000).candidate()).isEqualTo(call(base, 6000).candidate());
    }
}
