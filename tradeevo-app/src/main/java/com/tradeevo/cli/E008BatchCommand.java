package com.tradeevo.cli;

import java.io.IOException;
import java.io.PrintWriter;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;
import java.util.ArrayList;
import java.util.HexFormat;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.Callable;
import java.util.stream.Stream;
import org.springframework.beans.factory.config.ConfigurableBeanFactory;
import org.springframework.context.annotation.Scope;
import org.springframework.stereotype.Component;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.tradeevo.core.data.DataRepository;
import com.tradeevo.core.data.DataSet;
import com.tradeevo.core.engine.RunRecord;
import com.tradeevo.core.engine.StrategyEngine;
import com.tradeevo.core.strategy.StrategyConfig;
import com.tradeevo.research.BatchRunner;
import com.tradeevo.research.CreateOnlyFiles;
import picocli.CommandLine.Command;
import picocli.CommandLine.Model.CommandSpec;
import picocli.CommandLine.Option;
import picocli.CommandLine.Spec;

/**
 * {@code e008-batch}: E008's randomized arms through the engine in one JVM. Design:
 * {@code strategies/odte-spx-credit-spread/experiments/E008-add-information-value.md}.
 *
 * <p>Loads the data once, then runs each requested seed of one arm in manifest order as a complete engine run of the
 * research config with that seed's {@code settings.addOverride} (arm A: REAL, arm B: NONE, arms C and D: SEEDED from
 * the manifest). Each finished run is written to {@code <out>/<seedId>.json.gz}, create-only. A second session
 * resumes: a seed whose file exists, reads whole (gzip CRC-32 and length) and matches (seed, arm, manifest, config,
 * date range, COMPLETED, complete content) is skipped, never rerun or replaced. A temp file of a crashed write stops
 * the session and is left in place for review. A seed file that does not match, or a FAILED seed, stops the
 * session. The first run that does not complete is written with its error and stops the session. Each session also
 * writes {@code <out>/_session-<arm>-<time>-<id>.json} with its timings.
 *
 * <p>Exit codes: 0 done, 2 invalid input or a damaged output, 3 a run failed.
 */
@Component
@Scope(ConfigurableBeanFactory.SCOPE_PROTOTYPE)
@Command(name = "e008-batch", description = "Run E008 seeds of one arm through the engine (research, create-only).")
public class E008BatchCommand implements Callable<Integer> {

    public static final int EXIT_INVALID = 2;
    public static final int EXIT_FAILED = 3;
    public static final String SEED_FORMAT = "e008-seed-run/1";
    public static final String MANIFEST_FORMAT = "e008-manifest/1";
    public static final String SESSION_FORMAT = "e008-batch-session/1";
    /** The last opened date (the seal); later data is never read. */
    public static final LocalDate LAST_OPEN = LocalDate.of(2026, 11, 24);
    static final String RESEARCH_CLASS = "com.tradeevo.strategies.odtespx.AddOverrideOdteStrategy";
    static final Set<String> ARMS = Set.of("A", "B", "C", "D");

    @Option(names = "--config", required = true,
            description = "Research config (AddOverrideOdteStrategy, trace off); its addOverride is set per seed.")
    Path config;

    @Option(names = "--manifest", required = true, description = "E008 randomization manifest JSON.")
    Path manifest;

    @Option(names = "--manifest-sha256", required = true, description = "SHA-256 of the manifest file's bytes.")
    String manifestSha256;

    @Option(names = "--arm", required = true, description = "A (REAL), B (NONE), C or D.")
    String arm;

    @Option(names = "--seeds", required = true, description = "'all' (manifest order) or a comma-separated list.")
    String seeds;

    @Option(names = "--from", required = true, description = "First date, yyyy-MM-dd.")
    LocalDate from;

    @Option(names = "--to", required = true, description = "Last date, yyyy-MM-dd; at most 2026-11-24.")
    LocalDate to;

    @Option(names = "--data-dir", required = true, description = "Data directory holding {dataset}/{date}.json.")
    Path dataDir;

    @Option(names = "--out", required = true, description = "Output directory for the seed files.")
    Path out;

    @Spec
    CommandSpec spec;

    private final StrategyEngine engine;
    private final ObjectMapper mapper;

