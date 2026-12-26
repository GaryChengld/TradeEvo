package com.tradeevo.strategies.spxv001;

import static com.tradeevo.strategies.spxv001.ExampleFixture.DATE;

import java.io.BufferedWriter;
import java.io.IOException;
import java.io.StringWriter;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.tradeevo.store.RunArtifactStore;
import com.tradeevo.strategies.spxv002.HistoricalRun;
import com.tradeevo.strategies.spxv002.V002Inputs.*;
import com.tradeevo.strategies.spxv002.V002Journal;
import com.tradeevo.strategies.spxv002.V002Session;

/**
 * One unit as the production writers leave it, from a synthetic session: no historical input is read. A case copies
 * it, damages the copy and writes it in the layout a comparison reads.
 */
final class ExpAQ1Unit {
    static final String SOURCE = "a".repeat(40);
    private static final Set<String> KEPT = Set.of("V002Session$DecisionSnapshot", "V002Session$LifecycleIdentity",
            "V002Session$AccountingChange", "V002Session$ReconciliationRecord", "V002Session$Timer");
    private static ExpAQ1Unit generated;

    UUID runId, sessionRun;
    ObjectNode session, preparation, binding, result;
    ArrayNode decisions;
    String journal;

    private ExpAQ1Unit() {}

    /** A fresh copy of the generated unit under its own run identifiers and source revision. */
    static ExpAQ1Unit of(String source) {
        var base = generated();
        var out = new ExpAQ1Unit();
        out.runId = UUID.randomUUID();
        out.sessionRun = UUID.randomUUID();
        java.util.function.UnaryOperator<String> own = text -> text.replace(base.runId.toString(), out.runId.toString())
                .replace(base.sessionRun.toString(), out.sessionRun.toString()).replace(SOURCE, source);
        out.session = (ObjectNode) read(own.apply(base.session.toString()));
        out.decisions = (ArrayNode) read(own.apply(base.decisions.toString()));
        out.preparation = (ObjectNode) read(own.apply(base.preparation.toString()));
        out.binding = (ObjectNode) read(own.apply(base.binding.toString()));
        out.result = (ObjectNode) read(own.apply(base.result.toString()));
        out.journal = own.apply(base.journal);
        return out;
    }

    ExpAQ1Evidence.Records write(Path root) throws IOException {
        var run = V002HistoricalPopulation.unitDirectory(root, runId).resolve("artifacts");
        Files.createDirectories(run);
        Files.writeString(root.resolve("sessions.jsonl"), session + "\n");
        var lines = new StringBuilder();
        decisions.forEach(d -> lines.append(d).append('\n'));
        Files.writeString(root.resolve("decisions.jsonl"), lines);
        for (var file : Map.of("v001-preparation", preparation, "v002-binding", binding, "v002-result", result,
                "v002-journal", (Object) journal).entrySet())
            Files.writeString(run.resolve(file.getKey() + ".json"), file.getValue().toString());
        return ExpAQ1Evidence.records(root, Set.of(DATE));
    }

