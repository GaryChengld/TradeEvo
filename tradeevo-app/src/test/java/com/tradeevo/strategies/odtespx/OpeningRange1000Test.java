package com.tradeevo.strategies.odtespx;

import static com.tradeevo.strategies.odtespx.OdteFixtures.candle;
import static com.tradeevo.strategies.odtespx.OdteFixtures.candles;
import static com.tradeevo.strategies.odtespx.OdteFixtures.parse;
import static com.tradeevo.strategies.odtespx.OdteFixtures.t;
import static org.assertj.core.api.Assertions.assertThat;

import java.math.BigDecimal;
import java.time.LocalTime;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

import org.junit.jupiter.api.Test;

import com.fasterxml.jackson.databind.node.ObjectNode;
import com.tradeevo.strategies.odtespx.DayData.Candle;

/** M014 / E021: the fixed opening range (first bar 09:30, else 09:35; last bar 09:55; known at 10:00). */
class OpeningRange1000Test {

    static final String[] FULL_LABELS = {"09:30", "09:35", "09:40", "09:45", "09:50", "09:55"};

    /** Bars 09:30..09:55 with highs 105, 104, 103, 103, 103, 103 and lows 100, 101, 102, ...; later bars wide. */
    static ObjectNode fullDay() {
        ObjectNode day = OdteFixtures.day();
        double[][] hl = {{105, 100}, {104, 101}, {103, 102}, {103, 102}, {103, 102}, {103, 102}};
        for (int i = 0; i < FULL_LABELS.length; i++) {
            double mid = (hl[i][0] + hl[i][1]) / 2;
            candle(day, FULL_LABELS[i], mid, hl[i][0], hl[i][1], mid, mid);
        }
        for (LocalTime c = t("10:00"); !c.isAfter(t("16:00")); c = c.plusMinutes(5)) {
            candle(day, c.toString(), 100, 200, 50, 100, 100); // never part of the range
        }
        return day;
    }

    static ObjectNode without(ObjectNode day, String label) {
        ObjectNode copy = day.deepCopy();
        var cs = candles(copy);
        for (int i = cs.size() - 1; i >= 0; i--) {
            if (label.equals(cs.get(i).path("t").asText())) {
                cs.remove(i);
            }
        }
        return copy;
    }

    /** The facts at {@code t} from the candles usable at t (label <= t - 5), as MarketView supplies them. */
    static Map<String, Object> at(DayData day, String time, Object spx) {
        LocalTime tt = t(time);
        List<Candle> usable = day.candles().stream().filter(c -> !c.t().isAfter(tt.minusMinutes(5))).toList();
        return OpeningRange1000.facts(tt, usable, day.candleTimes(), spx);
    }

    @Test
    void aFullDayUsesTheSixBarsTo0955AndIsKnownAt1000() {
        Map<String, Object> f = at(parse(fullDay()), "10:00", 102.0);
        assertThat(f.get(OpeningRange1000.STATUS)).isEqualTo("COMPLETE");
        assertThat(f.get(OpeningRange1000.TYPE)).isEqualTo("FULL");
        assertThat(f.get(OpeningRange1000.HIGH)).isEqualTo(105.0);
        assertThat(f.get(OpeningRange1000.LOW)).isEqualTo(100.0);
        assertThat(f.get(OpeningRange1000.MID)).isEqualTo(new BigDecimal("102.5"));
        assertThat(f.get(OpeningRange1000.WIDTH)).isEqualTo(new BigDecimal("5.0"));
        assertThat(f).doesNotContainKey(OpeningRange1000.REASON);
    }

    @Test
    void theRangeStaysFixedForTheRestOfTheDay() {
        DayData day = parse(fullDay());
        Map<String, Object> ten = at(day, "10:00", 102.0);
        for (String time : List.of("10:05", "12:00", "15:00", "15:55")) {
            Map<String, Object> later = at(day, time, 102.0);
            for (String k : List.of(OpeningRange1000.TYPE, OpeningRange1000.HIGH, OpeningRange1000.LOW,
                    OpeningRange1000.MID, OpeningRange1000.WIDTH)) {
                assertThat(later.get(k)).as(time + " " + k).isEqualTo(ten.get(k));
            }
        }
    }

