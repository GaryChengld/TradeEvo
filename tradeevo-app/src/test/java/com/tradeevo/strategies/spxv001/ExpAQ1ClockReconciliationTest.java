package com.tradeevo.strategies.spxv001;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.time.Instant;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.TreeSet;
import java.util.UUID;
import java.util.function.Consumer;

import com.fasterxml.jackson.core.JsonGenerator;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.tradeevo.store.RunArtifactStore;
import com.tradeevo.strategies.spxv002.ExitArm;
import com.tradeevo.strategies.spxv002.FixedEntry;
import com.tradeevo.strategies.spxv002.HistoricalRun;
import com.tradeevo.strategies.spxv002.V002Inputs.*;
import com.tradeevo.strategies.spxv002.V002Journal;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

/**
 * Supplement C3, W1: the production G6b reconciliation on complete synthetic sessions. The original journal is read
 * only by the test's own oracle and is deleted before the comparison runs. -Dexpaq1.scenario=name runs one
 * scenario; -Dexpaq1.w1=dir keeps the results.
 */
class ExpAQ1ClockReconciliationTest {
    @TempDir Path temporary;

    private static final ExitArm[] ARMS = {ExitArm.A0_CONTROL, ExitArm.A1_NO_R2, ExitArm.A2_NO_HARVEST,
            ExitArm.A3_HOLD};
    private static final java.time.LocalDate DATE = ExampleFixture.DATE;

    private record Run(Path root, ExpAQ1Evidence.Records records, Path journal) {
        ExpAQ1Compare.Identity identity() { return records.identity(DATE); }
    }

    private record Case(ExpAQ1ClockEvidenceTest.Scenario scenario, ExpAQ1ClockEvidenceTest.Day1 day,
            HistoricalRunConfig config, FixedEntry entry) {}

    // ---------------------------------------------------------------- positive cases

    @Test void theProductionRulesHoldOnEveryCompleteSession() throws Exception {
        var only = System.getProperty("expaq1.scenario");
        var summary = ExpAQ1Compare.JSON.createArrayNode();
        for (var scenario : ExpAQ1ClockEvidenceTest.SCENARIOS) {
            if (only != null && !only.equals(scenario.name())) continue;
            var fixture = fixture(scenario);
            for (var arm : ARMS) {
                var original = run(fixture, new FixedEntry.Experiment(arm, fixture.entry(), "EXP-V002-A-Q1", false),
                        "original-" + arm);
                var corrected = run(fixture, new FixedEntry.Experiment(arm, fixture.entry(), "EXP-V002-A-Q1", true),
                        "corrected-" + arm);
                // Arm A1's original result document is unavailable under C2: its retained rows stand by value.
                var records = arm == ExitArm.A1_NO_R2 ? retained(original) : original.records();
                var expected = derive(scenario.name() + "/" + arm, fixture, records);
                var oracle = watermarks(original.journal());
                Files.delete(original.journal());

                var firsts = new TreeSet<Instant>();
                expected.path("classification").forEach(row -> firsts.add(Instant.parse(row.path("at").asText())));
                var oracleNew = new TreeSet<>(firsts);
                oracleNew.removeAll(oracle);
                assertThat(ExpAQ1Clock.newInstants(expected)).as("NEW " + scenario.name() + arm).isEqualTo(oracleNew);
                var scheduled = new TreeSet<Instant>();
                expected.path("scheduled").forEach(kind -> scheduled.addAll(ExpAQ1Clock.instants(kind)));
                assertThat(scheduled).as("schedule covers the original " + scenario.name() + arm).containsAll(oracle);
                var horizon = oracle.last();
                assertThat(scheduled.headSet(horizon, true)).as("nothing else is scheduled").isSubsetOf(oracle);

                var compare = compare(expected, records, original, corrected);
                assertThat(compare.differences()).as(scenario.name() + " " + arm).isEmpty();
                var reconciled = compare.clockReconciliation();
                assertThat(reconciled.path("status").asText()).isEqualTo(ExpAQ1Clock.RECONCILED);
                assertThat(reconciled.path("validatedAdded").asInt()).isEqualTo(2 * oracleNew.size());

                var cutoffs = new TreeSet<Instant>();
                expected.path("grid").forEach(n -> cutoffs.add(Instant.parse(n.asText())));
                int coincident = 0;
                for (var expiry : ExpAQ1Clock.instants(expected.path("entryExpiriesBeforeReport")))
                    if (cutoffs.contains(expiry)) {
                        assertThat(ExpAQ1Clock.newInstants(expected)).doesNotContain(expiry);
                        coincident++;
                    }
                var row = summary.addObject().put("scenario", scenario.name()).put("arm", arm.name())
                        .put("originalCount", reconciled.path("originalCount").asLong())
                        .put("correctedCount", reconciled.path("correctedCount").asLong())
                        .put("addedRecords", reconciled.path("validatedAdded").asInt())
                        .put("decisionsReconciled", reconciled.path("decisionsReconciled").asInt())
                        .put("lifecycleOrdinal", reconciled.path("lifecycleOrdinal").asText())
                        .put("alreadyScheduledFirstMatches", firsts.size() - oracleNew.size())
                        .put("expiriesAtACutoff", coincident);
                System.out.println("W1 " + row);
                Files.delete(corrected.journal());
            }
        }
        assertThat(summary).isNotEmpty();
        keep(only == null ? "positive.json" : "positive-" + only + ".json", summary);
    }

