package com.tradeevo.strategies.spxv001;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.function.Consumer;

import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.tradeevo.strategies.spxv002.ExitArm;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.CleanupMode;
import org.junit.jupiter.api.io.TempDir;

import static com.tradeevo.strategies.spxv001.ExpAQ1Plan.*;

/**
 * Supplement C2: the closed A1 evidence exception (sections 3, 5 and 8.4) over one synthetic session. No
 * historical input or retained record is read.
 */
class ExpAQ1EvidenceSupplementTest {
    @TempDir(cleanup = CleanupMode.ON_SUCCESS) static Path temp;
    private static final LocalDate DATE = ExampleFixture.DATE;
    private static final String SOURCE = "a".repeat(40), ORIGINAL = "c".repeat(40);
    private static final ExpAQ1.Binding BINDING = new ExpAQ1.Binding(SOURCE, "e".repeat(64));
    private static final String A1 = "A1_NO_R2", SESSIONS = "sessions.jsonl", DECISIONS = "decisions.jsonl";
    private static V002HistoricalPopulation.Population population;
    private static Path reference, experiment;
    private static Map<String, String> pins;
    private static ExpAQ1A1.Frozen frozen;
    private static ExpAQ1.Evidence evidence;
    /**
     * G6b's experiment: its treatments stepped as the original EXP-V002-A runs did, so C3's added records are the
     * replay's alone. {@link #evidence} holds treatments already on the corrected clock, so that at G7 a unit differs
     * from them in nothing but what C2 makes unavailable.
     */
    private static Path replayExperiment;
    private static Map<String, String> replayPins;
    private static ExpAQ1A1.Frozen replayFrozen;
    private static ExpAQ1.Evidence replayed;
    private static int directory;

    @BeforeAll static void anExperimentWhoseA1FilesAreGone() throws Exception {
        population = ExpAQ1PipelineTest.population(temp, VixQ1SessionDay.flat());
        reference = temp.resolve("reference");
        ExpAQ1PipelineTest.referenceRun(population, temp, reference);
        // Built first: sealed() takes the run identifier from the sessions only while {@code frozen} is unset.
        replayExperiment = temp.resolve("replayed");
        replayed = experiment(replayExperiment, false);
        replayPins = replayed.pins();
        replayFrozen = sealed(replayExperiment);
        experiment = temp.resolve("experiment");
        evidence = experiment(experiment, true);
        pins = evidence.pins();
        frozen = sealed(experiment);

        // One G6A and one G7 stage, each following an earlier receipt that only has to exist.
        earlier("G5");
        ExpAQ1.runStage(stage(Stage.G6A, replayed, "G6A", ExitArm.A1_NO_R2, ExitArm.A2_NO_HARVEST));
        earlier("G6C");
        ExpAQ1.runStage(stage(Stage.G7, evidence, "G7", ExitArm.A1_NO_R2));
    }

    private static ExpAQ1.Evidence experiment(Path root, boolean entryClock) throws Exception {
        var treatments = root.resolve("treatments");
        ExpAQ1PipelineTest.originals(population, temp, reference, treatments, entryClock);
        Files.writeString(treatments.resolve("run-manifest.json"), "{}");
        var listed = new TreeMap<String, String>();
        pin(listed, "reference/", reference);
        for (var arm : TREATMENTS) pin(listed, "original/" + arm + "/", treatments.resolve(arm.name()));
        delete(treatments.resolve(A1).resolve("runs"));
        return new ExpAQ1.Evidence(reference, treatments, listed, load(root, sealed(root)));
    }

    // Positive 1: the listed files absent and valid substitutes.

