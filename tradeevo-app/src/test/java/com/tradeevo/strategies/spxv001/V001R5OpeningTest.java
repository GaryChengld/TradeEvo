package com.tradeevo.strategies.spxv001;

import java.time.Duration;
import java.util.List;

import org.junit.jupiter.api.Test;

import com.tradeevo.market.CausalSwings.Direction;
import com.tradeevo.market.CausalSwings.Kind;
import com.tradeevo.market.CausalSwings.Pivot;
import com.tradeevo.strategies.spxv001.SessionInputs.BarFlag;
import com.tradeevo.strategies.spxv001.SessionInputs.BarStatus;
import com.tradeevo.strategies.spxv001.SessionInputs.Missing;
import com.tradeevo.strategies.spxv001.SessionInputs.Timing;
import com.tradeevo.strategies.spxv001.V001Session.Tick;

import static com.tradeevo.strategies.spxv001.EntryEvaluation.Reason.*;
import static com.tradeevo.strategies.spxv001.EntryEvaluation.Status.NOT_EVALUABLE;
import static com.tradeevo.strategies.spxv001.ExampleFixture.*;
import static com.tradeevo.strategies.spxv001.V001Session.InitPath.*;
import static org.assertj.core.api.Assertions.*;

class V001R5OpeningTest {
    @Test
    void e25aNormalInitializationKeepsTheE1Entry() {
        var f = new ExampleFixture();
        f.e1Prices();
        var opening = f.to("10:00");
        assertThat(opening.initPath()).isEqualTo(BAR1);
        assertThat(opening.f()).isEqualTo(1);
        assertThat(opening.bar1Status()).isEqualTo(BarStatus.VALID);
        assertThat(opening.bar2Status()).isEqualTo(BarStatus.VALID);
        assertThat(opening.entry().ruler().spotBar()).isEqualTo(at("09:35"));
        assertThat(opening.entry().ruler().points()).isCloseTo(60.474, within(0.001));
        assertThat(f.to("10:30").entry().primary()).isEqualTo(ENTER_PCS);
        assertThat(f.submits.getFirst().pair()).isEqualTo(E1_PAIR);
        assertThat(reasons(f)).doesNotContain(OPENING_BAR_MISSING);
    }

    @Test
    void e25bFallbackUsesTheTrueSecondBarAndExpectedPivotIndices() {
        var f = fallback();
        var opening = f.to("10:00");
        assertThat(opening.initPath()).isEqualTo(BAR2_FALLBACK);
        assertThat(opening.f()).isEqualTo(2);
        assertThat(opening.bar1Status()).isEqualTo(BarStatus.MISSING);
        assertThat(opening.bar2Status()).isEqualTo(BarStatus.VALID);
        assertThat(opening.bars().get(1).end()).isEqualTo(at("09:40"));
        assertThat(opening.bars().get(1).firstDelivery().close()).isEqualTo(5995.0);
        assertThat(opening.entry().ruler().spotBar()).isEqualTo(at("09:40"));
        assertThat(opening.entry().ruler().points()).isCloseTo(60.424, within(0.001));
        assertThat(opening.entry().ruler().reversal()).isCloseTo(9.064, within(0.001));
        assertThat(opening.entry().ruler().margin()).isCloseTo(2.266, within(0.001));
        assertThat(opening.entry().swingDirection()).isEqualTo(Direction.UP);
        assertThat(opening.entry().pivots()).containsExactly(
                pivot(Kind.HIGH, 6000.5, 2, 3, "09:40", "09:45"),
                pivot(Kind.LOW, 5985, 4, 5, "09:50", "09:55"));

        var tick = f.to("10:30");
        var entry = tick.entry();
        assertThat(tick.bars()).hasSize(12);
        assertThat(tick.cutoff()).isEqualTo(at("10:31"));
        assertThat(entry.primary()).isEqualTo(ENTER_PCS);
        assertThat(entry.pivots()).containsExactly(
                pivot(Kind.HIGH, 6000.5, 2, 3, "09:40", "09:45"),
                pivot(Kind.LOW, 5985, 4, 5, "09:50", "09:55"),
                pivot(Kind.HIGH, 6004, 7, 9, "10:05", "10:15"),
                pivot(Kind.LOW, 5991, 10, 12, "10:20", "10:30"));
        assertThat(entry.structurePcs()).isEqualTo("PASS");
        assertThat(entry.sessionRange().low()).isEqualTo(5985.0);
        assertThat(entry.sessionRange().high()).isEqualTo(6004.0);
        assertThat(entry.activity().window()).isEqualTo(11);
        assertThat(entry.activity().range().points()).isEqualTo(19.0);
        assertThat(entry.activity().ratio()).isCloseTo(0.53, within(0.005));
        assertThat(entry.sigma5()).isCloseTo(6.763, within(0.001));
        assertThat(entry.sigmaRemaining()).isCloseTo(54.94, within(0.01));
        assertThat(entry.searchBoundary()).isCloseTo(5863.64, within(0.01));
        assertThat(entry.selected().pair()).isEqualTo(E1_PAIR);
        assertThat(entry.selected().mark().points()).isEqualByComparingTo("1.06");
        assertThat(entry.alignment().midpointDistance()).isEqualTo(66.0);
        assertThat(entry.alignment().zEntry()).isCloseTo(1.2481, within(0.0001));
        assertThat(entry.alignment().zStop()).isCloseTo(0.7995, within(0.0001));
        assertThat(entry.alignment().stopMovement()).isCloseTo(23.72, within(0.01));
        assertThat(entry.alignment().limit()).isCloseTo(17.79, within(0.01));
        assertThat(entry.alignment().pivotDistance()).isEqualTo(10.0);
        assertThat(entry.alignment().sigmaOption()).isCloseTo(52.88, within(0.01));
        assertThat(entry.alignment().lambda()).isCloseTo(0.96, within(0.005));
        assertThat(f.submits.getFirst().minimumCredit()).isEqualByComparingTo("1.00");
        assertThat(f.submits.getFirst().validUntil()).isEqualTo(at("10:36"));
        assertThat(reasons(f)).containsOnlyOnce(OPENING_BAR_MISSING).doesNotContain(NO_TRADE_DATA_GAP);
    }

