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

import com.tradeevo.market.Ohlc;

/** Conditional input contract internal to TradeEVO. Arrival and quality must come from a provider. */
public final class SessionInputs {
    static final ZoneId EXCHANGE = ZoneId.of("America/New_York");
    static final LocalTime OPEN = LocalTime.of(9, 30);
    static final LocalTime FIRST_ENTRY = LocalTime.of(10, 0);
    static final LocalTime LAST_ENTRY = LocalTime.NOON;
    static final LocalTime TIME_EXIT = LocalTime.of(15, 45);
    static final LocalTime CLOSE = LocalTime.of(16, 0);

    public enum Day { CLOSED, NORMAL, EARLY_CLOSE }
    public enum BarStatus { PENDING, VALID, INVALID, MISSING }
    public enum BarFlag { LATE_BAR, BAR_REVISION_IGNORED }

    /** An assessment for this exchange date supplied by the exchange calendar interface. */
    public record CalendarDay(LocalDate date, Day day) {
        public CalendarDay {
            Objects.requireNonNull(date);
            Objects.requireNonNull(day);
        }

        Instant at(LocalTime time) {
            return date.atTime(time).atZone(EXCHANGE).toInstant();
        }
    }

    /** B3, supplied explicitly. The example timings are fixtures only. */
    public record Timing(Duration evaluationDelay, Duration barGrace, Duration valuationAge) {
        public Timing {
            if (evaluationDelay.isNegative() || barGrace.isNegative() || valuationAge.isNegative()) {
                throw new IllegalArgumentException("Timing durations must be nonnegative");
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

        boolean valid() {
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

        boolean valid() {
            return usable && Double.isFinite(value) && value > 0;
        }
    }

    public record BarCheck(Instant end, BarStatus status, Instant statusTime, Delivery firstDelivery) {}
    public record BarException(BarFlag flag, Delivery delivery) {}

    static void requireArrival(Instant observed, Instant available) {
        Objects.requireNonNull(observed);
        if (available.isBefore(observed)) {
            throw new IllegalArgumentException("Availability precedes observation");
        }
    }

    private static final Comparator<Vix> VIX_ORDER = Comparator.comparing(Vix::observed)
            .thenComparing(Vix::available);

    static Vix vixAt(List<Vix> points, Instant start, Instant end, Instant cutoff, boolean first) {
        return points.stream().filter(Vix::valid)
                .filter(p -> !p.observed().isBefore(start) && !p.observed().isAfter(end)
                        && !p.available().isAfter(cutoff))
                .min(first ? VIX_ORDER : VIX_ORDER.reversed()).orElse(null);
    }

    /** Processes each slot independently and preserves terminal classifications and first-delivery evidence. */
    static final class Bars {
        private final CalendarDay calendar;
        private final Duration grace;
        private final List<Slot> slots = new ArrayList<>();
        private final List<BarException> exceptions = new ArrayList<>();

        Bars(CalendarDay calendar, Duration grace) {
            this.calendar = calendar;
            this.grace = grace;
        }

        void advance(LocalTime time, Instant cutoff, List<BarEvent> history) {
            int count = (int) Duration.between(OPEN, time).toMinutes() / 5;
            while (slots.size() < count) {
                slots.add(new Slot(calendar.at(OPEN.plusMinutes(5L * (slots.size() + 1)))));
            }
            for (Slot slot : slots) {
                slot.advance(history, cutoff);
            }
        }

        List<BarCheck> checks() {
            return slots.stream().map(slot -> slot.check).toList();
        }

        List<Ohlc> prefix() {
            return slots.stream().map(slot -> slot.check)
                    .takeWhile(check -> check.status() == BarStatus.VALID)
                    .map(check -> check.firstDelivery().bar()).toList();
        }

        List<BarException> exceptions() {
            return List.copyOf(exceptions);
        }

        private final class Slot {
            private BarCheck check;
            private final Instant deadline;
            private List<BarEvent> processed = List.of();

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
                for (BarEvent event : visible.subList(processed.size(), visible.size())) {
                    if (check.status() == BarStatus.PENDING && event.available().isAfter(deadline)) {
                        check = new BarCheck(end, BarStatus.MISSING, deadline, null);
                    }
                    if (event instanceof Delivery delivery) {
                        acceptDelivery(delivery);
                    } else if (check.status() == BarStatus.PENDING) {
                        check = new BarCheck(end, BarStatus.MISSING, event.available(), null);
                    }
                }
                processed = visible;
                if (check.status() == BarStatus.PENDING && !cutoff.isBefore(deadline)) {
                    check = new BarCheck(end, BarStatus.MISSING, deadline, null);
                }
            }

            private void acceptDelivery(Delivery delivery) {
                switch (check.status()) {
                    case PENDING -> check = new BarCheck(check.end(),
                            delivery.valid() ? BarStatus.VALID : BarStatus.INVALID,
                            delivery.available(), delivery);
                    case MISSING -> exceptions.add(new BarException(BarFlag.LATE_BAR, delivery));
                    case VALID, INVALID -> exceptions.add(new BarException(BarFlag.BAR_REVISION_IGNORED, delivery));
                }
            }
        }
    }

    private SessionInputs() {}
}
