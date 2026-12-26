package com.tradeevo.strategies.spxv001;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.Set;
import java.util.UUID;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.tradeevo.strategies.spxv002.ExpAQ1TypedFixtures;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import static com.tradeevo.strategies.spxv001.ExpAQ1Records.*;
import static com.tradeevo.strategies.spxv001.ExpAQ1Register.Comparison.*;

/** The comparison contract of the frozen parent protocol and supplement C1, finding by finding. */
class ExpAQ1ContractTest {
    @TempDir Path temp;
    private static final ExpAQ1Compare.Identity NONE = new ExpAQ1Compare.Identity(null, null, null);
    private static final String A = "a".repeat(40), B_SOURCE = "b".repeat(40);

    private static ExpAQ1Compare compare(ExpAQ1Register.Comparison kind) {
        return new ExpAQ1Compare(kind, NONE, NONE);
    }

    private static List<String> rows(ExpAQ1Register.Comparison kind, String root, String a, String b) {
        return paths(compare(kind).record("test", root, json(a), json(b)));
    }

    private static List<String> paths(ExpAQ1Compare compare) {
        return compare.differences().stream().map(ExpAQ1Compare.Difference::path).toList();
    }

    private ExpAQ1Compare journalCompare(ExpAQ1Register.Comparison kind, String a, String b, String entry)
            throws IOException {
        var x = Files.writeString(temp.resolve("x.json"), a);
        var y = Files.writeString(temp.resolve("y.json"), b);
        var compare = compare(kind);
        compare.journals(x, y, entry);
        return compare;
    }

    private List<String> journals(ExpAQ1Register.Comparison kind, String a, String b) throws IOException {
        return paths(journalCompare(kind, a, b, null));
    }

    // Register and numbers.

    @Test void theRegisterHoldsSixteenSetPathsOneWithdrawnRuleAndNoWildcard() {
        var rules = ExpAQ1Register.RULES;
        assertThat(rules).allSatisfy(rule -> {
            assertThat(rule.path()).doesNotContain("*").doesNotEndWith(".");
            assertThat(List.of(rule.reason(), rule.authority(), rule.validation(), rule.behaviorRelevance()))
                    .allSatisfy(text -> assertThat(text).isNotBlank());
        });
        assertThat(rules).extracting(ExpAQ1Register.Rule::id).doesNotHaveDuplicates();
        assertThat(rules).extracting(ExpAQ1Register.Rule::path).filteredOn(p -> !p.equals(
                "journal:V002Session$WindowAttempt")).doesNotHaveDuplicates();
        var sets = rules.stream().filter(r -> r.method() == ExpAQ1Register.Method.UNORDERED).toList();
        assertThat(sets).hasSize(16);
        assertThat(sets).filteredOn(r -> r.comparisons().equals(Set.of(D))).hasSize(4);
        assertThat(sets).filteredOn(r -> r.comparisons().equals(Set.of(C, D))).hasSize(10);
        assertThat(rules).filteredOn(r -> r.status() == ExpAQ1Register.Status.WITHDRAWN)
                .extracting(ExpAQ1Register.Rule::id).containsExactly("R-ENTRY-MATCH-ADVANCE");
        assertThat(rules).hasSize(80);
    }

    @Test void numbersCompareByExactValueWithNoTolerance() {
        assertThat(rows(C, "session", "{\"gross\":1.50,\"n\":7.2E+3}", "{\"gross\":1.5,\"n\":7200}")).isEmpty();
        assertThat(rows(C, "session", "{\"gross\":570.769509261155961}", "{\"gross\":570.769509261155962}")).hasSize(1);
        assertThat(rows(C, "decision", "{\"exit\":{\"cushion\":2.5}}", "{\"exit\":{\"cushion\":2.5000000000000004}}"))
                .hasSize(1);
        assertThat(rows(C, "session", "{\"a\":1}", "{\"a\":\"1\"}")).hasSize(1);
        assertThat(rows(C, "session", "{\"a\":true}", "{}")).hasSize(1);
    }

    @Test void aNonFiniteNumberEqualsOnlyItsOwnRecordedText() {
        var live = ExpAQ1Compare.JSON.createObjectNode().put("v", Double.NaN);
        var compare = compare(C);
        assertThat(compare.record("x", "preparation", json("{\"v\":\"NaN\"}"), live).differences()).isEmpty();
        assertThat(compare.digest("preparation", live, NONE))
                .isEqualTo(compare.digest("preparation", json("{\"v\":\"NaN\"}"), NONE));
        for (var other : List.of("{\"v\":\"Infinity\"}", "{\"v\":0}", "{\"v\":null}"))
            assertThat(compare(C).record("x", "preparation", json(other), live).differences()).as(other).hasSize(1);
    }

    // C01.

    private static String at(String path, String value) {
        var steps = path.split("\\.");
        var out = "\"" + value + "\"";
        for (int i = steps.length - 1; i > 0; i--) out = "{\"" + steps[i] + "\":" + out + "}";
        return out;
    }

