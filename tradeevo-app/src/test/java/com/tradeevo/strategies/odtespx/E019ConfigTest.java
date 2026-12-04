package com.tradeevo.strategies.odtespx;

import static com.tradeevo.AppTestSupport.json;
import static com.tradeevo.strategies.odtespx.EvaluatorEntryTest.CLOSE;
import static com.tradeevo.strategies.odtespx.EvaluatorEntryTest.DELTAS;
import static com.tradeevo.strategies.odtespx.OdteFixtures.candle;
import static com.tradeevo.strategies.odtespx.OdteFixtures.flatDay;
import static com.tradeevo.strategies.odtespx.OdteFixtures.parse;
import static com.tradeevo.strategies.odtespx.OdteFixtures.point;
import static com.tradeevo.strategies.odtespx.OdteFixtures.t;
import static org.assertj.core.api.Assertions.assertThat;

import java.nio.file.Path;
import java.time.LocalTime;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;

import org.junit.jupiter.api.Test;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.tradeevo.AppTestSupport;
import com.tradeevo.core.data.DataFile;
import com.tradeevo.core.engine.RunRecord;
import com.tradeevo.core.engine.RunStatus;
import com.tradeevo.core.engine.StrategyEngine;
import com.tradeevo.core.rule.RuleConfig;
import com.tradeevo.core.rule.RuleFactory;
import com.tradeevo.core.rule.RuleRegistry;
import com.tradeevo.core.rule.RuleSet;
import com.tradeevo.core.rule.types.CoreRuleTypes;
import com.tradeevo.core.strategy.RunMode;
import com.tradeevo.core.strategy.StrategyConfig;
import com.tradeevo.pricing.SpreadPricer;
import com.tradeevo.pricing.SpreadPricers;

/** M009 / E019: version 19 configs, the two arms, their pricing cells, the gate class and the gate on fixture days. */
class E019ConfigTest {

    static final Path DIR = AppTestSupport.STRATEGIES.resolve("odte-spx-credit-spread");
    static final Path E019 = DIR.resolve("experiments/E019");
    static final Path V19 = E019.resolve("odte-spx-credit-spread-v19.json");
    static final ExpansionGateOdteStrategy GATED =
            new ExpansionGateOdteStrategy(new SpreadPricers(AppTestSupport.PRICING_FILE, AppTestSupport.MAPPER));
    static final StrategyEngine GATED_ENGINE = StrategyEngine.create(List.of(GATED));
    static final String CLASS = "com.tradeevo.strategies.odtespx.ExpansionGateOdteStrategy";
    static final String GATE = "expansion-gate";
    static final String[][] CELLS = E018ConfigTest.CELLS;

    static ObjectNode tree(Path p) throws Exception {
        return (ObjectNode) AppTestSupport.MAPPER.readTree(p.toFile());
    }

    static StrategyConfig config(Path p) throws Exception {
        return AppTestSupport.MAPPER.readValue(p.toFile(), StrategyConfig.class);
    }

    static StrategyConfig config(ObjectNode n) throws Exception {
        return AppTestSupport.MAPPER.treeToValue(n, StrategyConfig.class);
    }

    static ObjectNode compare(String field, String op, String value) {
        ObjectNode r = AppTestSupport.MAPPER.createObjectNode();
        r.put("rule", "Compare");
        ObjectNode params = r.putObject("params");
        params.put("field", field).put("operator", op);
        try {
            params.set("value", AppTestSupport.MAPPER.readTree(value));
        } catch (Exception e) {
            throw new IllegalArgumentException(value, e);
        }
        return r;
    }

    static ObjectNode gateRule(ObjectNode condition) {
        ObjectNode r = AppTestSupport.MAPPER.createObjectNode();
        r.put("name", GATE);
        r.setAll(condition);
        r.put("action", "EXPANSION_BLOCK");
        return r;
    }

    static final ObjectNode RANGE = compare("rangeEm", ">=", "1.6");
    static final ObjectNode VIX_UP = compare("vixChange", ">", "0");