    public E008BatchCommand(StrategyEngine engine, ObjectMapper mapper) {
        this.engine = engine;
        this.mapper = mapper;
    }

    /** An input problem: nothing has been run for it. */
    static final class Invalid extends Exception {
        Invalid(String message) {
            super(message);
        }
    }

    @Override
    public Integer call() {
        PrintWriter o = spec.commandLine().getOut();
        PrintWriter err = spec.commandLine().getErr();
        try {
            return execute(o);
        } catch (Invalid | IOException | RuntimeException e) {
            err.println("Error: " + e.getMessage());
            return EXIT_INVALID;
        } finally {
            o.flush();
            err.flush();
        }
    }

    static String sha256(byte[] bytes) {
        try {
            return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(bytes));
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
    }

    private int execute(PrintWriter o) throws Invalid, IOException {
        if (!ARMS.contains(arm)) {
            throw new Invalid("--arm must be A, B, C or D");
        }
        if (to.isAfter(LAST_OPEN) || from.isAfter(to)) {
            throw new Invalid("--from/--to must satisfy from <= to <= " + LAST_OPEN + " (sealed data is never read)");
        }
        byte[] manifestBytes = Files.readAllBytes(manifest);
        String manifestSha = sha256(manifestBytes);
        if (!manifestSha.equals(manifestSha256)) {
            throw new Invalid("the manifest's SHA-256 is " + manifestSha + ", not " + manifestSha256);
        }
        byte[] configBytes = Files.readAllBytes(config);
        String configSha = sha256(configBytes);
        StrategyConfig base = mapper.readValue(configBytes, StrategyConfig.class);
        if (!RESEARCH_CLASS.equals(base.strategyClass())) {
            throw new Invalid("--config must use " + RESEARCH_CLASS);
        }
        if (base.settingsOrEmpty().path("trace").asBoolean(false)) {
            throw new Invalid("--config must have settings.trace false");
        }
        JsonNode template = base.settingsOrEmpty().path("addOverride");
        String callRule = template.path("callRule").asText();
        String putRule = template.path("putRule").asText();
        JsonNode man = mapper.readTree(manifestBytes);
        if (!MANIFEST_FORMAT.equals(man.path("format").asText())) {
            throw new Invalid("the manifest format is not " + MANIFEST_FORMAT);
        }
        if (!callRule.equals(man.path("callRule").asText()) || !putRule.equals(man.path("putRule").asText())) {
            throw new Invalid("the config's ADD rules differ from the manifest's");
        }
        Map<String, ObjectNode> overrides = overrides(man, callRule, putRule);
        List<String> ids = selected(overrides);
        List<BatchRunner.Variant> variants = new ArrayList<>();
        for (String id : ids) {
            ObjectNode settings = (ObjectNode) base.settingsOrEmpty().deepCopy();
            settings.set("addOverride", overrides.get(id));
            StrategyConfig c = new StrategyConfig(base.id(), base.version(), base.description(), base.strategyClass(),
                    base.dataset(), settings, base.rules());
            List<String> errors = engine.validate(c);
            if (!errors.isEmpty()) {
                throw new Invalid(id + ": invalid config: " + String.join("; ", errors));
            }
            variants.add(new BatchRunner.Variant(id, c));
        }

        Files.createDirectories(out);
        refuseTemps();
        Set<String> done = new LinkedHashSet<>();
        for (String id : ids) {
            Path f = seedFile(id);
            if (Files.exists(f)) {
                JsonNode rec;
                try {
                    rec = CreateOnlyFiles.readGzipJson(mapper, f);
                } catch (IOException | RuntimeException e) {
                    throw new Invalid(id + ": the existing seed file cannot be read (" + e.getMessage()
                            + "); it is never replaced");
                }
                String problem = mismatch(rec, id, manifestSha, configSha);
                if (problem != null) {
                    throw new Invalid(id + ": the existing seed file " + problem + "; it is never replaced");
                }
                if (!"COMPLETED".equals(rec.path("status").asText())) {
                    o.println(id + ": recorded as " + rec.path("status").asText() + ": the session stops");
                    return EXIT_FAILED;
                }
                done.add(id);
            }
        }

        Instant started = Instant.now();
        long loadStart = System.nanoTime();
        DataSet data = new DataRepository(dataDir, mapper).load(base.effectiveDataset(), from, to);
        long loadMillis = (System.nanoTime() - loadStart) / 1_000_000;
        List<ObjectNode> perSeed = new ArrayList<>();
        long[] peak = {used()};
        String[] failed = {null};
        List<BatchRunner.Outcome> outcomes;
        try {
            outcomes = new BatchRunner(engine).run(data, from, to, variants, done::contains, (v, run, nanos) -> {
                ObjectNode rec = record(v.id(), run, manifestSha, configSha);
                String content = CreateOnlyFiles.writeGzipJson(mapper, seedFile(v.id()), rec);
                peak[0] = Math.max(peak[0], used());
                ObjectNode s = mapper.createObjectNode();
                s.put("seedId", v.id()).put("status", run.status().name()).put("millis", nanos / 1_000_000)
                        .put("bytes", Files.size(seedFile(v.id()))).put("trades", run.details() == null ? 0
                                : run.details().path("trades").size())
                        .put("fileSha256", CreateOnlyFiles.sha256(seedFile(v.id()))).put("contentSha256", content);
                perSeed.add(s);
                if (!"COMPLETED".equals(run.status().name())) {
                    failed[0] = v.id() + ": " + run.error();
                }
            });
        } finally {
            writeSession(started, loadMillis, data, perSeed, done.size(), peak[0], manifestSha, configSha, failed[0]);
        }
        long ran = outcomes.stream().filter(x -> !x.skipped()).count();
        o.println("e008-batch arm " + arm + ": ran " + ran + ", skipped " + done.size() + ", data load " + loadMillis
                + " ms");
        if (failed[0] != null) {
            o.println("FAILED " + failed[0]);
            return EXIT_FAILED;
        }
        return 0;
    }

