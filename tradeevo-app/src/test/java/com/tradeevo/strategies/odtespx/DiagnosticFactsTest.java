package com.tradeevo.strategies.odtespx;

import static com.tradeevo.strategies.odtespx.OdteFixtures.candle;
import static com.tradeevo.strategies.odtespx.OdteFixtures.day;
import static com.tradeevo.strategies.odtespx.OdteFixtures.defaults;
import static com.tradeevo.strategies.odtespx.OdteFixtures.flatCandles;
import static com.tradeevo.strategies.odtespx.OdteFixtures.flatPoints;
import static com.tradeevo.strategies.odtespx.OdteFixtures.parse;
import static com.tradeevo.strategies.odtespx.OdteFixtures.point;
import static com.tradeevo.strategies.odtespx.OdteFixtures.t;
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.within;

import java.time.LocalTime;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Set;

import org.junit.jupiter.api.Test;

import com.fasterxml.jackson.databind.node.ObjectNode;

class DiagnosticFactsTest {

    private static MarketView view(ObjectNode day, String at) {
        return MarketView.at(parse(day), t(at), defaults(), LocalTime.of(16, 0));
    }

    @Test
    void vixChange15mUsesTheReferenceInsideTheToleranceWindow() {
        ObjectNode day = day();
        flatPoints(day, "09:30", "10:20", 20, 500);
        point(day, "10:25", 22.0, 500.0);
        MarketView view = view(day, "10:30");
        // S=10:25, window [10:05,10:10], last point wins -> 10:10 (20)
        assertThat(view.facts().get("vixChange15mPct")).isEqualTo(10.0);
        assertThat(view.lookbackMinutes().get("vixChange15mPct")).isEqualTo(15L);
        assertThat(view.facts().get("vixChange30mPct")).isEqualTo(10.0);
        assertThat(view.lookbackMinutes().get("vixChange30mPct")).isEqualTo(30L);
    }

    @Test
    void referenceExactlyAtTheEarliestPermittedTimeIsUsed() {
        ObjectNode day = day();
        point(day, "10:00", 20.0, null);
        point(day, "10:05", 20.0, null);
        point(day, "10:25", 22.0, null);
        MarketView view = view(day, "10:30");
        assertThat(view.facts().get("vixChange15mPct")).isEqualTo(10.0);
        assertThat(view.lookbackMinutes().get("vixChange15mPct")).isEqualTo(20L);
    }

    @Test
    void referenceOutsideTheToleranceGivesNoFact() {
        ObjectNode day = day();
        point(day, "10:00", 20.0, null);
        point(day, "10:25", 22.0, null);
        MarketView view = view(day, "10:30");
        assertThat(view.facts()).doesNotContainKey("vixChange15mPct");
        assertThat(view.lookbackMinutes()).doesNotContainKey("vixChange15mPct");
    }

    @Test
    void rejectedReferenceIsSkipped() {
        ObjectNode day = day();
        flatPoints(day, "09:30", "10:05", 20, 500);
        point(day, "10:10", 60.0, null); // rejected step jump
        point(day, "10:25", 22.0, null);
        MarketView view = view(day, "10:30");
        assertThat(view.facts().get("vixChange15mPct")).isEqualTo(10.0);
        assertThat(view.lookbackMinutes().get("vixChange15mPct")).isEqualTo(20L);
    }

    @Test
    void rejectedLatestVixUsesTheEarlierAcceptedValueAsCurrent() {
        ObjectNode day = day();
        flatPoints(day, "09:30", "10:15", 20, 500);
        point(day, "10:20", 21.0, 500.0);
        point(day, "10:25", 60.0, 500.0); // rejected
        MarketView view = view(day, "10:30");
        // current is 10:20 (21); S=10:20, window [10:00,10:05] -> 10:05 (20)
        assertThat((Double) view.facts().get("vixChange15mPct")).isCloseTo(5.0, within(1e-9));
        assertThat(view.lookbackMinutes().get("vixChange15mPct")).isEqualTo(15L);
    }

    @Test
    void staleCurrentValueGivesNoFact() {
        ObjectNode day = day();
        flatPoints(day, "09:30", "10:10", 20, 500);
        MarketView view = view(day, "10:30");
        assertThat(view.facts()).doesNotContainKeys("vixChange15mPct", "vixChange30mPct");
    }

