package com.tradeevo.strategies.spxv001;

import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.time.LocalTime;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

import com.tradeevo.market.CausalSwings;
import com.tradeevo.market.CausalSwings.Pivot;
import com.tradeevo.market.MarketStructure;
import com.tradeevo.market.Ohlc;
import com.tradeevo.pricing.SpreadDirection;
import com.tradeevo.strategies.spxv001.EntryEvaluation.Decision;
import com.tradeevo.strategies.spxv001.EntryEvaluation.Reason;
import com.tradeevo.strategies.spxv001.EntryEvaluation.Ruler;
import com.tradeevo.strategies.spxv001.Execution.Action;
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
import com.tradeevo.strategies.spxv001.Valuations.Listing;
import com.tradeevo.strategies.spxv001.Valuations.Mark;
import com.tradeevo.strategies.spxv001.Valuations.Pair;
import com.tradeevo.strategies.spxv001.Valuations.Snapshot;

import static com.tradeevo.strategies.spxv001.SessionInputs.*;

/** Conditional V001 r3 session evaluator. Deliberately absent from the historical and runtime registries. */
public final class V001Session {
    public static final String STRATEGY_ID = "spx-0dte-credit-spread";
    public static final String VERSION = "V001";
    public static final String REVISION = "r3";
    public static final String SOURCE_COMMIT = "650e9d116a85c8e799f6d2d0c566708cde2493a3";

    public enum State { OBSERVE, SEEK, ENTRY_PENDING, IN_POSITION, EXIT_PENDING, CLOSED,
        DONE_NO_TRADE, EXECUTION_EXCEPTION }
    public enum OrderEventType { SUBMIT, STATUS, CANCEL_REQUEST, SETTLEMENT }

    /** Provider history, including the full causal SPX input from the open. Future records are filtered internally. */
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
    public record Position(Pair pair, BigDecimal credit, BigDecimal entryCosts, Instant filled,
                           LocalTime entryDecision, Pivot pivot, double entrySpot) {
        public BigDecimal target() { return credit.multiply(new BigDecimal("0.30")); }
        public BigDecimal stop() { return credit.multiply(new BigDecimal("2.00")); }
    }
    public record ExitCheck(Instant nominal, Instant cutoff, Mark mark, Reason trigger,
                            Instant firstViolationBar, boolean barsComplete, Double spot) {}
    public record Closure(Reason reason, BigDecimal debit, BigDecimal gross, BigDecimal net,
                          Instant occurred, Instant available, BigDecimal settlementSpot) {}
    public record Tick(Instant nominal, Instant cutoff, State before, State after, Decision entry,
                       List<BarCheck> bars, List<BarException> dataExceptions, List<Note> notes,
                       List<OrderEvent> orderEvents, Position position, ExitCheck exit, Closure closure) {
        public Tick {
            bars = List.copyOf(bars);
            dataExceptions = List.copyOf(dataExceptions);
            notes = List.copyOf(notes);
            orderEvents = List.copyOf(orderEvents);
        }
    }

    private final CalendarDay calendar;
    private final Timing timing;
    private final Execution execution;
    private final Bars bars;
    private final List<OrderEvent> orderEvents = new ArrayList<>();
    private final List<Note> notes = new ArrayList<>();
    private State state = State.OBSERVE;
    private LocalTime next;
    private Ruler ruler;
    private CausalSwings swings;
    private long sequence;
    private Order working;
    private boolean cancelRequested;
    private Decision entryIntent;
    private Position position;
    private ExitCheck exit;
    private Reason exitReason;
    private Closure closure;
    private int exceptionsSeen;

    public V001Session(CalendarDay calendar, Timing provisionalTiming, Execution execution) {
        this.calendar = Objects.requireNonNull(calendar);
        this.timing = Objects.requireNonNull(provisionalTiming);
        this.execution = Objects.requireNonNull(execution);
        this.bars = new Bars(calendar, timing.barGrace());
        this.next = calendar.day() == Day.CLOSED ? null : OPEN.plusMinutes(5);
    }

    public State state() {
        return state;
    }

    public LocalTime nextDecision() {
        return next;
    }

