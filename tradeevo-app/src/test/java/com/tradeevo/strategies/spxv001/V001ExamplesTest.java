package com.tradeevo.strategies.spxv001;

import java.math.BigDecimal;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

import com.tradeevo.strategies.spxv001.EntryEvaluation.Alignment;
import com.tradeevo.strategies.spxv001.EntryEvaluation.Reason;
import com.tradeevo.strategies.spxv001.SessionInputs.CalendarDay;
import com.tradeevo.strategies.spxv001.SessionInputs.Day;
import com.tradeevo.strategies.spxv001.SessionInputs.BarStatus;
import com.tradeevo.strategies.spxv001.Valuations.Leg;
import com.tradeevo.strategies.spxv001.Valuations.Snapshot;
import com.tradeevo.strategies.spxv001.Valuations.Source;
import com.tradeevo.strategies.spxv001.Valuations.Value;
import com.tradeevo.pricing.OptionType;

import static com.tradeevo.strategies.spxv001.EntryEvaluation.Reason.*;
import static com.tradeevo.strategies.spxv001.EntryEvaluation.Status.*;
import static com.tradeevo.strategies.spxv001.ExampleFixture.*;
import static com.tradeevo.strategies.spxv001.V001Session.State.*;
import static org.assertj.core.api.Assertions.*;

class V001ExamplesTest {
    @Test
    void e1PcsEntry() {
        var f = new ExampleFixture();
        f.e1Prices();
        var first = f.to("10:00").entry();
        assertThat(first.primary()).isEqualTo(WAIT_NO_STRUCTURE);
        assertThat(first.steps().get(3).detail()).isEqualTo("S2");
        near(first.ruler().points(), 60.474);
        near(first.ruler().reversal(), 9.071);
        near(first.ruler().margin(), 2.268);
        for (String time : List.of("10:05", "10:10")) {
            var d = f.to(time).entry();
            assertThat(d.primary()).isEqualTo(WAIT_NO_STRUCTURE);
            assertThat(d.steps().get(3).detail()).isEqualTo("S2");
        }
        for (String time : List.of("10:15", "10:20", "10:25")) {
            var d = f.to(time).entry();
            assertThat(d.primary()).isEqualTo(WAIT_NO_STRUCTURE);
            assertThat(d.pcs().direction()).isEqualTo(FAIL);
            assertThat(d.ccs().margin()).isEqualTo(FAIL);
        }
        var tick = f.to("10:30");
        var d = tick.entry();
        assertThat(tick.cutoff()).isEqualTo(at("10:31"));
        assertThat(d.vix().observed()).isEqualTo(at("10:30"));
        near(d.vix().value(), 15.80);
        assertThat(d.pcs().margin()).isEqualTo(PASS);
        assertThat(d.pcs().intact()).isEqualTo(PASS);
        near(d.pcs().comparison().previous().price(), 5985);
        near(d.pcs().comparison().latest().price(), 5991);
        near(d.sigma5(), 6.763);
        near(d.activity().range().points(), 19);
        near(d.activity().expectedRange(), 37.39);
        near(d.activity().ratio(), 0.51);
        near(d.sigmaRemaining(), 54.94);
        near(d.searchBoundary(), 5863.64);
        assertThat(d.candidates()).hasSize(28);
        assertThat(d.candidates().getFirst().pair().shortStrike()).isEqualByComparingTo("5865");
        assertThat(d.candidates().getLast().pair().shortStrike()).isEqualByComparingTo("6000");
        assertThat(d.selected().pair()).isEqualTo(E1_PAIR);
        assertThat(d.selected().mark().points()).isEqualByComparingTo("1.06");
        alignment(d.alignment(), 66, 1.2481, 0.7995, 23.72, 17.79, 10);
        approximate(d.alignment().sigmaOption(), 52.88);
        approximate(d.alignment().lambda(), 0.96);
        assertThat(d.primary()).isEqualTo(ENTER_PCS);
        assertThat(d.steps()).allMatch(step -> step.status() == PASS);
        assertThat(tick.after()).isEqualTo(ENTRY_PENDING);
        assertThat(f.submits.getFirst().minimumCredit()).isEqualByComparingTo("1.00");
        f.fill(1, "10:31:45", "1.06");
        var resolved = f.to("10:35");
        assertThat(resolved.after()).isEqualTo(IN_POSITION);
        assertThat(resolved.position().credit()).isEqualByComparingTo("1.06");
        assertThat(resolved.position().target()).isEqualByComparingTo("0.318");
        assertThat(resolved.position().stop()).isEqualByComparingTo("2.12");
    }

