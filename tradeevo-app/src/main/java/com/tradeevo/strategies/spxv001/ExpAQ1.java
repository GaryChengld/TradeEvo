package com.tradeevo.strategies.spxv001;

import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.time.Instant;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.TreeSet;
import java.util.UUID;
import java.util.function.LongSupplier;
import java.util.stream.Collectors;

import com.fasterxml.jackson.databind.JsonNode;
import com.tradeevo.core.engine.EngineVersion;
import com.tradeevo.store.RunArtifactStore;
import com.tradeevo.strategies.spxv002.ExitArm;
import com.tradeevo.strategies.spxv002.FixedEntry;
import com.tradeevo.strategies.spxv002.HistoricalRun;
import com.tradeevo.strategies.spxv002.V002Inputs.SessionContext;
import com.tradeevo.strategies.spxv002.V002Inputs.Variant;
import com.tradeevo.strategies.spxv002.V002Journal;

import static com.tradeevo.strategies.spxv001.ExpAQ1Plan.*;

/**
 * EXP-V002-A-Q1 launcher. PLAN and REGISTER only describe. PREFLIGHT inspects inputs and runs no strategy.
 * G5, G6A, G6C and G7 are historical execution: each needs an authorization record issued for G1b, a clean
 * packaged revision, the physical storage budget and the passed receipt of the stage before it.
 */
public final class ExpAQ1 {
    static final long ESTIMATED_PEAK_BYTES = 21_200_000_000L;
    private static final String SPEC = "ceabb539e313e7a03694e6b6f98583b9df845628";

    private ExpAQ1() {}

    public static void main(String[] args) throws IOException {
        String mode = args.length == 0 ? "" : args[0];
        switch (mode) {
            case "PLAN" -> {
                for (var unit : units()) System.out.println(unit.identity());
                System.out.println("units " + units().size() + "; nothing was executed");
            }
            case "REGISTER" -> {
                writeNew(Path.of(args[1]), ExpAQ1Compare.registerDocument());
                // The value an authorization record has to quote.
                System.out.println("comparisonRegisterSha256 " + ExpAQ1Compare.registerSha256());
            }
            case "PREFLIGHT" -> preflight(args);
            case "G5", "G6A", "G6C", "G7" -> historical(Stage.valueOf(mode), args);
            default -> throw new IllegalArgumentException("Expected PLAN | REGISTER new-file"
                    + " | PREFLIGHT bundle archive reference original-experiment new-output authorization"
                    + " | G5|G6A|G6C|G7 bundle archive reference original-experiment new-stage-dir source-commit"
                    + " authorization-record [prior-stage-dir]");
        }
    }

    private static void preflight(String[] args) throws IOException {
        if (args.length != 7 || !PREFLIGHT_AUTHORIZATION.equals(args[6]))
            throw new IllegalArgumentException("The lifecycle preflight needs its own authorization");
        var population = V002HistoricalPopulation.population(Path.of(args[1]), Path.of(args[2]));
        ExpAQ1Preflight.run(population, Path.of(args[2]), Path.of(args[3]), Path.of(args[4]), Path.of(args[5]));
    }

    /** Every refusal happens before an output directory is created or an input is read for execution. */
    private static void historical(Stage stage, String[] args) throws IOException {
        if (args.length != (stage == Stage.G5 ? 8 : 9))
            throw new IllegalArgumentException("A historical stage needs its authorization record"
                    + (stage == Stage.G5 ? "" : " and the directory of the passed earlier stage"));
        var authorization = authorize(Path.of(args[7]), args[6]);
        V002HistoricalPopulation.requireSource(args[6], EngineVersion.current());
        Path bundle = Path.of(args[1]), archive = Path.of(args[2]), reference = Path.of(args[3]),
                original = Path.of(args[4]), output = Path.of(args[5]);
        Path prior = stage == Stage.G5 ? null : Path.of(args[8]);
        var units = ExpAQ1Plan.units(stage);
        requireApproved(stage, units);
        LongSupplier free = () -> usableSpace(output.toAbsolutePath().getParent());
        HistoricalStorage.requireBudget(free.getAsLong(), ESTIMATED_PEAK_BYTES);
        if (prior != null) requireReceipt(prior, before(stage), args[6], units(before(stage)));
        ExpAQ1Evidence.requireReference(reference, ExpAQ1Evidence.REFERENCE_SHA256, ExpAQ1Evidence.REFERENCE_RUN_ID,
                ExpAQ1Evidence.REFERENCE_SOURCE);
        ExpAQ1Evidence.requireChecksums(original, ExpAQ1Evidence.ORIGINAL_SHA256);
        var population = V002HistoricalPopulation.population(bundle, archive);
        requireConfiguration(population, reference);
        runStage(new Stage_(stage, units, population, archive, reference, original.resolve("treatments"), prior, output,
                args[6], authorization.accepted(), free));
    }

