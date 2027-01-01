package com.tradeevo.strategies.spxv001;

import java.io.IOException;
import java.time.Instant;
import java.time.LocalTime;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.TreeSet;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.tradeevo.strategies.spxv002.ControlledRun;
import com.tradeevo.strategies.spxv002.HistoricalObservations;
import com.tradeevo.strategies.spxv002.JournalEvidenceCheck;
import com.tradeevo.strategies.spxv002.V002Journal;
import com.tradeevo.strategies.spxv002.V002Session;

/**
 * Supplement C3 sections 4 and 5: the clock records a treatment replay adds at an entry order's first match.
 * {@link #derive} states, from original records and original inputs alone, which instants must hold an added pair;
 * it never reads a corrected journal. {@link #pairs} then validates the corrected journal against that set. The
 * original journal is read by neither.
 */
final class ExpAQ1Clock {
    static final String EXPECTED_TYPE = "EXP_V002_A_Q1_C3_EXPECTED_ADDED_SET";
    static final String RECONCILED = "RECONCILED", FAILED = "FAILED";
    static final String ATTEMPT = V002Session.WindowAttempt.class.getName();
    static final String EVIDENCE = V002Session.AdvanceEvidence.class.getName();

    private static final List<String> HEADER_NULLS = List.of("visibleAt", "runtimeSequence", "occurred",
            "providerSequence");
    private static final Set<String> ATTEMPT_FIELDS = Set.of("ordinal", "requestedWatermark", "previousWatermark",
            "previousReceiptSequence", "earlierIncompleteAttempt", "receipts");
    private static final List<String> EVIDENCE_NULLS = List.of("attempt", "forwardWatermark", "closure",
            "failureType", "failureMessage", "partialLifecycle", "partialCaptureFailure");
    private static final Set<String> EVIDENCE_FIELDS = Set.of("attemptOrdinal", "requestedWatermark", "attempt",
            "stage", "disposition", "journaledReceipts", "projectionProcessedReceipts", "recognizedProjections",
            "lastJournalOrdinal", "journalReceiptSequence", "lastReceiptSequence", "sessionWatermark",
            "forwardWatermark", "lifecycleWatermark", "lifecycleState", "nextDecision", "closure", "failureType",
            "failureMessage", "pendingTransitions", "partialLifecycle", "partialCaptureFailure");

    private ExpAQ1Clock() {}

    // ---------------------------------------------------------------- the expected set, C3 section 4

    /**
     * Kind C: the instants at which the original preparation made an input available, exactly the inputs
     * HistoricalRun hands the driver. Availability only; observation and label times schedule nothing.
     */
    static Set<Instant> inputTimes(JsonNode raw, V001HistoricalInputs.Prepared prepared) {
        var out = new TreeSet<Instant>();
        for (var listing : prepared.history().listings()) out.add(listing.available());
        for (var snapshot : prepared.history().snapshots()) out.add(snapshot.completed());
        if (prepared.settlement() != null) out.add(prepared.settlement().available());
        if (raw != null && prepared.day().day() == SessionInputs.Day.NORMAL) {
            var projection = HistoricalObservations.project(raw, prepared.day(), new V002Journal(),
                    com.tradeevo.strategies.spxv002.V002Inputs.Evidence.MODELED);
            // Bars and readings arrive as the prepared history makes them available, not as a projection of the
            // archive alone would: the run projects the archive over that history.
            for (var bar : prepared.history().bars()) out.add(bar.available());
            for (var point : prepared.history().vix()) out.add(point.available());
            for (var row : HistoricalObservations.archiveObservations(prepared.day(), projection.addRows(), null))
                if (row.modeledVisibility() != null) out.add(row.modeledVisibility());
        }
        return out;
    }