    // ---------------------------------------------------------------- damage cases and focused checks

    private record Base(Case fixture, Run original, Run corrected, ExpAQ1Evidence.Records records, ObjectNode expected,
            List<Long> pairs, Path journal) {}

    private final ArrayNode outcomes = ExpAQ1Compare.JSON.createArrayNode();
    private final List<String> failed = new ArrayList<>();
    private int variant;

    @Test void everyDamageCaseAndFocusedCheckIsRefusedForItsOwnReason() throws Exception {
        var fixture = fixture(ExpAQ1ClockEvidenceTest.SCENARIOS.get(2));
        var original = run(fixture, new FixedEntry.Experiment(ExitArm.A2_NO_HARVEST, fixture.entry(), "EXP-V002-A-Q1",
                false), "original");
        var corrected = run(fixture, new FixedEntry.Experiment(ExitArm.A2_NO_HARVEST, fixture.entry(), "EXP-V002-A-Q1",
                true), "corrected");
        var expected = derive("damage", fixture, original.records());
        Files.delete(original.journal());
        var clean = compare(expected, original.records(), original, corrected);
        assertThat(clean.differences()).isEmpty();
        var pairs = new ArrayList<Long>();
        clean.clockReconciliation().path("pairs").forEach(p -> pairs.add(p.path("attemptOrdinal").asLong()));
        assertThat(pairs).hasSizeGreaterThanOrEqualTo(2);
        var base = new Base(fixture, original, corrected, original.records(), expected, pairs, corrected.journal());
        long a = pairs.get(1), e = a + 1;

        var types = types(base.journal());
        long snapshot = first(types, "DecisionSnapshot", e), identity = first(types, "DecisionIdentity", e),
                boundary = first(types, "ProjectionBoundary", e), order = first(types, "RecordedOrderEvent", 1),
                envelope = first(types, "SourceEnvelope$Captured", e);
        long boundary2 = first(types, "ProjectionBoundary", boundary + 1);
        long previousAttempt = last(types, "WindowAttempt", a), nextAttempt = first(types, "WindowAttempt", e);

        // Damage cases 1 to 7 of C3 section 8.1.
        damaged(base, "damage 1: unrelated record added", "COUNT", plan(boundary, boundary, boundary));
        damaged(base, "damage 2: added records swapped", "PAIR_POSITION", swap(a, e));
        damaged(base, "damage 3: added pair one record late", "PAIR_POSITION", move(a, e + 2));
        damaged(base, "damage 4: additional order event", "COUNT", plan(order, order, order));
        damaged(base, "damage 5a: a snapshot removed and another record added", "O-ROW-DECISION-JOURNAL-ORDINAL",
                edits(plan(snapshot), plan(boundary, boundary, boundary)));
        undetectable(base, "damage 5b: a record no retained field reflects replaced, count unchanged",
                Map.of(boundary, List.of(boundary2)));
        // One more pair, well formed, 17 seconds after an added one: no instant of the schedule and no first match.
        damaged(base, "damage 6: attempt at an instant neither scheduled nor a first match", "UNSCHEDULED_ATTEMPT",
                Map.of(e, List.of(e, changed(a, r -> shift(r, "requestedWatermark")),
                        changed(e, r -> shift(r, "requestedWatermark", "sessionWatermark", "lifecycleWatermark")))));
        rows(base, "damage 7: one wrong original ordinal", "DECISION_ORDINAL", true,
                o -> bump(o.decisions().get(DATE).get(o.decisions().get(DATE).size() - 1), "journalOrdinal", 1));

        // Focused checks 1 to 11.
        damaged(base, "check 1: a pair is missing", "PAIR_MISSING", edits(plan(a), plan(e)));
        damaged(base, "check 1: a pair is extra", "PAIR_DUPLICATED", Map.of(e, List.of(e, a, e)));
        damaged(base, "check 1: a pair is invalid", "PAIR_FIELD", input(a, i -> i.put("unknown", 1)));
        damaged(base, "check 2: a pair one attempt early", "PAIR_POSITION", move(a, previousAttempt));
        damaged(base, "check 2: a pair one attempt late", "PAIR_POSITION",
                move(a, first(types, "WindowAttempt", nextAttempt + 1)));
        damaged(base, "check 2: a pair after a source envelope of the next attempt", "PAIR_POSITION",
                edits(plan(a), plan(e), plan(envelope, envelope, a, e)));
        damaged(base, "check 3: a pair carries a receipt", "PAIR_FIELD",
                input(a, i -> i.withArray("receipts").addObject()));
        damaged(base, "check 3: a state other than ENTRY_PENDING", "PAIR_FIELD",
                input(e, i -> i.put("lifecycleState", "OPEN")));
        damaged(base, "check 3: a pending transition", "PAIR_FIELD",
                input(e, i -> i.withArray("pendingTransitions").addObject()));
        damaged(base, "check 3: a wrong watermark", "PAIR_FIELD",
                input(e, i -> i.put("lifecycleWatermark", "2000-01-03T00:00:00Z")));
        damaged(base, "check 4: typedEvidence missing", "PAIR_TYPED_EVIDENCE",
                Map.of(a, List.of(changed(a, r -> r.putObject("typedEvidence")))));
        damaged(base, "check 4: typedEvidence malformed", "PAIR_TYPED_EVIDENCE",
                Map.of(a, List.of(changed(a, r -> ((ObjectNode) r.get("typedEvidence")).put("kind", "SCALAR")))));
        damaged(base, "check 4: typedEvidence differs from input", "PAIR_TYPED_EVIDENCE", Map.of(e, List.of(changed(e,
                r -> ((ObjectNode) r.path("typedEvidence").path("children").path(0)).put("value", "1")))));
        damaged(base, "check 4: a field is missing", "PAIR_FIELD", input(e, i -> i.remove("closure")));
        damaged(base, "check 4: a field is additional", "PAIR_FIELD", input(e, i -> i.putNull("extra")));
        damaged(base, "check 4: a field is absent instead of null", "PAIR_FIELD",
                input(a, i -> i.remove("earlierIncompleteAttempt")));
        damaged(base, "check 5: nextDecision is wrong", "PAIR_FIELD",
                input(e, i -> i.put("nextDecision", "15:50")));
        damaged(base, "check 6: previousReceiptSequence is wrong", "PAIR_FIELD",
                input(a, i -> i.put("previousReceiptSequence", i.path("previousReceiptSequence").asLong() + 1)));
        long[] own = differingReceipt(base.journal(), pairs);
        damaged(base, "check 6: the preceding attempt's own previousReceiptSequence", "PAIR_FIELD",
                input(own[0], i -> i.put("previousReceiptSequence", own[1])));
        rows(base, "check 7: a decision points to its DecisionIdentity", "DECISION_ORDINAL", false,
                c -> c.decisions().get(DATE).stream()
                        .filter(d -> d.path("journalOrdinal").asLong() == snapshot).findFirst()
                        .ifPresent(d -> ((ObjectNode) d).put("journalOrdinal", identity)));
        rows(base, "check 7: the lifecycle ordinal points to an AccountingChange", "O-ROW-SESSION-LIFECYCLE-ORDINAL",
                false, c -> ((ObjectNode) c.sessions().get(DATE).path("finalAccounting"))
                        .put("lifecycleOrdinal", first(types, "AccountingChange", 1)));
        damaged(base, "check 7: an outside record points into a pair", "REFERENCE_INTO_PAIR",
                input(first(types, "AccountingChange", 1), i -> i.put("lifecycleOrdinal", a)));
        rows(base, "check 7: a constant offset", "DECISION_ORDINAL", false, c -> {
            var decisions = c.decisions().get(DATE);
            var was = base.records().decisions(DATE);
            for (int i = 0; i < decisions.size(); i++)
                ((ObjectNode) decisions.get(i)).put("journalOrdinal",
                        was.get(i).path("journalOrdinal").asLong() + 2L * pairs.size());
        });
        rows(base, "check 8: a wrong count in the result document", "COUNT", false, c -> {}, r -> bump(r,
                "journalRecords", 1));
        rows(base, "check 8: two representations of the corrected count differ", "COUNT", false,
                c -> bump(c.sessions().get(DATE).path("result"), "journalRecords", 1));
        rows(base, "check 8: two representations of the original count differ", "COUNT", true,
                o -> bump(o.sessions().get(DATE).path("result"), "journalRecords", 1));

        var inputs = ExpAQ1Clock.inputTimes(fixture.day().archive(), fixture.day().prepared());
        var session = base.records().row(DATE);
        var decisions = base.records().decisions(DATE);
        refusedDerivation("check 9: scheduling evidence is missing", "UNRESOLVED_SCHEDULING_EVIDENCE",
                () -> ExpAQ1Clock.derive("damage", session, decisions, Set.of()));
        var observed = new TreeSet<Instant>();
        inputs.forEach(i -> observed.add(i.minusSeconds(90)));
        expected(base, "check 9: availability replaced by observation times", "UNSCHEDULED_ATTEMPT",
                ExpAQ1Clock.derive("damage", session, decisions, observed));
        refusedDerivation("check 9: an entry order cancelled before its first match", "UNCOVERED_ORDER_OUTCOME",
                () -> ExpAQ1Clock.derive("damage", entryOrder(session, false, (row, fill) -> row.put("cancellationAt",
                        row.path("order").path("submitted").asText())), decisions, inputs));
        refusedDerivation("check 9: an entry order filled later than its first match", "UNCOVERED_ORDER_OUTCOME",
                () -> ExpAQ1Clock.derive("damage", entryOrder(session, true, (row, fill) -> fill.put("occurred",
                        Instant.parse(fill.path("occurred").asText()).plusSeconds(30).toString())), decisions, inputs));

        rows(base, "check 10: an unrelated field differs", "session.result", false,
                c -> bumpFirst(c.sessions().get(DATE), "equence"));

        for (var kind : List.of(ExpAQ1Register.Comparison.C, ExpAQ1Register.Comparison.D))
            refusedDerivation("check 11: applied to comparison " + kind, "G6b only",
                    () -> new ExpAQ1Compare(kind, base.original().identity(), base.corrected().identity())
                            .clock(expected));
        refusedDerivation("check 11: applied to G7", "G6b only", () -> new ExpAQ1Compare(ExpAQ1Register.Comparison.B,
                base.original().identity(), base.corrected().identity()).explanatory().clock(expected));
        var strict = new ExpAQ1Compare(ExpAQ1Register.Comparison.B, base.original().identity(),
                base.corrected().identity());
        strict.unit(base.records(), base.corrected().records(), DATE, false);
        record("check 11: without C3 the count difference of comparison B stands", "result.journalRecords",
                strict.differences().stream().anyMatch(d -> d.path().equals("result.journalRecords")), "");

        // Checks 12 to 14.
        var scheduledAsNew = classification(expected, true, false);
        expected(base, "check 12: a scheduled instant called NEW", "PAIR_POSITION", scheduledAsNew);
        expected(base, "check 12: a new first match called scheduled", "UNSCHEDULED_ATTEMPT",
                classification(expected, false, true));
        expected(base, "check 12: both, with the count unchanged", "UNSCHEDULED_ATTEMPT",
                classification(expected, true, true));
        rows(base, "check 13: finalAccounting null in one run only", "LIFECYCLE_NULL", false,
                c -> ((ObjectNode) c.sessions().get(DATE)).putNull("finalAccounting"));
        var unaccounted = (ObjectNode) session.deepCopy();
        unaccounted.putNull("finalAccounting");
        refusedDerivation("check 13: finalAccounting null in the original", "LIFECYCLE_NULL",
                () -> ExpAQ1Clock.derive("damage", unaccounted, decisions, inputs));
        var cutoffs = new TreeSet<Instant>();
        expected.path("grid").forEach(n -> cutoffs.add(Instant.parse(n.asText())));
        var atCutoff = new TreeSet<>(ExpAQ1Clock.instants(expected.path("entryExpiriesBeforeReport")));
        atCutoff.retainAll(cutoffs);
        record("check 14: an entry expiry at a decision cutoff adds no pair", "one ordinary attempt",
                !atCutoff.isEmpty() && atCutoff.stream().noneMatch(ExpAQ1Clock.newInstants(expected)::contains), "");

        keep("damage-and-checks.json", outcomes);
        assertThat(failed).as(outcomes.toString()).isEmpty();
    }

