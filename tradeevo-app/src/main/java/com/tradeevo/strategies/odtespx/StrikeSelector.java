package com.tradeevo.strategies.odtespx;

import java.math.BigDecimal;
import java.math.MathContext;
import java.math.RoundingMode;
import java.time.LocalTime;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;

import com.tradeevo.pricing.OptionDeltas;
import com.tradeevo.pricing.SpreadDirection;
import com.tradeevo.pricing.SpreadPricer;

/**
 * Picks the short strike and prices the spread (design §8.1). {@link StrikeSelection#DELTA} (default) is the historical
 * rule; {@link StrikeSelection#CREDIT} (E023) is credit-first and is specified in
 * {@code experiments/E023-design-revision-2.md} §10-§11 and {@code E023-final-design.md}.
 */
final class StrikeSelector {

    /** How many grid steps out of the money the DELTA search may go. */
    static final int MAX_STEPS = 200;

    /** CREDIT: the legacy outer anchor distance of the PCV2 universe (a boundary constant, not a distance floor). */
    static final int LEGACY_OUTER_ANCHOR = 30;

    /** CREDIT: points beyond the anchor where the universe ends (inclusive). */
    static final int OUTER_OFFSET = 500;

    /** Price-domain tolerance, option points (tie-break only). Never widens the credit band. */
    static final BigDecimal PRICE_TOLERANCE = new BigDecimal("1e-12");

    /**
     * A spread to sell.
     *
     * @param shortDelta model delta of the short leg (signed: negative for a put)
     * @param price      model value of the spread, before slippage
     */
    record Candidate(SpreadDirection direction, double shortStrike, double longStrike, double shortDelta, double price) {
    }

    /** The decision status of a CREDIT selection. */
    enum Status {
        FEASIBLE, MISSING_MARKET_DATA, INVALID_PRICING, INCOMPLETE_SEARCH, SUPPORTED_NO_FEASIBLE_SPREAD
    }

    /**
     * The outcome of one selection. Under DELTA only {@code candidate} is meaningful ({@code status} null). Under CREDIT
     * {@code candidate} is non-null only when {@code status} is FEASIBLE; {@code provisional} is the best known candidate
     * of an IC2 decision (recorded, never traded).
     */
    record Selection(Status status, String reason, Candidate candidate, Candidate provisional, int universe,
            int structural, int unresolved, int inBand, double longDelta) {

        /** The facts a CREDIT selection adds to the decision facts, keyed with the side prefix ("call" or "put"). */
        Map<String, Object> facts(String side) {
            Map<String, Object> f = new LinkedHashMap<>();
            if (status == null) {
                return f;
            }
            f.put(side + "SelectionStatus", status.name());
            f.put(side + "SelectionReason", reason);
            f.put(side + "SelectionUniverse", universe);
            f.put(side + "SelectionStructural", structural);
            f.put(side + "SelectionUnresolved", unresolved);
            f.put(side + "SelectionInBand", inBand);
            if (provisional != null) {
                f.put(side + "ProvisionalShortStrike", provisional.shortStrike());
            }
            if (candidate != null && Double.isFinite(longDelta)) {
                f.put(side + "LongDelta", longDelta);
            }
            return f;
        }
    }

    private final OdteSettings settings;
    private final SpreadPricer pricer;
    private final OptionDeltas deltas;

    StrikeSelector(OdteSettings settings, SpreadPricer pricer, OptionDeltas deltas) {
        this.settings = settings;
        this.pricer = pricer;
        this.deltas = deltas;
    }

    /**
     * The candidate, or empty. DELTA: the first strike, walking out of the money from one grid step beyond spot, whose
     * |delta| is at most {@code shortDelta}; the long leg is {@code width} further out. Empty if none is found within
     * {@link #MAX_STEPS} steps or the spread price is not a number in {@code [0, width]}. CREDIT: the FEASIBLE candidate.
     */
    Optional<Candidate> select(SpreadDirection direction, double spx, double vix, LocalTime t) {
        return Optional.ofNullable(selectDetailed(direction, spx, vix, t).candidate());
    }

    Selection selectDetailed(SpreadDirection direction, double spx, double vix, LocalTime t) {
        if (settings.strikeSelection() == StrikeSelection.CREDIT) {
            return selectCredit(direction, spx, vix, t);
        }
        return new Selection(null, null, selectDelta(direction, spx, vix, t), null, 0, 0, 0, 0, Double.NaN);
    }

