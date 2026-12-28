package com.tradeevo.strategies.spxv001;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.LocalDate;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.function.Consumer;
import java.util.function.Function;

import com.fasterxml.jackson.databind.node.ObjectNode;
import com.tradeevo.strategies.spxv002.ExitArm;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import static com.tradeevo.strategies.spxv001.ExpAQ1Plan.*;

/**
 * The G8 upstream gate over a chain the production stage writers make from synthetic inputs: one session reused
 * from the retained records and one re-executed. With -Dexpaq1.integration=dir the chain and the gate receipt are
 * kept there for the Python population builder's integration test.
 */
class ExpAQ1G8GateTest {
    private static final LocalDate REUSED = LocalDate.of(2026, 4, 9), AFFECTED = LocalDate.of(2026, 4, 6);
    private static final List<LocalDate> DATES = List.of(AFFECTED, REUSED);
    private static final ExitArm[] ARMS = {ExitArm.A1_NO_R2, ExitArm.A2_NO_HARVEST, ExitArm.A3_HOLD};
    private static final String SOURCE = "a".repeat(40);
    private static final ExpAQ1.Binding BINDING = new ExpAQ1.Binding(SOURCE, "e".repeat(64));
    private static final Function<Stage, List<Unit>> UNITS = stage -> switch (stage) {
        case G5 -> units(stage, REUSED, ExitArm.A0_CONTROL);
        case G6A -> units(stage, REUSED, ARMS);
        case G6C -> units(stage, REUSED, ExitArm.A2_NO_HARVEST);
        case G7 -> units(stage, AFFECTED, ARMS);
    };

    @TempDir static Path temporary;
    private static Path root;
    private static ExpAQ1.Evidence evidence;
    private static Path record;
    private static ExpAQ1U4.Record u4;
    private static int directory;