    // ---------------------------------------------------------------- outcomes

    private void record(String name, String reason, boolean detected, String found) {
        outcomes.addObject().put("case", name).put("expectedReason", reason)
                .put("outcome", detected ? "DETECTED_AND_REJECTED" : "DETECTION_REQUIRED_BUT_FAILED")
                .put("found", found);
        System.out.println("W1 " + (detected ? "ok   " : "FAIL ") + name + " [" + reason + "] " + found);
        if (!detected) failed.add(name);
    }

    private void judge(String name, String reason, ExpAQ1Compare compare) {
        var found = compare.differences();
        boolean own = found.stream().anyMatch(d -> d.path().equals("clock." + reason) || d.path().startsWith(reason)
                || d.actual().contains(reason) || reason.equals(d.rule()));
        record(name, reason, own, found.stream().map(ExpAQ1Compare.Difference::path).distinct()
                .sorted(java.util.Comparator.comparing((String p) -> !p.startsWith("clock."))).limit(8)
                .reduce("", (x, y) -> x + y + " "));
    }

    private interface Action { void run() throws Exception; }

    private void refusedDerivation(String name, String reason, Action action) {
        try {
            action.run();
            record(name, reason, false, "accepted");
        } catch (Exception refused) {
            record(name, reason, String.valueOf(refused.getMessage()).contains(reason), refused.getMessage());
        }
    }

