package com.tradeevo.strategies.odtespx;

import static com.tradeevo.strategies.odtespx.EvaluatorEntryTest.CLOSE;
import static com.tradeevo.strategies.odtespx.EvaluatorEntryTest.DELTAS;
import static com.tradeevo.strategies.odtespx.EvaluatorEntryTest.rules;
import static com.tradeevo.strategies.odtespx.OdteFixtures.candle;
import static com.tradeevo.strategies.odtespx.OdteFixtures.candles;
import static com.tradeevo.strategies.odtespx.OdteFixtures.day;
import static com.tradeevo.strategies.odtespx.OdteFixtures.flatCandles;
import static com.tradeevo.strategies.odtespx.OdteFixtures.flatDay;
import static com.tradeevo.strategies.odtespx.OdteFixtures.flatPoints;
import static com.tradeevo.strategies.odtespx.OdteFixtures.history;
import static com.tradeevo.strategies.odtespx.OdteFixtures.parse;
import static com.tradeevo.strategies.odtespx.OdteFixtures.t;
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.within;

import java.time.LocalTime;
import java.util.function.Function;

import org.junit.jupiter.api.Test;

import com.fasterxml.jackson.databind.node.ObjectNode;
import com.tradeevo.pricing.SpreadDirection;
import com.tradeevo.pricing.SpreadPricer;

class BacktestReplayTest {

    private static final String OPENS = "{'points':{'c':6,'p':2}}";

    private static BacktestReplay replay(String settings, Function<LocalTime, Double> priceAt) {
        OdteSettings s = OdteFixtures.settings(settings);
        SpreadPricer pricer = (spx, vix, now, d, shortK, longK) -> priceAt.apply(now);
        Evaluator evaluator = new Evaluator(rules("", ""), s, new StrikeSelector(s, pricer, DELTAS), pricer);
        return new BacktestReplay(evaluator, s, CLOSE);
    }

    private static Function<LocalTime, Double> oneThenFifthAt(String at) {
        return now -> now.isBefore(t(at)) ? 1.00 : 0.20;
    }

    @Test
    void takeProfitTradeHasExactPnl() {
        DayResult r = replay(OPENS, oneThenFifthAt("10:30")).replay(parse(flatDay()));
        assertThat(r.trades()).hasSize(1);
        Trade trade = r.trades().get(0);
        assertThat(trade.side()).isEqualTo(SpreadDirection.BEAR_CALL);
        assertThat(trade.entryTime()).isEqualTo(t("10:00"));
        assertThat(trade.entryFill()).isCloseTo(0.95, within(1e-12));
        assertThat(trade.exitTime()).isEqualTo(t("10:30"));
        assertThat(trade.exitFill()).isCloseTo(0.25, within(1e-12));
        assertThat(trade.exitReason()).isEqualTo("TAKE_PROFIT");
        assertThat(trade.netPnl()).isCloseTo(70.0, within(1e-9));
        assertThat(trade.mfe()).isCloseTo(75.0, within(1e-9)); // 0.95 - 0.20 at the mark
        assertThat(trade.mae()).isCloseTo(5.0, within(1e-9)); // marks at 1.00 above the 0.95 fill
        assertThat(trade.breached()).isFalse();
        assertThat(trade.holdMinutes()).isEqualTo(30);

        Trade withCommission = replay("{'points':{'c':6,'p':2},'commission':0.65}", oneThenFifthAt("10:30"))
                .replay(parse(flatDay())).trades().get(0);
        assertThat(withCommission.netPnl()).isCloseTo(67.40, within(1e-9));
    }

    @Test
    void serializedTradeCarriesTheHorizonFieldsAtTopLevelAndCountsInCoverage() {
        BacktestReplay r = replay(OPENS, oneThenFifthAt("10:30"));
        Trade trade = r.replay(parse(flatDay())).trades().get(0);
        com.fasterxml.jackson.databind.JsonNode j = ResultJson.trade(trade);
        assertThat(j.has("horizonExpectedBars")).isTrue();
        assertThat(j.has("closeOtm")).isTrue();
        assertThat(j.has("horizon")).isFalse();
        assertThat(j.has("entryFacts")).isTrue();
        assertThat(j.has("entryEmPts")).isTrue();
        com.fasterxml.jackson.databind.JsonNode c = r.coverage().toJson();
        assertThat(c.at("/trades/total").asInt()).isEqualTo(1);
        assertThat(c.at("/facts/vixChange15mPct/actualEntry/total").asInt()).isEqualTo(1);
        assertThat(c.at("/facts/vixChange15mPct/entryWindow/total").asInt()).isEqualTo(61); // 10:00..15:00 every 5 min
        assertThat(c.at("/facts/vixChange15mPct/eligibleEntry/total").asInt()).isEqualTo(1); // only 10:00 is flat
    }

    @Test
    void oneEntryPerDay() {
        DayResult r = replay(OPENS, oneThenFifthAt("10:30")).replay(parse(flatDay()));
        assertThat(r.trades()).hasSize(1);
        assertThat(r.trace()).filteredOn(d -> d.time().isAfter(t("10:30")))
                .allMatch(d -> "MAX_ENTRIES_REACHED".equals(d.reason()) || "OUTSIDE_ENTRY_WINDOW".equals(d.reason()));
        assertThat(r.summary().opened()).isTrue();
    }

    @Test
    void stopLossWhenTheMarkDoubles() {
        Trade trade = replay(OPENS, now -> now.isBefore(t("11:00")) ? 1.00 : 1.90).replay(parse(flatDay())).trades().get(0);
        assertThat(trade.exitReason()).isEqualTo("STOP_LOSS");
        assertThat(trade.exitFill()).isCloseTo(1.95, within(1e-12));
        assertThat(trade.netPnl()).isCloseTo(-100.0, within(1e-9));
    }

