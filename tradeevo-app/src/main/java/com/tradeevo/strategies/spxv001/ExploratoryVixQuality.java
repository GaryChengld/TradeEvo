package com.tradeevo.strategies.spxv001;

import java.io.IOException;
import java.nio.file.Path;
import java.time.LocalDate;
import java.util.Map;
import java.util.TreeMap;

import com.fasterxml.jackson.databind.JsonNode;

/** The reviewed OD-H05 ledger of exceptions, indexed by original archive identity. */
final class ExploratoryVixQuality {
    static final String APPROVED_SHA256 = "2a1ef58d5bcbd3175a156486e88257596eb00bc948f47d6cf61c05f568bdc351";
    static final String FILE = "proposed-exploratory-vix-quality-sidecar.json";

    enum Flag {
        SUSPECTED_ADD_SHIFT("SOURCE_UNUSABLE"),
        AMBIGUOUS_IN_RANGE_VIX_EQUALS_ADD("RETAIN_FLAGGED");

        private final String disposition;

        Flag(String disposition) {
            this.disposition = disposition;
        }

        public String disposition() {
            return disposition;
        }
    }

    private final Map<LocalDate, Map<Integer, Flag>> dates;
    record Coverage(int archivedRows, int missingRows, int invalidRows, int sourceUnusableRows,
                    int retainedFlaggedRows) {}

    private ExploratoryVixQuality(Map<LocalDate, Map<Integer, Flag>> dates) {
        this.dates = Map.copyOf(dates);
    }

    static ExploratoryVixQuality readApproved(Path file, String digest, JsonNode population) throws IOException {
        if (!APPROVED_SHA256.equals(digest)) throw new IllegalArgumentException("OD-H05 sidecar pin mismatch");
        var parsed = parse(V001HistoricalBridge.readPinned(file, digest), population, V001HistoricalBridge.POPULATION_SHA);
        long unusable = parsed.dates.values().stream().flatMap(rows -> rows.values().stream())
                .filter(flag -> flag == Flag.SUSPECTED_ADD_SHIFT).count();
        long total = parsed.dates.values().stream().mapToLong(Map::size).sum();
        if (unusable != 24 || total != 26) throw new IllegalArgumentException("OD-H05 sidecar census mismatch");
        return parsed;
    }

    static ExploratoryVixQuality parse(JsonNode evidence, JsonNode population, String populationDigest) {
        if (!"v001-r5-proposed-exploratory-vix-quality-1".equals(evidence.path("schema").asText())
                || !"PROPOSED_OD_H05".equals(evidence.path("status").asText())
                || !V001HistoricalRunner.Scope.EXPLORATORY_HISTORICAL_MODEL_EVALUATION.name().equals(evidence.path("scope").asText())
                || !populationDigest.equals(evidence.path("populationSha256").asText())
                || !"SESSION_DATE_SOURCE_SHA256_ZERO_BASED_OTHER_INDEXES_HISTORY_ORDINAL"
                        .equals(evidence.path("rowIdentity").asText())
                || !evidence.path("datesWithFlags").isObject()) {
            throw new IllegalArgumentException("Invalid OD-H05 quality evidence or population identity");
        }
        var dates = new TreeMap<LocalDate, Map<Integer, Flag>>();
        var entries = evidence.required("datesWithFlags").fields();
        while (entries.hasNext()) {
            var entry = entries.next();
            var date = LocalDate.parse(entry.getKey());
            var record = entry.getValue();
            var expected = population.path(entry.getKey());
            var source = record.path("sourceSha256").asText();
            if (!date.toString().equals(entry.getKey()) || !"NORMAL".equals(expected.path("calendar").asText())
                    || !source.matches("[0-9a-f]{64}") || !source.equals(expected.path("archiveSha256").asText())
                    || !record.path("rows").isArray() || record.path("rows").isEmpty()) {
                throw new IllegalArgumentException("OD-H05 source identity mismatch on " + date);
            }
            var flags = new TreeMap<Integer, Flag>();
            for (var row : record.required("rows")) {
                var ordinal = row.path("sourceOrdinal");
                var flag = Flag.valueOf(row.path("classification").asText());
                if (!ordinal.isIntegralNumber() || !ordinal.canConvertToInt() || ordinal.intValue() < 0
                        || !flag.disposition().equals(row.path("proposedDisposition").asText())
                        || flags.putIfAbsent(ordinal.intValue(), flag) != null) {
                    throw new IllegalArgumentException("Invalid or duplicate OD-H05 ordinal or disposition on " + date);
                }
            }
            dates.put(date, Map.copyOf(flags));
        }
        return new ExploratoryVixQuality(dates);
    }

    Map<Integer, Flag> rows(LocalDate date, JsonNode payload) {
        var flags = dates.getOrDefault(date, Map.of());
        int count = payload.path("market_data").path("other_indexes_history").size();
        if (flags.keySet().stream().anyMatch(ordinal -> ordinal >= count)) {
            throw new IllegalArgumentException("OD-H05 ordinal exceeds archive rows on " + date);
        }
        return flags;
    }

    static Coverage coverage(JsonNode payload, Map<Integer, Flag> flags) {
        var rows = payload.path("market_data").path("other_indexes_history");
        int missing = 0;
        int invalid = 0;
        int unusable = 0;
        int retainedFlagged = 0;
        for (int ordinal = 0; ordinal < rows.size(); ordinal++) {
            var flag = flags.get(ordinal);
            var value = rows.get(ordinal).path("vix");
            if (flag == Flag.AMBIGUOUS_IN_RANGE_VIX_EQUALS_ADD) retainedFlagged++;
            if (flag == Flag.SUSPECTED_ADD_SHIFT) {
                unusable++;
            } else if (value.isNull() || value.isMissingNode()) {
                missing++;
            } else if (!value.isNumber() || !Double.isFinite(value.doubleValue()) || value.doubleValue() <= 0) {
                invalid++;
            }
        }
        return new Coverage(rows.size(), missing, invalid, unusable, retainedFlagged);
    }
}
