package com.tradeevo.strategies.odtespx;

import static com.tradeevo.strategies.odtespx.OdteFixtures.t;
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.within;

import java.time.LocalTime;
import java.util.ArrayList;
import java.util.List;
import java.util.function.Function;

import org.junit.jupiter.api.Test;

import com.tradeevo.strategies.odtespx.DayData.Candle;

class HorizonTest {

    private static final LocalTime ENTRY = t("10:00");
    private static final LocalTime EXIT_BY = t("15:45");
    private static final LocalTime CLOSE = t("16:00");
    private static final double SPX = 6000;
    private static final double EM = 20;
    private static final double EPS = 1e-9;

    private static Candle c(String time, double h, double l, double close) {
        return new Candle(t(time), close, h, l, close, close);
    }

    private static Candle bar(LocalTime x, double h, double l, double close) {
        return new Candle(x, close, h, l, close, close);
    }

    /** Candles every 5 minutes over 10:00..15:40 (the bar labelled 10:00 starts at entry), each made by {@code f}. */
    private static List<Candle> series(Function<LocalTime, Candle> f) {
        List<Candle> out = new ArrayList<>();
        for (LocalTime x = t("10:00"); !x.isAfter(t("15:40")); x = x.plusMinutes(5)) {
            out.add(f.apply(x));
        }
        return out;
    }

    private static List<Candle> calm() {
        return series(x -> bar(x, x.equals(t("12:00")) ? 6020 : 6010, x.equals(t("12:00")) ? 5980 : 5990, 6000));
    }

    private static Horizon call(List<Candle> candles) {
        return Horizon.observe(candles, ENTRY, EXIT_BY, CLOSE, true, 6050, SPX, EM);
    }

    private static Horizon put(List<Candle> candles) {
        return Horizon.observe(candles, ENTRY, EXIT_BY, CLOSE, false, 5950, SPX, EM);
    }

    @Test
    void callWithNoBreachOverACompleteInterval() {
        Horizon h = call(calm());
        assertThat(h.horizonExpectedBars()).isEqualTo(69);
        assertThat(h.horizonObservedBars()).isEqualTo(69);
        assertThat(h.horizonComplete()).isTrue();
        assertThat(h.horizonBreached()).isFalse();
        assertThat(h.horizonMaePts()).isCloseTo(20, within(EPS));
        assertThat(h.horizonMaeEm()).isCloseTo(1.0, within(EPS));
        assertThat(h.horizonMfePts()).isCloseTo(20, within(EPS));
        assertThat(h.horizonMfeEm()).isCloseTo(1.0, within(EPS));
        assertThat(h.horizonMinDistancePts()).isCloseTo(30, within(EPS));
        assertThat(h.horizonMinDistanceEm()).isCloseTo(1.5, within(EPS));
        assertThat(h.nearShortBarCount()).isEqualTo(0);
    }

    @Test
    void putWithNoBreachUsesLowsForMaeAndHighsForMfe() {
        List<Candle> cs = series(x -> x.equals(t("12:00")) ? bar(x, 6030, 5970, 6000) : bar(x, 6010, 5990, 6000));
        Horizon h = put(cs);
        assertThat(h.horizonBreached()).isFalse();
        assertThat(h.horizonMaePts()).isCloseTo(30, within(EPS));
        assertThat(h.horizonMfePts()).isCloseTo(30, within(EPS));
        assertThat(h.horizonMinDistancePts()).isCloseTo(20, within(EPS));
        assertThat(h.horizonMinDistanceEm()).isCloseTo(1.0, within(EPS));
        assertThat(h.horizonMaeEm()).isCloseTo(1.5, within(EPS));
    }

    @Test
    void touchingTheShortStrikeExactlyIsABreach() {
        Horizon h = call(series(x -> x.equals(t("11:00")) ? bar(x, 6050, 5990, 6000) : bar(x, 6010, 5990, 6000)));
        assertThat(h.horizonBreached()).isTrue();
        assertThat(h.horizonMinDistancePts()).isCloseTo(0, within(EPS));
        Horizon p = put(series(x -> x.equals(t("11:00")) ? bar(x, 6010, 5950, 6000) : bar(x, 6010, 5990, 6000)));
        assertThat(p.horizonBreached()).isTrue();
    }

