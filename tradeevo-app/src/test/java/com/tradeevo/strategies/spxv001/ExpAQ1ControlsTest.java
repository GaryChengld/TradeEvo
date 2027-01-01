package com.tradeevo.strategies.spxv001;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Set;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.tradeevo.strategies.spxv002.ExitArm;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import static com.tradeevo.strategies.spxv001.ExpAQ1Plan.*;

/** EXP-V002-A-Q1 engineering tests: plan and targeting, authorization refusal, gate receipts and the comparator. */
class ExpAQ1ControlsTest {
    @TempDir Path temp;
    private static final String SOURCE = "a".repeat(40);

    @Test void theApprovedPlanIsExactlySixtyThreeUnits() {
        assertThat(units()).hasSize(63).doesNotHaveDuplicates();
        assertThat(units(Stage.G5)).hasSize(15).allMatch(u -> u.arm() == ExitArm.A0_CONTROL);
        assertThat(units(Stage.G6A)).hasSize(30).allMatch(u -> VERIFICATION.contains(u.date()));
        assertThat(units(Stage.G6C)).extracting(Unit::identity).containsExactly("G6C/A1_NO_R2/2026-05-15",
                "G6C/A2_NO_HARVEST/2026-04-24", "G6C/A3_HOLD/2026-04-09");
        assertThat(units(Stage.G7)).hasSize(15).allMatch(u -> AFFECTED.contains(u.date()));
        assertThat(AFFECTED).extracting(LocalDate::toString).containsExactly("2026-04-06", "2026-05-04", "2026-06-10",
                "2026-06-16", "2026-06-29");
        assertThat(VERIFICATION).hasSize(10).doesNotContainAnyElementsOf(AFFECTED);
    }

    @Test void onlyTheExactUnitsOfAStageAreAccepted() {
        for (var stage : Stage.values()) requireApproved(stage, units(stage));
        var extra = new ArrayList<>(units(Stage.G7));
        extra.add(new Unit(Stage.G7, ExitArm.A0_CONTROL, AFFECTED.getFirst()));
        var missing = units(Stage.G5).subList(1, 15);
        var duplicate = new ArrayList<>(units(Stage.G6C));
        duplicate.add(duplicate.getFirst());
        var replaced = new ArrayList<>(units(Stage.G6A));
        replaced.set(0, new Unit(Stage.G6A, ExitArm.A1_NO_R2, LocalDate.of(2026, 4, 2)));
        assertThatThrownBy(() -> requireApproved(Stage.G7, extra)).hasMessageContaining("S3 and S4");
        assertThatThrownBy(() -> requireApproved(Stage.G5, missing)).hasMessageContaining("exactly");
        assertThatThrownBy(() -> requireApproved(Stage.G6C, duplicate)).hasMessageContaining("Duplicate");
        assertThatThrownBy(() -> requireApproved(Stage.G6A, replaced)).hasMessageContaining("exactly");
    }

    private ObjectNode record() {
        var body = ExpAQ1Compare.JSON.createObjectNode();
        body.put("experiment", EXPERIMENT).put("authorization", EXECUTION_AUTHORIZATION)
                .put("sourceCommit", SOURCE).put("inputQualityPolicy", "VIX-Q1")
                .put("comparisonRegisterSha256", ExpAQ1Compare.registerSha256()).put("aq1R03", "CLOSED")
                .put("coordinatorEngineeringAcceptance", "synthetic test acceptance")
                .put("u4Stage1", ExpAQ1U4.STAGE1);
        ExpAQ1Contract.identity().forEach(body::put);
        return body;
    }

    private Path write(JsonNode body) throws IOException {
        return Files.writeString(temp.resolve("authorization.json"), body.toString());
    }

