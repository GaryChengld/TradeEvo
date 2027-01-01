package com.tradeevo.strategies.spxv001;

import java.io.IOException;
import java.math.BigDecimal;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalTime;
import java.util.ArrayList;
import java.util.HexFormat;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.UUID;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.tradeevo.core.engine.EngineVersion;
import com.tradeevo.store.RunArtifactStore;
import com.tradeevo.strategies.spxv002.ExitArm;
import com.tradeevo.strategies.spxv002.FixedEntry;
import com.tradeevo.strategies.spxv002.HistoricalRun;
import com.tradeevo.strategies.spxv002.LifecycleCoverage;
import com.tradeevo.strategies.spxv002.V002Inputs.*;
import com.tradeevo.strategies.spxv002.V002Journal;

import static com.tradeevo.strategies.spxv001.SessionInputs.*;

/**
 * EXP-V002-A fixed-entry replay over the original V002 r5 population.
 * PREFLIGHT inspects inputs only. CONTROL (A0) and TREATMENTS (A1-A3) run the strategy and require the
 * historical execution authorization, a clean packaged revision and, for treatments, a passed control gate.
 */
public final class ExpAReplay {
    static final String EXECUTION_AUTHORIZATION = "V002_R5_EXPERIMENT_A_HISTORICAL_EXECUTION_AUTHORIZED";
    static final String PROTOCOL_COMMIT = "9c05b49823023e0ec0640f9c210be396ae63f147";
    private static final String SPEC = "ceabb539e313e7a03694e6b6f98583b9df845628";
    private static final ObjectMapper JSON = FixedEntry.mapper()
            .disable(com.fasterxml.jackson.databind.SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);

    record Original(Path root, JsonNode manifest, Map<LocalDate,JsonNode> sessions,
                    Map<LocalDate,List<JsonNode>> decisions, Map<String,String> checksums) {
        /** Null when the original run has no E-0/H session for the date. */
        FixedEntry entry(LocalDate date) throws IOException {
            var session = sessions.get(date);
            return session == null ? null : FixedEntry.from(session,decisions.getOrDefault(date,List.of()));
        }
    }

    private ExpAReplay() {}

    public static void main(String[] args) throws IOException {
        if (args.length < 5) throw new IllegalArgumentException("Expected PREFLIGHT bundle archive original-run new-output"
                + " | CONTROL bundle archive original-run new-output source-commit authorization"
                + " | TREATMENTS ... source-commit authorization control-output gate-json [single-arm]");
        String mode = args[0];
        Path bundle = Path.of(args[1]), archive = Path.of(args[2]), originalRun = Path.of(args[3]), output = Path.of(args[4]);
        if (!List.of("PREFLIGHT","CONTROL","TREATMENTS").contains(mode)
                || args.length != (mode.equals("PREFLIGHT") ? 5 : mode.equals("CONTROL") ? 7 : 9)
                && !(mode.equals("TREATMENTS") && args.length == 10))
            throw new IllegalArgumentException("Unknown mode or argument count");
        List<ExitArm> arms = List.of();
        String source = "preflight";
        if (!mode.equals("PREFLIGHT")) {
            source = args[5];
            authorize(source,args[6]);
            arms = mode.equals("CONTROL") ? List.of(ExitArm.A0_CONTROL)
                    : List.of(ExitArm.A1_NO_R2,ExitArm.A2_NO_HARVEST,ExitArm.A3_HOLD);
            if (mode.equals("TREATMENTS")) requirePassedGate(Path.of(args[7]),Path.of(args[8]),source);
            // One arm alone, to repeat an interrupted arm in a new directory; arms share no state.
            if (args.length == 10) {
                ExitArm single = ExitArm.valueOf(args[9]);
                if (!arms.contains(single)) throw new IllegalArgumentException("Not a treatment arm: " + single);
                arms = List.of(single);
            }
        }
        Original original = original(originalRun);
        var population = V002HistoricalPopulation.population(bundle,archive);
        if (!JSON.valueToTree(population.configuration()).toString()
                .equals(JSON.valueToTree(JSON.treeToValue(original.manifest().required("configuration"),HistoricalRunConfig.class)).toString()))
            throw new IllegalArgumentException("Execution configuration differs from the original run manifest");
        Files.createDirectory(output);
        Map<String,Object> manifest = new LinkedHashMap<>();
        manifest.put("experiment","EXP-V002-A");
        manifest.put("protocolCommit",PROTOCOL_COMMIT);
        manifest.put("classification","RETROSPECTIVE_CONTROLLED_HISTORICAL_MODEL_EXPERIMENT; NOT_INDEPENDENT_VALIDATION");
        manifest.put("mode",mode);
        manifest.put("arms",arms);
        manifest.put("sourceCommit",source);
        manifest.put("engine",EngineVersion.current());
        manifest.put("specification",SPEC);
        manifest.put("originalRun",originalRun.toString());
        manifest.put("originalChecksums",original.checksums());
        manifest.put("populationSha256",V001HistoricalBridge.POPULATION_SHA);
        manifest.put("archive",archive.toString());
        manifest.put("bundle",bundle.toString());
        manifest.put("configuration",population.configuration());
        manifest.put("startedAt",Instant.now());
        V002HistoricalPopulation.writeNew(output.resolve("run-manifest.json"),manifest);
        V002HistoricalPopulation.writeNew(output.resolve("input-preflight.json"),
                V002HistoricalPopulation.preflight(population,archive));
        var lifecycle = lifecycle(population,archive,original);
        V002HistoricalPopulation.writeNew(output.resolve("lifecycle-preflight.json"),lifecycle);
        if (mode.equals("PREFLIGHT")) return;
        if (!"PASS".equals(lifecycle.get("status")))
            throw new IllegalStateException("STOP: the lifecycle preflight has a blocking gap; no arm was run");
        for (ExitArm arm : arms) execute(population,archive,original,output.resolve(arm.name()),source,arm);
        V002HistoricalPopulation.writeNew(output.resolve("completion.json"),
                Map.of("finishedAt",Instant.now(),"status","ARMS_PROCESSED","arms",arms));
    }

