package com.tradeevo.strategies.spxv002;

import java.time.LocalDate;
import java.time.LocalTime;
import java.util.List;
import java.util.Map;

import com.tradeevo.strategies.spxv001.Execution;
import com.tradeevo.strategies.spxv001.SessionInputs.CalendarDay;
import com.tradeevo.strategies.spxv001.SessionInputs.Day;
import org.junit.jupiter.api.Test;

import static com.tradeevo.strategies.spxv002.V002Inputs.*;
import static com.tradeevo.strategies.spxv002.V002Session.AdvanceStage.*;
import static org.junit.jupiter.api.Assertions.*;

/** Supplemental integrity sources only. No frozen acceptance example is counted here. */
class V002IntegrityPreparationTest {
    private final CalendarDay day = new CalendarDay(LocalDate.of(2000,1,3),Day.NORMAL);
    private final SessionContext context = new SessionContext(day,LocalTime.of(16,0),null,"controlled");
    private final V002Journal.Identity identity = new V002Journal.Identity("V002","r5",V002Session.SOURCE_COMMIT,
            "controlled","controlled",Map.of(),Variant.E0_F,V002Journal.effectiveParameters());
    private final Designation designation = new Designation(null,null,null,Evidence.CONTROLLED);
    private final java.time.Instant at = day.at(LocalTime.of(9,31));

    private static final class NoOrders implements Execution {
        int submits;
        int cancels;
        @Override public void submit(Order order) { submits++; }
        @Override public void cancel(Order order,java.time.Instant requested) { cancels++; }
    }

    private V002Session create(V002Journal journal, Execution execution) {
        return new V002Session(context,identity,Evidence.CONTROLLED,designation,List.of(),null,execution,journal);
    }

    private V002Session.Receipt receipt() {
        return new V002Session.Receipt(at,1,Evidence.CONTROLLED,"controlled payload",null);
    }

    @Test void rejectedPreflightKeepsPriorWatermarkAndAllowsCleanWindow() {
        var journal = new V002Journal();
        var session = create(journal,new NoOrders());
        var prior = at.minusSeconds(1);
        session.advanceTo(prior,List.of());
        var invalid = new V002Session.Receipt(null,1,Evidence.CONTROLLED,"invalid envelope",null);
        assertThrows(IllegalArgumentException.class,() -> session.advanceTo(at,List.of(invalid)));
        assertNull(session.quarantine());
        assertEquals(prior,session.completedWatermark());
        assertEquals("invalid envelope",session.lastRejectedWindow().receipts().getFirst().original());
        session.advanceTo(at,List.of(receipt()));
        assertEquals(at,session.completedWatermark());
        assertEquals(V002Session.RunStatus.ACTIVE,session.runStatus());
    }

    private void interrupted(V002Session.AdvanceStage stage, int expectedJournaled) {
        var journal = new V002Journal();
        var execution = new NoOrders();
        var session = create(journal,execution);
        var injected = new IllegalStateException("fixture "+stage);
        session.controlledStageProbe(s -> { if (s == stage) throw injected; });
        assertSame(injected,assertThrows(IllegalStateException.class,() -> session.advanceTo(at,List.of(receipt()))));
        assertEquals(V002Session.RunStatus.TECHNICALLY_INCOMPLETE,session.runStatus());
        assertSame(injected,session.quarantineCause());
        assertEquals(stage.name(),session.quarantine().stage());
        assertNull(session.completedWatermark());
        var failure = session.lastIncompleteAdvance();
        assertEquals(expectedJournaled,failure.journaledReceipts());
        assertEquals("controlled payload",failure.attempt().receipts().getFirst().original());
        assertNotNull(failure.partialLifecycle());
        var count = journal.lastOrdinal();
        assertThrows(IllegalStateException.class,() -> session.advanceTo(at.plusSeconds(1),List.of()));
        assertEquals(count,journal.lastOrdinal());
        assertEquals(0,execution.submits);
        assertEquals(0,execution.cancels);
        assertTrue(failure.partialLifecycle().fills().isEmpty());
        assertNull(session.closure());
    }