    @Test void aCompleteSyntheticRecordIsReadAndEveryDeviationRefuses() throws IOException {
        assertThat(ExpAQ1.authorize(write(record()), SOURCE).sha256()).hasSize(64);
        assertThatThrownBy(() -> ExpAQ1.authorize(temp.resolve("absent.json"), SOURCE))
                .hasMessageContaining("No historical execution authorization");
        var wrong = new java.util.LinkedHashMap<String, List<String>>();
        wrong.put("experiment", List.of("EXP-V002-A", ""));
        wrong.put("authorization", List.of("V002_R5_HISTORICAL_IMPLEMENTATION_AND_BACKTEST_AUTHORIZED",
                        "V002_R5_EXPERIMENT_A_HISTORICAL_EXECUTION_AUTHORIZED",
                        "V002_R5_VIX_Q1_CORRECTED_HISTORICAL_EVALUATION_AUTHORIZED", PREFLIGHT_AUTHORIZATION));
        wrong.put("protocolCommit", List.of("9c05b49823023e0ec0640f9c210be396ae63f147"));
        wrong.put("protocolBlob", List.of(ExpAQ1Contract.C1_BLOB));
        wrong.put("supplementCommit", List.of("9eecdda4ebe7271466650845d17fae861ff54f9a", ExpAQ1Plan.PROTOCOL_COMMIT));
        wrong.put("supplementBlob", List.of(ExpAQ1Contract.PARENT_BLOB));
        wrong.put("sourceCommit", List.of("b".repeat(40)));
        wrong.put("inputQualityPolicy", List.of("LEDGER_ONLY", "VIX-Q2"));
        wrong.put("comparisonRegisterSha256", List.of("0".repeat(64), "edd5d075dc252d391c62aad59d034e03171aeeee7108620012da2481df93c6cd"));
        wrong.put("aq1R03", List.of("PENDING_EXTERNAL_EVIDENCE"));
        wrong.put("coordinatorEngineeringAcceptance", List.of(" "));
        for (var field : wrong.entrySet()) {
            for (var value : field.getValue()) {
                var file = write(record().put(field.getKey(), value));
                assertThatThrownBy(() -> ExpAQ1.authorize(file, SOURCE)).as(field.getKey() + "=" + value)
                        .isInstanceOf(IllegalArgumentException.class);
            }
            var without = record();
            without.remove(field.getKey());
            var file = write(without);
            assertThatThrownBy(() -> ExpAQ1.authorize(file, SOURCE)).as("no " + field.getKey())
                    .isInstanceOf(IllegalArgumentException.class);
        }
        var extra = record();
        extra.putArray("acceptedProposedRules").add("U-EVERYTHING");
        var file = write(extra);
        assertThatThrownBy(() -> ExpAQ1.authorize(file, SOURCE)).hasMessageContaining("unknown field");
    }

    @Test void theLauncherRefusesBeforeAnyOutput() throws IOException {
        var output = temp.resolve("stage");
        String[] noRecord = {"G5", "b", "a", "r", "o", output.toString(), SOURCE, temp.resolve("none").toString(), "c2"};
        assertThatThrownBy(() -> ExpAQ1.main(noRecord)).hasMessageContaining("authorization");
        var file = write(record()).toString();
        // A complete record still needs the packaged clean revision it names.
        String[] wrongSource = {"G5", "b", "a", "r", "o", output.toString(), SOURCE, file, "c2"};
        assertThatThrownBy(() -> ExpAQ1.main(wrongSource)).hasMessageContaining("source identity");
        String[] treatmentsWithoutPrior = {"G6A", "b", "a", "r", "o", output.toString(), SOURCE, file, "c2"};
        assertThatThrownBy(() -> ExpAQ1.main(treatmentsWithoutPrior)).hasMessageContaining("earlier stage");
        String[] preflightToken = {"PREFLIGHT", "b", "a", "r", "o", output.toString(), EXECUTION_AUTHORIZATION};
        assertThatThrownBy(() -> ExpAQ1.main(preflightToken)).hasMessageContaining("own authorization");
        assertThatThrownBy(() -> ExpAQ1.main(new String[] {"RUN"})).hasMessageContaining("Expected PLAN");
        assertThat(output).doesNotExist();
    }

    @Test void f11AnUnnamedPolicyIsTheOriginalBehaviorAndAnUnknownOneStops() {
        assertThat(VixInputPolicy.parse(null)).isEqualTo(VixInputPolicy.LEDGER_ONLY);
        assertThat(VixInputPolicy.parse("VIX-Q1")).isEqualTo(VixInputPolicy.VIX_Q1);
        assertThatThrownBy(() -> VixInputPolicy.parse("VIX-Q2")).hasMessageContaining("Unknown input quality policy");
        var unknown = org.assertj.core.api.Assertions.catchThrowable(() -> VixInputPolicy.parse("VIX-Q2"));
        com.tradeevo.strategies.spxv002.F13Dump.outcome("F11", List.of(VixInputPolicy.parse(null),
                VixInputPolicy.parse("VIX-Q1"), unknown.getMessage()));
    }

