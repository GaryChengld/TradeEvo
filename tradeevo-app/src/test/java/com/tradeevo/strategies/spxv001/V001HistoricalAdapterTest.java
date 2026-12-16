package com.tradeevo.strategies.spxv001;

import java.math.BigDecimal;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyPairGenerator;
import java.security.Signature;
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalTime;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.stream.Collectors;
import java.util.stream.IntStream;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.tradeevo.core.json.CanonicalJson;
import com.tradeevo.market.StartLabeledBarGrid.Boundary;
import com.tradeevo.pricing.OptionType;
import com.tradeevo.pricing.SpreadPricers;
import com.tradeevo.strategies.spxv001.Execution.Order;
import com.tradeevo.strategies.spxv001.SessionInputs.Day;
import com.tradeevo.strategies.spxv001.V001HistoricalInputs.*;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

import static com.tradeevo.strategies.spxv001.EntryEvaluation.Reason.*;
import static com.tradeevo.strategies.spxv001.ExampleFixture.*;
import static com.tradeevo.strategies.spxv001.V001Session.State.*;
import static com.tradeevo.strategies.spxv001.V001HistoricalRunner.Scope.*;
import static org.assertj.core.api.Assertions.*;

class V001HistoricalAdapterTest {
    private static final LocalDate DAY = ExampleFixture.DATE;
    private static final ObjectMapper MAPPER = new ObjectMapper();
    private static final Calendar NORMAL_CALENDAR = new Calendar("synthetic-calendar-1", "synthetic date classification",
            Map.of(DAY, Day.NORMAL));
    private static final Labels LABELS = new Labels(BarLabel.INTERVAL_START_ET, PointLabel.OBSERVATION_ET,
            Vintage.ARCHIVED_VINTAGE_UNKNOWN, Vintage.ARCHIVED_VINTAGE_UNKNOWN, "synthetic fixture labels");
    private static final Eligibility ELIGIBILITY = new Eligibility(SERIES, at("09:00"), "synthetic PM series evidence");

    @Test
    void qualifiedCaptureClockKeepsProxyAndCutoffSeparate() throws Exception {
        var config = V001HistoricalBridge.approvedSettings(pricingPath());
        var raw = radars(false);
        var points = (ArrayNode) raw.path("market_data").path("other_indexes_history");
        points.removeAll().addObject().put("time", "09:55").put("vix", 22);
        var day = NORMAL_CALENDAR.forDate(DAY);
        var input = V001HistoricalRunner.input(DAY, raw, "synthetic", ELIGIBILITY, null, Set.of(0));
        var parsed = com.tradeevo.market.RadarsHistory.read(raw);
        var grid = com.tradeevo.market.StartLabeledBarGrid.project(parsed.candles(),
                at("09:30").atZone(SessionInputs.EXCHANGE), t("16:00"));
        var history = V001HistoricalInputs.join(day, parsed, input, config, grid);
        assertThat(history.vix()).singleElement().satisfies(vix -> {
            assertThat(vix.observed()).isEqualTo(at("09:55"));
            assertThat(vix.available()).isEqualTo(at("09:56:30"));
        });
        assertThat(SessionInputs.vixAt(history.vix(), at("09:35"), at("09:55"), at("09:56:29"), true)).isNull();
        assertThat(SessionInputs.vixAt(history.vix(), at("09:35"), at("09:55"), at("09:56:30"), true)).isNotNull();
        assertThat(SessionInputs.vixAt(history.vix(), at("09:55:01"), at("10:00"), at("09:56:30"), true)).isNull();
        var unqualified = V001HistoricalRunner.input(DAY, raw, "synthetic", ELIGIBILITY, null, Set.of());
        assertThat(V001HistoricalInputs.join(day, parsed, unqualified, config, grid).vix().getFirst().usable()).isFalse();
    }

    @Test
    void sharedRunnerUsesModeledSourcesAndControlledOutput(@TempDir Path output) throws Exception {
        var config = V001HistoricalBridge.approvedSettings(pricingPath());
        var raw = radars(false);
        ((ArrayNode) raw.path("market_data").path("spx").path("candles_5m")).remove(0);
        var clockRows = IntStream.range(0, raw.path("market_data").path("other_indexes_history").size())
                .boxed().collect(Collectors.toSet());
        var modeled = MAPPER.createObjectNode().put("seriesId", "SPXW:" + DAY + ":PM")
                .put("expiration", DAY.toString()).put("expirationType", "PM").put("status", "RULE_BASED_MODELED")
                .put("modeledAvailableAt", DAY + "T09:30:00").put("zone", "America/New_York")
                .put("rule", "WEEKLY_PM").put("retrospectiveReconciliation", "MATCHED");
        var series = V001HistoricalRunner.eligibility(DAY, modeled);
        assertThat(series.available()).isEqualTo(at("09:30"));
        var settlement = new Official(series.series(), bd("6010"), at("16:00"), at("16:20"), "synthetic official");
        var inputs = Map.of(DAY, V001HistoricalRunner.input(DAY, raw, "synthetic RADARS fixture",
                series, settlement, clockRows));
        var missing = DAY.plusDays(1);
        var calendar = new Calendar("fixture", "fixture", Map.of(DAY, Day.NORMAL, missing, Day.NORMAL));
        var one = V001HistoricalRunner.synthetic(calendar, inputs, config, fixture("1.12", "0.90", true), output, "one");
        var two = V001HistoricalRunner.synthetic(calendar, inputs, config, fixture("1.12", "0.90", true), output, "two");
        assertThat(one.sessions()).isEqualTo(two.sessions());
        assertThat(one.sessions()).extracting(V001HistoricalRunner.SessionReport::disposition)
                .containsExactly("ATTEMPTED", "UNAVAILABLE_UNATTEMPTED");
        var data = MAPPER.readTree(Files.readAllBytes(output.resolve("one/report.json")));
        var completed = data.path("sessions").get(0);
        assertThat(completed.path("strategyBehavior").toString()).contains("BAR2_FALLBACK");
        assertThat(completed.path("modelEconomics").path("totals").path("status").asText())
                .isEqualTo("UNQUALIFIED_NON_FILL_CHARGE");
        assertThat(completed.path("modelEconomics").path("terminalAccounting").path("settlementsApplied").size())
                .isEqualTo(1);
        assertThatThrownBy(() -> V001HistoricalRunner.synthetic(calendar, inputs, config,
                fixture("1.12", "0.90", true), output, "../escape")).isInstanceOf(IllegalArgumentException.class);
        assertThatThrownBy(() -> V001HistoricalRunner.synthetic(calendar, inputs, config,
                fixture("1.12", "0.90", true), output, "one")).isInstanceOf(java.nio.file.FileAlreadyExistsException.class);
        modeled.put("retrospectiveReconciliation", "UNRESOLVED");
        assertThat(V001HistoricalRunner.eligibility(DAY, modeled)).isNull();
        modeled.put("expirationType", "AM");
        assertThatThrownBy(() -> V001HistoricalRunner.eligibility(DAY, modeled)).isInstanceOf(IllegalArgumentException.class);
        assertThatThrownBy(() -> V001HistoricalRunner.synthetic(new Calendar("fixture", "fixture",
                Map.of(LocalDate.parse("2026-04-01"), Day.NORMAL)), Map.of(), config,
                fixture("1.12", "0.90", true), output, "invalid")).isInstanceOf(IllegalArgumentException.class);
    }

