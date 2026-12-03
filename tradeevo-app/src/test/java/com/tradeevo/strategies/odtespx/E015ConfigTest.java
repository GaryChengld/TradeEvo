package com.tradeevo.strategies.odtespx;

import static org.assertj.core.api.Assertions.assertThat;

import java.nio.file.Path;
import java.util.HashMap;
import java.util.LinkedHashSet;
import java.util.Map;
import java.util.Set;

import org.junit.jupiter.api.Test;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.tradeevo.AppTestSupport;
import com.tradeevo.core.rule.Facts;
import com.tradeevo.core.rule.RuleFactory;
import com.tradeevo.core.rule.RuleRegistry;
import com.tradeevo.core.rule.RuleSet;
import com.tradeevo.core.rule.Truth;
import com.tradeevo.core.rule.types.CoreRuleTypes;
import com.tradeevo.core.strategy.StrategyConfig;

/** M003 / E015: version 3 plus two -10 side-veto rules (cross-market non-confirmation), configuration only. */
class E015ConfigTest {

    static final Path DIR = AppTestSupport.STRATEGIES.resolve("odte-spx-credit-spread");
    static final Path E015 = DIR.resolve("experiments/E015");
    static final Set<String> VETOES = Set.of("put-cross-divergence", "call-cross-divergence");

    static JsonNode tree(Path p) throws Exception {
        return AppTestSupport.MAPPER.readTree(p.toFile());
    }

    static StrategyConfig config(Path p) throws Exception {
        return AppTestSupport.MAPPER.readValue(p.toFile(), StrategyConfig.class);
    }

    @Test
    void e015ConfigIsValidAndDiffersFromV3OnlyByTheVetoes() throws Exception {
        assertThat(OdteSpxCreditSpreadStrategyTest.ENGINE.validate(config(E015.resolve("odte-spx-credit-spread-v15.json"))))
                .isEmpty();
        ObjectNode v3 = (ObjectNode) tree(DIR.resolve("odte-spx-credit-spread.json"));
        ObjectNode e15 = (ObjectNode) tree(E015.resolve("odte-spx-credit-spread-v15.json"));
        assertThat(e15.path("version").asInt()).isEqualTo(15);

        ObjectNode settings = ((ObjectNode) e15.path("settings")).deepCopy();
        ObjectNode points = (ObjectNode) settings.path("points");
        assertThat(points.path("put-cross-divergence").asInt()).isEqualTo(-10);
        assertThat(points.path("call-cross-divergence").asInt()).isEqualTo(-10);
        points.remove(VETOES);
        assertThat(settings).isEqualTo(v3.path("settings"));

        Set<String> names = new LinkedHashSet<>();
        int kept = 0;
        for (JsonNode r : e15.path("rules")) {
            names.add(r.path("name").asText());
            if (!VETOES.contains(r.path("name").asText())) {
                assertThat(r).isEqualTo(v3.path("rules").get(kept++));
            } else {
                assertThat(r.has("onUnknown")).isFalse();
            }
        }
        assertThat(kept).isEqualTo(v3.path("rules").size());
        assertThat(names).containsAll(VETOES);

        ObjectNode rest = e15.deepCopy();
        rest.remove(Set.of("version", "settings", "rules"));
        ObjectNode restV3 = v3.deepCopy();
        restV3.remove(Set.of("version", "settings", "rules"));
        assertThat(rest).isEqualTo(restV3);
    }

    @Test
    void vetoPushesTheSideBelowTheThreshold() throws Exception {
        JsonNode s = tree(E015.resolve("odte-spx-credit-spread-v15.json")).path("settings");
        int threshold = s.path("scoreThreshold").asInt();
        int maxCall = 0;
        int maxPut = 0;
        for (JsonNode r : tree(E015.resolve("odte-spx-credit-spread-v15.json")).path("rules")) {
            int p = s.path("points").path(r.path("name").asText()).asInt();
            String a = r.path("action").asText();
            if (p > 0 && !a.equals("SCORE_PUT")) {
                maxCall += p;
            }
            if (p > 0 && !a.equals("SCORE_CALL")) {
                maxPut += p;
            }
        }
        assertThat(maxCall - 10).isLessThan(threshold);
        assertThat(maxPut - 10).isLessThan(threshold);
    }

    @Test
    void vetoRulesUseStrictInequalitiesAndNeverMatchOnMissingValues() throws Exception {
        RuleSet rules = new RuleFactory(new RuleRegistry(CoreRuleTypes.builtIns()))
                .buildRuleSet(config(E015.resolve("odte-spx-credit-spread-v15.json")).rules());
        assertThat(eval(rules, "put-cross-divergence", 0.5, -100.0)).isEqualTo(Truth.TRUE);
        assertThat(eval(rules, "call-cross-divergence", 0.5, -100.0)).isEqualTo(Truth.FALSE);
        assertThat(eval(rules, "call-cross-divergence", -0.5, 100.0)).isEqualTo(Truth.TRUE);
        assertThat(eval(rules, "put-cross-divergence", 0.0, -100.0)).isEqualTo(Truth.FALSE);
        assertThat(eval(rules, "put-cross-divergence", 0.5, 0.0)).isEqualTo(Truth.FALSE);
        assertThat(eval(rules, "put-cross-divergence", null, -100.0)).isNotEqualTo(Truth.TRUE);
        assertThat(eval(rules, "put-cross-divergence", null, 100.0)).isEqualTo(Truth.FALSE);
        assertThat(eval(rules, "put-cross-divergence", 0.5, null)).isNotEqualTo(Truth.TRUE);
    }

    static Truth eval(RuleSet rules, String name, Double vix15, Double add15) {
        Map<String, Object> facts = new HashMap<>();
        if (vix15 != null) {
            facts.put("vixChange15mPct", vix15);
        }
        if (add15 != null) {
            facts.put("addChange15m", add15);
        }
        return rules.evaluate(name, Facts.of(facts));
    }

    @Test
    void pricingCellsDifferFromTheBaseOnlyInTraceAndPriceScenario() throws Exception {
        ObjectNode base = (ObjectNode) tree(E015.resolve("odte-spx-credit-spread-v15.json"));
        String[][] cells = {{"v15-a0.6-b0.6.json", "0.6", "0.6"}, {"v15-a0.6-b1.0.json", "0.6", "1.0"},
                {"v15-a1.0-b0.6.json", "1.0", "0.6"}};
        for (String[] c : cells) {
            ObjectNode cell = (ObjectNode) tree(E015.resolve(c[0]));
            assertThat(OdteSpxCreditSpreadStrategyTest.ENGINE.validate(config(E015.resolve(c[0])))).as(c[0]).isEmpty();
            JsonNode ps = cell.path("settings").path("priceScenario");
            assertThat(ps.path("entryMultiplier").asDouble()).as(c[0]).isEqualTo(Double.parseDouble(c[1]));
            assertThat(ps.path("markMultiplier").asDouble()).as(c[0]).isEqualTo(Double.parseDouble(c[2]));
            assertThat(cell.path("settings").path("trace").asBoolean(true)).as(c[0]).isFalse();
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
