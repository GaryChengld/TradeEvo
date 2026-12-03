package com.tradeevo.strategies.odtespx;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.within;

import java.time.LocalTime;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

import org.junit.jupiter.api.Test;

import com.tradeevo.strategies.odtespx.DayData.Candle;

/** M008 / E018: the four module facts with the frozen candle sampling (spec section 2). */
class ModularFactsTest {

    static final double EM = 50.0;
    static final double EM10 = EM * Math.sqrt(10 / 390.0);
    static final double EM30 = EM * Math.sqrt(30 / 390.0);

    static LocalTime t(String hhmm) {
        return LocalTime.parse(hhmm);
    }

    /** Bars every 5 minutes from {@code from}; bar i opens at 6000 + i, closes at 6000 + 2i, high close + 3, low open - 3. */
    static List<Candle> bars(String from, String to, String... skip) {
        List<Candle> out = new ArrayList<>();
        int i = 0;
        for (LocalTime x = t(from); !x.isAfter(t(to)); x = x.plusMinutes(5), i++) {
            if (List.of(skip).contains(x.toString())) {
                continue;
            }
            out.add(bar(x, i));
        }
        return out;
    }

    static Candle bar(LocalTime x, int i) {
        double o = 6000 + i;
        double c = 6000 + 2 * i;
        return new Candle(x, o, Math.max(o, c) + 3, Math.min(o, c) - 3, c, c);
    }

    static Candle at(List<Candle> cs, String label) {
        return cs.stream().filter(c -> c.t().equals(t(label))).findFirst().orElseThrow();
    }

    static double maxHigh(List<Candle> cs, String from, String to) {
        return cs.stream().filter(c -> !c.t().isBefore(t(from)) && !c.t().isAfter(t(to))).mapToDouble(Candle::h).max()
                .orElseThrow();
    }

    static double minLow(List<Candle> cs, String from, String to) {
        return cs.stream().filter(c -> !c.t().isBefore(t(from)) && !c.t().isAfter(t(to))).mapToDouble(Candle::l).min()
                .orElseThrow();
    }

    @Test
    void atTenWithA0930BarTheFallbackCoversExactlyThirtyMinutes() {
        List<Candle> cs = bars("09:30", "11:00");
        Map<String, Double> f = ModularFacts.compute(cs, t("10:00"), EM);
        assertThat(f.get("move30Em")).isCloseTo((at(cs, "09:55").c() - at(cs, "09:30").o()) / EM30, within(1e-12));
        assertThat(f.get("rangeEm")).isCloseTo(
                (maxHigh(cs, "09:30", "09:55") - minLow(cs, "09:30", "09:55")) / EM30, within(1e-12));
        double imp = (at(cs, "09:55").c() - at(cs, "09:45").c()) / EM10;
        assertThat(f.get("callImpulseTowardEm")).isCloseTo(imp, within(1e-12));
        assertThat(f.get("putImpulseTowardEm")).isCloseTo(-imp, within(1e-12));
        assertThat(f).containsOnlyKeys(ModularFacts.NAMES);
    }

    @Test
    void withoutA0930BarTheOpeningFallbackUsesF0935AndTheNormalCaseStartsAt1010() {
        List<Candle> cs = bars("09:35", "11:00");
        double em25 = EM * Math.sqrt(25 / 390.0);
        assertThat(ModularFacts.compute(cs, t("10:00"), EM).get("move30Em"))
                .isCloseTo((at(cs, "09:55").c() - at(cs, "09:35").o()) / em25, within(1e-12));
        assertThat(ModularFacts.compute(cs, t("10:00"), EM).get("rangeEm"))
                .isCloseTo((maxHigh(cs, "09:35", "09:55") - minLow(cs, "09:35", "09:55")) / em25, within(1e-12));
        assertThat(ModularFacts.compute(cs, t("10:05"), EM).get("move30Em"))
                .isCloseTo((at(cs, "10:00").c() - at(cs, "09:35").o()) / EM30, within(1e-12));
        assertThat(ModularFacts.compute(cs, t("10:10"), EM).get("move30Em"))
                .isCloseTo((at(cs, "10:05").c() - at(cs, "09:35").c()) / EM30, within(1e-12));
    }

