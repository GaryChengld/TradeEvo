package com.tradeevo.strategies.spxv002;

import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalTime;
import java.time.Duration;
import java.util.ArrayList;
import java.util.EnumMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

import com.tradeevo.market.SessionRuler;
import com.tradeevo.execution.FillLedger;
import com.tradeevo.pricing.SpreadDirection;
import com.tradeevo.strategies.spxv001.EntryEvaluation.Reason;
import com.tradeevo.strategies.spxv001.Execution;
import com.tradeevo.strategies.spxv001.SessionInputs;
import com.tradeevo.strategies.spxv001.SessionInputs.*;
import com.tradeevo.strategies.spxv001.V001Session;
import com.tradeevo.strategies.spxv001.Valuations;
import com.tradeevo.strategies.spxv001.Valuations.*;
import com.tradeevo.strategies.spxv002.ForwardObservations.*;
import com.tradeevo.strategies.spxv002.PressureEvidence.SideView;
import com.tradeevo.strategies.spxv002.PressureEvidence.Volatility;
import com.tradeevo.strategies.spxv002.TradingDecisions.*;
import com.tradeevo.strategies.spxv002.V002Inputs.*;
import static com.tradeevo.strategies.spxv002.V002Inputs.*;

/** Independent V002 policy with the shared order/fill lifecycle. No operational provider is installed. */
public final class V002Session {
    public static final String VERSION = "V002";
    public static final String REVISION = "r5";
    public static final String SOURCE_COMMIT = "ceabb539e313e7a03694e6b6f98583b9df845628";
    public static final LocalTime FIRST_ENTRY = LocalTime.of(10,30);
    public static final LocalTime LAST_ENTRY = LocalTime.of(13,30);
    public static final LocalTime LATE_CHECK = LocalTime.of(15,50);
    public record SourceMetadata(String symbol, String sourceId, NativeKey nativeKey, String recordId,
                                 Instant sourceTime, Semantics semantics, Interval interval, Integer revision,
                                 String supersedes, Origin origin, ClockStatus clock, Instant producerReceipt,
                                 Instant producerCommit, Instant storedLabel, Instant observed, Instant completed,
                                 Boolean usable) {}
    public record Receipt(Instant available, long runtimeSequence, Evidence evidence, Object original, Object projected,
                          SourceMetadata metadata, V002Journal.Requirement category) {
        public Receipt(Instant available, long runtimeSequence, Evidence evidence, Object original, Object projected) {
            this(available,runtimeSequence,evidence,original,projected,null,null);
        }
        public Receipt {
            Objects.requireNonNull(evidence);
            Objects.requireNonNull(original);
            original = RecordedPayload.copy(original);
            projected = RecordedPayload.copy(projected);
        }
        @Override public Object original() {
            return RecordedPayload.copy(original);
        }
        @Override public Object projected() {
            return RecordedPayload.copy(projected);
        }
    }
    public record Timer(String name, Execution.Order order) {}
    public record FillFee(String fillId, BigDecimal dollars, Instant available, Evidence evidence) {}
    public record FeeReceipt(long runtimeSequence, FillFee fee, SourceMetadata metadata) {}
    public record DecisionId(java.time.LocalDate session, LocalTime nominal, Instant cutoff) {}
    public record EventId(Instant available, long providerSequence) {}
    public enum AdvanceStage { ATTEMPT_RECORD, RECEIPT_JOURNAL, PROJECTION, FORWARD_RECEIVE, LIFECYCLE,
                               FINAL_MARKET, FEE_ASSOCIATION, SESSION_CENSUS, COMPLETION_RECORD, FAILURE_EVIDENCE }
    public enum RunStatus { ACTIVE, TECHNICALLY_INCOMPLETE }
    public record RunIdentity(java.util.UUID id, java.util.UUID failedRunId) {}
    public record Quarantine(RunIdentity run, String stage, Instant completedWatermark,
                             String failureType, String failureMessage) {}
    public record RejectedWindow(Instant requestedWatermark, Instant completedWatermark,
                                 List<Receipt> receipts, Map<Integer,String> reasons, String reason) {
        public RejectedWindow { receipts = List.copyOf(receipts); reasons = Map.copyOf(reasons); }
    }
    public record ProjectionBoundary(long attemptOrdinal, long receiptSequence, String category,
                                     String disposition) {}
    public record ForwardBoundary(long attemptOrdinal, Instant watermark, List<Long> nativeReceiptSequences) {
        public ForwardBoundary { nativeReceiptSequences = List.copyOf(nativeReceiptSequences); }
    }
    public record WindowAttempt(long ordinal, Instant requestedWatermark, Instant previousWatermark,
                                Long previousReceiptSequence, Long earlierIncompleteAttempt, List<Receipt> receipts) {
        public WindowAttempt { receipts = List.copyOf(receipts); }
    }
    public record AdvanceEvidence(long attemptOrdinal,Instant requestedWatermark,WindowAttempt attempt,
                                  AdvanceStage stage, String disposition,
                                  int journaledReceipts, int projectionProcessedReceipts, int recognizedProjections, long lastJournalOrdinal,
                                  Long journalReceiptSequence, Long lastReceiptSequence, Instant sessionWatermark, Instant forwardWatermark,
                                  Instant lifecycleWatermark, V001Session.State lifecycleState,
                                  LocalTime nextDecision, V001Session.Closure closure, String failureType,
                                  String failureMessage,List<V001Session.StateTransition> pendingTransitions,
                                  V001Session.PartialLifecycleEvidence partialLifecycle,String partialCaptureFailure) {
        public AdvanceEvidence { pendingTransitions = List.copyOf(pendingTransitions); }
    }
    public record OrderCause(DecisionId originalDecision, Long parentOrder, V001Session.LifecycleCause directCause,
                             List<Long> receiptSequences, Reason originalExitReason, long lifecycleOrdinal) {
        public OrderCause { receiptSequences = List.copyOf(receiptSequences); }
    }
    public record RecordedOrderEvent(V001Session.OrderEvent event, V001Session.LifecycleCause cause,
                                    List<Long> receiptSequences, OrderCause submissionCause, long lifecycleOrdinal) {
        public RecordedOrderEvent { receiptSequences = List.copyOf(receiptSequences); }
    }
    public record FinalMarket(List<BarCheck> bars, List<BarException> exceptions, V001Session.Closure closure,
                              DecisionId lateDecision, ExitCheck lateExit, BarStatus lateDecisionStatus,
                              BarStatus lateFinalStatus, Double lateCounterfactualCushion) {
        public FinalMarket { bars = List.copyOf(bars); exceptions = List.copyOf(exceptions); }
    }
    public record SessionDiagnostics(Variant variant, Integer origin, Double ruler, Vix rulerVix,
                                     PriorLevels prior, Designation designation, DecisionSnapshot lastDecision,
                                     List<Notice> addNotices, List<Notice> spyNotices,
                                     Map<String,Long> lastCheckAddReceiptClassifications, long lastCheckRepeatedAddReads,
                                     Map<Vwap.Status,Long> lastCheckVwapStatuses,
                                     V001Session.State state, V001Session.Closure closure) {
        public SessionDiagnostics {
            addNotices = List.copyOf(addNotices); spyNotices = List.copyOf(spyNotices);
            lastCheckAddReceiptClassifications = Map.copyOf(lastCheckAddReceiptClassifications);
            lastCheckVwapStatuses = Map.copyOf(lastCheckVwapStatuses);
        }
    }
    public record ReceiptCount(String category, Evidence evidence, String disposition, long count) {}
    public record InputCensus(long attemptedReceiptCount,long journaledIngressCount,long recognizedJournaledIngressCount,
                              long nativeReadingReceiptCount,long completeNativeIdentityCount,
                              long unidentifiedNativeReadingReceiptCount,long archiveRecordCount,
                              Long lastCheckValidSpxBars,Long lastCheckSelectedAddSamples,
                              Long lastCheckValidSpySlots,Boolean lastCheckVixSelected) {}
    public record SessionEvidenceCensus(SessionContext context, Variant variant, Instant assessedThrough,
                                        List<ReceiptCount> receipts, DecisionId lastCheck,
                                        V001Session.State state, V001Session.Closure closure,
                                        ForwardObservations.SessionReadingAudit forwardReadingAudit,
                                        List<HistoricalObservations.ArchiveObservation> archiveRecords,InputCensus inputCensus) {
        public SessionEvidenceCensus { receipts = List.copyOf(receipts); archiveRecords = List.copyOf(archiveRecords); }
    }
    public record ExitStart(Instant at, DecisionId decision, V001Session.LifecycleCause cause,
                            V001Session.State before, V001Session.State after, Reason originalReason,
                            long lifecycleOrdinal) {}
    public record PostExitPath(ExitStart start, Instant assessedThrough, V001Session.Closure closure,
                               List<BarCheck> bars) {
        public PostExitPath { bars = List.copyOf(bars); }
    }
    public record FillLedgerLink(long accountingOrdinal, Instant accountingAt, FillLedger.Fill<Leg> fill) {}
    public record FeeAssociation(FeeReceipt receipt, Instant assessedThrough, Long accountingOrdinal,
                                 Instant accountingAt, FillLedger.Fill<Leg> fill, String disposition,
                                 FillLedgerLink firstRecordedFill, List<Long> priorFeeReceiptSequences) {
        public FeeAssociation { priorFeeReceiptSequences = List.copyOf(priorFeeReceiptSequences); }
    }
    public record ValuationAssessment(DecisionId decision, Snapshot selected, Instant conflictAt,
                                      List<Long> visibleValuationReceiptSequences,
                                      List<Long> visibleListingReceiptSequences) {
        public ValuationAssessment {
            visibleValuationReceiptSequences = List.copyOf(visibleValuationReceiptSequences);
            visibleListingReceiptSequences = List.copyOf(visibleListingReceiptSequences);
        }
    }
    public record TerminalAccounting(V001Session.Closure closure, AccountingChange ledger) {}
    public record DecisionIdentity(DecisionId id, DecisionSnapshot snapshot) {}
    public record SampleReceiptLink(int targetSlot, Integer sourceSlot, Sample sample,
                                    Instant sourceCutoff, Instant decisionCutoff, List<Long> receivedRecords,
                                    List<Long> memberHistoryAtSourceCutoff, List<Long> laterMemberEvidence) {
        public SampleReceiptLink {
            receivedRecords = List.copyOf(receivedRecords);
            memberHistoryAtSourceCutoff = List.copyOf(memberHistoryAtSourceCutoff);
            laterMemberEvidence = List.copyOf(laterMemberEvidence);
        }
    }
    public record LifecycleIdentity(long journalOrdinal, V001Session.LifecycleCause cause,
                                    Instant appliedAt, List<Long> timerOrdinals, List<Long> receiptSequences) {
        public LifecycleIdentity { timerOrdinals = List.copyOf(timerOrdinals); receiptSequences = List.copyOf(receiptSequences); }
    }
    public record PriorContext(SessionContext session, PriorLevels levels) {}
    public record UnresolvedSpy(List<Integer> slots) { public UnresolvedSpy { slots = List.copyOf(slots); } }
    public record SampleTiming(int targetSlot, Integer sourceSlot, Duration targetEndMinusObservation,
                               Duration observationMinusSourceStart) {}
    public record SpyTiming(int slot, Duration decisiveLag, Boolean recoveredAfterTenMinutes) {}
    public record AddDiagnostics(BigDecimal observedLow, BigDecimal observedHigh,
                                 List<HistoricalObservations.AddRowAudit> modeledRows) {
        public AddDiagnostics { modeledRows = List.copyOf(modeledRows); }
    }
    public record PositionDiagnostics(BigDecimal openingCredit, BigDecimal baseHarvestNumerator,
                                      Integer baseHarvestDenominator, BigDecimal feePoints,
                                      Double vixRatioToEntry, Double logVixRatioToEntry,
                                      Boolean entryVixRiseAtLeastThreshold,
                                      Boolean beyondStoredLine, Boolean building, Boolean hotTape,
                                      int consecutiveTerminalNonvalid, Volatility volatilityState,
                                      Boolean priorCheckBeyondStoredLine, RetracementDiagnostics.Value retracement) {}
    public record MarketDiagnostics(String openingPath, Double referenceSpot, Integer activityWindow,
                                    PressureEvidence.Extreme sessionLow, PressureEvidence.Extreme sessionHigh,
                                    List<SampleTiming> sampleTimings, List<SpyTiming> spyTimings,
                                    List<PressureEvidence.VixConflict> vixConflicts, List<BarException> barExceptions,
                                    AddDiagnostics addDiagnostics) {
        public MarketDiagnostics {
            sampleTimings = List.copyOf(sampleTimings); spyTimings = List.copyOf(spyTimings);
            vixConflicts = List.copyOf(vixConflicts); barExceptions = List.copyOf(barExceptions);
        }
    }
    public record DecisionSnapshot(LocalTime nominal, Instant cutoff, Integer origin, Double ruler, Vix rulerVix,
                                   Double activity, List<BarCheck> bars, Vix currentVix, AddView add,
                                   List<SpySlot> spy, List<Notice> spyNotices, List<Vwap.Value> vwap, PriorLevels prior,
                                   Map<SpreadDirection, SideView> sides, Entry entry, ExitCheck exit,
                                   EntryReference storedEntry, String reason, V001Session.State lifecycleState,
                                   MarketDiagnostics diagnostics, PositionDiagnostics positionDiagnostics) {
        public DecisionSnapshot {
            bars = List.copyOf(bars);
            spy = List.copyOf(spy);
            spyNotices = List.copyOf(spyNotices);
            vwap = List.copyOf(vwap);
            sides = Map.copyOf(sides);
        }
    }
    public record AccountingChange(String clock, V001Session.State before, V001Session.State after,
                                   V001Session.Position position, Map<Leg,Integer> exposure,
                                   V001Session.Closure closure, EntryReference entry, boolean allowanceUsed,
                                   List<V001Session.Note> causes, Map<String, FillLedger.Fill<Leg>> fills,
                                   BigDecimal signedProceeds, V001Session.LifecycleCause directCause,
                                   List<Long> receiptSequences, List<V001Session.OrderAccounting> orders,
                                   List<FeeReceipt> feeReceipts, List<V001Session.Closure> superseded,
                                   Reason originalExitReason, long lifecycleOrdinal,List<V001Session.StateTransition> transitions) {
        public AccountingChange {
            exposure = Map.copyOf(exposure);
            causes = List.copyOf(causes);
            fills = Map.copyOf(fills);
            receiptSequences = List.copyOf(receiptSequences);
            orders = List.copyOf(orders);
            feeReceipts = List.copyOf(feeReceipts);
            superseded = List.copyOf(superseded);
            transitions = List.copyOf(transitions);
        }
    }

