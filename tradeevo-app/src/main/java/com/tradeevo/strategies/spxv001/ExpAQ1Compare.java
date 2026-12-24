package com.tradeevo.strategies.spxv001;

import java.io.IOException;
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HexFormat;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeSet;

import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.core.JsonToken;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.tradeevo.strategies.spxv002.FixedEntry;

/**
 * Exact comparison of recorded evidence under frozen protocol sections 2.2 and 2.3. Numbers compare by exact
 * value; there is no tolerance. Only the paths of the register below are excluded, mapped or order-free, and a
 * path is an exact dotted path with [] for an array element: there is no wildcard.
 */
final class ExpAQ1Compare {
    static final ObjectMapper JSON = FixedEntry.mapper();
    /** How run artifacts are written: instants as text, as the earlier runs recorded them. */
    static final ObjectMapper JSON_WRITER = FixedEntry.mapper()
            .disable(com.fasterxml.jackson.databind.SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);
    private static final int LIMIT = 100;

    /** C is the control replay, B a treatment against its original record, D a repeat against its first run. */
    enum Comparison { C, B, D }
    /** MAP, ORDINAL and OMIT_RECORD are the protocol's identifier, sequence and entry-selection differences. */
    enum Method { EXCLUDE, UNORDERED, SELECTION_ONLY, MAP, ORDINAL, OMIT_RECORD }
    /**
     * ACTIVE rules apply to every run. PROPOSED rules are off until an authorization record names them. WITHDRAWN
     * rules are kept in the register as history and can never apply.
     */
    enum Status { ACTIVE, PROPOSED, WITHDRAWN }
    /**
     * Where a rule comes from. PROTOCOL_EXPLICIT is named by the frozen text; PROTOCOL_CATEGORY is this
     * implementation's reading of a category of section 2.2; IMPLEMENTATION_PROPOSED is not covered by the text.
     * None of them is Coordinator acceptance of the register.
     */
    enum Basis { PROTOCOL_EXPLICIT, PROTOCOL_CATEGORY, IMPLEMENTATION_PROPOSED }

    record Rule(String id, Set<Comparison> comparisons, String path, Method method, Status status, Basis basis,
                String reason, String authority, String behaviorRelevance, String test) {}

    /** The run-specific identifiers of one side, each replaced by one fixed token wherever it occurs. */
    record Identity(String runId, String sessionRunId, String sourceCommit) {
        String map(String text) {
            String out = text;
            if (runId != null) out = out.replace(runId, "<RUN_ID>");
            if (sessionRunId != null) out = out.replace(sessionRunId, "<SESSION_RUN_ID>");
            if (sourceCommit != null) out = out.replace(sourceCommit, "<SOURCE_COMMIT>");
            return out;
        }
    }

    record Difference(String location, String path, String expected, String actual) {}

    private static final Set<Comparison> ALL = Set.of(Comparison.C, Comparison.B, Comparison.D);
    private static final Set<Comparison> C = Set.of(Comparison.C);

