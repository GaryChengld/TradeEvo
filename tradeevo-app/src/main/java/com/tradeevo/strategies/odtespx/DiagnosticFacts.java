package com.tradeevo.strategies.odtespx;

import java.time.Duration;
import java.time.LocalTime;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.function.Predicate;

import com.tradeevo.strategies.odtespx.DayData.Candle;
import com.tradeevo.strategies.odtespx.DayData.Point;

/**
 * The v3 diagnostic facts (design §4): lookback changes of VIX and ADD, and SPX history facts. They only add facts;
 * a fact that cannot be computed is absent, and no value is NaN or infinite.
 */
final class DiagnosticFacts {

    /** All diagnostic fact names, in the order of the design. */
    static final List<String> NAMES = List.of("vixChange15mPct", "vixChange30mPct", "addChange15m",
            "addChange30mStrict", "spxChange30mPts", "spxChange30mEm", "trendEfficiency30m", "realizedVol30m",
            "realizedVsImplied30m", "openingRangeHigh", "openingRangeLow", "openingRangePts", "openingRangeEm",
            "spxMom10mEm", "spxMomPrev10mEm", "spxMomChange10mEm", "spxMom20mEm");

    /** Facts that use a lookback reference observation. */
    static final Set<String> LOOKBACK = Set.of("vixChange15mPct", "vixChange30mPct", "addChange15m",
            "addChange30mStrict", "spxChange30mPts", "spxChange30mEm");

    /** Facts computed from the SPX candle history (§4.3 and §4.4). */
    static final Set<String> SPX_HISTORY = Set.of("spxChange30mPts", "spxChange30mEm", "trendEfficiency30m",
            "realizedVol30m", "realizedVsImplied30m", "openingRangeHigh", "openingRangeLow", "openingRangePts",
            "openingRangeEm");

    /** The lookback tolerance in minutes (§4.1). */
    static final int TOLERANCE_MINUTES = 5;

    private DiagnosticFacts() {
    }

    /**
     * @param lookbackMinutes S minus the reference time in minutes, only for facts present
     * @param notYetAvailable facts that cannot be computed yet because the history is still too short
     */
    record Result(Map<String, Object> facts, Map<String, Long> lookbackMinutes, Set<String> notYetAvailable) {
    }

    /** The §4.5 candle check for new calculations. */
    static boolean validBar(Candle c) {
        return c != null && Double.isFinite(c.h()) && Double.isFinite(c.l()) && Double.isFinite(c.c())
                && c.h() > 0 && c.l() > 0 && c.c() > 0 && c.h() >= c.l() && c.l() <= c.c() && c.c() <= c.h();
    }

    static Result compute(LocalTime t, List<Candle> candles, List<Point> points, DataPoint spx, DataPoint vix,
            DataPoint add, Double emDay) {
        Map<String, Object> facts = new LinkedHashMap<>();
        Map<String, Long> lookback = new LinkedHashMap<>();
        Set<String> notYet = new LinkedHashSet<>();
        if (vix.valid()) {
            vixChange(points, vix, 15, "vixChange15mPct", facts, lookback);
            vixChange(points, vix, 30, "vixChange30mPct", facts, lookback);
        }
        if (add.valid()) {
            addChange(points, add, 15, "addChange15m", facts, lookback);
            addChange(points, add, 30, "addChange30mStrict", facts, lookback);
        }
        spxFacts(candles, spx, vix, emDay, facts, lookback);
        openingRange(candles, emDay, facts);
        facts.putAll(momentum(candles, t, emDay));
        notYetAvailable(candles, notYet);
        return new Result(facts, lookback, notYet);
    }

    private static final int RANGE_BARS = 6;

