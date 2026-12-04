package com.tradeevo.strategies.odtespx;

import static com.tradeevo.strategies.odtespx.EvaluatorEntryTest.CLOSE;
import static com.tradeevo.strategies.odtespx.EvaluatorEntryTest.evaluator;
import static com.tradeevo.strategies.odtespx.EvaluatorEntryTest.rules;
import static com.tradeevo.strategies.odtespx.OdteFixtures.candles;
import static com.tradeevo.strategies.odtespx.OdteFixtures.flatDay;
import static com.tradeevo.strategies.odtespx.OdteFixtures.parse;
import static com.tradeevo.strategies.odtespx.OdteFixtures.t;
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;

import com.fasterxml.jackson.databind.node.ObjectNode;
import com.tradeevo.pricing.SpreadDirection;

class EvaluatorExitTest {

    private static final String SETTINGS = "{'points':{'c':6,'p':2}}";
    private static final TradingState HOLDING = new TradingState(
            new TradingState.Position(SpreadDirection.BEAR_CALL, 6080, 6090, 1.00, t("10:00"), 1), 1);

    private static Decision exit(ObjectNode day, String at, double mark) {
        return evaluator(rules("", ""), SETTINGS, mark)
                .evaluate(MarketView.at(parse(day), t(at), OdteFixtures.settings(SETTINGS), CLOSE), HOLDING);
    }

    @Test
    void stopLossAtTwiceTheCredit() {
        assertThat(exit(flatDay(), "12:00", 1.99).decision()).isEqualTo(Decision.HOLD);
        Decision d = exit(flatDay(), "12:00", 2.00);
        assertThat(d.decision()).isEqualTo(Decision.CLOSE);
        assertThat(d.reason()).isEqualTo("STOP_LOSS");
        assertThat(d.markPrice()).isEqualTo(2.00);
        assertThat(d.side()).isEqualTo(SpreadDirection.BEAR_CALL);
    }

    @Test
    void stopAndTakeProfitCompareScenarioMarkWithScenarioFill() {
        String scaled = "{'points':{'c':6,'p':2},'priceScenario':{'entryMultiplier':1,'markMultiplier':1.2}}";
        java.util.function.BiFunction<String, Double, Decision> at = (time, mark) -> evaluator(rules("", ""), scaled, mark)
                .evaluate(MarketView.at(parse(flatDay()), t(time), OdteFixtures.settings(scaled), CLOSE), HOLDING);
        Decision stop = at.apply("12:00", 1.70); // model 1.70 holds; scenario 1.2 x 1.70 = 2.04 >= 2 x 1.00
        assertThat(stop.reason()).isEqualTo("STOP_LOSS");
        assertThat(stop.markPrice()).isCloseTo(2.04, org.assertj.core.api.Assertions.within(1e-12));
        Decision hold = at.apply("12:00", 0.21); // model 0.21 would take profit; scenario 0.252 > 0.25
        assertThat(hold.decision()).isEqualTo(Decision.HOLD);
        assertThat(hold.markPrice()).isCloseTo(0.252, org.assertj.core.api.Assertions.within(1e-12));
        assertThat(at.apply("12:00", 0.20).reason()).isEqualTo("TAKE_PROFIT"); // 0.24 <= 0.25
    }

    @Test
    void takeProfitAtTwentyFivePercentOfCredit() {
        assertThat(exit(flatDay(), "12:00", 0.26).decision()).isEqualTo(Decision.HOLD);
        assertThat(exit(flatDay(), "12:00", 0.25).reason()).isEqualTo("TAKE_PROFIT");
    }

    @Test
    void aRejectedVixWhileHoldingIsNotPricedAndTheEarlierValueIsUsed() {
        // 2026-06-23 10:25: a 154 print stopped out a put. The mark now comes from the last accepted VIX.
        ObjectNode day = flatDay();
        for (com.fasterxml.jackson.databind.JsonNode p : OdteFixtures.history(day)) {
            if (p.get("time").asText().equals("12:00")) {
                ((ObjectNode) p).put("vix", 154.0);
            }
        }
        OdteSettings s = OdteFixtures.settings(SETTINGS);
        com.tradeevo.pricing.SpreadPricer pricer = (spx, vix, now, d, shortK, longK) -> vix > 100 ? 9.0 : 0.80;
        Evaluator e = new Evaluator(rules("", ""), s, new StrikeSelector(s, pricer, EvaluatorEntryTest.DELTAS), pricer);
        MarketView v = MarketView.at(parse(day), t("12:00"), s, CLOSE);
        Decision d = e.evaluate(v, HOLDING);
        assertThat(d.decision()).isEqualTo(Decision.HOLD);
        assertThat(d.markPrice()).isEqualTo(0.80);
        assertThat(v.usingEarlierVix()).isTrue();
        assertThat(d.quality().get("vix").toString()).contains("rejected");
    }