    private Candidate selectDelta(SpreadDirection direction, double spx, double vix, LocalTime t) {
        double step = settings.strikeStep();
        boolean call = direction == SpreadDirection.BEAR_CALL;
        double first = call ? Math.floor(spx / step) * step + step : Math.ceil(spx / step) * step - step;
        for (int i = 0; i < MAX_STEPS; i++) {
            double strike = call ? first + i * step : first - i * step;
            if (strike <= 0) {
                return null;
            }
            double delta = deltas.delta(spx, strike, vix, t, direction.optionType());
            if (Double.isFinite(delta) && Math.abs(delta) <= settings.shortDelta()) {
                double longStrike = call ? strike + settings.width() : strike - settings.width();
                if (longStrike <= 0) {
                    return null;
                }
                double price = pricer.price(spx, vix, t, direction, strike, longStrike);
                if (!Double.isFinite(price) || price < 0 || price > settings.width()) {
                    return null;
                }
                return new Candidate(direction, strike, longStrike, delta, price);
            }
        }
        return null;
    }

    // ---- CREDIT (E023) ----

    private Selection selectCredit(SpreadDirection direction, double spx, double vix, LocalTime t) {
        if (!Double.isFinite(spx) || spx <= 0) {
            return missing("MD1");
        }
        if (!Double.isFinite(vix) || vix <= 0) {
            return missing("MD2");
        }
        if (t == null) {
            return missing("MD3");
        }
        boolean call = direction == SpreadDirection.BEAR_CALL;
        List<BigDecimal> shorts = universe(BigDecimal.valueOf(spx), BigDecimal.valueOf(settings.strikeStep()), call);
        double width = settings.width();
        double low = settings.creditBandLow();
        double high = settings.creditBandHigh();
        int structural = 0;
        int unresolved = 0;
        List<Quote> inBand = new ArrayList<>();
        Double outerEndCredit = null; // adjusted credit of the farthest strike that was valued and resolved
        int valued = 0;
        int failed = 0; // pricer exceptions, a subset of the unresolved quotes
        for (BigDecimal shortStrike : shorts) {
            BigDecimal longStrike = call ? shortStrike.add(BigDecimal.valueOf(width))
                    : shortStrike.subtract(BigDecimal.valueOf(width));
            if (longStrike.signum() <= 0) {
                structural++;
                continue;
            }
            valued++;
            outerEndCredit = null;
            double gross;
            try {
                gross = pricer.price(spx, vix, t, direction, shortStrike.doubleValue(), longStrike.doubleValue());
            } catch (RuntimeException e) {
                gross = Double.NaN;
                failed++;
            }
            if (!Double.isFinite(gross)) {
                unresolved++;
                continue;
            }
            double adjusted = Math.min(width, gross) - settings.slippage();
            outerEndCredit = adjusted;
            boolean valid = adjusted > 0 && adjusted < width;
            if (valid && adjusted >= low && adjusted <= high) {
                inBand.add(new Quote(shortStrike, longStrike, gross, adjusted));
            }
        }
        int n = shorts.size();
        if (valued == 0) {
            return result(Status.INVALID_PRICING, "IP1", null, null, n, structural, unresolved, 0);
        }
        if (unresolved == valued) {
            // IP3: the pricer failed for the whole decision; IP2: every strike unresolved otherwise
            return result(Status.INVALID_PRICING, failed == valued ? "IP3" : "IP2", null, null, n, structural,
                    unresolved, 0);
        }
        Quote best = inBand.isEmpty() ? null : best(inBand, spx, call);
        if (unresolved > 0) {
            if (best == null) {
                return result(Status.INCOMPLETE_SEARCH, "IC1", null, null, n, structural, unresolved, 0);
            }
            return result(Status.INCOMPLETE_SEARCH, "IC2", null, candidate(direction, best, spx, vix, t), n, structural,
                    unresolved, inBand.size());
        }
        if (best != null) {
            Candidate c = candidate(direction, best, spx, vix, t);
            return new Selection(Status.FEASIBLE, "OK", c, null, n, structural, 0, inBand.size(),
                    longDelta(direction, best, spx, vix, t));
        }
        if (outerEndCredit != null && outerEndCredit > high) {
            return result(Status.INCOMPLETE_SEARCH, "IC3", null, null, n, structural, 0, 0);
        }
        return result(Status.SUPPORTED_NO_FEASIBLE_SPREAD, "NF1", null, null, n, structural, 0, 0);
    }

    private Selection missing(String reason) {
        return new Selection(Status.MISSING_MARKET_DATA, reason, null, null, 0, 0, 0, 0, Double.NaN);
    }

