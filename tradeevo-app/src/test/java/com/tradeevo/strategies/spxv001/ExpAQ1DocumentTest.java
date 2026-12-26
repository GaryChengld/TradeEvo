package com.tradeevo.strategies.spxv001;

import static com.tradeevo.strategies.spxv001.ExampleFixture.DATE;
import static org.assertj.core.api.Assertions.assertThat;

import java.io.IOException;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;

import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import org.junit.jupiter.api.DynamicTest;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.TestFactory;
import org.junit.jupiter.api.io.TempDir;

/**
 * Every evidence document is checked on its own, whether or not differences are judged: an affected session's
 * comparison B records differences of behaviour and still refuses a damaged document.
 */
class ExpAQ1DocumentTest {
    @TempDir Path temp;
    private static final String ORIGINAL = "c".repeat(40), PRODUCED = "d".repeat(40);
    private static final String MISSING = "required field is missing", UNKNOWN = "unknown field",
            TYPE = "not of the type", NULL = "null where a value is required";
    private int directory;

    private ExpAQ1Compare compare(ExpAQ1Unit original, ExpAQ1Unit produced, boolean explanatory) throws IOException {
        var x = original.write(temp.resolve("x" + directory++));
        var y = produced.write(temp.resolve("y" + directory++));
        var out = new ExpAQ1Compare(explanatory ? ExpAQ1Register.Comparison.B : ExpAQ1Register.Comparison.D,
                x.identity(DATE), y.identity(DATE));
        if (explanatory) out.explanatory();
        out.unit(x, y, DATE, true);
        return out;
    }

    /** What makes the affected unit fail: each entry is side, location, path and reason. */
    private List<String> invalid(ExpAQ1Unit original, ExpAQ1Unit produced) throws IOException {
        var out = new ArrayList<String>();
        for (var d : compare(original, produced, true).invalid())
            out.add(d.location() + " " + d.path() + " " + d.actual());
        return out;
    }

    private static boolean has(List<String> found, String side, String path, String reason) {
        return found.stream().anyMatch(f -> f.startsWith(side + " ") && f.contains(" " + path + " ")
                && f.contains(reason));
    }

    @Test void theGeneratedUnitIsValidAndEqualToItself() throws IOException {
        var judged = compare(ExpAQ1Unit.of(ORIGINAL), ExpAQ1Unit.of(PRODUCED), false);
        assertThat(judged.invalid()).isEmpty();
        assertThat(judged.differences()).isEmpty();
        assertThat(invalid(ExpAQ1Unit.of(ORIGINAL), ExpAQ1Unit.of(PRODUCED))).isEmpty();
    }

    @Test void validBehaviouralDifferencesInEveryDocumentPassAnAffectedUnit() throws IOException {
        var produced = ExpAQ1Unit.of(PRODUCED);
        produced.preparation.withObject("/provenance").put("modeledBarArrivalRows", 7);
        ((ArrayNode) produced.preparation.get("pricingEvidence")).remove(0);
        produced.binding.withObject("/context").put("calendarProvenance", "other policy");
        produced.result.withObject("/binding/context").put("calendarProvenance", "other policy");
        produced.session.withObject("/result/binding/context").put("calendarProvenance", "other policy");
        produced.result.withObject("/closure").put("gross", 12.5);
        produced.session.withObject("/result/closure").put("gross", 12.5);
        produced.decisions.remove(produced.decisions.size() - 1);
        ((ObjectNode) produced.decisions.get(0)).put("reason", "WAIT_STATE");
        // Fields the writers can write as null may be null on one side only.
        ((ObjectNode) produced.decisions.get(1)).putNull("currentVix");
        produced.preparation.withObject("/provenance").putNull("seriesEvidence");
        var found = compare(ExpAQ1Unit.of(ORIGINAL), produced, true);
        assertThat(found.invalid()).isEmpty();
        assertThat(found.differences()).isNotEmpty();
    }

    private record Damage(String name, Consumer<ExpAQ1Unit> change, String path, String reason) {}

    private static ObjectNode sides(ExpAQ1Unit unit) {
        return unit.decision(d -> d.path("sides").has("BULL_PUT"));
    }