    @Test
    void releaseGrantRejectsPreparationTamperingAndMismatchedBindings() throws Exception {
        // Fixture trust and signatures never enter deployment resources or a historical data path.
        var key = KeyPairGenerator.getInstance("Ed25519").generateKeyPair();
        var binding = new V001HistoricalRunner.Binding("frozen-fixture", "runner-fixture", "contract-fixture",
                "amendment-fixture", "population-fixture", "config-fixture", "test-run", "synthetic-output",
                QUALIFIED_HISTORICAL_EVALUATION, "OD-H03", null, "qualified-fixture");
        var runConfig = MAPPER.createObjectNode().put("status", "HISTORICAL_RELEASE").put("runId", "test-run")
                .put("evaluationScope", QUALIFIED_HISTORICAL_EVALUATION.name()).put("ownerDecision", "OD-H03");
        var grant = MAPPER.createObjectNode().put("scope", "OWNER_AUTHORIZED_HISTORICAL")
                .put("notBefore", "2000-01-01T00:00:00Z").put("expiresAt", "2000-01-02T00:00:00Z");
        grant.set("binding", MAPPER.valueToTree(binding));
        byte[] bytes = MAPPER.writeValueAsBytes(grant);
        var signer = Signature.getInstance("Ed25519");
        signer.initSign(key.getPrivate());
        signer.update(bytes);
        var signed = signer.sign();
        var now = Instant.parse("2000-01-01T00:00:00Z");
        V001HistoricalRunner.verifyGrant(key.getPublic(), binding, runConfig, bytes, signed, now);
        assertThatThrownBy(() -> V001HistoricalRunner.verifyGrant(null, binding, runConfig, bytes, signed, now))
                .isInstanceOf(IllegalStateException.class);
        var mismatch = new V001HistoricalRunner.Binding("frozen-fixture", "runner-fixture", "contract-fixture",
                "amendment-fixture", "population-fixture", "wrong-digest", "test-run", "different-output",
                QUALIFIED_HISTORICAL_EVALUATION, "OD-H03", null, "qualified-fixture");
        assertThatThrownBy(() -> V001HistoricalRunner.verifyGrant(key.getPublic(), mismatch, runConfig, bytes, signed, now))
                .isInstanceOf(IllegalStateException.class);
        bytes[0] ^= 1;
        assertThatThrownBy(() -> V001HistoricalRunner.verifyGrant(key.getPublic(), binding, runConfig, bytes, signed, now))
                .isInstanceOf(IllegalStateException.class);
        runConfig.put("status", "PREPARATION_ONLY");
        assertThatThrownBy(() -> V001HistoricalRunner.verifyGrant(key.getPublic(), binding, runConfig, bytes, signed, now))
                .isInstanceOf(IllegalStateException.class);
    }

    @Test
    void exploratorySelectorKeepsTimestampAndAgeAcrossCutoffsAndSessions() throws Exception {
        var raw = radars(false);
        var points = (ArrayNode) raw.path("market_data").path("other_indexes_history");
        points.removeAll().addObject().put("time", "09:55").put("vix", 21);
        points.addObject().put("time", "09:59").put("vix", 500);
        points.addObject().put("time", "10:00").put("vix", 22);
        points.addObject().put("time", "10:02").put("vix", 23);
        var flags = Map.of(1, ExploratoryVixQuality.Flag.SUSPECTED_ADD_SHIFT,
                2, ExploratoryVixQuality.Flag.AMBIGUOUS_IN_RANGE_VIX_EQUALS_ADD);
        var config = V001HistoricalBridge.approvedSettings(pricingPath());
        var input = V001HistoricalRunner.exploratoryInput(DAY, raw, "synthetic", ELIGIBILITY, null, flags);
        var history = V001HistoricalInputs.prepare(NORMAL_CALENDAR, input, config, fixture("1.12", "0.20", false), "MODEL").history();
        assertThat(input.radars()).isEqualTo(raw);
        assertThat(history.vix()).hasSize(points.size());
        assertThat(history.vix().get(1).valid()).isFalse();
        var original = history.vix().get(2);
        assertThat(original.observed()).isEqualTo(Instant.parse("2000-01-03T15:00:00Z"));
        assertThat(original.available()).isEqualTo(Instant.parse("2000-01-03T15:01:30Z"));
        assertThat(SessionInputs.vixAt(history.vix(), at("09:50"), at("10:01"), at("10:01"), false))
                .isEqualTo(history.vix().getFirst()).satisfies(prior -> {
                    assertThat(prior.observed()).isEqualTo(at("09:55"));
                    assertThat(prior.available()).isEqualTo(at("09:56:30"));
                });
        assertThat(SessionInputs.vixAt(history.vix(), at("09:50"), at("10:01:30"), at("10:01:30"), false))
                .isEqualTo(original);
        assertThat(SessionInputs.vixAt(history.vix(), at("10:00:01"), at("10:02"), at("10:01:30"), false)).isNull();
        assertThat(SessionInputs.vixAt(history.vix(), at("10:03"), at("10:14"), at("10:14"), false)).isNull();
        assertThat(SessionInputs.vixAt(history.vix(), at("09:50").plusSeconds(86400),
                at("10:01").plusSeconds(86400), at("10:01").plusSeconds(86400), false)).isNull();

        var summer = LocalDate.of(2000, 7, 3);
        var summerDay = new SessionInputs.CalendarDay(summer, Day.NORMAL);
        var summerInput = V001HistoricalRunner.exploratoryInput(summer, raw, "synthetic", null, null, flags);
        var parsed = com.tradeevo.market.RadarsHistory.read(raw);
        var grid = com.tradeevo.market.StartLabeledBarGrid.project(parsed.candles(),
                summerDay.at(t("09:30")).atZone(SessionInputs.EXCHANGE), t("16:00"));
        var summerVix = V001HistoricalInputs.join(summerDay, parsed, summerInput, config, grid).vix().get(2);
        assertThat(summerVix.observed()).isEqualTo(Instant.parse("2000-07-03T14:00:00Z"));
        assertThat(summerVix.available()).isEqualTo(Instant.parse("2000-07-03T14:01:30Z"));
    }