    static void requireConfiguration(V002HistoricalPopulation.Population population, Path reference) throws IOException {
        var json = ExpAQ1Compare.JSON;
        var recorded = json.readTree(Files.readString(reference.resolve("run-manifest.json"))).required("configuration");
        var current = json.valueToTree(population.configuration()).toString();
        if (!current.equals(json.valueToTree(json.treeToValue(recorded, HistoricalRunConfig.class)).toString()))
            throw new IllegalStateException("STOP: execution configuration differs from the reference run manifest");
    }

    record Authorization(Set<String> accepted) {}

    /**
     * The record is the G1b instrument. It binds the experiment, protocol, source, policy, comparison register and
     * the closure of AQ1-R03. A missing, extra-scope or mismatched field refuses the launch.
     */
    static Authorization authorize(Path record, String sourceCommit) throws IOException {
        if (!Files.isRegularFile(record)) throw new IllegalArgumentException("No historical execution authorization record");
        JsonNode body = ExpAQ1Compare.JSON.readTree(Files.readString(record));
        var required = new LinkedHashMap<String, String>();
        required.put("experiment", EXPERIMENT);
        required.put("authorization", EXECUTION_AUTHORIZATION);
        required.put("protocolCommit", PROTOCOL_COMMIT);
        required.put("sourceCommit", sourceCommit);
        required.put("inputQualityPolicy", VixQ1.ID);
        required.put("comparisonRegisterSha256", ExpAQ1Compare.registerSha256());
        required.put("aq1R03", "CLOSED");
        for (var field : required.entrySet())
            if (!field.getValue().equals(body.path(field.getKey()).asText(null)))
                throw new IllegalArgumentException("Historical execution is not authorized: " + field.getKey()
                        + " is missing or differs");
        if (!sourceCommit.matches("[0-9a-f]{40}") || body.path("coordinatorEngineeringAcceptance").asText("").isBlank())
            throw new IllegalArgumentException("Historical execution is not authorized: Coordinator acceptance or source");
        var proposed = ExpAQ1Compare.REGISTER.stream().filter(r -> r.status() == ExpAQ1Compare.Status.PROPOSED)
                .map(ExpAQ1Compare.Rule::id).collect(Collectors.toSet());
        var accepted = new TreeSet<String>();
        body.path("acceptedProposedRules").forEach(id -> accepted.add(id.asText()));
        if (!proposed.containsAll(accepted))
            throw new IllegalArgumentException("Historical execution is not authorized: unknown comparison rule");
        return new Authorization(accepted);
    }

    static Stage before(Stage stage) {
        return switch (stage) {
            case G5 -> null;
            case G6A -> Stage.G5;
            case G6C -> Stage.G6A;
            case G7 -> Stage.G6C;
        };
    }