    @Test void c01IdentifiersMapOnlyOnListedFields() {
        var x = new ExpAQ1Compare.Identity(UUID.randomUUID().toString(), UUID.randomUUID().toString(), A);
        var y = new ExpAQ1Compare.Identity(UUID.randomUUID().toString(), UUID.randomUUID().toString(), B_SOURCE);
        ExpAQ1Register.IDENTIFIERS.forEach((path, role) -> {
            if (path.startsWith("journal:")) return;
            var root = path.substring(0, path.indexOf('.'));
            assertThat(paths(new ExpAQ1Compare(C, x, y).record("t", root, json(at(path, x.of(role))),
                    json(at(path, y.of(role)))))).as(path).isEmpty();
            // The other run's value, the run's own value of another role and a changed value are all refused.
            for (var wrong : new String[] {x.of(role), "other", y.of(role) + "#1"})
                assertThat(paths(new ExpAQ1Compare(C, x, y).record("t", root, json(at(path, x.of(role))),
                        json(at(path, wrong))))).as(path + " " + wrong).containsExactly(path);
        });
        // The same values in any other field, or inside longer text, are ordinary text.
        for (var field : List.of("note", "result.binding.other", "runId2")) {
            var path = "session." + field;
            assertThat(paths(new ExpAQ1Compare(C, x, y).record("t", "session", json(at(path, x.runId())),
                    json(at(path, y.runId()))))).containsExactly(path);
        }
        assertThat(paths(new ExpAQ1Compare(C, x, y).record("t", "session", json("{\"s\":\"run " + x.runId() + "\"}"),
                json("{\"s\":\"run " + y.runId() + "\"}")))).containsExactly("session.s");
        assertThat(paths(new ExpAQ1Compare(C, x, y).record("t", "session", json("{\"runId\":null}"),
                json("{\"runId\":null}")))).containsExactly("session.runId");
        assertThat(paths(new ExpAQ1Compare(C, x, y).record("t", "session", json("{\"runId\":\"" + x.runId() + "\"}"),
                json("{}")))).containsExactly("session.runId");
    }

    @Test void c01AmbiguousOrMalformedIdentifiersAreRefused() throws IOException {
        assertThatThrownBy(() -> new ExpAQ1Compare.Identity("same", "same", null)).hasMessageContaining("ambiguous");
        assertThatThrownBy(() -> new ExpAQ1Compare.Identity(" ", null, null)).hasMessageContaining("ambiguous");
        var side = new Side(temp.resolve("side"), "not-a-commit");
        var records = side.write();
        assertThatThrownBy(() -> records.identity(DATE)).hasMessageContaining("malformed run identifier");
    }

    @Test void c01JournalIdentifiersMapOnTheirExactFieldAndInTheTypedCopy() throws IOException {
        var x = new ExpAQ1Compare.Identity("run-x", "session-x", A);
        var y = new ExpAQ1Compare.Identity("run-y", "session-y", B_SOURCE);
        var a = journal(record(1, "HistoricalRun$Binding", "{\"runId\":\"run-x\"}"),
                record(2, "V002Session$RunIdentity", "{\"id\":\"session-x\"}"));
        var b = a.replace("run-x", "run-y").replace("session-x", "session-y");
        var first = Files.writeString(temp.resolve("a.json"), a);
        var second = Files.writeString(temp.resolve("b.json"), b);
        var same = new ExpAQ1Compare(D, x, y);
        same.journals(first, second);
        assertThat(same.differences()).isEmpty();
        var foreign = new ExpAQ1Compare(D, x, y);
        foreign.journals(first, Files.writeString(temp.resolve("c.json"), b.replace("run-y", "run-z")));
        assertThat(paths(foreign)).isNotEmpty().allMatch(p -> p.startsWith("journal:HistoricalRun$Binding"));
    }

    // C02.

    @Test void c02MissingAndExplicitNullDifferOnEverySurface() throws IOException {
        for (var root : List.of("session", "decision", "preparation", "binding", "result")) {
            assertThat(rows(D, root, "{\"a\":{\"b\":null}}", "{\"a\":{}}")).as(root).containsExactly(root + ".a.b");
            assertThat(rows(D, root, "{\"a\":null}", "{\"a\":null}")).isEmpty();
            assertThat(rows(D, root, "{}", "{}")).isEmpty();
        }
        var withNull = journal(record(1, "A", "{\"v\":null}"));
        assertThat(journals(D, withNull, journal(record(1, "A", "{}"))))
                .containsExactly("journal:A.input.v");
        var typedOnly = record(1, "A", "{\"a\":1}");
        typedOnly.set("typedEvidence", typed(json("{\"a\":1,\"v\":null}")));
        assertThat(journals(D, journal(record(1, "A", "{\"a\":1}")), journal(typedOnly)))
                .containsExactly("journal:A.typedEvidence", "journal:A.input#typed.v");
        // The entry view keeps the difference too.
        var absent = json("{\"finalAccounting\":{}}");
        var explicit = json("{\"position\":null,\"finalAccounting\":{}}");
        assertThat(ExpAQ1Evidence.entryDifferences(absent, NONE, explicit, NONE))
                .extracting(ExpAQ1Compare.Difference::path).containsExactly("entry.position");
    }

