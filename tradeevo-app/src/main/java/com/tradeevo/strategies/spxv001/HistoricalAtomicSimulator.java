package com.tradeevo.strategies.spxv001;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

import com.tradeevo.execution.FillLedger.Fill;
import com.tradeevo.strategies.spxv001.Execution.Action;
import com.tradeevo.strategies.spxv001.Execution.Order;
import com.tradeevo.strategies.spxv001.Execution.Report;
import com.tradeevo.strategies.spxv001.Execution.Status;
import com.tradeevo.strategies.spxv001.Valuations.Leg;
import com.tradeevo.strategies.spxv001.Valuations.Series;
import com.tradeevo.strategies.spxv001.Valuations.Snapshot;
import com.tradeevo.strategies.spxv001.Valuations.Source;

/** Models X1 using eligible completed marks; owns no signals, risk triggers, or settlement. */
public final class HistoricalAtomicSimulator implements Execution {
    enum Check { FILLED, NO_ELIGIBLE_MARK, INCONSISTENT_PAIR, BELOW_LIMIT }
    record Attempt(long orderId, Instant at, String snapshot, BigDecimal modeledNetCredit, Check result) {}

    private static final class Pending {
        final Order order;
        final Instant boundary;
        final Instant first;
        Snapshot last;
        Instant reportAt;
        Instant occurred;
        List<Fill<Leg>> fills = List.of();
        Status finalStatus = Status.EXPIRED;
        boolean initialChecked;
        boolean boundaryVisited;

        Pending(Order order, Instant cutoff, HistoricalRunConfig config) {
            this.order = order;
            boundary = order.validUntil().isBefore(cutoff) ? order.validUntil() : cutoff;
            first = order.submitted().plus(config.firstMatchDelay());
            reportAt = boundary.plus(config.finalityBound());
            occurred = boundary;
        }
    }

    private final Series series;
    private final Instant cutoff;
    private final HistoricalRunConfig config;
    private final List<Snapshot> snapshots;
    private final List<Attempt> attempts = new ArrayList<>();
    private final List<Order> submitted = new ArrayList<>();
    private final Map<Long, Pending> pending = new LinkedHashMap<>();
    private int nextSnapshot;
    private long sequence;
    private Instant now;

    public HistoricalAtomicSimulator(Series series, Instant cutoff, HistoricalRunConfig config, List<Snapshot> snapshots) {
        this.series = Objects.requireNonNull(series);
        this.cutoff = Objects.requireNonNull(cutoff);
        this.config = Objects.requireNonNull(config);
        this.snapshots = snapshots.stream().sorted(Comparator.comparing(Snapshot::completed)).toList();
        for (Snapshot snapshot : snapshots) {
            if (snapshot.source() != Source.MODEL
                    || snapshot.legValues().entrySet().stream().anyMatch(e -> !e.getKey().series().equals(series)
                            || e.getValue().available().isAfter(snapshot.completed()))
                    || snapshot.pairValues().entrySet().stream().anyMatch(e -> !e.getKey().series().equals(series)
                            || e.getValue().available().isAfter(snapshot.completed()))) {
                throw new IllegalArgumentException("Execution requires coherent MODEL snapshots of the verified series");
            }
        }
    }

    @Override
    public void submit(Order order) {
        if (!order.submitted().equals(now) || !now.isBefore(cutoff) || !order.validUntil().isAfter(now)
                || !validOrderShape(order)
                || submitted.stream().anyMatch(o -> o.id() == order.id())) {
            throw new IllegalArgumentException("Invalid, duplicate, cross-series, or cutoff order");
        }
        submitted.add(order);
        pending.put(order.id(), new Pending(order, cutoff, config));
    }

    private boolean validOrderShape(Order order) {
        if (order.quantity() <= 0 || order.legs().stream().anyMatch(l -> !l.leg().series().equals(series)
                || Math.abs(l.quantity()) != order.quantity())) {
            return false;
        }
        boolean limit = order.action() == Action.SELL_LIMIT;
        if (limit ? order.minimumCredit() == null || order.minimumCredit().signum() < 0
                : order.minimumCredit() != null) {
            return false;
        }
        var pair = order.pair();
        if (pair == null) return order.action() == Action.FLATTEN_RESIDUAL && order.legs().size() == 1;
        if (!pair.series().equals(series) || order.legs().size() != 2
                || pair.shortStrike().equals(pair.longStrike())) {
            return false;
        }
        var type = pair.side().optionType();
        Leg shortLeg = new Leg(series, type, pair.shortStrike());
        Leg longLeg = new Leg(series, type, pair.longStrike());
        int shortQty = order.legs().stream().filter(l -> l.leg().equals(shortLeg))
                .mapToInt(Exposure::quantity).findFirst().orElse(0);
        int longQty = order.legs().stream().filter(l -> l.leg().equals(longLeg))
                .mapToInt(Exposure::quantity).findFirst().orElse(0);
        if (shortQty == 0 || longQty != -shortQty) return false;
        return switch (order.action()) {
            case SELL_LIMIT -> shortQty < 0;
            case BUY_TO_CLOSE -> shortQty > 0;
            case FLATTEN_RESIDUAL -> true;
        };
    }

    @Override
    public void cancel(Order order, Instant requested) {
        if (!requested.equals(now)) throw new IllegalArgumentException("Cancellation must use current event time");
        Pending working = pending.get(order.id());
        if (working == null || !working.fills.isEmpty()) return;
        // Suppress any further matches immediately. Finality is a distinct queued provider event.
        Instant report = requested.plus(config.finalityBound());
        if (!report.isAfter(working.reportAt)) {
            working.reportAt = report;
            working.occurred = requested;
            working.finalStatus = Status.CANCELLED;
        }
    }