    private static final List<Rule> FIELD_RULES = List.of(
            new Rule("X-SESSION-JOURNAL-COUNT", Set.of(Comparison.C, Comparison.B), "session.result.journalRecords",
                    Method.EXCLUDE, Status.ACTIVE, Basis.PROTOCOL_CATEGORY, "Number of journal records; a replay writes no entry-selection records",
                    "2.2 item 3", "none: a count of evidence records", "registerExcludesOnlyListedPaths"),
            new Rule("X-RESULT-JOURNAL-COUNT", C, "result.journalRecords", Method.EXCLUDE, Status.ACTIVE, Basis.PROTOCOL_CATEGORY,
                    "Number of journal records", "2.2 item 3", "none", "registerExcludesOnlyListedPaths"),
            new Rule("X-SESSION-LIFECYCLE-ORDINAL", Set.of(Comparison.C, Comparison.B),
                    "session.finalAccounting.lifecycleOrdinal", Method.EXCLUDE, Status.ACTIVE, Basis.PROTOCOL_CATEGORY,
                    "Journal position counter", "2.2 item 3; 2.3 sequence numbers", "none: position of a record",
                    "registerExcludesOnlyListedPaths"),
            new Rule("X-DECISION-JOURNAL-ORDINAL", Set.of(Comparison.C, Comparison.B), "decision.journalOrdinal",
                    Method.EXCLUDE, Status.ACTIVE, Basis.PROTOCOL_CATEGORY, "Journal position counter", "2.2 item 3", "none",
                    "registerExcludesOnlyListedPaths"),
            new Rule("S-DECISION-ENTRY", C, "decision.entry", Method.SELECTION_ONLY, Status.ACTIVE, Basis.PROTOCOL_CATEGORY,
                    "A fixed-entry replay does not rerun entry selection. entry.reason and entry.selected are still"
                            + " compared, with the replayed reason and storedEntry", "2.2 item 4; parent 5",
                    "the selected entry and its reason stay compared", "selectionBlockStillChecksReasonAndSelected"),
            new Rule("U-ENTRY-SELECTED-STRIKES", ALL, "decision.entry.sides[].contractTrace.listing.selected.strikes[]",
                    Method.UNORDERED, Status.ACTIVE, Basis.PROTOCOL_EXPLICIT, "Strike set", "2.3 approved path 1", "none: a set",
                    "onlyListedStrikePathsAreUnordered"),
            new Rule("U-ENTRY-ASSESSED-STRIKES", ALL,
                    "decision.entry.sides[].contractTrace.listing.assessments[].listing.strikes[]", Method.UNORDERED,
                    Status.ACTIVE, Basis.PROTOCOL_EXPLICIT, "Strike set", "2.3 approved path 2", "none: a set",
                    "onlyListedStrikePathsAreUnordered"));

    /**
     * Every journal field that holds a journal position; any other number is compared as it is. Source row
     * indices (ArchiveSource.ordinal, archiveRowOrdinal) are input identity, not positions, and are not listed.
     */
    private static final List<String> ORDINAL_PATHS = List.of(
            "SourceEnvelope$Projection.input.captureOrdinal",
            "V002Session$AccountingChange.input.lifecycleOrdinal",
            "V002Session$AdvanceEvidence.input.attemptOrdinal",
            "V002Session$AdvanceEvidence.input.lastJournalOrdinal",
            "V002Session$ExitStart.input.lifecycleOrdinal",
            "V002Session$FeeAssociation.input.accountingOrdinal",
            "V002Session$FeeAssociation.input.firstRecordedFill.accountingOrdinal",
            "V002Session$LifecycleIdentity.input.journalOrdinal",
            "V002Session$LifecycleIdentity.input.timerOrdinals[]",
            "V002Session$PostExitPath.input.start.lifecycleOrdinal",
            "V002Session$ProjectionBoundary.input.attemptOrdinal",
            "V002Session$ReconciliationRecord.input.journalOrdinal",
            "V002Session$ReconciliationRecord.input.previousOrderSubmissionBoundary",
            "V002Session$ReconciliationRecord.input.timerOrdinals[]",
            "V002Session$RecordedOrderEvent.input.lifecycleOrdinal",
            "V002Session$RecordedOrderEvent.input.submissionCause.lifecycleOrdinal",
            "V002Session$RecordedOrderEvent.input.submissionCause.submissionBoundaryOrdinal",
            "V002Session$SessionQuality.input.rawDispositions[].journalOrdinal",
            "V002Session$TerminalAccounting.input.ledger.lifecycleOrdinal",
            "V002Session$TerminalFeeEvidence.input.terminalOrdinal",
            "V002Session$WindowAttempt.input.ordinal");