    /**
     * M004 / E016: the SPX momentum of the last two 10-minute windows at the decision time {@code t}, in emDay units.
     * The bars are looked up by their exact labels t-5, t-15 and t-25 (seconds included), each valid; with any of
     * them missing or invalid, or emDay not finite and positive, none of the three facts is present (no fallback).
     */
    static Map<String, Double> momentum(List<Candle> candles, LocalTime t, Double emDay) {
        Map<String, Double> out = new LinkedHashMap<>();
        if (t == null || emDay == null || !Double.isFinite(emDay) || emDay <= 0) {
            return out;
        }
        Candle b5 = exact(candles, t.minusMinutes(5));
        Candle b15 = exact(candles, t.minusMinutes(15));
        Candle b25 = exact(candles, t.minusMinutes(25));
        if (!validBar(b5) || !validBar(b15) || !validBar(b25)) {
            return out;
        }
        double r1 = (b5.c() - b15.c()) / emDay;
        double r0 = (b15.c() - b25.c()) / emDay;
        double change = r1 - r0;
        double m20 = (b5.c() - b25.c()) / emDay; // M005 / E017: from the two outer endpoints directly
        if (Double.isFinite(r1) && Double.isFinite(r0) && Double.isFinite(change) && Double.isFinite(m20)) {
            out.put("spxMom10mEm", r1);
            out.put("spxMomPrev10mEm", r0);
            out.put("spxMomChange10mEm", change);
            out.put("spxMom20mEm", m20);
        }
        return out;
    }

    /** The last candle whose label equals {@code label} exactly, or null. */
    private static Candle exact(List<Candle> candles, LocalTime label) {
        Candle found = null;
        for (Candle c : candles) {
            if (c.t().equals(label)) {
                found = c;
            }
        }
        return found;
    }

    /** Facts that are absent only because too little of the session has passed (§4.3 table). */
    private static void notYetAvailable(List<Candle> candles, Set<String> notYet) {
        if (candles.isEmpty() || candles.getLast().t().isBefore(candles.getFirst().t().plusMinutes(30))) {
            notYet.addAll(List.of("spxChange30mPts", "spxChange30mEm", "trendEfficiency30m", "realizedVol30m",
                    "realizedVsImplied30m"));
        }
        if (candles.size() < RANGE_BARS) {
            notYet.addAll(List.of("openingRangeHigh", "openingRangeLow", "openingRangePts", "openingRangeEm"));
        }
    }

    private static boolean positive(Double v) {
        return v != null && Double.isFinite(v) && v > 0;
    }

    /** §4.3: change, trend efficiency and realized volatility over the last 30 minutes of candles. */
    private static void spxFacts(List<Candle> candles, DataPoint spx, DataPoint vix, Double emDay,
            Map<String, Object> facts, Map<String, Long> lookback) {
        if (!spx.valid() || candles.isEmpty() || !validBar(candles.getLast())) {
            return;
        }
        Candle last = candles.getLast();
        LocalTime latest = last.t().minusMinutes(30);
        LocalTime earliest = latest.minusMinutes(TOLERANCE_MINUTES);
        if (!latest.isAfter(last.t()) && !earliest.isAfter(latest)) {
            Candle ref = null;
            for (Candle c : candles) {
                if (!c.t().isBefore(earliest) && !c.t().isAfter(latest) && validBar(c)) {
                    ref = c;
                }
            }
            if (ref != null) {
                double pts = last.c() - ref.c();
                if (Double.isFinite(pts)) {
                    long minutes = Duration.between(ref.t(), last.t()).toMinutes();
                    facts.put("spxChange30mPts", pts);
                    lookback.put("spxChange30mPts", minutes);
                    if (positive(emDay) && Double.isFinite(pts / emDay)) {
                        facts.put("spxChange30mEm", pts / emDay);
                        lookback.put("spxChange30mEm", minutes);
                    }
                }
            }
        }
        double[] closes = new double[7];
        for (int i = 0; i < closes.length; i++) {
            LocalTime label = last.t().minusMinutes(30 - 5L * i);
            Candle found = null;
            for (Candle c : candles) {
                if (c.t().equals(label)) {
                    found = c;
                }
            }
            if (!validBar(found)) {
                return;
            }
            closes[i] = found.c();
        }
        double path = 0;
        double squares = 0;
        for (int i = 1; i < closes.length; i++) {
            path += Math.abs(closes[i] - closes[i - 1]);
            double r = Math.log(closes[i] / closes[i - 1]);
            squares += r * r;
        }
        double efficiency = path == 0 ? 0.0 : Math.abs(closes[6] - closes[0]) / path;
        double vol = Math.sqrt(squares);
        if (Double.isFinite(efficiency) && Double.isFinite(vol)) {
            facts.put("trendEfficiency30m", efficiency);
            facts.put("realizedVol30m", vol);
            if (vix.valid() && vix.value() > 0) {
                double ratio = vol / (vix.value() / 100 * Math.sqrt(30.0 / (252 * 390)));
                if (Double.isFinite(ratio)) {
                    facts.put("realizedVsImplied30m", ratio);
                }
            }
        }
    }

