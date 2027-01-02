package com.tradeevo.core.engine;

import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;

import com.fasterxml.jackson.annotation.JsonInclude;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.JsonNodeFactory;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.tradeevo.core.data.DataCoverage;
import com.tradeevo.core.data.DataFile;
import com.tradeevo.core.json.CanonicalJson;
import com.tradeevo.core.strategy.StrategyConfig;

/**
 * Fingerprints of everything that determines a run's result. Two runs with equal manifests used the
 * same engine build, the same strategy behavior and the same input data.
 *
 * @param strategyHash SHA-256 of the behavior-relevant config: strategyClass, dataset, settings, rules
 *                     (not id, version or description)
 * @param dataHash     SHA-256 over the ordered {@code dataFiles} entries and the closed and missing dates,
 *                     so runs with different coverage never share a data hash
 * @param dataFiles    SHA-256 of each input file's canonical JSON; date is null for request data
 * @param priorDataFiles SHA-256 of each earlier session the strategy required; part of {@code dataHash},
 *                       omitted when there are none
 * @param closedDates  dates in the range marked as non-trading days
 * @param missingDates dates in the range with no data file (skipped)
 * @param assumptions  execution assumptions declared by the strategy in its result
 */
@JsonInclude(JsonInclude.Include.NON_NULL)
public record RunManifest(
        String engineVersion,
        String engineCommit,
        boolean engineDirty,
        String strategyClass,
        String strategyHash,
        String dataset,
        String dataHash,
        List<DataFileHash> dataFiles,
        List<LocalDate> closedDates,
        List<LocalDate> missingDates,
        JsonNode assumptions,
        @JsonInclude(JsonInclude.Include.NON_EMPTY) List<DataFileHash> priorDataFiles) {

    public record DataFileHash(LocalDate date, String sha256) {
    }

    public RunManifest {
        dataFiles = dataFiles == null ? List.of() : List.copyOf(dataFiles);
        closedDates = closedDates == null ? List.of() : List.copyOf(closedDates);
        missingDates = missingDates == null ? List.of() : List.copyOf(missingDates);
        assumptions = CanonicalJson.copy(assumptions);
        priorDataFiles = priorDataFiles == null ? List.of() : List.copyOf(priorDataFiles);
    }

    public RunManifest(String engineVersion, String engineCommit, boolean engineDirty, String strategyClass,
            String strategyHash, String dataset, String dataHash, List<DataFileHash> dataFiles,
            List<LocalDate> closedDates, List<LocalDate> missingDates, JsonNode assumptions) {
        this(engineVersion, engineCommit, engineDirty, strategyClass, strategyHash, dataset, dataHash, dataFiles,
                closedDates, missingDates, assumptions, List.of());
    }

    @Override
    public JsonNode assumptions() {
        return CanonicalJson.copy(assumptions);
    }

    /** Fingerprints the config and data; call before the strategy runs. */
    public static RunManifest of(EngineVersion engine, StrategyConfig config, List<DataFile> data, DataCoverage coverage) {
        return of(engine, config, data, coverage, List.of());
    }

    public static RunManifest of(EngineVersion engine, StrategyConfig config, List<DataFile> data, DataCoverage coverage,
            List<DataFile> priorData) {
        List<DataFileHash> files = new ArrayList<>(data.size());
        StringBuilder combined = new StringBuilder();
        for (DataFile file : data) {
            String hash = CanonicalJson.sha256(file.content());
            files.add(new DataFileHash(file.date(), hash));
            combined.append(file.date()).append(':').append(hash).append('\n');
        }
        coverage.closedDates().forEach(date -> combined.append(date).append(":closed\n"));
        coverage.missingDates().forEach(date -> combined.append(date).append(":missing\n"));
        List<DataFileHash> priorFiles = new ArrayList<>(priorData.size());
        for (DataFile file : priorData) {
            String hash = CanonicalJson.sha256(file.content());
            priorFiles.add(new DataFileHash(file.date(), hash));
            combined.append("prior:").append(file.date()).append(':').append(hash).append('\n');
        }
        return new RunManifest(engine.version(), engine.commit(), engine.dirty(), config.strategyClass(),
                strategyHash(config), config.effectiveDataset(), CanonicalJson.sha256(combined.toString()), files,
                coverage.closedDates(), coverage.missingDates(), null, priorFiles);
    }

    public static String strategyHash(StrategyConfig config) {
        ObjectNode behavior = JsonNodeFactory.instance.objectNode();
        behavior.put("strategyClass", config.strategyClass());
        behavior.put("dataset", config.effectiveDataset());
        behavior.set("settings", config.settingsOrEmpty());
        behavior.set("rules", CanonicalJson.toTree(config.rules()));
        return CanonicalJson.sha256(behavior);
    }

    public RunManifest withAssumptions(JsonNode newAssumptions) {
        return new RunManifest(engineVersion, engineCommit, engineDirty, strategyClass, strategyHash, dataset,
                dataHash, dataFiles, closedDates, missingDates, newAssumptions, priorDataFiles);
    }
}
