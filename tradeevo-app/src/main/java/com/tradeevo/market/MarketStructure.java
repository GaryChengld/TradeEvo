package com.tradeevo.market;

import java.util.List;
import java.util.Optional;

import com.tradeevo.market.CausalSwings.Kind;
import com.tradeevo.market.CausalSwings.Pivot;

public final class MarketStructure {
    public enum Relation { HIGHER_HIGH, HIGHER_LOW, LOWER_HIGH, LOWER_LOW, WITHIN_MARGIN }
    public record Comparison(Pivot previous, Pivot latest, double difference, Relation relation) {}
    public record Range(double low, double high) {
        public double points() {
            return high - low;
        }
    }

    private MarketStructure() {}

    public static Optional<Comparison> compare(List<Pivot> pivots, Kind kind, double margin) {
        if (!Double.isFinite(margin) || margin < 0) {
            throw new IllegalArgumentException("Invalid structure margin");
        }
        Pivot latest = null;
        for (Pivot pivot : pivots.reversed()) {
            if (pivot.kind() != kind) {
                continue;
            }
            if (latest != null) {
                double difference = latest.price() - pivot.price();
                Relation relation = Relation.WITHIN_MARGIN;
                if (difference != 0 && latest.price() >= pivot.price() + margin) {
                    relation = kind == Kind.HIGH ? Relation.HIGHER_HIGH : Relation.HIGHER_LOW;
                } else if (difference != 0 && latest.price() <= pivot.price() - margin) {
                    relation = kind == Kind.HIGH ? Relation.LOWER_HIGH : Relation.LOWER_LOW;
                }
                return Optional.of(new Comparison(pivot, latest, difference, relation));
            }
            latest = pivot;
        }
        return Optional.empty();
    }

    /** First bar strictly through the level, excluding the pivot's occurrence bar. */
    public static Optional<Ohlc> firstViolation(List<Ohlc> bars, Pivot pivot) {
        return bars.stream().filter(bar -> bar.end().isAfter(pivot.occurrence()))
                .filter(bar -> pivot.kind() == Kind.LOW ? bar.low() < pivot.price() : bar.high() > pivot.price())
                .findFirst();
    }

    public static Range range(List<Ohlc> bars) {
        double low = bars.getFirst().low();
        double high = bars.getFirst().high();
        for (Ohlc bar : bars) {
            low = Math.min(low, bar.low());
            high = Math.max(high, bar.high());
        }
        return new Range(low, high);
    }
}
