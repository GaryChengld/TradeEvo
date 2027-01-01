package com.tradeevo.strategies.spxv002;

import java.math.BigDecimal;
import java.nio.file.Path;
import java.time.LocalDate;
import java.time.LocalTime;
import java.util.EnumSet;
import java.util.List;
import java.util.Map;
import java.util.UUID;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.tradeevo.store.RunArtifactStore;
import com.tradeevo.strategies.spxv001.Execution;
import com.tradeevo.strategies.spxv001.HistoricalRunConfig;
import com.tradeevo.strategies.spxv001.SessionInputs.*;
import com.tradeevo.strategies.spxv001.V001Session;
import com.tradeevo.strategies.spxv001.Valuations.Series;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import static com.tradeevo.strategies.spxv002.V002Inputs.*;
import static org.junit.jupiter.api.Assertions.*;

/** Generic controlled preparation; no frozen acceptance-example IDs are counted here. */
class V002ReplayAndHistoricalPreparationTest {
    @TempDir Path output;
    private final CalendarDay day=new CalendarDay(LocalDate.of(2000,1,3),Day.NORMAL);
    private final ObjectMapper mapper=new ObjectMapper().findAndRegisterModules();

    private V002Journal.Identity identity(Variant variant) {
        return new V002Journal.Identity("V002","r5",V002Session.SOURCE_COMMIT,"fixture","fixture",Map.of(),variant,V002Journal.effectiveParameters());
    }
    private SessionContext context() { return new SessionContext(day,LocalTime.of(16,0),null,"fixture calendar"); }

    private HistoricalRunConfig config() {
        return HistoricalRunConfig.candidate(new HistoricalRunConfig.Fees(HistoricalRunConfig.FeeKind.EXPLICIT_ZERO,
                BigDecimal.ZERO,"controlled"),new HistoricalRunConfig.Model("controlled supplied marks",
                new com.tradeevo.pricing.TimeParams(LocalTime.of(9,30),LocalTime.of(16,0),252,390),
                new com.tradeevo.pricing.BlackScholesParams(1,0,1,1,0,0,0,0,0,0)));
    }

    @Test void historicalBindingAndFailureArePersistedWithoutInventingExecution() {
        var binding=new HistoricalRun.Binding(UUID.randomUUID(),identity(Variant.EP_H1),context(),new Series("fixture",day.date()),config(),day.at(LocalTime.of(16,10)));
        var journal=new V002Journal();
        var store=new RunArtifactStore(output,mapper);
        var result=HistoricalRun.run(binding,mapper.createObjectNode(),null,List.of(),journal,store);
        assertEquals(HistoricalRun.Status.TECHNICALLY_INCOMPLETE,result.status());
        assertEquals(HistoricalRun.AccountingStatus.TECHNICALLY_INCOMPLETE,result.accountingStatus());
        assertNull(result.sessionRun());
        assertNull(result.closure());
        assertNotNull(result.failureType());
        assertNotNull(journal.historicalRunFailure());
        var stored=V002Journal.read(store,binding.runId().toString(),"v002-journal");
        assertEquals(binding,stored.getFirst().readInput(HistoricalRun.Binding.class,mapper));
        assertThrows(RuntimeException.class,()->HistoricalRun.run(binding,mapper.createObjectNode(),null,List.of(),new V002Journal(),store));
    }

    @Test void allHistoricalVariantsRemainDistinctAndRecordModeledProvenance() throws Exception {
        var archive=mapper.readTree("{\"market_data\":{\"spx\":{\"candles_5m\":[]},\"other_indexes_history\":[]}}");
        var store=new RunArtifactStore(output,mapper);
        for (var variant:List.of(Variant.EP_H1,Variant.EP_H2,Variant.EP_H3,Variant.E0_H)) {
            var binding=new HistoricalRun.Binding(UUID.randomUUID(),identity(variant),context(),new Series("fixture",day.date()),config(),day.at(LocalTime.of(16,10)));
            var journal=new V002Journal();
            var result=HistoricalRun.run(binding,archive,null,List.of(),journal,store);
            assertEquals(HistoricalRun.Status.COMPLETED,result.status());
            assertEquals(HistoricalRun.AccountingStatus.NO_TRADE,result.accountingStatus());
            assertEquals(V001Session.State.DONE_NO_TRADE,result.state());
            assertNull(result.closure());
            assertTrue(journal.records().stream().allMatch(r->r.evidence()==Evidence.MODELED));
            assertEquals(variant,binding.identity().variant());
        }
    }

