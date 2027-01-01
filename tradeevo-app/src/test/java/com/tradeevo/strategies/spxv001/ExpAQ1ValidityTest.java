package com.tradeevo.strategies.spxv001;

import static org.assertj.core.api.Assertions.assertThat;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.function.BiConsumer;
import java.util.function.Consumer;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.tradeevo.strategies.spxv002.ExitArm;
import com.tradeevo.strategies.spxv002.ExpAQ1TypedFixtures;
import org.junit.jupiter.api.DynamicTest;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.TestFactory;
import org.junit.jupiter.api.io.TempDir;

import static com.tradeevo.strategies.spxv001.ExpAQ1Records.*;
import static com.tradeevo.strategies.spxv001.ExpAQ1Register.Comparison.*;

/** Invalid evidence never passes, whether a comparison judges differences or only records them. */
class ExpAQ1ValidityTest {
    @TempDir Path temp;
    private static final String ORIGINAL = "a".repeat(40), PRODUCED = "b".repeat(40);
    private static final ExpAQ1Compare.Identity NONE = new ExpAQ1Compare.Identity(null, null, null);
    private static final String SNAPSHOT = "V002Session$DecisionSnapshot", IDENTITY = "V002Session$DecisionIdentity";
    private int directory;

    // The G7 decision for one affected session, through the launcher's own checker.

    private static ObjectNode strikes(String members) {
        return record(1, "SourceEnvelope$Captured", "{\"original\":{\"strikes\":[" + members + "]}}");
    }

    private static ObjectNode typedMap(String... keys) {
        var out = record(1, "A", "{}");
        var children = new StringBuilder();
        for (var key : keys)
            children.append(children.isEmpty() ? "" : ",").append("{\"kind\":\"SCALAR\",\"type\":\"java.lang.String\","
                    + "\"value\":\"" + key + "\"},{\"kind\":\"SCALAR\",\"type\":\"java.math.BigDecimal\",\"value\":\"1\"}");
        out.set("typedEvidence", json("{\"kind\":\"MAP\",\"children\":[" + children + "]}"));
        // The input repeats the typed copy: an object, or the pairs themselves where the keys collide.
        boolean repeated = java.util.Arrays.stream(keys).distinct().count() < keys.length;
        var entries = java.util.Arrays.stream(keys)
                .map(k -> repeated ? "{\"key\":\"" + k + "\",\"value\":1}" : "\"" + k + "\":1")
                .collect(java.util.stream.Collectors.joining(","));
        out.set("input", json(repeated ? "[" + entries + "]" : "{" + entries + "}"));
        return out;
    }

    private static ObjectNode lifecycle(long ordinal) {
        // A position that may name a record of any kind.
        return record(1, "V002Session$AdvanceEvidence", "{\"lastJournalOrdinal\":" + ordinal + "}");
    }

    private Side side(String source, List<ObjectNode> records) throws IOException {
        var out = new Side(temp.resolve("s" + directory++), source);
        // The record the session's final accounting names comes last, so the case's positions are unmoved.
        var all = new ArrayList<>(records);
        long own = 4 + records.size() + 1;
        all.add(record(1, "V002Session$LifecycleIdentity", "{\"journalOrdinal\":" + own + "}"));
        out.finalAccounting(own);
        out.journal(after(false, all.toArray(ObjectNode[]::new)));
        out.decision("10:30").put("journalOrdinal", 5);
        out.decision("10:35").put("journalOrdinal", 6);
        return out;
    }

    /** Two decision snapshots at journal ordinals 5 and 6, then whatever the case adds. */
    private static List<ObjectNode> base(ObjectNode... more) {
        var out = new ArrayList<ObjectNode>();
        for (var nominal : List.of("10:30", "10:35"))
            out.add(record(1, SNAPSHOT, "{\"nominal\":\"" + nominal + "\",\"cutoff\":\"c\",\"entry\":null}"));
        out.addAll(List.of(more));
        return out;
    }

