package com.tradeevo.execution;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Objects;
import java.util.function.Function;

/** Reconciles signed fills independently of strategy, instrument, order state and event transport. */
public final class FillLedger<K> {
    public record Fill<K>(String id, long orderId, K contract, int quantity, BigDecimal price, Instant occurred) {
        public Fill {
            if (id.isBlank() || quantity == 0 || quantity == Integer.MIN_VALUE || price.signum() < 0) {
                throw new IllegalArgumentException("Fill requires identity, nonzero quantity and nonnegative price");
            }
            Objects.requireNonNull(contract);
            Objects.requireNonNull(occurred);
        }

        public BigDecimal proceeds() {
            return price.multiply(BigDecimal.valueOf(-(long) quantity));
        }
    }

    private final Map<String, Fill<K>> fills = new LinkedHashMap<>();
    private final Map<K, Integer> exposure = new LinkedHashMap<>();
    private BigDecimal proceeds = BigDecimal.ZERO;

    public boolean apply(Fill<K> fill) {
        var old = fills.get(fill.id());
        if (old != null) {
            if (!old.equals(fill)) {
                throw new IllegalArgumentException("Conflicting fill with identity " + fill.id());
            }
            return false;
        }
        int net = Math.addExact(exposure.getOrDefault(fill.contract(), 0), fill.quantity());
        fills.put(fill.id(), fill);
        if (net == 0) {
            exposure.remove(fill.contract());
        } else {
            exposure.put(fill.contract(), net);
        }
        proceeds = proceeds.add(fill.proceeds());
        return true;
    }

    public Map<K, Integer> exposure() {
        return Collections.unmodifiableMap(new LinkedHashMap<>(exposure));
    }

    public Map<String, Fill<K>> fills() {
        return Collections.unmodifiableMap(new LinkedHashMap<>(fills));
    }

    public BigDecimal proceeds() {
        return proceeds;
    }

    /** Signed intrinsic value of residual positions, in the ledger's price units. */
    public BigDecimal settlement(Function<K, BigDecimal> intrinsic) {
        return exposure.entrySet().stream().map(e -> intrinsic.apply(e.getKey())
                        .multiply(BigDecimal.valueOf(e.getValue())))
                .reduce(BigDecimal.ZERO, BigDecimal::add);
    }
}
