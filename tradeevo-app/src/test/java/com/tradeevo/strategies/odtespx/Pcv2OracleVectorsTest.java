package com.tradeevo.strategies.odtespx;

import static org.assertj.core.api.Assertions.assertThat;

import java.nio.file.Files;
import java.nio.file.Path;
import java.time.LocalTime;
import java.util.HashMap;
import java.util.Map;

import org.junit.jupiter.api.Test;

import com.fasterxml.jackson.databind.JsonNode;
import com.tradeevo.AppTestSupport;
import com.tradeevo.pricing.OptionDeltas;
import com.tradeevo.pricing.SpreadDirection;
import com.tradeevo.pricing.SpreadPricer;

/**
 * E023 Level 2 (synthetic matched-input comparison). Replays vectors made by
 * experiments/E023/generate_oracle_vectors.py (removed; see Git history at 7796e69): the oracle universe and closest-to-target pick come from Track B's own
 * functions at the pinned commit, and the status comes from a separate implementation of the specification.
 * This is agreement of selection logic on identical synthetic inputs, not PCV2 historical reproduction and not run
 * equivalence.
 */
class Pcv2OracleVectorsTest {

    private static final Path FILE = Path.of("src/test/resources/e023/pcv2-oracle-vectors.json");
    private static final OptionDeltas DELTA = (spx, strike, vix, now, type) -> 0.2;

    @Test
    void theJavaSelectorAgreesWithTheOracleOnEveryVector() throws Exception {
        JsonNode doc = AppTestSupport.MAPPER.readTree(Files.readAllBytes(FILE));
        assertThat(doc.get("trackBCommit").asText()).hasSize(40);
        int checked = 0;
        int picks = 0;
        Map<String, Integer> statuses = new HashMap<>();
        for (JsonNode v : doc.get("vectors")) {
            boolean call = v.get("side").asText().equals("CALL");
            Map<Double, Double> gross = new HashMap<>();
            JsonNode shorts = v.get("shorts");
            JsonNode g = v.get("gross");
            for (int i = 0; i < shorts.size(); i++) {
                gross.put(shorts.get(i).asDouble(), g.get(i).isNull() ? Double.NaN : g.get(i).asDouble());
            }
            OdteSettings s = OdteFixtures.settings("{'points':{},'strikeSelection':'CREDIT','targetCredit':1.10,"
                    + "'creditBandLow':1.00,'creditBandHigh':1.20,'slippage':" + v.get("slippage").asDouble() + "}");
            SpreadPricer pricer = (spx, vix, now, d, shortK, longK) -> gross.getOrDefault(shortK, Double.NaN);
            StrikeSelector sel = new StrikeSelector(s, pricer, DELTA);
            StrikeSelector.Selection r = sel.selectDetailed(call ? SpreadDirection.BEAR_CALL : SpreadDirection.BULL_PUT,
                    v.get("spot").asDouble(), 20, LocalTime.of(10, 30));
            String ctx = "vector " + v.get("id").asInt() + " " + v.get("side").asText() + " spot " + v.get("spot");
            assertThat(r.status().name()).as(ctx).isEqualTo(v.get("status").asText());
            String reason = v.get("reason").asText();
            if (!reason.equals("OK")) {
                assertThat(r.reason()).as(ctx).isEqualTo(reason);
            }
            JsonNode pick = v.get("pcv2PickShort");
            StrikeSelector.Candidate chosen = r.status() == StrikeSelector.Status.FEASIBLE ? r.candidate() : r.provisional();
            if (!pick.isNull() && (r.status() == StrikeSelector.Status.FEASIBLE || reason.equals("IC2"))) {
                assertThat(chosen).as(ctx).isNotNull();
                assertThat(chosen.shortStrike()).as(ctx).isEqualTo(pick.asDouble());
                picks++;
            }
            statuses.merge(r.status().name(), 1, Integer::sum);
            checked++;
        }
        assertThat(checked).isEqualTo(doc.get("vectors").size()).isGreaterThan(400);
        assertThat(picks).isGreaterThan(100);
        assertThat(statuses).containsKeys("FEASIBLE", "INCOMPLETE_SEARCH", "SUPPORTED_NO_FEASIBLE_SPREAD", "INVALID_PRICING");
    }
}