    @Test
    void breachInsideAnIncompleteIntervalIsTrue() {
        Horizon h = call(List.of(c("10:05", 6050, 5990, 6000), c("10:10", 6010, 5990, 6000)));
        assertThat(h.horizonComplete()).isFalse();
        assertThat(h.horizonObservedBars()).isEqualTo(2);
        assertThat(h.horizonBreached()).isTrue();
    }

    @Test
    void noBreachInsideAnIncompleteIntervalIsNull() {
        Horizon h = call(List.of(c("10:05", 6010, 5990, 6000), c("10:10", 6010, 5990, 6000)));
        assertThat(h.horizonComplete()).isFalse();
        assertThat(h.horizonBreached()).isNull();
        assertThat(h.horizonMaePts()).isCloseTo(10, within(EPS));
    }

    @Test
    void missingCandleBeforeEntryKeepsHorizonComplete() {
        assertThat(call(calm()).horizonComplete()).isTrue(); // nothing before 10:00
    }

    @Test
    void missingCandleAfterExitByCutoffKeepsHorizonComplete() {
        List<Candle> cs = calm(); // nothing at 15:45
        cs.add(c("15:50", 7000, 5000, 6000)); // beyond the interval, ignored
        Horizon h = call(cs);
        assertThat(h.horizonComplete()).isTrue();
        assertThat(h.horizonBreached()).isFalse();
        assertThat(h.horizonMaePts()).isCloseTo(20, within(EPS));
    }

    @Test
    void invalidBarIsNotObserved() {
        List<Candle> cs = series(x -> x.equals(t("12:00")) ? c("12:00", 1, 9999, 6000) : bar(x, 6010, 5990, 6000));
        Horizon h = call(cs);
        assertThat(h.horizonExpectedBars()).isEqualTo(69);
        assertThat(h.horizonObservedBars()).isEqualTo(68);
        assertThat(h.horizonComplete()).isFalse();
        assertThat(h.horizonBreached()).isNull();
        assertThat(h.horizonMaePts()).isCloseTo(10, within(EPS));
    }

    @Test
    void noValidCandleGivesAllPriceFieldsNull() {
        Horizon h = call(List.of());
        assertThat(h.horizonExpectedBars()).isEqualTo(69);
        assertThat(h.horizonObservedBars()).isEqualTo(0);
        assertThat(h.horizonComplete()).isFalse();
        assertThat(h.horizonBreached()).isNull();
        assertThat(h.horizonMinDistancePts()).isNull();
        assertThat(h.horizonMinDistanceEm()).isNull();
        assertThat(h.horizonMaePts()).isNull();
        assertThat(h.horizonMaeEm()).isNull();
        assertThat(h.horizonMfePts()).isNull();
        assertThat(h.horizonMfeEm()).isNull();
        assertThat(h.nearShortBarCount()).isNull();
        assertThat(h.distanceAt30mEm()).isNull();
        assertThat(h.closeDistancePts()).isNull();
        assertThat(h.closeOtm()).isNull();
    }

    @Test
    void maeAndMfeAreZeroWhenPriceNeverMovesThatWay() {
        Horizon h = call(series(x -> bar(x, 5995, 5990, 5992)));
        assertThat(h.horizonMaePts()).isCloseTo(0, within(EPS));
        assertThat(h.horizonMfePts()).isCloseTo(10, within(EPS));
        Horizon p = put(series(x -> bar(x, 6010, 6005, 6007)));
        assertThat(p.horizonMaePts()).isCloseTo(0, within(EPS));
        assertThat(p.horizonMfePts()).isCloseTo(10, within(EPS));
    }

