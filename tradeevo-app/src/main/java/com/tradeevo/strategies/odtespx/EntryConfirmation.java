package com.tradeevo.strategies.odtespx;

import java.time.Duration;
import java.time.LocalTime;

import com.tradeevo.pricing.SpreadDirection;

/**
 * Entry confirmation (E009): an entry signal must be eligible on {@code requiredSteps} consecutive steps before it
 * opens. Fed one entry-side step decision at a time, in time order, with no reference to the replay loop, so the same
 * class serves the backtest and the real-time evaluation.
 *
 * <p>A step is eligible when the evaluator's entry path returned {@link Decision#OPEN} for it. The count rises when an
 * eligible step has the same side as the previous one and is exactly {@code stepMinutes} later, an eligible step on
 * the other side (or after a gap) restarts it at 1, and any ineligible step resets it to 0. When the count reaches
 * {@code requiredSteps} the OPEN decision passes through (strikes and credit are the current step's own) and the
 * state is cleared. A decision that is not confirmed yet becomes NO_TRADE; every returned decision carries its
 * {@link Decision.Confirmation}. Feed only decisions of a flat position and call {@link #reset()} for a new day.
 */
final class EntryConfirmation {

    static final String AWAITING = "AWAITING_CONFIRMATION";
    static final String PRE_WINDOW = "PRE_WINDOW_CONFIRMATION";
    static final String NOT_ELIGIBLE = "NOT_ELIGIBLE";
    static final String PENDING = "PENDING";
    static final String CONFIRMED = "CONFIRMED";
    static final String RESET = "RESET";
    static final String SIDE_CHANGED = "SIDE_CHANGED";
    static final String GAP = "GAP";

    private final int requiredSteps;
    private final int stepMinutes;
    private int count;
    private SpreadDirection side;
    private LocalTime last;

    EntryConfirmation(int requiredSteps, int stepMinutes) {
        this.requiredSteps = requiredSteps;
        this.stepMinutes = stepMinutes;
    }

    /** Applies the decision of a step inside the entry window. */
    Decision apply(Decision d) {
        return step(d, false);
    }

    /**
     * Applies the decision of the step before the entry window (E009 9a): it may count as a first confirmation but
     * never opens, so an eligible one becomes NO_TRADE with reason {@code PRE_WINDOW_CONFIRMATION}.
     */
    Decision applyPreWindow(Decision d) {
        return step(d, true);
    }

    /** Forgets the count (a new day, or a position that was opened). */
    void reset() {
        count = 0;
        side = null;
        last = null;
    }

    private Decision step(Decision d, boolean preWindow) {
        int before = count;
        if (!Decision.OPEN.equals(d.decision())) {
            reset();
            return before > 0 ? with(d, d.decision(), d.reason(), 0, null, RESET, code(d.reason()))
                    : with(d, d.decision(), d.reason(), 0, null, NOT_ELIGIBLE, null);
        }
        String resetReason = null;
        if (before > 0 && side == d.side() && Duration.between(last, d.time()).toMinutes() == stepMinutes) {
            count = before + 1;
        } else {
            count = 1;
            if (before > 0) {
                resetReason = side == d.side() ? GAP : SIDE_CHANGED;
            }
        }
        side = d.side();
        last = d.time();
        SpreadDirection direction = d.side();
        if (!preWindow && count >= requiredSteps) {
            int reached = count;
            reset();
            return with(d, d.decision(), d.reason(), reached, direction, CONFIRMED, null);
        }
        String status = resetReason != null ? RESET : PENDING;
        return with(d, Decision.NO_TRADE, preWindow ? PRE_WINDOW : AWAITING, count, direction, status, resetReason);
    }

    private Decision with(Decision d, String decision, String reason, int count, SpreadDirection direction,
            String status, String resetReason) {
        boolean held = Decision.OPEN.equals(d.decision()) && !Decision.OPEN.equals(decision); // eligible, not opening
        Decision.Confirmation c = new Decision.Confirmation(count, requiredSteps,
                direction == null ? null : direction.name(), status, resetReason);
        return new Decision(d.time(), decision, held ? null : d.side(), held ? null : d.candidate(), d.callScore(),
                d.putScore(), d.ruleResults(), reason, d.warnings(), d.facts(), d.quality(), d.candidates(),
                d.markPrice(), c);
    }

    private static String code(String reason) {
        if (reason == null) {
            return null;
        }
        int colon = reason.indexOf(':');
        return colon < 0 ? reason : reason.substring(0, colon);
    }

}
