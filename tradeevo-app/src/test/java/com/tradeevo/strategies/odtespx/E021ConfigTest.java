package com.tradeevo.strategies.odtespx;

import static com.tradeevo.AppTestSupport.json;
import static com.tradeevo.strategies.odtespx.EvaluatorEntryTest.CLOSE;
import static com.tradeevo.strategies.odtespx.EvaluatorEntryTest.DELTAS;
import static com.tradeevo.strategies.odtespx.OdteFixtures.candle;
import static com.tradeevo.strategies.odtespx.OdteFixtures.parse;
import static com.tradeevo.strategies.odtespx.OdteFixtures.t;
import static org.assertj.core.api.Assertions.assertThat;

import java.nio.file.Path;
import java.time.LocalDate;
import java.time.LocalTime;
import java.util.ArrayList;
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
import com.tradeevo.core.rule.RuleSet;
import com.tradeevo.core.strategy.RunMode;
import com.tradeevo.core.strategy.StrategyConfig;
import com.tradeevo.pricing.SpreadDirection;
import com.tradeevo.pricing.SpreadPricer;
import com.tradeevo.pricing.SpreadPricers;

/** M014 / E021: version 21 configs, the guard class, and the guard on fixture days, in replay and real time. */
class E021ConfigTest {

    static final Path DIR = AppTestSupport.STRATEGIES.resolve("odte-spx-credit-spread");
    static final Path E021 = DIR.resolve("experiments/E021");
    static final Path V21 = E021.resolve("odte-spx-credit-spread-v21.json");
    static final OpeningRangeGuardOdteStrategy GUARDED =
            new OpeningRangeGuardOdteStrategy(new SpreadPricers(AppTestSupport.PRICING_FILE, AppTestSupport.MAPPER));
    static final StrategyEngine GUARDED_ENGINE = StrategyEngine.create(List.of(GUARDED));
    static final String CLASS = "com.tradeevo.strategies.odtespx.OpeningRangeGuardOdteStrategy";
    static final String CALL_RULE = OpeningRangeGuardTest.CALL_RULE;
    static final String PUT_RULE = OpeningRangeGuardTest.PUT_RULE;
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

    static ObjectNode guardRule(String name, String op, String action) {
        ObjectNode r = AppTestSupport.MAPPER.createObjectNode();
        r.put("name", name).put("rule", "Compare");
        r.putObject("params").put("field", OpeningRange1000.SPX_VS_MID).put("operator", op).put("value", 0);
        r.put("action", action);
        return r;
    }

    static ObjectNode callGuard() {
        return guardRule(CALL_RULE, ">", OpeningRangeGuardPolicy.ACTION_CALL);
    }

    static ObjectNode putGuard() {
        return guardRule(PUT_RULE, "<", OpeningRangeGuardPolicy.ACTION_PUT);
    }

    // ---- configs --------------------------------------------------------------------------------------------------

    @Test
    void v21IsV3PlusTheTwoGuardRules() throws Exception {
        assertThat(GUARDED.validate(config(V21))).isEmpty();
        ObjectNode v3 = tree(DIR.resolve("odte-spx-credit-spread.json"));
        ObjectNode e = tree(V21);
        assertThat(e.path("id").asText()).isEqualTo("odte-spx-credit-spread");
        assertThat(e.path("version").asInt()).isEqualTo(21);
        assertThat(e.path("strategyClass").asText()).isEqualTo(CLASS);
        assertThat(e.path("dataset")).isEqualTo(v3.path("dataset"));
        assertThat(e.path("settings")).isEqualTo(v3.path("settings"));
        ArrayNode rules = v3.path("rules").deepCopy();
        rules.add(callGuard()).add(putGuard());
        assertThat(e.path("rules")).isEqualTo(rules);
    }

    @Test
    void pricingCellsDifferOnlyInTraceAndPriceScenario() throws Exception {
        ObjectNode base = tree(V21);
        assertThat(base.path("settings").path("trace").asBoolean()).isTrue();
        assertThat(base.path("settings").has("priceScenario")).isFalse();
        for (String[] c : CELLS) {
            Path p = E021.resolve("v21-" + c[0] + ".json");
            assertThat(GUARDED.validate(config(p))).as(p.toString()).isEmpty();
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
        }
    }