    private void expected(Base base, String name, String reason, ObjectNode expected) throws IOException {
        judge(name, reason, compare(expected, base.records(), base.original(), base.corrected()));
    }

    // ---------------------------------------------------------------- damaged journals

    private record Changed(long ordinal, Consumer<ObjectNode> change) {}

    private static Changed changed(long ordinal, Consumer<ObjectNode> change) {
        return new Changed(ordinal, change);
    }

    /** The record at the key position is replaced by the listed records: its own ordinal, others or changed copies. */
    private static Map<Long, List<Object>> plan(long at, long... replacements) {
        var list = new ArrayList<>();
        for (var r : replacements) list.add(r);
        return new TreeMap<>(Map.of(at, list));
    }

    @SafeVarargs
    private static Map<Long, List<Object>> edits(Map<Long, List<Object>>... plans) {
        var out = new TreeMap<Long, List<Object>>();
        for (var plan : plans) out.putAll(plan);
        return out;
    }

    private static Map<Long, List<Object>> swap(long a, long b) {
        return edits(plan(a, b), plan(b, a));
    }

    /** The pair at a is taken from its place and put before the record now at the target position. */
    private static Map<Long, List<Object>> move(long a, long before) {
        // before is a record outside the pair: the pair is written just in front of it.
        return edits(plan(a), plan(a + 1), plan(before, a, a + 1, before));
    }