    private final SessionContext context;
    private final Variant variant;
    private final Evidence evidence;
    private final java.util.function.UnaryOperator<RetracementDiagnostics.Value> diagnosticTestProjection;
    private final V002Journal journal;
    private final V001Session lifecycle;
    private final ForwardObservations forward;
    private final Designation designation;
    private final List<HistoricalObservations.AddRow> archivedAdd;
    private final HistoricalObservations.SpyArchive archivedSpy;
    private final List<BarEvent> bars = new ArrayList<>();
    private final List<Vix> vix = new ArrayList<>();
    private final List<Listing> listings = new ArrayList<>();
    private final List<Snapshot> valuations = new ArrayList<>();
    private final List<DecisionSnapshot> snapshots = new ArrayList<>();
    private final Map<EventId,List<Long>> eventReceipts = new LinkedHashMap<>();
    private final List<FeeReceipt> feeReceipts = new ArrayList<>();
    private final Map<String,FillLedgerLink> firstRecordedFills = new LinkedHashMap<>();
    private final java.util.Set<Long> matchedFees = new java.util.HashSet<>();
    private final java.util.Set<Long> assessedFees = new java.util.HashSet<>();
    private final List<Receipt> acceptedReceipts = new ArrayList<>();
    private Instant watermark;
    private Long lastRuntimeSequence;
    private boolean finalMarketRecorded;
    private boolean censusRecorded;
    private AccountingChange lastAccounting;
    private Long lastAccountingOrdinal;
    private Instant lastAccountingAt;
    private ExitStart lifecycleExitStart;
    private List<BarCheck> finalizedMarketPath = List.of();
    private V001Session.Closure lastReportedPathClosure;
    private boolean exitPathRecorded;
    private AdvanceEvidence lastIncompleteAdvance;
    private final RunIdentity runIdentity;
    private Quarantine quarantine;
    private Throwable quarantineCause;
    private RejectedWindow lastRejectedWindow;
    private java.util.function.Consumer<AdvanceStage> controlledStageProbe;