    @Test void g2HoldsAndTheG6bResultIsQualifiedForA1Only() throws Exception {
        var inventory = ExpAQ1Evidence.inventory(reference, replayExperiment.resolve("treatments"), replayPins, replayed.a1());
        assertThat(inventory).filteredOn(r -> "UNAVAILABLE".equals(r.get("status")))
                .extracting(r -> r.get("artifact")).containsExactlyInAnyOrderElementsOf(replayed.a1().unavailable());
        assertThat(replayed.a1().unavailable()).hasSize(4).allMatch(k -> k.startsWith("original/A1_NO_R2/"));
        assertThat(inventory).filteredOn(r -> "VERIFIED".equals(r.get("status"))).hasSize(replayPins.size() - 4);

        var receipt = json(temp.resolve("G6A/receipt.json"));
        assertThat(receipt.path("status").asText()).isEqualTo("PASS_WITHIN_RETAINED_RECORD_SCOPE");
        assertThat(receipt.path("A1_PREPARATION").asText()).isEqualTo("NOT_ASSESSABLE");
        assertThat(receipt.path("A1_ORIGINAL_JOURNAL").asText()).isEqualTo("NOT_ASSESSABLE");
        assertThat(receipt.path("armStatus").path("A2_NO_HARVEST").asText()).isEqualTo("PASS");
        var rows = Files.readAllLines(temp.resolve("G6A/comparisons.jsonl"));
        var a1 = ExpAQ1Compare.read(rows.get(0));
        assertThat(a1.path("status").asText()).isEqualTo("PASS_WITHIN_RETAINED_RECORD_SCOPE");
        var provenance = a1.path("provenance");
        assertThat(provenance.path("labels").toString()).isEqualTo("[\"RETAINED_BY_VALUE_RECORD\"]");
        assertThat(provenance.path("arm").asText()).isEqualTo(A1);
        assertThat(provenance.path("session").asText()).isEqualTo(DATE.toString());
        assertThat(provenance.path("originalRunId").asText()).isEqualTo(replayFrozen.runs().get(DATE));
        assertThat(provenance.path("sourceFile").asText()).isEqualTo("treatments/A1_NO_R2/sessions.jsonl");
        assertThat(provenance.path("sourceSha256").asText()).isEqualTo(replayFrozen.sessionsSha256());
        assertThat(provenance.path("inputPolicy").asText()).isEqualTo("LEDGER_ONLY");
        assertThat(provenance.path("ORIGINAL_PER_RUN_FILE").asText()).isEqualTo("UNAVAILABLE");
        assertThat(provenance.path("evidenceSupplementBlob").asText()).isEqualTo(ExpAQ1Contract.C2_BLOB);
        // C3 section 5.7: A2 passes as frozen, unqualified. Only its original journal comparison, reported beside
        // the result, is not assessable.
        var a2 = (ObjectNode) ExpAQ1Compare.read(rows.get(1));
        assertThat(a2.path("status").asText()).isEqualTo("PASS");
        var clock = (ObjectNode) a2.remove("clockReconciliation");
        assertThat(clock.path("originalJournalComparison").asText()).isEqualTo("NOT_ASSESSABLE");
        assertThat(a2.toString()).doesNotContain("NOT_ASSESSABLE", "provenance");
        ExpAQ1.requireReceipt(temp.resolve("G6A"), Stage.G6A, BINDING, units(Stage.G6A, ExitArm.A1_NO_R2,
                ExitArm.A2_NO_HARVEST), replayed);
    }

    // Positive 2: at G7 an unavailable A1 journal alone is NOT_ASSESSABLE and stops nothing.

    @Test void anUnavailableJournalAloneIsRecordedAndDoesNotStopG7() throws Exception {
        assertThat(Files.readString(temp.resolve("G7/comparisons.jsonl")))
                .contains("\"A1_ORIGINAL_JOURNAL\":\"NOT_ASSESSABLE\"", "\"journalCompared\":false");
        var items = Files.readAllLines(temp.resolve("G7/a1-dispositions.jsonl"));
        assertThat(items).hasSize(2).allSatisfy(item -> assertThat(item)
                .contains("\"kind\":\"AUTHORIZED_UNAVAILABILITY\"", "\"case\":\"B\"", "NOT_ASSESSABLE"));
        require(temp.resolve("G7"), evidence, record(temp.resolve("G7"), dispositions -> {}));
    }

    // Negative 1: a required session or decision record is missing.

    @Test void aMissingSessionOrDecisionRecordStops() throws Exception {
        var copy = copy();
        rewrite(copy, DECISIONS, lines -> lines.removeLast());
        var resealed = sealed(copy);
        assertThatThrownBy(() -> load(copy, with(resealed, frozen.sessionRecords(), frozen.decisionRecords())))
                .hasMessageContaining("record count of decisions.jsonl");
        var other = copy();
        rewrite(other, SESSIONS, List::clear);
        var empty = sealed(other);
        assertThatThrownBy(() -> load(other, with(empty, 0, frozen.decisionRecords())))
                .hasMessageContaining("exactly one record for each session");
    }

    // Negative 2: a session record is duplicated.

    @Test void aDuplicatedSessionRecordStops() throws Exception {
        var copy = copy();
        rewrite(copy, SESSIONS, lines -> lines.add(lines.getFirst()));
        var resealed = sealed(copy);
        assertThatThrownBy(() -> load(copy, with(resealed, 2, frozen.decisionRecords())))
                .hasMessageContaining("more than one record");
    }

    // Negative 3: a result, binding or decision value is altered.

