package com.tradeevo.strategies.spxv002;

import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalTime;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.concurrent.atomic.AtomicBoolean;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.tradeevo.execution.FillLedger;
import com.tradeevo.pricing.OptionType;
import com.tradeevo.strategies.spxv001.Execution;
import com.tradeevo.strategies.spxv001.HistoricalRunConfig;
import com.tradeevo.strategies.spxv001.SessionInputs.*;
import com.tradeevo.strategies.spxv001.V001Session;
import com.tradeevo.strategies.spxv001.Valuations;
import org.junit.jupiter.api.Test;

import static com.tradeevo.strategies.spxv002.V002Inputs.*;
import static com.tradeevo.strategies.spxv002.JournalTypedEvidence.*;
import static org.junit.jupiter.api.Assertions.*;

/** Supplemental O1 static-closure source preparation. No frozen example or verification execution. */
class V002StaticClosurePreparationTest {
    private final CalendarDay day=new CalendarDay(LocalDate.of(2000,1,3),Day.NORMAL);
    private final Instant at=day.at(LocalTime.of(9,31));
    private final ObjectMapper mapper=new ObjectMapper().findAndRegisterModules();

    private static Node scalar(Class<?> type,String value) {
        return new Node("SCALAR",type.getTypeName(),value,List.of(),List.of());
    }
    private static Node node(String kind,Node... children) {
        return new Node(kind,null,null,List.of(),List.of(children));
    }
    private static Node replace(Node record,String field,Node change) {
        var children=new ArrayList<>(record.children());
        children.set(record.fields().indexOf(field),change);
        return new Node(record.kind(),record.type(),record.value(),record.fields(),children);
    }
    private V002Journal.StoredRecord stored(Class<?> type,Node evidence) {
        return new V002Journal.StoredRecord(1,V002Journal.Requirement.R1,at,null,null,null,Evidence.CONTROLLED,
                type.getName(),null,List.of(),V002Journal.STORAGE_SCHEMA,evidence);
    }
    private void malformed(Class<?> type,Node evidence) {
        var stored=stored(type,evidence);
        assertEquals(V002Journal.ReconstructionStatus.MALFORMED,stored.reconstructionStatus(type));
        assertFalse(canDecodeAs(evidence,type));
        assertThrows(IllegalArgumentException.class,() -> stored.readInput(type,mapper));
    }

    @Test void recognizedScalarShapeIsNotSemanticSuccess() {
        var invalid=scalar(Integer.class,"not-an-integer");
        assertEquals(ShapeStatus.RECOGNIZED,shapeStatus(invalid));
        assertFalse(supported(invalid));
        malformed(Integer.class,invalid);
        malformed(Boolean.class,scalar(Boolean.class,"yes"));
        malformed(Character.class,scalar(Character.class,"ab"));
        malformed(Double.class,scalar(Double.class,"1e999"));
        malformed(java.util.UUID.class,scalar(java.util.UUID.class,"1-1-1-1-1"));
        assertEquals(DecodeStatus.RECONSTRUCTABLE,assess(scalar(Double.class,"Infinity"),Double.class).status());
        assertEquals(Double.NEGATIVE_INFINITY,decode(scalar(Double.class,"-Infinity"),Double.class).doubleValue());
        assertEquals(Double.doubleToLongBits(-0.0),Double.doubleToLongBits(decode(encode(-0.0),Double.class)));
    }

    @Test void declarationOnlyTypesAreNotPersistedScalarTags() {
        for (Class<?> declaration : List.of(int.class,Number.class,Object.class,List.class,Map.class,Execution.Event.class)) {
            assertTrue(supportsType(declaration));
            assertFalse(supportsScalarType(declaration));
            assertEquals(ShapeStatus.MALFORMED,shapeStatus(scalar(declaration,"1")));
        }
        assertTrue(supportsScalarType(Integer.class));
        assertFalse(V002Journal.supportsTypedRead(int.class));
        assertFalse(V002Journal.supportsTypedRead(Number.class));
        assertFalse(V002Journal.supportsTypedRead(Map.class));
        assertTrue(V002Journal.supportsTypedRead(Number[].class));
        assertEquals(V002Journal.ReconstructionStatus.INCOMPATIBLE_TYPE,
                stored(Number.class,encode(1)).reconstructionStatus(Number.class));
        assertEquals(V002Journal.ReconstructionStatus.UNSUPPORTED,
                stored(String.class,new Node("SCALAR","fixture.Unregistered","1",List.of(),List.of())).reconstructionStatus(String.class));
    }

