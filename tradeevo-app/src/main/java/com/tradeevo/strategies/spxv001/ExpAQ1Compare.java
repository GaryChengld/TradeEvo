package com.tradeevo.strategies.spxv001;

import java.io.IOException;
import java.io.OutputStream;
import java.io.OutputStreamWriter;
import java.math.BigDecimal;
import java.nio.channels.Channels;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.DigestOutputStream;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.LocalDate;
import java.time.LocalTime;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HexFormat;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.TreeSet;
import java.util.function.Consumer;

import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.core.JsonToken;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.json.JsonMapper;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.tradeevo.strategies.spxv002.FixedEntry;
import com.tradeevo.strategies.spxv002.JournalEvidenceCheck;

import static com.tradeevo.strategies.spxv001.ExpAQ1Register.*;

/**
 * Exact comparison of recorded evidence under the frozen parent protocol (sections 2.2 and 2.3) and supplement C1.
 * Numbers compare by exact value; there is no tolerance. A missing field and an explicit null differ. Only the
 * rules of {@link ExpAQ1Register} depart from exact ordered equality, and each validates what it sets aside.
 * A difference between valid records and invalid evidence are kept apart: {@link #invalid()} can never produce a
 * pass, whether or not the differences are judged. Unreadable evidence is refused with an exception.
 */
final class ExpAQ1Compare {
    static final ObjectMapper JSON = FixedEntry.mapper();
    /** How run artifacts are written: instants as text, as the earlier runs recorded them. */
    static final ObjectMapper JSON_WRITER = FixedEntry.mapper()
            .disable(com.fasterxml.jackson.databind.SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);
    private static final int LIMIT = 100;

    /** The run-specific identifiers of one side. No two roles may share a value. */
    record Identity(String runId, String sessionRunId, String sourceCommit) {
        Identity {
            var seen = new java.util.HashSet<String>();
            for (var value : new String[] {runId, sessionRunId, sourceCommit})
                if (value != null && (value.isBlank() || !seen.add(value)))
                    throw new IllegalArgumentException("STOP: ambiguous run identifiers");
        }

        String of(Role role) {
            return switch (role) {
                case RUN -> runId;
                case SESSION_RUN -> sessionRunId;
                case SOURCE -> sourceCommit;
            };
        }
    }

    record Difference(String location, String path, String expected, String actual, String rule) {}

    private final Comparison comparison;
    private final Map<String, Rule> rules = new LinkedHashMap<>();
    private final Identity expected, actual;
    private final List<Difference> differences = new ArrayList<>();
    private final List<Difference> invalid = new ArrayList<>();
    private final Set<String> unreconciled = new java.util.LinkedHashSet<>();
    private int limit = LIMIT;
    /** Where the differences of the record being validated began; -1 outside a record. */
    private int recordStart = -1;
    /** Where an explanatory comparison hands its differences on; null where they are kept and judged. */
    private Consumer<Difference> sink;
    private boolean drained;
    /** The expected added set of C3 section 4; set only where G6b reconciles the replay clock. */
    private ObjectNode clock;
    private ObjectNode clockReconciliation;
    /** The positions held by the records of the last journal read. */
    private List<Reference> read = List.of();
    /** The fields C3 section 3 reconciles instead of comparing. */
    private static final Set<String> CLOCK_PATHS = Set.of("result.journalRecords", "session.result.journalRecords",
            "decision.journalOrdinal", "session.finalAccounting.lifecycleOrdinal");
    /** Positions of the journals of the unit being compared; null when that side has no retained journal. */
    private Positions expectedPositions, actualPositions;

    ExpAQ1Compare(Comparison comparison, Identity expected, Identity actual) {
        this.comparison = comparison;
        this.expected = expected;
        this.actual = actual;
        for (var rule : RULES)
            if (rule.status() == Status.ACTIVE && rule.comparisons().contains(comparison)) rules.put(rule.path(), rule);
    }

    /**
     * Comparison B on an affected session: every difference is recorded, none is capped and none is judged.
     * Invalid evidence is judged all the same.
     */
    ExpAQ1Compare explanatory() {
        if (comparison != Comparison.B) throw new IllegalStateException("Only comparison B is explanatory");
        limit = Integer.MAX_VALUE;
        return this;
    }

    /**
     * As {@link #explanatory()}, handing each difference on, in the same order, once the record that produced it is
     * done: nothing accumulates and {@link #differences()} stays empty.
     */
    ExpAQ1Compare explanatory(Consumer<Difference> sink) {
        explanatory();
        this.sink = sink;
        return this;
    }

    /** Never inside a record: {@link #keep} and {@link #view} still look back over that record's differences. */
    private void drain() {
        if (sink == null || recordStart >= 0 || differences.isEmpty()) return;
        differences.forEach(sink);
        differences.clear();
        drained = true;
    }

    /**
     * C3: in G6b only, the journal count and the two retained positions are reconciled exactly against this
     * expected set. Every other field is compared as before.
     */
    ExpAQ1Compare clock(ObjectNode expectedSet) {
        if (comparison != Comparison.B || limit != LIMIT)
            throw new IllegalStateException("STOP: the C3 clock reconciliation applies to G6b only");
        clock = expectedSet;
        return this;
    }

    /** CLOCK_RECONCILIATION of the unit, or null where C3 does not apply. */
    ObjectNode clockReconciliation() { return clockReconciliation; }

    List<Difference> differences() { return List.copyOf(differences); }
    /** The entries of {@link #differences()} that are defects of the evidence, not differences of behaviour. */
    List<Difference> invalid() { return List.copyOf(invalid); }
    boolean matches() { return differences.isEmpty() && !drained; }
    /** Journal counts that could not be checked because the journal is not retained. */
    List<String> unreconciled() { return List.copyOf(unreconciled); }

    static String registerSha256() { return ExpAQ1Register.sha256(); }

    // Strict reading: a repeated key or trailing content refuses the document.

    static JsonNode read(Path file) throws IOException {
        try (var parser = JSON.createParser(Files.newInputStream(file))) {
            return whole(parser, file.getFileName().toString());
        }
    }

    static JsonNode read(String text) throws IOException {
        try (var parser = JSON.createParser(text)) {
            return whole(parser, "document");
        }
    }

    private static JsonNode whole(JsonParser parser, String name) throws IOException {
        parser.enable(JsonParser.Feature.STRICT_DUPLICATE_DETECTION);
        JsonNode node = JSON.readTree(parser);
        if (node == null || parser.nextToken() != null) throw new IOException("STOP: not one JSON document: " + name);
        return node;
    }

    // Records and rows.

    /** Compares one record; root is session, decision, preparation, binding or result. */
    ExpAQ1Compare record(String location, String root, JsonNode expectedNode, JsonNode actualNode) {
        int start = differences.size();
        compareRecords(location, root, expectedNode, actualNode);
        recordStart = start;
        validate("expected", location, root, expectedNode, expected, expectedPositions);
        validate("actual", location, root, actualNode, actual, actualPositions);
        recordStart = -1;
        drain();
        return this;
    }

    private void compareRecords(String location, String root, JsonNode expectedNode, JsonNode actualNode) {
        if (root.equals("decision") && comparison == Comparison.C && expectedNode instanceof ObjectNode reference
                && actualNode instanceof ObjectNode replayed && reference.path("entry").isObject()
                && replayed.path("entry").isNull()) {
            var block = reference.get("entry");
            checkBlock(location, ROW_BLOCK, reference, block);
            compare(location, ROW_BLOCK + ".reason", block.get("reason"), replayed.get("reason"));
            compare(location, ROW_BLOCK + ".selected", block.get("selected"), replayed.get("storedEntry"));
            compare(location, root, reference.deepCopy().without("entry"), replayed.deepCopy().without("entry"));
        } else compare(location, root, expectedNode, actualNode);
    }