    /** §4.4: the range of the first six 5-minute candles, only when they are complete and consecutive. */
    private static void openingRange(List<Candle> candles, Double emDay, Map<String, Object> facts) {
        if (candles.size() < RANGE_BARS) {
            return;
        }
        LocalTime start = candles.getFirst().t();
        if (!start.equals(LocalTime.of(9, 30)) && !start.equals(LocalTime.of(9, 35))) {
            return;
        }
        double high = Double.NEGATIVE_INFINITY;
        double low = Double.POSITIVE_INFINITY;
        for (int i = 0; i < RANGE_BARS; i++) {
            Candle c = candles.get(i);
            if (!c.t().equals(start.plusMinutes(5L * i)) || !validBar(c)) {
                return;
            }
            high = Math.max(high, c.h());
            low = Math.min(low, c.l());
        }
        double pts = high - low;
        if (!Double.isFinite(pts)) {
            return;
        }
        facts.put("openingRangeHigh", high);
        facts.put("openingRangeLow", low);
        facts.put("openingRangePts", pts);
        if (positive(emDay) && Double.isFinite(pts / emDay)) {
            facts.put("openingRangeEm", pts / emDay);
        }
    }

    private static void vixChange(List<Point> points, DataPoint cur, int minutes, String name,
            Map<String, Object> facts, Map<String, Long> lookback) {
        Point ref = reference(points, cur.sourceTime(), minutes, Point::vixUsable);
        if (ref == null || ref.vix() == null || ref.vix() <= 0) {
            return;
        }
        put(name, (cur.value() - ref.vix()) / ref.vix() * 100, cur.sourceTime(), ref, facts, lookback);
    }

    private static void addChange(List<Point> points, DataPoint cur, int minutes, String name,
            Map<String, Object> facts, Map<String, Long> lookback) {
        Point ref = reference(points, cur.sourceTime(), minutes, p -> p.add() != null);
        if (ref == null) {
            return;
        }
        put(name, cur.value() - ref.add(), cur.sourceTime(), ref, facts, lookback);
    }

    private static void put(String name, double value, LocalTime source, Point ref, Map<String, Object> facts,
            Map<String, Long> lookback) {
        if (!Double.isFinite(value)) {
            return;
        }
        facts.put(name, value);
        lookback.put(name, Duration.between(ref.time(), source).toMinutes());
    }

    /** The last usable point with time in {@code [source - minutes - 5, source - minutes]}, or null. */
    static Point reference(List<Point> points, LocalTime source, int minutes, Predicate<Point> usable) {
        if (source == null) {
            return null;
        }
        LocalTime latest = source.minusMinutes(minutes);
        LocalTime earliest = latest.minusMinutes(TOLERANCE_MINUTES);
        if (latest.isAfter(source) || earliest.isAfter(latest)) {
            return null; // wrapped past midnight
        }
        Point found = null;
        for (Point p : points) {
            if (!p.time().isBefore(earliest) && !p.time().isAfter(latest) && usable.test(p)) {
                found = p;
            }
        }
        return found;
    }
}
