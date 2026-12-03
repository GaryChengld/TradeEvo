package com.tradeevo.strategies.odtespx;

import static org.assertj.core.api.Assertions.assertThat;

import java.nio.file.Path;
import java.util.List;
import java.util.Map;
import java.util.Set;

import org.junit.jupiter.api.Test;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.tradeevo.AppTestSupport;
import com.tradeevo.core.engine.StrategyEngine;
import com.tradeevo.core.strategy.StrategyConfig;
import com.tradeevo.pricing.SpreadPricers;

/** M008 / E018: version 18 configs, the five ablation arms and their pricing cells. */
class E018ConfigTest {

    static final Path DIR = AppTestSupport.STRATEGIES.resolve("odte-spx-credit-spread");
    static final Path E018 = DIR.resolve("experiments/E018");
    static final ModularOdteStrategy MODULAR =
            new ModularOdteStrategy(new SpreadPricers(AppTestSupport.PRICING_FILE, AppTestSupport.MAPPER));
    static final String CLASS = "com.tradeevo.strategies.odtespx.ModularOdteStrategy";
    static final List<String> ARMS = List.of("A1", "A2", "A3", "A4", "A5");
    static final String[][] CELLS = {{"a0.6-b0.6", "0.6", "0.6"}, {"a0.6-b1.0", "0.6", "1.0"}, {"a1.0-b0.6", "1.0", "0.6"}};

    static ObjectNode tree(Path p) throws Exception {
        return (ObjectNode) AppTestSupport.MAPPER.readTree(p.toFile());
    }

    static StrategyConfig config(Path p) throws Exception {
        return AppTestSupport.MAPPER.readValue(p.toFile(), StrategyConfig.class);
    }

    /** {@code value} is the JSON literal as written in the config ("0", "2.5", "1.0"). */
    static ObjectNode rule(String name, String field, String op, String value, String action) {
        ObjectNode r = AppTestSupport.MAPPER.createObjectNode();
        r.put("name", name).put("rule", "Compare");
        ObjectNode params = r.putObject("params");
        params.put("field", field).put("operator", op);
        try {
            params.set("value", AppTestSupport.MAPPER.readTree(value));
        } catch (Exception e) {
            throw new IllegalArgumentException(value, e);
        }
        r.put("action", action);
        return r;
    }

    static final ObjectNode STATE = rule("state-stressed", "rangeEm", ">=", "2.5", "STATE_BLOCK");
    static final ObjectNode DIR_PUT = rule("direction-put", "move30Em", ">", "0", "DIRECTION_PUT");
    static final ObjectNode DIR_CALL = rule("direction-call", "move30Em", "<", "0", "DIRECTION_CALL");
    static final ObjectNode RISK_PUT = rule("risk-put-impulse", "putImpulseTowardEm", ">=", "1.0", "RISK_BLOCK_PUT");
    static final ObjectNode RISK_CALL = rule("risk-call-impulse", "callImpulseTowardEm", ">=", "1.0", "RISK_BLOCK_CALL");

    @Test
    void v18IsV3SettingsWithNoonEndNoPointsAndTheFiveModuleRules() throws Exception {
        Path base = E018.resolve("odte-spx-credit-spread-v18.json");
        assertThat(MODULAR.validate(config(base))).isEmpty();
        ObjectNode v3 = tree(DIR.resolve("odte-spx-credit-spread.json"));
        ObjectNode e = tree(base);
        assertThat(e.path("id").asText()).isEqualTo("odte-spx-credit-spread");
        assertThat(e.path("version").asInt()).isEqualTo(18);
        assertThat(e.path("strategyClass").asText()).isEqualTo(CLASS);
        assertThat(e.path("dataset")).isEqualTo(v3.path("dataset"));
        ObjectNode s = e.path("settings").deepCopy();
        assertThat(s.path("entryEnd").asText()).isEqualTo("12:00");
        assertThat(s.path("points").isObject() && s.path("points").isEmpty()).isTrue();
        assertThat(s.path("trace").asBoolean()).isTrue();
        s.remove(Set.of("entryEnd", "points"));
        ObjectNode s3 = v3.path("settings").deepCopy();
        s3.remove(Set.of("entryEnd", "points"));
        assertThat(s).isEqualTo(s3);
        assertThat(e.path("rules")).isEqualTo(
                AppTestSupport.MAPPER.createArrayNode().add(STATE).add(DIR_PUT).add(DIR_CALL).add(RISK_PUT).add(RISK_CALL));
    }