    private static List<Damage> preparation() {
        return List.of(
                new Damage("missing top-level field", u -> u.preparation.remove("pricingEvidence"),
                        "preparation.pricingEvidence", MISSING),
                new Damage("missing nested field", u -> u.preparation.withObject("/provenance/labels").remove("bars"),
                        "preparation.provenance.labels.bars", MISSING),
                new Damage("unknown top-level field", u -> u.preparation.put("extra", 1), "preparation.extra",
                        UNKNOWN),
                new Damage("unknown nested field",
                        u -> u.preparation.withObject("/provenance/labels").put("extra", 1),
                        "preparation.provenance.labels.extra", UNKNOWN),
                new Damage("wrong scalar type",
                        u -> u.preparation.withObject("/provenance").put("recordedBarArrivalRows", "4"),
                        "preparation.provenance.recordedBarArrivalRows", TYPE),
                new Damage("wrong nested object type",
                        u -> u.preparation.withObject("/provenance").put("labels", "x"),
                        "preparation.provenance.labels", TYPE),
                new Damage("wrong array element type",
                        u -> ((ArrayNode) u.preparation.get("pricingEvidence")).set(0, u.preparation.numberNode(1)),
                        "preparation.pricingEvidence[]", TYPE),
                new Damage("absent nullable field",
                        u -> u.preparation.withObject("/provenance").remove("seriesEvidence"),
                        "preparation.provenance.seriesEvidence", MISSING),
                new Damage("null in a required field",
                        u -> u.preparation.withObject("/provenance").putNull("labels"),
                        "preparation.provenance.labels", NULL));
    }

    private static List<Damage> binding() {
        return List.of(
                new Damage("missing top-level field", u -> u.binding.remove("valuationMode"), "binding.valuationMode",
                        MISSING),
                new Damage("missing nested field", u -> u.binding.withObject("/context/day").remove("day"),
                        "binding.context.day.day", MISSING),
                new Damage("unknown top-level field", u -> u.binding.put("extra", 1), "binding.extra", UNKNOWN),
                new Damage("unknown nested field",
                        u -> u.binding.withObject("/configuration/fees").put("extra", 1),
                        "binding.configuration.fees.extra", UNKNOWN),
                new Damage("wrong scalar type", u -> u.binding.withObject("/configuration").put("barDelay", "30"),
                        "binding.configuration.barDelay", TYPE),
                new Damage("wrong nested object type", u -> u.binding.put("context", 5), "binding.context", TYPE),
                new Damage("unknown key of a closed map",
                        u -> u.binding.withObject("/identity/parameters").put("P26", "x"),
                        "binding.identity.parameters.P26", UNKNOWN),
                new Damage("absent nullable field", u -> u.binding.remove("failedRunId"), "binding.failedRunId",
                        MISSING),
                new Damage("null in a required field", u -> u.binding.putNull("configuration"),
                        "binding.configuration", NULL),
                new Damage("another strategy revision", u -> u.binding.withObject("/identity").put("revision", "r4"),
                        "binding.identity.revision", "not the value"));
    }

    private static List<Damage> result() {
        return List.of(
                new Damage("missing top-level field", u -> u.result.remove("accountingStatus"),
                        "result.accountingStatus", MISSING),
                new Damage("missing nested field", u -> u.result.withObject("/closure").remove("reason"),
                        "result.closure.reason", MISSING),
                new Damage("unknown top-level field", u -> u.result.put("extra", 1), "result.extra", UNKNOWN),
                new Damage("unknown nested field", u -> u.result.withObject("/closure").put("extra", 1),
                        "result.closure.extra", UNKNOWN),
                new Damage("wrong scalar type", u -> u.result.withObject("/closure").put("gross", "1"),
                        "result.closure.gross", TYPE),
                new Damage("wrong enum value", u -> u.result.put("state", "SHUT"), "result.state", TYPE),
                new Damage("wrong nested object type", u -> u.result.put("closure", "x"), "result.closure", TYPE),
                new Damage("wrong array element type", u -> u.result.withArray("/closure/settlementsApplied").add("x"),
                        "result.closure.settlementsApplied[]", TYPE),
                new Damage("absent nullable field", u -> u.result.remove("quarantine"), "result.quarantine", MISSING),
                new Damage("a driver failure, which no usable result holds",
                        u -> u.result.putObject("driverFailure"), "result.driverFailure", TYPE),
                new Damage("another specification",
                        u -> u.result.withObject("/binding/identity").put("specificationCommit", "0".repeat(40)),
                        "result.binding.identity.specificationCommit", "not the value"),
                new Damage("a binding that is not the binding artifact",
                        u -> u.result.withObject("/binding").put("horizon", "2000-01-03T23:00:00Z"),
                        "result.binding", "differs from the binding artifact"));
    }

