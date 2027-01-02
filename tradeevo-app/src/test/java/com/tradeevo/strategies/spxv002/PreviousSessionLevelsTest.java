package com.tradeevo.strategies.spxv002;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.tradeevo.AppTestSupport;
import com.tradeevo.core.data.DataFile;
import com.tradeevo.core.data.DataRepository;
import com.tradeevo.core.data.SessionSource;
import com.tradeevo.core.engine.RunRecord;
import com.tradeevo.core.engine.RunStatus;
import com.tradeevo.core.engine.StrategyEngine;
import com.tradeevo.core.error.InvalidDataException;
import com.tradeevo.core.json.CanonicalJson;
import com.tradeevo.core.strategy.RunMode;
import com.tradeevo.core.strategy.StrategyConfig;
import com.tradeevo.pricing.SpreadPricers;
import com.tradeevo.service.Profiles;

/** The cached previous-session levels behind V002 evaluations. */
class PreviousSessionLevelsTest {

    private static final LocalDate MONDAY = LocalDate.of(2030, 1, 7);
    private static final LocalDate TUESDAY = LocalDate.of(2030, 1, 8);
    private static final LocalDate WEDNESDAY = LocalDate.of(2030, 1, 9);

    /** A real repository that counts the files it reads. */
    private static final class Counting implements SessionSource {
        private final DataRepository files;
        private final Map<LocalDate, AtomicInteger> reads = new ConcurrentHashMap<>();

        private Counting(Path root, ObjectMapper mapper) {
            files = new DataRepository(root, mapper);
        }

        @Override
        public Optional<DataFile> find(String dataset, LocalDate date) {
            reads.computeIfAbsent(date, d -> new AtomicInteger()).incrementAndGet();
            return files.find(dataset, date);
        }

        @Override
        public Optional<Stamp> stamp(String dataset, LocalDate date) {
            return files.stamp(dataset, date);
        }

        @Override
        public boolean isClosed(String dataset, LocalDate date) {
            return files.isClosed(dataset, date); // a marker check streams the file and loads nothing
        }

        int reads(LocalDate date) {
            return reads.getOrDefault(date, new AtomicInteger()).get();
        }
    }

    @TempDir
    Path root;

    private final ObjectMapper mapper = new ObjectMapper().findAndRegisterModules();
    private final V002StrategyTest days = new V002StrategyTest();
    private final PreviousSessionLevels cache = new PreviousSessionLevels();
    private final StrategyEngine engine = StrategyEngine.create(
            List.of(new V002Strategy(new SpreadPricers(AppTestSupport.PRICING_FILE, mapper), cache)));
    private Counting source;

    @BeforeEach
    void setUp() throws IOException {
        Files.createDirectories(root.resolve("rawdata"));
        source = new Counting(root, mapper);
    }