    @BeforeAll static void aChainWrittenByTheStageWriters() throws Exception {
        var kept = System.getProperty("expaq1.integration");
        root = kept == null ? temporary : Files.createDirectory(Path.of(kept));
        var archive = Files.createDirectory(root.resolve("archive"));
        var population = ExpAQ1PipelineTest.population(archive, VixQ1SessionDay.flat(), DATES);
        var reference = root.resolve("reference");
        ExpAQ1PipelineTest.referenceRun(population, archive, reference);
        var experiment = root.resolve("original");
        var treatments = experiment.resolve("treatments");
        // As the original EXP-V002-A runs: the replay clock without the entry orders' instants.
        ExpAQ1PipelineTest.originals(population, archive, reference, treatments, false);
        Files.writeString(treatments.resolve("run-manifest.json"), "{}");

        var preflight = ExpAQ1Compare.JSON.createObjectNode();
        var sessions = preflight.putArray("sessions");
        for (var date : DATES) sessions.addObject().put("date", date.toString()).put("settlementSpot", "6000");
        preflight.putArray("categoryAGaps");
        // The flat synthetic day rejects no VIX row, so to the preflight neither date is an affected one.
        ExpAQ1Preflight.run(population, archive, reference, preflight,
                new ExpAQ1Preflight.Expected(2, 2, 0, Set.of(), Set.copyOf(DATES)), root.resolve("preflight"));
        Files.copy(root.resolve("preflight/lc-matrix.json"), root.resolve("lc-matrix-as-built.json"));
        // The launcher's check wants the preflight of the bound source, committed; a test build is neither.
        matrix(root.resolve("preflight"), body -> body.putObject("engine").put("commit", "aaaaaaa")
                .put("dirty", false).put("version", "synthetic"));

        var pins = new TreeMap<String, String>();
        pin(pins, "reference/", reference);
        for (var arm : ARMS) pin(pins, "original/" + arm + "/", treatments.resolve(arm.name()));

        // Arm A1's per-run files are gone.
        var a1 = treatments.resolve(ExitArm.A1_NO_R2.name());
        // As in the retained evidence, only the affected sessions' original journals of this arm are pinned.
        pins.remove("original/A1_NO_R2/" + REUSED + "/v002-journal");
        delete(a1.resolve("runs"));
        var lines = Files.readAllLines(a1.resolve("sessions.jsonl"));
        var runs = new TreeMap<LocalDate, String>();
        for (int i = 0; i < lines.size(); i++) {
            var row = (ObjectNode) ExpAQ1Compare.read(lines.get(i));
            var date = LocalDate.parse(row.path("date").asText());
            runs.put(date, row.path("runId").asText());
        }
        var manifest = ExpAQ1Compare.JSON.createObjectNode().put("experiment", "EXP-V002-A");
        var inputs = manifest.putObject("inputs");
        for (var file : List.of("sessions.jsonl", "decisions.jsonl"))
            inputs.put("x/treatments/A1_NO_R2/" + file, ExpAReplay.sha256(a1.resolve(file)));
        Files.createDirectories(experiment.resolve("evidence"));
        Files.writeString(experiment.resolve("evidence/manifest.json"), manifest.toString());
        int decisions = Files.readAllLines(a1.resolve("decisions.jsonl")).size();
        var frozen = new ExpAQ1A1.Frozen(2, decisions, decisions, ExpAReplay.sha256(a1.resolve("sessions.jsonl")),
                ExpAReplay.sha256(a1.resolve("decisions.jsonl")), runs, Set.of(AFFECTED), 0, 0);
        evidence = new ExpAQ1.Evidence(reference, treatments, pins,
                ExpAQ1A1.load(experiment, frozen, Set.copyOf(DATES), ORIGINAL));

        for (var stage : Stage.values()) {
            var prior = new LinkedHashMap<Stage, Path>();
            for (var at : ExpAQ1.earlier(stage)) prior.put(at, root.resolve(at.name()));
            ExpAQ1.runStage(new ExpAQ1.Stage_(stage, UNITS.apply(stage), population, archive, evidence, prior,
                    root.resolve(stage.name()), SOURCE, "e".repeat(64), () -> 100_000_000_000L));
        }
        record = acceptance(dispositions -> {
            try {
                for (var line : Files.readAllLines(root.resolve("G7/a1-dispositions.jsonl"))) {
                    var item = ExpAQ1Compare.read(line);
                    if (item.path("kind").asText().equals("RETAINED_DIFFERENCE"))
                        dispositions.addObject().put("id", item.path("id").asText()).put("case", "A")
                                .put("status", "ACCEPTED_BY_COORDINATOR").put("basis", "synthetic basis");
                }
            } catch (IOException e) {
                throw new java.io.UncheckedIOException(e);
            }
        });
        Files.copy(record, root.resolve("acceptance.json"));
        u4 = determination(body -> {});
        var mapping = ExpAQ1Compare.JSON.createObjectNode();
        var dates = mapping.putObject("dates");
        for (var date : DATES) dates.putObject(date.toString()).put("value", "6000");
        Files.writeString(root.resolve("mapping.json"), mapping.toString());
        gate(root.resolve("preflight"), chain(), record, ExpAReplay.sha256(record), root.resolve("gate"));
    }

    private static final String ORIGINAL = "c".repeat(40);

    @Test void theReceiptBindsEveryPrerequisiteAndStatesEachGate() throws Exception {
        var receipt = ExpAQ1Compare.read(root.resolve("gate/g8-gate-receipt.json"));
        assertThat(receipt.path("status").asText()).isEqualTo("PASS");
        assertThat(receipt.path("recordType").asText()).isEqualTo("EXP_V002_A_Q1_G8_GATE_RECEIPT");
        BINDING.fields().forEach((field, value) -> assertThat(receipt.path(field).asText()).as(field).isEqualTo(value));
        for (var stage : Stage.values())
            assertThat(receipt.path("stageReceipts").path(stage.name()).asText())
                    .isEqualTo(ExpAReplay.sha256(root.resolve(stage + "/receipt.json")));
        assertThat(receipt.path("preflightSha256").asText())
                .isEqualTo(ExpAReplay.sha256(root.resolve("preflight/lc-matrix.json")));
        assertThat(receipt.path("acceptanceSha256").asText()).isEqualTo(ExpAReplay.sha256(record));
        assertThat(receipt.path("sources").size()).isEqualTo(8);
        for (var gate : List.of("U1", "U2", "U3", "U4", "U5", "U6")) {
            assertThat(receipt.path("gates").path(gate).path("status").asText()).as(gate).isEqualTo("PASS");
            assertThat(receipt.path("gates").path(gate).path("basis")).as(gate).isNotEmpty();
        }
        // The disposed difference really was in the evidence.
        assertThat(Files.readString(root.resolve("G7/a1-dispositions.jsonl")))
                .contains("result.journalRecords", "RETAINED_DIFFERENCE");
    }