    @Test
    void withoutThe0930BarThe0935BarIsFirstAndTheShortRangeIsKnownAt1000() {
        Map<String, Object> f = at(parse(without(fullDay(), "09:30")), "10:00", 102.0);
        assertThat(f.get(OpeningRange1000.STATUS)).isEqualTo("COMPLETE");
        assertThat(f.get(OpeningRange1000.TYPE)).isEqualTo("SHORT");
        assertThat(f.get(OpeningRange1000.HIGH)).isEqualTo(104.0);
        assertThat(f.get(OpeningRange1000.LOW)).isEqualTo(101.0);
        assertThat(f.get(OpeningRange1000.MID)).isEqualTo(new BigDecimal("102.5"));
    }

    @Test
    void beforeTenTheRangeIsNotYetKnown() {
        DayData day = parse(fullDay());
        for (String time : List.of("09:35", "09:55")) {
            Map<String, Object> f = at(day, time, 102.0);
            assertThat(f.get(OpeningRange1000.STATUS)).isEqualTo("NOT_YET");
            assertThat(f).doesNotContainKeys(OpeningRange1000.MID, OpeningRange1000.SPX_VS_MID);
        }
    }

    @Test
    void aPresentButIncomplete0930BarIsInvalidWithoutFallback() {
        ObjectNode day = fullDay();
        ((ObjectNode) candles(day).get(0)).putNull("vwap"); // DayData drops the record; its time stays known
        DayData parsed = parse(day);
        assertThat(parsed.candles().getFirst().t()).isEqualTo(t("09:35"));
        assertThat(parsed.candleTimes().getFirst()).isEqualTo(t("09:30"));
        Map<String, Object> f = at(parsed, "10:00", 102.0);
        assertThat(f.get(OpeningRange1000.STATUS)).isEqualTo("UNKNOWN");
        assertThat(f.get(OpeningRange1000.REASON)).isEqualTo("INVALID_BAR");
        assertThat(f.get(OpeningRange1000.TYPE)).isEqualTo("FULL");
        assertThat(f).doesNotContainKeys(OpeningRange1000.MID, OpeningRange1000.SPX_VS_MID);
    }

    @Test
    void aPresentButInvalid0930BarIsInvalidWithoutFallback() {
        ObjectNode day = fullDay();
        ((ObjectNode) candles(day).get(0)).put("h", 99.0); // h < l
        Map<String, Object> f = at(parse(day), "10:00", 102.0);
        assertThat(f.get(OpeningRange1000.REASON)).isEqualTo("INVALID_BAR");
        assertThat(f.get(OpeningRange1000.TYPE)).isEqualTo("FULL");
    }

    @Test
    void aFirstBarAfter0935HasNoOpeningBar() {
        Map<String, Object> f = at(parse(without(without(fullDay(), "09:30"), "09:35")), "10:00", 102.0);
        assertThat(f.get(OpeningRange1000.STATUS)).isEqualTo("UNKNOWN");
        assertThat(f.get(OpeningRange1000.REASON)).isEqualTo("NO_OPENING_BAR");
        assertThat(f).doesNotContainKey(OpeningRange1000.TYPE);
    }

    @Test
    void aGapInsideTheRangeIsAMissingBar() {
        for (ObjectNode day : List.of(without(fullDay(), "09:45"), without(without(fullDay(), "09:30"), "09:55"))) {
            Map<String, Object> f = at(parse(day), "10:00", 102.0);
            assertThat(f.get(OpeningRange1000.STATUS)).isEqualTo("UNKNOWN");
            assertThat(f.get(OpeningRange1000.REASON)).isEqualTo("MISSING_BAR");
        }
    }

    @Test
    void aDuplicateLabelInsideTheRangeIsInvalid() {
        DayData day = parse(fullDay());
        List<LocalTime> times = new ArrayList<>(day.candleTimes());
        times.add(2, t("09:40"));
        LocalTime ten = t("10:00");
        List<Candle> usable = day.candles().stream().filter(c -> c.t().isBefore(ten)).toList();
        Map<String, Object> f = OpeningRange1000.facts(ten, usable, times, 102.0);
        assertThat(f.get(OpeningRange1000.REASON)).isEqualTo("INVALID_BAR");
    }

