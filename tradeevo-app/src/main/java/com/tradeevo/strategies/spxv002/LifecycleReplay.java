package com.tradeevo.strategies.spxv002;

import java.time.Instant;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

import com.tradeevo.strategies.spxv001.Execution;
import com.tradeevo.strategies.spxv002.V002Inputs.*;
import com.tradeevo.strategies.spxv002.V002Session.*;

/** Independent lifecycle reconstruction from accepted projected receipts and completed windows.
 * No simulator, broker or original decision is used to generate an order in the reconstruction. */
public final class LifecycleReplay {
    public enum Status { MATCH, DIFFERENT, INCOMPLETE }
    public record Difference(String component, int index, String detail) {}
    public record Result(Status status, List<Difference> differences, List<String> limitations,
                         int reconstructedWindows, int reconstructedDecisions) {
        public Result { differences=List.copyOf(differences); limitations=List.copyOf(limitations); }
    }

    private record Window(WindowAttempt attempt, AdvanceEvidence completion) {}

    private LifecycleReplay() {}

    /** Only the closed typed journal schema is accepted. Qualification of completeness is an independent
     * prerequisite established by the caller, rather than inferred from presence of categories. */
    public static Result verify(List<V002Journal.StoredRecord> records,
                                Set<V002Journal.Requirement> complete, boolean priorFinalityEstablished) {
        var prerequisites = ReplayPrerequisites.assess(ReplayPrerequisites.Mode.B2,complete,priorFinalityEstablished);
        if (!prerequisites.notEstablished().isEmpty())
            return incomplete("Recording completeness not established: "+prerequisites.notEstablished());
        List<String> limitations = new ArrayList<>();
        limitations.add("Uses recorded R11 prior context; independent prior-session event reconstruction is outside this entry point");
        try {
            return reconstruct(decode(records),limitations);
        } catch (RuntimeException failure) {
            return incomplete("Replay evidence or reconstruction failed: "+failure.getClass().getSimpleName()+": "+failure.getMessage());
        }
    }

    static List<V002Journal.Record> decode(List<V002Journal.StoredRecord> records) {
        return decode(records,java.util.EnumSet.allOf(V002Journal.Requirement.class));
    }

    static List<V002Journal.Record> decode(List<V002Journal.StoredRecord> records,Set<V002Journal.Requirement> required) {
        List<V002Journal.Record> decoded = new ArrayList<>();
        for (int i=0;i<records.size();i++) {
            var record = records.get(i);
            if (record.ordinal()!=i+1L || record.schemaVersion()!=V002Journal.STORAGE_SCHEMA)
                throw new IllegalArgumentException("Missing ordinal or unsupported schema at "+(i+1));
            if (!required.contains(record.requirement())) continue;
            Object value = record.readCapturedEvidence();
            if (value==null || record.reconstructionStatus(value.getClass())!=V002Journal.ReconstructionStatus.STRUCTURED)
                throw new IllegalArgumentException("Incomplete typed evidence at ordinal "+record.ordinal());
            decoded.add(new V002Journal.Record(record.ordinal(),record.requirement(),record.visibleAt(),record.runtimeSequence(),
                    record.occurred(),record.providerSequence(),record.evidence(),record.inputType(),value));
        }
        return List.copyOf(decoded);
    }

