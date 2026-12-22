package com.tradeevo.strategies.spxv001;

import java.time.Duration;
import java.time.Instant;
import java.time.LocalTime;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.function.Supplier;

import com.tradeevo.market.CausalSwings;
import com.tradeevo.market.CausalSwings.Direction;
import com.tradeevo.market.CausalSwings.Kind;
import com.tradeevo.market.CausalSwings.Pivot;
import com.tradeevo.market.MarketStructure;
import com.tradeevo.market.MarketStructure.Comparison;
import com.tradeevo.market.MarketStructure.Range;
import com.tradeevo.market.MarketStructure.Relation;
import com.tradeevo.market.Ohlc;
import com.tradeevo.pricing.NormalDistribution;
import com.tradeevo.pricing.SpreadDirection;
import com.tradeevo.strategies.spxv001.SessionInputs.BarCheck;
import com.tradeevo.strategies.spxv001.SessionInputs.BarStatus;
import com.tradeevo.strategies.spxv001.SessionInputs.Vix;
import com.tradeevo.strategies.spxv001.Valuations.Candidate;
import com.tradeevo.strategies.spxv001.Valuations.Listing;
import com.tradeevo.strategies.spxv001.Valuations.Snapshot;

public final class EntryEvaluation {
    public enum Status { PASS, FAIL, NOT_EVALUABLE }
    public enum Reason {
        NO_TRADE_EARLY_CLOSE, NO_TRADE_NO_RULER, NO_TRADE_DATA_GAP, NO_TRADE_WINDOW_EXPIRED,
        WAIT_BAR_PENDING, WAIT_VIX_STALE, WAIT_NO_STRUCTURE, WAIT_ACTIVITY, WAIT_NO_VALUATION,
        WAIT_NO_CONTRACT, WAIT_EXTENDED, WAIT_ENTRY_PENDING, WAIT_ENTRY_NOT_FILLED,
        ENTER_PCS, ENTER_CCS, EXIT_STOP, EXIT_TARGET, EXIT_TIME,
        EXIT_STOP_SETTLED, EXIT_TARGET_SETTLED, EXIT_TIME_SETTLED,
        EXCEPTION_FLATTENED, EXCEPTION_SETTLED, EXECUTION_EXCEPTION, FILL_ABOVE_SELECTION_BAND,
        LATE_ENTRY_FILL, SUPERSEDED, EXIT_CHECK_UNAVAILABLE, VIX_OBS_CONFLICT,
        VALUATION_SNAPSHOT_CONFLICT, EXECUTION_CONTRACT_VIOLATION, OPENING_BAR_MISSING,
        PRE_WINDOW, WAIT_STATE, WAIT_PERSISTENCE, WAIT_SIDE_TIE, HOLD_LATE,
        EXIT_SURVIVAL_CAP, EXIT_DATA_GAP, EXIT_DEEP_BREAK, EXIT_DETERIORATION, EXIT_HARVEST, EXIT_LATE_DATA,
        EXIT_SURVIVAL_CAP_SETTLED, EXIT_DATA_GAP_SETTLED, EXIT_DEEP_BREAK_SETTLED,
        EXIT_DETERIORATION_SETTLED, EXIT_HARVEST_SETTLED, EXIT_LATE_DATA_SETTLED, SETTLED_LATE_HOLD, SETTLED_HOLD_COMPARATOR
    }

    public enum Applicability { APPLICABLE, NOT_APPLICABLE }

    public record Step(int number, Status status, Reason reason, String detail) {}
    public record Structure(SpreadDirection side, Status direction, Status margin, Status intact,
                            Comparison comparison, Instant violationBar) {
        boolean passes() {
            return direction == Status.PASS && margin == Status.PASS && intact == Status.PASS;
        }

        String firstFailure() {
            if (direction != Status.PASS) return "S1";
            if (margin != Status.PASS) return "S2";
            return intact != Status.PASS ? "S3" : null;
        }
    }
    public record Ruler(double points, Vix vixReference, Instant spotBar) {
        double reversal() {
            return 0.15 * points;
        }

        double margin() {
            return 0.25 * reversal();
        }
    }
    public record Activity(int window, Range range, double expectedRange, double ratio) {}
    public record Alignment(double midpointDistance, double zEntry, double zStop, double stopMovement,
                            double pivotDistance, double limit, double sigmaOption, double lambda,
                            double pivotToShortStrike) {
        public boolean passes() {
            return pivotDistance <= limit;
        }
    }