    @Test
    void timeExitAtExitBy() {
        Trade trade = replay(OPENS, now -> 1.00).replay(parse(flatDay())).trades().get(0);
        assertThat(trade.exitReason()).isEqualTo("TIME");
        assertThat(trade.exitTime()).isEqualTo(t("15:45"));
        assertThat(trade.lateMinutes()).isZero();
    }

    @Test
    void lateExitIsTimeLateEvenWhenTheMarkCrossesALimit() {
        ObjectNode day = flatDay();
        candles(day).removeIf(c -> c.get("t").asText().equals("15:35") || c.get("t").asText().equals("15:40"));
        Trade stop = replay(OPENS, now -> now.isBefore(t("15:50")) ? 1.00 : 2.50).replay(parse(day)).trades().get(0);
        assertThat(stop.exitReason()).isEqualTo("TIME_LATE");
        assertThat(stop.exitTime()).isEqualTo(t("15:50"));
        assertThat(stop.lateMinutes()).isEqualTo(5);
        assertThat(stop.exitFill()).isCloseTo(2.55, within(1e-12));
        Trade profit = replay(OPENS, now -> now.isBefore(t("15:50")) ? 1.00 : 0.10).replay(parse(day)).trades().get(0);
        assertThat(profit.exitReason()).isEqualTo("TIME_LATE");
        assertThat(profit.lateMinutes()).isEqualTo(5);
    }

    @Test
    @org.junit.jupiter.api.Timeout(10)
    void aStepOfAWholeDayStillEnds() {
        DayResult r = replay("{'points':{'c':6,'p':2},'stepMinutes':1440}", now -> 1.00).replay(parse(flatDay()));
        assertThat(r.trace()).hasSize(1);
    }

    @Test
    void exitByDistanceUsesTheCandleAvailableAtExitBy() {
        ObjectNode day = flatDay();
        for (com.fasterxml.jackson.databind.JsonNode c : candles(day)) {
            if (c.get("t").asText().equals("15:40")) {
                ((ObjectNode) c).put("o", 6050).put("h", 6050).put("l", 6050).put("c", 6050);
            }
        }
        Trade trade = replay(OPENS, oneThenFifthAt("10:30")).replay(parse(day)).trades().get(0);
        assertThat(trade.exitReason()).isEqualTo("TAKE_PROFIT"); // closed at 10:30, long before exitBy
        double em = 6000 * 0.20 * Math.sqrt(360.0 / (252 * 390));
        assertThat(trade.exitByDistanceEm()).isCloseTo(30 / em, within(1e-9)); // 6080 short call vs 6050 at 15:40
    }

    @Test
    void timeLateWhenDataMissingAtExitBy() {
        ObjectNode day = flatDay();
        candles(day).removeIf(c -> c.get("t").asText().equals("15:35") || c.get("t").asText().equals("15:40"));
        Trade trade = replay(OPENS, now -> 1.00).replay(parse(day)).trades().get(0);
        assertThat(trade.exitReason()).isEqualTo("TIME_LATE");
        assertThat(trade.exitTime()).isEqualTo(t("15:50"));
        assertThat(trade.lateMinutes()).isEqualTo(5);
    }

    @Test
    void settledAtCloseWhenNeverPriceableAgain() {
        ObjectNode day = flatDay();
        history(day).removeAll();
        flatPoints(day, "09:30", "12:20", 20, 500);
        candles(day).removeIf(c -> c.get("t").asText().equals("16:00"));
        candle(day, "16:00", 6085, 6085, 6085, 6085, 6000); // settles 5 points through the 6080 short call
        Trade trade = replay("{'points':{'c':6,'p':2},'commission':1}", now -> 1.00).replay(parse(day)).trades().get(0);
        assertThat(trade.exitReason()).isEqualTo("SETTLED_AT_CLOSE");
        assertThat(trade.exitTime()).isEqualTo(t("16:00"));
        assertThat(trade.exitFill()).isEqualTo(5.0);
        assertThat(trade.netPnl()).isCloseTo((0.95 - 5) * 100 - 2, within(1e-9));
        assertThat(trade.breached()).isTrue();
    }

    @Test
    void unresolvedWithoutLaterCandles() {
        ObjectNode day = day();
        flatCandles(day, "09:35", "09:55", 6000);
        flatPoints(day, "09:30", "15:55", 20, 500);
        Trade trade = replay(OPENS, now -> 1.00).replay(parse(day)).trades().get(0);
        assertThat(trade.exitReason()).isEqualTo("UNRESOLVED");
        assertThat(trade.netPnl()).isNull();
        assertThat(trade.exitFill()).isNull();
    }

    @Test
    void dataErrorDaySkipped() {
        ObjectNode day = flatDay();
        candle(day, "16:00", 1, 1, 1, 1, 1);
        DayResult r = replay(OPENS, now -> 1.00).replay(parse(day));
        assertThat(r.trades()).isEmpty();
        assertThat(r.trace()).isEmpty();
        assertThat(r.dataError()).startsWith("candles_5m");
    }

    @Test
    void traceHasOneEntryPerStep() {
        DayResult r = replay("{'points':{'c':1,'p':1}}", now -> 1.00).replay(parse(flatDay()));
        assertThat(r.trace()).hasSize(70);
        assertThat(r.trace().get(0).time()).isEqualTo(t("10:00"));
        assertThat(r.trace().get(69).time()).isEqualTo(t("15:45"));
        assertThat(r.summary().opened()).isFalse();
        assertThat(r.summary().mainReason()).isEqualTo("BELOW_THRESHOLD");
        assertThat(r.summary().maxCallScore()).isEqualTo(1);
        assertThat(r.summary().maxCallAt()).isEqualTo(t("10:00"));
    }

