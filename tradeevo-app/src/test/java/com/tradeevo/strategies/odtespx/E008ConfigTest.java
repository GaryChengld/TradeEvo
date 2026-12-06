package com.tradeevo.strategies.odtespx;

import static org.assertj.core.api.Assertions.assertThat;

import java.nio.file.Path;
import java.util.Set;
import org.junit.jupiter.api.Test;
import com.fasterxml.jackson.databind.node.ObjectNode;

/** E008: the experimental version 22 (arm B) and the research harness configs, derived exactly from v3. */
class E008ConfigTest {

    static final Path DIR = E021ConfigTest.DIR;
    static final Path E008 = DIR.resolve("experiments/E008");
    static final Path V22 = E008.resolve("odte-spx-credit-spread-v22.json");
    static final String[][] CELLS = E018ConfigTest.CELLS; // {tag, a, b} for the three scenario cells

    static ObjectNode v3Cell(String tag) throws Exception {
        return E021ConfigTest.tree(tag == null ? DIR.resolve("odte-spx-credit-spread.json")
                : DIR.resolve("experiments/E004/" + tag + ".json"));
    }

    @Test
    void v22IsV3WithBothAddWeightsZeroAndMarkedExperimental() throws Exception {
        assertThat(OdteSpxCreditSpreadStrategyTest.STRATEGY.validate(E021ConfigTest.config(V22))).isEmpty();
        ObjectNode e = E021ConfigTest.tree(V22);
        ObjectNode v3 = v3Cell(null);
        assertThat(e.path("version").asInt()).isEqualTo(22);
        assertThat(e.path("description").asText()).startsWith("EXPERIMENTAL CONFIGURATION");
        ObjectNode expected = v3.deepCopy();
        expected.put("version", 22).put("description", e.path("description").asText());
        ((ObjectNode) expected.at("/settings/points")).put("call-add-weak", 0).put("put-add-strong", 0);
        assertThat(e).isEqualTo(expected);
    }

    @Test
    void v22CellsDifferFromTheBaseOnlyInTraceAndPriceScenarioLikeV3s() throws Exception {
        ObjectNode base = E021ConfigTest.tree(V22);
        for (String[] c : CELLS) {
            ObjectNode cell = E021ConfigTest.tree(E008.resolve("v22-" + c[0] + ".json"));
            assertThat(OdteSpxCreditSpreadStrategyTest.STRATEGY.validate(E021ConfigTest.config(cell))).isEmpty();
            ObjectNode expected = base.deepCopy();
            ObjectNode s = (ObjectNode) expected.path("settings");
            s.set("trace", v3Cell(c[0]).at("/settings/trace"));
            s.set("priceScenario", v3Cell(c[0]).at("/settings/priceScenario"));
            assertThat(cell).as(c[0]).isEqualTo(expected);
            assertThat(cell.at("/settings/priceScenario/entryMultiplier").asDouble()).isEqualTo(Double.parseDouble(c[1]));
        }
    }

    @Test
    void researchConfigsAreV3CellsPlusTheRealOverrideWithTraceOff() throws Exception {
        String[] tags = {"a1.0-b1.0", CELLS[0][0], CELLS[1][0], CELLS[2][0]};
        for (String tag : tags) {
            ObjectNode r = E021ConfigTest.tree(E008.resolve("research-" + tag + ".json"));
            assertThat(AddOverrideStrategyTest.RESEARCH.validate(E021ConfigTest.config(r))).as(tag).isEmpty();
            ObjectNode expected = v3Cell(tag.equals("a1.0-b1.0") ? null : tag).deepCopy();
            expected.put("id", "e008-add-override-research").put("version", 1)
                    .put("description", r.path("description").asText())
                    .put("strategyClass", AddOverrideOdteStrategy.class.getName());
            ObjectNode s = (ObjectNode) expected.path("settings");
            s.put("trace", false);
            s.putObject("addOverride").put("mode", "REAL").put("callRule", "call-add-weak")
                    .put("putRule", "put-add-strong");
            assertThat(r).as(tag).isEqualTo(expected);
            assertThat(r.path("description").asText()).contains("not a strategy version");
        }
    }

    @Test
    void theE008DirectoryHoldsOnlyTheseConfigsAndTheReadme() throws Exception {
        try (var s = java.nio.file.Files.list(E008)) {
            Set<String> names = Set.copyOf(s.map(p -> p.getFileName().toString()).toList());
            assertThat(names).containsExactlyInAnyOrder("README.md", "odte-spx-credit-spread-v22.json",
                    "v22-a0.6-b0.6.json", "v22-a0.6-b1.0.json", "v22-a1.0-b0.6.json", "research-a1.0-b1.0.json",
                    "research-a0.6-b0.6.json", "research-a0.6-b1.0.json", "research-a1.0-b0.6.json");
        }
    }
}
