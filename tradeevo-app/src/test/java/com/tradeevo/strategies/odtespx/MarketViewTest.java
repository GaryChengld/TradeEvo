package com.tradeevo.strategies.odtespx;

import static com.tradeevo.strategies.odtespx.OdteFixtures.candle;
import static com.tradeevo.strategies.odtespx.OdteFixtures.candles;
import static com.tradeevo.strategies.odtespx.OdteFixtures.day;
import static com.tradeevo.strategies.odtespx.OdteFixtures.defaults;
import static com.tradeevo.strategies.odtespx.OdteFixtures.flatDay;
import static com.tradeevo.strategies.odtespx.OdteFixtures.history;
import static com.tradeevo.strategies.odtespx.OdteFixtures.parse;
import static com.tradeevo.strategies.odtespx.OdteFixtures.point;
import static com.tradeevo.strategies.odtespx.OdteFixtures.t;
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.within;

import java.time.LocalTime;

import org.junit.jupiter.api.Test;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ObjectNode;

class MarketViewTest {

    private static final LocalTime CLOSE = LocalTime.of(16, 0);

    private static MarketView view(ObjectNode day, String at) {
        return MarketView.at(parse(day), t(at), defaults(), CLOSE);
    }

    @Test
    void vwapIsTakenFromTheLastUsableCandleNotReweighted() {
        ObjectNode day = day();
        candles(day).addObject().put("t", "09:35").put("o", 100).put("h", 101).put("l", 99).put("c", 100)
                .put("v", 1).put("vwap", 100);
        candles(day).addObject().put("t", "09:40").put("o", 100).put("h", 101).put("l", 99).put("c", 100)
                .put("v", 3).put("vwap", 102);
        point(day, "09:40", 20.0, 100.0);
        assertThat(view(day, "09:45").facts().get("vwap")).isEqualTo(102.0);
    }

    @Test
    void candleIsUsableOnlyFiveMinutesAfterItsLabel() {
        ObjectNode day = day();
        candle(day, "10:00", 100, 100, 100, 100, 100);
        assertThat(view(day, "10:04").spx().status()).isEqualTo(Quality.MISSING);
        assertThat(view(day, "10:04").facts()).doesNotContainKey("spx");
        DataPoint spx = view(day, "10:05").spx();
        assertThat(spx.status()).isEqualTo(Quality.VALID);
        assertThat(spx.sourceTime()).isEqualTo(t("10:00"));
        assertThat(view(day, "10:05").qualityReport().get("spx")).isEqualTo(java.util.Map.of("status", "VALID", "ageMinutes", 5L));
    }

    @Test
    void staleWhenOlderThanMax() {
        ObjectNode day = flatDay();
        history(day).removeAll();
        point(day, "12:23", 20.0, 100.0);
        MarketView v = view(day, "12:34");
        assertThat(v.add().status()).isEqualTo(Quality.STALE);
        assertThat(v.qualityReport().get("add")).isEqualTo(java.util.Map.of("status", "STALE", "ageMinutes", 11L));
        assertThat(v.facts()).doesNotContainKeys("add", "vix");
        assertThat(view(day, "12:33").add().status()).isEqualTo(Quality.VALID);
        assertThat(v.requiredForEntryValid()).isFalse();
    }

    // --- E001: VIX facts come from validated points only ----------------------------------------

    private static ObjectNode spxDay() {
        ObjectNode day = day();
        OdteFixtures.flatCandles(day, "09:35", "11:00", 6000);
        return day;
    }

    @Test
    void vixOpenIsTheFirstUsablePointAfterTheOpenWithItsOwnTime() {
        // 2026-06-25: 478 at 09:35 written over the opening VIX
        ObjectNode day = spxDay();
        point(day, "09:15", 17.88, null);
        point(day, "09:35", 478.0, 498.0);
        point(day, "09:55", 18.16, 869.0);
        point(day, "10:00", 18.8, 855.0);
        java.util.Map<String, Object> f = view(day, "10:00").facts();
        assertThat(f.get("vixOpen")).isEqualTo(18.16);
        assertThat(f.get("vixOpenTime")).isEqualTo("09:55");
        assertThat((Double) f.get("vixChange")).isCloseTo(18.8 - 18.16, within(1e-9));
        double em = 6000 * 18.16 / 100 * Math.sqrt(1.0 / 252);
        assertThat((Double) f.get("emDay")).isCloseTo(em, within(1e-9));
    }