    @Test
    void vixAndAddUseTheirOwnSourceTimes() {
        ObjectNode day = day();
        point(day, "10:00", 20.0, 100.0);
        point(day, "10:05", 20.0, 110.0);
        point(day, "10:10", 20.0, 150.0);
        point(day, "10:15", 20.0, 160.0);
        point(day, "10:20", 20.0, 200.0);
        point(day, "10:25", 22.0, null);
        MarketView view = view(day, "10:30");
        // VIX: S=10:25, window [10:05,10:10] -> 10:10 (20); ADD: S=10:20, window [10:00,10:05] -> 10:05 (110)
        assertThat(view.facts().get("vixChange15mPct")).isEqualTo(10.0);
        assertThat(view.facts().get("addChange15m")).isEqualTo(90.0);
        assertThat(view.lookbackMinutes().get("addChange15m")).isEqualTo(15L);
    }

    @Test
    void addChange30mStrictIgnoresReferencesOlderThanTheWindow() {
        ObjectNode day = day();
        point(day, "09:30", null, 100.0);
        point(day, "10:25", null, 300.0);
        MarketView view = view(day, "10:30");
        assertThat(view.facts().get("addChange30m")).isEqualTo(200.0);
        assertThat(view.facts()).doesNotContainKey("addChange30mStrict");
    }

    @Test
    void existingFactsAreUnchanged() {
        ObjectNode day = day();
        flatCandles(day, "09:35", "10:25", 6000);
        flatPoints(day, "09:30", "10:25", 20, 500);
        Map<String, Object> actual = view(day, "10:30").facts();
        DiagnosticFacts.NAMES.forEach(actual::remove);

        double em = 6000 * 20.0 / 100 * Math.sqrt(390.0 / (252 * 390));
        Map<String, Object> v2 = new LinkedHashMap<>();
        v2.put("time", "10:30");
        v2.put("minutesToClose", 330.0);
        v2.put("vixOpen", 20.0);
        v2.put("vixOpenTime", "09:30");
        v2.put("spx", 6000.0);
        v2.put("spxOpen", 6000.0);
        v2.put("vwap", 6000.0);
        v2.put("spxVsVwapPct", 0.0);
        v2.put("changeFromOpenPct", 0.0);
        v2.put("change30mPct", 0.0);
        v2.put("dayHigh", 6000.0);
        v2.put("dayLow", 6000.0);
        v2.put("minutesSinceHigh", 50.0);
        v2.put("minutesSinceLow", 50.0);
        v2.put("emDay", em);
        v2.put("rallyFromLowEm", 0.0);
        v2.put("dropFromHighEm", 0.0);
        v2.put("vix", 20.0);
        v2.put("vixChange", 0.0);
        v2.put("add", 500.0);
        v2.put("addChange30m", 0.0);
        v2.put("callWall", 6100.0);
        v2.put("putWall", 5900.0);
        v2.put("distCallWallPts", 100.0);
        v2.put("distPutWallPts", 100.0);
        v2.put("gammaRegime", "positive");
        assertThat(actual).isEqualTo(v2);
    }

    private static final double[] CHOPPY = {6000, 6020, 5995, 6025, 6005, 6035, 6030};
    private static final Set<String> THIRTY = Set.of("spxChange30mPts", "spxChange30mEm", "trendEfficiency30m",
            "realizedVol30m", "realizedVsImplied30m");
    private static final Set<String> OPENING = Set.of("openingRangeHigh", "openingRangeLow", "openingRangePts",
            "openingRangeEm");

    private static void closes(ObjectNode day, String from, double... cs) {
        LocalTime time = t(from);
        for (double c : cs) {
            candle(day, time.toString(), c, c, c, c, c);
            time = time.plusMinutes(5);
        }
    }

    /** Seven candles 09:35..10:05 and VIX points, viewed at 10:10. */
    private static MarketView sevenAt1010(double... cs) {
        ObjectNode day = day();
        closes(day, "09:35", cs);
        flatPoints(day, "09:30", "10:05", 20, 500);
        return view(day, "10:10");
    }

    @Test
    void straightRiseHasTrendEfficiencyOne() {
        MarketView v = sevenAt1010(6000, 6005, 6010, 6015, 6020, 6025, 6030);
        assertThat(v.facts().get("trendEfficiency30m")).isEqualTo(1.0);
        assertThat(v.facts().get("spxChange30mPts")).isEqualTo(30.0);
        assertThat(v.lookbackMinutes().get("spxChange30mPts")).isEqualTo(30L);
        assertThat(v.lookbackMinutes().get("spxChange30mEm")).isEqualTo(30L);
    }

