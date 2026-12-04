package com.tradeevo.strategies.odtespx;

import java.util.List;

/**
 * M009 / E019: the volatility-expansion gate on v3's final OPEN. Design:
 * {@code strategies/odte-spx-credit-spread/research/M009-market-behaviour-thesis.md}, section 4.
 * <ul>
 * <li>Only a decision of kind OPEN is looked at; it is already v3's final decision (score, threshold, ties, data,
 * price and credit checks passed).</li>
 * <li>If the gate rule's result at that step is TRUE, the OPEN becomes NO_TRADE ({@link #REASON_GATE}) and the day
 * closes: every later OPEN becomes NO_TRADE ({@link #REASON_CLOSED}).</li>
 * <li>FALSE, UNKNOWN or an absent result leaves the decision unchanged, and so does every other kind of decision.
 * So an expanding step without a v3 OPEN does not close the day, and HOLD and CLOSE always pass.</li>
 * </ul>
 * One instance per day.
 */
final class ExpansionGate implements OpenFilter {

    static final String REASON_GATE = "EXPANSION_GATE";
    static final String REASON_CLOSED = "EXPANSION_DAY_CLOSED";

    private final String ruleName;
    private boolean closed;

    ExpansionGate(String ruleName) {
        this.ruleName = ruleName;
    }

    @Override
    public Decision apply(Decision d) {
        if (!Decision.OPEN.equals(d.decision())) {
            return d;
        }
        if (closed) {
            return noTrade(d, REASON_CLOSED);
        }
        if ("TRUE".equals(d.ruleResults().get(ruleName))) {
            closed = true;
            return noTrade(d, REASON_GATE);
        }
        return d;
    }

    private static Decision noTrade(Decision d, String reason) {
        return new Decision(d.time(), Decision.NO_TRADE, null, null, d.callScore(), d.putScore(), d.ruleResults(),
                reason, List.of(), d.facts(), d.quality(), d.candidates(), d.markPrice(), d.confirmation());
    }
}