    /** Only controlled fixtures can install a fault probe. Never used by trading rules. */
    void controlledStageProbe(java.util.function.Consumer<AdvanceStage> probe) {
        if (evidence != Evidence.CONTROLLED) throw new IllegalStateException("Controlled evidence required");
        controlledStageProbe = probe;
    }
    private void probe(AdvanceStage stage) {
        if (controlledStageProbe != null) controlledStageProbe.accept(stage);
    }
    public RunIdentity runIdentity() { return runIdentity; }
    public RunStatus runStatus() { return quarantineCause == null ? RunStatus.ACTIVE : RunStatus.TECHNICALLY_INCOMPLETE; }
    public Quarantine quarantine() { return quarantine; }
    public Throwable quarantineCause() { return quarantineCause; }
    public RejectedWindow lastRejectedWindow() { return lastRejectedWindow; }
    public Instant completedWatermark() { return watermark; }

    void requireAdvanceable() {
        if (quarantineCause != null) throw new IllegalStateException("Session is quarantined",quarantineCause);
    }

    /** Set integrity state before attempting any recording; never calls an execution service. */
    void quarantine(String stage, Throwable failure) {
        if (quarantineCause != null) return;
        quarantineCause = failure;
        try {
            quarantine = new Quarantine(runIdentity,stage,watermark,failure.getClass().getName(),failure.getMessage());
            journal.append(V002Journal.Requirement.R2,null,null,null,null,evidence,quarantine);
        } catch (RuntimeException | Error captureFailure) {
            if (captureFailure != failure) failure.addSuppressed(captureFailure);
        }
    }

    public V002Session(SessionContext context, V002Journal.Identity identity, Evidence evidence,
                       Designation designation, List<HistoricalObservations.AddRow> archivedAdd,
                       HistoricalObservations.SpyArchive archivedSpy, Execution execution, V002Journal journal) {
        this(context,identity,evidence,designation,archivedAdd,archivedSpy,execution,journal,null,null);
    }

    /** Controlled-fixture-only projection seam for checking isolation of recorded diagnostic fields. */
    V002Session(SessionContext context, V002Journal.Identity identity, Evidence evidence,
                Designation designation,List<HistoricalObservations.AddRow> archivedAdd,
                HistoricalObservations.SpyArchive archivedSpy,Execution execution,V002Journal journal,
                java.util.function.UnaryOperator<RetracementDiagnostics.Value> diagnosticTestProjection) {
        this(context,identity,evidence,designation,archivedAdd,archivedSpy,execution,journal,diagnosticTestProjection,null);
    }

    /** Construct a fresh controlled session linked to failed evidence, without reusing any state. */
    public static V002Session freshAfterFailure(SessionContext context, V002Journal.Identity identity,
            Designation designation, List<HistoricalObservations.AddRow> archivedAdd,
            HistoricalObservations.SpyArchive archivedSpy, Execution execution, V002Journal journal,
            Quarantine failedRun) {
        Objects.requireNonNull(failedRun);
        return new V002Session(context,identity,Evidence.CONTROLLED,designation,archivedAdd,archivedSpy,
                execution,journal,null,failedRun.run().id());
    }

    private V002Session(SessionContext context, V002Journal.Identity identity, Evidence evidence,
                Designation designation,List<HistoricalObservations.AddRow> archivedAdd,
                HistoricalObservations.SpyArchive archivedSpy,Execution execution,V002Journal journal,
                java.util.function.UnaryOperator<RetracementDiagnostics.Value> diagnosticTestProjection,
                java.util.UUID failedRunId) {
        if (diagnosticTestProjection != null && evidence != Evidence.CONTROLLED)
            throw new IllegalArgumentException("Diagnostic test projection requires controlled evidence");
        this.diagnosticTestProjection = diagnosticTestProjection;
        this.context = Objects.requireNonNull(context);
        this.variant = identity.variant();
        this.evidence = Objects.requireNonNull(evidence);
        this.archivedAdd = List.copyOf(archivedAdd);
        this.archivedSpy = archivedSpy;
        this.journal = Objects.requireNonNull(journal);
        this.runIdentity = new RunIdentity(java.util.UUID.randomUUID(),failedRunId);
        if (failedRunId != null && journal.lastOrdinal() != 0)
            throw new IllegalArgumentException("Fresh run requires a new journal");
        this.designation = designation;
        if (variant.forward() && (!archivedAdd.isEmpty() || archivedSpy != null || evidence == Evidence.MODELED))
            throw new IllegalArgumentException("Historical provenance cannot enter the F path");
        if (!variant.forward() && evidence == Evidence.OBSERVED)
            throw new IllegalArgumentException("Historical availability is modeled");
        journal.append(V002Journal.Requirement.R6,null,null,null,null,evidence,identity);
        journal.append(V002Journal.Requirement.R6,null,null,null,null,evidence,runIdentity);
        journal.append(V002Journal.Requirement.R6,null,null,null,null,evidence,
                new V002Journal.SupplementIdentity(RetracementDiagnostics.SUPPLEMENT,RetracementDiagnostics.SOURCE_COMMIT));
        journal.append(V002Journal.Requirement.R11,null,null,null,null,evidence,context);
        if (variant.forward()) forward = new ForwardObservations(context.day(), Objects.requireNonNull(designation),journal);
        else {
            forward = null;
            if (archivedSpy != null) {
                journal.append(V002Journal.Requirement.R4,null,null,null,null,evidence,archivedSpy);
            }
            // Archive provenance is distinct from modeled visibility receipts generated by a driver.
            for (var row : HistoricalObservations.archiveObservations(context.day(),archivedAdd,archivedSpy))
                journal.append(V002Journal.Requirement.R1,null,null,null,null,evidence,row);
        }
        lifecycle = new V001Session(context.day(),Source.MODEL,execution,new Policy());
    }

    public V001Session.State state() { return lifecycle.state(); }
    public LocalTime nextDecision() { return lifecycle.nextDecision(); }
    public Instant nextEventTime() { return lifecycle.nextEventTime(); }
    public V001Session.Closure closure() { return lifecycle.closure(); }
    public List<DecisionSnapshot> snapshots() { return List.copyOf(snapshots); }
    /** Evidence from an interrupted application; quarantine is independently retained. */
    public AdvanceEvidence lastIncompleteAdvance() { return lastIncompleteAdvance; }

