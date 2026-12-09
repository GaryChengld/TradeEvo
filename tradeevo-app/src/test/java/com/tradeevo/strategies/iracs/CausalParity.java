package com.tradeevo.strategies.iracs;

import java.math.BigDecimal;
import java.math.MathContext;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HexFormat;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.TreeMap;
import java.util.TreeSet;

/** Independent replay and feature-availability implementation for synthetic parity. */
final class CausalParity {
    private record Slot(String state, List<BigDecimal> numbers) {}

    private static String time(int minute) {
        return String.format(Locale.ROOT, "%02d:%02d", minute / 60, minute % 60);
    }

    private static BigDecimal parse(String token) {
        try {
            return new BigDecimal(token).stripTrailingZeros();
        } catch (NumberFormatException failure) {
            return null;
        }
    }

    private static Map<Integer, List<List<String>>> collect(List<String> rows, int start, int stop, int shift) {
        var groups = new TreeMap<Integer, List<List<String>>>();
        for (String row : rows) {
            String[] fields = row.split(",", -1);
            int minute = Integer.parseInt(fields[0]) + shift;
            if (minute < start || minute > stop || (shift != 0 && minute % 5 != 0)) continue;
            List<String> values = Arrays.stream(fields).skip(1).map(token -> {
                BigDecimal number = parse(token);
                return number == null ? token : number.toPlainString();
            }).toList();
            var group = groups.computeIfAbsent(minute, ignored -> new ArrayList<>());
            if (!group.contains(values)) group.add(values);
        }
        return groups;
    }

    static String run(String day, int clock, boolean delayed, List<String> bars, List<String> points) throws Exception {
        String version = delayed ? "IRACS-DATA-0.2-DELAY5" : "IRACS-DATA-0.2";
        var lines = new ArrayList<>(List.of("IRACS-INPUT-DIGEST-1", "CONTRACT|" + version, "DATE|" + day,
                                         "T|" + time(clock), "ELIGIBILITY|ELIGIBLE", "SOURCE|PRESENT"));
        var barGroups = collect(bars, 575, clock, 5);
        var available = new TreeMap<Integer, Slot>();
        for (int minute = 575; minute <= clock; minute += 5) {
            List<List<String>> rows = barGroups.getOrDefault(minute, List.of());
            String state;
            String values = "|||";
            if (rows.isEmpty()) {
                state = "BAR_MISSING";
            } else if (rows.size() > 1) {
                state = "DUPLICATE_CONFLICT";
            } else {
                List<BigDecimal> n = rows.get(0).stream().map(CausalParity::parse).toList();
                if (n.stream().anyMatch(v -> v == null || v.signum() <= 0)
                        || n.get(2).compareTo(n.get(0).min(n.get(3))) > 0
                        || n.get(1).compareTo(n.get(0).max(n.get(3))) < 0) {
                    state = "BAR_INVALID";
                } else {
                    state = "AVAILABLE";
                    available.put(minute, new Slot(state, n));
                    values = String.join("|", n.stream().map(BigDecimal::toPlainString).toList());
                }
            }
            lines.add("BAR|" + time(minute) + "|" + state + "|" + values);
        }
        int end = clock - (delayed ? 5 : 0);
        var vix = collect(points, 570, end, 0);
        var clocks = new TreeSet<>(vix.keySet());
        for (int minute = 570; minute <= end; minute += 5) clocks.add(minute);
        Double reference = null;
        Double candidate = null;
        boolean vixAvailable = false;
        BigDecimal acceptedVix = null;
        for (int minute : clocks) {
            List<List<String>> rows = vix.getOrDefault(minute, List.of());
            String state;
            String token = "";
            if (rows.isEmpty()) {
                state = "ROW_MISSING";
            } else if (rows.size() > 1) {
                state = "DUPLICATE_CONFLICT";
            } else {
                BigDecimal n = parse(rows.get(0).get(0));
                if (n == null) {
                    state = "VALUE_MISSING";
                } else {
                    token = n.toPlainString();
                    double value = n.doubleValue();
                    if (n.compareTo(BigDecimal.valueOf(5)) < 0 || n.compareTo(BigDecimal.valueOf(100)) > 0) {
                        state = "OUT_OF_RANGE";
                    } else if (reference == null || Math.abs(value / reference - 1.0) <= 0.5
                            || candidate != null && Math.abs(value / candidate - 1.0) <= 0.5) {
                        state = "AVAILABLE";
                        reference = value;
                        candidate = null;
                    } else {
                        state = "STEP_REJECTED";
                        candidate = value;
                    }
                }
            }
            lines.add("VIX|" + time(minute) + "|" + state + "|" + token);
            if (minute == end && state.equals("AVAILABLE")) {
                vixAvailable = true;
                acceptedVix = parse(token);
            }
        }
        boolean anchor = available.containsKey(clock);
        boolean range15 = complete(available, clock - 10, clock);
        boolean range30 = complete(available, clock - 25, clock);
        boolean location = anchor && nonzeroRange(available, 575, clock);
        boolean displacement15 = anchor && available.containsKey(clock - 15);
        boolean displacement30 = anchor && available.containsKey(clock - 30);
        boolean segments = displacement30 && available.containsKey(clock - 20) && available.containsKey(clock - 10);
        boolean evolution = range30 && nonzeroRange(available, clock - 25, clock - 15);
        boolean extension = anchor && range15 && available.keySet().stream().anyMatch(m -> m <= clock - 15);
        boolean[] featureFlags = {true, vixAvailable, range15, range30, location, displacement15, displacement30,
                                  segments, segments, segments, segments, segments, evolution, anchor, anchor,
                                  extension, extension};
        boolean r0 = anchor && vixAvailable && range15 && range30;
        boolean r1 = r0 && location && displacement15 && displacement30;
        boolean r2 = r1 && segments && evolution && extension;
        var md = MessageDigest.getInstance("SHA-256");
        String digest = HexFormat.of().formatHex(md.digest((String.join("\n", lines) + "\n")
                                                          .getBytes(StandardCharsets.UTF_8)));
        BigDecimal[] repr = new BigDecimal[17];
        repr[0] = BigDecimal.valueOf(clock - 570);
        repr[1] = acceptedVix;
        BigDecimal spot = anchor ? available.get(clock).numbers().get(3) : null;
        BigDecimal[] extrema = extrema(available, 575, clock);
        BigDecimal recentRange = range15 ? range(available, clock - 10, clock) : null;
        repr[2] = bp(recentRange, spot);
        repr[3] = range30 ? bp(range(available, clock - 25, clock), spot) : null;
        if (location) repr[4] = ratio(spot.subtract(extrema[1]), extrema[0].subtract(extrema[1]));
        if (displacement15) repr[5] = bp(delta(available, clock - 15, clock), spot);
        if (displacement30) repr[6] = bp(delta(available, clock - 30, clock), spot);
        if (segments) {
            BigDecimal s1 = delta(available, clock - 30, clock - 20);
            BigDecimal s2 = delta(available, clock - 20, clock - 10);
            BigDecimal s3 = delta(available, clock - 10, clock);
            repr[7] = bp(s1, spot);
            repr[8] = bp(s2, spot);
            repr[9] = bp(s3, spot);
            repr[10] = bp(s2.subtract(s1), spot);
            repr[11] = bp(s3.subtract(s2), spot);
        }
        if (evolution) repr[12] = ratio(recentRange, range(available, clock - 25, clock - 15));
        if (anchor) {
            repr[13] = BigDecimal.valueOf(clock - lastTouch(available, 1, extrema[0]));
            repr[14] = BigDecimal.valueOf(clock - lastTouch(available, 2, extrema[1]));
        }
        if (extension) {
            BigDecimal[] earlier = extrema(available, 575, clock - 15);
            repr[15] = bp(extrema[0].subtract(earlier[0]), spot);
            repr[16] = bp(earlier[1].subtract(extrema[1]), spot);
        }
        return digest + "|" + bits(featureFlags) + "|" + bits(available.containsKey(575),
            complete(available, 575, clock), anchor, r0, r1, r2) + "|" +
            String.join(",", Arrays.stream(repr).map(value -> value == null ? ""
                : HexFormat.of().toHexDigits(Double.doubleToLongBits(value.doubleValue()))).toList());
    }

