package com.tradeevo.strategies.spxv001;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.security.GeneralSecurityException;
import java.security.KeyFactory;
import java.security.MessageDigest;
import java.security.PublicKey;
import java.security.Signature;
import java.security.spec.X509EncodedKeySpec;
import java.time.Instant;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.Base64;
import java.util.HexFormat;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.function.Function;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.SerializationFeature;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.tradeevo.strategies.spxv001.SessionInputs.CalendarDay;
import com.tradeevo.strategies.spxv001.SessionInputs.Day;
import com.tradeevo.strategies.spxv001.V001HistoricalInputs.Calendar;
import com.tradeevo.strategies.spxv001.V001HistoricalInputs.DayInput;
import com.tradeevo.strategies.spxv001.V001HistoricalInputs.Eligibility;
import com.tradeevo.strategies.spxv001.V001HistoricalInputs.Official;
import com.tradeevo.strategies.spxv001.Valuations.Series;

import static com.tradeevo.strategies.spxv001.SessionInputs.*;
import static com.tradeevo.strategies.spxv001.V001HistoricalBridge.*;

/** The signed historical release and the in-memory synthetic path share the session and reporting driver. */
final class V001HistoricalRunner {
    static final String MODEL_ELIGIBILITY_DIGEST = "8e7acd2dee1047f2ce0dffeb7fc3c49e1a7975ed5c5e7b69497cfd5483a861ce";
    private static final String IMPLEMENTATION = "d02c1c409e7c75b14af2df212c215211178447ba";
    private static final String GOVERNANCE = "0d12d392a9511aed92b5bece5e104badf6e129f9";
    private static final String SCHEMA = "v001-r5-first-evaluation-1";
    static final String OD_H05_AMENDMENT_DIGEST = "50ad6d4873b43244e94360ca449576ae0b115a6115e8a0d376c538e8b49fdf23";
    private static final String CONTRACT_DIGEST = "59e068a04668d400d3ba267cbda7e8326c5a90bf52fec00ba112b6bd1a6186fe";
    private static final String BASE_AMENDMENT_DIGEST = "6a81c1d6a3b4afdfa7a57b0383b85b4f6af89664b7274db68a62ac89f0c6091e";
    private static final String RELEASE_RESOURCE = "v001-r5-owner-release-trust.json";
    private static final ObjectMapper JSON = new ObjectMapper().findAndRegisterModules()
            .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);
    private static final V001HistoricalInputs.Labels CAPTURE_LABELS = new V001HistoricalInputs.Labels(
            V001HistoricalInputs.BarLabel.INTERVAL_START_ET, V001HistoricalInputs.PointLabel.CAPTURE_MINUTE_PROXY_ET,
            V001HistoricalInputs.Vintage.ARCHIVED_VINTAGE_UNKNOWN, V001HistoricalInputs.Vintage.ARCHIVED_VINTAGE_UNKNOWN,
            "OD-H03 qualified capture proxy / minute end +30s / actual provider clock unknown");
    private static final V001HistoricalInputs.Labels EXPLORATORY_LABELS = new V001HistoricalInputs.Labels(
            V001HistoricalInputs.BarLabel.INTERVAL_START_ET, V001HistoricalInputs.PointLabel.UNVERIFIED_RADARS_LABEL,
            V001HistoricalInputs.Vintage.ARCHIVED_VINTAGE_UNKNOWN, V001HistoricalInputs.Vintage.ARCHIVED_VINTAGE_UNKNOWN,
            "OD-H05 / assumed availability / provider observation, availability and archive vintage unknown");

    enum Scope {
        QUALIFIED_HISTORICAL_EVALUATION("OD-H03", CAPTURE_LABELS),
        EXPLORATORY_HISTORICAL_MODEL_EVALUATION("OD-H05", EXPLORATORY_LABELS);

        private final String decision;
        private final V001HistoricalInputs.Labels labels;

        Scope(String decision, V001HistoricalInputs.Labels labels) {
            this.decision = decision;
            this.labels = labels;
        }
    }

    enum VixClockQualification { EVIDENCE_QUALIFIED_CAPTURE_PROXY, NOT_EVIDENCE_QUALIFIED }
    enum VixAvailability { CAPTURE_MODELED_OR_RECORDED, ASSUMED_EXPLORATORY }
    enum TimingBias { NOT_ASSESSED, NOT_EXCLUDED }
    enum EvidenceStatus { UNKNOWN }

    record EvaluationContext(Scope evaluationScope, String ownerDecision, VixClockQualification vixClockQualification,
                             V001HistoricalInputs.PointLabel vixObservationProxy, VixAvailability vixAvailability,
                             Long vixAssumedDelaySeconds, TimingBias potentialHistoricalLookAheadBias,
                             EvidenceStatus actualObservationTime, EvidenceStatus actualAvailabilityTime,
                             EvidenceStatus archiveVintage) {
        static EvaluationContext forScope(Scope scope) {
            return switch (scope) {
                case QUALIFIED_HISTORICAL_EVALUATION -> new EvaluationContext(scope, scope.decision,
                        VixClockQualification.EVIDENCE_QUALIFIED_CAPTURE_PROXY, scope.labels.vix(),
                        VixAvailability.CAPTURE_MODELED_OR_RECORDED, null, TimingBias.NOT_ASSESSED,
                        null, null, EvidenceStatus.UNKNOWN);
                case EXPLORATORY_HISTORICAL_MODEL_EVALUATION -> new EvaluationContext(scope, scope.decision,
                        VixClockQualification.NOT_EVIDENCE_QUALIFIED, scope.labels.vix(),
                        VixAvailability.ASSUMED_EXPLORATORY, V001HistoricalInputs.EXPLORATORY_DELAY_SECONDS,
                        TimingBias.NOT_EXCLUDED, EvidenceStatus.UNKNOWN, EvidenceStatus.UNKNOWN, EvidenceStatus.UNKNOWN);
            };
        }
    }

    record Binding(String frozenStrategyRevision, String runnerRevision, String contractDigest,
                   String amendmentDigest, String populationDigest, String configurationDigest,
                   String runId, String outputDirectory, Scope evaluationScope, String ownerDecision,
                   String exploratoryAmendmentDigest, String vixEvidenceDigest) {}
    record VixQualityFlag(int sourceOrdinal, ExploratoryVixQuality.Flag classification, String disposition) {}
    record SessionReport(LocalDate date, String disposition, Object marketEvidence,
                         Object strategyBehavior, Object modelEconomics, String reason) {}
    record RunReport(String schema, String mode, String runId, Object binding, EvaluationContext evaluation,
                     boolean completeAccounting, List<SessionReport> sessions) {
        RunReport { sessions = List.copyOf(sessions); }
    }

    private V001HistoricalRunner() {}

    static void historical(String[] args) throws IOException {
        // This trust anchor is provisioned only in a separately reviewed release artifact, never from CLI/config.
        JsonNode trust;
        try (var resource = V001HistoricalRunner.class.getResourceAsStream(RELEASE_RESOURCE)) {
            if (resource == null || args.length != 6) {
                throw new IllegalStateException("Historical strategy execution is not authorized");
            }
            trust = JSON.readTree(resource);
        }

        Path releaseConfig = Path.of(args[1]);
        byte[] configBytes = Files.readAllBytes(releaseConfig);
        var config = JSON.readTree(configBytes);
        if (!"HISTORICAL_RELEASE".equals(config.path("status").asText())) {
            throw new IllegalStateException("Historical strategy execution is not authorized");
        }
        var scope = Scope.valueOf(config.required("evaluationScope").asText());
        var output = Path.of(args[5]).toRealPath();
        String runId = config.required("runId").asText();
        var binding = new Binding(trust.required("frozenStrategyRevision").asText(),
                trust.required("runnerRevision").asText(), config.required("contractDigest").asText(),
                config.required("amendmentDigest").asText(), POPULATION_SHA, sha(configBytes), runId, output.toString(),
                scope, config.required("ownerDecision").asText(), config.path("exploratoryAmendmentDigest").asText(null),
                config.required("vixEvidenceDigest").asText());
        try {
            var key = KeyFactory.getInstance("Ed25519").generatePublic(new X509EncodedKeySpec(
                    Base64.getDecoder().decode(trust.required("publicKey").asText())));
            verifyGrant(key, binding, config, Files.readAllBytes(Path.of(args[2])),
                    Files.readAllBytes(Path.of(args[3])), Instant.now());
        } catch (GeneralSecurityException ex) {
            throw new IllegalStateException("Historical strategy execution is not authorized", ex);
        }
        validateReleaseConfig(config, binding);
        Path bundle = Path.of(args[4]);
        verifyAmendment(bundle, binding);
        var population = JSON.readTree(readPinnedText(bundle.resolve("population-and-pm-series.json"), POPULATION_SHA));
        var dates = population.required("dates");
        JsonNode capture = null;
        ExploratoryVixQuality exploratory = null;
        switch (scope) {
            case QUALIFIED_HISTORICAL_EVALUATION -> {
                capture = readPinned(bundle.resolve("qualified-vix-rows.json"), binding.vixEvidenceDigest());
                requireQualifiedVix(capture);
            }
            case EXPLORATORY_HISTORICAL_MODEL_EVALUATION -> exploratory = ExploratoryVixQuality.readApproved(
                    bundle.resolve(ExploratoryVixQuality.FILE), binding.vixEvidenceDigest(), dates);
        }
        var modeled = JSON.readTree(readPinnedText(bundle.resolve("modeled-pm-eligibility.json"), MODEL_ELIGIBILITY_DIGEST));
        var settlements = readPinned(bundle.resolve("official-pm-settlement-mapping-r5.json"), SETTLEMENT_SHA);
        if (!settlements.required("extractSha256").equals(population.required("officialExtractSha256"))) {
            throw new IllegalArgumentException("Settlement extract does not match population");
        }
        var settings = V001HistoricalBridge.approvedSettings(bundle.resolve("pricing-models.json"));
        var calendarDays = new TreeMap<LocalDate, Day>();
        var sessions = new TreeMap<LocalDate, DayInput>();
        var archive = Path.of(config.required("archiveDirectory").asText());
        if (!Files.isDirectory(archive)) throw new IllegalArgumentException("RADARS archive unavailable");
        for (var day = START; !day.isAfter(END); day = day.plusDays(1)) {
            String label = day.toString();
            var entry = dates.required(label);
            Day classification = switch (entry.required("calendar").asText()) {
                case "NORMAL" -> Day.NORMAL;
                case "CLOSED_WEEKEND", "CLOSED_HOLIDAY" -> Day.CLOSED;
                default -> throw new IllegalArgumentException("Unexpected calendar classification: " + label);
            };
            calendarDays.put(day, classification);
            if (classification == Day.CLOSED) continue;
            var rule = modeled.required(label);
            var retrospective = population.required("series").required(label);
            var official = V001HistoricalBridge.official(day, retrospective, settlements.required("dates").required(label));
            var eligibility = eligibility(day, rule);
            if (eligibility != null && !eligibility.series().equals(official.series())) {
                throw new IllegalArgumentException("Modeled and retrospective series differ on " + label);
            }
            var file = archive.resolve(label + ".json");
            var digest = entry.required("archiveSha256");
            if (digest.isNull()) {
                if (Files.exists(file)) throw new IllegalArgumentException("Archive census changed on " + label);
                continue;
            }
            var payload = readPinned(file, digest.asText());
            String source = "RADARS SHA-256 " + digest.asText();
            var input = switch (scope) {
                case QUALIFIED_HISTORICAL_EVALUATION -> {
                    var qualified = capture.required("dates").required(label);
                    if (!digest.equals(qualified.required("sourceSha256"))) {
                        throw new IllegalArgumentException("VIX row evidence does not refer to this archive revision");
                    }
                    yield input(day, payload, source, eligibility, official, captureRows(qualified.required("rows")));
                }
                case EXPLORATORY_HISTORICAL_MODEL_EVALUATION ->
                        exploratoryInput(day, payload, source, eligibility, official, exploratory.rows(day, payload));
            };
            sessions.put(day, input);
        }
        if (calendarDays.size() != 238 || dates.size() != 238 || modeled.size() != 165
                || sessions.size() != 148 || calendarDays.values().stream().filter(d -> d == Day.NORMAL).count() != 165) {
            throw new IllegalArgumentException("Pinned census reconciliation failed");
        }
        var calendar = new Calendar("Cboe 2026 RTH WF-242411", POPULATION_SHA, calendarDays);
        var adapter = new V001HistoricalAdapter(settings, calendar);
        drive("HISTORICAL", scope, binding, calendar, sessions, adapter::prepare, output, runId);
    }

    static void verifyGrant(PublicKey trust, Binding binding, JsonNode config, byte[] grantBytes, byte[] signature,
                            Instant now) throws IOException, GeneralSecurityException {
        if (trust == null || !"HISTORICAL_RELEASE".equals(config.path("status").asText())
                || !config.path("runId").asText().equals(binding.runId())
                || !binding.evaluationScope().name().equals(config.path("evaluationScope").asText())
                || !binding.evaluationScope().decision.equals(binding.ownerDecision())
                || !binding.ownerDecision().equals(config.path("ownerDecision").asText())) {
            throw new IllegalStateException("Historical strategy execution is not authorized");
        }
        var verifier = Signature.getInstance("Ed25519");
        verifier.initVerify(trust);
        verifier.update(grantBytes);
        if (!verifier.verify(signature)) throw new IllegalStateException("Invalid Owner authorization signature");
        var grant = JSON.readTree(grantBytes);
        if (!"OWNER_AUTHORIZED_HISTORICAL".equals(grant.path("scope").asText())
                || !JSON.valueToTree(binding).equals(grant.required("binding"))
                || now.isBefore(Instant.parse(grant.required("notBefore").asText()))
                || !now.isBefore(Instant.parse(grant.required("expiresAt").asText()))) {
            throw new IllegalStateException("Owner authorization does not match this historical run");
        }
    }

    static void validateReleaseConfig(JsonNode config, Binding binding) {
        if (!V001Session.SOURCE_COMMIT.equals(config.required("designCommit").asText())
                || !IMPLEMENTATION.equals(config.required("implementationCommit").asText())
                || !GOVERNANCE.equals(config.required("governanceCommit").asText())
                || !SCHEMA.equals(config.required("reportingSchema").asText())
                || !binding.runnerRevision().equals(config.required("runnerRevision").asText())
                || !binding.frozenStrategyRevision().equals(config.required("frozenStrategyRevision").asText())
                || !POPULATION_SHA.equals(config.required("populationDigest").asText())
                || !CONTRACT_DIGEST.equals(binding.contractDigest())
                || !BASE_AMENDMENT_DIGEST.equals(binding.amendmentDigest())
                || !MODEL_ELIGIBILITY_DIGEST.equals(config.required("eligibilityDigest").asText())
                || !SETTLEMENT_SHA.equals(config.required("settlementDigest").asText())) {
            throw new IllegalArgumentException("Historical release revision or source pin mismatch");
        }
        if (binding.evaluationScope() == Scope.EXPLORATORY_HISTORICAL_MODEL_EVALUATION) {
            if (!OD_H05_AMENDMENT_DIGEST.equals(binding.exploratoryAmendmentDigest())
                    || !ExploratoryVixQuality.APPROVED_SHA256.equals(binding.vixEvidenceDigest())) {
                throw new IllegalArgumentException("OD-H05 amendment or approved quality sidecar pin mismatch");
            }
        } else if (binding.exploratoryAmendmentDigest() != null
                || ExploratoryVixQuality.APPROVED_SHA256.equals(binding.vixEvidenceDigest())) {
            throw new IllegalArgumentException("Qualified release cannot bind OD-H05 artifacts");
        }
    }

    private static void verifyAmendment(Path bundle, Binding binding) throws IOException {
        readPinnedText(bundle.resolve("accepted-historical-contract.md"), binding.contractDigest());
        readPinnedText(bundle.resolve("historical-contract-amendment.md"), binding.amendmentDigest());
        if (binding.evaluationScope() == Scope.EXPLORATORY_HISTORICAL_MODEL_EVALUATION) {
            readPinnedText(bundle.resolve("accepted-od-h05-amendment.md"), binding.exploratoryAmendmentDigest());
        }
    }

    static void requireQualifiedVix(JsonNode evidence) {
        if (!"CAPTURE_MINUTE_QUALIFIED".equals(evidence.required("status").asText())
                || evidence.required("evidenceReference").asText().isBlank()
                || Scope.EXPLORATORY_HISTORICAL_MODEL_EVALUATION.name().equals(evidence.path("scope").asText())) {
            throw new IllegalArgumentException("OD-H03 capture-clock evidence is not qualified");
        }
    }

    private static Set<Integer> captureRows(JsonNode rows) {
        if (!rows.isArray()) throw new IllegalArgumentException("VIX row evidence must be an array");
        var result = new LinkedHashSet<Integer>();
        for (JsonNode row : rows) {
            if (!row.isIntegralNumber() || !row.canConvertToInt() || row.intValue() < 0 || !result.add(row.intValue())) {
                throw new IllegalArgumentException("Invalid or duplicate VIX evidence ordinal");
            }
        }
        return Set.copyOf(result);
    }

    static Eligibility eligibility(LocalDate date, JsonNode evidence) {
        String identity = "SPXW:" + date + ":PM";
        if (!identity.equals(evidence.required("seriesId").asText())
                || !date.toString().equals(evidence.required("expiration").asText())
                || !"PM".equals(evidence.required("expirationType").asText())
                || !"RULE_BASED_MODELED".equals(evidence.required("status").asText())
                || !EXCHANGE.getId().equals(evidence.required("zone").asText())
                || !(date + "T09:30:00").equals(evidence.required("modeledAvailableAt").asText())) {
            throw new IllegalArgumentException("Invalid modeled PM series on " + date);
        }
        if (!"MATCHED".equals(evidence.required("retrospectiveReconciliation").asText())) return null;
        return new Eligibility(new Series(identity, date), new CalendarDay(date, Day.NORMAL).at(OPEN),
                "OD-H04 / RULE_BASED_MODELED / " + evidence.required("rule").asText() + " / " + MODEL_ELIGIBILITY_DIGEST);
    }

    static DayInput input(LocalDate date, JsonNode payload, String source, Eligibility eligibility,
                          Official official, Set<Integer> qualifiedRows) {
        return new DayInput(date, payload, source, CAPTURE_LABELS, eligibility, Map.of(), Map.of(), List.of(),
                V001HistoricalInputs.ListingKind.SIMULATED_FIVE_POINT, List.of(), "HC03 synthetic strikes",
                V001HistoricalInputs.SettlementKind.OFFICIAL, official == null ? List.of() : List.of(official), qualifiedRows);
    }

    static DayInput exploratoryInput(LocalDate date, JsonNode payload, String source, Eligibility eligibility,
                                     Official official, Map<Integer, ExploratoryVixQuality.Flag> flags) {
        return new DayInput(date, payload, source, EXPLORATORY_LABELS, eligibility, Map.of(), Map.of(), List.of(),
                V001HistoricalInputs.ListingKind.SIMULATED_FIVE_POINT, List.of(), "HC03 synthetic strikes",
                V001HistoricalInputs.SettlementKind.OFFICIAL, official == null ? List.of() : List.of(official),
                Set.of(), flags);
    }

    static RunReport synthetic(Calendar calendar, Map<LocalDate, DayInput> inputs, HistoricalRunConfig config,
                               V001HistoricalInputs.LegModel fixture, Path output, String id) throws IOException {
        return synthetic(Scope.QUALIFIED_HISTORICAL_EVALUATION, calendar, inputs, config, fixture, output, id);
    }

    static RunReport synthetic(Scope scope, Calendar calendar, Map<LocalDate, DayInput> inputs, HistoricalRunConfig config,
                               V001HistoricalInputs.LegModel fixture, Path output, String id) throws IOException {
        for (var date : calendar.sessions().keySet()) {
            if (!date.isBefore(START) && !date.isAfter(END)) {
                throw new IllegalArgumentException("Synthetic fixtures must be outside the historical population");
            }
        }
        var adapter = new V001HistoricalAdapter(config, calendar, fixture);
        return drive("SYNTHETIC", scope, null, calendar, inputs, adapter::prepare, output.toRealPath(), id);
    }

    private static RunReport drive(String mode, Scope scope, Binding binding, Calendar calendar, Map<LocalDate, DayInput> inputs,
                                  Function<DayInput, V001HistoricalAdapter.Run> prepare, Path output, String id)
            throws IOException {
        if (!id.matches("[A-Za-z0-9][A-Za-z0-9_-]{0,79}") || !Files.isDirectory(output)
                || !calendar.sessions().keySet().containsAll(inputs.keySet())
                || inputs.values().stream().anyMatch(input -> input.labels().vix() != scope.labels.vix())) {
            throw new IllegalArgumentException("Invalid run identity, output directory, census or VIX scope");
        }
        // Reserve the exact authorized destination before any evaluator or pricer runs. Never overwrite a run.
        var directory = Files.createDirectory(output.resolve(id));
        var sessions = new ArrayList<SessionReport>();
        var context = EvaluationContext.forScope(scope);
        boolean complete = true;
        for (var item : new TreeMap<>(calendar.sessions()).entrySet()) {
            var date = item.getKey();
            var input = inputs.get(date);
            if (item.getValue() != Day.NORMAL) {
                sessions.add(new SessionReport(date, "EXCLUDED_BY_CALENDAR", item.getValue(), null, null, null));
            } else if (input == null || input.radars() == null || input.eligibility() == null) {
                sessions.add(new SessionReport(date, "UNAVAILABLE_UNATTEMPTED", null, null, null,
                        input == null || input.radars() == null ? "ABSENT_FILE" : "SERIES_UNRESOLVED"));
                complete = false;
            } else {
                if (!date.equals(input.date())) throw new IllegalArgumentException("Input date does not match census");
                try {
                    var run = prepare.apply(input);
                    run.advanceTo(calendar.forDate(date).at(CLOSE).plusSeconds(1200));
                    var result = run.result();
                    var economics = V001HistoricalBridge.economics(result);
                    var evidence = new LinkedHashMap<String, Object>();
                    evidence.put("manifest", result.manifest());
                    evidence.put("coverage", result.coverageIssues());
                    evidence.put("evaluation", context);
                    if (scope == Scope.EXPLORATORY_HISTORICAL_MODEL_EVALUATION) {
                        var flags = input.exploratoryVixFlags();
                        evidence.put("vixInputCoverage", ExploratoryVixQuality.coverage(input.radars(), flags));
                        evidence.put("vixQualityFlags", flags.entrySet().stream().sorted(Map.Entry.comparingByKey())
                                .map(row -> new VixQualityFlag(row.getKey(), row.getValue(), row.getValue().disposition())).toList());
                    } else {
                        evidence.put("qualifiedVixRows", input.qualifiedCaptureRows().stream().sorted().toList());
                    }
                    var behavior = Map.of("status", result.state(), "trace", result.trace(), "orders", result.orders());
                    var outputs = new LinkedHashMap<String, Object>();
                    outputs.put("totals", economics);
                    outputs.put("marks", result.pricingEvidence());
                    outputs.put("simulatedMatches", result.matches());
                    var closure = result.outcome();
                    ObjectNode accounting = closure == null ? null : JSON.valueToTree(closure);
                    if (accounting != null) accounting.remove("net");
                    outputs.put("terminalAccounting", result.terminalUnresolved() ? null : accounting);
                    sessions.add(new SessionReport(date, result.terminalUnresolved() ? "ATTEMPTED_UNRESOLVED" : "ATTEMPTED",
                            evidence, behavior, outputs, result.terminalUnresolved() ? "NO_RECONCILED_TERMINAL_OUTCOME" : null));
                    complete &= !result.terminalUnresolved() && (closure == null || economics.fullNet() != null);
                } catch (IllegalArgumentException | IllegalStateException failure) {
                    sessions.add(new SessionReport(date, "CONTRACT_VIOLATION", input.observedSource(),
                            null, null, failure.getClass().getSimpleName() + ": " + failure.getMessage()));
                    complete = false;
                }
            }
        }
        var report = new RunReport(SCHEMA, mode, id, binding, context, complete, sessions);
        var serialized = JSON.writerWithDefaultPrettyPrinter().writeValueAsBytes(report);
        Files.write(directory.resolve("report.json"), serialized, StandardOpenOption.CREATE_NEW);
        return report;
    }

    private static String sha(byte[] bytes) {
        try {
            return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(bytes));
        } catch (GeneralSecurityException ex) {
            throw new IllegalStateException("SHA-256 unavailable", ex);
        }
    }
}
