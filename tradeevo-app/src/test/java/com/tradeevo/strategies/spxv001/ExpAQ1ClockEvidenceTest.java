package com.tradeevo.strategies.spxv001;

import static com.tradeevo.strategies.spxv001.ExampleFixture.at;
import static com.tradeevo.strategies.spxv001.ExampleFixture.bd;
import static com.tradeevo.strategies.spxv001.ExampleFixture.t;
import static org.assertj.core.api.Assertions.assertThat;

import java.io.BufferedWriter;
import java.io.IOException;
import java.io.StringWriter;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.time.Instant;
import java.time.LocalTime;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.Iterator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.NoSuchElementException;
import java.util.Set;
import java.util.TreeMap;
import java.util.TreeSet;
import java.util.UUID;
import java.util.function.Function;
import java.util.function.UnaryOperator;

import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.core.JsonToken;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.tradeevo.pricing.OptionType;
import com.tradeevo.store.RunArtifactStore;
import com.tradeevo.strategies.spxv001.SessionInputs.Day;
import com.tradeevo.strategies.spxv001.V001HistoricalInputs.*;
import com.tradeevo.strategies.spxv002.ExitArm;
import com.tradeevo.strategies.spxv002.FixedEntry;
import com.tradeevo.strategies.spxv002.HistoricalRun;
import com.tradeevo.strategies.spxv002.V002Inputs.*;
import com.tradeevo.strategies.spxv002.V002Journal;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

/**
 * Diagnostic evidence about the entry-order clock of a treatment replay, on synthetic days. It reconciles the
 * journals of a replay without and with the added wakes, record by record, and compares both with the run of the
 * whole strategy. It is test-only: Comparison B and its register are untouched. -Dexpaq1.clock=dir keeps the reports.
 */
class ExpAQ1ClockEvidenceTest {
    @TempDir Path temporary;
    static final ObjectMapper MAPPER = FixedEntry.mapper();
    static final Calendar CALENDAR =
            new Calendar("synthetic", "synthetic", Map.of(ExampleFixture.DATE, Day.NORMAL));
    /** Journal positions held in fields: each must map through the positions of the records that are present in both. */
    private static final Set<String> REFERENCES = Set.of("captureOrdinal", "attemptOrdinal", "lastJournalOrdinal",
            "journalOrdinal", "timerOrdinals", "lifecycleOrdinal", "previousOrderSubmissionBoundary",
            "accountingOrdinal", "terminalOrdinal", "submissionBoundaryOrdinal", "earlierIncompleteAttempt");

    record Scenario(String name, Function<LocalTime, String> credit, Function<LocalTime, Integer> spot,
                    Duration firstMatchDelay) {}

    private static final Function<LocalTime, Integer> FLAT = time -> 6000;
    private static final Duration ONE_SECOND = Duration.ofSeconds(1);

    static final List<Scenario> SCENARIOS = List.of(
            new Scenario("FIRST_OPPORTUNITY_FILL_HARVEST",
                    time -> time.isBefore(t("11:30")) ? "1.20" : "0.20", FLAT, ONE_SECOND),
            new Scenario("LATER_OPPORTUNITY_FILL_HOLD_TO_SETTLEMENT",
                    time -> time.isBefore(t("10:35")) ? "1.01" : "1.20", FLAT, ONE_SECOND),
            new Scenario("EXPIRIES_THEN_FILL_HARVEST", time -> time.isBefore(t("10:45")) ? "1.01"
                    : time.isBefore(t("11:30")) ? "1.20" : "0.20", FLAT, ONE_SECOND),
            new Scenario("EXPIRIES_WITHOUT_ANY_FILL", time -> "1.01", FLAT, ONE_SECOND),
            // A synthetic configuration only: the first match falls on the instant of a completed snapshot.
            new Scenario("WAKE_COINCIDES_WITH_ANOTHER_EVENT", time -> time.isBefore(t("10:35")) ? "1.01" : "1.20",
                    FLAT, Duration.ofMinutes(4)),
            new Scenario("UNDERLYING_BREAK_AFTER_FILL", time -> time.isBefore(t("11:30")) ? "1.20" : "3.50",
                    time -> time.isBefore(t("11:30")) ? 6000 : 5962, ONE_SECOND));

