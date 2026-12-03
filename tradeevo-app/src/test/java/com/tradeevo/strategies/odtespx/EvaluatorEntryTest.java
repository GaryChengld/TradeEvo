package com.tradeevo.strategies.odtespx;

import static com.tradeevo.AppTestSupport.json;
import static com.tradeevo.strategies.odtespx.OdteFixtures.flatDay;
import static com.tradeevo.strategies.odtespx.OdteFixtures.history;
import static com.tradeevo.strategies.odtespx.OdteFixtures.parse;
import static com.tradeevo.strategies.odtespx.OdteFixtures.point;
import static com.tradeevo.strategies.odtespx.OdteFixtures.t;
import static org.assertj.core.api.Assertions.assertThat;

import java.time.LocalTime;
import java.util.ArrayList;
import java.util.List;

import org.junit.jupiter.api.Test;

import com.fasterxml.jackson.databind.node.ObjectNode;
import com.tradeevo.core.rule.RuleConfig;
import com.tradeevo.core.rule.RuleFactory;
import com.tradeevo.core.rule.RuleRegistry;
import com.tradeevo.core.rule.RuleSet;
import com.tradeevo.core.rule.types.CoreRuleTypes;
import com.tradeevo.pricing.OptionDeltas;
import com.tradeevo.pricing.SpreadDirection;
import com.tradeevo.pricing.SpreadPricer;

class EvaluatorEntryTest {

    static final LocalTime CLOSE = LocalTime.of(16, 0);
    /** |delta| falls linearly with distance and reaches 0.10 at 80 points out of the money. */
    static final OptionDeltas DELTAS = (spx, strike, vix, now, type) -> Math.max(0, 0.5 - Math.abs(strike - spx) / 200);

    static RuleSet rules(String callPoints, String putPoints, RuleConfig... extra) {
        List<RuleConfig> rules = new ArrayList<>();
        rules.add(new RuleConfig("c", "Compare", json("{'field':'vix','operator':'>','value':0}"), "SCORE_CALL"));
        rules.add(new RuleConfig("p", "Compare", json("{'field':'vix','operator':'>','value':0}"), "SCORE_PUT"));
        rules.addAll(List.of(extra));
        return new RuleFactory(new RuleRegistry(CoreRuleTypes.builtIns())).buildRuleSet(rules);
    }

    static Evaluator evaluator(RuleSet rules, String settings, double price) {
        OdteSettings s = OdteFixtures.settings(settings);
        SpreadPricer pricer = (spx, vix, now, d, shortK, longK) -> price;
        return new Evaluator(rules, s, new StrikeSelector(s, pricer, DELTAS), pricer);
    }

    static Decision entry(ObjectNode day, String at, String settings, double price, RuleConfig... extra) {
        OdteSettings s = OdteFixtures.settings(settings);
        return evaluator(rules("", "", extra), settings, price)
                .evaluate(MarketView.at(parse(day), t(at), s, CLOSE), TradingState.FLAT);
    }

    static final String SIX_TWO = "{'points':{'c':6,'p':2}}";

    @Test
    void opensTheSideAboveThreshold() {
        Decision d = entry(flatDay(), "11:30", SIX_TWO, 1.00);
        assertThat(d.decision()).isEqualTo(Decision.OPEN);
        assertThat(d.side()).isEqualTo(SpreadDirection.BEAR_CALL);
        assertThat(d.callScore()).isEqualTo(6);
        assertThat(d.putScore()).isEqualTo(2);
        assertThat(d.reason()).isNull();
        assertThat(d.candidate().shortStrike()).isEqualTo(6080);
        assertThat(d.candidate().longStrike()).isEqualTo(6090);
        assertThat(d.ruleResults()).containsEntry("c", "TRUE").containsEntry("p", "TRUE");
        assertThat(d.facts()).containsEntry("callShortStrike", 6080.0).containsEntry("putShortStrike", 5920.0)
                .containsEntry("callCredit", 1.0).containsEntry("callShortAboveWall", false)
                .containsEntry("putShortBelowWall", false);
        assertThat(d.warnings()).isEmpty();
    }

    @Test
    void wallFactsCompareTheShortStrikeWithTheWall() {
        ObjectNode day = flatDay();
        ((ObjectNode) day.path("market_summary").path("gex_data")).put("call_wall", 6080).put("put_wall", 5925);
        Decision d = entry(day, "11:30", SIX_TWO, 1.00);
        assertThat(d.facts()).containsEntry("callShortAboveWall", true).containsEntry("putShortBelowWall", true);
    }