    @Test
    void e2WaitExtendedThenEntry() {
        var f = new ExampleFixture();
        f.bars.set(11, bar(12, 5997.5, 6013, 5997, 6012, 30));
        f.bars.add(bar(13, 6012, 6012.5, 6005, 6006, 30));
        f.prices("10:30", k -> k <= 5940 ? "0.80" : switch (k) {
            case 5945 -> "0.93"; case 5950 -> "1.08"; case 5955 -> "1.25"; default -> "1.40";
        });
        f.prices("10:35", k -> k <= 5935 ? "0.80" : switch (k) {
            case 5940 -> "0.95"; case 5945 -> "1.12"; case 5950 -> "1.27"; default -> "1.40";
        });
        var extended = f.to("10:30").entry();
        assertThat(extended.primary()).isEqualTo(WAIT_EXTENDED);
        near(extended.activity().range().points(), 28);
        near(extended.activity().expectedRange(), 37.45);
        near(extended.activity().ratio(), 0.75);
        near(extended.searchBoundary(), 5874.39);
        assertThat(extended.selected().pair()).isEqualTo(put(5950));
        assertThat(extended.selected().mark().points()).isEqualByComparingTo("1.08");
        alignment(extended.alignment(), 67, 1.2372, 0.7858, 24.45, 18.34, 21);

        var d = f.to("10:35").entry();
        assertThat(d.pivots()).isEqualTo(extended.pivots());
        assertThat(d.pcs().intact()).isEqualTo(PASS);
        near(d.activity().range().points(), 28);
        near(d.activity().expectedRange(), 37.42);
        near(d.activity().ratio(), 0.75);
        near(d.searchBoundary(), 5869.57);
        assertThat(d.selected().pair()).isEqualTo(put(5945));
        assertThat(d.selected().mark().points()).isEqualByComparingTo("1.12");
        alignment(d.alignment(), 66, 1.2159, 0.7588, 24.82, 18.61, 15);
        assertThat(d.primary()).isEqualTo(ENTER_PCS);
        f.fill(1, "10:36:30", "1.12");
        assertThat(f.to("10:40").position().credit()).isEqualByComparingTo("1.12");
    }

    @Test
    void e5IncompleteValuationThenStructureLost() {
        var f = new ExampleFixture();
        f.e1Prices();
        var complete = f.snapshots.removeLast();
        var legPrices = new HashMap<Leg, Value>();
        legPrices.put(putLeg(5700), new Value(BigDecimal.ZERO, complete.completed(), true));
        legPrices.put(putLeg(5705), new Value(BigDecimal.ZERO, complete.completed(), true));
        // Construct coherent synthetic leg values that reproduce all E1 pair credits.
        for (int strike = 5710; strike <= 6300; strike += 5) {
            BigDecimal shortPrice = legPrices.get(putLeg(strike - 10)).points()
                    .add(complete.pairValues().get(put(strike)).points());
            legPrices.put(putLeg(strike), new Value(shortPrice, complete.completed(), true));
        }
        legPrices.remove(putLeg(5900));
        f.snapshots.add(new Snapshot(complete.observed(), complete.completed(), Source.MODEL, Map.of(), legPrices));
        f.bars.add(bar(13, 6001, 6001.2, 5990.5, 5999, 30));
        var missing = f.to("10:30").entry();
        assertThat(missing.primary()).isEqualTo(WAIT_NO_VALUATION);
        assertThat(missing.candidates().stream().filter(c -> c.mark() == null))
                .extracting(Valuations.Candidate::pair).containsExactly(put(5900), put(5910));
        var lost = f.to("10:35").entry();
        assertThat(lost.primary()).isEqualTo(WAIT_NO_STRUCTURE);
        assertThat(lost.steps().get(3).detail()).isEqualTo("S3");
        assertThat(lost.pivots()).isEqualTo(missing.pivots());
    }

