package com.tradeevo.strategies.spxv001;

import java.time.Duration;
import java.time.Instant;
import java.time.LocalTime;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import com.tradeevo.market.VixQualification;
import com.tradeevo.strategies.spxv001.SessionInputs.CalendarDay;
import com.tradeevo.strategies.spxv001.SessionInputs.Day;
import com.tradeevo.strategies.spxv001.SessionInputs.Timing;
import com.tradeevo.strategies.spxv001.SessionInputs.Vix;

/**
 * VIX-Q1, the historical input qualification frozen at StrategyResearch {@code 8c911d9d}. It runs after the quality
 * ledger, on one session's joined rows, and only marks rejected rows unusable. Selection is unchanged.
 */
public final class VixQ1 {
    public static final String ID = "VIX-Q1";
    /** StrategyResearch commit that froze the policy. */
    public static final String POLICY_COMMIT = "8c911d9dcd20d2e318509455a610314e11d62421";
    /** Git blob of {@code com/tradeevo/market/VixQualification.java} with LF line ends; a test keeps it current. */
    public static final String VALIDATOR_BLOB = "98a440b3202b425204d7ecfc15c6e0559bde712c";
    /** The blob the algorithm was extracted from, as named by the frozen policy. */
    public static final String ORIGIN_BLOB = "91d021f0bc78a21f36f00dee928044ec52d39dfb";
    public static final VixQualification.Limits LIMITS = VixQualification.Limits.DEFAULT;
    private static final int MAX_ORDERS = 5040;
    /** Who reads which recorded selection, so a consumer and its cutoff can be joined to one entry. */
    static final Map<String, String> CONSUMERS = Map.of(
            "ruler", "session ruler",
            "windows[T]", "current VIX and entry reference at T; 30-minute reference when R = T; late hold when T = 15:45",
            "modelSnapshots", "MODEL:<instant of T> uses windows[T]; a fill takes the latest completed snapshot "
                    + "observed no more than 300 s before the attempt");

    public enum Status {
        ACCEPTED, NEW_LEVEL, OUT_OF_RANGE, JUMP, MISSING, LEDGER_EXCLUDED;

        public boolean rejected() {
            return this == OUT_OF_RANGE || this == JUMP;
        }
    }

    /**
     * One raw row. {@code referenceOrdinal} names the usable row whose value {@code comparedWith} is, and
     * {@code candidateOrdinal} the rejected row pending confirmation when this one was judged.
     */
    public record Row(int ordinal, Instant observed, Instant available, Double value, Status status,
                      Double comparedWith, Integer referenceOrdinal, Integer candidateOrdinal) {}

    public enum Outcome { NEWEST, FALLBACK, UNAVAILABLE }

    /** What one consumer window selects and why. */
    public record Selection(Instant windowStart, Instant windowEnd, Instant cutoff, Row newest, Vix selected,
                            Integer selectedOrdinal, Long ageSeconds, Outcome outcome, List<Row> skipped,
                            List<Instant> conflicts) {}

    private VixQ1() {}

    /** The rows as consumers see them: rejected rows become unusable and every other row is untouched. */
    public static List<Vix> apply(List<Vix> points) {
        List<Row> rows = qualify(points);
        List<Vix> out = new ArrayList<>(points.size());
        for (int i = 0; i < points.size(); i++) {
            Vix p = points.get(i);
            out.add(rows.get(i).status().rejected() ? new Vix(p.value(), p.observed(), p.available(), false) : p);
        }
        return List.copyOf(out);
    }

