package com.tradeevo.strategies.odtespx;

import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import com.tradeevo.core.rule.Facts;
import com.tradeevo.core.rule.RuleSet;
import com.tradeevo.core.rule.Truth;
import com.tradeevo.strategies.odtespx.StrikeSelector.Candidate;

/**
 * M008 / E018: the four-module entry decision. Market State, then Direction Selection, then Risk Assessment. Entry
 * Timing is the evaluator's window ({@code entryEnd}).
 * <ul>
 * <li>A block rule that is TRUE or UNKNOWN blocks.</li>
 * <li>A side is proposed only if exactly one direction rule is TRUE and none is UNKNOWN.</li>
 * <li>Only the proposed side's risk rule counts.</li>
 * <li>A missing block rule (ablation A1, A4) never blocks.</li>
 * </ul>
 * The module outputs are put into the facts at every step: {@code moduleState}, {@code moduleSide} and
 * {@code moduleRisk}.
 */
final class ModularEntryPolicy implements EntryPolicy {

    static final String STATE_BLOCK = "STATE_BLOCK";
    static final String DIRECTION_PUT = "DIRECTION_PUT";
    static final String DIRECTION_CALL = "DIRECTION_CALL";
    static final String RISK_BLOCK_PUT = "RISK_BLOCK_PUT";
    static final String RISK_BLOCK_CALL = "RISK_BLOCK_CALL";
    static final List<String> ACTIONS = List.of(STATE_BLOCK, DIRECTION_PUT, DIRECTION_CALL, RISK_BLOCK_PUT,
            RISK_BLOCK_CALL);

    /** The module outputs at one step; {@code risk} is null when no side is proposed. */
    record Modules(String state, String side, String risk) {
    }

    private final RuleSet rules;

    ModularEntryPolicy(RuleSet rules) {
        this.rules = rules;
    }

    @Override
    public Step evaluate(MarketView view, Map<String, Object> facts) {
        facts.putAll(ModularFacts.compute(view.day().candles(), view.time(), emDay(facts.get("emDay"))));
        return evaluateFacts(facts);
    }

    private static Double emDay(Object v) {
        return v instanceof Number n ? n.doubleValue() : null;
    }

    /** The rule evaluation on facts that already hold the module facts. */
    Step evaluateFacts(Map<String, Object> factMap) {
        Facts facts = Facts.of(factMap);
        Map<String, String> results = new LinkedHashMap<>();
        Map<String, Truth> byAction = new LinkedHashMap<>();
        for (RuleSet.NamedRule rule : rules.all()) {
            if (!ACTIONS.contains(rule.action())) {
                continue;
            }
            Truth truth = rules.evaluate(rule.name(), facts);
            results.put(rule.name(), truth.name());
            byAction.put(rule.action(), truth);
        }
        String state = switch (byAction.getOrDefault(STATE_BLOCK, Truth.FALSE)) {
            case TRUE -> "STRESSED";
            case UNKNOWN -> "UNKNOWN";
            case FALSE -> "NORMAL";
        };
        Truth put = byAction.getOrDefault(DIRECTION_PUT, Truth.FALSE);
        Truth call = byAction.getOrDefault(DIRECTION_CALL, Truth.FALSE);
        String side = "NONE";
        if (put != Truth.UNKNOWN && call != Truth.UNKNOWN && (put == Truth.TRUE) != (call == Truth.TRUE)) {
            side = put == Truth.TRUE ? "PUT" : "CALL";
        }
        String risk = null;
        if (!"NONE".equals(side)) {
            risk = switch (byAction.getOrDefault("PUT".equals(side) ? RISK_BLOCK_PUT : RISK_BLOCK_CALL, Truth.FALSE)) {
                case TRUE -> "HIGH";
                case UNKNOWN -> "UNKNOWN";
                case FALSE -> "LOW";
            };
        }
        factMap.put("moduleState", state);
        factMap.put("moduleSide", side);
        factMap.put("moduleRisk", risk);
        return new Step(0, 0, results, List.of(), new Modules(state, side, risk));
    }

    @Override
    public Choice choose(Step step, Map<String, Candidate> candidates) {
        Modules m = (Modules) step.state();
        if (!"NORMAL".equals(m.state())) {
            return new Choice(null, "STRESSED".equals(m.state()) ? "STATE_STRESSED" : "STATE_UNKNOWN");
        }
        if ("NONE".equals(m.side())) {
            return new Choice(null, "NO_DIRECTION");
        }
        if (!"LOW".equals(m.risk())) {
            return new Choice(null, "HIGH".equals(m.risk()) ? "RISK_HIGH" : "RISK_UNKNOWN");
        }
        return new Choice("PUT".equals(m.side()) ? "put" : "call", null);
    }
}