    /** Advance exactly one grid time. A closed day has no ticks. */
    public Tick advance(History history) {
        if (next == null) {
            throw new IllegalStateException("No evaluation is scheduled");
        }
        LocalTime time = next;
        Instant nominal = calendar.at(time);
        Instant cutoff = nominal.plus(timing.evaluationDelay());
        next = time.isBefore(LocalTime.of(23, 55)) ? time.plusMinutes(5) : null;
        State before = state;
        orderEvents.clear();
        notes.clear();
        exit = null;
        Decision entry = null;
        if (calendar.day() == Day.EARLY_CLOSE) {
            state = State.DONE_NO_TRADE;
            note(Reason.NO_TRADE_EARLY_CLOSE, time);
            next = null;
            return tick(nominal, cutoff, before, null);
        }

        bars.advance(time.isAfter(CLOSE) ? CLOSE : time, cutoff, history.bars());
        List<Ohlc> prefix = bars.prefix();
        if (time.equals(FIRST_ENTRY)) {
            initializeRuler(prefix, cutoff, history.vix());
            state = State.SEEK;
        }
        if (swings != null) {
            while (swings.size() < prefix.size()) {
                swings.append(prefix.get(swings.size()));
            }
        }
        Snapshot snapshot = Valuations.snapshotAt(history.snapshots(), nominal, cutoff, timing.valuationAge());
        if (working != null && !cutoff.isBefore(working.validUntil())) {
            resolve(time, cutoff);
        }
        if (state == State.SEEK && !time.isAfter(LAST_ENTRY)) {
            Vix vix = vixAt(history.vix(), nominal.minus(Duration.ofMinutes(10)), cutoff, cutoff, false);
            entry = EntryEvaluation.evaluate(time, cutoff, bars.checks(), prefix, ruler, swings, vix,
                    history.listings(), snapshot, calendar.date());
            note(entry.primary(), time);
            if (entry.enters()) {
                entryIntent = entry;
                state = State.ENTRY_PENDING;
                submit(Action.SELL_LIMIT, entry.selected().pair(), time, cutoff, List.of());
            } else if (entry.primary() == Reason.NO_TRADE_NO_RULER || entry.primary() == Reason.NO_TRADE_DATA_GAP) {
                state = State.DONE_NO_TRADE;
            }
        }
        if (state == State.SEEK && !time.isBefore(LAST_ENTRY)) {
            expireWindow(time);
        }
        if (state == State.IN_POSITION && !time.isAfter(TIME_EXIT) && cutoff.isAfter(position.filled())
                && !time.isBefore(position.entryDecision().plusMinutes(5))) {
            checkExit(time, nominal, cutoff, snapshot);
        }
        if ((state == State.EXIT_PENDING || state == State.IN_POSITION) && !time.isBefore(CLOSE)) {
            settle(time, cutoff);
        }
        if (!time.isBefore(CLOSE) && (state == State.CLOSED || state == State.DONE_NO_TRADE
                || (state == State.EXECUTION_EXCEPTION && working == null))) {
            next = null;
        }
        return tick(nominal, cutoff, before, entry);
    }

    private void initializeRuler(List<Ohlc> prefix, Instant cutoff, List<Vix> points) {
        Vix reference = vixAt(points, calendar.at(LocalTime.of(9, 35)), calendar.at(LocalTime.of(9, 55)), cutoff, true);
        if (!prefix.isEmpty() && reference != null) {
            Ohlc opening = prefix.getFirst();
            ruler = new Ruler(opening.close() * (reference.value() / 100) / Math.sqrt(252), reference, opening.end());
            swings = new CausalSwings(ruler.reversal());
        }
    }

    private void checkExit(LocalTime time, Instant nominal, Instant cutoff, Snapshot snapshot) {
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
        var through = MarketStructure.firstViolation(checks.stream().filter(c -> c.status() == BarStatus.VALID)
                .map(c -> c.firstDelivery().bar()).toList(), position.pivot());
        Double spot = checks.getLast().status() == BarStatus.VALID ? checks.getLast().firstDelivery().close() : null;
        exit = new ExitCheck(nominal, cutoff, mark, trigger, through.map(Ohlc::end).orElse(null),
                checks.stream().allMatch(c -> c.status() == BarStatus.VALID), spot);
        if (trigger != null) {
            note(trigger, time);
            exitReason = trigger;
            state = State.EXIT_PENDING;
            submit(Action.BUY_TO_CLOSE, position.pair(), time, cutoff, List.of());
        }
    }

    private void submit(Action action, Pair pair, LocalTime time, Instant cutoff, List<Exposure> residual) {
        if (working != null) {
            throw new IllegalStateException("An order is already unresolved");
        }
        working = new Order(++sequence, action, pair, 1,
                action == Action.SELL_LIMIT ? Valuations.MIN_CREDIT : null,
                time, cutoff, cutoff.plus(Duration.ofMinutes(5)), residual);
        cancelRequested = false;
        orderEvents.add(new OrderEvent(OrderEventType.SUBMIT, cutoff, working, null, null));
        execution.submit(working);
    }

    private void resolve(LocalTime time, Instant cutoff) {
        Order order = working;
        Report report = read(order, execution.status(order, cutoff), cutoff);
        if (report != null && report.status() == Execution.Status.WORKING && !cancelRequested) {
            cancelRequested = true;
            orderEvents.add(new OrderEvent(OrderEventType.CANCEL_REQUEST, cutoff, order, null, null));
            report = read(order, execution.cancel(order, cutoff), cutoff);
        }
        if (report == null || report.status() == Execution.Status.WORKING
                || report.status() == Execution.Status.UNRESOLVED) {
            if (order.action() == Action.SELL_LIMIT) note(Reason.WAIT_ENTRY_PENDING, order.nominal());
            return;
        }
        working = null;
        if (report.status() == Execution.Status.NON_ATOMIC) {
            state = State.EXECUTION_EXCEPTION;
            position = null;
            note(Reason.EXECUTION_EXCEPTION, time);
            submit(Action.FLATTEN_RESIDUAL, order.pair(), time, cutoff, report.residual());
        } else if (report.status() == Execution.Status.FILLED) {
            filled(order, report, time);
        } else {
            zeroFill(order, time, cutoff);
        }
    }