    /** All records visible through the inclusive watermark, in runtime sequence order. */
    public List<V001Session.Tick> advanceTo(Instant through, List<Receipt> incoming) {
        requireAdvanceable();
        Objects.requireNonNull(through);
        incoming = List.copyOf(incoming);
        boolean backward = watermark != null && through.isBefore(watermark);
        Map<Integer,String> failures = new LinkedHashMap<>();
        Long sequence = lastRuntimeSequence;
        for (int i = 0; i < incoming.size(); i++) {
            Receipt r = incoming.get(i);
            List<String> reasons = new ArrayList<>();
            if (r.available() == null) reasons.add("MISSING_RUNTIME_VISIBILITY");
            else {
                if (r.available().isAfter(through)) reasons.add("AFTER_REQUESTED_WATERMARK");
                if (watermark != null && !r.available().isAfter(watermark)) reasons.add("BEHIND_COMPLETED_WATERMARK");
            }
            if (sequence != null && r.runtimeSequence() <= sequence) reasons.add("NON_INCREASING_RUNTIME_SEQUENCE");
            if (!reasons.isEmpty()) failures.put(i,String.join("; ",reasons));
            sequence = sequence == null ? r.runtimeSequence() : Math.max(sequence,r.runtimeSequence());
        }
        boolean invalidWindow = !failures.isEmpty();
        List<Receipt> normalized = new ArrayList<>();
        String firstFailure = null;
        for (int i = 0; i < incoming.size(); i++) {
            if (failures.containsKey(i)) continue;
            Receipt r = incoming.get(i);
            try {
                normalized.add(normalize(r));
            } catch (IllegalArgumentException ex) {
                String reason = ex.getMessage() == null ? ex.getClass().getSimpleName() : ex.getMessage();
                if (firstFailure == null) firstFailure = reason;
                failures.put(i,reason);
            }
        }
        if (backward || !failures.isEmpty()) {
            String windowReason = backward ? "Watermark moved backward"
                    : invalidWindow ? "Incomplete or unordered receipt window" : firstFailure;
            lastRejectedWindow = new RejectedWindow(through,watermark,incoming,failures,windowReason);
            var rejection = new IllegalArgumentException(windowReason);
            try {
                recordRejectedWindow(through,incoming,failures,windowReason);
                if (incoming.isEmpty())
                    journal.append(V002Journal.Requirement.R2,null,null,null,null,evidence,lastRejectedWindow);
            } catch (RuntimeException | Error captureFailure) {
                rejection.addSuppressed(captureFailure);
                // No market or lifecycle application has taken place, but recording integrity is unknown.
                quarantine("PREFLIGHT_EVIDENCE",rejection);
            }
            throw rejection;
        }
        WindowAttempt attempt = new WindowAttempt(journal.lastOrdinal()+1,through,watermark,lastRuntimeSequence,
                lastIncompleteAdvance == null ? null : lastIncompleteAdvance.attemptOrdinal(),incoming);
        AdvanceStage stage = AdvanceStage.ATTEMPT_RECORD;
        int journaled = 0;
        int projected = 0;
        int recognized = 0;
        try {
            probe(stage);
            journal.append(V002Journal.Requirement.R2,null,null,null,null,evidence,attempt);
            stage = AdvanceStage.RECEIPT_JOURNAL;
            probe(stage);
            for (Receipt recorded : normalized) {
                journal.recordReceipt(recorded,recognizedProjection(recorded.projected())
                        ? V002Journal.ProjectionStatus.PROJECTED : V002Journal.ProjectionStatus.UNPROJECTED,null);
                lastRuntimeSequence = recorded.runtimeSequence();
                acceptedReceipts.add(recorded);
                journaled++;
            }
            stage = AdvanceStage.PROJECTION;
            probe(stage);
            List<Reading> nativeRecords = new ArrayList<>();
            List<Execution.Event> execution = new ArrayList<>();
            for (Receipt recorded : normalized) {
                Object value = recorded.projected();
                if (value instanceof Reading reading) {
                    nativeRecords.add(reading);
                    if (reading.symbol() == Symbol.SPY && reading.available().isAfter(cutoff(context.day(),76)))
                        journal.append(V002Journal.Requirement.R1,reading.available(),recorded.runtimeSequence(),null,null,
                                recorded.evidence(),new Notice("SPY_AFTER_FINAL_CUTOFF",null,reading.identity(),
                                        reading.recordId(),reading.available()));
                }
                else if (value instanceof ClockNotice notice) forward.clockNotice(notice);
                else if (value instanceof BarEvent bar) bars.add(bar);
                else if (value instanceof Vix point) vix.add(point);
                else if (value instanceof Listing listing) listings.add(listing);
                else if (value instanceof Snapshot snapshot) valuations.add(snapshot);
                else if (value instanceof Execution.Event event) {
                    execution.add(event);
                    eventReceipts.computeIfAbsent(new EventId(event.available(),event.sequence()),ignored -> new ArrayList<>())
                            .add(recorded.runtimeSequence());
                } else if (value instanceof FillFee fee) feeReceipts.add(new FeeReceipt(recorded.runtimeSequence(),fee,recorded.metadata()));
                boolean recognizedValue = recognizedProjection(value);
                if (recognizedValue) recognized++;
                projected++;
                String disposition = value instanceof Reading || value instanceof Execution.Event
                        ? "STAGED_FOR_APPLICATION" : value instanceof HistoricalObservations.ArchiveObservation
                        ? "ARCHIVE_EVIDENCE_ONLY" : recognizedValue ? "PROJECTED_TO_SESSION" : "UNPROJECTED";
                journal.append(V002Journal.Requirement.R2,recorded.available(),recorded.runtimeSequence(),null,null,
                        recorded.evidence(),new ProjectionBoundary(attempt.ordinal(),recorded.runtimeSequence(),
                                receiptCategory(recorded),disposition));
            }
            stage = AdvanceStage.FORWARD_RECEIVE;
            probe(stage);
            if (forward != null) {
                forward.receive(nativeRecords,through);
                journal.append(V002Journal.Requirement.R2,through,null,null,null,evidence,
                        new ForwardBoundary(attempt.ordinal(),through,normalized.stream()
                                .filter(r -> r.projected() instanceof Reading).map(Receipt::runtimeSequence).toList()));
            }
            stage = AdvanceStage.LIFECYCLE;
            probe(stage);
            var ticks = lifecycle.advanceTo(through,new V001Session.History(bars,vix,listings,valuations),execution);
            stage = AdvanceStage.FINAL_MARKET;
            probe(stage);
            if (!finalMarketRecorded && context.day().day() == Day.NORMAL
                    && !through.isBefore(context.day().at(LocalTime.of(16,10)))) {
                var finalBars = new SessionInputs.Bars(context.day(),Timing.R4.barGrace());
                finalBars.advance(LocalTime.of(16,0),context.day().at(LocalTime.of(16,10)),bars);
                var late = snapshots.stream().filter(s -> s.nominal().equals(LATE_CHECK) && s.exit() != null).findFirst().orElse(null);
                BarStatus lateStatus = late == null ? null : late.bars().get(75).status();
                BarStatus lateFinalStatus = finalBars.checks().get(75).status();
                Double lateCounterfactual = null;
                if (late != null && late.exit().fired().contains(ExitReason.EXIT_LATE_DATA)
                        && lateFinalStatus == BarStatus.VALID) {
                    EntryReference reference = late.storedEntry();
                    lateCounterfactual = reference.pair().side().distance(
                            PressureEvidence.close(finalBars.checks(),76),reference.pair().shortStrike().doubleValue())
                            / TradingDecisions.remainingSigma(reference.spot(),reference.vix(),76);
                }
                journal.append(V002Journal.Requirement.R11,context.day().at(LocalTime.of(16,10)),null,null,null,evidence,
                        new FinalMarket(finalBars.checks(),finalBars.exceptions(),lifecycle.closure(),late == null ? null :
                                new DecisionId(context.day().date(),late.nominal(),late.cutoff()),late == null ? null : late.exit(),lateStatus,lateFinalStatus,
                                lateCounterfactual));
                DecisionSnapshot last = snapshots.isEmpty() ? null : snapshots.getLast();
                List<Notice> addNotices = snapshots.stream().filter(s -> s.add() != null)
                        .flatMap(s -> s.add().notices().stream()).distinct().toList();
                List<Notice> spyNotices = snapshots.stream().flatMap(s -> s.spyNotices().stream()).distinct().toList();
                Map<String,Long> addClassifications = new LinkedHashMap<>();
                long repeatedReads = 0;
                if (last != null && last.add() != null) for (var reading : last.add().readings()) {
                    addClassifications.merge(reading.eligibility(),1L,Long::sum);
                    if (reading.repeatedRevision()) repeatedReads++;
                }
                Map<Vwap.Status,Long> vwapStatuses = new EnumMap<>(Vwap.Status.class);
                if (last != null) for (var value : last.vwap()) vwapStatuses.merge(value.status(),1L,Long::sum);
                journal.append(V002Journal.Requirement.R11,through,null,null,null,evidence,
                        new SessionDiagnostics(variant,last == null ? null : last.origin(),last == null ? null : last.ruler(),
                                last == null ? null : last.rulerVix(),last == null ? null : last.prior(),designation,last,
                                addNotices,spyNotices,addClassifications,repeatedReads,vwapStatuses,lifecycle.state(),lifecycle.closure()));
                finalizedMarketPath = List.copyOf(finalBars.checks());
                finalMarketRecorded = true;
            }
            if (finalMarketRecorded && lifecycleExitStart != null
                    && (!exitPathRecorded || !Objects.equals(lastReportedPathClosure,lifecycle.closure()))) {
                Instant anchor = lifecycleExitStart.decision() == null ? lifecycleExitStart.at()
                        : context.day().at(lifecycleExitStart.decision().nominal());
                journal.append(V002Journal.Requirement.R5,through,null,null,null,evidence,
                        new PostExitPath(lifecycleExitStart,through,lifecycle.closure(),
                                finalizedMarketPath.stream().filter(b -> b.end().isAfter(anchor)).toList()));
                exitPathRecorded = true;
                lastReportedPathClosure = lifecycle.closure();
            }
            stage = AdvanceStage.FEE_ASSOCIATION;
            probe(stage);
            associateFees(through);
            stage = AdvanceStage.SESSION_CENSUS;
            probe(stage);
            if ((finalMarketRecorded || context.day().day() != Day.NORMAL)
                    && (!censusRecorded || !incoming.isEmpty() || !ticks.isEmpty())) {
                recordSessionEvidenceCensus(through);
                censusRecorded = true;
            }
            stage = AdvanceStage.COMPLETION_RECORD;
            probe(stage);
            journal.append(V002Journal.Requirement.R2,null,null,null,null,evidence,
                    advanceEvidence(attempt,stage,"COMPLETED",journaled,projected,recognized,through,null));
            watermark = through;
            return ticks;
        } catch (RuntimeException | Error failure) {
            quarantine(stage.name(),failure);
            try {
                lastIncompleteAdvance = advanceEvidence(attempt,stage,"QUARANTINED_TECHNICALLY_INCOMPLETE",
                        journaled,projected,recognized,watermark,failure);
                probe(AdvanceStage.FAILURE_EVIDENCE);
                journal.append(V002Journal.Requirement.R2,null,null,null,null,evidence,lastIncompleteAdvance);
            } catch (RuntimeException | Error recordingFailure) {
                if (recordingFailure != failure) failure.addSuppressed(recordingFailure);
            }
            throw failure;
        }
    }

