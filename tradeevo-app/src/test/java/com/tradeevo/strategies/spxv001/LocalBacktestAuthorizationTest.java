package com.tradeevo.strategies.spxv001;

import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Instant;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.tradeevo.core.engine.EngineVersion;
import com.tradeevo.research.LocalBacktestAuthorization;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

import static com.tradeevo.strategies.spxv001.V001HistoricalRunner.Scope.*;
import static org.assertj.core.api.Assertions.*;

class LocalBacktestAuthorizationTest {
    private static final ObjectMapper JSON = new ObjectMapper();
    private static final Instant NOW = Instant.parse("2026-12-16T14:00:00Z");
    private static final String RUNNER = "a".repeat(40);
    private static final V001HistoricalRunner.Binding RUN = new V001HistoricalRunner.Binding(
            V001HistoricalRunner.FROZEN_STRATEGY_REVISION, RUNNER, "contract",
            "amendment", "population", "config", "test-run", "test-output",
            EXPLORATORY_HISTORICAL_MODEL_EVALUATION, "OD-H05", "od-h05", "quality");

    private static ObjectNode release(V001HistoricalRunner.Binding binding) {
        return JSON.createObjectNode().put("status", "HISTORICAL_RELEASE")
                .put("authorizationMode", V001HistoricalRunner.AUTHORIZATION_MODE)
                .put("runId", binding.runId()).put("evaluationScope", binding.evaluationScope().name())
                .put("ownerDecision", binding.ownerDecision());
    }

    private static ObjectNode approval(V001HistoricalRunner.Binding binding) {
        var record = JSON.createObjectNode().put("format", LocalBacktestAuthorization.FORMAT)
                .put("decision", "OWNER_APPROVED").put("approvalSource", "synthetic Owner conversation")
                .put("approvedAt", NOW.minusSeconds(86400).toString());
        record.set("binding", JSON.valueToTree(binding));
        return record;
    }

    @Test
    void acceptsExactLocalApprovalWithoutAnExpiryOrSignature() throws Exception {
        V001HistoricalRunner.verifyLocalAuthorization(RUN, release(RUN), JSON.writeValueAsBytes(approval(RUN)), NOW);
        assertThat(V001HistoricalRunner.requirePackagedRevision(new EngineVersion("fixture", RUNNER, false)))
                .isEqualTo(RUNNER);
    }

    @Test
    void absentOrMalformedApprovalCannotReachArchiveLoading(@TempDir Path dir) throws Exception {
        var release = dir.resolve("release.json");
        var approval = dir.resolve("authorization.json");
        var nonexistentBundle = dir.resolve("no-evidence");
        String[] command = {"HISTORICAL", release.toString(), approval.toString(), nonexistentBundle.toString(), dir.toString()};
        assertThatThrownBy(() -> V001HistoricalBridge.main(command)).hasMessageContaining("local Owner record required");
        Files.writeString(approval, "not JSON");
        assertThatThrownBy(() -> V001HistoricalRunner.verifyLocalAuthorization(
                RUN, release(RUN), Files.readAllBytes(approval), NOW)).hasMessageContaining("invalid local JSON");
        assertThat(dir.resolve("test-run")).doesNotExist();
    }

    @ParameterizedTest
    @ValueSource(strings = {"configurationDigest", "frozenStrategyRevision", "runnerRevision", "runId",
                            "outputDirectory", "contractDigest", "exploratoryAmendmentDigest",
                            "vixEvidenceDigest", "populationDigest"})
    void rejectsMismatchedBindings(String field) throws Exception {
        var record = approval(RUN);
        ((ObjectNode) record.required("binding")).put(field, "wrong");
        assertThatThrownBy(() -> V001HistoricalRunner.verifyLocalAuthorization(
                RUN, release(RUN), JSON.writeValueAsBytes(record), NOW)).hasMessageContaining("does not match");
    }

    @Test
    void rejectsBothCrossScopeDirections() throws Exception {
        var qualified = new V001HistoricalRunner.Binding(RUN.frozenStrategyRevision(), RUNNER, RUN.contractDigest(),
                RUN.amendmentDigest(), RUN.populationDigest(), RUN.configurationDigest(), RUN.runId(), RUN.outputDirectory(),
                QUALIFIED_HISTORICAL_EVALUATION, "OD-H03", null, "capture");
        assertThatThrownBy(() -> V001HistoricalRunner.verifyLocalAuthorization(
                RUN, release(RUN), JSON.writeValueAsBytes(approval(qualified)), NOW)).hasMessageContaining("does not match");
        assertThatThrownBy(() -> V001HistoricalRunner.verifyLocalAuthorization(
                qualified, release(qualified), JSON.writeValueAsBytes(approval(RUN)), NOW)).hasMessageContaining("does not match");
    }

    @Test
    void rejectsPreparationOnlyLegacyModeAndInvalidApprovalMetadata() throws Exception {
        var record = approval(RUN);
        var config = release(RUN).put("status", "PREPARATION_ONLY");
        assertThatThrownBy(() -> V001HistoricalRunner.verifyLocalAuthorization(
                RUN, config, JSON.writeValueAsBytes(record), NOW)).hasMessageContaining("not authorized");
        config.put("status", "HISTORICAL_RELEASE").remove("authorizationMode");
        assertThatThrownBy(() -> V001HistoricalRunner.verifyLocalAuthorization(
                RUN, config, JSON.writeValueAsBytes(record), NOW)).hasMessageContaining("not authorized");
        record.put("approvalSource", "");
        assertThatThrownBy(() -> V001HistoricalRunner.verifyLocalAuthorization(
                RUN, release(RUN), JSON.writeValueAsBytes(record), NOW)).hasMessageContaining("explicit Owner approval");
        record.put("approvalSource", "synthetic").put("approvedAt", NOW.plusSeconds(1).toString());
        assertThatThrownBy(() -> V001HistoricalRunner.verifyLocalAuthorization(
                RUN, release(RUN), JSON.writeValueAsBytes(record), NOW)).hasMessageContaining("in the future");
    }

    @Test
    void rejectsDirtyOrUnpinnedRunnerBuilds() {
        assertThatThrownBy(() -> V001HistoricalRunner.requirePackagedRevision(new EngineVersion("fixture", RUNNER, true)))
                .hasMessageContaining("exact packaged runner revision required");
        assertThatThrownBy(() -> V001HistoricalRunner.requirePackagedRevision(new EngineVersion("fixture", "unknown", false)))
                .hasMessageContaining("exact packaged runner revision required");
    }
}