    @Test
    void choppyPathMatchesTheReviewExample() {
        MarketView v = sevenAt1010(CHOPPY);
        assertThat((Double) v.facts().get("trendEfficiency30m")).isCloseTo(30.0 / 130, within(1e-12));
    }

    @Test
    void flatPricesGiveZeroNotMissing() {
        MarketView v = sevenAt1010(6000, 6000, 6000, 6000, 6000, 6000, 6000);
        assertThat(v.facts().get("trendEfficiency30m")).isEqualTo(0.0);
        assertThat(v.facts().get("realizedVol30m")).isEqualTo(0.0);
        assertThat(v.facts().get("realizedVsImplied30m")).isEqualTo(0.0);
    }

    @Test
    void realizedVolMatchesAKnownSeries() {
        MarketView v = sevenAt1010(CHOPPY);
        double sum = 0;
        for (int i = 1; i < CHOPPY.length; i++) {
            double r = Math.log(CHOPPY[i] / CHOPPY[i - 1]);
            sum += r * r;
        }
        assertThat((Double) v.facts().get("realizedVol30m")).isCloseTo(Math.sqrt(sum), within(1e-12));
    }

    @Test
    void missingIntermediateCandleGivesNoTrendFacts() {
        ObjectNode day = day();
        closes(day, "09:35", 6000, 6005, 6010); // 09:35, 09:40, 09:45
        closes(day, "09:55", 6020, 6025, 6030); // 09:55, 10:00, 10:05 (09:50 missing)
        flatPoints(day, "09:30", "10:05", 20, 500);
        MarketView v = view(day, "10:10");
        assertThat(v.facts()).doesNotContainKeys("trendEfficiency30m", "realizedVol30m", "realizedVsImplied30m");
        assertThat(v.notYetAvailable()).doesNotContain("trendEfficiency30m", "realizedVol30m",
                "realizedVsImplied30m");
        assertThat(v.facts()).containsKey("spxChange30mPts");
    }

    @Test
    void invalidBarIsNotUsed() {
        ObjectNode day = day();
        closes(day, "09:35", 6000, 6005, 6010);
        candle(day, "09:50", 6015, 6010, 6020, 6015, 6015); // h < l
        closes(day, "09:55", 6020, 6025, 6030);
        flatPoints(day, "09:30", "10:05", 20, 500);
        MarketView v = view(day, "10:10");
        assertThat(v.facts()).doesNotContainKeys("trendEfficiency30m", "realizedVol30m", "realizedVsImplied30m");
        assertThat(v.notYetAvailable()).doesNotContain("trendEfficiency30m", "realizedVol30m");
    }

    @Test
    void realizedVsImpliedDividesByTheVixThirtyMinuteVol() {
        MarketView v = sevenAt1010(CHOPPY);
        double rv = (Double) v.facts().get("realizedVol30m");
        double implied = 20.0 / 100 * Math.sqrt(30.0 / (252 * 390));
        assertThat((Double) v.facts().get("realizedVsImplied30m")).isCloseTo(rv / implied, within(1e-9));
    }

    @Test
    void spxChange30mEmNeedsEmDayButPtsDoesNot() {
        MarketView with = sevenAt1010(CHOPPY);
        double emDay = (Double) with.facts().get("emDay");
        assertThat((Double) with.facts().get("spxChange30mEm")).isCloseTo(30.0 / emDay, within(1e-12));

        ObjectNode day = day();
        closes(day, "09:35", CHOPPY);
        MarketView without = view(day, "10:10");
        assertThat(without.facts().get("spxChange30mPts")).isEqualTo(30.0);
        assertThat(without.facts()).doesNotContainKeys("spxChange30mEm", "realizedVsImplied30m");
        assertThat(without.notYetAvailable()).isEmpty();
    }

