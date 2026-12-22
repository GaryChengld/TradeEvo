package com.tradeevo.strategies.spxv001;

import static com.tradeevo.strategies.spxv001.ExampleFixture.at;
import static com.tradeevo.strategies.spxv001.ExampleFixture.bd;
import static com.tradeevo.strategies.spxv001.ExampleFixture.t;
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.io.BufferedWriter;
import java.io.IOException;
import java.io.StringWriter;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.LocalTime;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.tradeevo.pricing.OptionType;
import com.tradeevo.store.RunArtifactStore;
import com.tradeevo.strategies.spxv001.SessionInputs.Day;
import com.tradeevo.strategies.spxv001.V001HistoricalInputs.*;
import com.tradeevo.strategies.spxv002.ExitArm;
import com.tradeevo.strategies.spxv002.FixedEntry;
import com.tradeevo.strategies.spxv002.HistoricalRun;
import com.tradeevo.strategies.spxv002.LifecycleCoverage;
import com.tradeevo.strategies.spxv002.V002Inputs.*;
import com.tradeevo.strategies.spxv002.V002Journal;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

/**
 * EXP-V002-A controlled cases 9, 10, 11 and 15 and the control replay mechanism, on a synthetic day run
 * through the historical preparation path. No historical population input is read.
 */
class ExpAReplayTest {
    @TempDir Path output;
    private static final ObjectMapper MAPPER = FixedEntry.mapper();
    private static final Calendar CALENDAR = new Calendar("synthetic","synthetic",Map.of(ExampleFixture.DATE,Day.NORMAL));
    private final HistoricalRunConfig config = HistoricalRunConfig.candidate(new HistoricalRunConfig.Fees(
            HistoricalRunConfig.FeeKind.CONFIGURED,bd("1.50"),"synthetic"),HistoricalRunConfig.Model.from(
            new com.tradeevo.pricing.SpreadPricers(pricing(),new ObjectMapper()).create(null),"synthetic"));

    private record Day1(ObjectNode archive, V001HistoricalInputs.Prepared prepared) {}
    private record Row(JsonNode session, List<JsonNode> decisions, HistoricalRun.Result result) {}

    private static Path pricing() {
        Path path = Path.of("config","pricing-models.json");
        return Files.exists(path) ? path : Path.of("..").resolve(path);
    }

    /** Flat 6000 day. Put strikes from 5970 carry credit: 1.01 (unfillable), then 1.20, then 0.20. */
    private Day1 day(boolean settled) { return day(settled,"0.20"); }

    /** lateCredit is the model credit from 11:30; 0.20 reaches harvest, 1.20 holds to settlement. */
    private Day1 day(boolean settled, String lateCredit) { return day(settled,lateCredit,OptionType.PUT,"6000"); }

    /** Credit sits on puts from 5970, or mirrored on calls up to 6030. */
    private Day1 day(boolean settled, String lateCredit, OptionType side, String settlement) {
        var archive = MAPPER.createObjectNode();
        var market = archive.putObject("market_data");
        var bars = market.putObject("spx").putArray("candles_5m");
        var vix = market.putArray("other_indexes_history");
        for (int i = 0; i < 78; i++) {
            LocalTime label = LocalTime.of(9,30).plusMinutes(5L * i);
            bars.addObject().put("t",label.toString()).put("o",6000).put("h",6003).put("l",5997).put("c",6000);
            vix.addObject().put("time",label.plusMinutes(5).toString()).put("vix",14.0);
        }
        V001HistoricalInputs.LegModel model = (spot,v,time,leg) -> {
            if (leg.type() != side || (side == OptionType.PUT ? leg.strike().compareTo(bd("5970")) < 0
                    : leg.strike().compareTo(bd("6030")) > 0)) return bd("2.00");
            String credit = time.isBefore(t("10:45")) ? "1.01" : time.isBefore(t("11:30")) ? "1.20" : lateCredit;
            return bd("2.00").add(bd(credit));
        };
        var labels = new Labels(BarLabel.INTERVAL_START_ET,PointLabel.OBSERVATION_ET,Vintage.ARCHIVED_VINTAGE_UNKNOWN,
                Vintage.ARCHIVED_VINTAGE_UNKNOWN,"synthetic");
        var input = new DayInput(ExampleFixture.DATE,archive,"synthetic",labels,
                new Eligibility(ExampleFixture.SERIES,at("09:00"),"synthetic"),Map.of(),Map.of(),List.of(),
                ListingKind.SIMULATED_FIVE_POINT,List.of(),"synthetic",SettlementKind.OFFICIAL,settled
                ? List.of(new Official(ExampleFixture.SERIES,bd(settlement),at("16:00"),at("16:20"),"synthetic")) : List.of());
        return new Day1(archive,V001HistoricalInputs.prepare(CALENDAR,input,config,model,"synthetic"));
    }