    @Test
    void fixedHorizonUsesTheCandleFiveMinutesBeforeTheTarget() {
        Horizon both = call(List.of(c("10:20", 6020, 6020, 6020), c("10:25", 6030, 6030, 6030)));
        assertThat(both.distanceAt30mEm()).isCloseTo(1.0, within(EPS)); // (6050 - 6030) / 20
        Horizon fallback = call(List.of(c("10:20", 6020, 6020, 6020)));
        assertThat(fallback.distanceAt30mEm()).isCloseTo(1.5, within(EPS));
        Horizon none = call(List.of(c("10:15", 6020, 6020, 6020), c("10:30", 6020, 6020, 6020)));
        assertThat(none.distanceAt30mEm()).isNull();
        assertThat(both.distanceAt60mEm()).isNull();
    }

    @Test
    void fixedHorizonEqualToExitByIsMeasuredAndBeyondIsNull() {
        List<Candle> cs = List.of(c("14:55", 6020, 6020, 6020), c("15:40", 6040, 6040, 6040));
        Horizon at1345 = Horizon.observe(cs, t("13:45"), EXIT_BY, CLOSE, true, 6050, SPX, EM);
        assertThat(at1345.distanceAt120mEm()).isCloseTo(0.5, within(EPS)); // target 15:45 == exitBy, cutoff 15:40
        Horizon at1400 = Horizon.observe(cs, t("14:00"), EXIT_BY, CLOSE, true, 6050, SPX, EM);
        assertThat(at1400.distanceAt120mEm()).isNull(); // target 16:00 > exitBy
        assertThat(at1400.distanceAt60mEm()).isCloseTo(1.5, within(EPS)); // target 15:00, cutoff 14:55
    }

    @Test
    void nearShortBarCountCountsBarsWithinAQuarterEm() {
        List<Candle> cs = List.of(c("10:05", 6046, 5990, 6000), c("10:10", 6045, 5990, 6000),
                c("10:15", 6044, 5990, 6000), c("10:20", 6050, 5990, 6000), c("10:25", 6055, 5990, 6000));
        assertThat(call(cs).nearShortBarCount()).isEqualTo(4); // distances 4, 5, 6, 0, -5 against 0.25 * 20 = 5
    }

    @Test
    void closeAcceptsOnlyLabelsFromCloseMinusFiveToClose() {
        assertThat(call(List.of(c("15:55", 6040, 6040, 6040))).closeDistancePts()).isCloseTo(10, within(EPS));
        Horizon at1600 = call(List.of(c("15:55", 6040, 6040, 6040), c("16:00", 6030, 6030, 6030)));
        assertThat(at1600.closeDistancePts()).isCloseTo(20, within(EPS));
        assertThat(at1600.closeDistanceEm()).isCloseTo(1.0, within(EPS));
        assertThat(at1600.closeOtm()).isTrue();
        assertThat(call(List.of(c("15:50", 6040, 6040, 6040))).closeDistancePts()).isNull();
        assertThat(call(List.of(c("15:55", 6040, 6040, 6040), c("16:05", 6040, 6040, 6040))).closeDistancePts())
                .isNull();
        assertThat(call(List.of(c("13:00", 6040, 6040, 6040))).closeOtm()).isNull();
        Horizon atShort = call(List.of(c("16:00", 6050, 6050, 6050)));
        assertThat(atShort.closeDistancePts()).isCloseTo(0, within(EPS));
        assertThat(atShort.closeOtm()).isFalse();
        assertThat(put(List.of(c("16:00", 5960, 5960, 5960))).closeDistancePts()).isCloseTo(10, within(EPS));
    }

    @Test
    void emFieldsAreNullWhenEntryEmIsNotPositive() {
        Horizon h = Horizon.observe(calm(), ENTRY, EXIT_BY, CLOSE, true, 6050, SPX, 0);
        assertThat(h.horizonMaePts()).isNotNull();
        assertThat(h.horizonMaeEm()).isNull();
        assertThat(h.horizonMinDistanceEm()).isNull();
        assertThat(h.nearShortBarCount()).isNull();
    }

    // ---- D015 shared acceptance cases (the same cases are in scripts/test_d010_realized_volatility.py)