    @Test void invalidEnumsBinaryAndJsonChildrenRemainMalformed() {
        malformed(Execution.Status.class,scalar(Execution.Status.class,"UNKNOWN_STATUS"));
        malformed(com.fasterxml.jackson.databind.JsonNode.class,new Node("JSON_BINARY",null,"not base64!",List.of(),List.of()));
        malformed(com.fasterxml.jackson.databind.JsonNode.class,node("JSON_ARRAY",scalar(Integer.class,"1")));
        malformed(com.fasterxml.jackson.databind.JsonNode.class,node("JSON_VALUE",scalar(Instant.class,at.toString())));
        var value=node("JSON_VALUE",scalar(Integer.class,"1"));
        malformed(com.fasterxml.jackson.databind.JsonNode.class,
                new Node("JSON_OBJECT",null,null,List.of("same","same"),List.of(value,value)));
        malformed(com.fasterxml.jackson.databind.JsonNode.class,new Node("JSON_OBJECT",null,null,List.of("missing"),List.of()));
    }

    @Test void duplicateMapSetAndMalformedNodeStructureFailExplicitly() {
        malformed(Map.class,node("MAP",encode("key"),encode(1),encode("key"),encode(2)));
        malformed(java.util.Set.class,node("SET",encode(1),encode(1)));
        malformed(List.class,new Node("LIST",null,null,null,List.of()));
        var children=new ArrayList<Node>();
        children.add(null);
        malformed(List.class,new Node("LIST",null,null,List.of(),children));
    }

    @Test void primitiveComponentsAndArrayElementsCannotWidenOrDefault() {
        var key=encode(new NativeKey(new byte[]{1,2}));
        malformed(NativeKey.class,replace(key,"bytes",node("NULL")));
        malformed(NativeKey.class,replace(key,"bytes",new Node("ARRAY","byte",null,List.of(),List.of(encode(1)))));
        malformed(int[].class,new Node("ARRAY","int",null,List.of(),List.of(encode((short)1))));
        malformed(int[].class,new Node("ARRAY","int",null,List.of(),List.of(node("NULL"))));
        assertArrayEquals(new int[]{1,2},decode(encode(new int[]{1,2}),int[].class));
        var nested=new byte[][]{{1},{2,3}};
        assertArrayEquals(nested[1],decode(encode(nested),byte[][].class)[1]);
        var numbers=new Number[]{1,new BigDecimal("2.00"),null};
        assertArrayEquals(numbers,decode(encode(numbers),Number[].class));
    }

    @Test void recordPrimitiveAndGenericComponentValidation() {
        var census=new V002Session.InputCensus(1,1,1,0,0,0,0,null,null,null,null);
        var evidence=encode(census);
        malformed(V002Session.InputCensus.class,replace(evidence,"attemptedReceiptCount",encode(1)));
        malformed(V002Session.InputCensus.class,replace(evidence,"attemptedReceiptCount",node("NULL")));
        var identity=new V002Journal.Identity("V002","r5",V002Session.SOURCE_COMMIT,"fixture","fixture",Map.of(),
                Variant.E0_F,V002Journal.effectiveParameters());
        malformed(V002Journal.Identity.class,replace(encode(identity),"modelConfiguration",node("MAP",encode("x"),encode(1))));
        malformed(V002Journal.Identity.class,replace(encode(identity),"revision",encode("invalid")));
        var history=new V001Session.History(List.of(),List.of(),List.of(),List.of());
        malformed(V001Session.History.class,replace(encode(history),"bars",node("LIST",encode(new Vix(20,at,at,true)))));
        var cause=new V001Session.LifecycleCause("E",null,null,null,null);
        malformed(V001Session.LifecycleCause.class,replace(encode(cause),"event",encode(new Vix(20,at,at,true))));
    }

