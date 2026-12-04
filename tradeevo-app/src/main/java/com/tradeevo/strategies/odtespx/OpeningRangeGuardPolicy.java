package com.tradeevo.strategies.odtespx;

import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Set;

import com.tradeevo.core.rule.Facts;
import com.tradeevo.core.rule.RuleSet;
import com.tradeevo.strategies.odtespx.StrikeSelector.Candidate;

/**
 * M014 / E021: v3's score decision, unchanged, plus the opening-range facts ({@link OpeningRange1000}) and the results
 * of the two guard rules ({@link #ACTION_CALL}, {@link #ACTION_PUT}). The results only go into {@code ruleResults};
 * the {@link OpeningRangeGuard} filter acts on them after v3's final decision.
 */
final class OpeningRangeGuardPolicy implements EntryPolicy {

    static final String ACTION_CALL = "OR_MID_BLOCK_CALL";
    static final String ACTION_PUT = "OR_MID_BLOCK_PUT";
    static final Set<String> ACTIONS = Set.of(ACTION_CALL, ACTION_PUT);

    private final RuleSet rules;
    private final ScoreEntryPolicy v3;

    OpeningRangeGuardPolicy(RuleSet rules, OdteSettings settings) {
        this.rules = rules;
        this.v3 = new ScoreEntryPolicy(rules, settings);
    }

    @Override
    public Step evaluate(MarketView view, Map<String, Object> facts) {
        facts.putAll(OpeningRange1000.facts(view.time(), view.usableCandles(), view.day().candleTimes(),
                facts.get("spx")));
        return withGuard(v3.evaluate(view, facts), facts);
    }

    /** v3's step with the guard rules' results added to its rule results; scores, gates and state unchanged. */
    Step withGuard(Step step, Map<String, Object> factMap) {
        Facts facts = Facts.of(factMap);
        Map<String, String> results = new LinkedHashMap<>(step.ruleResults());
        for (RuleSet.NamedRule rule : rules.all()) {
            if (ACTIONS.contains(rule.action())) {
                results.put(rule.name(), rules.evaluate(rule.name(), facts).name());
            }
        }
        return new Step(step.callScore(), step.putScore(), results, step.failedGates(), step.state());
    }

    @Override
    public Choice choose(Step step, Map<String, Candidate> candidates) {
        return v3.choose(step, candidates);
    }
}
