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
            if (!ACTIONS.contains(rule.action())) {
                errors.add("rules[" + i + "].action: must be one of " + String.join(", ", ACTIONS));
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

    static LocalTime expiration(ResolvedPricer resolved) {
        return LocalTime.parse(resolved.parameters().path("time").path("expiration").asText());
    }

    @Override
    public StrategyResult run(StrategyRunContext context) {
        OdteSettings s = OdteSettings.parse(context.settings());
        ResolvedPricer resolved = pricers.create(s.pricing());
        LocalTime close = expiration(resolved);
        SpreadPricer pricer = resolved.pricer();
        Evaluator evaluator = new Evaluator(context.rules(), s,
                new StrikeSelector(s, pricer, (OptionDeltas) pricer), pricer);
        ObjectNode assumptions = ResultJson.assumptions(s, resolved);
        if (context.mode() == RunMode.EVALUATION) {
            return evaluation(context, s, evaluator, close, assumptions);
        }
        return backtest(context, s, evaluator, pricer, close, assumptions);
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
        List<RuleSet.NamedRule> scored = context.rules().all().stream()
                .filter(r -> GATE.equals(r.action()) || SCORE_ACTIONS.contains(r.action()) || CLOSE.equals(r.action()))
                .toList();
        Map<String, RuleConfig> configs = new LinkedHashMap<>();
        context.config().rules().forEach(r -> configs.put(r.name(), r));
        Map<String, Number> metrics = new LinkedHashMap<>();
        metrics.put("callScore", d.callScore());
        metrics.put("putScore", d.putScore());
        return new StrategyResult(metrics, ResultJson.realTime(d, s, state, scored, configs), warnings, assumptions);
    }

    /** The trading state a real-time call at {@code t} builds from the file's positions. */
    static TradingState stateAt(DayData day, LocalTime t) {
        TradingState.Position position = day.openPositionAt(t).map(p -> new TradingState.Position(
                p.type() == OptionType.CALL ? SpreadDirection.BEAR_CALL : SpreadDirection.BULL_PUT,
                p.shortStrike(), p.longStrike(), p.entryPrice(), p.entryTime(), p.quantity())).orElse(null);
        return new TradingState(position, day.entriesAtOrBefore(t));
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
            SpreadPricer pricer, LocalTime close, ObjectNode assumptions) {
        BacktestReplay replay = new BacktestReplay(evaluator, s, close);
        List<DayResult> days = new ArrayList<>();
        List<String> warnings = new ArrayList<>();
        ArrayNode trades = JsonNodeFactory.instance.arrayNode();
        ArrayNode summaries = JsonNodeFactory.instance.arrayNode();
        ArrayNode trace = JsonNodeFactory.instance.arrayNode();
        ArrayNode dataErrors = JsonNodeFactory.instance.arrayNode();
        ArrayNode realTrades = JsonNodeFactory.instance.arrayNode();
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
            DayData day = DayData.parse(file.date(), file.content(), s.vixLimits());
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
            if (day.positionsError() != null) {
                warnings.add(file.label() + ": " + day.positionsError() + " (real trades not compared)");
            } else {
                compareRealTrades(day, evaluator, pricer, s, close, file.content(), realTrades);
            }
        }
        ObjectNode details = JsonNodeFactory.instance.objectNode();
        details.set("trades", trades);
        details.set("days", summaries);
        details.set("groups", BacktestMetrics.groups(allTrades));
        details.set("dataErrors", dataErrors);
        details.set("dataQuality", ResultJson.qualityCounts(quality));
        details.set("realTrades", realTrades);
        details.set("vixRejections", vixRejections);
        if (s.trace()) {
            details.set("trace", trace);
        }
        details.set("factCoverage", replay.coverage().toJson());
        Map<String, Number> metrics = BacktestMetrics.of(days);
        metrics.put("vixRejections", vixRejections.size());
        return new StrategyResult(metrics, details, warnings, assumptions);
    }

    /** Design §11: the strategy's view at each real entry minute, assuming no position, and the model's price. */
    private static void compareRealTrades(DayData day, Evaluator evaluator, SpreadPricer pricer, OdteSettings s,
            LocalTime close, JsonNode content, ArrayNode out) {
        for (DayData.RealPosition rp : day.positions()) {
            DayData.OpenPosition p = rp.position();
            SpreadDirection side = p.type() == OptionType.CALL ? SpreadDirection.BEAR_CALL : SpreadDirection.BULL_PUT;
            MarketView view = MarketView.at(day, rp.entryTime(), s, close);
            Decision d = evaluator.evaluate(view, TradingState.FLAT);
            ObjectNode row = out.addObject();
            row.put("date", day.date() == null ? null : day.date().toString());
            row.put("side", ResultJson.side(side));
            row.put("strikes", content.path("positions").path(rp.index()).path("strike").asText());
            row.put("entryTime", rp.entryTime().format(OdteSettings.HH_MM));
            row.put("realEntryPrice", p.entryPrice());
            if (view.spx().valid() && view.vix().valid()) {
                try {
                    double model = pricer.price(view.spx().value(), view.vix().value(), rp.entryTime(), side,
                            p.shortStrike(), p.longStrike());
                    row.put("modelPrice", model);
                    if (p.entryPrice() > 0) {
                        row.put("modelToReal", model / p.entryPrice());
                    }
                } catch (IllegalArgumentException e) {
                    row.putNull("modelPrice");
                }
            } else {
                row.putNull("modelPrice");
            }
            row.put("callScore", d.callScore());
            row.put("putScore", d.putScore());
            row.put("strategyDecision", d.decision());
            row.put("strategySide", ResultJson.side(d.side()));
            row.put("strategyReason", d.reason());
            row.put("sameSide", Decision.OPEN.equals(d.decision()) && d.side() == side);
            row.put("realPnl", realPnl(content.path("positions").path(rp.index())));
        }
    }

    private static Double realPnl(JsonNode position) {
        double total = 0;
        boolean any = false;
        for (JsonNode exit : position.path("exits")) {
            if (exit.path("pnl").isNumber()) {
                total += exit.get("pnl").doubleValue();
                any = true;
            }
        }
        return any ? total : null;
    }
}