    @Test
    void aRejectedVixLongerThanTheMaxAgeHoldsAsStaleAndSaysSo() {
        ObjectNode day = flatDay();
        for (com.fasterxml.jackson.databind.JsonNode p : OdteFixtures.history(day)) {
            String time = p.get("time").asText();
            if (time.compareTo("11:50") >= 0 && time.compareTo("12:05") <= 0) {
                ((ObjectNode) p).put("vix", 154.0);
            }
        }
        Decision d = exit(day, "12:00", 2.50);
        assertThat(d.decision()).isEqualTo(Decision.HOLD);
        assertThat(d.reason()).isEqualTo("DATA_INSUFFICIENT: vix=STALE");
        assertThat(d.markPrice()).isNull();
    }

    private static Decision exitWith(String at, double mark, String closeCondition) {
        com.tradeevo.core.rule.RuleConfig close = new com.tradeevo.core.rule.RuleConfig("vix-spike", "Compare",
                com.tradeevo.AppTestSupport.json(closeCondition), "CLOSE");
        return evaluator(rules("", "", close), SETTINGS, mark)
                .evaluate(MarketView.at(parse(flatDay()), t(at), OdteFixtures.settings(SETTINGS), CLOSE), HOLDING);
    }

    @Test
    void closeRuleClosesAHeldSpread() {
        Decision d = exitWith("12:00", 0.50, "{'field':'vix','operator':'>','value':10}");
        assertThat(d.decision()).isEqualTo(Decision.CLOSE);
        assertThat(d.reason()).isEqualTo("CLOSE_RULE: vix-spike");
        assertThat(d.markPrice()).isEqualTo(0.50);
        assertThat(d.ruleResults()).containsEntry("vix-spike", "TRUE");
    }

    @Test
    void closeRuleThatDoesNotMatchHolds() {
        assertThat(exitWith("12:00", 0.50, "{'field':'vix','operator':'>','value':50}").decision())
                .isEqualTo(Decision.HOLD);
    }

    @Test
    void stopLossComesBeforeACloseRule() {
        assertThat(exitWith("12:00", 2.00, "{'field':'vix','operator':'>','value':10}").reason())
                .isEqualTo("STOP_LOSS");
    }

    @Test
    void afterExitByEveryExitIsATimeExit() {
        assertThat(exit(flatDay(), "15:45", 2.00).reason()).isEqualTo("STOP_LOSS"); // at exitBy the order holds
        assertThat(exit(flatDay(), "15:50", 2.00).reason()).isEqualTo("TIME");
        assertThat(exit(flatDay(), "15:50", 0.10).reason()).isEqualTo("TIME");
    }

    @Test
    void timeExitAtExitBy() {
        assertThat(exit(flatDay(), "15:45", 0.50).reason()).isEqualTo("TIME");
        assertThat(exit(flatDay(), "15:40", 0.50).decision()).isEqualTo(Decision.HOLD);
    }

    @Test
    void holdsBetweenTheLimits() {
        Decision d = exit(flatDay(), "12:00", 0.50);
        assertThat(d.decision()).isEqualTo(Decision.HOLD);
        assertThat(d.reason()).isNull();
        assertThat(d.markPrice()).isEqualTo(0.50);
        assertThat(d.callScore()).isEqualTo(6); // scores are still recorded while holding
    }

    @Test
    void holdsWithoutACheckWhenSpxIsStale() {
        ObjectNode day = flatDay();
        candles(day).removeIf(c -> c.get("t").asText().compareTo("11:40") > 0);
        Decision d = exit(day, "12:00", 3.00);
        assertThat(d.decision()).isEqualTo(Decision.HOLD);
        assertThat(d.reason()).isEqualTo("DATA_INSUFFICIENT: spx=STALE");
        assertThat(d.markPrice()).isNull();
    }

    @Test
    void holdsWhenThePriceIsInvalid() {
        Decision d = exit(flatDay(), "12:00", Double.NaN);
        assertThat(d.decision()).isEqualTo(Decision.HOLD);
        assertThat(d.reason()).isEqualTo("INVALID_PRICE");
    }

    // ---- X1 (M011 Phase 2): stopTrigger STRIKE_TOUCH -------------------------------------------------------------

    private static final String TOUCH = "{'points':{'c':6,'p':2},'stopTrigger':'STRIKE_TOUCH'}";
    private static final TradingState HOLDING_PUT = new TradingState(
            new TradingState.Position(SpreadDirection.BULL_PUT, 5920, 5910, 1.00, t("10:00"), 1), 1);

    /** Sets one existing bar's high and low (the bar keeps its open and close). */
    static ObjectNode withBar(ObjectNode day, String label, double high, double low) {
        for (com.fasterxml.jackson.databind.JsonNode c : candles(day)) {
            if (c.get("t").asText().equals(label)) {
                ((ObjectNode) c).put("h", high).put("l", low);
                return day;
            }
        }
        throw new IllegalArgumentException("no bar " + label);
    }