    @Test void aMissingOrUnsuccessfulPreflightClosesTheGate() throws Exception {
        closed(temporary.resolve("absent"), chain(), record, "preflight");
        closed(changed(body -> body.put("status", "FAIL")), chain(), record, "preflight");
        closed(changed(body -> body.withObject("/matrix/LC3").put("status", "FAIL")), chain(), record, "LC3");
        closed(changed(body -> body.put("comparisonRegisterSha256", "0".repeat(64))), chain(), record,
                "comparisonRegisterSha256");
        closed(changed(body -> body.withObject("/engine").put("dirty", true)), chain(), record, "bound source");
        closed(changed(body -> body.withObject("/engine").put("commit", "bbbbbbb")), chain(), record,
                "bound source");
        // As this test build wrote it: neither committed nor the bound source.
        var built = copyPreflight();
        Files.copy(root.resolve("lc-matrix-as-built.json"), built.resolve("lc-matrix.json"),
                java.nio.file.StandardCopyOption.REPLACE_EXISTING);
        closed(built, chain(), record, "bound source");
    }

    @Test void aStageOrAcceptanceThatDoesNotHoldClosesTheGate() throws Exception {
        var missing = chain();
        missing.put(Stage.G6C, temporary.resolve("nothing"));
        closed(root.resolve("preflight"), missing, record, "G6C has not passed");
        var unresolved = acceptance(dispositions -> {});
        closed(root.resolve("preflight"), chain(), unresolved, "unresolved");
        var out = temporary.resolve("out" + ++directory);
        assertThatThrownBy(() -> gate(root.resolve("preflight"), chain(), record, "0".repeat(64), out))
                .hasMessageContaining("stated by the Coordinator");
        assertThat(out).doesNotExist();
    }

    private static void closed(Path preflight, Map<Stage, Path> chain, Path acceptance, String why) throws IOException {
        var out = temporary.resolve("out" + ++directory);
        assertThatThrownBy(() -> gate(preflight, chain, acceptance, ExpAReplay.sha256(acceptance), out))
                .hasMessageContaining(why);
        assertThat(out).doesNotExist();
    }

    private static void gate(Path preflight, Map<Stage, Path> chain, Path acceptance, String stated, Path output)
            throws IOException {
        ExpAQ1.writeG8Gate(chain, BINDING, evidence, UNITS, preflight, acceptance, stated, "synthetic acceptance",
                u4, output);
    }

    private static ExpAQ1U4.Record determination(Consumer<ObjectNode> change) throws IOException {
        var out = ExpAQ1Compare.JSON.createObjectNode();
        BINDING.fields().forEach(out::put);
        out.put("recordType", ExpAQ1U4.RECORD_TYPE).put("issuedBy", "COORDINATOR").put("stage1", ExpAQ1U4.STAGE1)
                .put("determination", ExpAQ1U4.STAGE2).put("coordinatorDecisionReference", "synthetic decision");
        for (var stage : List.of(Stage.G5, Stage.G6A, Stage.G6C))
            out.put(stage.name().toLowerCase(java.util.Locale.ROOT) + "ReceiptSha256",
                    ExpAReplay.sha256(root.resolve(stage + "/receipt.json")));
        change.accept(out);
        var path = temporary.resolve("u4-" + ++directory + ".json");
        Files.writeString(path, out.toString());
        return new ExpAQ1U4.Record(path, ExpAReplay.sha256(path));
    }

    @Test void theGateNeedsBothU4StagesBoundToThisEvidence() throws Exception {
        var held = u4;
        try {
            u4 = null;
            closed(root.resolve("preflight"), chain(), record, "no U4 stage 2 determination");
            u4 = new ExpAQ1U4.Record(held.file(), "0".repeat(64));
            closed(root.resolve("preflight"), chain(), record, "digest was stated");
            u4 = determination(body -> body.put("determination", "U4_HISTORICAL_CONDITIONS_NOT_ESTABLISHED"));
            closed(root.resolve("preflight"), chain(), record, "determination");
            u4 = determination(body -> body.put("g6aReceiptSha256", "0".repeat(64)));
            closed(root.resolve("preflight"), chain(), record, "g6aReceiptSha256");
            u4 = determination(body -> body.put("sourceCommit", "b".repeat(40)));
            closed(root.resolve("preflight"), chain(), record, "sourceCommit");
            u4 = determination(body -> body.remove("stage1"));
            closed(root.resolve("preflight"), chain(), record, "stage1");
            u4 = determination(body -> body.put("note", "free text"));
            closed(root.resolve("preflight"), chain(), record, "unknown field");
        } finally {
            u4 = held;
        }
    }

