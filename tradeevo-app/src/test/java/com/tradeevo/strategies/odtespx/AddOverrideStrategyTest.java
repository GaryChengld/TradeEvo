package com.tradeevo.strategies.odtespx;

import static com.tradeevo.strategies.odtespx.AddOverridePolicyTest.CALL_ADD;
import static com.tradeevo.strategies.odtespx.AddOverridePolicyTest.PUT_ADD;
import static com.tradeevo.strategies.odtespx.AddOverridePolicyTest.STEPS;
import static com.tradeevo.strategies.odtespx.OdteFixtures.t;
import static org.assertj.core.api.Assertions.assertThat;

import java.time.LocalDate;
import java.time.LocalTime;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.function.Function;
import org.junit.jupiter.api.Test;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.tradeevo.AppTestSupport;
import com.tradeevo.core.data.DataFile;
import com.tradeevo.core.engine.RunRecord;
import com.tradeevo.core.engine.RunStatus;
import com.tradeevo.core.engine.StrategyEngine;
import com.tradeevo.core.strategy.RunMode;
import com.tradeevo.core.strategy.StrategyConfig;
import com.tradeevo.pricing.SpreadPricers;

/** E008: the research class through the engine, with the real pricing configuration, on fixture days. */
class AddOverrideStrategyTest {

    static final AddOverrideOdteStrategy RESEARCH =
            new AddOverrideOdteStrategy(new SpreadPricers(AppTestSupport.PRICING_FILE, AppTestSupport.MAPPER));
    static final StrategyEngine ENGINE = StrategyEngine.create(List.of(RESEARCH, OdteSpxCreditSpreadStrategyTest.STRATEGY));
    static final String CLASS = AddOverrideOdteStrategy.class.getName();
    static final LocalDate D1 = LocalDate.of(2026, 4, 2);
    static final LocalDate D2 = LocalDate.of(2026, 4, 6);
    static final LocalDate D3 = LocalDate.of(2026, 4, 7);

    /** v3's settings and ADD rules, plus two VIX > 0 rules scoring {@code call} and {@code put}; trace on. */
    static ObjectNode config(int call, int put, boolean research) throws Exception {
        ObjectNode n = E021ConfigTest.tree(E021ConfigTest.DIR.resolve("odte-spx-credit-spread.json"));
        ObjectNode s = (ObjectNode) n.path("settings");
        ObjectNode points = s.putObject("points");
        points.put("c", call).put("p", put).put(CALL_ADD, 1).put(PUT_ADD, 1);
        s.put("trace", true);
        ArrayNode rules = n.putArray("rules");
        rules.add(AppTestSupport.MAPPER.valueToTree(E021ConfigTest.rule("c", "vix", ">", "0", "SCORE_CALL")));
        rules.add(AppTestSupport.MAPPER.valueToTree(E021ConfigTest.rule("p", "vix", ">", "0", "SCORE_PUT")));
        rules.add(AppTestSupport.MAPPER.valueToTree(AddOverridePolicyTest.addRule(CALL_ADD, "<", "SCORE_CALL", null)));
        rules.add(AppTestSupport.MAPPER.valueToTree(AddOverridePolicyTest.addRule(PUT_ADD, ">", "SCORE_PUT", null)));
        if (research) {
            n.put("strategyClass", CLASS).put("version", 22);
        }
        return n;
    }

    static ObjectNode override(ObjectNode cfg, String mode) {
        ObjectNode o = ((ObjectNode) cfg.path("settings")).putObject("addOverride");
        o.put("mode", mode).put("callRule", CALL_ADD).put("putRule", PUT_ADD);
        return o;
    }

    static ObjectNode day(LocalDate date, Function<LocalTime, Double> add) {
        return E021ConfigTest.dated(AddOverridePolicyTest.day(add), date.toString());
    }

    /** D1: ADD +300 all day; D2: ADD -300 all day; D3: ADD 0 all day. */
    static List<DataFile> files() {
        return List.of(new DataFile(D1, day(D1, x -> 300.0)), new DataFile(D2, day(D2, x -> -300.0)),
                new DataFile(D3, day(D3, x -> 0.0)));
    }