    // C05.

    @Test void c05TheExperimentRecordIsExact() throws IOException {
        var reference = after(false);
        var good = after(true);
        assertThat(journals(C, reference, good)).isEmpty();
        var metadata = "journal:V002Session$ExperimentIdentity.metadata";
        assertThat(journals(C, reference, reference)).containsExactly(metadata);
    }

    @Test void c05EveryDeviationOfTheExperimentRecordFails() throws IOException {
        var reference = after(false);
        var good = after(true);
        var metadata = "journal:V002Session$ExperimentIdentity.metadata";
        var bad = new ArrayList<String>(List.of(
                good.replace("\"EXP-V002-A-Q1\"", "\"EXP-V002-A\""),
                good.replace("A0_CONTROL", "A1_NO_R2"),
                good.replace("\"R6\"", "\"R2\""),
                good.replace("\"requirement\":\"R6\",\"visibleAt\":null", "\"requirement\":\"R6\",\"visibleAt\":\"t\""),
                good.replace("\"requirement\":\"R6\",\"visibleAt\":null,\"runtimeSequence\":null",
                        "\"requirement\":\"R6\",\"visibleAt\":null,\"runtimeSequence\":7"),
                good.replace("\"detail\":\"A0_CONTROL\"", "\"detail\":\"A0_CONTROL\",\"extra\":1"),
                good.replace("\"captureStatus\":\"UNSUPPORTED\",", ""),
                good.replace("\"fields\":[\"experiment\",\"arm\"]", "\"fields\":[\"arm\",\"experiment\"]"),
                good.replace("\"value\":\"EXP-V002-A-Q1\",\"fields\":[]",
                        "\"value\":\"EXP-V002-A-Q1\",\"fields\":[\"x\"]")));
        for (var text : bad) {
            assertThat(text).isNotEqualTo(good);
            assertThat(journals(C, reference, text)).as(text).contains(metadata);
        }
        var opening = opening(true);
        var record = opening.get(3);
        // Twice, outside its position, and in the reference.
        var twice = journal(opening.get(0), opening.get(1), opening.get(2), record, record.deepCopy().put("ordinal", 5),
                opening.get(4).put("ordinal", 6));
        assertThat(journals(C, reference, twice)).contains(metadata);
        var context = record(4, "V002Inputs$SessionContext", "{\"day\":\"d\"}");
        var late = journal(opening.get(0), opening.get(1), opening.get(2), context, record.deepCopy().put("ordinal", 5));
        assertThat(journals(C, reference, late)).contains(metadata);
        var apart = journal(opening.get(0), opening.get(1), opening.get(2), record,
                context.deepCopy().put("ordinal", 9));
        assertThat(journals(C, reference, apart)).contains(metadata);
        assertThat(journals(C, good, good)).contains(metadata);
        // The rule belongs to comparison C alone: elsewhere the record is compared like any other.
        assertThat(journals(D, good, good)).isEmpty();
        assertThat(journals(D, reference, good)).contains("journal:V002Session$ExperimentIdentity.count");
        assertThat(journals(B, reference, good)).contains("journal:V002Session$ExperimentIdentity.count");
    }

    // C06A.

    @Test void c06aIncompleteOrUnsupportedJournalsAreRefused() throws IOException {
        var one = record(1, "A", "1");
        var good = journal(one, record(2, "A", "2"));
        assertThat(journals(D, good, good)).isEmpty();
        var extra = one.deepCopy().put("surprise", 1);
        var less = one.deepCopy();
        less.remove("evidence");
        var broken = new ArrayList<String>(List.of(good.substring(0, good.length() - 1),
                good.substring(0, good.length() - 20), good + "{}", good + "]", "[" + one + ",5]", "[" + one + ",[]]",
                "{}", "", "[" + one + "," + one + "]", journal(record(2, "A", "1"), record(1, "A", "2")),
                journal(extra), journal(less), journal(one.deepCopy().put("schemaVersion", 3)),
                journal(one.deepCopy().putNull("typedEvidence")), journal(one.deepCopy().put("inputType", " ")),
                journal(one.deepCopy().put("ordinal", "1")),
                "[" + one.toString().replace("\"input\":1", "\"input\":{\"k\":1,\"k\":1}") + "]"));
        for (var text : broken)
            assertThatThrownBy(() -> journals(D, good, text)).as(text).isInstanceOf(IOException.class);
        var doubled = Files.writeString(temp.resolve("d.json"), "{\"a\":1,\"a\":1}");
        assertThatThrownBy(() -> ExpAQ1Compare.read(doubled)).isInstanceOf(IOException.class);
        assertThatThrownBy(() -> ExpAQ1Compare.read("{} {}")).isInstanceOf(IOException.class);
    }

    // C06B.