    @Test
    void anInvalid0930BarMovesFTo0935IncludingAnOpenOnlyFault() {
        List<Candle> cs = bars("09:30", "11:00");
        Candle b = at(cs, "09:30");
        Candle openZero = new Candle(b.t(), 0, b.h(), b.l(), b.c(), b.vwap());
        Candle openNaN = new Candle(b.t(), Double.NaN, b.h(), b.l(), b.c(), b.vwap());
        assertThat(DiagnosticFacts.validBar(openZero)).isTrue(); // the existing check is unchanged
        assertThat(ModularFacts.validBar(openZero)).isFalse();
        assertThat(ModularFacts.validBar(openNaN)).isFalse();
        for (Candle bad : List.of(openZero, openNaN, new Candle(b.t(), b.o(), b.l() - 1, b.l(), b.c(), b.vwap()))) {
            List<Candle> withBad = new ArrayList<>(cs);
            withBad.set(0, bad);
            double em25 = EM * Math.sqrt(25 / 390.0);
            Map<String, Double> f = ModularFacts.compute(withBad, t("10:00"), EM);
            assertThat(f.get("move30Em")).isCloseTo((at(cs, "09:55").c() - at(cs, "09:35").o()) / em25,
                    within(1e-12));
            assertThat(f.get("rangeEm")).isCloseTo(
                    (maxHigh(cs, "09:35", "09:55") - minLow(cs, "09:35", "09:55")) / em25, within(1e-12));
        }
    }

    @Test
    void anIntradayGapRemovesRangeEmForTheRestOfTheDayButNotTheOtherFacts() {
        List<Candle> cs = bars("09:30", "11:00", "09:40");
        for (String at : List.of("10:20", "10:30", "10:55")) {
            Map<String, Double> f = ModularFacts.compute(cs, t(at), EM);
            assertThat(f).doesNotContainKey("rangeEm");
            assertThat(f).containsKeys("move30Em", "callImpulseTowardEm", "putImpulseTowardEm");
        }
        assertThat(ModularFacts.compute(cs, t("10:30"), EM).get("move30Em"))
                .isCloseTo((at(cs, "10:25").c() - at(cs, "09:55").c()) / EM30, within(1e-12));
    }

    @Test
    void aMissingThirtyMinuteEndpointAfterFIsMissingNotTheFallback() {
        List<Candle> cs = bars("09:30", "11:00", "09:40");
        assertThat(ModularFacts.compute(cs, t("10:15"), EM)).doesNotContainKey("move30Em");
    }

    @Test
    void aMissingTenMinuteEndpointRemovesBothImpulseFacts() {
        List<Candle> cs = bars("09:30", "11:00", "10:15");
        Map<String, Double> f = ModularFacts.compute(cs, t("10:30"), EM);
        assertThat(f).doesNotContainKeys("callImpulseTowardEm", "putImpulseTowardEm");
        assertThat(f).containsKey("move30Em");
    }

    @Test
    void aMissingTMinus5RemovesEveryFact() {
        List<Candle> cs = bars("09:30", "11:00", "10:25");
        assertThat(ModularFacts.compute(cs, t("10:30"), EM)).isEmpty();
    }

    @Test
    void anInvalidEmDayGivesNothing() {
        List<Candle> cs = bars("09:30", "11:00");
        assertThat(ModularFacts.compute(cs, t("10:00"), null)).isEmpty();
        assertThat(ModularFacts.compute(cs, t("10:00"), 0.0)).isEmpty();
        assertThat(ModularFacts.compute(cs, t("10:00"), Double.NaN)).isEmpty();
        assertThat(ModularFacts.compute(cs, t("10:00"), -5.0)).isEmpty();
    }

    @Test
    void offGridTimesGiveNothing() {
        List<Candle> cs = bars("09:30", "11:00");
        assertThat(ModularFacts.compute(cs, LocalTime.of(10, 2, 17), EM)).isEmpty();
        assertThat(ModularFacts.compute(cs, LocalTime.of(10, 0, 30), EM)).isEmpty();
        assertThat(ModularFacts.compute(cs, t("10:02"), EM)).isEmpty();
        assertThat(ModularFacts.compute(cs, null, EM)).isEmpty();
    }

    @Test
    void beforeTheFirstBarHasEndedThereAreNoFacts() {
        List<Candle> cs = bars("09:30", "11:00");
        assertThat(ModularFacts.compute(cs, t("09:30"), EM)).isEmpty();
        Map<String, Double> f = ModularFacts.compute(cs, t("09:40"), EM);
        assertThat(f).containsKeys("rangeEm", "move30Em");
        assertThat(f).doesNotContainKeys("callImpulseTowardEm", "putImpulseTowardEm"); // T - 15 before F
    }
}