    private static Result reconstruct(List<V002Journal.Record> records,List<String> limitations) {
        var identity = only(records,V002Journal.Identity.class);
        var supplement = only(records,V002Journal.SupplementIdentity.class);
        if (!RetracementDiagnostics.SOURCE_COMMIT.equals(supplement.specificationCommit())
                || !RetracementDiagnostics.SUPPLEMENT.equals(supplement.supplement()))
            return incomplete("Supplement identity differs");
        var context = only(records,SessionContext.class);
        var designation = optional(records,Designation.class);
        var spy = optional(records,HistoricalObservations.SpyArchive.class);
        var archived = values(records,HistoricalObservations.ArchiveObservation.class).stream()
                .filter(row -> row.symbol().equals("ADD") && row.row() instanceof HistoricalObservations.AddRow)
                .map(row -> (HistoricalObservations.AddRow)row.row()).toList();
        if (!values(records,Quarantine.class).isEmpty()) return incomplete("Original session is quarantined");
        List<Window> windows = completedWindows(records);
        if (windows.isEmpty()) return incomplete("No completed application windows");
        Map<Long,V002Journal.ReceiptAudit> receipts = new HashMap<>();
        for (var r : records) if (r.requirement()==V002Journal.Requirement.R2 && r.input() instanceof V002Journal.ReceiptAudit audit) {
            validateAcceptedReceipt(r,audit);
            if (receipts.putIfAbsent(audit.receipt().runtimeSequence(),audit)!=null)
                return incomplete("Duplicate accepted receipt sequence");
        }
        var journal = new V002Journal();
        Execution recorder = new Execution() {
            @Override public void submit(Execution.Order order) { /* journal records the reconstructed submission */ }
            @Override public void cancel(Execution.Order order,Instant requested) { /* journal records the actual request */ }
        };
        Evidence evidence = records.stream().filter(r -> r.input() instanceof V002Journal.Identity).findFirst().orElseThrow().evidence();
        var session = new V002Session(context,identity,evidence,designation,archived,spy,recorder,journal);
        Instant previous = null;
        List<Difference> differences = new ArrayList<>();
        int windowIndex=0;
        for (Window window : windows) {
            if (!Objects.equals(window.attempt().previousWatermark(),previous)) return incomplete("Broken watermark chain");
            List<Receipt> accepted = new ArrayList<>();
            for (Receipt attempted : window.attempt().receipts()) {
                var audit = receipts.remove(attempted.runtimeSequence());
                if (audit==null || !Objects.equals(audit.receipt().available(),attempted.available())
                        || audit.receipt().evidence()!=attempted.evidence()
                        || !Objects.deepEquals(audit.receipt().original(),attempted.original())
                        || !Objects.equals(audit.receipt().metadata(),attempted.metadata()))
                    return incomplete("No matching accepted receipt for sequence "+attempted.runtimeSequence());
                Object expectedProjection=attempted.projected() instanceof Reading reading
                        ? reading.visibleAt(attempted.available(),attempted.runtimeSequence(),attempted.evidence()) : attempted.projected();
                if (!Objects.deepEquals(expectedProjection,audit.receipt().projected()))
                    return incomplete("Accepted projection differs for sequence "+attempted.runtimeSequence());
                accepted.add(audit.receipt());
            }
            session.advanceTo(window.attempt().requestedWatermark(),accepted);
            previous = window.attempt().requestedWatermark();
            if (!Objects.equals(session.completedWatermark(),window.completion().sessionWatermark())
                    || session.state()!=window.completion().lifecycleState() || !Objects.equals(session.closure(),window.completion().closure())
                    || accepted.size()!=window.completion().journaledReceipts())
                differences.add(new Difference("application boundary",windowIndex,"Watermark, receipt count, state or closure differs"));
            windowIndex++;
        }
        if (!receipts.isEmpty()) return incomplete("Accepted receipts not assigned to completed windows");
        compare("decision snapshots",values(records,DecisionSnapshot.class),session.snapshots(),differences);
        compareDecisionEvidence(records,journal.records(),differences);
        compare("order and execution events",values(records,RecordedOrderEvent.class).stream().map(RecordedOrderEvent::event).toList(),
                values(journal.records(),RecordedOrderEvent.class).stream().map(RecordedOrderEvent::event).toList(),differences);
        compare("accounting changes",values(records,AccountingChange.class),values(journal.records(),AccountingChange.class),differences);
        compare("timer events",values(records,Timer.class),values(journal.records(),Timer.class),differences);
        compare("intermediate reconciliation",values(records,ReconciliationRecord.class).stream().map(ReconciliationRecord::boundary).toList(),
                values(journal.records(),ReconciliationRecord.class).stream().map(ReconciliationRecord::boundary).toList(),differences);
        compare("terminal accounting",values(records,TerminalAccounting.class),values(journal.records(),TerminalAccounting.class),differences);
        compare("superseded closures",values(records,TerminalSupersession.class).stream().map(TerminalSupersession::superseded).toList(),
                values(journal.records(),TerminalSupersession.class).stream().map(TerminalSupersession::superseded).toList(),differences);
        compare("fee receipts",values(records,FeeAssociation.class).stream().map(FeeAssociation::receipt).toList(),
                values(journal.records(),FeeAssociation.class).stream().map(FeeAssociation::receipt).toList(),differences);
        compare("causal lifecycle references",causalEvidence(records),causalEvidence(journal.records()),differences);
        compare("post-exit path",values(records,PostExitPath.class),values(journal.records(),PostExitPath.class),differences);
        compare("terminal closure",List.of(java.util.Optional.ofNullable(windows.getLast().completion().closure())),
                List.of(java.util.Optional.ofNullable(session.closure())),differences);
        limitations.add("Projected provider receipts are replayed; independent provider wire parsing and real-market achievability are outside this comparison");
        limitations.add("Comparison covers the supplied completed windows; run success and finality beyond their watermark require separate evidence");
        return new Result(differences.isEmpty()?Status.MATCH:Status.DIFFERENT,differences,limitations,windows.size(),session.snapshots().size());
    }