    @Test
    void e25cInvalidOpeningBarCannotTriggerFallback() {
        var f = new ExampleFixture();
        f.bars.set(0, bar(1, 6000, 5999, 5997, 6000, 30));
        assertGap(f.to("10:00"), BarStatus.INVALID, BarStatus.VALID);
        assertThat(reasons(f)).doesNotContain(OPENING_BAR_MISSING);
    }

    @Test
    void e25dAnInternalGapRemainsFatalAfterFallback() {
        var f = fallback();
        f.bars.set(9, new Missing(at("10:20"), at("10:20:30")));
        var tick = f.to("10:20");
        assertThat(tick.cutoff()).isEqualTo(at("10:21"));
        assertThat(tick.initPath()).isEqualTo(BAR2_FALLBACK);
        assertThat(tick.bars().get(9).status()).isEqualTo(BarStatus.MISSING);
        assertThat(tick.entry().steps().get(1).reason()).isEqualTo(NO_TRADE_DATA_GAP);
        assertThat(tick.entry().steps().subList(3, 5)).allMatch(step -> step.status() == NOT_EVALUABLE);
        assertThat(tick.after()).isEqualTo(V001Session.State.DONE_NO_TRADE);
    }

    @Test
    void e25eBothPathsUseTheSameFormulasAndTradingClocks() {
        var normal = new ExampleFixture();
        normal.e1Prices();
        var fallback = fallback();
        for (var f : List.of(normal, fallback)) {
            var tick = f.to("10:30");
            var entry = tick.entry();
            int observed = 12 - tick.f() + 1;
            double ref = tick.bars().get(tick.f() - 1).firstDelivery().close();
            double u = ref * 0.16 / Math.sqrt(252);
            assertThat(entry.ruler().points()).isEqualTo(u);
            assertThat(entry.ruler().reversal()).isEqualTo(u * 0.15);
            assertThat(entry.ruler().margin()).isEqualTo(u * 0.15 * 0.25);
            assertThat(entry.sigmaRemaining()).isEqualTo(entry.sigma5() * Math.sqrt(66));
            assertThat(entry.activity().window()).isEqualTo(observed);
            assertThat(entry.activity().expectedRange())
                    .isEqualTo(1.5958 * entry.sigma5() * Math.sqrt(observed));
            assertThat(entry.activity().ratio()).isEqualTo(19.0 / entry.activity().expectedRange());
            f.fill(1, "10:31:02", "1.06");
            f.until("16:00");
            assertThat(f.submits.stream().map(Execution.Order::submitted))
                    .containsExactly(at("10:31"), at("15:46"));
            assertThat(f.submits.stream().map(Execution.Order::validUntil))
                    .containsExactly(at("10:36"), at("15:51"));
            assertThat(reasons(f)).contains(EXIT_TIME);
        }
        assertThat(fallback.trace.stream().map(Tick::nominal).toList())
                .isEqualTo(normal.trace.stream().map(Tick::nominal).toList());
    }

    @Test
    void invalidSecondBarAndMissingFirstBarDoNotReachTheThirdBar() {
        var f = fallback();
        f.bars.set(1, bar(2, 6000, 5999, 5994, 5995, 30));
        assertGap(f.to("10:00"), BarStatus.MISSING, BarStatus.INVALID);
        assertThat(reasons(f)).containsOnlyOnce(OPENING_BAR_MISSING);
    }