    static RunRecord run(ObjectNode cfg, List<DataFile> files) throws Exception {
        StrategyConfig c = E021ConfigTest.config(cfg);
        return ENGINE.run(c, files, RunMode.BACKTEST, files.getFirst().date(), files.getLast().date());
    }

    static RunRecord completed(ObjectNode cfg) throws Exception {
        RunRecord r = run(cfg, files());
        assertThat(r.status()).as(r.error()).isEqualTo(RunStatus.COMPLETED);
        return r;
    }

    static List<String> sides(RunRecord r) {
        List<String> out = new ArrayList<>();
        r.details().path("trades").forEach(x -> out.add(x.path("date").asText() + " " + x.path("side").asText()
                + " " + x.path("entryTime").asText()));
        return out;
    }

    // ---- validation -----------------------------------------------------------------------------------------------

    @Test
    void theResearchClassRequiresAValidOverride() throws Exception {
        ObjectNode missing = config(4, 4, true);
        assertThat(RESEARCH.validate(E021ConfigTest.config(missing))).anyMatch(m -> m.contains("addOverride"));
        ObjectNode unknown = config(4, 4, true);
        override(unknown, "REAL").put("extra", 1);
        assertThat(RESEARCH.validate(E021ConfigTest.config(unknown))).anyMatch(m -> m.contains("extra"));
        ObjectNode badMode = config(4, 4, true);
        override(badMode, "RANDOM");
        assertThat(RESEARCH.validate(E021ConfigTest.config(badMode))).anyMatch(m -> m.contains("mode"));
        ObjectNode noRule = config(4, 4, true);
        override(noRule, "NONE").put("callRule", "no-such-rule");
        assertThat(RESEARCH.validate(E021ConfigTest.config(noRule))).anyMatch(m -> m.contains("no-such-rule"));
        ObjectNode ok = config(4, 4, true);
        override(ok, "REAL");
        assertThat(RESEARCH.validate(E021ConfigTest.config(ok))).isEmpty();
        assertThat(OdteSpxCreditSpreadStrategyTest.STRATEGY.validate(E021ConfigTest.config(ok))).as("v3 refuses it")
                .anyMatch(m -> m.contains("addOverride"));
    }

    @Test
    void armCDrawsMustHaveOneCOrPPerWindowStep() throws Exception {
        ObjectNode cfg = config(4, 4, true);
        ObjectNode o = override(cfg, "SEEDED").put("arm", "C").put("seedId", "C0000");
        o.putObject("calls").put(D1.toString(), "C".repeat(STEPS - 1));
        assertThat(RESEARCH.validate(E021ConfigTest.config(cfg))).anyMatch(m -> m.contains("61 characters"));
        o.putObject("calls").put(D1.toString(), "X".repeat(STEPS));
        assertThat(RESEARCH.validate(E021ConfigTest.config(cfg))).anyMatch(m -> m.contains("C or P"));
        o.putObject("calls").put(D1.toString(), "C".repeat(STEPS));
        assertThat(RESEARCH.validate(E021ConfigTest.config(cfg))).isEmpty();
        o.putObject("donors").put(D1.toString(), D2.toString());
        assertThat(RESEARCH.validate(E021ConfigTest.config(cfg))).anyMatch(m -> m.contains("donors"));
    }

    @Test
    void armDDonorsMustBeADerangement() throws Exception {
        ObjectNode cfg = config(4, 4, true);
        ObjectNode o = override(cfg, "SEEDED").put("arm", "D").put("seedId", "D0000");
        o.putObject("donors").put(D1.toString(), D1.toString());
        assertThat(RESEARCH.validate(E021ConfigTest.config(cfg))).anyMatch(m -> m.contains("own donor"));
        o.putObject("donors").put(D1.toString(), D2.toString()).put(D2.toString(), D2.toString().replace("06", "07"));
        assertThat(RESEARCH.validate(E021ConfigTest.config(cfg))).anyMatch(m -> m.contains("permutation"));
        o.putObject("donors").put(D1.toString(), D2.toString()).put(D2.toString(), D2.toString());
        assertThat(RESEARCH.validate(E021ConfigTest.config(cfg))).isNotEmpty();
        o.putObject("donors").put(D1.toString(), D2.toString()).put(D2.toString(), D1.toString());
        assertThat(RESEARCH.validate(E021ConfigTest.config(cfg))).isEmpty();
    }