    private record Run(Path journal, JsonNode session, List<JsonNode> decisions) {}

    @Test void theAddedRecordsAreTheWholeDifference() throws Exception {
        var kept = System.getProperty("expaq1.clock");
        var reports = Files.createDirectories(kept == null ? temporary.resolve("reports") : Path.of(kept));
        var summary = MAPPER.createArrayNode();
        var failures = new ArrayList<String>();
        var only = System.getProperty("expaq1.scenario");
        for (var scenario : SCENARIOS) {
            if (only != null && !only.equals(scenario.name())) continue;
            var config = config(scenario.firstMatchDelay());
            var day = day(scenario, config);
            var full = run(scenario, day, config, null, "full");
            var entry = FixedEntry.from(full.session(), full.decisions());
            var wakes = wakes(full.session(), scenario.firstMatchDelay());
            for (var arm : new ExitArm[] {ExitArm.A0_CONTROL, ExitArm.A1_NO_R2, ExitArm.A2_NO_HARVEST,
                    ExitArm.A3_HOLD}) {
                var old = run(scenario, day, config, new FixedEntry.Experiment(arm, entry, "EXP-V002-A-Q1", false),
                        "without-" + arm);
                var corrected = run(scenario, day, config,
                        new FixedEntry.Experiment(arm, entry, "EXP-V002-A-Q1", true), "with-" + arm);
                var report = reconcile(old.journal(), corrected.journal(), wakes, UnaryOperator.identity());
                report.put("scenario", scenario.name()).put("arm", arm.name());
                rows(report, old, corrected);
                report.set("behaviour", behaviour(corrected));
                if (arm == ExitArm.A0_CONTROL) report.set("againstWholeStrategyRun", against(full, old, corrected));
                Files.writeString(reports.resolve(scenario.name() + "-" + arm + ".json"),
                        MAPPER.writerWithDefaultPrettyPrinter().writeValueAsString(report));
                var line = report.deepCopy();
                line.remove("insertedRecords");
                summary.add(line);
                System.out.println("CLOCK " + MAPPER.writeValueAsString(line));
                if (!report.path("unexplained").isEmpty() || !report.path("rowUnexplained").isEmpty())
                    failures.add(scenario.name() + " " + arm);
                if (scenario == SCENARIOS.getFirst() && arm == ExitArm.A1_NO_R2) {
                    var controls = negativeControls(old.journal(), corrected.journal(), wakes);
                    Files.writeString(reports.resolve("negative-controls.json"),
                            MAPPER.writerWithDefaultPrettyPrinter().writeValueAsString(controls));
                    controls.forEach(c -> {
                        if (!c.path("detected").asBoolean()) failures.add("control " + c.path("control").asText());
                    });
                }
                delete(old.journal());
                delete(corrected.journal());
            }
            delete(full.journal());
            Files.writeString(reports.resolve("summary.json"),
                    MAPPER.writerWithDefaultPrettyPrinter().writeValueAsString(summary));
        }
        assertThat(failures).isEmpty();
    }

    // ---------------------------------------------------------------- the diagnostic reconciliation

    /** The instants each entry order adds, derived from the recorded orders and the stated rule, not from the port. */
    private static Map<Instant, String> wakes(JsonNode session, Duration firstMatchDelay) {
        var out = new TreeMap<Instant, String>();
        for (var row : session.at("/finalAccounting/orders")) {
            var order = row.path("order");
            if (!"SELL_LIMIT".equals(order.path("action").asText())) continue;
            var first = Instant.parse(order.path("submitted").asText()).plus(firstMatchDelay);
            var boundary = Instant.parse(order.path("validUntil").asText());
            var available = Instant.parse(row.path("finalAt").asText());
            var cancelled = row.path("cancellationAt");
            var id = "entry order " + order.path("id").asText();
            if (first.isBefore(boundary) && first.isBefore(available)
                    && !(cancelled.isTextual() && Instant.parse(cancelled.asText()).isBefore(first)))
                out.put(first, id + " first match");
            if (boundary.isBefore(available)) out.put(boundary, id + " expiry boundary");
        }
        return out;
    }