    @Test void inheritedHistoricalPreparationPreservesUnusableVixAndSourceIdentity() throws Exception {
        var archive=mapper.readTree("{\"market_data\":{\"spx\":{\"candles_5m\":[]},\"other_indexes_history\":[{\"time\":\"09:35\",\"vix\":14.02,\"add\":-500}]}}");
        var label=day.at(LocalTime.of(9,35));
        var supplied=new Vix(14.02,label,label.plusSeconds(90),false);
        var inherited=new V001Session.History(List.of(),List.of(supplied),List.of(),List.of());
        var binding=new HistoricalRun.Binding(UUID.randomUUID(),identity(Variant.EP_H1),context(),new Series("fixture",day.date()),config(),day.at(LocalTime.of(16,20)));
        var journal=new V002Journal();
        var result=HistoricalRun.runPrepared(binding,archive,null,inherited,null,journal,new RunArtifactStore(output,mapper));
        assertEquals(HistoricalRun.Status.COMPLETED,result.status());
        // The accepted historical raw receipt exposes the inherited VIX, not a newly qualified point.
        var audit=journal.records().stream().filter(r->r.inputType().equals(V002Journal.ReceiptAudit.class.getName()))
                .map(r->(V002Journal.ReceiptAudit)r.input()).filter(r->supplied.equals(r.receipt().projected())).findFirst().orElseThrow();
        var original=assertInstanceOf(HistoricalObservations.ArchiveSource.class,audit.receipt().original());
        assertEquals(14.02,original.original().required("vix").asDouble());
    }

    private List<V002Journal.StoredRecord> recordedNoTrade() {
        var journal=new V002Journal();
        Execution port=new Execution() {
            @Override public void submit(Order order) { fail("Missing opening data cannot submit"); }
            @Override public void cancel(Order order,java.time.Instant requested) { fail("No order to cancel"); }
        };
        var session=new V002Session(context(),identity(Variant.E0_F),Evidence.CONTROLLED,
                new Designation(null,null,null,Evidence.CONTROLLED),List.of(),null,port,journal);
        session.advanceTo(day.at(LocalTime.of(10,1)),List.of());
        assertEquals(V001Session.State.DONE_NO_TRADE,session.state());
        assertEquals("NO_TRADE_DATA_GAP",session.snapshots().getFirst().reason());
        var store=new RunArtifactStore(output,mapper);
        journal.save(store,"fixture-replay","journal");
        return V002Journal.read(store,"fixture-replay","journal");
    }

    @Test void threeReplayPathsCompareIndependentNoTradeFixture() {
        var records=recordedNoTrade();
        var complete=EnumSet.allOf(V002Journal.Requirement.class);
        assertEquals(LifecycleReplay.Status.MATCH,DecisionReplay.verify(ReplayPrerequisites.Mode.A,records,complete,false).status());
        assertEquals(LifecycleReplay.Status.MATCH,DecisionReplay.verify(ReplayPrerequisites.Mode.B1,records,complete,false).status());
        assertEquals(LifecycleReplay.Status.MATCH,LifecycleReplay.verify(records,complete,false).status());
    }

    @Test void missingRecordingRequirementCannotBeReportedAsReconstructionMatch() {
        var complete=EnumSet.allOf(V002Journal.Requirement.class);
        complete.remove(V002Journal.Requirement.R8);
        assertEquals(LifecycleReplay.Status.INCOMPLETE,LifecycleReplay.verify(List.of(),complete,false).status());
        complete.remove(V002Journal.Requirement.R2);
        assertEquals(LifecycleReplay.Status.INCOMPLETE,DecisionReplay.verify(ReplayPrerequisites.Mode.B1,List.of(),complete,false).status());
    }

    @Test void generatedHistoricalModePreservesMissingValuationEvidence() throws Exception {
        var archive=mapper.readTree("{\"market_data\":{\"spx\":{\"candles_5m\":[]},\"other_indexes_history\":[]}}");
        var binding=new HistoricalRun.Binding(UUID.randomUUID(),identity(Variant.E0_H),context(),new Series("fixture",day.date()),
                config(),day.at(LocalTime.of(16,10)),null,HistoricalRun.ValuationMode.SHARED_HISTORICAL_MODEL);
        var journal=new V002Journal();
        HistoricalRun.run(binding,archive,null,List.of(),journal,new RunArtifactStore(output,mapper));
        var generated=journal.records().stream().map(V002Journal.Record::input)
                .filter(com.tradeevo.strategies.spxv001.HistoricalModelValuation.Generation.class::isInstance)
                .map(com.tradeevo.strategies.spxv001.HistoricalModelValuation.Generation.class::cast).toList();
        assertEquals(77,generated.size());
        assertTrue(generated.stream().allMatch(g->g.snapshot()==null && "NO_MODEL_SNAPSHOT".equals(g.disposition())));
    }

