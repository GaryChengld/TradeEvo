package com.tradeevo.strategies.odtespx;

import static com.tradeevo.strategies.odtespx.AddOverridePolicyTest.STEPS;
import static com.tradeevo.strategies.odtespx.AddOverrideStrategyTest.D1;
import static com.tradeevo.strategies.odtespx.AddOverrideStrategyTest.D2;
import static com.tradeevo.strategies.odtespx.AddOverrideStrategyTest.D3;
import static org.assertj.core.api.Assertions.assertThat;

import java.io.PrintWriter;
import java.io.StringWriter;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.HexFormat;
import java.util.List;
import java.util.stream.Stream;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.tradeevo.AppTestSupport;
import com.tradeevo.cli.E008BatchCommand;
import com.tradeevo.core.data.DataFile;
import com.tradeevo.core.data.DataRepository;
import com.tradeevo.core.strategy.RunMode;
import com.tradeevo.core.engine.RunRecord;
import com.tradeevo.research.CreateOnlyFiles;
import picocli.CommandLine;

/** E008: the batch runner (one JVM, data loaded once, every seed run by the engine, create-only, resumable). */
class E008BatchCommandTest {

    @TempDir
    Path tmp;

    String c(String ch) {
        return ch.repeat(STEPS);
    }

    /** A manifest with arms C (C0000..C0002) and D (D0000, D0001) over D1..D3. */
    ObjectNode manifest() {
        ObjectNode m = AppTestSupport.MAPPER.createObjectNode();
        m.put("format", "e008-manifest/1").put("algorithm", "E008-RNG-1").put("masterSeed", 20261206);
        m.put("callRule", AddOverridePolicyTest.CALL_ADD).put("putRule", AddOverridePolicyTest.PUT_ADD);
        ObjectNode arms = m.putObject("arms");
        ArrayNode cs = arms.putArray("C");
        String[][] draws = {{"C", "P", "C"}, {"P", "C", "P"}, {"C", "C", "C"}};
        for (int i = 0; i < draws.length; i++) {
            ObjectNode s = cs.addObject().put("seedId", String.format("C%04d", i)).put("seed", "x" + i);
            s.putObject("calls").put(D1.toString(), c(draws[i][0])).put(D2.toString(), c(draws[i][1]))
                    .put(D3.toString(), c(draws[i][2]));
        }
        ArrayNode ds = arms.putArray("D");
        ds.addObject().put("seedId", "D0000").put("seed", "y0").putObject("donors").put(D1.toString(), D2.toString())
                .put(D2.toString(), D3.toString()).put(D3.toString(), D1.toString());
        ds.addObject().put("seedId", "D0001").put("seed", "y1").putObject("donors").put(D1.toString(), D3.toString())
                .put(D2.toString(), D1.toString()).put(D3.toString(), D2.toString());
        return m;
    }

    Path write(String name, JsonNode n) throws Exception {
        Path p = tmp.resolve(name);
        Files.write(p, AppTestSupport.MAPPER.writerWithDefaultPrettyPrinter().writeValueAsBytes(n));
        return p;
    }