    @Test void anAlteredValueFailsEvenUnderAMatchingChecksum() throws Exception {
        var binding = copy();
        session(binding, row -> row.withObject("/result/binding").put("runId", "0".repeat(8) + "-1111-2222-3333-"
                + "4".repeat(12)));
        assertThatThrownBy(() -> load(binding, sealed(binding))).hasMessageContaining("run identifier");

        var decision = copy();
        rewrite(decision, DECISIONS, lines -> lines.set(0, lines.getFirst()
                .replace(frozen.runs().get(DATE), "0".repeat(8) + "-1111-2222-3333-" + "4".repeat(12))));
        assertThatThrownBy(() -> load(decision, sealed(decision))).hasMessageContaining("session and run");

        var result = copy();
        session(result, row -> row.withObject("/result").put("journalRecords",
                row.path("result").path("journalRecords").asLong() + 1));
        assertThat(comparedWithG6a(load(result, sealed(result)))).contains("result.journalRecords");
    }

    // The original file also marks closed days and days without source; those lines are not session records.

    @Test void closedDayMarkersAreCountedApartFromSessionRecords() throws Exception {
        String closed = "{\"disposition\":\"CALENDAR_CLOSED\",\"date\":\"2000-01-01\"}";
        var copy = copy();
        rewrite(copy, SESSIONS, lines -> lines.add(closed));
        String missing = closed.replace("CALENDAR_CLOSED", "MISSING_SOURCE_UNATTEMPTED")
                .replace("2000-01-01", "2000-01-10");
        rewrite(copy, SESSIONS, lines -> lines.add(missing));
        var values = with(sealed(copy), 1, frozen.decisionRecords());
        assertThat(load(copy, values).verification()).containsEntry("totalJsonlRecords", 3)
                .containsEntry("sessionRecords", 1).containsEntry("closedDayMarkers", 1)
                .containsEntry("missingSourceMarkers", 1);
        // Another number of either kind is not the file that was accepted.
        var other0 = new ExpAQ1A1.Frozen(1, values.decisionRecords(), values.runDecisionRecords(),
                values.sessionsSha256(), values.decisionsSha256(), values.runs(), values.journalDates(), 2, 0);
        assertThatThrownBy(() -> load(copy, other0)).hasMessageContaining("day markers");
        for (var bad : List.of(closed.replace("CALENDAR_CLOSED", "COMPLETED"), closed.replace("}", ",\"x\":1}"),
                closed.replace("2000-01-01", DATE.toString()))) {
            var other = copy();
            rewrite(other, SESSIONS, lines -> lines.add(bad));
            var resealed = with(sealed(other), 1, frozen.decisionRecords());
            assertThatThrownBy(() -> load(other, resealed)).as(bad).hasMessageContaining("day marker");
        }
        var twice = copy();
        rewrite(twice, SESSIONS, lines -> lines.addAll(List.of(closed, closed)));
        var resealed = with(sealed(twice), 1, frozen.decisionRecords());
        assertThatThrownBy(() -> load(twice, resealed)).hasMessageContaining("day marker");
    }

    // Negative 4: either file's checksum does not match.

    @Test void aChecksumMismatchOfEitherFileStops() throws Exception {
        for (var file : List.of(SESSIONS, DECISIONS)) {
            var copy = copy();
            Files.writeString(copy.resolve("treatments/A1_NO_R2/" + file), "\n",
                    java.nio.file.StandardOpenOption.APPEND);
            assertThatThrownBy(() -> load(copy, frozen)).hasMessageContaining("checksum of " + file);
        }
    }

    // Negative 5: any other required file is missing, and a listed file that reappears is not used.

    @Test void onlyTheListedFilesMayBeAbsent() throws Exception {
        var otherArm = copy();
        delete(artifact(otherArm, "A2_NO_HARVEST", "v002-result"));
        assertThatThrownBy(() -> inventory(reference, otherArm)).hasMessageContaining(
                "required artifact missing or different: original/A2_NO_HARVEST/" + DATE + "/v002-result");

        // The journal of a session C2 does not list stays required.
        var unaffected = new ExpAQ1A1.Frozen(frozen.sessionRecords(), frozen.decisionRecords(),
                frozen.runDecisionRecords(), frozen.sessionsSha256(), frozen.decisionsSha256(), frozen.runs(), Set.of(), frozen.closedDayMarkers(), frozen.missingSourceMarkers());
        assertThatThrownBy(() -> ExpAQ1Evidence.inventory(reference, experiment.resolve("treatments"), pins,
                load(experiment, unaffected))).hasMessageContaining(
                "required artifact missing or different: original/A1_NO_R2/" + DATE + "/v002-journal");

        var otherSession = new TreeMap<>(pins);
        otherSession.put("reference/" + DATE.plusDays(1) + "/v002-binding", "0".repeat(64));
        assertThatThrownBy(() -> ExpAQ1Evidence.inventory(reference, experiment.resolve("treatments"), otherSession,
                evidence.a1())).hasMessageContaining("required artifact missing or different: reference/");

        var found = copy();
        var listed = artifact(found, A1, "v002-result");
        Files.createDirectories(listed.getParent());
        Files.writeString(listed, "{}");
        assertThatThrownBy(() -> load(found, frozen)).hasMessageContaining("report it to the Coordinator");
    }

