package com.tradeevo.strategies.spxv001;

import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalTime;
import java.util.List;
import java.util.Map;
import java.util.Objects;

import com.tradeevo.execution.FillLedger.Fill;
import com.tradeevo.strategies.spxv001.Valuations.Leg;
import com.tradeevo.strategies.spxv001.Valuations.Pair;
import com.tradeevo.strategies.spxv001.Valuations.Series;

/** Outgoing strategy orders. A provider delivers complete, ordered X1/X2 availability batches separately. */
public interface Execution {
    enum Action { SELL_LIMIT, BUY_TO_CLOSE, FLATTEN_RESIDUAL }
    enum Status {
        WORKING, EXPIRY_NOTICE, CANCELLATION_REQUESTED, FILLED, CANCELLED, EXPIRED, REJECTED;

        public boolean terminal() {
            return this == FILLED || this == CANCELLED || this == EXPIRED || this == REJECTED;
        }
    }

    /** Signed desired order quantity. Positive buys, negative sells. */
    record Exposure(Leg leg, int quantity) {
        public Exposure {
            Objects.requireNonNull(leg);
            if (quantity == 0) throw new IllegalArgumentException("Order leg quantity must be nonzero");
        }
    }

    record Order(long id, Action action, Pair pair, int quantity, BigDecimal minimumCredit,
                 LocalTime nominal, Instant submitted, Instant validUntil, List<Exposure> legs) {
        public Order {
            legs = List.copyOf(legs);
        }
    }

    sealed interface Event permits Report, Settlement {
        long sequence();
        Instant occurred();
        Instant available();
    }

    /**
     * A combination's atomic leg reports belong in one event. Terminal reports declare cumulative
     * unsigned filled quantities per leg (omitted means zero), including any fills first reported here.
     */
    record Report(long sequence, long orderId, Status status, Instant occurred, Instant available,
                  List<Fill<Leg>> fills, Map<Leg, Integer> finalQuantities, BigDecimal costs) implements Event {
        public Report {
            Objects.requireNonNull(status);
            SessionInputs.requireArrival(occurred, available);
            fills = List.copyOf(fills);
            finalQuantities = finalQuantities == null ? null : Map.copyOf(finalQuantities);
            if (status.terminal() != (finalQuantities != null)
                    || (finalQuantities != null && finalQuantities.values().stream().anyMatch(q -> q < 0))
                    || (!status.terminal() && costs != null)) {
                throw new IllegalArgumentException("Only terminal reports declare final quantities and costs");
            }
            for (var fill : fills) {
                if (fill.orderId() != orderId || fill.occurred().isAfter(available)) {
                    throw new IllegalArgumentException("Fill must correlate to the order and be causally available");
                }
            }
        }
    }

    enum SettlementSource { OFFICIAL, MODELED_PROXY }

    record Settlement(long sequence, Series series, BigDecimal spot, Instant occurred, Instant available,
                      SettlementSource source) implements Event {
        public Settlement {
            Objects.requireNonNull(series);
            Objects.requireNonNull(spot);
            Objects.requireNonNull(source);
            SessionInputs.requireArrival(occurred, available);
        }
    }

    void submit(Order order);

    void cancel(Order order, Instant requested);
}