    private AdvanceEvidence advanceEvidence(WindowAttempt attempt,AdvanceStage stage,String disposition,
                                            int journaled,int projected,int recognized,Instant completed,Throwable failure) {
        V001Session.PartialLifecycleEvidence partial = null;
        String captureFailure = null;
        if (failure != null) {
            try {
                partial = lifecycle.partialLifecycleEvidence();
            } catch (RuntimeException | Error problem) {
                captureFailure = problem.getClass().getName()+": "+problem.getMessage();
                if (problem != failure) failure.addSuppressed(problem);
            }
        }
        return new AdvanceEvidence(attempt.ordinal(),attempt.requestedWatermark(),failure == null ? null : attempt,
                stage,disposition,journaled,projected,recognized,journal.lastOrdinal(),journal.lastReceiptSequence(),lastRuntimeSequence,
                completed,forward == null ? null : forward.completedWatermark(),lifecycle.completedWatermark(),
                lifecycle.state(),lifecycle.nextDecision(),lifecycle.closure(),failure == null ? null : failure.getClass().getName(),
                failure == null ? null : failure.getMessage(),lifecycle.pendingStateTransitions(),partial,captureFailure);
    }

    private void associateFees(Instant assessedThrough) {
        for (FeeReceipt fee : feeReceipts) {
            if (fee.fee().available().isAfter(assessedThrough) || matchedFees.contains(fee.runtimeSequence())) continue;
            var fill = lastAccounting == null ? null : lastAccounting.fills().get(fee.fee().fillId());
            if (fill == null && assessedFees.contains(fee.runtimeSequence())) continue;
            journal.append(V002Journal.Requirement.R9,assessedThrough,fee.runtimeSequence(),null,null,
                    fee.fee().evidence(),new FeeAssociation(fee,assessedThrough,lastAccountingOrdinal,lastAccountingAt,fill,
                            fill == null ? "UNMATCHED_AS_OF_ASSESSMENT" : "REPORTED_PER_FILL",
                            firstRecordedFills.get(fee.fee().fillId()),feeReceipts.stream()
                                    .filter(prior -> prior.runtimeSequence() < fee.runtimeSequence()
                                            && !prior.fee().available().isAfter(assessedThrough)
                                            && Objects.equals(prior.fee().fillId(),fee.fee().fillId()))
                                    .map(FeeReceipt::runtimeSequence).toList()));
            assessedFees.add(fee.runtimeSequence());
            if (fill != null) matchedFees.add(fee.runtimeSequence());
        }
    }

    private void recordSessionEvidenceCensus(Instant through) {
        record Group(String category,Evidence evidence,String disposition) {}
        Map<Group,Long> counts = new LinkedHashMap<>();
        for (var record : journal.records()) {
            if (record.requirement() != V002Journal.Requirement.R2) continue;
            if (record.input() instanceof V002Journal.ReceiptAudit audit) {
                var receipt = audit.receipt();
                counts.merge(new Group(receiptCategory(receipt),receipt.evidence(),audit.status().name()),1L,Long::sum);
            } else if (record.input() instanceof V002Journal.EnvelopeFailure failure) {
                var receipt = failure.receipt();
                counts.merge(new Group(receiptCategory(receipt),receipt.evidence(),failure.individuallyRejected()
                        ? "REJECTED_ENVELOPE" : "WINDOW_NOT_APPLIED"),1L,Long::sum);
            }
        }
        var entries = counts.entrySet().stream().map(e -> new ReceiptCount(e.getKey().category(),
                e.getKey().evidence(),e.getKey().disposition(),e.getValue())).toList();
        DecisionSnapshot last = snapshots.isEmpty() ? null : snapshots.getLast();
        var archive = forward == null ? HistoricalObservations.archiveObservations(context.day(),archivedAdd,archivedSpy)
                : List.<HistoricalObservations.ArchiveObservation>of();
        long attempted = journal.records().stream().filter(r -> r.requirement() == V002Journal.Requirement.R2)
                .mapToLong(r -> r.input() instanceof WindowAttempt a ? a.receipts().size()
                        : r.input() instanceof V002Journal.EnvelopeFailure ? 1 : 0).sum();
        var nativeReadings = acceptedReceipts.stream().map(Receipt::projected).filter(Reading.class::isInstance)
                .map(Reading.class::cast).toList();
        var identified = nativeReadings.stream().filter(r -> r.session() != null && r.source() != null
                && r.symbol() != null && r.key() != null).toList();
        var inputCensus = new InputCensus(attempted,acceptedReceipts.size(),
                acceptedReceipts.stream().filter(r -> recognizedProjection(r.projected())).count(),nativeReadings.size(),
                identified.stream().map(Reading::identity).distinct().count(),nativeReadings.size()-identified.size(),archive.size(),
                last == null ? null : last.bars().stream().filter(b -> b.status() == BarStatus.VALID).count(),
                last == null || last.add() == null ? null : last.add().samples().stream().filter(Objects::nonNull).count(),
                last == null || !variant.participation() ? null : last.spy().stream().filter(s -> s.state() == SpyState.SPY_VALID).count(),
                last == null ? null : last.currentVix() != null);
        journal.append(V002Journal.Requirement.R11,through,null,null,null,evidence,
                new SessionEvidenceCensus(context,variant,through,entries,last == null ? null :
                        new DecisionId(context.day().date(),last.nominal(),last.cutoff()),lifecycle.state(),lifecycle.closure(),
                        forward == null ? null : forward.sessionReadingAudit(through),archive,inputCensus));
    }