    // Negative 6: wrong provenance: run, session, arm, label or C2 identity.

    @Test void wrongProvenanceStops() throws Exception {
        var run = new ExpAQ1A1.Frozen(frozen.sessionRecords(), frozen.decisionRecords(), frozen.runDecisionRecords(),
                frozen.sessionsSha256(), frozen.decisionsSha256(),
                Map.of(DATE, "0".repeat(8) + "-1111-2222-3333-" + "4".repeat(12)), frozen.journalDates(), frozen.closedDayMarkers(), frozen.missingSourceMarkers());
        assertThatThrownBy(() -> load(experiment, run)).hasMessageContaining("run identifier");
        var session = new ExpAQ1A1.Frozen(frozen.sessionRecords(), frozen.decisionRecords(),
                frozen.runDecisionRecords(), frozen.sessionsSha256(), frozen.decisionsSha256(),
                Map.of(DATE.plusDays(1), frozen.runs().get(DATE)), Set.of(), frozen.closedDayMarkers(), frozen.missingSourceMarkers());
        assertThatThrownBy(() -> load(experiment, session)).hasMessageContaining("no record of the listed session");

        // Another arm's retained files offered as A1: refused by checksum, and by the manifest if re-declared.
        var arm = copy();
        for (var file : List.of(SESSIONS, DECISIONS))
            Files.copy(arm.resolve("treatments/A2_NO_HARVEST/" + file), arm.resolve("treatments/A1_NO_R2/" + file),
                    java.nio.file.StandardCopyOption.REPLACE_EXISTING);
        assertThatThrownBy(() -> load(arm, frozen)).hasMessageContaining("checksum");
        var declared = new ExpAQ1A1.Frozen(frozen.sessionRecords(), frozen.decisionRecords(),
                frozen.runDecisionRecords(), sha(arm, SESSIONS), sha(arm, DECISIONS), frozen.runs(),
                frozen.journalDates(), frozen.closedDayMarkers(), frozen.missingSourceMarkers());
        assertThatThrownBy(() -> load(arm, declared)).hasMessageContaining("original manifest");

        for (var change : Map.<String, Consumer<ObjectNode>>of(
                "label", row -> row.withObject("/provenance").putArray("labels").add("REUSED_ORIGINAL_POLICY_RECORD"),
                "run", row -> row.withObject("/provenance").put("originalRunId", "0"),
                "identity", row -> row.withObject("/provenance").put("evidenceSupplementBlob", "0".repeat(40))
        ).entrySet()) {
            var stage = tampered("G6A", change.getValue(), receipt -> {});
            assertThatThrownBy(() -> ExpAQ1.requireReceipt(stage, Stage.G6A, BINDING,
                    units(Stage.G6A, ExitArm.A1_NO_R2, ExitArm.A2_NO_HARVEST), replayed)).as(change.getKey())
                    .hasMessageContaining("provenance");
        }
        var identity = tampered("G6A", row -> {}, receipt -> receipt.put("evidenceSupplementCommit", "0".repeat(40)));
        assertThatThrownBy(() -> ExpAQ1.requireReceipt(identity, Stage.G6A, BINDING,
                units(Stage.G6A, ExitArm.A1_NO_R2, ExitArm.A2_NO_HARVEST), replayed))
                .hasMessageContaining("evidenceSupplementCommit");
    }

    // Negative 7: no unauthorized exception, result.journalRecords in comparison B in particular.

    @Test void resultJournalRecordsIsStillComparedInComparisonB() throws Exception {
        assertThat(ExpAQ1Register.RULES).filteredOn(r -> r.path().equals("result.journalRecords"))
                .extracting(ExpAQ1Register.Rule::comparisons).containsExactly(Set.of(ExpAQ1Register.Comparison.C));
        assertThat(ExpAQ1Register.RULES).hasSize(80);
        var copy = copy();
        session(copy, row -> row.withObject("/result").put("journalRecords",
                row.path("result").path("journalRecords").asLong() - 2));
        assertThat(comparedWithG6a(load(copy, sealed(copy)))).containsExactly("result.journalRecords");
    }

