package com.tradeevo.strategies.spxv001;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.security.MessageDigest;
import java.time.LocalDate;
import java.util.HexFormat;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.UUID;

import com.fasterxml.jackson.databind.node.ObjectNode;
import com.tradeevo.store.RunArtifactStore;
import com.tradeevo.strategies.spxv001.SessionInputs.Day;
import com.tradeevo.strategies.spxv002.ExitArm;
import com.tradeevo.strategies.spxv002.FixedEntry;
import com.tradeevo.strategies.spxv002.HistoricalRun;
import com.tradeevo.strategies.spxv002.V002Inputs.Variant;
import com.tradeevo.strategies.spxv002.V002Journal;
import org.junit.jupiter.api.MethodOrderer;
import org.junit.jupiter.api.Order;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.TestMethodOrder;
import org.junit.jupiter.api.io.CleanupMode;
import org.junit.jupiter.api.io.TempDir;

import static com.tradeevo.strategies.spxv001.ExpAQ1Plan.*;

/**
 * The whole EXP-V002-A-Q1 chain over one synthetic session: a corrected control reference, G5, G6 (a to d), G7
 * and the lifecycle preflight. No historical input is read. With -Dexpaq1.reference=dir the reference run is
 * kept there and reused by a later process, so the replay is compared across processes.
 */
@TestMethodOrder(MethodOrderer.OrderAnnotation.class)
class ExpAQ1PipelineTest {
    @TempDir(cleanup = CleanupMode.ON_SUCCESS) static Path temp;
    private static final String SOURCE = "a".repeat(40);
    private static final LocalDate DATE = ExampleFixture.DATE;
    private static final String AUTHORIZATION = "e".repeat(64);
    private static final ExpAQ1.Binding BINDING = new ExpAQ1.Binding(SOURCE, AUTHORIZATION);
    private static final ExitArm[] ARMS = {ExitArm.A1_NO_R2, ExitArm.A2_NO_HARVEST, ExitArm.A3_HOLD};
    private static V002HistoricalPopulation.Population population;
    private static Path reference;

    static V002HistoricalPopulation.Population population(Path archive, Map<String, Double> vix) throws Exception {
        return population(archive, vix, List.of(DATE));
    }