    @Test void existingNullableComponentsAndActualPolymorphicValuesRemainSupported() {
        var timer=new V002Session.Timer("GRID_CUTOFF",null);
        assertEquals(timer,decode(encode(timer),V002Session.Timer.class));
        var fee=new V002Session.FillFee("fixture",null,at,Evidence.CONTROLLED);
        assertEquals(fee,decode(encode(fee),V002Session.FillFee.class));
        var series=new Valuations.Series("fixture",day.date());
        var leg=new Valuations.Leg(series,OptionType.PUT,BigDecimal.valueOf(100));
        var fill=new FillLedger.Fill<>("fixture",1,leg,-1,BigDecimal.ONE,at);
        var report=new Execution.Report(1,1,Execution.Status.WORKING,at,at,List.of(fill),null,null);
        var cause=new V001Session.LifecycleCause("E",null,report,null,null);
        assertEquals(cause,decode(encode(cause),V001Session.LifecycleCause.class));
        malformed(FillLedger.Fill.class,replace(encode(fill),"contract",encode(series)));
        malformed(Valuations.Leg.class,replace(encode(leg),"strike",encode(new BigDecimal("100.00"))));
        var names=new ArrayList<>(encode(timer).fields());
        java.util.Collections.reverse(names);
        malformed(V002Session.Timer.class,new Node("RECORD",V002Session.Timer.class.getTypeName(),null,names,encode(timer).children()));
    }

    @Test void typedMapPathUsesAuthoritativeGraphAndRejectsIncompatibleValueType() {
        var series=new Valuations.Series("fixture",day.date());
        var leg=new Valuations.Leg(series,OptionType.PUT,BigDecimal.valueOf(100));
        var value=new Valuations.Value(new BigDecimal("1.20"),at,true);
        var snapshot=new Valuations.Snapshot(at,at,Valuations.Source.MODEL,Map.of(),Map.of(leg,value),"fixture");
        var stored=stored(Valuations.Snapshot.class,encode(snapshot));
        assertEquals(Map.of(leg,value),stored.readKeyedMap("input.legValues",Valuations.Leg.class,Valuations.Value.class,mapper));
        assertThrows(IllegalArgumentException.class,() ->
                stored.readKeyedMap("input.legValues",Valuations.Leg.class,String.class,mapper));
        assertEquals(V002Journal.ReconstructionStatus.INCOMPATIBLE_TYPE,stored(String.class,encode(1)).reconstructionStatus(String.class));
    }

    @Test void legacyDecoderAvailabilityDoesNotClaimReconstruction() {
        var old=new V002Journal.StoredRecord(1,V002Journal.Requirement.R6,at,null,null,null,Evidence.CONTROLLED,
                V002Journal.SupplementIdentity.class.getName(),mapper.createObjectNode().put("supplement","fixture")
                .put("specificationCommit","fixture"),List.of(),1);
        assertEquals(V002Journal.ReconstructionStatus.LEGACY_DECODER_AVAILABLE,
                old.reconstructionStatus(V002Journal.SupplementIdentity.class));
        assertEquals(V002Journal.ReconstructionStatus.CAPTURE_LIMITED,
                old.reconstructionStatus(V002Journal.SupplementIdentity.class,mapper));
    }

    private SourceEnvelope.Captured envelope() {
        return SourceEnvelope.capture(V002Journal.Requirement.R1,"fixture",at,1L,Evidence.CONTROLLED,null,"original");
    }
    private V002Journal.Identity identity() {
        return new V002Journal.Identity("V002","r5",V002Session.SOURCE_COMMIT,"fixture","fixture",Map.of(),
                Variant.E0_F,V002Journal.effectiveParameters());
    }
    private V002Session session(V002Journal journal) {
        return new V002Session(new SessionContext(day,LocalTime.of(16,0),null,"fixture"),identity(),Evidence.CONTROLLED,
                new Designation(null,null,null,Evidence.CONTROLLED),List.of(),null,new Execution() {
                    @Override public void submit(Order order) { fail("No execution expected"); }
                    @Override public void cancel(Order order,Instant requested) { fail("No execution expected"); }
                },journal);
    }

    @Test void parserFailureWithIntactRecordingPreservesCleanSessionBoundary() {
        var journal=new V002Journal();
        var session=session(journal);
        var rejected=new IllegalArgumentException("parser rejection");
        assertSame(rejected,assertThrows(IllegalArgumentException.class,() -> SourceEnvelope.receipt(journal,envelope(),() -> { throw rejected; })));
        assertEquals(SourceEnvelope.FailurePhase.PARSER_FAILED_RECORDED,SourceEnvelope.failureEvidence(rejected).phase());
        assertNull(journal.envelopeIntegrityCause());
        assertNull(session.completedWatermark());
        var good=SourceEnvelope.receipt(journal,envelope(),() -> null);
        assertEquals("UNPROJECTED",((SourceEnvelope.Projection)journal.records().getLast().input()).disposition());
        session.advanceTo(at,List.of(good));
        assertEquals(at,session.completedWatermark());
        assertEquals(V002Session.RunStatus.ACTIVE,session.runStatus());
    }