    private static final Set<String> DOCUMENTS = Set.of("session", "decision", "preparation", "binding", "result");
    private static final List<String> COUNTS = List.of("session.result.journalRecords", "result.journalRecords");

    /** What one side's record must satisfy whatever the other side holds. */
    private void validate(String side, String location, String root, JsonNode node, Identity identity,
                          Positions journal) {
        if (!DOCUMENTS.contains(root)) return;
        String at = side + " " + location;
        if (node == null || !node.isObject()) {
            violation(at, root, "not a record", null);
            return;
        }
        IDENTIFIERS.forEach((path, role) -> {
            if (!path.startsWith(root + ".") || identity.of(role) == null) return;
            var value = at(node, path);
            if (value != null && !(value.isTextual() && value.textValue().equals(identity.of(role))))
                violation(at, path, "not this run's own " + role + " identifier", "M-" + path);
        });
        for (var path : COUNTS) {
            if (!path.startsWith(root + ".")) continue;
            var holder = at(node, path.substring(0, path.lastIndexOf('.')));
            if (path.startsWith("session.") && (holder == null || !holder.isObject())) continue;
            var value = at(node, path);
            var rule = rules.get(path);
            if (value == null) {
                if (journal != null) violation(at, path, "no record count", null);
            } else if (!whole(value) || value.longValue() < 0)
                violation(at, path, "not a record count: " + show(value), rule == null ? null : rule.id());
            else if (journal != null) {
                if (value.longValue() != journal.records)
                    violation(at, path, side + " declares " + value.longValue() + " records, its journal holds "
                            + journal.records, rule == null ? null : rule.id());
            } else if (rule != null) unreconciled.add(side + " " + path + ": no retained journal");
        }
        var block = node.get("entry");
        if (root.equals("decision") && block != null && !block.isNull()) {
            var defect = JournalEvidenceCheck.rowEntryDefect(block);
            if (defect != null) violation(at, ROW_BLOCK, defect, null);
        }
    }

    /** The node at a dotted field path under the root name, or null where it is absent. */
    private static JsonNode at(JsonNode node, String path) {
        var steps = path.split("\\.");
        for (int i = 1; i < steps.length && node != null; i++) node = node.get(steps[i]);
        return node;
    }

    private static final Set<String> SIDE_FIELDS = Set.of("side", "step", "reason", "candidates", "selected", "cushion",
            "entry", "lines", "contractTrace", "steps", "candidateAssessments");

    /**
     * The reference's entry-selection block, field by field. It may be set aside only if it says nothing that the
     * record's own compared fields do not: its reason and selection are the record's reason and stored entry.
     */
    private void checkBlock(String location, String path, JsonNode holder, JsonNode block) {
        String id = "S-" + path;
        if (!"SEEK".equals(holder.path("lifecycleState").asText()) || !empty(holder.get("exit")))
            violation(location, path, "an entry block only in state SEEK without an exit check", id);
        block.fieldNames().forEachRemaining(field -> {
            if (!rules.containsKey(path + "." + field)) violation(location, path + "." + field, "unregistered field", id);
        });
        for (var field : List.of("reason", "selected", "sides", "valuationIdentity"))
            if (!block.has(field)) violation(location, path + "." + field, "missing field", id);
        if (!same(block.get("reason"), holder.get("reason")))
            violation(location, path + ".reason", "differs from the record's reason", id);
        var selected = block.get("selected");
        if (!same(selected, holder.get("storedEntry")))
            violation(location, path + ".selected", "differs from the record's storedEntry", id);
        var sides = block.path("sides");
        boolean selectedSide = false;
        for (var side : sides) {
            side.fieldNames().forEachRemaining(field -> {
                if (!SIDE_FIELDS.contains(field)) violation(location, path + ".sides[]." + field, "unregistered field", id);
            });
            if (selected != null && selected.isObject() && same(side.get("entry"), selected)) selectedSide = true;
        }
        if (selected != null && selected.isObject()) {
            if (!selectedSide) violation(location, path + ".sides", "no side holds the selected entry", id);
            if (!same(selected.get("valuationIdentity"), block.get("valuationIdentity")))
                violation(location, path + ".valuationIdentity", "differs from the selection's", id);
        }
    }

    /** Exact structural equality: numbers by value, missing and null distinct, order kept. */
    private static boolean same(JsonNode a, JsonNode b) {
        if (a == null || b == null) return a == b;
        if (a.isNumber() && b.isNumber()) return a.decimalValue().compareTo(b.decimalValue()) == 0;
        if (a.isObject() && b.isObject()) {
            if (a.size() != b.size()) return false;
            var names = a.fieldNames();
            while (names.hasNext()) {
                var name = names.next();
                if (!b.has(name) || !same(a.get(name), b.get(name))) return false;
            }
            return true;
        }
        if (a.isArray() && b.isArray()) {
            if (a.size() != b.size()) return false;
            for (int i = 0; i < a.size(); i++) if (!same(a.get(i), b.get(i))) return false;
            return true;
        }
        return a.equals(b);
    }

    private static boolean missing(JsonNode node) { return node == null || node.isMissingNode(); }
    private static boolean empty(JsonNode node) { return missing(node) || node.isNull(); }

    /** NaN and the infinities have no exact value; they are recorded, and compared, as their text. */
    private static JsonNode recorded(JsonNode node) {
        return node != null && (node.isDouble() || node.isFloat()) && !Double.isFinite(node.doubleValue())
                ? JSON.getNodeFactory().textNode(node.asText()) : node;
    }

    private void compare(String location, String path, JsonNode a, JsonNode b) {
        if (differences.size() >= limit) return;
        a = recorded(a);
        b = recorded(b);
        // Reconciled by C3, not compared; anything but two whole numbers is still compared and fails.
        if (clock != null && CLOCK_PATHS.contains(path) && !missing(a) && !missing(b) && whole(a) && whole(b)) return;
        var rule = rules.get(path);
        String id = rule == null ? null : rule.id();
        if (missing(a) || missing(b)) {
            if (missing(a) == missing(b)) return;
            // A field of the record itself, or one a mapping rule reads, is part of the schema.
            if (field(path) || rule != null && (rule.method() == Method.IDENTIFIER || rule.method() == Method.COUNT
                    || rule.method() == Method.ROW_ORDINAL)) defect(location, path, a, b, id);
            else add(location, path, a, b, id);
            return;
        }
        if (rule != null) switch (rule.method()) {
            case IDENTIFIER -> { identifier(location, rule, a, b); return; }
            case COUNT -> { count(location, rule, a, b); return; }
            case ROW_ORDINAL -> { rowOrdinal(location, rule, a, b); return; }
            default -> { }
        }
        var unordered = rules.get(path + "[]");
        if (unordered != null && unordered.method() == Method.UNORDERED
                && !(a.isArray() && b.isArray()) && !(a.isNull() && b.isNull())) {
            defect(location, path, a, b, unordered.id());
            return;
        }
        if (a.isObject() && b.isObject()) {
            var keys = new TreeSet<String>();
            a.fieldNames().forEachRemaining(keys::add);
            b.fieldNames().forEachRemaining(keys::add);
            for (var key : keys) compare(location, path + "." + key, a.get(key), b.get(key));
        } else if (a.isArray() && b.isArray()) {
            if (a.size() != b.size()) {
                add(location, path + ".length", JSON.getNodeFactory().numberNode(a.size()),
                        JSON.getNodeFactory().numberNode(b.size()), id);
                return;
            }
            boolean set = unordered != null && unordered.method() == Method.UNORDERED;
            var left = set ? members(location, path, a, unordered) : elements(a);
            var right = set ? members(location, path, b, unordered) : elements(b);
            for (int i = 0; i < left.size(); i++) compare(location, path + "[]", left.get(i), right.get(i));
        } else if (a.isNumber() && b.isNumber()) {
            if (a.decimalValue().compareTo(b.decimalValue()) != 0) add(location, path, a, b, id);
        } else if (!a.equals(b)) {
            // An object or array in place of another kind of value is not a difference of behaviour.
            if (!a.isNull() && !b.isNull() && (a.isContainerNode() || b.isContainerNode())) defect(location, path, a, b, id);
            else add(location, path, a, b, id);
        }
    }

