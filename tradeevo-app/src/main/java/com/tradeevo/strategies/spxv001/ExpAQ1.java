package com.tradeevo.strategies.spxv001;

import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.security.MessageDigest;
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
 * packaged revision, the physical storage budget and every earlier stage directory, whose evidence is verified and
 * compared again before anything runs.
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
                // The file holds exactly the digested bytes, so its SHA-256 is the digest.
                Files.write(Path.of(args[1]), ExpAQ1Register.digestedBytes(), StandardOpenOption.CREATE_NEW);
                // The value an authorization record has to quote.
                System.out.println("comparisonRegisterSha256 " + ExpAQ1Compare.registerSha256());
            }
            case "PREFLIGHT" -> preflight(args);
            case "G5", "G6A", "G6C", "G7" -> historical(Stage.valueOf(mode), args);
            default -> throw new IllegalArgumentException("Expected PLAN | REGISTER new-file"
                    + " | PREFLIGHT bundle archive reference original-experiment new-output authorization"
                    + " | G5|G6A|G6C|G7 bundle archive reference original-experiment new-stage-dir source-commit"
                    + " authorization-record [every earlier stage directory, in order]");
        }
    }

    private static void preflight(String[] args) throws IOException {
        if (args.length != 7 || !PREFLIGHT_AUTHORIZATION.equals(args[6]))
            throw new IllegalArgumentException("The lifecycle preflight needs its own authorization");
        var population = V002HistoricalPopulation.population(Path.of(args[1]), Path.of(args[2]));
        ExpAQ1Preflight.run(population, Path.of(args[2]), Path.of(args[3]), Path.of(args[4]), Path.of(args[5]));
    }

    /** The earlier stages a launch has to name, in order. */
    static List<Stage> earlier(Stage stage) {
        var out = new ArrayList<Stage>();
        for (var at = before(stage); at != null; at = before(at)) out.add(0, at);
        return out;
    }

    /** Every refusal happens before an output directory is created or an input is read for execution. */
    private static void historical(Stage stage, String[] args) throws IOException {
        if (args.length != 8 + earlier(stage).size())
            throw new IllegalArgumentException("A historical stage needs its authorization record"
                    + (stage == Stage.G5 ? "" : " and the directory of every earlier stage"));
        var authorization = authorize(Path.of(args[7]), args[6]);
        V002HistoricalPopulation.requireSource(args[6], EngineVersion.current());
        Path bundle = Path.of(args[1]), archive = Path.of(args[2]), reference = Path.of(args[3]),
                original = Path.of(args[4]), output = Path.of(args[5]);
        var prior = new LinkedHashMap<Stage, Path>();
        for (int i = 0; i < earlier(stage).size(); i++) prior.put(earlier(stage).get(i), Path.of(args[8 + i]));
        var units = ExpAQ1Plan.units(stage);
        requireApproved(stage, units);
        LongSupplier free = () -> usableSpace(output.toAbsolutePath().getParent());
        HistoricalStorage.requireBudget(free.getAsLong(), ESTIMATED_PEAK_BYTES);
        ExpAQ1Evidence.requireReference(reference, ExpAQ1Evidence.REFERENCE_SHA256, ExpAQ1Evidence.REFERENCE_RUN_ID,
                ExpAQ1Evidence.REFERENCE_SOURCE);
        ExpAQ1Evidence.requireChecksums(original, ExpAQ1Evidence.ORIGINAL_SHA256);
        var evidence = new Evidence(reference, original.resolve("treatments"), ExpAQ1Evidence.artifactPins());
        requireChain(stage, prior, new Binding(args[6], authorization.sha256()), evidence, ExpAQ1Plan::units);
        var population = V002HistoricalPopulation.population(bundle, archive);
        requireConfiguration(population, reference);
        runStage(new Stage_(stage, units, population, archive, evidence, prior, output, args[6],
                authorization.sha256(), free));
    }

    static void requireConfiguration(V002HistoricalPopulation.Population population, Path reference) throws IOException {
        var json = ExpAQ1Compare.JSON;
        var recorded = ExpAQ1Compare.read(reference.resolve("run-manifest.json")).required("configuration");
        var current = json.valueToTree(population.configuration()).toString();
        if (!current.equals(json.valueToTree(json.treeToValue(recorded, HistoricalRunConfig.class)).toString()))
            throw new IllegalStateException("STOP: execution configuration differs from the reference run manifest");
    }

    record Authorization(String sha256) {}

    /** What must be identical in the authorization, manifest, receipt and rows of every stage. */
    record Binding(String sourceCommit, String authorizationSha256) {
        Map<String, String> fields() {
            var out = new LinkedHashMap<String, String>();
            out.put("experiment", EXPERIMENT);
            out.putAll(ExpAQ1Contract.identity());
            out.put("sourceCommit", sourceCommit);
            out.put("comparisonRegisterSha256", ExpAQ1Compare.registerSha256());
            out.put("documentSchemaSha256", ExpAQ1Schema.sha256());
            out.put("authorizationSha256", authorizationSha256);
            return out;
        }
    }

    /**
     * The record is the G1b instrument. It binds the experiment, the frozen parent and supplement, source, policy,
     * comparison register and the closure of AQ1-R03. A missing or mismatched field refuses the launch, and so
     * does a field this launcher does not know.
     */
    static Authorization authorize(Path record, String sourceCommit) throws IOException {
        if (!Files.isRegularFile(record)) throw new IllegalArgumentException("No historical execution authorization record");
        byte[] bytes = Files.readAllBytes(record);
        JsonNode body = ExpAQ1Compare.read(new String(bytes, java.nio.charset.StandardCharsets.UTF_8));
        var required = new LinkedHashMap<String, String>();
        required.put("experiment", EXPERIMENT);
        required.put("authorization", EXECUTION_AUTHORIZATION);
        required.putAll(ExpAQ1Contract.identity());
        required.put("sourceCommit", sourceCommit);
        required.put("inputQualityPolicy", VixQ1.ID);
        required.put("comparisonRegisterSha256", ExpAQ1Compare.registerSha256());
        required.put("aq1R03", "CLOSED");
        for (var field : required.entrySet())
            if (!body.path(field.getKey()).isTextual() || !field.getValue().equals(body.path(field.getKey()).textValue()))
                throw new IllegalArgumentException("Historical execution is not authorized: " + field.getKey()
                        + " is missing or differs");
        if (!sourceCommit.matches("[0-9a-f]{40}") || body.path("coordinatorEngineeringAcceptance").asText("").isBlank())
            throw new IllegalArgumentException("Historical execution is not authorized: Coordinator acceptance or source");
        body.fieldNames().forEachRemaining(name -> {
            if (!required.containsKey(name) && !name.equals("coordinatorEngineeringAcceptance"))
                throw new IllegalArgumentException("Historical execution is not authorized: unknown field " + name);
        });
        return new Authorization(sha256(bytes));
    }

    private static String sha256(byte[] bytes) {
        try {
            return java.util.HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(bytes));
        } catch (java.security.NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
    }

    static Stage before(Stage stage) {
        return switch (stage) {
            case G5 -> null;
            case G6A -> Stage.G5;
            case G6C -> Stage.G6A;
            case G7 -> Stage.G6C;
        };
    }

    static ExpAQ1Register.Comparison comparisonOf(Stage stage) {
        return switch (stage) {
            case G5 -> ExpAQ1Register.Comparison.C;
            case G6A, G7 -> ExpAQ1Register.Comparison.B;
            case G6C -> ExpAQ1Register.Comparison.D;
        };
    }

    /**
     * A stage passed only if its receipt and manifest carry this binding and unit set, its directory holds exactly
     * the listed files with the listed contents, and every unit has its artifacts and one passing comparison row.
     */
    static void requireReceipt(Path stageDir, Stage stage, Binding binding, List<Unit> units) throws IOException {
        Path receipt = stageDir.resolve("receipt.json");
        if (!Files.isRegularFile(receipt))
            throw new IllegalStateException(stage + " has not passed: no receipt in the given directory");
        requireEvidence(stageDir, stage, binding, units, ExpAQ1Compare.read(receipt));
    }

    /** The checks of {@link #requireReceipt}, also run on a receipt before it is written. */
    private static void requireEvidence(Path stageDir, Stage stage, Binding binding, List<Unit> units, JsonNode body)
            throws IOException {
        var expected = units.stream().map(Unit::identity).collect(Collectors.toCollection(TreeSet::new));
        requireBinding(stage, "receipt", body, binding);
        if (!"PASS".equals(body.path("status").asText()) || !stage.name().equals(body.path("stage").asText())
                || !expected.equals(texts(body.path("units"))) || body.path("units").size() != expected.size())
            throw new IllegalStateException(stage + " has not passed for this experiment, source and unit set");

        var listed = new TreeMap<String, String>();
        body.path("files").fields().forEachRemaining(f -> listed.put(f.getKey(), f.getValue().asText()));
        var present = inventory(stageDir);
        if (!present.keySet().equals(listed.keySet())) {
            var extra = new TreeSet<>(present.keySet());
            extra.removeAll(listed.keySet());
            var gone = new TreeSet<>(listed.keySet());
            gone.removeAll(present.keySet());
            throw new IllegalStateException(stage + " output changed after its receipt: files missing " + gone
                    + ", not listed " + extra);
        }
        for (var file : listed.entrySet())
            if (!file.getValue().equals(present.get(file.getKey())))
                throw new IllegalStateException(stage + " output changed after its receipt: " + file.getKey());

        var required = new ArrayList<>(List.of("stage-manifest.json", "units.jsonl", "comparisons.jsonl"));
        for (var arm : units.stream().map(Unit::arm).distinct().toList()) {
            required.add(arm + "/sessions.jsonl");
            required.add(arm + "/decisions.jsonl");
        }
        for (var name : required)
            if (!listed.containsKey(name))
                throw new IllegalStateException(stage + " evidence is incomplete: " + name);

        var manifest = ExpAQ1Compare.read(stageDir.resolve("stage-manifest.json"));
        requireBinding(stage, "stage manifest", manifest, binding);
        if (!stage.name().equals(manifest.path("stage").asText()) || !expected.equals(texts(manifest.path("units")))
                || !manifest.path("priorReceiptSha256").equals(body.path("priorReceiptSha256")))
            throw new IllegalStateException(stage + " manifest disagrees with its receipt");
        requireIntegrityStatement(stage, "receipt", body);
        requireIntegrityStatement(stage, "stage manifest", manifest);

        var ran = new TreeSet<String>();
        for (var row : lines(stageDir.resolve("units.jsonl"))) {
            var id = row.path("unit").asText();
            if (!ran.add(id)) throw new IllegalStateException(stage + " ran a unit twice: " + id);
            var run = V002HistoricalPopulation.unitDirectory(stageDir.resolve(row.path("arm").asText()),
                    UUID.fromString(row.path("runId").asText()));
            for (var name : List.of("v001-preparation", "v002-binding", "v002-journal", "v002-result"))
                if (!Files.isRegularFile(run.resolve("artifacts").resolve(name + ".json")))
                    throw new IllegalStateException(stage + " evidence is incomplete: " + name + " of " + id);
        }
        var compared = new TreeSet<String>();
        for (var row : lines(stageDir.resolve("comparisons.jsonl"))) {
            var id = row.path("unit").asText();
            requireBinding(stage, "comparison row", row, binding);
            if (!compared.add(id) || !"PASS".equals(row.path("status").asText())
                    || !comparisonOf(stage).name().equals(row.path("comparison").asText())
                    || !row.path("differences").isArray() || !row.path("differences").isEmpty())
                throw new IllegalStateException(stage + " has not passed: comparison of " + id);
        }
        if (!ran.equals(expected) || !compared.equals(expected))
            throw new IllegalStateException(stage + " evidence is incomplete: units or comparisons are missing");
        if (stage == Stage.G7) requireExplanatory(stageDir, units, listed.keySet());
    }

    private static void requireIntegrityStatement(Stage stage, String what, JsonNode body) {
        var statement = body.path("artifactIntegrity");
        String identity = statement.path(ExpAQ1Evidence.CURRENT_IDENTITY).asText(),
                detection = statement.path(ExpAQ1Evidence.POST_PIN).asText();
        if (!"NOT_ESTABLISHED".equals(statement.path(ExpAQ1Evidence.ORIGINAL_INTEGRITY).asText())
                || !(identity.equals("VERIFIED") && detection.equals("ENABLED")
                        || identity.equals("NOT_VERIFIED") && detection.equals("NOT_ENFORCED")))
            throw new IllegalStateException(stage + " has not passed: the " + what
                    + " does not state its artifact integrity");
    }

    private static final Set<String> DIFFERENCE_FIELDS = Set.of("location", "path", "expected", "actual", "rule");

    /**
     * Each affected unit has its own explanatory file of comparison B, listed, complete and as its row summarises
     * it; there is no other file.
     */
    private static void requireExplanatory(Path stageDir, List<Unit> units, Set<String> listed) throws IOException {
        var rows = new LinkedHashMap<String, JsonNode>();
        for (var row : lines(stageDir.resolve("comparisons.jsonl"))) rows.put(row.path("unit").asText(), row);
        var names = new TreeSet<String>();
        for (var unit : units) {
            var name = explanationName(unit);
            names.add(name);
            var summary = rows.get(unit.identity()).path("explanatory");
            if (!listed.contains(name) || !"B".equals(summary.path("comparison").asText())
                    || !summary.path("judged").isBoolean() || summary.path("judged").booleanValue()
                    || !name.equals(summary.path("file").asText()) || !summary.path("differences").isIntegralNumber()
                    || !summary.path("byPath").isObject())
                throw new IllegalStateException("G7 evidence is incomplete: explanatory evidence of " + unit.identity());
            var byPath = new TreeMap<String, Integer>();
            int count = 0;
            for (var difference : lines(stageDir.resolve(name))) {
                var fields = new TreeSet<String>();
                difference.fieldNames().forEachRemaining(fields::add);
                if (!fields.equals(new TreeSet<>(DIFFERENCE_FIELDS)) || !difference.path("path").isTextual()
                        || !difference.path("location").isTextual())
                    throw new IllegalStateException("G7 evidence is malformed: " + name);
                byPath.merge(difference.path("path").textValue(), 1, Integer::sum);
                count++;
            }
            var summarised = new TreeMap<String, Integer>();
            summary.path("byPath").fields().forEachRemaining(e -> summarised.put(e.getKey(), e.getValue().asInt()));
            if (count != summary.path("differences").asInt() || !byPath.equals(summarised))
                throw new IllegalStateException("G7 evidence is incomplete or substituted: " + name);
        }
        var present = listed.stream().filter(f -> f.startsWith("explanatory/")).collect(Collectors.toSet());
        if (!present.equals(names))
            throw new IllegalStateException("G7 evidence holds explanatory files of no approved unit");
    }

    private static String explanationName(Unit unit) {
        return "explanatory/" + unit.arm() + "-" + unit.date() + ".jsonl";
    }

    /**
     * Runs comparison B of every affected unit again from the preserved files: it must be free of invalid evidence
     * and give exactly the recorded explanatory file.
     */
    static void requireExplanations(Path stageDir, Evidence evidence, List<Unit> units, Map<Stage, Path> prior,
            String sourceCommit) throws IOException {
        var checker = new Checker(evidence, Stage.G7, units, prior);
        var scratch = Files.createTempDirectory("expaq1-explanation");
        try {
            for (var unit : units) {
                var produced = ExpAQ1Evidence.records(stageDir.resolve(unit.arm().name()), Set.of(unit.date()));
                var again = scratch.resolve(unit.arm() + "-" + unit.date() + ".jsonl");
                var differences = new ArrayList<>(checker.check(unit, produced, again).differences());
                differences.addAll(provenance(produced, unit.date(), sourceCommit));
                if (!differences.isEmpty())
                    throw new IllegalStateException("STOP: G7 evidence of " + unit.identity() + " is not valid: "
                            + differences.getFirst().path());
                if (Files.mismatch(again, stageDir.resolve(explanationName(unit))) != -1)
                    throw new IllegalStateException("STOP: G7 explanatory file of " + unit.identity()
                            + " is not the comparison of the preserved evidence");
                Files.delete(again);
            }
        } finally {
            try (var left = Files.list(scratch)) {
                for (var file : left.toList()) Files.delete(file);
            }
            Files.delete(scratch);
        }
    }

    /** A produced run must record the source revision this stage is bound to. */
    static List<ExpAQ1Compare.Difference> provenance(ExpAQ1Evidence.Records produced, LocalDate date,
            String sourceCommit) {
        var recorded = produced.identity(date).sourceCommit();
        return recorded.equals(sourceCommit) ? List.of() : List.of(new ExpAQ1Compare.Difference("provenance",
                "session.result.binding.identity.implementation", sourceCommit, recorded, null));
    }

    private static void requireBinding(Stage stage, String what, JsonNode body, Binding binding) {
        for (var field : binding.fields().entrySet())
            if (!field.getValue().equals(body.path(field.getKey()).textValue()))
                throw new IllegalStateException(stage + " has not passed: " + what + " " + field.getKey()
                        + " is missing or differs");
    }

    private static TreeSet<String> texts(JsonNode array) {
        var out = new TreeSet<String>();
        array.forEach(n -> out.add(n.asText()));
        return out;
    }

    private static List<JsonNode> lines(Path file) throws IOException {
        var out = new ArrayList<JsonNode>();
        for (var line : Files.readAllLines(file)) out.add(ExpAQ1Compare.read(line));
        return out;
    }

    /** Every file under a stage directory except its receipt, with its SHA-256. */
    private static Map<String, String> inventory(Path stageDir) throws IOException {
        var out = new TreeMap<String, String>();
        try (var files = Files.walk(stageDir)) {
            for (var file : files.filter(Files::isRegularFile).toList()) {
                var name = stageDir.relativize(file).toString().replace('\\', '/');
                if (!name.equals("receipt.json")) out.put(name, ExpAReplay.sha256(file));
            }
        }
        return out;
    }

    /** The reference and original evidence a comparison reads, and the pins of their artifacts. */
    record Evidence(Path reference, Path originalTreatments, Map<String, String> pins) {}

    /**
     * Every earlier stage, in order: its receipt, the link to the receipt before it, and its comparisons run again
     * from the preserved files. A recorded PASS alone decides nothing.
     */
    static void requireChain(Stage stage, Map<Stage, Path> prior, Binding binding, Evidence evidence,
            java.util.function.Function<Stage, List<Unit>> unitsOf) throws IOException {
        String link = null;
        for (var at : earlier(stage)) {
            var dir = prior.get(at);
            if (dir == null) throw new IllegalStateException(at + " has not passed: its directory is not given");
            var units = unitsOf.apply(at);
            requireReceipt(dir, at, binding, units);
            var recorded = ExpAQ1Compare.read(dir.resolve("receipt.json")).path("priorReceiptSha256").textValue();
            if (!java.util.Objects.equals(link, recorded))
                throw new IllegalStateException(at + " has not passed: it does not follow the given earlier stage");
            link = ExpAReplay.sha256(dir.resolve("receipt.json"));
            var checker = new Checker(evidence, at, units, prior);
            var differing = new ArrayList<String>();
            for (var unit : units) {
                var produced = ExpAQ1Evidence.records(dir.resolve(unit.arm().name()), Set.of(unit.date()));
                var differences = new ArrayList<>(checker.check(unit, produced, null).differences());
                differences.addAll(provenance(produced, unit.date(), binding.sourceCommit()));
                if (!differences.isEmpty())
                    differing.add(unit.identity() + " " + differences.getFirst().path());
            }
            if (!differing.isEmpty())
                throw new IllegalStateException(at + " has not passed: compared again, it differs: " + differing);
        }
    }

    /** The comparisons of one stage, the same when the stage runs and when a later stage verifies it. */
    private static final class Checker {
        private final Stage stage;
        private final ExpAQ1Evidence.Records reference;
        private final Map<ExitArm, ExpAQ1Evidence.Records> compared = new LinkedHashMap<>();
        /** Whether this stage checked the artifacts it compares against their pins. */
        private boolean pinned;

        /** differences decide the stage; explanatory describes a comparison that judges nothing. */
        record Outcome(List<ExpAQ1Compare.Difference> differences, List<String> unreconciled,
                       Map<String, Object> explanatory) {}

        Checker(Evidence evidence, Stage stage, List<Unit> units, Map<Stage, Path> prior) throws IOException {
            this.stage = stage;
            var dates = units.stream().map(Unit::date).collect(Collectors.toSet());
            reference = ExpAQ1Evidence.records(evidence.reference(), dates);
            if (stage == Stage.G5) {
                ExpAQ1Evidence.requireArtifacts(reference, dates, dates, evidence.pins(), "reference/");
                pinned = !evidence.pins().isEmpty();
                return;
            }
            for (var arm : units.stream().map(Unit::arm).distinct().toList()) {
                var mine = units.stream().filter(u -> u.arm() == arm).map(Unit::date).collect(Collectors.toSet());
                Path root = (stage == Stage.G6C ? prior.get(Stage.G6A) : evidence.originalTreatments())
                        .resolve(arm.name());
                var records = ExpAQ1Evidence.records(root, mine);
                // Original journals are retained for the affected sessions only. A repeat is compared with G6a,
                // whose files its receipt already covers.
                if (stage != Stage.G6C) {
                    ExpAQ1Evidence.requireArtifacts(records, mine, stage == Stage.G7 ? mine : Set.of(),
                            evidence.pins(), "original/" + arm + "/");
                    pinned = !evidence.pins().isEmpty();
                }
                compared.put(arm, records);
            }
        }

        /** explanationFile is where an affected session's comparison B is written; null when only verifying. */
        Outcome check(Unit unit, ExpAQ1Evidence.Records produced, Path explanationFile) throws IOException {
            var date = unit.date();
            var mine = produced.identity(date);
            var differences = new ArrayList<ExpAQ1Compare.Difference>(ExpAQ1Evidence.entryDifferences(
                    reference.row(date), reference.identity(date), produced.row(date), mine));
            var expected = stage == Stage.G5 ? reference : compared.get(unit.arm());
            var compare = new ExpAQ1Compare(comparisonOf(stage), expected.identity(date), mine);
            if (stage != Stage.G7) {
                compare.unit(expected, produced, date, stage != Stage.G6A);
                differences.addAll(compare.differences());
                return new Outcome(differences, compare.unreconciled(), null);
            }
            // An affected session ran under another input policy: its differences are recorded, not judged.
            // Invalid evidence is not a difference and decides the unit all the same.
            if (explanationFile == null) return new Outcome(differences, List.of(), null);
            compare.explanatory().unit(expected, produced, date, true);
            var byPath = new TreeMap<String, Integer>();
            try (var writer = Files.newBufferedWriter(explanationFile, StandardOpenOption.CREATE_NEW)) {
                for (var difference : compare.differences()) {
                    V002HistoricalPopulation.line(writer, difference);
                    byPath.merge(difference.path(), 1, Integer::sum);
                }
            }
            var summary = new LinkedHashMap<String, Object>();
            summary.put("comparison", "B");
            summary.put("judged", false);
            summary.put("differences", compare.differences().size());
            summary.put("byPath", byPath);
            summary.put("file", "explanatory/" + explanationFile.getFileName());
            differences.addAll(compare.invalid());
            return new Outcome(differences, compare.unreconciled(), summary);
        }
    }

    /** One stage. Controlled tests call it with a synthetic population, evidence and unit list. */
    record Stage_(Stage stage, List<Unit> units, V002HistoricalPopulation.Population population, Path archive,
                  Evidence evidence, Map<Stage, Path> prior, Path output, String sourceCommit,
                  String authorizationSha256, LongSupplier free) {
        Binding binding() { return new Binding(sourceCommit, authorizationSha256); }
    }

    static void runStage(Stage_ s) throws IOException {
        Map<LocalDate, List<Unit>> byDate = new TreeMap<>();
        s.units().forEach(u -> byDate.computeIfAbsent(u.date(), d -> new ArrayList<>()).add(u));
        var entries = ExpAReplay.read(s.evidence().reference(), Map.of());
        var checker = new Checker(s.evidence(), s.stage(), s.units(), s.prior());
        var earlier = before(s.stage());
        String link = earlier == null ? null : ExpAReplay.sha256(s.prior().get(earlier).resolve("receipt.json"));

        HistoricalStorage.newCompressedDirectory(s.output());
        var manifest = new LinkedHashMap<String, Object>();
        manifest.putAll(s.binding().fields());
        manifest.put("classification", CLASSIFICATION);
        manifest.put("stage", s.stage());
        manifest.put("specification", SPEC);
        manifest.put("inputQualityPolicy", VixQ1.ID);
        manifest.put("engine", EngineVersion.current());
        manifest.put("jvm", System.getProperty("java.vm.name") + " " + System.getProperty("java.runtime.version"));
        manifest.put("referenceRun", s.evidence().reference().getFileName().toString());
        manifest.put("populationSha256", V001HistoricalBridge.POPULATION_SHA);
        manifest.put("configuration", s.population().configuration());
        manifest.put("comparisonRegisterRevision", ExpAQ1Contract.REGISTER_REVISION);
        manifest.put("priorReceiptSha256", link);
        manifest.put("units", s.units().stream().map(Unit::identity).toList());
        var integrity = ExpAQ1Evidence.integrity(s.evidence().pins(), checker.pinned);
        manifest.put("artifactIntegrity", integrity);
        manifest.put("startedAt", Instant.now());
        writeNew(s.output().resolve("stage-manifest.json"), manifest);

        var run = new StageRun(s, entries, checker, byDate);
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
        try {
            if (s.stage() == Stage.G7)
                requireExplanations(s.output(), s.evidence(), s.units(), s.prior(), s.sourceCommit());
            writeReceipt(s, link, run.completed, integrity);
        } catch (IOException | RuntimeException | Error failure) {
            run.recordIncomplete(failure);
            throw failure;
        }
    }

    /** The open state of one stage: per-arm record files, the storage guard and the completed units. */
    private static final class StageRun implements ExpAReplay.SessionVisitor, AutoCloseable {
        private final Stage_ s;
        private final ExpAReplay.Original entries;
        private final Checker checker;
        private final Map<LocalDate, List<Unit>> byDate;
        private final Map<ExitArm, BufferedWriter[]> writers = new LinkedHashMap<>();
        private final HistoricalStorage.Guard guard;
        private final BufferedWriter units, comparisons;
        final List<String> completed = new ArrayList<>();
        private String boundary = "before the first unit";

        StageRun(Stage_ s, ExpAReplay.Original entries, Checker checker, Map<LocalDate, List<Unit>> byDate)
                throws IOException {
            this.s = s;
            this.entries = entries;
            this.checker = checker;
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
            Path explanation = null;
            if (unit.stage() == Stage.G7) {
                Files.createDirectories(s.output().resolve("explanatory"));
                explanation = s.output().resolve("explanatory").resolve(unit.arm() + "-" + unit.date() + ".jsonl");
            }
            var produced = ExpAQ1Evidence.records(armDir, Set.of(unit.date()));
            var checked = checker.check(unit, produced, explanation);
            var differences = new ArrayList<>(checked.differences());
            differences.addAll(provenance(produced, unit.date(), s.sourceCommit()));
            var outcome = new Checker.Outcome(differences, checked.unreconciled(), checked.explanatory());
            var row = new LinkedHashMap<String, Object>();
            row.putAll(s.binding().fields());
            row.put("unit", unit.identity());
            row.put("comparison", comparisonOf(unit.stage()).name());
            row.put("status", outcome.differences().isEmpty() ? "PASS" : "FAIL");
            row.put("differences", outcome.differences());
            row.put("unreconciled", outcome.unreconciled());
            row.put("journalCompared", unit.stage() != Stage.G6A);
            if (outcome.explanatory() != null) row.put("explanatory", outcome.explanatory());
            V002HistoricalPopulation.line(comparisons, row);
            if (!outcome.differences().isEmpty())
                throw new IllegalStateException("STOP: " + unit.identity() + " differs from its reference in "
                        + outcome.differences().size() + " places, first " + outcome.differences().getFirst().path());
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

    private static void writeReceipt(Stage_ s, String link, List<String> completed, Map<String, Object> integrity)
            throws IOException {
        var receipt = new LinkedHashMap<String, Object>();
        receipt.putAll(s.binding().fields());
        receipt.put("stage", s.stage());
        receipt.put("status", "PASS");
        receipt.put("decides", switch (s.stage()) {
            case G5 -> "G5";
            case G6A -> "G6a, G6b";
            case G6C -> "G6c, G6d, G6";
            case G7 -> "G7 execution and entry invariance; comparison B is explanatory; arm invariance and"
                    + " accounting are decided with G8";
        });
        receipt.put("comparisonRegisterRevision", ExpAQ1Contract.REGISTER_REVISION);
        receipt.put("priorReceiptSha256", link);
        receipt.put("units", completed);
        receipt.put("artifactIntegrity", integrity);
        receipt.put("files", inventory(s.output()));
        receipt.put("finishedAt", Instant.now());
        // The receipt is written only over evidence that would be accepted under it.
        requireEvidence(s.output(), s.stage(), s.binding(), s.units(), ExpAQ1Compare.JSON_WRITER.valueToTree(receipt));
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