    /** The paths that decide the unit; empty is a G7 pass. */
    private List<String> g7(Side original, Side produced) throws Exception {
        var root = temp.resolve("e" + directory++);
        var arm = ExitArm.A1_NO_R2;
        var originals = Files.createDirectories(root.resolve("originals"));
        move(original, originals.resolve(arm.name()));
        var reference = side("c".repeat(40), base());
        reference.write();
        var records = produced.write();
        var evidence = new ExpAQ1.Evidence(reference.root, originals, Map.of());
        var unit = new ExpAQ1Plan.Unit(ExpAQ1Plan.Stage.G7, arm, DATE);
        var type = Class.forName("com.tradeevo.strategies.spxv001.ExpAQ1$Checker");
        var constructor = type.getDeclaredConstructor(ExpAQ1.Evidence.class, ExpAQ1Plan.Stage.class, List.class,
                Map.class);
        constructor.setAccessible(true);
        var checker = constructor.newInstance(evidence, ExpAQ1Plan.Stage.G7, List.of(unit), Map.of());
        var check = type.getDeclaredMethod("check", ExpAQ1Plan.Unit.class, ExpAQ1Evidence.Records.class, Path.class,
                Path.class);
        check.setAccessible(true);
        var outcome = check.invoke(checker, unit, records, root.resolve("explanation.jsonl"), root);
        var accessor = outcome.getClass().getDeclaredMethod("differences");
        accessor.setAccessible(true);
        var out = new ArrayList<String>();
        for (var difference : (List<?>) accessor.invoke(outcome)) out.add(((ExpAQ1Compare.Difference) difference).path());
        return out;
    }

    private void move(Side side, Path to) throws IOException {
        side.write();
        // Copied, not renamed: Windows refuses to rename a directory while a scanner holds a new file inside it.
        try (var files = Files.walk(side.root)) {
            for (var file : files.toList()) {
                var target = to.resolve(side.root.relativize(file));
                if (Files.isDirectory(file)) Files.createDirectories(target);
                else Files.copy(file, target);
            }
        }
    }

    private record Case(String name, List<ObjectNode> original, List<ObjectNode> produced, Consumer<Side> change,
                        String path) {}

    private static Case rows(String name, Consumer<Side> change, String path) {
        return new Case(name, base(), base(), change, path);
    }

    private static Case journal(String name, ObjectNode original, ObjectNode produced, String path) {
        return new Case(name, original == null ? base() : base(original), produced == null ? base() : base(produced),
                side -> {}, path);
    }

