package com.tradeevo.strategies.spxv001;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.io.IOException;
import java.nio.file.FileAlreadyExistsException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayDeque;
import java.util.List;
import java.util.TreeMap;

import com.tradeevo.core.engine.EngineVersion;
import com.tradeevo.strategies.spxv002.V002Inputs.Variant;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

/** Gates and storage safety of the Owner-authorized VIX-Q1 corrected historical evaluation. */
class CorrectedRunGateTest {
    private static final String TOKEN = "V002_R5_VIX_Q1_CORRECTED_HISTORICAL_EVALUATION_AUTHORIZED";
    private static final String LEGACY = "V002_R5_HISTORICAL_IMPLEMENTATION_AND_BACKTEST_AUTHORIZED";
    private static final String PREFLIGHT = "V002_R5_VIX_Q1_PREFLIGHT_AUTHORIZED";
    private static final String COMMIT = "a".repeat(40);
    private static final Path RUN_DIR = Path.of("x", "v002-r5-vix-q1-exploratory-001");
    @TempDir Path temp;

    private static void authorize(String mode, VixInputPolicy policy, String token, Path output) {
        V002HistoricalPopulation.authorize(mode, policy, COMMIT, token, output);
    }

    @Test void theDedicatedTokenAuthorizesTheCorrectedRun() {
        authorize("RUN", VixInputPolicy.VIX_Q1, TOKEN, RUN_DIR);
    }

    @Test void theCorrectedRunRefusesEveryOtherToken() {
        for (var token : List.of("", "anything", LEGACY, PREFLIGHT))
            assertThatThrownBy(() -> authorize("RUN", VixInputPolicy.VIX_Q1, token, RUN_DIR))
                    .hasMessageContaining("VIX-Q1 historical evaluation is not authorized");
    }

    @Test void theCorrectedTokenDoesNotAuthorizeAnythingElse() {
        assertThatThrownBy(() -> authorize("RUN", VixInputPolicy.LEDGER_ONLY, TOKEN, RUN_DIR))
                .hasMessageContaining("Owner phase authorization required");
        assertThatThrownBy(() -> authorize("PREFLIGHT", VixInputPolicy.VIX_Q1, TOKEN, RUN_DIR))
                .hasMessageContaining("Owner phase authorization required");
    }

    @Test void legacyAuthorizationsAreUnchanged() {
        authorize("RUN", VixInputPolicy.LEDGER_ONLY, LEGACY, Path.of("any-name"));
        authorize("PREFLIGHT", VixInputPolicy.LEDGER_ONLY, LEGACY, Path.of("any-name"));
        authorize("PREFLIGHT", VixInputPolicy.VIX_Q1, PREFLIGHT, Path.of("any-name"));
    }

    @Test void theCorrectedRunHasOneRunIdentity() {
        assertThatThrownBy(() -> authorize("RUN", VixInputPolicy.VIX_Q1, TOKEN, Path.of("x", "another-run")))
                .hasMessageContaining("v002-r5-vix-q1-exploratory-001");
    }

    @Test void theRuntimeMustBeTheRequestedCleanCommit() {
        V002HistoricalPopulation.requireSource(COMMIT, new EngineVersion("1", COMMIT.substring(0, 7), false));
        for (var engine : List.of(new EngineVersion("1", "bbbbbbb", false), new EngineVersion("1", "aaaaaaa", true),
                new EngineVersion("1", "unknown", false)))
            assertThatThrownBy(() -> V002HistoricalPopulation.requireSource(COMMIT, engine))
                    .hasMessageContaining("source identity");
        assertThatThrownBy(() -> V002HistoricalPopulation.requireSource("abc", new EngineVersion("1", "abc", false)))
                .hasMessageContaining("source identity");
    }

    @Test void theVariantScopeIsTheOriginalFour() {
        assertThat(V002HistoricalPopulation.VARIANTS)
                .containsExactly(Variant.EP_H1, Variant.EP_H2, Variant.EP_H3, Variant.E0_H);
    }

    @Test void anExistingOutputDirectoryIsNeverReused() throws IOException {
        var output = Files.createDirectory(temp.resolve("run"));
        Files.writeString(output.resolve("kept.txt"), "x");
        assertThatThrownBy(() -> HistoricalStorage.newCompressedDirectory(output))
                .isInstanceOf(FileAlreadyExistsException.class);
        assertThat(Files.readString(output.resolve("kept.txt"))).isEqualTo("x");
    }

