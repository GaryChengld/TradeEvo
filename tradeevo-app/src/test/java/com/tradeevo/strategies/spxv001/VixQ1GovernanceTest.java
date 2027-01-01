package com.tradeevo.strategies.spxv001;

import static com.tradeevo.strategies.spxv001.ExampleFixture.at;
import static com.tradeevo.strategies.spxv001.VixQ1Fixture.rows;
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;
import java.util.List;
import java.util.Map;

import com.tradeevo.strategies.spxv001.SessionInputs.Vix;

import org.junit.jupiter.api.Test;

/** VIX-Q1 identities and the fail-closed cases the frozen policy asks to escalate (SC-7, section 4.6). */
class VixQ1GovernanceTest {

    @Test void recordedValidatorIdentityMatchesTheSourceFile() throws IOException, NoSuchAlgorithmException {
        Path source = Path.of("src/main/java/com/tradeevo/market/VixQualification.java");
        byte[] content = Files.readString(source).replace("\r\n", "\n").getBytes(StandardCharsets.UTF_8);
        var digest = MessageDigest.getInstance("SHA-1");
        digest.update(("blob " + content.length + "\0").getBytes(StandardCharsets.UTF_8));
        assertThat(VixQ1.VALIDATOR_BLOB).isEqualTo(HexFormat.of().formatHex(digest.digest(content)));
    }

    @Test void onlyAPolicyEnabledManifestCarriesTheIdentities() {
        assertThat(V002HistoricalPopulation.policyIdentity(VixInputPolicy.LEDGER_ONLY)).isEmpty();
        var identity = V002HistoricalPopulation.policyIdentity(VixInputPolicy.VIX_Q1);
        assertThat(identity).containsOnlyKeys("STRATEGY_SPECIFICATION_ID", "INPUT_QUALITY_POLICY_ID",
                "VALIDATOR_SOURCE_ID", "VALIDATOR_LIMITS");
        assertThat(identity).containsEntry("STRATEGY_SPECIFICATION_ID", "ceabb539e313e7a03694e6b6f98583b9df845628")
                .containsEntry("INPUT_QUALITY_POLICY_ID", "VIX-Q1")
                .containsEntry("VALIDATOR_LIMITS", new com.tradeevo.market.VixQualification.Limits(5, 100, 0.5));
    }

    private static Vix row(String label, double value, int availableAfterSeconds) {
        return new Vix(value, at(label), at(label).plusSeconds(availableAfterSeconds), true);
    }

    @Test void sameLabelRowsWhoseOrderChangesTheQualificationStop() {
        // After 16.00, 30.00 and 30.20 at one label would let one minute confirm itself.
        var raw = List.of(row("10:58", 16.00, 90), row("10:59", 30.00, 90), row("10:59", 30.20, 90));
        assertThatThrownBy(() -> VixQ1.qualify(raw)).isInstanceOf(IllegalStateException.class)
                .hasMessageContaining("order of same-label rows");
    }

    @Test void availabilityOrderThatDisagreesWithLabelOrderStops() {
        var raw = List.of(row("10:58", 16.00, 200), row("10:59", 16.10, 90));
        assertThatThrownBy(() -> VixQ1.qualify(raw)).isInstanceOf(IllegalStateException.class)
                .hasMessageContaining("availability order");
    }

    @Test void rowsOutOfFileOrderAreValidatedInLabelOrder() {
        // Both orders accept both rows; only the recorded reference differs.
        var rows = VixQ1.qualify(rows("10:59=16.10", "10:54=16.00"));
        assertThat(rows).extracting(VixQ1.Row::status)
                .containsExactly(VixQ1.Status.ACCEPTED, VixQ1.Status.ACCEPTED);
        assertThat(rows.get(0).referenceOrdinal()).isEqualTo(1);
        assertThat(rows.get(1).referenceOrdinal()).isNull();
    }

    @Test void fileOrderThatWouldGiveOtherStatusesStops() {
        assertThatThrownBy(() -> VixQ1.qualify(rows("10:59=30.20", "10:54=16.00", "10:55=30.00")))
                .isInstanceOf(IllegalStateException.class).hasMessageContaining("file order and label order");
    }

    @Test void nonFiniteValuesNeverReachTheValidator() {
        var raw = List.of(row("10:57", 16.00, 90), row("10:58", Double.POSITIVE_INFINITY, 90), row("10:59", 16.10, 90));
        assertThat(VixQ1.qualify(raw)).extracting(VixQ1.Row::status)
                .containsExactly(VixQ1.Status.ACCEPTED, VixQ1.Status.MISSING, VixQ1.Status.ACCEPTED);
    }

    @Test void everyDecisionNamesTheRowsItWasJudgedAgainst() {
        var rows = VixQ1.qualify(rows("10:54=16.00", "10:55=30.00", "10:56=-", "10:57=30.20"));
        assertThat(rows.get(3).status()).isEqualTo(VixQ1.Status.NEW_LEVEL);
        assertThat(rows.get(3).referenceOrdinal()).isEqualTo(0);
        assertThat(rows.get(3).candidateOrdinal()).isEqualTo(1);
        assertThat(rows.get(1).referenceOrdinal()).isEqualTo(0);
    }

    @Test void aSelectionCarriesItsWindowCutoffAndSelectedRow() {
        var chosen = VixQ1.explain(rows("10:54=16.00", "10:55=30.00"), at("10:50"), at("11:01"), at("11:01"), false);
        assertThat(chosen.windowStart()).isEqualTo(at("10:50"));
        assertThat(chosen.windowEnd()).isEqualTo(at("11:01"));
        assertThat(chosen.cutoff()).isEqualTo(at("11:01"));
        assertThat(chosen.selectedOrdinal()).isEqualTo(0);
    }

