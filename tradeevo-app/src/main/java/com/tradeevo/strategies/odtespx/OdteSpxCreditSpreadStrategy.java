package com.tradeevo.strategies.odtespx;

import java.time.Duration;
import java.time.LocalTime;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;

import org.springframework.stereotype.Component;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.JsonNodeFactory;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.tradeevo.core.data.DataFile;
import com.tradeevo.core.rule.RuleConfig;
import com.tradeevo.core.rule.RuleSet;
import com.tradeevo.core.strategy.RunMode;
import com.tradeevo.core.strategy.Strategy;
import com.tradeevo.core.strategy.StrategyConfig;
import com.tradeevo.core.strategy.StrategyResult;
import com.tradeevo.core.strategy.StrategyRunContext;
import com.tradeevo.pricing.OptionDeltas;
import com.tradeevo.pricing.OptionType;
import com.tradeevo.pricing.PricingModels;
import com.tradeevo.pricing.ResolvedPricer;
import com.tradeevo.pricing.SpreadDirection;
import com.tradeevo.pricing.SpreadPricer;
import com.tradeevo.pricing.SpreadPricers;

/**
 * SPX 0DTE call/put credit spreads, scored every 5 minutes. Design:
 * {@code docs/superpowers/specs/2026-11-29-odte-spx-credit-spread-strategy-design.md}.
 */
@Component
public class OdteSpxCreditSpreadStrategy implements Strategy {

    public static final String GATE = "GATE";
    public static final String SCORE_CALL = "SCORE_CALL";
    public static final String SCORE_PUT = "SCORE_PUT";
    public static final String SCORE_BOTH = "SCORE_BOTH";
    public static final String CLOSE = "CLOSE";

    static final List<String> ACTIONS = List.of(GATE, SCORE_CALL, SCORE_PUT, SCORE_BOTH, CLOSE);
    static final Set<String> SCORE_ACTIONS = Set.of(SCORE_CALL, SCORE_PUT, SCORE_BOTH);
    /** Steps whose latest VIX point was rejected, so an earlier value (or none) was used (E001). */
    private static final String REJECTED = "REJECTED";
    static final String OFF_GRID = "OFF_GRID_CONFIRMATION";

    private final SpreadPricers pricers;

    public OdteSpxCreditSpreadStrategy(SpreadPricers pricers) {
        this.pricers = pricers;
    }

    @Override
    public String description() {
        return "SPX 0DTE call/put credit spreads scored every 5 minutes from SPX, VIX, ADD and GEX walls. "
                + "Data: one ODTE-SPX daily JSON file (market_data, market_summary, positions).";
    }

    @Override
    public List<String> validate(StrategyConfig config) {
        JsonNode settings = config.settingsOrEmpty();
        List<String> errors = new ArrayList<>(OdteSettings.errors(settings));
        JsonNode points = settings.path("points");
        Set<String> scoreRules = new java.util.HashSet<>();
        for (int i = 0; i < config.rules().size(); i++) {
            RuleConfig rule = config.rules().get(i);
            if (!allowedActions().contains(rule.action())) {
                errors.add("rules[" + i + "].action: must be one of " + String.join(", ", allowedActions()));
            } else if (SCORE_ACTIONS.contains(rule.action())) {
                scoreRules.add(rule.name());
                if (points.isObject() && !points.has(rule.name())) {
                    errors.add("settings.points." + rule.name() + ": required for rule " + rule.name());
                }
            }
        }
        if (points.isObject()) {
            points.fieldNames().forEachRemaining(key -> {
                if (!scoreRules.contains(key)) {
                    errors.add("settings.points." + key + ": no SCORE rule with this name");
                }
            });
        }
        JsonNode pricing = settings.get("pricing");
        List<String> pricingErrors = pricers.validate(pricing, SpreadPricers.SETTINGS_PATH);
        errors.addAll(pricingErrors);
        if (pricingErrors.isEmpty()) {
            ResolvedPricer resolved = pricers.create(pricing);
            if (!PricingModels.BLACK_SCHOLES.equals(resolved.model())) {
                errors.add("settings.pricing.model: must be black-scholes (strike selection needs option deltas)");
            } else if (errors.isEmpty()) {
                LocalTime expiration = expiration(resolved);
                if (OdteSettings.parse(settings).exitBy().isAfter(expiration)) {
                    errors.add("settings.exitBy: must be at or before the pricing expiration " + expiration);
                }
            }
        }
        return errors;
    }