    /** A record holding the given set at a register path, one element deep in every array on the way. */
    private static String setRecord(String path, String members) {
        var steps = path.substring(path.indexOf(".input.") + 7).split("\\.");
        String value = "[" + members + "]";
        for (int i = steps.length - 1; i >= 0; i--) {
            var name = steps[i].replace("[]", "");
            var inner = i < steps.length - 1 && steps[i].endsWith("[]") ? "[" + value + "]" : value;
            value = "{\"" + name + "\":" + inner + "}";
        }
        return journal(record(1, path.substring("journal:".length(), path.indexOf(".input.")), value));
    }

    @Test void c06bSetsAllowOrderOnly() throws IOException {
        for (var rule : ExpAQ1Register.RULES) {
            if (rule.method() != ExpAQ1Register.Method.UNORDERED || !rule.path().startsWith("journal:")) continue;
            // The four paths inside the entry block are exercised on production records in ExpAQ1ValidityTest.
            if (rule.comparisons().equals(Set.of(D))) continue;
            var reference = setRecord(rule.path(), "5,10");
            for (var kind : ExpAQ1Register.Comparison.values()) {
                boolean approved = rule.comparisons().contains(kind);
                // C sets the whole entry block aside only when the replay writes null; a written block is compared.
                var found = journals(kind, reference, setRecord(rule.path(), "10,5"));
                if (kind == C) found = found.stream()
                        .filter(p -> !p.startsWith("journal:V002Session$ExperimentIdentity")).toList();
                assertThat(found.isEmpty()).as(rule.id() + " " + kind + " " + found).isEqualTo(approved);
                if (!approved) continue;
                for (var wrong : List.of("5,11", "5", "5,10,11", "5,5", "10,10,5", "\"5\",10", "[5],10", "null,10"))
                    assertThat(journals(kind, reference, setRecord(rule.path(), wrong))).as(rule.id() + " " + wrong)
                            .anyMatch(p -> !p.contains("ExperimentIdentity"));
                assertThat(journals(kind, setRecord(rule.path(), "5,5"), setRecord(rule.path(), "5,5"))).isNotEmpty();
            }
        }
    }

    @Test void c06bATypedCopyMustHoldTheSameMembers() throws IOException {
        var path = "journal:SourceEnvelope$Captured.input.original.strikes[]";
        var record = json(setRecord(path, "5,10")).get(0);
        var disagreeing = (ObjectNode) record.deepCopy();
        disagreeing.set("typedEvidence", typed(json("{\"original\":{\"strikes\":[5,11]}}")));
        var text = "[" + disagreeing + "]";
        assertThat(journals(D, text, text)).contains("journal:SourceEnvelope$Captured.input.original.strikes[]");
    }

    @Test void c06bTheTwoDecisionPathsOfTheParentStayExact() {
        for (var listing : List.of("/sides/0/contractTrace/listing/selected",
                "/sides/0/contractTrace/listing/assessments/0/listing")) {
            var block = ExpAQ1TypedFixtures.rowBlock();
            var a = row(block);
            assertThat(rows(B, "decision", a, row(strikes(block, listing, "5990", "5985")))).isEmpty();
            assertThat(rows(B, "decision", a, row(strikes(block, listing, "5985", "5991"))))
                    .containsExactly("decision.entry" + (listing.endsWith("selected")
                            ? ".sides[].contractTrace.listing.selected.strikes[]"
                            : ".sides[].contractTrace.listing.assessments[].listing.strikes[]"));
            assertThat(rows(B, "decision", a, row(strikes(block, listing, "5985", "5985")))).isNotEmpty();
            var scalar = block.deepCopy();
            ((ObjectNode) scalar.at(listing)).put("strikes", 7);
            assertThat(rows(B, "decision", a, row(scalar))).isNotEmpty();
        }
        assertThat(rows(B, "decision", "{\"sides\":{\"strikes\":[5,10]}}", "{\"sides\":{\"strikes\":[10,5]}}"))
                .hasSize(2);
        assertThat(rows(B, "session", "{\"entry\":{\"strikes\":[5,10]}}", "{\"entry\":{\"strikes\":[10,5]}}"))
                .hasSize(2);
    }

    private static String row(JsonNode block) {
        return "{\"entry\":" + block + "}";
    }

    private static ObjectNode strikes(ObjectNode block, String listing, String first, String second) {
        var out = block.deepCopy();
        ((ObjectNode) out.at(listing)).putArray("strikes").add(new java.math.BigDecimal(first))
                .add(new java.math.BigDecimal(second));
        return out;
    }

    // C06C, C06E, C06F.

    private static String maps(String entries) {
        var record = record(1, "A", "{}");
        record.set("structuredMaps", json("[{\"path\":\"input.m\",\"entries\":[" + entries + "]}]"));
        return journal(record);
    }