    /** The clock instants a pending order adds of its own: its first match and its expiry boundary. */
    public List<Instant> wakeTimes(Order order) {
        var state = new Pending(order, cutoff, config);
        return state.first.isBefore(state.boundary) ? List.of(state.first, state.boundary) : List.of(state.boundary);
    }

    public Instant nextTime() {
        Instant next = nextSnapshot < snapshots.size() ? snapshots.get(nextSnapshot).completed() : null;
        for (Pending state : pending.values()) {
            next = earlier(next, state.reportAt);
            if (!state.boundaryVisited) next = earlier(next, state.boundary);
            if (canMatch(state) && !state.initialChecked && state.first.isBefore(state.boundary)) {
                next = earlier(next, state.first);
            }
        }
        return next;
    }

    /** Match clocks are independent of the strategy grid. Due reports are emitted before new matches. */
    public List<Report> advanceTo(Instant target) {
        if (now != null && target.isBefore(now)) throw new IllegalArgumentException("Clock cannot move backward");
        List<Report> reports = new ArrayList<>();
        Instant next;
        while ((next = nextTime()) != null && !next.isAfter(target)) {
            now = next;
            for (Pending state : List.copyOf(pending.values())) {
                if (state.reportAt.equals(now)) {
                    reports.add(finalReport(state));
                    pending.remove(state.order.id());
                }
            }
            boolean hasNewSnapshot = false;
            while (nextSnapshot < snapshots.size() && snapshots.get(nextSnapshot).completed().equals(now)) {
                nextSnapshot++;
                hasNewSnapshot = true;
            }
            for (Pending state : pending.values()) {
                if (now.equals(state.boundary)) state.boundaryVisited = true;
                if (canMatch(state) && !now.isBefore(state.first) && now.isBefore(state.boundary)
                        && (!state.initialChecked || hasNewSnapshot)) {
                    attempt(state);
                }
            }
        }
        now = target;
        return List.copyOf(reports);
    }

    private void attempt(Pending state) {
        Snapshot latest = Valuations.snapshotAt(snapshots.subList(0, nextSnapshot), now, now,
                config.executionMarkAge(), Source.MODEL).snapshot();
        if (state.initialChecked && Objects.equals(latest, state.last)) return;
        state.initialChecked = true;
        state.last = latest;
        if (latest == null) {
            audit(state, null, Check.NO_ELIGIBLE_MARK);
            return;
        }

        var order = state.order;
        List<Fill<Leg>> fills = new ArrayList<>();
        BigDecimal credit = BigDecimal.ZERO;
        for (Exposure leg : order.legs()) {
            var value = latest.legValues().get(leg.leg());
            if (value == null || !value.valid() || value.points().signum() < 0 || value.available().isAfter(now)) {
                audit(state, null, Check.NO_ELIGIBLE_MARK);
                return;
            }
            BigDecimal adverse = config.adversePointsPerLeg();
            BigDecimal price = leg.quantity() > 0 ? value.points().add(adverse)
                    : value.points().subtract(adverse).max(BigDecimal.ZERO);
            var fill = new Fill<>(order.id() + "/" + (fills.size() + 1), order.id(), leg.leg(),
                    leg.quantity(), price, now);
            credit = credit.add(fill.proceeds());
            fills.add(fill);
        }

        if (order.pair() != null) {
            var pair = order.pair();
            var mark = latest.mark(pair);
            if (mark == null) {
                audit(state, null, Check.NO_ELIGIBLE_MARK);
                return;
            }
            var type = pair.side().optionType();
            var shortValue = latest.legValues().get(new Leg(pair.series(), type, pair.shortStrike()));
            var longValue = latest.legValues().get(new Leg(pair.series(), type, pair.longStrike()));
            if (shortValue == null || longValue == null
                    || shortValue.points().subtract(longValue.points()).setScale(2, RoundingMode.HALF_UP)
                            .compareTo(mark.points()) != 0) {
                audit(state, null, Check.INCONSISTENT_PAIR);
                return;
            }
        }
        if (order.minimumCredit() != null && credit.compareTo(
                order.minimumCredit().multiply(BigDecimal.valueOf(order.quantity()))) < 0) {
            audit(state, credit, Check.BELOW_LIMIT);
            return;
        }
        audit(state, credit, Check.FILLED);
        state.fills = List.copyOf(fills);
        state.occurred = now;
        state.reportAt = now.plus(config.fillReportDelay());
        state.finalStatus = Status.FILLED;
    }

    private Report finalReport(Pending state) {
        Map<Leg, Integer> quantities = new LinkedHashMap<>();
        for (var fill : state.fills) quantities.put(fill.contract(), Math.abs(fill.quantity()));
        long contracts = quantities.values().stream().mapToLong(Integer::longValue).sum();
        return new Report(++sequence, state.order.id(), state.finalStatus, state.occurred, state.reportAt,
                state.fills, quantities, config.fees().forFilledContracts(contracts));
    }

    private void audit(Pending state, BigDecimal credit, Check result) {
        attempts.add(new Attempt(state.order.id(), now, state.last == null ? null : state.last.identity(), credit, result));
    }

    List<Attempt> attempts() { return List.copyOf(attempts); }
    List<Order> submitted() { return List.copyOf(submitted); }

    private static boolean canMatch(Pending state) { return state.finalStatus == Status.EXPIRED; }

    static Instant earlier(Instant a, Instant b) {
        return a == null || b.isBefore(a) ? b : a;
    }
}