    static void compareDecisionEvidence(List<V002Journal.Record> original,List<V002Journal.Record> reconstructed,List<Difference> differences) {
        compare("decision identity",values(original,DecisionIdentity.class),values(reconstructed,DecisionIdentity.class),differences);
        compare("valuation/listing assessment",values(original,ValuationAssessment.class),values(reconstructed,ValuationAssessment.class),differences);
        compare("decision VIX windows",values(original,DecisionVixWindows.class),values(reconstructed,DecisionVixWindows.class),differences);
        compare("decision context",values(original,DecisionContextEvidence.class),values(reconstructed,DecisionContextEvidence.class),differences);
        compare("forward SPY decision",values(original,ForwardSpyDecision.class),values(reconstructed,ForwardSpyDecision.class),differences);
        compare("historical SPY decision",values(original,HistoricalSpyDecision.class),values(reconstructed,HistoricalSpyDecision.class),differences);
        compare("fixed ADD receipt links",values(original,SampleReceiptLink.class),values(reconstructed,SampleReceiptLink.class),differences);
        compare("historical archive concordance",archiveLinks(original),archiveLinks(reconstructed),differences);
        compare("recorded prior context",values(original,PriorContext.class),values(reconstructed,PriorContext.class),differences);
        compare("unresolved SPY slots",values(original,UnresolvedSpy.class),values(reconstructed,UnresolvedSpy.class),differences);
    }

    private static List<List<?>> archiveLinks(List<V002Journal.Record> records) {
        Map<Long,V002Journal.Record> byOrdinal=new HashMap<>();
        for (var record:records) byOrdinal.put(record.ordinal(),record);
        List<List<?>> result=new ArrayList<>();
        for (var link:values(records,ArchiveConcordance.class)) {
            List<Object> targets=new ArrayList<>();
            for (Long ordinal:link.archiveOrdinals()) {
                var captured=Objects.requireNonNull(byOrdinal.get(ordinal),"Missing archive record").input();
                if (!(captured instanceof HistoricalObservations.ArchiveObservation row)
                        || !row.symbol().equals(link.symbol()) || !Objects.equals(row.archiveRowOrdinal(),link.archiveRowOrdinal()))
                    throw new IllegalArgumentException("Archive concordance refers to a different row");
                targets.add(row);
            }
            result.add(fields(link.decision(),link.symbol(),link.targetSlot(),link.sourceSlot(),link.archiveRowOrdinal(),link.disposition(),
                    targets,link.modeledReceiptSequences()));
        }
        return List.copyOf(result);
    }

    /** Journal offsets can differ because replay does not re-emit provider envelopes. Resolve links to
     * their recorded semantic targets before comparing, and reject dangling or incompatible references. */
    private static List<List<?>> causalEvidence(List<V002Journal.Record> records) {
        Map<Long,V002Journal.Record> byOrdinal=new HashMap<>();
        for (var record:records) byOrdinal.put(record.ordinal(),record);
        List<List<?>> result=new ArrayList<>();
        for (var record:records) {
            Object value=record.input();
            if (value instanceof RecordedOrderEvent event) {
                var cause=event.submissionCause();
                result.add(fields("ORDER",event.event(),event.cause(),event.receiptSequences(),event.lifecycleOrdinal(),
                        cause==null?null:fields(cause.originalDecision(),cause.parentOrder(),cause.directCause(),cause.receiptSequences(),
                                cause.originalExitReason(),cause.lifecycleOrdinal(),reference(byOrdinal,cause.submissionBoundaryOrdinal()))));
            } else if (value instanceof ReconciliationRecord r) {
                if (r.journalOrdinal()!=record.ordinal()) throw new IllegalArgumentException("Reconciliation record ordinal differs");
                result.add(fields("RECONCILIATION",r.boundary(),r.decision(),r.receiptSequences(),
                        r.timerOrdinals().stream().map(o->reference(byOrdinal,o)).toList(),r.directParentOrder(),r.entryOrder(),
                        r.ordersWithFillsInResidualContracts(),reference(byOrdinal,r.previousOrderSubmissionBoundary())));
            } else if (value instanceof LifecycleIdentity r) {
                result.add(fields("LIFECYCLE",r.journalOrdinal(),r.cause(),r.appliedAt(),r.timerOrdinals().stream().map(o->reference(byOrdinal,o)).toList(),r.receiptSequences()));
            } else if (value instanceof FeeAssociation fee) {
                var first=fee.firstRecordedFill();
                result.add(fields("FEE",fee.receipt(),fee.assessedThrough(),reference(byOrdinal,fee.accountingOrdinal()),fee.accountingAt(),
                        fee.fill(),fee.disposition(),first==null?null:fields(reference(byOrdinal,first.accountingOrdinal()),first.accountingAt(),first.fill()),
                        fee.priorFeeReceiptSequences(),fee.correction(),fee.orderAccounting()));
            } else if (value instanceof TerminalFeeEvidence fee) {
                result.add(fields("TERMINAL_FEE",reference(byOrdinal,fee.terminalOrdinal()),fee.assessedThrough(),fee.fee(),fee.fill(),fee.order(),fee.correction()));
            } else if (value instanceof TerminalSupersession superseded) {
                if (superseded.journalOrdinal()!=record.ordinal()) throw new IllegalArgumentException("Supersession record ordinal differs");
                result.add(fields("SUPERSESSION",reference(byOrdinal,superseded.supersededTerminalOrdinal()),superseded.superseded(),
                        superseded.cause(),superseded.reconciliationSequence()));
            }
        }
        return List.copyOf(result);
    }