    /**
     * The expected added set of one session from its original session record, decision records and input
     * availability instants. Anything that leaves a first match unclassifiable stops.
     */
    static ObjectNode derive(String unit, JsonNode session, List<JsonNode> decisions, Set<Instant> inputs) {
        try {
            return derived(unit, session, decisions, inputs);
        } catch (IOException | IllegalArgumentException | java.time.DateTimeException bad) {
            throw new IllegalStateException("STOP: C3 UNRESOLVED_SCHEDULING_EVIDENCE " + unit + ": " + bad.getMessage(),
                    bad);
        }
    }

    private static ObjectNode derived(String unit, JsonNode session, List<JsonNode> decisions, Set<Instant> inputs)
            throws IOException {
        var accounting = session.path("finalAccounting");
        if (accounting.isNull())
            throw unresolved(unit, "LIFECYCLE_NULL: finalAccounting is null (lifecycleOrdinal NOT_APPLICABLE) and no"
                    + " other authorized original record establishes the entry orders");
        if (!accounting.isObject() || !accounting.path("orders").isArray())
            throw unresolved(unit, "no final accounting order list");
        if (inputs == null || inputs.isEmpty()) throw unresolved(unit, "no input availability instants");
        var binding = session.path("result").path("binding");
        var day = new SessionInputs.CalendarDay(
                java.time.LocalDate.parse(text(unit, binding.path("context").path("day"), "date")),
                SessionInputs.Day.valueOf(text(unit, binding.path("context").path("day"), "day")));
        var config = ExpAQ1Compare.JSON.treeToValue(binding.path("configuration"), HistoricalRunConfig.class);
        if (config == null) throw unresolved(unit, "no recorded run configuration");
        Instant horizon = instant(unit, binding, "horizon"), close = day.at(SessionInputs.CLOSE);

        var grid = grid(day);
        var cutoffs = new TreeSet<>(grid.values());
        for (var decision : decisions)
            if (!cutoffs.contains(instant(unit, decision, "cutoff")))
                throw unresolved(unit, "a retained decision cutoff is off the grid: " + decision.path("cutoff"));

        Map<Long, List<Instant>> fills = new LinkedHashMap<>();
        for (var fill : accounting.path("fills"))
            fills.computeIfAbsent(fill.required("orderId").longValue(), id -> new ArrayList<>())
                    .add(instant(unit, fill, "occurred"));

        var reports = new TreeSet<Instant>();
        var expiries = new TreeSet<Instant>();
        var closing = new TreeSet<Instant>();
        var first = new TreeMap<Instant, List<Long>>();
        var entryExpiries = new TreeSet<Instant>();
        Instant firstSubmission = null, lastReport = null;
        var entries = ExpAQ1Compare.JSON.createArrayNode();
        for (var row : accounting.path("orders")) {
            var order = row.path("order");
            long id = order.required("id").longValue();
            Instant submitted = instant(unit, order, "submitted"), expiry = instant(unit, order, "validUntil"),
                    reported = instant(unit, row, "finalAt");
            Instant cancelled = row.path("cancellationAt").isNull() ? null : instant(unit, row, "cancellationAt");
            var own = fills.getOrDefault(id, List.of());
            Instant match = submitted.plus(config.firstMatchDelay());
            reports.add(reported);
            // The expiry timer fires only for an order still unfinal then.
            if (!expiry.isAfter(reported)) expiries.add(expiry);
            if (!"SELL_LIMIT".equals(order.required("action").asText())) {
                Instant boundary = expiry.isBefore(close) ? expiry : close;
                if (match.isBefore(boundary) && match.isBefore(reported)
                        && (cancelled == null || !cancelled.isBefore(match))) closing.add(match);
                if (!boundary.isAfter(reported)) closing.add(boundary);
                continue;
            }
            String outcome;
            if (!own.isEmpty() && own.stream().allMatch(match::equals) && match.isBefore(expiry)
                    && match.isBefore(reported) && !expiry.isBefore(reported)) outcome = "FILLED_AT_FIRST_MATCH";
            else if (own.isEmpty() && expiry.equals(cancelled) && match.isBefore(expiry) && expiry.isBefore(reported))
                outcome = "EXPIRED_UNFILLED";
            else throw unresolved(unit, "UNCOVERED_ORDER_OUTCOME: entry order " + id
                    + " neither filled at its first match nor expired unfilled");
            first.computeIfAbsent(match, m -> new ArrayList<>()).add(id);
            entryExpiries.add(expiry);
            if (firstSubmission == null || submitted.isBefore(firstSubmission)) firstSubmission = submitted;
            if (lastReport == null || reported.isAfter(lastReport)) lastReport = reported;
            entries.addObject().put("id", id).put("submitted", submitted.toString()).put("expiry", expiry.toString())
                    .put("reported", reported.toString()).put("outcome", outcome).put("first", match.toString());
        }

        var kinds = new LinkedHashMap<String, Set<Instant>>();
        kinds.put("A", cutoffs);
        kinds.put("B", reports);
        kinds.put("C", new TreeSet<>(inputs));
        kinds.put("D", expiries);
        kinds.put("E", new TreeSet<>(List.of(close, horizon)));
        kinds.put("F", closing);
        // Kind G: the original source establishes no further scheduling dependency.
        kinds.put("G", new TreeSet<>());

        var out = ExpAQ1Compare.JSON.createObjectNode();
        out.put("recordType", EXPECTED_TYPE);
        out.put("unit", unit);
        out.put("date", day.date().toString());
        out.put("originalRunId", session.required("runId").asText());
        out.put("firstMatchDelay", config.firstMatchDelay().toString());
        out.set("entryOrders", entries);
        var scheduled = out.putObject("scheduled");
        kinds.forEach((kind, instants) -> {
            var list = scheduled.putArray(kind);
            instants.forEach(i -> list.add(i.toString()));
        });
        var classification = out.putArray("classification");
        int added = 0;
        for (var match : first.entrySet()) {
            var found = kinds.entrySet().stream().filter(k -> k.getValue().contains(match.getKey()))
                    .map(Map.Entry::getKey).toList();
            var row = classification.addObject().put("at", match.getKey().toString())
                    .put("class", found.isEmpty() ? "NEW" : "ALREADY_SCHEDULED");
            var sources = row.putArray("kinds");
            found.forEach(sources::add);
            var orders = row.putArray("orders");
            match.getValue().forEach(orders::add);
            if (found.isEmpty()) added += 2;
        }
        var expiring = out.putArray("entryExpiriesBeforeReport");
        for (var row : entries)
            if (Instant.parse(row.path("expiry").asText()).isBefore(Instant.parse(row.path("reported").asText())))
                expiring.add(row.path("expiry").asText());
        out.put("firstSubmission", firstSubmission == null ? null : firstSubmission.toString());
        out.put("lastEntryReport", lastReport == null ? null : lastReport.toString());
        var nominal = out.putObject("grid");
        grid.forEach((time, cutoff) -> nominal.put(time.toString(), cutoff.toString()));
        out.put("expectedAdded", added);
        return out;
    }

