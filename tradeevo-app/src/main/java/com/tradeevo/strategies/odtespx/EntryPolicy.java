package com.tradeevo.strategies.odtespx;

import java.util.List;
import java.util.Map;

import com.tradeevo.strategies.odtespx.StrikeSelector.Candidate;

/**
 * How {@link Evaluator} turns the facts at T into an entry side (M008). It is two separate calls:
 * <ul>
 * <li>{@link #evaluate} runs at every step, where v3 has always scored: before the position, window and validity
 * checks. So every decision, including HOLD, CLOSE and out-of-window steps, carries its scores and rule
 * results.</li>
 * <li>{@link #choose} runs only on the entry path, after the evaluator's unchanged checks.</li>
 * </ul>
 */
interface EntryPolicy {

    /**
     * The per-step rule evaluation.
     *
     * @param ruleResults mutable: the evaluator adds the CLOSE rule results to it
     * @param state       policy-specific state for {@link #choose}; null for v3
     */
    record Step(int callScore, int putScore, Map<String, String> ruleResults, List<String> failedGates, Object state) {
    }

    /**
     * The entry choice.
     *
     * @param side   "call" or "put"; null when no side is chosen
     * @param reason the no-trade reason when {@code side} is null; otherwise null
     */
    record Choice(String side, String reason) {
    }

    /** Evaluates the policy's rules at one step. It may add facts. */
    Step evaluate(MarketView view, Map<String, Object> facts);

    /** Chooses the side to open, or says why not. */
    Choice choose(Step step, Map<String, Candidate> candidates);
}
