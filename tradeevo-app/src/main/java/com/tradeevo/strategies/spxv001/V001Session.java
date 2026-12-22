package com.tradeevo.strategies.spxv001;

import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.time.LocalTime;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.PriorityQueue;

import com.fasterxml.jackson.annotation.JsonProperty;
import com.tradeevo.execution.FillLedger;
import com.tradeevo.market.CausalSwings;
import com.tradeevo.market.CausalSwings.Pivot;
import com.tradeevo.market.MarketStructure;
import com.tradeevo.market.Ohlc;
import com.tradeevo.pricing.OptionType;
import com.tradeevo.pricing.SpreadDirection;
import com.tradeevo.strategies.spxv001.EntryEvaluation.Decision;
import com.tradeevo.strategies.spxv001.EntryEvaluation.Reason;
import com.tradeevo.strategies.spxv001.EntryEvaluation.Ruler;
import com.tradeevo.strategies.spxv001.Execution.Action;
import com.tradeevo.strategies.spxv001.Execution.Event;
import com.tradeevo.strategies.spxv001.Execution.Exposure;
import com.tradeevo.strategies.spxv001.Execution.Order;
import com.tradeevo.strategies.spxv001.Execution.Report;
import com.tradeevo.strategies.spxv001.Execution.Settlement;
import com.tradeevo.strategies.spxv001.SessionInputs.BarEvent;
import com.tradeevo.strategies.spxv001.SessionInputs.BarStatus;
import com.tradeevo.strategies.spxv001.SessionInputs.CalendarDay;
import com.tradeevo.strategies.spxv001.SessionInputs.Day;
import com.tradeevo.strategies.spxv001.SessionInputs.Timing;
import com.tradeevo.strategies.spxv001.SessionInputs.Vix;
import com.tradeevo.strategies.spxv001.Valuations.Leg;
import com.tradeevo.strategies.spxv001.Valuations.Listing;
import com.tradeevo.strategies.spxv001.Valuations.Mark;
import com.tradeevo.strategies.spxv001.Valuations.Pair;
import com.tradeevo.strategies.spxv001.Valuations.Series;
import com.tradeevo.strategies.spxv001.Valuations.Snapshot;
import com.tradeevo.strategies.spxv001.Valuations.Source;

import static com.tradeevo.strategies.spxv001.SessionInputs.*;

/** V001 r5 draft. Runs through the explicit technical harness. */
public final class V001Session {
    public static final String STRATEGY_ID = "spx-0dte-credit-spread";
    public static final String VERSION = "V001";
    public static final String REVISION = "r5";
    public static final String SOURCE_COMMIT = "86e93134bd6f8049b7bee9fe99409039dc88ebb0";

    public enum State { OBSERVE, SEEK, ENTRY_PENDING, IN_POSITION, EXIT_PENDING, EXCEPTION, CLOSED, DONE_NO_TRADE, LATE_HOLD }
    public enum OrderEventType { SUBMIT, STATUS, CANCEL_REQUEST, SETTLEMENT }
    public enum InitPath {
        BAR1(1), BAR2_FALLBACK(2), NOT_INITIALIZED(null);

        private final Integer origin;

        InitPath(Integer origin) {
            this.origin = origin;
        }
    }

    /** Accumulated evidenced data. Future observations and arrivals are excluded at each decision. */
    public record History(List<BarEvent> bars, List<Vix> vix, List<Listing> listings, List<Snapshot> snapshots) {
        public History {
            bars = List.copyOf(bars);
            vix = List.copyOf(vix);
            listings = List.copyOf(listings);
            snapshots = List.copyOf(snapshots);
        }
    }

    public record OrderEvent(OrderEventType type, Instant at, Order order, Report report, Settlement settlement) {}
    public record Note(Reason reason, LocalTime attributedTo) {}
    public record InputIssue(Reason reason, Instant observed) {}
    public record Position(Pair pair, BigDecimal credit, BigDecimal entryCosts, Instant filled,
                           Instant fillAvailable, LocalTime entryDecision, Pivot pivot, double entrySpot) {
        public BigDecimal target() { return credit.multiply(new BigDecimal("0.30")); }
        public BigDecimal stop() { return credit.multiply(new BigDecimal("2.00")); }
    }
    public record ExitCheck(Instant nominal, Instant cutoff, Mark mark, Reason trigger, Instant firstViolationBar,
                            boolean barsComplete, Double spot, Valuations.Comparison valuationComparison,
                            Duration valuationOffset) {}
    public record Closure(Reason reason, Reason originalTrigger, BigDecimal debit, BigDecimal gross, BigDecimal net,
                          Instant terminalAt, BigDecimal settlementSpot, Instant settlementAvailable,
                          Execution.SettlementSource settlementSource, List<Settlement> settlementsApplied,
                          Map<Leg, Integer> settledExposure) {
        public Closure {
            settlementsApplied = List.copyOf(settlementsApplied);
            settledExposure = Map.copyOf(settledExposure);
        }
    }
    public record Tick(Instant nominal, Instant cutoff, State before, State after, Decision entry,
                       List<BarCheck> bars, List<BarException> dataExceptions, List<Note> notes,
                       List<OrderEvent> orderEvents, Position position, ExitCheck exit, Closure closure,
                       List<InputIssue> inputIssues, List<Closure> superseded, Map<Leg, Integer> exposure,
                       boolean executionBlocked, @JsonProperty("init_path") InitPath initPath,
                       Integer f, BarStatus bar1Status, BarStatus bar2Status) {
        public Tick {
            bars = List.copyOf(bars);
            dataExceptions = List.copyOf(dataExceptions);
            notes = List.copyOf(notes);
            orderEvents = List.copyOf(orderEvents);
            inputIssues = List.copyOf(inputIssues);
            superseded = List.copyOf(superseded);
            exposure = Map.copyOf(exposure);
        }
    }

