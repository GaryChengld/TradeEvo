package com.tradeevo.cli;

import java.io.IOException;
import java.io.OutputStream;
import java.io.PrintWriter;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.time.LocalDate;
import java.util.Map;
import java.util.concurrent.Callable;

import org.springframework.beans.factory.config.ConfigurableBeanFactory;
import org.springframework.context.annotation.Scope;
import org.springframework.stereotype.Component;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.tradeevo.config.TradeEvoProperties;
import com.tradeevo.core.data.DataRepository;
import com.tradeevo.core.engine.RunRecord;
import com.tradeevo.core.engine.RunStatus;
import com.tradeevo.core.error.InvalidConfigException;
import com.tradeevo.core.error.TradeEvoException;
import com.tradeevo.core.strategy.StrategyConfig;
import com.tradeevo.research.ResearchDataCollector;
import com.tradeevo.research.ResearchDataWriter;
import com.tradeevo.service.BacktestService;
import com.tradeevo.service.Profiles;
import com.tradeevo.service.StrategyService;

import picocli.CommandLine.ArgGroup;
import picocli.CommandLine.Command;
import picocli.CommandLine.Model.CommandSpec;
import picocli.CommandLine.Option;
import picocli.CommandLine.Spec;

/**
 * {@code backtest} command: the Research Backtest. Runs the same strategy as the API and writes the result,
 * {@code <runId>.json}, and the observed events, {@code <runId>.events.jsonl}, into the output directory. Exit codes:
 * 0 completed, 1 the strategy or the output failed, 2 invalid input (config, arguments, missing data, unusable
 * output directory). Prototype-scoped: picocli writes options into fields, so each
 * execution needs a fresh instance.
 */
@Component
@Scope(ConfigurableBeanFactory.SCOPE_PROTOTYPE)
@Command(name = "backtest", description = "Run a strategy over data files and write the result and research data.")
public class BacktestCommand implements Callable<Integer> {

    static final int EXIT_FAILED = 1;
    static final int EXIT_INVALID = 2;

    static class StrategySource {
        @Option(names = "--config", required = true, description = "Strategy config JSON file.")
        Path config;

        @Option(names = "--strategy-id", required = true, description = "Stored strategy id.")
        String strategyId;
    }

    @ArgGroup(exclusive = true, multiplicity = "1")
    StrategySource source;

    @Option(names = "--strategy-version", description = "Stored strategy version (default: latest).")
    Integer strategyVersion;

    @Option(names = "--profile", description = "Configuration profile of the strategy (default: its defaultProfile).")
    String profile;

    @Option(names = "--from", required = true, description = "First date, yyyy-MM-dd.")
    LocalDate from;

    @Option(names = "--to", required = true, description = "Last date, yyyy-MM-dd.")
    LocalDate to;

    @Option(names = "--data-dir", description = "Data directory (default: tradeevo.data-dir).")
    Path dataDir;

    @Option(names = "--out", description = "Output directory (or set tradeevo.results-dir).")
    Path out;

    @Option(names = {"-h", "--help"}, usageHelp = true, description = "Show this help.")
    boolean help;

    @Spec
    CommandSpec spec;

    private final BacktestService backtests;
    private final StrategyService strategies;
    private final DataRepository defaultData;
    private final ObjectMapper mapper;
    private final Path configuredResultsDir;

    public BacktestCommand(BacktestService backtests, StrategyService strategies,
            DataRepository defaultData, ObjectMapper mapper, TradeEvoProperties properties) {
        this.backtests = backtests;
        this.strategies = strategies;
        this.defaultData = defaultData;
        this.mapper = mapper;
        this.configuredResultsDir = properties.resultsDir();
    }