    private static boolean field(String path) {
        int dot = path.indexOf('.');
        return dot > 0 && dot == path.lastIndexOf('.') && DOCUMENTS.contains(path.substring(0, dot));
    }

    private static List<JsonNode> elements(JsonNode array) {
        List<JsonNode> out = new ArrayList<>(array.size());
        array.forEach(out::add);
        return out;
    }

    /** A set on an approved path: numbers only, none repeated; returned in numeric order. */
    private List<JsonNode> members(String location, String path, JsonNode array, Rule rule) {
        var out = elements(array);
        if (out.stream().anyMatch(n -> !n.isNumber())) {
            violation(location, path, "a set member that is not a number", rule.id());
            return out;
        }
        out.sort(Comparator.comparing(JsonNode::decimalValue));
        for (int i = 1; i < out.size(); i++)
            if (out.get(i).decimalValue().compareTo(out.get(i - 1).decimalValue()) == 0)
                violation(location, path, "a repeated set member", rule.id());
        return out;
    }

    private void identifier(String location, Rule rule, JsonNode a, JsonNode b) {
        var role = IDENTIFIERS.get(rule.path());
        String x = expected.of(role), y = actual.of(role);
        boolean matches = x == null && y == null ? a.equals(b)
                : a.isTextual() && b.isTextual() && a.textValue().equals(x) && b.textValue().equals(y);
        if (!matches) add(location, rule.path(), a, b, rule.id());
    }

    private static boolean whole(JsonNode node) {
        return node.isIntegralNumber() || node.isNumber() && node.decimalValue().stripTrailingZeros().scale() <= 0;
    }

    /** The two counts may differ; each side's own was reconciled with its journal when the side was validated. */
    private void count(String location, Rule rule, JsonNode a, JsonNode b) {
        if (!whole(a) || !whole(b) || a.longValue() < 0 || b.longValue() < 0)
            defect(location, rule.path(), a, b, rule.id());
    }

    private void rowOrdinal(String location, Rule rule, JsonNode a, JsonNode b) {
        if (!whole(a) || !whole(b) || a.longValue() <= 0 || b.longValue() <= 0) {
            defect(location, rule.path(), a, b, rule.id());
            return;
        }
        if (expectedPositions == null || actualPositions == null) return;
        var x = expectedPositions.pairs.get(a.longValue());
        var y = actualPositions.pairs.get(b.longValue());
        if (x == null || !x.equals(y)) add(location, rule.path(), a, b, rule.id());
    }

    private void add(String location, String path, JsonNode a, JsonNode b, String rule) {
        if (differences.size() < limit) differences.add(new Difference(location, path, show(a), show(b), rule));
    }

    private void violation(String location, String path, String what, String rule) {
        keep(new Difference(location, path, "valid evidence", what, rule));
    }

    /** A difference that is itself a defect of the evidence. */
    private void defect(String location, String path, JsonNode a, JsonNode b, String rule) {
        keep(new Difference(location, path, show(a), show(b), rule));
    }

    private void keep(Difference difference) {
        boolean said = recordStart >= 0 && differences.subList(recordStart, differences.size()).stream()
                .anyMatch(d -> d.path().equals(difference.path()));
        if (!said && differences.size() < limit) differences.add(difference);
        if (invalid.size() < LIMIT) invalid.add(difference);
    }

    private static String show(JsonNode node) {
        if (missing(node)) return "<absent>";
        String text = node.toString();
        return text.length() > 300 ? text.substring(0, 300) + "..." : text;
    }

    // One unit.

    /**
     * Everything retained for one session: the journals where asked, then the session row, every decision row, and
     * preparation, binding and result. The caller says which journals must exist; a missing one is never skipped.
     */
    void unit(ExpAQ1Evidence.Records expectedRecords, ExpAQ1Evidence.Records actualRecords, LocalDate date,
              boolean expectedJournal) throws IOException {
        var row = expectedRecords.row(date);
        // C2: retained records have no original journal, whatever the gate would otherwise compare.
        Path first = expectedJournal && !expectedRecords.retained()
                ? expectedRecords.artifact(date, "v002-journal") : null;
        Path second = actualRecords.artifact(date, "v002-journal");
        if (first != null)
            journals(first, second, row.path("position").path("entryDecision").asText(null));
        else {
            expectedPositions = null;
            actualPositions = new Positions();
            entries("actual", second, actual, actualPositions);
        }
        ExpAQ1Clock.Pairs pairs = null;
        if (clock != null) {
            if (first != null) throw new IllegalStateException("STOP: the C3 reconciliation reads no original journal");
            pairs = ExpAQ1Clock.pairs(clock, second);
            for (var reference : read)
                if (pairs.added().contains(reference.ordinal()) && !pairs.added().contains(reference.holder()))
                    violation(reference.location(), reference.path(), "REFERENCE_INTO_PAIR: a record outside the added"
                            + " pairs points into one: " + reference.ordinal(), "C3-PAIR");
        }
        rows(expectedRecords, actualRecords, date);
        var a = new LinkedHashMap<String, JsonNode>();
        var b = new LinkedHashMap<String, JsonNode>();
        for (var root : List.of("preparation", "binding", "result")) {
            a.put(root, expectedRecords.document(date, root));
            b.put(root, actualRecords.document(date, root));
            if (a.get(root) == null) produced(root, b.get(root));
            else document(root, root, a.get(root), b.get(root));
        }
        consistent("expected", expectedRecords.row(date), a.get("binding"), a.get("result"));
        consistent("actual", actualRecords.row(date), b.get("binding"), b.get("result"));
        if (clock != null) reconcile(expectedRecords, actualRecords, date, pairs, a.get("result"), b.get("result"));
        drain();
    }

    private void reconcile(ExpAQ1Evidence.Records expectedRecords, ExpAQ1Evidence.Records actualRecords,
            LocalDate date, ExpAQ1Clock.Pairs pairs, JsonNode originalResult, JsonNode correctedResult) {
        var failures = new ArrayList<ExpAQ1Clock.Failure>();
        clockReconciliation = ExpAQ1Clock.reconcile(clock, pairs,
                new ExpAQ1Clock.Side(expectedRecords.row(date), expectedRecords.decisions(date), originalResult),
                expectedRecords.retained(),
                new ExpAQ1Clock.Side(actualRecords.row(date), actualRecords.decisions(date), correctedResult),
                failures);
        for (var failure : failures)
            violation("clock reconciliation", "clock." + failure.code(), failure.code() + ": " + failure.detail(),
                    "C3");
    }

