package com.tradeevo.strategies.iracs;

import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.HexFormat;
import java.util.List;
import java.util.Set;
import java.util.TreeMap;
import java.util.TreeSet;

/** Standalone synthetic parity fixture for the support and matching decisions. */
public final class SupportParity {
    private static final int[][] GROUPS = {{0}, {1, 2}, {3}, {4, 5}, {6, 7}, {8}, {9, 10, 11, 12}};
    private static final int[] POOL = {40, 60, 80};
    private static final int[] NEIGHBORS = {40, 30, 40};
    private record Row(String date, int clock, String digest, boolean eligible, boolean present,
                       boolean anchor, boolean complete, double[] features) {
        boolean ready(int groups) {
            if (!eligible || !present || !anchor) return false;
            for (int group = 0; group < groups; group++) {
                for (int feature : GROUPS[group]) {
                    if (!Double.isFinite(features[feature])) return false;
                }
            }
            return true;
        }
    }

    private record Match(Row row, double distance, int gap) {}

    private static Row row(String line) {
        String[] parts = line.split(",", -1);
        double[] values = new double[13];
        for (int i = 0; i < values.length; i++) {
            values[i] = parts[i + 7].isEmpty() ? Double.NaN : Double.parseDouble(parts[i + 7]);
        }
        return new Row(parts[0], Integer.parseInt(parts[1]), parts[2], parts[3].equals("1"),
                       parts[4].equals("1"), parts[5].equals("1"), parts[6].equals("1"), values);
    }

    private static String result(String state, String reason, long feature, long supported, long comparable,
                                 List<Match> choices) {
        return state + "|" + reason + "|" + feature + "|" + supported + "|" + comparable + "|"
            + String.join(",", choices.stream().map(m -> m.row.date + ":" + m.row.clock + ":" + m.row.digest).toList());
    }

    private static String match(String[] args, Row current, List<Row> rows) {
        String model = args[1];
        int groups = switch (model) {
            case "R0" -> 2;
            case "R1" -> 4;
            case "R2" -> 7;
            default -> 0;
        };
        int required = args[2].equals("SHARED") ? 7 : groups;
        int config = args[3].charAt(0) - 'A';
        double limit = Double.parseDouble(args[4]);
        Set<String> keys = new TreeSet<>();
        for (Row row : rows) {
            if (row.date.compareTo(current.date) >= 0 || !keys.add(row.date + ":" + row.clock)
                    || row.clock < 600 || row.clock >= 720 || row.clock % 5 != 0) {
                return result("ERROR", "INTEGRITY", 0, 0, 0, List.of());
            }
        }
        if (!current.eligible) return result("INELIGIBLE", "EARLY_CLOSE", 0, 0, 0, List.of());
        if (!current.present) return result("UNKNOWN", "SOURCE_MISSING", 0, 0, 0, List.of());
        if (!current.anchor) return result("UNKNOWN", "NO_ANCHOR", 0, 0, 0, List.of());
        if (!current.ready(groups)) return result("UNKNOWN", "FEATURE_UNAVAILABLE", 0, 0, 0, List.of());

        List<Row> eligible = rows.stream().filter(row -> row.ready(required)).toList();
        List<Row> nearby = eligible.stream().filter(row -> Math.abs(current.clock - row.clock) <= 15).toList();
        List<Row> supported = nearby.stream().filter(Row::complete).toList();
        long featureDates = nearby.stream().map(Row::date).distinct().count();
        long supportedDates = supported.stream().map(Row::date).distinct().count();
        if (supportedDates < POOL[config]) {
            return result("UNKNOWN", "INSUFFICIENT_SUPPORTED_DATES", featureDates, supportedDates, 0, List.of());
        }
        double[] scales = new double[13];
        for (int g = 0; g < groups; g++) {
            for (int f : GROUPS[g]) {
                double[] values = eligible.stream().mapToDouble(row -> row.features[f]).sorted().toArray();
                double center = values[(values.length - 1) / 2];
                double sum = 0;
                for (double value : values) sum += Math.abs(value - center);
                scales[f] = sum / values.length;
                if (!Double.isFinite(scales[f])) {
                    return result("ERROR", "INTEGRITY", featureDates, supportedDates, 0, List.of());
                }
                if (scales[f] == 0 && current.features[f] != center) {
                    return result("UNKNOWN", "OUTSIDE_CONSTANT_SUPPORT", featureDates, supportedDates, 0, List.of());
                }
            }
        }

        Comparator<Match> within = Comparator.comparingDouble(Match::distance).thenComparingInt(Match::gap)
            .thenComparingInt(match -> match.row.clock);
        var byDay = new TreeMap<String, Match>();
        for (Row row : supported) {
            double marketSum = 0;
            for (int g = 0; g < groups; g++) {
                double sum = 0;
                for (int f : GROUPS[g]) {
                    if (scales[f] != 0) {
                        double distance = Math.abs(current.features[f] - row.features[f]) / scales[f];
                        if (!Double.isFinite(distance)) {
                            return result("ERROR", "INTEGRITY", featureDates, supportedDates, 0, List.of());
                        }
                        sum += Math.min(distance, 3);
                    }
                }
                marketSum += sum / GROUPS[g].length;
            }
            if (groups > 0 && marketSum / groups > limit) continue;
            int gap = Math.abs(current.clock - row.clock);
            Match choice = new Match(row, (gap / 15.0 + marketSum) / (groups + 1), gap);
            byDay.merge(row.date, choice, (a, b) -> within.compare(a, b) <= 0 ? a : b);
        }
        int comparable = byDay.size();
        if (comparable < NEIGHBORS[config]) {
            return result("UNKNOWN", "INSUFFICIENT_COMPARABLE_DATES", featureDates, supportedDates, comparable, List.of());
        }
        List<Match> selected = new ArrayList<>(byDay.values());
        selected.sort(Comparator.comparingDouble(Match::distance).thenComparingInt(Match::gap)
            .thenComparing(match -> match.row.date, Comparator.reverseOrder()).thenComparingInt(match -> match.row.clock));
        if (!model.equals("REF-ALL")) selected = selected.subList(0, NEIGHBORS[config]);
        return result("SUPPORTED", "", featureDates, supportedDates, comparable, selected);
    }