    private Row run(Day1 day, FixedEntry.Experiment experiment) throws IOException {
        var identity = new V002Journal.Identity("V002","r5",com.tradeevo.strategies.spxv002.V002Session.SOURCE_COMMIT,"fixture","fixture",Map.of(),Variant.E0_H,
                V002Journal.effectiveParameters());
        var binding = new HistoricalRun.Binding(UUID.randomUUID(),identity,
                new SessionContext(day.prepared().day(),SessionInputs.CLOSE,null,"synthetic"),day.prepared().series(),config,
                day.prepared().day().at(SessionInputs.CLOSE).plusSeconds(1200));
        var journal = new V002Journal();
        var result = HistoricalRun.runPrepared(binding,day.archive(),null,day.prepared().history(),
                day.prepared().settlement(),journal,new RunArtifactStore(output,MAPPER),experiment);
        var sessions = new StringWriter();
        var decisions = new StringWriter();
        try (var s = new BufferedWriter(sessions); var d = new BufferedWriter(decisions)) {
            V002HistoricalPopulation.summarize(s,d,result,journal);
        }
        List<JsonNode> rows = new ArrayList<>();
        for (String line : decisions.toString().split("\\R")) if (!line.isBlank()) rows.add(MAPPER.readTree(line));
        return new Row(MAPPER.readTree(sessions.toString()),rows,result);
    }

    private static List<String> orders(Row row) {
        List<String> result = new ArrayList<>();
        for (var o : row.session().path("finalAccounting").path("orders"))
            result.add(o.path("order").path("id").asLong() + " " + o.path("order").path("action").asText() + " "
                    + o.path("order").path("submitted").asText() + " " + o.path("proceeds").asText() + " "
                    + o.path("costs").asText() + " " + o.path("finalAt").asText());
        return result;
    }

    private static Map<String,String> ruleStatuses(Row row) {
        Map<String,String> result = new LinkedHashMap<>();
        for (var d : row.decisions()) for (var e : d.path("exit").path("evaluated"))
            result.put(d.path("nominal").asText() + " " + e.path("rule").asText(),e.path("status").asText());
        return result;
    }

    private static JsonNode closure(Row row) { return row.session().path("result").path("closure"); }

    @Test void controlReplayReproducesTheRecordedSessionIncludingUnfilledEntryOrders() throws Exception {
        var day = day(true);
        var original = run(day,null);
        assertThat(closure(original).path("reason").asText()).isEqualTo("EXIT_HARVEST");
        assertThat(orders(original).stream().filter(o -> o.contains("SELL_LIMIT"))).hasSizeGreaterThan(1);
        var entry = FixedEntry.from(original.session(),original.decisions());
        var control = run(day,new FixedEntry.Experiment(ExitArm.A0_CONTROL,entry));

        assertThat(orders(control)).isEqualTo(orders(original));
        assertThat(control.session().path("finalAccounting").path("fills"))
                .isEqualTo(original.session().path("finalAccounting").path("fills"));
        assertThat(control.session().path("position")).isEqualTo(original.session().path("position"));
        assertThat(closure(control)).isEqualTo(closure(original));
        assertThat(ruleStatuses(control)).isEqualTo(ruleStatuses(original));
        assertThat(control.decisions()).hasSameSizeAs(original.decisions());
        for (int i = 0; i < original.decisions().size(); i++)
            for (String field : List.of("nominal","reason","lifecycleState","sides","exit","storedEntry","positionDiagnostics"))
                assertThat(control.decisions().get(i).path(field)).as(field).isEqualTo(original.decisions().get(i).path(field));
    }

    @Test void controlReplayReproducesASettledSession() throws Exception {
        var day = day(true,"1.20");
        var original = run(day,null);
        assertThat(closure(original).path("settledExposure")).isNotEmpty();
        var control = run(day,new FixedEntry.Experiment(ExitArm.A0_CONTROL,FixedEntry.from(original.session(),original.decisions())));
        assertThat(closure(control)).isEqualTo(closure(original));
        assertThat(control.session().path("finalAccounting").path("transitions"))
                .isEqualTo(original.session().path("finalAccounting").path("transitions"));
        assertThat(control.session().path("finalAccounting").path("causes"))
                .isEqualTo(original.session().path("finalAccounting").path("causes"));
    }

