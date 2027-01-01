package com.tradeevo.cli;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import java.io.IOException;
import java.io.PrintWriter;
import java.io.StringWriter;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Instant;
import java.time.LocalDate;
import java.util.List;
import java.util.Map;
import java.util.stream.Stream;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.tradeevo.AppTestSupport;
import com.tradeevo.config.TradeEvoProperties;
import com.tradeevo.core.data.DataRepository;
import com.tradeevo.core.engine.RunRecord;
import com.tradeevo.core.engine.RunStatus;
import com.tradeevo.core.observe.ExecutionObserver;
import com.tradeevo.core.strategy.RunMode;
import com.tradeevo.service.BacktestService;
import com.tradeevo.service.StrategyService;

import picocli.CommandLine;

/** The command's output files and exit codes, with the backtest itself replaced by a stub. */
class BacktestOutputTest {

    private final ObjectMapper mapper = new ObjectMapper().findAndRegisterModules();
    private final BacktestService backtests = mock(BacktestService.class);
    private final StringWriter stderr = new StringWriter();

    @TempDir
    Path out;

    /** The stubbed run reports one event, then runs {@code beforeOutput} and returns with {@code status}. */
    private void stubRun(RunStatus status, Sabotage beforeOutput) {
        when(backtests.execute(any(), any(), any(), any(), any())).thenAnswer(call -> {
            call.<ExecutionObserver>getArgument(4).observe("signal", () -> Map.of("v", 1));
            beforeOutput.run();
            return new RunRecord("run-1", status, RunMode.BACKTEST, call.getArgument(0), LocalDate.of(2024, 1, 2),
                    LocalDate.of(2024, 1, 2), List.of(), Map.of(), null, List.of(), null, Instant.EPOCH, Instant.EPOCH,
                    Map.of(), null);
        });
    }

    private interface Sabotage {
        void run() throws IOException;
    }

    private int execute() {
        BacktestCommand command = new BacktestCommand(backtests, mock(StrategyService.class),
                mock(DataRepository.class), mapper, new TradeEvoProperties(out, out, out, null));
        CommandLine commandLine = new CommandLine(command);
        commandLine.setOut(new PrintWriter(new StringWriter()));
        commandLine.setErr(new PrintWriter(stderr));
        return commandLine.execute("--config", AppTestSupport.EXAMPLE_CONFIG.toString(), "--from", "2024-01-02",
                "--to", "2024-01-02", "--out", out.toString());
    }

    private List<String> files() throws IOException {
        try (Stream<Path> entries = Files.list(out)) {
            return entries.map(p -> p.getFileName().toString().replaceAll("research-.*\\.events", "research.events"))
                    .sorted().toList();
        }
    }

    @Test
    void aCompletedRunLeavesBothFinalFiles() throws IOException {
        stubRun(RunStatus.COMPLETED, () -> { });
        assertThat(execute()).as(stderr.toString()).isZero();
        assertThat(files()).containsExactly("run-1.events.jsonl", "run-1.json");
    }

    @Test
    void aFailedRunKeepsTheEventsUnfinished() throws IOException {
        stubRun(RunStatus.FAILED, () -> { });
        assertThat(execute()).isEqualTo(1);
        assertThat(files()).containsExactly("research.events.jsonl.part", "run-1.json");
        assertThat(mapper.readTree(out.resolve("run-1.json").toFile()).path("status").asText()).isEqualTo("FAILED");
    }

    @Test
    void whenTheEventsCannotBeFinalizedNoResultLooksSuccessful() throws IOException {
        stubRun(RunStatus.COMPLETED, () -> Files.writeString(out.resolve("run-1.events.jsonl"), "other"));
        assertThat(execute()).isEqualTo(1);
        assertThat(files()).containsExactly("research.events.jsonl.part", "run-1.events.jsonl", "run-1.json.part");
        assertThat(stderr.toString()).contains("run-1", "output was not completed");
    }

    @Test
    void whenTheResultCannotBeWrittenTheExitCodeIsFailedAndNothingIsFinal() throws IOException {
        stubRun(RunStatus.COMPLETED, () -> Files.createDirectory(out.resolve("run-1.json.part")));
        assertThat(execute()).isEqualTo(1);
        assertThat(files()).containsExactly("research.events.jsonl.part", "run-1.json.part");
    }
}