    /** Every journal field recorded from the listing's strike set, outside the two paths section 2.3 names. */
    private static final List<String> LISTING_STRIKE_PATHS = List.of(
            "ControlledRun$Input.input.original.strikes[]",
            "ControlledRun$Input.input.projected.strikes[]",
            "SourceEnvelope$Captured.input.original.strikes[]",
            "SourceEnvelope$Projection.input.projected.history.listings[].strikes[]",
            "SourceEnvelope$Projection.input.projected.original.strikes[]",
            "SourceEnvelope$Projection.input.projected.projected.strikes[]",
            "V002Journal$ReceiptAudit.input.receipt.original.strikes[]",
            "V002Journal$ReceiptAudit.input.receipt.projected.strikes[]",
            "V002Session$WindowAttempt.input.receipts[].original.strikes[]",
            "V002Session$WindowAttempt.input.receipts[].projected.strikes[]");
    /** The journal copies of the two approved decision paths. In comparison C the whole block is selection only. */
    private static final List<String> DECISION_STRIKE_PATHS = List.of(
            "V002Session$DecisionSnapshot.input.entry.sides[].contractTrace.listing.selected.strikes[]",
            "V002Session$DecisionSnapshot.input.entry.sides[].contractTrace.listing.assessments[].listing.strikes[]",
            "V002Session$DecisionIdentity.input.snapshot.entry.sides[].contractTrace.listing.selected.strikes[]",
            "V002Session$DecisionIdentity.input.snapshot.entry.sides[].contractTrace.listing.assessments[]"
                    + ".listing.strikes[]");
    private static final String VALUATION = "journal:V002Session$ValuationAssessment",
            EXPERIMENT_IDENTITY = "journal:V002Session$ExperimentIdentity";
    private static final String EXPERIMENT_CLASS = "com.tradeevo.strategies.spxv002.V002Session$ExperimentIdentity";

    static final List<Rule> REGISTER = register();

    private static List<Rule> register() {
        var out = new ArrayList<>(FIELD_RULES);
        out.add(new Rule("M-RUN-IDENTIFIERS", ALL, "runId, sessionRun.id, binding.identity.implementation",
                Method.MAP, Status.ACTIVE, Basis.PROTOCOL_CATEGORY, "Run-specific identifiers, each replaced one to one by a fixed token",
                "2.2 items 1 and 2", "none", "identifiersMapOneToOneAndNothingElse"));
        for (var path : ORDINAL_PATHS)
            out.add(new Rule("O-" + path, Set.of(Comparison.C, Comparison.D), "journal:" + path, Method.ORDINAL,
                    Status.ACTIVE, Basis.PROTOCOL_CATEGORY,
                    "Journal position of another record; compared as the aligned record it points to",
                    "2.2 item 3; 2.3 sequence numbers", "none: the pointed-to records are compared themselves",
                    "ordinalsCompareAsTheRecordTheyPointTo"));
        for (var path : List.of("V002Session$DecisionSnapshot.input.entry",
                "V002Session$DecisionIdentity.input.snapshot.entry"))
            out.add(new Rule("S-" + path, C, "journal:" + path, Method.SELECTION_ONLY, Status.ACTIVE,
                    Basis.PROTOCOL_CATEGORY, "Entry-selection diagnostics in the journal copy of a decision;"
                            + " a replay writes null",
                    "2.2 item 4", "the recorded reason and stored entry stay compared",
                    "selectionDiagnosticsInJournalsAreNotCompared"));
        out.add(new Rule("R-ENTRY-VALUATION", C, VALUATION, Method.OMIT_RECORD, Status.ACTIVE, Basis.PROTOCOL_CATEGORY,
                "Reference-only valuations at decisions up to the recorded entry decision: candidate selection",
                "2.2 item 4", "before any position; MODEL snapshots stay compared through preparation and decisions",
                "onlyDeclaredRecordsMayBeOneSided"));
        out.add(new Rule("R-ENTRY-MATCH-ADVANCE", C, "journal:V002Session$WindowAttempt", Method.OMIT_RECORD,
                Status.WITHDRAWN, Basis.IMPLEMENTATION_PROPOSED,
                "Withdrawn: the replay now steps the clock at the original entry orders' instants, so the records it"
                        + " would have omitted are written and compared", "none needed",
                "none: nothing is omitted", "theWithdrawnEmptyStepRuleCannotBeSwitchedOn"));
        out.add(new Rule("R-EXPERIMENT-IDENTITY", C, EXPERIMENT_IDENTITY, Method.OMIT_RECORD, Status.PROPOSED,
                Basis.IMPLEMENTATION_PROPOSED,
                "Replay-only record naming the experiment and arm, omitted only after its contents are validated",
                "not named by 2.2; needs Coordinator acceptance", "none: identity only",
                "theExperimentRecordIsValidatedBeforeItMayBeOmitted"));
        int number = 0;
        for (var path : LISTING_STRIKE_PATHS)
            out.add(setRule(++number, Set.of(Comparison.C, Comparison.D), path));
        for (var path : DECISION_STRIKE_PATHS)
            out.add(setRule(++number, Set.of(Comparison.D), path));
        return List.copyOf(out);
    }

