package com.tradeevo.core.strategy;

import java.util.List;

import com.tradeevo.core.data.DataFile;
import com.tradeevo.core.data.SessionSource;

/**
 * A strategy implementation. Each strategy defines its own raw-data JSON format, interprets its
 * rules' actions and settings, and computes its own metrics.
 *
 * <p>To add a strategy to the application, create a Spring {@code @Component} implementing this
 * interface under {@code com.tradeevo.strategies.<name>} (tradeevo-app) and reference its fully
 * qualified class name in a config. Without Spring, pass instances to {@link
 * com.tradeevo.core.engine.StrategyEngine#create}.
 *
 * <p>Metrics are whatever the strategy computes. A strategy that reports trading results must model
 * execution, sizing, costs and slippage, and declare those choices in {@link StrategyResult#assumptions()}
 * so a result can be interpreted on its own.
 * Implementations are singletons: keep per-run state in local variables, not fields, and do not use
 * randomness or wall-clock time, so that runs are reproducible.
 */
public interface Strategy {

    /** Runs the strategy over the data in the context. Throwing marks the run as FAILED. */
    StrategyResult run(StrategyRunContext context);

    /**
     * What the run needs from earlier sessions besides {@code data}; nothing by default. The engine records the
     * fingerprints in the manifest and hands the rest to {@link #run}. Throw to reject the run before it starts, when a
     * required session is missing or unusable.
     */
    default PriorData priorData(StrategyConfig config, List<DataFile> data, SessionSource sessions) {
        return PriorData.NONE;
    }

    /**
     * Strategy-specific config checks (required rule names or actions, settings), called after the
     * rules passed core validation. Return errors prefixed with their JSON path.
     */
    default List<String> validate(StrategyConfig config) {
        return List.of();
    }

    /** One line describing the strategy and its data format, shown in the catalog. */
    default String description() {
        return "";
    }
}