    /** Kind A: every cutoff, including those that produce no decision record; an early close has only the first. */
    private static Map<LocalTime, Instant> grid(SessionInputs.CalendarDay day) {
        var out = new TreeMap<LocalTime, Instant>();
        if (day.day() == SessionInputs.Day.CLOSED) return out;
        var last = day.day() == SessionInputs.Day.EARLY_CLOSE ? SessionInputs.OPEN.plusMinutes(5)
                : V002Session.LATE_CHECK;
        for (var time = SessionInputs.OPEN.plusMinutes(5); !time.isAfter(last); time = time.plusMinutes(5))
            out.put(time, day.at(time).plus(SessionInputs.Timing.R4.evaluationDelay()));
        return out;
    }

    private static IllegalStateException unresolved(String unit, String why) {
        return new IllegalStateException("STOP: C3 UNRESOLVED_SCHEDULING_EVIDENCE " + unit + ": " + why);
    }

    private static String text(String unit, JsonNode node, String field) {
        var value = node.path(field);
        if (!value.isTextual()) throw unresolved(unit, "missing " + field);
        return value.textValue();
    }

    private static Instant instant(String unit, JsonNode node, String field) throws IOException {
        var value = node.path(field);
        if (value.isMissingNode() || value.isNull()) throw unresolved(unit, "missing " + field);
        return ExpAQ1Compare.JSON.treeToValue(value, Instant.class);
    }