    private static ObjectNode reconcile(Path oldJournal, Path newJournal, Map<Instant, String> wakes,
            UnaryOperator<Iterator<JsonNode>> damage) throws IOException {
        var oldWatermarks = new TreeSet<Instant>();
        var oldTypes = new TreeMap<String, Integer>();
        try (var records = records(oldJournal)) {
            while (records.hasNext()) {
                var record = records.next();
                oldTypes.merge(type(record), 1, Integer::sum);
                if (type(record).equals("WindowAttempt")) oldWatermarks.add(watermark(record));
            }
        }
        var expected = new TreeSet<>(wakes.keySet());
        expected.removeAll(oldWatermarks);

        var report = MAPPER.createObjectNode();
        var inserted = report.putArray("insertedRecords");
        var unexplained = new ArrayList<String>();
        var positions = new HashMap<Long, Long>();
        var shifts = new TreeMap<Long, Long>();
        var newTypes = new TreeMap<String, Integer>();
        var insertedAt = new TreeMap<Instant, List<String>>();
        long oldCount = 0, newCount = 0, oldSequence = 0, newSequence = 0;
        Instant[] oldClock = new Instant[2], newClock = new Instant[2];
        Instant open = null;
        try (var oldRecords = records(oldJournal); var newRecords = records(newJournal)) {
            var incoming = damage.apply(newRecords);
            while (incoming.hasNext()) {
                var next = incoming.next();
                newCount++;
                newTypes.merge(type(next), 1, Integer::sum);
                newSequence = Math.max(newSequence, next.path("runtimeSequence").asLong());
                advance(newClock, next);
                if (next.path("ordinal").asLong() != newCount)
                    unexplained.add("record out of position: " + next.path("ordinal") + " read at " + newCount);
                if (type(next).equals("WindowAttempt") && newClock[0] != null && newClock[1].isBefore(newClock[0]))
                    unexplained.add("the watermark goes backward at " + next.path("ordinal"));
                var watermark = type(next).equals("WindowAttempt") || type(next).equals("AdvanceEvidence")
                        ? watermark(next) : null;
                if (open != null && !(type(next).equals("AdvanceEvidence") && open.equals(watermark)))
                    unexplained.add("an added attempt is not followed by its own evidence at " + next.path("ordinal"));
                open = watermark != null && expected.contains(watermark) && type(next).equals("WindowAttempt")
                        ? watermark : null;
                if (watermark != null && expected.contains(watermark)) {
                    var seen = insertedAt.computeIfAbsent(watermark, x -> new ArrayList<>());
                    if (seen.contains(type(next))) unexplained.add("repeated clock record at " + watermark);
                    seen.add(type(next));
                    requireEmpty(next, unexplained);
                    var copy = ((ObjectNode) next).deepCopy();
                    copy.remove("typedEvidence");
                    copy.put("wake", wakes.get(watermark));
                    inserted.add(copy);
                    continue;
                }
                if (!oldRecords.hasNext()) {
                    unexplained.add("unexpected record " + type(next) + " at " + next.path("ordinal") + " beyond the end");
                    continue;
                }
                var was = oldRecords.next();
                oldCount++;
                oldSequence = Math.max(oldSequence, was.path("runtimeSequence").asLong());
                advance(oldClock, was);
                positions.put(was.path("ordinal").asLong(), next.path("ordinal").asLong());
                if (!type(was).equals(type(next))) {
                    unexplained.add("unexpected record " + type(next) + " where " + type(was) + " was, at "
                            + next.path("ordinal"));
                    break;
                }
                compare(type(next), was, next, positions, shifts, oldClock, newClock, unexplained);
            }
            while (oldRecords.hasNext()) {
                var was = oldRecords.next();
                oldCount++;
                unexplained.add("removed record " + type(was) + " " + was.path("ordinal"));
                if (unexplained.size() > 40) break;
            }
        }
        for (var wake : expected)
            if (!List.of("WindowAttempt", "AdvanceEvidence").equals(insertedAt.get(wake)))
                unexplained.add("expected clock records missing or misordered at " + wake);
        report.put("oldRecords", oldCount).put("newRecords", newCount)
                .put("entryWakes", wakes.size()).put("wakesAlreadyScheduled", wakes.size() - expected.size())
                .put("expectedAddedRecords", 2 * expected.size()).put("addedRecords", inserted.size())
                .put("oldMaxRuntimeSequence", oldSequence).put("newMaxRuntimeSequence", newSequence);
        var delta = new TreeMap<>(newTypes);
        oldTypes.forEach((name, n) -> delta.merge(name, -n, Integer::sum));
        delta.values().removeIf(n -> n == 0);
        report.set("typeCountDelta", MAPPER.valueToTree(delta));
        report.set("referenceShiftCounts", MAPPER.valueToTree(shifts));
        report.set("unexplained", MAPPER.valueToTree(unexplained.stream().limit(40).toList()));
        return report;
    }