    /**
     * Statuses in raw row order. {@code points} are one session's rows after the quality ledger: an unusable row is a
     * ledger exclusion and never reaches the validator.
     */
    public static List<Row> qualify(List<Vix> points) {
        List<Integer> order = new ArrayList<>();
        for (int i = 0; i < points.size(); i++) if (points.get(i).usable()) order.add(i);
        order.sort(Comparator.<Integer, Instant>comparing(i -> points.get(i).observed())
                .thenComparing(i -> points.get(i).available()).thenComparingInt(i -> i));
        for (int i = 1; i < order.size(); i++) {
            if (points.get(order.get(i)).available().isBefore(points.get(order.get(i - 1)).available()))
                throw new IllegalStateException("VIX-Q1 STOP: availability order disagrees with label order at "
                        + points.get(order.get(i)).observed());
        }
        requireOrderIndependent(points, order);
        // The policy validates in label order. A file whose own order would decide otherwise is not resolved here.
        List<Integer> file = order.stream().sorted().toList();
        if (!file.equals(order) && !statuses(points, file).equals(statuses(points, order)))
            throw new IllegalStateException("VIX-Q1 STOP: file order and label order give different statuses");

        List<VixQualification.Result> results = validate(points, order);
        Row[] rows = new Row[points.size()];
        Integer reference = null, candidate = null;
        for (int i = 0; i < order.size(); i++) {
            int ordinal = order.get(i);
            var check = results.get(i).check();
            boolean compared = results.get(i).comparedWith() != null;
            rows[ordinal] = row(ordinal, points.get(ordinal), check == null ? Status.MISSING : Status.valueOf(check.name()),
                    results.get(i).comparedWith(), compared ? reference : null, compared ? candidate : null);
            if (check != null && check.usable()) {
                reference = ordinal;
                candidate = null;
            } else if (check == VixQualification.Check.JUMP) {
                candidate = ordinal;
            }
        }
        for (int i = 0; i < rows.length; i++)
            if (rows[i] == null) rows[i] = row(i, points.get(i), Status.LEDGER_EXCLUDED, null, null, null);
        return List.of(rows);
    }

    private static Row row(int ordinal, Vix p, Status status, Double comparedWith, Integer reference,
                           Integer candidate) {
        return new Row(ordinal, p.observed(), p.available(), Double.isFinite(p.value()) ? p.value() : null, status,
                comparedWith, reference, candidate);
    }

    private static List<VixQualification.Result> validate(List<Vix> points, List<Integer> order) {
        // Only finite numbers or missing values reach the validator.
        return VixQualification.apply(order.stream()
                .map(i -> Double.isFinite(points.get(i).value()) ? (Double) points.get(i).value() : null).toList(), LIMITS);
    }

    /** Rows sharing a label have no validator rule. Every ordering of them must give each row the same status. */
    private static void requireOrderIndependent(List<Vix> points, List<Integer> order) {
        List<int[]> groups = new ArrayList<>();
        for (int start = 0; start < order.size();) {
            int end = start + 1;
            while (end < order.size() && points.get(order.get(end)).observed().equals(points.get(order.get(start)).observed()))
                end++;
            if (end - start > 1) groups.add(new int[] {start, end});
            start = end;
        }
        if (groups.isEmpty()) return;
        long orders = 1;
        for (int[] group : groups) {
            for (int k = 2; k <= group[1] - group[0]; k++) {
                orders *= k;
                if (orders > MAX_ORDERS)
                    throw new IllegalStateException("VIX-Q1 STOP: too many same-label orderings to verify");
            }
        }
        Map<Integer, VixQualification.Check> expected = statuses(points, order);
        permute(points, new ArrayList<>(order), groups, 0, 0, expected);
    }

    private static void permute(List<Vix> points, List<Integer> order, List<int[]> groups, int group, int position,
                                Map<Integer, VixQualification.Check> expected) {
        if (group == groups.size()) {
            if (!statuses(points, order).equals(expected))
                throw new IllegalStateException("VIX-Q1 STOP: the order of same-label rows changes the qualification");
            return;
        }
        int[] range = groups.get(group);
        int at = range[0] + position;
        if (at >= range[1]) {
            permute(points, order, groups, group + 1, 0, expected);
            return;
        }
        for (int i = at; i < range[1]; i++) {
            java.util.Collections.swap(order, at, i);
            permute(points, order, groups, group, position + 1, expected);
            java.util.Collections.swap(order, at, i);
        }
    }