    static final String VALIDATED = "VALIDATED", NOT_ESTABLISHED = "NOT_ESTABLISHED";

    /**
     * C3 section 10.2: in the explanatory G7 comparison, the clock pairs the corrected run's own entry orders and
     * inputs call for, checked in its journal. Evidence for the Coordinator only: it judges nothing and never stops.
     * An affected session may have order outcomes the G6b rules do not cover; then nothing is established.
     */
    static ObjectNode explain(String unit, JsonNode session, List<JsonNode> decisions, Set<Instant> inputs,
            java.nio.file.Path journal) throws IOException {
        var out = ExpAQ1Compare.JSON.createObjectNode();
        out.put("unit", unit);
        out.put("explains", "only validated clock records and the position changes they cause; no decision, state,"
                + " order, fill, valuation or outcome; the Coordinator accepts or rejects");
        ObjectNode expected;
        try {
            expected = derive(unit, session, decisions, inputs);
        } catch (IllegalStateException unresolved) {
            out.put("status", NOT_ESTABLISHED);
            out.put("reason", unresolved.getMessage());
            return out;
        }
        var found = pairs(expected, journal);
        out.put("status", found.failures().isEmpty() ? VALIDATED : NOT_ESTABLISHED);
        out.put("expectedAdded", expected.path("expectedAdded").asInt());
        out.put("validatedAdded", found.added().size());
        out.set("pairs", ExpAQ1Compare.JSON.valueToTree(found.pairs()));
        out.set("failures", ExpAQ1Compare.JSON.valueToTree(found.failures()));
        out.set("expected", expected);
        return out;
    }

    static Set<Instant> instants(JsonNode array) {
        var out = new TreeSet<Instant>();
        array.forEach(n -> out.add(Instant.parse(n.asText())));
        return out;
    }

    static Set<Instant> newInstants(JsonNode expected) {
        var out = new TreeSet<Instant>();
        for (var row : expected.path("classification"))
            if ("NEW".equals(row.path("class").asText())) out.add(Instant.parse(row.path("at").asText()));
        return out;
    }

    // ---------------------------------------------------------------- the exact reconciliation, C3 section 5

    /** One side's rows and result document of one session. */
    record Side(JsonNode session, List<JsonNode> decisions, JsonNode result) {}

