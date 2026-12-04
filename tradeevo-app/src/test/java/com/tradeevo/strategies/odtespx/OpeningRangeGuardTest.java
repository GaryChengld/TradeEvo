package com.tradeevo.strategies.odtespx;

import static com.tradeevo.strategies.odtespx.OdteFixtures.t;
import static org.assertj.core.api.Assertions.assertThat;

import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import org.junit.jupiter.api.Test;

import com.tradeevo.pricing.SpreadDirection;

/** M014 / E021: the opening-range midpoint guard on v3's final OPEN (remove-only, side-specific, day closes). */
class OpeningRangeGuardTest {

    static final String CALL_RULE = "or-mid-block-call";
    static final String PUT_RULE = "or-mid-block-put";

    static Decision decision(String time, String kind, SpreadDirection side, String callResult, String putResult) {
        Map<String, String> rr = new LinkedHashMap<>();
        if (callResult != null) {
            rr.put(CALL_RULE, callResult);
        }
        if (putResult != null) {
            rr.put(PUT_RULE, putResult);
        }
        StrikeSelector.Candidate c = side == null ? null : side == SpreadDirection.BEAR_CALL
                ? new StrikeSelector.Candidate(side, 6080, 6090, 0.1, 1.0)
                : new StrikeSelector.Candidate(side, 5920, 5910, 0.1, 1.0);
        return new Decision(t(time), kind, side, c, 6, 2, rr, null, List.of("w"), new LinkedHashMap<>(), Map.of(),
                c == null ? Map.of() : Map.of(side == SpreadDirection.BEAR_CALL ? "call" : "put", c),
                Decision.HOLD.equals(kind) ? 0.5 : null, null);
    }

    static OpeningRangeGuard guard() {
        return new OpeningRangeGuard(CALL_RULE, PUT_RULE);
    }

    static Decision open(SpreadDirection side, String callResult, String putResult) {
        return decision("10:00", Decision.OPEN, side, callResult, putResult);
    }

    @Test
    void aCallAboveMidIsBlockedAndTheDayCloses() {
        OpeningRangeGuard g = guard();
        Decision blocked = g.apply(open(SpreadDirection.BEAR_CALL, "TRUE", "FALSE"));
        assertThat(blocked.decision()).isEqualTo(Decision.NO_TRADE);
        assertThat(blocked.reason()).isEqualTo(OpeningRangeGuard.REASON_GUARD);
        assertThat(blocked.side()).isNull();
        assertThat(blocked.candidate()).isNull();
        assertThat(blocked.ruleResults()).containsEntry(CALL_RULE, "TRUE");
        // no replacement: a later OPEN on either side, even one the guard would pass, is refused
        Decision later = g.apply(decision("10:30", Decision.OPEN, SpreadDirection.BULL_PUT, "TRUE", "FALSE"));
        assertThat(later.decision()).isEqualTo(Decision.NO_TRADE);
        assertThat(later.reason()).isEqualTo(OpeningRangeGuard.REASON_CLOSED);
    }

    @Test
    void aPutBelowMidIsBlockedSymmetrically() {
        Decision blocked = guard().apply(open(SpreadDirection.BULL_PUT, "FALSE", "TRUE"));
        assertThat(blocked.decision()).isEqualTo(Decision.NO_TRADE);
        assertThat(blocked.reason()).isEqualTo(OpeningRangeGuard.REASON_GUARD);
    }

    @Test
    void theOtherSidesRuleNeverBlocks() {
        Decision call = open(SpreadDirection.BEAR_CALL, "FALSE", "TRUE"); // call with SPX below Mid
        assertThat(guard().apply(call)).isSameAs(call);
        Decision put = open(SpreadDirection.BULL_PUT, "TRUE", "FALSE"); // put with SPX above Mid
        assertThat(guard().apply(put)).isSameAs(put);
    }

    @Test
    void aTieUnknownOrAbsentResultKeepsV3sDecision() {
        for (SpreadDirection side : SpreadDirection.values()) {
            for (String[] r : new String[][] {{"FALSE", "FALSE"}, {"UNKNOWN", "UNKNOWN"}, {null, null}}) {
                OpeningRangeGuard g = guard();
                Decision d = open(side, r[0], r[1]);
                assertThat(g.apply(d)).as(side + " " + r[0]).isSameAs(d);
                Decision next = decision("10:05", Decision.OPEN, side, "TRUE", "TRUE");
                assertThat(g.apply(next).reason()).as("a kept step does not close the day")
                        .isEqualTo(OpeningRangeGuard.REASON_GUARD);
            }
        }
    }

    @Test
    void onlyOpenDecisionsAreLookedAt() {
        OpeningRangeGuard g = guard();
        g.apply(open(SpreadDirection.BEAR_CALL, "TRUE", "FALSE")); // closes the day
        for (String kind : List.of(Decision.NO_TRADE, Decision.HOLD, "CLOSE")) {
            Decision d = decision("11:00", kind, null, "TRUE", "TRUE");
            assertThat(g.apply(d)).as(kind).isSameAs(d);
        }
        OpeningRangeGuard fresh = guard();
        Decision noTrade = decision("10:00", Decision.NO_TRADE, null, "TRUE", "TRUE");
        assertThat(fresh.apply(noTrade)).isSameAs(noTrade);
        Decision open = open(SpreadDirection.BULL_PUT, "TRUE", "FALSE");
        assertThat(fresh.apply(open)).as("a TRUE without a v3 OPEN does not close the day").isSameAs(open);
    }
}
