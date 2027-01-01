package com.tradeevo.api;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import com.tradeevo.core.engine.RunRecord;
import com.tradeevo.core.engine.RunStatus;
import com.tradeevo.service.BacktestRequest;
import com.tradeevo.service.BacktestService;

import jakarta.validation.Valid;

/** The Standard Backtest over the data files. The result is returned and not stored. */
@RestController
@RequestMapping("/api/backtests")
public class BacktestController {

    private final BacktestService backtests;

    public BacktestController(BacktestService backtests) {
        this.backtests = backtests;
    }

    /** Runs synchronously. 200 with the record; 422 with the record if the strategy failed. */
    @PostMapping
    public ResponseEntity<RunRecord> run(@Valid @RequestBody BacktestRequest request) {
        RunRecord record = backtests.run(request);
        HttpStatus status = record.status() == RunStatus.COMPLETED ? HttpStatus.OK : HttpStatus.UNPROCESSABLE_ENTITY;
        return ResponseEntity.status(status).body(record);
    }
}