    /**
     * The journal count and the two retained positions, exactly. retained: the original result file is unavailable
     * (C2), so the original count is the one the retained session row embeds. That a position names a record of
     * the right kind is checked by the comparison's own target rules.
     */
    static ObjectNode reconcile(ObjectNode expected, Pairs pairs, Side original, boolean retained, Side corrected,
            List<Failure> failures) {
        int before = failures.size();
        failures.addAll(pairs.failures());
        var added = pairs.added();
        var out = ExpAQ1Compare.JSON.createObjectNode();

        Long originalCount = count(original.session().path("result").path("journalRecords"));
        if (!retained && !java.util.Objects.equals(originalCount, count(original.result().path("journalRecords"))))
            failures.add(new Failure("COUNT", "the original result document and session row differ"));
        Long inResult = count(corrected.result().path("journalRecords")),
                inRow = count(corrected.session().path("result").path("journalRecords"));
        if (originalCount == null) failures.add(new Failure("COUNT", "no original journal count"));
        if (inResult == null || inResult != pairs.records())
            failures.add(new Failure("COUNT", "result.journalRecords " + inResult + ", journal " + pairs.records()));
        if (inRow == null || inRow != pairs.records())
            failures.add(new Failure("COUNT", "session.result.journalRecords " + inRow + ", journal "
                    + pairs.records()));
        if (originalCount != null && pairs.records() - added.size() != originalCount)
            failures.add(new Failure("COUNT", pairs.records() + " - " + added.size() + " added is not the original "
                    + originalCount));
        out.put("originalCount", originalCount);
        out.put("originalCountSource", retained ? ExpAQ1A1.LABEL : "ORIGINAL_RESULT_DOCUMENT_AND_SESSION_ROW");
        out.put("correctedCount", pairs.records());
        out.put("expectedAdded", expected.path("expectedAdded").asInt());
        out.put("validatedAdded", added.size());
        out.put("reconciledCount", pairs.records() - added.size());

        // decision.journalOrdinal: the position of each decision's snapshot, offset by time and by position.
        var news = newInstants(expected);
        int decisions = 0;
        if (original.decisions().size() != corrected.decisions().size())
            failures.add(new Failure("DECISION_ORDINAL", "the runs have different numbers of decisions"));
        else for (int i = 0; i < corrected.decisions().size(); i++) {
            JsonNode was = original.decisions().get(i), now = corrected.decisions().get(i);
            String at = "decision " + now.path("nominal").asText();
            if (!was.path("nominal").equals(now.path("nominal")) || !was.path("cutoff").equals(now.path("cutoff"))) {
                failures.add(new Failure("DECISION_ORDINAL", at + " is not aligned in order, nominal and cutoff"));
                continue;
            }
            Long x = count(was.path("journalOrdinal")), y = count(now.path("journalOrdinal"));
            var cutoff = now.path("cutoff").isTextual() ? Instant.parse(now.path("cutoff").asText()) : null;
            if (x == null || y == null || cutoff == null) {
                failures.add(new Failure("DECISION_ORDINAL", at + " has no journal ordinal or cutoff"));
                continue;
            }
            int below = added.headSet(y).size();
            long byTime = 2 * news.stream().filter(w -> w.isBefore(cutoff)).count();
            if (added.contains(y) || y - below != x || below != byTime)
                failures.add(new Failure("DECISION_ORDINAL", at + ": corrected " + y + ", original " + x
                        + ", added before it " + below + " by position and " + byTime + " by time"));
            else decisions++;
        }
        out.put("decisionsReconciled", decisions);

        // finalAccounting.lifecycleOrdinal: the position of the lifecycle record the accounting names.
        JsonNode was = original.session().path("finalAccounting"), now = corrected.session().path("finalAccounting");
        Long x = count(was.path("lifecycleOrdinal")), z = count(now.path("lifecycleOrdinal"));
        if (was.isNull() && now.isNull()) {
            out.put("lifecycleOrdinal", "NOT_APPLICABLE");
            failures.add(new Failure("LIFECYCLE_NULL", "finalAccounting is null in both runs and no other authorized"
                    + " record establishes the entry orders"));
        } else if (was.isNull() != now.isNull()) {
            out.put("lifecycleOrdinal", FAILED);
            failures.add(new Failure("LIFECYCLE_NULL", "finalAccounting is null in one run only"));
        } else if (x == null || z == null || added.contains(z) || z - added.headSet(z).size() != x) {
            out.put("lifecycleOrdinal", FAILED);
            failures.add(new Failure("LIFECYCLE_ORDINAL", "corrected " + z + ", original " + x));
        } else out.put("lifecycleOrdinal", RECONCILED);

        out.set("pairs", ExpAQ1Compare.JSON_WRITER.valueToTree(pairs.pairs()));
        out.put("status", failures.size() == before ? RECONCILED : FAILED);
        // C3 section 11, limitation 2: disclosed with every result.
        out.put("unreflectedRecordChange", "NOT_DETECTABLE");
        out.put("originalJournalComparison", "NOT_ASSESSABLE");
        return out;
    }

    private static Long count(JsonNode node) {
        return node.isIntegralNumber() ? node.longValue() : null;
    }

