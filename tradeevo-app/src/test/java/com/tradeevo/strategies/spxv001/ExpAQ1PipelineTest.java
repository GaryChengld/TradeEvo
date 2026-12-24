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
    /** The proposed journal rules, accepted here as a Coordinator would have to before G1b. */
    private static final Set<String> ACCEPTED = java.util.stream.Stream.concat(
            java.util.stream.Stream.of("R-EXPERIMENT-IDENTITY"), ExpAQ1Compare.REGISTER.stream()
                    .map(ExpAQ1Compare.Rule::id).filter(id -> id.startsWith("J-SET-")))
            .collect(java.util.stream.Collectors.toUnmodifiableSet());
    private static V002HistoricalPopulation.Population population;
    private static Path reference;

    private static V002HistoricalPopulation.Population population(Path archive, Map<String, Double> vix) throws Exception {
        var mapper = VixQ1SessionDay.MAPPER;
        var id = "SPXW:" + DATE + ":PM";
        var bytes = mapper.writeValueAsBytes(VixQ1SessionDay.archive(vix));
        Files.write(archive.resolve(DATE + ".json"), bytes);
        var data = mapper.createObjectNode();
        data.putObject("dates").putObject(DATE.toString())
                .put("archiveSha256", HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(bytes)));
        data.putObject("series").putObject(DATE.toString()).put("seriesId", id).put("expiration", DATE.toString())
                .put("expirationType", "PM").put("status", "MATCHED_RETROSPECTIVE").put("archiveResponseSha256", "r");
        var modeled = mapper.createObjectNode();
        modeled.putObject(DATE.toString()).put("seriesId", id).put("expiration", DATE.toString())
                .put("expirationType", "PM").put("status", "RULE_BASED_MODELED").put("zone", "America/New_York")
                .put("modeledAvailableAt", DATE + "T09:30:00").put("rule", "synthetic")
                .put("retrospectiveReconciliation", "MATCHED");
        ObjectNode settlements = mapper.createObjectNode();
        settlements.putObject("dates").putObject(DATE.toString()).put("seriesId", id)
                .put("valueSource", "OFFICIAL_CBOE_SPXW_SPX").put("availabilitySource", "MODELED_EXPIRATION_PLUS_1200S")
                .put("archiveResponseSha256", "r").put("value", "6000");
        var ledger = mapper.createObjectNode().put("schema", "v001-r5-proposed-exploratory-vix-quality-1")
                .put("status", "PROPOSED_OD_H05").put("scope", "EXPLORATORY_HISTORICAL_MODEL_EVALUATION")
                .put("populationSha256", "p")
                .put("rowIdentity", "SESSION_DATE_SOURCE_SHA256_ZERO_BASED_OTHER_INDEXES_HISTORY_ORDINAL");
        ledger.putObject("datesWithFlags");
        return new V002HistoricalPopulation.Population(data, modeled, settlements,
                ExploratoryVixQuality.parse(ledger, data.required("dates"), "p"),
                new V001HistoricalInputs.Calendar("synthetic", "synthetic", new TreeMap<>(Map.of(DATE, Day.NORMAL))),
                VixQ1SessionDay.config());
    }

    /** The corrected control as the population run records it: E-0/H under VIX-Q1, no experiment. */
    private static void referenceRun(V002HistoricalPopulation.Population p, Path archive, Path output) throws IOException {
        Files.createDirectories(output);
        V002HistoricalPopulation.writeNew(output.resolve("run-manifest.json"), Map.of("runId", "synthetic-reference",
                "sourceCommit", "r".repeat(40), "INPUT_QUALITY_POLICY_ID", "VIX-Q1", "configuration", p.configuration()));
        var store = new RunArtifactStore(output, ExpAQ1Compare.JSON_WRITER);
        try (var sessions = Files.newBufferedWriter(output.resolve("sessions.jsonl"), StandardOpenOption.CREATE_NEW);
             var decisions = Files.newBufferedWriter(output.resolve("decisions.jsonl"), StandardOpenOption.CREATE_NEW)) {
            ExpAReplay.sessions(p, archive, VixInputPolicy.VIX_Q1, (date, raw, prepared, context) -> {
                var identity = new V002Journal.Identity("V002", "r5", "ceabb539e313e7a03694e6b6f98583b9df845628",
                        "r".repeat(40), "MODEL / V001 inherited F5", Map.of("pricing", p.configuration().model().provenance()),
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

    private static ExpAQ1.Stage_ stage(Stage stage, List<Unit> units, Path originals, Path prior, String name) {
        return new ExpAQ1.Stage_(stage, units, population, temp, reference, originals, prior, temp.resolve(name), SOURCE,
                ACCEPTED, () -> 100_000_000_000L);
    }

    private static List<Unit> units(Stage stage, ExitArm... arms) {
        return java.util.Arrays.stream(arms).map(arm -> new Unit(stage, arm, DATE)).toList();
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

    @Test @Order(1) void theSyntheticReferenceEntersAPosition() throws Exception {
        population = population(temp, VixQ1SessionDay.flat());
        String kept = System.getProperty("expaq1.reference");
        reference = kept == null ? temp.resolve("reference") : Path.of(kept);
        if (!Files.exists(reference.resolve("decisions.jsonl"))) referenceRun(population, temp, reference);
        var rows = ExpAQ1Evidence.records(reference, Set.of(DATE));
        assertThat(rows.row(DATE).path("position").isObject()).isTrue();
    }

    @Test @Order(2) void theControlReplayMatchesTheReferenceDownToTheJournal() throws Exception {
        run(stage(Stage.G5, units(Stage.G5, ExitArm.A0_CONTROL), null, null, "g5"));
        ExpAQ1.requireReceipt(temp.resolve("g5"), Stage.G5, SOURCE, units(Stage.G5, ExitArm.A0_CONTROL));
        assertThat(Files.readString(temp.resolve("g5/comparisons.jsonl"))).contains("\"comparison\":\"C\"", "PASS");
    }

    @Test @Order(3) void treatmentsReproduceTheirRecordsAndTheRepeatIsIdentical() throws Exception {
        var arms = new ExitArm[] {ExitArm.A1_NO_R2, ExitArm.A2_NO_HARVEST, ExitArm.A3_HOLD};
        // The stand-in for the original treatment records: the same arms, run without a comparison.
        run(stage(Stage.G7, units(Stage.G7, arms), null, null, "originals"));
        run(stage(Stage.G6A, units(Stage.G6A, arms), temp.resolve("originals"), temp.resolve("g5"), "g6a"));
        run(stage(Stage.G6C, units(Stage.G6C, ExitArm.A2_NO_HARVEST), null, temp.resolve("g6a"), "g6c"));
        ExpAQ1.requireReceipt(temp.resolve("g6c"), Stage.G6C, SOURCE, units(Stage.G6C, ExitArm.A2_NO_HARVEST));
        assertThat(Files.readString(temp.resolve("g6c/comparisons.jsonl"))).contains("\"comparison\":\"D\"", "PASS");
    }

    @Test @Order(4) void aMismatchStopsTheStageAndLeavesNoReceipt() throws Exception {
        var changed = temp.resolve("originals/A1_NO_R2/sessions.jsonl");
        var text = Files.readString(changed);
        Files.writeString(changed, text.replace("\"expiryFired\":false", "\"expiryFired\":true"));
        assertThat(Files.readString(changed)).isNotEqualTo(text);
        var s = stage(Stage.G6A, units(Stage.G6A, ExitArm.A1_NO_R2), temp.resolve("originals"), temp.resolve("g5"), "bad");
        assertThatThrownBy(() -> ExpAQ1.runStage(s)).hasMessageContaining("STOP");
        assertThat(temp.resolve("bad/incomplete.json")).exists();
        assertThat(temp.resolve("bad/receipt.json")).doesNotExist();
        // Output directories are create-only: a stopped stage is never resumed in place.
        assertThatThrownBy(() -> ExpAQ1.runStage(s)).isInstanceOf(java.nio.file.FileAlreadyExistsException.class);
    }

    @Test @Order(5) void aUnitWithoutASessionIsNeverSubstituted() {
        var absent = List.of(new Unit(Stage.G5, ExitArm.A0_CONTROL, DATE.plusDays(1)));
        assertThatThrownBy(() -> ExpAQ1.runStage(stage(Stage.G5, absent, null, null, "absent")))
                .hasMessageContaining("none is substituted");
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