    @Test
    void exploratorySidecarChecksDigestFingerprintOrdinalsAndDispositions(@TempDir Path tmp) throws Exception {
        var raw = radars(false);
        String fingerprint = "a".repeat(64);
        var population = MAPPER.createObjectNode();
        population.putObject(DAY.toString()).put("calendar", "NORMAL").put("archiveSha256", fingerprint);
        var file = tmp.resolve("quality.json");
        var evidence = MAPPER.createObjectNode().put("schema", "v001-r5-proposed-exploratory-vix-quality-1")
                .put("status", "PROPOSED_OD_H05").put("scope", EXPLORATORY_HISTORICAL_MODEL_EVALUATION.name())
                .put("populationSha256", "synthetic-population")
                .put("rowIdentity", "SESSION_DATE_SOURCE_SHA256_ZERO_BASED_OTHER_INDEXES_HISTORY_ORDINAL");
        var day = evidence.putObject("datesWithFlags").putObject(DAY.toString()).put("sourceSha256", fingerprint);
        var rows = day.putArray("rows");
        var zero = rows.addObject().put("sourceOrdinal", 0).put("classification", "SUSPECTED_ADD_SHIFT")
                .put("proposedDisposition", "SOURCE_UNUSABLE");
        byte[] bytes = MAPPER.writeValueAsBytes(evidence);
        Files.write(file, bytes);
        var digest = java.util.HexFormat.of().formatHex(java.security.MessageDigest.getInstance("SHA-256").digest(bytes));
        var pinned = V001HistoricalBridge.readPinned(file, digest);
        assertThat(ExploratoryVixQuality.parse(pinned, population, "synthetic-population").rows(DAY, raw))
                .containsEntry(0, ExploratoryVixQuality.Flag.SUSPECTED_ADD_SHIFT);
        assertThatThrownBy(() -> ExploratoryVixQuality.readApproved(file, digest, population))
                .hasMessageContaining("pin mismatch");
        assertThatThrownBy(() -> ExploratoryVixQuality.readApproved(file, ExploratoryVixQuality.APPROVED_SHA256, population))
                .hasMessageContaining("SHA-256 mismatch");
        assertThatThrownBy(() -> V001HistoricalRunner.requireQualifiedVix(pinned)).hasMessageContaining("not qualified");
        assertThatThrownBy(() -> ExploratoryVixQuality.parse(evidence, population, "other-population"))
                .hasMessageContaining("population identity");
        day.put("sourceSha256", "b".repeat(64));
        assertThatThrownBy(() -> ExploratoryVixQuality.parse(evidence, population, "synthetic-population"))
                .hasMessageContaining("source identity mismatch");
        day.put("sourceSha256", fingerprint);
        rows.add(zero.deepCopy());
        assertThatThrownBy(() -> ExploratoryVixQuality.parse(evidence, population, "synthetic-population"))
                .hasMessageContaining("duplicate");
        rows.remove(1);
        zero.put("proposedDisposition", "RETAIN_FLAGGED");
        assertThatThrownBy(() -> ExploratoryVixQuality.parse(evidence, population, "synthetic-population"))
                .hasMessageContaining("ordinal");
        zero.put("proposedDisposition", "SOURCE_UNUSABLE").put("sourceOrdinal", 1000);
        var outside = ExploratoryVixQuality.parse(evidence, population, "synthetic-population");
        assertThatThrownBy(() -> outside.rows(DAY, raw)).hasMessageContaining("exceeds archive rows");
        zero.put("sourceOrdinal", -1);
        assertThatThrownBy(() -> ExploratoryVixQuality.parse(evidence, population, "synthetic-population"))
                .hasMessageContaining("ordinal");
    }

    @Test
    void exploratorySharedRunnerReportsFlagsTimingAndUnresolvedAccounting(@TempDir Path output) throws Exception {
        var raw = radars(false);
        var points = (ArrayNode) raw.path("market_data").path("other_indexes_history");
        int flagged = points.size();
        points.addObject().put("time", "10:29").put("vix", 500);
        points.addObject().put("time", "10:30").put("vix", 16.1);
        points.addObject().put("time", "14:01").putNull("vix");
        points.addObject().put("time", "14:02").put("vix", -2);
        String fingerprint = "a".repeat(64);
        var population = MAPPER.createObjectNode();
        population.putObject(DAY.toString()).put("calendar", "NORMAL").put("archiveSha256", fingerprint);
        var sidecar = MAPPER.createObjectNode().put("schema", "v001-r5-proposed-exploratory-vix-quality-1")
                .put("status", "PROPOSED_OD_H05").put("scope", EXPLORATORY_HISTORICAL_MODEL_EVALUATION.name())
                .put("populationSha256", "synthetic-population")
                .put("rowIdentity", "SESSION_DATE_SOURCE_SHA256_ZERO_BASED_OTHER_INDEXES_HISTORY_ORDINAL");
        var rows = sidecar.putObject("datesWithFlags").putObject(DAY.toString())
                .put("sourceSha256", fingerprint).putArray("rows");
        rows.addObject().put("sourceOrdinal", flagged).put("classification", "SUSPECTED_ADD_SHIFT")
                .put("proposedDisposition", "SOURCE_UNUSABLE");
        rows.addObject().put("sourceOrdinal", flagged + 1).put("classification", "AMBIGUOUS_IN_RANGE_VIX_EQUALS_ADD")
                .put("proposedDisposition", "RETAIN_FLAGGED");
        var evidence = ExploratoryVixQuality.parse(sidecar, population, "synthetic-population");
        var input = V001HistoricalRunner.exploratoryInput(DAY, raw, "synthetic", ELIGIBILITY, null, evidence.rows(DAY, raw));
        var calendar = new Calendar("fixture", "fixture", Map.of(DAY, Day.NORMAL, DAY.plusDays(1), Day.NORMAL));
        var inputs = Map.of(DAY, input);
        var config = V001HistoricalBridge.approvedSettings(pricingPath());
        var fixture = fixture("1.12", "0.90", true);
        assertThatThrownBy(() -> V001HistoricalRunner.synthetic(calendar, inputs, config, fixture, output, "wrong"))
                .hasMessageContaining("VIX scope");
        assertThat(output.resolve("wrong")).doesNotExist();
        var result = V001HistoricalRunner.synthetic(EXPLORATORY_HISTORICAL_MODEL_EVALUATION,
                calendar, inputs, config, fixture, output, "one");
        var repeated = V001HistoricalRunner.synthetic(EXPLORATORY_HISTORICAL_MODEL_EVALUATION,
                calendar, inputs, config, fixture, output, "two");
        assertThat(result.sessions()).isEqualTo(repeated.sessions());
        var report = MAPPER.readTree(Files.readAllBytes(output.resolve("one/report.json")));
        var meta = report.path("evaluation");
        assertThat(meta.path("evaluationScope").asText()).isEqualTo(EXPLORATORY_HISTORICAL_MODEL_EVALUATION.name());
        assertThat(meta.path("vixClockQualification").asText()).isEqualTo("NOT_EVIDENCE_QUALIFIED");
        assertThat(meta.path("vixObservationProxy").asText()).isEqualTo("UNVERIFIED_RADARS_LABEL");
        assertThat(meta.path("vixAvailability").asText()).isEqualTo("ASSUMED_EXPLORATORY");
        assertThat(meta.path("vixAssumedDelaySeconds").asInt()).isEqualTo(90);
        assertThat(meta.path("potentialHistoricalLookAheadBias").asText()).isEqualTo("NOT_EXCLUDED");
        var session = report.path("sessions").get(0);
        assertThat(session.path("strategyBehavior").path("trace").toString()).contains("BAR1");
        assertThat(session.path("marketEvidence").path("vixQualityFlags").toString())
                .contains("SUSPECTED_ADD_SHIFT", "SOURCE_UNUSABLE", "RETAIN_FLAGGED");
        var counts = session.path("marketEvidence").path("vixInputCoverage");
        assertThat(counts.path("missingRows").asInt()).isEqualTo(1);
        assertThat(counts.path("invalidRows").asInt()).isEqualTo(1);
        assertThat(counts.path("sourceUnusableRows").asInt()).isEqualTo(1);
        assertThat(session.path("disposition").asText()).isEqualTo("ATTEMPTED_UNRESOLVED");
        assertThat(session.path("modelEconomics").path("terminalAccounting").isNull()).isTrue();
        assertThat(report.path("sessions").get(1).path("reason").asText()).isEqualTo("ABSENT_FILE");
    }