    private static List<Damage> session() {
        return List.of(
                new Damage("missing top-level field", u -> u.session.remove("disposition"), "session.disposition",
                        MISSING),
                new Damage("missing nested field",
                        u -> u.session.withObject("/finalAccounting").remove("allowanceUsed"),
                        "session.finalAccounting.allowanceUsed", MISSING),
                new Damage("unknown top-level field", u -> u.session.put("extra", 1), "session.extra", UNKNOWN),
                new Damage("unknown nested field",
                        u -> ((ObjectNode) u.session.at("/finalAccounting/orders/0/order")).put("extra", 1),
                        "session.finalAccounting.orders[].order.extra", UNKNOWN),
                new Damage("wrong scalar type",
                        u -> u.session.withObject("/finalAccounting").put("signedProceeds", "1"),
                        "session.finalAccounting.signedProceeds", TYPE),
                new Damage("wrong nested object type",
                        u -> u.session.withObject("/finalAccounting").put("directCause", 5),
                        "session.finalAccounting.directCause", TYPE),
                new Damage("wrong array element type",
                        u -> u.session.withArray("/finalAccounting/causes").add("x"),
                        "session.finalAccounting.causes[]", TYPE),
                new Damage("a map key that is not a leg",
                        u -> u.session.withObject("/finalAccounting/exposure").put("x", 1),
                        "session.finalAccounting.exposure", TYPE),
                new Damage("absent nullable field", u -> u.session.remove("position"), "session.position", MISSING),
                new Damage("another strategy version",
                        u -> u.session.withObject("/result/binding/identity").put("version", "V003"),
                        "session.result.binding.identity.version", "not the value"),
                new Damage("a result that is not the result artifact",
                        u -> u.session.withObject("/result").put("accountingStatus", "UNRESOLVED"),
                        "session.result", "differs from the result artifact"),
                new Damage("another variant than its run",
                        u -> u.session.withObject("/result/binding/identity").put("variant", "EP_H1"),
                        "session.variant", "differs from its run"),
                new Damage("another disposition", u -> u.session.put("disposition", "NO_SESSION"),
                        "session.disposition", "differs from its run"));
    }

    private static List<Damage> decision() {
        return List.of(
                new Damage("missing top-level field",
                        u -> ((ObjectNode) u.decisions.get(0)).remove("vwapStatus"), "decision.vwapStatus", MISSING),
                new Damage("missing nested field",
                        u -> sides(u).withObject("/sides/BULL_PUT/volatility").remove("state"),
                        "decision.sides.BULL_PUT.volatility.state", MISSING),
                new Damage("unknown top-level field", u -> ((ObjectNode) u.decisions.get(0)).put("extra", 1),
                        "decision.extra", UNKNOWN),
                new Damage("unknown nested field", u -> sides(u).withObject("/sides/BULL_PUT").put("extra", 1),
                        "decision.sides.BULL_PUT.extra", UNKNOWN),
                new Damage("wrong scalar type", u -> sides(u).withObject("/sides/BULL_PUT").put("burst", "false"),
                        "decision.sides.BULL_PUT.burst", TYPE),
                new Damage("wrong nested object type",
                        u -> sides(u).withObject("/sides/BULL_PUT").put("classification", "x"),
                        "decision.sides.BULL_PUT.classification", TYPE),
                new Damage("wrong array element type",
                        u -> sides(u).withArray("/sides/BULL_PUT/events").add(1),
                        "decision.sides.BULL_PUT.events[]", TYPE),
                new Damage("unknown map key",
                        u -> sides(u).withObject("/sides").putNull("IRON_CONDOR"), "decision.sides", TYPE),
                new Damage("absent nullable field",
                        u -> ((ObjectNode) u.decisions.get(0)).remove("currentVix"), "decision.currentVix", MISSING),
                new Damage("null in a required field",
                        u -> ((ObjectNode) u.decisions.get(0)).putNull("lifecycleState"), "decision.lifecycleState",
                        NULL),
                new Damage("a row of another run",
                        u -> ((ObjectNode) u.decisions.get(0)).put("runId", "00000000-0000-0000-0000-000000000000"),
                        "decision.runId", "differs from its session"));
    }

