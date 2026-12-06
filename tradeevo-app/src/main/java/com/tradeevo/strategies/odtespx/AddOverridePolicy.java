package com.tradeevo.strategies.odtespx;

import java.time.LocalDate;
import java.util.LinkedHashMap;
import java.util.Map;
import com.tradeevo.core.rule.RuleSet;
import com.tradeevo.core.rule.UnknownPolicy;
import com.tradeevo.strategies.odtespx.StrikeSelector.Candidate;

/**
 * E008: v3's score decision with only the ADD contribution replaced ({@link AddOverride}). v3's {@link ScoreEntryPolicy}
 * runs unchanged first; its real ADD points are then taken out and the override's put in. Facts, the data gate, every
 * other rule, {@link #choose} (threshold, tie, side) and everything after it stay v3's.
 *
 * <p>REAL and SEEDED act only at a window step whose own ADD is VALID. At any other step (ADD missing or stale, outside
 * the window, off the grid) the step is v3's, unchanged: no entry is possible there or the step cannot open. NONE, like
 * version 22, removes the ADD points at every step whose ADD is valid, so its trace equals version 22's too. In SEEDED
 * mode the two ADD rules carry the applied result and the real results are kept under {@code <rule>:real}; those keys
 * are output only and never scored.
 */
final class AddOverridePolicy implements EntryPolicy {

    static final String REAL_SUFFIX = ":real";

    private final ScoreEntryPolicy v3;
    private final AddOverride override;
    private final Map<LocalDate, String> donorCodes;
    private final AddOverrideLog log;
    private final int callPoints;
    private final int putPoints;

    /**
     * @param donorCodes arm D: each donor date's real codes per window step ({@link AddOverrideLog}); else empty
     * @param log        this run's log; never shared between runs
     */
    AddOverridePolicy(RuleSet rules, OdteSettings settings, AddOverride override, Map<LocalDate, String> donorCodes,
            AddOverrideLog log) {
        this.v3 = new ScoreEntryPolicy(rules, settings);
        this.override = override;
        this.donorCodes = Map.copyOf(donorCodes);
        this.log = log;
        check(rules, override.callRule(), OdteSpxCreditSpreadStrategy.SCORE_CALL);
        check(rules, override.putRule(), OdteSpxCreditSpreadStrategy.SCORE_PUT);
        this.callPoints = settings.points().getOrDefault(override.callRule(), 0);
        this.putPoints = settings.points().getOrDefault(override.putRule(), 0);
    }

    AddOverride override() {
        return override;
    }

    AddOverrideLog log() {
        return log;
    }

    /** The rule must exist with the given action and onUnknown NO_MATCH, so an UNKNOWN never carries a point. */
    private static void check(RuleSet rules, String name, String action) {
        RuleSet.NamedRule rule = rules.all().stream().filter(r -> r.name().equals(name)).findFirst()
                .orElseThrow(() -> new IllegalArgumentException("addOverride: no rule named '" + name + "'"));
        if (!action.equals(rule.action())) {
            throw new IllegalArgumentException("addOverride: rule '" + name + "' must have action " + action);
        }
        if (rule.onUnknown() != UnknownPolicy.NO_MATCH) {
            throw new IllegalArgumentException("addOverride: rule '" + name + "' must have onUnknown NO_MATCH");
        }
    }

    /** The real code of a step's ADD: '-' not valid, '0' zero, 'C' negative (the CALL point), 'P' positive. */
    static char code(DataPoint add) {
        if (!add.valid()) {
            return '-';
        }
        double v = add.value();
        return v < 0 ? 'C' : v > 0 ? 'P' : '0';
    }

    @Override
    public Step evaluate(MarketView view, Map<String, Object> facts) {
        Step real = v3.evaluate(view, facts);
        int index = log.index(view.time());
        char realCode = code(view.add());
        boolean none = override.mode() == AddOverride.Mode.NONE; // like version 22: no ADD point at any step
        if (realCode == '-' || (index < 0 && !none)) {
            if (index >= 0) {
                log.record(view.day().date(), index, realCode, realCode);
            }
            return real;
        }
        char applied = applied(view.day().date(), index, realCode);
        if (index >= 0) {
            log.record(view.day().date(), index, realCode, applied);
        }
        if (override.mode() == AddOverride.Mode.REAL) {
            return real;
        }
        Map<String, String> results = new LinkedHashMap<>(real.ruleResults());
        int call = real.callScore() - ("TRUE".equals(results.get(override.callRule())) ? callPoints : 0);
        int put = real.putScore() - ("TRUE".equals(results.get(override.putRule())) ? putPoints : 0);
        if (override.mode() == AddOverride.Mode.SEEDED) {
            results.put(override.callRule() + REAL_SUFFIX, results.get(override.callRule()));
            results.put(override.putRule() + REAL_SUFFIX, results.get(override.putRule()));
            results.put(override.callRule(), applied == 'C' ? "TRUE" : "FALSE");
            results.put(override.putRule(), applied == 'P' ? "TRUE" : "FALSE");
            call += applied == 'C' ? callPoints : 0;
            put += applied == 'P' ? putPoints : 0;
        }
        return new Step(call, put, results, real.failedGates(), real.state());
    }

    /** The applied code at a valid ADD step: 'C', 'P' or '0' (no point). */
    private char applied(LocalDate date, int index, char realCode) {
        switch (override.mode()) {
            case REAL:
                return realCode;
            case NONE:
                return '0';
            default:
                break;
        }
        if (override.calls() != null) {
            String draws = override.calls().get(date);
            if (draws == null) {
                throw new IllegalArgumentException("addOverride: no arm C draws for " + date);
            }
            return realCode == '0' ? '0' : draws.charAt(index);
        }
        LocalDate donor = override.donors().get(date);
        if (donor == null) {
            throw new IllegalArgumentException("addOverride: no arm D donor for " + date);
        }
        String codes = donorCodes.get(donor);
        if (codes == null) {
            throw new IllegalArgumentException("addOverride: no ADD codes for donor " + donor + " of " + date);
        }
        char c = codes.charAt(index);
        return c == 'C' || c == 'P' ? c : '0';
    }

    @Override
    public Choice choose(Step step, Map<String, Candidate> candidates) {
        return v3.choose(step, candidates);
    }
}