    @Test void missingEnvelopeSequenceIsCleanRejectionBeforeParser() {
        var journal=new V002Journal();
        var session=session(journal);
        var missing=SourceEnvelope.capture(V002Journal.Requirement.R1,"fixture",at,null,Evidence.CONTROLLED,null,"original");
        var parsed=new AtomicBoolean();
        var failure=assertThrows(IllegalArgumentException.class,() -> SourceEnvelope.receipt(journal,missing,() -> {
            parsed.set(true); return null;
        }));
        assertFalse(parsed.get());
        assertEquals(SourceEnvelope.FailurePhase.ENVELOPE_REJECTED_RECORDED,SourceEnvelope.failureEvidence(failure).phase());
        assertNull(journal.envelopeIntegrityCause());
        assertEquals(V002Session.RunStatus.ACTIVE,session.runStatus());
        assertNull(session.completedWatermark());
    }

    @Test void captureAppendFailureNeverCallsParserAndStickyIntegrityPreventsAdvance() {
        var journal=new V002Journal();
        var session=session(journal);
        var failure=new IllegalStateException("capture append failed");
        var parsed=new AtomicBoolean();
        journal.controlledAppendProbe(record -> { if (record.input() instanceof SourceEnvelope.Captured) throw failure; });
        assertSame(failure,assertThrows(IllegalStateException.class,() -> SourceEnvelope.receipt(journal,envelope(),() -> {
            parsed.set(true); return null;
        })));
        assertFalse(parsed.get());
        assertEquals(SourceEnvelope.FailurePhase.CAPTURE_APPEND_FAILED,SourceEnvelope.failureEvidence(failure).phase());
        assertSame(failure,journal.envelopeIntegrityCause());
        assertEquals(V002Session.RunStatus.TECHNICALLY_INCOMPLETE,session.runStatus());
        assertThrows(IllegalStateException.class,() -> session.advanceTo(at,List.of()));
        assertNull(session.completedWatermark());
        assertNotNull(session.quarantine());
    }

    private static final class NoSuppressionFailure extends RuntimeException {
        NoSuppressionFailure() { super("recording failure",null,false,false); }
    }

    @Test void recordingEvidenceSurvivesExceptionWithSuppressionDisabled() {
        var journal=new V002Journal();
        var session=session(journal);
        var failure=new NoSuppressionFailure();
        journal.controlledAppendProbe(record -> { if (record.input() instanceof SourceEnvelope.Captured) throw failure; });
        assertSame(failure,assertThrows(NoSuppressionFailure.class,() -> SourceEnvelope.receipt(journal,envelope(),() -> null)));
        assertEquals(0,failure.getSuppressed().length);
        assertEquals(SourceEnvelope.FailurePhase.CAPTURE_APPEND_FAILED,journal.envelopeFailureEvidence(failure).phase());
        assertThrows(IllegalStateException.class,() -> session.advanceTo(at,List.of()));
        assertTrue(journal.records().stream().anyMatch(r -> r.input() instanceof SourceEnvelope.FailureEvidence e
                && e.phase()==SourceEnvelope.FailurePhase.CAPTURE_APPEND_FAILED));
    }

    @Test void parserFailureAndRecordingFailureRetainOriginalAndSecondaryCause() {
        var journal=new V002Journal();
        var session=session(journal);
        var parser=new IllegalArgumentException("parser");
        var recording=new IllegalStateException("failure append");
        journal.controlledAppendProbe(record -> { if (record.input() instanceof SourceEnvelope.Projection) throw recording; });
        assertSame(parser,assertThrows(IllegalArgumentException.class,() -> SourceEnvelope.receipt(journal,envelope(),() -> { throw parser; })));
        assertSame(recording,parser.getSuppressed()[0]);
        assertEquals(SourceEnvelope.FailurePhase.PARSER_FAILURE_APPEND_FAILED,SourceEnvelope.failureEvidence(parser).phase());
        assertEquals(V002Session.RunStatus.TECHNICALLY_INCOMPLETE,session.runStatus());
        assertThrows(IllegalStateException.class,() -> session.advanceTo(at,List.of()));
    }