    static ObjectNode e019Gate() {
        ObjectNode all = AppTestSupport.MAPPER.createObjectNode();
        all.put("rule", "All");
        all.putObject("params").putArray("rules").add(RANGE.deepCopy()).add(VIX_UP.deepCopy());
        return gateRule(all);
    }

    @Test
    void v19IsV3PlusTheGateRule() throws Exception {
        assertThat(GATED.validate(config(V19))).isEmpty();
        ObjectNode v3 = tree(DIR.resolve("odte-spx-credit-spread.json"));
        ObjectNode e = tree(V19);
        assertThat(e.path("id").asText()).isEqualTo("odte-spx-credit-spread");
        assertThat(e.path("version").asInt()).isEqualTo(19);
        assertThat(e.path("strategyClass").asText()).isEqualTo(CLASS);
        assertThat(e.path("dataset")).isEqualTo(v3.path("dataset"));
        assertThat(e.path("settings")).isEqualTo(v3.path("settings"));
        ArrayNode rules = v3.path("rules").deepCopy();
        rules.add(e019Gate());
        assertThat(e.path("rules")).isEqualTo(rules);
    }

    @Test
    void eachArmDiffersFromV19OnlyInTheGateRule() throws Exception {
        ObjectNode base = tree(V19);
        Map<String, ObjectNode> gates = Map.of("A1", gateRule(RANGE.deepCopy()), "A2", gateRule(VIX_UP.deepCopy()));
        for (String arm : List.of("A1", "A2")) {
            Path p = E019.resolve("v19-" + arm + ".json");
            assertThat(GATED.validate(config(p))).as(arm).isEmpty();
            ObjectNode a = tree(p);
            ArrayNode rules = (ArrayNode) a.path("rules");
            assertThat(rules.get(rules.size() - 1)).as(arm).isEqualTo(gates.get(arm));
            ObjectNode x = a.deepCopy();
            ObjectNode y = base.deepCopy();
            for (ObjectNode n : List.of(x, y)) {
                n.remove("description");
                ArrayNode r = (ArrayNode) n.path("rules");
                r.remove(r.size() - 1);
            }
            assertThat(x).as(arm).isEqualTo(y);
        }
    }

    @Test
    void pricingCellsDifferOnlyInTraceAndPriceScenario() throws Exception {
        int cells = 0;
        for (String prefix : List.of("v19", "v19-A1", "v19-A2")) {
            Path basePath = "v19".equals(prefix) ? V19 : E019.resolve(prefix + ".json");
            ObjectNode base = tree(basePath);
            assertThat(base.path("settings").path("trace").asBoolean()).as(prefix).isTrue();
            assertThat(base.path("settings").has("priceScenario")).as(prefix).isFalse();
            for (String[] c : CELLS) {
                Path p = E019.resolve(prefix + "-" + c[0] + ".json");
                assertThat(GATED.validate(config(p))).as(p.toString()).isEmpty();
                ObjectNode cell = tree(p);
                JsonNode ps = cell.path("settings").path("priceScenario");
                assertThat(ps.path("entryMultiplier").asDouble()).isEqualTo(Double.parseDouble(c[1]));
                assertThat(ps.path("markMultiplier").asDouble()).isEqualTo(Double.parseDouble(c[2]));
                assertThat(cell.path("settings").path("trace").asBoolean(true)).isFalse();
                ObjectNode a = cell.deepCopy();
                ((ObjectNode) a.path("settings")).remove(Set.of("trace", "priceScenario"));
                ObjectNode b = base.deepCopy();
                ((ObjectNode) b.path("settings")).remove(Set.of("trace", "priceScenario"));
                assertThat(a).as(p.toString()).isEqualTo(b);
                cells++;
            }
        }
        assertThat(cells).isEqualTo(9);
    }