    private static String receiptCategory(Receipt receipt) {
        if (receipt.metadata() != null && receipt.metadata().symbol() != null) return receipt.metadata().symbol();
        Object projected = receipt.projected();
        if (projected instanceof Reading reading && reading.symbol() != null) return reading.symbol().name();
        if (projected instanceof BarEvent) return "SPX";
        if (projected instanceof Vix) return "VIX";
        if (projected instanceof HistoricalObservations.ArchiveObservation archive) return archive.symbol();
        return receipt.category() == null ? "UNKNOWN" : receipt.category().name();
    }

    private void recordRejectedWindow(Instant through,List<Receipt> incoming,Map<Integer,String> failures,String windowReason) {
        long attempt = journal.lastOrdinal()+1;
        for (int i = 0; i < incoming.size(); i++) {
            Receipt r = incoming.get(i);
            boolean rejected = failures.containsKey(i);
            journal.recordEnvelopeFailure(new Receipt(r.available(),r.runtimeSequence(),r.evidence(),r.original(),
                    r.projected(),r.metadata(),category(r)),through,failures.getOrDefault(i,"WINDOW_NOT_APPLIED"),
                    attempt,i,incoming.size(),rejected,windowReason);
        }
    }

    private static V002Journal.Requirement category(Receipt receipt) {
        Object value = receipt.projected();
        if (value instanceof Listing || value instanceof Snapshot) return V002Journal.Requirement.R7;
        if (value instanceof Execution.Settlement) return V002Journal.Requirement.R10;
        if (value instanceof Execution.Event) return V002Journal.Requirement.R8;
        if (value instanceof FillFee) return V002Journal.Requirement.R9;
        return receipt.category() == null ? V002Journal.Requirement.R1 : receipt.category();
    }

    private static boolean recognizedProjection(Object value) {
        return value instanceof Reading || value instanceof ClockNotice || value instanceof BarEvent
                || value instanceof Vix || value instanceof Listing || value instanceof Snapshot
                || value instanceof Execution.Event || value instanceof FillFee
                || value instanceof HistoricalObservations.ArchiveObservation;
    }

    private Receipt normalize(Receipt r) {
            Object value = r.projected();
            if (value instanceof Reading reading) {
                if (forward == null) throw new IllegalArgumentException("F input on H path");
                value = reading.visibleAt(r.available(),r.runtimeSequence(),r.evidence());
            } else if (value instanceof ClockNotice notice) {
                if (forward == null) throw new IllegalArgumentException("F notice on H path");
                requireAvailability(r,notice.visibleAt());
            } else if (value instanceof BarEvent bar) {
                requireAvailability(r,bar.available());
            } else if (value instanceof Vix point) {
                requireAvailability(r,point.available());
            } else if (value instanceof Listing listing) {
                requireAvailability(r,listing.available());
            } else if (value instanceof Snapshot snapshot) {
                requireAvailability(r,snapshot.completed());
            } else if (value instanceof Execution.Event event) {
                requireAvailability(r,event.available());
            } else if (value instanceof FillFee fee) {
                requireAvailability(r,fee.available());
            } else if (value instanceof HistoricalObservations.ArchiveObservation archive) {
                if (forward != null) throw new IllegalArgumentException("Historical observation on F path");
                requireAvailability(r,archive.modeledVisibility());
            }
            return new Receipt(r.available(),r.runtimeSequence(),r.evidence(),r.original(),value,r.metadata(),category(r));
    }
    private static void requireAvailability(Receipt receipt,Instant available) {
        if (!receipt.available().equals(available))
            throw new IllegalArgumentException("Projected availability differs from recorded visibility");
    }

    private final class Policy implements V001Session.GridPolicy {
        private final PressureEvidence pressure = new PressureEvidence(variant);
        private Integer origin;
        private Double ruler;
        private Vix rulerVix;
        private PriorLevels prior;
        private Map<SpreadDirection,SideView> previous;
        private EntryReference entryReference;
        private boolean allowanceUsed;
        private final Map<Long,OrderCause> orderCauses = new LinkedHashMap<>();
        private final List<Long> timerOrdinals = new ArrayList<>();
        private V001Session.Closure lastClosure;
        private List<BarException> marketExceptions = List.of();
        private final List<PressureEvidence.VixConflict> rulerConflicts = new ArrayList<>();

        private Snapshot valuation(V001Session.History history,LocalTime time,Instant cutoff) {
            var choice = Valuations.snapshotAt(history.snapshots(),context.day().at(time),cutoff,Timing.R4.valuationAge(),Source.MODEL);
            if (choice.conflictAt() != null) journal.append(V002Journal.Requirement.R7,cutoff,null,null,null,evidence,
                    new Notice("VALUATION_SNAPSHOT_CONFLICT",choice.conflictAt().toString(),null,null,cutoff));
            journal.append(V002Journal.Requirement.R7,cutoff,null,null,null,evidence,
                    new ValuationAssessment(new DecisionId(context.day().date(),time,cutoff),choice.snapshot(),
                            choice.conflictAt(),visibleReceiptSequences(Snapshot.class,cutoff),
                            visibleReceiptSequences(Listing.class,cutoff)));
            return choice.snapshot();
        }

        private List<Long> visibleReceiptSequences(Class<?> type,Instant cutoff) {
            return acceptedReceipts.stream().filter(r -> !r.available().isAfter(cutoff)
                    && type.isInstance(r.projected())).map(Receipt::runtimeSequence).toList();
        }

        @Override public LocalTime lastEntry() { return LAST_ENTRY; }
        @Override public LocalTime lastGrid() { return LATE_CHECK; }
        @Override public BigDecimal selectionCap() { return TradingDecisions.CREDIT_CAP; }
        @Override public void marketIssues(List<BarException> exceptions) { marketExceptions = List.copyOf(exceptions); }

