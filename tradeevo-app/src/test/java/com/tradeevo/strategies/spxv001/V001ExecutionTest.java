package com.tradeevo.strategies.spxv001;

import java.util.List;
import java.util.Map;

import com.tradeevo.execution.FillLedger.Fill;
import com.tradeevo.pricing.OptionType;
import com.tradeevo.strategies.spxv001.Execution.Exposure;
import com.tradeevo.strategies.spxv001.Execution.Status;
import com.tradeevo.strategies.spxv001.Valuations.Leg;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

import static com.tradeevo.strategies.spxv001.EntryEvaluation.Reason.*;
import static com.tradeevo.strategies.spxv001.ExampleFixture.*;
import static com.tradeevo.strategies.spxv001.V001Session.State.*;
import static org.assertj.core.api.Assertions.*;

class V001ExecutionTest {
    private static final Leg SHORT = new Leg(SERIES, OptionType.PUT, E1_PAIR.shortStrike());
    private static final Leg LONG = new Leg(SERIES, OptionType.PUT, E1_PAIR.longStrike());

    @ParameterizedTest(name = "{0}")
    @CsvSource({"E18c,true,EXIT_TIME,21", "E18d,false,EXIT_TIME_SETTLED,106"})
    void settlementCannotFinalizeAnUnresolvedOrder(String example, boolean filled,
                                                   EntryEvaluation.Reason outcome, String gross) {
        var f = timeExit();
        assertThat(f.submits.getLast().submitted()).isEqualTo(at("15:46"));
        assertThat(f.submits.getLast().validUntil()).isEqualTo(at("15:51"));
        f.report(2, Status.EXPIRY_NOTICE, "15:51");
        var timed = f.until("15:51").getLast();
        assertThat(timed.after()).isEqualTo(EXIT_PENDING);
        assertThat(f.cancellationTimes).containsExactly(at("15:51"));
        f.settle("16:20", "6010.00");
        var pending = f.until("16:20").getLast();
        assertThat(pending.after()).isEqualTo(EXIT_PENDING);
        assertThat(pending.closure()).isNull();
        assertThat(f.cancellationTimes).containsExactly(at("15:51"), at("16:00"));
        assertThat(f.submits).hasSize(2);
        if (filled) {
            f.fill(2, "15:50:30", "16:30", "0.85");
        } else {
            f.report(2, Status.CANCELLED, "16:30");
        }
        var closed = f.until("16:30").getLast();
        assertThat(closed.after()).isEqualTo(CLOSED);
        assertThat(closed.closure().terminalAt()).isEqualTo(at("16:30"));
        assertThat(closed.closure().settlementAvailable()).isEqualTo(at("16:20"));
        assertThat(closed.closure().reason()).isEqualTo(outcome);
        assertThat(closed.closure().gross()).isEqualByComparingTo(gross);
        assertThat(closed.closure().settlementsApplied()).hasSize(filled ? 0 : 1);
    }

    @Test
    void e21LateEntryAfterLastExitGridIsFlattenedAtEventTime() {
        var f = entryPending();
        f.fill(1, "10:31:45", "15:50", "1.06");
        var waiting = f.to("12:00");
        assertThat(waiting.after()).isEqualTo(ENTRY_PENDING);
        assertThat(waiting.notes()).contains(new V001Session.Note(WAIT_ENTRY_PENDING, t("10:30")));
        assertThat(f.cancellationTimes).containsExactly(at("10:36"));
        assertThat(f.submits).hasSize(1);
        var exception = f.until("15:50").getLast();
        assertThat(exception.after()).isEqualTo(EXCEPTION);
        assertThat(exception.notes()).extracting(V001Session.Note::reason).contains(EXECUTION_EXCEPTION, LATE_ENTRY_FILL);
        assertThat(f.submits.getLast().legs()).containsExactly(new Exposure(SHORT, 1), new Exposure(LONG, -1));
        assertThat(f.submits.getLast().submitted()).isEqualTo(at("15:50"));
        f.fill(2, "15:50:20", "0.40");
        var closed = f.until("15:50:20").getLast().closure();
        assertThat(closed.reason()).isEqualTo(EXCEPTION_FLATTENED);
        assertThat(closed.originalTrigger()).isNull();
        assertThat(closed.gross()).isEqualByComparingTo("66");
    }