    private static final class TrackedOrder {
        final Order order;
        final Map<Leg, Integer> filled = new HashMap<>();
        final Map<Leg, Integer> signed = new HashMap<>();
        BigDecimal proceeds = BigDecimal.ZERO;
        BigDecimal costs;
        Instant finalAt;
        Instant cancellationAt;
        boolean expiryFired;

        TrackedOrder(Order order) {
            this.order = order;
        }
    }

    private record EventKey(Instant available, long sequence) {}

    /** Read-only accounting view of the already reconciled orders. */
    public record OrderAccounting(Order order, Map<Leg,Integer> filled, Map<Leg,Integer> signed,
                                  BigDecimal proceeds, BigDecimal costs, Instant finalAt,
                                  Instant cancellationAt, boolean expiryFired) {
        public OrderAccounting { filled = Map.copyOf(filled); signed = Map.copyOf(signed); }
    }
    public record LifecycleCause(String clock, LocalTime nominal, Event event, String timer, Order timerOrder) {}
    public record StateTransition(State before,State after) {}
    /** Actual intermediate mutations of the shared ledger, emitted only for a grid-policy observer. */
    public record ReconciliationBoundary(long sequence,LifecycleCause cause,Instant at,String disposition,
                                         Order order,FillLedger.Fill<Leg> fill,Closure supersededClosure,State state,
                                         Position position,Order entryOrder,Reason originalExitReason,boolean executionBlocked,
                                         Map<Leg,Integer> exposure,Map<String,FillLedger.Fill<Leg>> fills,
                                         BigDecimal proceeds,List<OrderAccounting> orders,Closure closure) {
        public ReconciliationBoundary {
            exposure=Map.copyOf(exposure); fills=Map.copyOf(fills); orders=List.copyOf(orders);
        }
    }
    /** In-memory evidence after an interrupted call; does not attest provider-side order outcomes. */
    public record PartialLifecycleEvidence(Instant completedWatermark,State state,LocalTime nextDecision,
                                          boolean executionBlocked,boolean closeProcessed, int receivedEventCount,
                                          List<Event> queuedEvents,List<OrderEvent> currentOrderEvents,List<Note> currentNotes,
                                          List<OrderAccounting> orders,Map<Leg,Integer> exposure,
                                          Map<String,FillLedger.Fill<Leg>> fills,BigDecimal proceeds,Closure closure,
                                          List<StateTransition> transitions,LifecycleCause activeCause,ReconciliationBoundary lastBoundary) {
        public PartialLifecycleEvidence {
            queuedEvents = List.copyOf(queuedEvents); currentOrderEvents = List.copyOf(currentOrderEvents);
            currentNotes = List.copyOf(currentNotes); orders = List.copyOf(orders); exposure = Map.copyOf(exposure);
            fills = Map.copyOf(fills); transitions = List.copyOf(transitions);
        }
    }
    public record LifecycleAudit(LifecycleCause cause, Instant at, State before, State after, Position position,
                                 Map<Leg,Integer> exposure, Closure closure, List<OrderEvent> events,
                                 List<Note> notes, Map<String,FillLedger.Fill<Leg>> fills, BigDecimal proceeds,
                                 List<OrderAccounting> orders, List<Closure> superseded, Reason originalExitReason,
                                 List<StateTransition> transitions) {
        public LifecycleAudit {
            exposure = Map.copyOf(exposure); events = List.copyOf(events); notes = List.copyOf(notes);
            fills = Map.copyOf(fills); orders = List.copyOf(orders); superseded = List.copyOf(superseded);
            transitions = List.copyOf(transitions);
        }
    }

    /** Strategy-specific grid decisions; the existing lifecycle remains the sole order and fill owner. */
    public interface GridPolicy {
        enum Action { NONE, SEEK, DONE_NO_TRADE, ENTER, EXIT, HOLD }
        record Directive(Action action, Reason reason, Pair pair, Double entrySpot) {}
        LocalTime lastEntry();
        LocalTime lastGrid();
        /** Outcome label for a position held past the exit grid; only a research comparator overrides it. */
        default Reason heldSettlementOutcome() { return Reason.SETTLED_LATE_HOLD; }
        BigDecimal selectionCap();
        Directive evaluate(LocalTime nominal, Instant cutoff, State state, Position position,
                           History history, List<BarCheck> bars);
        default void marketIssues(List<BarException> exceptions) {}
        default void timer(String kind, Instant at, Order order) {}
        default void lifecycle(String clock, Instant at, State before, State after, Position position,
                               Map<Leg, Integer> exposure, Closure closure, List<OrderEvent> orderEvents,
                               List<Note> notes, Map<String, FillLedger.Fill<Leg>> fills,
                               BigDecimal proceeds) {}
        default void reconciliation(ReconciliationBoundary boundary) {}
        default void lifecycleAudit(LifecycleAudit audit) {
            lifecycle(audit.cause().clock(),audit.at(),audit.before(),audit.after(),audit.position(),audit.exposure(),
                    audit.closure(),audit.events(),audit.notes(),audit.fills(),audit.proceeds());
        }
    }

