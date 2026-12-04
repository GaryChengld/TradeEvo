package com.tradeevo.strategies.odtespx;

import static com.tradeevo.strategies.odtespx.EvaluatorEntryTest.CLOSE;
import static com.tradeevo.strategies.odtespx.EvaluatorEntryTest.DELTAS;
import static com.tradeevo.strategies.odtespx.EvaluatorEntryTest.rules;
import static com.tradeevo.strategies.odtespx.OdteFixtures.flatDay;
import static com.tradeevo.strategies.odtespx.OdteFixtures.parse;
import static com.tradeevo.strategies.odtespx.OdteFixtures.t;
import static org.assertj.core.api.Assertions.assertThat;

import java.time.LocalTime;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import org.junit.jupiter.api.Test;

import com.fasterxml.jackson.databind.node.ObjectNode;
import com.tradeevo.pricing.SpreadDirection;
import com.tradeevo.pricing.SpreadPricer;

/** M009 / E019: the per-day expansion gate on v3's final OPEN, in the replay and the real-time path. */
class ExpansionGateTest {

    static final String RULE = "expansion-gate";
    static final String OPENS = "{'points':{'c':6,'p':2}}";

    static Decision decision(String time, String kind, String gate) {
        Map<String, String> rr = new LinkedHashMap<>();
        if (gate != null) {
            rr.put(RULE, gate);
        }
        StrikeSelector.Candidate c = Decision.OPEN.equals(kind)
                ? new StrikeSelector.Candidate(SpreadDirection.BEAR_CALL, 6080, 6090, 0.1, 1.0) : null;
        Map<String, Object> facts = new LinkedHashMap<>(Map.of("rangeEm", 2.0));
        return new Decision(t(time), kind, c == null ? null : c.direction(), c, 6, 2, rr, null, List.of("w"), facts,
                Map.of(), c == null ? Map.of() : Map.of("call", c), Decision.HOLD.equals(kind) ? 0.5 : null, null);
    }

    /** Sets the gate rule's result on a decision; the stub of the plan (TRUE at {@code at}, FALSE elsewhere). */
    static OpenFilter gatingAt(String at) {
        ExpansionGate gate = new ExpansionGate(RULE);
        return d -> {
            Map<String, String> rr = new LinkedHashMap<>(d.ruleResults());
            rr.put(RULE, d.time().equals(t(at)) ? "TRUE" : "FALSE");
            return gate.apply(new Decision(d.time(), d.decision(), d.side(), d.candidate(), d.callScore(),
                    d.putScore(), rr, d.reason(), d.warnings(), d.facts(), d.quality(), d.candidates(),
                    d.markPrice(), d.confirmation()));
        };
    }

    static Evaluator evaluator(OdteSettings s) {
        SpreadPricer pricer = (spx, vix, now, d, shortK, longK) -> 1.00;
        return new Evaluator(rules("", ""), s, new StrikeSelector(s, pricer, DELTAS), pricer);
    }

    @Test
    void aFalseOrUnknownGateReturnsTheOpenUnchanged() {
        for (String g : new String[] {"FALSE", "UNKNOWN", null}) {
            Decision d = decision("10:00", Decision.OPEN, g);
            assertThat(new ExpansionGate(RULE).apply(d)).isSameAs(d);
        }
    }

    @Test
    void aTrueGateCancelsTheOpenAndClosesTheDay() {
        ExpansionGate gate = new ExpansionGate(RULE);
        Decision open = decision("10:00", Decision.OPEN, "TRUE");
        Decision gated = gate.apply(open);
        assertThat(gated.decision()).isEqualTo(Decision.NO_TRADE);
        assertThat(gated.reason()).isEqualTo(ExpansionGate.REASON_GATE);
        assertThat(gated.side()).isNull();
        assertThat(gated.candidate()).isNull();
        assertThat(gated.warnings()).isEmpty();
        assertThat(gated.time()).isEqualTo(open.time());
        assertThat(gated.callScore()).isEqualTo(open.callScore());
        assertThat(gated.putScore()).isEqualTo(open.putScore());
        assertThat(gated.ruleResults()).isEqualTo(open.ruleResults());
        assertThat(gated.facts()).isEqualTo(open.facts());
        assertThat(gated.quality()).isEqualTo(open.quality());
        assertThat(gated.candidates()).isEqualTo(open.candidates());

        Decision later = gate.apply(decision("10:05", Decision.OPEN, "FALSE"));
        assertThat(later.decision()).isEqualTo(Decision.NO_TRADE);
        assertThat(later.reason()).isEqualTo(ExpansionGate.REASON_CLOSED);
    }