    /** Writes synthetic arm outputs for the evidence tool smoke run when -DexpA.dump is given. */
    private void dump(String folder, Row row) throws IOException {
        String root = System.getProperty("expA.dump");
        if (root != null) try (var files = Files.walk(output)) {
            System.out.println("expA.dump artifact bytes " + files.filter(Files::isRegularFile)
                    .mapToLong(f -> f.toFile().length()).sum() + " after " + folder);
        }
        if (root == null) return;
        Path target = Files.createDirectories(Path.of(root,folder));
        Files.writeString(target.resolve("sessions.jsonl"),MAPPER.writeValueAsString(row.session()) + "\n");
        var lines = new StringBuilder();
        for (var d : row.decisions()) lines.append(MAPPER.writeValueAsString(d)).append('\n');
        Files.writeString(target.resolve("decisions.jsonl"),lines.toString());
    }

    @Test void everyArmKeepsTheEntryAndSideStatesAndEvolvesIndependently() throws Exception {
        var day = day(true);
        var original = run(day,null);
        var entry = FixedEntry.from(original.session(),original.decisions());
        Map<ExitArm,Row> forward = new LinkedHashMap<>(), reverse = new LinkedHashMap<>();
        for (var arm : ExitArm.values()) forward.put(arm,run(day,new FixedEntry.Experiment(arm,entry)));
        var arms = new ArrayList<>(List.of(ExitArm.values()));
        java.util.Collections.reverse(arms);
        for (var arm : arms) reverse.put(arm,run(day,new FixedEntry.Experiment(arm,
                FixedEntry.from(original.session(),original.decisions()))));

        dump("original",original);
        for (var arm : ExitArm.values()) {
            var row = forward.get(arm);
            dump((arm == ExitArm.A0_CONTROL ? "control/" : "treatment/") + arm.name(),row);
            assertThat(orders(row)).as(arm.name()).isEqualTo(orders(reverse.get(arm)));
            assertThat(closure(row)).isEqualTo(closure(reverse.get(arm)));
            assertThat(row.session().path("position")).isEqualTo(original.session().path("position"));
            var entryOrders = orders(original).stream().filter(o -> o.contains("SELL_LIMIT")).toList();
            assertThat(orders(row).stream().filter(o -> o.contains("SELL_LIMIT"))).containsExactlyElementsOf(entryOrders);
            for (int i = 0; i < row.decisions().size(); i++)
                assertThat(row.decisions().get(i).path("sides")).isEqualTo(original.decisions().get(i).path("sides"));
        }
        assertThat(closure(forward.get(ExitArm.A1_NO_R2))).isEqualTo(closure(original));
        assertThat(closure(forward.get(ExitArm.A2_NO_HARVEST)).path("reason").asText()).isEqualTo("SETTLED_LATE_HOLD");
        assertThat(ruleStatuses(forward.get(ExitArm.A2_NO_HARVEST))).containsValue("SUPPRESSED_CONDITION_TRUE");
        var held = forward.get(ExitArm.A3_HOLD);
        assertThat(closure(held).path("reason").asText()).isEqualTo("SETTLED_HOLD_COMPARATOR");
        assertThat(orders(held)).noneMatch(o -> o.contains("BUY_TO_CLOSE"));
        assertThat(held.decisions()).noneMatch(d -> "HOLD_LATE".equals(d.path("reason").asText()));
        // Residual settlement: entry legs only are charged.
        assertThat(held.session().path("finalAccounting").path("orders").findValues("costs").stream()
                .map(c -> c.decimalValue()).reduce(java.math.BigDecimal.ZERO,java.math.BigDecimal::add)).isEqualByComparingTo("3.00");
    }

    /** CR-A03: hold comparator on a call spread, settled out of the money, partial width and full width. */
    @Test void holdComparatorSettlesCallSpreads() throws Exception {
        var original = run(day(true,"1.20",OptionType.CALL,"6000"),null);
        var position = original.session().path("position");
        assertThat(position.path("pair").path("side").asText()).isEqualTo("BEAR_CALL");
        var shortStrike = position.path("pair").path("shortStrike").decimalValue();
        var credit = position.path("credit").decimalValue();
        var entry = FixedEntry.from(original.session(),original.decisions());
        String[][] cases = {{"-1.00","0"},{"2.30","2.30"},{"25.00","10"}};
        for (String[] expected : cases) {
            var spot = shortStrike.add(bd(expected[0])).toPlainString();
            var row = run(day(true,"1.20",OptionType.CALL,spot),new FixedEntry.Experiment(ExitArm.A3_HOLD,entry));
            var closure = closure(row);
            assertThat(closure.path("reason").asText()).isEqualTo("SETTLED_HOLD_COMPARATOR");
            assertThat(closure.path("debit").decimalValue()).isEqualByComparingTo(expected[1]);
            assertThat(closure.path("gross").decimalValue())
                    .isEqualByComparingTo(credit.subtract(bd(expected[1])).multiply(bd("100")));
            assertThat(closure.path("settledExposure")).hasSize(2);
            assertThat(orders(row)).noneMatch(o -> o.contains("BUY_TO_CLOSE") || o.contains("FLATTEN"));
            assertThat(row.session().path("finalAccounting").path("feeReceipts")).hasSize(2);
            assertThat(row.session().path("finalAccounting").path("orders").findValues("costs").stream()
                    .map(c -> c.decimalValue()).reduce(java.math.BigDecimal.ZERO,java.math.BigDecimal::add))
                    .isEqualByComparingTo("3.00");
        }
    }