    @TestFactory List<DynamicTest> invalidEvidenceStopsAnAffectedSession() {
        var inconsistent = strikes("5,10");
        inconsistent.set("typedEvidence", typed(json("{\"original\":{\"strikes\":[5,11]}}")));
        var cases = List.of(
                rows("session journal count", s -> s.session.withObject("/result").put("journalRecords", 999),
                        "session.result.journalRecords"),
                rows("result journal count", s -> s.result.put("journalRecords", 999), "result.journalRecords"),
                rows("count that is not a number", s -> s.result.put("journalRecords", "x"), "result.journalRecords"),
                rows("count that is absent", s -> s.result.remove("journalRecords"), "result.journalRecords"),
                rows("row position naming another record",
                        s -> ((ObjectNode) s.decisions.get(0)).put("journalOrdinal", 4), "decision.journalOrdinal"),
                rows("row position that is text", s -> ((ObjectNode) s.decisions.get(0)).put("journalOrdinal", "5"),
                        "decision.journalOrdinal"),
                rows("lifecycle position naming another record",
                        s -> s.finalAccounting(1),
                        "session.finalAccounting.lifecycleOrdinal"),
                rows("foreign identifier", s -> s.result.withObject("/binding").put("runId",
                        "00000000-0000-0000-0000-000000000000"), "result.binding.runId"),
                rows("foreign identifier in a decision row no record pairs with",
                        s -> s.decision("10:40").put("journalOrdinal", 6).put("runId", "other"),
                        "decision.runId"),
                rows("no decision rows on one side", s -> s.decisions.removeAll(), "decision"),
                rows("a document field that is absent", s -> s.preparation.remove("provenance"),
                        "preparation.provenance"),
                rows("an object replaced by a scalar", s -> s.preparation.put("provenance", "p"),
                        "preparation.provenance"),
                journal("duplicate set member", strikes("5,10"), strikes("5,5"),
                        "journal:SourceEnvelope$Captured.input.original.strikes[]"),
                journal("duplicate set member in a set of another size", strikes("5,10"), strikes("5,5,10"),
                        "journal:SourceEnvelope$Captured.input.original.strikes[]"),
                journal("duplicate set member in an unpaired record", null, strikes("5,5"),
                        "journal:SourceEnvelope$Captured.input.original.strikes[]"),
                journal("set member that is not a number", strikes("5,10"), strikes("5,\"10\""),
                        "journal:SourceEnvelope$Captured.input.original.strikes[]"),
                journal("repeated map key", typedMap("a", "b"), typedMap("a", "a"), "journal:A.input.#map"),
                journal("typed copy that disagrees", strikes("5,10"), inconsistent,
                        "journal:SourceEnvelope$Captured.typedEvidence"),
                journal("position naming no record", lifecycle(5), lifecycle(999),
                        "journal:V002Session$AdvanceEvidence.input.lastJournalOrdinal"));
        return cases.stream().map(c -> DynamicTest.dynamicTest(c.name(), () -> {
            var produced = side(PRODUCED, c.produced());
            c.change().accept(produced);
            assertThat(g7(side(ORIGINAL, c.original()), produced)).contains(c.path());
        })).toList();
    }

    @Test void validBehaviouralDifferencesPassAnAffectedSession() throws Exception {
        // Another value, another number of records of a type, another interleaving, a position whose record has no pair.
        var original = base(strikes("5,10"), record(1, "B", "{\"v\":1}"), lifecycle(5));
        var produced = base(record(1, SNAPSHOT, "{\"nominal\":\"10:40\",\"cutoff\":\"c\",\"entry\":null}"),
                record(1, "B", "{\"v\":2}"), strikes("5,15"), strikes("20"), lifecycle(10));
        var side = side(PRODUCED, produced);
        side.preparation.withObject("/provenance").put("modeledBarArrivalRows", 9);
        side.decision("10:40").put("journalOrdinal", 7);
        assertThat(g7(side(ORIGINAL, original), side)).isEmpty();
    }

    // The entry-selection block, at each of its three locations, from the production records.

    private static ObjectNode stored(Object input) {
        var out = record(1, "A", "{}");
        out.setAll(ExpAQ1TypedFixtures.stored(input));
        return out;
    }

    private static ObjectNode snapshotRecord(boolean block) {
        return stored(ExpAQ1TypedFixtures.snapshot("10:30", block ? ExpAQ1TypedFixtures.entry() : null));
    }

    private static ObjectNode identityRecord(boolean block) {
        return stored(ExpAQ1TypedFixtures.identity(
                ExpAQ1TypedFixtures.snapshot("10:30", block ? ExpAQ1TypedFixtures.entry() : null)));
    }

    private List<ExpAQ1Compare.Difference> journals(ExpAQ1Register.Comparison kind, String a, String b)
            throws IOException {
        var x = Files.writeString(temp.resolve("x" + directory++ + ".json"), a);
        var y = Files.writeString(temp.resolve("y" + directory++ + ".json"), b);
        var compare = new ExpAQ1Compare(kind, NONE, NONE);
        compare.journals(x, y, "11:10");
        return compare.differences().stream()
                .filter(d -> !d.path().startsWith("journal:V002Session$ExperimentIdentity")).toList();
    }