    private List<DynamicTest> cases(String document, List<Damage> damages) {
        var out = new ArrayList<DynamicTest>();
        for (var damage : damages) {
            out.add(DynamicTest.dynamicTest(document + ": " + damage.name() + ", produced side", () -> {
                var produced = ExpAQ1Unit.of(PRODUCED);
                damage.change().accept(produced);
                var found = invalid(ExpAQ1Unit.of(ORIGINAL), produced);
                assertThat(has(found, "actual", damage.path(), damage.reason())).as(found.toString()).isTrue();
            }));
            out.add(DynamicTest.dynamicTest(document + ": " + damage.name() + ", both sides alike", () -> {
                var original = ExpAQ1Unit.of(ORIGINAL);
                var produced = ExpAQ1Unit.of(PRODUCED);
                damage.change().accept(original);
                damage.change().accept(produced);
                var found = invalid(original, produced);
                assertThat(has(found, "expected", damage.path(), damage.reason())).as(found.toString()).isTrue();
                assertThat(has(found, "actual", damage.path(), damage.reason())).as(found.toString()).isTrue();
            }));
        }
        return out;
    }

    @TestFactory List<DynamicTest> damagedPreparation() { return cases("preparation", preparation()); }
    @TestFactory List<DynamicTest> damagedBinding() { return cases("binding", binding()); }
    @TestFactory List<DynamicTest> damagedResult() { return cases("result", result()); }
    @TestFactory List<DynamicTest> damagedSession() { return cases("session", session()); }
    @TestFactory List<DynamicTest> damagedDecision() { return cases("decision", decision()); }

    @Test void aRepeatedKeyOrTrailingContentStopsTheComparison() throws IOException {
        for (var damaged : List.of("{\"provenance\":1,\"provenance\":1}", "{} {}")) {
            var x = ExpAQ1Unit.of(ORIGINAL).write(temp.resolve("x" + directory++));
            var produced = ExpAQ1Unit.of(PRODUCED);
            var y = produced.write(temp.resolve("y" + directory++));
            java.nio.file.Files.writeString(y.artifact(DATE, "v001-preparation"), damaged);
            var compare = new ExpAQ1Compare(ExpAQ1Register.Comparison.B, x.identity(DATE), y.identity(DATE))
                    .explanatory();
            org.assertj.core.api.Assertions.assertThatThrownBy(() -> compare.unit(x, y, DATE, true))
                    .isInstanceOf(IOException.class);
        }
    }

    // A position must name a record of the kind its writer points it at.

    private static String repoint(String journal, String type, String field, java.util.function.LongUnaryOperator to)
            throws IOException {
        var records = (ArrayNode) ExpAQ1Compare.read(journal);
        for (var record : records) {
            if (!ExpAQ1Compare.type(record).equals(type)) continue;
            var input = (ObjectNode) record.get("input");
            var typed = (ObjectNode) record.get("typedEvidence");
            long value = to.applyAsLong(input.path(field).asLong());
            input.put(field, value);
            var names = typed.get("fields");
            for (int i = 0; i < names.size(); i++)
                if (names.get(i).asText().equals(field))
                    ((ObjectNode) typed.get("children").get(i)).put("value", Long.toString(value));
            return records.toString();
        }
        throw new IllegalStateException("No record of " + type);
    }

    private static long first(String journal, String type) throws IOException {
        for (var record : ExpAQ1Compare.read(journal))
            if (ExpAQ1Compare.type(record).equals(type)) return record.path("ordinal").asLong();
        throw new IllegalStateException("No record of " + type);
    }

    @TestFactory List<DynamicTest> aPositionNamingTheWrongKindOfRecordIsInvalid() {
        record Position(String type, String field, String target) {}
        return List.of(
                new Position("V002Session$AccountingChange", "lifecycleOrdinal", "V002Session$DecisionSnapshot"),
                new Position("V002Session$LifecycleIdentity", "journalOrdinal", "V002Session$DecisionSnapshot"),
                new Position("V002Session$ReconciliationRecord", "journalOrdinal", "V002Session$AccountingChange"))
                .stream().map(p -> DynamicTest.dynamicTest(p.type() + "." + p.field(), () -> {
                    var produced = ExpAQ1Unit.of(PRODUCED);
                    long wrong = first(produced.journal, p.target());
                    produced.journal = repoint(produced.journal, p.type(), p.field(), old -> wrong);
                    var found = invalid(ExpAQ1Unit.of(ORIGINAL), produced);
                    assertThat(has(found, "actual", "journal:" + p.type() + ".input." + p.field(),
                            "names a record of another kind")).as(found.toString()).isTrue();
                })).toList();
    }