    private final CalendarDay calendar;
    private final Source source;
    private final Execution execution;
    private final GridPolicy gridPolicy;
    private final Bars bars;
    private final Instant closeTime;
    private final FillLedger<Leg> ledger = new FillLedger<>();
    private final Map<Long, TrackedOrder> orders = new LinkedHashMap<>();
    private final Map<EventKey, Event> received = new HashMap<>();
    private final Map<Series, Settlement> settlements = new LinkedHashMap<>();
    private final PriorityQueue<Event> events = new PriorityQueue<>(Comparator.comparing(Event::available)
            .thenComparingLong(Event::sequence));
    private final List<OrderEvent> orderEvents = new ArrayList<>();
    private final List<Note> notes = new ArrayList<>();
    private final List<StateTransition> stateTransitions = new ArrayList<>();
    private LifecycleCause activeAuditCause;
    private Instant activeAuditAt;
    private long reconciliationSequence;
    private ReconciliationBoundary lastReconciliationBoundary;
    private final List<InputIssue> inputIssues = new ArrayList<>();
    private final List<Closure> superseded = new ArrayList<>();
    private State state = State.OBSERVE;
    private Instant through;
    private LocalTime next;
    private boolean closeProcessed;
    private boolean executionBlocked;
    private int exceptionsSeen;
    private InitPath initPath = InitPath.NOT_INITIALIZED;
    private boolean openingMissingLogged;
    private Ruler ruler;
    private CausalSwings swings;
    private long sequence;
    private Order entryOrder;
    private Decision entryIntent;
    private Double policyEntrySpot;
    private Position position;
    private ExitCheck exit;
    private Reason exitReason;
    private Closure closure;

    public V001Session(CalendarDay calendar, Source source, Execution execution) {
        this(calendar, source, execution, null);
    }

    public V001Session(CalendarDay calendar, Source source, Execution execution, GridPolicy gridPolicy) {
        this.calendar = Objects.requireNonNull(calendar);
        this.source = Objects.requireNonNull(source);
        this.execution = Objects.requireNonNull(execution);
        this.gridPolicy = gridPolicy;
        this.bars = new Bars(calendar, Timing.R4.barGrace());
        this.closeTime = calendar.at(CLOSE);
        this.next = calendar.day() == Day.CLOSED ? null : OPEN.plusMinutes(5);
    }

    public State state() {
        return state;
    }

    public LocalTime nextDecision() {
        return next;
    }

    public Closure closure() {
        return closure;
    }

    /** The completed processing watermark; a failed advance need not leave the lifecycle unchanged. */
    public Instant completedWatermark() { return through; }
    public List<StateTransition> pendingStateTransitions() { return List.copyOf(stateTransitions); }
    public PartialLifecycleEvidence partialLifecycleEvidence() {
        return new PartialLifecycleEvidence(through,state,next,executionBlocked,closeProcessed,received.size(),
                events.stream().sorted(Comparator.comparing(Event::available).thenComparingLong(Event::sequence)).toList(),
                orderEvents,notes,orderAccounting(),ledger.exposure(),ledger.fills(),ledger.proceeds(),closure,stateTransitions,
                activeAuditCause,lastReconciliationBoundary);
    }

    /** Next grid, order timer, settlement or queued execution time. */
    public Instant nextEventTime() { return nextInstant(); }

    public Tick advance(History history) {
        if (next == null) {
            throw new IllegalStateException("No evaluation is scheduled");
        }
        return advanceTo(gridAt(next), history, List.of()).getLast();
    }

