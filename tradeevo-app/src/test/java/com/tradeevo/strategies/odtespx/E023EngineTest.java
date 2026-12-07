package com.tradeevo.strategies.odtespx;

import static com.tradeevo.strategies.odtespx.OdteFixtures.flatDay;
import static org.assertj.core.api.Assertions.assertThat;

import java.nio.file.Path;
import java.time.LocalDate;
import java.util.List;

import org.junit.jupiter.api.Test;

import com.fasterxml.jackson.databind.JsonNode;
import com.tradeevo.AppTestSupport;
import com.tradeevo.core.data.DataFile;
import com.tradeevo.core.engine.RunRecord;
import com.tradeevo.core.engine.RunStatus;
import com.tradeevo.core.strategy.RunMode;
import com.tradeevo.core.strategy.StrategyConfig;

/**
 * E023 end to end on a synthetic day: the candidate configurations run through the engine with the real pricer, and the
 * run manifest names the new settings only where they are not the default. No historical data and no result is read.
 */
class E023EngineTest {

    private static final Path DIR = AppTestSupport.STRATEGIES.resolve("odte-spx-credit-spread/experiments");

    private static JsonNode assumptions(String file) throws Exception {
        StrategyConfig config = AppTestSupport.MAPPER.readValue(DIR.resolve(file).toFile(), StrategyConfig.class);
        LocalDate date = OdteFixtures.DATE;
        RunRecord r = OdteSpxCreditSpreadStrategyTest.ENGINE.run(config, List.of(new DataFile(date, flatDay())),
                RunMode.BACKTEST, date, date);
        assertThat(r.status()).as(file + " " + r.error()).isEqualTo(RunStatus.COMPLETED);
        return r.manifest().assumptions();
    }

    @Test
    void v25ManifestAssumptionsCarryNoNewKey() throws Exception {
        JsonNode a = assumptions("E022/v25-a1.0-b1.0.json");
        for (String key : new String[] {"strikeSelection", "targetCredit", "creditBandLow", "creditBandHigh",
                "exitTriggerBasis"}) {
            assertThat(a.has(key)).as(key).isFalse();
        }
    }

    @Test
    void everyCandidateConfigurationRunsAndDeclaresItsNonDefaultSettings() throws Exception {
        for (String cell : new String[] {"a1.0-b1.0", "a0.6-b0.6", "a0.6-b1.0", "a1.0-b0.6"}) {
            for (int version : new int[] {26, 27, 28}) {
                JsonNode a = assumptions("E023/v" + version + "-" + cell + ".json");
                assertThat(a.path("strikeSelection").asText()).isEqualTo("CREDIT");
                assertThat(a.path("targetCredit").asDouble()).isEqualTo(1.10);
                assertThat(a.path("creditBandLow").asDouble()).isEqualTo(1.00);
                assertThat(a.path("creditBandHigh").asDouble()).isEqualTo(1.20);
                assertThat(a.has("exitTriggerBasis")).isEqualTo(version == 28);
            }
        }
    }
}
