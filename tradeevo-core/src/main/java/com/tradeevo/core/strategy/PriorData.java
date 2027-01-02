package com.tradeevo.core.strategy;

import java.util.List;

import com.tradeevo.core.data.DataFile;
import com.tradeevo.core.engine.RunManifest.DataFileHash;
import com.tradeevo.core.json.CanonicalJson;

/**
 * What a run needs from before its data.
 *
 * @param fingerprints the earlier session files the run depends on, in date order; they go into the manifest
 * @param files        those of them the strategy reads in {@link Strategy#run}
 * @param derived      something the strategy already worked out from earlier sessions, or null
 */
public record PriorData(List<DataFileHash> fingerprints, List<DataFile> files, Object derived) {

    public static final PriorData NONE = new PriorData(List.of(), List.of(), null);

    public PriorData {
        fingerprints = List.copyOf(fingerprints);
        files = List.copyOf(files);
    }

    /** Files that the run reads. */
    public static PriorData of(List<DataFile> files) {
        return new PriorData(files.stream()
                .map(file -> new DataFileHash(file.date(), CanonicalJson.sha256(file.content()))).toList(), files, null);
    }
}
