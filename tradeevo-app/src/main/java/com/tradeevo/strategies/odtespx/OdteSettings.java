package com.tradeevo.strategies.odtespx;

import java.time.LocalTime;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;

import com.fasterxml.jackson.databind.JsonNode;

/**
 * The {@code settings} of an ODTE-SPX credit spread config, with defaults applied. See the design doc §9 and §8.5.
 *
 * @param vixMin           lowest plausible VIX; lower points are rejected (E001)
 * @param vixMax           highest plausible VIX; higher points are rejected
 * @param maxVixStepChange largest relative change from the last accepted VIX before a point counts as a jump
 * @param trace   accepted so that stored configs stay valid; has no effect, decisions are always observed
 * @param pricing the {@code pricing} block handed to {@code SpreadPricers}; null for the default model
 * @param asOf    evaluation time for a real-time request; null to take it from the data
 * @param priceScenario backtest-only pricing sensitivity (E004); null for none
 * @param entryConfirmationSteps consecutive eligible steps needed to open (E009); 1 is no confirmation
 * @param entryConfirmationPreWindow whether the step before entryStart counts as a first confirmation (E009)
 * @param stopTrigger what triggers the stop-loss (M011 X1); MARK by default
 * @param strikeSelection how the short strike is chosen (E023); DELTA by default
 * @param targetCredit CREDIT only: target adjusted entry credit; NaN under DELTA
 * @param creditBandLow CREDIT only: inclusive lower bound of the acceptable adjusted entry credit; NaN under DELTA
 * @param creditBandHigh CREDIT only: inclusive upper bound; NaN under DELTA
 * @param exitTriggerBasis what take-profit and the mark stop compare with (E023); MARK by default
 */