    @Test
    void aNegativeOpeningVixGivesNoVixChangeFromIt() {
        // 2026-05-29: -417 at 09:30
        ObjectNode day = spxDay();
        point(day, "09:30", -417.0, -487.0);
        point(day, "09:35", 15.7, -357.0);
        point(day, "10:00", 15.59, -300.0);
        java.util.Map<String, Object> f = view(day, "10:00").facts();
        assertThat(f.get("vixOpen")).isEqualTo(15.7);
        assertThat((Double) f.get("vixChange")).isCloseTo(15.59 - 15.7, within(1e-9));
    }

    @Test
    void withoutAUsableOpeningVixThereIsNoVixChangeOrDayMove() {
        ObjectNode day = spxDay();
        point(day, "09:30", -417.0, 1.0);
        point(day, "09:35", 478.0, 1.0);
        java.util.Map<String, Object> f = view(day, "09:40").facts();
        assertThat(f).doesNotContainKeys("vixOpen", "vixOpenTime", "vixChange", "emDay", "rallyFromLowEm");
        assertThat(view(day, "09:40").vix().status()).isEqualTo(Quality.MISSING);
    }

    @Test
    void anInRangeBadFirstPointStaysTheOpeningVix() {
        // Documented limitation: with no earlier point to compare with, 45.0 is accepted, and the later re-anchor does
        // not rewrite vixOpen. The current VIX follows the new level.
        ObjectNode day = spxDay();
        point(day, "09:30", 45.0, 1.0);
        point(day, "09:35", 18.0, 1.0);
        point(day, "09:40", 18.2, 1.0);
        MarketView v = view(day, "09:40");
        assertThat(v.facts().get("vixOpen")).isEqualTo(45.0);
        assertThat(v.facts().get("vixOpenTime")).isEqualTo("09:30");
        assertThat(v.vix().value()).isEqualTo(18.2);
    }

    @Test
    void aRejectedLatestVixUsesTheEarlierAcceptedValueWithItsOwnAge() {
        // 2026-06-23 10:25: 154 while a put was open
        ObjectNode day = spxDay();
        point(day, "10:15", 19.49, 88.0);
        point(day, "10:25", 154.0, 159.0);
        MarketView v = view(day, "10:25");
        assertThat(v.vix().status()).isEqualTo(Quality.VALID);
        assertThat(v.vix().value()).isEqualTo(19.49);
        assertThat(v.vix().sourceTime()).isEqualTo(t("10:15"));
        assertThat(v.facts().get("vix")).isEqualTo(19.49);
        assertThat(v.qualityReport().get("vix")).isEqualTo(java.util.Map.of("status", "VALID", "ageMinutes", 10L,
                "rejected", java.util.Map.of("time", "10:25", "value", 154.0, "reason", "OUT_OF_RANGE")));
        assertThat(view(day, "10:26").vix().status()).isEqualTo(Quality.STALE);
        assertThat(v.add().value()).isEqualTo(159.0);
    }

    @Test
    void anAcceptedLatestVixReportsNoRejection() {
        ObjectNode day = spxDay();
        point(day, "10:15", 154.0, 1.0);
        point(day, "10:20", 19.5, 1.0);
        assertThat(view(day, "10:20").qualityReport().get("vix"))
                .isEqualTo(java.util.Map.of("status", "VALID", "ageMinutes", 0L));
    }

    @Test
    void nonPositiveSpxIsInvalid() {
        ObjectNode day = day();
        candle(day, "10:00", 0, 0, 0, 0, 0);
        assertThat(view(day, "10:05").spx().status()).isEqualTo(Quality.INVALID);
    }

    @Test
    void pointsAfterTAreIgnored() {
        ObjectNode day = flatDay();
        ObjectNode changed = day.deepCopy();
        for (JsonNode c : candles(changed)) {
            if (c.get("t").asText().compareTo("11:25") > 0) {
                ((ObjectNode) c).put("c", 1).put("h", 9999).put("l", 1).put("vwap", 1);
            }
        }
        for (JsonNode p : history(changed)) {
            if (p.get("time").asText().compareTo("11:30") > 0) {
                ((ObjectNode) p).put("vix", 99).put("add", -9999);
            }
        }
        assertThat(view(changed, "11:30").facts()).isEqualTo(view(day, "11:30").facts());
        assertThat(view(changed, "11:30").qualityReport()).isEqualTo(view(day, "11:30").qualityReport());
    }

