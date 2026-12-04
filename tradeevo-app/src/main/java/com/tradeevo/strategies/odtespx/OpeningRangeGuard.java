package com.tradeevo.strategies.odtespx;

import java.util.List;

import com.tradeevo.pricing.SpreadDirection;

/**
 * M014 / E021: the opening-range midpoint guard on v3's final OPEN. Design:
 * {@code strategies/odte-spx-credit-spread/research/M014-opening-range-structure.md}, sections 3 and 4.
 * <ul>
 * <li>Only a decision of kind OPEN is looked at; it is already v3's final decision.</li>
 * <li>A CALL (bear call) OPEN is cancelled when the call guard rule (SPX above OR Mid) is TRUE; a PUT (bull put) OPEN
 * when the put guard rule (SPX below OR Mid) is TRUE. The OPEN becomes NO_TRADE ({@link #REASON_GUARD}) and the day
 * closes: every later OPEN becomes NO_TRADE ({@link #REASON_CLOSED}), so there is no replacement and no side
 * switch.</li>
 * <li>FALSE (including SPX exactly at Mid), UNKNOWN (opening range unknown, the reason is in the facts) or an absent
 * result leaves the decision unchanged, and so does every other kind of decision.</li>
 * </ul>
 * One instance per day.
 */
final class OpeningRangeGuard implements OpenFilter {

    static final String REASON_GUARD = "OR_MID_GUARD";
    static final String REASON_CLOSED = "OR_MID_DAY_CLOSED";

    private final String callRule;
    private final String putRule;
    private boolean closed;

    OpeningRangeGuard(String callRule, String putRule) {
        this.callRule = callRule;
        this.putRule = putRule;
    }

    @Override
    public Decision apply(Decision d) {
        if (!Decision.OPEN.equals(d.decision())) {
            return d;
        }
        if (closed) {
            return noTrade(d, REASON_CLOSED);
        }
        String rule = d.side() == SpreadDirection.BEAR_CALL ? callRule
                : d.side() == SpreadDirection.BULL_PUT ? putRule : null;
        if (rule != null && "TRUE".equals(d.ruleResults().get(rule))) {
            closed = true;
            return noTrade(d, REASON_GUARD);
        }
        return d;
    }

    private static Decision noTrade(Decision d, String reason) {
        return new Decision(d.time(), Decision.NO_TRADE, null, null, d.callScore(), d.putScore(), d.ruleResults(),
                reason, List.of(), d.facts(), d.quality(), d.candidates(), d.markPrice(), d.confirmation());
    }
}