    static String sha(Path p) throws Exception {
        return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(Files.readAllBytes(p)));
    }

    /** The research base config: trace off, override REAL (replaced per variant). */
    ObjectNode baseConfig() throws Exception {
        ObjectNode cfg = AddOverrideStrategyTest.config(4, 4, true);
        AddOverrideStrategyTest.override(cfg, "REAL");
        ((ObjectNode) cfg.path("settings")).put("trace", false);
        return cfg;
    }

    Path dataDir() throws Exception {
        Path dir = tmp.resolve("data");
        Path ds = Files.createDirectories(dir.resolve("rawdata"));
        for (DataFile f : AddOverrideStrategyTest.files()) {
            Files.write(ds.resolve(f.date() + ".json"), AppTestSupport.MAPPER.writeValueAsBytes(f.content()));
        }
        return dir;
    }

    record Result(int code, String out, String err) {
    }

    Result batch(Path config, Path manifest, String sha, String arm, String seeds, String to, Path out, Path data) {
        E008BatchCommand cmd = new E008BatchCommand(AddOverrideStrategyTest.ENGINE, AppTestSupport.MAPPER);
        StringWriter o = new StringWriter();
        StringWriter e = new StringWriter();
        CommandLine cl = new CommandLine(cmd);
        cl.setOut(new PrintWriter(o));
        cl.setErr(new PrintWriter(e));
        int code = cl.execute("--config", config.toString(), "--manifest", manifest.toString(), "--manifest-sha256",
                sha, "--arm", arm, "--seeds", seeds, "--from", D1.toString(), "--to", to, "--data-dir",
                data.toString(), "--out", out.toString());
        return new Result(code, o.toString(), e.toString());
    }

    static List<String> seedFiles(Path out) throws Exception {
        try (Stream<Path> s = Files.list(out)) {
            return s.map(p -> p.getFileName().toString()).filter(n -> n.endsWith(".json.gz")).sorted().toList();
        }
    }

    @Test
    void everySeedIsRunByTheEngineAndWrittenOnce() throws Exception {
        Path cfg = write("cfg.json", baseConfig());
        Path man = write("manifest.json", manifest());
        Path out = tmp.resolve("out-c");
        Path data = dataDir();
        Result r = batch(cfg, man, sha(man), "C", "all", D3.toString(), out, data);
        assertThat(r.code()).as(r.err()).isZero();
        assertThat(seedFiles(out)).containsExactly("C0000.json.gz", "C0001.json.gz", "C0002.json.gz");
        JsonNode rec = CreateOnlyFiles.readGzipJson(AppTestSupport.MAPPER, out.resolve("C0001.json.gz"));
        assertThat(rec.path("format").asText()).isEqualTo(E008BatchCommand.SEED_FORMAT);
        assertThat(rec.path("seedId").asText()).isEqualTo("C0001");
        assertThat(rec.path("arm").asText()).isEqualTo("C");
        assertThat(rec.path("status").asText()).isEqualTo("COMPLETED");
        assertThat(rec.path("manifestSha256").asText()).isEqualTo(sha(man));
        assertThat(rec.path("configSha256").asText()).isEqualTo(sha(cfg));
        assertThat(rec.path("addOverride").path("seedId").asText()).isEqualTo("C0001");
        assertThat(rec.path("addOverride").path("digest").asText()).hasSize(64);
        assertThat(rec.has("trace")).isFalse();

        // the same seed through a plain engine run of the same config: identical trades (parity P4 in miniature)
        ObjectNode one = baseConfig();
        ObjectNode o = AddOverrideStrategyTest.override(one, "SEEDED").put("arm", "C").put("seedId", "C0001");
        o.set("calls", manifest().at("/arms/C/1/calls"));
        RunRecord direct = AddOverrideStrategyTest.ENGINE.run(E021ConfigTest.config(one),
                new DataRepository(data, AppTestSupport.MAPPER).load("rawdata", D1, D3), RunMode.BACKTEST, D1, D3);
        assertThat(AppTestSupport.MAPPER.writeValueAsString(rec.path("trades"))).as("same JSON text")
                .isEqualTo(AppTestSupport.MAPPER.writeValueAsString(direct.details().path("trades")));
        assertThat(rec.path("trades")).isNotEmpty();
        assertThat(rec.path("addOverride")).isEqualTo(direct.details().path("addOverride"));
        assertThat(rec.path("dataHash").asText()).isEqualTo(direct.manifest().dataHash());

        List<String> sessions;
        try (Stream<Path> s = Files.list(out)) {
            sessions = s.map(p -> p.getFileName().toString()).filter(n -> n.startsWith("_session-")).toList();
        }
        assertThat(sessions).hasSize(1);
        JsonNode log = AppTestSupport.MAPPER.readTree(out.resolve(sessions.getFirst()).toFile());
        assertThat(log.path("ran").asInt()).isEqualTo(3);
        assertThat(log.path("skipped").asInt()).isZero();
        assertThat(log.path("dataLoadMillis").isNumber()).isTrue();
        assertThat(log.path("seeds")).hasSize(3);
        assertThat(log.path("seeds").get(0).path("millis").isNumber()).isTrue();
    }

    @Test
    void armDAndTheSingleArmsAAndB() throws Exception {
        Path cfg = write("cfg.json", baseConfig());
        Path man = write("manifest.json", manifest());
        Path data = dataDir();
        Result d = batch(cfg, man, sha(man), "D", "D0001", D3.toString(), tmp.resolve("out-d"), data);
        assertThat(d.code()).as(d.err()).isZero();
        assertThat(seedFiles(tmp.resolve("out-d"))).containsExactly("D0001.json.gz");
        for (String arm : List.of("A", "B")) {
            Result r = batch(cfg, man, sha(man), arm, "all", D3.toString(), tmp.resolve("out-" + arm), data);
            assertThat(r.code()).as(r.err()).isZero();
            assertThat(seedFiles(tmp.resolve("out-" + arm))).containsExactly(arm + ".json.gz");
            JsonNode rec = CreateOnlyFiles.readGzipJson(AppTestSupport.MAPPER, tmp.resolve("out-" + arm)
                    .resolve(arm + ".json.gz"));
            assertThat(rec.path("addOverride").path("mode").asText()).isEqualTo(arm.equals("A") ? "REAL" : "NONE");
        }
    }

    @Test
    void aSecondSessionResumesOnlyUnfinishedSeedsAndNeverReplacesOne() throws Exception {
        Path cfg = write("cfg.json", baseConfig());
        Path man = write("manifest.json", manifest());
        Path data = dataDir();
        Path out = tmp.resolve("out");
        assertThat(batch(cfg, man, sha(man), "C", "C0000", D3.toString(), out, data).code()).isZero();
        byte[] first = Files.readAllBytes(out.resolve("C0000.json.gz"));
        Result r = batch(cfg, man, sha(man), "C", "all", D3.toString(), out, data);
        assertThat(r.code()).as(r.err()).isZero();
        assertThat(Files.readAllBytes(out.resolve("C0000.json.gz"))).isEqualTo(first);
        assertThat(seedFiles(out)).containsExactly("C0000.json.gz", "C0001.json.gz", "C0002.json.gz");
        Result again = batch(cfg, man, sha(man), "C", "all", D3.toString(), out, data);
        assertThat(again.code()).isZero();
        assertThat(again.out()).contains("ran 0").contains("skipped 3");
    }

    @Test
    void aTempFileOfACrashedWriteStopsTheSessionAndIsKept() throws Exception {
        Path cfg = write("cfg.json", baseConfig());
        Path man = write("manifest.json", manifest());
        Path out = Files.createDirectories(tmp.resolve("out"));
        Path temp = out.resolve(".C0001.json.gz.tmp-dead");
        Files.writeString(temp, "partial");
        Result r = batch(cfg, man, sha(man), "C", "all", D3.toString(), out, dataDir());
        assertThat(r.code()).isEqualTo(E008BatchCommand.EXIT_INVALID);
        assertThat(r.err()).contains("unfinished write");
        assertThat(Files.readString(temp)).isEqualTo("partial");
        assertThat(seedFiles(out)).isEmpty();
    }

    @Test
    void aTruncatedOrOtherRangeSeedFileIsNeverSkippedOrReplaced() throws Exception {
        Path cfg = write("cfg.json", baseConfig());
        Path man = write("manifest.json", manifest());
        Path data = dataDir();
        Path out = tmp.resolve("out");
        assertThat(batch(cfg, man, sha(man), "C", "C0000", D3.toString(), out, data).code()).isZero();
        byte[] whole = Files.readAllBytes(out.resolve("C0000.json.gz"));
        Path cut = tmp.resolve("cut");
        Files.createDirectories(cut);
        Files.write(cut.resolve("C0000.json.gz"), java.util.Arrays.copyOf(whole, whole.length - 5));
        Result r = batch(cfg, man, sha(man), "C", "all", D3.toString(), cut, data);
        assertThat(r.code()).isEqualTo(E008BatchCommand.EXIT_INVALID);
        assertThat(r.err()).contains("C0000").contains("cannot be read");
        assertThat(Files.readAllBytes(cut.resolve("C0000.json.gz"))).hasSize(whole.length - 5);
        Result range = batch(cfg, man, sha(man), "C", "all", D2.toString(), out, data);
        assertThat(range.code()).isEqualTo(E008BatchCommand.EXIT_INVALID);
        assertThat(range.err()).contains("another date range");
        assertThat(Files.readAllBytes(out.resolve("C0000.json.gz"))).isEqualTo(whole);
    }

    @Test
    void theSessionRecordsTheFileAndContentDigestOfEverySeed() throws Exception {
        Path cfg = write("cfg.json", baseConfig());
        Path man = write("manifest.json", manifest());
        Path out = tmp.resolve("out");
        assertThat(batch(cfg, man, sha(man), "C", "C0001", D3.toString(), out, dataDir()).code()).isZero();
        Path session;
        try (Stream<Path> s = Files.list(out)) {
            session = s.filter(p -> p.getFileName().toString().startsWith("_session-")).findFirst().orElseThrow();
        }
        JsonNode seed = AppTestSupport.MAPPER.readTree(session.toFile()).path("seeds").get(0);
        Path f = out.resolve("C0001.json.gz");
        assertThat(seed.path("fileSha256").asText()).isEqualTo(sha(f));
        byte[] json;
        try (var in = new java.util.zip.GZIPInputStream(Files.newInputStream(f))) {
            json = in.readAllBytes();
        }
        assertThat(seed.path("contentSha256").asText()).isEqualTo(CreateOnlyFiles.sha256(json));
        assertThat(java.util.Arrays.copyOfRange(Files.readAllBytes(f), 4, 8)).as("gzip mtime 0")
                .containsExactly(0, 0, 0, 0);
        JsonNode rec = CreateOnlyFiles.readGzipJson(AppTestSupport.MAPPER, f);
        assertThat(rec.path("from").asText()).isEqualTo(D1.toString());
        assertThat(rec.path("to").asText()).isEqualTo(D3.toString());
    }

    @Test
    void aDamagedOrForeignSeedFileStopsTheSession() throws Exception {
        Path cfg = write("cfg.json", baseConfig());
        Path man = write("manifest.json", manifest());
        Path out = Files.createDirectories(tmp.resolve("out"));
        Files.write(out.resolve("C0000.json.gz"), "not gzip".getBytes(StandardCharsets.UTF_8));
        Result r = batch(cfg, man, sha(man), "C", "all", D3.toString(), out, dataDir());
        assertThat(r.code()).isEqualTo(E008BatchCommand.EXIT_INVALID);
        assertThat(r.err()).contains("C0000");
        assertThat(seedFiles(out)).containsExactly("C0000.json.gz");
    }

    @Test
    void aFailedRunIsRecordedAndStopsTheSession() throws Exception {
        Path cfg = write("cfg.json", baseConfig());
        ObjectNode m = manifest();
        ((ObjectNode) m.at("/arms/C/1/calls")).remove(D2.toString()); // C0001 has no draws for a valid day
        Path man = write("manifest.json", m);
        Path out = tmp.resolve("out");
        Result r = batch(cfg, man, sha(man), "C", "all", D3.toString(), out, dataDir());
        assertThat(r.code()).isEqualTo(E008BatchCommand.EXIT_FAILED);
        assertThat(seedFiles(out)).containsExactly("C0000.json.gz", "C0001.json.gz");
        JsonNode rec = CreateOnlyFiles.readGzipJson(AppTestSupport.MAPPER, out.resolve("C0001.json.gz"));
        assertThat(rec.path("status").asText()).isEqualTo("FAILED");
        assertThat(rec.path("error").asText()).contains(D2.toString());
        Result again = batch(cfg, man, sha(man), "C", "all", D3.toString(), out, dataDir());
        assertThat(again.code()).as("a FAILED seed is never rerun silently").isEqualTo(E008BatchCommand.EXIT_FAILED);
        assertThat(seedFiles(out)).containsExactly("C0000.json.gz", "C0001.json.gz");
    }

    @Test
    void invalidInputsAreRefusedBeforeAnyRun() throws Exception {
        Path cfg = write("cfg.json", baseConfig());
        Path man = write("manifest.json", manifest());
        Path data = dataDir();
        List<Result> bad = new ArrayList<>();
        bad.add(batch(cfg, man, "0".repeat(64), "C", "all", D3.toString(), tmp.resolve("o1"), data));
        bad.add(batch(cfg, man, sha(man), "C", "all", "2026-11-25", tmp.resolve("o2"), data));
        bad.add(batch(cfg, man, sha(man), "C", "C0009", D3.toString(), tmp.resolve("o3"), data));
        bad.add(batch(cfg, man, sha(man), "C", "C0001,C0001", D3.toString(), tmp.resolve("o4"), data));
        bad.add(batch(cfg, man, sha(man), "E", "all", D3.toString(), tmp.resolve("o5"), data));
        ObjectNode traced = baseConfig();
        ((ObjectNode) traced.path("settings")).put("trace", true);
        bad.add(batch(write("traced.json", traced), man, sha(man), "C", "all", D3.toString(), tmp.resolve("o6"), data));
        ObjectNode v3 = AddOverrideStrategyTest.config(4, 4, false);
        ((ObjectNode) v3.path("settings")).put("trace", false);
        bad.add(batch(write("v3.json", v3), man, sha(man), "C", "all", D3.toString(), tmp.resolve("o7"), data));
        ObjectNode dup = manifest();
        ((ArrayNode) dup.at("/arms/C")).add(dup.at("/arms/C/0").deepCopy());
        Path dupMan = write("dup.json", dup);
        bad.add(batch(cfg, dupMan, sha(dupMan), "C", "all", D3.toString(), tmp.resolve("o8"), data));
        for (int i = 0; i < bad.size(); i++) {
            assertThat(bad.get(i).code()).as(i + ": " + bad.get(i).err()).isEqualTo(E008BatchCommand.EXIT_INVALID);
            assertThat(Files.exists(tmp.resolve("o" + (i + 1)).resolve("C0000.json.gz"))).isFalse();
        }
    }

    @Test
    void seedOrderAndOtherSeedsDoNotChangeASeedsResult() throws Exception {
        Path cfg = write("cfg.json", baseConfig());
        Path man = write("manifest.json", manifest());
        Path data = dataDir();
        assertThat(batch(cfg, man, sha(man), "C", "all", D3.toString(), tmp.resolve("all"), data).code()).isZero();
        assertThat(batch(cfg, man, sha(man), "C", "C0002", D3.toString(), tmp.resolve("one"), data).code()).isZero();
        JsonNode a = CreateOnlyFiles.readGzipJson(AppTestSupport.MAPPER, tmp.resolve("all").resolve("C0002.json.gz"));
        JsonNode b = CreateOnlyFiles.readGzipJson(AppTestSupport.MAPPER, tmp.resolve("one").resolve("C0002.json.gz"));
        assertThat(a.path("trades")).isEqualTo(b.path("trades"));
        assertThat(a.path("addOverride")).isEqualTo(b.path("addOverride"));
    }
}
