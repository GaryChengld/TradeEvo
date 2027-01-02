package com.tradeevo.service;

import java.time.LocalDate;

import org.springframework.stereotype.Service;

import com.tradeevo.core.data.DataRepository;
import com.tradeevo.core.engine.RunRecord;
import com.tradeevo.core.engine.StrategyEngine;
import com.tradeevo.core.observe.ExecutionObserver;
import com.tradeevo.core.strategy.RunMode;
import com.tradeevo.core.strategy.StrategyConfig;

/** Runs strategies over data files in a date range. It stores nothing. */
@Service
public class BacktestService {

    private final StrategyService strategies;
    private final StrategyEngine engine;
    private final DataRepository dataRepository;

    public BacktestService(StrategyService strategies, StrategyEngine engine, DataRepository dataRepository) {
        this.strategies = strategies;
        this.engine = engine;
        this.dataRepository = dataRepository;
    }

    /** The Standard Backtest: runs a stored strategy version, observed by nobody, and returns the result. */
    public RunRecord run(BacktestRequest request) {
        StrategyConfig config = Profiles.select(strategies.get(request.strategyId(), request.version()),
                request.profile());
        return execute(config, request.startDate(), request.endDate(), dataRepository, ExecutionObserver.NONE);
    }

    /** Validates the config, loads its dataset from {@code data} and runs it. */
    public RunRecord execute(StrategyConfig config, LocalDate startDate, LocalDate endDate, DataRepository data,
            ExecutionObserver observer) {
        engine.requireValid(config);
        return engine.run(config, data.load(config.effectiveDataset(), startDate, endDate), RunMode.BACKTEST,
                startDate, endDate, observer, data);
    }
}
