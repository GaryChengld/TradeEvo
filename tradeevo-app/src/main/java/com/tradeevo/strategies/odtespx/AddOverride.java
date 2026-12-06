package com.tradeevo.strategies.odtespx;

import java.time.LocalDate;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import com.fasterxml.jackson.databind.JsonNode;

/**
 * E008 rule override layer: which side, if any, gets the ADD point at a window step. Design:
 * {@code strategies/odte-spx-credit-spread/experiments/E008-add-information-value.md}. Only the two ADD rule results
 * and their score contribution change; the ADD data, its validity gate and every other rule stay v3's.
 *
 * <ul>
 * <li>{@code REAL}: v3 unchanged (arm A).</li>
 * <li>{@code NONE}: the two ADD rules give no points (arm B; equal to config version 22).</li>
 * <li>{@code SEEDED} arm C: at a valid non-zero ADD step, the drawn side ({@code calls}: one C or P per window step) gets
 * the point; a real zero stays NONE.</li>
 * <li>{@code SEEDED} arm D: at a valid ADD step, the donor day's direction at the same step ({@code donors}: target date
 * to donor date); a donor that is missing, stale or zero gives NONE.</li>
 * </ul>
 *
 * @param calls  arm C only, else null: date to one character per window step
 * @param donors arm D only, else null: target date to donor date
 */
record AddOverride(Mode mode, String callRule, String putRule, String seedId, Map<LocalDate, String> calls,
        Map<LocalDate, LocalDate> donors) {

    enum Mode {
        REAL, NONE, SEEDED
    }

    static final Set<String> KEYS = Set.of("mode", "callRule", "putRule", "arm", "seedId", "calls", "donors");

    AddOverride {
        calls = calls == null ? null : Collections.unmodifiableMap(new TreeMap<>(calls));
        donors = donors == null ? null : Collections.unmodifiableMap(new TreeMap<>(donors));
    }

    static AddOverride real(String callRule, String putRule) {
        return new AddOverride(Mode.REAL, callRule, putRule, null, null, null);
    }

    static AddOverride none(String callRule, String putRule) {
        return new AddOverride(Mode.NONE, callRule, putRule, null, null, null);
    }

    static AddOverride seededC(String callRule, String putRule, String seedId, Map<LocalDate, String> calls) {
        return new AddOverride(Mode.SEEDED, callRule, putRule, seedId, calls, null);
    }

    static AddOverride seededD(String callRule, String putRule, String seedId, Map<LocalDate, LocalDate> donors) {
        return new AddOverride(Mode.SEEDED, callRule, putRule, seedId, null, donors);
    }

    /** "C", "D" or null (REAL and NONE). */
    String arm() {
        return calls != null ? "C" : donors != null ? "D" : null;
    }

    /** The configuration problems of {@code settings.addOverride}; {@code steps} is the number of window steps. */
    static List<String> errors(JsonNode n, int steps) {
        List<String> errors = new ArrayList<>();
        String at = "settings.addOverride";
        if (n == null || n.isMissingNode() || n.isNull()) {
            errors.add(at + ": required");
            return errors;
        }
        if (!n.isObject()) {
            errors.add(at + ": must be an object");
            return errors;
        }
        n.fieldNames().forEachRemaining(k -> {
            if (!KEYS.contains(k)) {
                errors.add(at + "." + k + ": unknown setting");
            }
        });
        for (String k : List.of("callRule", "putRule")) {
            if (!n.path(k).isTextual() || n.path(k).asText().isBlank()) {
                errors.add(at + "." + k + ": required rule name");
            }
        }
        Mode mode = null;
        try {
            mode = Mode.valueOf(n.path("mode").asText(""));
        } catch (IllegalArgumentException e) {
            errors.add(at + ".mode: one of REAL, NONE, SEEDED");
        }
        String arm = n.path("arm").asText(null);
        if (mode != Mode.SEEDED) {
            for (String k : List.of("arm", "seedId", "calls", "donors")) {
                if (n.has(k)) {
                    errors.add(at + "." + k + ": only with mode SEEDED");
                }
            }
            return errors;
        }
        if (!n.path("seedId").isTextual() || n.path("seedId").asText().isBlank()) {
            errors.add(at + ".seedId: required with mode SEEDED");
        }
        if ("C".equals(arm)) {
            if (n.has("donors")) {
                errors.add(at + ".donors: only with arm D");
            }
            callsErrors(n.path("calls"), steps, errors);
        } else if ("D".equals(arm)) {
            if (n.has("calls")) {
                errors.add(at + ".calls: only with arm C");
            }
            donorErrors(n.path("donors"), errors);
        } else {
            errors.add(at + ".arm: C or D with mode SEEDED");
        }
        return errors;
    }

    private static void callsErrors(JsonNode calls, int steps, List<String> errors) {
        String at = "settings.addOverride.calls";
        if (!calls.isObject() || calls.isEmpty()) {
            errors.add(at + ": a non-empty object of date to draws");
            return;
        }
        calls.properties().forEach(e -> {
            if (date(e.getKey()) == null) {
                errors.add(at + "." + e.getKey() + ": not a date");
            }
            String v = e.getValue().asText("");
            if (!e.getValue().isTextual() || v.length() != steps || !v.chars().allMatch(c -> c == 'C' || c == 'P')) {
                errors.add(at + "." + e.getKey() + ": " + steps + " characters, each C or P");
            }
        });
    }

    private static void donorErrors(JsonNode donors, List<String> errors) {
        String at = "settings.addOverride.donors";
        if (!donors.isObject() || donors.isEmpty()) {
            errors.add(at + ": a non-empty object of target date to donor date");
            return;
        }
        Set<String> targets = new HashSet<>();
        Set<String> values = new HashSet<>();
        donors.properties().forEach(e -> {
            String target = e.getKey();
            String donor = e.getValue().asText("");
            if (date(target) == null || date(donor) == null) {
                errors.add(at + "." + target + ": dates required");
                return;
            }
            if (target.equals(donor)) {
                errors.add(at + "." + target + ": a day cannot be its own donor");
            }
            targets.add(target);
            if (!values.add(donor)) {
                errors.add(at + "." + target + ": donor " + donor + " is used twice");
            }
        });
        if (!targets.equals(values)) {
            errors.add(at + ": the donors must be a permutation of the target dates");
        }
    }

    private static LocalDate date(String s) {
        try {
            return LocalDate.parse(s);
        } catch (DateTimeParseException e) {
            return null;
        }
    }

    /** Parses a valid {@code settings.addOverride} (see {@link #errors}). */
    static AddOverride parse(JsonNode n) {
        Mode mode = Mode.valueOf(n.path("mode").asText());
        String call = n.path("callRule").asText();
        String put = n.path("putRule").asText();
        if (mode == Mode.REAL) {
            return real(call, put);
        }
        if (mode == Mode.NONE) {
            return none(call, put);
        }
        String seed = n.path("seedId").asText();
        if ("C".equals(n.path("arm").asText())) {
            Map<LocalDate, String> calls = new TreeMap<>();
            n.path("calls").properties().forEach(e -> calls.put(LocalDate.parse(e.getKey()), e.getValue().asText()));
            return seededC(call, put, seed, calls);
        }
        Map<LocalDate, LocalDate> donors = new TreeMap<>();
        n.path("donors").properties()
                .forEach(e -> donors.put(LocalDate.parse(e.getKey()), LocalDate.parse(e.getValue().asText())));
        return seededD(call, put, seed, donors);
    }
}
