package com.tradeevo.research;

import com.tradeevo.core.Identifiers;

/** Repository-relative destination for a future approved StrategyResearch report. */
public final class ExternalReportPath {
    private ExternalReportPath() {}

    public static String analysis(String strategyId, String versionId, String runId) {
        if (!Identifiers.isValid(strategyId) || !Identifiers.isValid(versionId) || !Identifiers.isValid(runId)) {
            throw new IllegalArgumentException("Invalid strategy, version or run identifier");
        }
        return "strategies/" + strategyId + "/versions/" + versionId + "/reports/" + runId + "-analysis.md";
    }
}