    @Test
    void tiedScoresDoNotTrade() {
        Decision d = entry(flatDay(), "11:30", "{'points':{'c':6,'p':6}}", 1.00);
        assertThat(d.decision()).isEqualTo(Decision.NO_TRADE);
        assertThat(d.reason()).isEqualTo("TIED_SCORES");
    }

    @Test
    void higherScoreWinsWhenBothPass() {
        Decision d = entry(flatDay(), "11:30", "{'points':{'c':5,'p':7}}", 1.00);
        assertThat(d.side()).isEqualTo(SpreadDirection.BULL_PUT);
        assertThat(d.candidate().longStrike()).isEqualTo(5910);
    }

    @Test
    void belowThresholdDoesNotTrade() {
        assertThat(entry(flatDay(), "11:30", "{'points':{'c':4,'p':4}}", 1.00).reason()).isEqualTo("BELOW_THRESHOLD");
    }

    @Test
    void staleAddBlocksEntryButScoresAreKept() {
        ObjectNode day = flatDay();
        history(day).removeAll();
        point(day, "09:30", 20.0, 500.0);
        for (LocalTime p = t("09:35"); !p.isAfter(t("11:30")); p = p.plusMinutes(5)) {
            point(day, p.toString(), 20.0, p.isAfter(t("11:00")) ? null : 500.0);
        }
        Decision d = entry(day, "11:30", SIX_TWO, 1.00);
        assertThat(d.decision()).isEqualTo(Decision.NO_TRADE);
        assertThat(d.reason()).isEqualTo("DATA_INSUFFICIENT: add=STALE");
        assertThat(d.callScore()).isEqualTo(6);
        assertThat(d.quality()).containsKey("add");
    }

    @Test
    void entryWindowIncludesBothEnds() {
        assertThat(entry(flatDay(), "10:00", SIX_TWO, 1.00).decision()).isEqualTo(Decision.OPEN);
        assertThat(entry(flatDay(), "15:00", SIX_TWO, 1.00).decision()).isEqualTo(Decision.OPEN);
        assertThat(entry(flatDay(), "15:05", SIX_TWO, 1.00).reason()).isEqualTo("OUTSIDE_ENTRY_WINDOW");
        assertThat(entry(flatDay(), "09:55", SIX_TWO, 1.00).reason()).isEqualTo("OUTSIDE_ENTRY_WINDOW");
    }

    @Test
    void maxEntriesReachedStillScores() {
        OdteSettings s = OdteFixtures.settings(SIX_TWO);
        Decision d = evaluator(rules("", ""), SIX_TWO, 1.00)
                .evaluate(MarketView.at(parse(flatDay()), t("11:30"), s, CLOSE), new TradingState(null, 1));
        assertThat(d.reason()).isEqualTo("MAX_ENTRIES_REACHED");
        assertThat(d.callScore()).isEqualTo(6);
    }

    @Test
    void lowCreditWarnsAndOnlyBlocksWhenEnforced() {
        Decision d = entry(flatDay(), "11:30", SIX_TWO, 0.40);
        assertThat(d.decision()).isEqualTo(Decision.OPEN);
        assertThat(d.warnings()).containsExactly("estimated credit 0.40 is below minCredit 0.75");
        Decision enforced = entry(flatDay(), "11:30", "{'points':{'c':6,'p':2},'enforceMinCredit':true}", 0.40);
        assertThat(enforced.reason()).isEqualTo("MIN_CREDIT");
    }

    @Test
    void creditThatSlippageWipesOutIsInvalid() {
        assertThat(entry(flatDay(), "11:30", SIX_TWO, 0.05).reason()).isEqualTo("INVALID_PRICE");
    }

    @Test
    void failedGateBlocksEntry() {
        RuleConfig gate = new RuleConfig("calm", "Compare", json("{'field':'vix','operator':'<','value':10}"), "GATE");
        assertThat(entry(flatDay(), "11:30", SIX_TWO, 1.00, gate).reason()).isEqualTo("GATE_FAILED: calm");
    }

    private static RuleConfig bothRule() {
        return new RuleConfig("g", "Compare", json("{'field':'vix','operator':'>','value':0}"), "SCORE_BOTH");
    }