    /** One stored document of each side: each is checked against its schema on its own, then they are compared. */
    ExpAQ1Compare document(String location, String root, JsonNode expectedNode, JsonNode actualNode) {
        schema("expected", location, root, expectedNode);
        schema("actual", location, root, actualNode);
        return record(location, root, expectedNode, actualNode);
    }

    /** A new document with no retained counterpart is still checked on its own. */
    private void produced(String root, JsonNode node) {
        schema("actual", root, root, node);
        recordStart = differences.size();
        validate("actual", root, root, node, actual, actualPositions);
        recordStart = -1;
        drain();
    }

    private void schema(String side, String location, String root, JsonNode node) {
        for (var defect : ExpAQ1Schema.defects(root, node))
            violation(side + " " + location, defect.path(), defect.what(), null);
    }

    /** The documents of one side must describe the same run. */
    private void consistent(String side, JsonNode session, JsonNode binding, JsonNode result) {
        if (!same(result.get("binding"), binding))
            violation(side + " result", "result.binding", "differs from the binding artifact", null);
        if (!same(session.get("result"), result))
            violation(side + " session", "session.result", "differs from the result artifact", null);
        var run = session.path("result").path("binding");
        Map<String, JsonNode> own = new LinkedHashMap<>();
        own.put("date", run.path("context").path("day").get("date"));
        own.put("variant", run.path("identity").get("variant"));
        own.put("runId", run.get("runId"));
        own.put("disposition", session.path("result").get("status"));
        own.forEach((field, value) -> {
            if (!same(session.get(field), value))
                violation(side + " session", "session." + field, "differs from its run", null);
        });
    }

    /** The session row and every decision row of one date, without journals. */
    void rows(ExpAQ1Evidence.Records expectedRecords, ExpAQ1Evidence.Records actualRecords, LocalDate date) {
        var a = expectedRecords.decisions(date);
        var b = actualRecords.decisions(date);
        document("session", "session", expectedRecords.row(date), actualRecords.row(date));
        decisionDocuments("expected", expectedRecords.row(date), a);
        decisionDocuments("actual", actualRecords.row(date), b);
        targets("expected", expectedRecords.row(date), a, expectedPositions);
        targets("actual", actualRecords.row(date), b, actualPositions);
        if (a.isEmpty() != b.isEmpty())
            violation("decisions", "decision", (a.isEmpty() ? "expected" : "actual") + " has no decision row", null);
        if (a.size() != b.size()) {
            differences.add(new Difference("decisions", "decision.count", "" + a.size(), "" + b.size(), null));
            for (var row : a)
                validate("expected", "decision " + row.path("nominal").asText(), "decision", row, expected,
                        expectedPositions);
            for (var row : b)
                validate("actual", "decision " + row.path("nominal").asText(), "decision", row, actual,
                        actualPositions);
        } else for (int i = 0; i < a.size(); i++)
            record("decision " + a.get(i).path("nominal").asText(), "decision", a.get(i), b.get(i));
    }

    private void decisionDocuments(String side, JsonNode session, List<JsonNode> decisions) {
        for (var row : decisions) {
            String location = "decision " + row.path("nominal").asText();
            schema(side, location, "decision", row);
            for (var field : List.of("date", "variant", "runId"))
                if (!same(row.get(field), session.get(field)))
                    violation(side + " " + location, "decision." + field, "differs from its session", null);
        }
    }

    /** Each side's row positions must name the right kind of record in that side's own journal. */
    private void targets(String side, JsonNode session, List<JsonNode> decisions, Positions journal) {
        String path = "decision.journalOrdinal", id = "O-ROW-DECISION-JOURNAL-ORDINAL";
        long previous = 0;
        for (var decision : decisions) {
            var node = decision.path("journalOrdinal");
            if (node.isMissingNode()) continue;
            String location = side + " decision " + decision.path("nominal").asText();
            if (!whole(node) || node.longValue() <= 0) {
                violation(location, path, "not a journal position: " + show(node), id);
                continue;
            }
            long ordinal = node.longValue();
            if (ordinal <= previous) violation(location, path, "ordinals do not increase", id);
            previous = ordinal;
            if (journal != null && !sameTime(decision.path("nominal").asText(), journal.decisions.get(ordinal)))
                violation(location, path, "does not name this decision's snapshot record", id);
        }
        var node = session.path("finalAccounting").path("lifecycleOrdinal");
        if (journal != null && !node.isMissingNode() && !(whole(node)
                && "V002Session$LifecycleIdentity".equals(journal.types.get(node.longValue()))))
            violation(side + " session", "session.finalAccounting.lifecycleOrdinal", "does not name a lifecycle record",
                    "O-ROW-SESSION-LIFECYCLE-ORDINAL");
    }

    private static boolean sameTime(String a, String b) {
        return b != null && LocalTime.parse(a).equals(LocalTime.parse(b));
    }

    // Journals: up to gigabytes, so they are streamed one record at a time.

    private static final Set<String> ENVELOPE = Set.of("ordinal", "requirement", "visibleAt", "runtimeSequence",
            "occurred", "providerSequence", "evidence", "inputType", "input", "structuredMaps", "schemaVersion",
            "typedEvidence");
    private static final int STORED_SCHEMA = 2;

    interface RecordVisitor {
        void visit(long index, ObjectNode record) throws IOException;
    }

    /** As {@link RecordVisitor}, also told the byte at which the record starts. */
    private interface PlacedVisitor {
        void visit(long index, long offset, ObjectNode record) throws IOException;
    }

    /** The whole journal or an exception: every element must be one complete record of the stored schema. */
    static void stream(Path journal, RecordVisitor visitor) throws IOException {
        streamPlaced(journal, (index, offset, record) -> visitor.visit(index, record));
    }

    private static void streamPlaced(Path journal, PlacedVisitor visitor) throws IOException {
        try (JsonParser parser = JSON.createParser(Files.newInputStream(journal))) {
            parser.enable(JsonParser.Feature.STRICT_DUPLICATE_DETECTION);
            String name = journal.getFileName().toString();
            if (parser.nextToken() != JsonToken.START_ARRAY) throw new IOException("STOP: not a journal: " + name);
            long index = 0, previous = 0;
            JsonToken token;
            while ((token = parser.nextToken()) == JsonToken.START_OBJECT) {
                long offset = parser.currentTokenLocation().getByteOffset();
                ObjectNode record = JSON.readTree(parser);
                var keys = new java.util.HashSet<String>();
                record.fieldNames().forEachRemaining(keys::add);
                var ordinal = record.path("ordinal");
                if (!keys.equals(ENVELOPE) || !ordinal.isIntegralNumber() || ordinal.asLong() <= previous
                        || record.path("inputType").asText("").isBlank() || !record.path("inputType").isTextual()
                        || record.path("schemaVersion").asInt(-1) != STORED_SCHEMA
                        || !record.path("typedEvidence").isObject() || !record.path("structuredMaps").isArray())
                    throw new IOException("STOP: unsupported or incomplete journal record " + index + " in " + name);
                previous = ordinal.asLong();
                visitor.visit(index++, offset, record);
            }
            if (token != JsonToken.END_ARRAY || parser.nextToken() != null)
                throw new IOException("STOP: truncated or trailing content in journal " + name);
        }
    }

    /** Where a record lies in its journal. */
    private record Place(long offset, long ordinal) {}