    @Test
    void theGateClassRequiresExactlyOneGateRuleAndNoConfirmation() throws Exception {
        ObjectNode e = tree(V19);
        ObjectNode none = e.deepCopy();
        ArrayNode noneRules = (ArrayNode) none.path("rules");
        noneRules.remove(noneRules.size() - 1);
        assertThat(GATED.validate(config(none))).anyMatch(m -> m.contains("EXPANSION_BLOCK"));
        ObjectNode two = e.deepCopy();
        ObjectNode second = gateRule(RANGE.deepCopy());
        second.put("name", "expansion-gate-2");
        ((ArrayNode) two.path("rules")).add(second);
        assertThat(GATED.validate(config(two))).anyMatch(m -> m.contains("EXPANSION_BLOCK"));
        ObjectNode confirm = e.deepCopy();
        ((ObjectNode) confirm.path("settings")).put("entryConfirmationSteps", 2);
        assertThat(GATED.validate(config(confirm))).anyMatch(m -> m.contains("entryConfirmationSteps"));
        assertThat(OdteSpxCreditSpreadStrategyTest.STRATEGY.validate(config(V19))).isNotEmpty();
    }

    static RuleSet ruleSet(List<RuleConfig> rules) {
        return new RuleFactory(new RuleRegistry(CoreRuleTypes.builtIns())).buildRuleSet(rules);
    }

    static RuleSet v19Rules(Path p) throws Exception {
        return ruleSet(config(p).rules());
    }

    @Test
    void theGateRuleIsUnknownWhenVixChangeIsMissing() throws Exception {
        RuleSet rules = v19Rules(V19);
        OdteSettings s = OdteSettings.parse(config(V19).settingsOrEmpty());
        Map<String, Object> facts = new LinkedHashMap<>(Map.of("vix", 20.0, "spx", 6000.0, "rangeEm", 2.0));
        EntryPolicy.Step v3 = new ScoreEntryPolicy(rules, s).evaluate(null, new LinkedHashMap<>(facts));
        EntryPolicy.Step g = new ExpansionGatePolicy(rules, s).withGate(
                new ScoreEntryPolicy(rules, s).evaluate(null, facts), facts);
        assertThat(g.ruleResults().get(GATE)).isEqualTo("UNKNOWN");
        assertThat(g.callScore()).isEqualTo(v3.callScore());
        assertThat(g.putScore()).isEqualTo(v3.putScore());
        Map<String, String> rest = new LinkedHashMap<>(g.ruleResults());
        rest.remove(GATE);
        assertThat(rest).isEqualTo(v3.ruleResults());
    }

    @Test
    void aMissingVixChangeWithASmallRangeKeepsTheOpenAndTheRuleIsFalse() throws Exception {
        RuleSet rules = v19Rules(V19);
        OdteSettings s = OdteSettings.parse(config(V19).settingsOrEmpty());
        Map<String, Object> facts = new LinkedHashMap<>(Map.of("vix", 20.0, "rangeEm", 1.2));
        EntryPolicy.Step g = new ExpansionGatePolicy(rules, s).withGate(
                new ScoreEntryPolicy(rules, s).evaluate(null, facts), facts);
        assertThat(g.ruleResults().get(GATE)).isEqualTo("FALSE");
        Decision open = ExpansionGateTest.decision("10:00", Decision.OPEN, g.ruleResults().get(GATE));
        assertThat(new ExpansionGate(GATE).apply(open)).isSameAs(open);
    }

    // ---- fixture days -------------------------------------------------------------------------------------------

    static final String SETTINGS = "{'points':{'c':6,'p':2}}";

    static RuleConfig rule(String name, String field, String op, String value, String action) {
        return new RuleConfig(name, "Compare",
                json("{'field':'" + field + "','operator':'" + op + "','value':" + value + "}"), action);
    }

    static RuleConfig v19GateConfig() throws Exception {
        List<RuleConfig> rules = config(V19).rules();
        return rules.get(rules.size() - 1);
    }

    /** Call scores 6 when {@code callField} > 0, put scores 2 when VIX > 0; with the gate when {@code gate}. */
    static RuleSet fixtureRules(String callField, boolean gate) throws Exception {
        List<RuleConfig> rules = new ArrayList<>();
        rules.add(rule("c", callField, ">", "0", "SCORE_CALL"));
        rules.add(rule("p", "vix", ">", "0", "SCORE_PUT"));
        if (gate) {
            rules.add(v19GateConfig());
        }
        return ruleSet(rules);
    }

