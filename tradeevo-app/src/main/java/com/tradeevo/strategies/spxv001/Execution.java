package com.tradeevo.strategies.spxv001;

import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalTime;
import java.util.List;
import java.util.Objects;

import com.tradeevo.strategies.spxv001.Valuations.Leg;
import com.tradeevo.strategies.spxv001.Valuations.Pair;

/** X1 boundary. Implementations must correlate reports by order ID and preserve their first availability. */
public interface Execution {
    enum Action { SELL_LIMIT, BUY_TO_CLOSE, FLATTEN_RESIDUAL }
    enum Status { WORKING, UNRESOLVED, REJECTED_ZERO, CANCELLED_ZERO, FILLED, NON_ATOMIC }

    /** Positive quantity is long exposure; negative is short. */
    record Exposure(Leg leg, int quantity) {
        public Exposure {
            Objects.requireNonNull(leg);
            if (quantity == 0) throw new IllegalArgumentException("Residual quantity must be nonzero");
        }
    }

    record Order(long id, Action action, Pair pair, int quantity, BigDecimal minimumCredit,
                 LocalTime nominal, Instant submitted, Instant validUntil, List<Exposure> residual) {
        public Order {
            residual = List.copyOf(residual);
        }
    }

    /** All statuses refer to the entire order. NON_ATOMIC carries net residual exposure after reconciliation. */
    record Report(long orderId, Status status, Instant occurred, Instant available,
                  BigDecimal actualPoints, BigDecimal costs, List<Exposure> residual) {
        public Report {
            Objects.requireNonNull(status);
            SessionInputs.requireArrival(occurred, available);
            residual = List.copyOf(residual);
            if (status == Status.FILLED && actualPoints == null) {
                throw new IllegalArgumentException("A complete fill requires actual net points");
            }
            if (status == Status.NON_ATOMIC && residual.isEmpty()) {
                throw new IllegalArgumentException("Non-atomic report requires residual exposure");
            }
        }
    }

    /** An official value and X1's confirmation that there are no unresolved execution effects. */
    record Settlement(Pair pair, BigDecimal officialSpot, Instant occurred, Instant available,
                      BigDecimal costs, boolean executionReconciled) {
        public Settlement {
            Objects.requireNonNull(pair);
            Objects.requireNonNull(officialSpot);
            SessionInputs.requireArrival(occurred, available);
        }
    }

    void submit(Order order);

    /** Return the causally current status, or null if unresolved. */
    Report status(Order order, Instant cutoff);

    /** May return the immediate result, including a fill that won the cancellation race. */
    Report cancel(Order order, Instant cutoff);

    Settlement settlement(Pair pair, Instant cutoff);
}