    /** The rule actions this strategy accepts (M008: the modular subclass has its own). */
    protected List<String> allowedActions() {
        return ACTIONS;
    }

    /** The entry decision (M008 seam): v3 scores. */
    EntryPolicy entryPolicy(RuleSet rules, OdteSettings settings) {
        return new ScoreEntryPolicy(rules, settings);
    }

    /**
     * The entry decision for one run (E008 seam): v3 and the earlier research classes use
     * {@link #entryPolicy(RuleSet, OdteSettings)}; a research class may build a per-run policy from the run's context.
     */
    EntryPolicy entryPolicy(StrategyRunContext context, OdteSettings settings, LocalTime close) {
        return entryPolicy(context.rules(), settings);
    }

    /** The run's result (E008 seam): v3 returns it unchanged; a research class may add its own output. */
    StrategyResult finish(EntryPolicy policy, StrategyResult result) {
        return result;
    }

    /** A new per-day filter on the final entry decision (M009 seam); v3 has none. */
    OpenFilter openFilter(RuleSet rules) {
        return null;
    }

    static LocalTime expiration(ResolvedPricer resolved) {
        return LocalTime.parse(resolved.parameters().path("time").path("expiration").asText());
    }

    @Override
    public StrategyResult run(StrategyRunContext context) {
        OdteSettings s = OdteSettings.parse(context.settings());
        ResolvedPricer resolved = pricers.create(s.pricing());
        LocalTime close = expiration(resolved);
        SpreadPricer pricer = resolved.pricer();
        EntryPolicy policy = entryPolicy(context, s, close);
        Evaluator evaluator = new Evaluator(context.rules(), s,
                new StrikeSelector(s, pricer, (OptionDeltas) pricer), pricer, policy);
        ObjectNode assumptions = ResultJson.assumptions(s, resolved);
        if (context.mode() == RunMode.EVALUATION) {
            return finish(policy, evaluation(context, s, evaluator, close, assumptions));
        }
        return finish(policy, backtest(context, s, evaluator, close, assumptions));
    }

    private StrategyResult evaluation(StrategyRunContext context, OdteSettings s, Evaluator evaluator, LocalTime close,
            ObjectNode assumptions) {
        if (s.priceScenario() != null) {
            throw new IllegalArgumentException("settings.priceScenario: backtest only");
        }
        if (context.data().size() != 1) {
            throw new IllegalArgumentException("real-time evaluation needs exactly one day of data, got "
                    + context.data().size());
        }
        DataFile file = context.data().get(0);
        DayData day = DayData.parse(file.date(), file.content(), s.vixLimits());
        if (day.positionsError() != null) {
            throw new IllegalArgumentException(day.positionsError());
        }
        List<String> warnings = new ArrayList<>();
        if (day.dataError() != null) {
            warnings.add(day.dataError());
        }
        LocalTime t = s.asOf();
        if (t == null) {
            t = latestTime(day);
            warnings.add("settings.asOf not set; evaluating at " + t.format(OdteSettings.HH_MM)
                    + ", the latest data time. Set asOf to the time of the request so a stalled feed shows as stale.");
        }
        TradingState state = stateAt(day, t);
        Decision d = decideAt(evaluator, s, day, close, t, state);
        d = gateAt(evaluator, s, day, close, t, state, d, openFilter(context.rules()));
        List<RuleSet.NamedRule> scored = context.rules().all().stream()
                .filter(r -> allowedActions().contains(r.action()))
                .toList();
        Map<String, RuleConfig> configs = new LinkedHashMap<>();
        context.config().rules().forEach(r -> configs.put(r.name(), r));
        Map<String, Number> metrics = new LinkedHashMap<>();
        metrics.put("callScore", d.callScore());
        metrics.put("putScore", d.putScore());
        return new StrategyResult(metrics, ResultJson.realTime(d, s, state, scored, configs), warnings, assumptions);
    }