    @ParameterizedTest
    @CsvSource({"QUALIFIED_HISTORICAL_EVALUATION,OD-H03,EXPLORATORY_HISTORICAL_MODEL_EVALUATION,OD-H05",
        "EXPLORATORY_HISTORICAL_MODEL_EVALUATION,OD-H05,QUALIFIED_HISTORICAL_EVALUATION,OD-H03"})
    void signedGrantCannotCrossEvaluationScopes(V001HistoricalRunner.Scope from, String fromDecision,
                                                V001HistoricalRunner.Scope to, String toDecision) throws Exception {
        var keys = KeyPairGenerator.getInstance("Ed25519").generateKeyPair();
        var source = new V001HistoricalRunner.Binding("fixture-frozen", "fixture-runner", "fixture-contract",
                "fixture-amendment", "fixture-population", "fixture-config", "fixture-run", "fixture-output",
                from, fromDecision, "fixture-od-h05", "fixture-quality");
        var target = new V001HistoricalRunner.Binding("fixture-frozen", "fixture-runner", "fixture-contract",
                "fixture-amendment", "fixture-population", "fixture-config", "fixture-run", "fixture-output",
                to, toDecision, "fixture-od-h05", "fixture-quality");
        var grant = MAPPER.createObjectNode().put("scope", "OWNER_AUTHORIZED_HISTORICAL")
                .put("notBefore", "2000-01-01T00:00:00Z").put("expiresAt", "2000-01-02T00:00:00Z");
        grant.set("binding", MAPPER.valueToTree(source));
        var bytes = MAPPER.writeValueAsBytes(grant);
        var signer = Signature.getInstance("Ed25519");
        signer.initSign(keys.getPrivate());
        signer.update(bytes);
        var signature = signer.sign();
        var config = MAPPER.createObjectNode().put("status", "HISTORICAL_RELEASE")
                .put("runId", "fixture-run").put("evaluationScope", from.name()).put("ownerDecision", fromDecision);
        var now = Instant.parse("2000-01-01T00:00:00Z");
        V001HistoricalRunner.verifyGrant(keys.getPublic(), source, config, bytes, signature, now);
        var unrelatedTrust = KeyPairGenerator.getInstance("Ed25519").generateKeyPair().getPublic();
        assertThatThrownBy(() -> V001HistoricalRunner.verifyGrant(unrelatedTrust, source, config, bytes, signature, now))
                .isInstanceOfAny(IllegalStateException.class, java.security.SignatureException.class);
        config.put("evaluationScope", to.name()).put("ownerDecision", toDecision);
        assertThatThrownBy(() -> V001HistoricalRunner.verifyGrant(keys.getPublic(), target, config, bytes, signature, now))
                .hasMessageContaining("does not match");
        config.remove("evaluationScope");
        assertThatThrownBy(() -> V001HistoricalRunner.verifyGrant(keys.getPublic(), target, config, bytes, signature, now))
                .hasMessageContaining("not authorized");
        assertThatThrownBy(() -> V001HistoricalBridge.main(new String[]{
                "HISTORICAL", "fixture-config", "fixture-grant", "fixture-signature", "fixture-bundle", "fixture-output"}))
                .hasMessageContaining("not authorized");
    }

    @Test
    void exploratoryReleaseRequiresApprovedContractAmendmentSidecarAndRevisions() {
        String contract = "59e068a04668d400d3ba267cbda7e8326c5a90bf52fec00ba112b6bd1a6186fe";
        String amendment = "6a81c1d6a3b4afdfa7a57b0383b85b4f6af89664b7274db68a62ac89f0c6091e";
        var config = MAPPER.createObjectNode()
                .put("designCommit", V001Session.SOURCE_COMMIT)
                .put("implementationCommit", "d02c1c409e7c75b14af2df212c215211178447ba")
                .put("governanceCommit", "0d12d392a9511aed92b5bece5e104badf6e129f9")
                .put("reportingSchema", "v001-r5-first-evaluation-1")
                .put("runnerRevision", "fixture-runner").put("frozenStrategyRevision", "fixture-frozen")
                .put("populationDigest", V001HistoricalBridge.POPULATION_SHA)
                .put("eligibilityDigest", V001HistoricalRunner.MODEL_ELIGIBILITY_DIGEST)
                .put("settlementDigest", V001HistoricalBridge.SETTLEMENT_SHA);
        for (var mismatch : List.of("none", "contract", "amendment", "sidecar")) {
            var binding = new V001HistoricalRunner.Binding("fixture-frozen", "fixture-runner",
                    mismatch.equals("contract") ? "wrong-contract" : contract, amendment,
                    V001HistoricalBridge.POPULATION_SHA, "fixture-config", "fixture-run", "fixture-output",
                    EXPLORATORY_HISTORICAL_MODEL_EVALUATION, "OD-H05",
                    mismatch.equals("amendment") ? "wrong-amendment" : V001HistoricalRunner.OD_H05_AMENDMENT_DIGEST,
                    mismatch.equals("sidecar") ? "wrong-sidecar" : ExploratoryVixQuality.APPROVED_SHA256);
            if (mismatch.equals("none")) {
                V001HistoricalRunner.validateReleaseConfig(config, binding);
                config.put("runnerRevision", "wrong-runner");
                assertThatThrownBy(() -> V001HistoricalRunner.validateReleaseConfig(config, binding))
                        .hasMessageContaining("revision or source pin mismatch");
                config.put("runnerRevision", "fixture-runner");
            } else {
                assertThatThrownBy(() -> V001HistoricalRunner.validateReleaseConfig(config, binding))
                        .isInstanceOf(IllegalArgumentException.class);
            }
        }
    }

    @ParameterizedTest
    @CsvSource({"complete,1.12,BAR1,FILL_FEES_ONLY", "invalid,1.12,NOT_INITIALIZED,NO_ECONOMIC_OUTCOME",
        "internal,1.12,NO_TRADE_DATA_GAP,NO_ECONOMIC_OUTCOME", "complete,1.01,BELOW_LIMIT,NO_ECONOMIC_OUTCOME"})
    void sharedRunnerReportsOpeningGapsAndLimitOutcomes(String shape, String credit, String traceEvidence,
                                                        String disposition, @TempDir Path output) throws Exception {
        var raw = radars(false);
        var bars = (ArrayNode) raw.path("market_data").path("spx").path("candles_5m");
        if (shape.equals("invalid")) ((ObjectNode) bars.get(0)).put("l", -1);
        if (shape.equals("internal")) bars.remove(2);
        var rows = IntStream.range(0, raw.path("market_data").path("other_indexes_history").size())
                .boxed().collect(Collectors.toSet());
        var input = V001HistoricalRunner.input(DAY, raw, "synthetic", ELIGIBILITY, null, rows);
        var config = V001HistoricalBridge.approvedSettings(pricingPath());
        V001HistoricalRunner.synthetic(NORMAL_CALENDAR, Map.of(DAY, input), config,
                fixture(credit, "0.20", false), output, "run");
        var row = MAPPER.readTree(Files.readAllBytes(output.resolve("run/report.json"))).path("sessions").get(0);
        assertThat(row.toString()).contains(traceEvidence);
        var totals = row.path("modelEconomics").path("totals");
        assertThat(totals.path("status").asText()).isEqualTo(disposition);
        if (disposition.equals("FILL_FEES_ONLY")) {
            assertThat(totals.path("gross").decimalValue().subtract(totals.path("executionFeeAdjusted").decimalValue()))
                    .isEqualByComparingTo("6.00");
        }
    }