    /** Reads again the one record that starts at a byte of a journal already read whole. */
    private static ObjectNode readAt(FileChannel journal, Place place) throws IOException {
        if (place.offset() < 0) throw new IOException("STOP: a journal record has no byte position");
        journal.position(place.offset());
        try (var parser = JSON.createParser(Channels.newInputStream(journal))) {
            parser.disable(JsonParser.Feature.AUTO_CLOSE_SOURCE);
            parser.enable(JsonParser.Feature.STRICT_DUPLICATE_DETECTION);
            if (parser.nextToken() != JsonToken.START_OBJECT)
                throw new IOException("STOP: a journal changed while it was compared");
            ObjectNode record = JSON.readTree(parser);
            if (record.path("ordinal").asLong() != place.ordinal())
                throw new IOException("STOP: a journal changed while it was compared");
            return record;
        }
    }

    static String type(JsonNode record) {
        String name = record.path("inputType").asText();
        return name.substring(name.lastIndexOf('.') + 1);
    }

    /** What alignment and record rules need of one record. */
    private record Entry(long index, long ordinal, String type, String decision, Selection selection,
                         Valuation valuation, boolean block) {}
    private record Selection(boolean block, boolean seek, String valuationIdentity, boolean waits) {}
    private record Valuation(boolean selected, String identity) {}

    /** What rows need of one side's journal. */
    private static final class Positions {
        private long records;
        private final Map<Long, String> types = new HashMap<>(), decisions = new HashMap<>();
        private final Map<Long, Long> pairs = new HashMap<>();
    }

    private List<Entry> entries(String which, Path journal, Identity identity, Positions positions) throws IOException {
        List<Entry> out = new ArrayList<>();
        var references = new ArrayList<Reference>();
        stream(journal, (index, record) -> {
            String type = type(record);
            var input = record.path("input");
            validateRecord(which + " journal record " + index, record, identity, references);
            String decision = null;
            Selection selection = null;
            Valuation valuation = null;
            if (type.equals("V002Session$DecisionSnapshot")) {
                decision = input.path("nominal").asText() + "|" + input.path("cutoff").asText();
                var block = input.path("entry");
                boolean waits = false;
                for (var side : block.path("sides"))
                    if ("WAIT_NO_VALUATION".equals(side.path("reason").asText())) waits = true;
                selection = new Selection(block.isObject(), "SEEK".equals(input.path("lifecycleState").asText())
                        && empty(input.get("exit")), block.path("valuationIdentity").textValue(), waits);
                positions.decisions.put(record.path("ordinal").asLong(), input.path("nominal").asText());
            } else if (type.equals("V002Session$ValuationAssessment")) {
                var id = input.path("decision");
                decision = id.path("nominal").asText() + "|" + id.path("cutoff").asText();
                var selected = input.path("selected");
                valuation = new Valuation(selected.isObject(), selected.path("identity").textValue());
            }
            long ordinal = record.path("ordinal").asLong();
            positions.types.put(ordinal, type);
            positions.records++;
            out.add(new Entry(index, ordinal, type, decision, selection, valuation, entryBlock(type, input) != null));
            drain();
        });
        read = references;
        for (var reference : references) {
            var found = positions.types.get(reference.ordinal());
            var wanted = ORDINAL_TARGETS.get(reference.path());
            String id = "O-" + reference.path().substring("journal:".length());
            if (wanted == null) {
                wanted = REFERENCE_CHECKS.get(reference.path());
                id = null;
            }
            if (found == null)
                violation(reference.location(), reference.path(), "a position that names no record: "
                        + reference.ordinal(), id);
            else if (wanted.contains(SELF) ? reference.ordinal() != reference.holder()
                    : !wanted.isEmpty() && !wanted.contains(found))
                violation(reference.location(), reference.path(), "a position that names a record of another kind: "
                        + reference.ordinal() + " is " + found, id);
        }
        drain();
        return out;
    }

    /** A position one record holds of another of the same journal. */
    private record Reference(String location, String path, long ordinal, long holder) {}

    private static final Set<String> SET_PATHS = RULES.stream().filter(r -> r.method() == Method.UNORDERED)
            .map(Rule::path).collect(java.util.stream.Collectors.toSet());

    /** Where a record of this type holds an entry block that is not null: the steps under input, or null. */
    private static List<String> entryBlock(String type, JsonNode input) {
        for (var path : JOURNAL_BLOCKS) {
            String prefix = "journal:" + type + ".input.";
            if (!path.startsWith(prefix)) continue;
            var steps = List.of(path.substring(prefix.length()).split("\\."));
            var node = input;
            for (var step : steps) node = node.path(step);
            return node.isMissingNode() || node.isNull() ? null : steps;
        }
        return null;
    }

    /** Schema, typed copy, sets, maps, identifiers and positions of one record. */
    private void validateRecord(String location, ObjectNode record, Identity identity, List<Reference> references) {
        String type = type(record), root = "journal:" + type;
        var input = record.get("input");
        var typed = record.get("typedEvidence");
        var defect = JournalEvidenceCheck.recordDefect(record.path("inputType").asText(), input, typed);
        if (defect != null) violation(location, root + ".typedEvidence", defect, null);
        walk(location, root + ".input", input, identity, references, record.path("ordinal").asLong());
        typedMaps(location, root + ".input", typed);
        var paths = new java.util.HashSet<String>();
        for (var map : record.get("structuredMaps")) {
            var keys = new java.util.HashSet<String>();
            if (!paths.add(map.path("path").asText()))
                violation(location, root + ".structuredMaps", "a repeated map path", null);
            for (var entry : map.path("entries"))
                if (!keys.add(entry.path("key").toString()))
                    violation(location, root + ".structuredMaps", "a repeated map key", null);
        }
        var steps = entryBlock(type, input);
        if (steps == null) return;
        JsonNode block = input, copy = typed;
        for (var step : steps) {
            block = block.path(step);
            copy = component(copy, step);
        }
        String path = root + ".input." + String.join(".", steps);
        var blockDefect = JournalEvidenceCheck.journalEntryDefect(block, copy);
        if (blockDefect != null) violation(location, path, blockDefect, null);
        // The block holds no map keyed by a domain type, so no structured map may be filed under it.
        String under = path.substring(root.length() + 1);
        for (var map : record.get("structuredMaps")) {
            String at = map.path("path").asText();
            if (at.equals(under) || at.startsWith(under + ".") || at.startsWith(under + "["))
                violation(location, path, "a structured map the block cannot hold", null);
        }
    }

    private static JsonNode component(JsonNode typed, String name) {
        var fields = typed.path("fields");
        for (int i = 0; i < fields.size(); i++)
            if (fields.get(i).asText().equals(name)) return typed.path("children").path(i);
        return JSON.getNodeFactory().missingNode();
    }

    private void walk(String location, String path, JsonNode node, Identity identity, List<Reference> references,
                      long holder) {
        if (node == null || node.isNull()) return;
        var role = IDENTIFIERS.get(path);
        if (role != null && identity.of(role) != null
                && !(node.isTextual() && node.textValue().equals(identity.of(role))))
            violation(location, path, "not this run's own " + role + " identifier", "M-" + path);
        if (ORDINALS.contains(path)) {
            if (whole(node)) references.add(new Reference(location, path, node.longValue(), holder));
            else violation(location, path, "not a journal position: " + show(node), "O-" + path.substring(8));
        } else if (REFERENCE_CHECKS.containsKey(path)) {
            if (whole(node)) references.add(new Reference(location, path, node.longValue(), holder));
            else violation(location, path, "not a journal position: " + show(node), null);
        }
        if (SET_PATHS.contains(path + "[]")) {
            var seen = new java.util.TreeSet<BigDecimal>();
            if (!node.isArray()) violation(location, path + "[]", "a set that is not an array", null);
            for (var member : node) {
                if (!member.isNumber()) violation(location, path + "[]", "a set member that is not a number", null);
                else if (!seen.add(member.decimalValue()))
                    violation(location, path + "[]", "a repeated set member", null);
            }
        }
        if (node.isObject()) node.fields().forEachRemaining(
                e -> walk(location, path + "." + e.getKey(), e.getValue(), identity, references, holder));
        else if (node.isArray()) node.forEach(n -> walk(location, path + "[]", n, identity, references, holder));
    }

