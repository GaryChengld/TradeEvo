package com.tradeevo.strategies.spxv002;

import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalTime;
import java.util.ArrayList;
import java.util.EnumMap;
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
            if (original instanceof com.fasterxml.jackson.databind.JsonNode json) original = json.deepCopy();
        }
        @Override public Object original() {
            return original instanceof com.fasterxml.jackson.databind.JsonNode json ? json.deepCopy() : original;
        }
    }
    public record Timer(String name, Execution.Order order) {}
    public record FillFee(String fillId, BigDecimal dollars, Instant available, Evidence evidence) {}
    public record FinalMarket(List<BarCheck> bars, List<BarException> exceptions) {
        public FinalMarket { bars = List.copyOf(bars); exceptions = List.copyOf(exceptions); }
    }
    public record PriorContext(SessionContext session, PriorLevels levels) {}
    public record UnresolvedSpy(List<Integer> slots) { public UnresolvedSpy { slots = List.copyOf(slots); } }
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
    public record AccountingChange(String clock, V001Session.State before, V001Session.State after,
                                   V001Session.Position position, Map<Leg,Integer> exposure,
                                   V001Session.Closure closure, EntryReference entry, boolean allowanceUsed,
                                   List<V001Session.Note> causes, Map<String, FillLedger.Fill<Leg>> fills,
                                   BigDecimal signedProceeds) {
        public AccountingChange {
            exposure = Map.copyOf(exposure);
            causes = List.copyOf(causes);
            fills = Map.copyOf(fills);
        }
    }

    private final SessionContext context;
    private final Variant variant;
    private final Evidence evidence;
    private final V002Journal journal;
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
    private boolean finalMarketRecorded;

    public V002Session(SessionContext context, V002Journal.Identity identity, Evidence evidence,
                       Designation designation, List<HistoricalObservations.AddRow> archivedAdd,
                       HistoricalObservations.SpyArchive archivedSpy, Execution execution, V002Journal journal) {
        this.context = Objects.requireNonNull(context);
        this.variant = identity.variant();
        this.evidence = Objects.requireNonNull(evidence);
        this.archivedAdd = List.copyOf(archivedAdd);
        this.archivedSpy = archivedSpy;
        this.journal = Objects.requireNonNull(journal);
        if (variant.forward() && (!archivedAdd.isEmpty() || archivedSpy != null || evidence == Evidence.MODELED))
            throw new IllegalArgumentException("Historical provenance cannot enter the F path");
        if (!variant.forward() && evidence == Evidence.OBSERVED)
            throw new IllegalArgumentException("Historical availability is modeled");
        journal.append(V002Journal.Requirement.R6,null,null,null,null,evidence,identity);
        journal.append(V002Journal.Requirement.R11,null,null,null,null,evidence,context);
        if (variant.forward()) forward = new ForwardObservations(context.day(), Objects.requireNonNull(designation),journal);
        else {
            forward = null;
            for (var row : archivedAdd)
                journal.append(V002Journal.Requirement.R1,row.label().plusSeconds(90),null,null,null,evidence,row);
            if (archivedSpy != null) {
                journal.append(V002Journal.Requirement.R4,null,null,null,null,evidence,archivedSpy);
                for (var row : archivedSpy.rows())
                    journal.append(V002Journal.Requirement.R1,null,null,null,null,evidence,row);
            }
        }
        lifecycle = new V001Session(context.day(),Source.MODEL,execution,new Policy());
    }

    public V001Session.State state() { return lifecycle.state(); }
    public LocalTime nextDecision() { return lifecycle.nextDecision(); }
    public Instant nextEventTime() { return lifecycle.nextEventTime(); }
    public V001Session.Closure closure() { return lifecycle.closure(); }
    public List<DecisionSnapshot> snapshots() { return List.copyOf(snapshots); }

    /** All records visible through the inclusive watermark, in runtime sequence order. */
    public List<V001Session.Tick> advanceTo(Instant through, List<Receipt> incoming) {
        if (watermark != null && through.isBefore(watermark))
            throw new IllegalArgumentException("Watermark moved backward");
        List<Reading> nativeRecords = new ArrayList<>();
        List<Execution.Event> execution = new ArrayList<>();
        for (Receipt r : incoming) {
            if (r.available() == null || r.available().isAfter(through)
                    || (watermark != null && !r.available().isAfter(watermark))
                    || (lastRuntimeSequence != null && r.runtimeSequence() <= lastRuntimeSequence))
                throw new IllegalArgumentException("Incomplete or unordered receipt window");
            Objects.requireNonNull(r.original());
            lastRuntimeSequence = r.runtimeSequence();
            Object value = r.projected();
            V002Journal.Requirement category = r.category() == null ? V002Journal.Requirement.R1 : r.category();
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
                category = V002Journal.Requirement.R7;
            } else if (value instanceof Snapshot snapshot) {
                requireAvailability(r,snapshot.completed());
                category = V002Journal.Requirement.R7;
            } else if (value instanceof Execution.Event event) {
                requireAvailability(r,event.available());
                category = event instanceof Execution.Settlement ? V002Journal.Requirement.R10 : V002Journal.Requirement.R8;
            } else if (value instanceof FillFee fee) {
                requireAvailability(r,fee.available());
                category = V002Journal.Requirement.R9;
            }
            Instant occurred = value instanceof Execution.Event event ? event.occurred() : null;
            Long providerSequence = value instanceof Execution.Event event ? event.sequence() : null;
            Receipt recorded = new Receipt(r.available(),r.runtimeSequence(),r.evidence(),r.original(),value,r.metadata(),category);
            journal.append(category,r.available(),r.runtimeSequence(),occurred,providerSequence,r.evidence(),recorded);
            journal.append(V002Journal.Requirement.R2,r.available(),r.runtimeSequence(),occurred,providerSequence,r.evidence(),recorded);
            if (value instanceof Reading reading) nativeRecords.add(reading);
            else if (value instanceof ClockNotice notice) forward.clockNotice(notice);
            else if (value instanceof BarEvent bar) bars.add(bar);
            else if (value instanceof Vix point) vix.add(point);
            else if (value instanceof Listing listing) listings.add(listing);
            else if (value instanceof Snapshot snapshot) valuations.add(snapshot);
            else if (value instanceof Execution.Event event) execution.add(event);
        }
        if (forward != null) forward.receive(nativeRecords,through);
        var ticks = lifecycle.advanceTo(through,new V001Session.History(bars,vix,listings,valuations),execution);
        if (!finalMarketRecorded && context.day().day() == Day.NORMAL
                && !through.isBefore(context.day().at(LocalTime.of(16,10)))) {
            var finalBars = new SessionInputs.Bars(context.day(),Timing.R4.barGrace());
            finalBars.advance(LocalTime.of(16,0),context.day().at(LocalTime.of(16,10)),bars);
            journal.append(V002Journal.Requirement.R11,context.day().at(LocalTime.of(16,10)),null,null,null,evidence,
                    new FinalMarket(finalBars.checks(),finalBars.exceptions()));
            finalMarketRecorded = true;
        }
        watermark = through;
        return ticks;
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

        private Snapshot valuation(V001Session.History history,LocalTime time,Instant cutoff) {
            var choice = Valuations.snapshotAt(history.snapshots(),context.day().at(time),cutoff,Timing.R4.valuationAge(),Source.MODEL);
            if (choice.conflictAt() != null) journal.append(V002Journal.Requirement.R7,cutoff,null,null,null,evidence,
                    new Notice("VALUATION_SNAPSHOT_CONFLICT",choice.conflictAt().toString(),null,null,cutoff));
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
            if (slot == 6) {
                origin = SessionInputs.openingOrigin(checks.get(0).status(),checks.get(1).status());
                rulerVix = SessionInputs.vixAt(history.vix(),context.day().at(LocalTime.of(9,35)),
                        context.day().at(LocalTime.of(9,55)),cutoff,true,ignored -> {});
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
            Vix current = SessionInputs.vixAt(history.vix(),end(context.day(),slot).minusSeconds(600),
                    cutoff,cutoff,false,ignored -> {});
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
                    views,entry,exit,entryReference,reason,state);
            snapshots.add(decision);
            journal.append(V002Journal.Requirement.R5,cutoff,null,null,null,evidence,decision);
            if (slot == 76 && variant.participation() && !spy.isEmpty()) {
                List<Integer> unresolved = new ArrayList<>();
                for (int j = 1; j <= spy.size(); j++)
                    if (spy.get(j-1).state() == SpyState.SPY_PENDING) unresolved.add(j);
                journal.append(V002Journal.Requirement.R1,cutoff,null,null,null,evidence,new UnresolvedSpy(unresolved));
            }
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
            journal.append(V002Journal.Requirement.R3,at,null,null,null,evidence,new Timer(kind,order));
        }
        @Override public void lifecycle(String clock,Instant at,V001Session.State before,V001Session.State after,
                                        V001Session.Position position,Map<Leg,Integer> exposure,V001Session.Closure closure,
                                        List<V001Session.OrderEvent> events,List<V001Session.Note> notes,
                                        Map<String,FillLedger.Fill<Leg>> fills,BigDecimal proceeds) {
            for (var event : events)
                journal.append(event.type() == V001Session.OrderEventType.SETTLEMENT ? V002Journal.Requirement.R10
                        : V002Journal.Requirement.R8,at,null,null,null,evidence,event);
            if (position != null || !exposure.isEmpty() || events.stream().anyMatch(e -> e.report() != null
                    && !e.report().fills().isEmpty())) allowanceUsed = true;
            journal.append(V002Journal.Requirement.R9,at,null,null,null,evidence,
                    new AccountingChange(clock,before,after,position,exposure,closure,entryReference,allowanceUsed,notes,fills,proceeds));
            if (closure != null) journal.append(V002Journal.Requirement.R10,at,null,null,null,evidence,closure);
        }
    }
}
