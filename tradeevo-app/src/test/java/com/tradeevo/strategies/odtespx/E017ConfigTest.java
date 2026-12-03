package com.tradeevo.strategies.odtespx;

import static org.assertj.core.api.Assertions.assertThat;

import java.nio.file.Path;
import java.util.HashMap;
import java.util.Map;
import java.util.Set;

import org.junit.jupiter.api.Test;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.tradeevo.AppTestSupport;
import com.tradeevo.core.rule.Facts;
import com.tradeevo.core.rule.RuleFactory;
import com.tradeevo.core.rule.RuleRegistry;
import com.tradeevo.core.rule.RuleSet;
import com.tradeevo.core.rule.Truth;
import com.tradeevo.core.rule.types.CoreRuleTypes;
import com.tradeevo.core.strategy.StrategyConfig;

/** M005 / E017: v3 with its two exhaustion rules replaced by continuation rules (same sides, 2 points). */
class E017ConfigTest {

    static final Path DIR = AppTestSupport.STRATEGIES.resolve("odte-spx-credit-spread");
    static final Path E017 = DIR.resolve("experiments/E017");
    static final Map<String, String> REPLACED = Map.of("call-up-exhaustion", "call-down-continuation",
            "put-down-exhaustion", "put-up-continuation");

    static JsonNode tree(Path p) throws Exception {
        return AppTestSupport.MAPPER.readTree(p.toFile());
    }

    static StrategyConfig config(Path p) throws Exception {
        return AppTestSupport.MAPPER.readValue(p.toFile(), StrategyConfig.class);
    }

    @Test
    void e017IsV3WithExactlyTheTwoExhaustionRulesReplaced() throws Exception {
        Path base = E017.resolve("odte-spx-credit-spread-v17.json");
        assertThat(OdteSpxCreditSpreadStrategyTest.ENGINE.validate(config(base))).isEmpty();
        ObjectNode v3 = (ObjectNode) tree(DIR.resolve("odte-spx-credit-spread.json"));
        ObjectNode e = (ObjectNode) tree(base);
        assertThat(e.path("version").asInt()).isEqualTo(17);

        ArrayNode v3Rules = (ArrayNode) v3.path("rules");
        ArrayNode eRules = (ArrayNode) e.path("rules");
        assertThat(eRules.size()).isEqualTo(v3Rules.size());
        for (int i = 0; i < v3Rules.size(); i++) {
            JsonNode a = v3Rules.get(i);
            JsonNode b = eRules.get(i);
            String replacement = REPLACED.get(a.path("name").asText());
            if (replacement == null) {
                assertThat(b).isEqualTo(a);
            } else {
                assertThat(b.path("name").asText()).isEqualTo(replacement);
                assertThat(b.path("action").asText()).isEqualTo(a.path("action").asText());
                assertThat(b.has("onUnknown")).isFalse();
                assertThat(e.path("settings").path("points").path(replacement).asInt())
                        .isEqualTo(v3.path("settings").path("points").path(a.path("name").asText()).asInt())
                        .isEqualTo(2);
            }
        }
        ObjectNode points = ((ObjectNode) e.path("settings").path("points")).deepCopy();
        points.remove(Set.copyOf(REPLACED.values()));
        ObjectNode v3Points = ((ObjectNode) v3.path("settings").path("points")).deepCopy();
        v3Points.remove(REPLACED.keySet());
        assertThat(points).isEqualTo(v3Points);
        ObjectNode s = ((ObjectNode) e.path("settings")).deepCopy();
        s.remove("points");
        ObjectNode s3 = ((ObjectNode) v3.path("settings")).deepCopy();
        s3.remove("points");
        assertThat(s).isEqualTo(s3);
        for (String k : new String[] {"id", "description", "strategyClass", "dataset"}) {
            assertThat(e.path(k)).as(k).isEqualTo(v3.path(k));
        }
    }