    public record Decision(List<Step> steps, Reason primary, Ruler ruler, Vix vix, Double spot,
                           Double sigma5, Double sigmaRemaining, Range sessionRange, Activity activity,
                           Direction swingDirection, List<Pivot> pivots, Structure pcs, Structure ccs,
                           Double searchBoundary, List<Candidate> candidates, Candidate selected,
                           Instant snapshotTime, Instant snapshotCompletion, Valuations.Source snapshotSource,
                           Alignment alignment, Applicability optionScaleApplicability,
                           String structurePcs, String structureCcs, Duration valuationOffset) {
        public Decision {
            steps = List.copyOf(steps);
            pivots = List.copyOf(pivots);
            candidates = List.copyOf(candidates);
        }

        boolean enters() {
            return primary == Reason.ENTER_PCS || primary == Reason.ENTER_CCS;
        }
    }

    static Decision evaluate(LocalTime time, Instant cutoff, List<BarCheck> checks, List<Ohlc> prefix,
                             Integer firstBar, Ruler ruler, CausalSwings swings, Vix vix, List<Listing> listings,
                             Supplier<Snapshot> snapshotAt, java.time.LocalDate date) {
        var steps = new ArrayList<Step>();
        boolean gap = checks.stream().anyMatch(c -> c.status() == BarStatus.INVALID || c.status() == BarStatus.MISSING);
        boolean complete = checks.size() == prefix.size();
        steps.add(ruler != null ? pass(1) : firstBar != null
                ? fail(1, Reason.NO_TRADE_NO_RULER, "ruler not formed at 10:00")
                : fail(1, Reason.NO_TRADE_DATA_GAP, "no valid opening initialization"));
        steps.add(gap ? fail(2, Reason.NO_TRADE_DATA_GAP, "INVALID or MISSING")
                : complete ? pass(2) : fail(2, Reason.WAIT_BAR_PENDING, "PENDING"));
        steps.add(vix == null ? fail(3, Reason.WAIT_VIX_STALE, "no eligible VIX") : pass(3));

        Direction direction = swings == null ? Direction.NONE : swings.direction();
        // The swing engine uses zero-based observed offsets. V001 reports one-based expected session indices.
        List<Pivot> pivots = swings == null ? List.of() : swings.pivots().stream()
                .map(p -> new Pivot(p.kind(), p.price(), p.index() + firstBar, p.occurrence(),
                        p.confirmationIndex() + firstBar, p.confirmation())).toList();
        Structure pcs = null;
        Structure ccs = null;
        Structure eligible = null;
        if (ruler != null) {
            pcs = structure(SpreadDirection.BULL_PUT, direction, pivots, prefix, ruler.margin(), complete);
            ccs = structure(SpreadDirection.BEAR_CALL, direction, pivots, prefix, ruler.margin(), complete);
        }
        if (complete && ruler != null) {
            Structure active = direction == Direction.DOWN ? ccs : pcs;
            eligible = active.passes() ? active : null;
            steps.add(eligible != null ? pass(4)
                    : fail(4, Reason.WAIT_NO_STRUCTURE, active.firstFailure()));
        } else {
            steps.add(unavailable(4, steps, 1, 2));
        }

        var last = checks.getLast();
        Double spot = last.status() == BarStatus.VALID ? last.firstDelivery().close() : null;
        Double sigma5 = spot != null && vix != null ? com.tradeevo.market.SessionRuler.fiveMinute(spot, vix.value()) : null;
        Double sigmaRemaining = sigma5 == null ? null : com.tradeevo.market.SessionRuler.remainingFromFiveMinute(
                sigma5, Duration.between(time, SessionInputs.CLOSE).toMinutes() / 5.0);
        int window = Math.min(12, checks.size());
        var recent = checks.subList(checks.size() - window, checks.size());
        Activity activity = null;
        if (complete && sigma5 != null) {
            Range range = MarketStructure.range(recent.stream().map(c -> c.firstDelivery().bar()).toList());
            double expected = 1.5958 * sigma5 * Math.sqrt(window);
            activity = new Activity(window, range, expected, range.points() / expected);
        }
        steps.add(activity == null ? unavailable(5, steps, 2, 3)
                : activity.ratio() <= 1.50 ? pass(5) : fail(5, Reason.WAIT_ACTIVITY, "activity ratio above 1.50"));

        Valuations.Selection selection = null;
        Snapshot snapshot = null;
        Double boundary = null;
        if (eligible != null && sigmaRemaining != null) {
            var side = eligible.side();
            boundary = spot + (side == SpreadDirection.BULL_PUT ? -2.5 : 2.5) * sigmaRemaining;
            Listing listing = listingAt(listings, side, date, cutoff);
            if (listing != null) {
                var pairs = Valuations.candidatePairs(listing, side, spot, sigmaRemaining);
                if (!pairs.isEmpty()) snapshot = snapshotAt.get();
                selection = Valuations.select(pairs, snapshot, side);
            }
            steps.add(selection != null && selection.complete() ? pass(6)
                    : fail(6, Reason.WAIT_NO_VALUATION, listing == null ? "listing" : "snapshot or candidate marks"));
        } else {
            steps.add(unavailable(6, steps, 3, 4));
        }

        Candidate selected = selection == null ? null : selection.selected();
        if (selection == null || !selection.complete()) {
            steps.add(unavailable(7, steps, 6));
        } else {
            steps.add(selected == null
                    ? fail(7, Reason.WAIT_NO_CONTRACT, selection.candidates().isEmpty() ? "EMPTY" : "BAND")
                    : pass(7));
        }
        Alignment alignment = null;
        if (selected != null) {
            alignment = alignment(spot, eligible.comparison().latest().price(), sigmaRemaining, selected);
        }
        steps.add(alignment == null ? unavailable(8, steps, 7)
                : alignment.passes() ? pass(8) : fail(8, Reason.WAIT_EXTENDED, "pivot outside alignment limit"));

        Reason primary = steps.stream().filter(step -> step.status() != Status.PASS && step.reason() != null)
                .map(Step::reason).findFirst().orElse(null);
        if (primary == null) {
            primary = eligible.side() == SpreadDirection.BULL_PUT ? Reason.ENTER_PCS : Reason.ENTER_CCS;
        }
        return new Decision(steps, primary, ruler, vix, spot, sigma5, sigmaRemaining,
                complete ? MarketStructure.range(prefix) : null, activity, direction, pivots, pcs, ccs, boundary,
                selection == null ? List.of() : selection.candidates(), selected,
                snapshot == null ? null : snapshot.observed(), snapshot == null ? null : snapshot.completed(),
                snapshot == null ? null : snapshot.source(), alignment,
                selected == null ? Applicability.NOT_APPLICABLE : Applicability.APPLICABLE,
                structureOutcome(complete, pcs, false), structureOutcome(complete, ccs, true),
                snapshot == null ? null : Duration.between(cutoff.minus(SessionInputs.Timing.R4.evaluationDelay()),
                        snapshot.observed()));
    }