    /** clock[0] is the watermark before the latest attempt's, clock[1] the latest attempt's. */
    private static void advance(Instant[] clock, JsonNode record) {
        if (!type(record).equals("WindowAttempt")) return;
        clock[0] = clock[1];
        clock[1] = watermark(record);
    }

    private static void requireEmpty(JsonNode record, List<String> unexplained) {
        var input = record.path("input");
        var attempt = input.has("attempt") ? input.path("attempt") : input;
        if (!attempt.path("receipts").isEmpty() || input.path("journaledReceipts").asInt() != 0
                || input.path("recognizedProjections").asInt() != 0)
            unexplained.add("an added clock record carries inputs: " + record.path("ordinal"));
    }

    private static void compare(String path, JsonNode was, JsonNode now, Map<Long, Long> positions,
            Map<Long, Long> shifts, Instant[] oldClock, Instant[] newClock, List<String> unexplained) {
        if (unexplained.size() > 40) return;
        if (was.isObject() && now.isObject()) {
            if (was.has("kind") && was.has("children")) {
                compare(path, plain(was), plain(now), positions, shifts, oldClock, newClock, unexplained);
                return;
            }
            var names = new TreeSet<String>();
            was.fieldNames().forEachRemaining(names::add);
            now.fieldNames().forEachRemaining(names::add);
            for (var name : names) {
                var a = was.path(name);
                var b = now.path(name);
                var at = path + "." + name;
                // Every run draws its own journal identifier; nothing else of the run's identity is set aside.
                if (name.equals("id") && path.startsWith("RunIdentity")) continue;
                // A record's own position, and the copies of it that the clock records hold.
                boolean position = REFERENCES.contains(name) || name.equals("ordinal")
                        && (!path.contains(".") || path.equals("WindowAttempt.input")
                                || path.endsWith(".typedEvidence") && path.startsWith("WindowAttempt")
                                || path.endsWith(".attempt"));
                if (position) reference(at, a, b, positions, shifts, unexplained);
                else if (name.equals("previousWatermark")) {
                    if (!equals(a, oldClock[0]) || !equals(b, newClock[0]))
                        unexplained.add(at + " is not the preceding watermark: " + a + " / " + b);
                } else compare(at, a, b, positions, shifts, oldClock, newClock, unexplained);
            }
        } else if (was.isArray() && now.isArray() && was.size() == now.size()) {
            for (int i = 0; i < was.size(); i++)
                compare(path + "[]", was.get(i), now.get(i), positions, shifts, oldClock, newClock, unexplained);
        } else if (!was.equals(now)) {
            unexplained.add(path + ": " + was + " -> " + now);
        }
    }

    private static boolean equals(JsonNode value, Instant watermark) {
        return watermark == null ? value.isNull() || value.isMissingNode()
                : value.asText().equals(watermark.toString());
    }

    private static void reference(String path, JsonNode was, JsonNode now, Map<Long, Long> positions,
            Map<Long, Long> shifts, List<String> unexplained) {
        if (was.isArray() && now.isArray() && was.size() == now.size()) {
            for (int i = 0; i < was.size(); i++)
                reference(path, was.get(i), now.get(i), positions, shifts, unexplained);
        } else if (was.isNull() || was.isMissingNode() || was.asText().equals("null")) {
            if (!was.equals(now)) unexplained.add(path + ": " + was + " -> " + now);
        } else {
            long old = Long.parseLong(was.asText());
            Long mapped = old == 0 ? Long.valueOf(0) : positions.get(old);
            if (mapped == null || mapped != Long.parseLong(now.asText()))
                unexplained.add(path + " is not the same record: " + was + " -> " + now);
            else shifts.merge(mapped - old, 1L, Long::sum);
        }
    }