    @Test
    void theGuardClassRequiresOneRuleOfEachActionAndNoConfirmation() throws Exception {
        ObjectNode e = tree(V21);
        for (int drop : new int[] {1, 2}) {
            ObjectNode missing = e.deepCopy();
            ArrayNode r = (ArrayNode) missing.path("rules");
            r.remove(r.size() - drop);
            assertThat(GUARDED.validate(config(missing))).isNotEmpty();
        }
        ObjectNode two = e.deepCopy();
        ((ArrayNode) two.path("rules")).add(guardRule("or-mid-block-call-2", ">", OpeningRangeGuardPolicy.ACTION_CALL));
        assertThat(GUARDED.validate(config(two))).anyMatch(m -> m.contains(OpeningRangeGuardPolicy.ACTION_CALL));
        ObjectNode confirm = e.deepCopy();
        ((ObjectNode) confirm.path("settings")).put("entryConfirmationSteps", 2);
        assertThat(GUARDED.validate(config(confirm))).anyMatch(m -> m.contains("entryConfirmationSteps"));
        assertThat(OdteSpxCreditSpreadStrategyTest.STRATEGY.validate(config(V21))).isNotEmpty();
    }

    // ---- fixture days -------------------------------------------------------------------------------------------

    static RuleConfig rule(String name, String field, String op, String value, String action) {
        return new RuleConfig(name, "Compare",
                json("{'field':'" + field + "','operator':'" + op + "','value':" + value + "}"), action);
    }

    static RuleConfig asConfig(ObjectNode n) {
        return AppTestSupport.MAPPER.convertValue(n, RuleConfig.class);
    }

    /** Both sides score on VIX > 0; {@code side} gets 6 points and the other 2, so v3 opens {@code side} at 10:00. */
    static String settings(SpreadDirection side) {
        return side == SpreadDirection.BEAR_CALL ? "{'points':{'c':6,'p':2}}" : "{'points':{'c':2,'p':6}}";
    }

    static RuleSet rules(boolean guard) {
        List<RuleConfig> rules = new ArrayList<>();
        rules.add(rule("c", "vix", ">", "0", "SCORE_CALL"));
        rules.add(rule("p", "vix", ">", "0", "SCORE_PUT"));
        if (guard) {
            rules.add(asConfig(callGuard()));
            rules.add(asConfig(putGuard()));
        }
        return E019ConfigTest.ruleSet(rules);
    }

    /**
     * Opening bars 09:30 (unless {@code full} is false) to 09:55 spanning {@code low}..{@code high}, every bar closing
     * at 6000; flat 6000 from 10:00 to 16:00; VIX 20 and ADD 500 all day. SPX at 10:00 is the 09:55 close, 6000.
     */
    static ObjectNode day(boolean full, double high, double low) {
        ObjectNode day = OdteFixtures.day();
        for (LocalTime c = t(full ? "09:30" : "09:35"); !c.isAfter(t("09:55")); c = c.plusMinutes(5)) {
            candle(day, c.toString(), 6000, high, low, 6000, 6000);
        }
        OdteFixtures.flatCandles(day, "10:00", "16:00", 6000);
        OdteFixtures.flatPoints(day, "09:30", "15:55", 20, 500);
        return day;
    }

    static ObjectNode midBelow(boolean full) { // Mid 5995 < SPX 6000: a CALL is blocked
        return day(full, 6010, 5980);
    }

    static ObjectNode midAbove(boolean full) { // Mid 6005 > SPX 6000: a PUT is blocked
        return day(full, 6020, 5990);
    }

    static Evaluator evaluator(RuleSet rules, OdteSettings s, boolean guard) {
        SpreadPricer pricer = (spx, vix, now, d, shortK, longK) -> 1.00;
        StrikeSelector selector = new StrikeSelector(s, pricer, DELTAS);
        return guard ? new Evaluator(rules, s, selector, pricer, new OpeningRangeGuardPolicy(rules, s))
                : new Evaluator(rules, s, selector, pricer);
    }