    @Test void aChangedRecordedEntryStopsTheReplay() throws Exception {
        var day = day(true);
        var original = run(day,null);
        ObjectNode session = original.session().deepCopy();
        ((ObjectNode) session.path("finalAccounting").path("orders").get(0).path("order")).put("quantity",2);
        var result = run(day,new FixedEntry.Experiment(ExitArm.A0_CONTROL,FixedEntry.from(session,original.decisions()))).result();
        assertThat(result.status()).isEqualTo(HistoricalRun.Status.TECHNICALLY_INCOMPLETE);
        assertThat(result.failureMessage()).contains("differs from the recorded order");
    }

    @Test void missingSettlementStaysInATreatmentAndStopsTheControl() throws Exception {
        var complete = day(true);
        var original = run(complete,null);
        var entry = FixedEntry.from(original.session(),original.decisions());
        var result = run(day(false),new FixedEntry.Experiment(ExitArm.A3_HOLD,entry)).result();
        assertThat(result.status()).isEqualTo(HistoricalRun.Status.NOT_TERMINAL_AT_HORIZON);
        ExpAReplay.requireUsable(ExitArm.A3_HOLD,ExampleFixture.DATE,false,result);
        assertThatThrownBy(() -> ExpAReplay.requireUsable(ExitArm.A0_CONTROL,ExampleFixture.DATE,false,result))
                .hasMessageStartingWith("STOP");
    }

    @Test void coverageListsOnlyWhatIsUnavailableAfterTheEntry() throws Exception {
        var day = day(true);
        var original = run(day,null);
        var entry = FixedEntry.from(original.session(),original.decisions());
        var filled = entry.orders().values().stream().filter(o -> !o.fills().isEmpty()).findFirst().orElseThrow().order();
        var gaps = LifecycleCoverage.gaps(day.prepared().day(),day.prepared().history(),filled.pair(),filled.nominal(),config);
        assertThat(gaps).allSatisfy(g -> assertThat((Integer) g.get("slot")).isGreaterThan(12));
    }

    @Test void treatmentsAreRefusedWithoutAPassedGateForTheSameControlOutput() throws Exception {
        Path control = Files.createDirectories(output.resolve("control").resolve("A0_CONTROL"));
        Files.writeString(control.resolve("sessions.jsonl"),"{}\n");
        Files.writeString(control.resolve("decisions.jsonl"),"{}\n");
        Path gate = output.resolve("gate.json");
        String source = "a".repeat(40);
        var body = MAPPER.createObjectNode().put("CONTROL_REPLAY_FIDELITY","PASS").put("controlSourceCommit",source)
                .put("controlSessionsSha256",ExpAReplay.sha256(control.resolve("sessions.jsonl")))
                .put("controlDecisionsSha256",ExpAReplay.sha256(control.resolve("decisions.jsonl")));
        Files.writeString(gate,body.toString());
        ExpAReplay.requirePassedGate(control.getParent(),gate,source);
        Files.writeString(gate,body.put("CONTROL_REPLAY_FIDELITY","FAIL").toString());
        assertThatThrownBy(() -> ExpAReplay.requirePassedGate(control.getParent(),gate,source)).isInstanceOf(IllegalStateException.class);
        Files.writeString(gate,body.put("CONTROL_REPLAY_FIDELITY","PASS").toString());
        Files.writeString(control.resolve("sessions.jsonl"),"{\"changed\":true}\n");
        assertThatThrownBy(() -> ExpAReplay.requirePassedGate(control.getParent(),gate,source)).isInstanceOf(IllegalStateException.class);
        assertThatThrownBy(() -> ExpAReplay.main(new String[] {"CONTROL","b","a","o",output.resolve("x").toString(),source,"NOT"}))
                .hasMessageContaining("authorization");
    }
}