    @Test
    void bridgeUsesApprovedFeeAndKeepsHistoricalEvaluationDisabled() throws Exception {
        var day = input(radars(false), SettlementKind.OFFICIAL, List.of(official("16:20", "6010")));
        var config = V001HistoricalBridge.approvedSettings(pricingPath());
        var result = V001HistoricalBridge.synthetic(V001HistoricalBridge.Mode.SYNTHETIC, NORMAL_CALENDAR, day,
                config, fixture("1.12", "0.20", false));
        assertThat(result).isEqualTo(V001HistoricalBridge.synthetic(V001HistoricalBridge.Mode.SYNTHETIC,
                NORMAL_CALENDAR, day, config, fixture("1.12", "0.20", false)));
        var economics = V001HistoricalBridge.economics(result);
        assertThat(economics.executionFeeAdjusted()).isEqualByComparingTo(economics.gross().subtract(bd("6.00")));
        assertThat(economics.status()).isEqualTo("FILL_FEES_ONLY");
        assertThatThrownBy(() -> V001HistoricalBridge.main(new String[]{"HISTORICAL"}))
                .isInstanceOf(IllegalStateException.class).hasMessageContaining("not authorized");
        assertThatThrownBy(() -> V001HistoricalBridge.synthetic(V001HistoricalBridge.Mode.PREFLIGHT,
                NORMAL_CALENDAR, day, config, (a, b, c, d) -> { throw new AssertionError("Pricer called"); }))
                .isInstanceOf(IllegalArgumentException.class);
    }

    @Test
    void sourceOnlyBridgeDistinguishesAbsentInvalidAndLate() throws Exception {
        var config = V001HistoricalBridge.approvedSettings(pricingPath());
        var raw = radars(false);
        var rows = (ArrayNode) raw.path("market_data").path("spx").path("candles_5m");
        rows.addObject().put("t", "16:00").put("o", 1).put("h", 1).put("l", 1).put("c", 1);
        rows.insert(1, rows.get(0).deepCopy());
        ((ObjectNode) rows.get(1)).put("c", 6002.25);
        var conflicting = V001HistoricalBridge.inspect(input(raw, SettlementKind.OFFICIAL, List.of()), config);
        assertThat(conflicting.first()).isEqualTo(SessionInputs.BarStatus.INVALID);
        assertThat(conflicting.excludedCloseRows()).isEqualTo(1);
        rows.remove(1);
        rows.remove(0);
        var missing = V001HistoricalBridge.inspect(input(raw, SettlementKind.OFFICIAL, List.of()), config);
        assertThat(missing.first()).isEqualTo(SessionInputs.BarStatus.MISSING);
        assertThat(missing.second()).isEqualTo(SessionInputs.BarStatus.VALID);
        assertThat(V001HistoricalBridge.inspect(input(null, SettlementKind.OFFICIAL, List.of()), config).source())
                .isEqualTo(V001HistoricalBridge.SourceState.ABSENT_FILE);

        var late = new DayInput(DAY, radars(false), "late fixture", LABELS, ELIGIBILITY,
                Map.of(0, new Arrival(at("09:45:01"), true, "recorded test arrival")), Map.of(), List.of(),
                ListingKind.SIMULATED_FIVE_POINT, List.of(), "fixture", SettlementKind.OFFICIAL, List.of());
        assertThat(V001HistoricalBridge.inspect(late, config).first()).isEqualTo(SessionInputs.BarStatus.MISSING);
    }

    @Test
    void bridgeKeepsResidualSettlementFeesAndUnresolvedOutcomesDistinct() throws Exception {
        var config = V001HistoricalBridge.approvedSettings(pricingPath());
        var expired = V001HistoricalBridge.synthetic(V001HistoricalBridge.Mode.SYNTHETIC, NORMAL_CALENDAR,
                input(radars(false), SettlementKind.OFFICIAL, List.of(official("16:20", "6010"))),
                config, fixture("1.12", "0.90", true));
        var econ = V001HistoricalBridge.economics(expired);
        assertThat(econ.status()).isEqualTo("UNQUALIFIED_NON_FILL_CHARGE");
        assertThat(econ.fullNet()).isNull();
        assertThat(econ.executionFeeAdjusted()).isEqualByComparingTo(econ.gross().subtract(bd("3.00")));
        var unresolved = V001HistoricalBridge.synthetic(V001HistoricalBridge.Mode.SYNTHETIC, NORMAL_CALENDAR,
                input(radars(false), SettlementKind.OFFICIAL, List.of()), config, fixture("1.12", "0.90", true));
        assertThat(V001HistoricalBridge.economics(unresolved).status()).isEqualTo("UNRESOLVED");
        assertThat(V001HistoricalBridge.economics(unresolved).gross()).isNull();
    }

    @Test
    void officialMappingRejectsWrongSeriesAndSeparatesExpirationFromDelivery() {
        String identity = "SPXW:" + DAY + ":PM";
        var series = MAPPER.createObjectNode().put("seriesId", identity).put("expiration", DAY.toString())
                .put("expirationType", "PM").put("status", "MATCHED_RETROSPECTIVE").put("archiveResponseSha256", "fixture");
        var value = MAPPER.createObjectNode().put("seriesId", identity).put("value", "6010")
                .put("valueSource", "OFFICIAL_CBOE_SPXW_SPX").put("availabilitySource", "MODELED_EXPIRATION_PLUS_1200S")
                .put("archiveResponseSha256", "fixture");
        var settlement = V001HistoricalBridge.official(DAY, series, value);
        assertThat(settlement.occurred()).isEqualTo(at("16:00"));
        assertThat(settlement.available()).isEqualTo(at("16:20"));
        value.put("seriesId", "SPX:" + DAY + ":AM");
        assertThatThrownBy(() -> V001HistoricalBridge.official(DAY, series, value))
                .isInstanceOf(IllegalArgumentException.class);
    }

    @ParameterizedTest
    @CsvSource({"false,0.20,EXIT_TARGET", "true,0.20,EXIT_TARGET", "false,2.35,EXIT_STOP", "false,0.90,EXIT_TIME"})
    void syntheticRadarsPathPricesEntersAndExitsThroughTheLedger(boolean calls, String exitMark,
                                                                 EntryEvaluation.Reason reason) {
        var run = adapter(NORMAL_CALENDAR, "1.12", exitMark, false).prepare(input(radars(calls), SettlementKind.OFFICIAL,
                List.of(official("16:05", "6010"))));
        run.advanceTo(at("16:30"));
        var result = run.result();
        assertThat(result.state()).isEqualTo(CLOSED);
        assertThat(result.outcome().reason()).isEqualTo(reason);
        assertThat(result.trace().stream().filter(tick -> tick.entry() != null)
                .map(tick -> tick.entry().primary())).contains(calls ? ENTER_CCS : ENTER_PCS);
        assertThat(result.orders()).hasSize(2);
        assertThat(result.orders().getFirst().pair().shortStrike()).isEqualByComparingTo(calls ? "6060" : "5940");
        assertThat(result.outcome().gross()).isEqualByComparingTo(
                bd("1.10").subtract(bd(exitMark).add(bd("0.02"))).movePointRight(2));
        assertThat(result.outcome().net()).isEqualByComparingTo(result.outcome().gross().subtract(bd("2.60")));
        assertThat(result.terminalUnresolved()).isFalse();
        assertThat(result.manifest().acceptedForHistoricalEvaluation()).isFalse();
        assertThat(result.manifest().sources().observations()).isEqualTo("synthetic RADARS observation fixture");
        assertThat(result.manifest().sources().listings()).isEqualTo(ListingKind.SIMULATED_FIVE_POINT);
        assertThat(result.manifest().sources().valuation()).startsWith("MODEL / injected synthetic fixture");
        assertThat(result.manifest().executionLabel()).isEqualTo("SIMULATED_ATOMIC / CONFIGURED");
        assertThat(result.manifest().sources().modeledBarArrivalRows()).isEqualTo(78);
        var report = result.trace().stream().flatMap(t -> t.orderEvents().stream())
                .map(V001Session.OrderEvent::report).filter(r -> r != null && r.orderId() == 1).findFirst().orElseThrow();
        assertThat(report.fills()).hasSize(2);
        assertThat(report.occurred()).isEqualTo(at("10:31:01"));
        assertThat(report.available()).isEqualTo(at("10:31:02"));
    }