    // Negative 8: a required field is absent from the embedded values.

    @Test void anAbsentRequiredFieldStops() throws Exception {
        var copy = copy();
        session(copy, row -> row.withObject("/result").remove("journalRecords"));
        assertThatThrownBy(() -> load(copy, sealed(copy)))
                .hasMessageContaining("result.journalRecords: required field is missing");
    }

    // Negative 9: an unavailable item reported as PASS.

    @Test void anUnavailableItemIsNeverReportedAsPass() throws Exception {
        var units = units(Stage.G6A, ExitArm.A1_NO_R2, ExitArm.A2_NO_HARVEST);
        var row = tampered("G6A", r -> r.put("status", "PASS"), receipt -> {});
        assertThatThrownBy(() -> ExpAQ1.requireReceipt(row, Stage.G6A, BINDING, units, replayed))
                .hasMessageContaining("has not passed: comparison of G6A/A1_NO_R2");
        var limitation = tampered("G6A", r -> r.put("A1_PREPARATION", "PASS"), receipt -> {});
        assertThatThrownBy(() -> ExpAQ1.requireReceipt(limitation, Stage.G6A, BINDING, units, replayed))
                .hasMessageContaining("A1_PREPARATION");
        var receipt = tampered("G6A", r -> {}, r -> r.put("status", "PASS"));
        assertThatThrownBy(() -> ExpAQ1.requireReceipt(receipt, Stage.G6A, BINDING, units, replayed))
                .hasMessageContaining("has not passed for this experiment");
    }

    // Negative 10: an unexplained difference in retained evidence recorded only as a limitation.

    @Test void g8StaysClosedUntilTheCoordinatorDisposesOfEveryRetainedDifference() throws Exception {
        // The difference and its disposition are the fixture's: nothing here judges materiality.
        var copy = copy();
        session(copy, row -> row.withObject("/result").put("journalRecords",
                row.path("result").path("journalRecords").asLong() - 2));
        var different = new ExpAQ1.Evidence(reference, copy.resolve("treatments"), pins, load(copy, sealed(copy)));
        ExpAQ1.runStage(stage(Stage.G7, different, "G7-different", ExitArm.A1_NO_R2));
        var g7 = temp.resolve("G7-different");
        var open = Files.readAllLines(g7.resolve("a1-dispositions.jsonl")).stream()
                .filter(l -> l.contains("RETAINED_DIFFERENCE")).toList();
        assertThat(open).hasSize(1).first().asString().contains("result.journalRecords", "\"status\":\"UNRESOLVED\"");
        String id = ExpAQ1Compare.read(open.getFirst()).path("id").asText();

        assertThatThrownBy(() -> require(g7, different, record(g7, d -> {})))
                .hasMessageContaining("unresolved");
        assertThatThrownBy(() -> require(g7, different, record(g7, d -> entry(d, id, "B", "NOT_ASSESSABLE"))))
                .hasMessageContaining("Case B covers missing information");
        assertThatThrownBy(() -> require(g7, different, record(g7, d -> entry(d, id, "A", "PROPOSED"))))
                .hasMessageContaining("not an accepted disposition");
        assertThatThrownBy(() -> require(g7, different, record(g7, d -> entry(d, id, "C", "PROPOSED"))))
                .hasMessageContaining("not an accepted disposition");
        assertThatThrownBy(() -> require(g7, different, record(g7, d -> entry(d, id, "D", "ACCEPTED_BY_COORDINATOR"))))
                .hasMessageContaining("Invalid evidence");

        var unconfirmed = ExpAQ1Compare.read(record(g7, d -> entry(d, id, "A", "ACCEPTED_BY_COORDINATOR")));
        ((ObjectNode) unconfirmed).put("coordinatorReadinessConfirmation", "");
        var path = temp.resolve("unconfirmed.json");
        Files.writeString(path, unconfirmed.toString());
        assertThatThrownBy(() -> require(g7, different, path)).hasMessageContaining("coordinatorReadinessConfirmation");

        require(g7, different, record(g7, d -> entry(d, id, "A", "ACCEPTED_BY_COORDINATOR")));
        require(g7, different, record(g7, d -> entry(d, id, "C", "RESOLVED_BY_COORDINATOR")));
    }

    // The approval handoff: only the record whose digest the Coordinator stated opens G8.