    /** The keys of every typed map are unique. */
    private void typedMaps(String location, String path, JsonNode typed) {
        var children = typed.path("children");
        var fields = typed.path("fields");
        String kind = typed.path("kind").asText();
        if (kind.equals("MAP")) {
            var keys = new java.util.HashSet<String>();
            for (int i = 0; i < children.size(); i += 2)
                if (!keys.add(children.get(i).toString()))
                    violation(location, path + "." + MAP_PAIRS, "a repeated map key", null);
            for (int i = 1; i < children.size(); i += 2) typedMaps(location, path + "." + MAP_PAIRS, children.get(i));
        } else if (fields.size() > 0 && fields.size() == children.size())
            for (int i = 0; i < fields.size(); i++)
                typedMaps(location, path + "." + fields.get(i).asText(), children.get(i));
        else for (var child : children) typedMaps(location, path + "[]", child);
    }

    /**
     * Records are paired in order within their type, and the pairs must keep the same interleaving. A journal
     * position held in a registered field compares as the pair it points to. Everything else is compared.
     */
    void journals(Path expectedJournal, Path actualJournal) throws IOException {
        journals(expectedJournal, actualJournal, null);
    }

    void journals(Path expectedJournal, Path actualJournal, String entryNominal) throws IOException {
        var first = new Positions();
        var second = new Positions();
        var a = entries("expected", expectedJournal, expected, first);
        var b = entries("actual", actualJournal, actual, second);
        var omittedA = omittedValuations(a, b, entryNominal);
        var omittedB = new java.util.HashSet<Long>();
        if (comparison == Comparison.C) validateExperimentRecord(actualJournal, a, b, omittedB);
        var left = byType(a, omittedA);
        var right = byType(b, omittedB);
        var types = new TreeSet<String>(left.keySet());
        types.addAll(right.keySet());
        Map<Long, Integer> expectedPairs = new HashMap<>(), actualPairs = new HashMap<>();
        List<long[]> pairs = new ArrayList<>();
        for (var type : types) {
            var x = left.getOrDefault(type, List.of());
            var y = right.getOrDefault(type, List.of());
            if (x.size() != y.size())
                add("journal", "journal:" + type + ".count", number(x.size()), number(y.size()), null);
            for (int i = 0; i < Math.min(x.size(), y.size()); i++)
                pairs.add(new long[] {x.get(i).index(), y.get(i).index(), x.get(i).ordinal(), y.get(i).ordinal()});
        }
        pairs.sort(Comparator.comparingLong(p -> p[0]));
        // A block the replay writes is compared with the reference's field by field, not set aside.
        var written = b.stream().filter(Entry::block).map(Entry::index).collect(java.util.stream.Collectors.toSet());
        var compared = pairs.stream().filter(p -> written.contains(p[1])).map(p -> p[0])
                .collect(java.util.stream.Collectors.toSet());
        long previous = -1;
        for (int i = 0; i < pairs.size(); i++) {
            var pair = pairs.get(i);
            if (pair[1] < previous) add("journal record " + pair[0] + " / " + pair[1], "journal.order",
                    JSON.getNodeFactory().textNode("the same interleaving"),
                    JSON.getNodeFactory().textNode("records interleave differently"), null);
            previous = pair[1];
            expectedPairs.put(pair[0], i);
            actualPairs.put(pair[1], i);
            first.pairs.put(pair[2], (long) i);
            second.pairs.put(pair[3], (long) i);
        }
        var x = digests(expectedJournal, expected, expectedPairs, first, true, compared);
        var y = digests(actualJournal, actual, actualPairs, second, false, compared);
        var mismatched = new TreeMap<Integer, long[]>();
        for (int i = 0; i < pairs.size() && mismatched.size() < limit; i++)
            if (!x[i].equals(y[i])) mismatched.put(i, pairs.get(i));
        if (!mismatched.isEmpty())
            explain(expectedJournal, actualJournal, mismatched, first, second, compared);
        expectedPositions = first;
        actualPositions = second;
        drain();
    }

    private static JsonNode number(long value) { return JSON.getNodeFactory().numberNode(value); }

    private static Map<String, List<Entry>> byType(List<Entry> entries, Set<Long> omitted) {
        Map<String, List<Entry>> out = new LinkedHashMap<>();
        for (var entry : entries)
            if (!omitted.contains(entry.index())) out.computeIfAbsent(entry.type(), t -> new ArrayList<>()).add(entry);
        return out;
    }

    /** R-EXPERIMENT-IDENTITY: the whole record, its count and its position, before it may be left out. */
    private void validateExperimentRecord(Path actualJournal, List<Entry> reference, List<Entry> replay,
                                          Set<Long> omitted) throws IOException {
        var rule = rules.get(EXPERIMENT_IDENTITY);
        String name = EXPERIMENT_IDENTITY.substring("journal:".length());
        var found = new ArrayList<Integer>();
        for (int i = 0; i < replay.size(); i++) if (replay.get(i).type().equals(name)) found.add(i);
        long inReference = reference.stream().filter(e -> e.type().equals(name)).count();
        String problem = null;
        if (inReference != 0) problem = "a record in the reference";
        else if (found.size() != 1) problem = found.size() + " records in the replay";
        else {
            int at = found.getFirst();
            var before = List.of("V002Journal$Identity", "V002Session$RunIdentity", "V002Journal$SupplementIdentity");
            boolean placed = at >= 3 && at + 1 < replay.size()
                    && replay.get(at + 1).type().equals("V002Inputs$SessionContext")
                    && replay.get(at + 1).ordinal() == replay.get(at).ordinal() + 1
                    && replay.get(at - 1).ordinal() == replay.get(at).ordinal() - 1;
            for (int i = 0; placed && i < 3; i++) placed = replay.get(at - 3 + i).type().equals(before.get(i));
            var valid = new boolean[1];
            stream(actualJournal, (index, record) -> {
                if (index != replay.get(at).index()) return;
                record.remove("ordinal");
                valid[0] = same(experimentSchema(), record);
            });
            if (!valid[0]) problem = "a record that is not the accepted schema";
            else if (!placed) problem = "a record outside its position";
        }
        if (problem != null) violation("journal", EXPERIMENT_IDENTITY + ".metadata", problem, rule.id());
        else omitted.add(replay.get(found.getFirst()).index());
    }

    /** The one accepted record, without its ordinal. The journal has no typed form for the arm enum. */
    static ObjectNode experimentSchema() {
        var out = JSON.createObjectNode();
        out.put("requirement", "R6");
        for (var field : List.of("visibleAt", "runtimeSequence", "occurred", "providerSequence")) out.putNull(field);
        out.put("evidence", "MODELED");
        out.put("inputType", "com.tradeevo.strategies.spxv002.V002Session$ExperimentIdentity");
        var input = out.putObject("input");
        input.put("experiment", ExpAQ1Plan.EXPERIMENT);
        input.putObject("arm").put("captureStatus", "UNSUPPORTED")
                .put("type", "com.tradeevo.strategies.spxv002.ExitArm").put("detail", "A0_CONTROL");
        out.putArray("structuredMaps");
        out.put("schemaVersion", STORED_SCHEMA);
        var typed = out.putObject("typedEvidence");
        typed.put("kind", "RECORD").put("type", "com.tradeevo.strategies.spxv002.V002Session$ExperimentIdentity")
                .putNull("value");
        typed.putArray("fields").add("experiment").add("arm");
        var children = typed.putArray("children");
        leaf(children.addObject(), "SCALAR", "java.lang.String", ExpAQ1Plan.EXPERIMENT);
        leaf(children.addObject(), "UNSUPPORTED", "com.tradeevo.strategies.spxv002.ExitArm", "A0_CONTROL");
        return out;
    }