    /** A stage passed only if its receipt says so for this source and register and its files are unchanged. */
    static void requireReceipt(Path stageDir, Stage stage, String sourceCommit, List<Unit> units) throws IOException {
        Path receipt = stageDir.resolve("receipt.json");
        if (!Files.isRegularFile(receipt))
            throw new IllegalStateException(stage + " has not passed: no receipt in the given directory");
        var body = ExpAQ1Compare.JSON.readTree(Files.readString(receipt));
        var completed = new TreeSet<String>();
        body.path("units").forEach(u -> completed.add(u.asText()));
        var expected = units.stream().map(Unit::identity).collect(Collectors.toCollection(TreeSet::new));
        if (!"PASS".equals(body.path("status").asText()) || !stage.name().equals(body.path("stage").asText())
                || !EXPERIMENT.equals(body.path("experiment").asText())
                || !PROTOCOL_COMMIT.equals(body.path("protocolCommit").asText())
                || !sourceCommit.equals(body.path("sourceCommit").asText())
                || !ExpAQ1Compare.registerSha256().equals(body.path("comparisonRegisterSha256").asText())
                || !completed.equals(expected))
            throw new IllegalStateException(stage + " has not passed for this experiment, source and unit set");
        var files = body.path("files").fields();
        while (files.hasNext()) {
            var file = files.next();
            if (!ExpAReplay.sha256(stageDir.resolve(file.getKey())).equals(file.getValue().asText()))
                throw new IllegalStateException(stage + " output changed after its receipt: " + file.getKey());
        }
    }

    /** One stage. Controlled tests call it with a synthetic population, reference and unit list. */
    record Stage_(Stage stage, List<Unit> units, V002HistoricalPopulation.Population population, Path archive,
                  Path reference, Path originalTreatments, Path prior, Path output, String sourceCommit,
                  Set<String> accepted, LongSupplier free) {}

    static void runStage(Stage_ s) throws IOException {
        Map<LocalDate, List<Unit>> byDate = new TreeMap<>();
        s.units().forEach(u -> byDate.computeIfAbsent(u.date(), d -> new ArrayList<>()).add(u));
        var reference = ExpAQ1Evidence.records(s.reference(), byDate.keySet());
        var entries = ExpAReplay.read(s.reference(), Map.of());
        Map<ExitArm, ExpAQ1Evidence.Records> comparedArms = new LinkedHashMap<>();
        if (s.stage() == Stage.G6A || s.stage() == Stage.G6C)
            for (var arm : s.units().stream().map(Unit::arm).distinct().toList())
                comparedArms.put(arm, ExpAQ1Evidence.records(
                        (s.stage() == Stage.G6A ? s.originalTreatments() : s.prior()).resolve(arm.name()),
                        s.units().stream().filter(u -> u.arm() == arm).map(Unit::date).collect(Collectors.toSet())));

        HistoricalStorage.newCompressedDirectory(s.output());
        var manifest = new LinkedHashMap<String, Object>();
        manifest.put("experiment", EXPERIMENT);
        manifest.put("protocolCommit", PROTOCOL_COMMIT);
        manifest.put("classification", CLASSIFICATION);
        manifest.put("stage", s.stage());
        manifest.put("specification", SPEC);
        manifest.put("inputQualityPolicy", VixQ1.ID);
        manifest.put("sourceCommit", s.sourceCommit());
        manifest.put("engine", EngineVersion.current());
        manifest.put("jvm", System.getProperty("java.vm.name") + " " + System.getProperty("java.runtime.version"));
        manifest.put("referenceRun", s.reference().getFileName().toString());
        manifest.put("populationSha256", V001HistoricalBridge.POPULATION_SHA);
        manifest.put("configuration", s.population().configuration());
        manifest.put("comparisonRegisterSha256", ExpAQ1Compare.registerSha256());
        manifest.put("acceptedProposedRules", s.accepted());
        manifest.put("units", s.units().stream().map(Unit::identity).toList());
        manifest.put("startedAt", Instant.now());
        writeNew(s.output().resolve("stage-manifest.json"), manifest);

        var run = new StageRun(s, reference, entries, comparedArms, byDate);
        try (run) {
            try {
                ExpAReplay.sessions(s.population(), s.archive(), VixInputPolicy.VIX_Q1, run);
                var missing = s.units().stream().map(Unit::identity).filter(u -> !run.completed.contains(u)).toList();
                if (!missing.isEmpty())
                    throw new IllegalStateException("STOP: approved units had no session to run, none is substituted: "
                            + missing);
            } catch (IOException | RuntimeException | Error failure) {
                run.recordIncomplete(failure);
                throw failure;
            }
        }
        writeReceipt(s, run.completed);
    }