    private static List<Candle> fullDay() {
        List<Candle> out = new ArrayList<>();
        for (LocalTime x = t("09:30"); !x.isAfter(t("15:55")); x = x.plusMinutes(5)) {
            out.add(bar(x, 6010, 5990, 6000));
        }
        return out;
    }

    private static Horizon callAt(String entry, List<Candle> candles) {
        return Horizon.observe(candles, LocalTime.parse(entry), EXIT_BY, CLOSE, true, 6050, SPX, EM);
    }

    @Test
    void firstBarAfterEntryIsInTheHorizon() {
        Horizon h = callAt("10:00", fullDay());
        assertThat(h.horizonExpectedBars()).isEqualTo(69);
        assertThat(h.horizonObservedBars()).isEqualTo(69);
        assertThat(h.horizonComplete()).isTrue();
        assertThat(h.horizonBreached()).isFalse();
    }

    @Test
    void offGridEntryStartsAtNextGridPoint() {
        Horizon h = callAt("10:02", fullDay());
        assertThat(h.horizonExpectedBars()).isEqualTo(68);
        assertThat(h.horizonObservedBars()).isEqualTo(68);
        assertThat(h.horizonComplete()).isTrue();
        assertThat(h.horizonBreached()).isFalse();
    }

    @Test
    void missingFirstBarMakesHorizonIncomplete() {
        List<Candle> cs = fullDay();
        cs.removeIf(c -> c.t().equals(t("10:00")));
        Horizon h = callAt("10:00", cs);
        assertThat(h.horizonExpectedBars()).isEqualTo(69);
        assertThat(h.horizonObservedBars()).isEqualTo(68);
        assertThat(h.horizonComplete()).isFalse();
        assertThat(h.horizonBreached()).isNull();
    }

    @Test
    void breachOnlyInFirstBarIsABreach() {
        List<Candle> cs = fullDay();
        cs.replaceAll(c -> c.t().equals(t("10:00")) ? bar(c.t(), 6050, 5990, 6000) : c);
        Horizon h = callAt("10:00", cs);
        assertThat(h.horizonExpectedBars()).isEqualTo(69);
        assertThat(h.horizonObservedBars()).isEqualTo(69);
        assertThat(h.horizonComplete()).isTrue();
        assertThat(h.horizonBreached()).isTrue();
    }

    @Test
    void entryAtLastLabelHasOneBar() {
        Horizon h = callAt("15:40:00", fullDay());
        assertThat(h.horizonExpectedBars()).isEqualTo(1);
        assertThat(h.horizonObservedBars()).isEqualTo(1);
        assertThat(h.horizonComplete()).isTrue();
        assertThat(h.horizonBreached()).isFalse();
    }

    @Test
    void entryJustAfterLastLabelHasNoBar() {
        Horizon h = callAt("15:40:01", fullDay());
        assertThat(h.horizonExpectedBars()).isEqualTo(0);
        assertThat(h.horizonObservedBars()).isEqualTo(0);
        assertThat(h.horizonComplete()).isFalse();
        assertThat(h.horizonBreached()).isNull();
        assertThat(h.horizonMaePts()).isNull();
        assertThat(h.closeDistancePts()).isCloseTo(50, within(EPS)); // the 15:55 bar, close 6000
    }

    @Test
    void entryWithSecondsSkipsStraddlingBar() {
        Horizon h = callAt("10:00:30", fullDay());
        assertThat(h.horizonExpectedBars()).isEqualTo(68);
        assertThat(h.horizonObservedBars()).isEqualTo(68);
        assertThat(h.horizonComplete()).isTrue();
    }

    @Test
    void firstLabelRoundsUpToTheGrid() {
        assertThat(Horizon.firstLabel(LocalTime.parse("10:00"))).isEqualTo(600);
        assertThat(Horizon.firstLabel(LocalTime.parse("10:00:30"))).isEqualTo(605);
        assertThat(Horizon.firstLabel(LocalTime.parse("10:02"))).isEqualTo(605);
        assertThat(Horizon.firstLabel(LocalTime.parse("15:40:01"))).isEqualTo(945);
    }
}