    @Test
    void backtestEqualsRealTimeAtSameT() {
        String settings = "{'points':{'c':1,'p':1}}";
        DayData day = parse(flatDay());
        Decision fromReplay = replay(settings, now -> 1.00).replay(day).trace().get(18);
        OdteSettings s = OdteFixtures.settings(settings);
        SpreadPricer pricer = (spx, vix, now, d, shortK, longK) -> 1.00;
        Decision direct = new Evaluator(rules("", ""), s, new StrikeSelector(s, pricer, DELTAS), pricer)
                .evaluate(MarketView.at(day, t("11:30"), s, CLOSE), TradingState.FLAT);
        assertThat(fromReplay.time()).isEqualTo(t("11:30"));
        assertThat(fromReplay).isEqualTo(direct);
    }

    @Test
    void underlyingMetricsUseCandlesDuringTheTrade() {
        ObjectNode day = flatDay();
        candles(day).removeAll();
        for (LocalTime c = t("09:35"); !c.isAfter(t("16:00")); c = c.plusMinutes(5)) {
            double h = c.equals(t("10:20")) ? 6040 : 6000; // one spike 40 points toward the 6080 short call
            candle(day, c.toString(), 6000, h, 6000, 6000, 6000);
        }
        Trade trade = replay(OPENS, now -> 1.00).replay(parse(day)).trades().get(0);
        double em = 6000 * 0.20 * Math.sqrt(360.0 / (252 * 390));
        assertThat(trade.maxMoveTowardShortEm()).isCloseTo(40 / em, within(1e-9));
        assertThat(trade.exitByDistanceEm()).isCloseTo(80 / em, within(1e-9));
        assertThat(trade.breached()).isFalse();
    }

    @Test
    void horizonSeesABreachAfterTheTradeClosed() {
        ObjectNode day = flatDay();
        for (com.fasterxml.jackson.databind.JsonNode c : candles(day)) {
            if (c.get("t").asText().equals("11:00")) {
                ((ObjectNode) c).put("h", 6085); // above the 6080 short call, after the 10:30 exit
            }
        }
        Trade trade = replay(OPENS, oneThenFifthAt("10:30")).replay(parse(day)).trades().get(0);
        assertThat(trade.exitReason()).isEqualTo("TAKE_PROFIT");
        assertThat(trade.breached()).isFalse();
        assertThat(trade.horizon().horizonBreached()).isTrue();
        assertThat(trade.horizon().horizonMinDistancePts()).isCloseTo(-5, within(1e-9));
    }

    @Test
    void entryFactsExistWithTraceOffAndEqualTheOpenStep() {
        for (String trace : new String[] {"false", "true"}) {
            DayResult r = replay("{'points':{'c':6,'p':2},'trace':" + trace + "}", oneThenFifthAt("10:30"))
                    .replay(parse(flatDay()));
            Trade trade = r.trades().get(0);
            Decision open = r.trace().stream().filter(d -> Decision.OPEN.equals(d.decision())).findFirst()
                    .orElseThrow();
            assertThat(trade.entryFacts()).isEqualTo(open.facts());
            assertThat(trade.entryFacts()).isNotEmpty();
            assertThat(trade.entryFacts().keySet()).noneMatch(k -> k.startsWith("horizon"));
            org.junit.jupiter.api.Assertions.assertThrows(UnsupportedOperationException.class,
                    () -> trade.entryFacts().put("x", 1));
        }
    }

    private static String scenario(double a, double b) {
        return "{'points':{'c':6,'p':2},'priceScenario':{'entryMultiplier':" + a + ",'markMultiplier':" + b + "}}";
    }

    @Test
    void entriesDoNotDependOnTheScenario() {
        Trade base = replay(OPENS, oneThenFifthAt("10:30")).replay(parse(flatDay())).trades().get(0);
        for (double[] ab : new double[][] {{0.6, 1}, {1, 0.6}, {0.8, 0.8}, {1.2, 1.2}}) {
            Trade t = replay(scenario(ab[0], ab[1]), oneThenFifthAt("10:30")).replay(parse(flatDay())).trades().get(0);
            assertThat(t.entryTime()).isEqualTo(base.entryTime());
            assertThat(t.side()).isEqualTo(base.side());
            assertThat(t.shortStrike()).isEqualTo(base.shortStrike());
            assertThat(t.longStrike()).isEqualTo(base.longStrike());
            assertThat(t.entryPrice()).isEqualTo(base.entryPrice());
        }
    }

    @Test
    void entryFillUsesTheScaledCreditAndAbsoluteSlippage() {
        Trade t = replay(scenario(0.6, 1), now -> 1.00).replay(parse(flatDay())).trades().get(0);
        assertThat(t.entryPrice()).isEqualTo(1.00);
        assertThat(t.entryFill()).isCloseTo(0.6 * 1.00 - 0.05, within(1e-12));
    }

    @Test
    void markMultiplierCanChangeTheExit() {
        Function<LocalTime, Double> price = now -> now.isBefore(t("11:00")) ? 1.00 : 1.80;
        Trade plain = replay(scenario(1, 1), price).replay(parse(flatDay())).trades().get(0);
        Trade scaled = replay(scenario(1, 1.2), price).replay(parse(flatDay())).trades().get(0);
        assertThat(plain.exitReason()).isEqualTo("TIME"); // 1.80 < 2 x 0.95
        assertThat(scaled.exitReason()).isEqualTo("STOP_LOSS"); // 1.2 x 1.80 = 2.16 >= 1.90
        assertThat(scaled.exitTime()).isEqualTo(t("11:00"));
        assertThat(scaled.exitFill()).isCloseTo(1.2 * 1.80 + 0.05, within(1e-12));
    }

    @Test
    void identityScenarioEqualsNoScenario() {
        Trade base = replay(OPENS, oneThenFifthAt("10:30")).replay(parse(flatDay())).trades().get(0);
        Trade same = replay(scenario(1, 1), oneThenFifthAt("10:30")).replay(parse(flatDay())).trades().get(0);
        assertThat(same).isEqualTo(base);
    }

