package com.tradeevo.strategies.odtespx;

import static com.tradeevo.strategies.odtespx.OdteFixtures.candle;
import static com.tradeevo.strategies.odtespx.OdteFixtures.day;
import static com.tradeevo.strategies.odtespx.OdteFixtures.flatPoints;
import static com.tradeevo.strategies.odtespx.OdteFixtures.parse;
import static com.tradeevo.strategies.odtespx.OdteFixtures.t;
import static org.assertj.core.api.Assertions.assertThat;

import java.nio.file.Path;
import java.time.LocalTime;
import java.util.LinkedHashMap;
import java.util.Map;

import org.junit.jupiter.api.Test;

import com.fasterxml.jackson.databind.node.ObjectNode;
import com.tradeevo.AppTestSupport;
import com.tradeevo.core.rule.RuleFactory;
import com.tradeevo.core.rule.RuleRegistry;
import com.tradeevo.core.rule.RuleSet;
import com.tradeevo.core.rule.types.CoreRuleTypes;
import com.tradeevo.core.strategy.StrategyConfig;
import com.tradeevo.pricing.SpreadDirection;
import com.tradeevo.pricing.SpreadPricer;

/** M008 / E018: the four-module entry decision (spec section 2). */
class ModularEntryTest {

    static final Path E018 = AppTestSupport.STRATEGIES.resolve("odte-spx-credit-spread/experiments/E018");
    static final String SETTINGS = "{'points':{},'entryEnd':'12:00'}";

    static RuleSet rules(String file) throws Exception {
        StrategyConfig c = AppTestSupport.MAPPER.readValue(E018.resolve(file).toFile(), StrategyConfig.class);
        return new RuleFactory(new RuleRegistry(CoreRuleTypes.builtIns())).buildRuleSet(c.rules());
    }

    static ModularEntryPolicy policy() throws Exception {
        return new ModularEntryPolicy(rules("odte-spx-credit-spread-v18.json"));
    }

    static Map<String, Object> facts(Double range, Double move, Double callImp) {
        Map<String, Object> f = new LinkedHashMap<>();
        if (range != null) {
            f.put("rangeEm", range);
        }
        if (move != null) {
            f.put("move30Em", move);
        }
        if (callImp != null) {
            f.put("callImpulseTowardEm", callImp);
            f.put("putImpulseTowardEm", -callImp);
        }
        return f;
    }

    static EntryPolicy.Choice choose(ModularEntryPolicy p, Map<String, Object> f) {
        return p.choose(p.evaluateFacts(f), Map.of());
    }

    @Test
    void aNormalStateWithAnUpMoveAndLowPutRiskChoosesThePut() throws Exception {
        ModularEntryPolicy p = policy();
        Map<String, Object> f = facts(1.0, 0.3, 0.5); // put impulse -0.5
        EntryPolicy.Step step = p.evaluateFacts(f);
        assertThat(p.choose(step, Map.of())).isEqualTo(new EntryPolicy.Choice("put", null));
        assertThat(step.callScore()).isZero();
        assertThat(step.putScore()).isZero();
        assertThat(step.failedGates()).isEmpty();
        assertThat(f).containsEntry("moduleState", "NORMAL").containsEntry("moduleSide", "PUT")
                .containsEntry("moduleRisk", "LOW");
        assertThat(step.ruleResults()).containsEntry("state-stressed", "FALSE").containsEntry("direction-put", "TRUE")
                .containsEntry("direction-call", "FALSE").containsEntry("risk-put-impulse", "FALSE")
                .containsEntry("risk-call-impulse", "FALSE");
        assertThat(choose(p, facts(1.0, -0.3, -0.5))).isEqualTo(new EntryPolicy.Choice("call", null));
    }

    @Test
    void theStateThresholdIsInclusive() throws Exception {
        ModularEntryPolicy p = policy();
        Map<String, Object> f = facts(2.5, 0.3, 0.0);
        assertThat(choose(p, f).reason()).isEqualTo("STATE_STRESSED");
        assertThat(f).containsEntry("moduleState", "STRESSED");
        assertThat(choose(p, facts(2.4999, 0.3, 0.0)).side()).isEqualTo("put");
        Map<String, Object> missing = facts(null, 0.3, 0.0);
        assertThat(choose(p, missing).reason()).isEqualTo("STATE_UNKNOWN");
        assertThat(missing).containsEntry("moduleState", "UNKNOWN");
    }

    @Test
    void aFlatOrMissingMoveGivesNoDirection() throws Exception {
        ModularEntryPolicy p = policy();
        Map<String, Object> flat = facts(1.0, 0.0, 0.0);
        assertThat(choose(p, flat).reason()).isEqualTo("NO_DIRECTION");
        assertThat(flat).containsEntry("moduleSide", "NONE").containsEntry("moduleRisk", null);
        assertThat(choose(p, facts(1.0, null, 0.0)).reason()).isEqualTo("NO_DIRECTION");
    }