    /**
     * The trading state a real-time call at {@code t} builds from the file's positions: the open position, if any.
     * Earlier real trades of the day do not count; the user decides whether to open.
     */
    static TradingState stateAt(DayData day, LocalTime t) {
        TradingState.Position position = day.openPositionAt(t).map(p -> new TradingState.Position(
                p.type() == OptionType.CALL ? SpreadDirection.BEAR_CALL : SpreadDirection.BULL_PUT,
                p.shortStrike(), p.longStrike(), p.entryPrice(), p.entryTime(), p.quantity())).orElse(null);
        return new TradingState(position, 0); // real time: open position or not; no daily entry count
    }

    /**
     * The real-time decision at {@code t}. With entry confirmation (E009) and no position held, the previous
     * {@code steps - 1} grid steps are re-evaluated with the state a call at each would have built and fed, with
     * {@code t}, through the same {@link EntryConfirmation} as the backtest. Off the grid (entryStart + k steps) an
     * entry never opens; exits are unchanged.
     */
    static Decision decideAt(Evaluator evaluator, OdteSettings s, DayData day, LocalTime close, LocalTime t,
            TradingState state) {
        Decision d = evaluator.evaluate(MarketView.at(day, t, s, close), state);
        int steps = s.entryConfirmationSteps();
        if (steps <= 1 || state.position() != null) {
            return d;
        }
        long sinceStart = Duration.between(s.entryStart(), t).toMinutes();
        boolean onGrid = sinceStart >= 0 && sinceStart % s.stepMinutes() == 0 && t.getSecond() == 0;
        if (!onGrid) {
            if (!Decision.OPEN.equals(d.decision())) {
                return d;
            }
            return new Decision(d.time(), Decision.NO_TRADE, null, null, d.callScore(), d.putScore(), d.ruleResults(),
                    OFF_GRID, d.warnings(), d.facts(), d.quality(), d.candidates(), d.markPrice(), null);
        }
        EntryConfirmation confirmation = new EntryConfirmation(steps, s.stepMinutes());
        for (int k = steps - 1; k >= 1; k--) {
            LocalTime earlier = t.minusMinutes((long) k * s.stepMinutes());
            boolean preWindow = earlier.isBefore(s.entryStart());
            if (preWindow && !(s.entryConfirmationPreWindow()
                    && Duration.between(earlier, s.entryStart()).toMinutes() == s.stepMinutes())) {
                continue; // before the first grid step, and not 9a's pre-window step: never evaluated
            }
            TradingState before = stateAt(day, earlier);
            if (before.position() != null) {
                confirmation.reset(); // a held position is not an entry-side step
                continue;
            }
            MarketView view = MarketView.at(day, earlier, s, close);
            if (preWindow) {
                confirmation.applyPreWindow(evaluator.evaluatePreWindow(view, before));
            } else {
                confirmation.apply(evaluator.evaluate(view, before));
            }
        }
        return confirmation.apply(d);
    }

    /**
     * The real-time decision at {@code t} through a per-day {@link OpenFilter} (M009). With no filter, or with a
     * position held at {@code t}, {@code d} is returned as it is. Otherwise every grid step {@code entryStart + k step}
     * strictly earlier than {@code t} is evaluated with the state a call at it would have built (steps with a held
     * position are skipped) and fed to the filter, and then the current decision. So a gated OPEN at 10:00 also blocks
     * an off-grid OPEN at 10:02. Steps after {@code entryEnd} are not replayed: no OPEN, so no filter action, is
     * possible there.
     */
    static Decision gateAt(Evaluator evaluator, OdteSettings s, DayData day, LocalTime close, LocalTime t,
            TradingState state, Decision d, OpenFilter filter) {
        if (filter == null || state.position() != null) {
            return d;
        }
        // Step in minutes of the day (LocalTime wraps at midnight); no OPEN, so no filter action, after entryEnd.
        for (long m = s.entryStart().toSecondOfDay() / 60; m < 24 * 60; m += s.stepMinutes()) {
            LocalTime x = LocalTime.ofSecondOfDay(m * 60);
            if (!x.isBefore(t) || x.isAfter(s.entryEnd())) {
                break;
            }
            TradingState before = stateAt(day, x);
            if (before.position() != null) {
                continue;
            }
            filter.apply(evaluator.evaluate(MarketView.at(day, x, s, close), before));
        }
        return filter.apply(d);
    }