    @Test
    void nonPositiveFillFailsWithDetails() {
        DayData day = parse(flatDay());
        org.assertj.core.api.Assertions.assertThatThrownBy(() -> replay(scenario(0.01, 1), now -> 1.00).replay(day))
                .isInstanceOf(IllegalArgumentException.class)
                .hasMessageContaining(day.date().toString())
                .hasMessageContaining("10:00")
                .hasMessageContaining("1.0")
                .hasMessageContaining("0.01")
                .hasMessageContaining(String.valueOf(0.01 - 0.05));
    }

    @Test
    void settlementAtTheCloseIsNotScaled() {
        ObjectNode day = flatDay();
        history(day).removeAll();
        flatPoints(day, "09:30", "12:20", 20, 500);
        candles(day).removeIf(c -> c.get("t").asText().equals("16:00"));
        candle(day, "16:00", 6085, 6085, 6085, 6085, 6000);
        for (double[] ab : new double[][] {{0.6, 0.6}, {1, 1}}) {
            Trade t = replay(scenario(ab[0], ab[1]), now -> 1.00).replay(parse(day)).trades().get(0);
            assertThat(t.exitReason()).isEqualTo("SETTLED_AT_CLOSE");
            assertThat(t.exitFill()).isEqualTo(5.0);
        }
    }

    @Test
    void entryEmPtsEqualsTheEmBehindMaxMoveTowardShort() {
        ObjectNode day = flatDay();
        candles(day).removeAll();
        for (LocalTime c = t("09:35"); !c.isAfter(t("16:00")); c = c.plusMinutes(5)) {
            candle(day, c.toString(), 6000, c.equals(t("10:20")) ? 6040 : 6000, 6000, 6000, 6000);
        }
        Trade trade = replay(OPENS, now -> 1.00).replay(parse(day)).trades().get(0);
        double em = 6000 * 0.20 * Math.sqrt(360.0 / (252 * 390));
        assertThat(trade.entryEmPts()).isCloseTo(em, within(1e-9));
        assertThat(trade.entryEmPts() * trade.maxMoveTowardShortEm()).isCloseTo(40, within(1e-9));
    }

    // ---- E009 entry confirmation -------------------------------------------------------------------------

    private static final String CONFIRM2 = "{'points':{'c':2,'addCall':4,'addPut':6},'entryConfirmationSteps':2}";
    private static final String CONFIRM2_PRE = "{'points':{'c':2,'addCall':4,'addPut':6},'entryConfirmationSteps':2,"
            + "'entryConfirmationPreWindow':true}";

    /**
     * Rules that make the side and eligibility depend on ADD: below 550 call scores 6, from 650 put scores 6, between
     * them nothing passes (BELOW_THRESHOLD), and from 800 the gate fails.
     */
    private static com.tradeevo.core.rule.RuleSet addRules() {
        return rules("", "",
                new com.tradeevo.core.rule.RuleConfig("addCall", "Compare",
                        com.tradeevo.AppTestSupport.json("{'field':'add','operator':'<','value':550}"), "SCORE_CALL"),
                new com.tradeevo.core.rule.RuleConfig("addPut", "Compare",
                        com.tradeevo.AppTestSupport.json("{'field':'add','operator':'>=','value':650}"), "SCORE_PUT"),
                new com.tradeevo.core.rule.RuleConfig("calm", "Compare",
                        com.tradeevo.AppTestSupport.json("{'field':'add','operator':'<','value':800}"), "GATE"));
    }

    private static final int LOW_ADD = 600;
    private static final int PUT_ADD = 700;
    private static final int GATED_ADD = 900;

    private static BacktestReplay confirmReplay(String settings, Function<LocalTime, Double> priceAt) {
        OdteSettings s = OdteFixtures.settings(settings);
        SpreadPricer pricer = (spx, vix, now, d, shortK, longK) -> priceAt.apply(now);
        Evaluator evaluator = new Evaluator(addRules(), s, new StrikeSelector(s, pricer, DELTAS), pricer);
        return new BacktestReplay(evaluator, s, CLOSE);
    }

    private static DayResult confirmDay(String settings, ObjectNode day) {
        return confirmReplay(settings, now -> 1.00).replay(parse(day));
    }

    /** Sets ADD at each listed time ("10:05", 700); every other point keeps ADD 500 (a call signal). */
    private static ObjectNode withAdd(Object... timeAndValue) {
        ObjectNode day = flatDay();
        for (int i = 0; i < timeAndValue.length; i += 2) {
            String at = (String) timeAndValue[i];
            for (com.fasterxml.jackson.databind.JsonNode p : history(day)) {
                if (p.get("time").asText().equals(at)) {
                    ((ObjectNode) p).put("add", ((Number) timeAndValue[i + 1]).doubleValue());
                }
            }
        }
        return day;
    }

    private static Decision at(DayResult r, String time) {
        return r.trace().stream().filter(d -> d.time().equals(t(time))).findFirst().orElseThrow();
    }

    private static void assertConfirmation(Decision d, int count, String direction, String status, String reset) {
        assertThat(d.confirmation()).isEqualTo(new Decision.Confirmation(count, 2, direction, status, reset));
    }