    /** The journal's typed copy of an input, as the plain tree it describes. */
    private static JsonNode plain(JsonNode typed) {
        var fields = typed.path("fields");
        var children = typed.path("children");
        if (!fields.isEmpty() && fields.size() == children.size()) {
            var out = MAPPER.createObjectNode();
            for (int i = 0; i < fields.size(); i++) out.set(fields.get(i).asText(), plain(children.get(i)));
            return out;
        }
        if (!children.isEmpty()) {
            var out = MAPPER.createArrayNode();
            children.forEach(c -> out.add(c.has("children") ? plain(c) : c));
            return out;
        }
        return typed.has("value") ? typed.get("value") : typed;
    }

    /** The session and decision rows of the two replays, with journal positions mapped by the number added before. */
    private static void rows(ObjectNode report, Run old, Run corrected) {
        var added = new ArrayList<Long>();
        report.path("insertedRecords").forEach(r -> added.add(r.path("ordinal").asLong()));
        var differences = new TreeMap<String, Integer>();
        var unexplained = new ArrayList<String>();
        rows("session", old.session(), corrected.session(), added, differences, unexplained);
        assertThat(corrected.decisions()).hasSameSizeAs(old.decisions());
        for (int i = 0; i < old.decisions().size(); i++)
            rows("decision", old.decisions().get(i), corrected.decisions().get(i), added, differences, unexplained);
        report.set("rowDifferencesByPath", MAPPER.valueToTree(differences));
        report.set("rowUnexplained", MAPPER.valueToTree(unexplained.stream().limit(40).toList()));
        var counters = report.putObject("counters");
        for (var name : List.of("/result/journalRecords", "/finalAccounting/lifecycleOrdinal")) {
            counters.putArray(name).add(old.session().at(name)).add(corrected.session().at(name));
        }
        counters.putArray("decisionMaxJournalOrdinal").add(maximum(old)).add(maximum(corrected));
    }

    private static long maximum(Run run) {
        return run.decisions().stream().mapToLong(d -> d.path("journalOrdinal").asLong()).max().orElse(0);
    }

    private static void rows(String path, JsonNode was, JsonNode now, List<Long> added,
            Map<String, Integer> differences, List<String> unexplained) {
        if (was.equals(now)) return;
        if (was.isObject() && now.isObject()) {
            var names = new TreeSet<String>();
            was.fieldNames().forEachRemaining(names::add);
            now.fieldNames().forEachRemaining(names::add);
            for (var name : names)
                rows(path + "." + name, was.path(name), now.path(name), added, differences, unexplained);
            return;
        }
        if (was.isArray() && now.isArray() && was.size() == now.size()) {
            for (int i = 0; i < was.size(); i++)
                rows(path + "[]", was.get(i), now.get(i), added, differences, unexplained);
            return;
        }
        if (path.equals("session.result.sessionRun.id")) return;
        differences.merge(path, 1, Integer::sum);
        var name = path.substring(path.lastIndexOf('.') + 1).replace("[]", "");
        if (path.equals("session.result.journalRecords")) {
            if (now.asLong() != was.asLong() + added.size())
                unexplained.add(path + ": " + was + " -> " + now);
        } else if (REFERENCES.contains(name)) {
            long expected = was.asLong();
            for (long ordinal : added.stream().sorted().toList()) if (ordinal <= expected) expected++;
            if (expected != now.asLong()) unexplained.add(path + ": " + was + " -> " + now);
        } else {
            unexplained.add(path + ": " + was + " -> " + now);
        }
    }

    private static ObjectNode behaviour(Run run) {
        var out = MAPPER.createObjectNode();
        out.set("closureReason", run.session().at("/result/closure/reason"));
        var orders = out.putArray("orders");
        for (var o : run.session().at("/finalAccounting/orders"))
            orders.add(o.at("/order/action").asText() + " " + o.at("/order/submitted").asText() + " final "
                    + o.path("finalAt").asText() + " proceeds " + o.path("proceeds").asText());
        out.put("fills", run.session().at("/finalAccounting/fills").size());
        out.put("settledExposure", run.session().at("/result/closure/settledExposure").size());
        var rules = new TreeSet<String>();
        for (var d : run.decisions()) for (var e : d.at("/exit/evaluated"))
            if (!"FALSE".equals(e.path("status").asText()))
                rules.add(e.path("rule").asText() + " " + e.path("status").asText());
        out.set("ruleStatusesSeen", MAPPER.valueToTree(rules));
        return out;
    }