public record OdteSettings(
        LocalTime entryStart, LocalTime entryEnd, LocalTime exitBy, int stepMinutes, int maxEntriesPerDay,
        int scoreThreshold, double shortDelta, double width, double strikeStep, double minCredit,
        boolean enforceMinCredit, double takeProfitFraction, double stopLossMultiple, double slippage,
        double commission, int maxSpxAgeMinutes, int maxVixAgeMinutes, int maxAddAgeMinutes, double vixMin,
        double vixMax, double maxVixStepChange, boolean trace, Map<String, Integer> points, JsonNode pricing,
        LocalTime asOf, PriceScenario priceScenario, int entryConfirmationSteps,
        boolean entryConfirmationPreWindow, StopTrigger stopTrigger, StrikeSelection strikeSelection,
        double targetCredit, double creditBandLow, double creditBandHigh, ExitTriggerBasis exitTriggerBasis) {

    static final DateTimeFormatter HH_MM = DateTimeFormatter.ofPattern("HH:mm");
    /** One regular session, 09:30 to 16:00; a longer step would skip the whole day. */
    static final int SESSION_MINUTES = 390;
    static final LocalTime SESSION_CLOSE = LocalTime.of(16, 0);

    private static final Set<String> KEYS = Set.of("entryStart", "entryEnd", "exitBy", "stepMinutes",
            "maxEntriesPerDay", "scoreThreshold", "shortDelta", "width", "strikeStep", "minCredit", "enforceMinCredit",
            "takeProfitFraction", "stopLossMultiple", "slippage", "commission", "maxSpxAgeMinutes", "maxVixAgeMinutes",
            "maxAddAgeMinutes", "vixMin", "vixMax", "maxVixStepChange", "trace", "points", "pricing", "asOf",
            "priceScenario", "entryConfirmationSteps", "entryConfirmationPreWindow", "stopTrigger", "strikeSelection",
            "targetCredit", "creditBandLow", "creditBandHigh", "exitTriggerBasis");
    private static final Set<String> CREDIT_KEYS = Set.of("targetCredit", "creditBandLow", "creditBandHigh");

    public OdteSettings {
        points = Collections.unmodifiableMap(new LinkedHashMap<>(points));
    }

    /** Parses settings that {@link #errors} accepted. */
    public static OdteSettings parse(JsonNode s) {
        Map<String, Integer> points = new LinkedHashMap<>();
        s.path("points").properties().forEach(e -> points.put(e.getKey(), e.getValue().intValue()));
        JsonNode pricing = s.get("pricing");
        return new OdteSettings(
                time(s, "entryStart", "10:00"), time(s, "entryEnd", "15:00"), time(s, "exitBy", "15:45"),
                s.path("stepMinutes").asInt(5), s.path("maxEntriesPerDay").asInt(1), s.path("scoreThreshold").asInt(5),
                s.path("shortDelta").asDouble(0.10), s.path("width").asDouble(10), s.path("strikeStep").asDouble(5),
                s.path("minCredit").asDouble(0.75), s.path("enforceMinCredit").asBoolean(false),
                s.path("takeProfitFraction").asDouble(0.25), s.path("stopLossMultiple").asDouble(2.0),
                s.path("slippage").asDouble(0.05), s.path("commission").asDouble(0),
                s.path("maxSpxAgeMinutes").asInt(10), s.path("maxVixAgeMinutes").asInt(10),
                s.path("maxAddAgeMinutes").asInt(10),
                s.path("vixMin").asDouble(VixValidation.Limits.DEFAULT.min()),
                s.path("vixMax").asDouble(VixValidation.Limits.DEFAULT.max()),
                s.path("maxVixStepChange").asDouble(VixValidation.Limits.DEFAULT.maxStepChange()),
                s.path("trace").asBoolean(false), points,
                pricing == null || pricing.isNull() ? null : pricing.deepCopy(),
                s.hasNonNull("asOf") ? LocalTime.parse(s.get("asOf").asText(), HH_MM) : null,
                s.hasNonNull("priceScenario") ? new PriceScenario(s.get("priceScenario").get("entryMultiplier")
                        .doubleValue(), s.get("priceScenario").get("markMultiplier").doubleValue()) : null,
                s.path("entryConfirmationSteps").asInt(1), s.path("entryConfirmationPreWindow").asBoolean(false),
                s.hasNonNull("stopTrigger") ? StopTrigger.valueOf(s.get("stopTrigger").asText()) : StopTrigger.MARK,
                s.hasNonNull("strikeSelection") ? StrikeSelection.valueOf(s.get("strikeSelection").asText())
                        : StrikeSelection.DELTA,
                s.path("targetCredit").asDouble(Double.NaN), s.path("creditBandLow").asDouble(Double.NaN),
                s.path("creditBandHigh").asDouble(Double.NaN),
                s.hasNonNull("exitTriggerBasis") ? ExitTriggerBasis.valueOf(s.get("exitTriggerBasis").asText())
                        : ExitTriggerBasis.MARK);
    }

    /** The VIX validation limits (E001). */
    VixValidation.Limits vixLimits() {
        return new VixValidation.Limits(vixMin, vixMax, maxVixStepChange);
    }

    private static LocalTime time(JsonNode s, String key, String fallback) {
        return LocalTime.parse(s.hasNonNull(key) ? s.get(key).asText() : fallback, HH_MM);
    }

    /** Every problem with the settings, each prefixed with {@code settings.<key>: }. */
    public static List<String> errors(JsonNode s) {
        List<String> errors = new ArrayList<>();
        if (s == null || !s.isObject()) {
            errors.add("settings: must be an object");
            return errors;
        }
        s.fieldNames().forEachRemaining(key -> {
            if (!KEYS.contains(key)) {
                errors.add("settings." + key + ": unknown setting");
            }
        });
        JsonNode points = s.get("points");
        if (points == null || points.isNull()) {
            errors.add("settings.points: required");
        } else if (!points.isObject()) {
            errors.add("settings.points: must be an object");
        } else {
            points.properties().forEach(e -> {
                if (!e.getValue().isIntegralNumber() || !e.getValue().canConvertToInt()) {
                    errors.add("settings.points." + e.getKey() + ": must be an integer");
                }
            });
        }
        int before = errors.size();
        LocalTime start = checkTime(s, "entryStart", errors);
        LocalTime end = checkTime(s, "entryEnd", errors);
        LocalTime exitBy = checkTime(s, "exitBy", errors);
        checkTime(s, "asOf", errors);
        if (errors.size() == before) {
            start = start != null ? start : LocalTime.of(10, 0);
            end = end != null ? end : LocalTime.of(15, 0);
            exitBy = exitBy != null ? exitBy : LocalTime.of(15, 45);
            if (!end.isAfter(start)) {
                errors.add("settings.entryEnd: must be after entryStart");
            }
            if (!exitBy.isAfter(end)) {
                errors.add("settings.exitBy: must be after entryEnd");
            }
            if (exitBy.isAfter(SESSION_CLOSE)) {
                errors.add("settings.exitBy: must be at or before 16:00");
            }
        }
        checkInt(s, "stepMinutes", 1, "must be > 0 and <= 390", errors);
        if (s.path("stepMinutes").canConvertToInt() && s.path("stepMinutes").isIntegralNumber()
                && s.get("stepMinutes").intValue() > SESSION_MINUTES) {
            errors.add("settings.stepMinutes: must be > 0 and <= 390");
        }
        checkInt(s, "maxEntriesPerDay", 1, "must be >= 1", errors);
        checkInt(s, "scoreThreshold", 1, "must be > 0", errors);
        for (String key : List.of("maxSpxAgeMinutes", "maxVixAgeMinutes", "maxAddAgeMinutes")) {
            checkInt(s, key, 1, "must be > 0", errors);
        }
        Double shortDelta = number(s, "shortDelta", errors);
        if (shortDelta != null && (shortDelta <= 0 || shortDelta >= 0.5)) {
            errors.add("settings.shortDelta: must be > 0 and < 0.5");
        }
        Double width = positive(s, "width", errors);
        Double step = positive(s, "strikeStep", errors);
        double w = width != null ? width : 10;
        double st = step != null ? step : 5;
        if (st > 0 && w > 0 && Math.abs(w / st - Math.rint(w / st)) > 1e-9) {
            errors.add("settings.width: must be a multiple of strikeStep (" + format(st) + ")");
        }
        Double tp = number(s, "takeProfitFraction", errors);
        if (tp != null && (tp <= 0 || tp >= 1)) {
            errors.add("settings.takeProfitFraction: must be > 0 and < 1");
        }
        Double sl = number(s, "stopLossMultiple", errors);
        if (sl != null && sl <= 1) {
            errors.add("settings.stopLossMultiple: must be > 1");
        }
        for (String key : List.of("slippage", "commission", "minCredit")) {
            Double v = number(s, key, errors);
            if (v != null && v < 0) {
                errors.add("settings." + key + ": must be >= 0");
            }
        }
        Double vixMin = positive(s, "vixMin", errors);
        Double vixMax = number(s, "vixMax", errors);
        double min = vixMin != null ? vixMin : VixValidation.Limits.DEFAULT.min();
        if (vixMax != null && vixMax <= min) {
            errors.add("settings.vixMax: must be > vixMin (" + format(min) + ")");
        }
        positive(s, "maxVixStepChange", errors);
        for (String key : List.of("enforceMinCredit", "trace")) {
            JsonNode v = s.get(key);
            if (v != null && !v.isNull() && !v.isBoolean()) {
                errors.add("settings." + key + ": must be a boolean");
            }
        }
        checkPriceScenario(s.get("priceScenario"), errors);
        checkConfirmation(s, errors);
        checkStopTrigger(s.get("stopTrigger"), errors);
        checkE023(s, w, errors);
        return errors;
    }


    /** E023: strikeSelection, the credit parameters and exitTriggerBasis, validated strictly. */
    private static void checkE023(JsonNode s, double width, List<String> errors) {
        JsonNode sel = s.get("strikeSelection");
        boolean credit = false;
        if (sel != null && !sel.isNull()) {
            if (!sel.isTextual() || !(sel.asText().equals("DELTA") || sel.asText().equals("CREDIT"))) {
                errors.add("settings.strikeSelection: must be DELTA or CREDIT");
            } else {
                credit = sel.asText().equals("CREDIT");
            }
        }
        JsonNode basis = s.get("exitTriggerBasis");
        boolean debit = false;
        if (basis != null && !basis.isNull()) {
            if (!basis.isTextual() || !(basis.asText().equals("MARK") || basis.asText().equals("ADJUSTED_DEBIT"))) {
                errors.add("settings.exitTriggerBasis: must be MARK or ADJUSTED_DEBIT");
            } else {
                debit = basis.asText().equals("ADJUSTED_DEBIT");
            }
        }
        if (debit && s.hasNonNull("stopTrigger") && s.get("stopTrigger").asText().equals("STRIKE_TOUCH")) {
            errors.add("settings.exitTriggerBasis: ADJUSTED_DEBIT cannot be combined with stopTrigger STRIKE_TOUCH");
        }
        if (!credit) {
            for (String key : CREDIT_KEYS) {
                if (s.has(key)) {
                    errors.add("settings." + key + ": only allowed with strikeSelection CREDIT");
                }
            }
            return;
        }
        if (s.has("shortDelta")) {
            errors.add("settings.shortDelta: not allowed with strikeSelection CREDIT (credit-first has no delta limit)");
        }
        Double[] v = new Double[3];
        String[] keys = {"targetCredit", "creditBandLow", "creditBandHigh"};
        for (int i = 0; i < 3; i++) {
            JsonNode n = s.get(keys[i]);
            if (n == null || n.isNull()) {
                errors.add("settings." + keys[i] + ": required with strikeSelection CREDIT");
            } else if (!n.isNumber() || !Double.isFinite(n.doubleValue())) {
                errors.add("settings." + keys[i] + ": must be a finite number");
            } else {
                v[i] = n.doubleValue();
            }
        }
        if (v[0] != null && v[1] != null && v[2] != null) {
            if (!(v[1] > 0 && v[1] <= v[0] && v[0] <= v[2] && v[2] < width)) {
                errors.add("settings.creditBandLow/targetCredit/creditBandHigh: must satisfy 0 < low <= target <= high < width");
            }
        }
    }

    private static void checkConfirmation(JsonNode s, List<String> errors) {
        JsonNode steps = s.get("entryConfirmationSteps");
        int n = 1;
        if (steps != null && !steps.isNull()) {
            if (!steps.isIntegralNumber() || !steps.canConvertToInt()) {
                errors.add("settings.entryConfirmationSteps: must be an integer");
            } else if (steps.intValue() < 1) {
                errors.add("settings.entryConfirmationSteps: must be >= 1");
            } else {
                n = steps.intValue();
            }
        }
        JsonNode pre = s.get("entryConfirmationPreWindow");
        if (pre != null && !pre.isNull()) {
            if (!pre.isBoolean()) {
                errors.add("settings.entryConfirmationPreWindow: must be a boolean");
            } else if (pre.booleanValue() && n <= 1) {
                errors.add("settings.entryConfirmationPreWindow: only allowed with entryConfirmationSteps > 1");
            }
        }
    }

    private static void checkStopTrigger(JsonNode v, List<String> errors) {
        if (v == null || v.isNull()) {
            return;
        }
        if (!v.isTextual() || !(v.asText().equals("MARK") || v.asText().equals("STRIKE_TOUCH"))) {
            errors.add("settings.stopTrigger: must be MARK or STRIKE_TOUCH");
        }
    }

    private static void checkPriceScenario(JsonNode v, List<String> errors) {
        if (v == null || v.isNull()) {
            return;
        }
        if (!v.isObject()) {
            errors.add("settings.priceScenario: must be an object");
            return;
        }
        v.fieldNames().forEachRemaining(key -> {
            if (!key.equals("entryMultiplier") && !key.equals("markMultiplier")) {
                errors.add("settings.priceScenario." + key + ": unknown setting");
            }
        });
        for (String key : List.of("entryMultiplier", "markMultiplier")) {
            JsonNode m = v.get(key);
            if (m == null || m.isNull()) {
                errors.add("settings.priceScenario." + key + ": required");
            } else if (!m.isNumber() || !Double.isFinite(m.doubleValue()) || m.doubleValue() <= 0) {
                errors.add("settings.priceScenario." + key + ": must be a finite number > 0");
            }
        }
    }

    private static String format(double v) {
        return v == Math.rint(v) ? String.valueOf((long) v) : String.valueOf(v);
    }

    private static LocalTime checkTime(JsonNode s, String key, List<String> errors) {
        JsonNode v = s.get(key);
        if (v == null || v.isNull()) {
            return null;
        }
        try {
            if (v.isTextual()) {
                return LocalTime.parse(v.asText(), HH_MM);
            }
        } catch (DateTimeParseException e) {
            // reported below
        }
        errors.add("settings." + key + ": must be HH:mm");
        return null;
    }

    private static void checkInt(JsonNode s, String key, int min, String message, List<String> errors) {
        JsonNode v = s.get(key);
        if (v == null || v.isNull()) {
            return;
        }
        if (!v.isIntegralNumber() || !v.canConvertToInt()) {
            errors.add("settings." + key + ": must be an integer");
        } else if (v.intValue() < min) {
            errors.add("settings." + key + ": " + message);
        }
    }

    private static Double number(JsonNode s, String key, List<String> errors) {
        JsonNode v = s.get(key);
        if (v == null || v.isNull()) {
            return null;
        }
        if (!v.isNumber() || !Double.isFinite(v.doubleValue())) {
            errors.add("settings." + key + ": must be a number");
            return null;
        }
        return v.doubleValue();
    }

    private static Double positive(JsonNode s, String key, List<String> errors) {
        Double v = number(s, key, errors);
        if (v != null && v <= 0) {
            errors.add("settings." + key + ": must be > 0");
            return null;
        }
        return v;
    }
}