    @Test
    void defaultReplayEqualsVersion3() {
        Function<LocalTime, Double> price = oneThenFifthAt("10:30");
        ObjectNode[] days = {flatDay(), withAdd("10:00", PUT_ADD, "11:00", LOW_ADD), withAdd("10:00", GATED_ADD)};
        for (ObjectNode day : days) {
            DayResult plain = confirmReplay("{'points':{'c':2,'addCall':4,'addPut':6}}", price).replay(parse(day));
            DayResult explicit = confirmReplay("{'points':{'c':2,'addCall':4,'addPut':6},'entryConfirmationSteps':1}",
                    price).replay(parse(day));
            assertThat(explicit.trace()).isEqualTo(plain.trace());
            assertThat(explicit.trades()).isEqualTo(plain.trades());
            assertThat(explicit.summary()).isEqualTo(plain.summary());
            assertThat(plain.trace().get(0).time()).isEqualTo(t("10:00"));
            assertThat(plain.trace()).hasSize(70);
            assertThat(plain.trace()).allMatch(d -> d.confirmation() == null);
            assertThat(plain.trace()).allMatch(d -> !"AWAITING_CONFIRMATION".equals(d.reason()));
            for (Decision d : plain.trace()) {
                assertThat(ResultJson.trace(d, OdteFixtures.DATE).has("confirmation")).isFalse();
            }
        }
    }

    @Test
    void twoCallStepsConfirm() {
        DayResult r = confirmDay(CONFIRM2, withAdd());
        Decision first = at(r, "10:00");
        assertThat(first.decision()).isEqualTo(Decision.NO_TRADE);
        assertThat(first.reason()).isEqualTo("AWAITING_CONFIRMATION");
        assertThat(first.facts()).containsKey("callCredit");
        assertThat(first.candidates()).containsKey("call");
        assertConfirmation(first, 1, "BEAR_CALL", "PENDING", null);
        Decision second = at(r, "10:05");
        assertThat(second.decision()).isEqualTo(Decision.OPEN);
        assertConfirmation(second, 2, "BEAR_CALL", "CONFIRMED", null);
        assertThat(r.trades()).hasSize(1);
        assertThat(r.trades().get(0).side()).isEqualTo(SpreadDirection.BEAR_CALL);
        assertThat(r.trades().get(0).entryTime()).isEqualTo(t("10:05"));
    }

    @Test
    void twoPutStepsConfirm() {
        ObjectNode day = flatDay();
        for (com.fasterxml.jackson.databind.JsonNode p : history(day)) {
            ((ObjectNode) p).put("add", PUT_ADD);
        }
        DayResult r = confirmDay(CONFIRM2, day);
        assertConfirmation(at(r, "10:00"), 1, "BULL_PUT", "PENDING", null);
        assertConfirmation(at(r, "10:05"), 2, "BULL_PUT", "CONFIRMED", null);
        assertThat(r.trades()).hasSize(1);
        assertThat(r.trades().get(0).side()).isEqualTo(SpreadDirection.BULL_PUT);
        assertThat(r.trades().get(0).entryTime()).isEqualTo(t("10:05"));
    }

    @Test
    void sideReversalRestarts() {
        DayResult r = confirmDay(CONFIRM2, withAdd("10:05", PUT_ADD, "10:10", PUT_ADD, "10:15", PUT_ADD));
        assertConfirmation(at(r, "10:00"), 1, "BEAR_CALL", "PENDING", null);
        Decision flip = at(r, "10:05");
        assertThat(flip.decision()).isEqualTo(Decision.NO_TRADE);
        assertThat(flip.reason()).isEqualTo("AWAITING_CONFIRMATION");
        assertConfirmation(flip, 1, "BULL_PUT", "RESET", "SIDE_CHANGED");
        assertConfirmation(at(r, "10:10"), 2, "BULL_PUT", "CONFIRMED", null);
        assertThat(r.trades()).hasSize(1);
        assertThat(r.trades().get(0).entryTime()).isEqualTo(t("10:10"));
    }

    @Test
    void belowThresholdResets() {
        DayResult r = confirmDay(CONFIRM2, withAdd("10:05", LOW_ADD));
        assertThat(at(r, "10:05").reason()).isEqualTo("BELOW_THRESHOLD");
        assertConfirmation(at(r, "10:05"), 0, null, "RESET", "BELOW_THRESHOLD");
        assertConfirmation(at(r, "10:10"), 1, "BEAR_CALL", "PENDING", null);
        assertThat(r.trades().get(0).entryTime()).isEqualTo(t("10:15"));
    }

    @Test
    void gateFailureResetsAndNotEligibleBeforeAnyCount() {
        DayResult r = confirmDay(CONFIRM2, withAdd("10:00", LOW_ADD, "10:05", GATED_ADD));
        assertConfirmation(at(r, "10:00"), 0, null, "NOT_ELIGIBLE", null);
        assertThat(at(r, "10:05").reason()).startsWith("GATE_FAILED");
        assertConfirmation(at(r, "10:05"), 0, null, "NOT_ELIGIBLE", null); // count was already 0
        assertConfirmation(at(r, "10:10"), 1, "BEAR_CALL", "PENDING", null);
        DayResult gated = confirmDay(CONFIRM2, withAdd("10:05", GATED_ADD));
        assertConfirmation(at(gated, "10:05"), 0, null, "RESET", "GATE_FAILED");
    }

    @Test
    void staleOrMissingDataResets() {
        ObjectNode day = withAdd();
        history(day).removeIf(p -> p.get("time").asText().compareTo("09:55") >= 0
                && p.get("time").asText().compareTo("10:20") <= 0); // ADD and VIX go stale after 10:00
        DayResult r = confirmDay(CONFIRM2, day);
        Decision stale = r.trace().stream()
                .filter(d -> d.reason() != null && d.reason().startsWith("DATA_INSUFFICIENT")).findFirst()
                .orElseThrow();
        assertThat(stale.confirmation().confirmationStatus()).isEqualTo("RESET");
        assertThat(stale.confirmation().confirmationResetReason()).isEqualTo("DATA_INSUFFICIENT");
        assertThat(stale.confirmation().confirmationCount()).isZero();
        Decision back = r.trace().stream()
                .filter(d -> d.time().isAfter(stale.time()) && "AWAITING_CONFIRMATION".equals(d.reason())).findFirst()
                .orElseThrow();
        assertConfirmation(back, 1, "BEAR_CALL", "PENDING", null); // a fresh first confirmation
    }

