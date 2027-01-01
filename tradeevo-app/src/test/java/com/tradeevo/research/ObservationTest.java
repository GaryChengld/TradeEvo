package com.tradeevo.research;

import static org.assertj.core.api.Assertions.assertThat;

import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;

import org.junit.jupiter.api.Test;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.tradeevo.AppTestSupport;
import com.tradeevo.core.data.DataRepository;
import com.tradeevo.core.data.DataSet;
import com.tradeevo.core.engine.RunRecord;
import com.tradeevo.core.engine.RunStatus;
import com.tradeevo.core.engine.StrategyEngine;
import com.tradeevo.core.observe.ExecutionObserver;
import com.tradeevo.core.strategy.RunMode;
import com.tradeevo.strategies.example.ThresholdSignalStrategy;

class ObservationTest {

    private final StrategyEngine engine = StrategyEngine.create(List.of(new ThresholdSignalStrategy()));
    private final DataSet data = new DataRepository(AppTestSupport.EXAMPLE_DATA_DIR, new ObjectMapper())
            .load("example", LocalDate.of(2024, 1, 1), LocalDate.of(2024, 1, 3));

    private RunRecord run(ExecutionObserver observer) throws Exception {
        return engine.run(AppTestSupport.exampleConfig(), data, RunMode.BACKTEST, LocalDate.of(2024, 1, 1),
                LocalDate.of(2024, 1, 3), observer);
    }

    @Test
    void anUnwantedEventIsNeverBuilt() {
        ExecutionObserver.NONE.observe("x", () -> {
            throw new AssertionError("built");
        });
    }

    @Test
    void observingDoesNotChangeTheRun() throws Exception {
        List<String> types = new ArrayList<>();
        RunRecord observed = run((type, supplier) -> {
            supplier.get();
            types.add(type);
        });
        RunRecord plain = run(ExecutionObserver.NONE);
        assertThat(types).containsOnly("signal").hasSize(observed.details().path("signals").size());
        assertThat(observed.details()).isEqualTo(plain.details());
        assertThat(observed.metrics()).isEqualTo(plain.metrics());
        assertThat(observed.ruleStats()).isEqualTo(plain.ruleStats());
        assertThat(observed.manifest()).isEqualTo(plain.manifest());
    }

    @Test
    void aFailingObserverFailsTheRun() throws Exception {
        RunRecord r = run((type, supplier) -> {
            throw new IllegalStateException("disk full");
        });
        assertThat(r.status()).isEqualTo(RunStatus.FAILED);
        assertThat(r.error()).contains("disk full");
    }
}