    @Test void onlyTheRecordTheCoordinatorIdentifiedIsAnAcceptance() throws Exception {
        var g7 = temp.resolve("G7");
        var accepted = record(g7, d -> {});
        require(g7, evidence, accepted);
        var units = units(Stage.G7, ExitArm.A1_NO_R2);
        assertThatThrownBy(() -> ExpAQ1Disposition.require(g7, BINDING, units, evidence, accepted, "0".repeat(64)))
                .hasMessageContaining("stated by the Coordinator");
        assertThatThrownBy(() -> ExpAQ1Disposition.require(g7, BINDING, units, evidence, temp.resolve("none"),
                "0".repeat(64))).hasMessageContaining("no Coordinator acceptance record");
        for (var field : List.of("recordType", "issuedBy", "coordinatorDecisionReference",
                "dispositionItemsSha256", "evidenceSupplementBlob", "authorizationSha256")) {
            var changed = (ObjectNode) json(accepted);
            changed.put(field, field.equals("coordinatorDecisionReference") ? " " : "x");
            var path = temp.resolve("changed-" + field + ".json");
            Files.writeString(path, changed.toString());
            assertThatThrownBy(() -> require(g7, evidence, path)).as(field).hasMessageContaining(field);
        }
    }

    // The closed list is read from the frozen document itself; no original run identifier is kept in source.

    @Test void onlyTheFrozenSupplementSuppliesTheClosedList() throws Exception {
        var text = new StringBuilder("""
                ### 2.1 Closed list [E]

                | Original A1 per-run file | Sessions | Files |
                |---|---|---:|
                | Preparation | All 15 | 15 |
                | Binding | All 15 | 15 |
                | Result | All 15 | 15 |
                | Journal | The 5 affected | 5 |
                | **Total** | | **50** |

                ### 2.2 The 15 original A1 runs [R]

                | Session | Group | Original A1 run |
                |---|---|---|
                """);
        var days = new ArrayList<LocalDate>(VERIFICATION);
        days.addAll(AFFECTED);
        for (var day : days)
            text.append("| ").append(day).append(AFFECTED.contains(day) ? " | **Affected** |" : " | Unaffected |")
                    .append(" `00000000-0000-0000-0000-0000000000").append(10 + days.indexOf(day)).append("` |\n");
        text.append("\n## 3. Evidence substitution\n\n| `sessions.jsonl` | 148 [R] | `" + "1".repeat(64) + "` |\n"
                + "| `decisions.jsonl` | 10,508 [R] | `" + "2".repeat(64) + "` |\n"
                + "The 15 runs hold 1,065 decision records in total [R].\n");
        var good = text.toString();
        var parsed = ExpAQ1A1.parse(good);
        assertThat(parsed.sessionRecords()).isEqualTo(148);
        assertThat(parsed.decisionRecords()).isEqualTo(10_508);
        assertThat(parsed.runDecisionRecords()).isEqualTo(1_065);
        assertThat(parsed.runs()).hasSize(15);
        assertThat(parsed.journalDates()).containsExactlyInAnyOrderElementsOf(AFFECTED);
        assertThat(parsed.closedDayMarkers()).isEqualTo(73);
        assertThat(parsed.missingSourceMarkers()).isEqualTo(17);

        var one = "| 2026-07-08 | Unaffected |";
        Map<String, String> malformed = new LinkedHashMap<>();
        malformed.put("another session", good.replace(one, "| 2026-07-09 | Unaffected |"));
        malformed.put("unknown group", good.replace(one, "| 2026-07-08 | Partly affected |"));
        malformed.put("affected group moved", good.replace(one, "| 2026-07-08 | **Affected** |"));
        malformed.put("a row that is not a run", good.replace("\n## 3.", "| 2026-07-09 | Unaffected | `x` |\n\n## 3."));
        malformed.put("one run twice", good.replace("000000000011`", "000000000010`"));
        malformed.put("another file type", good.replace("| Binding | All 15 | 15 |", "| Journals | All 15 | 15 |"));
        malformed.put("another scope", good.replace("| Result | All 15 | 15 |", "| Result | All 16 | 16 |"));
        malformed.put("an extra type", good.replace("| **Total**", "| Ledger | All 15 | 15 |\n| **Total**"));
        malformed.put("another total", good.replace("**50**", "**51**"));
        malformed.forEach((what, changed) -> {
            assertThat(changed).as(what).isNotEqualTo(good);
            assertThatThrownBy(() -> ExpAQ1A1.parse(changed)).as(what).hasMessageContaining("closed list");
        });

        var file = temp.resolve("not-c2.md");
        Files.writeString(file, text);
        assertThatThrownBy(() -> ExpAQ1A1.frozen(file)).hasMessageContaining("not the frozen C2");
        assertThat(ExpAQ1A1.gitBlob("hello\n".getBytes(StandardCharsets.UTF_8)))
                .isEqualTo("ce013625030ba8dba906f756967f9e9ca394464a");
    }