    /**
     * SPX: candles 09:35-09:55 swing 5970-6030 around 6000 (rangeEm well above 1.6 at 10:00 and for a while after),
     * then flat at 6000 to 16:00. VIX 20 until {@code vixRise} (exclusive), 20.2 from it; ADD 500.
     */
    static ObjectNode wideDay(String vixRise) {
        ObjectNode day = OdteFixtures.day();
        for (LocalTime c = t("09:35"); !c.isAfter(t("16:00")); c = c.plusMinutes(5)) {
            boolean wide = c.isBefore(t("10:00"));
            candle(day, c.toString(), 6000, wide ? 6030 : 6000, wide ? 5970 : 6000, 6000, 6000);
        }
        for (LocalTime p = t("09:30"); !p.isAfter(t("15:55")); p = p.plusMinutes(5)) {
            point(day, p.toString(), p.isBefore(t(vixRise)) ? 20.0 : 20.2, 500.0);
        }
        return day;
    }

    static Evaluator evaluator(RuleSet rules, OdteSettings s, boolean gate) {
        SpreadPricer pricer = (spx, vix, now, d, shortK, longK) -> 1.00;
        StrikeSelector selector = new StrikeSelector(s, pricer, DELTAS);
        return gate ? new Evaluator(rules, s, selector, pricer, new ExpansionGatePolicy(rules, s))
                : new Evaluator(rules, s, selector, pricer);
    }

    static DayResult replay(DayData day, String callField, boolean gate) throws Exception {
        OdteSettings s = OdteFixtures.settings(SETTINGS);
        RuleSet rules = fixtureRules(callField, gate);
        Evaluator ev = evaluator(rules, s, gate);
        return gate ? new BacktestReplay(ev, s, CLOSE, () -> new ExpansionGate(GATE)).replay(day)
                : new BacktestReplay(ev, s, CLOSE).replay(day);
    }

    /** The JSON of a value without the two entries E019 adds: the fact rangeEm and the gate's rule result. */
    static JsonNode strip(Object value) {
        JsonNode n = AppTestSupport.MAPPER.valueToTree(value);
        removeAdded(n);
        return n;
    }

    private static void removeAdded(JsonNode n) {
        if (n instanceof ObjectNode o) {
            o.remove(List.of("rangeEm", GATE));
        }
        n.forEach(E019ConfigTest::removeAdded);
    }

    @Test
    void aGatedFixtureDayMatchesV3UntilTheGate() throws Exception {
        DayData day = parse(wideDay("10:25"));
        DayResult v3 = replay(day, "vixChange", false);
        DayResult v19 = replay(day, "vixChange", true);
        assertThat(v3.trades()).hasSize(1);
        LocalTime at = v3.trades().get(0).entryTime();
        assertThat(at).isAfter(t("10:00")); // so that there are steps before the gate
        int idx = -1;
        for (int i = 0; i < v19.trace().size(); i++) {
            if (v19.trace().get(i).time().equals(at)) {
                idx = i;
            }
        }
        Decision gated = v19.trace().get(idx);
        assertThat(((Number) gated.facts().get("rangeEm")).doubleValue()).isGreaterThanOrEqualTo(1.6);
        assertThat(((Number) gated.facts().get("vixChange")).doubleValue()).isPositive();
        assertThat(gated.ruleResults().get(GATE)).isEqualTo("TRUE");
        assertThat(v19.trace().subList(0, idx)).anyMatch(d -> "FALSE".equals(d.ruleResults().get(GATE))
                && ((Number) d.facts().get("rangeEm")).doubleValue() >= 1.6); // expanding without an OPEN

        assertThat(strip(v19.trace().subList(0, idx))).isEqualTo(strip(v3.trace().subList(0, idx)));
        assertThat(gated.decision()).isEqualTo(Decision.NO_TRADE);
        assertThat(gated.reason()).isEqualTo(ExpansionGate.REASON_GATE);
        assertThat(v19.trace().subList(idx, v19.trace().size())).noneMatch(d -> Decision.OPEN.equals(d.decision()));
        assertThat(v19.trades()).isEmpty();
    }