    // Positions the register does not align are still references: they must name a record of the right kind.

    @TestFactory List<DynamicTest> everyOtherPositionIsCheckedAsAReference() {
        record Link(String type, String input, String path, String target) {}
        var links = List.of(
                new Link("V002Session$ForwardBoundary", "{\"attemptOrdinal\":%s}", "attemptOrdinal",
                        "V002Session$WindowAttempt"),
                new Link("V002Session$TerminalSupersession", "{\"journalOrdinal\":%s}", "journalOrdinal", "SELF"),
                new Link("V002Session$TerminalSupersession", "{\"supersededTerminalOrdinal\":%s}",
                        "supersededTerminalOrdinal", "V002Session$TerminalAccounting"),
                new Link("V002Journal$EnvelopeFailure", "{\"attemptOrdinal\":%s}", "attemptOrdinal",
                        "V002Journal$EnvelopeFailure"),
                new Link("V002Session$ArchiveConcordance", "{\"archiveOrdinals\":[%s]}", "archiveOrdinals[]",
                        "HistoricalObservations$ArchiveObservation"),
                new Link("V002Session$AdvanceEvidence", "{\"attempt\":{\"ordinal\":%s}}", "attempt.ordinal",
                        "V002Session$WindowAttempt"),
                new Link("V002Session$AdvanceEvidence", "{\"attempt\":{\"earlierIncompleteAttempt\":%s}}",
                        "attempt.earlierIncompleteAttempt", "V002Session$WindowAttempt"),
                new Link("V002Session$WindowAttempt", "{\"earlierIncompleteAttempt\":%s}", "earlierIncompleteAttempt",
                        "V002Session$WindowAttempt"));
        var out = new ArrayList<DynamicTest>();
        for (var link : links)
            for (var expected : List.of("", "names a record of another kind", "names no record", "not a journal position"))
                out.add(DynamicTest.dynamicTest(link.type() + "." + link.path() + " " + expected, () -> {
                    var produced = ExpAQ1Unit.of(PRODUCED);
                    var records = (ArrayNode) ExpAQ1Compare.read(produced.journal);
                    long last = records.get(records.size() - 1).path("ordinal").asLong();
                    boolean self = link.target().equals("SELF");
                    if (!self) records.add(ExpAQ1Records.record(++last, link.target(), "{}"));
                    long holder = last + 1;
                    var named = switch (expected) {
                        case "" -> Long.toString(self ? holder : last);
                        case "names a record of another kind" -> Long.toString(
                                first(produced.journal, "V002Session$DecisionSnapshot"));
                        case "names no record" -> "999999";
                        default -> "\"1\"";
                    };
                    records.add(ExpAQ1Records.record(holder, link.type(), link.input().formatted(named)));
                    produced.journal = records.toString();
                    produced.session.withObject("/result").put("journalRecords", records.size());
                    produced.result.put("journalRecords", records.size());
                    var found = invalid(ExpAQ1Unit.of(ORIGINAL), produced);
                    if (expected.isEmpty()) assertThat(found).isEmpty();
                    else assertThat(has(found, "actual", "journal:" + link.type() + ".input." + link.path(), expected))
                            .as(found.toString()).isTrue();
                }));
        return out;
    }

    @Test void aRecordWithoutACounterpartIsADifferenceNotADefect() throws IOException {
        var produced = ExpAQ1Unit.of(PRODUCED);
        var records = (ArrayNode) ExpAQ1Compare.read(produced.journal);
        var extra = (ObjectNode) records.get(records.size() - 1).deepCopy();
        extra.put("ordinal", extra.path("ordinal").asLong() + 1).put("inputType", "com.example.Extra");
        ((ObjectNode) extra.get("typedEvidence")).put("type", "com.example.Extra");
        records.add(extra);
        produced.journal = records.toString();
        produced.session.withObject("/result").put("journalRecords", records.size());
        produced.result.put("journalRecords", records.size());
        var found = compare(ExpAQ1Unit.of(ORIGINAL), produced, true);
        assertThat(found.invalid()).isEmpty();
        assertThat(found.differences()).extracting(ExpAQ1Compare.Difference::path).contains("journal:Extra.count");
    }
}
