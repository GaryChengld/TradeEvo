package com.tradeevo.strategies.spxv001;

import java.time.Duration;
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalTime;
import java.time.ZoneId;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Objects;
import java.util.function.Consumer;

import com.tradeevo.market.Ohlc;

/** Conditional input contract internal to TradeEVO. Arrival and quality must come from a provider. */
public final class SessionInputs {
    public static final ZoneId EXCHANGE = ZoneId.of("America/New_York");
    public static final LocalTime OPEN = LocalTime.of(9, 30);
    static final LocalTime FIRST_ENTRY = LocalTime.of(10, 0);
    static final LocalTime LAST_ENTRY = LocalTime.NOON;
    static final LocalTime TIME_EXIT = LocalTime.of(15, 45);
    public static final LocalTime CLOSE = LocalTime.of(16, 0);

    public static LocalTime slotEnd(int slot) { return OPEN.plusMinutes(5L * slot); }

    public enum Day { CLOSED, NORMAL, EARLY_CLOSE }
    public enum BarStatus { PENDING, VALID, INVALID, MISSING }
    public enum BarFlag { LATE_BAR, BAR_REVISION_IGNORED, BAR_DELIVERY_CONFLICT, MISSING_DECLARATION_IGNORED }

    /** An assessment for this exchange date supplied by the exchange calendar interface. */
    public record CalendarDay(LocalDate date, Day day) {
        public CalendarDay {
            Objects.requireNonNull(date);
            Objects.requireNonNull(day);
        }

        public Instant at(LocalTime time) {
            return date.atTime(time).atZone(EXCHANGE).toInstant();
        }
    }

    /** P16 timing introduced in r4 and retained in r5. */
    public record Timing(Duration evaluationDelay, Duration barGrace, Duration valuationAge) {
        public static final Timing R4 = new Timing(Duration.ofMinutes(1), Duration.ofMinutes(10), Duration.ofMinutes(5));

        public Timing {
            if (evaluationDelay.isNegative() || barGrace.isNegative() || valuationAge.isNegative()) {
                throw new IllegalArgumentException("Timing durations must be nonnegative");
            }
            if (barGrace.compareTo(Duration.ofMinutes(20).plus(evaluationDelay)) > 0) {
                throw new IllegalArgumentException("Bar 2 must be terminal at the 10:00 evaluation cutoff");
            }
        }
    }

    public sealed interface BarEvent permits Delivery, Missing {
        Instant end();
        Instant available();
    }

    public record Delivery(Instant end, Instant available, double open, double high, double low,
                           double close, boolean usable) implements BarEvent {
        public Delivery {
            requireArrival(end, available);
        }

        public boolean valid() {
            return usable && low > 0 && Ohlc.valid(open, high, low, close);
        }

        Ohlc bar() {
            return new Ohlc(end, open, high, low, close);
        }
    }

    public record Missing(Instant end, Instant available) implements BarEvent {
        public Missing {
            requireArrival(end, available);
        }
    }

    public record Vix(double value, Instant observed, Instant available, boolean usable) {
        public Vix {
            requireArrival(observed, available);
        }

        public boolean valid() {
            return usable && Double.isFinite(value) && value > 0;
        }
    }

    public record BarCheck(Instant end, BarStatus status, Instant statusTime, Delivery firstDelivery) {}
    public record BarException(BarFlag flag, BarEvent event) {}

    /** The unchanged OD-10 opening-origin classification, using one-based slots. */
    public static Integer openingOrigin(BarStatus first, BarStatus second) {
        if (first == BarStatus.VALID) return 1;
        if (first == BarStatus.MISSING && second == BarStatus.VALID) return 2;
        return null;
    }

    static void requireArrival(Instant observed, Instant available) {
        Objects.requireNonNull(observed);
        if (available.isBefore(observed)) {
            throw new IllegalArgumentException("Availability precedes observation");
        }
    }

    private static final Comparator<Vix> VIX_ORDER = Comparator.comparing(Vix::observed)
            .thenComparing(Vix::available);

    public static Vix vixAt(List<Vix> points, Instant start, Instant end, Instant cutoff, boolean first) {
        return vixAt(points, start, end, cutoff, first, ignored -> {});
    }

    public static Vix vixAt(List<Vix> points, Instant start, Instant end, Instant cutoff, boolean first,
                     Consumer<Instant> conflict) {
        List<Vix> eligible = points.stream().filter(Vix::valid)
                .filter(p -> !p.observed().isBefore(start) && !p.observed().isAfter(end)
                        && !p.available().isAfter(cutoff))
                .sorted(first ? Comparator.comparing(Vix::observed)
                        .thenComparing(Vix::available, Comparator.reverseOrder()) : VIX_ORDER.reversed())
                .toList();
        for (int i = 0; i < eligible.size();) {
            Vix selected = eligible.get(i++);
            boolean conflicted = false;
            while (i < eligible.size() && eligible.get(i).observed().equals(selected.observed())) {
                Vix peer = eligible.get(i++);
                conflicted |= peer.available().equals(selected.available()) && peer.value() != selected.value();
            }
            if (!conflicted) {
                return selected;
            }
            conflict.accept(selected.observed());
        }
        return null;
    }