        @Override
        public Directive evaluate(LocalTime time, Instant cutoff, V001Session.State state,
                                  V001Session.Position position,V001Session.History history,List<BarCheck> checks) {
            int slot = checks.size();
            if (slot < 6) return new Directive(Action.NONE,null,null,null);
            String reason = null;
            Action action = Action.NONE;
            if (slot == 6) {
                origin = SessionInputs.openingOrigin(checks.get(0).status(),checks.get(1).status());
                rulerVix = SessionInputs.vixAt(history.vix(),context.day().at(LocalTime.of(9,35)),
                        context.day().at(LocalTime.of(9,55)),cutoff,true,
                        label -> rulerConflicts.add(new PressureEvidence.VixConflict("RULER",label,cutoff)));
                prior = PriorLevels.from(context.prior());
                journal.append(V002Journal.Requirement.R11,cutoff,null,null,null,evidence,new PriorContext(context,prior));
                if (origin == null || rulerVix == null) {
                    reason = origin == null ? "NO_TRADE_DATA_GAP" : "NO_TRADE_NO_RULER";
                    action = Action.DONE_NO_TRADE;
                } else {
                    ruler = SessionRuler.fiveMinute(PressureEvidence.close(checks,origin),rulerVix.value());
                    action = Action.SEEK;
                    reason = "PRE_WINDOW";
                }
            }
            List<PressureEvidence.VixConflict> vixConflicts = new ArrayList<>(rulerConflicts);
            Vix current = SessionInputs.vixAt(history.vix(),end(context.day(),slot).minusSeconds(600),
                    cutoff,cutoff,false,label -> vixConflicts.add(new PressureEvidence.VixConflict("CURRENT",label,cutoff)));
            AddView add = null;
            List<SpySlot> spy = List.of();
            List<Notice> spyNotices = List.of();
            List<Vwap.Value> vwaps = List.of();
            if (variant.participation()) {
                if (origin != null) add = variant.forward() ? forward.addAt(slot,origin)
                        : HistoricalObservations.addAt(context.day(),variant,archivedAdd,origin,slot);
                spy = variant.forward() ? forward.spyAt(slot) : HistoricalObservations.spyAt(context.day(),archivedSpy,slot);
                if (variant.forward()) spyNotices = forward.spyNoticesAt(slot);
                vwaps = Vwap.asOf(checks,spy,variant.forward() || (archivedSpy != null && archivedSpy.eligible()));
            }
            Map<SpreadDirection,SideView> views = new EnumMap<>(SpreadDirection.class);
            Double activity = null;
            if (ruler != null && slot <= 75) {
                if (PressureEvidence.valid(checks,slot)) activity = PressureEvidence.activity(checks,origin,slot,ruler);
                for (SpreadDirection side : SpreadDirection.values()) views.put(side,pressure.advance(side,context.day(),
                        checks,history.vix(),add,vwaps,origin,slot,ruler,position != null
                                && state == V001Session.State.IN_POSITION && position.pair().side() == side));
            }
            Entry entry = null;
            ExitCheck exit = null;
            Pair pair = null;
            Double entrySpot = null;
            if (state == V001Session.State.IN_POSITION && slot <= 75
                    || state == V001Session.State.LATE_HOLD && slot == 76) {
                Snapshot selectedValuation = valuation(history,time,cutoff);
                List<Volatility> lateWarnings = new ArrayList<>();
                if (slot == 75) {
                    for (DecisionSnapshot past : snapshots)
                        if (!past.nominal().isBefore(LocalTime.of(15,15)) && past.sides().containsKey(position.pair().side()))
                            lateWarnings.add(past.sides().get(position.pair().side()).volatility().state());
                    lateWarnings.add(views.get(position.pair().side()).volatility().state());
                }
                exit = TradingDecisions.exit(slot,entryReference,position.credit(),checks,views.get(position.pair().side()),
                        activity,lateWarnings,selectedValuation,state == V001Session.State.LATE_HOLD);
                if (exit.markUnavailable()) journal.append(V002Journal.Requirement.R7,cutoff,null,null,null,evidence,
                        new Notice(slot == 76 ? "LATE_CHECK_UNAVAILABLE(R1)" : "EXIT_CHECK_UNAVAILABLE",null,null,null,cutoff));
                if (exit.reason() != null) {
                    reason = exit.reason().name();
                    action = Action.EXIT;
                } else if (exit.hold()) {
                    reason = "HOLD_LATE";
                    action = Action.HOLD;
                } else if (exit.markUnavailable()) reason = slot == 76 ? "LATE_CHECK_UNAVAILABLE(R1)" : "EXIT_CHECK_UNAVAILABLE";
            }
            if (state == V001Session.State.SEEK && ruler != null) {
                if (time.isBefore(FIRST_ENTRY)) reason = "PRE_WINDOW";
                else if (!time.isAfter(LAST_ENTRY)) {
                    entry = TradingDecisions.enter(variant,context.day().date(),origin,slot,cutoff,checks,current,activity,
                            views,previous,history.listings(),() -> valuation(history,time,cutoff),vwaps,prior);
                    if (entry.sides().stream().anyMatch(s -> s.reason().equals("WAIT_NO_VALUATION")))
                        journal.append(V002Journal.Requirement.R7,cutoff,null,null,null,evidence,
                                new Notice("WAIT_NO_VALUATION",null,null,null,cutoff));
                    reason = entry.reason();
                    if (entry.selected() != null) {
                        entryReference = entry.selected();
                        action = Action.ENTER;
                        pair = entryReference.pair();
                        entrySpot = entryReference.spot();
                    } else if ("NO_TRADE_DATA_GAP".equals(reason) || time.equals(LAST_ENTRY)) {
                        action = Action.DONE_NO_TRADE;
                    }
                }
            } else if (state == V001Session.State.ENTRY_PENDING) reason = "WAIT_ENTRY_PENDING";
            if (!views.isEmpty()) previous = Map.copyOf(views);
            var decision = new DecisionSnapshot(time,cutoff,origin,ruler,rulerVix,activity,checks,current,add,spy,spyNotices,vwaps,prior,
                    views,entry,exit,entryReference,reason,state,marketDiagnostics(checks,slot,add,spy,vixConflicts),
                    positionDiagnostics(position,checks,slot,cutoff,activity,current,views,exit));
            snapshots.add(decision);
            journal.append(V002Journal.Requirement.R5,cutoff,null,null,null,evidence,decision);
            journal.append(V002Journal.Requirement.R5,cutoff,null,null,null,evidence,
                    new DecisionIdentity(new DecisionId(context.day().date(),time,cutoff),decision));
            if (add != null) for (int i = 0; i < add.samples().size(); i++) {
                Sample sample = add.samples().get(i);
                if (sample == null) continue;
                Instant sampleCutoff = cutoff(context.day(),sample.sourceSlot() == null ? i+1 : sample.sourceSlot());
                List<Long> matches = acceptedReceipts.stream().filter(r -> !r.available().isAfter(sampleCutoff))
                        .filter(r -> matchesSample(r,sample)).map(Receipt::runtimeSequence).toList();
                List<Long> earlierHistory = acceptedReceipts.stream().filter(r -> !r.available().isAfter(sampleCutoff))
                        .filter(r -> matchesSampleMember(r,sample)).map(Receipt::runtimeSequence).toList();
                List<Long> laterHistory = acceptedReceipts.stream().filter(r -> r.available().isAfter(sampleCutoff)
                                && !r.available().isAfter(cutoff))
                        .filter(r -> matchesSampleMember(r,sample)).map(Receipt::runtimeSequence).toList();
                journal.append(V002Journal.Requirement.R5,cutoff,null,null,null,evidence,
                        new SampleReceiptLink(i+1,sample.sourceSlot(),sample,sampleCutoff,cutoff,matches,earlierHistory,laterHistory));
            }
            if (slot == 76 && variant.participation() && !spy.isEmpty()) {
                List<Integer> unresolved = new ArrayList<>();
                for (int j = 1; j <= spy.size(); j++)
                    if (spy.get(j-1).state() == SpyState.SPY_PENDING) unresolved.add(j);
                journal.append(V002Journal.Requirement.R1,cutoff,null,null,null,evidence,new UnresolvedSpy(unresolved));
            }
            return new Directive(action,sharedReason(reason,action),pair,entrySpot);
        }

        private boolean matchesSample(Receipt receipt, Sample sample) {
            if (receipt.projected() instanceof Reading reading)
                return sample.provenance().stream().anyMatch(p -> p.identity().equals(reading.identity())
                        && Objects.equals(p.revision(),reading.revision()));
            return receipt.projected() instanceof HistoricalObservations.ArchiveObservation
                    && matchesSampleMember(receipt,sample);
        }

        private boolean matchesSampleMember(Receipt receipt,Sample sample) {
            if (receipt.projected() instanceof Reading reading)
                return sample.provenance().stream().anyMatch(p -> p.identity().equals(reading.identity()));
            if (receipt.projected() instanceof ClockNotice notice)
                return sample.provenance().stream().anyMatch(p -> p.identity().equals(notice.identity()));
            if (receipt.projected() instanceof HistoricalObservations.ArchiveObservation archived)
                return "ADD".equals(archived.symbol()) && Objects.equals(sample.archiveIdentity(),archived.archiveIdentity());
            return false;
        }