    private Report read(Order order, Report report, Instant cutoff) {
        if (report == null || report.available().isAfter(cutoff)) {
            return null;
        }
        if (report.orderId() != order.id() || report.occurred().isBefore(order.submitted())) {
            throw new IllegalArgumentException("Order status does not correlate to the working order");
        }
        orderEvents.add(new OrderEvent(OrderEventType.STATUS, cutoff, order, report, null));
        return report;
    }

    private void filled(Order order, Report report, LocalTime time) {
        switch (order.action()) {
            case SELL_LIMIT -> {
                var structure = order.pair().side() == SpreadDirection.BULL_PUT ? entryIntent.pcs() : entryIntent.ccs();
                position = new Position(order.pair(), report.actualPoints(), report.costs(), report.occurred(),
                        order.nominal(), structure.comparison().latest(), entryIntent.spot());
                state = State.IN_POSITION;
                if (position.credit().compareTo(Valuations.MAX_SELECTION) > 0) {
                    note(Reason.FILL_ABOVE_SELECTION_BAND, order.nominal());
                }
            }
            case BUY_TO_CLOSE -> close(exitReason, report.actualPoints(), report.costs(),
                    report.occurred(), report.available(), null);
            case FLATTEN_RESIDUAL -> note(Reason.EXECUTION_EXCEPTION, time);
        }
    }

    private void zeroFill(Order order, LocalTime time, Instant cutoff) {
        switch (order.action()) {
            case SELL_LIMIT -> {
                note(Reason.WAIT_ENTRY_NOT_FILLED, order.nominal());
                if (time.isAfter(LAST_ENTRY)) {
                    expireWindow(time);
                } else {
                    state = State.SEEK;
                }
            }
            case BUY_TO_CLOSE -> {
                if (time.isBefore(CLOSE)) {
                    submit(Action.BUY_TO_CLOSE, order.pair(), time, cutoff, List.of());
                }
            }
            case FLATTEN_RESIDUAL -> submit(Action.FLATTEN_RESIDUAL, order.pair(), time, cutoff, order.residual());
        }
    }

    private void expireWindow(LocalTime time) {
        state = State.DONE_NO_TRADE;
        note(Reason.NO_TRADE_WINDOW_EXPIRED, time);
    }

    private void settle(LocalTime time, Instant cutoff) {
        Settlement settlement = execution.settlement(position.pair(), cutoff);
        if (settlement == null || settlement.available().isAfter(cutoff) || !settlement.executionReconciled()) {
            return;
        }
        if (!position.pair().equals(settlement.pair()) || settlement.occurred().isBefore(calendar.at(CLOSE))) {
            throw new IllegalArgumentException("Settlement does not match the open contract or expiration");
        }
        // If no exit was triggered (e.g. a final entry order remains unresolved past 15:45),
        // r3 does not specify an exit reason for settlement.
        if (exitReason == null) return;
        Pair pair = position.pair();
        BigDecimal spot = settlement.officialSpot();
        BigDecimal intrinsic = pair.side() == SpreadDirection.BULL_PUT
                ? pair.shortStrike().subtract(spot) : spot.subtract(pair.shortStrike());
        BigDecimal debit = intrinsic.max(BigDecimal.ZERO).min(pair.shortStrike().subtract(pair.longStrike()).abs());
        Reason reason = Reason.valueOf(exitReason.name() + "_SETTLED");
        orderEvents.add(new OrderEvent(OrderEventType.SETTLEMENT, cutoff, working, null, settlement));
        working = null;
        close(reason, debit, settlement.costs(), settlement.occurred(), settlement.available(), spot);
        note(reason, time);
    }

    private void close(Reason reason, BigDecimal debit, BigDecimal exitCosts,
                       Instant occurred, Instant available, BigDecimal settlementSpot) {
        BigDecimal gross = position.credit().subtract(debit).movePointRight(2);
        BigDecimal net = position.entryCosts() == null || exitCosts == null ? null
                : gross.subtract(position.entryCosts()).subtract(exitCosts);
        closure = new Closure(reason, debit, gross, net, occurred, available, settlementSpot);
        position = null;
        state = State.CLOSED;
    }

    private void note(Reason reason, LocalTime time) {
        notes.add(new Note(reason, time));
    }

    private Tick tick(Instant nominal, Instant cutoff, State before, Decision entry) {
        var allExceptions = bars.exceptions();
        var newExceptions = allExceptions.subList(exceptionsSeen, allExceptions.size());
        exceptionsSeen = allExceptions.size();
        return new Tick(nominal, cutoff, before, state, entry, bars.checks(), newExceptions, notes, orderEvents,
                position, exit, closure);
    }
}