    private static Map<Long, List<Object>> input(long ordinal, Consumer<ObjectNode> change) {
        return Map.of(ordinal, List.of(changed(ordinal, r -> change.accept((ObjectNode) r.get("input")))));
    }

    private static void shift(ObjectNode record, String... fields) {
        for (var field : fields) {
            var at = Instant.parse(record.path("input").path(field).asText()).plusSeconds(17);
            set(record, field, at.toString());
        }
    }

    private Path rewrite(Path journal, Map<Long, ? extends List<?>> plan, long[] written) throws IOException {
        var wanted = new TreeSet<Long>();
        plan.values().forEach(list -> list.forEach(item -> wanted.add(item instanceof Changed c ? c.ordinal()
                : (Long) item)));
        var held = new LinkedHashMap<Long, ObjectNode>();
        ExpAQ1Compare.stream(journal, (index, record) -> {
            if (wanted.contains(record.path("ordinal").asLong()))
                held.put(record.path("ordinal").asLong(), record.deepCopy());
        });
        // First pass: where each original position goes.
        var moved = new java.util.HashMap<Long, Long>();
        long[] next = {0};
        ExpAQ1Compare.stream(journal, (index, record) -> {
            long was = record.path("ordinal").asLong();
            var replacement = plan.get(was);
            if (replacement == null) moved.putIfAbsent(was, ++next[0]);
            else for (var item : replacement)
                moved.putIfAbsent(item instanceof Changed c ? c.ordinal() : (Long) item, ++next[0]);
        });
        positions = moved;
        var out = temporary.resolve("variant" + ++variant + ".json");
        try (JsonGenerator generator = ExpAQ1Compare.JSON.getFactory()
                .createGenerator(out.toFile(), com.fasterxml.jackson.core.JsonEncoding.UTF8)) {
            generator.writeStartArray();
            ExpAQ1Compare.stream(journal, (index, record) -> {
                var replacement = plan.get(record.path("ordinal").asLong());
                if (replacement == null) {
                    renumber(record, moved);
                    record.put("ordinal", ++written[0]);
                    ExpAQ1Compare.JSON.writeTree(generator, record);
                    return;
                }
                for (var item : replacement) {
                    var copy = held.get(item instanceof Changed c ? c.ordinal() : (Long) item).deepCopy();
                    renumber(copy, moved);
                    if (item instanceof Changed c) c.change().accept(copy);
                    copy.put("ordinal", ++written[0]);
                    ExpAQ1Compare.JSON.writeTree(generator, copy);
                }
            });
            generator.writeEndArray();
        }
        return out;
    }

    private Map<Long, Long> positions = Map.of();

    /** Every position a record holds, in its input and in the typed copy. */
    private static void renumber(ObjectNode record, Map<Long, Long> moved) {
        var type = record.path("inputType").asText();
        var path = "journal:" + type.substring(type.lastIndexOf('.') + 1) + ".input";
        renumber(path, record.get("input"), record.get("typedEvidence"), moved);
    }

    private static void renumber(String path, JsonNode input, JsonNode typed, Map<Long, Long> moved) {
        if (input instanceof ObjectNode object) {
            for (var names = object.fieldNames(); names.hasNext();) {
                var name = names.next();
                var at = path + "." + name;
                var value = object.get(name);
                var copy = component(typed, name);
                if (value.isIntegralNumber() && isPosition(at) && moved.containsKey(value.longValue())) {
                    long to = moved.get(value.longValue());
                    object.put(name, to);
                    if (copy instanceof ObjectNode scalar && scalar.has("value")) {
                        if (scalar.get("value").isTextual()) scalar.put("value", Long.toString(to));
                        else scalar.put("value", to);
                    }
                } else renumber(at, value, copy, moved);
            }
        } else if (input instanceof ArrayNode array) {
            var children = typed == null ? null : typed.path("children");
            for (int i = 0; i < array.size(); i++) {
                var at = path + "[]";
                var value = array.get(i);
                var copy = children == null ? null : children.path(i);
                if (value.isIntegralNumber() && isPosition(at) && moved.containsKey(value.longValue())) {
                    long to = moved.get(value.longValue());
                    array.set(i, array.numberNode(to));
                    if (copy instanceof ObjectNode scalar && scalar.has("value")) {
                        if (scalar.get("value").isTextual()) scalar.put("value", Long.toString(to));
                        else scalar.put("value", to);
                    }
                } else renumber(at, value, copy, moved);
            }
        }
    }

