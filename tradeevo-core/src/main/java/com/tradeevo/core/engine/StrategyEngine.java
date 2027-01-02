package com.tradeevo.core.engine;

import java.time.Clock;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.UUID;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

import com.tradeevo.core.Identifiers;
import com.tradeevo.core.data.DataCoverage;
import com.tradeevo.core.data.DataFile;
import com.tradeevo.core.data.DataSet;
import com.tradeevo.core.data.SessionSource;
import com.tradeevo.core.error.InvalidConfigException;
import com.tradeevo.core.observe.ExecutionObserver;
import com.tradeevo.core.strategy.PriorData;
import com.tradeevo.core.rule.RuleFactory;
import com.tradeevo.core.rule.RuleRegistry;
import com.tradeevo.core.rule.RuleStats;
import com.tradeevo.core.rule.RuleSet;
import com.tradeevo.core.rule.types.CoreRuleTypes;
import com.tradeevo.core.strategy.RunMode;
import com.tradeevo.core.strategy.Strategy;
import com.tradeevo.core.strategy.StrategyClassRegistry;
import com.tradeevo.core.strategy.StrategyConfig;
import com.tradeevo.core.strategy.StrategyResult;
import com.tradeevo.core.strategy.StrategyRunContext;

/** Validates a strategy config, builds its rules, and triggers its strategy class on raw data. */
public class StrategyEngine {

    private static final Logger log = LoggerFactory.getLogger(StrategyEngine.class);
    private static final DateTimeFormatter RUN_ID_TIME =
            DateTimeFormatter.ofPattern("yyyyMMdd-HHmmss").withZone(ZoneOffset.UTC);

    private final StrategyClassRegistry strategies;
    private final RuleFactory ruleFactory;
    private final Clock clock;

    /** An engine with the built-in rule types and the given strategies, for use without Spring. */
    public static StrategyEngine create(List<Strategy> strategies) {
        return new StrategyEngine(new StrategyClassRegistry(strategies),
                new RuleFactory(new RuleRegistry(CoreRuleTypes.builtIns())), Clock.systemUTC());
    }

    public StrategyEngine(StrategyClassRegistry strategies, RuleFactory ruleFactory, Clock clock) {
        this.strategies = strategies;
        this.ruleFactory = ruleFactory;
        this.clock = clock;
    }

    /** Returns every problem with the config; empty when it can run. */
    public List<String> validate(StrategyConfig config) {
        List<String> errors = new ArrayList<>();
        if (config == null) {
            errors.add("strategy config is required");
            return errors;
        }
        if (config.id() == null || config.id().isBlank()) {
            errors.add("id: required");
        } else if (!Identifiers.isValid(config.id())) {
            errors.add("id: " + Identifiers.RULE);
        }
        if (config.dataset() != null && !Identifiers.isValid(config.dataset())) {
            errors.add("dataset: " + Identifiers.RULE);
        }
        if (config.settings() != null && !config.settings().isNull() && !config.settings().isObject()) {
            errors.add("settings: must be an object");
        }
        Strategy strategy = null;
        if (config.strategyClass() == null || config.strategyClass().isBlank()) {
            errors.add("strategyClass: required");
        } else {
            strategy = strategies.find(config.strategyClass()).orElse(null);
            if (strategy == null) {
                errors.add("strategyClass: unknown strategy class '" + config.strategyClass() + "' (available: "
                        + strategies.all().stream().map(StrategyClassRegistry.StrategyClassInfo::className).toList() + ")");
            }
        }
        List<String> ruleErrors = ruleFactory.validateRuleConfigs(config.rules());
        errors.addAll(ruleErrors);
        if (strategy != null && ruleErrors.isEmpty()) {
            errors.addAll(strategy.validate(config));
        }
        return errors;
    }

    /** @throws InvalidConfigException listing every problem, if the config cannot run */
    public void requireValid(StrategyConfig config) {
        List<String> errors = validate(config);
        if (!errors.isEmpty()) {
            throw new InvalidConfigException(errors);
        }
    }

    /**
     * Runs the strategy. An invalid config throws {@link InvalidConfigException}; an exception
     * thrown by the strategy itself (including a rule with {@code onUnknown: FAIL} that cannot be
     * decided) produces a {@link RunStatus#FAILED} record.
     *
     * @param startDate the requested range start, recorded as-is (null for evaluations)
     * @param endDate   the requested range end, recorded as-is (null for evaluations)
     */
    public RunRecord run(StrategyConfig config, List<DataFile> data, RunMode mode, LocalDate startDate, LocalDate endDate) {
        return run(config, data, mode, startDate, endDate, SessionSource.NONE);
    }

