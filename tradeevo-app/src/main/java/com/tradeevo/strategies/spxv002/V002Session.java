package com.tradeevo.strategies.spxv002;

import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalTime;
import java.util.ArrayList;
import java.util.EnumMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.function.Supplier;

import com.tradeevo.core.observe.ExecutionObserver;
import com.tradeevo.market.SessionRuler;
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

/**
 * Independent V002 policy with the shared order/fill lifecycle. No operational provider is installed.
 * Intermediate data is handed to the {@link ExecutionObserver}; nothing is recorded or analysed here.
 */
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
    /** One received input: its source payload and the typed value the session reads from it. */
    public record Receipt(Instant available, long runtimeSequence, Evidence evidence, Object original, Object projected,
                          SourceMetadata metadata) {
        public Receipt(Instant available, long runtimeSequence, Evidence evidence, Object original, Object projected) {
            this(available,runtimeSequence,evidence,original,projected,null);
        }
        public Receipt {
            Objects.requireNonNull(evidence);
            Objects.requireNonNull(original);
        }
    }
    public record Timer(String name, Execution.Order order) {}
    public record FillFee(String fillId, BigDecimal dollars, Instant available, Evidence evidence) {}
    public enum RunStatus { ACTIVE, TECHNICALLY_INCOMPLETE }
    public record RejectedWindow(Instant requestedWatermark, Instant completedWatermark,
                                 List<Receipt> receipts, Map<Integer,String> reasons, String reason) {
        public RejectedWindow { receipts = List.copyOf(receipts); reasons = Map.copyOf(reasons); }
    }
    public record DecisionSnapshot(LocalTime nominal, Instant cutoff, Integer origin, Double ruler, Vix rulerVix,
                                   Double activity, List<BarCheck> bars, Vix currentVix, AddView add,
                                   List<SpySlot> spy, List<Notice> spyNotices, List<Vwap.Value> vwap, PriorLevels prior,
                                   Map<SpreadDirection, SideView> sides, Entry entry, ExitCheck exit,
                                   EntryReference storedEntry, String reason, V001Session.State lifecycleState) {
        public DecisionSnapshot {
            bars = List.copyOf(bars);
            spy = List.copyOf(spy);
            spyNotices = List.copyOf(spyNotices);
            vwap = List.copyOf(vwap);
            sides = Map.copyOf(sides);
        }
    }

    private final SessionContext context;
    private final Variant variant;
    private final ExecutionObserver observer;
    /** False when nothing listens, so data that exists only to be observed is not collected. */
    private final boolean observed;
    private final boolean harvestEnabled;
    private final PriorLevels priorLevels;
    private final V001Session lifecycle;
    private final ForwardObservations forward;
    private final List<HistoricalObservations.AddRow> archivedAdd;
    private final HistoricalObservations.SpyArchive archivedSpy;
    private final List<BarEvent> bars = new ArrayList<>();
    private final List<Vix> vix = new ArrayList<>();
    private final List<Listing> listings = new ArrayList<>();
    private final List<Snapshot> valuations = new ArrayList<>();
    private final List<DecisionSnapshot> snapshots = new ArrayList<>();
    private Instant watermark;
    private Long lastRuntimeSequence;
    private Throwable failure;

    public V002Session(SessionContext context, Variant variant, Evidence evidence, Designation designation,
                       List<HistoricalObservations.AddRow> archivedAdd, HistoricalObservations.SpyArchive archivedSpy,
                       Execution execution) {
        this(context,variant,evidence,designation,archivedAdd,archivedSpy,execution,ExecutionObserver.NONE);
    }

    public V002Session(SessionContext context, Variant variant, Evidence evidence, Designation designation,
                       List<HistoricalObservations.AddRow> archivedAdd, HistoricalObservations.SpyArchive archivedSpy,
                       Execution execution, ExecutionObserver observer) {
        this(context,variant,evidence,designation,archivedAdd,archivedSpy,execution,observer,true);
    }

    public V002Session(SessionContext context, Variant variant, Evidence evidence, Designation designation,
                       List<HistoricalObservations.AddRow> archivedAdd, HistoricalObservations.SpyArchive archivedSpy,
                       Execution execution, ExecutionObserver observer, boolean harvestEnabled) {
        this(context,variant,evidence,designation,archivedAdd,archivedSpy,execution,observer,harvestEnabled,null);
    }

    /** {@code priorLevels}, when given, replaces the calculation from {@code context.prior()}. */
    V002Session(SessionContext context, Variant variant, Evidence evidence, Designation designation,
                List<HistoricalObservations.AddRow> archivedAdd, HistoricalObservations.SpyArchive archivedSpy,
                Execution execution, ExecutionObserver observer, boolean harvestEnabled, PriorLevels priorLevels) {
        this.priorLevels = priorLevels;
        this.harvestEnabled = harvestEnabled;
        this.context = Objects.requireNonNull(context);
        this.variant = Objects.requireNonNull(variant);
        Objects.requireNonNull(evidence);
        this.archivedAdd = List.copyOf(archivedAdd);
        this.archivedSpy = archivedSpy;
        this.observer = Objects.requireNonNull(observer);
        this.observed = observer != ExecutionObserver.NONE;
        if (variant.forward() && (!archivedAdd.isEmpty() || archivedSpy != null || evidence == Evidence.MODELED))
            throw new IllegalArgumentException("Historical provenance cannot enter the F path");
        if (!variant.forward() && evidence == Evidence.OBSERVED)
            throw new IllegalArgumentException("Historical availability is modeled");
        emit("session",context);
        forward = variant.forward() ? new ForwardObservations(context.day(), Objects.requireNonNull(designation)) : null;
        lifecycle = new V001Session(context.day(),Source.MODEL,execution,new Policy());
    }

    private void emit(String type, Object data) {
        emitLazily(type,() -> data);
    }

    /** For data that exists only to be observed. */
    private void emitLazily(String type, Supplier<?> data) {
        observer.observe(type,data);
    }

    public RunStatus runStatus() { return failure == null ? RunStatus.ACTIVE : RunStatus.TECHNICALLY_INCOMPLETE; }
    public Throwable quarantineCause() { return failure; }
    public Instant completedWatermark() { return watermark; }
    public V001Session.State state() { return lifecycle.state(); }
    public LocalTime nextDecision() { return lifecycle.nextDecision(); }
    public Instant nextEventTime() { return lifecycle.nextEventTime(); }
    public V001Session.Closure closure() { return lifecycle.closure(); }
    public V001Session.Position position() { return lifecycle.position(); }
    public List<DecisionSnapshot> snapshots() { return List.copyOf(snapshots); }

    /**
     * All records visible through the inclusive watermark, in runtime sequence order. An invalid window is
     * rejected before anything is applied. A failure while applying one leaves the session unusable.
     */
    public List<V001Session.Tick> advanceTo(Instant through, List<Receipt> incoming) {
        if (failure != null) throw new IllegalStateException("Session is quarantined",failure);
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
            var rejection = new IllegalArgumentException(windowReason);
            try {
                emit("rejected_window",new RejectedWindow(through,watermark,incoming,failures,windowReason));
            } catch (RuntimeException | Error observerFailure) {
                rejection.addSuppressed(observerFailure);
                failure = rejection;
            }
            throw rejection;
        }
        try {
            List<Reading> nativeRecords = new ArrayList<>();
            List<Execution.Event> execution = new ArrayList<>();
            for (Receipt recorded : normalized) {
                emit("receipt",recorded);
                lastRuntimeSequence = recorded.runtimeSequence();
                Object value = recorded.projected();
                if (value instanceof Reading reading) {
                    nativeRecords.add(reading);
                    if (reading.symbol() == Symbol.SPY && reading.available().isAfter(cutoff(context.day(),76)))
                        emitLazily("notice",() -> new Notice("SPY_AFTER_FINAL_CUTOFF",null,reading.identity(),
                                reading.recordId(),reading.available()));
                }
                else if (value instanceof ClockNotice notice) forward.clockNotice(notice);
                else if (value instanceof BarEvent bar) bars.add(bar);
                else if (value instanceof Vix point) vix.add(point);
                else if (value instanceof Listing listing) listings.add(listing);
                else if (value instanceof Snapshot snapshot) valuations.add(snapshot);
                else if (value instanceof Execution.Event event) execution.add(event);
            }
            if (forward != null) forward.receive(nativeRecords,through);
            var ticks = lifecycle.advanceTo(through,new V001Session.History(bars,vix,listings,valuations),execution);
            watermark = through;
            return ticks;
        } catch (RuntimeException | Error problem) {
            failure = problem;
            try {
                emitLazily("failure",() -> problem.getClass().getName()+": "+problem.getMessage());
            } catch (RuntimeException | Error observerFailure) {
                if (observerFailure != problem) problem.addSuppressed(observerFailure);
            }
            throw problem;
        }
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
            return new Receipt(r.available(),r.runtimeSequence(),r.evidence(),r.original(),value,r.metadata());
    }
    private static void requireAvailability(Receipt receipt,Instant available) {
        if (!receipt.available().equals(available))
            throw new IllegalArgumentException("Projected availability differs from recorded visibility");
    }

    private final class Policy implements V001Session.GridPolicy {
        private final PressureEvidence pressure = new PressureEvidence(variant,observed);
        private Integer origin;
        private Double ruler;
        private Vix rulerVix;
        private PriorLevels prior;
        private Map<SpreadDirection,SideView> previous;
        private EntryReference entryReference;
        private final List<PressureEvidence.VixConflict> rulerConflicts = new ArrayList<>();

        private Snapshot valuation(V001Session.History history,LocalTime time,Instant cutoff) {
            var choice = Valuations.snapshotAt(history.snapshots(),context.day().at(time),cutoff,Timing.R4.valuationAge(),Source.MODEL);
            if (choice.conflictAt() != null) emitLazily("notice",
                    () -> new Notice("VALUATION_SNAPSHOT_CONFLICT",choice.conflictAt().toString(),null,null,cutoff));
            if (choice.snapshot() != null) emit("valuation",choice.snapshot());
            return choice.snapshot();
        }

        @Override public LocalTime lastEntry() { return LAST_ENTRY; }
        @Override public LocalTime lastGrid() { return LATE_CHECK; }
        @Override public BigDecimal selectionCap() { return TradingDecisions.CREDIT_CAP; }

        @Override
        public Directive evaluate(LocalTime time, Instant cutoff, V001Session.State state,
                                  V001Session.Position position,V001Session.History history,List<BarCheck> checks) {
            int slot = checks.size();
            if (slot < 6) return new Directive(Action.NONE,null,null,null);
            String reason = null;
            Action action = Action.NONE;
            List<PressureEvidence.VixWindow> vixWindows = observed ? new ArrayList<>() : null;
            if (slot == 6) {
                origin = SessionInputs.openingOrigin(checks.get(0).status(),checks.get(1).status());
                rulerVix = PressureEvidence.vixWindow(history.vix(),"RULER",context.day().at(LocalTime.of(9,35)),
                        context.day().at(LocalTime.of(9,55)),cutoff,true,rulerConflicts,vixWindows);
                prior = priorLevels != null ? priorLevels : PriorLevels.from(context.prior());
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
            Vix current = PressureEvidence.vixWindow(history.vix(),"CURRENT",end(context.day(),slot).minusSeconds(600),
                    cutoff,cutoff,false,vixConflicts,vixWindows);
            AddView add = null;
            List<SpySlot> spy = List.of();
            HistoricalObservations.SpyEvaluation historicalSpy = null;
            ForwardObservations.SpyEvaluation forwardSpy = null;
            List<Notice> spyNotices = List.of();
            List<Vwap.Value> vwaps = List.of();
            if (variant.participation()) {
                if (origin != null) add = variant.forward() ? forward.addAt(slot,origin)
                        : HistoricalObservations.addAt(context.day(),variant,archivedAdd,origin,slot);
                if (variant.forward()) {
                    forwardSpy = forward.spyEvaluationAt(slot);
                    spy = forwardSpy.slots();
                }
                else {
                    historicalSpy = HistoricalObservations.evaluateSpy(context.day(),archivedSpy,slot);
                    spy = historicalSpy.slots();
                }
                if (variant.forward()) spyNotices = forward.spyNoticesAt(slot,spy);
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
                        activity,lateWarnings,selectedValuation,state == V001Session.State.LATE_HOLD,harvestEnabled);
                if (exit.markUnavailable()) emitLazily("notice",
                        () -> new Notice(slot == 76 ? "LATE_CHECK_UNAVAILABLE(R1)" : "EXIT_CHECK_UNAVAILABLE",null,null,null,cutoff));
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
                        emitLazily("notice",() -> new Notice("WAIT_NO_VALUATION",null,null,null,cutoff));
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
                    views,entry,exit,entryReference,reason,state);
            snapshots.add(decision);
            emit("decision",decision);
            if (observed) emit("vix_windows",vixWindows);
            if (forwardSpy != null) emit("spy_evaluation",forwardSpy);
            if (historicalSpy != null) emit("spy_evaluation",historicalSpy);
            return new Directive(action,sharedReason(reason,action),pair,entrySpot);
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
            emitLazily("timer",() -> new Timer(kind,order));
        }

        @Override public void lifecycleAudit(Supplier<V001Session.LifecycleAudit> audit) {
            emitLazily("lifecycle",audit);
        }
    }
}