    @Test
    void anUngatedFixtureDayEqualsV3() throws Exception {
        DayData day = parse(flatDay());
        DayResult v3 = replay(day, "vix", false);
        DayResult v19 = replay(day, "vix", true);
        assertThat(v3.trades()).hasSize(1);
        assertThat(v19.trace()).anyMatch(d -> "FALSE".equals(d.ruleResults().get(GATE)));
        assertThat(strip(v19.trace())).isEqualTo(strip(v3.trace()));
        assertThat(strip(v19.trades())).isEqualTo(strip(v3.trades()));
        assertThat(strip(v19.summary())).isEqualTo(strip(v3.summary()));
    }

    // ---- real time, through the engine ----------------------------------------------------------------------------

    /** v19 with the fixture rules (call on vixChange > 0) and points, real-time at {@code asOf}. */
    static StrategyConfig realTime(boolean gate, String asOf) throws Exception {
        ObjectNode n = tree(V19);
        ObjectNode s = (ObjectNode) n.path("settings");
        s.set("points", json(SETTINGS).path("points"));
        s.put("asOf", asOf).put("trace", false);
        ArrayNode rules = n.putArray("rules");
        rules.add(AppTestSupport.MAPPER.valueToTree(rule("c", "vixChange", ">", "0", "SCORE_CALL")));
        rules.add(AppTestSupport.MAPPER.valueToTree(rule("p", "vix", ">", "0", "SCORE_PUT")));
        if (gate) {
            rules.add(e019Gate());
        } else {
            n.put("strategyClass", OdteSpxCreditSpreadStrategy.class.getName()).put("version", 3);
        }
        return config(n);
    }

    static JsonNode evaluate(boolean gate, ObjectNode day, String asOf) throws Exception {
        StrategyEngine engine = gate ? GATED_ENGINE : OdteSpxCreditSpreadStrategyTest.ENGINE;
        RunRecord r = engine.run(realTime(gate, asOf), List.of(new DataFile(null, day)), RunMode.EVALUATION, null,
                null);
        assertThat(r.status()).as(r.error()).isEqualTo(RunStatus.COMPLETED);
        return r.details();
    }

    @Test
    void realTimeLateInTheDayReturnsInsteadOfLooping() throws Exception {
        ObjectNode day = wideDay("09:35");
        for (String asOf : List.of("23:58", "23:55", "15:30")) {
            JsonNode d = org.junit.jupiter.api.Assertions.assertTimeoutPreemptively(java.time.Duration.ofSeconds(20),
                    () -> evaluate(true, day, asOf), asOf);
            assertThat(d.path("decision").asText()).as(asOf).isNotEqualTo("OPEN");
        }
    }

    /** VIX 20 at 09:30 and 20.2 from 09:35, SPX flat at 6000 (rangeEm 0): v3 opens at 10:00 and the gate is FALSE. */
    static ObjectNode quietRisingDay(String date) {
        ObjectNode day = OdteFixtures.day();
        day.put("timestamp", date + " 16:00 ET");
        ((ObjectNode) day.path("market_summary")).put("timestamp", date + "T08:00:00-04:00");
        OdteFixtures.flatCandles(day, "09:35", "16:00", 6000);
        for (LocalTime p = t("09:30"); !p.isAfter(t("15:55")); p = p.plusMinutes(5)) {
            point(day, p.toString(), p.isBefore(t("09:35")) ? 20.0 : 20.2, 500.0);
        }
        return day;
    }