    private static void leaf(ObjectNode node, String kind, String type, String value) {
        node.put("kind", kind).put("type", type).put("value", value);
        node.putArray("fields");
        node.putArray("children");
    }

    /** R-ENTRY-VALUATION: the reference valuations that the omitted entry blocks themselves name. */
    private Set<Long> omittedValuations(List<Entry> reference, List<Entry> replay, String entryNominal) {
        var out = new java.util.HashSet<Long>();
        if (!rules.containsKey(VALUATION) || entryNominal == null) return out;
        var last = LocalTime.parse(entryNominal);
        Map<String, List<Selection>> snapshots = new HashMap<>();
        Map<String, List<Entry>> valuations = new LinkedHashMap<>();
        for (var e : reference) {
            if (e.selection() != null) snapshots.computeIfAbsent(e.decision(), k -> new ArrayList<>()).add(e.selection());
            if (e.valuation() != null) valuations.computeIfAbsent(e.decision(), k -> new ArrayList<>()).add(e);
        }
        var replayed = replay.stream().filter(e -> e.valuation() != null).map(Entry::decision)
                .collect(java.util.stream.Collectors.toSet());
        valuations.forEach((decision, found) -> {
            var at = snapshots.getOrDefault(decision, List.of());
            if (found.size() != 1 || at.size() != 1 || replayed.contains(decision)) return;
            var selection = at.getFirst();
            var valuation = found.getFirst().valuation();
            String nominal = decision.substring(0, decision.indexOf('|'));
            boolean tied = valuation.identity() != null && valuation.identity().equals(selection.valuationIdentity())
                    || !valuation.selected() && selection.valuationIdentity() == null && selection.waits();
            if (selection.block() && selection.seek() && tied && !LocalTime.parse(nominal).isAfter(last))
                out.add(found.getFirst().index());
        });
        return out;
    }

    private record Digest(String type, String digest) {}

    private Digest[] digests(Path journal, Identity identity, Map<Long, Integer> pairs, Positions positions,
                             boolean reference, Set<Long> compared) throws IOException {
        var out = new Digest[pairs.size()];
        stream(journal, (index, record) -> {
            var at = pairs.get(index);
            if (at == null) return;
            var view = view("journal record " + index, record, identity, positions,
                    reference && !compared.contains(index), true);
            out[at] = new Digest(type(record), sha256(view));
            drain();
        });
        return out;
    }

    /**
     * Reads the mismatched pairs again and names the fields that differ. Only where each original record lies is
     * held; the record itself is read again when its partner arrives, so one pair is in memory at a time.
     */
    private void explain(Path expectedJournal, Path actualJournal, Map<Integer, long[]> mismatched,
                         Positions first, Positions second, Set<Long> compared) throws IOException {
        Map<Long, Integer> left = new HashMap<>(), right = new HashMap<>();
        mismatched.forEach((at, pair) -> {
            left.put(pair[0], at);
            right.put(pair[1], at);
        });
        var places = new HashMap<Integer, Place>();
        streamPlaced(expectedJournal, (index, offset, record) -> {
            var at = left.get(index);
            if (at != null) places.put(at, new Place(offset, record.path("ordinal").asLong()));
        });
        try (var original = FileChannel.open(expectedJournal)) {
            stream(actualJournal, (index, record) -> {
                var at = right.get(index);
                if (at == null) return;
                var pair = mismatched.get(at);
                var reference = readAt(original, places.get(at));
                String root = "journal:" + type(reference);
                var view = view("journal record " + pair[0], reference, expected, first, !compared.contains(pair[0]),
                        false);
                firstDifferences("journal record " + pair[0] + " / " + pair[1], root, view,
                        view("journal record " + index, record, actual, second, false, false));
                drain();
            });
        }
    }

    private void firstDifferences(String location, String path, JsonNode a, JsonNode b) {
        var found = new ArrayList<Difference>();
        walk(location, path, a, b, found, comparison == Comparison.B ? Integer.MAX_VALUE : 1);
        for (var difference : found) if (differences.size() < limit) differences.add(difference);
    }

    private void walk(String location, String path, JsonNode a, JsonNode b, List<Difference> found, int wanted) {
        if (found.size() >= wanted || a != null && a.equals(b)) return;
        if (a != null && b != null && a.isObject() && b.isObject()) {
            var keys = new TreeSet<String>();
            a.fieldNames().forEachRemaining(keys::add);
            b.fieldNames().forEachRemaining(keys::add);
            for (var key : keys) walk(location, path + "." + key, a.get(key), b.get(key), found, wanted);
        } else if (a != null && b != null && a.isArray() && b.isArray() && a.size() == b.size()) {
            for (int i = 0; i < a.size(); i++) walk(location, path + "[]", a.get(i), b.get(i), found, wanted);
        } else {
            var rule = rules.get(path.replace("input#typed", "input"));
            found.add(new Difference(location, a != null && b != null && a.isArray() && b.isArray()
                    ? path + ".length" : path, show(a), show(b), rule == null ? null : rule.id()));
        }
    }

    /**
     * The canonical form of a record: identifiers, positions and approved sets resolved, and in the reference the
     * validated entry block set to null as the replay writes it. Violations are reported when {@code report} is set.
     */
    private JsonNode view(String location, ObjectNode record, Identity identity, Positions positions,
                          boolean reference, boolean report) {
        String type = type(record);
        String root = "journal:" + type;
        record.remove("ordinal");
        var typed = record.remove("typedEvidence");
        record.set("input#typed", typedTree(typed));
        int before = differences.size(), defects = invalid.size();
        checkSets(location, root, record.get("input"), record.get("input#typed"));
        if (reference && comparison == Comparison.C) setAsideBlock(location, root, record);
        var view = canonical(location, root, record, identity, positions);
        if (!report) {
            while (differences.size() > before) differences.remove(differences.size() - 1);
            while (invalid.size() > defects) invalid.remove(invalid.size() - 1);
        }
        return view;
    }

    private void setAsideBlock(String location, String root, ObjectNode record) {
        for (var path : JOURNAL_BLOCKS) {
            if (!path.startsWith(root + ".input.")) continue;
            JsonNode holder = record.path("input"), typed = record.path("input#typed");
            var steps = path.substring((root + ".input.").length()).split("\\.");
            for (int i = 0; i + 1 < steps.length; i++) {
                holder = holder.path(steps[i]);
                typed = typed.path(steps[i]);
            }
            if (!(holder instanceof ObjectNode object) || !object.path("entry").isObject()) return;
            var block = object.get("entry");
            checkBlock(location, path, object, block);
            if (!(typed instanceof ObjectNode copy) || !copy.path("entry").isObject()
                    || !copy.path("entry").path("reason").asText().equals(block.path("reason").asText()))
                violation(location, path, "the typed copy of the entry block is inconsistent", "S-" + path + ".reason");
            else copy.putNull("entry");
            object.putNull("entry");
            if (record.get("structuredMaps") instanceof ArrayNode maps) {
                String under = path.substring(root.length() + 1);
                for (int i = maps.size() - 1; i >= 0; i--) {
                    var at = maps.get(i).path("path").asText();
                    if (at.equals(under) || at.startsWith(under + ".")) maps.remove(i);
                }
            }
            return;
        }
    }