    /** Processes each slot independently and preserves terminal classifications and first-delivery evidence. */
    public static final class Bars {
        private final CalendarDay calendar;
        private final Duration grace;
        private final List<Slot> slots = new ArrayList<>();
        private final List<BarException> exceptions = new ArrayList<>();

        public Bars(CalendarDay calendar, Duration grace) {
            this.calendar = calendar;
            this.grace = grace;
        }

        public void advance(LocalTime time, Instant cutoff, List<BarEvent> history) {
            int count = (int) Duration.between(OPEN, time).toMinutes() / 5;
            while (slots.size() < count) {
                slots.add(new Slot(calendar.at(slotEnd(slots.size() + 1))));
            }
            for (Slot slot : slots) {
                slot.advance(history, cutoff);
            }
        }

        public List<BarCheck> checks() {
            return slots.stream().map(slot -> slot.check).toList();
        }

        public BarStatus status(int offset) {
            return offset < slots.size() ? slots.get(offset).check.status() : BarStatus.PENDING;
        }

        List<Ohlc> prefix(int offset) {
            return slots.stream().skip(offset).map(slot -> slot.check)
                    .takeWhile(check -> check.status() == BarStatus.VALID)
                    .map(check -> check.firstDelivery().bar()).toList();
        }

        public List<BarException> exceptions() {
            return List.copyOf(exceptions);
        }

        private final class Slot {
            private BarCheck check;
            private final Instant deadline;
            private List<BarEvent> processed = List.of();
            private Instant lastCutoff;

            Slot(Instant end) {
                check = new BarCheck(end, BarStatus.PENDING, null, null);
                deadline = end.plus(grace);
            }

            void advance(List<BarEvent> events, Instant cutoff) {
                Instant end = check.end();
                List<BarEvent> visible = events.stream()
                        .filter(event -> event.end().equals(end) && !event.available().isAfter(cutoff))
                        .sorted(Comparator.comparing(BarEvent::available)
                                .thenComparing(event -> event instanceof Missing))
                        .toList();
                if (visible.size() < processed.size()
                        || !visible.subList(0, processed.size()).equals(processed)) {
                    throw new IllegalArgumentException("Bar event history changed across causal cutoffs");
                }
                int index = processed.size();
                if (lastCutoff != null && index < visible.size() && !visible.get(index).available().isAfter(lastCutoff)) {
                    throw new IllegalArgumentException("Previously assessed bar arrivals must be complete");
                }
                while (index < visible.size()) {
                    Instant available = visible.get(index).available();
                    int start = index++;
                    while (index < visible.size() && visible.get(index).available().equals(available)) {
                        index++;
                    }
                    apply(available, visible.subList(start, index));
                }
                processed = visible;
                lastCutoff = cutoff;
                if (check.status() == BarStatus.PENDING && !cutoff.isBefore(deadline)) {
                    check = new BarCheck(end, BarStatus.MISSING, deadline, null);
                }
            }

            private void apply(Instant available, List<BarEvent> batch) {
                var deliveries = batch.stream().filter(Delivery.class::isInstance)
                        .map(Delivery.class::cast).distinct().toList();
                if (check.status() == BarStatus.PENDING && available.isAfter(deadline)) {
                    check = new BarCheck(check.end(), BarStatus.MISSING, deadline, null);
                }
                if (check.status() == BarStatus.PENDING) {
                    if (deliveries.isEmpty()) {
                        check = new BarCheck(check.end(), BarStatus.MISSING, available, null);
                    } else {
                        var first = deliveries.getFirst();
                        boolean conflict = deliveries.size() > 1;
                        check = new BarCheck(check.end(), !conflict && first.valid()
                                ? BarStatus.VALID : BarStatus.INVALID, available, first);
                        if (conflict) {
                            deliveries.forEach(d -> exceptions.add(new BarException(BarFlag.BAR_DELIVERY_CONFLICT, d)));
                        }
                    }
                    return;
                }
                for (BarEvent event : batch.stream().distinct().toList()) {
                    if (event instanceof Delivery delivery) {
                        if (available.isAfter(deadline) || check.status() == BarStatus.MISSING) {
                            exceptions.add(new BarException(BarFlag.LATE_BAR, delivery));
                        } else if (!sameValues(delivery, check.firstDelivery())) {
                            exceptions.add(new BarException(BarFlag.BAR_REVISION_IGNORED, delivery));
                        }
                    } else if (check.firstDelivery() != null) {
                        exceptions.add(new BarException(BarFlag.MISSING_DECLARATION_IGNORED, event));
                    }
                }
            }

            private boolean sameValues(Delivery a, Delivery b) {
                return new Delivery(a.end(), b.available(), a.open(), a.high(), a.low(), a.close(), a.usable())
                        .equals(b);
            }
        }
    }

    private SessionInputs() {}
}