    @Test
    void entryConfirmationIsRefused() throws Exception {
        ObjectNode cfg = config(4, 4, true);
        override(cfg, "REAL");
        ((ObjectNode) cfg.path("settings")).put("entryConfirmationSteps", 2);
        assertThat(RESEARCH.validate(E021ConfigTest.config(cfg))).anyMatch(m -> m.contains("entryConfirmationSteps"));
    }

    // ---- REAL and NONE reproduce v3 and the zero-weight config ---------------------------------------------------

    static void assertSameRun(RunRecord a, RunRecord b) {
        assertThat(a.details().path("trades")).isEqualTo(b.details().path("trades"));
        assertThat(a.details().path("trace")).isEqualTo(b.details().path("trace"));
        assertThat(a.details().path("days")).isEqualTo(b.details().path("days"));
        assertThat(a.metrics()).isEqualTo(b.metrics());
    }

    @Test
    void realModeReproducesV3() throws Exception {
        for (int[] p : new int[][] {{4, 4}, {5, 4}, {4, 5}}) {
            RunRecord v3 = completed(config(p[0], p[1], false));
            ObjectNode cfg = config(p[0], p[1], true);
            override(cfg, "REAL");
            RunRecord real = completed(cfg);
            assertSameRun(real, v3);
            assertThat(v3.details().path("trades")).isNotEmpty();
        }
    }

    @Test
    void noneModeReproducesTheZeroWeightConfig() throws Exception {
        for (int[] p : new int[][] {{4, 4}, {5, 4}, {5, 5}}) {
            ObjectNode zero = config(p[0], p[1], false);
            ((ObjectNode) zero.path("settings").path("points")).put(CALL_ADD, 0).put(PUT_ADD, 0);
            RunRecord v22 = completed(zero);
            ObjectNode cfg = config(p[0], p[1], true);
            override(cfg, "NONE");
            assertSameRun(completed(cfg), v22);
        }
    }

    // ---- SEEDED through the engine --------------------------------------------------------------------------------

    static ObjectNode armC(String d1, String d2, String d3) throws Exception {
        ObjectNode cfg = config(4, 4, true);
        ObjectNode o = override(cfg, "SEEDED").put("arm", "C").put("seedId", "C0007");
        o.putObject("calls").put(D1.toString(), d1).put(D2.toString(), d2).put(D3.toString(), d3);
        return cfg;
    }

    @Test
    void armCRunsThroughTheEngineAndReportsItsLog() throws Exception {
        RunRecord v3 = completed(config(4, 4, false));
        assertThat(sides(v3)).containsExactly("2026-04-02 PUT 10:00:00", "2026-04-06 CALL 10:00:00");
        RunRecord r = completed(armC("C".repeat(STEPS), "P".repeat(STEPS), "C".repeat(STEPS)));
        assertThat(sides(r)).containsExactly("2026-04-02 CALL 10:00:00", "2026-04-06 PUT 10:00:00");
        JsonNode log = r.details().path("addOverride");
        assertThat(log.path("mode").asText()).isEqualTo("SEEDED");
        assertThat(log.path("arm").asText()).isEqualTo("C");
        assertThat(log.path("seedId").asText()).isEqualTo("C0007");
        assertThat(log.path("digest").asText()).hasSize(64);
        assertThat(log.path("counts").path("realP").asInt()).isEqualTo(STEPS);
        assertThat(log.path("counts").path("applied0").asInt()).as("D3's real zero stays NONE").isEqualTo(STEPS);
        assertThat(r.manifest().assumptions().path("addOverride").path("seedId").asText()).isEqualTo("C0007");
        JsonNode first = r.details().path("trades").get(0).path("ruleResults");
        assertThat(first.path(CALL_ADD).asText()).isEqualTo("TRUE");
        assertThat(first.path(CALL_ADD + AddOverridePolicy.REAL_SUFFIX).asText()).isEqualTo("FALSE");
    }