    @Test
    void invalidPriceResets() {
        DayResult r = confirmReplay(CONFIRM2, now -> now.equals(t("10:05")) ? 0.04 : 1.00).replay(parse(withAdd()));
        assertThat(at(r, "10:05").reason()).isEqualTo("INVALID_PRICE");
        assertConfirmation(at(r, "10:05"), 0, null, "RESET", "INVALID_PRICE");
        assertThat(r.trades().get(0).entryTime()).isEqualTo(t("10:15"));
    }

    @Test
    void endOfWindowStopsConfirmation() {
        DayResult r = confirmDay("{'points':{'c':2,'addCall':4,'addPut':6},'entryConfirmationSteps':2,"
                + "'entryEnd':'10:00'}", withAdd());
        assertThat(r.trades()).isEmpty();
        assertConfirmation(at(r, "10:00"), 1, "BEAR_CALL", "PENDING", null);
        assertThat(at(r, "10:05").reason()).isEqualTo("OUTSIDE_ENTRY_WINDOW");
        assertConfirmation(at(r, "10:05"), 0, null, "RESET", "OUTSIDE_ENTRY_WINDOW");
    }

    @Test
    void dailyLimitResets() {
        Function<LocalTime, Double> price = now -> now.isBefore(t("10:30")) ? 1.00 : 0.20;
        DayResult one = confirmReplay(CONFIRM2, price).replay(parse(withAdd()));
        assertThat(one.trades()).hasSize(1);
        assertThat(at(one, "10:30").decision()).isEqualTo(Decision.CLOSE);
        assertThat(at(one, "10:30").confirmation()).isNull(); // exits are unchanged
        assertThat(at(one, "10:10").confirmation()).isNull(); // while a position is held
        assertThat(at(one, "10:35").reason()).isEqualTo("MAX_ENTRIES_REACHED");
        assertConfirmation(at(one, "10:35"), 0, null, "NOT_ELIGIBLE", null);

        DayResult two = confirmReplay("{'points':{'c':2,'addCall':4,'addPut':6},'entryConfirmationSteps':2,"
                + "'maxEntriesPerDay':2}", price).replay(parse(withAdd()));
        assertConfirmation(at(two, "10:35"), 1, "BEAR_CALL", "PENDING", null); // counted from zero after the close
        assertConfirmation(at(two, "10:40"), 2, "BEAR_CALL", "CONFIRMED", null);
        assertThat(two.trades()).hasSize(2);
        assertThat(two.trades().get(1).entryTime()).isEqualTo(t("10:40"));
    }

    @Test
    void newDayResets() {
        BacktestReplay replay = confirmReplay(CONFIRM2, now -> 1.00);
        DayResult a = replay.replay(parse(withAdd()));
        DayResult b = replay.replay(parse(withAdd()));
        assertThat(b.trace()).isEqualTo(a.trace());
        assertConfirmation(at(b, "10:00"), 1, "BEAR_CALL", "PENDING", null);
        assertThat(b.trades().get(0).entryTime()).isEqualTo(t("10:05"));
    }

    @Test
    void strikesFromConfirmedStep() {
        ObjectNode day = withAdd();
        for (com.fasterxml.jackson.databind.JsonNode c : candles(day)) {
            if (c.get("t").asText().equals("10:00")) { // visible from 10:05, not at 10:00
                ((ObjectNode) c).put("o", 6020).put("h", 6020).put("l", 6020).put("c", 6020).put("vwap", 6020);
            }
        }
        OdteSettings s = OdteFixtures.settings(CONFIRM2);
        SpreadPricer pricer = (spx, vix, now, d, shortK, longK) -> 1.00;
        Evaluator evaluator = new Evaluator(addRules(), s, new StrikeSelector(s, pricer, DELTAS), pricer);
        Decision fresh = evaluator.evaluate(MarketView.at(parse(day), t("10:05"), s, CLOSE), TradingState.FLAT);
        DayResult r = new BacktestReplay(evaluator, s, CLOSE).replay(parse(day));
        Trade trade = r.trades().get(0);
        assertThat(trade.entryTime()).isEqualTo(t("10:05"));
        assertThat(trade.shortStrike()).isEqualTo(fresh.candidate().shortStrike());
        assertThat(trade.longStrike()).isEqualTo(fresh.candidate().longStrike());
        assertThat(trade.entryPrice()).isEqualTo(fresh.candidate().price());
        assertThat(at(r, "10:00").candidates().get("call").shortStrike()).isNotEqualTo(trade.shortStrike());
    }

    @Test
    void preWindowStepNeverOpens() {
        DayResult r = confirmDay(CONFIRM2_PRE, withAdd());
        assertThat(r.trace().get(0).time()).isEqualTo(t("09:55"));
        Decision pre = at(r, "09:55");
        assertThat(pre.decision()).isEqualTo(Decision.NO_TRADE);
        assertThat(pre.reason()).isEqualTo("PRE_WINDOW_CONFIRMATION");
        assertConfirmation(pre, 1, "BEAR_CALL", "PENDING", null);
        assertConfirmation(at(r, "10:00"), 2, "BEAR_CALL", "CONFIRMED", null);
        assertThat(r.trades()).hasSize(1);
        assertThat(r.trades().get(0).entryTime()).isEqualTo(t("10:00"));

        DayResult alone = confirmDay(CONFIRM2_PRE, withAdd("10:00", LOW_ADD));
        assertThat(at(alone, "09:55").decision()).isEqualTo(Decision.NO_TRADE);
        assertThat(at(alone, "10:00").reason()).isEqualTo("BELOW_THRESHOLD");
        assertConfirmation(at(alone, "10:00"), 0, null, "RESET", "BELOW_THRESHOLD");
        assertThat(alone.trades().stream().map(Trade::entryTime)).doesNotContain(t("09:55"));

        DayResult neverEligible = confirmDay(CONFIRM2_PRE, allAdd(LOW_ADD));
        assertThat(neverEligible.trades()).isEmpty();

        DayResult ineligiblePre = confirmDay(CONFIRM2_PRE, withAdd("09:55", LOW_ADD));
        assertThat(at(ineligiblePre, "09:55").reason()).isEqualTo("BELOW_THRESHOLD");
        assertConfirmation(at(ineligiblePre, "10:00"), 1, "BEAR_CALL", "PENDING", null);
        assertThat(ineligiblePre.trades().get(0).entryTime()).isEqualTo(t("10:05"));
    }