    private static JsonNode at(JsonNode node, String path) {
        for (var step : path.split("/")) node = step.matches("\\d+") ? node.get(Integer.parseInt(step)) : node.get(step);
        return node;
    }

    private static ObjectNode object(JsonNode node, String path) { return (ObjectNode) at(node, path); }

    /** The same change in the input and, where it can be expressed, in the typed copy. */
    private static JsonNode typedAt(JsonNode typed, String path) {
        for (var step : path.split("/")) {
            if (step.matches("\\d+")) typed = typed.get("children").get(Integer.parseInt(step));
            else {
                var fields = typed.get("fields");
                int index = 0;
                while (!fields.get(index).asText().equals(step)) index++;
                typed = typed.get("children").get(index);
            }
        }
        return typed;
    }

    private static final String TRACE = "sides/0/contractTrace";

    private record Mutation(String name, BiConsumer<ObjectNode, ObjectNode> change) {}

    /** Each receives the input block and its typed copy. */
    private static List<Mutation> blockMutations() {
        return List.of(
                new Mutation("a conflicting selected value in the typed copy only",
                        (input, typed) -> ((ObjectNode) typedAt(typed, "selected/buffer")).put("value", "9.0")),
                new Mutation("a conflicting selected value in the input only",
                        (input, typed) -> object(input, "selected").put("buffer", 9.0)),
                new Mutation("an unknown nested field",
                        (input, typed) -> object(input, TRACE).put("surprise", 1)),
                new Mutation("an unknown nested field in both copies", (input, typed) -> {
                    object(input, TRACE).put("surprise", 1);
                    var trace = (ObjectNode) typedAt(typed, TRACE);
                    ((ArrayNode) trace.get("fields")).add("surprise");
                    ((ArrayNode) trace.get("children")).addObject().put("kind", "NULL");
                }),
                new Mutation("a required nested field that is absent",
                        (input, typed) -> object(input, "selected").remove("state")),
                new Mutation("an unknown field in a global step",
                        (input, typed) -> object(input, "globalSteps/0").put("surprise", 1)),
                new Mutation("a wrongly typed value in both copies", (input, typed) -> {
                    object(input, "globalSteps/0").put("step", "two");
                    ((ObjectNode) typedAt(typed, "globalSteps/0/step")).put("type", "java.lang.String")
                            .put("value", "two");
                }),
                new Mutation("sides that are not an array",
                        (input, typed) -> input.put("sides", "none")),
                new Mutation("a repeated strike", (input, typed) -> {
                    var strikes = (ArrayNode) at(input, TRACE + "/listing/selected/strikes");
                    strikes.set(1, strikes.get(0));
                    var copy = (ArrayNode) typedAt(typed, TRACE + "/listing/selected/strikes").get("children");
                    copy.set(1, copy.get(0).deepCopy());
                }),
                new Mutation("an unknown field", (input, typed) -> input.put("surprise", 1)));
    }

    /** The record with one change applied to its block, at whichever of the two journal locations. */
    private static ObjectNode mutated(boolean identity, BiConsumer<ObjectNode, ObjectNode> change) {
        var record = identity ? identityRecord(true) : snapshotRecord(true);
        var input = identity ? object(record, "input/snapshot/entry") : object(record, "input/entry");
        var typed = (ObjectNode) typedAt(record.get("typedEvidence"), identity ? "snapshot/entry" : "entry");
        change.accept(input, typed);
        return record;
    }

    @Test void theProductionBlockIsOmittedCleanlyAtBothJournalLocations() throws IOException {
        assertThat(journals(C, after(false, snapshotRecord(true), identityRecord(true)),
                after(true, snapshotRecord(false), identityRecord(false)))).isEmpty();
    }