    @Test
    void aZeroWidthRangeIsUnknown() {
        ObjectNode day = OdteFixtures.day();
        OdteFixtures.flatCandles(day, "09:30", "10:30", 6000);
        Map<String, Object> f = at(parse(day), "10:00", 6000.0);
        assertThat(f.get(OpeningRange1000.STATUS)).isEqualTo("UNKNOWN");
        assertThat(f.get(OpeningRange1000.REASON)).isEqualTo("ZERO_WIDTH");
        assertThat(f).doesNotContainKeys(OpeningRange1000.MID, OpeningRange1000.SPX_VS_MID);
    }

    @Test
    void positionAndTheExactDifferenceFromMid() {
        DayData day = parse(fullDay());
        Object[][] cases = {{106.0, "ABOVE", "3.5"}, {103.0, "UPPER", "0.5"}, {102.5, "MID", "0.0"},
                {101.0, "LOWER", "-1.5"}, {99.0, "BELOW", "-3.5"}, {105.0, "UPPER", "2.5"}, {100.0, "LOWER", "-2.5"}};
        for (Object[] c : cases) {
            Map<String, Object> f = at(day, "11:00", c[0]);
            assertThat(f.get(OpeningRange1000.POSITION)).as(c[0].toString()).isEqualTo(c[1]);
            assertThat((BigDecimal) f.get(OpeningRange1000.SPX_VS_MID)).as(c[0].toString())
                    .isEqualByComparingTo(new BigDecimal((String) c[2]));
        }
    }

    @Test
    void theComparisonWithMidIsExactNotFloatingPoint() {
        // In double arithmetic (6000.06 + 6000.0) / 2 is 6000.030000000001, not 6000.03: SPX 6000.03 would read as
        // below Mid and a PUT would be blocked.
        assertThat((6000.06 + 6000.0) / 2).isNotEqualTo(6000.03);
        ObjectNode day = OdteFixtures.day();
        for (String l : FULL_LABELS) {
            candle(day, l, 6000.03, "09:30".equals(l) ? 6000.06 : 6000.03, "09:35".equals(l) ? 6000.0 : 6000.03,
                    6000.03, 6000.03);
        }
        Map<String, Object> f = at(parse(day), "10:00", 6000.03);
        assertThat(f.get(OpeningRange1000.MID)).isEqualTo(new BigDecimal("6000.03"));
        assertThat((BigDecimal) f.get(OpeningRange1000.SPX_VS_MID)).isEqualByComparingTo(BigDecimal.ZERO);
        assertThat(f.get(OpeningRange1000.POSITION)).isEqualTo("MID");
    }

    @Test
    void aMissingSpxLeavesTheRangeButNoComparison() {
        for (Object spx : new Object[] {null, Double.NaN, "6000"}) {
            Map<String, Object> f = at(parse(fullDay()), "10:00", spx);
            assertThat(f.get(OpeningRange1000.STATUS)).isEqualTo("COMPLETE");
            assertThat(f.get(OpeningRange1000.REASON)).isEqualTo("NO_SPX");
            assertThat(f).containsKey(OpeningRange1000.MID).doesNotContainKeys(OpeningRange1000.SPX_VS_MID,
                    OpeningRange1000.POSITION);
        }
    }

    @Test
    void onlyBarsUsableAtTCount() {
        // At 10:00 only bars labelled up to 09:55 are usable; a list with later bars gives the same range.
        DayData day = parse(fullDay());
        Map<String, Object> cut = at(day, "10:00", 102.0);
        Map<String, Object> all = OpeningRange1000.facts(t("10:00"), day.candles(), day.candleTimes(), 102.0);
        assertThat(all).isEqualTo(cut);
    }

    @Test
    void preOpenBarsAreIgnored() {
        ObjectNode day = OdteFixtures.day();
        candle(day, "09:25", 300, 500, 1, 300, 300);
        ObjectNode full = fullDay();
        candles(full).forEach(c -> candles(day).add(c.deepCopy()));
        Map<String, Object> f = at(parse(day), "10:00", 102.0);
        assertThat(f.get(OpeningRange1000.TYPE)).isEqualTo("FULL");
        assertThat(f.get(OpeningRange1000.HIGH)).isEqualTo(105.0);
        assertThat(f.get(OpeningRange1000.LOW)).isEqualTo(100.0);
    }
}