    private static Rule setRule(int number, Set<Comparison> comparisons, String path) {
        return new Rule("J-SET-" + (number < 10 ? "0" : "") + number, comparisons, "journal:" + path, Method.UNORDERED,
                Status.PROPOSED, Basis.IMPLEMENTATION_PROPOSED,
                "Listing.strikes is a Java Set whose iteration order differs between processes",
                "2.3 allows set equality on two decision paths only; needs a protocol amendment",
                "none: no consumer depends on the order", "setOrderIsFreeOnlyOnAcceptedExactPaths");
    }

    private final Comparison comparison;
    private final Map<String, Rule> rules = new LinkedHashMap<>();
    private final Identity expected, actual;
    private final List<Difference> differences = new ArrayList<>();

    ExpAQ1Compare(Comparison comparison, Identity expected, Identity actual, Set<String> acceptedProposed) {
        this.comparison = comparison;
        this.expected = expected;
        this.actual = actual;
        for (var rule : REGISTER)
            if (rule.comparisons().contains(comparison)
                    && (rule.status() == Status.ACTIVE
                    || rule.status() == Status.PROPOSED && acceptedProposed.contains(rule.id())))
                rules.put(rule.path(), rule);
    }

    List<Difference> differences() { return List.copyOf(differences); }
    boolean matches() { return differences.isEmpty(); }

    /** Compares one record; root is session, decision, preparation, binding, result or journal:RecordType. */
    ExpAQ1Compare record(String location, String root, JsonNode expectedNode, JsonNode actualNode) {
        if (root.equals("decision") && rules.containsKey("decision.entry")) {
            checkSelection(location, expectedNode, actualNode);
        }
        compare(location, root, expectedNode, actualNode);
        return this;
    }

    private void checkSelection(String location, JsonNode reference, JsonNode replayed) {
        var entry = reference.path("entry");
        var replay = replayed.path("entry");
        if (!replay.isMissingNode() && !replay.isNull()) add(location, "decision.entry(replayed)", null, replay);
        if (entry.isMissingNode() || entry.isNull()) return;
        compare(location, "decision.entry.reason", entry.path("reason"), replayed.path("reason"));
        var selected = entry.path("selected");
        if (!selected.isMissingNode() && !selected.isNull())
            compare(location, "decision.entry.selected", selected, replayed.path("storedEntry"));
    }

    /** NaN and the infinities have no exact value; they are recorded, and compared, as their text. */
    private static JsonNode recorded(JsonNode node) {
        return node != null && (node.isDouble() || node.isFloat()) && !Double.isFinite(node.doubleValue())
                ? JSON.getNodeFactory().textNode(node.asText()) : node;
    }

    private void compare(String location, String path, JsonNode a, JsonNode b) {
        if (differences.size() >= LIMIT) return;
        a = recorded(a);
        b = recorded(b);
        var rule = rules.get(path);
        if (rule != null && rule.method() != Method.UNORDERED) return;
        if (a == null || b == null || a.isMissingNode() || b.isMissingNode()) {
            if (!empty(a) || !empty(b)) add(location, path, a, b);
        } else if (a.isObject() && b.isObject()) {
            var keys = new TreeSet<String>();
            a.fieldNames().forEachRemaining(keys::add);
            b.fieldNames().forEachRemaining(keys::add);
            for (var key : keys) compare(location, path + "." + key, a.get(key), b.get(key));
        } else if (a.isArray() && b.isArray()) {
            if (a.size() != b.size()) {
                add(location, path + ".length", JSON.getNodeFactory().numberNode(a.size()),
                        JSON.getNodeFactory().numberNode(b.size()));
                return;
            }
            var unordered = rules.get(path + "[]");
            var left = elements(a, unordered, expected);
            var right = elements(b, unordered, actual);
            for (int i = 0; i < left.size(); i++) compare(location, path + "[]", left.get(i), right.get(i));
        } else if (a.isNumber() && b.isNumber()) {
            if (a.decimalValue().compareTo(b.decimalValue()) != 0) add(location, path, a, b);
        } else if (a.isTextual() && b.isTextual()) {
            if (!expected.map(a.textValue()).equals(actual.map(b.textValue()))) add(location, path, a, b);
        } else if (!a.equals(b)) {
            add(location, path, a, b);
        }
    }