    @TestFactory List<DynamicTest> aDefectiveJournalBlockIsNeverOmitted() {
        var out = new ArrayList<DynamicTest>();
        for (boolean identity : new boolean[] {false, true})
            for (var mutation : blockMutations())
                out.add(DynamicTest.dynamicTest((identity ? "DecisionIdentity: " : "DecisionSnapshot: ")
                        + mutation.name(), () -> {
                    var found = journals(C, after(false, mutated(identity, mutation.change())),
                            after(true, identity ? identityRecord(false) : snapshotRecord(false)));
                    assertThat(found).extracting(ExpAQ1Compare.Difference::path)
                            .anyMatch(p -> p.startsWith("journal:" + (identity ? IDENTITY : SNAPSHOT)));
                }));
        return out;
    }

    private static ObjectNode decisionRow(JsonNode block) {
        var reference = ExpAQ1TypedFixtures.rowBlock();
        var out = ExpAQ1Compare.JSON.createObjectNode().put("lifecycleState", "SEEK").putNull("exit")
                .put("reason", "ENTER_PCS");
        out.set("storedEntry", reference.get("selected").deepCopy());
        out.set("entry", block);
        return out;
    }

    private static List<String> rowPaths(ExpAQ1Register.Comparison kind, JsonNode a, JsonNode b) {
        return new ExpAQ1Compare(kind, NONE, NONE).record("test", "decision", a, b).differences().stream()
                .map(ExpAQ1Compare.Difference::path).toList();
    }

    private static List<Mutation> rowMutations() {
        return List.of(
                new Mutation("an unknown nested field", (block, none) -> object(block, TRACE).put("surprise", 1)),
                new Mutation("an unknown field of a selection",
                        (block, none) -> object(block, "selected").put("surprise", 1)),
                new Mutation("a required nested field that is absent",
                        (block, none) -> object(block, TRACE + "/listing").remove("disposition")),
                new Mutation("a wrongly typed value", (block, none) -> object(block, "globalSteps/0").put("step", "2")),
                new Mutation("a derived step that contradicts its side",
                        (block, none) -> object(block, "sides/0/steps/0").put("status", "FAIL")),
                new Mutation("a derived side step that contradicts its side",
                        (block, none) -> object(block, "sideSteps/BULL_PUT/0").put("status", "FAIL")),
                new Mutation("a repeated strike", (block, none) -> {
                    var strikes = (ArrayNode) at(block, TRACE + "/listing/selected/strikes");
                    strikes.set(1, strikes.get(0));
                }),
                new Mutation("a strike that is text",
                        (block, none) -> ((ArrayNode) at(block, TRACE + "/listing/selected/strikes")).set(0,
                                ExpAQ1Compare.JSON.getNodeFactory().textNode("5985"))));
    }

    @TestFactory List<DynamicTest> aDefectiveRowBlockIsNeverOmitted() {
        var written = ExpAQ1Compare.JSON.getNodeFactory().nullNode();
        return rowMutations().stream().map(mutation -> DynamicTest.dynamicTest("decision.entry: " + mutation.name(), () -> {
            var block = ExpAQ1TypedFixtures.rowBlock();
            mutation.change().accept(block, null);
            assertThat(rowPaths(C, decisionRow(block), decisionRow(written))).anyMatch(p -> p.startsWith("decision.entry"));
        })).toList();
    }

    @Test void theProductionRowBlockIsOmittedCleanly() {
        var written = ExpAQ1Compare.JSON.getNodeFactory().nullNode();
        assertThat(rowPaths(C, decisionRow(ExpAQ1TypedFixtures.rowBlock()), decisionRow(written))).isEmpty();
    }

    // J-SET-11 to J-SET-14 on real records: order alone, in the comparisons that have both blocks.

    private static ObjectNode strikeRecord(ObjectNode record, String block, String listing,
            BiConsumer<ArrayNode, ArrayNode> change) {
        var out = record.deepCopy();
        var path = block + "/" + TRACE + "/listing/" + listing + "/strikes";
        change.accept((ArrayNode) at(out.get("input"), path), (ArrayNode) typedAt(out.get("typedEvidence"), path)
                .get("children"));
        return out;
    }