    /** As above, with {@code sessions} to supply earlier sessions a strategy requires. */
    public RunRecord run(StrategyConfig config, List<DataFile> data, RunMode mode, LocalDate startDate, LocalDate endDate,
            SessionSource sessions) {
        return run(config, data, DataCoverage.NONE, mode, startDate, endDate, ExecutionObserver.NONE, sessions);
    }

    /** Runs over a loaded date range; closed and missing dates go into the manifest, missing ones into warnings. */
    public RunRecord run(StrategyConfig config, DataSet data, RunMode mode, LocalDate startDate, LocalDate endDate) {
        return run(config, data, mode, startDate, endDate, ExecutionObserver.NONE);
    }

    /**
     * As {@link #run(StrategyConfig, DataSet, RunMode, LocalDate, LocalDate)}, with an observer of the execution. The
     * observer does not change the run. If it throws, the run is {@link RunStatus#FAILED}.
     */
    public RunRecord run(StrategyConfig config, DataSet data, RunMode mode, LocalDate startDate, LocalDate endDate,
            ExecutionObserver observer) {
        return run(config, data, mode, startDate, endDate, observer, SessionSource.NONE);
    }

    /** As above, with {@code sessions} to supply earlier sessions a strategy requires. */
    public RunRecord run(StrategyConfig config, DataSet data, RunMode mode, LocalDate startDate, LocalDate endDate,
            ExecutionObserver observer, SessionSource sessions) {
        return run(config, data.files(), data.coverage(), mode, startDate, endDate, observer, sessions);
    }

    private RunRecord run(StrategyConfig config, List<DataFile> data, DataCoverage coverage, RunMode mode,
            LocalDate startDate, LocalDate endDate, ExecutionObserver observer, SessionSource sessions) {
        requireValid(config);
        Strategy strategy = strategies.find(config.strategyClass()).orElseThrow();
        RuleSet rules = ruleFactory.buildRuleSet(config.rules());
        List<LocalDate> dataDates = data.stream().map(DataFile::date).filter(Objects::nonNull).toList();
        // A missing or unusable dependency rejects the run here, before it starts.
        PriorData priorData = strategy.priorData(config, data, sessions);
        // Fingerprint the inputs before the strategy sees them.
        RunManifest manifest = RunManifest.of(EngineVersion.current(), config, data, coverage, priorData.fingerprints());

        Instant startedAt = clock.instant();
        String runId = RUN_ID_TIME.format(startedAt) + "-" + UUID.randomUUID().toString().substring(0, 8);
        try {
            StrategyResult result = strategy.run(new StrategyRunContext(config, rules, data, mode, observer, priorData));
            if (result == null) {
                throw new IllegalStateException(config.strategyClass() + " returned no result");
            }
            Map<String, RuleStats> stats = rules.stats();
            List<String> warnings = new ArrayList<>(result.warnings());
            warnings.addAll(coverageWarnings(coverage));
            warnings.addAll(unknownWarnings(stats));
            return new RunRecord(runId, RunStatus.COMPLETED, mode, config, startDate, endDate, dataDates,
                    result.metrics(), result.details(), warnings, null, startedAt, clock.instant(),
                    stats, manifest.withAssumptions(result.assumptions()));
        } catch (RuntimeException e) {
            log.warn("Run {} of strategy {} v{} failed", runId, config.id(), config.version(), e);
            String message = e.getClass().getSimpleName() + (e.getMessage() != null ? ": " + e.getMessage() : "");
            return new RunRecord(runId, RunStatus.FAILED, mode, config, startDate, endDate, dataDates,
                    Map.of(), null, coverageWarnings(coverage), message, startedAt, clock.instant(), rules.stats(), manifest);
        }
    }

    private static List<String> coverageWarnings(DataCoverage coverage) {
        List<LocalDate> missing = coverage.missingDates();
        if (missing.isEmpty()) {
            return List.of();
        }
        int shown = Math.min(missing.size(), 10);
        String dates = String.join(", ", missing.subList(0, shown).stream().map(LocalDate::toString).toList())
                + (missing.size() > shown ? ", ... (" + (missing.size() - shown) + " more)" : "");
        return List.of(missing.size() + " date(s) have no data file and were skipped: " + dates
                + ". Mark non-trading days with {\"session\": \"closed\"} files so real gaps stand out.");
    }

    private static List<String> unknownWarnings(Map<String, RuleStats> stats) {
        List<String> warnings = new ArrayList<>();
        stats.forEach((name, counts) -> {
            if (counts.unknown() > 0) {
                warnings.add("rule '" + name + "' was UNKNOWN for " + counts.unknown() + " of "
                        + (counts.matched() + counts.notMatched() + counts.unknown())
                        + " evaluations (missing or incompatible facts)");
            }
        });
        return warnings;
    }
}