    @Test
    void theEngineBacktestGatesPerDayAndWritesTheGateToTheTrace() throws Exception {
        ObjectNode n = tree(V19);
        ObjectNode s = (ObjectNode) n.path("settings");
        s.set("points", json(SETTINGS).path("points"));
        s.put("trace", true);
        ArrayNode rules = n.putArray("rules");
        rules.add(AppTestSupport.MAPPER.valueToTree(rule("c", "vixChange", ">", "0", "SCORE_CALL")));
        rules.add(AppTestSupport.MAPPER.valueToTree(rule("p", "vix", ">", "0", "SCORE_PUT")));
        rules.add(e019Gate());
        java.time.LocalDate d1 = java.time.LocalDate.of(2026, 4, 2);
        java.time.LocalDate d2 = java.time.LocalDate.of(2026, 4, 3);
        RunRecord r = GATED_ENGINE.run(config(n), List.of(new DataFile(d1, wideDay("10:25")),
                new DataFile(d2, quietRisingDay("2026-04-03"))), RunMode.BACKTEST, d1, d2);
        assertThat(r.status()).as(r.error()).isEqualTo(RunStatus.COMPLETED);
        JsonNode d = r.details();
        List<String> tradeDates = new ArrayList<>();
        d.path("trades").forEach(x -> tradeDates.add(x.path("date").asText()));
        assertThat(tradeDates).containsExactly("2026-04-03"); // a new gate per day: day 1's gate does not close day 2

        List<JsonNode> day1 = new ArrayList<>();
        d.path("trace").forEach(x -> {
            if ("2026-04-02".equals(x.path("date").asText())) {
                day1.add(x);
            }
        });
        JsonNode gated = day1.stream().filter(x -> ExpansionGate.REASON_GATE.equals(x.path("reason").asText()))
                .findFirst().orElseThrow();
        assertThat(gated.path("decision").asText()).isEqualTo("NO_TRADE");
        assertThat(gated.at("/ruleResults/" + GATE).asText()).isEqualTo("TRUE");
        assertThat(gated.at("/facts/rangeEm").asDouble()).isGreaterThanOrEqualTo(1.6);
        assertThat(day1).anyMatch(x -> ExpansionGate.REASON_CLOSED.equals(x.path("reason").asText()));
        assertThat(day1).noneMatch(x -> "OPEN".equals(x.path("decision").asText()));
        JsonNode open2 = null;
        for (JsonNode x : d.path("trace")) {
            if ("2026-04-03".equals(x.path("date").asText()) && "OPEN".equals(x.path("decision").asText())) {
                open2 = x;
            }
        }
        assertThat(open2).isNotNull();
        assertThat(open2.at("/ruleResults/" + GATE).asText()).isEqualTo("FALSE");
    }

    @Test
    void realTimeOffGridOpenAfterAGatedGridStepIsBlocked() throws Exception {
        ObjectNode day = wideDay("09:35");
        assertThat(evaluate(false, day, "10:00").path("decision").asText()).isEqualTo("OPEN");
        assertThat(evaluate(false, day, "10:02").path("decision").asText()).isEqualTo("OPEN");
        JsonNode at10 = evaluate(true, day, "10:00");
        assertThat(at10.path("decision").asText()).isEqualTo("NO_TRADE");
        assertThat(at10.path("reason").asText()).isEqualTo(ExpansionGate.REASON_GATE);
        JsonNode at1002 = evaluate(true, day, "10:02");
        assertThat(at1002.path("decision").asText()).isEqualTo("NO_TRADE");
        assertThat(at1002.path("reason").asText()).isEqualTo(ExpansionGate.REASON_CLOSED);

        ObjectNode held = wideDay("09:35");
        held.withArray("positions").addObject().put("status", "OPEN").put("optionType", "CALL")
                .put("strike", "6080/6090").put("quantityRemaining", 1).put("quantityInitial", 1)
                .put("entryPrice", 1.00).put("entryTime", "2026-04-02T10:00");
        JsonNode v3 = evaluate(false, held, "10:02");
        JsonNode v19 = evaluate(true, held, "10:02");
        assertThat(v3.path("decision").asText()).isIn("HOLD", "CLOSE");
        for (String f : List.of("decision", "reason", "side", "markPrice", "unrealizedPnl")) {
            assertThat(v19.path(f)).as(f).isEqualTo(v3.path(f));
        }
    }
}