    private static String typedMap(String children) {
        var record = record(1, "A", "{}");
        record.set("typedEvidence", json("{\"kind\":\"MAP\",\"children\":[" + children + "]}"));
        // The input repeats the typed copy: an object, or the pairs themselves where the keys collide.
        var pairs = record.get("typedEvidence").get("children");
        var object = ExpAQ1Compare.JSON.createObjectNode();
        var entries = ExpAQ1Compare.JSON.createArrayNode();
        boolean repeated = false;
        for (int i = 0; i < pairs.size(); i += 2) {
            String key = pairs.get(i).get("value").asText(), value = pairs.get(i + 1).get("value").asText();
            repeated |= object.has(key);
            object.put(key, value);
            entries.addObject().put("key", key).put("value", value);
        }
        record.set("input", repeated ? entries : object);
        return journal(record);
    }

    @Test void c06cMapsCompareCompleteKeysAndValues() throws IOException {
        String one = "{\"key\":\"a\",\"value\":1}", two = "{\"key\":\"b\",\"value\":2}";
        var reference = maps(one + "," + two);
        assertThat(journals(D, reference, maps(two + "," + one))).isEmpty();
        for (var changed : List.of(maps(one), maps(one + "," + two.replace("2}", "3}")), maps(one + "," + one),
                maps(one + "," + two + "," + two)))
            assertThat(journals(D, reference, changed)).as(changed).isNotEmpty();
        assertThat(journals(D, maps(one + "," + one), maps(one + "," + one))).isNotEmpty();
        String a = "{\"kind\":\"SCALAR\",\"type\":\"java.lang.String\",\"value\":\"a\"}", b = a.replace("\"a\"", "\"b\""),
                x = a.replace("\"a\"", "\"x\""), y = a.replace("\"a\"", "\"y\"");
        var map = typedMap(a + "," + x + "," + b + "," + y);
        assertThat(journals(D, map, typedMap(b + "," + y + "," + a + "," + x))).isEmpty();
        assertThat(journals(D, map, typedMap(a + "," + y + "," + b + "," + x))).hasSize(1);
        var repeated = typedMap(a + "," + x + "," + a + "," + x);
        assertThat(journals(D, repeated, repeated)).isNotEmpty();
    }

    @Test void c06eOtherArraysStayOrdered() throws IOException {
        for (var name : List.of("orders", "fills", "decisions", "candidates", "rankings"))
            assertThat(rows(D, "session", "{\"" + name + "\":[1,2]}", "{\"" + name + "\":[2,1]}")).hasSize(2);
        var list = journal(record(1, "A", "{\"v\":[1,2]}"));
        assertThat(journals(D, list, journal(record(1, "A", "{\"v\":[2,1]}")))).containsExactly("journal:A.input.v[]");
        var x = record(1, "A", "1");
        var y = record(2, "B", "1");
        assertThat(journals(D, journal(x, y), journal(y.deepCopy().put("ordinal", 1), x.deepCopy().put("ordinal", 2))))
                .contains("journal.order");
    }

    @Test void c06fAMismatchNamesRecordFieldAndRule() throws IOException {
        var found = journalCompare(D, journal(record(1, "A", "{\"deep\":{\"v\":[1,2]}}")),
                journal(record(1, "A", "{\"deep\":{\"v\":[1,3]}}")), null).differences();
        assertThat(found).singleElement().satisfies(d -> {
            assertThat(d.location()).isEqualTo("journal record 0 / 0");
            assertThat(d.path()).isEqualTo("journal:A.input.deep.v[]");
            assertThat(d.expected()).isEqualTo("\"#2\"");
            assertThat(d.actual()).isEqualTo("\"#3\"");
        });
        var ordinal = "journal:V002Session$LifecycleIdentity.input.journalOrdinal";
        var both = journal(record(1, "V002Session$LifecycleIdentity", "{\"journalOrdinal\":99}"));
        assertThat(journalCompare(D, both, both, null).differences()).isNotEmpty()
                .allSatisfy(d -> assertThat(d.rule()).isEqualTo("O-" + ordinal.substring("journal:".length())));
    }

    // C06D.

    private static ObjectNode timer(int ordinal) { return record(ordinal, "V002Session$Timer", "{\"t\":1}"); }

    @Test void c06dOrdinalsMustPointAtAlignedRecords() throws IOException {
        var points = "V002Session$LifecycleIdentity";
        var reference = journal(timer(1), record(2, points, "{\"timerOrdinals\":[1]}"));
        var shifted = journal(timer(7), record(8, points, "{\"timerOrdinals\":[7]}"));
        assertThat(journals(D, reference, shifted)).isEmpty();
        assertThat(journals(D, reference, journal(timer(7), record(8, points, "{\"timerOrdinals\":[8]}")))).isNotEmpty();
        // Two positions that name nothing are not equal because they are the same number.
        var dangling = journal(timer(1), record(2, points, "{\"timerOrdinals\":[99]}"));
        assertThat(journals(D, dangling, dangling)).isNotEmpty();
        for (var wrong : List.of("\"1\"", "1.5", "true"))
            assertThat(journals(D, reference, journal(timer(1), record(2, points, "{\"timerOrdinals\":[" + wrong + "]}"))))
                    .as(wrong).isNotEmpty();
        var none = journal(timer(1), record(2, points, "{\"journalOrdinal\":null}"));
        assertThat(journals(D, none, none)).isEmpty();
        // A position in an unregistered field is an ordinary number.
        assertThat(journals(D, reference.replace("timerOrdinals", "other"), shifted.replace("timerOrdinals", "other")))
                .hasSize(1);
        var row = "[" + record(1, "HistoricalObservations$ArchiveSource", "{\"ordinal\":1}") + "]";
        assertThat(journals(D, row, journal(record(7, "HistoricalObservations$ArchiveSource", "{\"ordinal\":1}"))))
                .isEmpty();
    }

