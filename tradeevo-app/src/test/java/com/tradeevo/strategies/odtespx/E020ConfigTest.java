package com.tradeevo.strategies.odtespx;

import static com.tradeevo.strategies.odtespx.OdteFixtures.flatDay;
import static org.assertj.core.api.Assertions.assertThat;

import java.nio.file.Path;
import java.time.LocalDate;
import java.util.Iterator;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

import org.junit.jupiter.api.Test;

import com.fasterxml.jackson.databind.JsonNode;
import com.tradeevo.AppTestSupport;
import com.tradeevo.core.data.DataFile;
import com.tradeevo.core.engine.RunRecord;
import com.tradeevo.core.engine.RunStatus;
import com.tradeevo.core.engine.StrategyEngine;
import com.tradeevo.core.strategy.RunMode;
import com.tradeevo.core.strategy.StrategyConfig;
import com.tradeevo.pricing.SpreadPricers;

/** M011 Phase 2 / E020 (X1): version 20 is v3 with one setting, stopTrigger STRIKE_TOUCH, in the four pricing cells. */
class E020ConfigTest {

    static final Path DIR = AppTestSupport.STRATEGIES.resolve("odte-spx-credit-spread");
    static final Path E020 = DIR.resolve("experiments/E020");

    /** E020 file → its v3 control file (the same pricing cell). */
    static final Map<String, Path> CELLS = Map.of(
            "odte-spx-credit-spread-v20.json", DIR.resolve("odte-spx-credit-spread.json"),
            "v20-a0.6-b0.6.json", DIR.resolve("experiments/E004/a0.6-b0.6.json"),
            "v20-a0.6-b1.0.json", DIR.resolve("experiments/E004/a0.6-b1.0.json"),
            "v20-a1.0-b0.6.json", DIR.resolve("experiments/E004/a1.0-b0.6.json"));

    static final StrategyEngine ENGINE = StrategyEngine.create(List.of(new OdteSpxCreditSpreadStrategy(
            new SpreadPricers(AppTestSupport.PRICING_FILE, AppTestSupport.MAPPER))));

    private static JsonNode read(Path p) throws Exception {
        return AppTestSupport.MAPPER.readTree(p.toFile());
    }

    /** Every leaf path whose value differs between the two trees, or that exists in only one. */
    private static Set<String> differences(JsonNode a, JsonNode b, String path, Set<String> out) {
        if (a != null && b != null && a.isObject() && b.isObject()) {
            Set<String> keys = new LinkedHashSet<>();
            a.fieldNames().forEachRemaining(keys::add);
            b.fieldNames().forEachRemaining(keys::add);
            for (String k : keys) {
                differences(a.get(k), b.get(k), path + "/" + k, out);
            }
        } else if (a != null && b != null && a.isArray() && b.isArray() && a.size() == b.size()) {
            for (int i = 0; i < a.size(); i++) {
                differences(a.get(i), b.get(i), path + "[" + i + "]", out);
            }
        } else if (a == null || !a.equals(b)) {
            out.add(path);
        }
        return out;
    }

    @Test
    void fourCellsEachDifferFromV3OnlyInVersionDescriptionAndStopTrigger() throws Exception {
        assertThat(CELLS).hasSize(4);
        for (Map.Entry<String, Path> e : CELLS.entrySet()) {
            JsonNode x1 = read(E020.resolve(e.getKey()));
            JsonNode v3 = read(e.getValue());
            assertThat(differences(x1, v3, "", new LinkedHashSet<>())).as(e.getKey())
                    .containsExactlyInAnyOrder("/version", "/description", "/settings/stopTrigger");
            assertThat(x1.get("version").asInt()).isEqualTo(20);
            assertThat(x1.at("/settings/stopTrigger").asText()).isEqualTo("STRIKE_TOUCH");
            assertThat(x1.get("strategyClass").asText()).isEqualTo(v3.get("strategyClass").asText());
            assertThat(x1.get("id").asText()).isEqualTo("odte-spx-credit-spread");
        }
    }

    @Test
    void theCellsCoverTheFourPricingScenarios() throws Exception {
        Set<String> scenarios = new LinkedHashSet<>();
        for (String file : CELLS.keySet()) {
            JsonNode s = read(E020.resolve(file)).at("/settings/priceScenario");
            scenarios.add(s.isMissingNode() ? "1-1" : s.get("entryMultiplier").asText() + "-" + s.get("markMultiplier").asText());
        }
        assertThat(scenarios).containsExactlyInAnyOrder("1-1", "0.6-0.6", "0.6-1.0", "1.0-0.6");
    }

    @Test
    void everyCellRunsAndDeclaresTheStopTrigger() throws Exception {
        List<DataFile> files = List.of(new DataFile(LocalDate.of(2026, 4, 2), flatDay()));
        for (Iterator<String> it = CELLS.keySet().iterator(); it.hasNext();) {
            String file = it.next();
            StrategyConfig c = AppTestSupport.MAPPER.readValue(E020.resolve(file).toFile(), StrategyConfig.class);
            RunRecord r = ENGINE.run(c, files, RunMode.BACKTEST, LocalDate.of(2026, 4, 2), LocalDate.of(2026, 4, 2));
            assertThat(r.status()).as(file + ": " + r.error()).isEqualTo(RunStatus.COMPLETED);
            assertThat(r.manifest().assumptions().get("stopTrigger").asText()).isEqualTo("STRIKE_TOUCH");
        }
    }
}