    private static boolean complete(Map<Integer, Slot> slots, int start, int end) {
        for (int minute = start; minute <= end; minute += 5) {
            if (!slots.containsKey(minute)) return false;
        }
        return true;
    }

    private static boolean nonzeroRange(Map<Integer, Slot> slots, int start, int end) {
        var extremes = extrema(slots, start, end);
        return extremes[0] != null && extremes[0].compareTo(extremes[1]) > 0;
    }

    private static BigDecimal range(Map<Integer, Slot> slots, int start, int end) {
        var extremes = extrema(slots, start, end);
        return extremes[0].subtract(extremes[1]);
    }

    private static BigDecimal[] extrema(Map<Integer, Slot> slots, int start, int end) {
        BigDecimal high = null;
        BigDecimal low = null;
        for (var entry : slots.entrySet()) {
            if (entry.getKey() < start || entry.getKey() > end) continue;
            var values = entry.getValue().numbers();
            high = high == null ? values.get(1) : high.max(values.get(1));
            low = low == null ? values.get(2) : low.min(values.get(2));
        }
        return new BigDecimal[] {high, low};
    }

    private static int lastTouch(Map<Integer, Slot> slots, int leg, BigDecimal extreme) {
        return slots.entrySet().stream().filter(e -> e.getValue().numbers().get(leg).compareTo(extreme) == 0)
            .mapToInt(Map.Entry::getKey).max().orElseThrow();
    }

    private static BigDecimal delta(Map<Integer, Slot> slots, int start, int end) {
        return slots.get(end).numbers().get(3).subtract(slots.get(start).numbers().get(3));
    }

    private static BigDecimal bp(BigDecimal points, BigDecimal spot) {
        return points == null || spot == null ? null : BigDecimal.valueOf((points.doubleValue() / spot.doubleValue()) * 10000.0);
    }

    private static BigDecimal ratio(BigDecimal numerator, BigDecimal denominator) {
        // Synthetic inputs have short decimal operands. Verify the resulting
        // binary64 values, never use a tolerance to accept a decision mismatch.
        return numerator.divide(denominator, new MathContext(80));
    }

    private static String bits(boolean... values) {
        var text = new StringBuilder(values.length);
        for (boolean value : values) text.append(value ? '1' : '0');
        return text.toString();
    }
}
