package com.tradeevo.strategies.spxv001;

import java.time.LocalDate;
import java.util.List;

import com.tradeevo.store.RunArtifactStore;

/** Writes causal session diagnostics to TradeEVO storage under a caller-supplied technical run ID. */
public final class V001Diagnostics {
    public static final String PIVOT_INDEX_BASIS = "ONE_BASED_EXPECTED_SESSION_SLOT";

    public record SessionTrace(String strategyId, String version, String revision, String sourceCommit,
                               String implementationCommit, LocalDate session, SessionInputs.Timing timing,
                               Valuations.Source valuationSource, String pivotIndexBasis,
                               List<V001Session.Tick> ticks) {
        public SessionTrace {
            if (implementationCommit == null || !implementationCommit.matches("[0-9a-f]{40}")) {
                throw new IllegalArgumentException("Expected the exact TradeEVO implementation commit");
            }
            ticks = List.copyOf(ticks);
        }
    }

    private V001Diagnostics() {}

    public static void save(RunArtifactStore store, String runId, String implementationCommit,
                            SessionInputs.CalendarDay day, Valuations.Source valuationSource,
                            List<V001Session.Tick> ticks) {
        store.save(runId, V001Session.STRATEGY_ID + "-" + day.date() + "-" + V001Session.REVISION, new SessionTrace(
                V001Session.STRATEGY_ID, V001Session.VERSION, V001Session.REVISION, V001Session.SOURCE_COMMIT,
                implementationCommit, day.date(), SessionInputs.Timing.R4, valuationSource, PIVOT_INDEX_BASIS, ticks));
    }
}
