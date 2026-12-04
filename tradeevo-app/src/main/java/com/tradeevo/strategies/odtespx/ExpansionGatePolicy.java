package com.tradeevo.strategies.odtespx;

import java.util.LinkedHashMap;
import java.util.Map;

import com.tradeevo.core.rule.Facts;
import com.tradeevo.core.rule.RuleSet;
import com.tradeevo.strategies.odtespx.StrikeSelector.Candidate;

/**
 * M009 / E019: v3's score decision, unchanged, plus the result of the {@link #ACTION} rule (the expansion gate). The
 * gate's result only goes into {@code ruleResults}; the {@link ExpansionGate} filter acts on it after v3's final
 * decision. The policy adds the fact {@code rangeEm} (M008's {@link ModularFacts}) and nothing else.
 */
final class ExpansionGatePolicy implements EntryPolicy {

    static final String ACTION = "EXPANSION_BLOCK";

    private final RuleSet rules;
    private final ScoreEntryPolicy v3;

    ExpansionGatePolicy(RuleSet rules, OdteSettings settings) {
        this.rules = rules;
        this.v3 = new ScoreEntryPolicy(rules, settings);
    }

    @Override
    public Step evaluate(MarketView view, Map<String, Object> facts) {
        Object em = facts.get("emDay");
        Double rangeEm = ModularFacts.compute(view.day().candles(), view.time(),
                em instanceof Number n ? n.doubleValue() : null).get("rangeEm");
        if (rangeEm != null) {
            facts.put("rangeEm", rangeEm);
        }
        return withGate(v3.evaluate(view, facts), facts);
    }

    /** v3's step with the gate rule's result added to its rule results; scores, gates and state unchanged. */
    Step withGate(Step step, Map<String, Object> factMap) {
        Facts facts = Facts.of(factMap);
        Map<String, String> results = new LinkedHashMap<>(step.ruleResults());
        for (RuleSet.NamedRule rule : rules.all()) {
            if (ACTION.equals(rule.action())) {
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