    @Test void aNewOutputDirectoryIsCompressedAndItsChildrenInherit() throws IOException {
        var output = temp.resolve("run");
        HistoricalStorage.newCompressedDirectory(output);
        var child = Files.writeString(Files.createDirectory(output.resolve("runs")).resolve("j.json"), "0".repeat(1 << 20));
        assertThat(HistoricalStorage.compressed(output)).isTrue();
        assertThat(HistoricalStorage.compressed(child)).isTrue();
        assertThat(HistoricalStorage.allocatedBytes(child)).isLessThan(Files.size(child));
    }

    @Test void anUncompressedDirectoryFailsThePrecondition() throws IOException {
        var output = Files.createDirectory(temp.resolve("plain"));
        assertThatThrownBy(() -> HistoricalStorage.requireCompressed(output))
                .hasMessageContaining("compression");
    }

    @Test void theBudgetNeedsThePeakPlusTheReserve() {
        HistoricalStorage.requireBudget(134_000_000_000L);
        assertThatThrownBy(() -> HistoricalStorage.requireBudget(133_999_999_999L))
                .hasMessageContaining("storage budget");
    }

    private HistoricalStorage.Guard guard(Path output, int units, long... free) {
        var readings = new ArrayDeque<Long>();
        for (long value : free) readings.add(value);
        return new HistoricalStorage.Guard(output, units, () -> readings.size() > 1 ? readings.poll() : readings.peek());
    }

    @Test void theGuardMeasuresTheDirectoryTheArtifactStoreWrites() {
        var id = java.util.UUID.randomUUID();
        new com.tradeevo.store.RunArtifactStore(temp, new com.fasterxml.jackson.databind.ObjectMapper())
                .save(id.toString(), "v002-result", java.util.Map.of("a", 1));
        assertThat(V002HistoricalPopulation.unitDirectory(temp, id).resolve("artifacts/v002-result.json")).exists();
    }

    @Test void aStoppedRunRecordsItsBoundaryAndNeverACompletion() throws IOException {
        V002HistoricalPopulation.recordIncomplete(temp, "2026-04-02 EP_H2", 5, new HistoricalStorage.StorageStop("reserve"));
        assertThat(Files.readString(temp.resolve("incomplete.json"))).contains("INCOMPLETE", "2026-04-02 EP_H2",
                "\"completedUnits\" : 5", "\"expectedUnits\" : 592", "reserve");
        assertThat(temp.resolve("completion.json")).doesNotExist();
    }

    @Test void theGuardStopsBeforeTheReserveCanBeConsumed() throws IOException {
        var guard = guard(temp, 592, 25_000_000_000L, 24_999_999_999L);
        guard.beforeUnit();
        assertThatThrownBy(guard::beforeUnit).isInstanceOf(HistoricalStorage.StorageStop.class)
                .hasMessageContaining("reserve");
    }

    @Test void theGuardLogsEachUnitAndStopsOnAProjectedBreach() throws IOException {
        var output = Files.createDirectory(temp.resolve("run"));
        var unit = Files.createDirectory(output.resolve("unit"));
        Files.writeString(unit.resolve("journal.json"), "x".repeat(100_000));
        var guard = guard(output, 1_000_000_000, 40_000_000_000L);
        var first = new TreeMap<String, Object>();
        first.put("date", "2026-04-01");
        for (int i = 0; i < 7; i++) guard.afterUnit(unit, first);
        assertThatThrownBy(() -> guard.afterUnit(unit, first)).isInstanceOf(HistoricalStorage.StorageStop.class)
                .hasMessageContaining("Projected");
        var log = Files.readAllLines(output.resolve("storage-monitoring.jsonl"));
        assertThat(log).hasSize(8);
        assertThat(log.getFirst()).contains("\"completedUnits\":1", "\"date\":\"2026-04-01\"",
                "\"logicalBytes\":100000", "\"allocatedBytes\"", "\"freeBytes\":40000000000",
                "\"projectedRemainingBytes\"", "\"compressionRatio\"");
    }
}