    private static Map<Integer, VixQualification.Check> statuses(List<Vix> points, List<Integer> order) {
        var results = validate(points, order);
        Map<Integer, VixQualification.Check> statuses = new java.util.HashMap<>();
        for (int i = 0; i < order.size(); i++) statuses.put(order.get(i), results.get(i).check());
        return statuses;
    }

    /** The record of one selection over the unqualified post-ledger rows, using the existing selector. */
    public static Selection explain(List<Vix> points, Instant start, Instant end, Instant cutoff, boolean first) {
        List<Row> rows = qualify(points);
        List<Instant> conflicts = new ArrayList<>();
        List<Vix> qualified = apply(points);
        Vix selected = SessionInputs.vixAt(qualified, start, end, cutoff, first, conflicts::add);
        Integer selectedOrdinal = null;
        for (int i = 0; i < qualified.size() && selectedOrdinal == null; i++)
            if (qualified.get(i) == selected) selectedOrdinal = i;
        List<Row> visible = rows.stream().filter(r -> !r.observed().isBefore(start) && !r.observed().isAfter(end)
                && !r.available().isAfter(cutoff))
                .sorted(Comparator.comparing(Row::observed).thenComparing(Row::available)).toList();
        // "Newest" is the raw row the consumer would prefer: the earliest for the ruler, otherwise the latest.
        Row newest = visible.isEmpty() ? null : first ? visible.getFirst() : visible.getLast();
        List<Row> skipped = visible.stream().filter(r -> r.status() != Status.ACCEPTED && r.status() != Status.NEW_LEVEL)
                .filter(r -> selected == null || (first ? r.observed().isBefore(selected.observed())
                        : r.observed().isAfter(selected.observed()) || r.observed().equals(selected.observed())))
                .toList();
        Outcome outcome = selected == null ? Outcome.UNAVAILABLE
                : selected.observed().equals(newest.observed()) && selected.available().equals(newest.available())
                        ? Outcome.NEWEST : Outcome.FALLBACK;
        Long age = selected == null ? null : Duration.between(selected.observed(),
                cutoff.minus(Timing.R4.evaluationDelay())).toSeconds();
        return new Selection(start, end, cutoff, newest, selected, selectedOrdinal, age, outcome, skipped,
                List.copyOf(conflicts));
    }

    /**
     * The session's qualification table and every consumer window on the five-minute grid. The window at T is also
     * the MODEL snapshot window, the reference window at R and the late-hold window.
     */
    public static Map<String, Object> record(CalendarDay day, List<Vix> points) {
        Map<String, Object> record = new LinkedHashMap<>();
        record.put("rows", qualify(points));
        if (day.day() != Day.NORMAL) return record;
        record.put("consumers", CONSUMERS);
        record.put("ruler", explain(points, day.at(LocalTime.of(9, 35)), day.at(LocalTime.of(9, 55)),
                day.at(LocalTime.of(10, 0)).plus(Timing.R4.evaluationDelay()), true));
        Map<String, Selection> windows = new LinkedHashMap<>();
        for (LocalTime t = LocalTime.of(9, 35); t.isBefore(SessionInputs.CLOSE); t = t.plusMinutes(5)) {
            Instant nominal = day.at(t);
            Instant cutoff = nominal.plus(Timing.R4.evaluationDelay());
            windows.put(t.toString(), explain(points, nominal.minusSeconds(600), cutoff, cutoff, false));
        }
        record.put("windows", windows);
        return record;
    }

    /** Status counts over rows, in enum order, with zeros kept. */
    public static Map<Status, Integer> counts(List<Row> rows) {
        int[] counts = new int[Status.values().length];
        rows.forEach(r -> counts[r.status().ordinal()]++);
        Map<Status, Integer> out = new LinkedHashMap<>();
        Arrays.stream(Status.values()).forEach(s -> out.put(s, counts[s.ordinal()]));
        return out;
    }
}