    @Test
    void armCDrawsMustCoverExactlyTheValidDays() throws Exception {
        ObjectNode missing = armC("C".repeat(STEPS), "P".repeat(STEPS), "C".repeat(STEPS));
        ((ObjectNode) missing.at("/settings/addOverride/calls")).remove(D3.toString());
        RunRecord r = run(missing, files());
        assertThat(r.status()).isEqualTo(RunStatus.FAILED);
        assertThat(r.error()).contains("2026-04-07");
        ObjectNode extra = armC("C".repeat(STEPS), "P".repeat(STEPS), "C".repeat(STEPS));
        ((ObjectNode) extra.at("/settings/addOverride/calls")).put("2026-04-08", "C".repeat(STEPS));
        RunRecord e = run(extra, files());
        assertThat(e.status()).isEqualTo(RunStatus.FAILED);
        assertThat(e.error()).contains("2026-04-08");
    }

    static ObjectNode armD(Map<LocalDate, LocalDate> donors) throws Exception {
        ObjectNode cfg = config(4, 4, true);
        ObjectNode o = override(cfg, "SEEDED").put("arm", "D").put("seedId", "D0003");
        ObjectNode d = o.putObject("donors");
        donors.forEach((k, v) -> d.put(k.toString(), v.toString()));
        return cfg;
    }

    @Test
    void armDTakesEachDonorsAddFromTheRunsOwnData() throws Exception {
        // D1 <- D2 (CALL), D2 <- D3 (zero: NONE, no trade), D3 <- D1 (PUT; D3's own zero does not matter)
        RunRecord r = completed(armD(Map.of(D1, D2, D2, D3, D3, D1)));
        assertThat(sides(r)).containsExactly("2026-04-02 CALL 10:00:00", "2026-04-07 PUT 10:00:00");
        assertThat(r.details().path("addOverride").path("arm").asText()).isEqualTo("D");
    }

    @Test
    void armDDonorsMustBeTheRunsValidDays() throws Exception {
        LocalDate outside = LocalDate.of(2026, 4, 8);
        RunRecord r = run(armD(Map.of(D1, D2, D2, outside, D3, D1, outside, D3)), files());
        assertThat(r.status()).isEqualTo(RunStatus.FAILED);
        assertThat(r.error()).contains("2026-04-08");
    }

    @Test
    void evaluationModeIsRefused() throws Exception {
        ObjectNode cfg = config(4, 4, true);
        override(cfg, "REAL");
        ((ObjectNode) cfg.path("settings")).put("asOf", "10:00");
        RunRecord r = ENGINE.run(E021ConfigTest.config(cfg), List.of(new DataFile(null, day(D1, x -> 1.0))),
                RunMode.EVALUATION, null, null);
        assertThat(r.status()).isEqualTo(RunStatus.FAILED);
        assertThat(r.error()).contains("backtest only");
    }

    @Test
    void oneStrategyInstanceRunsSeedsWithoutLeakingState() throws Exception {
        ObjectNode a = armC("C".repeat(STEPS), "P".repeat(STEPS), "C".repeat(STEPS));
        ObjectNode b = armC("P".repeat(STEPS), "C".repeat(STEPS), "P".repeat(STEPS));
        RunRecord a1 = completed(a);
        RunRecord b1 = completed(b);
        RunRecord a2 = completed(a);
        assertSameRun(a2, a1);
        assertThat(a2.details().path("addOverride")).isEqualTo(a1.details().path("addOverride"));
        assertThat(sides(b1)).isNotEqualTo(sides(a1));
        assertThat(t("10:00")).isNotNull();
    }

    @Test
    void aLaterRunOnFewerDaysLogsOnlyItsOwnDays() throws Exception {
        ObjectNode real = config(1, 1, true);
        override(real, "REAL");
        assertThat(completed(real).details().path("addOverride").path("days").asInt()).isEqualTo(3);
        RunRecord one = run(real, List.of(files().get(2)));
        assertThat(one.status()).as(one.error()).isEqualTo(RunStatus.COMPLETED);
        assertThat(one.details().path("addOverride").path("days").asInt()).isEqualTo(1);
    }
}