    /**
     * Drive the clocks through an inclusive watermark. All arrivals through the watermark must be supplied
     * before it advances. Future events may be queued but do not affect state before their availability.
     */
    public List<Tick> advanceTo(Instant cutoff, History history, List<? extends Event> arrivals) {
        if (through != null && cutoff.isBefore(through)) {
            throw new IllegalArgumentException("Event watermark must be monotonic");
        }
        if (calendar.day() != Day.NORMAL && !arrivals.isEmpty()) {
            throw new IllegalArgumentException("Non-trading sessions do not accept strategy execution events");
        }
        for (Event event : arrivals) {
            EventKey key = new EventKey(event.available(), event.sequence());
            Event prior = received.get(key);
            if (prior == null) {
                if (through != null && !event.available().isAfter(through)) {
                    throw new IllegalArgumentException("An event arrived behind a completed watermark");
                }
                received.put(key, event);
                events.add(event);
            } else if (!prior.equals(event)) {
                throw new IllegalArgumentException("Conflicting events share the same availability and sequence");
            }
        }

        List<Tick> ticks = new ArrayList<>();
        Instant at;
        while ((at = nextInstant()) != null && !at.isAfter(cutoff)) {
            Instant now = at;
            State before = state;
            notes.clear();
            orderEvents.clear();
            inputIssues.clear();
            superseded.clear();
            exit = null;
            stateTransitions.clear();
            while (!events.isEmpty() && events.peek().available().equals(at)) {
                Event event = events.remove();
                State previous = state;
                int start = orderEvents.size();
                int noteStart = notes.size();
                int supersededStart = superseded.size();
                var cause = new LifecycleCause(event instanceof Settlement ? "X2" : "E",null,event,null,null);
                beginAudit(cause,at);
                apply(event, at);
                recordLifecycle(cause,at,previous,start,noteStart,supersededStart);
            }
            List<TrackedOrder> due = unfinalOrders().stream()
                    .filter(order -> !order.expiryFired && !order.order.validUntil().isAfter(now))
                    .sorted(Comparator.comparing(order -> order.order.validUntil())).toList();
            for (TrackedOrder order : due) {
                if (gridPolicy != null) gridPolicy.timer("ORDER_EXPIRY", at, order.order);
                int start = orderEvents.size();
                int noteStart = notes.size();
                int supersededStart = superseded.size();
                State previous = state;
                var cause = new LifecycleCause("TIMER",null,null,"ORDER_EXPIRY",order.order);
                beginAudit(cause,at);
                order.expiryFired = true;
                reconciliationBoundary("ORDER_EXPIRY",order.order,null,null);
                requestCancel(order, at, false);
                recordLifecycle(cause,at,previous,start,noteStart,supersededStart);
            }
            if (!closeProcessed && at.equals(closeTime)) {
                if (gridPolicy != null) gridPolicy.timer("SESSION_CLOSE", at, null);
                int start = orderEvents.size();
                int noteStart = notes.size();
                int supersededStart = superseded.size();
                State previous = state;
                var cause = new LifecycleCause("TIMER",null,null,"SESSION_CLOSE",null);
                beginAudit(cause,at);
                closeProcessed = true;
                for (TrackedOrder order : unfinalOrders()) {
                    requestCancel(order, at, true);
                }
                completeIfPossible(at);
                recordLifecycle(cause,at,previous,start,noteStart,supersededStart);
            }
            LocalTime grid = next != null && gridAt(next).equals(at) ? next : null;
            if (grid != null && gridPolicy != null) gridPolicy.timer("GRID_CUTOFF", at, null);
            State beforeGrid = state;
            int start = orderEvents.size();
            int noteStart = notes.size();
            int supersededStart = superseded.size();
            LifecycleCause gridCause = grid==null ? null : new LifecycleCause("D",grid,null,null,null);
            if (gridCause!=null) beginAudit(gridCause,at);
            Decision entry = grid == null ? null : evaluateGrid(grid, at, history);
            if (grid != null) recordLifecycle(gridCause,at,beforeGrid,start,noteStart,supersededStart);
            ticks.add(tick(grid, at, before, entry));
        }
        through = cutoff;
        return List.copyOf(ticks);
    }

    private void recordLifecycle(LifecycleCause cause, Instant at, State before, int eventStart, int noteStart,
                                 int supersededStart) {
        if (gridPolicy == null) return;
        gridPolicy.lifecycleAudit(new LifecycleAudit(cause,at,before,state,position,ledger.exposure(),closure,
                orderEvents.subList(eventStart,orderEvents.size()),notes.subList(noteStart,notes.size()),ledger.fills(),
                ledger.proceeds(),orderAccounting(),superseded.subList(supersededStart,superseded.size()),exitReason,stateTransitions));
        stateTransitions.clear();
        activeAuditCause=null;
        activeAuditAt=null;
    }

    private void beginAudit(LifecycleCause cause,Instant at) {
        if (gridPolicy==null) return;
        activeAuditCause=cause;
        activeAuditAt=at;
    }

    private void reconciliationBoundary(String disposition,Order order,FillLedger.Fill<Leg> fill,Closure supersededClosure) {
        if (gridPolicy==null) return;
        lastReconciliationBoundary = new ReconciliationBoundary(++reconciliationSequence,activeAuditCause,activeAuditAt,
                disposition,order,fill,supersededClosure,state,position,entryOrder,exitReason,executionBlocked,
                ledger.exposure(),ledger.fills(),ledger.proceeds(),orderAccounting(),closure);
        gridPolicy.reconciliation(lastReconciliationBoundary);
    }

    private List<OrderAccounting> orderAccounting() {
        return orders.values().stream().map(o -> new OrderAccounting(o.order,o.filled,o.signed,o.proceeds,
                o.costs,o.finalAt,o.cancellationAt,o.expiryFired)).toList();
    }

    private void transitionTo(State nextState) {
        boolean changed = state != nextState;
        if (gridPolicy != null && changed) stateTransitions.add(new StateTransition(state,nextState));
        state = nextState;
        if (changed) reconciliationBoundary("STATE_TRANSITION",null,null,null);
    }

    private Instant nextInstant() {
        Instant at = next == null ? null : gridAt(next);
        if (calendar.day() == Day.NORMAL && !closeProcessed) at = earlier(at, closeTime);
        if (!events.isEmpty()) at = earlier(at, events.peek().available());
        for (TrackedOrder order : unfinalOrders()) {
            if (!order.expiryFired) at = earlier(at, order.order.validUntil());
        }
        return at;
    }

    private static Instant earlier(Instant a, Instant b) {
        return a == null || b.isBefore(a) ? b : a;
    }

    private Instant gridAt(LocalTime nominal) {
        return calendar.at(nominal).plus(Timing.R4.evaluationDelay());
    }