    // Helpers.

    private static void pin(Map<String, String> out, String prefix, Path root) throws IOException {
        var records = ExpAQ1Evidence.records(root, Set.of(DATE));
        for (var name : List.of("v001-preparation", "v002-binding", "v002-result", "v002-journal"))
            out.put(prefix + DATE + "/" + name, ExpAReplay.sha256(records.artifact(DATE, name)));
    }

    private static String sha(Path root, String file) throws IOException {
        return ExpAReplay.sha256(root.resolve("treatments/A1_NO_R2/" + file));
    }

    /** Writes the original manifest for the two files as they are and returns the values that match them. */
    private static ExpAQ1A1.Frozen sealed(Path root) throws IOException {
        var manifest = ExpAQ1Compare.JSON.createObjectNode().put("experiment", "EXP-V002-A");
        var inputs = manifest.putObject("inputs");
        for (var file : List.of(SESSIONS, DECISIONS))
            inputs.put("x\\treatments\\A1_NO_R2\\" + file, sha(root, file));
        Files.createDirectories(root.resolve("evidence"));
        Files.writeString(root.resolve("evidence/manifest.json"), manifest.toString());
        var sessions = Files.readAllLines(root.resolve("treatments/A1_NO_R2/" + SESSIONS));
        var decisions = Files.readAllLines(root.resolve("treatments/A1_NO_R2/" + DECISIONS));
        String run = frozen != null ? frozen.runs().get(DATE)
                : ExpAQ1Compare.read(sessions.getFirst()).path("runId").asText();
        return new ExpAQ1A1.Frozen(sessions.size(), decisions.size(), decisions.size(), sha(root, SESSIONS),
                sha(root, DECISIONS), Map.of(DATE, run), Set.of(DATE),
                markers(sessions, "CALENDAR_CLOSED"), markers(sessions, "MISSING_SOURCE_UNATTEMPTED"));
    }

    private static int markers(List<String> lines, String kind) {
        return (int) lines.stream().filter(l -> l.contains(kind) && !l.contains("runId")).count();
    }

    private static ExpAQ1A1.Frozen with(ExpAQ1A1.Frozen f, int sessions, int decisions) {
        return new ExpAQ1A1.Frozen(sessions, decisions, f.runDecisionRecords(), f.sessionsSha256(),
                f.decisionsSha256(), f.runs(), f.journalDates(), f.closedDayMarkers(), f.missingSourceMarkers());
    }

    private static ExpAQ1A1.Retained load(Path root, ExpAQ1A1.Frozen values) throws IOException {
        return ExpAQ1A1.load(root, values, Set.of(DATE), ORIGINAL);
    }

    private static void inventory(Path reference, Path copy) throws IOException {
        ExpAQ1Evidence.inventory(reference, copy.resolve("treatments"), pins, load(copy, frozen));
    }

    private static Path copy() throws IOException {
        var out = temp.resolve("copy" + ++directory);
        try (var files = Files.walk(experiment)) {
            for (var file : files.toList()) {
                var target = out.resolve(experiment.relativize(file));
                if (Files.isDirectory(file)) Files.createDirectories(target);
                else Files.copy(file, target);
            }
        }
        return out;
    }

    private static Path artifact(Path root, String arm, String name) throws IOException {
        var run = arm.equals(A1) ? frozen.runs().get(DATE) : ExpAQ1Evidence.records(
                root.resolve("treatments/" + arm), Set.of(DATE)).row(DATE).path("runId").asText();
        return V002HistoricalPopulation.unitDirectory(root.resolve("treatments/" + arm), java.util.UUID.fromString(run))
                .resolve("artifacts").resolve(name + ".json");
    }

    private static void rewrite(Path root, String file, Consumer<List<String>> change) throws IOException {
        var path = root.resolve("treatments/A1_NO_R2/" + file);
        var lines = new ArrayList<>(Files.readAllLines(path));
        change.accept(lines);
        Files.write(path, lines);
    }

    private static void session(Path root, Consumer<ObjectNode> change) throws IOException {
        var path = root.resolve("treatments/A1_NO_R2/" + SESSIONS);
        var row = (ObjectNode) ExpAQ1Compare.read(Files.readAllLines(path).getFirst());
        change.accept(row);
        Files.writeString(path, ExpAQ1Compare.JSON.writeValueAsString(row) + "\n");
    }