    private static ObjectNode allAdd(int value) {
        ObjectNode day = flatDay();
        for (com.fasterxml.jackson.databind.JsonNode p : history(day)) {
            ((ObjectNode) p).put("add", value);
        }
        return day;
    }

    @Test
    void nineBCannotUsePreWindow() {
        DayResult r = confirmDay(CONFIRM2, withAdd());
        assertThat(r.trace().get(0).time()).isEqualTo(t("10:00"));
        assertThat(r.trace()).hasSize(70);
        assertConfirmation(at(r, "10:00"), 1, "BEAR_CALL", "PENDING", null);
        assertThat(r.trades().get(0).entryTime()).isEqualTo(t("10:05"));
    }

    @Test
    void nineANineBAgreeAfterTen() {
        // the pre-window step is not eligible, or the count is gone at 10:00: both see the same state from 10:00
        ObjectNode[] days = {withAdd("09:55", LOW_ADD), withAdd("09:55", LOW_ADD, "10:05", LOW_ADD),
                withAdd("09:55", PUT_ADD, "10:05", LOW_ADD, "10:20", PUT_ADD), withAdd("10:00", LOW_ADD),
                withAdd("10:00", PUT_ADD, "10:05", PUT_ADD)};
        for (ObjectNode day : days) {
            DayResult a = confirmDay(CONFIRM2_PRE, day);
            DayResult b = confirmDay(CONFIRM2, day);
            assertThat(a.trace().stream().filter(d -> !d.time().isBefore(t("10:00"))).map(BacktestReplayTest::bare).toList())
                    .isEqualTo(b.trace().stream().map(BacktestReplayTest::bare).toList());
            assertThat(a.trades()).isEqualTo(b.trades());
        }
    }

    /** The decision without its confirmation metadata: only the metadata may differ between 9a and 9b. */
    private static Decision bare(Decision d) {
        return new Decision(d.time(), d.decision(), d.side(), d.candidate(), d.callScore(), d.putScore(), d.ruleResults(),
                d.reason(), d.warnings(), d.facts(), d.quality(), d.candidates(), d.markPrice(), null);
    }

    @Test
    void noLookAhead() {
        ObjectNode full = withAdd("10:25", LOW_ADD, "10:30", PUT_ADD, "10:35", PUT_ADD);
        ObjectNode cut = full.deepCopy();
        candles(cut).removeIf(c -> c.get("t").asText().compareTo("10:30") > 0);
        history(cut).removeIf(p -> p.get("time").asText().compareTo("10:35") > 0);
        for (String settings : new String[] {CONFIRM2, CONFIRM2_PRE}) {
            DayResult a = confirmDay(settings, full);
            DayResult b = confirmDay(settings, cut);
            for (Decision d : a.trace()) {
                if (!d.time().isAfter(t("10:35"))) {
                    assertThat(at(b, d.time().toString())).isEqualTo(d);
                }
            }
        }
    }

    @Test
    void traceRecordsConfirmation() {
        DayResult r = confirmDay(CONFIRM2, withAdd("10:00", LOW_ADD, "10:10", LOW_ADD));
        com.fasterxml.jackson.databind.JsonNode none = ResultJson.trace(at(r, "10:00"), OdteFixtures.DATE)
                .path("confirmation");
        assertThat(none.path("confirmationStatus").asText()).isEqualTo("NOT_ELIGIBLE");
        assertThat(none.path("confirmationCount").asInt()).isZero();
        assertThat(none.path("requiredConfirmationSteps").asInt()).isEqualTo(2);
        com.fasterxml.jackson.databind.JsonNode pending = ResultJson.trace(at(r, "10:05"), OdteFixtures.DATE)
                .path("confirmation");
        assertThat(pending.path("confirmationStatus").asText()).isEqualTo("PENDING");
        assertThat(pending.path("confirmationCount").asInt()).isEqualTo(1);
        assertThat(pending.path("pendingEntryDirection").asText()).isEqualTo("BEAR_CALL");
        com.fasterxml.jackson.databind.JsonNode reset = ResultJson.trace(at(r, "10:10"), OdteFixtures.DATE)
                .path("confirmation");
        assertThat(reset.path("confirmationStatus").asText()).isEqualTo("RESET");
        assertThat(reset.path("confirmationResetReason").asText()).isEqualTo("BELOW_THRESHOLD");
        DayResult done = confirmDay(CONFIRM2, withAdd());
        com.fasterxml.jackson.databind.JsonNode confirmed = ResultJson.trace(at(done, "10:05"), OdteFixtures.DATE)
                .path("confirmation");
        assertThat(confirmed.path("confirmationStatus").asText()).isEqualTo("CONFIRMED");
        assertThat(confirmed.path("confirmationCount").asInt()).isEqualTo(2);
    }

