package com.tradeevo.strategies.spxv001;

import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;

/** Synthetic journals and unit records in the stored form, for the comparator's controlled tests. */
final class ExpAQ1Records {
    static final LocalDate DATE = LocalDate.of(2000, 1, 3);
    static final String PREFIX = "com.tradeevo.strategies.spxv002.";

    private ExpAQ1Records() {}

    static JsonNode json(String text) {
        try {
            return ExpAQ1Compare.JSON.readTree(text);
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }

    /** The typed evidence that repeats a value: records keep their field names, numbers their text. */
    static ObjectNode typed(JsonNode value) {
        var out = ExpAQ1Compare.JSON.createObjectNode();
        var fields = out.putArray("fields");
        var children = out.putArray("children");
        if (value.isNull()) out.put("kind", "NULL");
        else if (value.isObject()) {
            out.put("kind", "RECORD");
            value.fields().forEachRemaining(e -> {
                fields.add(e.getKey());
                children.add(typed(e.getValue()));
            });
        } else if (value.isArray()) {
            out.put("kind", "LIST");
            value.forEach(v -> children.add(typed(v)));
        } else {
            out.put("kind", "SCALAR").put("type", value.isNumber() ? "java.math.BigDecimal"
                    : value.isBoolean() ? "java.lang.Boolean" : "java.lang.String")
                    .put("value", value.asText());
        }
        return out;
    }

    static ObjectNode record(long ordinal, String type, String input) {
        var value = json(input);
        var out = ExpAQ1Compare.JSON.createObjectNode();
        out.put("ordinal", ordinal).put("requirement", "R5").putNull("visibleAt").putNull("runtimeSequence")
                .putNull("occurred").putNull("providerSequence").put("evidence", "MODELED")
                .put("inputType", type.contains(".") ? type : PREFIX + type);
        out.set("input", value);
        out.putArray("structuredMaps");
        out.put("schemaVersion", 2);
        out.set("typedEvidence", typed(value));
        return out;
    }

    static String journal(ObjectNode... records) {
        var out = ExpAQ1Compare.JSON.createArrayNode();
        for (var record : records) out.add(record);
        return out.toString();
    }

    /** The replay's opening records, with the experiment record in its one accepted position. */
    static List<ObjectNode> opening(boolean experiment) {
        var out = new ArrayList<ObjectNode>(List.of(record(1, "V002Journal$Identity", "{\"name\":\"V002\"}"),
                record(2, "V002Session$RunIdentity", "{\"failedRunId\":null}"),
                record(3, "V002Journal$SupplementIdentity", "{\"name\":\"s\"}")));
        if (experiment) {
            var named = ExpAQ1Compare.experimentSchema();
            var ordered = ExpAQ1Compare.JSON.createObjectNode().put("ordinal", 4);
            ordered.setAll(named);
            out.add(ordered);
        }
        out.add(record(experiment ? 5 : 4, "V002Inputs$SessionContext", "{\"day\":\"d\"}"));
        return out;
    }

    /** Appends records after the opening, numbering them on. */
    static String after(boolean experiment, ObjectNode... records) {
        var out = opening(experiment);
        long ordinal = out.getLast().path("ordinal").asLong();
        for (var record : records) out.add(record.deepCopy().put("ordinal", ++ordinal));
        return journal(out.toArray(ObjectNode[]::new));
    }

    /**
     * One unit of one side on disk, laid out as a run directory. The documents are those the production writers leave
     * for a synthetic session; the journal and the decision rows are the case's own.
     */
    static final class Side {
        final Path root;
        final UUID runId, sessionRun;
        final ObjectNode session, preparation, binding, result;
        final ArrayNode decisions = ExpAQ1Compare.JSON.createArrayNode();
        private final ObjectNode decisionShape, accountingShape;
        String journal;

        Side(Path root, String source) {
            this.root = root;
            var unit = ExpAQ1Unit.of(source);
            runId = unit.runId;
            sessionRun = unit.sessionRun;
            session = unit.session;
            preparation = unit.preparation;
            binding = unit.binding;
            result = unit.result;
            decisionShape = (ObjectNode) unit.decisions.get(0);
            accountingShape = (ObjectNode) session.get("finalAccounting");
            // A position would name a record the case's journal does not hold.
            session.putNull("finalAccounting").putNull("position");
        }

        /** The session's final accounting, naming the record at this position. */
        Side finalAccounting(long lifecycleOrdinal) {
            session.set("finalAccounting", accountingShape.deepCopy().put("lifecycleOrdinal", lifecycleOrdinal));
            return this;
        }

        /** A further row; the case gives it the position of its snapshot. */
        ObjectNode decision(String nominal) {
            var row = decisionShape.deepCopy().put("nominal", nominal);
            decisions.add(row);
            return row;
        }

        /** Declares the journal's true record count wherever the stored records declare one. */
        Side journal(String text) {
            journal = text;
            int count = json(text).size();
            session.withObject("/result").put("journalRecords", count);
            result.put("journalRecords", count);
            return this;
        }

        ExpAQ1Evidence.Records write() throws IOException {
            var run = V002HistoricalPopulation.unitDirectory(root, runId).resolve("artifacts");
            Files.createDirectories(run);
            Files.writeString(root.resolve("sessions.jsonl"), session + "\n");
            var lines = new StringBuilder();
            decisions.forEach(d -> lines.append(d).append('\n'));
            Files.writeString(root.resolve("decisions.jsonl"), lines);
            for (var file : Map.of("v001-preparation", preparation, "v002-binding", binding, "v002-result", result)
                    .entrySet())
                Files.writeString(run.resolve(file.getKey() + ".json"), file.getValue().toString());
            if (journal != null) Files.writeString(run.resolve("v002-journal.json"), journal);
            return ExpAQ1Evidence.records(root, Set.of(DATE));
        }
    }
}