    @Test void theStorageBudgetNeedsThePlanningPeakAndTheReserve() {
        HistoricalStorage.requireBudget(41_200_000_000L, ExpAQ1.ESTIMATED_PEAK_BYTES);
        assertThatThrownBy(() -> HistoricalStorage.requireBudget(41_199_999_999L, ExpAQ1.ESTIMATED_PEAK_BYTES))
                .hasMessageContaining("insufficient");
    }

    private static final ExpAQ1.Binding BINDING = new ExpAQ1.Binding(SOURCE, "e".repeat(64));

    /** A complete synthetic stage directory: what a passed stage must hold, and nothing else. */
    private Path stageDir(Stage stage, List<Unit> units) throws IOException {
        var dir = Files.createDirectory(temp.resolve(stage.name() + "-" + java.util.UUID.randomUUID()));
        var ran = new StringBuilder();
        var compared = new StringBuilder();
        for (var unit : units) {
            var run = java.util.UUID.randomUUID();
            var artifacts = Files.createDirectories(
                    dir.resolve(unit.arm() + "/runs/" + run + "/artifacts"));
            for (var name : List.of("v001-preparation", "v002-binding", "v002-journal", "v002-result"))
                Files.writeString(artifacts.resolve(name + ".json"), "{}");
            Files.writeString(dir.resolve(unit.arm() + "/sessions.jsonl"), "{}\n");
            Files.writeString(dir.resolve(unit.arm() + "/decisions.jsonl"), "{}\n");
            ran.append(ExpAQ1Compare.JSON.createObjectNode().put("unit", unit.identity())
                    .put("arm", unit.arm().name()).put("runId", run.toString())).append('\n');
            var row = ExpAQ1Compare.JSON.createObjectNode().put("unit", unit.identity())
                    .put("comparison", ExpAQ1.comparisonOf(stage).name()).put("status", "PASS");
            BINDING.fields().forEach(row::put);
            row.putArray("differences");
            if (stage == Stage.G7) {
                var name = "explanatory/" + unit.arm() + "-" + unit.date() + ".jsonl";
                Files.createDirectories(dir.resolve("explanatory"));
                Files.writeString(dir.resolve(name), EXPLANATION + "\n");
                var summary = row.putObject("explanatory").put("comparison", "B").put("judged", false)
                        .put("differences", 1).put("file", name);
                summary.putObject("byPath").put("preparation.provenance", 1);
                Files.createDirectories(dir.resolve("clock"));
                Files.writeString(dir.resolve("clock/" + unit.arm() + "-" + unit.date() + ".json"), "{}");
            }
            compared.append(row).append('\n');
        }
        Files.writeString(dir.resolve("units.jsonl"), ran);
        Files.writeString(dir.resolve("comparisons.jsonl"), compared);
        var manifest = ExpAQ1Compare.JSON.createObjectNode().put("stage", stage.name()).putNull("priorReceiptSha256");
        BINDING.fields().forEach(manifest::put);
        integrity(manifest);
        units.forEach(u -> manifest.withArray("units").add(u.identity()));
        Files.writeString(dir.resolve("stage-manifest.json"), manifest.toString());
        seal(dir, stage, units);
        return dir;
    }

    /** Writes a receipt over whatever the directory now holds. */
    private void seal(Path dir, Stage stage, List<Unit> units) throws IOException {
        var body = ExpAQ1Compare.JSON.createObjectNode().put("stage", stage.name()).put("status", "PASS")
                .putNull("priorReceiptSha256");
        BINDING.fields().forEach(body::put);
        integrity(body);
        units.forEach(u -> body.withArray("units").add(u.identity()));
        var files = body.putObject("files");
        try (var walk = Files.walk(dir)) {
            for (var file : walk.filter(Files::isRegularFile).toList()) {
                var name = dir.relativize(file).toString().replace('\\', '/');
                if (!name.equals("receipt.json")) files.put(name, ExpAReplay.sha256(file));
            }
        }
        Files.writeString(dir.resolve("receipt.json"), body.toString());
    }