    private static boolean empty(JsonNode node) {
        return node == null || node.isMissingNode() || node.isNull();
    }

    private static List<JsonNode> elements(JsonNode array, Rule unordered, Identity identity) {
        List<JsonNode> out = new ArrayList<>(array.size());
        array.forEach(out::add);
        if (unordered != null && unordered.method() == Method.UNORDERED)
            out.sort((x, y) -> canonical(x, identity).compareTo(canonical(y, identity)));
        return out;
    }

    private static String canonical(JsonNode node, Identity identity) {
        node = recorded(node);
        if (node.isNumber()) return node.decimalValue().stripTrailingZeros().toPlainString();
        if (node.isTextual()) return identity.map(node.textValue());
        return node.toString();
    }

    private void add(String location, String path, JsonNode a, JsonNode b) {
        differences.add(new Difference(location, path, show(a), show(b)));
    }

    private static String show(JsonNode node) {
        if (node == null || node.isMissingNode()) return "<absent>";
        String text = node.toString();
        return text.length() > 300 ? text.substring(0, 300) + "..." : text;
    }

    /** The session row and every decision row of one date. */
    void rows(ExpAQ1Evidence.Records expectedRecords, ExpAQ1Evidence.Records actualRecords, java.time.LocalDate date) {
        record("session", "session", expectedRecords.row(date), actualRecords.row(date));
        var a = expectedRecords.decisions(date);
        var b = actualRecords.decisions(date);
        if (a.size() != b.size())
            differences.add(new Difference("decisions", "decision.count", "" + a.size(), "" + b.size()));
        else for (int i = 0; i < a.size(); i++)
            record("decision " + a.get(i).path("nominal").asText(), "decision", a.get(i), b.get(i));
    }

    /** Preparation, binding, result and journal, for comparisons with direct journal evidence. */
    void artifacts(ExpAQ1Evidence.Records expectedRecords, ExpAQ1Evidence.Records actualRecords, java.time.LocalDate date)
            throws IOException {
        var names = Map.of("preparation", "v001-preparation", "binding", "v002-binding", "result", "v002-result");
        for (var root : List.of("preparation", "binding", "result"))
            record(root, root, JSON.readTree(expectedRecords.artifact(date, names.get(root)).toFile()),
                    JSON.readTree(actualRecords.artifact(date, names.get(root)).toFile()));
        var entry = expectedRecords.row(date).path("position").path("entryDecision").asText(null);
        journals(expectedRecords.artifact(date, "v002-journal"), actualRecords.artifact(date, "v002-journal"), entry);
    }

    static List<Map<String, Object>> registerDocument() {
        return REGISTER.stream().map(rule -> {
            Map<String, Object> out = new LinkedHashMap<>();
            out.put("id", rule.id());
            out.put("comparisons", rule.comparisons().stream().sorted().map(Enum::name).toList());
            out.put("fieldPath", rule.path());
            out.put("method", rule.method().name());
            out.put("status", rule.status().name());
            out.put("basis", rule.basis().name());
            out.put("coordinatorAccepted", false);
            out.put("reason", rule.reason());
            out.put("authority", rule.authority());
            out.put("behaviorRelevance", rule.behaviorRelevance());
            out.put("controlledTest", rule.test());
            return out;
        }).toList();
    }

    static String registerSha256() {
        try {
            return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256")
                    .digest(JSON.writeValueAsBytes(registerDocument())));
        } catch (IOException | NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
    }