    @TestFactory List<DynamicTest> decisionStrikeMembersAreExactAndValid() {
        var out = new ArrayList<DynamicTest>();
        for (boolean identity : new boolean[] {false, true})
            for (var listing : List.of("selected", "assessments/0/listing")) {
                var type = identity ? IDENTITY : SNAPSHOT;
                var block = identity ? "snapshot/entry" : "entry";
                var path = "journal:" + type + ".input." + block.replace('/', '.') + ".sides[].contractTrace.listing."
                        + listing.replace("assessments/0/listing", "assessments[].listing") + ".strikes[]";
                out.add(DynamicTest.dynamicTest(path, () -> {
                    var record = identity ? identityRecord(true) : snapshotRecord(true);
                    var reference = after(false, record);
                    var changed = strikeRecord(record, block, listing, (input, typed) -> {
                        input.set(1, input.numberNode(new java.math.BigDecimal("5991")));
                        ((ObjectNode) typed.get(1)).put("value", "5991");
                    });
                    var repeated = strikeRecord(record, block, listing, (input, typed) -> {
                        input.set(1, input.get(0));
                        typed.set(1, typed.get(0).deepCopy());
                    });
                    var text = strikeRecord(record, block, listing,
                            (input, typed) -> input.set(1, input.textNode("x")));
                    assertThat(journals(D, reference, after(false, changed))).extracting(ExpAQ1Compare.Difference::path)
                            .containsOnly(path);
                    assertThat(journals(D, reference, after(false, repeated)))
                            .anyMatch(d -> d.path().equals(path) && d.actual().contains("repeated set member"));
                    assertThat(journals(D, reference, after(false, text)))
                            .anyMatch(d -> d.path().equals(path) && d.actual().contains("not a number"));
                }));
            }
        return out;
    }

    private static ObjectNode reordered(ObjectNode record, String block, String listing) {
        var out = record.deepCopy();
        var path = block + "/" + TRACE + "/listing/" + listing + "/strikes";
        var input = (ArrayNode) at(out.get("input"), path);
        var first = input.remove(0);
        input.add(first);
        var copy = (ArrayNode) typedAt(out.get("typedEvidence"), path).get("children");
        var moved = copy.remove(0);
        copy.add(moved);
        assertThat(out.get("input")).isNotEqualTo(record.get("input"));
        return out;
    }

    @TestFactory List<DynamicTest> decisionStrikeOrderIsSetAsideOnlyByComparisonD() {
        var out = new ArrayList<DynamicTest>();
        for (boolean identity : new boolean[] {false, true})
            for (var listing : List.of("selected", "assessments/0/listing")) {
                var type = identity ? IDENTITY : SNAPSHOT;
                var block = identity ? "snapshot/entry" : "entry";
                var path = "journal:" + type + ".input." + block.replace('/', '.') + ".sides[].contractTrace.listing."
                        + listing.replace("assessments/0/listing", "assessments[].listing") + ".strikes[]";
                out.add(DynamicTest.dynamicTest(path, () -> {
                    var record = identity ? identityRecord(true) : snapshotRecord(true);
                    var other = reordered(record, block, listing);
                    var reference = after(false, record);
                    assertThat(journals(D, reference, after(false, other))).isEmpty();
                    // Comparison C against a written block compares it field by field, in order.
                    assertThat(journals(C, reference, after(true, other))).extracting(ExpAQ1Compare.Difference::path)
                            .containsOnly(path);
                    // Against a written null the block is validated and omitted; its order is not judged at all.
                    assertThat(journals(C, after(false, other),
                            after(true, identity ? identityRecord(false) : snapshotRecord(false)))).isEmpty();
                }));
            }
        return out;
    }
}
