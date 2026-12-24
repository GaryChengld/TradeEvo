package com.tradeevo.store;

import java.nio.file.FileAlreadyExistsException;
import java.nio.file.Path;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.tradeevo.core.Identifiers;
import com.tradeevo.core.error.ConflictException;

/** Stores create-only diagnostic artifacts separately from run results. */
public final class RunArtifactStore {
    private final Path root;
    private final ObjectMapper mapper;

    public RunArtifactStore(Path storeDir, ObjectMapper mapper) {
        root = storeDir.resolve("runs");
        this.mapper = mapper;
    }

    public void save(String runId, String artifactId, Object value) {
        if (!Identifiers.isValid(runId) || !Identifiers.isValid(artifactId)) {
            throw new IllegalArgumentException("Invalid run or artifact identifier");
        }
        var path = root.resolve(runId).resolve("artifacts").resolve(artifactId + ".json");
        try {
            JsonFiles.writeNew(mapper, path, value);
        } catch (FileAlreadyExistsException e) {
            throw new ConflictException("Run artifact '" + artifactId + "' already exists");
        }
    }

    public <T> T read(String runId,String artifactId,Class<T> type) {
        if (!Identifiers.isValid(runId) || !Identifiers.isValid(artifactId)) {
            throw new IllegalArgumentException("Invalid run or artifact identifier");
        }
        return JsonFiles.read(mapper,root.resolve(runId).resolve("artifacts").resolve(artifactId + ".json"),type);
    }
}