    static DayResult replay(ObjectNode day, SpreadDirection side, boolean guard) {
        OdteSettings s = OdteFixtures.settings(settings(side));
        RuleSet rules = rules(guard);
        Evaluator ev = evaluator(rules, s, guard);
        return guard ? new BacktestReplay(ev, s, CLOSE, () -> new OpeningRangeGuard(CALL_RULE, PUT_RULE))
                .replay(parse(day)) : new BacktestReplay(ev, s, CLOSE).replay(parse(day));
    }

    static final List<String> ADDED = List.of(OpeningRange1000.TYPE, OpeningRange1000.STATUS,
            OpeningRange1000.REASON, OpeningRange1000.HIGH, OpeningRange1000.LOW, OpeningRange1000.MID,
            OpeningRange1000.WIDTH, OpeningRange1000.SPX_VS_MID, OpeningRange1000.POSITION, CALL_RULE, PUT_RULE);

    /** The JSON of a value without what E021 adds: the opening-range facts and the two guard rule results. */
    static JsonNode strip(Object value) {
        JsonNode n = AppTestSupport.MAPPER.valueToTree(value);
        removeAdded(n);
        return n;
    }

    private static void removeAdded(JsonNode n) {
        if (n instanceof ObjectNode o) {
            o.remove(ADDED);
        }
        n.forEach(E021ConfigTest::removeAdded);
    }

    static Decision at(DayResult r, String time) {
        return r.trace().stream().filter(d -> d.time().equals(t(time))).findFirst().orElseThrow();
    }

    @Test
    void aBlockedCallAt1000CancelsTheDayWithoutReplacement() {
        for (boolean full : List.of(true, false)) {
            DayResult v3 = replay(midBelow(full), SpreadDirection.BEAR_CALL, false);
            DayResult v21 = replay(midBelow(full), SpreadDirection.BEAR_CALL, true);
            assertThat(v3.trades()).hasSize(1);
            assertThat(v3.trades().get(0).entryTime()).isEqualTo(t("10:00"));
            Decision gated = at(v21, "10:00");
            assertThat(gated.decision()).isEqualTo(Decision.NO_TRADE);
            assertThat(gated.reason()).isEqualTo(OpeningRangeGuard.REASON_GUARD);
            assertThat(gated.facts().get(OpeningRange1000.TYPE)).isEqualTo(full ? "FULL" : "SHORT");
            assertThat(gated.ruleResults()).containsEntry(CALL_RULE, "TRUE").containsEntry(PUT_RULE, "FALSE");
            assertThat(v21.trace()).noneMatch(d -> Decision.OPEN.equals(d.decision()));
            assertThat(v21.trace()).anyMatch(d -> OpeningRangeGuard.REASON_CLOSED.equals(d.reason()));
            assertThat(v21.trades()).isEmpty();
            int idx = v21.trace().indexOf(gated);
            assertThat(strip(v21.trace().subList(0, idx))).isEqualTo(strip(v3.trace().subList(0, idx)));
        }
    }

    @Test
    void aBlockedPutIsSymmetric() {
        DayResult v21 = replay(midAbove(true), SpreadDirection.BULL_PUT, true);
        Decision gated = at(v21, "10:00");
        assertThat(gated.reason()).isEqualTo(OpeningRangeGuard.REASON_GUARD);
        assertThat(gated.ruleResults()).containsEntry(PUT_RULE, "TRUE").containsEntry(CALL_RULE, "FALSE");
        assertThat(v21.trades()).isEmpty();
    }