    @Test
    void e9InvalidBar() {
        var f = new ExampleFixture();
        f.bars.set(9, bar(10, 5994.5, 5993, 5991, 5992.5, 30));
        var result = f.to("10:20");
        assertThat(result.after()).isEqualTo(DONE_NO_TRADE);
        assertThat(result.entry().primary()).isEqualTo(NO_TRADE_DATA_GAP);
        assertThat(result.bars().getLast().status()).isEqualTo(BarStatus.INVALID);
    }

    @Test
    void e12StaleVixStillEvaluatesStructure() {
        var f = new ExampleFixture();
        f.e1Prices();
        f.vix.removeIf(p -> p.observed().isAfter(at("10:18")));
        var d = f.to("10:30").entry();
        assertThat(d.primary()).isEqualTo(WAIT_VIX_STALE);
        assertThat(d.steps().get(3).status()).isEqualTo(PASS);
        assertThat(d.steps().subList(4, 8)).allMatch(step -> step.status() == NOT_EVALUABLE);
    }

    @Test
    void e13NoRuler() {
        var f = new ExampleFixture();
        f.vix.removeIf(p -> p.observed().isBefore(at("09:57")));
        assertThat(f.to("10:00").entry().primary()).isEqualTo(NO_TRADE_NO_RULER);
    }

    @ParameterizedTest(name = "E14 {3}")
    @CsvSource({"13:20,0.31,0.33,EXIT_TARGET,73", "11:15,2.15,2.30,EXIT_STOP,-124",
            "15:45,0.55,0.60,EXIT_TIME,46"})
    void e14ExitPrices(String triggerTime, String triggerMark, String fill, Reason reason, String gross) {
        var f = new ExampleFixture();
        f.e1Prices();
        f.fill(1, "10:31:45", "1.06");
        f.marks("10:35", t(triggerTime).minusMinutes(5).toString(), E1_PAIR, reason == EXIT_STOP ? "1.50" : "0.80");
        f.mark(triggerTime, E1_PAIR, triggerMark);
        var triggered = f.to(triggerTime);
        assertThat(triggered.after()).isEqualTo(EXIT_PENDING);
        assertThat(triggered.exit().trigger()).isEqualTo(reason);
        assertThat(triggered.exit().mark().points()).isEqualByComparingTo(triggerMark);
        f.fill(2, t(triggerTime).plusMinutes(2).toString(), fill);
        var closed = f.to(t(triggerTime).plusMinutes(5).toString());
        assertThat(closed.after()).isEqualTo(CLOSED);
        assertThat(closed.closure().reason()).isEqualTo(reason);
        assertThat(closed.closure().debit()).isEqualByComparingTo(fill);
        assertThat(closed.closure().gross()).isEqualByComparingTo(gross);
        assertThat(closed.closure().net()).isNull();
    }

    @Test
    void e15EarlyClose() {
        var f = new ExampleFixture(new CalendarDay(ExampleFixture.DATE, Day.EARLY_CLOSE));
        var first = f.to("09:35");
        assertThat(first.notes()).containsExactly(new V001Session.Note(NO_TRADE_EARLY_CLOSE, t("09:35")));
        assertThat(first.after()).isEqualTo(DONE_NO_TRADE);
        assertThat(f.session.nextDecision()).isNull();
    }