    private static void authorize(String source, String authorization) {
        if (!source.matches("[0-9a-f]{40}") || !EXECUTION_AUTHORIZATION.equals(authorization))
            throw new IllegalArgumentException("Source identity and Owner historical execution authorization required");
        var engine = EngineVersion.current();
        if (engine.dirty() || "unknown".equals(engine.commit()) || !source.startsWith(engine.commit()))
            throw new IllegalArgumentException("Packaged runtime source identity differs from requested clean revision");
    }

    static void requirePassedGate(Path controlOutput, Path gateJson, String source) throws IOException {
        JsonNode gate = JSON.readTree(Files.readString(gateJson));
        Path arm = controlOutput.resolve(ExitArm.A0_CONTROL.name());
        if (!"PASS".equals(gate.path("CONTROL_REPLAY_FIDELITY").asText())
                || !source.equals(gate.path("controlSourceCommit").asText())
                || !sha256(arm.resolve("sessions.jsonl")).equals(gate.path("controlSessionsSha256").asText())
                || !sha256(arm.resolve("decisions.jsonl")).equals(gate.path("controlDecisionsSha256").asText()))
            throw new IllegalStateException("No treatment may run: the A0 control fidelity gate has not passed for this output");
    }

    /** Reads the original projections after checking them against the recorded checksum list. */
    static Original original(Path root) throws IOException {
        Map<String,String> checksums = new LinkedHashMap<>();
        for (String line : Files.readAllLines(root.resolve("summary-sha256.csv"))) {
            var cells = line.replace("﻿","").replace("\"","").split(",");
            if (!cells[0].equals("SHA256")) continue;
            String name = cells[2].substring(Math.max(cells[2].lastIndexOf('\\'),cells[2].lastIndexOf('/')) + 1);
            String actual = sha256(root.resolve(name));
            if (!actual.equalsIgnoreCase(cells[1])) throw new IllegalArgumentException("Original evidence checksum mismatch: " + name);
            checksums.put(name,actual);
        }
        for (String required : List.of("run-manifest.json","sessions.jsonl","decisions.jsonl"))
            if (!checksums.containsKey(required)) throw new IllegalArgumentException("No recorded checksum for " + required);
        return read(root,checksums);
    }

    /** The E-0/H entry history of a run whose files the caller has already verified against {@code checksums}. */
    static Original read(Path root, Map<String,String> checksums) throws IOException {
        Map<LocalDate,JsonNode> sessions = new TreeMap<>();
        for (var row : rows(root.resolve("sessions.jsonl")))
            if ("E0_H".equals(row.path("variant").asText())) sessions.put(LocalDate.parse(row.required("date").asText()),row);
        Map<LocalDate,List<JsonNode>> decisions = new TreeMap<>();
        // Only entry-window decisions are replay inputs, so nothing recorded after an entry is retained.
        try (var reader = Files.newBufferedReader(root.resolve("decisions.jsonl"))) {
            for (String line; (line = reader.readLine()) != null;) {
                var row = JSON.readTree(line);
                if (!"E0_H".equals(row.path("variant").asText()) || !"SEEK".equals(row.path("lifecycleState").asText()))
                    continue;
                if (row.path("entry") instanceof com.fasterxml.jackson.databind.node.ObjectNode entry)
                    entry.retain("selected");
                var kept = JSON.createObjectNode();
                for (String field : List.of("nominal","lifecycleState","reason","entry")) kept.set(field,row.get(field));
                decisions.computeIfAbsent(LocalDate.parse(row.required("date").asText()),d -> new ArrayList<>()).add(kept);
            }
        }
        return new Original(root,JSON.readTree(Files.readString(root.resolve("run-manifest.json"))),sessions,decisions,checksums);
    }