    @Test
    void aKeptTradeIsV3sTradeFieldForField() {
        Object[][] kept = {{midAbove(true), SpreadDirection.BEAR_CALL}, {midAbove(false), SpreadDirection.BEAR_CALL},
                {midBelow(true), SpreadDirection.BULL_PUT}, {day(true, 6010, 5990), SpreadDirection.BEAR_CALL},
                {day(true, 6010, 5990), SpreadDirection.BULL_PUT}}; // the last two: SPX exactly at Mid
        for (Object[] k : kept) {
            ObjectNode day = (ObjectNode) k[0];
            SpreadDirection side = (SpreadDirection) k[1];
            DayResult v3 = replay(day, side, false);
            DayResult v21 = replay(day, side, true);
            assertThat(v3.trades()).as(side.toString()).hasSize(1);
            assertThat(strip(v21.trades())).isEqualTo(strip(v3.trades()));
            assertThat(strip(v21.trace())).isEqualTo(strip(v3.trace()));
            assertThat(strip(v21.summary())).isEqualTo(strip(v3.summary()));
        }
        Decision tie = at(replay(day(true, 6010, 5990), SpreadDirection.BEAR_CALL, true), "10:00");
        assertThat(tie.facts().get(OpeningRange1000.POSITION)).isEqualTo("MID");
        assertThat(tie.ruleResults()).containsEntry(CALL_RULE, "FALSE").containsEntry(PUT_RULE, "FALSE");
    }

    @Test
    void anUnknownRangeKeepsV3sDecisionAndRecordsWhy() {
        ObjectNode day = midBelow(true);
        ((ObjectNode) OdteFixtures.candles(day).get(2)).put("h", 1.0); // 09:40: h < l
        DayResult v3 = replay(day, SpreadDirection.BEAR_CALL, false);
        DayResult v21 = replay(day, SpreadDirection.BEAR_CALL, true);
        Decision ten = at(v21, "10:00");
        assertThat(ten.decision()).isEqualTo(Decision.OPEN);
        assertThat(ten.facts().get(OpeningRange1000.STATUS)).isEqualTo("UNKNOWN");
        assertThat(ten.facts().get(OpeningRange1000.REASON)).isEqualTo("INVALID_BAR");
        assertThat(ten.ruleResults()).containsEntry(CALL_RULE, "UNKNOWN");
        assertThat(strip(v21.trades())).isEqualTo(strip(v3.trades()));
    }

    // ---- through the engine -------------------------------------------------------------------------------------

    static ObjectNode engineConfig(SpreadDirection side, boolean guard) throws Exception {
        ObjectNode n = tree(V21);
        ObjectNode s = (ObjectNode) n.path("settings");
        s.set("points", json(settings(side)).path("points"));
        s.put("trace", true);
        ArrayNode rules = n.putArray("rules");
        rules.add(AppTestSupport.MAPPER.valueToTree(rule("c", "vix", ">", "0", "SCORE_CALL")));
        rules.add(AppTestSupport.MAPPER.valueToTree(rule("p", "vix", ">", "0", "SCORE_PUT")));
        if (guard) {
            rules.add(callGuard()).add(putGuard());
        } else {
            n.put("strategyClass", OdteSpxCreditSpreadStrategy.class.getName()).put("version", 3);
        }
        return n;
    }

    static ObjectNode dated(ObjectNode day, String date) {
        day.put("timestamp", date + " 16:00 ET");
        ((ObjectNode) day.path("market_summary")).put("timestamp", date + "T08:00:00-04:00");
        return day;
    }