    @Test
    void fallbackPathIsRecordedEvenWhenVixCannotFormTheRuler() {
        var f = fallback();
        f.vix.removeIf(v -> v.observed().isBefore(at("09:57")));
        var tick = f.to("10:00");
        assertThat(tick.f()).isEqualTo(2);
        assertThat(tick.initPath()).isEqualTo(BAR2_FALLBACK);
        assertThat(tick.entry().primary()).isEqualTo(NO_TRADE_NO_RULER);
        assertThat(tick.entry().ruler()).isNull();
    }

    @Test
    void terminalMissingAndItsOriginSurviveLateDeliveryAndCausalRecomputation() {
        var incremental = fallback();
        incremental.bars.removeFirst(); // Let the deadline establish MISSING without a declaration.
        incremental.to("10:00");
        var late = bar(1, 6100, 6101, 6099, 6100, 1590);
        incremental.bars.add(late);
        var tick = incremental.to("10:30");
        assertThat(tick.initPath()).isEqualTo(BAR2_FALLBACK);
        assertThat(tick.f()).isEqualTo(2);
        assertThat(tick.bar1Status()).isEqualTo(BarStatus.MISSING);
        assertThat(tick.entry().ruler().spotBar()).isEqualTo(at("09:40"));
        assertThat(incremental.trace.stream().flatMap(grid -> grid.dataExceptions().stream())
                .map(SessionInputs.BarException::flag)).containsOnlyOnce(BarFlag.LATE_BAR);
        var batch = fallback();
        batch.bars.removeFirst();
        batch.bars.add(late);
        batch.to("10:30");
        assertThat(incremental.trace).isEqualTo(batch.trace);
    }

    @Test
    void activityCapsAtTwelveObservedBarsAndGraceMustAllowBothOpeningSlotsToFinalize() {
        var f = fallback();
        f.snapshots.clear();
        f.bars.add(bar(13, 6001, 6002, 6000, 6001, 30));
        f.bars.add(bar(14, 6001, 6002, 6000, 6001, 30));
        assertThat(f.to("10:35").entry().activity().window()).isEqualTo(12);
        assertThat(f.to("10:40").entry().activity().window()).isEqualTo(12);
        assertThatCode(() -> new Timing(Duration.ofMinutes(1), Duration.ofMinutes(21), Duration.ofMinutes(5)))
                .doesNotThrowAnyException();
        assertThatThrownBy(() -> new Timing(Duration.ofMinutes(1), Duration.ofMinutes(21).plusNanos(1),
                Duration.ofMinutes(5))).isInstanceOf(IllegalArgumentException.class);
    }

    @Test
    void fallbackSeedsTheLowCandidateAndKeepsPreInitializationDiagnosticsCausal() {
        var f = fallback();
        f.bars.set(1, bar(2, 5995, 5997, 5990, 5995, 30));
        f.bars.set(2, bar(3, 5995, 6001, 5994, 6000, 30));
        var firstGrid = f.to("09:35");
        assertThat(firstGrid.initPath()).isEqualTo(NOT_INITIALIZED);
        assertThat(firstGrid.f()).isNull();
        assertThat(firstGrid.bar1Status()).isEqualTo(BarStatus.MISSING);
        assertThat(firstGrid.bar2Status()).isEqualTo(BarStatus.PENDING);
        var opening = f.to("10:00").entry();
        assertThat(opening.pivots().getFirst()).isEqualTo(pivot(Kind.LOW, 5990, 2, 3, "09:40", "09:45"));
    }

    private static ExampleFixture fallback() {
        var f = new ExampleFixture();
        f.bars.set(0, new Missing(at("09:35"), at("09:36")));
        f.e1Prices();
        return f;
    }

    private static Pivot pivot(Kind kind, double value, int index, int confirmation, String end, String confirmed) {
        return new Pivot(kind, value, index, at(end), confirmation, at(confirmed));
    }

    private static void assertGap(Tick tick, BarStatus first, BarStatus second) {
        assertThat(tick.initPath()).isEqualTo(NOT_INITIALIZED);
        assertThat(tick.f()).isNull();
        assertThat(tick.bar1Status()).isEqualTo(first);
        assertThat(tick.bar2Status()).isEqualTo(second);
        assertThat(tick.entry().primary()).isEqualTo(NO_TRADE_DATA_GAP);
        assertThat(tick.after()).isEqualTo(V001Session.State.DONE_NO_TRADE);
    }

    private static List<EntryEvaluation.Reason> reasons(ExampleFixture f) {
        return f.trace.stream().flatMap(tick -> tick.notes().stream()).map(V001Session.Note::reason).toList();
    }
}
