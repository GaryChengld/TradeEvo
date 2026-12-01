package com.tradeevo.strategies.odtespx;

import static org.assertj.core.api.Assertions.assertThat;

import java.time.LocalTime;
import java.util.List;
import java.util.Map;

import org.junit.jupiter.api.Test;

import com.tradeevo.pricing.SpreadDirection;
import com.tradeevo.strategies.odtespx.Decision.Confirmation;
import com.tradeevo.strategies.odtespx.StrikeSelector.Candidate;

/** The confirmation state machine fed a sequence of step decisions, independent of the replay loop. */
class EntryConfirmationTest {

    private static final SpreadDirection CALL = SpreadDirection.BEAR_CALL;
    private static final SpreadDirection PUT = SpreadDirection.BULL_PUT;

    private static LocalTime t(String hhmm) {
        return LocalTime.parse(hhmm);
    }

    private static Decision open(String at, SpreadDirection side) {
        Candidate c = new Candidate(side, 6080, 6090, 0.1, 1.0);
        return new Decision(t(at), Decision.OPEN, side, c, 6, 2, Map.of(), null, List.of(), Map.of("spx", 6000.0),
                Map.of(), Map.of("call", c), null, null);
    }

    private static Decision noTrade(String at, String reason) {
        return new Decision(t(at), Decision.NO_TRADE, null, null, 0, 0, Map.of(), reason, List.of(), Map.of(),
                Map.of(), Map.of(), null, null);
    }

    private static void assertConfirmation(Decision d, int count, String direction, String status, String reset) {
        assertThat(d.confirmation()).isEqualTo(new Confirmation(count, 2, direction, status, reset));
    }

    @Test
    void twoEligibleStepsOnTheSameSideConfirmAndOpen() {
        EntryConfirmation c = new EntryConfirmation(2, 5);
        Decision first = c.apply(open("10:00", CALL));
        assertThat(first.decision()).isEqualTo(Decision.NO_TRADE);
        assertThat(first.reason()).isEqualTo("AWAITING_CONFIRMATION");
        assertThat(first.side()).isNull();
        assertThat(first.candidate()).isNull();
        assertThat(first.candidates()).containsKey("call");
        assertConfirmation(first, 1, "BEAR_CALL", "PENDING", null);
        Decision second = c.apply(open("10:05", CALL));
        assertThat(second.decision()).isEqualTo(Decision.OPEN);
        assertThat(second.reason()).isNull();
        assertThat(second.candidate()).isNotNull();
        assertConfirmation(second, 2, "BEAR_CALL", "CONFIRMED", null);
    }

    @Test
    void sideChangeRestartsAtOne() {
        EntryConfirmation c = new EntryConfirmation(2, 5);
        c.apply(open("10:00", CALL));
        Decision flip = c.apply(open("10:05", PUT));
        assertThat(flip.decision()).isEqualTo(Decision.NO_TRADE);
        assertConfirmation(flip, 1, "BULL_PUT", "RESET", "SIDE_CHANGED");
        assertConfirmation(c.apply(open("10:10", PUT)), 2, "BULL_PUT", "CONFIRMED", null);
    }

    @Test
    void ineligibleStepResetsWithItsReasonCode() {
        EntryConfirmation c = new EntryConfirmation(2, 5);
        assertConfirmation(c.apply(noTrade("09:55", "BELOW_THRESHOLD")), 0, null, "NOT_ELIGIBLE", null);
        c.apply(open("10:00", CALL));
        Decision gone = c.apply(noTrade("10:05", "GATE_FAILED: calm"));
        assertThat(gone.decision()).isEqualTo(Decision.NO_TRADE);
        assertThat(gone.reason()).isEqualTo("GATE_FAILED: calm");
        assertConfirmation(gone, 0, null, "RESET", "GATE_FAILED");
        assertConfirmation(c.apply(open("10:10", CALL)), 1, "BEAR_CALL", "PENDING", null);
    }

    @Test
    void gapLargerThanStepResets() {
        EntryConfirmation c = new EntryConfirmation(2, 5);
        c.apply(open("10:00", CALL));
        Decision late = c.apply(open("10:10", CALL)); // 10:05 was never fed
        assertThat(late.decision()).isEqualTo(Decision.NO_TRADE);
        assertConfirmation(late, 1, "BEAR_CALL", "RESET", "GAP");
        assertConfirmation(c.apply(open("10:15", CALL)), 2, "BEAR_CALL", "CONFIRMED", null);
    }

    @Test
    void confirmingStateStartsFromZeroAfterAnOpenAndOnReset() {
        EntryConfirmation c = new EntryConfirmation(2, 5);
        c.apply(open("10:00", CALL));
        assertThat(c.apply(open("10:05", CALL)).decision()).isEqualTo(Decision.OPEN);
        assertConfirmation(c.apply(open("10:10", CALL)), 1, "BEAR_CALL", "PENDING", null); // not 3
        c.reset();
        assertConfirmation(c.apply(open("10:15", CALL)), 1, "BEAR_CALL", "PENDING", null); // a new day
    }

    @Test
    void threeStepsNeedThreeConsecutive() {
        EntryConfirmation c = new EntryConfirmation(3, 5);
        assertThat(c.apply(open("10:00", CALL)).confirmation().confirmationCount()).isEqualTo(1);
        assertThat(c.apply(open("10:05", CALL)).decision()).isEqualTo(Decision.NO_TRADE);
        assertThat(c.apply(open("10:10", CALL)).decision()).isEqualTo(Decision.OPEN);
    }

    @Test
    void preWindowStepCountsButNeverOpens() {
        EntryConfirmation c = new EntryConfirmation(2, 5);
        Decision pre = c.applyPreWindow(open("09:55", CALL));
        assertThat(pre.decision()).isEqualTo(Decision.NO_TRADE);
        assertThat(pre.reason()).isEqualTo("PRE_WINDOW_CONFIRMATION");
        assertConfirmation(pre, 1, "BEAR_CALL", "PENDING", null);
        Decision at = c.apply(open("10:00", CALL));
        assertThat(at.decision()).isEqualTo(Decision.OPEN);
        assertConfirmation(at, 2, "BEAR_CALL", "CONFIRMED", null);
    }

    @Test
    void ineligiblePreWindowStepKeepsItsOwnReason() {
        EntryConfirmation c = new EntryConfirmation(2, 5);
        Decision pre = c.applyPreWindow(noTrade("09:55", "DATA_INSUFFICIENT: spx"));
        assertThat(pre.reason()).isEqualTo("DATA_INSUFFICIENT: spx");
        assertConfirmation(pre, 0, null, "NOT_ELIGIBLE", null);
    }
}