    private static final String EXPLANATION = "{\"location\":\"preparation\",\"path\":\"preparation.provenance\","
            + "\"expected\":\"a\",\"actual\":\"b\",\"rule\":null}";

    private static void integrity(ObjectNode body) {
        body.putObject("artifactIntegrity").put("ORIGINAL_RUN_ARTIFACT_INTEGRITY", "NOT_ESTABLISHED")
                .put("CURRENT_ARTIFACT_IDENTITY", "NOT_VERIFIED")
                .put("POST_PIN_MODIFICATION_DETECTION", "NOT_ENFORCED");
    }

    private static void refused(Path dir, Stage stage, List<Unit> units, String message) {
        assertThatThrownBy(() -> ExpAQ1.requireReceipt(dir, stage, BINDING, units)).hasMessageContaining(message);
    }

    @Test void aLaterStageNeedsEveryEarlierStage() {
        assertThat(ExpAQ1.earlier(Stage.G5)).isEmpty();
        assertThat(ExpAQ1.earlier(Stage.G7)).containsExactly(Stage.G5, Stage.G6A, Stage.G6C);
    }

    @Test void c03AStageIsAcceptedOnlyCompleteAndUnchanged() throws IOException {
        var units = units(Stage.G5);
        var dir = stageDir(Stage.G5, units);
        ExpAQ1.requireReceipt(dir, Stage.G5, BINDING, units);
        refused(temp, Stage.G5, units, "no receipt");
        refused(dir, Stage.G6C, units, "has not passed");
        refused(dir, Stage.G5, units.subList(0, 14), "has not passed");
        var extra = Files.writeString(dir.resolve("extra.json"), "{}");
        refused(dir, Stage.G5, units, "not listed [extra.json]");
        Files.delete(extra);
        var journal = Files.walk(dir).filter(f -> f.endsWith("v002-journal.json")).findFirst().orElseThrow();
        Files.writeString(journal, "[]");
        refused(dir, Stage.G5, units, "changed after its receipt");
        Files.delete(journal);
        refused(dir, Stage.G5, units, "files missing");
        // A receipt that claims PASS over incomplete evidence is still refused.
        seal(dir, Stage.G5, units);
        refused(dir, Stage.G5, units, "evidence is incomplete: v002-journal");
    }

    @Test void c03AReceiptDoesNotOutweighItsEvidence() throws IOException {
        var units = units(Stage.G6C);
        for (var change : List.of("\"PASS\"=\"FAIL\"", "\"differences\":[]=\"differences\":[{}]",
                "\"comparison\":\"D\"=\"comparison\":\"B\"")) {
            var dir = stageDir(Stage.G6C, units);
            var file = dir.resolve("comparisons.jsonl");
            var parts = change.split("=");
            Files.writeString(file, Files.readString(file).replaceFirst(java.util.regex.Pattern.quote(parts[0]), parts[1]));
            seal(dir, Stage.G6C, units);
            refused(dir, Stage.G6C, units, "comparison of");
        }
        var missingRow = stageDir(Stage.G6C, units);
        Files.writeString(missingRow.resolve("comparisons.jsonl"),
                Files.readAllLines(missingRow.resolve("comparisons.jsonl")).getFirst() + "\n");
        seal(missingRow, Stage.G6C, units);
        refused(missingRow, Stage.G6C, units, "units or comparisons are missing");
        var noManifest = stageDir(Stage.G6C, units);
        Files.delete(noManifest.resolve("stage-manifest.json"));
        seal(noManifest, Stage.G6C, units);
        refused(noManifest, Stage.G6C, units, "evidence is incomplete: stage-manifest.json");
    }