    private static String structureOutcome(boolean complete, Structure structure, boolean call) {
        if (!complete || structure == null) return "NOT_EVALUABLE";
        if (structure.passes()) return "PASS";
        return structure.firstFailure() + (call ? "′" : "");
    }

    public record ListingAssessment(Listing listing,String disposition) {}
    public record ListingTrace(Listing selected,String disposition,List<ListingAssessment> assessments) {
        public ListingTrace { assessments = List.copyOf(assessments); }
    }

    public static Listing listingAt(List<Listing> listings, SpreadDirection side, java.time.LocalDate date,
                                     Instant cutoff) {
        return listingAt(listings,side,date,cutoff,null);
    }

    /** Optional diagnostic trace from the existing listing gate. V001 callers keep the original interface. */
    public static Listing listingAt(List<Listing> listings,SpreadDirection side,java.time.LocalDate date,
                                    Instant cutoff,java.util.function.Consumer<ListingTrace> trace) {
        var eligible = listings.stream()
                .filter(l -> l.series().expiration().equals(date) && l.type() == side.optionType()
                        && !l.available().isAfter(cutoff))
                .sorted(Comparator.comparing(Listing::available).reversed()).toList();
        Listing newest = eligible.isEmpty() ? null : eligible.getFirst();
        boolean conflict = newest != null && eligible.stream().anyMatch(l -> !l.series().equals(newest.series())
                || (l.available().equals(newest.available()) && !l.strikes().equals(newest.strikes())));
        Listing selected = conflict ? null : newest;
        if (trace != null) {
            List<ListingAssessment> assessments = new ArrayList<>();
            for (Listing listing : listings) {
                if (listing.available().isAfter(cutoff)) continue; // Not visible to this decision.
                String status = !listing.series().expiration().equals(date) ? "EXPIRATION_MISMATCH"
                        : listing.type()!=side.optionType() ? "SIDE_MISMATCH"
                        : conflict ? !listing.series().equals(newest.series()) ? "SERIES_CONFLICT"
                        : listing.available().equals(newest.available()) && !listing.strikes().equals(newest.strikes())
                                ? "STRIKE_SET_CONFLICT" : "ELIGIBLE_GATE_CONFLICT"
                        : listing.equals(selected) ? "SELECTED" : "OLDER_ELIGIBLE";
                assessments.add(new ListingAssessment(listing,status));
            }
            trace.accept(new ListingTrace(selected,conflict ? "CONFLICT" : selected==null ? "NONE_ELIGIBLE" : "SELECTED",assessments));
        }
        return selected;
    }

