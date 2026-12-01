package com.tradeevo.strategies.odtespx;

import static com.tradeevo.strategies.odtespx.OdteFixtures.DATE;
import static com.tradeevo.strategies.odtespx.OdteFixtures.t;
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.within;

import java.util.List;
import java.util.Map;

import org.junit.jupiter.api.Test;

import com.fasterxml.jackson.databind.JsonNode;
import com.tradeevo.pricing.SpreadDirection;

class BacktestMetricsTest {

    static Trade trade(SpreadDirection side, String entry, Double pnl, String reason, int score, double vix) {
        return new Trade(DATE, side, 6080, 6090, t(entry), 1.0, 0.95, t(entry).plusMinutes(30), pnl == null ? null : 0.5,
                reason, pnl, side == SpreadDirection.BEAR_CALL ? score : 0, side == SpreadDirection.BULL_PUT ? score : 0,
                Map.of(), 0.1, 6000, vix, Map.of(), true, 10, 20, reason.equals("STOP_LOSS"), 1.0, 0.5, 0, 0.0, null, Map.of());
    }

    private static DayResult day(Trade... trades) {
        return new DayResult(DATE, List.of(trades), List.of(), null, null);
    }

    @Test
    void tradeStatisticsOverResolvedTrades() {
        List<DayResult> days = List.of(
                day(trade(SpreadDirection.BEAR_CALL, "10:00", 65.0, "TAKE_PROFIT", 6, 18)),
                day(trade(SpreadDirection.BULL_PUT, "11:10", -200.0, "STOP_LOSS", 5, 22)),
                day(trade(SpreadDirection.BEAR_CALL, "14:00", 40.0, "TIME", 7, 14)),
                day(trade(SpreadDirection.BEAR_CALL, "12:00", null, "UNRESOLVED", 6, 16)),
                new DayResult(DATE, List.of(), List.of(), "candles_5m: duplicate", null));
        Map<String, Number> m = BacktestMetrics.of(days);
        assertThat(m.get("trades")).isEqualTo(4);
        assertThat(m.get("callTrades")).isEqualTo(3);
        assertThat(m.get("putTrades")).isEqualTo(1);
        assertThat(m.get("tradesPerDay").doubleValue()).isCloseTo(1.0, within(1e-12));
        assertThat(m.get("netPnlTotal").doubleValue()).isCloseTo(-95, within(1e-9));
        assertThat(m.get("winRate").doubleValue()).isCloseTo(2.0 / 3, within(1e-12));
        assertThat(m.get("expectancy").doubleValue()).isCloseTo(-95.0 / 3, within(1e-9));
        assertThat(m.get("avgWin").doubleValue()).isCloseTo(52.5, within(1e-9));
        assertThat(m.get("avgLoss").doubleValue()).isCloseTo(-200, within(1e-9));
        assertThat(m.get("profitFactor").doubleValue()).isCloseTo(105.0 / 200, within(1e-12));
        assertThat(m.get("maxLoss").doubleValue()).isCloseTo(-200, within(1e-9));
        assertThat(m.get("maxDrawdown").doubleValue()).isCloseTo(200, within(1e-9));
        assertThat(m.get("maxLosingStreak")).isEqualTo(1);
        assertThat(m.get("avgHoldMinutes").doubleValue()).isCloseTo(30, within(1e-9));
        assertThat(m.get("breachRate").doubleValue()).isCloseTo(1.0 / 3, within(1e-12));
        assertThat(m.get("exits.STOP_LOSS")).isEqualTo(1);
        assertThat(m.get("exits.TAKE_PROFIT")).isEqualTo(1);
        assertThat(m.get("exits.TIME")).isEqualTo(1);
        assertThat(m.get("exits.TIME_LATE")).isEqualTo(0);
        assertThat(m.get("unresolved")).isEqualTo(1);
        assertThat(m.get("daysWithDataErrors")).isEqualTo(1);
        assertThat(m.get("entriesBelowMinCredit")).isEqualTo(4);
    }

    @Test
    void closeRuleExitsAreCountedUnderOneCode() {
        Map<String, Number> m = BacktestMetrics.of(List.of(day(
                trade(SpreadDirection.BEAR_CALL, "10:00", 65.0, "CLOSE_RULE: vix-spike", 6, 18),
                trade(SpreadDirection.BEAR_CALL, "11:00", 65.0, "CLOSE_RULE: add-flip", 6, 18))));
        assertThat(m.get("exits.CLOSE_RULE")).isEqualTo(2);
    }

    @Test
    void profitFactorWithoutLossesIsMinusOne() {
        Map<String, Number> m = BacktestMetrics.of(List.of(day(trade(SpreadDirection.BEAR_CALL, "10:00", 65.0, "TIME", 6, 18))));
        assertThat(m.get("profitFactor").doubleValue()).isEqualTo(-1);
        assertThat(BacktestMetrics.of(List.of()).get("trades")).isEqualTo(0);
        assertThat(BacktestMetrics.of(List.of()).get("winRate").doubleValue()).isZero();
    }

    @Test
    void groupsBucketTradesByScoreTimeVixAndSide() {
        JsonNode g = BacktestMetrics.groups(List.of(
                trade(SpreadDirection.BEAR_CALL, "10:00", 65.0, "TAKE_PROFIT", 6, 18),
                trade(SpreadDirection.BULL_PUT, "11:10", -200.0, "STOP_LOSS", 5, 22),
                trade(SpreadDirection.BEAR_CALL, "14:00", 40.0, "TIME", 6, 14)));
        assertThat(g.at("/byScore/6/trades").asInt()).isEqualTo(2);
        assertThat(g.at("/byScore/6/avgPnl").asDouble()).isCloseTo(52.5, within(1e-9));
        assertThat(g.at("/byTime/10-11/trades").asInt()).isEqualTo(1);
        assertThat(g.at("/byTime/14-15/winRate").asDouble()).isEqualTo(1.0);
        assertThat(g.at("/byVix/<15/trades").asInt()).isEqualTo(1);
        assertThat(g.at("/byVix/20-25/avgPnl").asDouble()).isEqualTo(-200.0);
        assertThat(g.at("/bySide/CALL/trades").asInt()).isEqualTo(2);
        assertThat(g.at("/bySide/PUT/trades").asInt()).isEqualTo(1);
    }
}