    /** The same synthetic flat day under each of the given dates. */
    static V002HistoricalPopulation.Population population(Path archive, Map<String, Double> vix, List<LocalDate> dates)
            throws Exception {
        var mapper = VixQ1SessionDay.MAPPER;
        var bytes = mapper.writeValueAsBytes(VixQ1SessionDay.archive(vix));
        var data = mapper.createObjectNode();
        var modeled = mapper.createObjectNode();
        ObjectNode settlements = mapper.createObjectNode();
        var calendar = new TreeMap<LocalDate, Day>();
        var hash = HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(bytes));
        for (var date : dates) {
            var id = "SPXW:" + date + ":PM";
            Files.write(archive.resolve(date + ".json"), bytes);
            data.withObject("/dates").putObject(date.toString()).put("archiveSha256", hash);
            data.withObject("/series").putObject(date.toString()).put("seriesId", id).put("expiration", date.toString())
                    .put("expirationType", "PM").put("status", "MATCHED_RETROSPECTIVE").put("archiveResponseSha256", "r");
            modeled.putObject(date.toString()).put("seriesId", id).put("expiration", date.toString())
                    .put("expirationType", "PM").put("status", "RULE_BASED_MODELED").put("zone", "America/New_York")
                    .put("modeledAvailableAt", date + "T09:30:00").put("rule", "synthetic")
                    .put("retrospectiveReconciliation", "MATCHED");
            settlements.withObject("/dates").putObject(date.toString()).put("seriesId", id)
                    .put("valueSource", "OFFICIAL_CBOE_SPXW_SPX")
                    .put("availabilitySource", "MODELED_EXPIRATION_PLUS_1200S").put("archiveResponseSha256", "r")
                    .put("value", "6000");
            calendar.put(date, Day.NORMAL);
        }
        var ledger = mapper.createObjectNode().put("schema", "v001-r5-proposed-exploratory-vix-quality-1")
                .put("status", "PROPOSED_OD_H05").put("scope", "EXPLORATORY_HISTORICAL_MODEL_EVALUATION")
                .put("populationSha256", "p")
                .put("rowIdentity", "SESSION_DATE_SOURCE_SHA256_ZERO_BASED_OTHER_INDEXES_HISTORY_ORDINAL");
        ledger.putObject("datesWithFlags");
        return new V002HistoricalPopulation.Population(data, modeled, settlements,
                ExploratoryVixQuality.parse(ledger, data.required("dates"), "p"),
                new V001HistoricalInputs.Calendar("synthetic", "synthetic", calendar),
                VixQ1SessionDay.config());
    }

    /** The corrected control as the population run records it: E-0/H under VIX-Q1, no experiment. */
    static void referenceRun(V002HistoricalPopulation.Population p, Path archive, Path output) throws IOException {
        Files.createDirectories(output);
        V002HistoricalPopulation.writeNew(output.resolve("run-manifest.json"), Map.of("runId", "synthetic-reference",
                "sourceCommit", "f".repeat(40), "INPUT_QUALITY_POLICY_ID", "VIX-Q1", "configuration", p.configuration()));
        var store = new RunArtifactStore(output, ExpAQ1Compare.JSON_WRITER);
        try (var sessions = Files.newBufferedWriter(output.resolve("sessions.jsonl"), StandardOpenOption.CREATE_NEW);
             var decisions = Files.newBufferedWriter(output.resolve("decisions.jsonl"), StandardOpenOption.CREATE_NEW)) {
            ExpAReplay.sessions(p, archive, VixInputPolicy.VIX_Q1, (date, raw, prepared, context) -> {
                var identity = new V002Journal.Identity("V002", "r5", "ceabb539e313e7a03694e6b6f98583b9df845628",
                        "f".repeat(40), "MODEL / V001 inherited F5", Map.of("pricing", p.configuration().model().provenance()),
                        Variant.E0_H, V002Journal.effectiveParameters());
                var binding = new HistoricalRun.Binding(UUID.randomUUID(), identity, context, prepared.series(),
                        p.configuration(), prepared.day().at(SessionInputs.CLOSE).plusSeconds(1200));
                var journal = new V002Journal();
                store.save(binding.runId().toString(), "v001-preparation", Map.of("provenance", prepared.provenance(),
                        "coverageIssues", prepared.issues(), "pricingEvidence", prepared.pricingEvidence()));
                var result = HistoricalRun.runPrepared(binding, raw, null, prepared.history(), prepared.settlement(),
                        journal, store);
                V002HistoricalPopulation.summarize(sessions, decisions, result, journal);
            });
        }
    }

    /** The stand-in for the original treatment records: the same arms, run without a comparison. */
    /** entryClock false replays as the original EXP-V002-A runs did. */
    static void originals(V002HistoricalPopulation.Population population, Path archive, Path reference, Path root,
            boolean entryClock) throws IOException {
        var entries = ExpAReplay.read(reference, Map.of());
        for (var arm : ARMS) {
            var output = Files.createDirectories(root.resolve(arm.name()));
            var store = new RunArtifactStore(output, ExpAQ1Compare.JSON_WRITER);
            try (var sessions = Files.newBufferedWriter(output.resolve("sessions.jsonl"), StandardOpenOption.CREATE_NEW);
                 var decisions = Files.newBufferedWriter(output.resolve("decisions.jsonl"),
                         StandardOpenOption.CREATE_NEW)) {
                ExpAReplay.sessions(population, archive, VixInputPolicy.VIX_Q1, (date, raw, prepared, context) -> {
                    var identity = new V002Journal.Identity("V002", "r5", "ceabb539e313e7a03694e6b6f98583b9df845628",
                            "c".repeat(40), "MODEL / V001 inherited F5",
                            Map.of("pricing", population.configuration().model().provenance()), Variant.E0_H,
                            V002Journal.effectiveParameters());
                    var binding = new HistoricalRun.Binding(UUID.randomUUID(), identity, context, prepared.series(),
                            population.configuration(), prepared.day().at(SessionInputs.CLOSE).plusSeconds(1200));
                    var journal = new V002Journal();
                    store.save(binding.runId().toString(), "v001-preparation", Map.of("provenance",
                            prepared.provenance(), "coverageIssues", prepared.issues(), "pricingEvidence",
                            prepared.pricingEvidence()));
                    var result = HistoricalRun.runPrepared(binding, raw, null, prepared.history(),
                            prepared.settlement(), journal, store,
                            new FixedEntry.Experiment(arm, entries.entry(date), EXPERIMENT, entryClock));
                    V002HistoricalPopulation.summarize(sessions, decisions, result, journal);
                });
            }
        }
    }

    private static ExpAQ1.Evidence evidence() {
        return new ExpAQ1.Evidence(reference, temp.resolve("originals"), Map.of());
    }

    private static ExpAQ1.Stage_ stage(Stage stage, List<Unit> units, String name) {
        var prior = new java.util.LinkedHashMap<Stage, Path>();
        for (var at : ExpAQ1.earlier(stage)) prior.put(at, temp.resolve(at.name()));
        return new ExpAQ1.Stage_(stage, units, population, temp, evidence(), prior, temp.resolve(name), SOURCE,
                AUTHORIZATION, () -> 100_000_000_000L);
    }

    private static List<Unit> units(Stage stage, ExitArm... arms) {
        return java.util.Arrays.stream(arms).map(arm -> new Unit(stage, arm, DATE)).toList();
    }

    private static List<Unit> unitsOf(Stage stage) {
        return switch (stage) {
            case G5 -> units(stage, ExitArm.A0_CONTROL);
            case G6C -> units(stage, ExitArm.A2_NO_HARVEST);
            default -> units(stage, ARMS);
        };
    }

    private static void run(ExpAQ1.Stage_ s) throws IOException {
        try {
            ExpAQ1.runStage(s);
        } catch (IllegalStateException failure) {
            var comparisons = s.output().resolve("comparisons.jsonl");
            throw new AssertionError(failure.getMessage() + "\n"
                    + (Files.exists(comparisons) ? Files.readString(comparisons) : ""), failure);
        }
    }

    private static void requireChain(Stage stage) throws IOException {
        var prior = new java.util.LinkedHashMap<Stage, Path>();
        for (var at : ExpAQ1.earlier(stage)) prior.put(at, temp.resolve(at.name()));
        ExpAQ1.requireChain(stage, prior, BINDING, evidence(), ExpAQ1PipelineTest::unitsOf);
    }

    @Test @Order(1) void theSyntheticReferenceEntersAPosition() throws Exception {
        population = population(temp, VixQ1SessionDay.flat());
        String kept = System.getProperty("expaq1.reference");
        reference = kept == null ? temp.resolve("reference") : Path.of(kept);
        if (!Files.exists(reference.resolve("decisions.jsonl"))) referenceRun(population, temp, reference);
        var rows = ExpAQ1Evidence.records(reference, Set.of(DATE));
        assertThat(rows.row(DATE).path("position").isObject()).isTrue();
        originals(population, temp, reference, temp.resolve("originals"), false);
    }

    @Test @Order(2) void theControlReplayMatchesTheReferenceDownToTheJournal() throws Exception {
        run(stage(Stage.G5, unitsOf(Stage.G5), "G5"));
        ExpAQ1.requireReceipt(temp.resolve("G5"), Stage.G5, BINDING, unitsOf(Stage.G5));
        assertThat(Files.readString(temp.resolve("G5/comparisons.jsonl")))
                .contains("\"comparison\":\"C\"", "\"status\":\"PASS\"", ExpAQ1Contract.C1_BLOB);
    }

    @Test @Order(3) void everyStageFollowsTheVerifiedStagesBeforeIt() throws Exception {
        requireChain(Stage.G6A);
        run(stage(Stage.G6A, unitsOf(Stage.G6A), "G6A"));
        assertThat(Files.readString(temp.resolve("G6A/comparisons.jsonl")))
                .contains("\"comparison\":\"B\"", "\"journalCompared\":false", "no retained journal",
                        "\"status\":\"RECONCILED\"", "\"unreflectedRecordChange\":\"NOT_DETECTABLE\"");
        requireChain(Stage.G6C);
        run(stage(Stage.G6C, unitsOf(Stage.G6C), "G6C"));
        assertThat(Files.readString(temp.resolve("G6C/comparisons.jsonl"))).contains("\"comparison\":\"D\"");
        requireChain(Stage.G7);
    }

    @Test @Order(4) void anAffectedSessionRecordsComparisonBWithoutJudgingIt() throws Exception {
        var changed = temp.resolve("originals/A1_NO_R2");
        var preparation = Files.walk(changed).filter(f -> f.endsWith("v001-preparation.json")).findFirst().orElseThrow();
        var recorded = Files.readString(preparation);
        // A recorded value of the preparation differs, as another input policy makes it differ; the document stays valid.
        var changedValue = recorded.replaceFirst("\"recordedBarArrivalRows\"\\s*:\\s*[0-9]+",
                "\"recordedBarArrivalRows\":999");
        assertThat(changedValue).isNotEqualTo(recorded);
        Files.writeString(preparation, changedValue);
        try {
            run(stage(Stage.G7, unitsOf(Stage.G7), "G7"));
            var rows = Files.readAllLines(temp.resolve("G7/comparisons.jsonl"));
            assertThat(rows).hasSize(3).allSatisfy(row -> assertThat(row)
                    .contains("\"comparison\":\"B\"", "\"status\":\"PASS\"", "\"judged\":false"));
            assertThat(Files.readString(temp.resolve("G7/explanatory/A1_NO_R2-" + DATE + ".jsonl")))
                    .contains("preparation.provenance.recordedBarArrivalRows");
            ExpAQ1.requireReceipt(temp.resolve("G7"), Stage.G7, BINDING, unitsOf(Stage.G7));
            assertThat(Files.readString(temp.resolve("G7/receipt.json"))).contains("ORIGINAL_RUN_ARTIFACT_INTEGRITY",
                    "NOT_ESTABLISHED", "NOT_VERIFIED");
            var prior = Map.of(Stage.G6C, temp.resolve("G6C"));
            ExpAQ1.requireExplanations(temp.resolve("G7"), evidence(), unitsOf(Stage.G7), prior, SOURCE);
            // A produced run of another revision, and a file that reads well but is not the comparison, are refused.
            assertThatThrownBy(() -> ExpAQ1.requireExplanations(temp.resolve("G7"), evidence(), unitsOf(Stage.G7),
                    prior, "d".repeat(40))).hasMessageContaining("implementation");
            var explanation = temp.resolve("G7/explanatory/A1_NO_R2-" + DATE + ".jsonl");
            var written = Files.readString(explanation);
            Files.writeString(explanation, written.replaceFirst("\"location\":\"", "\"location\":\"other "));
            assertThatThrownBy(() -> ExpAQ1.requireExplanations(temp.resolve("G7"), evidence(), unitsOf(Stage.G7),
                    prior, SOURCE)).hasMessageContaining("is not the comparison");
            Files.writeString(explanation, written);
            // A truncated, a missing and a partial explanatory file are each refused, the last even if a receipt
            // were to list it.
            Files.writeString(explanation, written.substring(0, written.length() / 2));
            assertThatThrownBy(() -> ExpAQ1.requireReceipt(temp.resolve("G7"), Stage.G7, BINDING, unitsOf(Stage.G7)))
                    .hasMessageContaining("changed after its receipt");
            Files.delete(explanation);
            assertThatThrownBy(() -> ExpAQ1.requireReceipt(temp.resolve("G7"), Stage.G7, BINDING, unitsOf(Stage.G7)))
                    .hasMessageContaining("files missing");
            Files.writeString(explanation, written);
            var partial = explanation.resolveSibling(explanation.getFileName() + ".partial");
            Files.writeString(partial, written);
            var receipt = temp.resolve("G7/receipt.json");
            var issued = Files.readString(receipt);
            var forged = (com.fasterxml.jackson.databind.node.ObjectNode) ExpAQ1Compare.read(receipt);
            ((com.fasterxml.jackson.databind.node.ObjectNode) forged.get("files"))
                    .put("explanatory/" + partial.getFileName(), ExpAReplay.sha256(partial));
            Files.writeString(receipt, forged.toString());
            assertThatThrownBy(() -> ExpAQ1.requireReceipt(temp.resolve("G7"), Stage.G7, BINDING, unitsOf(Stage.G7)))
                    .hasMessageContaining("explanatory files of no approved unit");
            Files.delete(partial);
            Files.writeString(receipt, issued);
            // The same difference on a session that must reproduce stops the stage.
            var stopped = stage(Stage.G6A, units(Stage.G6A, ExitArm.A1_NO_R2), "bad");
            assertThatThrownBy(() -> ExpAQ1.runStage(stopped)).hasMessageContaining("STOP");
            assertThat(temp.resolve("bad/incomplete.json")).exists();
            assertThat(temp.resolve("bad/receipt.json")).doesNotExist();
            // Output directories are create-only: a stopped stage is never resumed in place.
            assertThatThrownBy(() -> ExpAQ1.runStage(stopped)).isInstanceOf(java.nio.file.FileAlreadyExistsException.class);
            // And a later stage sees that the evidence behind a recorded pass no longer compares.
            assertThatThrownBy(() -> requireChain(Stage.G6C)).hasMessageContaining("compared again, it differs");
        } finally {
            Files.writeString(preparation, recorded);
        }
        requireChain(Stage.G7);
    }

    @Test @Order(5) void aUnitWithoutASessionIsNeverSubstituted() {
        var absent = List.of(new Unit(Stage.G5, ExitArm.A0_CONTROL, DATE.plusDays(1)));
        assertThatThrownBy(() -> ExpAQ1.runStage(stage(Stage.G5, absent, "absent")))
                .isInstanceOf(IllegalStateException.class);
    }

    @Test @Order(6) void theLifecyclePreflightPassesAndRunsNoStrategy() throws Exception {
        var original = ExpAQ1Compare.JSON.createObjectNode();
        original.putArray("sessions").addObject().put("date", DATE.toString()).put("settlementSpot", "6000");
        original.putArray("categoryAGaps");
        var expected = new ExpAQ1Preflight.Expected(1, 1, 0, Set.of(), Set.of());
        ExpAQ1Preflight.run(population, temp, reference, original, expected, temp.resolve("preflight"));
        var matrix = ExpAQ1Compare.JSON.readTree(Files.readString(temp.resolve("preflight/lc-matrix.json")));
        assertThat(matrix.path("status").asText()).as(matrix.toString()).isEqualTo("PASS");
        assertThat(matrix.path("strategySessionsRun").asInt()).isZero();
        assertThat(Files.list(temp.resolve("preflight")).map(f -> f.getFileName().toString()))
                .containsExactlyInAnyOrder("lc-matrix.json", "lc-sessions.jsonl");
    }
}