    @Test
    void e16PendingBarAtCutoff() {
        var f = new ExampleFixture();
        f.e1Prices();
        f.bars.set(11, bar(12, 5997.5, 6001.5, 5997, 6001, 90));
        var first = f.to("10:30");
        assertThat(first.entry().primary()).isEqualTo(WAIT_BAR_PENDING);
        assertThat(first.bars().getLast().status()).isEqualTo(BarStatus.PENDING);
        assertThat(f.to("10:35").bars().get(11).status()).isEqualTo(BarStatus.VALID);
    }

    @Test
    void e17aConfirmedCancellationThenEvaluation() {
        var f = new ExampleFixture();
        f.e1Prices();
        f.to("10:30");
        f.reports.put(1L, report(1, Execution.Status.WORKING, "10:35"));
        f.cancelReports.put(1L, report(1, Execution.Status.CANCELLED_ZERO, "10:36"));
        var next = f.to("10:35");
        assertThat(next.notes()).contains(new V001Session.Note(WAIT_ENTRY_NOT_FILLED, t("10:30")));
        assertThat(next.entry()).isNotNull();
        assertThat(next.position()).isNull();
        assertThat(f.cancels).hasSize(1);
    }

    @Test
    void e17bFillAboveBand() {
        var f = new ExampleFixture();
        f.e1Prices();
        f.fill(1, "10:31:45", "1.23");
        var tick = f.to("10:35");
        assertThat(tick.after()).isEqualTo(IN_POSITION);
        assertThat(tick.notes()).contains(new V001Session.Note(FILL_ABOVE_SELECTION_BAND, t("10:30")));
        assertThat(tick.position().credit()).isEqualByComparingTo("1.23");
        assertThat(tick.position().target()).isEqualByComparingTo("0.369");
        assertThat(tick.position().stop()).isEqualByComparingTo("2.46");
    }

    @Test
    void e18TimeExitAndSettlement() {
        var f = new ExampleFixture();
        f.e1Prices();
        f.fill(1, "10:31:45", "1.06");
        f.marks("10:35", "15:40", E1_PAIR, "0.80");
        var trigger = f.to("15:45");
        assertThat(trigger.after()).isEqualTo(EXIT_PENDING);
        assertThat(trigger.exit().trigger()).isEqualTo(EXIT_TIME);
        // E18 names no V_15:45; the 15:40 mark qualifies at the inclusive boundary of §2.5.
        assertThat(trigger.exit().mark().observed()).isEqualTo(at("15:40"));
        f.settlement = new Execution.Settlement(E1_PAIR, bd("6010.00"), at("16:00"), at("16:00:30"), null, true);
        var closed = f.to("16:00");
        assertThat(closed.after()).isEqualTo(CLOSED);
        assertThat(closed.closure().reason()).isEqualTo(EXIT_TIME_SETTLED);
        assertThat(closed.closure().debit()).isEqualByComparingTo("0");
        assertThat(closed.closure().gross()).isEqualByComparingTo("106");
    }

    private static void alignment(Alignment actual, double distance, double ze, double zs,
                                  double movement, double limit, double pivot) {
        near(actual.midpointDistance(), distance);
        approximate(actual.zEntry(), ze);
        approximate(actual.zStop(), zs);
        approximate(actual.stopMovement(), movement);
        approximate(actual.limit(), limit);
        near(actual.pivotDistance(), pivot);
    }

    private static Leg putLeg(int strike) {
        return new Leg(SERIES, OptionType.PUT, BigDecimal.valueOf(strike));
    }

    private static void near(double actual, double expected) {
        assertThat(actual).isCloseTo(expected, within(0.01));
    }

    private static void approximate(double actual, double expected) {
        assertThat(actual).isCloseTo(expected, within(0.05));
    }
}