    @Test
    void e21aLateEntryBeforeLastExitGridIsManagedNormally() {
        var f = entryPending();
        f.fill(1, "10:34:30", "10:37", "1.06");
        assertThat(f.to("10:35").after()).isEqualTo(ENTRY_PENDING);
        assertThat(f.cancellationTimes).containsExactly(at("10:36"));
        var fill = f.until("10:37").getLast();
        assertThat(fill.after()).isEqualTo(IN_POSITION);
        assertThat(fill.position().credit()).isEqualByComparingTo("1.06");
        assertThat(fill.notes()).extracting(V001Session.Note::reason).contains(LATE_ENTRY_FILL)
                .doesNotContain(WAIT_ENTRY_NOT_FILLED);
        assertThat(fill.exit()).isNull();
        assertThat(f.to("10:40").exit()).isNotNull();
    }

    @Test
    void e22NonAtomicFillWaitsForFinalityThenFlattensOnlyResidual() {
        var f = nonAtomicEntry();
        correct(f, 2, "10:33", "3.25");
        var closed = f.until("10:33").getLast();
        assertThat(closed.after()).isEqualTo(CLOSED);
        assertThat(closed.exposure()).isEmpty();
        assertThat(closed.closure().reason()).isEqualTo(EXCEPTION_FLATTENED);
        assertThat(closed.closure().gross()).isEqualByComparingTo("-15");
        assertThat(f.to("10:35").entry()).isNull();
        assertThat(f.submits).hasSize(2);
    }

    @Test
    void e22cCorrectiveExpiryAndRetryRunOutsideGrid() {
        var f = nonAtomicEntry();
        var grid = f.to("10:35");
        assertThat(grid.orderEvents()).isEmpty();
        assertThat(f.submits.getLast().validUntil()).isEqualTo(at("10:37:40"));
        assertThat(f.until("10:37:39")).isEmpty();
        f.until("10:37:40");
        assertThat(f.cancellationTimes).containsExactly(at("10:32:10"), at("10:37:40"));
        assertThat(f.submits).hasSize(2);
        f.report(2, Status.CANCELLED, "10:37:55");
        var retried = f.until("10:37:55").getLast();
        assertThat(retried.after()).isEqualTo(EXCEPTION);
        assertThat(f.submits.getLast().submitted()).isEqualTo(at("10:37:55"));
        assertThat(f.submits.getLast().validUntil()).isEqualTo(at("10:42:55"));
        assertThat(f.submits.getLast().legs()).containsExactly(new Exposure(SHORT, 1));
        correct(f, 3, "10:38:10", "3.30");
        var closed = f.until("10:38:10").getLast().closure();
        assertThat(closed.reason()).isEqualTo(EXCEPTION_FLATTENED);
        assertThat(closed.terminalAt()).isEqualTo(at("10:38:10"));
        assertThat(closed.gross()).isEqualByComparingTo("-20");
    }

    @Test
    void postFinalFillSupersedesSettlementAndDuplicateDoesNotChangeLedger() {
        var f = timeExit();
        f.report(2, Status.CANCELLED, "16:05");
        f.settle("16:20", "6010");
        var original = f.until("16:20").getLast().closure();
        assertThat(original.gross()).isEqualByComparingTo("106");
        var late = new Fill<>("late", 2, SHORT, 1, bd("0.85"), at("15:50"));
        f.report(2, Status.WORKING, "15:50", "16:22", List.of(late), null);
        var revised = f.until("16:22").getLast();
        assertThat(revised.superseded()).containsExactly(original);
        assertThat(revised.notes()).extracting(V001Session.Note::reason).contains(SUPERSEDED, EXECUTION_EXCEPTION);
        assertThat(revised.exposure()).isEmpty();
        assertThat(revised.closure().settledExposure()).containsExactlyEntriesOf(Map.of(LONG, 1));
        assertThat(revised.closure().reason()).isEqualTo(EXCEPTION_SETTLED);
        assertThat(revised.closure().gross()).isEqualByComparingTo("21");
        assertThat(revised.closure().settlementsApplied()).hasSize(1);
        f.report(2, Status.WORKING, "15:50", "16:23", List.of(late), null);
        var duplicate = f.until("16:23").getLast();
        assertThat(duplicate.superseded()).isEmpty();
        assertThat(duplicate.closure()).isEqualTo(revised.closure());
        assertThat(f.submits).hasSize(2);
    }

