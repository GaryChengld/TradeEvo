package com.tradeevo.research;

import java.io.IOException;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;
import java.util.function.Predicate;
import com.tradeevo.core.data.DataSet;
import com.tradeevo.core.engine.RunRecord;
import com.tradeevo.core.engine.StrategyEngine;
import com.tradeevo.core.strategy.RunMode;
import com.tradeevo.core.strategy.StrategyConfig;

/**
 * The batch execution layer (E008), independent of any rule: runs many configuration variants of one strategy over one
 * data set loaded once, each as a complete engine run ({@link StrategyEngine#run}), sequentially and in the given order.
 * The data set is immutable input; every run builds its own rules, policy and state, so no mutable state crosses
 * variants. A sink receives each finished run; the batch stops after the first run that is not COMPLETED.
 */
public final class BatchRunner {

    /** One configuration to run, under an id unique in the batch. */
    public record Variant(String id, StrategyConfig config) {
    }

    /** Receives each finished run with its wall-clock time. */
    @FunctionalInterface
    public interface Sink {
        void accept(Variant variant, RunRecord run, long nanos) throws IOException;
    }

    /** What happened to each variant, in order: run, or skipped because it was already done. */
    public record Outcome(String id, boolean skipped, String status, long nanos) {
    }

    private final StrategyEngine engine;

    public BatchRunner(StrategyEngine engine) {
        this.engine = engine;
    }

    /**
     * @param done variants already finished (resume): skipped, never rerun
     * @return one outcome per variant up to and including the first run that did not complete
     */
    public List<Outcome> run(DataSet data, LocalDate from, LocalDate to, List<Variant> variants,
            Predicate<String> done, Sink sink) throws IOException {
        List<Outcome> outcomes = new ArrayList<>();
        for (Variant v : variants) {
            if (done.test(v.id())) {
                outcomes.add(new Outcome(v.id(), true, null, 0));
                continue;
            }
            long start = System.nanoTime();
            RunRecord run = engine.run(v.config(), data, RunMode.BACKTEST, from, to);
            long nanos = System.nanoTime() - start;
            sink.accept(v, run, nanos);
            outcomes.add(new Outcome(v.id(), false, run.status().name(), nanos));
            if (!"COMPLETED".equals(run.status().name())) {
                break;
            }
        }
        return outcomes;
    }
}