    @Test
    void exactLimitFillsAndAdverseAdjustmentCanPreventASelectionFromExecuting() {
        var exact = adapter(NORMAL_CALENDAR, "1.02", "0.20", false).prepare(input(radars(false),
                SettlementKind.OFFICIAL, List.of(official("16:05", "6010"))));
        exact.advanceTo(at("10:32"));
        var match = exact.result().matches().getFirst();
        assertThat(match.result()).isEqualTo(HistoricalAtomicSimulator.Check.FILLED);
        assertThat(match.modeledNetCredit()).isEqualByComparingTo("1.00");

        var below = adapter(NORMAL_CALENDAR, "1.01", "1.01", false).prepare(input(radars(false),
                SettlementKind.OFFICIAL, List.of(official("16:05", "6010"))));
        below.advanceTo(at("16:30"));
        assertThat(below.result().state()).isEqualTo(DONE_NO_TRADE);
        assertThat(below.result().matches()).isNotEmpty().allMatch(m ->
                m.result() == HistoricalAtomicSimulator.Check.BELOW_LIMIT);
        assertThat(below.result().trace().stream().flatMap(t -> t.orderEvents().stream()))
                .anyMatch(e -> e.type() == V001Session.OrderEventType.CANCEL_REQUEST)
                .anyMatch(e -> e.report() != null && e.report().status() == Execution.Status.CANCELLED);
        assertThat(below.result().trace().stream().flatMap(t -> t.orderEvents().stream())
                .filter(e -> e.report() != null)).allMatch(e -> e.report().fills().isEmpty());
    }

    @Test
    void earlyCloseAndNoTradeUseDistinctCalendarAndMarketOutcomes() {
        var early = adapter(new Calendar("short", "synthetic early-close calendar", Map.of(DAY, Day.EARLY_CLOSE)),
                "1.12", "0.90", false).prepare(input(null, SettlementKind.OFFICIAL, List.of()));
        early.advanceTo(at("16:30"));
        assertThat(early.result().trace().getFirst().notes()).extracting(V001Session.Note::reason)
                .contains(NO_TRADE_EARLY_CLOSE);
        assertThat(early.result().orders()).isEmpty();
        assertThat(early.result().state()).isEqualTo(DONE_NO_TRADE);

        var flat = radars(false);
        for (var row : flat.path("market_data").path("spx").path("candles_5m")) {
            ObjectNode bar = (ObjectNode) row;
            bar.put("o", 6000).put("h", 6000).put("l", 6000).put("c", 6000);
        }
        var quiet = adapter(NORMAL_CALENDAR, "1.12", "0.90", false)
                .prepare(input(flat, SettlementKind.OFFICIAL, List.of()));
        quiet.advanceTo(at("16:30"));
        assertThat(quiet.result().orders()).isEmpty();
        assertThat(quiet.result().trace().stream().flatMap(t -> t.notes().stream()))
                .extracting(V001Session.Note::reason).contains(NO_TRADE_WINDOW_EXPIRED);
        assertThatThrownBy(() -> adapter(new Calendar("empty", "synthetic", Map.of()), "1.12", "0.90", false)
                .prepare(input(null, SettlementKind.OFFICIAL, List.of())))
                .isInstanceOf(IllegalArgumentException.class).hasMessageContaining("Calendar classification unavailable");
    }

    @Test
    void missingBarStaleVixAndMissingValuationsRemainVisible() {
        var gap = radars(false);
        ((com.fasterxml.jackson.databind.node.ArrayNode) gap.path("market_data").path("spx").path("candles_5m"))
                .remove(11);
        var missingBar = adapter(NORMAL_CALENDAR, "1.12", "0.90", false)
                .prepare(input(gap, SettlementKind.OFFICIAL, List.of()));
        missingBar.advanceTo(at("16:30"));
        assertThat(missingBar.result().orders()).isEmpty();
        assertThat(missingBar.result().coverageIssues()).contains(new CoverageIssue(Issue.MISSING_BAR, at("10:30")));
        assertThat(missingBar.result().trace().stream().flatMap(t -> t.notes().stream()))
                .extracting(V001Session.Note::reason).contains(NO_TRADE_DATA_GAP);

        var stale = radars(false);
        var points = (com.fasterxml.jackson.databind.node.ArrayNode) stale.path("market_data").path("other_indexes_history");
        while (t(points.get(points.size() - 1).path("time").asText()).isAfter(t("10:18"))) points.remove(points.size() - 1);
        var missingVix = adapter(NORMAL_CALENDAR, "1.12", "0.90", false)
                .prepare(input(stale, SettlementKind.OFFICIAL, List.of()));
        missingVix.advanceTo(at("16:30"));
        assertThat(missingVix.result().orders()).isEmpty();
        assertThat(missingVix.result().trace().stream().flatMap(t -> t.notes().stream()))
                .extracting(V001Session.Note::reason).contains(WAIT_VIX_STALE);

        var missingModel = adapter(NORMAL_CALENDAR, null, null, true)
                .prepare(input(radars(false), SettlementKind.OFFICIAL, List.of()));
        missingModel.advanceTo(at("16:30"));
        assertThat(missingModel.result().orders()).isEmpty();
        assertThat(missingModel.result().trace().stream().flatMap(t -> t.notes().stream()))
                .extracting(V001Session.Note::reason).contains(WAIT_NO_VALUATION);

        var missingFile = adapter(NORMAL_CALENDAR, "1.12", "0.90", false)
                .prepare(input(null, SettlementKind.OFFICIAL, List.of()));
        missingFile.advanceTo(at("16:30"));
        assertThat(missingFile.result().coverageIssues()).contains(new CoverageIssue(Issue.MISSING_RADARS, at("09:30")));
        assertThat(V001HistoricalInputs.missingSessions(NORMAL_CALENDAR, java.util.Set.of())).containsKey(DAY);
    }

    @Test
    void settlementBeforeFinalityIsAppliedOnlyAtTerminalTimeAndRunIsDeterministic() {
        DayInput input = input(radars(false), SettlementKind.OFFICIAL, List.of(official("16:00", "6010")));
        var adapter = adapter(NORMAL_CALENDAR, "1.12", "0.90", true);
        var whole = adapter.prepare(input);
        whole.advanceTo(at("16:30"));
        var incremental = adapter.prepare(input);
        incremental.advanceTo(at("15:51"));
        incremental.advanceTo(at("16:00"));
        assertThat(incremental.result().state()).isEqualTo(EXIT_PENDING);
        assertThat(incremental.result().outcome()).isNull();
        incremental.advanceTo(at("16:30"));
        assertThat(incremental.result()).isEqualTo(whole.result());
        assertThat(whole.result().outcome().reason()).isEqualTo(EXIT_TIME_SETTLED);
        assertThat(whole.result().outcome().terminalAt()).isEqualTo(at("16:00:02"));
        assertThat(whole.result().outcome().settlementAvailable()).isEqualTo(at("16:00"));
        assertThat(whole.result().orders()).extracting(Order::submitted).allMatch(at -> at.isBefore(at("16:00")));
    }

