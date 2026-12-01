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
}