    /** The open state of one stage: per-arm record files, the storage guard and the completed units. */
    private static final class StageRun implements ExpAReplay.SessionVisitor, AutoCloseable {
        private final Stage_ s;
        private final ExpAQ1Evidence.Records reference;
        private final ExpAReplay.Original entries;
        private final Map<ExitArm, ExpAQ1Evidence.Records> comparedArms;
        private final Map<LocalDate, List<Unit>> byDate;
        private final Map<ExitArm, BufferedWriter[]> writers = new LinkedHashMap<>();
        private final HistoricalStorage.Guard guard;
        private final BufferedWriter units, comparisons;
        final List<String> completed = new ArrayList<>();
        private String boundary = "before the first unit";

        StageRun(Stage_ s, ExpAQ1Evidence.Records reference, ExpAReplay.Original entries,
                Map<ExitArm, ExpAQ1Evidence.Records> comparedArms, Map<LocalDate, List<Unit>> byDate) throws IOException {
            this.s = s;
            this.reference = reference;
            this.entries = entries;
            this.comparedArms = comparedArms;
            this.byDate = byDate;
            guard = new HistoricalStorage.Guard(s.output(), s.units().size(), s.free());
            units = Files.newBufferedWriter(s.output().resolve("units.jsonl"), StandardOpenOption.CREATE_NEW);
            comparisons = Files.newBufferedWriter(s.output().resolve("comparisons.jsonl"), StandardOpenOption.CREATE_NEW);
        }

        /** Every session is prepared so that prior-session context is kept; only the approved units run. */
        @Override public void visit(LocalDate date, JsonNode raw, V001HistoricalInputs.Prepared prepared,
                SessionContext context) throws IOException {
            for (var unit : byDate.getOrDefault(date, List.of())) run(unit, raw, prepared, context);
        }

        private void run(Unit unit, JsonNode raw, V001HistoricalInputs.Prepared prepared, SessionContext context)
                throws IOException {
            boundary = unit.identity();
            guard.beforeUnit();
            var date = unit.date();
            var arm = unit.arm();
            var entry = entries.entry(date);
            if (entry == null) throw new IllegalStateException("STOP: no recorded entry to replay for " + date);
            Path armDir = s.output().resolve(arm.name());
            var writer = writers.get(arm);
            if (writer == null) {
                Files.createDirectory(armDir);
                writer = new BufferedWriter[] {
                        Files.newBufferedWriter(armDir.resolve("sessions.jsonl"), StandardOpenOption.CREATE_NEW),
                        Files.newBufferedWriter(armDir.resolve("decisions.jsonl"), StandardOpenOption.CREATE_NEW)};
                writers.put(arm, writer);
            }
            var artifacts = new RunArtifactStore(armDir, ExpAQ1Compare.JSON_WRITER);
            var configuration = s.population().configuration();
            var identity = new V002Journal.Identity("V002", "r5", SPEC, s.sourceCommit(), "MODEL / V001 inherited F5",
                    Map.of("pricing", configuration.model().provenance()), Variant.E0_H, V002Journal.effectiveParameters());
            var binding = new HistoricalRun.Binding(UUID.randomUUID(), identity, context, prepared.series(), configuration,
                    prepared.day().at(SessionInputs.CLOSE).plusSeconds(1200));
            var journal = new V002Journal();
            artifacts.save(binding.runId().toString(), "v001-preparation", Map.of("provenance", prepared.provenance(),
                    "coverageIssues", prepared.issues(), "pricingEvidence", prepared.pricingEvidence()));
            var result = HistoricalRun.runPrepared(binding, raw, null, prepared.history(), prepared.settlement(), journal,
                    artifacts, new FixedEntry.Experiment(arm, entry, EXPERIMENT, true));
            V002HistoricalPopulation.summarize(writer[0], writer[1], result, journal);
            V002HistoricalPopulation.line(units, Map.of("unit", unit.identity(), "arm", arm, "date", date,
                    "runId", binding.runId(), "status", result.status(), "finishedAt", Instant.now()));
            ExpAReplay.requireUsable(arm, date, prepared.settlement() != null, result);
            compare(unit, armDir);
            completed.add(unit.identity());
            guard.afterUnit(V002HistoricalPopulation.unitDirectory(armDir, binding.runId()),
                    Map.of("unit", unit.identity()));
            System.out.printf("%s %s %s%n", unit.identity(), result.status(), result.accountingStatus());
        }

