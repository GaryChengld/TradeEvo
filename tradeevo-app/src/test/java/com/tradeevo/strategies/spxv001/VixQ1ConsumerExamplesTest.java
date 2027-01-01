package com.tradeevo.strategies.spxv001;

import static com.tradeevo.strategies.spxv001.ExampleFixture.at;
import static com.tradeevo.strategies.spxv001.ExampleFixture.bd;
import static com.tradeevo.strategies.spxv001.VixInputPolicy.LEDGER_ONLY;
import static com.tradeevo.strategies.spxv001.VixInputPolicy.VIX_Q1;
import static com.tradeevo.strategies.spxv001.VixQ1Fixture.current;
import static com.tradeevo.strategies.spxv001.VixQ1Fixture.rows;
import static com.tradeevo.strategies.spxv001.VixQ1SessionDay.flat;
import static com.tradeevo.strategies.spxv001.VixQ1SessionDay.model;
import static com.tradeevo.strategies.spxv001.VixQ1SessionDay.prepare;
import static com.tradeevo.strategies.spxv001.VixQ1SessionDay.run;
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.assertj.core.api.Assertions.within;

import java.io.IOException;
import java.math.BigDecimal;
import java.nio.file.Path;
import java.time.LocalTime;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;

import com.fasterxml.jackson.databind.JsonNode;
import com.tradeevo.pricing.OptionType;
import com.tradeevo.strategies.spxv001.Execution.Action;
import com.tradeevo.strategies.spxv001.Execution.Exposure;
import com.tradeevo.strategies.spxv001.Execution.Order;
import com.tradeevo.strategies.spxv001.SessionInputs.Vix;
import com.tradeevo.strategies.spxv001.Valuations.Leg;
import com.tradeevo.strategies.spxv001.Valuations.Snapshot;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

/** Frozen VIX-Q1 policy (StrategyResearch 8c911d9d) section 5, groups C, D (except D9, D10) and E (except E4). */
class VixQ1ConsumerExamplesTest {
    @TempDir Path output;

    /** The flat day with every row from 10:45 to 10:59 replaced by the given rows. */
    private static Map<String, Double> around11(Map<String, Double> window) {
        var day = flat();
        day.keySet().removeIf(label -> label.compareTo("10:45") >= 0 && label.compareTo("11:00") < 0);
        day.putAll(window);
        return day;
    }

    private static final Map<String, Double> B1 = Map.of("10:54", 16.0, "10:59", 66.0);
    private static final Map<String, Double> B5 = Map.of("10:49", 16.0, "10:59", 66.0);

    private static List<Vix> causalRows() {
        return rows("10:45=16.00", "10:52=30.00", "10:59=30.20");
    }

    private static Snapshot snapshot(V001HistoricalInputs.Prepared prepared, String label) {
        return prepared.history().snapshots().stream().filter(s -> s.observed().equals(at(label))).findFirst()
                .orElseThrow();
    }

    private static JsonNode volatility(JsonNode decision) {
        return decision.path("sides").path("BULL_PUT").path("volatility");
    }

    @Test void C1() {
        assertThat(current(VixQ1.apply(causalRows()), "10:55")).isEqualTo(16.00);
    }
    @Test void C2() {
        assertThat(current(VixQ1.apply(causalRows()), "11:00")).isEqualTo(30.20);
    }
    @Test void C3() {
        var full = VixQ1.apply(causalRows());
        var cut = VixQ1.apply(causalRows().stream().filter(p -> !p.available().isAfter(at("10:56"))).toList());
        assertThat(current(full, "10:55")).isEqualTo(16.00).isEqualTo(current(cut, "10:55"));
        assertThat(full.subList(0, cut.size())).isEqualTo(cut);
    }

    private static Map<String, Double> rulerDay() {
        var day = flat();
        day.keySet().removeIf(label -> label.compareTo("10:05") < 0);
        day.put("09:34", 16.0);
        day.put("09:55", 30.0);
        day.put("10:01", 30.2);
        return day;
    }

