package com.tradeevo.strategies.odtespx;

import java.time.Duration;
import java.time.LocalTime;
import java.util.ArrayList;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.function.Supplier;

import com.tradeevo.pricing.SpreadDirection;
import com.tradeevo.strategies.odtespx.DayData.Candle;
import com.tradeevo.strategies.odtespx.DayResult.DaySummary;

/**
 * Replays one day from flat (design §5.2): an evaluation every {@code stepMinutes} from {@code entryStart} to
 * {@code exitBy}, then, while a spread is still open, every step until the close (§8.4).
 */
final class BacktestReplay {

    private static final int FILLS_ROUND_TRIP = 4;
    private static final int FILLS_SETTLED = 2;

    private final Evaluator evaluator;
    private final OdteSettings s;
    private final LocalTime close;
    private final FactCoverage coverage = new FactCoverage();
    private final Supplier<OpenFilter> filters;

    FactCoverage coverage() {
        return coverage;
    }

    BacktestReplay(Evaluator evaluator, OdteSettings settings, LocalTime close) {
        this(evaluator, settings, close, null);
    }

    /** @param filters a new {@link OpenFilter} per day (M009), or null for none (v3) */
    BacktestReplay(Evaluator evaluator, OdteSettings settings, LocalTime close, Supplier<OpenFilter> filters) {
        this.evaluator = evaluator;
        this.s = settings;
        this.close = close;
        this.filters = filters;
    }

    /** What is known about the open trade until it closes. */
    private static final class Open {
        Decision entry;
        double fill;
        double mae;
        double mfe;
    }

    DayResult replay(DayData day) {
        if (day.dataError() != null) {
            return new DayResult(day.date(), List.of(), List.of(), day.dataError(), null);
        }
        List<Decision> trace = new ArrayList<>();
        List<Trade> trades = new ArrayList<>();
        TradingState state = TradingState.FLAT;
        Open open = null;
        EntryConfirmation confirmation = s.entryConfirmationSteps() > 1
                ? new EntryConfirmation(s.entryConfirmationSteps(), s.stepMinutes()) : null;
        OpenFilter filter = filters == null ? null : filters.get();
        for (LocalTime t = start(); !t.isAfter(close); t = next(t)) {
            if (t.isAfter(s.exitBy()) && open == null) {
                break;
            }
            MarketView view = MarketView.at(day, t, s, close);
            boolean eligible = open == null && state.entriesToday() < s.maxEntriesPerDay();
            boolean preWindow = t.isBefore(s.entryStart()); // only 9a: a first confirmation, never an entry
            Decision d = preWindow ? evaluator.evaluatePreWindow(view, state) : evaluator.evaluate(view, state);
            if (confirmation != null && open == null) {
                d = preWindow ? confirmation.applyPreWindow(d) : confirmation.apply(d);
            }
            if (filter != null && open == null && !preWindow) {
                d = filter.apply(d); // M009: only ever turns the final OPEN into a no-trade
            }
            trace.add(d);
            if (!preWindow && !t.isAfter(s.entryEnd())) {
                coverage.step(d.facts(), view.lookbackMinutes(), view.notYetAvailable(), eligible,
                        Decision.OPEN.equals(d.decision()));
            }
            if (open == null) {
                if (Decision.OPEN.equals(d.decision())) {
                    open = new Open();
                    open.entry = d;
                    open.fill = entryFill(day, t, d.candidate().price());
                    state = new TradingState(new TradingState.Position(d.side(), d.candidate().shortStrike(),
                            d.candidate().longStrike(), open.fill, t, 1), state.entriesToday() + 1);
                }
                continue;
            }
            if (d.markPrice() != null) {
                open.mae = Math.max(open.mae, (d.markPrice() - open.fill) * 100);
                open.mfe = Math.max(open.mfe, (open.fill - d.markPrice()) * 100);
            }
            if (Decision.CLOSE.equals(d.decision())) {
                boolean late = t.isAfter(s.exitBy()); // past exitBy the evaluator only gives time exits
                double exitFill = Math.max(0, d.markPrice() + s.slippage());
                trades.add(trade(day, open, t, exitFill, late ? "TIME_LATE" : d.reason(),
                        (open.fill - exitFill) * 100 - FILLS_ROUND_TRIP * s.commission(),
                        late ? (int) Duration.between(s.exitBy(), t).toMinutes() : 0));
                open = null;
                state = new TradingState(null, state.entriesToday());
            }
        }
        if (open != null) {
            trades.add(settle(day, open));
        }
        return new DayResult(day.date(), trades, trace, null, summary(entryWindowSteps(trace), !trades.isEmpty()));
    }

    /**
     * The entry fill: the model price less slippage, or with a price scenario (E004) the scaled credit less slippage.
     * The width is the setting's width (equal to |long - short| for every opened spread).
     */
    private double entryFill(DayData day, LocalTime t, double modelPrice) {
        PriceScenario scenario = s.priceScenario();
        if (scenario == null) {
            return modelPrice - s.slippage();
        }
        double fill = scenario.entryCredit(modelPrice, s.width()) - s.slippage();
        if (!(fill > 0)) {
            throw new IllegalArgumentException(String.format(Locale.ROOT,
                    "priceScenario: non-positive entry fill on %s at %s: modelPrice=%s, entryMultiplier=%s, fill=%s",
                    day.date(), t, modelPrice, scenario.entryMultiplier(), fill));
        }
        return fill;
    }