    private Selection result(Status status, String reason, Candidate candidate, Candidate provisional, int universe,
            int structural, int unresolved, int inBand) {
        return new Selection(status, reason, candidate, provisional, universe, structural, unresolved, inBand,
                Double.NaN);
    }

    private record Quote(BigDecimal shortStrike, BigDecimal longStrike, double gross, double adjusted) {
    }

    private Candidate candidate(SpreadDirection direction, Quote q, double spx, double vix, LocalTime t) {
        double delta = deltas.delta(spx, q.shortStrike().doubleValue(), vix, t, direction.optionType());
        return new Candidate(direction, q.shortStrike().doubleValue(), q.longStrike().doubleValue(), delta, q.gross());
    }

    private double longDelta(SpreadDirection direction, Quote q, double spx, double vix, LocalTime t) {
        return deltas.delta(spx, q.longStrike().doubleValue(), vix, t, direction.optionType());
    }

    /**
     * The winner: the smallest |adjusted - target|; every quote within {@link #PRICE_TOLERANCE} of the minimum deviation
     * ties (measured against the minimum, never pairwise, so the result is independent of order); among the tied the
     * farther out of the money, then the lower short strike, then the lower long strike.
     */
    private Quote best(List<Quote> quotes, double spx, boolean call) {
        BigDecimal target = BigDecimal.valueOf(settings.targetCredit());
        BigDecimal spot = BigDecimal.valueOf(spx);
        List<BigDecimal> dev = new ArrayList<>();
        BigDecimal min = null;
        for (Quote q : quotes) {
            BigDecimal d = BigDecimal.valueOf(q.adjusted()).subtract(target).abs();
            dev.add(d);
            if (min == null || d.compareTo(min) < 0) {
                min = d;
            }
        }
        Quote best = null;
        BigDecimal bestDistance = null;
        for (int i = 0; i < quotes.size(); i++) {
            if (dev.get(i).subtract(min).compareTo(PRICE_TOLERANCE) > 0) {
                continue;
            }
            Quote q = quotes.get(i);
            BigDecimal distance = call ? q.shortStrike().subtract(spot) : spot.subtract(q.shortStrike());
            boolean better = best == null || distance.compareTo(bestDistance) > 0
                    || (distance.compareTo(bestDistance) == 0 && (q.shortStrike().compareTo(best.shortStrike()) < 0
                            || (q.shortStrike().compareTo(best.shortStrike()) == 0
                                    && q.longStrike().compareTo(best.longStrike()) < 0)));
            if (better) {
                best = q;
                bestDistance = distance;
            }
        }
        return best;
    }

    /**
     * The PCV2 universe, ordered by increasing distance: from the nearest strictly out-of-the-money grid strike to
     * {@code anchor -/+ OUTER_OFFSET} inclusive, where the anchor is the nearest grid strike at least
     * {@code LEGACY_OUTER_ANCHOR} points out of the money. Exact decimal arithmetic on the shortest representation of
     * the spot. Shorts at or below zero are dropped.
     */
    static List<BigDecimal> universe(BigDecimal spot, BigDecimal step, boolean call) {
        MathContext mc = new MathContext(28);
        BigDecimal scaled = spot.divide(step, mc);
        BigDecimal start;
        BigDecimal anchor;
        BigDecimal stop;
        BigDecimal anchorDistance = BigDecimal.valueOf(LEGACY_OUTER_ANCHOR);
        BigDecimal offset = BigDecimal.valueOf(OUTER_OFFSET);
        if (call) {
            start = scaled.setScale(0, RoundingMode.FLOOR).add(BigDecimal.ONE).multiply(step);
            anchor = spot.add(anchorDistance).divide(step, mc).setScale(0, RoundingMode.CEILING).multiply(step);
            stop = anchor.add(offset);
        } else {
            start = scaled.setScale(0, RoundingMode.CEILING).subtract(BigDecimal.ONE).multiply(step);
            anchor = spot.subtract(anchorDistance).divide(step, mc).setScale(0, RoundingMode.FLOOR).multiply(step);
            stop = anchor.subtract(offset);
        }
        List<BigDecimal> out = new ArrayList<>();
        for (BigDecimal s = start; call ? s.compareTo(stop) <= 0 : s.compareTo(stop) >= 0;
                s = call ? s.add(step) : s.subtract(step)) {
            if (s.signum() > 0) {
                out.add(s);
            }
        }
        return out;
    }
}