    @Test
    void zeroWeightRuleIsEvaluatedButEarnsNothing() {
        Decision d = entry(flatDay(), "11:30", "{'points':{'c':5,'p':2,'g':0}}", 1.00, bothRule());
        assertThat(d.decision()).isEqualTo(Decision.OPEN);
        assertThat(d.callScore()).isEqualTo(5);
        assertThat(d.putScore()).isEqualTo(2);
        assertThat(d.ruleResults()).containsEntry("g", "TRUE");
    }

    @Test
    void zeroWeightCanDropAStepBelowThreshold() {
        assertThat(entry(flatDay(), "11:30", "{'points':{'c':4,'p':2,'g':0}}", 1.00, bothRule()).reason())
                .isEqualTo("BELOW_THRESHOLD");
        Decision d = entry(flatDay(), "11:30", "{'points':{'c':4,'p':2,'g':1}}", 1.00, bothRule());
        assertThat(d.decision()).isEqualTo(Decision.OPEN);
        assertThat(d.callScore()).isEqualTo(5);
    }

    @Test
    void unknownRuleIsRecordedAndScoresNothing() {
        ObjectNode day = flatDay();
        history(day).removeAll();
        Decision d = entry(day, "11:30", SIX_TWO, 1.00);
        assertThat(d.ruleResults()).containsEntry("c", "UNKNOWN");
        assertThat(d.callScore()).isZero();
        assertThat(d.reason()).startsWith("DATA_INSUFFICIENT: vix=MISSING");
    }
    /** M008 seam: scores, rule results and gate results are produced at every step, not only on the entry path. */
    @Test
    void holdCloseAndOutOfWindowStepsKeepTheirScoresAndRuleResults() {
        OdteSettings s = OdteFixtures.settings(SIX_TWO);
        Evaluator ev = evaluator(rules("", ""), SIX_TWO, 1.00);
        MarketView v = MarketView.at(parse(flatDay()), t("11:30"), s, CLOSE);
        TradingState holding = new TradingState(new TradingState.Position(SpreadDirection.BEAR_CALL, 6080, 6090, 1.00,
                t("10:00"), 1), 1);
        Decision hold = ev.evaluate(v, holding);
        assertThat(hold.decision()).isEqualTo(Decision.HOLD);
        assertThat(hold.callScore()).isEqualTo(6);
        assertThat(hold.putScore()).isEqualTo(2);
        assertThat(hold.ruleResults()).containsEntry("c", "TRUE").containsEntry("p", "TRUE");
        TradingState losing = new TradingState(new TradingState.Position(SpreadDirection.BEAR_CALL, 6080, 6090, 0.40,
                t("10:00"), 1), 1);
        Decision close = ev.evaluate(v, losing);
        assertThat(close.decision()).isEqualTo(Decision.CLOSE);
        assertThat(close.reason()).isEqualTo("STOP_LOSS");
        assertThat(close.callScore()).isEqualTo(6);
        assertThat(close.ruleResults()).containsEntry("c", "TRUE").containsEntry("p", "TRUE");
        Decision early = ev.evaluate(MarketView.at(parse(flatDay()), t("09:55"), s, CLOSE), TradingState.FLAT);
        assertThat(early.reason()).isEqualTo("OUTSIDE_ENTRY_WINDOW");
        assertThat(early.callScore()).isEqualTo(6);
        assertThat(early.putScore()).isEqualTo(2);
        assertThat(early.ruleResults()).containsEntry("c", "TRUE").containsEntry("p", "TRUE");
    }

    @Test
    void aFailedGateStillComesBeforeTheThresholdAndATieStillDoesNotTrade() {
        RuleConfig gate = new RuleConfig("g", "Compare", json("{'field':'vix','operator':'<','value':0}"), "GATE");
        Decision d = entry(flatDay(), "11:30", SIX_TWO, 1.00, gate);
        assertThat(d.reason()).isEqualTo("GATE_FAILED: g");
        assertThat(d.callScore()).isEqualTo(6);
        assertThat(d.ruleResults()).containsEntry("g", "FALSE");
        assertThat(entry(flatDay(), "11:30", "{'points':{'c':6,'p':6}}", 1.00).reason()).isEqualTo("TIED_SCORES");
    }
}