    private Decision evaluateGrid(LocalTime time, Instant cutoff, History history) {
        LocalTime lastGrid = gridPolicy == null ? TIME_EXIT : gridPolicy.lastGrid();
        next = time.isBefore(lastGrid) ? time.plusMinutes(5) : null;
        if (calendar.day() == Day.EARLY_CLOSE) {
            next = null;
            transitionTo(State.DONE_NO_TRADE);
            note(Reason.NO_TRADE_EARLY_CLOSE, time);
            return null;
        }
        bars.advance(time, cutoff, history.bars());
        if (gridPolicy != null) {
            if (!executionBlocked) {
                gridPolicy.marketIssues(bars.exceptions());
                applyDirective(gridPolicy.evaluate(time, cutoff, state, position, history, bars.checks()), time, cutoff);
            }
            return null;
        }
        if (!openingMissingLogged && bars.status(0) == BarStatus.MISSING) {
            note(Reason.OPENING_BAR_MISSING, time);
            openingMissingLogged = true;
        }
        if (time.equals(FIRST_ENTRY)) {
            initializeRuler(cutoff, history.vix());
            transitionTo(State.SEEK);
        }
        int originOffset = initPath.origin == null ? 0 : initPath.origin - 1;
        List<Ohlc> prefix = bars.prefix(originOffset);
        if (swings != null) {
            while (swings.size() < prefix.size()) swings.append(prefix.get(swings.size()));
        }
        if (executionBlocked) return null;
        if (state == State.IN_POSITION) {
            checkExit(time, cutoff, snapshot(time, cutoff, history));
        }
        if (state == State.ENTRY_PENDING) {
            note(Reason.WAIT_ENTRY_PENDING, entryOrder.nominal());
        }
        if (state != State.SEEK || time.isBefore(FIRST_ENTRY) || time.isAfter(LAST_ENTRY)) return null;
        Vix vix = vixAt(history.vix(), calendar.at(time).minus(Duration.ofMinutes(10)), cutoff, cutoff, false,
                o -> inputIssue(Reason.VIX_OBS_CONFLICT, o));
        var checks = bars.checks();
        Decision entry = EntryEvaluation.evaluate(time, cutoff, checks.subList(originOffset, checks.size()), prefix,
                initPath.origin, ruler, swings, vix,
                history.listings(), () -> snapshot(time, cutoff, history), calendar.date());
        note(entry.primary(), time);
        if (entry.enters()) {
            entryIntent = entry;
            transitionTo(State.ENTRY_PENDING);
            var pair = entry.selected().pair();
            entryOrder = submit(Action.SELL_LIMIT, pair, time, cutoff, spreadLegs(pair, -1));
        } else if (entry.primary() == Reason.NO_TRADE_NO_RULER || entry.primary() == Reason.NO_TRADE_DATA_GAP) {
            transitionTo(State.DONE_NO_TRADE);
        } else if (time.equals(LAST_ENTRY)) {
            expireWindow(time);
        }
        return entry;
    }

    private void applyDirective(GridPolicy.Directive directive, LocalTime time, Instant cutoff) {
        if (directive.reason() != null) note(directive.reason(), time);
        switch (directive.action()) {
            case NONE -> { }
            case SEEK -> {
                if (state != State.OBSERVE) throw new IllegalStateException("Unexpected initialization");
                transitionTo(State.SEEK);
            }
            case DONE_NO_TRADE -> {
                if (state != State.OBSERVE && state != State.SEEK) throw new IllegalStateException("Unexpected no-trade transition");
                transitionTo(State.DONE_NO_TRADE);
                if (time.equals(gridPolicy.lastEntry()) && directive.reason() != Reason.NO_TRADE_DATA_GAP)
                    note(Reason.NO_TRADE_WINDOW_EXPIRED, time);
            }
            case ENTER -> {
                if (state != State.SEEK || time.isAfter(gridPolicy.lastEntry())) throw new IllegalStateException("Unexpected entry intent");
                policyEntrySpot = directive.entrySpot();
                transitionTo(State.ENTRY_PENDING);
                entryOrder = submit(Action.SELL_LIMIT, directive.pair(), time, cutoff, spreadLegs(directive.pair(), -1));
            }
            case EXIT -> {
                if (state != State.IN_POSITION && state != State.LATE_HOLD) throw new IllegalStateException("Unexpected exit intent");
                exitReason = Objects.requireNonNull(directive.reason());
                transitionTo(State.EXIT_PENDING);
                submit(Action.BUY_TO_CLOSE, position.pair(), time, cutoff, spreadLegs(position.pair(), 1));
            }
            case HOLD -> {
                if (state != State.IN_POSITION || !time.equals(TIME_EXIT)) throw new IllegalStateException("Unexpected late hold");
                transitionTo(State.LATE_HOLD);
            }
        }
    }

    private Snapshot snapshot(LocalTime time, Instant cutoff, History history) {
        var choice = Valuations.snapshotAt(history.snapshots(), calendar.at(time), cutoff,
                Timing.R4.valuationAge(), source);
        if (choice.conflictAt() != null) inputIssue(Reason.VALUATION_SNAPSHOT_CONFLICT, choice.conflictAt());
        return choice.snapshot();
    }