    @Test
    void theEngineBacktestGuardsPerDay() throws Exception {
        LocalDate d1 = LocalDate.of(2026, 4, 2);
        LocalDate d2 = LocalDate.of(2026, 4, 3);
        RunRecord r = GUARDED_ENGINE.run(config(engineConfig(SpreadDirection.BEAR_CALL, true)),
                List.of(new DataFile(d1, dated(midBelow(false), "2026-04-02")),
                        new DataFile(d2, dated(midAbove(true), "2026-04-03"))),
                RunMode.BACKTEST, d1, d2);
        assertThat(r.status()).as(r.error()).isEqualTo(RunStatus.COMPLETED);
        List<String> tradeDates = new ArrayList<>();
        r.details().path("trades").forEach(x -> tradeDates.add(x.path("date").asText()));
        assertThat(tradeDates).containsExactly("2026-04-03");
        JsonNode gated = null;
        for (JsonNode x : r.details().path("trace")) {
            if (OpeningRangeGuard.REASON_GUARD.equals(x.path("reason").asText())) {
                gated = x;
            }
        }
        assertThat(gated).isNotNull();
        assertThat(gated.path("date").asText()).isEqualTo("2026-04-02");
        assertThat(gated.path("time").asText()).startsWith("10:00");
        assertThat(gated.at("/facts/" + OpeningRange1000.TYPE).asText()).isEqualTo("SHORT");
        assertThat(gated.at("/facts/" + OpeningRange1000.MID).decimalValue()).isEqualByComparingTo("5995");
        assertThat(gated.at("/ruleResults/" + CALL_RULE).asText()).isEqualTo("TRUE");
    }

    static JsonNode evaluate(boolean guard, ObjectNode day, String asOf) throws Exception {
        ObjectNode n = engineConfig(SpreadDirection.BEAR_CALL, guard);
        ((ObjectNode) n.path("settings")).put("asOf", asOf).put("trace", false);
        StrategyEngine engine = guard ? GUARDED_ENGINE : OdteSpxCreditSpreadStrategyTest.ENGINE;
        RunRecord r = engine.run(config(n), List.of(new DataFile(null, day)), RunMode.EVALUATION, null, null);
        assertThat(r.status()).as(r.error()).isEqualTo(RunStatus.COMPLETED);
        return r.details();
    }

    @Test
    void realTimeAgreesWithTheReplay() throws Exception {
        ObjectNode blocked = midBelow(true);
        assertThat(evaluate(false, blocked, "10:00").path("decision").asText()).isEqualTo("OPEN");
        JsonNode at10 = evaluate(true, blocked, "10:00");
        assertThat(at10.path("decision").asText()).isEqualTo("NO_TRADE");
        assertThat(at10.path("reason").asText()).isEqualTo(OpeningRangeGuard.REASON_GUARD);
        JsonNode at1002 = evaluate(true, blocked, "10:02"); // off grid: the 10:00 step was blocked, the day is closed
        assertThat(at1002.path("decision").asText()).isEqualTo("NO_TRADE");
        assertThat(at1002.path("reason").asText()).isEqualTo(OpeningRangeGuard.REASON_CLOSED);

        ObjectNode kept = midAbove(true);
        JsonNode v3 = evaluate(false, kept, "10:00");
        JsonNode v21 = evaluate(true, kept, "10:00");
        assertThat(v21.path("decision").asText()).isEqualTo("OPEN");
        for (String f : List.of("decision", "reason", "side", "candidate")) {
            assertThat(v21.path(f)).as(f).isEqualTo(v3.path(f));
        }
    }

    @Test
    void theAddedFactsDoNotChangeV3sRuleResultsOrScores() {
        RuleSet rules = rules(true);
        OdteSettings s = OdteFixtures.settings(settings(SpreadDirection.BEAR_CALL));
        Map<String, Object> facts = new java.util.LinkedHashMap<>(Map.of("vix", 20.0, "spx", 6000.0));
        EntryPolicy.Step v3 = new ScoreEntryPolicy(rules, s).evaluate(null, new java.util.LinkedHashMap<>(facts));
        EntryPolicy.Step g = new OpeningRangeGuardPolicy(rules, s).withGuard(
                new ScoreEntryPolicy(rules, s).evaluate(null, facts), facts);
        assertThat(g.callScore()).isEqualTo(v3.callScore());
        assertThat(g.putScore()).isEqualTo(v3.putScore());
        assertThat(g.ruleResults()).containsEntry(CALL_RULE, "UNKNOWN").containsEntry(PUT_RULE, "UNKNOWN");
        Map<String, String> rest = new java.util.LinkedHashMap<>(g.ruleResults());
        rest.remove(CALL_RULE);
        rest.remove(PUT_RULE);
        assertThat(rest).isEqualTo(v3.ruleResults());
    }
}