    private static JsonNode read(String text) {
        try {
            return ExpAQ1Compare.read(text);
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }

    private static synchronized ExpAQ1Unit generated() {
        if (generated != null) return generated;
        try {
            var directory = Files.createTempDirectory("expaq1-unit");
            var prepared = VixQ1SessionDay.prepare(VixQ1SessionDay.flat(), VixInputPolicy.VIX_Q1);
            var configuration = VixQ1SessionDay.config();
            var identity = new V002Journal.Identity("V002", "r5", V002Session.SOURCE_COMMIT, SOURCE,
                    "MODEL / V001 inherited F5", Map.of("pricing", configuration.model().provenance()), Variant.E0_H,
                    V002Journal.effectiveParameters());
            var binding = new HistoricalRun.Binding(UUID.randomUUID(), identity,
                    new SessionContext(prepared.day(), SessionInputs.CLOSE, null, "synthetic"), prepared.series(),
                    configuration, prepared.day().at(SessionInputs.CLOSE).plusSeconds(1200));
            var store = new RunArtifactStore(directory, ExpAQ1Compare.JSON_WRITER);
            var runId = binding.runId().toString();
            store.save(runId, "v001-preparation", Map.of("provenance", prepared.provenance(), "coverageIssues",
                    prepared.issues(), "pricingEvidence", prepared.pricingEvidence()));
            var journal = new V002Journal();
            var result = HistoricalRun.runPrepared(binding, VixQ1SessionDay.archive(VixQ1SessionDay.flat()), null,
                    prepared.history(), prepared.settlement(), journal, store);
            if (result.status() != HistoricalRun.Status.COMPLETED)
                throw new IllegalStateException(result.status() + " " + result.failureMessage());
            var sessions = new StringWriter();
            var decisions = new StringWriter();
            try (var s = new BufferedWriter(sessions); var d = new BufferedWriter(decisions)) {
                V002HistoricalPopulation.summarize(s, d, result, journal);
            }
            var artifacts = V002HistoricalPopulation.unitDirectory(directory, binding.runId()).resolve("artifacts");
            var out = new ExpAQ1Unit();
            out.runId = binding.runId();
            out.session = (ObjectNode) read(sessions.toString().strip());
            out.sessionRun = UUID.fromString(out.session.path("result").path("sessionRun").path("id").asText());
            out.decisions = ExpAQ1Compare.JSON.createArrayNode();
            for (var line : decisions.toString().split("\\R")) out.decisions.add(read(line));
            out.preparation = (ObjectNode) read(Files.readString(artifacts.resolve("v001-preparation.json")));
            out.binding = (ObjectNode) read(Files.readString(artifacts.resolve("v002-binding.json")));
            out.result = (ObjectNode) read(Files.readString(artifacts.resolve("v002-result.json")));
            // A few rows that between them hold sides, an entry selection and an exit check; a whole day of them
            // only makes each case slower.
            var chosen = new java.util.TreeSet<Integer>(List.of(0, 1));
            for (var field : List.of("entry", "exit", "positionDiagnostics", "sides"))
                for (int i = 0; i < out.decisions.size(); i++) {
                    var value = out.decisions.get(i).path(field);
                    if (value.isNull() || value.isEmpty()) continue;
                    chosen.add(i);
                    break;
                }
            var rows = ExpAQ1Compare.JSON.createArrayNode();
            chosen.forEach(i -> rows.add(out.decisions.get(i)));
            out.decisions = rows;
            var snapshots = new java.util.HashSet<Long>();
            rows.forEach(row -> snapshots.add(row.path("journalOrdinal").asLong()));
            var kept = new StringBuilder("[");
            var count = new int[1];
            ExpAQ1Compare.stream(artifacts.resolve("v002-journal.json"), (index, record) -> {
                var type = ExpAQ1Compare.type(record);
                if (!KEPT.contains(type) || type.equals("V002Session$DecisionSnapshot")
                        && !snapshots.contains(record.path("ordinal").asLong())) return;
                kept.append(count[0]++ == 0 ? "" : ",").append(record);
            });
            out.journal = kept.append(']').toString();
            // The journal holds only the kinds of record the documents point to, and the documents say how many.
            out.result.put("journalRecords", count[0]);
            ((ObjectNode) out.session.get("result")).put("journalRecords", count[0]);
            try (var files = Files.walk(directory)) {
                for (var file : files.sorted(java.util.Comparator.reverseOrder()).toList()) Files.delete(file);
            }
            generated = out;
            return out;
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }

    /** The first decision row that satisfies the test. */
    ObjectNode decision(java.util.function.Predicate<JsonNode> test) {
        for (var row : decisions) if (test.test(row)) return (ObjectNode) row;
        throw new IllegalStateException("No such decision row");
    }
}
