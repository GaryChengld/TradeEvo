package com.tradeevo.strategies.odtespx;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.function.Function;

import com.fasterxml.jackson.databind.node.JsonNodeFactory;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.tradeevo.pricing.SpreadDirection;

/** Backtest metrics and grouped statistics (design §10.1). Trade statistics use resolved trades only. */
final class BacktestMetrics {

    static final List<String> EXIT_REASONS = List.of("STOP_LOSS", "TAKE_PROFIT", "CLOSE_RULE", "TIME", "TIME_LATE",
            "SETTLED_AT_CLOSE");

    private BacktestMetrics() {
    }

    /** The reason code without its detail: {@code CLOSE_RULE: vix-spike} is counted as {@code CLOSE_RULE}. */
    static String code(String reason) {
        return reason == null || !reason.contains(":") ? reason : reason.substring(0, reason.indexOf(':'));
    }

    static Map<String, Number> of(List<DayResult> days) {
        List<Trade> trades = new ArrayList<>();
        int dataErrors = 0;
        long insufficient = 0;
        long earlierVix = 0;
        long holdEarlierVix = 0;
        long holdInsufficient = 0;
        for (DayResult d : days) {
            for (Decision x : d.trace()) {
                boolean holding = Decision.HOLD.equals(x.decision()) || Decision.CLOSE.equals(x.decision());
                Object vix = x.quality() == null ? null : x.quality().get("vix");
                if (vix instanceof Map<?, ?> m && m.containsKey("rejected")) {
                    earlierVix++;
                    holdEarlierVix += holding ? 1 : 0;
                }
                if (Decision.HOLD.equals(x.decision()) && x.reason() != null
                        && x.reason().startsWith("DATA_INSUFFICIENT")) {
                    holdInsufficient++;
                }
            }
            trades.addAll(d.trades());
            if (d.dataError() != null) {
                dataErrors++;
            }
            insufficient += d.trace().stream()
                    .filter(x -> x.reason() != null && x.reason().startsWith("DATA_INSUFFICIENT")).count();
        }
        List<Trade> resolved = trades.stream().filter(Trade::resolved).toList();
        int validDays = days.size() - dataErrors;
        double total = 0, wins = 0, losses = 0, cumulative = 0, peak = 0, drawdown = 0, maxLoss = 0;
        int winCount = 0, lossCount = 0, streak = 0, maxStreak = 0, breached = 0;
        double hold = 0, mae = 0, mfe = 0;
        for (Trade t : resolved) {
            double pnl = t.netPnl();
            total += pnl;
            if (pnl > 0) {
                wins += pnl;
                winCount++;
                streak = 0;
            } else if (pnl < 0) {
                losses += pnl;
                lossCount++;
                streak++;
                maxStreak = Math.max(maxStreak, streak);
            } else {
                streak = 0;
            }
            maxLoss = Math.min(maxLoss, pnl);
            cumulative += pnl;
            peak = Math.max(peak, cumulative);
            drawdown = Math.max(drawdown, peak - cumulative);
            hold += t.holdMinutes();
            mae += t.mae();
            mfe += t.mfe();
            breached += t.breached() ? 1 : 0;
        }
        int n = resolved.size();
        Map<String, Number> m = new LinkedHashMap<>();
        m.put("trades", trades.size());
        m.put("callTrades", (int) trades.stream().filter(t -> t.side() == SpreadDirection.BEAR_CALL).count());
        m.put("putTrades", (int) trades.stream().filter(t -> t.side() == SpreadDirection.BULL_PUT).count());
        m.put("tradesPerDay", validDays == 0 ? 0.0 : (double) trades.size() / validDays);
        m.put("winRate", n == 0 ? 0.0 : (double) winCount / n);
        m.put("netPnlTotal", total);
        m.put("expectancy", n == 0 ? 0.0 : total / n);
        m.put("avgWin", winCount == 0 ? 0.0 : wins / winCount);
        m.put("avgLoss", lossCount == 0 ? 0.0 : losses / lossCount);
        m.put("profitFactor", lossCount == 0 ? -1.0 : wins / -losses);
        m.put("maxLoss", maxLoss);
        m.put("maxDrawdown", drawdown);
        m.put("maxLosingStreak", maxStreak);
        m.put("avgHoldMinutes", n == 0 ? 0.0 : hold / n);
        m.put("avgMae", n == 0 ? 0.0 : mae / n);
        m.put("avgMfe", n == 0 ? 0.0 : mfe / n);
        m.put("breachRate", n == 0 ? 0.0 : (double) breached / n);
        for (String reason : EXIT_REASONS) {
            m.put("exits." + reason, (int) trades.stream().filter(t -> reason.equals(code(t.exitReason()))).count());
        }
        m.put("unresolved", trades.size() - n);
        m.put("daysWithDataErrors", dataErrors);
        m.put("entriesBelowMinCredit", (int) trades.stream().filter(Trade::belowMinCredit).count());
        m.put("stepsDataInsufficient", insufficient);
        m.put("stepsUsingEarlierVix", earlierVix);
        m.put("holdStepsUsingEarlierVix", holdEarlierVix);
        m.put("holdStepsDataInsufficient", holdInsufficient);
        return m;
    }

    /** {@code {byScore, byTime, byVix, bySide}}, each bucket {@code {trades, winRate, avgPnl}} over resolved trades. */
    static ObjectNode groups(List<Trade> trades) {
        List<Trade> resolved = trades.stream().filter(Trade::resolved).toList();
        ObjectNode g = JsonNodeFactory.instance.objectNode();
        g.set("byScore", group(resolved, t -> String.valueOf(t.score())));
        g.set("byTime", group(resolved, t -> {
            int h = t.entryTime().getHour();
            return h + "-" + (h + 1);
        }));
        g.set("byVix", group(resolved, t -> t.vixAtEntry() < 15 ? "<15" : t.vixAtEntry() < 20 ? "15-20"
                : t.vixAtEntry() < 25 ? "20-25" : ">=25"));
        g.set("bySide", group(resolved, t -> t.side() == SpreadDirection.BEAR_CALL ? "CALL" : "PUT"));
        return g;
    }

    private static ObjectNode group(List<Trade> trades, Function<Trade, String> key) {
        Map<String, List<Trade>> buckets = new java.util.TreeMap<>();
        trades.forEach(t -> buckets.computeIfAbsent(key.apply(t), k -> new ArrayList<>()).add(t));
        ObjectNode out = JsonNodeFactory.instance.objectNode();
        buckets.forEach((k, list) -> {
            double total = list.stream().mapToDouble(Trade::netPnl).sum();
            long wins = list.stream().filter(t -> t.netPnl() > 0).count();
            out.putObject(k).put("trades", list.size()).put("winRate", (double) wins / list.size())
                    .put("avgPnl", total / list.size());
        });
        return out;
    }
}