    private static Decision touchExit(String settings, ObjectNode day, String at, double mark, TradingState state) {
        return evaluator(rules("", ""), settings, mark)
                .evaluate(MarketView.at(parse(day), t(at), OdteFixtures.settings(settings), CLOSE), state);
    }

    @Test
    void strikeTouchStopsWithoutMarkMultiple() {
        ObjectNode day = withBar(flatDay(), "11:00", 6080, 6000); // call: high reaches the 6080 short strike
        Decision d = touchExit(TOUCH, day, "11:05", 1.10, HOLDING); // the bar labelled 11:00 is complete at 11:05
        assertThat(d.decision()).isEqualTo(Decision.CLOSE);
        assertThat(d.reason()).isEqualTo("STOP_LOSS");
        assertThat(d.markPrice()).isEqualTo(1.10); // exits at the model mark, never at the strike
        assertThat(touchExit(SETTINGS, day, "11:05", 1.10, HOLDING).decision()).isEqualTo(Decision.HOLD); // v3 holds
    }

    @Test
    void touchInUncompletedBarDoesNotStop() {
        ObjectNode day = withBar(flatDay(), "11:00", 6080, 6000);
        assertThat(touchExit(TOUCH, day, "11:00", 1.10, HOLDING).decision()).isEqualTo(Decision.HOLD);
        assertThat(touchExit(TOUCH, day, "11:04", 1.10, HOLDING).decision()).isEqualTo(Decision.HOLD);
    }

    @Test
    void strikeTouchIgnoresMarkStopWithoutTouch() {
        ObjectNode day = withBar(flatDay(), "11:00", 6079.99, 6000);
        Decision d = touchExit(TOUCH, day, "12:00", 2.50, HOLDING); // v3 would stop at 2.50 >= 2 x 1.00
        assertThat(d.decision()).isEqualTo(Decision.HOLD);
        assertThat(touchExit(SETTINGS, day, "12:00", 2.50, HOLDING).reason()).isEqualTo("STOP_LOSS");
    }

    @Test
    void touchBeforeEntryDoesNotStop() {
        ObjectNode day = withBar(flatDay(), "09:55", 6080, 6000); // complete at 10:00, the entry step: before entry
        assertThat(touchExit(TOUCH, day, "12:00", 1.10, HOLDING).decision()).isEqualTo(Decision.HOLD);
        ObjectNode atEntry = withBar(flatDay(), "10:00", 6080, 6000); // the first bar after the entry
        assertThat(touchExit(TOUCH, atEntry, "10:05", 1.10, HOLDING).reason()).isEqualTo("STOP_LOSS");
    }

    @Test
    void putTouchUsesTheLow() {
        assertThat(touchExit(TOUCH, withBar(flatDay(), "11:00", 6000, 5920), "11:05", 1.10, HOLDING_PUT).reason())
                .isEqualTo("STOP_LOSS");
        assertThat(touchExit(TOUCH, withBar(flatDay(), "11:00", 6000, 5920.01), "11:05", 1.10, HOLDING_PUT)
                .decision()).isEqualTo(Decision.HOLD);
        assertThat(touchExit(TOUCH, withBar(flatDay(), "11:00", 6080, 5990), "11:05", 1.10, HOLDING_PUT)
                .decision()).isEqualTo(Decision.HOLD); // a call-side touch does not stop a put
    }

    @Test
    void strikeTouchComesBeforeTakeProfit() {
        // the rule order is unchanged: a stop condition is checked before take-profit at the same evaluation
        Decision d = touchExit(TOUCH, withBar(flatDay(), "11:00", 6080, 6000), "11:05", 0.20, HOLDING);
        assertThat(d.reason()).isEqualTo("STOP_LOSS");
    }

    @Test
    void timeLateStillComesFirst() {
        Decision d = touchExit(TOUCH, withBar(flatDay(), "15:40", 6080, 6000), "15:50", 1.10, HOLDING);
        assertThat(d.reason()).isEqualTo("TIME");
    }

    @Test
    void touchWaitsForTheFirstValidMark() {
        ObjectNode day = withBar(flatDay(), "11:00", 6080, 6000);
        Decision unpriced = touchExit(TOUCH, day, "11:05", Double.NaN, HOLDING);
        assertThat(unpriced.decision()).isEqualTo(Decision.HOLD);
        assertThat(unpriced.reason()).isEqualTo("INVALID_PRICE");
        assertThat(touchExit(TOUCH, day, "11:10", 1.10, HOLDING).reason()).isEqualTo("STOP_LOSS"); // still touched
    }

    @Test
    void invalidBarDoesNotTouch() {
        ObjectNode day = withBar(flatDay(), "11:00", 6080, 6100); // low above high: not a valid bar
        assertThat(touchExit(TOUCH, day, "11:05", 1.10, HOLDING).decision()).isEqualTo(Decision.HOLD);
    }
}