    @Test
    void theRiskThresholdIsInclusiveAndOnlyTheProposedSideCounts() throws Exception {
        ModularEntryPolicy p = policy();
        Map<String, Object> high = facts(1.0, 0.3, -1.0); // put impulse +1.0
        assertThat(choose(p, high).reason()).isEqualTo("RISK_HIGH");
        assertThat(high).containsEntry("moduleRisk", "HIGH");
        assertThat(choose(p, facts(1.0, 0.3, -0.9999)).side()).isEqualTo("put");
        assertThat(choose(p, facts(1.0, 0.3, 1.5)).side()).isEqualTo("put"); // a high call impulse does not block a put
        Map<String, Object> missing = facts(1.0, 0.3, null);
        assertThat(choose(p, missing).reason()).isEqualTo("RISK_UNKNOWN");
        assertThat(missing).containsEntry("moduleRisk", "UNKNOWN");
    }

    @Test
    void armsRemoveOrReplaceExactlyTheirModule() throws Exception {
        ModularEntryPolicy a1 = new ModularEntryPolicy(rules("v18-A1.json"));
        assertThat(choose(a1, facts(9.0, 0.3, 0.0)).side()).isEqualTo("put");
        assertThat(choose(a1, facts(null, 0.3, 0.0)).side()).isEqualTo("put");
        ModularEntryPolicy a3 = new ModularEntryPolicy(rules("v18-A3.json"));
        assertThat(choose(a3, facts(1.0, 0.3, 0.0)).side()).isEqualTo("call");
        ModularEntryPolicy a4 = new ModularEntryPolicy(rules("v18-A4.json"));
        assertThat(choose(a4, facts(1.0, 0.3, -5.0)).side()).isEqualTo("put");
        assertThat(choose(a4, facts(1.0, 0.3, null)).side()).isEqualTo("put");
        ModularEntryPolicy a2 = new ModularEntryPolicy(rules("v18-A2.json"));
        Map<String, Object> vwap = facts(1.0, -0.3, 0.0);
        vwap.put("spxVsVwapPct", 0.1);
        assertThat(choose(a2, vwap).side()).isEqualTo("put");
    }

    // ---------------------------------------------------------------- through the Evaluator

    /** SPX rising 0.5 per bar from 09:30, VIX 20, ADD 500. */
    static ObjectNode risingDay() {
        ObjectNode day = day();
        double p = 6000;
        for (LocalTime x = t("09:30"); !x.isAfter(t("16:00")); x = x.plusMinutes(5), p += 0.5) {
            candle(day, x.toString(), p, p + 0.6, p - 0.1, p + 0.5, p);
        }
        flatPoints(day, "09:30", "15:55", 20, 500);
        return day;
    }

    static Evaluator evaluator() throws Exception {
        OdteSettings s = OdteFixtures.settings(SETTINGS);
        SpreadPricer pricer = (spx, vix, now, d, shortK, longK) -> 1.00;
        return new Evaluator(rules("odte-spx-credit-spread-v18.json"), s,
                new StrikeSelector(s, pricer, EvaluatorEntryTest.DELTAS), pricer,
                new ModularEntryPolicy(rules("odte-spx-credit-spread-v18.json")));
    }

    static Decision at(LocalTime time, TradingState state) throws Exception {
        OdteSettings s = OdteFixtures.settings(SETTINGS);
        return evaluator().evaluate(MarketView.at(parse(risingDay()), time, s, EvaluatorEntryTest.CLOSE), state);
    }

    @Test
    void theWindowEndsAtNoonInclusive() throws Exception {
        Decision noon = at(t("12:00"), TradingState.FLAT);
        assertThat(noon.decision()).isEqualTo(Decision.OPEN);
        assertThat(noon.side()).isEqualTo(SpreadDirection.BULL_PUT);
        assertThat(noon.callScore()).isZero();
        assertThat(noon.facts()).containsKeys("rangeEm", "move30Em", "callImpulseTowardEm", "putImpulseTowardEm")
                .containsEntry("moduleState", "NORMAL").containsEntry("moduleSide", "PUT")
                .containsEntry("moduleRisk", "LOW");
        assertThat(at(t("12:05"), TradingState.FLAT).reason()).isEqualTo("OUTSIDE_ENTRY_WINDOW");
    }

    @Test
    void afterAnEntryTheModulesAreTracedButDecideNothing() throws Exception {
        TradingState holding = new TradingState(new TradingState.Position(SpreadDirection.BULL_PUT, 5920, 5910, 1.00,
                t("10:00"), 1), 1);
        Decision d = at(t("11:00"), holding);
        assertThat(d.decision()).isEqualTo(Decision.HOLD);
        assertThat(d.facts()).containsEntry("moduleSide", "PUT");
        assertThat(d.ruleResults()).containsKeys("state-stressed", "direction-put");
    }

    @Test
    void anOffGridTimeHasNoModuleFactsAndDoesNotEnter() throws Exception {
        Decision d = at(LocalTime.of(10, 2, 17), TradingState.FLAT);
        assertThat(d.decision()).isEqualTo(Decision.NO_TRADE);
        assertThat(d.reason()).isEqualTo("STATE_UNKNOWN");
        assertThat(d.facts()).doesNotContainKeys("rangeEm", "move30Em");
    }
}