    private static Structure structure(SpreadDirection side, Direction direction, List<Pivot> pivots,
                                       List<Ohlc> prefix, double margin, boolean complete) {
        boolean put = side == SpreadDirection.BULL_PUT;
        var comparison = MarketStructure.compare(pivots, put ? Kind.LOW : Kind.HIGH, margin).orElse(null);
        boolean meetsMargin = comparison != null && comparison.relation() ==
                (put ? Relation.HIGHER_LOW : Relation.LOWER_HIGH);
        var latest = pivots.reversed().stream().filter(p -> p.kind() == (put ? Kind.LOW : Kind.HIGH)).findFirst();
        var violation = latest.flatMap(p -> MarketStructure.firstViolation(prefix, p)).map(Ohlc::end).orElse(null);
        return new Structure(side, complete ? status(direction == (put ? Direction.UP : Direction.DOWN))
                : Status.NOT_EVALUABLE, complete ? status(meetsMargin) : Status.NOT_EVALUABLE,
                violation != null ? Status.FAIL : latest.isPresent() && complete ? Status.PASS : Status.NOT_EVALUABLE,
                comparison, violation);
    }

    static Alignment alignment(double spot, double pivot, double sigmaRemaining, Candidate candidate) {
        var pair = candidate.pair();
        double shortStrike = pair.shortStrike().doubleValue();
        double midpoint = (shortStrike + pair.longStrike().doubleValue()) / 2;
        double distance = Math.abs(spot - midpoint);
        double c = candidate.mark().points().doubleValue();
        double zEntry = inverseNormal(1 - c / Valuations.WIDTH);
        double zStop = inverseNormal(1 - 2 * c / Valuations.WIDTH);
        double movement = distance * (1 - zStop / zEntry);
        double sigmaOption = distance / zEntry;
        return new Alignment(distance, zEntry, zStop, movement, pair.side().distance(spot, pivot), 0.75 * movement,
                sigmaOption, sigmaOption / sigmaRemaining, pair.side().distance(pivot, shortStrike));
    }

    /** Bisection over the positive quantiles used by the V001 selection band. */
    private static double inverseNormal(double p) {
        double low = 0;
        double high = 4;
        for (int i = 0; i < 48; i++) {
            double mid = (low + high) / 2;
            if (NormalDistribution.cdf(mid) < p) {
                low = mid;
            } else {
                high = mid;
            }
        }
        return (high + low) / 2;
    }

    private static Status status(boolean passes) {
        return passes ? Status.PASS : Status.FAIL;
    }

    private static Step pass(int number) {
        return new Step(number, Status.PASS, null, null);
    }

    private static Step fail(int number, Reason reason, String detail) {
        return new Step(number, Status.FAIL, reason, detail);
    }

    private static Step unavailable(int number, List<Step> steps, int... prerequisites) {
        List<Integer> missing = new ArrayList<>();
        for (int prerequisite : prerequisites) {
            if (steps.get(prerequisite - 1).status() != Status.PASS) missing.add(prerequisite);
        }
        return new Step(number, Status.NOT_EVALUABLE, null, "Non-passing prerequisites " + missing);
    }

    private EntryEvaluation() {}
}