    private static boolean isPosition(String path) {
        return ExpAQ1Register.ORDINALS.contains(path) || ExpAQ1Register.REFERENCE_CHECKS.containsKey(path);
    }

    private static JsonNode component(JsonNode typed, String name) {
        if (typed == null) return null;
        var fields = typed.path("fields");
        for (int i = 0; i < fields.size(); i++)
            if (fields.get(i).asText().equals(name)) return typed.path("children").path(i);
        return null;
    }

    /** A scalar changed in the input and in its typed copy alike. */
    private static void set(ObjectNode record, String field, Object value) {
        var input = (ObjectNode) record.get("input");
        if (value instanceof Long n) input.put(field, n);
        else input.put(field, (String) value);
        if (component(record.get("typedEvidence"), field) instanceof ObjectNode scalar && scalar.has("value")) {
            if (value instanceof Long n && !scalar.get("value").isTextual()) scalar.put("value", n);
            else scalar.put("value", String.valueOf(value));
        }
    }

    private ExpAQ1Compare damagedCompare(Base base, Map<Long, ? extends List<?>> plan) throws IOException {
        var written = new long[1];
        var damaged = rewrite(base.journal(), plan, written);
        var records = copy(base.corrected().records());
        // The damaged run declares its own journal consistently: detection must come from the rules.
        ((ObjectNode) records.sessions().get(DATE).path("result")).put("journalRecords", written[0]);
        for (var decision : records.decisions().get(DATE)) repoint(decision, "journalOrdinal");
        repoint(records.sessions().get(DATE).path("finalAccounting"), "lifecycleOrdinal");
        var compare = new ExpAQ1Compare(ExpAQ1Register.Comparison.B, base.original().identity(),
                base.corrected().identity()).clock(base.expected());
        compare.unit(base.records(), overlay(base.corrected(), records, damaged,
                r -> r.put("journalRecords", written[0])), DATE, false);
        Files.delete(damaged);
        return compare;
    }

    private void repoint(JsonNode node, String field) {
        var to = positions.get(node.path(field).asLong());
        if (node instanceof ObjectNode object && to != null) object.put(field, to.longValue());
    }

    private void damaged(Base base, String name, String reason, Map<Long, ? extends List<?>> plan) throws IOException {
        judge(name, reason, damagedCompare(base, plan));
    }

    private void undetectable(Base base, String name, Map<Long, List<Long>> plan) throws IOException {
        var compare = damagedCompare(base, plan);
        boolean passed = compare.differences().isEmpty();
        outcomes.addObject().put("case", name)
                .put("outcome", passed ? "NOT_DETECTABLE_WITHIN_RETAINED_SCOPE" : "DETECTED_AND_REJECTED")
                .put("limitation", "a content change that keeps count and order, in a record no retained field"
                        + " reflects");
        System.out.println("W1 " + name + " " + (passed ? "NOT_DETECTABLE" : "DETECTED"));
    }

    /** Damage to the retained rows or documents of one side, with the clean corrected journal. */
    private void rows(Base base, String name, String reason, boolean originalSide,
            Consumer<ExpAQ1Evidence.Records> change) throws IOException {
        rows(base, name, reason, originalSide, change, null);
    }

    private void rows(Base base, String name, String reason, boolean originalSide,
            Consumer<ExpAQ1Evidence.Records> change, Consumer<ObjectNode> result) throws IOException {
        var side = originalSide ? base.original() : base.corrected();
        var records = copy(side.records());
        change.accept(records);
        var written = overlay(side, records, originalSide ? null : base.journal(), result);
        var compare = new ExpAQ1Compare(ExpAQ1Register.Comparison.B, base.original().identity(),
                base.corrected().identity()).clock(base.expected());
        compare.unit(originalSide ? written : base.records(), originalSide ? base.corrected().records() : written,
                DATE, false);
        judge(name, reason, compare);
    }

    /** Changed rows written to their own directory beside a copy of the side's artifacts. */
    private ExpAQ1Evidence.Records overlay(Run side, ExpAQ1Evidence.Records records, Path journal,
            Consumer<ObjectNode> result) throws IOException {
        var root = Files.createDirectory(temporary.resolve("overlay" + ++variant));
        var session = records.sessions().get(DATE);
        var runId = UUID.fromString(session.path("runId").asText());
        var target = V002HistoricalPopulation.unitDirectory(root, runId).resolve("artifacts");
        Files.createDirectories(target);
        for (var name : List.of("v001-preparation", "v002-binding", "v002-result")) {
            var file = side.records().artifact(DATE, name);
            var document = (ObjectNode) ExpAQ1Compare.read(file);
            if (name.equals("v002-result")) {
                if (result != null) result.accept(document);
                // The session row embeds the result document; keep them one, unless the case changed the row.
                if (result != null) ((ObjectNode) session.path("result")).set("journalRecords",
                        document.get("journalRecords"));
            }
            Files.writeString(target.resolve(name + ".json"), ExpAQ1Compare.JSON_WRITER.writeValueAsString(document));
        }
        if (journal != null) Files.copy(journal, target.resolve("v002-journal.json"));
        write(root, session, records.decisions().get(DATE));
        return ExpAQ1Evidence.records(root, Set.of(DATE));
    }