    @Test void c09d2AG7PassNeedsEveryExplanatoryArtifact() throws IOException {
        var units = units(Stage.G7);
        ExpAQ1.requireReceipt(stageDir(Stage.G7, units), Stage.G7, BINDING, units);
        var first = "explanatory/" + units.getFirst().arm() + "-" + units.getFirst().date() + ".jsonl";
        var second = "explanatory/" + units.get(1).arm() + "-" + units.get(1).date() + ".jsonl";
        Map<String, Damage> damage = new java.util.LinkedHashMap<>();
        damage.put("missing", dir -> Files.delete(dir.resolve(first)));
        damage.put("truncated line", dir -> Files.writeString(dir.resolve(first), "{\"location\":"));
        damage.put("not a difference record", dir -> Files.writeString(dir.resolve(first), "{}\n"));
        damage.put("incomplete", dir -> Files.writeString(dir.resolve(first), ""));
        damage.put("another number of differences",
                dir -> Files.writeString(dir.resolve(first), EXPLANATION + "\n" + EXPLANATION + "\n"));
        damage.put("another path than summarised", dir -> Files.writeString(dir.resolve(first),
                EXPLANATION.replace("preparation.provenance", "binding.horizon") + "\n"));
        damage.put("another unit's file", dir -> firstRow(dir, row -> row.withObject("/explanatory").put("file", second)));
        damage.put("no summary", dir -> firstRow(dir, row -> row.remove("explanatory")));
        damage.put("claimed as judged", dir -> firstRow(dir, row -> row.withObject("/explanatory").put("judged", true)));
        damage.put("another comparison",
                dir -> firstRow(dir, row -> row.withObject("/explanatory").put("comparison", "D")));
        damage.put("an unreferenced file",
                dir -> Files.writeString(dir.resolve("explanatory/other.jsonl"), EXPLANATION + "\n"));
        var accepted = new ArrayList<String>();
        for (var entry : damage.entrySet()) {
            var dir = stageDir(Stage.G7, units);
            entry.getValue().apply(dir);
            seal(dir, Stage.G7, units);
            try {
                ExpAQ1.requireReceipt(dir, Stage.G7, BINDING, units);
                accepted.add(entry.getKey());
            } catch (IllegalStateException | IOException refused) {
                // The refusal expected of every damaged directory.
            }
        }
        assertThat(accepted).isEmpty();
    }

    private interface Damage { void apply(Path dir) throws IOException; }

    private static void firstRow(Path dir, java.util.function.Consumer<ObjectNode> change) throws IOException {
        var file = dir.resolve("comparisons.jsonl");
        var lines = new ArrayList<>(Files.readAllLines(file));
        var row = (ObjectNode) ExpAQ1Compare.read(lines.getFirst());
        change.accept(row);
        lines.set(0, row.toString());
        Files.write(file, lines);
    }

    @Test void c03AStageRecordStatesTheIntegrityLimitation() throws IOException {
        var units = units(Stage.G5);
        var accepted = new ArrayList<String>();
        for (var file : List.of("receipt.json", "stage-manifest.json"))
            for (var damage : List.of("\"artifactIntegrity\"=\"unstated\"", "\"NOT_ESTABLISHED\"=\"ESTABLISHED\"")) {
                var dir = stageDir(Stage.G5, units);
                var parts = damage.split("=");
                var path = dir.resolve(file);
                Files.writeString(path, Files.readString(path).replace(parts[0], parts[1]));
                if (!file.equals("receipt.json")) seal(dir, Stage.G5, units);
                try {
                    ExpAQ1.requireReceipt(dir, Stage.G5, BINDING, units);
                    accepted.add(file + " " + damage);
                } catch (IllegalStateException refused) {
                    // Expected.
                }
            }
        assertThat(accepted).isEmpty();
    }

    @Test void c04EveryRecordCarriesTheSameFrozenIdentities() throws IOException {
        var units = units(Stage.G6C);
        for (var field : BINDING.fields().keySet())
            for (var file : List.of("receipt.json", "stage-manifest.json", "comparisons.jsonl")) {
                var dir = stageDir(Stage.G6C, units);
                var path = dir.resolve(file);
                var value = BINDING.fields().get(field);
                Files.writeString(path, Files.readString(path).replaceFirst(value, "0".repeat(value.length())));
                if (!file.equals("receipt.json")) seal(dir, Stage.G6C, units);
                refused(dir, Stage.G6C, units, field + " is missing or differs");
            }
        assertThat(BINDING.fields()).containsKeys("protocolCommit", "protocolBlob", "supplementCommit", "supplementBlob");
        assertThat(ExpAQ1Contract.identity()).containsValues("315132933291399117f3a63cafeb405ebceacbbc",
                "255574ff4ee995d9de0e20ebbc9bb198128e4c8d", "f070ff260daa17db26819f20d5598b322bd4cddc",
                "96ce42b173ab974eb7ef670c5da838a29824e781");
    }
}
