package com.tradeevo.core.strategy;

import java.util.List;
import java.util.Objects;

import com.fasterxml.jackson.databind.JsonNode;
import com.tradeevo.core.data.DataFile;
import com.tradeevo.core.observe.ExecutionObserver;
import com.tradeevo.core.rule.RuleSet;

/**
 * Everything a strategy receives for one run.
 *
 * @param data raw data in the strategy's own format: one entry per date file for a backtest, or a
 *             single entry with a null date for an evaluation
 * @param priorData earlier sessions the strategy asked for through {@link Strategy#priorData}
 * @param observer where the strategy reports what happened; {@link ExecutionObserver#NONE} if nobody listens
 */
public record StrategyRunContext(StrategyConfig config, RuleSet rules, List<DataFile> data, RunMode mode,
        ExecutionObserver observer, List<DataFile> priorData) {

    public StrategyRunContext {
        data = List.copyOf(data);
        priorData = List.copyOf(priorData);
        Objects.requireNonNull(observer);
    }

    public StrategyRunContext(StrategyConfig config, RuleSet rules, List<DataFile> data, RunMode mode,
            ExecutionObserver observer) {
        this(config, rules, data, mode, observer, List.of());
    }

    public StrategyRunContext(StrategyConfig config, RuleSet rules, List<DataFile> data, RunMode mode) {
        this(config, rules, data, mode, ExecutionObserver.NONE);
    }

    /** The config's free-form settings, or an empty object. */
    public JsonNode settings() {
        return config.settingsOrEmpty();
    }
}