    /** The key under which a typed map holds its key and value pairs. */
    private static final String MAP_PAIRS = "#map";

    // Journals: up to gigabytes, so they are streamed one record at a time.

    interface RecordVisitor {
        void visit(long index, ObjectNode record) throws IOException;
    }

    static void stream(Path journal, RecordVisitor visitor) throws IOException {
        try (JsonParser parser = JSON.createParser(Files.newInputStream(journal))) {
            if (parser.nextToken() != JsonToken.START_ARRAY) throw new IOException("Not a journal: " + journal);
            long index = 0;
            while (parser.nextToken() == JsonToken.START_OBJECT) visitor.visit(index++, JSON.readTree(parser));
        }
    }

    static String type(JsonNode record) {
        String name = record.path("inputType").asText();
        return name.substring(name.lastIndexOf('.') + 1);
    }

    /** What alignment needs of one record. */
    private record Entry(long index, long ordinal, String type, String nominal) {}

    /**
     * Records are paired in order within their type, and the pairs must keep the same interleaving. A journal
     * position held in a registered field compares as the pair it points to. Everything else is compared.
     */
    void journals(Path expectedJournal, Path actualJournal) throws IOException {
        journals(expectedJournal, actualJournal, null);
    }

    void journals(Path expectedJournal, Path actualJournal, String entryNominal) throws IOException {
        var a = entries(expectedJournal);
        var b = entries(actualJournal);
        var omittedA = omittedFromExpected(a, entryNominal);
        var omittedB = new java.util.HashSet<Long>();
        if (comparison == Comparison.C) validateExperimentRecord(expectedJournal, actualJournal, a, b, omittedB);
        var left = byType(a, omittedA);
        var right = byType(b, omittedB);
        var types = new TreeSet<String>(left.keySet());
        types.addAll(right.keySet());
        Map<Long, Integer> expectedPairs = new java.util.HashMap<>(), actualPairs = new java.util.HashMap<>();
        Map<Long, Long> expectedOrdinals = new java.util.HashMap<>(), actualOrdinals = new java.util.HashMap<>();
        List<long[]> pairs = new ArrayList<>();
        for (var type : types) {
            var x = left.getOrDefault(type, List.of());
            var y = right.getOrDefault(type, List.of());
            if (x.size() != y.size())
                differences.add(new Difference("journal", "journal:" + type + ".count", "" + x.size(), "" + y.size()));
            for (int i = 0; i < Math.min(x.size(), y.size()); i++)
                pairs.add(new long[] {x.get(i).index(), y.get(i).index(), x.get(i).ordinal(), y.get(i).ordinal()});
        }
        pairs.sort(java.util.Comparator.comparingLong(p -> p[0]));
        long previous = -1;
        for (int i = 0; i < pairs.size(); i++) {
            var pair = pairs.get(i);
            if (pair[1] < previous && differences.size() < LIMIT)
                differences.add(new Difference("journal record " + pair[0] + " / " + pair[1], "journal.order", "", ""));
            previous = pair[1];
            expectedPairs.put(pair[0], i);
            actualPairs.put(pair[1], i);
            expectedOrdinals.put(pair[2], (long) i);
            actualOrdinals.put(pair[3], (long) i);
        }
        var first = digests(expectedJournal, expected, expectedPairs, expectedOrdinals);
        var second = digests(actualJournal, actual, actualPairs, actualOrdinals);
        for (int i = 0; i < pairs.size() && differences.size() < LIMIT; i++)
            if (!first[i].equals(second[i]))
                differences.add(new Difference("journal record " + pairs.get(i)[0] + " / " + pairs.get(i)[1],
                        "journal:" + first[i].type(), first[i].digest(), second[i].digest()));
    }

    private static Map<String, List<Entry>> byType(List<Entry> entries, Set<Long> omitted) {
        Map<String, List<Entry>> out = new LinkedHashMap<>();
        for (var entry : entries)
            if (!omitted.contains(entry.index())) out.computeIfAbsent(entry.type(), t -> new ArrayList<>()).add(entry);
        return out;
    }