    @Test
    void thresholdBoundariesAndZeroWindows() throws Exception {
        RuleSet rules = new RuleFactory(new RuleRegistry(CoreRuleTypes.builtIns()))
                .buildRuleSet(config(E017.resolve("odte-spx-credit-spread-v17.json")).rules());
        assertThat(eval(rules, "put-up-continuation", 0.1, 0.13, 0.23)).isEqualTo(Truth.TRUE);
        assertThat(eval(rules, "put-up-continuation", 0.1, 0.13, 0.229)).isEqualTo(Truth.FALSE);
        assertThat(eval(rules, "put-up-continuation", 0.0, 0.3, 0.3)).isEqualTo(Truth.FALSE);
        assertThat(eval(rules, "put-up-continuation", 0.3, 0.0, 0.3)).isEqualTo(Truth.FALSE);
        assertThat(eval(rules, "call-down-continuation", -0.1, -0.13, -0.23)).isEqualTo(Truth.TRUE);
        assertThat(eval(rules, "call-down-continuation", -0.1, -0.13, -0.229)).isEqualTo(Truth.FALSE);
        assertThat(eval(rules, "call-down-continuation", 0.0, -0.3, -0.3)).isEqualTo(Truth.FALSE);
        assertThat(eval(rules, "call-down-continuation", -0.3, 0.0, -0.3)).isEqualTo(Truth.FALSE);
        assertThat(eval(rules, "put-up-continuation", 0.08, 0.16, 0.24)).isEqualTo(Truth.TRUE);
        assertThat(eval(rules, "put-up-continuation", null, null, null)).isEqualTo(Truth.UNKNOWN);
        assertThat(eval(rules, "call-down-continuation", null, null, null)).isEqualTo(Truth.UNKNOWN);
    }

    static Truth eval(RuleSet rules, String name, Double prev, Double last, Double m20) {
        Map<String, Object> facts = new HashMap<>();
        if (prev != null) {
            facts.put("spxMomPrev10mEm", prev);
        }
        if (last != null) {
            facts.put("spxMom10mEm", last);
        }
        if (m20 != null) {
            facts.put("spxMom20mEm", m20);
        }
        return rules.evaluate(name, Facts.of(facts));
    }

    @Test
    void pricingCellsDifferFromTheBaseOnlyInTraceAndPriceScenario() throws Exception {
        ObjectNode base = (ObjectNode) tree(E017.resolve("odte-spx-credit-spread-v17.json"));
        String[][] cells = {{"v17-a0.6-b0.6.json", "0.6", "0.6"}, {"v17-a0.6-b1.0.json", "0.6", "1.0"},
                {"v17-a1.0-b0.6.json", "1.0", "0.6"}};
        for (String[] c : cells) {
            ObjectNode cell = (ObjectNode) tree(E017.resolve(c[0]));
            assertThat(OdteSpxCreditSpreadStrategyTest.ENGINE.validate(config(E017.resolve(c[0])))).as(c[0]).isEmpty();
            JsonNode ps = cell.path("settings").path("priceScenario");
            assertThat(ps.path("entryMultiplier").asDouble()).isEqualTo(Double.parseDouble(c[1]));
            assertThat(ps.path("markMultiplier").asDouble()).isEqualTo(Double.parseDouble(c[2]));
            assertThat(cell.path("settings").path("trace").asBoolean(true)).isFalse();
            ObjectNode a = cell.deepCopy();
            ((ObjectNode) a.path("settings")).remove(Set.of("trace", "priceScenario"));
            ObjectNode b = base.deepCopy();
            ((ObjectNode) b.path("settings")).remove(Set.of("trace", "priceScenario"));
            assertThat(a).as(c[0]).isEqualTo(b);
        }
        assertThat(base.path("settings").path("trace").asBoolean()).isTrue();
        assertThat(base.path("settings").has("priceScenario")).isFalse();
    }
}