    @Test
    void absentConflictingAndProxySettlementsHaveSeparateOutcomes() {
        var adapter = adapter(NORMAL_CALENDAR, "1.12", "0.90", true);
        var absent = adapter.prepare(input(radars(false), SettlementKind.OFFICIAL, List.of()));
        absent.advanceTo(at("16:30"));
        assertThat(absent.result().terminalUnresolved()).isTrue();
        assertThat(absent.result().outcome()).isNull();
        assertThat(absent.result().coverageIssues()).contains(new CoverageIssue(Issue.MISSING_SETTLEMENT, at("16:00")));

        var conflict = adapter.prepare(input(radars(false), SettlementKind.OFFICIAL,
                List.of(official("16:00", "6010"), official("16:01", "5995"))));
        conflict.advanceTo(at("16:30"));
        assertThat(conflict.result().terminalUnresolved()).isTrue();
        assertThat(conflict.result().coverageIssues()).contains(
                new CoverageIssue(Issue.CONFLICTING_SETTLEMENT, at("16:00")));

        var proxy = adapter.prepare(input(radars(false), SettlementKind.FINAL_CLOSE_PROXY, List.of()));
        proxy.advanceTo(at("16:30"));
        assertThat(proxy.result().outcome().settlementSource()).isEqualTo(Execution.SettlementSource.MODELED_PROXY);
        assertThat(proxy.result().outcome().settlementAvailable()).isEqualTo(at("16:00:30"));
    }

    @Test
    void suppliedArrivalIsPreferredAndUnknownFeesCannotBecomeZero() {
        var base = input(radars(false), SettlementKind.OFFICIAL, List.of(official("16:00", "6010")));
        var rowEvidence = Map.of(11, new Arrival(at("10:31:30"), true, "synthetic delayed capture"));
        var delayed = new DayInput(DAY, base.radars(), base.observedSource(), LABELS, ELIGIBILITY, rowEvidence, Map.of(),
                List.of(), base.listingKind(), List.of(), base.listingEvidence(), base.settlementKind(), base.official());
        var prepared = adapter(NORMAL_CALENDAR, "1.12", "0.20", false).prepare(delayed);
        prepared.advanceTo(at("10:31"));
        assertThat(prepared.result().trace().getLast().entry().primary()).isEqualTo(WAIT_BAR_PENDING);
        assertThat(prepared.result().manifest().sources().recordedBarArrivalRows()).isEqualTo(1);
        assertThat(prepared.result().orders()).isEmpty();

        var config = HistoricalRunConfig.candidate(new HistoricalRunConfig.Fees(HistoricalRunConfig.FeeKind.UNKNOWN,
                null, "no synthetic fee evidence"), configuredModel());
        var unknown = new V001HistoricalAdapter(config, NORMAL_CALENDAR, fixture("1.12", "0.20", false)).prepare(base);
        unknown.advanceTo(at("16:30"));
        assertThat(unknown.result().outcome().gross()).isNotNull();
        assertThat(unknown.result().outcome().net()).isNull();
    }

    @Test
    void archivedStrikesAndVerifiedSeriesGateTheCandidateWithoutSyntheticFallback() {
        var base = input(radars(false), SettlementKind.OFFICIAL, List.of(official("16:00", "6010")));
        var archive = List.of(new Valuations.Listing(SERIES, OptionType.PUT, Set.of(bd("5930"), bd("5940")),
                        at("09:25")),
                new Valuations.Listing(SERIES, OptionType.CALL, Set.of(bd("6060"), bd("6070")), at("09:25")));
        var adapter = adapter(NORMAL_CALENDAR, "1.12", "0.20", false);
        var archived = new DayInput(DAY, base.radars(), base.observedSource(), LABELS, ELIGIBILITY, Map.of(), Map.of(),
                List.of(), ListingKind.ARCHIVED, archive, "synthetic archive listing fixture",
                base.settlementKind(), base.official());
        var run = adapter.prepare(archived);
        run.advanceTo(at("16:30"));
        assertThat(run.result().orders()).isNotEmpty();
        assertThat(run.result().manifest().sources().listings()).isEqualTo(ListingKind.ARCHIVED);
        assertThat(run.result().manifest().sources().radarsPayloadSha256()).hasSize(64);
        var entryMark = run.result().pricingEvidence().stream().filter(e -> e.nominal().equals(at("10:30")))
                .findFirst().orElseThrow();
        assertThat(entryMark.completed()).isEqualTo(at("10:31"));
        assertThat(entryMark.barAvailable()).isEqualTo(at("10:30:30"));
        assertThat(entryMark.vixAvailable()).isBetween(entryMark.vixObserved(), entryMark.completed());

        var noSeries = new DayInput(DAY, base.radars(), base.observedSource(), LABELS, null,
                Map.of(0, new Arrival(at("09:35:30"), true, "synthetic arrival")), Map.of(),
                List.of(), ListingKind.ARCHIVED, archive, archived.listingEvidence(), base.settlementKind(),
                base.official());
        var blocked = adapter.prepare(noSeries);
        blocked.advanceTo(at("16:30"));
        assertThat(blocked.result().coverageIssues()).extracting(CoverageIssue::issue)
                .containsExactly(Issue.SERIES_UNAVAILABLE);
        assertThat(blocked.result().manifest().sources().modeledBarArrivalRows()).isZero();
        assertThat(blocked.result().orders()).isEmpty();
        assertThat(blocked.result().terminalUnresolved()).isTrue();
    }

    @Test
    void productionCandidateCreatesModelMarksWithTheExistingResolvedPricer() {
        var model = configuredModel();
        var config = HistoricalRunConfig.candidate(fees(), model);
        var prepared = V001HistoricalInputs.prepare(NORMAL_CALENDAR,
                input(radars(false), SettlementKind.OFFICIAL, List.of()), config,
                (spot, vix, time, leg) -> BigDecimal.valueOf(
                        model.pricer().price(spot, leg.strike().doubleValue(), vix, time, leg.type())),
                model.provenance());
        var snapshot = prepared.history().snapshots().stream().filter(s -> s.observed().equals(at("10:30")))
                .findFirst().orElseThrow();
        var shortLeg = new Valuations.Leg(SERIES, OptionType.PUT, E1_PAIR.shortStrike());
        assertThat(snapshot.legValues().get(shortLeg).points()).isEqualByComparingTo(BigDecimal.valueOf(
                model.pricer().price(6001, 5940, 15.8, t("10:30"), OptionType.PUT)));
        assertThat(snapshot.pairValues()).isEmpty();
        assertThat(snapshot.completed()).isEqualTo(at("10:31"));
        assertThat(model.parameters().ivMultiplier()).isEqualTo(0.42);
        assertThat(model.parameters().putSkew()).isEqualTo(0.23);
    }