    @Test
    void occurrencePastExpirationIsAnExceptionAndCannotSubmitAtCutoff() {
        var f = entryPending();
        f.fill(1, "16:00:01", "16:02", "1.06");
        var late = f.until("16:02").getLast();
        assertThat(late.after()).isEqualTo(EXCEPTION);
        assertThat(late.closure()).isNull();
        assertThat(f.submits).hasSize(1);
        f.settle("16:20", "5935");
        var done = f.until("16:20").getLast().closure();
        assertThat(done.reason()).isEqualTo(EXCEPTION_SETTLED);
        assertThat(done.gross()).isEqualByComparingTo("-394");
    }

    @Test
    void sameInstantFillPrecedesGridAndLimitViolationDoesNotInventPolicy() {
        var f = entryPending();
        f.fill(1, "10:35", "10:36", "1.06");
        assertThat(f.to("10:35").exit()).isNotNull();
        assertThat(f.cancels).isEmpty();

        var u1 = entryPending();
        u1.fill(1, "10:32", "0.99");
        var evidence = u1.until("10:32").getLast();
        assertThat(evidence.executionBlocked()).isTrue();
        assertThat(evidence.exposure()).containsExactlyEntriesOf(Map.of(SHORT, -1, LONG, 1));
        assertThat(evidence.notes()).extracting(V001Session.Note::reason).contains(EXECUTION_CONTRACT_VIOLATION);
        u1.to("15:45");
        assertThat(u1.submits).hasSize(1);
        assertThat(u1.session.closure()).isNull();
    }

    @Test
    void wholeTimelineAndIncrementalWatermarksProduceTheSameEvidence() {
        var incremental = timeExit();
        incremental.settle("16:20", "6010");
        incremental.fill(2, "15:50:30", "16:30", "0.85");
        incremental.until("15:51");
        incremental.until("16:00");
        incremental.until("16:20");
        incremental.until("16:30");

        var whole = new ExampleFixture();
        whole.e1Prices();
        whole.marks("10:35", "15:40", E1_PAIR, "0.80");
        whole.fill(1, "10:31:45", "1.06");
        whole.settle("16:20", "6010");
        var shortFill = new Fill<>("2-short", 2L, SHORT, 1, bd("2.85"), at("15:50:30"));
        var longFill = new Fill<>("2-long", 2L, LONG, -1, bd("2.00"), at("15:50:30"));
        whole.report(2, Status.FILLED, "15:50:30", "16:30", List.of(shortFill, longFill), Map.of(SHORT, 1, LONG, 1));
        assertThat(whole.until("16:30")).isEqualTo(incremental.trace);
        assertThat(whole.submits).isEqualTo(incremental.submits);
    }

    @Test
    void completedSpreadDuringCancellationIsClosedAsOneCombination() {
        var f = entryPending();
        var shortFill = new Fill<>("entry-short", 1, SHORT, -1, bd("3.10"), at("10:32:10"));
        f.report(1, Status.WORKING, "10:32:10", "10:32:10", List.of(shortFill), null);
        f.until("10:32:10");
        var longFill = new Fill<>("entry-long", 1, LONG, 1, bd("2.04"), at("10:32:35"));
        f.report(1, Status.CANCELLED, "10:32:40", "10:32:40", List.of(longFill), Map.of(SHORT, 1, LONG, 1));
        f.until("10:32:40");
        assertThat(f.submits).hasSize(2);
        assertThat(f.submits.getLast().legs()).containsExactly(new Exposure(SHORT, 1), new Exposure(LONG, -1));
        f.fill(2, "10:33", "0.40");
        assertThat(f.until("10:33").getLast().closure().gross()).isEqualByComparingTo("66");
    }

