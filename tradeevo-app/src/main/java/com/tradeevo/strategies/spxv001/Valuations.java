package com.tradeevo.strategies.spxv001;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalTime;
import java.util.Comparator;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.stream.Collectors;

import com.tradeevo.pricing.OptionType;
import com.tradeevo.pricing.SpreadDirection;
import com.tradeevo.pricing.SpreadPricer;

public final class Valuations {
    public static final int WIDTH = 10;
    public static final BigDecimal MIN_CREDIT = new BigDecimal("1.00");
    static final BigDecimal MAX_SELECTION = new BigDecimal("1.20");
    private static final BigDecimal TARGET = new BigDecimal("1.10");

    public enum Source { MODEL, QUOTE }
    public record Series(String id, LocalDate expiration) {
        public Series {
            if (id.isBlank()) {
                throw new IllegalArgumentException("Missing PM-settled series identity");
            }
            Objects.requireNonNull(expiration);
        }
    }

    public record Pair(Series series, SpreadDirection side, BigDecimal shortStrike, BigDecimal longStrike) {
        public Pair {
            Objects.requireNonNull(series);
            Objects.requireNonNull(side);
            shortStrike = strike(shortStrike);
            longStrike = strike(longStrike);
        }
    }

    public record Leg(Series series, OptionType type, BigDecimal strike) {
        public Leg {
            Objects.requireNonNull(series);
            Objects.requireNonNull(type);
            strike = Valuations.strike(strike);
        }
    }

    /** Each listing is explicitly known as of the supplied availability time. */
    public record Listing(Series series, OptionType type, Set<BigDecimal> strikes, Instant available) {
        public Listing {
            Objects.requireNonNull(series);
            Objects.requireNonNull(type);
            Objects.requireNonNull(available);
            strikes = strikes.stream().map(Valuations::strike).collect(Collectors.toUnmodifiableSet());
        }
    }

    /** A null points value represents missing; a false usable value represents a rejected result. */
    public record Value(BigDecimal points, Instant available, boolean usable) {
        public Value {
            Objects.requireNonNull(available);
        }

        boolean valid() {
            return usable && points != null;
        }
    }

    /** Provider-certified coherent set. The provider supplies its completion availability. */
    public record Snapshot(Instant observed, Instant completed, Source source,
                           Map<Pair, Value> pairValues, Map<Leg, Value> legValues) {
        public Snapshot {
            SessionInputs.requireArrival(observed, completed);
            Objects.requireNonNull(source);
            pairValues = Map.copyOf(pairValues);
            legValues = Map.copyOf(legValues);
            for (var value : pairValues.values()) {
                SessionInputs.requireArrival(observed, value.available());
            }
            for (var value : legValues.values()) {
                SessionInputs.requireArrival(observed, value.available());
            }
        }

        boolean availableAt(Instant cutoff) {
            return !completed.isAfter(cutoff)
                    && pairValues.values().stream().noneMatch(v -> v.available().isAfter(cutoff))
                    && legValues.values().stream().noneMatch(v -> v.available().isAfter(cutoff));
        }

        public Mark mark(Pair pair) {
            Value direct = pairValues.get(pair);
            var type = pair.side().optionType();
            Value s = legValues.get(new Leg(pair.series(), type, pair.shortStrike()));
            Value l = legValues.get(new Leg(pair.series(), type, pair.longStrike()));
            boolean legsValid = s != null && s.valid() && l != null && l.valid();
            if (direct != null) {
                if (!direct.valid() || (legsValid && rounded(direct.points()).compareTo(
                        rounded(s.points().subtract(l.points()))) != 0)) {
                    return null;
                }
                return new Mark(rounded(direct.points()), source, observed, direct.available());
            }
            if (!legsValid) {
                return null;
            }
            return new Mark(rounded(s.points().subtract(l.points())), source, observed,
                    s.available().isAfter(l.available()) ? s.available() : l.available());
        }
    }

    public record Mark(BigDecimal points, Source source, Instant observed, Instant available) {}
    public record Candidate(Pair pair, Mark mark) {}
    record Selection(boolean complete, List<Candidate> candidates, Candidate selected) {}

    /** Creates a MODEL snapshot using the supplied TradeEVO pricer and caller-evidenced timing. */
    public static Snapshot modelSnapshot(SpreadPricer model, double spx, double vix, LocalTime modelTime,
                                         List<Pair> pairs, Instant observed, Instant available) {
        Map<Pair, Value> values = pairs.stream().collect(Collectors.toUnmodifiableMap(pair -> pair, pair -> {
            double points = model.price(spx, vix, modelTime, pair.side(),
                    pair.shortStrike().doubleValue(), pair.longStrike().doubleValue());
            return new Value(BigDecimal.valueOf(points), available, true);
        }));
        return new Snapshot(observed, available, Source.MODEL, values, Map.of());
    }

    static Snapshot snapshotAt(List<Snapshot> snapshots, Instant nominal, Instant cutoff, Duration age) {
        Instant earliest = nominal.minus(age);
        List<Snapshot> eligible = snapshots.stream()
                .filter(s -> !s.observed().isBefore(earliest) && !s.observed().isAfter(cutoff)
                        && s.availableAt(cutoff))
                .sorted(Comparator.comparing(Snapshot::observed).reversed()).toList();
        if (eligible.isEmpty() || (eligible.size() > 1
                && eligible.get(0).observed().equals(eligible.get(1).observed()))) {
            return null;
        }
        return eligible.getFirst();
    }

    static Selection select(Listing listing, Snapshot snapshot, SpreadDirection side, double spot, double sigmaRem) {
        var candidates = listing.strikes().stream().sorted().filter(k -> {
            double distance = side.distance(spot, k.doubleValue());
            return distance > 0 && distance <= 2.5 * sigmaRem;
        }).map(k -> new Pair(listing.series(), side, k, k.add(BigDecimal.valueOf(
                side == SpreadDirection.BULL_PUT ? -WIDTH : WIDTH))))
                .filter(pair -> listing.strikes().contains(pair.longStrike()))
                .map(pair -> new Candidate(pair, snapshot == null ? null : snapshot.mark(pair))).toList();
        if (snapshot == null || candidates.stream().anyMatch(c -> c.mark() == null)) {
            return new Selection(false, candidates, null);
        }
        var best = candidates.stream().filter(c -> c.mark().points().compareTo(MIN_CREDIT) >= 0
                        && c.mark().points().compareTo(MAX_SELECTION) <= 0)
                .min(Comparator.<Candidate, BigDecimal>comparing(c -> c.mark().points().subtract(TARGET).abs())
                        .thenComparing(c -> c.pair().shortStrike(),
                                side == SpreadDirection.BULL_PUT ? Comparator.<BigDecimal>naturalOrder()
                                        : Comparator.<BigDecimal>reverseOrder())).orElse(null);
        return new Selection(true, candidates, best);
    }

    private static BigDecimal rounded(BigDecimal value) {
        return value.setScale(2, RoundingMode.HALF_UP);
    }

    private static BigDecimal strike(BigDecimal value) {
        if (value.signum() <= 0) {
            throw new IllegalArgumentException("Strike must be positive");
        }
        return value.stripTrailingZeros();
    }

    private Valuations() {}
}