    @Test void rowProvenanceKeepsTheSourceLocatorRawTextAndLedgerDisposition() throws IOException {
        var payload = new com.fasterxml.jackson.databind.ObjectMapper().readTree("""
                {"market_data":{"other_indexes_history":[{"time":"9:40","vix":16},{"time":"9:45","vix":66},
                 {"time":"9:50"}]}}""");
        var date = java.time.LocalDate.of(2000, 1, 3);
        var table = V002HistoricalPopulation.rowProvenance(date, payload, Map.of(),
                VixQ1.qualify(rows("09:40=16", "09:45=66", "09:50=-")));
        assertThat(table.get(1)).containsEntry("observationId", "2000-01-03#1")
                .containsEntry("locator", "2000-01-03.json#/market_data/other_indexes_history/1")
                .containsEntry("rawLabel", "9:45").containsEntry("ledger", "NOT_LISTED")
                .containsEntry("status", VixQ1.Status.JUMP).containsEntry("referenceOrdinal", 0);
        assertThat(table.get(1).get("rawValue").toString()).isEqualTo("66");
        assertThat(table.get(2)).containsEntry("rawValue", null).containsEntry("status", VixQ1.Status.MISSING);
    }

    @Test void aVixQ1LaunchNeedsItsOwnPreflightAuthorization(@org.junit.jupiter.api.io.TempDir Path directory) {
        var target = directory.resolve("never-created").toString();
        for (var token : List.of("V002_R5_HISTORICAL_IMPLEMENTATION_AND_BACKTEST_AUTHORIZED", "anything"))
            assertThatThrownBy(() -> V002HistoricalPopulation.main(new String[] {"PREFLIGHT", "b", "a", target,
                    "0".repeat(40), token, "VIX-Q1"})).hasMessageContaining("Owner phase authorization required");
        assertThatThrownBy(() -> V002HistoricalPopulation.main(new String[] {"PREFLIGHT", "b", "a", target,
                "0".repeat(40), "V002_R5_VIX_Q1_PREFLIGHT_AUTHORIZED"}))
                .hasMessageContaining("Owner phase authorization required");
    }

    /** Guards against a silent bypass: no production code runs a session from unprepared, unqualified rows. */
    @Test void productionCodeNeverRunsAnUnpreparedHistoricalSession() throws IOException {
        try (var sources = Files.walk(Path.of("src/main/java"))) {
            var callers = sources.filter(f -> f.toString().endsWith(".java")).filter(f -> {
                try {
                    return Files.readString(f).matches("(?s).*HistoricalRun\\.(run|runFamily)\\(.*");
                } catch (IOException e) {
                    throw new java.io.UncheckedIOException(e);
                }
            }).toList();
            assertThat(callers).isEmpty();
        }
        try (var sources = Files.walk(Path.of("src/main/java"))) {
            var naming = sources.filter(f -> f.toString().endsWith(".java")).filter(f -> {
                try {
                    return Files.readString(f).contains("VixInputPolicy");
                } catch (IOException e) {
                    throw new java.io.UncheckedIOException(e);
                }
            }).map(f -> f.getFileName().toString()).sorted().toList();
            // EXP-V002-A-Q1 adds its launcher, its preflight and the shared replay that takes the policy from them.
            assertThat(naming).containsExactly("ExpAQ1.java", "ExpAQ1A1.java", "ExpAQ1Preflight.java", "ExpAReplay.java",
                    "V001HistoricalInputs.java", "V002HistoricalPopulation.java", "VixInputPolicy.java");
        }
        // Each of those states its policy: corrected stages are VIX-Q1 only, the original experiment stays
        // ledger-only, and only the preflight reads both, to compare them.
        // C3 section 4 also has the launcher prepare the inputs as the original did, to derive the expected added set
        // before any unit runs. That visitor records input instants and runs no session.
        assertThat(policies("ExpAQ1.java")).containsExactly("LEDGER_ONLY", "VIX_Q1");
        assertThat(Files.readString(Path.of("src/main/java/com/tradeevo/strategies/spxv001/ExpAQ1.java")))
                .containsPattern("VixInputPolicy\\.LEDGER_ONLY, \\(date, raw, prepared, context\\) -> \\{\\s*"
                        + "if \\(dates\\.contains\\(date\\)\\) inputs\\.put\\(date, ExpAQ1Clock\\.inputTimes"
                        + "\\(raw, prepared\\)\\);\\s*\\}\\);");
        assertThat(policies("ExpAReplay.java")).containsExactly("LEDGER_ONLY");
        // C2 only reports the policy name the original run recorded: it selects none.
        assertThat(policies("ExpAQ1A1.java")).isEmpty();
        assertThat(policies("ExpAQ1Preflight.java")).containsExactly("LEDGER_ONLY", "VIX_Q1");
    }

    private static java.util.List<String> policies(String file) throws IOException {
        var source = Files.readString(Path.of("src/main/java/com/tradeevo/strategies/spxv001", file));
        return java.util.regex.Pattern.compile("VixInputPolicy\\.([A-Z_0-9]+)").matcher(source).results()
                .map(match -> match.group(1)).toList();
    }

    @Test void theSessionRecordCoversEveryWindowAndTheRuler() {
        var record = VixQ1.record(ExampleFixture.NORMAL, rows("09:40=16.00", "09:44=55.5"));
        assertThat(record).containsKeys("rows", "ruler", "windows");
        @SuppressWarnings("unchecked")
        var windows = (Map<String, VixQ1.Selection>) record.get("windows");
        assertThat(windows.get("09:45").outcome()).isEqualTo(VixQ1.Outcome.FALLBACK);
        assertThat(windows).containsKeys("09:35", "15:45", "15:55").hasSize(77);
    }
}