    @Test
    void gexAfterTIsMissing() {
        ObjectNode day = flatDay();
        ((ObjectNode) day.get("market_summary")).put("timestamp", "2026-04-02T10:30:00-04:00");
        assertThat(view(day, "10:25").walls()).isEqualTo(Quality.MISSING);
        assertThat(view(day, "10:25").facts()).doesNotContainKeys("callWall", "gammaRegime");
        assertThat(view(day, "10:30").walls()).isEqualTo(Quality.VALID);
        assertThat(view(day, "10:30").facts()).containsEntry("callWall", 6100.0).containsEntry("gammaRegime", "positive");
        ((ObjectNode) day.get("market_summary")).put("timestamp", "2026-04-01T08:00:00-04:00");
        assertThat(view(day, "15:00").walls()).isEqualTo(Quality.MISSING);
        ((ObjectNode) day.get("market_summary")).put("timestamp", "2026-04-02T12:00:00Z"); // 08:00 New York
        assertThat(view(day, "10:00").walls()).isEqualTo(Quality.VALID);
    }

    @Test
    void marketSummaryAsStringGivesMissingWalls() {
        ObjectNode day = flatDay();
        day.put("market_summary", "{\"gex_data\": {}}");
        assertThat(view(day, "11:00").walls()).isEqualTo(Quality.MISSING);
        assertThat(view(day, "11:00").spx().status()).isEqualTo(Quality.VALID);
    }

    @Test
    void exhaustionFacts() {
        ObjectNode day = day();
        candle(day, "09:35", 100, 105, 100, 104, 102);
        candle(day, "09:40", 104, 115, 104, 114, 106);
        candle(day, "09:45", 114, 130, 114, 128, 112);
        candle(day, "09:50", 128, 128, 120, 122, 114);
        candle(day, "09:55", 122, 125, 118, 120, 115);
        candle(day, "10:00", 120, 124, 117, 119, 116);
        point(day, "09:25", 30.0, null);
        point(day, "09:30", 20.0, 100.0);
        point(day, "10:05", 21.0, -50.0);
        var f = view(day, "10:05").facts();
        double em = 100 * 0.20 / Math.sqrt(252);
        assertThat(f.get("spx")).isEqualTo(119.0);
        assertThat(f.get("spxOpen")).isEqualTo(100.0);
        assertThat(f.get("dayHigh")).isEqualTo(130.0);
        assertThat(f.get("dayLow")).isEqualTo(100.0);
        assertThat(f.get("minutesSinceHigh")).isEqualTo(15.0);
        assertThat(f.get("minutesSinceLow")).isEqualTo(25.0);
        assertThat((Double) f.get("emDay")).isCloseTo(em, within(1e-9));
        assertThat((Double) f.get("rallyFromLowEm")).isCloseTo(19 / em, within(1e-9));
        assertThat((Double) f.get("dropFromHighEm")).isCloseTo(11 / em, within(1e-9));
        assertThat((Double) f.get("spxVsVwapPct")).isCloseTo((119.0 - 116) / 116 * 100, within(1e-9));
        assertThat((Double) f.get("changeFromOpenPct")).isCloseTo(19.0, within(1e-9));
        assertThat(f).doesNotContainKey("change30mPct"); // no candle at or before 09:30
        assertThat(f.get("vixOpen")).isEqualTo(20.0);
        assertThat((Double) f.get("vixChange")).isCloseTo(1.0, within(1e-9));
        assertThat(f.get("addChange30m")).isEqualTo(-150.0);
        assertThat(f.get("time")).isEqualTo("10:05");
        assertThat(f.get("minutesToClose")).isEqualTo(355.0);
        assertThat(f.get("distCallWallPts")).isEqualTo(6100.0 - 119);
    }

    @Test
    void noThirtyMinuteChangeWithoutAnEarlierObservation() {
        ObjectNode day = flatDay();
        assertThat(view(day, "09:55").facts()).doesNotContainKey("change30mPct").doesNotContainKey("addChange30m");
        assertThat(view(day, "10:10").facts()).containsKey("change30mPct").containsKey("addChange30m");
    }
}