    @Test
    void coverageExcludesPreWindowStep() {
        for (String settings : new String[] {CONFIRM2, CONFIRM2_PRE}) {
            BacktestReplay r = confirmReplay(settings, now -> 1.00);
            r.replay(parse(withAdd()));
            assertThat(r.coverage().toJson().at("/facts/vixChange15mPct/entryWindow/total").asInt()).isEqualTo(61);
        }
        BacktestReplay pre = confirmReplay(CONFIRM2_PRE, now -> 1.00);
        pre.replay(parse(withAdd()));
        // 9a opens at 10:00: the only flat window step is 10:00, and the pre-window step is not counted
        assertThat(pre.coverage().toJson().at("/facts/vixChange15mPct/eligibleEntry/total").asInt()).isEqualTo(1);
        assertThat(pre.coverage().toJson().at("/facts/vixChange15mPct/actualEntry/total").asInt()).isEqualTo(1);
    }

    // ---- X1 (M011 Phase 2): stopTrigger STRIKE_TOUCH in the replay ---------------------------------------------

    private static final String TOUCH = "{'points':{'c':6,'p':2},'stopTrigger':'STRIKE_TOUCH'}";

    private static String touchScenario(double a, double b) {
        return "{'points':{'c':6,'p':2},'stopTrigger':'STRIKE_TOUCH','priceScenario':{'entryMultiplier':" + a
                + ",'markMultiplier':" + b + "}}";
    }

    /** A flat day whose bar labelled {@code label} reaches {@code strike} from below (a call-side touch). */
    private static com.fasterxml.jackson.databind.node.ObjectNode touchedAt(String label, double strike) {
        return EvaluatorExitTest.withBar(flatDay(), label, strike, 6000);
    }

    @Test
    void strikeTouchStopsAtTheModelMarkPlusSlippage() {
        Trade base = replay(OPENS, now -> 1.00).replay(parse(flatDay())).trades().get(0);
        Trade x1 = replay(TOUCH, now -> 1.00).replay(parse(touchedAt("11:00", base.shortStrike()))).trades().get(0);
        assertThat(x1.entryTime()).isEqualTo(base.entryTime());
        assertThat(x1.side()).isEqualTo(base.side());
        assertThat(x1.shortStrike()).isEqualTo(base.shortStrike());
        assertThat(x1.entryFill()).isEqualTo(base.entryFill());
        assertThat(x1.exitReason()).isEqualTo("STOP_LOSS");
        assertThat(x1.exitTime()).isEqualTo(t("11:05")); // the first step at which the 11:00 bar is complete
        assertThat(x1.exitFill()).isCloseTo(1.05, within(1e-12)); // the mark at 11:05 plus slippage
        assertThat(x1.netPnl()).isCloseTo(-10.0, within(1e-9));
    }

    @Test
    void strikeTouchIgnoresTheMarkStopInTheReplay() {
        java.util.function.Function<LocalTime, Double> doubles = now -> now.isBefore(t("11:00")) ? 1.00 : 2.50;
        assertThat(replay(OPENS, doubles).replay(parse(flatDay())).trades().get(0).exitReason()).isEqualTo("STOP_LOSS");
        Trade x1 = replay(TOUCH, doubles).replay(parse(flatDay())).trades().get(0);
        assertThat(x1.exitReason()).isEqualTo("TIME");
    }

    @Test
    void crossScenarioTakeProfitThenTouch() {
        // Same day, two cells. The mark falls to 0.35 at 10:30. Cell 1.0-0.6 takes profit there (0.6 x 0.35 = 0.21
        // <= 0.25 x 0.95); cell 1-1 does not (0.35 > 0.2375), stays open and is stopped by the 11:00 bar's touch.
        java.util.function.Function<LocalTime, Double> price = now -> now.isBefore(t("10:30")) ? 1.00 : 0.35;
        Trade base = replay(OPENS, price).replay(parse(flatDay())).trades().get(0);
        com.fasterxml.jackson.databind.node.ObjectNode day = touchedAt("11:00", base.shortStrike());
        Trade tp = replay(touchScenario(1.0, 0.6), price).replay(parse(day)).trades().get(0);
        Trade stopped = replay(touchScenario(1.0, 1.0), price).replay(parse(day)).trades().get(0);
        assertThat(tp.entryTime()).isEqualTo(stopped.entryTime());
        assertThat(tp.shortStrike()).isEqualTo(stopped.shortStrike());
        assertThat(tp.exitReason()).isEqualTo("TAKE_PROFIT");
        assertThat(tp.exitTime()).isEqualTo(t("10:30"));
        assertThat(stopped.exitReason()).isEqualTo("STOP_LOSS");
        assertThat(stopped.exitTime()).isEqualTo(t("11:05"));
        assertThat(stopped.exitFill()).isCloseTo(0.40, within(1e-12));
    }

    @Test
    void explicitMarkTriggerEqualsTheDefault() {
        java.util.function.Function<LocalTime, Double> price = now -> now.isBefore(t("11:00")) ? 1.00 : 1.90;
        Trade v3 = replay(OPENS, price).replay(parse(flatDay())).trades().get(0);
        Trade mark = replay("{'points':{'c':6,'p':2},'stopTrigger':'MARK'}", price).replay(parse(flatDay()))
                .trades().get(0);
        assertThat(mark).isEqualTo(v3);
    }

    @Test
    void touchHeldForInvalidMarksBecomesTimeLateAfterExitBy() {
        // The 15:30 bar touches (visible at 15:35); the mark is invalid at 15:35, 15:40 and 15:45, valid at 15:50.
        // After exitBy the time exit comes first, so the trade leaves as TIME_LATE, not STOP_LOSS.
        Trade base = replay(OPENS, now -> 1.00).replay(parse(flatDay())).trades().get(0);
        java.util.function.Function<LocalTime, Double> price = now -> !now.isBefore(t("15:35")) && !now.isAfter(t("15:45"))
                ? Double.NaN : 1.00;
        Trade x1 = replay(TOUCH, price).replay(parse(touchedAt("15:30", base.shortStrike()))).trades().get(0);
        assertThat(x1.exitReason()).isEqualTo("TIME_LATE");
        assertThat(x1.exitTime()).isEqualTo(t("15:50"));
    }
}