    public static void main(String[] ignored) throws Exception {
        try (var input = new BufferedReader(new InputStreamReader(System.in, StandardCharsets.UTF_8))) {
            for (String line; (line = input.readLine()) != null; ) {
                String[] arguments = line.split(" ");
                switch (arguments[0]) {
                    case "MATCH" -> {
                        Row current = row(input.readLine());
                        var history = new ArrayList<Row>();
                        for (int n = Integer.parseInt(arguments[5]); n > 0; n--) history.add(row(input.readLine()));
                        System.out.println(match(arguments, current, history));
                    }
                    case "PREFIX" -> {
                        List<String> bars = new ArrayList<>();
                        List<String> vix = new ArrayList<>();
                        for (int n = Integer.parseInt(arguments[4]); n > 0; n--) bars.add(input.readLine());
                        for (int n = Integer.parseInt(arguments[5]); n > 0; n--) vix.add(input.readLine());
                        System.out.println(CausalParity.run(arguments[1], Integer.parseInt(arguments[2]),
                                                           arguments[3].equals("1"), bars, vix));
                    }
                    case "HASH" -> {
                        var digest = MessageDigest.getInstance("SHA-256");
                        for (int n = Integer.parseInt(arguments[1]); n > 0; n--) {
                            digest.update((input.readLine() + "\n").getBytes(StandardCharsets.UTF_8));
                        }
                        System.out.println(HexFormat.of().formatHex(digest.digest()));
                    }
                    case "SUPPORT" -> {
                        int minute = Integer.parseInt(arguments[1]);
                        int close = Integer.parseInt(arguments[2]);
                        Set<String> valid = new TreeSet<>(Arrays.asList(input.readLine().split(",")));
                        List<String> states = new ArrayList<>();
                        for (int end : new int[] {minute + 15, minute + 30, minute + 60, minute + 120, 945}) {
                            int count = 0;
                            for (int slot = minute + 5; slot <= end; slot += 5) {
                                if (valid.contains(Integer.toString(slot))) count++;
                            }
                            String state = end > close || minute >= close ? "NOT_APPLICABLE"
                                : !valid.contains(Integer.toString(minute)) || count == 0 ? "UNKNOWN"
                                : count == (end - minute) / 5 ? "COMPLETE" : "PARTIAL";
                            states.add(count + ":" + state);
                        }
                        System.out.println(String.join(",", states));
                    }
                    default -> throw new IllegalArgumentException("unknown synthetic fixture command");
                }
            }
        }
    }
}