    // C07 and the row positions, on whole units.

    private Side side(String name, String source) {
        var side = new Side(temp.resolve(name), source);
        side.finalAccounting(6);
        side.decision("10:00").put("journalOrdinal", 5);
        side.journal(journal(record(1, "V002Journal$Identity", "{}"), record(2, "V002Session$Timer", "{}"),
                record(5, "V002Session$DecisionSnapshot", "{\"nominal\":\"10:00\",\"entry\":null}"),
                record(6, "V002Session$LifecycleIdentity", "{}")));
        return side;
    }

    private List<String> unit(ExpAQ1Register.Comparison kind, Side a, Side b, boolean journal) throws IOException {
        var x = a.write();
        var y = b.write();
        var compare = new ExpAQ1Compare(kind, x.identity(DATE), y.identity(DATE));
        compare.unit(x, y, DATE, journal);
        return paths(compare);
    }

    @Test void c07CountsReconcileWithTheJournals() throws IOException {
        assertThat(unit(D, side("a", A), side("b", A), true)).isEmpty();
        var short1 = side("c", A);
        short1.session.withObject("/result").put("journalRecords", 3);
        assertThat(unit(B, side("d", A), short1, false)).contains("session.result.journalRecords");
        var none = side("e", A);
        none.session.withObject("/result").remove("journalRecords");
        assertThat(unit(B, side("f", A), none, false)).contains("session.result.journalRecords");
        for (var wrong : List.of("-1", "1.5", "\"4\""))
            assertThat(rows(C, "session", "{\"result\":{\"journalRecords\":4}}",
                    "{\"result\":{\"journalRecords\":" + wrong + "}}")).as(wrong).hasSize(1);
        var artifact = side("g", A);
        artifact.result.put("journalRecords", 9);
        assertThat(unit(C, side("h", A), artifact, false)).contains("result.journalRecords");
    }

    @Test void c07AnUnretainedJournalIsReportedAsUnreconciled() throws IOException {
        var x = side("a", A).write();
        var y = side("b", A).write();
        var compare = new ExpAQ1Compare(B, x.identity(DATE), y.identity(DATE));
        compare.unit(x, y, DATE, false);
        assertThat(compare.unreconciled()).containsExactly("expected session.result.journalRecords: no retained journal");
    }

    @Test void c06dRowPositionsMustNameTheAlignedRecords() throws IOException {
        var wrong = side("a", A);
        ((ObjectNode) wrong.decisions.get(0)).put("journalOrdinal", 2);
        assertThat(unit(C, side("b", A), wrong, false)).contains("decision.journalOrdinal");
        var lifecycle = side("c", A);
        lifecycle.session.withObject("/finalAccounting").put("lifecycleOrdinal", 2);
        assertThat(unit(C, side("d", A), lifecycle, false)).contains("session.finalAccounting.lifecycleOrdinal");
    }

    // C08, on the production entry-selection records.

    private static ObjectNode block() {
        return ExpAQ1TypedFixtures.rowBlock();
    }

    private static String decisionRow(JsonNode block) {
        var reference = ExpAQ1TypedFixtures.rowBlock();
        return "{\"lifecycleState\":\"SEEK\",\"exit\":null,\"reason\":\"ENTER_PCS\",\"storedEntry\":"
                + reference.get("selected") + ",\"entry\":" + block + "}";
    }

    private static ObjectNode change(java.util.function.Consumer<ObjectNode> change) {
        var out = block();
        change.accept(out);
        return out;
    }

