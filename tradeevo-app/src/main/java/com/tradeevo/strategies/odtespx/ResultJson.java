package com.tradeevo.strategies.odtespx;

import java.util.List;
import java.util.Map;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.SerializationFeature;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.JsonNodeFactory;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.tradeevo.core.rule.RuleConfig;
import com.tradeevo.core.rule.RuleSet;
import com.tradeevo.core.rule.UnknownPolicy;
import com.tradeevo.pricing.ResolvedPricer;
import com.tradeevo.pricing.SpreadDirection;
import com.tradeevo.strategies.odtespx.DayResult.DaySummary;

/** Turns results into the JSON of the run's details and assumptions (design §10). */
final class ResultJson {

    static final String ESTIMATES_WARNING = "prices and deltas are model estimates";
    private static final ObjectMapper MAPPER = new ObjectMapper().findAndRegisterModules()
            .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);
    private static final JsonNodeFactory F = JsonNodeFactory.instance;

    private ResultJson() {
    }

    static String side(SpreadDirection d) {
        return d == null ? null : d == SpreadDirection.BEAR_CALL ? "CALL" : "PUT";
    }

    static ObjectNode tree(Object value) {
        return MAPPER.valueToTree(value);
    }

    static ObjectNode trade(Trade t) {
        ObjectNode n = tree(t);
        n.remove("horizon");
        if (t.horizon() != null) {
            n.setAll(tree(t.horizon())); // flattened: every horizon field is a top-level trade field
        }
        n.put("side", side(t.side()));
        n.put("holdMinutes", t.holdMinutes());
        return n;
    }

    static ObjectNode trace(Decision d, java.time.LocalDate date) {
        ObjectNode n = F.objectNode();
        n.put("date", date == null ? null : date.toString());
        n.setAll(tree(d));
        n.put("side", side(d.side()));
        return n;
    }

    static ObjectNode summary(java.time.LocalDate date, DaySummary s) {
        ObjectNode n = tree(s);
        n.put("date", date.toString());
        return n;
    }

    static ObjectNode assumptions(OdteSettings s, ResolvedPricer pricer) {
        ObjectNode a = F.objectNode();
        a.set("pricing", pricer.parameters());
        a.put("pricingHash", com.tradeevo.core.json.CanonicalJson.sha256(pricer.parameters()));
        if (s.priceScenario() != null) {
            ObjectNode scenario = a.putObject("priceScenario");
            scenario.put("entryMultiplier", s.priceScenario().entryMultiplier());
            scenario.put("markMultiplier", s.priceScenario().markMultiplier());
        }
        if (s.stopTrigger() != StopTrigger.MARK) { // M011 X1; v3 manifests stay as they were
            a.put("stopTrigger", s.stopTrigger().name());
            a.put("stopTriggerRule", "a valid bar labelled at or after the entry time and at or before T - 5min "
                    + "reached the short strike (call: high >= short; put: low <= short); exit at the mark of that "
                    + "evaluation plus slippage");
        }
        if (s.strikeSelection() != StrikeSelection.DELTA) { // E023; v3 / v25 manifests stay as they were
            a.put("strikeSelection", s.strikeSelection().name());
            a.put("targetCredit", s.targetCredit());
            a.put("creditBandLow", s.creditBandLow());
            a.put("creditBandHigh", s.creditBandHigh());
        }
        if (s.exitTriggerBasis() != ExitTriggerBasis.MARK) {
            a.put("exitTriggerBasis", s.exitTriggerBasis().name());
        }
        a.put("prices", "model estimates, not real fills");
        a.put("deltas", "Black-Scholes delta with the pricing model's sigma");
        a.put("slippage", s.slippage());
        a.put("slippageUnit", "per spread per fill, against the seller");
        a.put("commission", s.commission());
        a.put("commissionUnit", "per contract per leg per fill");
        a.put("quantity", 1);
        a.put("candleRule", "t <= T - 5min");
        a.put("historyRule", "time <= T, before 16:00");
        a.put("gexRule", "market_summary.timestamp on the trading date and <= T, New York time");
        ObjectNode freshness = a.putObject("freshness");
        freshness.put("maxSpxAgeMinutes", s.maxSpxAgeMinutes());
        freshness.put("maxVixAgeMinutes", s.maxVixAgeMinutes());
        freshness.put("maxAddAgeMinutes", s.maxAddAgeMinutes());
        ObjectNode vix = a.putObject("vixValidation");
        vix.put("vixMin", s.vixMin());
        vix.put("vixMax", s.vixMax());
        vix.put("maxVixStepChange", s.maxVixStepChange());
        vix.put("rule", "each point checked once against itself and earlier points; outside [vixMin, vixMax] or a "
                + "jump beyond maxVixStepChange from the last accepted value is rejected; a jump is accepted as a new "
                + "level when the next point agrees with it; rejected points are skipped, and the last accepted value "
                + "keeps its own age");
        a.put("settlement", "intrinsic value at the day's last candle close when a spread cannot be priced again");
        return a;
    }

    /** Real-time details (design §10.4). */
    static ObjectNode realTime(Decision d, OdteSettings s, TradingState state, List<RuleSet.NamedRule> rules,
            Map<String, RuleConfig> configs) {
        ObjectNode n = F.objectNode();
        n.put("asOf", d.time().format(OdteSettings.HH_MM));
        n.put("decision", d.decision());
        n.put("side", side(d.side()));
        n.put("reason", d.reason());
        if (d.candidate() != null) {
            n.put("shortStrike", d.candidate().shortStrike());
            n.put("longStrike", d.candidate().longStrike());
            n.put("estimatedCredit", d.candidate().price());
            n.put("shortDelta", d.candidate().shortDelta());
        }
        n.put("callScore", d.callScore());
        n.put("putScore", d.putScore());
        n.put("threshold", s.scoreThreshold());
        ArrayNode items = n.putArray("items");
        for (RuleSet.NamedRule rule : rules) {
            items.add(item(rule, configs.get(rule.name()), d, s));
        }
        n.set("dataQuality", tree(d.quality()));
        n.set("facts", tree(d.facts()));
        n.set("candidates", tree(d.candidates()));
        TradingState.Position p = state.position();
        if (p != null) {
            ObjectNode pos = n.putObject("position");
            pos.put("side", side(p.direction()));
            pos.put("shortStrike", p.shortStrike());
            pos.put("longStrike", p.longStrike());
            pos.put("entryPrice", p.entryCredit());
            pos.put("entryTime", p.entryTime().format(OdteSettings.HH_MM));
            pos.put("quantity", p.quantity());
            if (d.markPrice() != null) {
                n.put("markPrice", d.markPrice());
                n.put("unrealizedPnl", (p.entryCredit() - (d.markPrice() + s.slippage())) * 100 * p.quantity());
            }
        }
        ArrayNode warnings = n.putArray("warnings");
        d.warnings().forEach(warnings::add);
        warnings.add(ESTIMATES_WARNING);
        if (d.confirmation() != null) {
            n.set("confirmation", tree(d.confirmation()));
        }
        return n;
    }

    /**
     * One rule's result explained: what it checks, the fact values it read at T, whether it matched (after its
     * {@code onUnknown} policy) and the points it added. {@code side} is call, put, both, gate or close. A CLOSE rule
     * is only evaluated while a position is held; otherwise its result is null.
     */
    private static ObjectNode item(RuleSet.NamedRule rule, RuleConfig config, Decision d, OdteSettings s) {
        String result = d.ruleResults().get(rule.name());
        boolean gate = !OdteSpxCreditSpreadStrategy.SCORE_ACTIONS.contains(rule.action()); // GATE or CLOSE: no points
        ObjectNode item = F.objectNode().put("rule", rule.name()).put("action", rule.action())
                .put("side", switch (rule.action()) {
                    case OdteSpxCreditSpreadStrategy.SCORE_CALL -> "call";
                    case OdteSpxCreditSpreadStrategy.SCORE_PUT -> "put";
                    case OdteSpxCreditSpreadStrategy.SCORE_BOTH -> "both";
                    case OdteSpxCreditSpreadStrategy.CLOSE -> "close";
                    default -> "gate";
                })
                .put("result", result);
        boolean matched = "TRUE".equals(result)
                || ("UNKNOWN".equals(result) && rule.onUnknown() == UnknownPolicy.MATCH);
        item.put("matched", matched);
        Integer points = s.points().get(rule.name());
        if (gate || points == null) {
            item.putNull("points");
            item.putNull("earned");
        } else {
            item.put("points", points);
            item.put("earned", matched ? points : 0);
        }
        item.put("onUnknown", rule.onUnknown().name());
        if (config != null) {
            item.putObject("condition").put("rule", config.rule()).set("params", config.params());
        }
        ObjectNode facts = item.putObject("facts");
        ArrayNode missing = item.putArray("missingFacts");
        rule.fields().stream().sorted().forEach(field -> {
            Object value = d.facts().get(field);
            if (value == null) {
                facts.putNull(field);
                missing.add(field);
            } else {
                facts.set(field, MAPPER.valueToTree(value));
            }
        });
        return item;
    }

    static ObjectNode qualityCounts(Map<String, Map<String, Integer>> counts) {
        return tree(counts);
    }
}