    private static List<JsonNode> rows(Path file) throws IOException {
        List<JsonNode> result = new ArrayList<>();
        try (var reader = Files.newBufferedReader(file)) {
            for (String line; (line = reader.readLine()) != null;) result.add(JSON.readTree(line));
        }
        return result;
    }

    static String sha256(Path file) throws IOException {
        try (var in = Files.newInputStream(file)) {
            var digest = MessageDigest.getInstance("SHA-256");
            byte[] buffer = new byte[1 << 16];
            for (int read; (read = in.read(buffer)) > 0;) digest.update(buffer,0,read);
            return HexFormat.of().formatHex(digest.digest());
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
    }

    interface SessionVisitor {
        void visit(LocalDate date, JsonNode raw, V001HistoricalInputs.Prepared prepared, SessionContext context) throws IOException;
        default void disposition(LocalDate date, String disposition) throws IOException {}
    }

    /** Same preparation and prior-session chaining as V002HistoricalPopulation. */
    private static void sessions(V002HistoricalPopulation.Population p, Path archive, SessionVisitor visitor) throws IOException {
        sessions(p,archive,VixInputPolicy.LEDGER_ONLY,visitor);
    }

    static void sessions(V002HistoricalPopulation.Population p, Path archive, VixInputPolicy policy, SessionVisitor visitor)
            throws IOException {
        var model = p.configuration().model().pricer();
        PriorSession prior = null;
        for (var calendarEntry : new TreeMap<>(p.calendar().sessions()).entrySet()) {
            LocalDate date = calendarEntry.getKey();
            if (calendarEntry.getValue() != Day.NORMAL) { visitor.disposition(date,"CALENDAR_CLOSED"); continue; }
            JsonNode raw = V002HistoricalPopulation.raw(p,archive,date);
            if (raw == null) { visitor.disposition(date,"MISSING_SOURCE_UNATTEMPTED"); prior = null; continue; }
            var official = V001HistoricalBridge.official(date,p.data().required("series").required(date.toString()),
                    p.settlements().required("dates").required(date.toString()));
            var eligibility = V001HistoricalRunner.eligibility(date,p.modeled().required(date.toString()));
            var input = V001HistoricalRunner.exploratoryInput(date,raw,"RADARS SHA-256 "
                    + p.data().required("dates").required(date.toString()).required("archiveSha256").asText(),
                    eligibility,official,p.quality().rows(date,raw));
            var prepared = V001HistoricalInputs.prepare(p.calendar(),input,p.configuration(),
                    (spot,vix,time,leg) -> BigDecimal.valueOf(model.price(spot,leg.strike().doubleValue(),vix,time,leg.type())),
                    "Inherited V001 MODEL / " + p.configuration().model().provenance(),policy);
            var day = prepared.day();
            visitor.visit(date,raw,prepared,new SessionContext(day,CLOSE,prior,p.calendar().provenance()));
            var bars = new Bars(day,Timing.R4.barGrace());
            bars.advance(CLOSE,day.at(CLOSE).plus(Timing.R4.barGrace()),prepared.history().bars());
            prior = new PriorSession(date,CLOSE,false,bars.checks(),Evidence.MODELED,input.observedSource());
        }
    }

    private static Map<String,Object> lifecycle(V002HistoricalPopulation.Population p, Path archive, Original original)
            throws IOException {
        List<Map<String,Object>> traded = new ArrayList<>(), blocking = new ArrayList<>(), gaps = new ArrayList<>();
        List<String> noTrade = new ArrayList<>();
        sessions(p,archive,(date,raw,prepared,context) -> {
            var session = original.sessions().get(date);
            if (session == null) { blocking.add(Map.of("date",date.toString(),"issue","NO_ORIGINAL_SESSION")); return; }
            var entry = original.entry(date);
            var filled = entry.orders().values().stream().filter(o -> !o.fills().isEmpty()).toList();
            var position = session.path("position");
            if (!position.isObject()) {
                if (!filled.isEmpty()) blocking.add(Map.of("date",date.toString(),"issue","FILL_WITHOUT_POSITION"));
                noTrade.add(date.toString());
                return;
            }
            var order = filled.size() == 1 ? filled.getFirst() : null;
            var check = order == null ? null : entry.checks().get(order.order().nominal());
            if (check == null || check.selected() == null || !check.selected().pair().equals(order.order().pair())) {
                blocking.add(Map.of("date",date.toString(),"issue","RECORDED_ENTRY_NOT_LOADABLE"));
                return;
            }
            var pair = order.order().pair();
            var settlement = prepared.settlement();
            if (settlement == null || !pair.series().equals(settlement.series()) || !pair.series().equals(prepared.series()))
                blocking.add(Map.of("date",date.toString(),"issue","SETTLEMENT_OR_SERIES_UNAVAILABLE"));
            var sessionGaps = LifecycleCoverage.gaps(prepared.day(),prepared.history(),pair,order.order().nominal(),p.configuration());
            gaps.addAll(sessionGaps);
            Map<String,Object> row = new LinkedHashMap<>();
            row.put("date",date.toString());
            row.put("entryDecision",order.order().nominal().toString());
            row.put("shortStrike",pair.shortStrike());
            row.put("side",pair.side());
            row.put("settlementSpot",settlement == null ? null : settlement.spot());
            row.put("settlementAvailable",settlement == null ? null : settlement.available().toString());
            row.put("gapChecks",sessionGaps.size());
            traded.add(row);
        });
        Map<String,Object> result = new LinkedHashMap<>();
        result.put("status",blocking.isEmpty() && traded.size() == 143 && noTrade.size() == 5 ? "PASS" : "BLOCKED");
        result.put("tradedSessions",traded.size());
        result.put("noTradeSessions",noTrade);
        result.put("categoryBBlocking",blocking);
        result.put("categoryAGaps",gaps);
        result.put("sessions",traded);
        return result;
    }

    private static void execute(V002HistoricalPopulation.Population p, Path archive, Original original, Path output,
                                String source, ExitArm arm) throws IOException {
        Files.createDirectory(output);
        var artifacts = new RunArtifactStore(output,JSON);
        Instant started = Instant.now();
        try (var sessionRows = Files.newBufferedWriter(output.resolve("sessions.jsonl"),StandardOpenOption.CREATE_NEW);
             var decisionRows = Files.newBufferedWriter(output.resolve("decisions.jsonl"),StandardOpenOption.CREATE_NEW)) {
            sessions(p,archive,new SessionVisitor() {
                @Override public void disposition(LocalDate date, String disposition) throws IOException {
                    V002HistoricalPopulation.line(sessionRows,Map.of("date",date,"disposition",disposition));
                }
                @Override public void visit(LocalDate date, JsonNode raw, V001HistoricalInputs.Prepared prepared,
                                            SessionContext context) throws IOException {
                    var entry = original.entry(date);
                    if (entry == null) throw new IllegalStateException("No original session to replay: " + date);
                    var identity = new V002Journal.Identity("V002","r5",SPEC,source,"MODEL / V001 inherited F5",
                            Map.of("pricing",p.configuration().model().provenance()),Variant.E0_H,V002Journal.effectiveParameters());
                    var binding = new HistoricalRun.Binding(UUID.randomUUID(),identity,context,prepared.series(),
                            p.configuration(),prepared.day().at(CLOSE).plusSeconds(1200));
                    var journal = new V002Journal();
                    artifacts.save(binding.runId().toString(),"v001-preparation",Map.of("provenance",prepared.provenance(),
                            "coverageIssues",prepared.issues(),"pricingEvidence",prepared.pricingEvidence()));
                    var result = HistoricalRun.runPrepared(binding,raw,null,prepared.history(),prepared.settlement(),
                            journal,artifacts,new FixedEntry.Experiment(arm,entry));
                    V002HistoricalPopulation.summarize(sessionRows,decisionRows,result,journal);
                    requireUsable(arm,date,prepared.settlement() != null,result);
                    System.out.printf("%s %s %s %s%n",date,arm,result.status(),result.accountingStatus());
                }
            });
        }
        V002HistoricalPopulation.writeNew(output.resolve("arm-completion.json"),
                Map.of("arm",arm,"startedAt",started,"finishedAt",Instant.now()));
    }

    /** A technical failure or an abnormal exposure stops the experiment; the written evidence is kept. */
    static void requireUsable(ExitArm arm, LocalDate date, boolean settlementSupplied, HistoricalRun.Result result) {
        boolean abnormal = result.state() == V001Session.State.EXCEPTION
                || result.closure() != null && result.closure().reason().name().startsWith("EXCEPTION");
        // A treatment without a settlement value stays in the population as OUTCOME_UNASSESSABLE.
        boolean unassessable = arm != ExitArm.A0_CONTROL && !settlementSupplied
                && result.status() == HistoricalRun.Status.NOT_TERMINAL_AT_HORIZON;
        if (abnormal || result.status() != HistoricalRun.Status.COMPLETED && !unassessable)
            throw new IllegalStateException("STOP " + arm + " " + date + ": " + result.status() + " " + result.failureMessage());
    }
}