    @Test void c08TheEntryBlockIsValidatedFieldByField() throws IOException {
        var reference = decisionRow(block());
        var none = json("null");
        assertThat(rows(C, "decision", reference, decisionRow(none))).isEmpty();
        assertThat(rows(C, "decision", reference, decisionRow(none).replace("\"reason\":\"ENTER_PCS\",\"storedEntry\"",
                "\"reason\":\"WAIT\",\"storedEntry\""))).contains("decision.entry.reason", "decision.reason");
        // A block the replay writes is compared, not set aside.
        assertThat(rows(C, "decision", reference, decisionRow(block()))).isEmpty();
        assertThat(rows(C, "decision", reference,
                decisionRow(change(b -> ((ObjectNode) b.at("/globalSteps/0")).put("step", 3)))))
                .containsExactly("decision.entry.globalSteps[].step");
        for (var bad : List.of(change(b -> b.put("surprise", 1)),
                change(b -> ((ObjectNode) b.at("/sides/0")).put("surprise", 1)),
                change(b -> b.put("reason", "OTHER")),
                change(b -> b.putNull("selected")),
                change(b -> b.put("valuationIdentity", "w")),
                change(b -> ((ObjectNode) b.at("/sides/0")).putNull("entry")),
                change(b -> b.remove("reason"))))
            assertThat(rows(C, "decision", decisionRow(bad), decisionRow(none))).as(bad.toString()).isNotEmpty();
        for (var state : List.of(reference.replace("\"lifecycleState\":\"SEEK\"", "\"lifecycleState\":\"IN_POSITION\""),
                reference.replace("\"exit\":null", "\"exit\":{\"hold\":true}")))
            assertThat(rows(C, "decision", state, state.replace(block().toString(), "null"))).isNotEmpty();
        // Only comparison C has a fixed-entry side to set the block aside for.
        assertThat(rows(D, "decision", reference, decisionRow(none))).containsExactly("decision.entry");
        assertThat(rows(B, "decision", reference, decisionRow(none))).containsExactly("decision.entry");
    }

    private static final String SNAPSHOT = "V002Session$DecisionSnapshot",
            ASSESSMENT = "V002Session$ValuationAssessment";

    private static ObjectNode stored(Object input) {
        var out = record(1, "A", "{}");
        out.setAll(ExpAQ1TypedFixtures.stored(input));
        return out;
    }

    private static ObjectNode snapshot(String nominal, boolean block) {
        return stored(ExpAQ1TypedFixtures.snapshot(nominal, block ? ExpAQ1TypedFixtures.entry() : null));
    }

    private static ObjectNode assessment(String nominal, String identity) {
        var cutoff = snapshot(nominal, false).at("/input/cutoff").asText();
        return record(1, ASSESSMENT, "{\"decision\":{\"nominal\":\"" + nominal + "\",\"cutoff\":\"" + cutoff + "\"},"
                + "\"selected\":" + (identity == null ? "null" : "{\"identity\":\"" + identity + "\"}") + "}");
    }

    private List<String> entryJournals(String a, String b) throws IOException {
        return paths(journalCompare(C, a, b, "11:10"));
    }

    @Test void c08TheJournalCopyOfTheBlockIsSetAsideOnlyAgainstAWrittenNull() throws IOException {
        var reference = after(false, snapshot("10:30", true));
        assertThat(entryJournals(reference, after(true, snapshot("10:30", false)))).isEmpty();
        // A block the replay writes is compared field by field.
        assertThat(entryJournals(reference, after(true, snapshot("10:30", true)))).isEmpty();
        var other = ExpAQ1TypedFixtures.entry();
        var changed = stored(ExpAQ1TypedFixtures.snapshot("10:30", new com.tradeevo.strategies.spxv002.TradingDecisions.Entry(
                other.reason(), other.sides(), other.selected(), other.valuationIdentity(), List.of(),
                other.authorizationSteps(), other.sideSelectionRule())));
        assertThat(entryJournals(reference, after(true, changed)))
                .containsExactly("journal:" + SNAPSHOT + ".input.entry.globalSteps.length");
        var unknown = snapshot("10:30", true);
        ((ObjectNode) unknown.at("/input/entry")).put("surprise", 1);
        assertThat(entryJournals(after(false, unknown), after(true, snapshot("10:30", false))))
                .contains("journal:" + SNAPSHOT + ".input.entry.surprise");
        var inconsistent = snapshot("10:30", true);
        inconsistent.set("typedEvidence", typed(json("{\"entry\":{\"reason\":\"OTHER\"}}")));
        assertThat(entryJournals(after(false, inconsistent), after(true, snapshot("10:30", false))))
                .contains("journal:" + SNAPSHOT + ".input.entry");
    }

    @Test void c08OnlyTheValuationOfEntrySelectionIsOmitted() throws IOException {
        var count = "journal:" + ASSESSMENT + ".count";
        var replay = after(true, snapshot("10:30", false));
        assertThat(entryJournals(after(false, assessment("10:30", "v"), snapshot("10:30", true)), replay)).isEmpty();
        // Time alone proves nothing: no decision, another snapshot, a held check, two assessments, after the entry.
        assertThat(entryJournals(after(false, assessment("10:30", "v")), after(true))).contains(count);
        assertThat(entryJournals(after(false, assessment("10:30", "other"), snapshot("10:30", true)), replay))
                .contains(count);
        assertThat(entryJournals(after(false, assessment("10:30", "v"), snapshot("10:30", false)),
                after(true, snapshot("10:30", false)))).contains(count);
        var held = stored(ExpAQ1TypedFixtures.snapshot("10:30", ExpAQ1TypedFixtures.entry(), ExpAQ1TypedFixtures.held()));
        assertThat(entryJournals(after(false, assessment("10:30", "v"), held), replay)).contains(count);
        assertThat(entryJournals(after(false, assessment("10:30", "v"), assessment("10:30", "v"),
                snapshot("10:30", true)), replay)).contains(count);
        assertThat(entryJournals(after(false, assessment("11:15", "v"), snapshot("11:15", true)),
                after(true, snapshot("11:15", false)))).contains(count);
        // A replay that holds a valuation for that decision is compared with it.
        assertThat(entryJournals(after(false, assessment("10:30", "v"), snapshot("10:30", true)),
                after(true, assessment("10:30", "w"), snapshot("10:30", false)))).isNotEmpty();
        // An unavailable valuation is tied to a side that waited for one.
        assertThat(entryJournals(after(false, assessment("10:30", null), stored(ExpAQ1TypedFixtures.waiting("10:30", true))),
                after(true, stored(ExpAQ1TypedFixtures.waiting("10:30", false))))).isEmpty();
    }