    /**
     * The later of (latest candle label + 5 min) and the latest history time. Taking the later one means a feed that
     * stopped early is judged against the other feed's time and shows as STALE, instead of rewinding the clock to it.
     */
    private static LocalTime latestTime(DayData day) {
        LocalTime fromCandles = day.candles().isEmpty() ? null : day.candles().getLast().t().plusMinutes(5);
        LocalTime fromHistory = day.history().isEmpty() ? null : day.history().getLast().time();
        if (fromCandles == null && fromHistory == null) {
            throw new IllegalArgumentException("no candles or history to take the time from; set settings.asOf");
        }
        if (fromCandles == null || fromHistory == null) {
            return fromCandles != null ? fromCandles : fromHistory;
        }
        return fromCandles.isAfter(fromHistory) ? fromCandles : fromHistory;
    }

    private StrategyResult backtest(StrategyRunContext context, OdteSettings s, Evaluator evaluator,
            LocalTime close, ObjectNode assumptions) {
        BacktestReplay replay = openFilter(context.rules()) == null ? new BacktestReplay(evaluator, s, close)
                : new BacktestReplay(evaluator, s, close, () -> openFilter(context.rules()));
        List<DayResult> days = new ArrayList<>();
        List<String> warnings = new ArrayList<>();
        ArrayNode trades = JsonNodeFactory.instance.arrayNode();
        ArrayNode summaries = JsonNodeFactory.instance.arrayNode();
        ArrayNode trace = JsonNodeFactory.instance.arrayNode();
        ArrayNode dataErrors = JsonNodeFactory.instance.arrayNode();
        Map<String, Map<String, Integer>> quality = new LinkedHashMap<>();
        for (String item : List.of("spx", "vix", "add", "walls")) {
            Map<String, Integer> counts = new LinkedHashMap<>();
            for (Quality q : List.of(Quality.MISSING, Quality.STALE, Quality.INVALID)) {
                counts.put(q.name(), 0);
            }
            quality.put(item, counts);
        }
        quality.get("vix").put(REJECTED, 0);
        ArrayNode vixRejections = JsonNodeFactory.instance.arrayNode();
        List<Trade> allTrades = new ArrayList<>();
        for (DataFile file : context.data()) {
            DayData day = DayData.parse(file.date(), file.content(), s.vixLimits(), false); // real trades ignored
            DayResult result = replay.replay(day);
            days.add(result);
            if (result.dataError() != null) {
                warnings.add(file.label() + ": skipped, " + result.dataError());
                dataErrors.addObject().put("date", file.label()).put("error", result.dataError());
                continue;
            }
            for (DayData.Point p : day.history()) {
                if (p.vix() != null && !p.vixUsable()) {
                    ObjectNode row = vixRejections.addObject();
                    row.put("date", day.date() == null ? file.label() : day.date().toString());
                    row.put("time", p.time().format(OdteSettings.HH_MM));
                    row.put("value", p.vix());
                    row.put("reference", p.vixReference());
                    row.put("reason", p.vixCheck().name());
                }
            }
            result.trades().forEach(t -> trades.add(ResultJson.trade(t)));
            allTrades.addAll(result.trades());
            summaries.add(ResultJson.summary(day.date(), result.summary()));
            for (Decision d : result.trace()) {
                d.quality().forEach((item, status) -> {
                    String q = String.valueOf(((Map<?, ?>) status).get("status"));
                    quality.get(item).computeIfPresent(q, (k, v) -> v + 1);
                    if (((Map<?, ?>) status).containsKey("rejected")) {
                        quality.get(item).computeIfPresent(REJECTED, (k, v) -> v + 1);
                    }
                });
                if (s.trace()) {
                    trace.add(ResultJson.trace(d, day.date()));
                }
            }
        }
        ObjectNode details = JsonNodeFactory.instance.objectNode();
        details.set("trades", trades);
        details.set("days", summaries);
        details.set("groups", BacktestMetrics.groups(allTrades));
        details.set("dataErrors", dataErrors);
        details.set("dataQuality", ResultJson.qualityCounts(quality));
        details.set("vixRejections", vixRejections);
        if (s.trace()) {
            details.set("trace", trace);
        }
        details.set("factCoverage", replay.coverage().toJson());
        Map<String, Number> metrics = BacktestMetrics.of(days);
        metrics.put("vixRejections", vixRejections.size());
        return new StrategyResult(metrics, details, warnings, assumptions);
    }
}