        /** Stops on the first differing unit; both values are kept in comparisons.jsonl. */
        private void compare(Unit unit, Path armDir) throws IOException {
            var date = unit.date();
            var produced = ExpAQ1Evidence.records(armDir, Set.of(date));
            var mine = produced.identity(date);
            var differences = new ArrayList<ExpAQ1Compare.Difference>(ExpAQ1Evidence.entryDifferences(
                    reference.row(date), reference.identity(date), produced.row(date), mine));
            var kind = switch (unit.stage()) {
                case G5 -> ExpAQ1Compare.Comparison.C;
                case G6A -> ExpAQ1Compare.Comparison.B;
                case G6C -> ExpAQ1Compare.Comparison.D;
                case G7 -> null;
            };
            if (kind != null) {
                var expected = unit.stage() == Stage.G5 ? reference : comparedArms.get(unit.arm());
                var compare = new ExpAQ1Compare(kind, expected.identity(date), mine, s.accepted());
                compare.rows(expected, produced, date);
                // Original treatment journals are not retained, so B compares retained records only.
                if (kind != ExpAQ1Compare.Comparison.B) compare.artifacts(expected, produced, date);
                differences.addAll(compare.differences());
            }
            V002HistoricalPopulation.line(comparisons, Map.of("unit", unit.identity(),
                    "comparison", kind == null ? "ENTRY_INVARIANCE" : kind.name(),
                    "status", differences.isEmpty() ? "PASS" : "FAIL", "differences", differences));
            if (!differences.isEmpty())
                throw new IllegalStateException("STOP: " + unit.identity() + " differs from its reference in "
                        + differences.size() + " places, first " + differences.getFirst().path());
        }

        void recordIncomplete(Throwable failure) {
            try {
                writeNew(s.output().resolve("incomplete.json"), Map.of("status", "STOPPED", "stage", s.stage(),
                        "stoppedAt", Instant.now(), "boundary", boundary, "completedUnits", completed,
                        "reason", failure.getClass().getName() + ": " + failure.getMessage()));
            } catch (IOException | RuntimeException secondary) {
                failure.addSuppressed(secondary);
            }
        }

        @Override public void close() throws IOException {
            units.close();
            comparisons.close();
            for (var pair : writers.values()) for (var writer : pair) writer.close();
        }
    }

    private static void writeReceipt(Stage_ s, List<String> completed) throws IOException {
        var files = new TreeMap<String, String>();
        var names = new ArrayList<>(List.of("stage-manifest.json", "units.jsonl", "comparisons.jsonl"));
        for (var arm : s.units().stream().map(Unit::arm).distinct().toList()) {
            names.add(arm + "/sessions.jsonl");
            names.add(arm + "/decisions.jsonl");
        }
        for (var name : names) files.put(name, ExpAReplay.sha256(s.output().resolve(name)));
        var receipt = new LinkedHashMap<String, Object>();
        receipt.put("experiment", EXPERIMENT);
        receipt.put("stage", s.stage());
        receipt.put("status", "PASS");
        receipt.put("decides", switch (s.stage()) {
            case G5 -> "G5";
            case G6A -> "G6a, G6b";
            case G6C -> "G6c, G6d, G6";
            case G7 -> "G7 execution and entry invariance; arm invariance and accounting are decided with G8";
        });
        receipt.put("protocolCommit", PROTOCOL_COMMIT);
        receipt.put("sourceCommit", s.sourceCommit());
        receipt.put("comparisonRegisterSha256", ExpAQ1Compare.registerSha256());
        receipt.put("units", completed);
        receipt.put("files", files);
        receipt.put("finishedAt", Instant.now());
        writeNew(s.output().resolve("receipt.json"), receipt);
    }

    private static long usableSpace(Path path) {
        try {
            return Files.getFileStore(path).getUsableSpace();
        } catch (IOException e) {
            throw new java.io.UncheckedIOException(e);
        }
    }

    static void writeNew(Path path, Object data) throws IOException {
        V002HistoricalPopulation.writeNew(path, data);
    }
}