    @Test void theWithdrawnEmptyStepRuleIsNeverApplied() throws IOException {
        var window = record(1, "V002Session$WindowAttempt", "{\"requestedWatermark\":\"w\",\"receipts\":[]}");
        assertThat(entryJournals(after(false, window), after(true)))
                .containsExactly("journal:V002Session$WindowAttempt.count");
    }

    // C09.

    @Test void c09UnaffectedReproductionComparesPreparationBindingAndResult() throws IOException {
        assertThat(unit(B, side("a", A), side("b", A), false)).isEmpty();
        var changed = side("c", A);
        changed.preparation.withObject("/provenance").put("modeledBarArrivalRows", 9);
        assertThat(unit(B, side("d", A), changed, false))
                .containsExactly("preparation.provenance.modeledBarArrivalRows");
        var binding = side("e", A);
        for (var stored : List.of(binding.binding, binding.result.withObject("/binding"),
                binding.session.withObject("/result/binding")))
            stored.put("horizon", "2000-01-03T23:00:00Z");
        assertThat(unit(B, side("f", A), binding, false))
                .containsExactlyInAnyOrder("binding.horizon", "result.binding.horizon", "session.result.binding.horizon");
        var x = side("g", A).write();
        var y = side("h", A).write();
        Files.delete(x.artifact(DATE, "v002-result"));
        assertThatThrownBy(() -> new ExpAQ1Compare(B, x.identity(DATE), y.identity(DATE)).unit(x, y, DATE, false))
                .isInstanceOf(IOException.class);
        var noJournal = side("i", A).write();
        Files.delete(noJournal.artifact(DATE, "v002-journal"));
        assertThatThrownBy(() -> new ExpAQ1Compare(B, noJournal.identity(DATE), y.identity(DATE))
                .unit(noJournal, y, DATE, true)).isInstanceOf(IOException.class);
    }

    private static void arrival(Side side, int row, String evidence) {
        side.preparation.withObject("/provenance/barEvidence").putObject(Integer.toString(row))
                .put("available", "2000-01-03T15:00:00Z").put("usable", true)
                .put("evidence", evidence);
    }

    @Test void c09AnAffectedSessionRecordsEveryDifference() throws IOException {
        var a = side("a", A);
        var b = side("b", A);
        for (int i = 0; i < 150; i++) {
            arrival(a, 1000 + i, "one");
            arrival(b, 1000 + i, "two");
        }
        var x = a.write();
        var y = b.write();
        var compare = new ExpAQ1Compare(B, x.identity(DATE), y.identity(DATE)).explanatory();
        compare.unit(x, y, DATE, true);
        assertThat(compare.differences()).hasSize(150);
        assertThat(compare.invalid()).isEmpty();
        assertThatThrownBy(() -> compare(C).explanatory()).isInstanceOf(IllegalStateException.class);
    }

    @Test void c03MissingOrSubstitutedRetainedArtifactsAreRefused() throws IOException {
        var records = side("a", A).write();
        var dates = Set.of(DATE);
        var pins = new java.util.TreeMap<String, String>();
        for (var name : List.of("v001-preparation", "v002-binding", "v002-result", "v002-journal"))
            pins.put("p/" + DATE + "/" + name, ExpAReplay.sha256(records.artifact(DATE, name)));
        ExpAQ1Evidence.requireArtifacts(records, dates, dates, pins, "p/");
        assertThatThrownBy(() -> ExpAQ1Evidence.requireArtifacts(records, dates, dates, pins, "other/"))
                .hasMessageContaining("differs from its pin");
        Files.writeString(records.artifact(DATE, "v002-result"), "{}");
        assertThatThrownBy(() -> ExpAQ1Evidence.requireArtifacts(records, dates, dates, pins, "p/"))
                .hasMessageContaining("differs from its pin");
        Files.delete(records.artifact(DATE, "v002-result"));
        assertThatThrownBy(() -> ExpAQ1Evidence.requireArtifacts(records, dates, dates, pins, "p/"))
                .hasMessageContaining("missing retained artifact");
    }
}