    /** Orders, fills, position, closure and decisions of the whole-strategy run beside both control replays. */
    private static ObjectNode against(Run full, Run old, Run corrected) throws IOException {
        var fullClock = watermarks(full.journal());
        var out = MAPPER.createObjectNode();
        for (var replay : Map.of("withoutEntryClock", old, "withEntryClock", corrected).entrySet()) {
            var run = replay.getValue();
            var side = out.putObject(replay.getKey());
            side.put("sameOrders", full.session().at("/finalAccounting/orders")
                    .equals(run.session().at("/finalAccounting/orders")));
            side.put("sameFills", full.session().at("/finalAccounting/fills")
                    .equals(run.session().at("/finalAccounting/fills")));
            side.put("samePosition", full.session().path("position").equals(run.session().path("position")));
            side.put("sameClosure", full.session().at("/result/closure").equals(run.session().at("/result/closure")));
            var different = new TreeSet<String>();
            if (full.decisions().size() != run.decisions().size()) different.add("decision count");
            else for (int i = 0; i < full.decisions().size(); i++)
                for (var field : List.of("nominal", "reason", "lifecycleState", "sides", "exit", "storedEntry",
                        "positionDiagnostics"))
                    if (!full.decisions().get(i).path(field).equals(run.decisions().get(i).path(field)))
                        different.add(field);
            side.set("decisionFieldsDiffering", MAPPER.valueToTree(different));
            var clock = watermarks(run.journal());
            var missing = new TreeSet<>(fullClock);
            missing.removeAll(clock);
            var extra = new TreeSet<>(clock);
            extra.removeAll(fullClock);
            side.set("watermarksOnlyInWholeRun", MAPPER.valueToTree(missing.stream().map(Instant::toString).toList()));
            side.set("watermarksOnlyInReplay", MAPPER.valueToTree(extra.stream().map(Instant::toString).toList()));
            side.put("sameWatermarkSequence", fullClock.equals(clock));
        }
        return out;
    }

    private static List<Instant> watermarks(Path journal) throws IOException {
        var out = new ArrayList<Instant>();
        try (var records = records(journal)) {
            while (records.hasNext()) {
                var record = records.next();
                if (type(record).equals("WindowAttempt")) out.add(watermark(record));
            }
        }
        return out;
    }

    // ---------------------------------------------------------------- negative controls

    private static List<JsonNode> negativeControls(Path old, Path corrected, Map<Instant, String> wakes)
            throws IOException {
        var out = new ArrayList<JsonNode>();
        Map<String, UnaryOperator<Iterator<JsonNode>>> controls = new LinkedHashMap<>();
        controls.put("an unrelated record is added", edit((all, i) -> {
            if (type(all.get(1)).equals("DecisionSnapshot")) all.add(1, all.get(1).deepCopy());
        }, "DecisionSnapshot"));
        controls.put("the two added records are in each other's place", moveClockRecords(wakes, false));
        controls.put("the added pair arrives one record late", moveClockRecords(wakes, true));
        controls.put("an additional order event", edit((all, i) -> all.add(1, all.get(1).deepCopy()),
                "RecordedOrderEvent"));
        controls.put("a record is removed and another added, count unchanged", edit((all, i) -> {
            all.remove(1);
            all.add(1, all.get(0).deepCopy());
        }, "DecisionSnapshot"));
        controls.put("an additional record at a watermark that is no entry wake", edit((all, i) -> {
            var copy = (ObjectNode) all.get(1).deepCopy();
            copy.withObject("/input").put("requestedWatermark", "2000-01-03T23:59:59Z");
            all.add(1, copy);
        }, "WindowAttempt"));
        for (var control : controls.entrySet()) {
            var damage = control.getValue();
            var report = reconcile(old, corrected, wakes, source -> renumbered(damage.apply(source)));
            var row = MAPPER.createObjectNode().put("control", control.getKey())
                    .put("detected", !report.path("unexplained").isEmpty())
                    .put("addedRecords", report.path("addedRecords").asInt())
                    .put("oldRecords", report.path("oldRecords").asLong())
                    .put("newRecords", report.path("newRecords").asLong());
            var first = row.putArray("firstFindings");
            report.path("unexplained").forEach(u -> {
                if (first.size() < 3) first.add(u.asText().length() > 200 ? u.asText().substring(0, 200) : u.asText());
            });
            out.add(row);
        }
        return out;
    }