    // ---------------------------------------------------------------- the observed pairs, C3 sections 4.4 to 4.6

    /** code names the rule that failed; a journal position is the corrected journal's. */
    record Failure(String code, String detail) {}

    /** added holds the ordinals of the validated records only. */
    record Pairs(long records, TreeSet<Long> added, List<Map<String, Object>> pairs, List<Failure> failures) {}

    private static final class Walk {
        final Set<Instant> added, scheduled, attempted = new TreeSet<>();
        final Map<Instant, Long> found = new TreeMap<>();
        final Map<Instant, String> grid = new TreeMap<>();
        final Map<Instant, JsonNode> orders = new TreeMap<>();
        final Instant from, to;
        final Pairs out = new Pairs(0, new TreeSet<>(), new ArrayList<>(), new ArrayList<>());
        long count;
        Instant previous, open;
        long openOrdinal;
        JsonNode receipt;
        boolean afterCompletion;

        Walk(JsonNode expected) {
            added = newInstants(expected);
            scheduled = new TreeSet<>();
            expected.path("scheduled").forEach(kind -> scheduled.addAll(instants(kind)));
            expected.path("grid").fields().forEachRemaining(
                    e -> grid.put(Instant.parse(e.getValue().asText()), e.getKey()));
            for (var row : expected.path("classification"))
                orders.put(Instant.parse(row.path("at").asText()), row.path("orders"));
            from = expected.path("firstSubmission").isTextual()
                    ? Instant.parse(expected.path("firstSubmission").asText()) : null;
            to = expected.path("lastEntryReport").isTextual()
                    ? Instant.parse(expected.path("lastEntryReport").asText()) : null;
        }

        void fail(String code, String detail) {
            if (out.failures.size() < 100) out.failures.add(new Failure(code, detail));
        }
    }

    static Pairs pairs(JsonNode expected, java.nio.file.Path correctedJournal) throws IOException {
        var walk = new Walk(expected);
        ExpAQ1Compare.stream(correctedJournal, (index, record) -> visit(walk, record));
        if (walk.open != null) walk.fail("PAIR_INCOMPLETE", "no completion evidence for " + walk.open);
        for (var instant : walk.added)
            if (!walk.found.containsKey(instant)) walk.fail("PAIR_MISSING", "no added pair at " + instant);
        for (var expiry : instants(expected.path("entryExpiriesBeforeReport")))
            if (!walk.attempted.contains(expiry))
                walk.fail("EXPIRY_ATTEMPT_MISSING", "no ordinary attempt at the entry expiry " + expiry);
        int wanted = expected.path("expectedAdded").asInt(-1);
        if (walk.out.added.size() != wanted)
            walk.fail("ADDED_COUNT", walk.out.added.size() + " validated added records, " + wanted + " expected");
        return new Pairs(walk.count, walk.out.added, walk.out.pairs, walk.out.failures);
    }