    @Test void projectionResultAppendFailureDoesNotDeliverReceipt() {
        var journal=new V002Journal();
        var session=session(journal);
        var failure=new IllegalStateException("projection append");
        journal.controlledAppendProbe(record -> { if (record.input() instanceof SourceEnvelope.Projection) throw failure; });
        assertSame(failure,assertThrows(IllegalStateException.class,() -> SourceEnvelope.receipt(journal,envelope(),() -> new Vix(20,at,at,true))));
        var evidence=SourceEnvelope.failureEvidence(failure);
        assertEquals(SourceEnvelope.FailurePhase.PROJECTION_RESULT_APPEND_FAILED,evidence.phase());
        assertNotNull(evidence.attemptedProjection());
        assertNull(journal.lastReceiptSequence());
        assertThrows(IllegalStateException.class,() -> session.advanceTo(at,List.of()));
        assertNull(session.closure());
    }

    private HistoricalRunConfig controlledConfig() {
        return HistoricalRunConfig.candidate(new HistoricalRunConfig.Fees(HistoricalRunConfig.FeeKind.EXPLICIT_ZERO,
                BigDecimal.ZERO,"controlled"),new HistoricalRunConfig.Model("controlled supplied marks",
                new com.tradeevo.pricing.TimeParams(LocalTime.of(9,30),LocalTime.of(16,0),252,390),
                new com.tradeevo.pricing.BlackScholesParams(1,0,1,1,0,0,0,0,0,0)));
    }

    @Test void unschedulableControlledInputPreservesOriginalWithoutInventedTimeOrSequence() {
        var journal=new V002Journal();
        var failure=assertThrows(IllegalArgumentException.class,() ->
                new ControlledRun(new SessionContext(day,LocalTime.of(16,0),null,"fixture"),identity(),
                        new Designation(null,null,null,Evidence.CONTROLLED),List.of(),null,new Valuations.Series("fixture",day.date()),
                        controlledConfig(),List.of(),List.of(new ControlledRun.Input(null,1,"unschedulable",null)),journal));
        var evidence=SourceEnvelope.failureEvidence(failure);
        assertEquals(SourceEnvelope.FailurePhase.ENVELOPE_REJECTED_RECORDED,evidence.phase());
        assertEquals("unschedulable",evidence.envelope().original());
        assertNull(evidence.envelope().visibleAt());
        assertNull(evidence.envelope().runtimeSequence());
        assertNull(journal.lastReceiptSequence());
        assertNull(journal.envelopeIntegrityCause());
    }

    @Test void controlledDriverRetainsFailedEnvelopeBeforeSimulatorAndDoesNotAdvanceAgain() {
        var journal=new V002Journal();
        var run=new ControlledRun(new SessionContext(day,LocalTime.of(16,0),null,"fixture"),identity(),
                new Designation(null,null,null,Evidence.CONTROLLED),List.of(),null,new Valuations.Series("fixture",day.date()),
                controlledConfig(),List.of(),List.of(new ControlledRun.Input(at,1,"original",null)),journal);
        var failure=new IllegalStateException("capture append failed");
        journal.controlledAppendProbe(record -> { if (record.input() instanceof SourceEnvelope.Captured) throw failure; });
        assertSame(failure,assertThrows(IllegalStateException.class,() -> run.advanceTo(at)));
        var evidence=run.lastDriverFailure();
        assertEquals("CURRENT_WINDOW_BEFORE_SIMULATOR",evidence.applicationBoundary());
        assertEquals(SourceEnvelope.FailurePhase.CAPTURE_APPEND_FAILED,evidence.envelopeFailure().phase());
        assertEquals("original",evidence.envelopeFailure().envelope().original());
        assertTrue(evidence.simulatorReports().isEmpty());
        assertNull(run.session().completedWatermark());
        assertEquals(V002Session.RunStatus.TECHNICALLY_INCOMPLETE,run.session().runStatus());
        assertThrows(IllegalStateException.class,() -> run.advanceTo(at.plusSeconds(1)));
    }