    @Test
    void terminalNetIncludesCostsForFilledAndUnfilledOrders() {
        var f = entryPending();
        var entryShort = new Fill<>("entry-s", 1, SHORT, -1, bd("3.06"), at("10:31:45"));
        var entryLong = new Fill<>("entry-l", 1, LONG, 1, bd("2.00"), at("10:31:45"));
        f.report(1, Status.FILLED, "10:31:45", "10:31:45", List.of(entryShort, entryLong),
                Map.of(SHORT, 1, LONG, 1), bd("1.25"));
        f.marks("10:35", "15:40", E1_PAIR, "0.80");
        f.to("15:45");
        f.report(2, Status.CANCELLED, "15:51", "15:51", List.of(), Map.of(), bd("0.25"));
        f.until("15:51");
        var exitShort = new Fill<>("exit-s", 3, SHORT, 1, bd("2.55"), at("15:52"));
        var exitLong = new Fill<>("exit-l", 3, LONG, -1, bd("2.00"), at("15:52"));
        f.report(3, Status.FILLED, "15:52", "15:52", List.of(exitShort, exitLong), Map.of(SHORT, 1, LONG, 1), bd("1.50"));
        var done = f.until("15:52").getLast().closure();
        assertThat(done.gross()).isEqualByComparingTo("51");
        assertThat(done.net()).isEqualByComparingTo("48");
    }

    private static ExampleFixture entryPending() {
        var f = new ExampleFixture();
        f.e1Prices();
        assertThat(f.to("10:30").after()).isEqualTo(ENTRY_PENDING);
        return f;
    }

    private static ExampleFixture timeExit() {
        var f = entryPending();
        f.fill(1, "10:31:45", "1.06");
        f.marks("10:35", "15:40", E1_PAIR, "0.80");
        assertThat(f.to("15:45").exit().trigger()).isEqualTo(EXIT_TIME);
        return f;
    }

    private static ExampleFixture nonAtomicEntry() {
        var f = entryPending();
        var shortFill = new Fill<>("entry-short", 1, SHORT, -1, bd("3.10"), at("10:32:10"));
        f.report(1, Status.WORKING, "10:32:10", "10:32:10", List.of(shortFill), null);
        var exception = f.until("10:32:10").getLast();
        assertThat(exception.after()).isEqualTo(EXCEPTION);
        assertThat(exception.notes()).extracting(V001Session.Note::reason).contains(EXECUTION_EXCEPTION);
        assertThat(f.cancellationTimes).containsExactly(at("10:32:10"));
        assertThat(f.submits).hasSize(1);
        // The finality report repeats the already-known fill. It must not double the exposure or proceeds.
        f.report(1, Status.CANCELLED, "10:32:40", "10:32:40", List.of(shortFill), Map.of(SHORT, 1));
        var reconciled = f.until("10:32:40").getLast();
        assertThat(reconciled.exposure()).containsExactlyEntriesOf(Map.of(SHORT, -1));
        var order = f.submits.getLast();
        assertThat(order.submitted()).isEqualTo(at("10:32:40"));
        assertThat(order.action()).isEqualTo(Execution.Action.FLATTEN_RESIDUAL);
        assertThat(order.legs()).containsExactly(new Exposure(SHORT, 1));
        return f;
    }

    private static void correct(ExampleFixture f, long order, String time, String price) {
        var fill = new Fill<>("correction-" + order, order, SHORT, 1, bd(price), at(time));
        f.report(order, Status.FILLED, time, time, List.of(fill), Map.of(SHORT, 1));
    }
}