    private static void visit(Walk walk, ObjectNode record) {
        long ordinal = record.path("ordinal").asLong();
        if (ordinal != ++walk.count)
            walk.fail("ORDINAL_SEQUENCE", "ordinal " + ordinal + " at position " + walk.count);
        String type = record.path("inputType").asText();
        var input = record.path("input");
        boolean attempt = type.equals(ATTEMPT), evidence = type.equals(EVIDENCE);
        boolean added = false;
        if (walk.open != null) {
            // The completion evidence must be the very next record.
            if (evidence && walk.open.equals(at(input, "requestedWatermark"))) {
                if (checkEvidence(walk, record)) {
                    walk.out.added.add(walk.openOrdinal);
                    walk.out.added.add(ordinal);
                    walk.found.put(walk.open, walk.openOrdinal);
                    var pair = new LinkedHashMap<String, Object>();
                    pair.put("watermark", walk.open.toString());
                    pair.put("attemptOrdinal", walk.openOrdinal);
                    pair.put("evidenceOrdinal", ordinal);
                    pair.put("causingEntryOrders", walk.orders.get(walk.open));
                    walk.out.pairs.add(pair);
                }
                added = true;
            } else walk.fail("PAIR_POSITION", "the attempt of " + walk.open + " is not followed by its own evidence at "
                    + ordinal);
            walk.open = null;
        }
        if (attempt) {
            Instant watermark = at(input, "requestedWatermark");
            if (watermark == null) {
                walk.fail("ATTEMPT_INVALID", "no watermark at " + ordinal);
                return;
            }
            if (walk.previous != null && watermark.isBefore(walk.previous))
                walk.fail("WATERMARK_BACKWARD", "watermark goes backward at " + ordinal);
            if (!java.util.Objects.equals(at(input, "previousWatermark"), walk.previous))
                walk.fail("PREVIOUS_WATERMARK", "attempt " + ordinal + " does not name the preceding watermark");
            if (walk.added.contains(watermark)) {
                if (walk.found.containsKey(watermark)) walk.fail("PAIR_DUPLICATED", "a second attempt at " + watermark);
                else {
                    if (!walk.afterCompletion)
                        walk.fail("PAIR_POSITION", "the pair of " + watermark
                                + " does not directly follow a completion record");
                    checkAttempt(walk, record, watermark);
                    walk.open = watermark;
                    walk.openOrdinal = ordinal;
                }
            } else {
                if (walk.from != null && !watermark.isBefore(walk.from) && !watermark.isAfter(walk.to)
                        && !walk.scheduled.contains(watermark))
                    walk.fail("UNSCHEDULED_ATTEMPT", "an attempt at the unscheduled instant " + watermark);
                walk.attempted.add(watermark);
            }
            walk.previous = watermark;
        } else if (evidence) {
            if (!added && walk.added.contains(at(input, "requestedWatermark")))
                walk.fail("PAIR_POSITION", "completion evidence without its attempt before it at " + ordinal);
            if ("COMPLETION_RECORD".equals(input.path("stage").asText())) walk.receipt = input.get("lastReceiptSequence");
        }
        walk.afterCompletion = evidence && "COMPLETION_RECORD".equals(input.path("stage").asText())
                && "COMPLETED".equals(input.path("disposition").asText());
    }

    private static Instant at(JsonNode input, String field) {
        var value = input.path(field);
        if (!value.isTextual()) return null;
        try {
            return Instant.parse(value.textValue());
        } catch (java.time.DateTimeException bad) {
            return null;
        }
    }

    private static boolean checkHeader(Walk walk, ObjectNode record) {
        int before = walk.out.failures.size();
        String at = " in the added record " + record.path("ordinal").asLong();
        if (!"R2".equals(record.path("requirement").asText()) || !"MODELED".equals(record.path("evidence").asText())
                || !record.path("schemaVersion").isIntegralNumber() || record.path("schemaVersion").asInt() != 2)
            walk.fail("PAIR_FIELD", "requirement, evidence or schema version" + at);
        for (var field : HEADER_NULLS)
            if (!record.has(field) || !record.get(field).isNull())
                walk.fail("PAIR_FIELD", field + " is not an explicit null" + at);
        if (!record.path("structuredMaps").isArray() || !record.path("structuredMaps").isEmpty())
            walk.fail("PAIR_FIELD", "structured maps" + at);
        var defect = JournalEvidenceCheck.clockRecordDefect(record.path("inputType").asText(), record.get("input"),
                record.get("typedEvidence"));
        if (defect != null) walk.fail("PAIR_TYPED_EVIDENCE", defect + at);
        return before == walk.out.failures.size();
    }

    private static boolean names(Walk walk, JsonNode input, Set<String> expected, long ordinal) {
        var found = new TreeSet<String>();
        input.fieldNames().forEachRemaining(found::add);
        if (input.isObject() && found.equals(new TreeSet<>(expected))) return true;
        walk.fail("PAIR_FIELD", "the fields of the added record " + ordinal + " are " + found);
        return false;
    }