    private void initializeRuler(Instant cutoff, List<Vix> points) {
        Integer origin = openingOrigin(bars.status(0), bars.status(1));
        if (origin != null) initPath = origin == 1 ? InitPath.BAR1 : InitPath.BAR2_FALLBACK;
        Vix reference = vixAt(points, calendar.at(LocalTime.of(9, 35)), calendar.at(LocalTime.of(9, 55)),
                cutoff, true, o -> inputIssue(Reason.VIX_OBS_CONFLICT, o));
        if (initPath.origin != null && reference != null) {
            Ohlc opening = bars.checks().get(initPath.origin - 1).firstDelivery().bar();
            ruler = new Ruler(opening.close() * (reference.value() / 100) / Math.sqrt(252), reference, opening.end());
            swings = new CausalSwings(ruler.reversal());
        }
    }

    private void checkExit(LocalTime time, Instant cutoff, Snapshot snapshot) {
        Mark mark = snapshot == null ? null : snapshot.mark(position.pair());
        Reason trigger = null;
        if (mark != null && mark.points().compareTo(position.stop()) >= 0) {
            trigger = Reason.EXIT_STOP;
        } else if (mark != null && mark.points().compareTo(position.target()) <= 0) {
            trigger = Reason.EXIT_TARGET;
        } else if (time.equals(TIME_EXIT)) {
            trigger = Reason.EXIT_TIME;
        } else if (mark == null) {
            note(Reason.EXIT_CHECK_UNAVAILABLE, time);
        }

        var checks = bars.checks();
        var cross = MarketStructure.firstViolation(checks.stream().filter(c -> c.status() == BarStatus.VALID)
                .map(c -> c.firstDelivery().bar()).toList(), position.pivot());
        Double spot = checks.getLast().status() == BarStatus.VALID ? checks.getLast().firstDelivery().close() : null;
        Instant nominal = calendar.at(time);
        exit = new ExitCheck(nominal, cutoff, mark, trigger, cross.map(Ohlc::end).orElse(null),
                checks.stream().allMatch(c -> c.status() == BarStatus.VALID), spot,
                snapshot == null ? null : snapshot.comparison(position.pair()),
                snapshot == null ? null : Duration.between(nominal, snapshot.observed()));
        if (trigger != null) {
            note(trigger, time);
            exitReason = trigger;
            transitionTo(State.EXIT_PENDING);
            submit(Action.BUY_TO_CLOSE, position.pair(), time, cutoff, spreadLegs(position.pair(), 1));
        }
    }

    private Order submit(Action action, Pair pair, LocalTime nominal, Instant at, List<Exposure> legs) {
        if (!at.isBefore(closeTime) || executionBlocked) {
            throw new IllegalStateException("Order submission is unavailable at this instant");
        }
        Order order = new Order(++sequence, action, pair, Math.abs(legs.getFirst().quantity()),
                action == Action.SELL_LIMIT ? Valuations.MIN_CREDIT : null, nominal, at,
                at.plus(Duration.ofMinutes(5)), legs);
        orders.put(order.id(), new TrackedOrder(order));
        orderEvents.add(new OrderEvent(OrderEventType.SUBMIT, at, order, null, null));
        reconciliationBoundary("SUBMISSION_INTENT",order,null,null);
        execution.submit(order);
        reconciliationBoundary("SUBMISSION_RETURNED",order,null,null);
        return order;
    }

    private void requestCancel(TrackedOrder order, Instant at, boolean cutoff) {
        if (order.cancellationAt == null || (cutoff && !order.cancellationAt.equals(at))) {
            order.cancellationAt = at;
            orderEvents.add(new OrderEvent(OrderEventType.CANCEL_REQUEST, at, order.order, null, null));
            reconciliationBoundary("CANCELLATION_INTENT",order.order,null,null);
            execution.cancel(order.order, at);
            reconciliationBoundary("CANCELLATION_RETURNED",order.order,null,null);
        }
    }

    private List<TrackedOrder> unfinalOrders() {
        return orders.values().stream().filter(order -> order.finalAt == null).toList();
    }

