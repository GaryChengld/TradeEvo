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

/** M004 / E016: v3 with its two exhaustion rules replaced by momentum-exhaustion rules (same sides, 2 points). */
class E016ConfigTest {

    static final Path DIR = AppTestSupport.STRATEGIES.resolve("odte-spx-credit-spread");
    static final Path E016 = DIR.resolve("experiments/E016");
    static final Map<String, String> REPLACED = Map.of("call-up-exhaustion", "call-up-momentum-exhaustion",
            "put-down-exhaustion", "put-down-momentum-exhaustion");

    static JsonNode tree(Path p) throws Exception {
        return AppTestSupport.MAPPER.readTree(p.toFile());
    }

    static StrategyConfig config(Path p) throws Exception {
        return AppTestSupport.MAPPER.readValue(p.toFile(), StrategyConfig.class);
    }

    @Test
    void e016IsV3WithExactlyTheTwoExhaustionRulesReplaced() throws Exception {
        Path base = E016.resolve("odte-spx-credit-spread-v16.json");
        assertThat(OdteSpxCreditSpreadStrategyTest.ENGINE.validate(config(base))).isEmpty();
        ObjectNode v3 = (ObjectNode) tree(DIR.resolve("odte-spx-credit-spread.json"));
        ObjectNode e = (ObjectNode) tree(base);
        assertThat(e.path("version").asInt()).isEqualTo(16);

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
    void thresholdEqualitiesScoreAndJustInsideDoesNot() throws Exception {
        RuleSet rules = new RuleFactory(new RuleRegistry(CoreRuleTypes.builtIns()))
                .buildRuleSet(config(E016.resolve("odte-spx-credit-spread-v16.json")).rules());
        assertThat(eval(rules, "call-up-momentum-exhaustion", 0.16, -0.16)).isEqualTo(Truth.TRUE);
        assertThat(eval(rules, "call-up-momentum-exhaustion", 0.159, -0.16)).isEqualTo(Truth.FALSE);
        assertThat(eval(rules, "call-up-momentum-exhaustion", 0.16, -0.159)).isEqualTo(Truth.FALSE);
        assertThat(eval(rules, "put-down-momentum-exhaustion", -0.16, 0.16)).isEqualTo(Truth.TRUE);
        assertThat(eval(rules, "put-down-momentum-exhaustion", -0.159, 0.16)).isEqualTo(Truth.FALSE);
        assertThat(eval(rules, "put-down-momentum-exhaustion", -0.16, 0.159)).isEqualTo(Truth.FALSE);
        // the state example: r0 0.16, r1 0.10 is a stall but momentum fell only 0.06
        assertThat(eval(rules, "call-up-momentum-exhaustion", 0.16, -0.06)).isEqualTo(Truth.FALSE);
        assertThat(eval(rules, "call-up-momentum-exhaustion", null, null)).isEqualTo(Truth.UNKNOWN);
        assertThat(eval(rules, "put-down-momentum-exhaustion", null, null)).isEqualTo(Truth.UNKNOWN);
    }

    static Truth eval(RuleSet rules, String name, Double prev, Double change) {
        Map<String, Object> facts = new HashMap<>();
        if (prev != null) {
            facts.put("spxMomPrev10mEm", prev);
        }
        if (change != null) {
            facts.put("spxMomChange10mEm", change);
        }
        return rules.evaluate(name, Facts.of(facts));
    }

    @Test
    void pricingCellsDifferFromTheBaseOnlyInTraceAndPriceScenario() throws Exception {
        ObjectNode base = (ObjectNode) tree(E016.resolve("odte-spx-credit-spread-v16.json"));
        String[][] cells = {{"v16-a0.6-b0.6.json", "0.6", "0.6"}, {"v16-a0.6-b1.0.json", "0.6", "1.0"},
                {"v16-a1.0-b0.6.json", "1.0", "0.6"}};
        for (String[] c : cells) {
            ObjectNode cell = (ObjectNode) tree(E016.resolve(c[0]));
            assertThat(OdteSpxCreditSpreadStrategyTest.ENGINE.validate(config(E016.resolve(c[0])))).as(c[0]).isEmpty();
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