    @Override
    public Integer call() {
        PrintWriter out = spec.commandLine().getOut();
        PrintWriter err = spec.commandLine().getErr();
        try {
            Path resultsDir = this.out != null ? this.out : configuredResultsDir;
            if (resultsDir == null || resultsDir.toString().isBlank()) {
                err.println("Error: no output directory: pass --out or set tradeevo.results-dir");
                return EXIT_INVALID;
            }
            StrategyConfig config = source.strategyId != null
                    ? strategies.get(source.strategyId, strategyVersion)
                    : mapper.readValue(source.config.toFile(), StrategyConfig.class);
            config = Profiles.select(config, profile);
            StrategyConfig selected = config;
            DataRepository data = dataDir != null ? new DataRepository(dataDir, mapper) : defaultData;
            Files.createDirectories(resultsDir);

            try (ResearchDataWriter writer = new ResearchDataWriter(resultsDir)) {
                ResearchDataCollector collector = new ResearchDataCollector(mapper, writer);
                RunRecord record;
                try {
                    record = backtests.execute(selected, from, to, data, collector);
                } catch (RuntimeException e) {
                    Files.deleteIfExists(writer.partFile()); // nothing ran: leave no empty file
                    throw e;
                }
                try {
                    boolean recorded = record.status() == RunStatus.COMPLETED && collector.failure() == null;
                    Output output = publish(resultsDir, record, writer, collector.failure() == null);
                    printSummary(out, record, output.result());
                    out.printf("Research  %s%s%n", output.events(), recorded ? "" : " (incomplete)");
                    return recorded ? 0 : EXIT_FAILED;
                } catch (IOException e) {
                    err.println("Error: run " + record.runId() + ": output was not completed: " + e.getMessage());
                    return EXIT_FAILED;
                }
            }
        } catch (InvalidConfigException e) {
            err.println("Invalid strategy config:");
            e.getErrors().forEach(error -> err.println("  - " + error));
            return EXIT_INVALID;
        } catch (TradeEvoException e) {
            err.println("Error: " + e.getMessage());
            return EXIT_INVALID;
        } catch (IOException e) {
            err.println("Error: " + e.getMessage());
            return EXIT_INVALID;
        } finally {
            out.flush();
            err.flush();
        }
    }

    private record Output(Path result, Path events) {
    }

    /**
     * Gives the output its final names. The result is written under a {@code .part} name and renamed last, so a
     * {@code <runId>.json} that says COMPLETED always has its complete events beside it.
     */
    private Output publish(Path directory, RunRecord record, ResearchDataWriter writer, boolean allRecorded)
            throws IOException {
        Path result = directory.resolve(record.runId() + ".json");
        Path staged = directory.resolve(record.runId() + ".json.part");
        try (OutputStream stream = Files.newOutputStream(staged, StandardOpenOption.CREATE_NEW)) {
            mapper.writerWithDefaultPrettyPrinter().writeValue(stream, record);
        }
        boolean completed = record.status() == RunStatus.COMPLETED;
        if (completed && !allRecorded) {
            return new Output(staged, writer.partFile()); // must not look like a successful run
        }
        Path events = completed ? writer.complete(record.runId()) : writer.partFile();
        return new Output(Files.move(staged, result), events);
    }

    private static void printSummary(PrintWriter out, RunRecord record, Path resultFile) {
        StrategyConfig strategy = record.strategy();
        out.printf("Run       %s  %s%n", record.runId(), record.status());
        out.printf("Strategy  %s%s (%s)%n", strategy.id(),
                strategy.version() != null ? " v" + strategy.version() : "", strategy.strategyClass());
        out.printf("Data      %d file(s)%s, %s to %s%n", record.dataDates().size(),
                record.manifest() == null ? ""
                        : ", " + record.manifest().closedDates().size() + " closed, "
                                + record.manifest().missingDates().size() + " missing",
                record.startDate(), record.endDate());
        if (record.manifest() != null) {
            out.printf("Engine    %s (%s%s)%n", record.manifest().engineVersion(), record.manifest().engineCommit(),
                    record.manifest().engineDirty() ? ", uncommitted changes" : "");
            out.printf("Hashes    strategy %s  data %s%n", abbreviate(record.manifest().strategyHash()),
                    abbreviate(record.manifest().dataHash()));
        }
        if (record.error() != null) {
            out.printf("Error     %s%n", record.error());
        }
        if (!record.metrics().isEmpty()) {
            out.println("Metrics");
            int width = record.metrics().keySet().stream().mapToInt(String::length).max().orElse(0);
            for (Map.Entry<String, Number> metric : record.metrics().entrySet()) {
                out.printf("  %-" + width + "s  %s%n", metric.getKey(), metric.getValue());
            }
        }
        record.warnings().forEach(warning -> out.println("Warning   " + warning));
        out.printf("Result    %s%n", resultFile);
    }

    private static String abbreviate(String hash) {
        return hash == null ? "-" : hash.substring(0, Math.min(12, hash.length()));
    }
}
