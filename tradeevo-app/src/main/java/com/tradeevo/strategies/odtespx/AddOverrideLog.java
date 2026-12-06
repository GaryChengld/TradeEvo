package com.tradeevo.strategies.odtespx;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.LocalDate;
import java.time.LocalTime;
import java.util.Arrays;
import java.util.HexFormat;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.TreeMap;
import com.fasterxml.jackson.databind.node.JsonNodeFactory;
import com.fasterxml.jackson.databind.node.ObjectNode;

/**
 * E008: the real and the applied ADD direction at every window step one run evaluated (parity gate P7). Codes:
 * {@code C} (ADD &lt; 0, the CALL point), {@code P} (ADD &gt; 0), {@code 0} (no point: zero, or NONE), {@code -} (ADD not
 * valid: no entry is possible), {@code .} (not evaluated). One log belongs to one run; it is never shared.
 *
 * <p>Digest: SHA-256 of the UTF-8 lines {@code yyyy-MM-dd|<real codes>|<applied codes>\n}, one per evaluated date, in
 * date order.
 */
final class AddOverrideLog {

    private final LocalTime start;
    private final int stepMinutes;
    private final int steps;
    private final Map<LocalDate, char[]> real = new TreeMap<>();
    private final Map<LocalDate, char[]> applied = new TreeMap<>();

    AddOverrideLog(OdteSettings s) {
        this.start = s.entryStart();
        this.stepMinutes = s.stepMinutes();
        this.steps = steps(s);
    }

    /** The number of window steps, {@code entryStart} to {@code entryEnd} inclusive. */
    static int steps(OdteSettings s) {
        return (s.entryEnd().toSecondOfDay() - s.entryStart().toSecondOfDay()) / 60 / s.stepMinutes() + 1;
    }

    /** The window step index of {@code t}, or -1 if it is outside the window or off the grid. */
    int index(LocalTime t) {
        int seconds = t.toSecondOfDay() - start.toSecondOfDay();
        if (seconds < 0 || seconds % (60 * stepMinutes) != 0) {
            return -1;
        }
        int i = seconds / 60 / stepMinutes;
        return i < steps ? i : -1;
    }

    int steps() {
        return steps;
    }

    void record(LocalDate date, int index, char realCode, char appliedCode) {
        real.computeIfAbsent(date, d -> blank())[index] = realCode;
        applied.computeIfAbsent(date, d -> blank())[index] = appliedCode;
    }

    private char[] blank() {
        char[] c = new char[steps];
        Arrays.fill(c, '.');
        return c;
    }

    /** The dates with at least one evaluated window step. */
    java.util.Set<LocalDate> dates() {
        return java.util.Collections.unmodifiableSet(real.keySet());
    }

    String real(LocalDate date) {
        return real.containsKey(date) ? new String(real.get(date)) : null;
    }

    String applied(LocalDate date) {
        return applied.containsKey(date) ? new String(applied.get(date)) : null;
    }

    String digest() {
        try {
            MessageDigest md = MessageDigest.getInstance("SHA-256");
            for (Map.Entry<LocalDate, char[]> e : real.entrySet()) {
                String line = e.getKey() + "|" + new String(e.getValue()) + "|" + new String(applied.get(e.getKey()))
                        + "\n";
                md.update(line.getBytes(StandardCharsets.UTF_8));
            }
            return HexFormat.of().formatHex(md.digest());
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
    }

    /** Counts of each real and applied code over all evaluated window steps ({@code realC}, ..., {@code applied-}). */
    Map<String, Integer> counts() {
        Map<String, Integer> out = new LinkedHashMap<>();
        for (String kind : new String[] {"real", "applied"}) {
            for (char c : new char[] {'C', 'P', '0', '-'}) {
                out.put(kind + c, 0);
            }
        }
        real.values().forEach(a -> count(out, "real", a));
        applied.values().forEach(a -> count(out, "applied", a));
        return out;
    }

    private static void count(Map<String, Integer> out, String kind, char[] codes) {
        for (char c : codes) {
            if (c != '.') {
                out.merge(kind + c, 1, Integer::sum);
            }
        }
    }

    ObjectNode toJson() {
        ObjectNode o = JsonNodeFactory.instance.objectNode();
        o.put("digest", digest());
        o.put("days", real.size());
        ObjectNode c = o.putObject("counts");
        counts().forEach(c::put);
        return o;
    }
}