    /** A typed copy of an approved set must hold the same members as the input it repeats. */
    private void checkSets(String location, String root, JsonNode input, JsonNode typed) {
        Map<String, List<String>> first = new TreeMap<>(), second = new TreeMap<>();
        collectSets(root + ".input", input, first);
        collectSets(root + ".input", typed, second);
        first.forEach((path, members) -> {
            if (!members.equals(second.get(path)))
                violation(location, path, "the typed copy of the set differs from the input", rules.get(path).id());
        });
    }

    private void collectSets(String path, JsonNode node, Map<String, List<String>> out) {
        if (node == null) return;
        var rule = rules.get(path + "[]");
        if (node.isArray() && rule != null && rule.method() == Method.UNORDERED) {
            var members = new ArrayList<String>();
            node.forEach(n -> members.add(n.isNumber() ? n.decimalValue().stripTrailingZeros().toPlainString()
                    : n.toString()));
            java.util.Collections.sort(members);
            out.computeIfAbsent(path + "[]", k -> new ArrayList<>()).addAll(members);
        } else if (node.isArray()) node.forEach(n -> collectSets(path + "[]", n, out));
        else if (node.isObject())
            node.fields().forEachRemaining(e -> collectSets(path + "." + e.getKey(), e.getValue(), out));
    }

    /** The key under which a typed map holds its key and value pairs. */
    private static final String MAP_PAIRS = "#map";

    /** The typed evidence as a tree with the same field paths as the input it repeats; numbers are numbers. */
    private static JsonNode typedTree(JsonNode node) {
        var factory = JSON.getNodeFactory();
        var kind = node.path("kind").asText();
        var children = node.path("children");
        var fields = node.path("fields");
        if (kind.equals("NULL")) return factory.nullNode();
        if (fields.size() > 0 && fields.size() == children.size()) {
            var out = factory.objectNode();
            for (int i = 0; i < fields.size(); i++) out.set(fields.get(i).asText(), typedTree(children.get(i)));
            out.put("#type", node.path("type").asText(null));
            return out;
        }
        if (kind.equals("MAP")) {
            var out = factory.objectNode();
            var pairs = out.putArray(MAP_PAIRS);
            for (int i = 0; i + 1 < children.size(); i += 2)
                pairs.addArray().add(typedTree(children.get(i))).add(typedTree(children.get(i + 1)));
            return out;
        }
        if (children.size() > 0 || kind.equals("LIST") || kind.equals("SET") || kind.equals("ARRAY")) {
            var out = factory.arrayNode();
            children.forEach(child -> out.add(typedTree(child)));
            return out;
        }
        var value = node.path("value");
        var type = node.path("type").asText("");
        if (value.isTextual() && NUMERIC.contains(type.substring(type.lastIndexOf('.') + 1))) {
            try {
                return factory.numberNode(new BigDecimal(value.textValue()));
            } catch (NumberFormatException notFinite) {
                return value;
            }
        }
        return value.isMissingNode() ? factory.textNode(kind) : value;
    }

    private static final Set<String> NUMERIC = Set.of("Long", "Integer", "BigDecimal", "Double", "Float", "long", "int",
            "double", "float");

    /** The writer {@code JsonNode.toString} uses. */
    private static final com.fasterxml.jackson.databind.ObjectWriter NODE_TEXT = new JsonMapper().writer();

    /** SHA-256 of a document's {@code toString} text as UTF-8, hashed while it is written rather than built. */
    static String sha256(JsonNode node) {
        try {
            var digest = MessageDigest.getInstance("SHA-256");
            try (var writer = new OutputStreamWriter(new DigestOutputStream(OutputStream.nullOutputStream(), digest),
                    StandardCharsets.UTF_8)) {
                NODE_TEXT.writeValue(writer, node);
            }
            return HexFormat.of().formatHex(digest.digest());
        } catch (IOException e) {
            throw new java.io.UncheckedIOException(e);
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
    }

    /** SHA-256 of the canonical form of a document that holds no journal positions. */
    String digest(String root, JsonNode node, Identity identity) {
        return sha256(canonical(root, root, node, identity, new Positions()));
    }

    /** Sorts by JSON text, writing each element's text once rather than at every comparison. */
    private static void sortByText(List<JsonNode> parts) {
        record Keyed(String text, JsonNode node) {}
        var keyed = new ArrayList<Keyed>(parts.size());
        for (var part : parts) keyed.add(new Keyed(part.toString(), part));
        keyed.sort(Comparator.comparing(Keyed::text));
        for (int i = 0; i < keyed.size(); i++) parts.set(i, keyed.get(i).node());
    }

    private JsonNode canonical(String location, String path, JsonNode node, Identity identity, Positions positions) {
        var factory = JSON.getNodeFactory();
        var rule = rules.get(path);
        node = recorded(node);
        if (rule != null && rule.method() == Method.IDENTIFIER) {
            var role = IDENTIFIERS.get(path);
            String own = identity.of(role);
            if (own == null) return node;
            if (node.isTextual() && node.textValue().equals(own)) return factory.textNode("<" + role + ">");
            violation(location, path, "not this run's own " + role + " identifier", rule.id());
            return node;
        }
        if (rule != null && rule.method() == Method.ORDINAL) {
            if (node.isNull()) return node;
            var pair = whole(node) ? positions.pairs.get(node.longValue()) : null;
            if (pair == null) {
                // A record with no partner is a difference; a position that names no record was refused above.
                add(location, path, JSON.getNodeFactory().textNode("a paired record"), node, rule.id());
                return factory.textNode("unaligned " + show(node));
            }
            return factory.textNode("record " + pair);
        }
        if (node instanceof ObjectNode object) {
            var keys = new TreeSet<String>();
            object.fieldNames().forEachRemaining(keys::add);
            var out = factory.objectNode();
            for (var key : keys)
                // The typed copy of the input is read under the input's own paths.
                out.set(key, canonical(location, path + "." + (key.equals("input#typed") ? "input" : key),
                        object.get(key), identity, positions));
            return out;
        }
        if (node instanceof ArrayNode array) {
            var unordered = rules.get(path + "[]");
            var parts = new ArrayList<JsonNode>();
            for (var element : array) parts.add(canonical(location, path + "[]", element, identity, positions));
            var out = factory.arrayNode();
            if (unordered != null && unordered.method() == Method.UNORDERED) {
                members(location, path, array, unordered);
                sortByText(parts);
            } else if (path.endsWith("." + MAP_PAIRS) || path.endsWith(".structuredMaps")
                    || path.endsWith(".structuredMaps[].entries")) {
                // Recorded maps have no order, but their keys must be unique.
                String key = path.endsWith(".structuredMaps") ? "path" : "key";
                var seen = new java.util.HashSet<String>();
                for (var part : parts) {
                    var id = path.endsWith("." + MAP_PAIRS) ? part.path(0) : part.path(key);
                    if (!seen.add(id.toString())) violation(location, path, "a repeated map key", null);
                }
                sortByText(parts);
            }
            parts.forEach(out::add);
            return out;
        }
        if (node.isNumber()) {
            BigDecimal value = node.decimalValue();
            return factory.textNode("#" + (value.signum() == 0 ? "0" : value.stripTrailingZeros().toString()));
        }
        return node.isTextual() ? factory.textNode("\"" + node.textValue()) : node;
    }
}
