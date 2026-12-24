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

import static com.tradeevo.strategies.spxv001.ExpAQ1Compare.Comparison.*;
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
                .put("protocolCommit", PROTOCOL_COMMIT).put("sourceCommit", SOURCE).put("inputQualityPolicy", "VIX-Q1")
                .put("comparisonRegisterSha256", ExpAQ1Compare.registerSha256()).put("aq1R03", "CLOSED")
                .put("coordinatorEngineeringAcceptance", "synthetic test acceptance");
        return body;
    }

    private Path write(JsonNode body) throws IOException {
        return Files.writeString(temp.resolve("authorization.json"), body.toString());
    }

    @Test void aCompleteSyntheticRecordIsReadAndEveryDeviationRefuses() throws IOException {
        assertThat(ExpAQ1.authorize(write(record()), SOURCE).accepted()).isEmpty();
        assertThatThrownBy(() -> ExpAQ1.authorize(temp.resolve("absent.json"), SOURCE))
                .hasMessageContaining("No historical execution authorization");
        Map<String, List<String>> wrong = Map.of(
                "experiment", List.of("EXP-V002-A", ""),
                "authorization", List.of("V002_R5_HISTORICAL_IMPLEMENTATION_AND_BACKTEST_AUTHORIZED",
                        "V002_R5_EXPERIMENT_A_HISTORICAL_EXECUTION_AUTHORIZED",
                        "V002_R5_VIX_Q1_CORRECTED_HISTORICAL_EVALUATION_AUTHORIZED", PREFLIGHT_AUTHORIZATION),
                "protocolCommit", List.of("9c05b49823023e0ec0640f9c210be396ae63f147"),
                "sourceCommit", List.of("b".repeat(40)),
                "inputQualityPolicy", List.of("LEDGER_ONLY", "VIX-Q2"),
                "comparisonRegisterSha256", List.of("0".repeat(64)),
                "aq1R03", List.of("PENDING_EXTERNAL_EVIDENCE"),
                "coordinatorEngineeringAcceptance", List.of(" "));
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
        var unknownRule = record();
        unknownRule.putArray("acceptedProposedRules").add("U-EVERYTHING");
        var file = write(unknownRule);
        assertThatThrownBy(() -> ExpAQ1.authorize(file, SOURCE)).hasMessageContaining("unknown comparison rule");
    }

    @Test void theLauncherRefusesBeforeAnyOutput() throws IOException {
        var output = temp.resolve("stage");
        String[] noRecord = {"G5", "b", "a", "r", "o", output.toString(), SOURCE, temp.resolve("none").toString()};
        assertThatThrownBy(() -> ExpAQ1.main(noRecord)).hasMessageContaining("authorization");
        var file = write(record()).toString();
        // A complete record still needs the packaged clean revision it names.
        String[] wrongSource = {"G5", "b", "a", "r", "o", output.toString(), SOURCE, file};
        assertThatThrownBy(() -> ExpAQ1.main(wrongSource)).hasMessageContaining("source identity");
        String[] treatmentsWithoutPrior = {"G6A", "b", "a", "r", "o", output.toString(), SOURCE, file};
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

    private Path receiptDir(Stage stage, List<Unit> units) throws IOException {
        var dir = Files.createDirectory(temp.resolve(stage.name() + "-receipt"));
        Files.writeString(dir.resolve("comparisons.jsonl"), "{}\n");
        var body = ExpAQ1Compare.JSON.createObjectNode();
        body.put("experiment", EXPERIMENT).put("stage", stage.name()).put("status", "PASS")
                .put("protocolCommit", PROTOCOL_COMMIT).put("sourceCommit", SOURCE)
                .put("comparisonRegisterSha256", ExpAQ1Compare.registerSha256());
        units.forEach(u -> body.withArray("units").add(u.identity()));
        body.putObject("files").put("comparisons.jsonl", ExpAReplay.sha256(dir.resolve("comparisons.jsonl")));
        Files.writeString(dir.resolve("receipt.json"), body.toString());
        return dir;
    }

    @Test void aLaterStageNeedsTheUnchangedPassedReceiptOfTheStageBefore() throws IOException {
        assertThat(ExpAQ1.before(Stage.G6A)).isEqualTo(Stage.G5);
        assertThat(ExpAQ1.before(Stage.G6C)).isEqualTo(Stage.G6A);
        assertThat(ExpAQ1.before(Stage.G7)).isEqualTo(Stage.G6C);
        var units = units(Stage.G5);
        var dir = receiptDir(Stage.G5, units);
        ExpAQ1.requireReceipt(dir, Stage.G5, SOURCE, units);
        assertThatThrownBy(() -> ExpAQ1.requireReceipt(temp, Stage.G5, SOURCE, units)).hasMessageContaining("no receipt");
        assertThatThrownBy(() -> ExpAQ1.requireReceipt(dir, Stage.G6C, SOURCE, units)).hasMessageContaining("has not passed");
        assertThatThrownBy(() -> ExpAQ1.requireReceipt(dir, Stage.G5, "b".repeat(40), units))
                .hasMessageContaining("has not passed");
        assertThatThrownBy(() -> ExpAQ1.requireReceipt(dir, Stage.G5, SOURCE, units.subList(0, 14)))
                .hasMessageContaining("has not passed");
        Files.writeString(dir.resolve("comparisons.jsonl"), "{\"changed\":1}\n");
        assertThatThrownBy(() -> ExpAQ1.requireReceipt(dir, Stage.G5, SOURCE, units)).hasMessageContaining("changed");
    }

    private static JsonNode json(String text) {
        try {
            return ExpAQ1Compare.JSON.readTree(text);
        } catch (IOException e) {
            throw new java.io.UncheckedIOException(e);
        }
    }

    private static List<ExpAQ1Compare.Difference> compare(ExpAQ1Compare.Comparison kind, String root, String a, String b) {
        var none = new ExpAQ1Compare.Identity(null, null, null);
        return new ExpAQ1Compare(kind, none, none, Set.of()).record("test", root, json(a), json(b)).differences();
    }

    @Test void numbersCompareByExactValueWithNoTolerance() {
        assertThat(compare(C, "session", "{\"gross\":1.50,\"n\":7.2E+3}", "{\"gross\":1.5,\"n\":7200}")).isEmpty();
        assertThat(compare(C, "session", "{\"gross\":570.769509261155961}", "{\"gross\":570.769509261155962}"))
                .hasSize(1);
        // The S1 Z_F convention of 1e-12 is not applied to any field here.
        assertThat(compare(C, "decision", "{\"exit\":{\"cushion\":1.0}}", "{\"exit\":{\"cushion\":1.0000000000000002}}"))
                .hasSize(1);
        assertThat(compare(C, "session", "{\"a\":1}", "{\"a\":\"1\"}")).hasSize(1);
        assertThat(compare(C, "session", "{\"a\":true}", "{}")).hasSize(1);
    }

    @Test void aNonFiniteNumberEqualsOnlyItsOwnRecordedText() {
        var live = ExpAQ1Compare.JSON.createObjectNode().put("v", Double.NaN);
        var none = new ExpAQ1Compare.Identity(null, null, null);
        var compare = new ExpAQ1Compare(C, none, none, Set.of());
        assertThat(compare.record("x", "preparation", json("{\"v\":\"NaN\"}"), live).differences()).isEmpty();
        assertThat(compare.digest("preparation", live, none))
                .isEqualTo(compare.digest("preparation", json("{\"v\":\"NaN\"}"), none));
        for (var other : List.of("{\"v\":\"Infinity\"}", "{\"v\":0}", "{\"v\":null}"))
            assertThat(new ExpAQ1Compare(C, none, none, Set.of()).record("x", "preparation", json(other), live)
                    .differences()).as(other).hasSize(1);
    }

    @Test void registerExcludesOnlyListedPaths() {
        assertThat(ExpAQ1Compare.REGISTER).allSatisfy(rule -> {
            assertThat(rule.path()).doesNotContain("*").doesNotEndWith(".");
            assertThat(rule.reason()).isNotBlank();
            assertThat(rule.authority()).isNotBlank();
        });
        assertThat(ExpAQ1Compare.REGISTER).extracting(ExpAQ1Compare.Rule::id).doesNotHaveDuplicates();
        assertThat(compare(C, "session", "{\"result\":{\"journalRecords\":1}}", "{\"result\":{\"journalRecords\":2}}"))
                .isEmpty();
        // The same name at another path stays compared.
        assertThat(compare(C, "session", "{\"journalRecords\":1}", "{\"journalRecords\":2}")).hasSize(1);
        assertThat(compare(D, "session", "{\"result\":{\"journalRecords\":1}}", "{\"result\":{\"journalRecords\":2}}"))
                .hasSize(1);
        for (var behavior : List.of("position", "finalAccounting", "exit", "sides", "reason"))
            assertThat(compare(C, "decision", "{\"" + behavior + "\":1}", "{\"" + behavior + "\":2}")).hasSize(1);
    }

    @Test void onlyListedStrikePathsAreUnordered() {
        String a = "{\"entry\":{\"sides\":[{\"contractTrace\":{\"listing\":{\"selected\":{\"strikes\":[5,10]}}}}]}}";
        String b = a.replace("[5,10]", "[10,5]");
        assertThat(compare(B, "decision", a, b)).isEmpty();
        assertThat(compare(B, "decision", a, a.replace("[5,10]", "[5,11]"))).hasSize(1);
        assertThat(compare(B, "decision", "{\"sides\":{\"strikes\":[5,10]}}", "{\"sides\":{\"strikes\":[10,5]}}"))
                .hasSize(2);
        assertThat(compare(B, "session", a, b)).hasSize(2);
    }

    @Test void selectionBlockStillChecksReasonAndSelected() {
        String reference = "{\"entry\":{\"reason\":\"R\",\"sides\":[1],\"selected\":{\"credit\":1.2}},\"reason\":\"R\"}";
        assertThat(compare(C, "decision", reference, "{\"entry\":null,\"reason\":\"R\",\"storedEntry\":{\"credit\":1.2}}"))
                .extracting(ExpAQ1Compare.Difference::path).containsExactly("decision.storedEntry");
        var changed = compare(C, "decision", reference.replace("\"reason\":\"R\"}", "\"reason\":\"R\",\"storedEntry\":null}"),
                "{\"entry\":null,\"reason\":\"S\",\"storedEntry\":{\"credit\":1.3}}");
        assertThat(changed).extracting(ExpAQ1Compare.Difference::path)
                .contains("decision.entry.reason", "decision.entry.selected.credit", "decision.reason");
    }

    @Test void identifiersMapOneToOneAndNothingElse() {
        var a = new ExpAQ1Compare.Identity("11111111-aaaa", "22222222-bbbb", SOURCE);
        var b = new ExpAQ1Compare.Identity("33333333-cccc", "44444444-dddd", "b".repeat(40));
        var compare = new ExpAQ1Compare(C, a, b, Set.of());
        compare.record("x", "session", json("{\"runId\":\"11111111-aaaa#4\",\"s\":\"22222222-bbbb\"}"),
                json("{\"runId\":\"33333333-cccc#4\",\"s\":\"44444444-dddd\"}"));
        assertThat(compare.matches()).isTrue();
        compare.record("y", "session", json("{\"runId\":\"11111111-aaaa\"}"), json("{\"runId\":\"55555555-eeee\"}"));
        assertThat(compare.differences()).hasSize(1);
    }

    private List<String> journalPaths(String a, String b, String entry, Set<String> accepted) throws IOException {
        var x = Files.writeString(temp.resolve("x.json"), a);
        var y = Files.writeString(temp.resolve("y.json"), b);
        var none = new ExpAQ1Compare.Identity(null, null, null);
        var compare = new ExpAQ1Compare(C, none, none, accepted);
        compare.journals(x, y, entry);
        return compare.differences().stream().map(ExpAQ1Compare.Difference::path).toList();
    }

    private static String entry(int ordinal, String type, String input) {
        return "{\"ordinal\":" + ordinal + ",\"inputType\":\"x." + type + "\",\"input\":" + input + "}";
    }

    @Test void ordinalsCompareAsTheRecordTheyPointTo() throws IOException {
        var first = entry(1, "V002Session$Timer", "{\"t\":1}");
        var reference = "[" + first + "," + entry(2, "V002Session$LifecycleIdentity", "{\"journalOrdinal\":1}") + "]";
        var shifted = "[" + entry(7, "V002Session$Timer", "{\"t\":1}") + ","
                + entry(8, "V002Session$LifecycleIdentity", "{\"journalOrdinal\":7}") + "]";
        assertThat(journalPaths(reference, shifted, null, Set.of())).isEmpty();
        assertThat(journalPaths(reference, shifted.replace("\"journalOrdinal\":7", "\"journalOrdinal\":8"), null,
                Set.of())).containsExactly("journal:V002Session$LifecycleIdentity");
        // A position in an unregistered field is just a number.
        assertThat(journalPaths(reference.replace("journalOrdinal", "other"),
                shifted.replace("journalOrdinal", "other"), null, Set.of())).hasSize(1);
    }

    @Test void sourceRowIndicesAreComparedAsNumbersNotPositions() throws IOException {
        var reference = "[" + entry(1, "HistoricalObservations$ArchiveSource", "{\"ordinal\":1}") + "]";
        var shifted = "[" + entry(7, "HistoricalObservations$ArchiveSource", "{\"ordinal\":1}") + "]";
        assertThat(journalPaths(reference, shifted, null, Set.of())).isEmpty();
        assertThat(journalPaths(reference, shifted.replace("\"ordinal\":1}", "\"ordinal\":7}"), null, Set.of()))
                .containsExactly("journal:HistoricalObservations$ArchiveSource");
    }

    private static String experimentRecord(int ordinal, String experiment, String arm) {
        return "{\"ordinal\":" + ordinal + ",\"requirement\":\"R6\",\"evidence\":\"MODELED\",\"inputType\":"
                + "\"com.tradeevo.strategies.spxv002.V002Session$ExperimentIdentity\",\"input\":{\"experiment\":\""
                + experiment + "\",\"arm\":{\"captureStatus\":\"UNSUPPORTED\",\"type\":"
                + "\"com.tradeevo.strategies.spxv002.ExitArm\",\"detail\":\"" + arm + "\"}},\"structuredMaps\":[],"
                + "\"schemaVersion\":2,\"typedEvidence\":{\"kind\":\"RECORD\",\"fields\":[\"experiment\",\"arm\"],"
                + "\"children\":[{\"kind\":\"SCALAR\",\"type\":\"java.lang.String\",\"value\":\"" + experiment
                + "\"},{\"kind\":\"UNSUPPORTED\",\"type\":\"com.tradeevo.strategies.spxv002.ExitArm\",\"value\":\""
                + arm + "\"}]}}";
    }

    @Test void onlyDeclaredRecordsMayBeOneSided() throws IOException {
        var valuation = entry(1, "V002Session$ValuationAssessment", "{\"decision\":{\"nominal\":\"11:10\"}}");
        var reference = "[" + valuation + "]";
        assertThat(journalPaths(reference, "[]", "11:10", Set.of())).isEmpty();
        // A valuation after the entry decision is a held mark and may not be missing.
        assertThat(journalPaths(reference, "[]", "11:05", Set.of()))
                .containsExactly("journal:V002Session$ValuationAssessment.count");
    }

    /** The replay steps the clock at the original instants, so no empty step may be missing on either side. */
    @Test void theWithdrawnEmptyStepRuleCannotBeSwitchedOn() throws IOException {
        var window = entry(2, "V002Session$WindowAttempt", "{\"requestedWatermark\":\"w\",\"receipts\":[]}");
        var evidence = entry(3, "V002Session$AdvanceEvidence", "{\"attemptOrdinal\":2}");
        assertThat(journalPaths("[" + window + "," + evidence + "]", "[]", "11:10", Set.of("R-ENTRY-MATCH-ADVANCE")))
                .containsExactlyInAnyOrder("journal:V002Session$AdvanceEvidence.count",
                        "journal:V002Session$WindowAttempt.count");
    }

    @Test void theExperimentRecordIsValidatedBeforeItMayBeOmitted() throws IOException {
        var accepted = Set.of("R-EXPERIMENT-IDENTITY");
        var good = experimentRecord(1, EXPERIMENT, "A0_CONTROL");
        assertThat(journalPaths("[]", "[" + good + "]", "11:10", accepted)).isEmpty();
        assertThat(journalPaths("[]", "[" + good + "]", "11:10", Set.of()))
                .containsExactly("journal:V002Session$ExperimentIdentity.count");
        var metadata = "journal:V002Session$ExperimentIdentity.metadata";
        for (var bad : List.of(experimentRecord(1, "EXP-V002-A", "A0_CONTROL"),
                experimentRecord(1, EXPERIMENT, "A1_NO_R2"),
                good.replace("\"arm\":", "\"extra\":1,\"arm\":"),
                good.replace("\"R6\"", "\"R2\""), good.replace("MODELED", "OBSERVED"),
                good.replace("UNSUPPORTED", "CAPTURED"), good.replace("spxv002.ExitArm", "spxv002.OtherArm"),
                good.replace("\"schemaVersion\":2", "\"schemaVersion\":1"),
                good.replace("\"structuredMaps\":[]", "\"structuredMaps\":[{}]"),
                good.replace("\"value\":\"A0_CONTROL\"", "\"value\":\"A3_HOLD\""),
                good.replace("\"value\":\"" + EXPERIMENT, "\"value\":\"EXP-V002-A"),
                good.replace("com.tradeevo.strategies.spxv002.", "x."),
                good + "," + experimentRecord(2, EXPERIMENT, "A0_CONTROL")))
            assertThat(journalPaths("[]", "[" + bad + "]", "11:10", accepted)).as(bad).contains(metadata);
        // A record on the reference side means it is not the corrected control this experiment accepted.
        assertThat(journalPaths("[" + good + "]", "[" + good + "]", "11:10", accepted)).contains(metadata);
    }

    private static String typedRecord(String type, String input, String typed) {
        return "[{\"ordinal\":1,\"inputType\":\"x." + type + "\",\"input\":" + input + ",\"typedEvidence\":" + typed
                + "}]";
    }

    private static final Set<String> SET_RULES = ExpAQ1Compare.REGISTER.stream().map(ExpAQ1Compare.Rule::id)
            .filter(id -> id.startsWith("J-SET-")).collect(java.util.stream.Collectors.toSet());

    private static String listing(String strikes, String other) {
        return typedRecord("SourceEnvelope$Captured",
                "{\"original\":{\"strikes\":[" + strikes + "],\"other\":[" + other + "]}}",
                "{\"kind\":\"RECORD\",\"fields\":[\"original\"],\"children\":[{\"kind\":\"RECORD\",\"fields\":"
                        + "[\"strikes\",\"other\"],\"children\":[{\"kind\":\"SET\",\"children\":[]},"
                        + "{\"kind\":\"SET\",\"children\":[]}]}]}");
    }

    @Test void setOrderIsFreeOnlyOnAcceptedExactPaths() throws IOException {
        assertThat(SET_RULES).hasSize(14);
        var reference = listing("5,10", "1,2");
        assertThat(journalPaths(reference, listing("10,5", "1,2"), null, Set.of())).hasSize(1);
        assertThat(journalPaths(reference, listing("10,5", "1,2"), null, SET_RULES)).isEmpty();
        assertThat(journalPaths(reference, listing("10,6", "1,2"), null, SET_RULES)).hasSize(1);
        // A set at a path outside the list stays ordered.
        assertThat(journalPaths(reference, listing("5,10", "2,1"), null, SET_RULES)).hasSize(1);
    }

    private static String maps(String entries) {
        return "[{\"ordinal\":1,\"inputType\":\"x.A\",\"input\":{},\"structuredMaps\":[{\"path\":\"input.m\","
                + "\"entries\":[" + entries + "]}]}]";
    }

    private static String typedMap(String children) {
        return typedRecord("A", "{}", "{\"kind\":\"MAP\",\"children\":[" + children + "]}");
    }

    @Test void mapsCompareAsMappingsAndListsStayOrdered() throws IOException {
        String one = "{\"key\":\"a\",\"value\":1}", two = "{\"key\":\"b\",\"value\":2}";
        var reference = maps(one + "," + two);
        assertThat(journalPaths(reference, maps(two + "," + one), null, Set.of())).isEmpty();
        for (var changed : List.of(maps(one), maps(one + "," + two.replace("2}", "3}")), maps(one + "," + one),
                maps(one + "," + two + "," + two)))
            assertThat(journalPaths(reference, changed, null, Set.of())).as(changed).hasSize(1);
        String a = "{\"kind\":\"SCALAR\",\"value\":\"a\"}", b = a.replace("\"a\"", "\"b\"");
        String x = a.replace("\"a\"", "\"x\""), y = a.replace("\"a\"", "\"y\"");
        var map = typedMap(a + "," + x + "," + b + "," + y);
        assertThat(journalPaths(map, typedMap(b + "," + y + "," + a + "," + x), null, Set.of())).isEmpty();
        assertThat(journalPaths(map, typedMap(a + "," + y + "," + b + "," + x), null, Set.of())).hasSize(1);
        var list = typedRecord("A", "[1,2]", "null");
        assertThat(journalPaths(list, list.replace("[1,2]", "[2,1]"), null, SET_RULES)).hasSize(1);
    }

    @Test void selectionDiagnosticsInJournalsAreNotCompared() throws IOException {
        var reference = "[" + entry(1, "V002Session$DecisionSnapshot", "{\"entry\":{\"a\":1},\"reason\":\"R\"}") + "]";
        var replay = reference.replace("{\"a\":1}", "null");
        assertThat(journalPaths(reference, replay, "11:10", Set.of())).isEmpty();
        assertThat(journalPaths(reference, replay.replace("\"R\"", "\"S\""), "11:10", Set.of())).hasSize(1);
    }

    @Test void journalsCompareRecordByRecordWithinEachType() throws IOException {
        var a = Files.writeString(temp.resolve("a.json"),
                "[{\"ordinal\":1,\"inputType\":\"x.A\",\"input\":1},{\"ordinal\":2,\"inputType\":\"x.B\",\"input\":2}]");
        var moved = Files.writeString(temp.resolve("b.json"),
                "[{\"ordinal\":5,\"inputType\":\"x.A\",\"input\":1},{\"ordinal\":9,\"inputType\":\"x.B\",\"input\":2}]");
        var changed = Files.writeString(temp.resolve("c.json"),
                "[{\"ordinal\":1,\"inputType\":\"x.A\",\"input\":3},{\"ordinal\":2,\"inputType\":\"x.B\",\"input\":2},"
                        + "{\"ordinal\":3,\"inputType\":\"x.B\",\"input\":2}]");
        var none = new ExpAQ1Compare.Identity(null, null, null);
        var same = new ExpAQ1Compare(C, none, none, Set.of());
        same.journals(a, moved);
        assertThat(same.matches()).isTrue();
        var different = new ExpAQ1Compare(C, none, none, Set.of());
        different.journals(a, changed);
        assertThat(different.differences()).extracting(ExpAQ1Compare.Difference::path)
                .containsExactlyInAnyOrder("journal:A", "journal:B.count");
    }
}
