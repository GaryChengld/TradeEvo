package com.tradeevo.strategies.spxv001;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalTime;
import java.util.Comparator;
import java.util.ArrayList;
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
                           Map<Pair, Value> pairValues, Map<Leg, Value> legValues, String identity) {
        public Snapshot(Instant observed, Instant completed, Source source,
                        Map<Pair, Value> pairValues, Map<Leg, Value> legValues) {
            this(observed, completed, source, pairValues, legValues, "");
        }

        public Snapshot {
            SessionInputs.requireArrival(observed, completed);
            Objects.requireNonNull(source);
            Objects.requireNonNull(identity);
            pairValues = Map.copyOf(pairValues);
            legValues = Map.copyOf(legValues);
            for (var value : pairValues.values()) {
                SessionInputs.requireArrival(observed, value.available());
            }
            for (var value : legValues.values()) {
                SessionInputs.requireArrival(observed, value.available());
            }
        }

        Snapshot visibleAt(Instant cutoff) {
            return new Snapshot(observed, completed, source, visible(pairValues, cutoff), visible(legValues, cutoff),
                    identity);
        }

        private static <K> Map<K, Value> visible(Map<K, Value> values, Instant cutoff) {
            return values.entrySet().stream().filter(e -> !e.getValue().available().isAfter(cutoff))
                    .collect(Collectors.toUnmodifiableMap(Map.Entry::getKey, Map.Entry::getValue));
        }

        public Mark mark(Pair pair) { return mark(pair,null); }

        public Mark mark(Pair pair,java.util.function.Consumer<MarkAssessment> trace) {
            Value direct = pairValues.get(pair);
            Derived legs = legValue(pair);
            Comparison comparison = comparison(direct, legs);
            Mark result;
            String disposition;
            if (direct != null) {
                result = direct.valid() && inRange(pair, direct.points())
                        ? new Mark(rounded(direct.points()), source, observed, direct.available(), comparison) : null;
                disposition = result!=null ? "DIRECT" : !direct.valid() ? "DIRECT_INVALID" : "DIRECT_OUT_OF_RANGE";
            } else {
                result = legs != null && inRange(pair, legs.points())
                        ? new Mark(rounded(legs.points()), source, observed, legs.available(), null) : null;
                disposition = result!=null ? "LEG_DERIVED" : legs==null ? "LEGS_UNAVAILABLE_OR_INVALID" : "LEG_VALUE_OUT_OF_RANGE";
            }
            if (trace!=null) trace.accept(new MarkAssessment(pair,direct,
                    legValues.get(new Leg(pair.series(),pair.side().optionType(),pair.shortStrike())),
                    legValues.get(new Leg(pair.series(),pair.side().optionType(),pair.longStrike())),
                    legs==null ? null : legs.points(),result,disposition));
            return result;
        }

        Comparison comparison(Pair pair) {
            return comparison(pairValues.get(pair), legValue(pair));
        }

        private static Comparison comparison(Value direct, Derived legs) {
            return direct != null && legs != null
                    ? new Comparison(legs.points(), direct.points() == null ? null : direct.points().subtract(legs.points()))
                    : null;
        }

        private Derived legValue(Pair pair) {
            var type = pair.side().optionType();
            Value s = legValues.get(new Leg(pair.series(), type, pair.shortStrike()));
            Value l = legValues.get(new Leg(pair.series(), type, pair.longStrike()));
            if (s == null || l == null || !s.valid() || !l.valid()
                    || s.points().signum() < 0 || l.points().signum() < 0) {
                return null;
            }
            return new Derived(s.points().subtract(l.points()),
                    s.available().isAfter(l.available()) ? s.available() : l.available());
        }
    }

    private record Derived(BigDecimal points, Instant available) {}
    public record Comparison(BigDecimal legDerived, BigDecimal directMinusDerived) {}
    public record Mark(BigDecimal points, Source source, Instant observed, Instant available, Comparison comparison) {}
    public record Candidate(Pair pair, Mark mark, Comparison comparison) {}
    public record MarkAssessment(Pair pair,Value direct,Value shortLeg,Value longLeg,
                                 BigDecimal derivedPoints,Mark result,String disposition) {}
    public record SnapshotChoice(Snapshot snapshot, Instant conflictAt) {}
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

    public record SnapshotAssessment(String identity,Instant observed,Instant completed,Source source,Snapshot visible,String disposition) {}
    public record SnapshotTrace(SnapshotChoice choice,List<SnapshotAssessment> assessments) {
        public SnapshotTrace { assessments = List.copyOf(assessments); }
    }

    public static SnapshotChoice snapshotAt(List<Snapshot> snapshots, Instant nominal, Instant cutoff, Duration age,
                                     Source source) {
        return snapshotAt(snapshots,nominal,cutoff,age,source,null);
    }

    public static SnapshotChoice snapshotAt(List<Snapshot> snapshots,Instant nominal,Instant cutoff,Duration age,
                                            Source source,java.util.function.Consumer<SnapshotTrace> trace) {
        Instant earliest = nominal.minus(age);
        List<Snapshot> eligible = new ArrayList<>();
        List<SnapshotAssessment> assessments = new ArrayList<>();
        for (Snapshot snapshot : snapshots) {
            if (snapshot.completed().isAfter(cutoff)) continue;
            String rejection = snapshot.source()!=source ? "SOURCE_MISMATCH" : snapshot.observed().isBefore(earliest)
                    ? "STALE" : snapshot.observed().isAfter(cutoff) ? "OBSERVATION_AFTER_CUTOFF" : null;
            if (rejection!=null) {
                if (trace!=null) assessments.add(new SnapshotAssessment(snapshot.identity(),snapshot.observed(),snapshot.completed(),snapshot.source(),null,rejection));
            } else {
                Snapshot visible = snapshot.visibleAt(cutoff);
                eligible.add(visible);
                if (trace!=null) assessments.add(new SnapshotAssessment(snapshot.identity(),snapshot.observed(),snapshot.completed(),snapshot.source(),visible,"ELIGIBLE"));
            }
        }
        var ordered = eligible.stream().distinct().sorted(Comparator.comparing(Snapshot::observed).reversed()).toList();
        SnapshotChoice choice = ordered.isEmpty() ? new SnapshotChoice(null,null)
                : ordered.size()>1 && ordered.get(0).observed().equals(ordered.get(1).observed())
                ? new SnapshotChoice(null,ordered.getFirst().observed()) : new SnapshotChoice(ordered.getFirst(),null);
        if (trace!=null) {
            var finalAssessments = assessments.stream().map(a -> a.visible()==null ? a : new SnapshotAssessment(
                    a.identity(),a.observed(),a.completed(),a.source(),a.visible(),choice.conflictAt()!=null && a.visible().observed().equals(choice.conflictAt())
                            ? "LATEST_CONFLICT" : a.visible().equals(choice.snapshot()) ? "SELECTED" : "OTHER_ELIGIBLE")).toList();
            trace.accept(new SnapshotTrace(choice,finalAssessments));
        }
        return choice;
    }

    public record StrikeAssessment(BigDecimal strike,double distance,Pair pair,String disposition) {}

    public static List<Pair> candidatePairs(Listing listing, SpreadDirection side, double spot, double sigmaRem) {
        return candidatePairs(listing,side,spot,sigmaRem,null);
    }

    /** Capture the actual strike-grid filtering without running a second selection. */
    public static List<Pair> candidatePairs(Listing listing,SpreadDirection side,double spot,double sigmaRem,
                                            java.util.function.Consumer<StrikeAssessment> trace) {
        List<Pair> result = new ArrayList<>();
        for (BigDecimal strike : listing.strikes().stream().sorted().toList()) {
            double distance = side.distance(spot,strike.doubleValue());
            if (!(distance > 0 && distance <= 2.5*sigmaRem)) {
                if (trace!=null) trace.accept(new StrikeAssessment(strike,distance,null,
                        distance<=0 ? "NOT_ADVERSE_SIDE" : "OUTSIDE_BOUNDARY"));
                continue;
            }
            Pair pair = new Pair(listing.series(),side,strike,strike.add(BigDecimal.valueOf(
                    side == SpreadDirection.BULL_PUT ? -WIDTH : WIDTH)));
            boolean listed = listing.strikes().contains(pair.longStrike());
            if (trace!=null) trace.accept(new StrikeAssessment(strike,distance,pair,listed ? "CANDIDATE" : "LONG_STRIKE_UNLISTED"));
            if (listed) result.add(pair);
        }
        return List.copyOf(result);
    }

    static Selection select(List<Pair> pairs, Snapshot snapshot, SpreadDirection side) {
        var candidates = pairs.stream()
                .map(pair -> snapshot == null ? new Candidate(pair, null, null)
                        : new Candidate(pair, snapshot.mark(pair), snapshot.comparison(pair))).toList();
        if (candidates.stream().anyMatch(c -> c.mark() == null)) {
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
        return value.scale() > 2 ? value.setScale(2, RoundingMode.HALF_UP) : value;
    }

    private static boolean inRange(Pair pair, BigDecimal points) {
        return points.signum() >= 0 && points.compareTo(pair.shortStrike().subtract(pair.longStrike()).abs()) <= 0;
    }

    private static BigDecimal strike(BigDecimal value) {
        if (value.signum() <= 0) {
            throw new IllegalArgumentException("Strike must be positive");
        }
        return value.stripTrailingZeros();
    }

    private Valuations() {}
}