    private interface Edit { void apply(List<JsonNode> window, int index); }

    /** Applies the edit once, at the second record of the type, to a window of that record and the one before it. */
    private static UnaryOperator<Iterator<JsonNode>> edit(Edit edit, String target) {
        return source -> new Iterator<>() {
            private final List<JsonNode> queue = new ArrayList<>();
            private JsonNode previous;
            private int seen;

            @Override public boolean hasNext() { return !queue.isEmpty() || source.hasNext(); }

            @Override public JsonNode next() {
                if (queue.isEmpty()) {
                    var record = source.next();
                    if (type(record).equals(target) && ++seen == 2) {
                        var window = new ArrayList<JsonNode>(List.of(previous == null ? record : previous, record));
                        edit.apply(window, seen);
                        queue.addAll(window.subList(1, window.size()));
                    } else queue.add(record);
                }
                previous = queue.removeFirst();
                return previous;
            }
        };
    }

    /** The first added attempt and its evidence, swapped with each other or both delivered one record late. */
    private static UnaryOperator<Iterator<JsonNode>> moveClockRecords(Map<Instant, String> wakes, boolean late) {
        return source -> new Iterator<>() {
            private boolean done;
            private final List<JsonNode> queue = new ArrayList<>();

            @Override public boolean hasNext() { return !queue.isEmpty() || source.hasNext(); }

            @Override public JsonNode next() {
                if (!queue.isEmpty()) return queue.removeFirst();
                var record = source.next();
                if (done || !type(record).equals("WindowAttempt") || !wakes.containsKey(watermark(record)))
                    return record;
                done = true;
                var evidence = source.next();
                if (!late) {
                    queue.add(record);
                    return evidence;
                }
                var following = source.next();
                queue.add(record);
                queue.add(evidence);
                return following;
            }
        };
    }

    /** Damaged journals are renumbered, so that a finding comes from what the records say. */
    private static Iterator<JsonNode> renumbered(Iterator<JsonNode> source) {
        return new Iterator<>() {
            private long ordinal;

            @Override public boolean hasNext() { return source.hasNext(); }

            @Override public JsonNode next() {
                var record = ((ObjectNode) source.next()).deepCopy();
                record.put("ordinal", ++ordinal);
                return record;
            }
        };
    }

    // ---------------------------------------------------------------- journals and the synthetic day

    private interface Records extends Iterator<JsonNode>, AutoCloseable {
        @Override void close() throws IOException;
    }

    /** One record at a time: a journal as one tree does not fit the test heap. */
    private static Records records(Path journal) throws IOException {
        JsonParser parser = MAPPER.createParser(journal.toFile());
        parser.nextToken();
        return new Records() {
            private JsonNode next;
            private boolean ended;

            @Override public boolean hasNext() {
                if (next != null) return true;
                if (ended) return false;
                try {
                    if (parser.nextToken() != JsonToken.START_OBJECT) {
                        ended = true;
                        return false;
                    }
                    next = MAPPER.readTree(parser);
                    return true;
                } catch (IOException e) {
                    throw new UncheckedIOException(e);
                }
            }

            @Override public JsonNode next() {
                if (!hasNext()) throw new NoSuchElementException();
                var out = next;
                next = null;
                return out;
            }

            @Override public void close() throws IOException { parser.close(); }
        };
    }

    private static String type(JsonNode record) {
        var name = record.path("inputType").asText();
        return name.substring(Math.max(name.lastIndexOf('.'), name.lastIndexOf('$')) + 1);
    }

    private static Instant watermark(JsonNode record) {
        return Instant.parse(record.path("input").path("requestedWatermark").asText());
    }

    private static void delete(Path journal) throws IOException {
        Files.delete(journal);
    }