    @Test
    void startLabelsPreserveAnOpeningGapAndKeepTheCloseBoundaryOutOfStrategyHistory() {
        var raw = radars(false);
        var candles = (ArrayNode) raw.at("/market_data/spx/candles_5m");
        candles.remove(0);
        candles.insertObject(0).put("t", "16:00").put("o", 1).put("h", 1).put("l", 1).put("c", 1);
        var original = raw.deepCopy();
        var base = input(raw, SettlementKind.OFFICIAL, List.of());
        var arrival = new Arrival(at("09:45:15"), true, "synthetic original row receipt");
        var closeArrival = new Arrival(at("16:00:20"), true, "synthetic excluded row receipt");
        var source = new DayInput(DAY, raw, base.observedSource(), LABELS, ELIGIBILITY,
                Map.of(0, closeArrival, 2, arrival), Map.of(), List.of(), base.listingKind(), List.of(),
                base.listingEvidence(), base.settlementKind(), List.of());
        var config = HistoricalRunConfig.candidate(fees(), configuredModel());
        var prepared = V001HistoricalInputs.prepare(NORMAL_CALENDAR, source, config, fixture("1.12", "0.90", false),
                "synthetic mark provenance");

        assertThat(raw).isEqualTo(original);
        assertThat(source.radars()).isEqualTo(original);
        assertThat(prepared.provenance().radarsPayloadSha256())
                .isEqualTo(CanonicalJson.sha256(original));
        assertThat(prepared.provenance().excludedCloseRows()).singleElement()
                .extracting(Boundary::sourceRow).isEqualTo(0);
        assertThat(prepared.provenance().recordedBarArrivalRows()).isEqualTo(1);
        assertThat(prepared.provenance().modeledBarArrivalRows()).isEqualTo(76);
        var bars = prepared.history().bars();
        assertThat(bars).hasSize(77);
        assertThat(bars.getFirst().end()).isEqualTo(at("09:40"));
        assertThat(bars.getFirst().available()).isEqualTo(at("09:40:30"));
        assertThat(bars.get(1).available()).isEqualTo(arrival.available());
        assertThat(bars.getLast().end()).isEqualTo(at("16:00"));
        assertThat(bars.getLast().available()).isEqualTo(at("16:00:30"));

        var causal = new SessionInputs.Bars(prepared.day(), SessionInputs.Timing.R4.barGrace());
        causal.advance(t("09:40"), at("09:40:29"), bars);
        assertThat(causal.checks().getLast().status()).isEqualTo(SessionInputs.BarStatus.PENDING);
        causal.advance(t("09:40"), at("09:40:30"), bars);
        assertThat(causal.checks().getLast().status()).isEqualTo(SessionInputs.BarStatus.VALID);

        var session = adapter(NORMAL_CALENDAR, "1.12", "0.90", false).prepare(source);
        session.advanceTo(at("10:31"));
        assertThat(session.result().manifest().pivotIndexBasis()).isEqualTo("ONE_BASED_EXPECTED_SESSION_SLOT");
        assertThat(session.result().orders()).singleElement().satisfies(order -> {
            assertThat(order.pair()).isEqualTo(E1_PAIR);
            assertThat(order.submitted()).isEqualTo(at("10:31"));
            assertThat(order.validUntil()).isEqualTo(at("10:36"));
        });
        assertThat(session.result().coverageIssues()).contains(new CoverageIssue(Issue.MISSING_BAR, at("09:35")));
        var tick = session.result().trace().stream().filter(grid -> at("10:30").equals(grid.nominal()))
                .findFirst().orElseThrow();
        assertThat(tick.initPath()).isEqualTo(V001Session.InitPath.BAR2_FALLBACK);
        assertThat(tick.f()).isEqualTo(2);
        assertThat(tick.bar1Status()).isEqualTo(SessionInputs.BarStatus.MISSING);
        assertThat(tick.bar2Status()).isEqualTo(SessionInputs.BarStatus.VALID);
        assertThat(tick.entry().ruler().spotBar()).isEqualTo(at("09:40"));
        assertThat(session.result().trace().stream().flatMap(t -> t.notes().stream()))
                .anyMatch(note -> note.reason() == OPENING_BAR_MISSING);
    }

    private static V001HistoricalAdapter adapter(Calendar calendar, String entry, String exit, boolean missAtCutoff) {
        return new V001HistoricalAdapter(HistoricalRunConfig.candidate(fees(), configuredModel()), calendar,
                fixture(entry, exit, missAtCutoff));
    }

    private static LegModel fixture(String entry, String exit, boolean missAtCutoff) {
        return (spot, vix, time, leg) -> {
            boolean opening = !time.isAfter(t("10:30"));
            if (missAtCutoff && !time.isBefore(t("15:45"))) return null;
            String spread = opening ? entry : exit;
            if (spread == null) return null;
            boolean expensive = leg.type() == OptionType.PUT ? leg.strike().compareTo(bd("5940")) >= 0
                    : leg.strike().compareTo(bd("6060")) <= 0;
            return expensive ? bd("2.00").add(bd(spread)) : bd("2.00");
        };
    }

    private static HistoricalRunConfig.Model configuredModel() {
        return HistoricalRunConfig.Model.from(new SpreadPricers(pricingPath(), MAPPER).create(null),
                "config/pricing-models.json at reviewed checkpoint; unchanged parameters");
    }

    private static Path pricingPath() {
        Path path = Path.of("config", "pricing-models.json");
        if (!java.nio.file.Files.exists(path)) path = Path.of("..").resolve(path);
        return path;
    }

    private static HistoricalRunConfig.Fees fees() {
        return new HistoricalRunConfig.Fees(HistoricalRunConfig.FeeKind.CONFIGURED, bd("0.65"), "synthetic fees only");
    }

    private static Official official(String available, String price) {
        return new Official(SERIES, bd(price), at("16:00"), at(available), "synthetic official-value fixture");
    }

    private static DayInput input(ObjectNode raw, SettlementKind settlement, List<Official> official) {
        return new DayInput(DAY, raw, "synthetic RADARS observation fixture", LABELS, ELIGIBILITY, Map.of(),
                Map.of(), List.of(), ListingKind.SIMULATED_FIVE_POINT, List.of(), "synthetic five-point listing policy",
                settlement, official);
    }

    private static ObjectNode radars(boolean calls) {
        var fixture = new ExampleFixture();
        var root = MAPPER.createObjectNode();
        var market = root.putObject("market_data");
        var bars = market.putObject("spx").putArray("candles_5m");
        for (int index = 1; index <= 78; index++) {
            var bar = index <= fixture.bars.size()
                    ? (SessionInputs.Delivery) fixture.bars.get(index - 1) : bar(index, 6001, 6003, 5998, 6001, 30);
            var label = bar.end().atZone(SessionInputs.EXCHANGE).toLocalTime().minusMinutes(5);
            bars.addObject().put("t", label.toString()).put("o", mirror(calls, bar.open()))
                    .put("h", mirror(calls, calls ? bar.low() : bar.high()))
                    .put("l", mirror(calls, calls ? bar.high() : bar.low())).put("c", mirror(calls, bar.close()));
        }
        var vix = market.putArray("other_indexes_history");
        for (var point : fixture.vix) {
            String label = point.observed().atZone(SessionInputs.EXCHANGE).toLocalTime().toString();
            vix.addObject().put("time", label).put("vix", point.value());
        }
        return root;
    }

    private static double mirror(boolean calls, double price) { return calls ? 12_000 - price : price; }
}
