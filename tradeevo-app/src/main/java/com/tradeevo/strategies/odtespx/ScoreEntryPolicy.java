package com.tradeevo.strategies.odtespx;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import com.tradeevo.core.rule.Facts;
import com.tradeevo.core.rule.RuleSet;
import com.tradeevo.core.rule.Truth;
import com.tradeevo.core.rule.UnknownFactsException;
import com.tradeevo.core.rule.UnknownPolicy;
import com.tradeevo.strategies.odtespx.StrikeSelector.Candidate;

/** v3's score decision, moved unchanged from {@link Evaluator} (M008 seam): GATE and SCORE rules, threshold, tie. */
final class ScoreEntryPolicy implements EntryPolicy {

    private final RuleSet rules;
    private final OdteSettings s;

    ScoreEntryPolicy(RuleSet rules, OdteSettings settings) {
        this.rules = rules;
        this.s = settings;
    }

    @Override
    public Step evaluate(MarketView view, Map<String, Object> factMap) {
        Facts facts = Facts.of(factMap);
        int call = 0;
        int put = 0;
        Map<String, String> results = new LinkedHashMap<>();
        List<String> failedGates = new ArrayList<>();
        for (RuleSet.NamedRule rule : rules.all()) {
            String action = rule.action();
            boolean gate = OdteSpxCreditSpreadStrategy.GATE.equals(action);
            if (!gate && !OdteSpxCreditSpreadStrategy.SCORE_ACTIONS.contains(action)) {
                continue;
            }
            Truth truth = rules.evaluate(rule.name(), facts);
            results.put(rule.name(), truth.name());
            if (truth == Truth.UNKNOWN && rule.onUnknown() == UnknownPolicy.FAIL) {
                throw new UnknownFactsException("rule '" + rule.name() + "' is UNKNOWN (onUnknown=FAIL) at "
                        + factMap.get("time"));
            }
            boolean matched = truth == Truth.TRUE || (truth == Truth.UNKNOWN && rule.onUnknown() == UnknownPolicy.MATCH);
            if (gate) {
                if (!matched) {
                    failedGates.add(rule.name());
                }
                continue;
            }
            int points = s.points().getOrDefault(rule.name(), 0);
            if (matched && !OdteSpxCreditSpreadStrategy.SCORE_PUT.equals(action)) {
                call += points;
            }
            if (matched && !OdteSpxCreditSpreadStrategy.SCORE_CALL.equals(action)) {
                put += points;
            }
        }
        return new Step(call, put, results, failedGates, null);
    }

    @Override
    public Choice choose(Step step, Map<String, Candidate> candidates) {
        int callScore = step.callScore();
        int putScore = step.putScore();
        boolean callPasses = callScore >= s.scoreThreshold();
        boolean putPasses = putScore >= s.scoreThreshold();
        if (!callPasses && !putPasses) {
            return new Choice(null, "BELOW_THRESHOLD");
        }
        if (callPasses && putPasses && callScore == putScore) {
            return new Choice(null, "TIED_SCORES");
        }
        boolean callSide = callPasses && (!putPasses || callScore > putScore);
        return new Choice(callSide ? "call" : "put", null);
    }
}