    private void apply(Event event, Instant at) {
        if (event instanceof Settlement value) {
            if (value.available().isBefore(closeTime) || !calendar.date().equals(value.series().expiration())) {
                throw new IllegalArgumentException("Settlement is out of session");
            }
            Settlement previous = settlements.putIfAbsent(value.series(), value);
            if (previous != null && (previous.spot().compareTo(value.spot()) != 0
                    || previous.source() != value.source())) {
                block(at);
                reconciliationBoundary("SETTLEMENT_CONFLICT",null,null,null);
                return;
            }
            if (previous == null) {
                orderEvents.add(new OrderEvent(OrderEventType.SETTLEMENT, at, null, null, value));
                reconciliationBoundary("SETTLEMENT_RETAINED",null,null,null);
            } else reconciliationBoundary("SETTLEMENT_DUPLICATE",null,null,null);
            completeIfPossible(at);
            return;
        }
        Report report = (Report) event;
        TrackedOrder order = orders.get(report.orderId());
        if (order == null || report.occurred().isBefore(order.order.submitted())) {
            throw new IllegalArgumentException("Execution report does not correlate to a submitted order");
        }
        orderEvents.add(new OrderEvent(OrderEventType.STATUS, at, order.order, report, null));
        boolean newFill = false;
        boolean invalidOccurrence = false;
        Instant lastFillOccurrence = null;
        for (var fill : report.fills()) {
            if (fill.occurred().isBefore(order.order.submitted())) {
                throw new IllegalArgumentException("Fill predates order submission");
            }
            reconciliationBoundary("FILL_RECEIVED",order.order,fill,null);
            if (ledger.apply(fill)) {
                reconciliationBoundary("FILL_LEDGER_APPLIED",order.order,fill,null);
                newFill = true;
                invalidOccurrence |= fill.occurred().isAfter(closeTime);
                if (lastFillOccurrence == null || fill.occurred().isAfter(lastFillOccurrence)) {
                    lastFillOccurrence = fill.occurred();
                }
                order.filled.merge(fill.contract(), Math.abs(fill.quantity()), Math::addExact);
                order.signed.merge(fill.contract(), fill.quantity(), Math::addExact);
                order.proceeds = order.proceeds.add(fill.proceeds());
                reconciliationBoundary("FILL_ORDER_RECONCILED",order.order,fill,null);
            } else reconciliationBoundary("FILL_DUPLICATE",order.order,fill,null);
        }
        boolean postFinal = newFill && order.finalAt != null;
        boolean newFinal = false;
        if (report.status().terminal() && order.finalAt == null) {
            var declared = new HashMap<>(report.finalQuantities());
            declared.values().removeIf(q -> q == 0);
            if (!declared.equals(order.filled)) {
                block(at);
                reconciliationBoundary("FINALITY_CONFLICT",order.order,null,null);
            } else {
                order.finalAt = at;
                order.costs = report.costs();
                newFinal = true;
                reconciliationBoundary("FINALITY_RECONCILED",order.order,null,null);
            }
        } else if (report.status().terminal()) reconciliationBoundary("FINALITY_ALREADY_RECORDED",order.order,null,null);
        boolean lateEntry = newFill && order.order.action() == Action.SELL_LIMIT
                && normalQuantities(order) && at.isAfter(gridAt(TIME_EXIT));
        if (postFinal || invalidOccurrence || lateEntry
                || (newFill && state != State.EXCEPTION && !normalQuantities(order))) {
            enterException(at, lateEntry);
        }
        if (executionBlocked) return;
        if (state == State.EXCEPTION) {
            if (newFill || newFinal) reconcileException(at);
        } else if (order.order.action() == Action.SELL_LIMIT && state == State.ENTRY_PENDING) {
            if (newFill) openPosition(order, lastFillOccurrence, at);
            if (newFinal && order.filled.isEmpty()) finishUnfilledEntry(order, at);
        } else if (state == State.EXIT_PENDING && order.order.action() == Action.BUY_TO_CLOSE && newFinal) {
            if (order.filled.isEmpty() && at.isBefore(closeTime)) {
                submit(Action.BUY_TO_CLOSE, position.pair(), null, at, spreadLegs(position.pair(), 1));
            } else {
                completeIfPossible(at);
            }
        } else if (state == State.EXIT_PENDING && newFinal) {
            completeIfPossible(at);
        }
    }

    private boolean normalQuantities(TrackedOrder order) {
        return order.order.legs().size() == order.signed.size() && order.order.legs().stream().allMatch(
                leg -> order.signed.getOrDefault(leg.leg(), 0) == leg.quantity()
                        && order.filled.getOrDefault(leg.leg(), 0) == Math.abs(leg.quantity()));
    }

    private void openPosition(TrackedOrder order, Instant occurred, Instant at) {
        if (order.proceeds.compareTo(Valuations.MIN_CREDIT) < 0) {
            // U1 has no trading policy. Preserve the ledger and block normal continuation.
            block(at);
            return;
        }
        if (gridPolicy == null) {
            var structure = order.order.pair().side() == SpreadDirection.BULL_PUT ? entryIntent.pcs() : entryIntent.ccs();
            position = new Position(order.order.pair(), order.proceeds, order.costs, occurred, at,
                    order.order.nominal(), structure.comparison().latest(), entryIntent.spot());
        } else {
            position = new Position(order.order.pair(), order.proceeds, order.costs, occurred, at,
                    order.order.nominal(), null, policyEntrySpot);
        }
        transitionTo(State.IN_POSITION);
        if (at.isAfter(order.order.validUntil())) note(Reason.LATE_ENTRY_FILL, order.order.nominal());
        if (order.proceeds.compareTo(gridPolicy == null ? Valuations.MAX_SELECTION : gridPolicy.selectionCap()) > 0) {
            note(Reason.FILL_ABOVE_SELECTION_BAND, order.order.nominal());
        }
    }

    private void finishUnfilledEntry(TrackedOrder order, Instant at) {
        note(Reason.WAIT_ENTRY_NOT_FILLED, order.order.nominal());
        if (at.isAfter(gridAt(gridPolicy == null ? LAST_ENTRY : gridPolicy.lastEntry()))) {
            expireWindow(local(at));
        } else {
            transitionTo(State.SEEK);
        }
    }

    private void enterException(Instant at, boolean lateEntry) {
        if (state != State.EXCEPTION) {
            if (closure != null) {
                Closure previousClosure = closure;
                superseded.add(closure);
                closure = null;
                note(Reason.SUPERSEDED, local(at));
                reconciliationBoundary("CLOSURE_SUPERSEDED",null,null,previousClosure);
            } else if (state == State.DONE_NO_TRADE) {
                note(Reason.SUPERSEDED, local(at));
                reconciliationBoundary("NO_TRADE_SUPERSEDED",null,null,null);
            }
            transitionTo(State.EXCEPTION);
            note(Reason.EXECUTION_EXCEPTION, local(at));
        }
        if (lateEntry) note(Reason.LATE_ENTRY_FILL, local(at));
        for (TrackedOrder pending : unfinalOrders()) requestCancel(pending, at, false);
    }