    @Test
    void eachArmDiffersFromV18OnlyAsListed() throws Exception {
        ObjectNode base = tree(E018.resolve("odte-spx-credit-spread-v18.json"));
        ArrayNode baseRules = (ArrayNode) base.path("rules");
        Map<String, ArrayNode> rules = Map.of(
                "A1", AppTestSupport.MAPPER.createArrayNode().add(DIR_PUT).add(DIR_CALL).add(RISK_PUT).add(RISK_CALL),
                "A2", AppTestSupport.MAPPER.createArrayNode().add(STATE)
                        .add(rule("direction-put", "spxVsVwapPct", ">", "0", "DIRECTION_PUT"))
                        .add(rule("direction-call", "spxVsVwapPct", "<", "0", "DIRECTION_CALL"))
                        .add(RISK_PUT).add(RISK_CALL),
                "A3", AppTestSupport.MAPPER.createArrayNode().add(STATE)
                        .add(rule("direction-put", "move30Em", "<", "0", "DIRECTION_PUT"))
                        .add(rule("direction-call", "move30Em", ">", "0", "DIRECTION_CALL"))
                        .add(RISK_PUT).add(RISK_CALL),
                "A4", AppTestSupport.MAPPER.createArrayNode().add(STATE).add(DIR_PUT).add(DIR_CALL),
                "A5", baseRules);
        for (String arm : ARMS) {
            Path p = E018.resolve("v18-" + arm + ".json");
            assertThat(MODULAR.validate(config(p))).as(arm).isEmpty();
            ObjectNode a = tree(p);
            assertThat(a.path("rules")).as(arm).isEqualTo(rules.get(arm));
            assertThat(a.path("settings").path("entryEnd").asText()).as(arm).isEqualTo("A5".equals(arm) ? "15:00" : "12:00");
            ObjectNode x = a.deepCopy();
            ObjectNode y = base.deepCopy();
            for (ObjectNode n : List.of(x, y)) {
                n.remove(Set.of("rules", "description"));
                ((ObjectNode) n.path("settings")).remove("entryEnd");
            }
            assertThat(x).as(arm).isEqualTo(y);
        }
    }

    @Test
    void pricingCellsDifferFromTheirBaseOnlyInTraceAndPriceScenario() throws Exception {
        for (String prefix : List.of("v18", "v18-A1", "v18-A2", "v18-A3", "v18-A4", "v18-A5")) {
            Path basePath = E018.resolve("v18".equals(prefix) ? "odte-spx-credit-spread-v18.json" : prefix + ".json");
            ObjectNode base = tree(basePath);
            assertThat(base.path("settings").path("trace").asBoolean()).as(prefix).isTrue();
            assertThat(base.path("settings").has("priceScenario")).as(prefix).isFalse();
            for (String[] c : CELLS) {
                Path p = E018.resolve(prefix + "-" + c[0] + ".json");
                assertThat(MODULAR.validate(config(p))).as(p.toString()).isEmpty();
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
    }

    @Test
    void theModularClassRejectsScoreRulesAndV3RejectsModuleActions() throws Exception {
        StrategyConfig v3 = config(DIR.resolve("odte-spx-credit-spread.json"));
        assertThat(MODULAR.validate(v3)).isNotEmpty();
        StrategyConfig e = config(E018.resolve("odte-spx-credit-spread-v18.json"));
        assertThat(OdteSpxCreditSpreadStrategyTest.STRATEGY.validate(e)).isNotEmpty();
    }

    @Test
    void theModularClassRequiresExactlyOneRulePerDirectionAndAtMostOnePerBlock() throws Exception {
        ObjectNode e = tree(E018.resolve("odte-spx-credit-spread-v18.json"));
        ObjectNode noPut = e.deepCopy();
        ((ArrayNode) noPut.path("rules")).remove(1);
        assertThat(MODULAR.validate(AppTestSupport.MAPPER.treeToValue(noPut, StrategyConfig.class))).isNotEmpty();
        ObjectNode twoStates = e.deepCopy();
        ((ArrayNode) twoStates.path("rules")).add(rule("state-2", "rangeEm", ">=", "3", "STATE_BLOCK"));
        assertThat(MODULAR.validate(AppTestSupport.MAPPER.treeToValue(twoStates, StrategyConfig.class))).isNotEmpty();
    }

    @Test
    void theModularClassRunsThroughTheEngine() {
        assertThat(StrategyEngine.create(List.of(MODULAR))).isNotNull();
    }
}