    static void validateAcceptedReceipt(V002Journal.Record record,V002Journal.ReceiptAudit audit) {
        Receipt receipt=audit.receipt();
        Object projected=receipt.projected();
        Instant occurred=projected instanceof Execution.Event event?event.occurred():null;
        Long provider=projected instanceof Execution.Event event?event.sequence():null;
        if (audit.status()==V002Journal.ProjectionStatus.REJECTED_CONTRACT || receipt.available()==null
                || !Objects.equals(record.visibleAt(),receipt.available()) || !Objects.equals(record.runtimeSequence(),receipt.runtimeSequence())
                || record.evidence()!=receipt.evidence() || !Objects.equals(record.occurred(),occurred)
                || !Objects.equals(record.providerSequence(),provider))
            throw new IllegalArgumentException("Accepted receipt metadata is incomplete or inconsistent at ordinal "+record.ordinal());
    }

    private static List<?> fields(Object... fields) { return java.util.Arrays.asList(fields); }

    private static Object reference(Map<Long,V002Journal.Record> records,Long ordinal) {
        if (ordinal==null) return null;
        var record=Objects.requireNonNull(records.get(ordinal),"Dangling journal reference "+ordinal);
        Object payload=record.input();
        if (payload instanceof Timer timer) return fields("TIMER",record.visibleAt(),timer);
        if (payload instanceof ReconciliationRecord r) return fields("RECONCILIATION",r.boundary().sequence(),r.boundary().cause(),r.boundary().disposition());
        if (payload instanceof AccountingChange accounting) return fields("ACCOUNTING",accounting.lifecycleOrdinal(),accounting.directCause());
        if (payload instanceof TerminalAccounting terminal) return fields("TERMINAL",terminal.closure(),terminal.ledger().lifecycleOrdinal());
        throw new IllegalArgumentException("Unsupported causal target "+record.inputType()+" at "+ordinal);
    }

    private static List<Window> completedWindows(List<V002Journal.Record> records) {
        List<Window> result = new ArrayList<>();
        WindowAttempt pending = null;
        for (var record : records) {
            if (record.input() instanceof WindowAttempt attempt) {
                if (pending!=null || attempt.ordinal()!=record.ordinal()) throw new IllegalArgumentException("Unpaired window attempt");
                pending=attempt;
            } else if (record.input() instanceof AdvanceEvidence completion) {
                if (pending==null || pending.ordinal()!=completion.attemptOrdinal() || !"COMPLETED".equals(completion.disposition())
                        || !Objects.equals(pending.requestedWatermark(),completion.sessionWatermark()))
                    throw new IllegalArgumentException("Incomplete or mismatched window");
                result.add(new Window(pending,completion));
                pending=null;
            }
        }
        if (pending!=null) throw new IllegalArgumentException("Uncompleted final window");
        return List.copyOf(result);
    }

    static <T> List<T> values(List<V002Journal.Record> records,Class<T> type) {
        return records.stream().map(V002Journal.Record::input).filter(type::isInstance).map(type::cast).toList();
    }
    static <T> T optional(List<V002Journal.Record> records,Class<T> type) {
        var values=values(records,type);
        if (values.size()>1) throw new IllegalArgumentException("Multiple "+type.getSimpleName()+" records");
        return values.isEmpty()?null:values.getFirst();
    }
    static <T> T only(List<V002Journal.Record> records,Class<T> type) {
        return Objects.requireNonNull(optional(records,type),"Missing "+type.getSimpleName());
    }
    static void compare(String name,List<?> expected,List<?> actual,List<Difference> differences) {
        if (expected.size()!=actual.size()) differences.add(new Difference(name,-1,"Recorded count "+expected.size()+", reconstructed "+actual.size()));
        for (int i=0;i<Math.min(expected.size(),actual.size());i++)
            if (!Objects.equals(expected.get(i),actual.get(i))) differences.add(new Difference(name,i,"Recorded and reconstructed values differ"));
    }
    private static Result incomplete(String reason) { return new Result(Status.INCOMPLETE,List.of(),List.of(reason),0,0); }
}