    private void write(LocalDate date, Object content) {
        try {
            Files.writeString(root.resolve("rawdata/" + date + ".json"), content.toString());
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }

    private StrategyConfig config(String variant, String profile) throws IOException {
        ObjectNode file = (ObjectNode) mapper.readTree(AppTestSupport.STRATEGIES.resolve("spx-v002/V002.json").toFile());
        ((ObjectNode) file.get("settings")).put("variant", variant);
        return Profiles.select(mapper.treeToValue(file, StrategyConfig.class), profile);
    }

    private RunRecord evaluate(StrategyConfig config, LocalDate date) {
        RunRecord r = engine.run(config, List.of(new DataFile(null, days.day(date, 6000).put("timestamp", date + " 16:20 ET"))), RunMode.EVALUATION, null,
                null, source);
        assertThat(r.status()).as(r.error()).isEqualTo(RunStatus.COMPLETED);
        return r;
    }

    private static String previous(RunRecord r) {
        return r.details().at("/sessions/0/previousSession").asText();
    }

    @Test
    void aHitReadsNothingAndGivesTheSameResultForEveryProfileAndVariant() throws IOException {
        write(MONDAY, days.day(MONDAY, 6000));
        RunRecord miss = evaluate(config("EP_H1", "A0"), TUESDAY);
        RunRecord hit = evaluate(config("EP_H1", "A0"), TUESDAY);
        assertThat(hit.details()).isEqualTo(miss.details());
        assertThat(hit.metrics()).isEqualTo(miss.metrics());
        assertThat(hit.warnings()).isEqualTo(miss.warnings());
        assertThat(hit.manifest()).isEqualTo(miss.manifest());
        assertThat(previous(hit)).isEqualTo(MONDAY.toString());
        for (String variant : List.of("E0_H", "EP_H2", "EP_H3")) {
            evaluate(config(variant, "A2"), TUESDAY);
        }
        assertThat(source.reads(MONDAY)).isEqualTo(1);
        assertThat(cache.size()).isEqualTo(1);
    }

    @Test
    void cachedLevelsGiveWhatABacktestCalculates() throws IOException {
        write(MONDAY, days.day(MONDAY, 5990));
        for (String profile : List.of("A0", "A2")) {
            RunRecord backtest = engine.run(config("EP_H1", profile),
                    List.of(new DataFile(TUESDAY, days.day(TUESDAY, 6000))), RunMode.BACKTEST, TUESDAY, TUESDAY, source);
            RunRecord evaluation = evaluate(config("EP_H1", profile), TUESDAY);
            assertThat(evaluation.details()).isEqualTo(backtest.details());
            assertThat(evaluation.manifest().priorDataFiles()).isEqualTo(backtest.manifest().priorDataFiles());
        }
    }

    @Test
    void eachDateHasItsOwnEntry() throws IOException {
        write(MONDAY, days.day(MONDAY, 6000));
        write(TUESDAY, days.day(TUESDAY, 5990));
        for (int i = 0; i < 2; i++) {
            assertThat(previous(evaluate(config("E0_H", "A2"), TUESDAY))).isEqualTo(MONDAY.toString());
            assertThat(previous(evaluate(config("E0_H", "A2"), WEDNESDAY))).isEqualTo(TUESDAY.toString());
        }
        assertThat(source.reads(MONDAY)).isEqualTo(1);
        assertThat(source.reads(TUESDAY)).isEqualTo(1);
    }

    @Test
    void holidaysAreComputedAndClosedDayFilesMarkOtherClosures() throws IOException {
        // Monday 2030-01-21 is Martin Luther King Jr. Day
        LocalDate friday = LocalDate.of(2030, 1, 18);
        write(friday, days.day(friday, 6000));
        assertThat(previous(evaluate(config("E0_H", "A2"), LocalDate.of(2030, 1, 22)))).isEqualTo(friday.toString());

        write(MONDAY, days.day(MONDAY, 6000));
        write(TUESDAY, mapper.createObjectNode().put("session", "closed"));
        RunRecord r = evaluate(config("E0_H", "A2"), WEDNESDAY);
        assertThat(previous(r)).isEqualTo(MONDAY.toString());
        assertThat(r.manifest().priorDataFiles()).extracting(f -> f.date()).containsExactly(MONDAY, TUESDAY);
    }

    @Test
    void anEarlierSessionIsNeverSubstituted() {
        write(MONDAY, days.day(MONDAY, 6000));
        assertThatThrownBy(() -> evaluate(config("E0_H", "A2"), WEDNESDAY)).isInstanceOf(InvalidDataException.class)
                .hasMessageContaining("previous session 2030-01-08 required by 2030-01-09 is missing");
    }

    @Test
    void failuresAreNotCached() throws IOException {
        ObjectNode gap = days.day(MONDAY, 6000);
        ((ArrayNode) gap.path("market_data").path("spx").path("candles_5m")).remove(10);
        write(MONDAY, gap);
        for (int i = 0; i < 2; i++) {
            assertThatThrownBy(() -> evaluate(config("E0_H", "A2"), TUESDAY)).hasMessageContaining("incomplete");
        }
        write(MONDAY, "not json");
        assertThatThrownBy(() -> evaluate(config("E0_H", "A2"), TUESDAY)).isInstanceOf(InvalidDataException.class);
        assertThat(cache.size()).isZero();
        assertThat(source.reads(MONDAY)).isEqualTo(3);
    }

    @Test
    void aCorrectedOrRemovedFileIsNotServedFromTheCache() throws IOException {
        write(MONDAY, days.day(MONDAY, 6000));
        RunRecord before = evaluate(config("E0_H", "A2"), TUESDAY);
        write(MONDAY, days.day(MONDAY, 5990.5));
        RunRecord after = evaluate(config("E0_H", "A2"), TUESDAY);
        assertThat(after.manifest().dataHash()).isNotEqualTo(before.manifest().dataHash());
        assertThat(source.reads(MONDAY)).isEqualTo(2);

        Files.delete(root.resolve("rawdata/" + MONDAY + ".json"));
        assertThatThrownBy(() -> evaluate(config("E0_H", "A2"), TUESDAY)).hasMessageContaining("is missing");
    }

    @Test
    void concurrentRequestsCalculateOnce() throws Exception {
        write(MONDAY, days.day(MONDAY, 6000));
        AtomicInteger calculations = new AtomicInteger();
        CountDownLatch started = new CountDownLatch(1);
        CountDownLatch release = new CountDownLatch(1);
        var pool = Executors.newFixedThreadPool(8);
        try {
            List<Future<Object>> results = new ArrayList<>();
            for (int i = 0; i < 8; i++) {
                results.add(pool.submit(() -> cache.get(source, "rawdata", MONDAY, false, file -> {
                    calculations.incrementAndGet();
                    started.countDown();
                    try {
                        release.await(10, TimeUnit.SECONDS);
                    } catch (InterruptedException e) {
                        throw new IllegalStateException(e);
                    }
                    return PriorLevels.from(null);
                }).orElseThrow()));
            }
            assertThat(started.await(10, TimeUnit.SECONDS)).isTrue();
            release.countDown();
            Object first = results.getFirst().get(10, TimeUnit.SECONDS);
            for (Future<Object> result : results) {
                assertThat(result.get(10, TimeUnit.SECONDS)).isSameAs(first);
            }
        } finally {
            pool.shutdownNow();
        }
        assertThat(calculations).hasValue(1);
        assertThat(source.reads(MONDAY)).isEqualTo(1);
    }

    @Test
    void theLeastRecentlyUsedEntryIsEvicted() {
        for (int i = 0; i < PreviousSessionLevels.CAPACITY; i++) {
            LocalDate date = MONDAY.plusDays(i);
            write(date, days.day(date, 6000));
            get(date);
        }
        get(MONDAY); // used again, so the second entry is now the eldest
        LocalDate extra = MONDAY.plusDays(PreviousSessionLevels.CAPACITY);
        write(extra, days.day(extra, 6000));
        get(extra);
        assertThat(cache.size()).isEqualTo(PreviousSessionLevels.CAPACITY);
        get(MONDAY);
        assertThat(source.reads(MONDAY)).isEqualTo(1);
        get(TUESDAY);
        assertThat(source.reads(TUESDAY)).isEqualTo(2);
    }

    private PreviousSessionLevels.Levels get(LocalDate date) {
        return cache.get(source, "rawdata", date, false, file -> PriorLevels.from(null)).orElseThrow();
    }

    /** Rewrites the file while it is being calculated, for the first {@code times} calculations. */
    private PreviousSessionLevels.Levels getWhileItChanges(int times, AtomicInteger calculations) {
        return cache.get(source, "rawdata", MONDAY, false, file -> {
            int n = calculations.incrementAndGet();
            if (n <= times) {
                write(MONDAY, "{\"revision\":" + "1".repeat(n + 1) + "}");
            }
            return PriorLevels.from(null);
        }).orElseThrow();
    }

    @Test
    void aFileThatChangesWhileBeingReadIsReadAgain() {
        write(MONDAY, "{\"revision\":0}");
        AtomicInteger calculations = new AtomicInteger();
        var levels = getWhileItChanges(1, calculations);

        assertThat(calculations).hasValue(2);
        assertThat(levels.sha256()).isEqualTo(CanonicalJson.sha256(source.files.find("rawdata", MONDAY)
                .orElseThrow().content()));
        assertThat(get(MONDAY)).isSameAs(levels);
        assertThat(source.reads(MONDAY)).isEqualTo(2);
    }

    @Test
    void aFileThatKeepsChangingIsRejectedAndNotCached() {
        write(MONDAY, "{\"revision\":0}");
        AtomicInteger calculations = new AtomicInteger();
        assertThatThrownBy(() -> getWhileItChanges(99, calculations)).isInstanceOf(InvalidDataException.class)
                .hasMessageContaining("kept changing");
        assertThat(calculations).hasValue(3);
        assertThat(cache.size()).isZero();
    }

    @Test
    void theSameDateInAnotherDirectoryIsAnotherEntry(@TempDir Path other) throws IOException {
        write(MONDAY, days.day(MONDAY, 6000));
        Files.createDirectories(other.resolve("rawdata"));
        Files.writeString(other.resolve("rawdata/" + MONDAY + ".json"), days.day(MONDAY, 5990).toString());
        Counting second = new Counting(other, mapper);

        var first = get(MONDAY);
        var elsewhere = cache.get(second, "rawdata", MONDAY, false, file -> PriorLevels.from(null)).orElseThrow();
        assertThat(elsewhere.sha256()).isNotEqualTo(first.sha256());
        assertThat(get(MONDAY)).isSameAs(first);
        assertThat(cache.size()).isEqualTo(2);
        assertThat(source.reads(MONDAY)).isEqualTo(1);
        assertThat(second.reads(MONDAY)).isEqualTo(1);
    }

    @Test
    void aRepairedFileLoadsAfterAFailure() throws IOException {
        write(MONDAY, "not json");
        assertThatThrownBy(() -> evaluate(config("E0_H", "A2"), TUESDAY)).isInstanceOf(InvalidDataException.class);
        write(MONDAY, days.day(MONDAY, 6000));
        assertThat(previous(evaluate(config("E0_H", "A2"), TUESDAY))).isEqualTo(MONDAY.toString());
        assertThat(cache.size()).isEqualTo(1);
    }
}