    @Test void everyReproductionUnitIsReconciledAndItsExpectedSetStored() throws Exception {
        var rows = Files.readAllLines(root.resolve("G6A/comparisons.jsonl"));
        assertThat(rows).hasSize(3).allSatisfy(row -> {
            var body = ExpAQ1Compare.read(row);
            assertThat(body.at("/clockReconciliation/status").asText()).isEqualTo(ExpAQ1Clock.RECONCILED);
            assertThat(body.at("/clockReconciliation/validatedAdded").asInt()).isPositive();
        });
        for (var arm : ARMS)
            assertThat(root.resolve("G6A/expected/" + arm + "-" + REUSED + ".json")).isRegularFile();
        assertThat(Files.readString(root.resolve("G6A/comparisons.jsonl"))).contains(ExpAQ1A1.LABEL);
        // C3 section 10.2: the explanatory stage states what its clock pairs establish, and judges nothing.
        for (var arm : ARMS)
            assertThat(ExpAQ1Compare.read(root.resolve("G7/clock/" + arm + "-" + AFFECTED + ".json")).path("status")
                    .asText()).isEqualTo(ExpAQ1Clock.VALIDATED);
    }

    private static Map<Stage, Path> chain() {
        var out = new LinkedHashMap<Stage, Path>();
        for (var stage : Stage.values()) out.put(stage, root.resolve(stage.name()));
        return out;
    }

    private static Path copyPreflight() throws IOException {
        var out = Files.createDirectory(temporary.resolve("preflight" + ++directory));
        Files.copy(root.resolve("preflight/lc-matrix.json"), out.resolve("lc-matrix.json"));
        return out;
    }

    private static Path changed(Consumer<ObjectNode> change) throws IOException {
        var out = copyPreflight();
        matrix(out, change);
        return out;
    }

    private static void matrix(Path preflight, Consumer<ObjectNode> change) throws IOException {
        var file = preflight.resolve("lc-matrix.json");
        var body = (ObjectNode) ExpAQ1Compare.read(file);
        change.accept(body);
        Files.writeString(file, ExpAQ1Compare.JSON.writeValueAsString(body));
    }

    private static Path acceptance(Consumer<com.fasterxml.jackson.databind.node.ArrayNode> dispositions)
            throws IOException {
        var out = ExpAQ1Compare.JSON.createObjectNode();
        BINDING.fields().forEach(out::put);
        out.put("recordType", "EXP_V002_A_Q1_G7_COORDINATOR_ACCEPTANCE").put("issuedBy", "COORDINATOR")
                .put("coordinatorDecisionReference", "synthetic decision")
                .put("coordinatorReadinessConfirmation", "synthetic confirmation")
                .put("g7ReceiptSha256", ExpAReplay.sha256(root.resolve("G7/receipt.json")))
                .put("dispositionItemsSha256", ExpAReplay.sha256(root.resolve("G7/a1-dispositions.jsonl")));
        dispositions.accept(out.putArray("dispositions"));
        var path = temporary.resolve("acceptance" + ++directory + ".json");
        Files.writeString(path, out.toString());
        return path;
    }

    private static List<Unit> units(Stage stage, LocalDate date, ExitArm... arms) {
        return java.util.Arrays.stream(arms).map(arm -> new Unit(stage, arm, date)).toList();
    }

    private static void pin(Map<String, String> out, String prefix, Path run) throws IOException {
        var records = ExpAQ1Evidence.records(run, Set.copyOf(DATES));
        for (var date : DATES)
            for (var name : List.of("v001-preparation", "v002-binding", "v002-result", "v002-journal"))
                out.put(prefix + date + "/" + name, ExpAReplay.sha256(records.artifact(date, name)));
    }

    private static void delete(Path path) throws IOException {
        if (Files.isDirectory(path))
            try (var files = Files.list(path)) {
                for (var file : files.toList()) delete(file);
            }
        Files.delete(path);
    }
}