        private MarketDiagnostics marketDiagnostics(List<BarCheck> checks,int slot,AddView add,List<SpySlot> spy,
                                                    List<PressureEvidence.VixConflict> vixConflicts) {
            List<SampleTiming> samples = new ArrayList<>();
            BigDecimal addLow = null, addHigh = null;
            if (add != null) for (int i = 0; i < add.samples().size(); i++) {
                Sample sample = add.samples().get(i);
                if (sample == null) continue;
                if (addLow == null || sample.value().compareTo(addLow) < 0) addLow = sample.value();
                if (addHigh == null || sample.value().compareTo(addHigh) > 0) addHigh = sample.value();
                int target = i+1;
                int source = sample.sourceSlot() == null ? target : sample.sourceSlot();
                samples.add(new SampleTiming(target,source,
                        Duration.between(sample.observed(),end(context.day(),target)),
                        Duration.between(end(context.day(),source-1),sample.observed())));
            }
            List<SpyTiming> timings = new ArrayList<>();
            for (int i = 0; i < spy.size(); i++) {
                Instant decisive = spy.get(i).decisiveAt();
                Duration lag = decisive == null ? null : Duration.between(end(context.day(),i+1),decisive);
                timings.add(new SpyTiming(i+1,lag,lag == null ? null : lag.compareTo(Duration.ofMinutes(10)) > 0));
            }
            return new MarketDiagnostics(origin == null ? "UNAVAILABLE" : origin == 1 ? "BAR1" : "BAR2_FALLBACK",
                    origin == null ? null : PressureEvidence.close(checks,origin),
                    origin == null ? null : Math.min(12,slot-origin+1),
                    origin == null ? null : PressureEvidence.extreme(checks,origin,slot,-1,false),
                    origin == null ? null : PressureEvidence.extreme(checks,origin,slot,1,false),
                    samples,timings,vixConflicts,marketExceptions,
                    add == null ? null : new AddDiagnostics(addLow,addHigh,variant.forward() || origin == null
                            ? List.of() : HistoricalObservations.addAuditAt(context.day(),archivedAdd,origin,slot)));
        }

        private PositionDiagnostics positionDiagnostics(V001Session.Position position,List<BarCheck> checks,int slot,Instant cutoff,
                Double activity,Vix current,Map<SpreadDirection,SideView> views,ExitCheck exit) {
            if (position == null || entryReference == null || exit == null) return null;
            Double ratio = current == null ? null : current.value()/entryReference.vix();
            Double logRatio = ratio == null ? null : Math.log(ratio);
            var side = views.get(position.pair().side());
            Boolean beyond = entryReference.line() == null || !PressureEvidence.valid(checks,slot) ? null
                    : PressureEvidence.sign(position.pair().side()) *
                            (PressureEvidence.close(checks,slot)-entryReference.line().price()) > 0;
            int terminalNonvalid = 0;
            for (int i = checks.size()-1; i >= 0; i--) {
                BarStatus status = checks.get(i).status();
                if (status != BarStatus.INVALID && status != BarStatus.MISSING) break;
                terminalNonvalid++;
            }
            Boolean previousBeyond = null;
            if (!snapshots.isEmpty() && snapshots.getLast().positionDiagnostics() != null)
                previousBeyond = snapshots.getLast().positionDiagnostics().beyondStoredLine();
            int entrySlot = Math.toIntExact(Duration.between(SessionInputs.OPEN,position.entryDecision()).toMinutes()/5);
            var retracement = RetracementDiagnostics.at(position.pair().side(),entrySlot,slot,cutoff,checks,ruler);
            if (diagnosticTestProjection != null) retracement = diagnosticTestProjection.apply(retracement);
            return new PositionDiagnostics(position.credit(),exit.baseHarvestNumerator(),
                    exit.baseHarvestNumerator() == null ? null : 120,TradingDecisions.HARVEST_FEE,
                    ratio,logRatio,logRatio == null ? null : logRatio >= 0.05,beyond,side == null ? null : side.state().building(),
                    activity == null ? null : activity > 1.50,terminalNonvalid,
                    side == null ? null : side.volatility().state(),previousBeyond,retracement);
        }

        private Reason sharedReason(String reason, Action action) {
            if (reason == null) return null;
            if (reason.startsWith("WAIT_STATE")) return Reason.WAIT_STATE;
            if (reason.startsWith("NO_CONTRACT")) return Reason.WAIT_NO_CONTRACT;
            if (reason.equals("LATE_CHECK_UNAVAILABLE(R1)")) return Reason.EXIT_CHECK_UNAVAILABLE;
            if (reason.contains(" / ")) return action == Action.DONE_NO_TRADE ? Reason.NO_TRADE_WINDOW_EXPIRED : null;
            return Reason.valueOf(reason);
        }
        @Override public void timer(String kind,Instant at,Execution.Order order) {
            journal.append(V002Journal.Requirement.R3,at,null,null,null,evidence,new Timer(kind,order));
            timerOrdinals.add(journal.lastOrdinal());
        }
        @Override public void lifecycleAudit(V001Session.LifecycleAudit audit) {
            var cause = audit.cause();
            Instant at = audit.at();
            List<Long> sequences = cause.event() == null ? List.of() : eventReceipts.getOrDefault(
                    new EventId(cause.event().available(),cause.event().sequence()),List.of());
            long lifecycleOrdinal = journal.lastOrdinal()+1;
            journal.append(V002Journal.Requirement.R9,at,null,null,null,evidence,
                    new LifecycleIdentity(lifecycleOrdinal,cause,at,timerOrdinals,sequences));
            timerOrdinals.clear();
            for (var event : audit.events()) {
                if (event.type() == V001Session.OrderEventType.SUBMIT) {
                    DecisionId decision = cause.nominal() == null ? null : new DecisionId(context.day().date(),cause.nominal(),at);
                    Long parent = cause.event() instanceof Execution.Report report ? report.orderId()
                            : cause.timerOrder() == null ? null : cause.timerOrder().id();
                    OrderCause previous = parent == null ? null : orderCauses.get(parent);
                    if (decision == null && previous != null) decision = previous.originalDecision();
                    orderCauses.put(event.order().id(),new OrderCause(decision,parent,cause,sequences,audit.originalExitReason(),lifecycleOrdinal));
                }
                var entry = new RecordedOrderEvent(event,cause,sequences,event.order() == null ? null : orderCauses.get(event.order().id()),lifecycleOrdinal);
                journal.append(event.type() == V001Session.OrderEventType.SETTLEMENT ? V002Journal.Requirement.R10
                        : V002Journal.Requirement.R8,at,null,null,null,evidence,entry);
            }
            if (audit.position() != null || !audit.exposure().isEmpty() || audit.events().stream().anyMatch(e -> e.report() != null
                    && !e.report().fills().isEmpty())) allowanceUsed = true;
            var exitTransition = audit.transitions().stream().filter(t -> t.after() == V001Session.State.EXIT_PENDING
                    || t.after() == V001Session.State.EXCEPTION || t.after() == V001Session.State.CLOSED).findFirst().orElse(null);
            if (lifecycleExitStart == null && allowanceUsed && exitTransition != null) {
                DecisionId trigger = cause.nominal() == null ? null : new DecisionId(context.day().date(),cause.nominal(),at);
                lifecycleExitStart = new ExitStart(at,trigger,cause,exitTransition.before(),exitTransition.after(),audit.originalExitReason(),lifecycleOrdinal);
                journal.append(V002Journal.Requirement.R9,at,null,null,null,evidence,lifecycleExitStart);
            }
            var fees = feeReceipts.stream().filter(f -> !f.fee().available().isAfter(at)
                    && audit.fills().containsKey(f.fee().fillId())).toList();
            lastAccounting = new AccountingChange(cause.clock(),audit.before(),audit.after(),audit.position(),audit.exposure(),audit.closure(),
                            entryReference,allowanceUsed,audit.notes(),audit.fills(),audit.proceeds(),cause,sequences,
                            audit.orders(),fees,audit.superseded(),audit.originalExitReason(),lifecycleOrdinal,audit.transitions());
            lastAccountingOrdinal = journal.lastOrdinal()+1;
            lastAccountingAt = at;
            journal.append(V002Journal.Requirement.R9,at,null,null,null,evidence,lastAccounting);
            audit.fills().forEach((id,fill) -> firstRecordedFills.putIfAbsent(id,
                    new FillLedgerLink(lastAccountingOrdinal,at,fill)));
            associateFees(at);
            if (audit.closure() != null && !audit.closure().equals(lastClosure)) {
                journal.append(V002Journal.Requirement.R10,at,null,null,null,evidence,audit.closure());
                journal.append(V002Journal.Requirement.R10,at,null,null,null,evidence,
                        new TerminalAccounting(audit.closure(),lastAccounting));
            }
            lastClosure = audit.closure();
        }
    }
}