    private static ExpAQ1Evidence.Records copy(ExpAQ1Evidence.Records records) {
        var sessions = new TreeMap<java.time.LocalDate, JsonNode>();
        records.sessions().forEach((d, row) -> sessions.put(d, row.deepCopy()));
        var decisions = new TreeMap<java.time.LocalDate, List<JsonNode>>();
        records.decisions().forEach((d, rows) -> decisions.put(d,
                new ArrayList<>(rows.stream().map(r -> (JsonNode) r.deepCopy()).toList())));
        return new ExpAQ1Evidence.Records(records.root(), sessions, decisions);
    }

    private static ExpAQ1Evidence.Records retained(Run run) {
        return new ExpAQ1Evidence.Records(run.records().root(), run.records().sessions(), run.records().decisions(),
                true);
    }

    private static void bump(JsonNode node, String field, long by) {
        ((ObjectNode) node).put(field, node.path(field).asLong() + by);
    }

    private static boolean bumpFirst(JsonNode node, String part) {
        if (node instanceof ObjectNode object)
            for (var names = object.fieldNames(); names.hasNext();) {
                var name = names.next();
                if (name.contains(part) && object.get(name).isIntegralNumber()) {
                    bump(object, name, 1);
                    return true;
                }
            }
        for (var child : node) if (bumpFirst(child, part)) return true;
        return false;
    }

    private static JsonNode entryOrder(JsonNode session, boolean filled,
            java.util.function.BiConsumer<ObjectNode, ObjectNode> change) {
        var copy = session.deepCopy();
        var accounting = copy.path("finalAccounting");
        for (var row : accounting.path("orders")) {
            if (!"SELL_LIMIT".equals(row.path("order").path("action").asText())) continue;
            ObjectNode own = null;
            for (var fill : accounting.path("fills"))
                if (fill.path("orderId").equals(row.path("order").path("id"))) own = (ObjectNode) fill;
            if (filled != (own != null)) continue;
            change.accept((ObjectNode) row, own);
            return copy;
        }
        throw new AssertionError("no such entry order");
    }

    /** Marks a scheduled cutoff as NEW, a new first match as scheduled, or both. */
    private static ObjectNode classification(ObjectNode expected, boolean addScheduled, boolean dropNew) {
        var out = expected.deepCopy();
        var rows = (ArrayNode) out.get("classification");
        int added = out.path("expectedAdded").asInt();
        String last = null;
        if (dropNew)
            for (var row : rows)
                if ("NEW".equals(row.path("class").asText())) {
                    ((ObjectNode) row).put("class", "ALREADY_SCHEDULED");
                    last = row.path("at").asText();
                    added -= 2;
                    break;
                }
        if (addScheduled) {
            var after = Instant.parse(out.path("firstSubmission").asText());
            for (var cutoff : out.path("grid")) {
                if (!Instant.parse(cutoff.asText()).isAfter(after) || cutoff.asText().equals(last)) continue;
                rows.addObject().put("at", cutoff.asText()).put("class", "NEW").putArray("orders");
                added += 2;
                break;
            }
        }
        out.put("expectedAdded", added);
        return out;
    }

    private static TreeMap<Long, String> types(Path journal) throws IOException {
        var out = new TreeMap<Long, String>();
        ExpAQ1Compare.stream(journal,
                (index, record) -> out.put(record.path("ordinal").asLong(), record.path("inputType").asText()));
        return out;
    }

    private static boolean is(String type, String name) {
        return type.endsWith("." + name) || type.endsWith("$" + name);
    }

    private static long first(TreeMap<Long, String> types, String name, long from) {
        return types.tailMap(from, true).entrySet().stream().filter(e -> is(e.getValue(), name))
                .findFirst().orElseThrow(() -> new AssertionError("no " + name)).getKey();
    }

    private static long last(TreeMap<Long, String> types, String name, long before) {
        return types.headMap(before, false).descendingMap().entrySet().stream().filter(e -> is(e.getValue(), name))
                .findFirst().orElseThrow(() -> new AssertionError("no " + name)).getKey();
    }