    private static List<String> comparedWithG6a(ExpAQ1A1.Retained retained) throws IOException {
        var produced = ExpAQ1Evidence.records(temp.resolve("G6A/" + A1), Set.of(DATE));
        var compare = new ExpAQ1Compare(ExpAQ1Register.Comparison.B, retained.records().identity(DATE),
                produced.identity(DATE));
        compare.unit(retained.records(), produced, DATE, false);
        return compare.differences().stream().map(ExpAQ1Compare.Difference::path).toList();
    }

    private static void earlier(String stage) throws IOException {
        Files.createDirectories(temp.resolve(stage));
        Files.writeString(temp.resolve(stage + "/receipt.json"), "{}");
    }

    private static List<Unit> units(Stage stage, ExitArm... arms) {
        return java.util.Arrays.stream(arms).map(arm -> new Unit(stage, arm, DATE)).toList();
    }

    private static ExpAQ1.Stage_ stage(Stage stage, ExpAQ1.Evidence with, String name, ExitArm... arms) {
        var prior = new LinkedHashMap<Stage, Path>();
        for (var at : ExpAQ1.earlier(stage)) prior.put(at, temp.resolve(at.name()));
        return new ExpAQ1.Stage_(stage, units(stage, arms), population, temp, with, prior, temp.resolve(name), SOURCE,
                "e".repeat(64), () -> 100_000_000_000L);
    }

    /** A copy of a passed stage with its first row or its receipt changed, and the receipt's checksums redone. */
    private static Path tampered(String stage, Consumer<ObjectNode> row, Consumer<ObjectNode> receipt)
            throws IOException {
        var from = temp.resolve(stage);
        var out = temp.resolve("tampered" + ++directory);
        try (var files = Files.walk(from)) {
            for (var file : files.toList()) {
                var target = out.resolve(from.relativize(file));
                if (Files.isDirectory(file)) Files.createDirectories(target);
                else Files.copy(file, target);
            }
        }
        var comparisons = out.resolve("comparisons.jsonl");
        var lines = new ArrayList<>(Files.readAllLines(comparisons));
        var first = (ObjectNode) ExpAQ1Compare.read(lines.getFirst());
        row.accept(first);
        lines.set(0, ExpAQ1Compare.JSON.writeValueAsString(first));
        Files.write(comparisons, lines);
        var body = (ObjectNode) json(out.resolve("receipt.json"));
        body.withObject("/files").put("comparisons.jsonl", ExpAReplay.sha256(comparisons));
        receipt.accept(body);
        Files.writeString(out.resolve("receipt.json"), ExpAQ1Compare.JSON.writeValueAsString(body));
        return out;
    }

    private static Path record(Path g7, Consumer<ArrayNode> dispositions) throws IOException {
        var out = ExpAQ1Compare.JSON.createObjectNode();
        BINDING.fields().forEach(out::put);
        out.put("recordType", "EXP_V002_A_Q1_G7_COORDINATOR_ACCEPTANCE").put("issuedBy", "COORDINATOR")
                .put("coordinatorDecisionReference", "synthetic decision");
        out.put("g7ReceiptSha256", ExpAReplay.sha256(g7.resolve("receipt.json")));
        out.put("dispositionItemsSha256", ExpAReplay.sha256(g7.resolve("a1-dispositions.jsonl")));
        out.put("coordinatorReadinessConfirmation", "synthetic confirmation");
        dispositions.accept(out.putArray("dispositions"));
        var path = temp.resolve("record" + ++directory + ".json");
        Files.writeString(path, out.toString());
        return path;
    }

    private static void entry(ArrayNode dispositions, String id, String dispositionCase, String status) {
        dispositions.addObject().put("id", id).put("case", dispositionCase).put("status", status)
                .put("basis", "synthetic basis");
    }

    private static void require(Path g7, ExpAQ1.Evidence with, Path record) throws IOException {
        ExpAQ1Disposition.require(g7, BINDING, units(Stage.G7, ExitArm.A1_NO_R2), with, record,
                ExpAReplay.sha256(record));
    }

    private static com.fasterxml.jackson.databind.JsonNode json(Path file) throws IOException {
        return ExpAQ1Compare.read(file);
    }

    private static void delete(Path path) throws IOException {
        if (Files.isDirectory(path))
            try (var files = Files.list(path)) {
                for (var file : files.toList()) delete(file);
            }
        Files.delete(path);
    }
}
