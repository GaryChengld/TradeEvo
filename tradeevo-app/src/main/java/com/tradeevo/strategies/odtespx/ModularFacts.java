package com.tradeevo.strategies.odtespx;

import java.time.LocalTime;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import com.tradeevo.strategies.odtespx.DayData.Candle;

/**
 * M008 / E018: the four module facts at the decision time T, with the frozen candle sampling of the M008 design
 * (section 2).
 * <ul>
 * <li>A candle's label is its start time, and the latest usable bar at T is labelled T - 5.</li>
 * <li>Endpoints are found by exact labels counted from T, with no substitution.</li>
 * <li>F is the first valid bar of the day.</li>
 * <li>The facts exist only for T on the 5-minute grid with seconds 0, and with emDay finite and positive.</li>
 * </ul>
 * EM(w) = emDay x sqrt(w / 390).
 */
final class ModularFacts {

    static final List<String> NAMES = List.of("rangeEm", "move30Em", "callImpulseTowardEm", "putImpulseTowardEm");

    private static final int STEP = 5;

    private ModularFacts() {
    }

    /** {@link DiagnosticFacts#validBar} plus a finite, positive open, needed by the opening fallback. */
    static boolean validBar(Candle c) {
        return DiagnosticFacts.validBar(c) && Double.isFinite(c.o()) && c.o() > 0;
    }

    static Map<String, Double> compute(List<Candle> candles, LocalTime t, Double emDay) {
        Map<String, Double> out = new LinkedHashMap<>();
        if (t == null || emDay == null || !Double.isFinite(emDay) || emDay <= 0 || t.getSecond() != 0
                || t.getNano() != 0 || t.getMinute() % STEP != 0) {
            return out;
        }
        Candle first = null;
        for (Candle c : candles) {
            if (validBar(c) && (first == null || c.t().isBefore(first.t()))) {
                first = c;
            }
        }
        if (first == null) {
            return out;
        }
        LocalTime f = first.t();
        LocalTime last = t.minusMinutes(STEP);
        Candle b5 = valid(candles, last);
        if (last.isBefore(f) || b5 == null) {
            return out;
        }
        long elapsed = minutes(f, t);
        Double range = range(candles, f, last, elapsed, emDay);
        LocalTime l35 = t.minusMinutes(35);
        Double move = null;
        if (!l35.isBefore(f)) {
            Candle b35 = valid(candles, l35);
            if (b35 != null) {
                move = (b5.c() - b35.c()) / em(emDay, 30);
            }
        } else {
            move = (b5.c() - first.o()) / em(emDay, elapsed);
        }
        Double impulse = null;
        LocalTime l15 = t.minusMinutes(15);
        if (!l15.isBefore(f)) {
            Candle b15 = valid(candles, l15);
            if (b15 != null) {
                impulse = (b5.c() - b15.c()) / em(emDay, 10);
            }
        }
        put(out, "rangeEm", range);
        put(out, "move30Em", move);
        if (impulse != null && Double.isFinite(impulse)) {
            out.put("callImpulseTowardEm", impulse);
            out.put("putImpulseTowardEm", -impulse);
        }
        return out;
    }

    /** (max high - min low) over every grid bar F..last, all present and valid; null on any gap. */
    private static Double range(List<Candle> candles, LocalTime f, LocalTime last, long elapsed, double emDay) {
        double hi = Double.NEGATIVE_INFINITY;
        double lo = Double.POSITIVE_INFINITY;
        for (LocalTime x = f; !x.isAfter(last); x = x.plusMinutes(STEP)) {
            Candle c = valid(candles, x);
            if (c == null) {
                return null;
            }
            hi = Math.max(hi, c.h());
            lo = Math.min(lo, c.l());
        }
        return (hi - lo) / em(emDay, elapsed);
    }

    private static Candle valid(List<Candle> candles, LocalTime label) {
        Candle c = DiagnosticFacts.exact(candles, label);
        return validBar(c) ? c : null;
    }

    private static double em(double emDay, long minutes) {
        return emDay * Math.sqrt(minutes / 390.0);
    }

    private static long minutes(LocalTime from, LocalTime to) {
        return java.time.Duration.between(from, to).toMinutes();
    }

    private static void put(Map<String, Double> out, String name, Double value) {
        if (value != null && Double.isFinite(value)) {
            out.put(name, value);
        }
    }
}