    /**
     * The replay of the control writes one record naming the experiment and arm, and the control writes none. It is
     * checked field by field; only a valid one may be omitted, and only under its accepted rule. Whether it is valid
     * says nothing about behavioral equivalence, which the other records carry.
     */
    private void validateExperimentRecord(Path expectedJournal, Path actualJournal, List<Entry> reference,
                                          List<Entry> replay, Set<Long> omitted) throws IOException {
        var found = replay.stream().filter(e -> ("journal:" + e.type()).equals(EXPERIMENT_IDENTITY))
                .map(Entry::index).collect(java.util.stream.Collectors.toSet());
        var inReference = reference.stream().anyMatch(e -> ("journal:" + e.type()).equals(EXPERIMENT_IDENTITY));
        if (found.isEmpty() && !inReference) return;
        var valid = new ArrayList<Long>();
        stream(actualJournal, (index, record) -> {
            if (!found.contains(index)) return;
            var input = record.path("input");
            var wanted = JSON.createObjectNode().put("experiment", ExpAQ1Plan.EXPERIMENT);
            // The journal has no typed form for the arm enum: it stores the name under this marker.
            wanted.putObject("arm").put("captureStatus", "UNSUPPORTED")
                    .put("type", "com.tradeevo.strategies.spxv002.ExitArm").put("detail", "A0_CONTROL");
            if (EXPERIMENT_CLASS.equals(record.path("inputType").asText()) && wanted.equals(input)
                    && "R6".equals(record.path("requirement").asText())
                    && "MODELED".equals(record.path("evidence").asText())
                    && empty(record.get("visibleAt")) && empty(record.get("runtimeSequence"))
                    && empty(record.get("occurred")) && empty(record.get("providerSequence"))
                    && record.path("schemaVersion").asInt() == 2 && record.path("structuredMaps").isArray()
                    && record.path("structuredMaps").isEmpty()
                    && typedExperiment(record.path("typedEvidence")))
                valid.add(index);
        });
        if (inReference || found.size() != 1 || valid.size() != 1)
            differences.add(new Difference("journal", EXPERIMENT_IDENTITY + ".metadata",
                    "one valid record in the replay and none in the reference",
                    found.size() + " in the replay, " + valid.size() + " valid, reference " + inReference));
        else if (rules.containsKey(EXPERIMENT_IDENTITY)) omitted.add(valid.getFirst());
    }

    /** The typed copy of the record must say what its input says. */
    private static boolean typedExperiment(JsonNode typed) {
        if (typed.isMissingNode() || typed.isNull()) return false;
        var tree = typedTree(typed);
        return ExpAQ1Plan.EXPERIMENT.equals(tree.path("experiment").asText())
                && "A0_CONTROL".equals(tree.path("arm").asText());
    }

    /** The reference valuations of entry selection, which a fixed-entry replay does not write. */
    private Set<Long> omittedFromExpected(List<Entry> reference, String entryNominal) {
        var out = new java.util.HashSet<Long>();
        if (rules.containsKey(VALUATION) && entryNominal != null) {
            var last = java.time.LocalTime.parse(entryNominal);
            for (var e : reference)
                if (("journal:" + e.type()).equals(VALUATION) && e.nominal() != null
                        && !java.time.LocalTime.parse(e.nominal()).isAfter(last)) out.add(e.index());
        }
        return out;
    }

    private static List<Entry> entries(Path journal) throws IOException {
        List<Entry> out = new ArrayList<>();
        stream(journal, (index, record) -> {
            String type = type(record);
            out.add(new Entry(index, record.path("ordinal").asLong(), type, type.equals("V002Session$ValuationAssessment")
                    ? record.path("input").path("decision").path("nominal").asText(null) : null));
        });
        return out;
    }

    private record Digest(String type, String digest) {
        @Override public boolean equals(Object other) {
            return other instanceof Digest d && digest.equals(d.digest);
        }
        @Override public int hashCode() { return digest.hashCode(); }
    }