    private void reconcileException(Instant at) {
        if (!unfinalOrders().isEmpty()) return;
        Map<Leg, Integer> residual = ledger.exposure();
        if (residual.isEmpty() || !at.isBefore(closeTime)) {
            completeIfPossible(at);
            return;
        }
        Pair pair = entryOrder.pair();
        var shortLeg = shortLeg(pair);
        var longLeg = longLeg(pair);
        int amount = residual.getOrDefault(shortLeg, 0);
        if (residual.size() == 2 && Math.abs(amount) == 1 && residual.getOrDefault(longLeg, 0) == -amount) {
            submit(Action.FLATTEN_RESIDUAL, pair, null, at, spreadLegs(pair, -amount));
        } else {
            residual.forEach((leg, quantity) -> submit(Action.FLATTEN_RESIDUAL, null, null, at,
                    List.of(new Exposure(leg, Math.negateExact(quantity)))));
        }
    }

    private void completeIfPossible(Instant at) {
        if (executionBlocked || !unfinalOrders().isEmpty() || (state != State.EXIT_PENDING && state != State.EXCEPTION && state != State.LATE_HOLD)) {
            return;
        }
        boolean residual = !ledger.exposure().isEmpty();
        var residualSeries = ledger.exposure().keySet().stream().map(Leg::series).distinct().toList();
        if (residual && (at.isBefore(closeTime) || !settlements.keySet().containsAll(residualSeries))) return;
        var applied = residualSeries.stream().map(settlements::get).toList();
        BigDecimal settlementProceeds = residual ? ledger.settlement(this::intrinsic) : BigDecimal.ZERO;
        BigDecimal gross = ledger.proceeds().add(settlementProceeds).movePointRight(2);
        boolean exceptional = state == State.EXCEPTION;
        Reason outcome = exceptional ? (residual ? Reason.EXCEPTION_SETTLED : Reason.EXCEPTION_FLATTENED)
                : state == State.LATE_HOLD ? gridPolicy.heldSettlementOutcome()
                : residual ? Reason.valueOf(exitReason.name() + "_SETTLED") : exitReason;
        BigDecimal debit = exceptional ? null : position.credit().subtract(gross.movePointLeft(2));
        BigDecimal net = orders.values().stream().anyMatch(o -> o.costs == null) ? null : gross.subtract(
                orders.values().stream().map(o -> o.costs).reduce(BigDecimal.ZERO, BigDecimal::add));
        Settlement selected = settlements.get(entryOrder.pair().series());
        closure = new Closure(outcome, exitReason, debit, gross, net, at,
                residual && selected != null && applied.contains(selected) ? selected.spot() : null,
                selected == null ? null : selected.available(),
                residual && selected != null && applied.contains(selected) ? selected.source() : null, applied,
                ledger.exposure());
        position = null;
        reconciliationBoundary("TERMINAL_CLOSURE_CREATED",null,null,null);
        transitionTo(State.CLOSED);
        note(outcome, local(at));
    }

    private BigDecimal intrinsic(Leg leg) {
        BigDecimal spot = settlements.get(leg.series()).spot();
        BigDecimal value = leg.type() == OptionType.PUT ? leg.strike().subtract(spot) : spot.subtract(leg.strike());
        return value.max(BigDecimal.ZERO);
    }

    private static Leg shortLeg(Pair pair) {
        return new Leg(pair.series(), pair.side().optionType(), pair.shortStrike());
    }

    private static Leg longLeg(Pair pair) {
        return new Leg(pair.series(), pair.side().optionType(), pair.longStrike());
    }

    private static List<Exposure> spreadLegs(Pair pair, int shortQuantity) {
        return List.of(new Exposure(shortLeg(pair), shortQuantity), new Exposure(longLeg(pair), -shortQuantity));
    }

    private void expireWindow(LocalTime time) {
        transitionTo(State.DONE_NO_TRADE);
        note(Reason.NO_TRADE_WINDOW_EXPIRED, time);
    }

    private void block(Instant at) {
        executionBlocked = true;
        note(Reason.EXECUTION_CONTRACT_VIOLATION, local(at));
        reconciliationBoundary("EXECUTION_BLOCKED",null,null,null);
    }

    private static LocalTime local(Instant at) {
        return at.atZone(EXCHANGE).toLocalTime();
    }

    private void note(Reason reason, LocalTime time) {
        notes.add(new Note(reason, time));
    }

    private void inputIssue(Reason reason, Instant observed) {
        InputIssue issue = new InputIssue(reason, observed);
        if (!inputIssues.contains(issue)) inputIssues.add(issue);
    }

    private Tick tick(LocalTime nominal, Instant cutoff, State before, Decision entry) {
        var allExceptions = bars.exceptions();
        var newExceptions = allExceptions.subList(exceptionsSeen, allExceptions.size());
        exceptionsSeen = allExceptions.size();
        return new Tick(nominal == null ? null : calendar.at(nominal), cutoff, before, state, entry, bars.checks(),
                newExceptions, notes, orderEvents, position, exit, closure, inputIssues, superseded,
                closure == null ? ledger.exposure() : Map.of(), executionBlocked,
                initPath, initPath.origin, bars.status(0), bars.status(1));
    }
}