    @Test void simulatorReturnedFillIsRetainedWhenEnvelopeRecordingFailsBeforeSessionApplication() {
        var journal=new V002Journal();
        var series=new Valuations.Series("fixture",day.date());
        var pair=new Valuations.Pair(series,com.tradeevo.pricing.SpreadDirection.BULL_PUT,
                BigDecimal.valueOf(5950),BigDecimal.valueOf(5940));
        var shortLeg=new Valuations.Leg(series,OptionType.PUT,pair.shortStrike());
        var longLeg=new Valuations.Leg(series,OptionType.PUT,pair.longStrike());
        List<ControlledRun.Input> inputs=new ArrayList<>();
        long sequence=0;
        for (int slot=1;slot<=12;slot++) {
            Instant end=end(day,slot), visible=end.plusSeconds(20);
            var bar=new Delivery(end,visible,6000,6001,5999,6000,true);
            var vix=new Vix(14.02,end,visible,true);
            inputs.add(new ControlledRun.Input(visible,++sequence,bar,bar));
            inputs.add(new ControlledRun.Input(visible,++sequence,vix,vix));
        }
        Instant listed=day.at(LocalTime.of(10,29));
        var listing=new Valuations.Listing(series,OptionType.PUT,java.util.Set.of(pair.shortStrike(),pair.longStrike()),listed);
        inputs.add(new ControlledRun.Input(listed,++sequence,listing,listing));
        Instant marked=day.at(LocalTime.of(10,30,20));
        var snapshot=new Valuations.Snapshot(marked,marked,Valuations.Source.MODEL,
                Map.of(pair,new Valuations.Value(new BigDecimal("1.20"),marked,true)),
                Map.of(shortLeg,new Valuations.Value(new BigDecimal("2.00"),marked,true),
                        longLeg,new Valuations.Value(new BigDecimal("0.80"),marked,true)),"fixture");
        inputs.add(new ControlledRun.Input(marked,++sequence,snapshot,snapshot));
        var run=new ControlledRun(new SessionContext(day,LocalTime.of(16,0),null,"fixture"),identity(),
                new Designation(null,null,null,Evidence.CONTROLLED),List.of(),null,series,
                controlledConfig(),List.of(snapshot),inputs,journal);
        run.advanceTo(cutoff(day,12));
        assertEquals(V001Session.State.ENTRY_PENDING,run.session().state());
        var failure=new IllegalStateException("X1 capture unavailable");
        journal.controlledAppendProbe(record -> {
            if (record.input() instanceof SourceEnvelope.Captured c && c.category()==V002Journal.Requirement.R8) throw failure;
        });
        Instant reportAt=day.at(LocalTime.of(10,31,2));
        assertSame(failure,assertThrows(IllegalStateException.class,() -> run.advanceTo(reportAt)));
        var evidence=run.lastDriverFailure();
        assertEquals("SIMULATOR_RETURNED_BEFORE_SESSION_APPLICATION",evidence.applicationBoundary());
        assertEquals(1,evidence.simulatorReports().size());
        assertEquals(Execution.Status.FILLED,evidence.simulatorReports().getFirst().status());
        assertEquals(2,evidence.simulatorReports().getFirst().fills().size());
        assertEquals(evidence.simulatorReports().getFirst(),evidence.envelopeFailure().envelope().original());
        assertEquals(V001Session.State.ENTRY_PENDING,run.session().state());
        assertNull(run.session().closure());
        assertEquals(V002Session.RunStatus.TECHNICALLY_INCOMPLETE,run.session().runStatus());
        assertThrows(IllegalStateException.class,() -> run.advanceTo(reportAt.plusSeconds(1)));
    }

    @Test void swallowedNestedEnvelopeRecordingFailureCannotReturnUsableReceipt() {
        var journal=new V002Journal();
        var session=session(journal);
        journal.controlledAppendProbe(record -> {
            if (record.input() instanceof SourceEnvelope.Captured c && "nested".equals(c.source()))
                throw new IllegalStateException("nested failure");
        });
        assertThrows(IllegalStateException.class,() -> SourceEnvelope.receipt(journal,envelope(),() -> {
            var nested=SourceEnvelope.capture(V002Journal.Requirement.R1,"nested",at,2L,Evidence.CONTROLLED,null,"nested");
            try { SourceEnvelope.receipt(journal,nested,() -> null); } catch (IllegalStateException ignored) { }
            return new Vix(20,at,at,true);
        }));
        assertNotNull(journal.envelopeIntegrityCause());
        assertThrows(IllegalStateException.class,() -> session.advanceTo(at,List.of()));
        assertNull(session.completedWatermark());
    }
}