    private Digest[] digests(Path journal, Identity identity, Map<Long, Integer> pairs, Map<Long, Long> ordinals)
            throws IOException {
        var out = new Digest[pairs.size()];
        stream(journal, (index, record) -> {
            var at = pairs.get(index);
            if (at == null) return;
            String type = type(record);
            String root = "journal:" + type;
            record.remove("ordinal");
            var typed = record.remove("typedEvidence");
            if (typed != null && !typed.isNull()) record.set("input#typed", typedTree(typed));
            // A map held by an entry-selection block is part of that block.
            if (record.get("structuredMaps") instanceof ArrayNode maps)
                for (int i = maps.size() - 1; i >= 0; i--) {
                    var path = root + "." + maps.get(i).path("path").asText();
                    if (rules.values().stream().anyMatch(r -> r.method() == Method.SELECTION_ONLY
                            && (path.equals(r.path()) || path.startsWith(r.path() + "."))))
                        maps.remove(i);
                }
            var text = new StringBuilder();
            write(text, root, record, identity, ordinals);
            out[at] = new Digest(type, sha256(text));
        });
        return out;
    }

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
        if (value.isTextual() && (type.endsWith(".Long") || type.endsWith(".Integer") || type.endsWith(".BigDecimal")
                || type.equals("long") || type.equals("int")))
            return factory.numberNode(new BigDecimal(value.textValue()));
        return value.isMissingNode() ? factory.textNode(kind) : value;
    }

    private static String sha256(CharSequence text) {
        try {
            return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256")
                    .digest(text.toString().getBytes(StandardCharsets.UTF_8)));
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
    }

    /** SHA-256 of the record's canonical form: sorted keys, exact numbers, identifiers mapped, listed sets sorted. */
    String digest(String root, JsonNode node, Identity identity) {
        var text = new StringBuilder();
        write(text, root, node, identity, Map.of());
        return sha256(text);
    }

    private void write(StringBuilder out, String path, JsonNode node, Identity identity, Map<Long, Long> ordinals) {
        var rule = rules.get(path);
        node = recorded(node);
        if (rule != null && (rule.method() == Method.EXCLUDE || rule.method() == Method.SELECTION_ONLY)) return;
        if (node instanceof ObjectNode object) {
            var keys = new TreeSet<String>();
            object.fieldNames().forEachRemaining(keys::add);
            out.append('{');
            for (var key : keys) {
                out.append(key.length()).append(':').append(key);
                // The typed copy of the input is read under the input's own paths.
                write(out, path + "." + (key.equals("input#typed") ? "input" : key), object.get(key), identity,
                        ordinals);
            }
            out.append('}');
        } else if (node instanceof ArrayNode array) {
            var unordered = rules.get(path + "[]");
            // Recorded maps: the typed pairs, the structured map list and its entries. Keys are unique, so sorting
            // whole elements compares exact keys with exact values and hides no missing, extra or repeated one.
            boolean mapping = path.endsWith("." + MAP_PAIRS) || path.endsWith(".structuredMaps")
                    || path.endsWith(".structuredMaps[].entries");
            out.append('[');
            if (mapping || unordered != null && unordered.method() == Method.UNORDERED) {
                List<String> parts = new ArrayList<>();
                for (var element : array) {
                    var part = new StringBuilder();
                    write(part, path + "[]", element, identity, ordinals);
                    parts.add(part.toString());
                }
                Collections.sort(parts);
                parts.forEach(p -> out.append(p).append(','));
            } else for (var element : array) {
                write(out, path + "[]", element, identity, ordinals);
                out.append(',');
            }
            out.append(']');
        } else if (node.isNumber() && rule != null && rule.method() == Method.ORDINAL) {
            var pair = ordinals.get(node.longValue());
            out.append(pair == null ? "unaligned " + node.longValue() : "record " + pair);
        } else if (node.isNumber()) {
            BigDecimal value = node.decimalValue();
            out.append('#').append(value.signum() == 0 ? "0" : value.stripTrailingZeros().toString());
        } else if (node.isTextual()) {
            String mapped = identity.map(node.textValue());
            out.append('"').append(mapped.length()).append(':').append(mapped);
        } else {
            out.append(node);
        }
    }
}