    @Test void attemptRecordInterruption() { interrupted(ATTEMPT_RECORD,0); }
    @Test void receiptJournalInterruption() { interrupted(RECEIPT_JOURNAL,0); }
    @Test void projectionInterruption() { interrupted(PROJECTION,1); }
    @Test void forwardObservationInterruption() { interrupted(FORWARD_RECEIVE,1); }
    @Test void lifecycleBoundaryInterruption() { interrupted(LIFECYCLE,1); }
    @Test void finalReportingInterruption() { interrupted(FINAL_MARKET,1); }
    @Test void feeAssociationInterruption() { interrupted(FEE_ASSOCIATION,1); }
    @Test void censusInterruption() { interrupted(SESSION_CENSUS,1); }
    @Test void completionRecordingInterruption() { interrupted(COMPLETION_RECORD,1); }

    @Test void failureEvidenceCaptureCannotClearQuarantine() {
        var journal = new V002Journal();
        var session = create(journal,new NoOrders());
        var original = new IllegalStateException("initial failure");
        var secondary = new IllegalStateException("evidence failure");
        session.controlledStageProbe(stage -> {
            if (stage == PROJECTION) throw original;
            if (stage == FAILURE_EVIDENCE) throw secondary;
        });
        assertSame(original,assertThrows(IllegalStateException.class,() -> session.advanceTo(at,List.of(receipt()))));
        assertArrayEquals(new Throwable[]{secondary},original.getSuppressed());
        assertSame(original,session.quarantineCause());
        assertNotNull(session.lastIncompleteAdvance());
        assertThrows(IllegalStateException.class,() -> session.advanceTo(at,List.of()));
    }

    @Test void secondReceiptJournalFailureRetainsFirstPairOnly() {
        var journal = new V002Journal();
        var session = create(journal,new NoOrders());
        var next = new V002Session.Receipt(at,2,Evidence.CONTROLLED,"second",null);
        journal.controlledAppendProbe(record -> {
            if (record.requirement() == V002Journal.Requirement.R2 && Long.valueOf(2).equals(record.runtimeSequence()))
                throw new IllegalStateException("second receipt pair");
        });
        assertThrows(IllegalStateException.class,() -> session.advanceTo(at,List.of(receipt(),next)));
        var failure = session.lastIncompleteAdvance();
        assertEquals(RECEIPT_JOURNAL,failure.stage());
        assertEquals(1,failure.journaledReceipts());
        assertEquals(1L,journal.lastReceiptSequence());
        assertEquals(2,failure.attempt().receipts().size());
        assertEquals(2,journal.records().stream().filter(r -> Long.valueOf(1).equals(r.runtimeSequence())).count());
        assertEquals(0,journal.records().stream().filter(r -> Long.valueOf(2).equals(r.runtimeSequence())).count());
        assertThrows(IllegalStateException.class,() -> session.advanceTo(at,List.of(next)));
    }

    @Test void journalFailureOnQuarantineAndEvidenceStillPreventsAdvancement() {
        var journal = new V002Journal();
        var session = create(journal,new NoOrders());
        var original = new IllegalStateException("application");
        session.controlledStageProbe(stage -> { if (stage == PROJECTION) throw original; });
        journal.controlledAppendProbe(record -> {
            if (record.input() instanceof V002Session.Quarantine || record.input() instanceof V002Session.AdvanceEvidence)
                throw new IllegalStateException("recording failed");
        });
        assertSame(original,assertThrows(IllegalStateException.class,() -> session.advanceTo(at,List.of(receipt()))));
        assertEquals(2,original.getSuppressed().length);
        assertEquals(V002Session.RunStatus.TECHNICALLY_INCOMPLETE,session.runStatus());
        assertNotNull(session.lastIncompleteAdvance());
        assertThrows(IllegalStateException.class,() -> session.advanceTo(at,List.of()));
    }

    @Test void freshFixtureHasDistinctRunIdentityAndNoInheritedState() {
        var original = create(new V002Journal(),new NoOrders());
        original.controlledStageProbe(stage -> { if (stage == PROJECTION) throw new IllegalStateException("fixture"); });
        assertThrows(IllegalStateException.class,() -> original.advanceTo(at,List.of(receipt())));
        var journal = new V002Journal();
        var fresh = V002Session.freshAfterFailure(context,identity,designation,List.of(),null,new NoOrders(),journal,
                original.quarantine());
        assertNotEquals(original.runIdentity().id(),fresh.runIdentity().id());
        assertEquals(original.runIdentity().id(),fresh.runIdentity().failedRunId());
        assertNull(fresh.completedWatermark());
        assertNull(fresh.quarantine());
        assertTrue(fresh.snapshots().isEmpty());
        assertNull(fresh.closure());
        assertEquals(V002Session.RunStatus.TECHNICALLY_INCOMPLETE,original.runStatus());
    }
}