    private static long used() {
        Runtime r = Runtime.getRuntime();
        return r.totalMemory() - r.freeMemory();
    }

    private Path seedFile(String id) {
        return out.resolve(id + ".json.gz");
    }

    /** A temp file means an earlier write did not finish: stop and leave it for review, never remove it. */
    private void refuseTemps() throws IOException, Invalid {
        try (Stream<Path> s = Files.list(out)) {
            List<String> temps = s.map(p -> p.getFileName().toString()).filter(CreateOnlyFiles::isTemp).sorted()
                    .toList();
            if (!temps.isEmpty()) {
                throw new Invalid("an unfinished write was found (" + temps.get(0) + ", " + temps.size()
                        + " in all); it is left in place and the session stops");
            }
        }
    }

    /** The override per seed id of the chosen arm, in manifest order. */
    private Map<String, ObjectNode> overrides(JsonNode man, String callRule, String putRule) throws Invalid {
        Map<String, ObjectNode> out = new LinkedHashMap<>();
        if (arm.equals("A") || arm.equals("B")) {
            ObjectNode n = mapper.createObjectNode();
            n.put("mode", arm.equals("A") ? "REAL" : "NONE").put("callRule", callRule).put("putRule", putRule);
            out.put(arm, n);
            return out;
        }
        JsonNode list = man.path("arms").path(arm);
        if (!list.isArray() || list.isEmpty()) {
            throw new Invalid("the manifest has no seeds for arm " + arm);
        }
        for (JsonNode s : list) {
            String id = s.path("seedId").asText("");
            if (id.isEmpty() || out.containsKey(id)) {
                throw new Invalid("the manifest's seed ids for arm " + arm + " must be unique and non-empty: '" + id
                        + "'");
            }
            ObjectNode n = mapper.createObjectNode();
            n.put("mode", "SEEDED").put("callRule", callRule).put("putRule", putRule).put("arm", arm).put("seedId", id);
            String table = arm.equals("C") ? "calls" : "donors";
            n.set(table, s.path(table).deepCopy());
            out.put(id, n);
        }
        return out;
    }