    @Test void C4() throws IOException {
        var run = run(rulerDay(), VIX_Q1, "10:45", output);
        assertThat(run.at("10:00").path("reason").asText()).isEqualTo("NO_TRADE_NO_RULER");
        assertThat(run.decisions().values()).allSatisfy(row -> assertThat(row.path("ruler").isNumber()).isFalse());
    }
    @Test void C5() throws IOException {
        var day = rulerDay();
        day.put("09:40", 16.1);
        var run = run(day, VIX_Q1, "10:45", output);
        double expected = 6000 * 16.1 / 100 / 140.1999;
        assertThat(run.at("10:00").path("ruler").asDouble()).isCloseTo(expected, within(1e-4));
        assertThat(run.at("10:30").path("ruler").asDouble()).isCloseTo(expected, within(1e-4));
    }
    @Test void C6() {
        var day = flat();
        day.keySet().removeIf(label -> label.compareTo("10:45") >= 0 && label.compareTo("11:05") < 0);
        day.put("10:45", 16.0);
        day.put("10:52", 30.0);
        day.put("10:59", 30.2);
        Map<LocalTime, Double> used = new HashMap<>();
        var full = prepare(day, VIX_Q1, model("10:45", used));
        assertThat(used.get(LocalTime.of(10, 55))).isEqualTo(16.0);
        assertThat(used.get(LocalTime.of(11, 0))).isEqualTo(30.2);
        // The 10:55 snapshot is the same when the later confirmation is not in the input at all.
        var cut = new TreeMap<>(day);
        cut.keySet().removeIf(label -> label.compareTo("10:59") >= 0);
        assertThat(snapshot(full, "10:55")).isEqualTo(snapshot(prepare(cut, VIX_Q1, model("10:45", null)), "10:55"));
    }
    @Test void C7() throws IOException {
        var day = flat();
        day.keySet().removeIf(label -> label.compareTo("10:45") >= 0 && label.compareTo("11:25") < 0);
        day.put("10:45", 16.0);
        day.put("10:52", 30.0);
        day.put("10:59", 30.2);
        day.put("11:24", 30.25);
        var volatility = volatility(run(day, VIX_Q1, "15:55", output).at("11:25"));
        assertThat(volatility.path("current").path("value").asDouble()).isEqualTo(30.25);
        assertThat(volatility.path("reference").path("value").asDouble()).isEqualTo(16.0);
        assertThat(volatility.path("deltaV").asDouble()).isCloseTo(0.6369, within(1e-4));
    }

    @Test void D1() throws IOException {
        var fallback = run(around11(B1), VIX_Q1, "15:55", output).at("11:00");
        assertThat(fallback.path("currentVix").path("value").asDouble()).isEqualTo(16.0);
        assertThat(fallback.path("reason").asText()).isNotEqualTo("WAIT_VIX_STALE");
        var run = run(around11(B5), VIX_Q1, "15:55", output);
        assertThat(run.at("11:00").path("reason").asText()).isEqualTo("WAIT_VIX_STALE");
        assertThat(run.at("11:05").path("currentVix").path("value").asDouble()).isEqualTo(16.0);
    }
    @Test void D2() throws IOException {
        var day = flat();
        day.put("09:35", 142.0);
        day.put("09:40", 16.0);
        assertThat(run(day, VIX_Q1, "15:55", output).at("10:00").path("ruler").asDouble())
                .isCloseTo(6.8474, within(1e-4));
        day.keySet().removeIf(label -> label.compareTo("10:05") < 0);
        day.put("09:35", 142.0);
        assertThat(run(day, VIX_Q1, "15:55", output).at("10:00").path("reason").asText())
                .isEqualTo("NO_TRADE_NO_RULER");
    }
    @Test void D3() {
        assertThat(current(VixQ1.apply(rows("10:51=16.00", "10:55=66.0", "10:59=142.0")), "11:00")).isEqualTo(16.0);
    }
    @Test void D4() throws IOException {
        var day = flat();
        day.keySet().removeIf(label -> label.compareTo("10:15") >= 0 && label.compareTo("10:35") < 0);
        day.put("10:24", 16.0);
        day.put("10:29", 142.0);
        var volatility = volatility(run(day, VIX_Q1, "15:55", output).at("11:00"));
        assertThat(volatility.path("reference").path("value").asDouble()).isEqualTo(16.0);
    }
    @Test void D5() throws IOException {
        var run = run(around11(B1), VIX_Q1, "11:00", output);
        assertThat(run.at("11:00").path("entry").path("selected").isObject()).isTrue();
        assertThat(run.decisions().values().stream().map(row -> row.path("storedEntry").path("vix"))
                .filter(JsonNode::isNumber).map(JsonNode::asDouble).distinct()).containsExactly(16.0);
    }
    @Test void D6() throws IOException {
        var volatility = volatility(run(around11(B1), VIX_Q1, "15:55", output).at("11:00"));
        assertThat(volatility.path("deltaV").asDouble(99)).isEqualTo(0.0);
        assertThat(volatility.path("state").asText()).isEqualTo("N");
    }
    @Test void D7() {
        Map<LocalTime, Double> used = new HashMap<>();
        prepare(around11(B1), VIX_Q1, model("10:45", used));
        assertThat(used.get(LocalTime.of(11, 0))).isEqualTo(16.0);
        assertThat(used.values()).doesNotContain(66.0);
    }