    @Test
    void earlySessionAvailabilityFollowsTheTable() {
        ObjectNode a = day();
        flatCandles(a, "09:30", "10:00", 6000);
        flatPoints(a, "09:30", "10:00", 20, 500);
        MarketView a1000 = view(a, "10:00");
        assertThat(a1000.facts().keySet()).containsAll(OPENING);
        assertThat(a1000.facts().keySet()).doesNotContainAnyElementsOf(THIRTY);
        assertThat(a1000.notYetAvailable()).containsExactlyInAnyOrderElementsOf(THIRTY);
        MarketView a1005 = view(a, "10:05");
        assertThat(a1005.facts().keySet()).containsAll(OPENING).containsAll(THIRTY);
        assertThat(a1005.notYetAvailable()).isEmpty();

        ObjectNode b = day();
        flatCandles(b, "09:35", "10:05", 6000);
        flatPoints(b, "09:30", "10:05", 20, 500);
        MarketView b1000 = view(b, "10:00");
        assertThat(b1000.facts().keySet()).doesNotContainAnyElementsOf(OPENING);
        assertThat(b1000.notYetAvailable()).containsAll(OPENING).containsAll(THIRTY);
        MarketView b1005 = view(b, "10:05");
        assertThat(b1005.facts().keySet()).containsAll(OPENING).doesNotContainAnyElementsOf(THIRTY);
        assertThat(b1005.notYetAvailable()).containsExactlyInAnyOrderElementsOf(THIRTY);
        MarketView b1010 = view(b, "10:10");
        assertThat(b1010.facts().keySet()).containsAll(OPENING).containsAll(THIRTY);
        assertThat(b1010.notYetAvailable()).isEmpty();
    }

    @Test
    void openingRangeNeedsAFirstCandleAt0930Or0935() {
        ObjectNode day = day();
        flatCandles(day, "09:40", "10:05", 6000);
        flatPoints(day, "09:30", "10:05", 20, 500);
        MarketView v = view(day, "10:10");
        assertThat(v.facts().keySet()).doesNotContainAnyElementsOf(OPENING);
        assertThat(v.notYetAvailable()).doesNotContainAnyElementsOf(OPENING);
    }

    @Test
    void openingRangeWithAGapIsMissing() {
        ObjectNode day = day();
        flatCandles(day, "09:35", "09:45", 6000);
        flatCandles(day, "09:55", "10:05", 6000); // 09:50 missing, six usable candles
        flatPoints(day, "09:30", "10:05", 20, 500);
        MarketView v = view(day, "10:10");
        assertThat(v.facts().keySet()).doesNotContainAnyElementsOf(OPENING);
        assertThat(v.notYetAvailable()).doesNotContainAnyElementsOf(OPENING);
    }

    @Test
    void openingRangeValuesAndEm() {
        ObjectNode day = day();
        candle(day, "09:30", 6000, 6010, 5990, 6000, 6000);
        candle(day, "09:35", 6000, 6030, 5995, 6000, 6000);
        candle(day, "09:40", 6000, 6005, 5985, 6000, 6000);
        flatCandles(day, "09:45", "09:55", 6000);
        flatPoints(day, "09:30", "10:00", 20, 500);
        MarketView v = view(day, "10:05");
        assertThat(v.facts().get("openingRangeHigh")).isEqualTo(6030.0);
        assertThat(v.facts().get("openingRangeLow")).isEqualTo(5985.0);
        assertThat(v.facts().get("openingRangePts")).isEqualTo(45.0);
        double emDay = (Double) v.facts().get("emDay");
        assertThat((Double) v.facts().get("openingRangeEm")).isCloseTo(45.0 / emDay, within(1e-12));
    }

    @Test
    void openingRangeEmNeedsEmDay() {
        ObjectNode day = day();
        flatCandles(day, "09:30", "10:00", 6000);
        MarketView v = view(day, "10:05");
        assertThat(v.facts()).containsKeys("openingRangeHigh", "openingRangeLow", "openingRangePts");
        assertThat(v.facts()).doesNotContainKey("openingRangeEm");
        assertThat(v.notYetAvailable()).doesNotContain("openingRangeEm");
    }

    @Test
    void appendingLaterDataDoesNotChangeFactsAtT() {
        ObjectNode later = day();
        ObjectNode earlier = day();
        double price = 6000;
        for (LocalTime time = t("09:35"); !time.isAfter(t("11:00")); time = time.plusMinutes(5)) {
            price += (time.getMinute() % 10 == 0) ? 7 : -4;
            candle(later, time.toString(), price, price + 3, price - 3, price, price);
            if (!time.isAfter(t("10:25"))) {
                candle(earlier, time.toString(), price, price + 3, price - 3, price, price);
            }
        }
        flatPoints(later, "09:30", "11:00", 20, 500);
        flatPoints(earlier, "09:30", "10:25", 20, 500);
        assertThat(view(later, "10:30").facts()).isEqualTo(view(earlier, "10:30").facts());
        assertThat(view(later, "10:30").facts()).containsKeys("trendEfficiency30m", "openingRangeEm");
    }
}