    @Test void historicalParticipationFamilyRequiresAndKeepsAllThreeSeparateBindings() throws Exception {
        var archive=mapper.readTree("{\"market_data\":{\"spx\":{\"candles_5m\":[]},\"other_indexes_history\":[]}}");
        var bindings=List.of(Variant.EP_H1,Variant.EP_H2,Variant.EP_H3).stream().map(variant -> new HistoricalRun.Binding(
                UUID.randomUUID(),identity(variant),context(),new Series("fixture",day.date()),config(),day.at(LocalTime.of(16,10)))).toList();
        var store=new RunArtifactStore(output,mapper);
        assertThrows(IllegalArgumentException.class,()->HistoricalRun.runFamily(bindings.subList(0,2),archive,null,List.of(),store));
        var members=HistoricalRun.runFamily(bindings,archive,null,List.of(),store);
        var results=members.stream().map(HistoricalRun.FamilyMember::result).toList();
        assertEquals(List.of(Variant.EP_H1,Variant.EP_H2,Variant.EP_H3),results.stream().map(r->r.binding().identity().variant()).toList());
        assertEquals(3,results.stream().map(r->r.binding().runId()).distinct().count());
        assertTrue(results.stream().allMatch(r->r.status()==HistoricalRun.Status.COMPLETED));
    }

    @Test void absentAttestationFieldsRemainDistinctFromKnownNonDesignatedSource() {
        var observed=end(day,1);
        var key=new NativeKey(new byte[]{1});
        var missingClock=new Reading(day.date(),Symbol.ADD,"fixture",key,observed,Semantics.INSTANT,null,"1",0,null,
                Origin.AUTOMATED,null,observed,observed,observed.plusSeconds(1),1,true,BigDecimal.ONE,"1",Evidence.CONTROLLED);
        var missingSource=new Reading(day.date(),Symbol.ADD,null,key,observed,Semantics.INSTANT,null,"2",0,null,
                Origin.AUTOMATED,ClockStatus.SYNCHRONIZED,observed,observed,observed.plusSeconds(2),2,true,BigDecimal.ONE,"1",Evidence.CONTROLLED);
        var otherSource=new Reading(day.date(),Symbol.ADD,"other",key,observed,Semantics.INSTANT,null,"3",0,null,
                Origin.AUTOMATED,ClockStatus.SYNCHRONIZED,observed,observed,observed.plusSeconds(3),3,true,BigDecimal.ONE,"1",Evidence.CONTROLLED);
        var data=new ForwardObservations(day,new Designation("fixture",null,day.at(LocalTime.of(9,0)),Evidence.CONTROLLED),new V002Journal());
        data.receive(List.of(missingClock,missingSource,otherSource),cutoff(day,1));
        var view=data.addAt(1,1);
        assertFalse(view.present());
        assertNull(view.samples().getFirst());
        assertEquals(2,view.notices().stream().filter(n->n.code().equals("ADD_UNATTESTED")&&"FIELD_MISSING".equals(n.detail())).count());
        assertEquals(1,view.notices().stream().filter(n->n.code().equals("SOURCE_NOT_DESIGNATED")).count());
    }

    @Test void nonNormalHistoricalSessionDoesNotRequireAnInventedSeriesOrNormalGrid() {
        var early=new CalendarDay(day.date(),Day.EARLY_CLOSE);
        var binding=new HistoricalRun.Binding(UUID.randomUUID(),identity(Variant.EP_H1),
                new SessionContext(early,null,null,"fixture early close with unknown actual close"),null,config(),early.at(LocalTime.of(10,0)));
        var result=HistoricalRun.run(binding,null,null,List.of(),new V002Journal(),new RunArtifactStore(output,mapper));
        assertEquals(HistoricalRun.Status.COMPLETED,result.status());
        assertEquals(HistoricalRun.AccountingStatus.NO_TRADE,result.accountingStatus());
        assertEquals(V001Session.State.DONE_NO_TRADE,result.state());
        assertNull(result.binding().series());
        assertNull(result.binding().context().actualClose());
    }
}
