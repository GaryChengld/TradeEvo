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
import com.tradeevo.strategies.spxv001.SessionInputs.BarFlag;
import com.tradeevo.strategies.spxv001.SessionInputs.Bars;
import com.tradeevo.strategies.spxv001.SessionInputs.Missing;
import com.tradeevo.strategies.spxv001.SessionInputs.Timing;
import com.tradeevo.strategies.spxv001.SessionInputs.Vix;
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
        assertThat(first.structurePcs()).isEqualTo("S2");
        assertThat(first.structureCcs()).isEqualTo("S1′");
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
            assertThat(d.structurePcs()).isEqualTo("S1");
            assertThat(d.structureCcs()).isEqualTo("S2′");
            assertThat(d.steps().get(4).status()).isEqualTo(PASS);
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
        assertThat(resolved.exit()).isNotNull();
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
        f.fill(1, "10:36:45", "1.12");
        var resolved = f.to("10:40");
        assertThat(resolved.position().credit()).isEqualByComparingTo("1.12");
        assertThat(resolved.exit()).isNotNull();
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
        assertThat(missing.steps().subList(6, 8)).allMatch(step -> step.status() == NOT_EVALUABLE);
        assertThat(missing.candidates().stream().filter(c -> c.mark() == null))
                .extracting(Valuations.Candidate::pair).containsExactly(put(5900), put(5910));
        var lost = f.to("10:35").entry();
        assertThat(lost.primary()).isEqualTo(WAIT_NO_STRUCTURE);
        assertThat(lost.steps().get(3).detail()).isEqualTo("S3");
        assertThat(lost.steps().subList(5, 8)).allMatch(step -> step.status() == NOT_EVALUABLE);
        assertThat(lost.pivots()).isEqualTo(missing.pivots());
    }

    @Test
    void e5bInvalidDirectPairPreventsFallback() {
        var f = new ExampleFixture();
        f.e1Prices();
        var complete = f.snapshots.removeLast();
        var pairs = new HashMap<>(complete.pairValues());
        pairs.put(put(5910), new Value(bd("1.08"), complete.completed(), false));
        f.snapshots.add(new Snapshot(complete.observed(), complete.completed(), Source.MODEL, pairs, Map.of(
                putLeg(5910), new Value(bd("3.10"), complete.completed(), true),
                putLeg(5900), new Value(bd("2.00"), complete.completed(), true))));
        var decision = f.to("10:30").entry();
        assertThat(decision.primary()).isEqualTo(WAIT_NO_VALUATION);
        var invalid = decision.candidates().stream().filter(c -> c.pair().equals(put(5910))).findFirst().orElseThrow();
        assertThat(invalid.mark()).isNull();
        assertThat(invalid.comparison().legDerived()).isEqualByComparingTo("1.10");
    }

    @Test
    void e9InvalidBar() {
        var f = new ExampleFixture();
        f.bars.set(9, bar(10, 5994.5, 5993, 5991, 5992.5, 30));
        var result = f.to("10:20");
        assertThat(result.after()).isEqualTo(DONE_NO_TRADE);
        assertThat(result.entry().primary()).isEqualTo(NO_TRADE_DATA_GAP);
        assertThat(result.bars().getLast().status()).isEqualTo(BarStatus.INVALID);
        assertThat(result.entry().steps().subList(3, 5)).allMatch(step -> step.status() == NOT_EVALUABLE);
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
        assertThat(d.steps().get(4).detail()).isEqualTo("Non-passing prerequisites [3]");
    }

    @Test
    void e13NoRuler() {
        var f = new ExampleFixture();
        f.vix.removeIf(p -> p.observed().isBefore(at("09:57")));
        var terminal = f.to("10:00");
        assertThat(terminal.entry().primary()).isEqualTo(NO_TRADE_NO_RULER);
        assertThat(terminal.after()).isEqualTo(DONE_NO_TRADE);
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
        var executionTime = t(triggerTime).plusMinutes(2).toString();
        f.fill(2, executionTime, fill);
        var closed = f.until(executionTime).getLast();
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
        assertThat(first.entry().steps().subList(3, 5)).allMatch(step -> step.status() == NOT_EVALUABLE);
        assertThat(f.to("10:35").bars().get(11).status()).isEqualTo(BarStatus.VALID);
    }

    @Test
    void e17aExpiryFinalityBeforeSameGridEvaluation() {
        var f = new ExampleFixture();
        f.e1Prices();
        f.to("10:30");
        f.report(1, Execution.Status.EXPIRED, "10:36");
        var next = f.to("10:35");
        assertThat(next.notes()).contains(new V001Session.Note(WAIT_ENTRY_NOT_FILLED, t("10:30")));
        assertThat(next.entry()).isNotNull();
        assertThat(next.after()).isEqualTo(SEEK);
        assertThat(next.position()).isNull();
        assertThat(f.cancels).isEmpty();
    }

    @Test
    void e17bFillAboveBand() {
        var f = new ExampleFixture();
        f.e1Prices();
        f.fill(1, "10:31:45", "1.23");
        var tick = f.to("10:35");
        assertThat(tick.after()).isEqualTo(IN_POSITION);
        assertThat(f.trace.stream().flatMap(event -> event.notes().stream()))
                .contains(new V001Session.Note(FILL_ABOVE_SELECTION_BAND, t("10:30")));
        assertThat(tick.position().credit()).isEqualByComparingTo("1.23");
        assertThat(tick.position().target()).isEqualByComparingTo("0.369");
        assertThat(tick.position().stop()).isEqualByComparingTo("2.46");
    }

    @ParameterizedTest(name = "{0}")
    @CsvSource({"E18,15:40,true", "E18b,15:35,false"})
    void e18TimeExitAndSettlement(String example, String lastMark, boolean markEligible) {
        var f = new ExampleFixture();
        f.e1Prices();
        f.fill(1, "10:31:45", "1.06");
        f.marks("10:35", lastMark, E1_PAIR, "0.80");
        if (!markEligible) {
            var previous = f.to("15:40").exit();
            assertThat(previous.mark().points()).isEqualByComparingTo("0.80");
            assertThat(previous.trigger()).isNull();
        }
        var trigger = f.to("15:45");
        assertThat(trigger.after()).isEqualTo(EXIT_PENDING);
        assertThat(trigger.exit().trigger()).isEqualTo(EXIT_TIME);
        if (markEligible) {
            assertThat(trigger.exit().mark().observed()).isEqualTo(at("15:40"));
            assertThat(trigger.exit().mark().points()).isEqualByComparingTo("0.80");
        } else {
            assertThat(trigger.exit().mark()).isNull();
        }
        f.report(2, Execution.Status.EXPIRED, "15:51");
        f.report(3, Execution.Status.EXPIRED, "15:56");
        f.report(4, Execution.Status.CANCELLED, "16:00:30");
        f.settle("16:20", "6010.00");
        var closed = f.until("16:20").getLast();
        assertThat(closed.after()).isEqualTo(CLOSED);
        assertThat(closed.closure().reason()).isEqualTo(EXIT_TIME_SETTLED);
        assertThat(closed.closure().debit()).isEqualByComparingTo("0");
        assertThat(closed.closure().gross()).isEqualByComparingTo("106");
        assertThat(closed.closure().terminalAt()).isEqualTo(at("16:20"));
    }

    @ParameterizedTest(name = "{0}")
    @CsvSource({"E16b,120,10:31:10,MISSING,LATE_BAR", "E16c,70,10:32,VALID,MISSING_DECLARATION_IGNORED"})
    void e16DistinguishesFirstDecisiveEvent(String example, int deliveryLag, String declaration,
                                          BarStatus finalStatus, BarFlag flag) {
        var f = new ExampleFixture();
        f.e1Prices();
        f.bars.set(11, bar(12, 5997.5, 6001.5, 5997, 6001, deliveryLag));
        f.bars.add(new Missing(at("10:30"), at(declaration)));
        var pending = f.to("10:30");
        assertThat(pending.entry().primary()).isEqualTo(WAIT_BAR_PENDING);
        assertThat(pending.bars().get(11).status()).isEqualTo(BarStatus.PENDING);
        var resolved = f.to("10:35");
        assertThat(resolved.bars().get(11).status()).isEqualTo(finalStatus);
        assertThat(resolved.dataExceptions()).extracting(SessionInputs.BarException::flag).contains(flag);
        if (finalStatus == BarStatus.MISSING) {
            assertThat(resolved.entry().primary()).isEqualTo(NO_TRADE_DATA_GAP);
            assertThat(resolved.after()).isEqualTo(DONE_NO_TRADE);
        }
        for (var tick : f.trace) {
            var fresh = new Bars(NORMAL, Timing.R4.barGrace());
            fresh.advance(tick.nominal().atZone(SessionInputs.EXCHANGE).toLocalTime(), tick.cutoff(), f.bars);
            assertThat(fresh.checks()).isEqualTo(tick.bars());
        }
    }

    @Test
    void e23OpeningBarFailurePrecedesMissingVixReference() {
        var f = new ExampleFixture();
        f.bars.removeFirst();
        f.bars.removeFirst();
        f.vix.removeIf(v -> v.observed().isBefore(at("09:57")));
        var tick = f.to("10:00");
        assertThat(tick.entry().steps().getFirst().reason()).isEqualTo(NO_TRADE_DATA_GAP);
        assertThat(tick.entry().primary()).isEqualTo(NO_TRADE_DATA_GAP);
        assertThat(tick.entry().steps().subList(3, 8)).allMatch(step -> step.status() == NOT_EVALUABLE);
        assertThat(tick.after()).isEqualTo(DONE_NO_TRADE);
        assertThat(tick.initPath()).isEqualTo(V001Session.InitPath.NOT_INITIALIZED);
        assertThat(tick.f()).isNull();
        assertThat(tick.bar1Status()).isEqualTo(BarStatus.MISSING);
        assertThat(tick.bar2Status()).isEqualTo(BarStatus.MISSING);
        assertThat(f.trace.stream().flatMap(grid -> grid.notes().stream()).map(V001Session.Note::reason))
                .containsOnlyOnce(OPENING_BAR_MISSING);
    }

    @ParameterizedTest(name = "{0}")
    @CsvSource({"E24,10:30:30,16.40,15.80,10:29,true", "E24b,10:30:50,15.90,15.90,10:30,false"})
    void e24VixConflictAndLatestArrival(String example, String availability, double supplied, double expected,
                                         String observation, boolean conflict) {
        var f = new ExampleFixture();
        f.e1Prices();
        f.vix.add(new Vix(supplied, at("10:30"), at(availability), true));
        var tick = f.to("10:30");
        assertThat(tick.entry().vix().value()).isEqualTo(expected);
        assertThat(tick.entry().vix().observed()).isEqualTo(at(observation));
        assertThat(tick.inputIssues().contains(new V001Session.InputIssue(VIX_OBS_CONFLICT, at("10:30"))))
                .isEqualTo(conflict);
        assertThat(tick.entry().primary()).isEqualTo(ENTER_PCS);
        assertThat(tick.entry().selected().pair()).isEqualTo(E1_PAIR);
        if (conflict) {
            near(tick.entry().sigma5(), 6.763);
            near(tick.entry().sigmaRemaining(), 54.94);
            near(tick.entry().activity().ratio(), 0.51);
            alignment(tick.entry().alignment(), 66, 1.2481, 0.7995, 23.72, 17.79, 10);
        }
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