    /** The day summary ignores 9a's pre-window step, which is not part of the entry window. */
    private List<Decision> entryWindowSteps(List<Decision> trace) {
        return trace.stream().filter(d -> !d.time().isBefore(s.entryStart())).toList();
    }

    /** entryStart, or with entryConfirmationPreWindow the step before it (E009 9a). */
    private LocalTime start() {
        if (s.entryConfirmationSteps() > 1 && s.entryConfirmationPreWindow()) {
            long minute = s.entryStart().toSecondOfDay() / 60 - (long) s.stepMinutes();
            if (minute >= 0) {
                return LocalTime.ofSecondOfDay(minute * 60);
            }
        }
        return s.entryStart();
    }

    private LocalTime next(LocalTime t) {
        // LocalTime wraps at midnight (a 1440-minute step returns the same time), so step in minutes of the day.
        long minute = t.toSecondOfDay() / 60 + (long) s.stepMinutes();
        return minute >= 24 * 60 ? LocalTime.MAX : LocalTime.ofSecondOfDay(minute * 60);
    }

    /** Settles at intrinsic from the day's last candle, or leaves the trade unresolved if no later candle exists. */
    private Trade settle(DayData day, Open open) {
        LocalTime entryTime = open.entry.time();
        Candle last = day.candles().isEmpty() ? null : day.candles().getLast();
        if (last == null || !last.t().isAfter(entryTime)) {
            return trade(day, open, close, null, "UNRESOLVED", null, 0);
        }
        SpreadDirection side = open.entry.side();
        double value = side.intrinsic(last.c(), open.entry.candidate().shortStrike(),
                open.entry.candidate().longStrike());
        return trade(day, open, close, value, "SETTLED_AT_CLOSE",
                (open.fill - value) * 100 - FILLS_SETTLED * s.commission(), 0);
    }

    private Trade trade(DayData day, Open open, LocalTime exitTime, Double exitFill, String reason, Double pnl,
            int late) {
        Decision e = open.entry;
        SpreadDirection side = e.side();
        double shortStrike = e.candidate().shortStrike();
        double spx = (Double) e.facts().get("spx");
        double vix = (Double) e.facts().get("vix");
        double minutesLeft = Math.max(1, Duration.between(e.time(), close).toMinutes());
        double em = spx * vix / 100 * Math.sqrt(minutesLeft / (252 * 390.0));
        boolean call = side == SpreadDirection.BEAR_CALL;
        boolean breached = false;
        double maxMove = 0;
        LocalTime exitByCutoff = s.exitBy().minusMinutes(MarketView.CANDLE_DELAY_MINUTES);
        Candle atExitBy = null;
        for (Candle c : day.candles()) {
            if (!c.t().isAfter(exitByCutoff)) {
                atExitBy = c; // the candle the strategy would see at exitBy, whenever the trade itself closed
            }
            if (!c.t().isAfter(e.time()) || c.t().isAfter(exitTime)) {
                continue;
            }
            breached |= call ? c.h() >= shortStrike : c.l() <= shortStrike;
            maxMove = Math.max(maxMove, call ? c.h() - spx : spx - c.l());
        }
        Double exitDistance = atExitBy == null || !atExitBy.t().isAfter(e.time()) ? null
                : (call ? shortStrike - atExitBy.c() : atExitBy.c() - shortStrike) / em;
        Map<String, Object> quality = new LinkedHashMap<>(e.quality());
        Trade trade = new Trade(day.date(), side, shortStrike, e.candidate().longStrike(), e.time(),
                e.candidate().price(), open.fill, exitTime, exitFill, reason, pnl, e.callScore(), e.putScore(), e.ruleResults(),
                e.candidate().shortDelta(), spx, vix, quality, e.candidate().price() < s.minCredit(), open.mae,
                open.mfe, breached, exitDistance, maxMove / em, late, em,
                Horizon.observe(day.candles(), e.time(), s.exitBy(), close, call, shortStrike, spx, em),
                Collections.unmodifiableMap(new LinkedHashMap<>(e.facts())));
        coverage.trade(trade);
        return trade;
    }

    private static DaySummary summary(List<Decision> trace, boolean opened) {
        int maxCall = Integer.MIN_VALUE;
        int maxPut = Integer.MIN_VALUE;
        LocalTime callAt = null;
        LocalTime putAt = null;
        Map<String, Integer> reasons = new LinkedHashMap<>();
        for (Decision d : trace) {
            if (d.callScore() > maxCall) {
                maxCall = d.callScore();
                callAt = d.time();
            }
            if (d.putScore() > maxPut) {
                maxPut = d.putScore();
                putAt = d.time();
            }
            if (Decision.NO_TRADE.equals(d.decision()) && d.reason() != null) {
                String code = d.reason().contains(":") ? d.reason().substring(0, d.reason().indexOf(':')) : d.reason();
                reasons.merge(code, 1, Integer::sum);
            }
        }
        String main = null;
        int best = 0;
        for (Map.Entry<String, Integer> r : reasons.entrySet()) {
            if (r.getValue() > best) {
                best = r.getValue();
                main = r.getKey();
            }
        }
        return new DaySummary(trace.isEmpty() ? 0 : maxCall, callAt, trace.isEmpty() ? 0 : maxPut, putAt, opened, main);
    }
}