    private static void expect(Walk walk, JsonNode input, String field, boolean holds, long ordinal) {
        if (!holds)
            walk.fail("PAIR_FIELD", field + " is " + input.get(field) + " in the added record " + ordinal);
    }

    private static boolean isNull(JsonNode input, String field) {
        return input.has(field) && input.get(field).isNull();
    }

    private static boolean number(JsonNode value, long expected) {
        return value != null && value.isIntegralNumber() && value.longValue() == expected;
    }

    private static boolean sameReceipt(JsonNode value, JsonNode q) {
        if (value == null || q == null) return false;
        if (q.isNull()) return value.isNull();
        return number(value, q.longValue());
    }

    private static void checkAttempt(Walk walk, ObjectNode record, Instant watermark) {
        checkHeader(walk, record);
        var input = record.path("input");
        long ordinal = record.path("ordinal").asLong();
        if (!names(walk, input, ATTEMPT_FIELDS, ordinal)) return;
        expect(walk, input, "ordinal", number(input.get("ordinal"), ordinal), ordinal);
        expect(walk, input, "previousReceiptSequence", sameReceipt(input.get("previousReceiptSequence"), walk.receipt),
                ordinal);
        expect(walk, input, "earlierIncompleteAttempt", isNull(input, "earlierIncompleteAttempt"), ordinal);
        expect(walk, input, "receipts", input.path("receipts").isArray() && input.path("receipts").isEmpty(), ordinal);
    }

    /** True when the whole pair is valid: nothing failed for either of its records. */
    private static boolean checkEvidence(Walk walk, ObjectNode record) {
        long ordinal = record.path("ordinal").asLong();
        long attempt = walk.openOrdinal;
        var earlier = walk.out.failures.stream().anyMatch(f -> f.detail().endsWith("added record " + attempt)
                || f.detail().contains("added record " + attempt + " "));
        int before = walk.out.failures.size();
        checkHeader(walk, record);
        var input = record.path("input");
        if (!names(walk, input, EVIDENCE_FIELDS, ordinal)) return false;
        expect(walk, input, "attemptOrdinal", number(input.get("attemptOrdinal"), attempt), ordinal);
        expect(walk, input, "lastJournalOrdinal", number(input.get("lastJournalOrdinal"), attempt), ordinal);
        for (var field : List.of("requestedWatermark", "sessionWatermark", "lifecycleWatermark"))
            expect(walk, input, field, walk.open.equals(at(input, field)), ordinal);
        expect(walk, input, "stage", "COMPLETION_RECORD".equals(input.path("stage").asText()), ordinal);
        expect(walk, input, "disposition", "COMPLETED".equals(input.path("disposition").asText()), ordinal);
        for (var field : List.of("journaledReceipts", "projectionProcessedReceipts", "recognizedProjections"))
            expect(walk, input, field, number(input.get(field), 0), ordinal);
        for (var field : List.of("journalReceiptSequence", "lastReceiptSequence"))
            expect(walk, input, field, sameReceipt(input.get(field), walk.receipt), ordinal);
        expect(walk, input, "lifecycleState", "ENTRY_PENDING".equals(input.path("lifecycleState").asText()), ordinal);
        var next = walk.grid.entrySet().stream().filter(e -> e.getKey().isAfter(walk.open)).findFirst()
                .map(Map.Entry::getValue).orElse(null);
        expect(walk, input, "nextDecision", next == null ? isNull(input, "nextDecision")
                : input.path("nextDecision").isTextual()
                        && LocalTime.parse(input.path("nextDecision").asText()).equals(LocalTime.parse(next)), ordinal);
        expect(walk, input, "pendingTransitions",
                input.path("pendingTransitions").isArray() && input.path("pendingTransitions").isEmpty(), ordinal);
        for (var field : EVIDENCE_NULLS) expect(walk, input, field, isNull(input, field), ordinal);
        return !earlier && before == walk.out.failures.size();
    }
}