    @Test
    void anExpandingStepWithoutAnOpenDoesNotCloseTheDay() {
        ExpansionGate gate = new ExpansionGate(RULE);
        Decision quiet = decision("10:00", Decision.NO_TRADE, "TRUE");
        assertThat(gate.apply(quiet)).isSameAs(quiet);
        Decision open = decision("10:05", Decision.OPEN, "FALSE");
        assertThat(gate.apply(open)).isSameAs(open);
    }

    @Test
    void holdAndCloseAlwaysPassThrough() {
        ExpansionGate gate = new ExpansionGate(RULE);
        gate.apply(decision("10:00", Decision.OPEN, "TRUE"));
        Decision hold = decision("10:10", Decision.HOLD, "TRUE");
        Decision close = decision("10:15", Decision.CLOSE, "TRUE");
        Decision none = decision("10:20", Decision.NO_TRADE, "FALSE");
        assertThat(gate.apply(hold)).isSameAs(hold);
        assertThat(gate.apply(close)).isSameAs(close);
        assertThat(gate.apply(none)).isSameAs(none);
    }

    @Test
    void replayWithAGatedOpenHasNoTradeThatDay() {
        OdteSettings s = OdteFixtures.settings(OPENS);
        DayData day = parse(flatDay());
        DayResult plain = new BacktestReplay(evaluator(s), s, CLOSE).replay(day);
        DayResult gated = new BacktestReplay(evaluator(s), s, CLOSE, () -> gatingAt("10:00")).replay(day);
        assertThat(plain.trades()).hasSize(1);
        assertThat(plain.trades().get(0).entryTime()).isEqualTo(t("10:00"));
        assertThat(gated.trades()).isEmpty();

        int at = -1;
        for (int i = 0; i < plain.trace().size(); i++) {
            if (plain.trace().get(i).time().equals(t("10:00"))) {
                at = i;
            }
        }
        for (int i = 0; i < at; i++) {
            assertThat(gated.trace().get(i)).isEqualTo(plain.trace().get(i));
        }
        Decision g = gated.trace().get(at);
        Decision p = plain.trace().get(at);
        assertThat(g.decision()).isEqualTo(Decision.NO_TRADE);
        assertThat(g.reason()).isEqualTo(ExpansionGate.REASON_GATE);
        assertThat(g.facts()).isEqualTo(p.facts());
        assertThat(g.callScore()).isEqualTo(p.callScore());
        assertThat(g.putScore()).isEqualTo(p.putScore());
        assertThat(g.candidates()).isEqualTo(p.candidates());

        List<Decision> after = gated.trace().subList(at + 1, gated.trace().size());
        assertThat(after).noneMatch(d -> Decision.OPEN.equals(d.decision()));
        assertThat(after).filteredOn(d -> !d.time().isAfter(s.entryEnd()))
                .allMatch(d -> ExpansionGate.REASON_CLOSED.equals(d.reason()));
    }

    @Test
    void realTimeAfterAGatedStepIsClosed() {
        OdteSettings s = OdteFixtures.settings(OPENS);
        Evaluator ev = evaluator(s);
        DayData day = parse(flatDay());
        LocalTime t = t("10:30");
        TradingState flat = OdteSpxCreditSpreadStrategy.stateAt(day, t);
        Decision d = ev.evaluate(MarketView.at(day, t, s, CLOSE), flat);
        assertThat(d.decision()).isEqualTo(Decision.OPEN);
        Decision gated = OdteSpxCreditSpreadStrategy.gateAt(ev, s, day, CLOSE, t, flat, d, gatingAt("10:00"));
        assertThat(gated.decision()).isEqualTo(Decision.NO_TRADE);
        assertThat(gated.reason()).isEqualTo(ExpansionGate.REASON_CLOSED);

        ObjectNode held = flatDay();
        held.withArray("positions").addObject().put("status", "OPEN").put("optionType", "PUT")
                .put("strike", "5940/5950").put("quantityRemaining", 1).put("quantityInitial", 1)
                .put("entryPrice", 1.00).put("entryTime", "2026-04-02T10:25");
        DayData heldDay = parse(held);
        TradingState state = OdteSpxCreditSpreadStrategy.stateAt(heldDay, t);
        assertThat(state.position()).isNotNull();
        Decision hold = ev.evaluate(MarketView.at(heldDay, t, s, CLOSE), state);
        assertThat(OdteSpxCreditSpreadStrategy.gateAt(ev, s, heldDay, CLOSE, t, state, hold, gatingAt("10:00")))
                .isSameAs(hold);
    }
}
