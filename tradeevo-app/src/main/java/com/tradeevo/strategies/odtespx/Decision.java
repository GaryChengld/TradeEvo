package com.tradeevo.strategies.odtespx;

import java.time.LocalTime;
import java.util.List;
import java.util.Map;

import com.fasterxml.jackson.annotation.JsonInclude;
import com.tradeevo.pricing.SpreadDirection;
import com.tradeevo.strategies.odtespx.StrikeSelector.Candidate;

/**
 * The result of evaluating one time T.
 *
 * @param decision   {@link #OPEN}, {@link #NO_TRADE}, {@link #HOLD} or {@link #CLOSE}
 * @param side       the side opened, or held/closed; null otherwise
 * @param candidate  the spread to open; null unless OPEN
 * @param reason     why not OPEN (e.g. {@code BELOW_THRESHOLD}), why HOLD without a check, or the exit reason when
 *                   CLOSE ({@code STOP_LOSS}, {@code TAKE_PROFIT}, {@code TIME}); null when opening
 * @param candidates the call and put candidates found at T, keyed {@code call} / {@code put}
 * @param markPrice  model value of the held spread at T, when it could be priced
 * @param confirmation entry-confirmation state (E009); null, and absent from JSON, unless confirmation is on
 */
record Decision(LocalTime time, String decision, SpreadDirection side, Candidate candidate, int callScore,
        int putScore, Map<String, String> ruleResults, String reason, List<String> warnings,
        Map<String, Object> facts, Map<String, Object> quality, Map<String, Candidate> candidates, Double markPrice,
        @JsonInclude(JsonInclude.Include.NON_NULL) Confirmation confirmation) {

    static final String OPEN = "OPEN";
    static final String NO_TRADE = "NO_TRADE";
    static final String HOLD = "HOLD";
    static final String CLOSE = "CLOSE";

    /** Entry-confirmation state at one step (E009); {@code status} is NOT_ELIGIBLE, PENDING, CONFIRMED or RESET. */
    record Confirmation(int confirmationCount, int requiredConfirmationSteps, String pendingEntryDirection,
            String confirmationStatus, String confirmationResetReason) {
    }

    Decision {
        warnings = List.copyOf(warnings);
    }
}