    static HistoricalRunConfig config(Duration firstMatchDelay) {
        var base = HistoricalRunConfig.candidate(new HistoricalRunConfig.Fees(HistoricalRunConfig.FeeKind.CONFIGURED,
                bd("1.50"), "synthetic"), HistoricalRunConfig.Model.from(
                new com.tradeevo.pricing.SpreadPricers(pricing(), new ObjectMapper()).create(null), "synthetic"));
        return new HistoricalRunConfig(base.revision(), base.barDelay(), base.vixDelay(), base.snapshotLatency(),
                base.executionMarkAge(), firstMatchDelay, base.fillReportDelay(), base.finalityBound(),
                base.adversePointsPerLeg(), base.fees(), base.model());
    }

    private static Path pricing() {
        Path path = Path.of("config", "pricing-models.json");
        return Files.exists(path) ? path : Path.of("..").resolve(path);
    }

    record Day1(ObjectNode archive, V001HistoricalInputs.Prepared prepared) {}

    static Day1 day(Scenario scenario, HistoricalRunConfig config) {
        var archive = MAPPER.createObjectNode();
        var market = archive.putObject("market_data");
        var bars = market.putObject("spx").putArray("candles_5m");
        var vix = market.putArray("other_indexes_history");
        for (int i = 0; i < 78; i++) {
            LocalTime label = LocalTime.of(9, 30).plusMinutes(5L * i);
            int spot = scenario.spot().apply(label);
            bars.addObject().put("t", label.toString()).put("o", spot).put("h", spot + 3).put("l", spot - 3)
                    .put("c", spot);
            vix.addObject().put("time", label.plusMinutes(5).toString()).put("vix", 14.0);
        }
        V001HistoricalInputs.LegModel model = (spot, v, time, leg) -> {
            if (leg.type() != OptionType.PUT || leg.strike().compareTo(bd("5970")) < 0) return bd("2.00");
            return bd("2.00").add(bd(scenario.credit().apply(time)));
        };
        var labels = new Labels(BarLabel.INTERVAL_START_ET, PointLabel.OBSERVATION_ET,
                Vintage.ARCHIVED_VINTAGE_UNKNOWN, Vintage.ARCHIVED_VINTAGE_UNKNOWN, "synthetic");
        var input = new DayInput(ExampleFixture.DATE, archive, "synthetic", labels,
                new Eligibility(ExampleFixture.SERIES, at("09:00"), "synthetic"), Map.of(), Map.of(), List.of(),
                ListingKind.SIMULATED_FIVE_POINT, List.of(), "synthetic", SettlementKind.OFFICIAL,
                List.of(new Official(ExampleFixture.SERIES, bd("6000"), at("16:00"), at("16:20"), "synthetic")));
        return new Day1(archive, V001HistoricalInputs.prepare(CALENDAR, input, config, model, "synthetic"));
    }

    private Run run(Scenario scenario, Day1 day, HistoricalRunConfig config, FixedEntry.Experiment experiment,
            String folder) throws IOException {
        var output = Files.createDirectories(temporary.resolve(scenario.name()).resolve(folder));
        var identity = new V002Journal.Identity("V002", "r5",
                com.tradeevo.strategies.spxv002.V002Session.SOURCE_COMMIT, "fixture", "fixture", Map.of(),
                Variant.E0_H, V002Journal.effectiveParameters());
        var binding = new HistoricalRun.Binding(UUID.nameUUIDFromBytes(scenario.name().getBytes()), identity,
                new SessionContext(day.prepared().day(), SessionInputs.CLOSE, null, "synthetic"),
                day.prepared().series(), config, day.prepared().day().at(SessionInputs.CLOSE).plusSeconds(1200));
        var journal = new V002Journal();
        var result = HistoricalRun.runPrepared(binding, day.archive(), null, day.prepared().history(),
                day.prepared().settlement(), journal, new RunArtifactStore(output, MAPPER), experiment);
        var sessions = new StringWriter();
        var decisions = new StringWriter();
        try (var s = new BufferedWriter(sessions); var d = new BufferedWriter(decisions)) {
            V002HistoricalPopulation.summarize(s, d, result, journal);
        }
        var rows = new ArrayList<JsonNode>();
        for (String line : decisions.toString().split("\\R")) if (!line.isBlank()) rows.add(MAPPER.readTree(line));
        Path path;
        try (var files = Files.walk(output)) {
            path = files.filter(f -> f.getFileName().toString().equals("v002-journal.json"))
                    .max(Comparator.naturalOrder()).orElseThrow();
        }
        return new Run(path, MAPPER.readTree(sessions.toString()), rows);
    }
}
