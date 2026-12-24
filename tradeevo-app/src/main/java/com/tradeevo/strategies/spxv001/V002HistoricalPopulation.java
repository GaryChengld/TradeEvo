package com.tradeevo.strategies.spxv001;

import java.io.BufferedWriter;
import java.io.IOException;
import java.math.BigDecimal;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalTime;
import java.util.LinkedHashMap;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.UUID;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.SerializationFeature;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.tradeevo.core.engine.EngineVersion;
import com.tradeevo.store.RunArtifactStore;
import com.tradeevo.strategies.spxv002.HistoricalObservations;
import com.tradeevo.strategies.spxv002.HistoricalRun;
import com.tradeevo.strategies.spxv002.V002Inputs.*;
import com.tradeevo.strategies.spxv002.V002Journal;
import com.tradeevo.strategies.spxv002.V002Session;

import static com.tradeevo.strategies.spxv001.SessionInputs.*;
import static com.tradeevo.strategies.spxv001.V001HistoricalBridge.*;

/** V002 population integration at the existing V001 historical preparation boundary. */
public final class V002HistoricalPopulation {
    private static final ObjectMapper JSON = new ObjectMapper().findAndRegisterModules()
            .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);
    static final List<Variant> VARIANTS = List.of(Variant.EP_H1,Variant.EP_H2,Variant.EP_H3,Variant.E0_H);
    private static final String SPEC = "ceabb539e313e7a03694e6b6f98583b9df845628";
    private static final String S1 = "ec7187825dc77f9589b3acddac7dadff3e807a33";
    private static final String E1 = "8ccd72c291f933b224c36234b95944e2bbe30843";
    private static final String E2 = "dd890e67b34562e8376b6dd2b2f98fd67a376ff6";
    private static final String CLOSURE = "bc06614b0c5c7d18b127657c3e6d0b878fb6f31d";

    record Population(JsonNode data, JsonNode modeled, JsonNode settlements,
                              ExploratoryVixQuality quality,V001HistoricalInputs.Calendar calendar,
                              HistoricalRunConfig configuration) {}

    private V002HistoricalPopulation() {}

    static final String VIX_Q1_PREFLIGHT_AUTHORIZATION="V002_R5_VIX_Q1_PREFLIGHT_AUTHORIZED";
    /** Owner authorization of one corrected evaluation; it names one run and activates nothing else. */
    static final String VIX_Q1_CORRECTED_AUTHORIZATION="V002_R5_VIX_Q1_CORRECTED_HISTORICAL_EVALUATION_AUTHORIZED";
    static final String VIX_Q1_CORRECTED_RUN_ID="v002-r5-vix-q1-exploratory-001";
    private static final String LEGACY_AUTHORIZATION="V002_R5_HISTORICAL_IMPLEMENTATION_AND_BACKTEST_AUTHORIZED";
    /** 148 present sessions by four variants. */
    private static final int UNITS=148*4;

    public static void main(String[] args) throws IOException {
        if (args.length!=6 && args.length!=7 || !List.of("PREFLIGHT","RUN").contains(args[0]))
            throw new IllegalArgumentException("Expected PREFLIGHT|RUN bundle archive new-output-dir source-commit owner-authorization [input-quality-policy]");
        VixInputPolicy policy=VixInputPolicy.parse(args.length==7?args[6]:null);
        authorize(args[0],policy,args[4],args[5],Path.of(args[3]));
        requireSource(args[4],EngineVersion.current());
        Path bundle=Path.of(args[1]),archive=Path.of(args[2]),output=Path.of(args[3]);
        Population population=population(bundle,archive);
        boolean guarded=policy==VixInputPolicy.VIX_Q1;
        long free=0;
        if (guarded) {
            HistoricalStorage.newCompressedDirectory(output);
            free=Files.getFileStore(output).getUsableSpace();
            HistoricalStorage.requireBudget(free);
        } else Files.createDirectory(output);
        var manifest=new TreeMap<String,Object>(Map.ofEntries(
                Map.entry("runId",output.getFileName().toString()),Map.entry("mode",args[0]),Map.entry("sourceCommit",args[4]),
                Map.entry("authorization",args[5]),Map.entry("specification",SPEC),Map.entry("S1",S1),Map.entry("E1",E1),
                Map.entry("E2",E2),Map.entry("researchClosure",CLOSURE),Map.entry("populationSha256",POPULATION_SHA),
                Map.entry("archive",archive.toString()),Map.entry("bundle",bundle.toString()),Map.entry("start",START),Map.entry("end",END),
                Map.entry("variants",VARIANTS),Map.entry("configuration",population.configuration()),Map.entry("startedAt",Instant.now()),
                Map.entry("vixConvention","LABEL_BASED; OD-H05 quality sidecar; +90s; actual clock/vintage unknown"),
                Map.entry("spyConvention","No eligible interval-volume representation designated; SPY_PROVENANCE_UNVERIFIED"),
                Map.entry("addConvention","UNATTESTED_ARCHIVE; OVERWRITE_RISK_UNKNOWN; H1/H2/H3 separate"),
                Map.entry("scope","EXPLORATORY_HISTORICAL_MODEL_EVALUATION; MODEL and simulated execution")));
        manifest.putAll(policyIdentity(policy));
        if (policy==VixInputPolicy.VIX_Q1) {
            manifest.put("inputQualityPolicyCommit",VixQ1.POLICY_COMMIT);
            manifest.put("ledger",ExploratoryVixQuality.FILE+" SHA-256 "+ExploratoryVixQuality.APPROVED_SHA256);
            manifest.put("archiveSetSha256",population.data().required("archiveSha256").asText());
            manifest.put("availabilityConvention","stored label + 90 s (UNVERIFIED_RADARS_LABEL); vixDelay does not apply");
            manifest.put("storage",HistoricalStorage.budget(free));
            manifest.put("jvm",System.getProperty("java.vm.name")+" "+System.getProperty("java.runtime.version")
                    +" "+java.lang.management.ManagementFactory.getRuntimeMXBean().getInputArguments());
            manifest.put("operatingSystem",System.getProperty("os.name")+" "+System.getProperty("os.version"));
        }
        writeNew(output.resolve("run-manifest.json"),manifest);
        // Every policy-enabled launch keeps the per-session qualification record, evaluation included.
        if (policy==VixInputPolicy.VIX_Q1)
            writeNew(output.resolve("vix-q1-qualification.json"),qualification(population,archive));
        if (args[0].equals("PREFLIGHT")) {
            writeNew(output.resolve("preflight.json"),preflight(population,archive));
            return;
        }
        execute(population,archive,output,args[4],policy);
    }

    /** Each mode and policy accepts exactly one Owner authorization. */
    static void authorize(String mode,VixInputPolicy policy,String sourceCommit,String authorization,Path output) {
        boolean corrected=policy==VixInputPolicy.VIX_Q1 && mode.equals("RUN");
        String required=corrected ? VIX_Q1_CORRECTED_AUTHORIZATION
                : policy==VixInputPolicy.VIX_Q1 ? VIX_Q1_PREFLIGHT_AUTHORIZATION : LEGACY_AUTHORIZATION;
        if (corrected && !required.equals(authorization))
            throw new IllegalArgumentException("VIX-Q1 historical evaluation is not authorized without its dedicated Owner authorization");
        if (!sourceCommit.matches("[0-9a-f]{40}") || !required.equals(authorization))
            throw new IllegalArgumentException("Explicit source identity and Owner phase authorization required");
        if (corrected && !VIX_Q1_CORRECTED_RUN_ID.equals(String.valueOf(output.getFileName())))
            throw new IllegalArgumentException("The corrected evaluation is authorized only as "+VIX_Q1_CORRECTED_RUN_ID);
    }

    static void requireSource(String sourceCommit,EngineVersion engine) {
        if (!sourceCommit.matches("[0-9a-f]{40}") || engine.dirty() || "unknown".equals(engine.commit())
                || !sourceCommit.startsWith(engine.commit()))
            throw new IllegalArgumentException("Packaged runtime source identity differs from requested clean revision");
    }

    /** The identities a policy-enabled manifest must carry. Ledger-only manifests are left as they were. */
    static Map<String,Object> policyIdentity(VixInputPolicy policy) {
        if (policy!=VixInputPolicy.VIX_Q1) return Map.of();
        return Map.of("STRATEGY_SPECIFICATION_ID",SPEC,"INPUT_QUALITY_POLICY_ID",VixQ1.ID,
                "VALIDATOR_SOURCE_ID","com/tradeevo/market/VixQualification.java git-blob "+VixQ1.VALIDATOR_BLOB
                        +"; extracted from odtespx/VixValidation.java git-blob "+VixQ1.ORIGIN_BLOB,
                "VALIDATOR_LIMITS",VixQ1.LIMITS);
    }

    /** VIX-Q1 qualification of every present session: inputs only, no strategy, MODEL or outcome. */
    static Map<String,Object> qualification(Population p,Path archive) throws IOException {
        var sessions=new TreeMap<String,Object>();
        for (var day: new TreeMap<>(p.calendar().sessions()).entrySet()) {
            if(day.getValue()!=Day.NORMAL)continue;
            var raw=raw(p,archive,day.getKey());
            if(raw==null)continue;
            var calendarDay=p.calendar().forDate(day.getKey());
            String date=day.getKey().toString();
            var flags=p.quality().rows(day.getKey(),raw);
            var input=V001HistoricalRunner.exploratoryInput(day.getKey(),raw,"archive",
                    V001HistoricalRunner.eligibility(day.getKey(),p.modeled().required(date)),
                    official(day.getKey(),p.data().required("series").required(date),p.settlements().required("dates").required(date)),
                    flags);
            var model=p.configuration().model().pricer();
            V001HistoricalInputs.LegModel pricer=(spot,vix,time,leg)->
                    BigDecimal.valueOf(model.price(spot,leg.strike().doubleValue(),vix,time,leg.type()));
            // MODEL inputs only: no session, order, fill or outcome is produced here.
            var points=V001HistoricalInputs.prepare(p.calendar(),input,p.configuration(),pricer,"qualification record")
                    .history().vix();
            var record=VixQ1.record(calendarDay,points);
            record.put("rows",rowProvenance(day.getKey(),raw,flags,VixQ1.qualify(points)));
            record.put("archiveSha256",p.data().required("dates").required(date).required("archiveSha256").asText());
            record.put("modelSnapshots",V001HistoricalInputs.prepare(p.calendar(),input,p.configuration(),pricer,
                    "qualification record",VixInputPolicy.VIX_Q1).pricingEvidence());
            sessions.put(date,record);
        }
        return sessions;
    }

    /** Each qualified row joined to its source locator, raw text and ledger disposition. */
    static List<Map<String,Object>> rowProvenance(LocalDate date,JsonNode payload,
            Map<Integer,ExploratoryVixQuality.Flag> flags,List<VixQ1.Row> rows) {
        var table=new ArrayList<Map<String,Object>>();
        var history=payload.path("market_data").path("other_indexes_history");
        for (var row: rows) {
            var source=history.get(row.ordinal());
            var entry=new LinkedHashMap<String,Object>();
            entry.put("observationId",date+"#"+row.ordinal());
            entry.put("locator",date+".json#/market_data/other_indexes_history/"+row.ordinal());
            entry.put("rawLabel",source.path("time").asText());
            entry.put("rawValue",source.get("vix"));
            var flag=flags.get(row.ordinal());
            entry.put("ledger",flag==null?"NOT_LISTED":flag.name());
            entry.put("observed",row.observed());
            entry.put("available",row.available());
            entry.put("value",row.value());
            entry.put("status",row.status());
            entry.put("comparedWith",row.comparedWith());
            entry.put("referenceOrdinal",row.referenceOrdinal());
            entry.put("candidateOrdinal",row.candidateOrdinal());
            table.add(entry);
        }
        return table;
    }

    static Population population(Path bundle,Path archive) throws IOException {
        var data=JSON.readTree(readPinnedText(bundle.resolve("population-and-pm-series.json"),POPULATION_SHA));
        var dates=data.required("dates");
        var modeled=JSON.readTree(readPinnedText(bundle.resolve("modeled-pm-eligibility.json"),V001HistoricalRunner.MODEL_ELIGIBILITY_DIGEST));
        var settlements=readPinned(bundle.resolve("official-pm-settlement-mapping-r5.json"),SETTLEMENT_SHA);
        if (!settlements.required("extractSha256").equals(data.required("officialExtractSha256")))
            throw new IllegalArgumentException("Settlement extract does not match population");
        var quality=ExploratoryVixQuality.readApproved(bundle.resolve(ExploratoryVixQuality.FILE),ExploratoryVixQuality.APPROVED_SHA256,dates);
        var config=approvedSettings(bundle.resolve("pricing-models.json"));
        var census=V001HistoricalBridge.preflight(bundle.resolve("population-and-pm-series.json"),
                bundle.resolve("official-pm-settlement-mapping-r5.json"),bundle.resolve("pricing-models.json"),archive);
        var calendar=new TreeMap<LocalDate,Day>();
        census.forEach((date,row)->calendar.put(date,row.source()==SourceState.CALENDAR_CLOSED?Day.CLOSED:Day.NORMAL));
        if (calendar.size()!=238 || calendar.values().stream().filter(x->x==Day.NORMAL).count()!=165 || modeled.size()!=165)
            throw new IllegalArgumentException("Pinned census mismatch");
        return new Population(data,modeled,settlements,quality,new V001HistoricalInputs.Calendar("Cboe 2026 RTH WF-242411",POPULATION_SHA,calendar),config);
    }

    static JsonNode raw(Population p,Path archive,LocalDate date) throws IOException {
        var pin=p.data().required("dates").required(date.toString()).required("archiveSha256");
        return pin.isNull()?null:readPinned(archive.resolve(date+".json"),pin.asText());
    }

    static Object preflight(Population p,Path archive) throws IOException {
        int present=0, missing=0, closed=0, spyIntervalArrays=0, flaggedVix=0;
        for (var day: new TreeMap<>(p.calendar().sessions()).entrySet()) {
            if(day.getValue()!=Day.NORMAL){closed++;continue;}
            String date=day.getKey().toString();
            var official=official(day.getKey(),p.data().required("series").required(date),p.settlements().required("dates").required(date));
            var eligibility=V001HistoricalRunner.eligibility(day.getKey(),p.modeled().required(date));
            if(eligibility==null || !eligibility.series().equals(official.series()))throw new IllegalArgumentException("Missing eligible series "+date);
            var raw=raw(p,archive,day.getKey());
            if(raw==null){missing++;continue;}
            present++;
            flaggedVix+=p.quality().rows(day.getKey(),raw).size();
            if(raw.path("market_data").path("spy").path("candles_5m").isArray())spyIntervalArrays++;
        }
        if(present!=148 || missing!=17 || closed!=73)throw new IllegalArgumentException("Comparable population differs");
        if(spyIntervalArrays!=0)throw new IllegalArgumentException("Unexpected raw SPY representation needs eligibility review");
        return Map.of("status","PASS","present",present,"missing",missing,"closed",closed,"spyIntervalArrays",spyIntervalArrays,"flaggedVixRows",flaggedVix,
                "spyDisposition","SPY_PROVENANCE_UNVERIFIED");
    }

    private static void execute(Population p,Path archive,Path output,String sourceCommit,VixInputPolicy policy) throws IOException {
        writeNew(output.resolve("preflight.json"),preflight(p,archive));
        runPopulation(p,archive,output,sourceCommit,policy);
    }

    /** Every present session in calendar order; the census check belongs to the caller. */
    static void runPopulation(Population p,Path archive,Path output,String sourceCommit,VixInputPolicy policy) throws IOException {
        var model=p.configuration().model().pricer();
        var artifacts=new RunArtifactStore(output,JSON);
        PriorSession prior=null;
        var guard=policy==VixInputPolicy.VIX_Q1
                ? new HistoricalStorage.Guard(output,UNITS,()->usableSpace(output)) : null;
        String boundary="before the first session";
        try(var sessions=Files.newBufferedWriter(output.resolve("sessions.jsonl"),StandardOpenOption.CREATE_NEW);
            var decisions=Files.newBufferedWriter(output.resolve("decisions.jsonl"),StandardOpenOption.CREATE_NEW)) {
            for(var calendarEntry:new TreeMap<>(p.calendar().sessions()).entrySet()) {
                LocalDate date=calendarEntry.getKey();
                if(calendarEntry.getValue()!=Day.NORMAL){line(sessions,Map.of("date",date,"disposition","CALENDAR_CLOSED"));continue;}
                JsonNode raw=raw(p,archive,date);
                if(raw==null){line(sessions,Map.of("date",date,"disposition","MISSING_SOURCE_UNATTEMPTED"));prior=null;continue;}
                var official=official(date,p.data().required("series").required(date.toString()),p.settlements().required("dates").required(date.toString()));
                var eligibility=V001HistoricalRunner.eligibility(date,p.modeled().required(date.toString()));
                var input=V001HistoricalRunner.exploratoryInput(date,raw,"RADARS SHA-256 "+p.data().required("dates").required(date.toString()).required("archiveSha256").asText(),
                        eligibility,official,p.quality().rows(date,raw));
                var prepared=V001HistoricalInputs.prepare(p.calendar(),input,p.configuration(),
                        (spot,vix,time,leg)->BigDecimal.valueOf(model.price(spot,leg.strike().doubleValue(),vix,time,leg.type())),
                        "Inherited V001 MODEL / "+p.configuration().model().provenance(),policy);
                var day=prepared.day();
                var context=new SessionContext(day,CLOSE,prior,p.calendar().provenance());
                for(Variant variant:VARIANTS) {
                    if(guard!=null){boundary=date+" "+variant;guard.beforeUnit();}
                    var identity=new V002Journal.Identity("V002","r5",SPEC,sourceCommit,"MODEL / V001 inherited F5",Map.of("pricing",p.configuration().model().provenance()),variant,V002Journal.effectiveParameters());
                    var binding=new HistoricalRun.Binding(UUID.randomUUID(),identity,context,prepared.series(),p.configuration(),day.at(CLOSE).plusSeconds(1200));
                    var journal=new V002Journal();
                    artifacts.save(binding.runId().toString(),"v001-preparation",Map.of("provenance",prepared.provenance(),"coverageIssues",prepared.issues(),"pricingEvidence",prepared.pricingEvidence()));
                    var result=HistoricalRun.runPrepared(binding,raw,null,prepared.history(),prepared.settlement(),journal,artifacts);
                    summarize(sessions,decisions,result,journal);
                    System.out.printf("%s %s %s %s journal=%d%n",date,variant,result.status(),result.accountingStatus(),result.journalRecords());
                    if(guard!=null) {
                        if(result.status()!=HistoricalRun.Status.COMPLETED)
                            throw new IllegalStateException("Session did not complete: "+result.status()+" "+result.failureMessage());
                        guard.afterUnit(unitDirectory(output,binding.runId()),
                                Map.of("date",date.toString(),"variant",variant.name()));
                    }
                }
                var bars=new Bars(day,Timing.R4.barGrace());
                bars.advance(CLOSE,day.at(CLOSE).plus(Timing.R4.barGrace()),prepared.history().bars());
                prior=new PriorSession(date,CLOSE,false,bars.checks(),Evidence.MODELED,input.observedSource());
            }
        } catch (IOException | RuntimeException | Error failure) {
            if(guard!=null)recordIncomplete(output,boundary,guard.completedUnits(),failure);
            throw failure;
        }
        writeNew(output.resolve("completion.json"),Map.of("finishedAt",Instant.now(),"status","POPULATION_PROCESSED"));
    }

    static Path unitDirectory(Path output,UUID runId) {
        return output.resolve("runs").resolve(runId.toString());
    }

    private static long usableSpace(Path path) {
        try {
            return Files.getFileStore(path).getUsableSpace();
        } catch (IOException e) {
            throw new java.io.UncheckedIOException(e);
        }
    }

    /** A stopped run keeps its partial output, has no completion record and is never resumed. */
    static void recordIncomplete(Path output,String boundary,int completedUnits,Throwable failure) {
        try {
            writeNew(output.resolve("incomplete.json"),Map.of("status","INCOMPLETE","stoppedAt",Instant.now(),
                    "boundary",boundary,"completedUnits",completedUnits,"expectedUnits",UNITS,
                    "reason",failure.getClass().getName()+": "+failure.getMessage()));
        } catch (IOException | RuntimeException secondary) {
            failure.addSuppressed(secondary);
        }
    }

    static void summarize(BufferedWriter sessions,BufferedWriter decisions,HistoricalRun.Result result,V002Journal journal) throws IOException {
        var row=JSON.createObjectNode();
        row.put("date",result.binding().context().day().date().toString());row.put("variant",result.binding().identity().variant().name());
        row.put("runId",result.binding().runId().toString());row.put("disposition",result.status().name());
        row.set("result",JSON.valueToTree(result));
        V002Session.AccountingChange last=null;
        V001Session.Position position=null;
        for(var record:journal.records()) {
            if(record.inputType().equals(V002Session.AccountingChange.class.getName())) {
                last=(V002Session.AccountingChange)record.input();
                if(last.position()!=null)position=last.position();
            } else if(record.inputType().equals(V002Session.DecisionSnapshot.class.getName())) {
                var snapshot=(V002Session.DecisionSnapshot)record.input();
                var d=JSON.createObjectNode();d.put("date",row.path("date").asText());d.put("variant",row.path("variant").asText());d.put("runId",row.path("runId").asText());d.put("journalOrdinal",record.ordinal());
                d.set("nominal",JSON.valueToTree(snapshot.nominal()));d.set("cutoff",JSON.valueToTree(snapshot.cutoff()));
                d.set("origin",JSON.valueToTree(snapshot.origin()));d.set("ruler",JSON.valueToTree(snapshot.ruler()));d.set("activity",JSON.valueToTree(snapshot.activity()));
                d.set("barStatus",JSON.valueToTree(snapshot.bars().isEmpty()?null:snapshot.bars().getLast().status()));
                d.set("currentVix",JSON.valueToTree(snapshot.currentVix()));d.set("reason",JSON.valueToTree(snapshot.reason()));d.set("lifecycleState",JSON.valueToTree(snapshot.lifecycleState()));
                d.set("sides",JSON.valueToTree(snapshot.sides()));d.set("entry",JSON.valueToTree(snapshot.entry()));d.set("exit",JSON.valueToTree(snapshot.exit()));
                d.set("storedEntry",JSON.valueToTree(snapshot.storedEntry()));d.set("positionDiagnostics",JSON.valueToTree(snapshot.positionDiagnostics()));
                d.set("vwapStatus",JSON.valueToTree(snapshot.vwap().isEmpty()?null:snapshot.vwap().getLast().status()));
                line(decisions,d);
            }
        }
        row.set("position",JSON.valueToTree(position));row.set("finalAccounting",JSON.valueToTree(last));
        line(sessions,row);
    }

    static void writeNew(Path path,Object data) throws IOException {
        Files.writeString(path,JSON.writerWithDefaultPrettyPrinter().writeValueAsString(data),StandardOpenOption.CREATE_NEW);
    }
    static void line(BufferedWriter writer,Object data) throws IOException {
        writer.write(JSON.writeValueAsString(data));writer.newLine();writer.flush();
    }
}