    private List<String> selected(Map<String, ObjectNode> overrides) throws Invalid {
        if (seeds.equals("all")) {
            return List.copyOf(overrides.keySet());
        }
        List<String> ids = new ArrayList<>();
        Set<String> seen = new LinkedHashSet<>();
        for (String id : seeds.split(",")) {
            if (!overrides.containsKey(id)) {
                throw new Invalid("seed " + id + " is not in the manifest's arm " + arm);
            }
            if (!seen.add(id)) {
                throw new Invalid("seed " + id + " is listed twice");
            }
        }
        for (String id : overrides.keySet()) { // manifest order
            if (seen.contains(id)) {
                ids.add(id);
            }
        }
        return ids;
    }

    private String mismatch(JsonNode rec, String id, String manifestSha, String configSha) {
        if (!SEED_FORMAT.equals(rec.path("format").asText())) {
            return "has another format";
        }
        if (!id.equals(rec.path("seedId").asText()) || !arm.equals(rec.path("arm").asText())) {
            return "belongs to another seed or arm";
        }
        if (!manifestSha.equals(rec.path("manifestSha256").asText())) {
            return "was made from another manifest";
        }
        if (!configSha.equals(rec.path("configSha256").asText())) {
            return "was made from another config";
        }
        if (!from.toString().equals(rec.path("from").asText()) || !to.toString().equals(rec.path("to").asText())) {
            return "was made for another date range";
        }
        if ("COMPLETED".equals(rec.path("status").asText()) && (!rec.path("trades").isArray()
                || !rec.path("addOverride").isObject() || !rec.path("dataDates").isArray()
                || rec.path("dataDates").isEmpty() || !rec.path("manifest").isObject())) {
            return "is incomplete";
        }
        return null;
    }

    private ObjectNode record(String id, RunRecord run, String manifestSha, String configSha) {
        ObjectNode r = mapper.createObjectNode();
        r.put("format", SEED_FORMAT).put("seedId", id).put("arm", arm);
        r.put("manifestSha256", manifestSha).put("configSha256", configSha);
        r.put("from", from.toString()).put("to", to.toString());
        r.put("runId", run.runId()).put("status", run.status().name()).put("error", run.error());
        r.put("strategyHash", run.manifest().strategyHash()).put("dataHash", run.manifest().dataHash());
        r.set("manifest", mapper.valueToTree(run.manifest()));
        ArrayNode dates = r.putArray("dataDates");
        run.dataDates().forEach(d -> dates.add(d.toString()));
        r.set("metrics", mapper.valueToTree(run.metrics()));
        r.set("warnings", mapper.valueToTree(run.warnings()));
        JsonNode details = run.details();
        if (details != null) {
            r.set("addOverride", details.path("addOverride").deepCopy());
            r.set("dataErrors", details.path("dataErrors").deepCopy());
            r.set("trades", details.path("trades").deepCopy());
        }
        return r;
    }

    private void writeSession(Instant started, long loadMillis, DataSet data, List<ObjectNode> perSeed, int skipped,
            long peak, String manifestSha, String configSha, String failed) throws IOException {
        ObjectNode s = mapper.createObjectNode();
        s.put("format", SESSION_FORMAT).put("arm", arm).put("seedSelection", seeds);
        s.put("config", config.toString()).put("configSha256", configSha);
        s.put("manifest", manifest.toString()).put("manifestSha256", manifestSha);
        s.put("from", from.toString()).put("to", to.toString()).put("dataDir", dataDir.toString());
        s.put("startedAt", started.toString()).put("finishedAt", Instant.now().toString());
        s.put("dataLoadMillis", loadMillis).put("dataFiles", data.files().size());
        s.put("ran", perSeed.size()).put("skipped", skipped).put("failed", failed);
        s.put("java", System.getProperty("java.version")).put("javaVendor", System.getProperty("java.vendor"));
        s.put("maxHeapBytes", Runtime.getRuntime().maxMemory()).put("peakUsedHeapBytes", peak);
        s.put("processors", Runtime.getRuntime().availableProcessors());
        ArrayNode list = s.putArray("seeds");
        perSeed.forEach(list::add);
        String stamp = DateTimeFormatter.ofPattern("yyyyMMdd'T'HHmmss'Z'").withZone(ZoneOffset.UTC).format(started);
        CreateOnlyFiles.writeJson(mapper, out.resolve("_session-" + arm + "-" + stamp + "-"
                + UUID.randomUUID().toString().substring(0, 8) + ".json"), s);
    }
}