    /** The model prices the short put at VIX/10, so a fill shows which VIX its snapshot used. */
    @Test void D8() {
        var day = around11(B1);
        day.keySet().removeIf(label -> label.compareTo("11:00") >= 0 && label.compareTo("11:05") < 0);
        day.put("11:00", 16.20);
        day.put("11:04", 16.25);
        V001HistoricalInputs.LegModel priced = (spot, vix, time, leg) ->
                leg.strike().compareTo(bd("5980")) == 0 ? BigDecimal.valueOf(vix).movePointLeft(1) : bd("0.10");
        var prepared = prepare(day, VIX_Q1, priced);
        var s1 = snapshot(prepared, "11:00");
        var s2 = snapshot(prepared, "11:05");
        assertThat(s1.completed()).isEqualTo(at("11:01"));
        assertThat(s2.completed()).isEqualTo(at("11:06"));
        var shortLeg = new Leg(prepared.series(), OptionType.PUT, bd("5980"));
        var longLeg = new Leg(prepared.series(), OptionType.PUT, bd("5970"));
        var both = List.of(s1, s2);
        assertThat(shortValueAtFill(prepared, both, shortLeg, longLeg, "11:01", "11:01:01")).isEqualByComparingTo("1.60");
        assertThat(shortValueAtFill(prepared, both, shortLeg, longLeg, "11:02:59", "11:03")).isEqualByComparingTo("1.60");
        assertThat(shortValueAtFill(prepared, both, shortLeg, longLeg, "11:06", "11:06:01")).isEqualByComparingTo("1.625");
    }

    /** Buys the spread to close and returns the snapshot value of the short leg used by the fill. */
    private static BigDecimal shortValueAtFill(V001HistoricalInputs.Prepared prepared, List<Snapshot> snapshots,
                                               Leg shortLeg, Leg longLeg, String submit, String expectedFill) {
        var config = VixQ1SessionDay.config();
        var simulator = new HistoricalAtomicSimulator(prepared.series(), at("16:00"), config, snapshots);
        var submitted = ExampleFixture.NORMAL.at(LocalTime.parse(submit));
        simulator.advanceTo(submitted);
        var pair = new Valuations.Pair(prepared.series(), com.tradeevo.pricing.SpreadDirection.BULL_PUT,
                shortLeg.strike(), longLeg.strike());
        simulator.submit(new Order(1, Action.BUY_TO_CLOSE, pair, 1, null, LocalTime.parse(submit),
                submitted, submitted.plusSeconds(300),
                List.of(new Exposure(shortLeg, 1), new Exposure(longLeg, -1))));
        var report = simulator.advanceTo(at("11:20")).getFirst();
        assertThat(report.occurred()).isEqualTo(ExampleFixture.NORMAL.at(LocalTime.parse(expectedFill)));
        var fill = report.fills().stream().filter(f -> f.contract().equals(shortLeg)).findFirst().orElseThrow();
        return fill.price().subtract(config.adversePointsPerLeg());
    }

    @Test void E1() {
        assertThat(current(prepare(around11(B1), LEDGER_ONLY).history().vix(), "11:00")).isEqualTo(66.0);
    }
    @Test void E2() {
        assertThat(VixInputPolicy.parse("VIX-Q1")).isEqualTo(VIX_Q1);
        assertThat(VixInputPolicy.parse(null)).isEqualTo(LEDGER_ONLY);
        for (String unknown : List.of("VIX-Q2", "vix-q1", "LEDGER_ONLY", ""))
            assertThatThrownBy(() -> VixInputPolicy.parse(unknown)).isInstanceOf(IllegalArgumentException.class)
                    .hasMessageContaining("Unknown input quality policy");
        var target = output.resolve("never-created");
        var authorization = "V002_R5_HISTORICAL_IMPLEMENTATION_AND_BACKTEST_AUTHORIZED";
        assertThatThrownBy(() -> V002HistoricalPopulation.main(new String[] {"PREFLIGHT", "b", "a", target.toString(),
                "0".repeat(40), authorization, "VIX-Q2"})).hasMessageContaining("Unknown input quality policy");
        assertThatThrownBy(() -> V002HistoricalPopulation.main(new String[] {"RUN", "b", "a", target.toString(),
                "0".repeat(40), authorization, "VIX-Q1"}))
                .hasMessageContaining("VIX-Q1 historical evaluation is not authorized");
        assertThat(target).doesNotExist();
    }
    /** V001 calls the preparation without a policy; it must get the ledger-only rows. */
    @Test void E3() {
        var day = around11(B1);
        var unnamed = VixQ1SessionDay.prepareUnnamed(day);
        assertThat(unnamed).isEqualTo(prepare(day, LEDGER_ONLY));
        assertThat(current(unnamed.history().vix(), "11:00")).isEqualTo(66.0);
    }
    @Test void E5() {
        var clean = flat();
        clean.put("10:30", 17.5);
        assertThat(prepare(clean, VIX_Q1)).isEqualTo(prepare(clean, LEDGER_ONLY));
    }
    @Test void E6() {
        var raw = rows("10:44=16.00", "10:45=30.00", "10:46=30.20x", "10:47=16.10");
        assertThat(VixQ1Fixture.statuses(raw)).isEqualTo("ACCEPTED,JUMP,LEDGER_EXCLUDED,ACCEPTED");
    }
}