    /** An added attempt whose preceding attempt's own previousReceiptSequence is not the value it must hold. */
    private static long[] differingReceipt(Path journal, List<Long> pairs) throws IOException {
        var found = new long[] {0, 0};
        var previous = new JsonNode[1];
        ExpAQ1Compare.stream(journal, (index, record) -> {
            if (!record.path("inputType").asText().equals(ExpAQ1Clock.ATTEMPT)) return;
            long ordinal = record.path("ordinal").asLong();
            if (found[0] == 0 && pairs.contains(ordinal) && previous[0] != null && !previous[0]
                    .equals(record.path("input").path("previousReceiptSequence"))) {
                found[0] = ordinal;
                found[1] = previous[0].asLong();
            }
            previous[0] = record.path("input").path("previousReceiptSequence");
        });
        assertThat(found[0]).isPositive();
        return found;
    }

    // ---------------------------------------------------------------- the synthetic sessions

    private Case fixture(ExpAQ1ClockEvidenceTest.Scenario scenario) throws IOException {
        var config = ExpAQ1ClockEvidenceTest.config(scenario.firstMatchDelay());
        var day = ExpAQ1ClockEvidenceTest.day(scenario, config);
        var bare = new Case(scenario, day, config, null);
        var full = run(bare, null, "full");
        var entry = FixedEntry.from(full.records().row(DATE), full.records().decisions(DATE));
        Files.delete(full.journal());
        return new Case(scenario, day, config, entry);
    }

    /** One run, stored as the launcher stores a unit: rows beside its artifacts. */
    private Run run(Case fixture, FixedEntry.Experiment experiment, String name) throws IOException {
        var root = Files.createDirectories(temporary.resolve(fixture.scenario().name()).resolve(name));
        var day = fixture.day();
        var identity = new V002Journal.Identity("V002", "r5",
                com.tradeevo.strategies.spxv002.V002Session.SOURCE_COMMIT, "a".repeat(40), "fixture", Map.of("pricing", fixture.config().model().provenance()),
                Variant.E0_H, V002Journal.effectiveParameters());
        var binding = new HistoricalRun.Binding(UUID.randomUUID(), identity,
                new SessionContext(day.prepared().day(), SessionInputs.CLOSE, null, "synthetic"),
                day.prepared().series(), fixture.config(),
                day.prepared().day().at(SessionInputs.CLOSE).plusSeconds(1200));
        var journal = new V002Journal();
        var store = new RunArtifactStore(root, ExpAQ1Compare.JSON_WRITER);
        store.save(binding.runId().toString(), "v001-preparation", Map.of("provenance", day.prepared().provenance(),
                "coverageIssues", day.prepared().issues(), "pricingEvidence", day.prepared().pricingEvidence()));
        var result = HistoricalRun.runPrepared(binding, day.archive(), null, day.prepared().history(),
                day.prepared().settlement(), journal, store, experiment);
        var sessions = root.resolve("sessions.jsonl");
        var decisions = root.resolve("decisions.jsonl");
        try (var s = Files.newBufferedWriter(sessions, StandardOpenOption.CREATE_NEW);
             var d = Files.newBufferedWriter(decisions, StandardOpenOption.CREATE_NEW)) {
            V002HistoricalPopulation.summarize(s, d, result, journal);
        }
        var records = ExpAQ1Evidence.records(root, Set.of(DATE));
        return new Run(root, records, records.artifact(DATE, "v002-journal"));
    }

    private static void write(Path root, JsonNode session, List<JsonNode> decisions) throws IOException {
        Files.writeString(root.resolve("sessions.jsonl"), session + "\n");
        try (BufferedWriter writer = Files.newBufferedWriter(root.resolve("decisions.jsonl"))) {
            for (var row : decisions) writer.write(row + "\n");
        }
    }

    private static ObjectNode derive(String unit, Case fixture, ExpAQ1Evidence.Records original) {
        return ExpAQ1Clock.derive(unit, original.row(DATE), original.decisions(DATE),
                ExpAQ1Clock.inputTimes(fixture.day().archive(), fixture.day().prepared()));
    }

    private static ExpAQ1Compare compare(ObjectNode expected, ExpAQ1Evidence.Records records, Run original,
            Run corrected) throws IOException {
        var compare = new ExpAQ1Compare(ExpAQ1Register.Comparison.B, original.identity(), corrected.identity())
                .clock(expected);
        compare.unit(records, corrected.records(), DATE, false);
        return compare;
    }

    private static TreeSet<Instant> watermarks(Path journal) throws IOException {
        var out = new TreeSet<Instant>();
        ExpAQ1Compare.stream(journal, (index, record) -> {
            if (record.path("inputType").asText().equals(ExpAQ1Clock.ATTEMPT))
                out.add(Instant.parse(record.path("input").path("requestedWatermark").asText()));
        });
        return out;
    }

    private static void keep(String name, JsonNode content) throws IOException {
        var directory = System.getProperty("expaq1.w1");
        if (directory == null) return;
        Files.createDirectories(Path.of(directory));
        Files.writeString(Path.of(directory).resolve(name),
                ExpAQ1Compare.JSON.writerWithDefaultPrettyPrinter().writeValueAsString(content),
                StandardOpenOption.CREATE_NEW);
    }
}
