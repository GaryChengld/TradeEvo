package com.tradeevo.strategies.spxv002;

import java.time.LocalDate;
import java.time.LocalTime;
import java.util.List;
import java.util.Map;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.tradeevo.pricing.SpreadDirection;
import com.tradeevo.strategies.spxv001.SessionInputs.BarCheck;
import com.tradeevo.strategies.spxv001.SessionInputs.BarStatus;
import com.tradeevo.strategies.spxv001.SessionInputs.CalendarDay;
import com.tradeevo.strategies.spxv001.SessionInputs.Day;
import com.tradeevo.strategies.spxv002.V002Inputs.Evidence;
import com.tradeevo.strategies.spxv002.V002Inputs.Variant;
import org.junit.jupiter.api.Test;

import static com.tradeevo.strategies.spxv002.V002Inputs.*;
import static org.junit.jupiter.api.Assertions.*;

/** Generic engineering fixtures for receipt and diagnostic contracts; no research data. */
class V002Batch1PreparationTest {
    private final CalendarDay day = new CalendarDay(LocalDate.of(2000,1,3),Day.NORMAL);

    @Test void journalLinksRawReceiptAndRuntimeOrderWithoutLosingOriginal() {
        var payload = new ObjectMapper().createObjectNode().put("value",17);
        var receipt = new V002Session.Receipt(day.at(LocalTime.of(10,0)),1L,Evidence.CONTROLLED,
                payload,null,null,V002Journal.Requirement.R1);
        var journal = new V002Journal();
        journal.recordReceipt(receipt,V002Journal.ProjectionStatus.UNPROJECTED,"controlled fixture");
        payload.put("value",99);
        assertEquals(List.of(V002Journal.Requirement.R1,V002Journal.Requirement.R2),
                journal.records().stream().map(V002Journal.Record::requirement).toList());
        for (var record : journal.records()) {
            assertEquals(1L,record.runtimeSequence());
            var audit = (V002Journal.ReceiptAudit) record.input();
            var copy = (ObjectNode) audit.receipt().original();
            assertEquals(17,copy.get("value").intValue());
            copy.put("value",100);
            assertEquals(17,((ObjectNode) audit.receipt().original()).get("value").intValue());
        }
    }

    @Test void archiveProjectionRetainsRawRowsAndUsesModeledReceiptIdentity() throws Exception {
        var payload = new ObjectMapper().readTree("""
                {"market_data":{"spx":{"candles_5m":[
                {"t":"09:30","o":100,"h":103,"l":98,"c":101},
                {"t":"16:00","o":101,"h":102,"l":100,"c":101}
                ]},"other_indexes_history":[
                {"time":"09:35","vix":20,"add":12},
                {"time":"09:36","vix":21,"add":null}
                ]}}
                """);
        var journal = new V002Journal();
        var projected = HistoricalObservations.project(payload,day,journal,Evidence.CONTROLLED);
        assertEquals(1,projected.history().bars().size());
        assertEquals(1,projected.addRows().size());
        var inputs = ControlledRun.historicalMarketInputs(projected);
        assertEquals(3,inputs.size());
        assertTrue(inputs.stream().allMatch(i -> i.evidence() == Evidence.MODELED));
        assertEquals(0,((HistoricalObservations.ArchiveSource) inputs.getFirst().original()).ordinal());
        assertTrue(journal.records().stream().map(V002Journal.Record::input)
                .filter(HistoricalObservations.ModeledInput.class::isInstance)
                .map(HistoricalObservations.ModeledInput.class::cast)
                .anyMatch(i -> "CLOSE_BOUNDARY_EXCLUDED".equals(i.disposition())));
        assertTrue(journal.records().stream().map(V002Journal.Record::input)
                .filter(HistoricalObservations.ModeledInput.class::isInstance)
                .map(HistoricalObservations.ModeledInput.class::cast)
                .anyMatch(i -> "NO_NUMERIC_OBSERVATION".equals(i.disposition())));
    }

    @Test void failedGlobalGateLeavesBothSidesExplicitlyUnevaluated() {
        var bars = List.of(new BarCheck(end(day,1),BarStatus.MISSING,cutoff(day,1),null));
        var decision = TradingDecisions.enter(Variant.E0_F,day.date(),1,1,cutoff(day,1),bars,null,null,
                Map.of(),Map.of(),List.of(),() -> fail("valuation must not be requested"),List.of(),null);
        assertNull(decision.selected());
        assertEquals("FAIL",decision.globalSteps().get(1).status());
        assertEquals("NO_TRADE_DATA_GAP",decision.reason());
        for (var side : SpreadDirection.values()) {
            assertEquals(4,decision.sideSteps().get(side).size());
            assertTrue(decision.sideSteps().get(side).stream().allMatch(s -> "NOT_EVALUABLE".equals(s.status())));
        }
        assertTrue(decision.authorizationSteps().stream().allMatch(s -> "NOT_EVALUABLE".equals(s.status())));
    }

    @Test void malformedEnvelopeRetainsEvidenceWithoutInventingVisibility() {
        var journal = new V002Journal();
        var payload = new ObjectMapper().createObjectNode().put("value",18);
        var failed = new V002Session.Receipt(null,3L,Evidence.CONTROLLED,payload,null,null,V002Journal.Requirement.R1);
        journal.recordEnvelopeFailure(failed,day.at(LocalTime.of(10,0)),"missing visibility");
        assertEquals(2,journal.records().size());
        assertTrue(journal.records().stream().allMatch(r -> r.visibleAt() == null));
        assertEquals(List.of(1L,2L),journal.records().stream().map(V002Journal.Record::ordinal).toList());
        var good = new V002Session.Receipt(day.at(LocalTime.of(10,0)),3L,Evidence.CONTROLLED,payload,null,
                null,V002Journal.Requirement.R1);
        journal.recordReceipt(good,V002Journal.ProjectionStatus.UNPROJECTED,null);
        assertEquals(4,journal.records().size());
    }

    @Test void standaloneRawJournalPayloadIsDefensivelyCopied() {
        var journal = new V002Journal();
        var payload = new ObjectMapper().createObjectNode().put("value",18);
        journal.append(V002Journal.Requirement.R1,null,null,null,null,Evidence.CONTROLLED,payload);
        payload.put("value",20);
        ((ObjectNode) journal.records().getFirst().input()).put("value",21);
        assertEquals(18,((ObjectNode) journal.records().getFirst().input()).get("value").intValue());
    }

    @Test void rejectedWindowRecordsIndividualAndWithheldReceiptsAndRetry() {
        var journal = new V002Journal();
        var execution = new com.tradeevo.strategies.spxv001.Execution() {
            @Override public void submit(Order order) { fail("No orders expected"); }
            @Override public void cancel(Order order,java.time.Instant requested) { fail("No cancel expected"); }
        };
        var session = new V002Session(new SessionContext(day,LocalTime.of(16,0),null,"controlled"),
                new V002Journal.Identity(V002Session.VERSION,V002Session.REVISION,V002Session.SOURCE_COMMIT,
                        "controlled","controlled",Map.of(),Variant.E0_F,V002Journal.effectiveParameters()),
                Evidence.CONTROLLED,new Designation(null,null,null,Evidence.CONTROLLED),List.of(),null,execution,journal);
        var at = day.at(LocalTime.of(9,31));
        var good = new V002Session.Receipt(at,1,Evidence.CONTROLLED,"a",null);
        var bad = new V002Session.Receipt(null,2,Evidence.CONTROLLED,"b",null);
        assertThrows(IllegalArgumentException.class,() -> session.advanceTo(at,List.of(good,bad)));
        assertTrue(session.snapshots().isEmpty());
        var failed = journal.records().stream().filter(r -> r.requirement() == V002Journal.Requirement.R2)
                .map(V002Journal.Record::input).filter(V002Journal.EnvelopeFailure.class::isInstance)
                .map(V002Journal.EnvelopeFailure.class::cast).toList();
        assertEquals(2,failed.size());
        assertEquals(failed.get(0).attemptOrdinal(),failed.get(1).attemptOrdinal());
        assertEquals(List.of(0,1),failed.stream().map(V002Journal.EnvelopeFailure::windowIndex).toList());
        assertFalse(failed.get(0).individuallyRejected());
        assertTrue(failed.get(1).individuallyRejected());
        assertEquals("MISSING_RUNTIME_VISIBILITY",failed.get(1).reason());
        session.advanceTo(at,List.of(good));
        assertEquals(1,journal.records().stream().filter(r -> r.requirement() == V002Journal.Requirement.R2)
                .filter(r -> r.input() instanceof V002Journal.ReceiptAudit).count());
    }

    @Test void nestedRawCollectionsAndArrayCopiesRemainIndependent() {
        var journal = new V002Journal();
        byte[] bytes = {1,2};
        var json = new ObjectMapper().createObjectNode().put("value",10);
        var list = new java.util.ArrayList<Object>(List.of(bytes,json));
        journal.append(V002Journal.Requirement.R1,null,null,null,null,Evidence.CONTROLLED,Map.of("data",list));
        bytes[0] = 9;
        json.put("value",20);
        list.clear();
        var stored = (List<?>) journal.inputAt(1,Map.class).get("data");
        assertArrayEquals(new byte[]{1,2},(byte[]) stored.get(0));
        assertEquals(10,((ObjectNode) stored.get(1)).get("value").intValue());
        ((byte[]) stored.get(0))[0] = 8;
        ((ObjectNode) stored.get(1)).put("value",30);
        var again = (List<?>) journal.inputAt(1,Map.class).get("data");
        assertArrayEquals(new byte[]{1,2},(byte[]) again.get(0));
        assertEquals(10,((ObjectNode) again.get(1)).get("value").intValue());
    }

    @Test void durableJournalRetainsTypeAndOrdinal(@org.junit.jupiter.api.io.TempDir java.nio.file.Path directory) {
        var journal = new V002Journal();
        var mapper = new ObjectMapper().findAndRegisterModules();
        var store = new com.tradeevo.store.RunArtifactStore(directory,mapper);
        journal.append(V002Journal.Requirement.R1,null,null,null,null,Evidence.CONTROLLED,mapper.createObjectNode().put("value",19));
        var identity = new V002Journal.SupplementIdentity("controlled","controlled-source");
        journal.append(V002Journal.Requirement.R6,null,null,null,null,Evidence.CONTROLLED,identity);
        journal.save(store,"controlled-run","journal");
        var stored = V002Journal.read(store,"controlled-run","journal").getFirst();
        assertEquals(1L,stored.ordinal());
        assertEquals(ObjectNode.class.getName(),stored.inputType());
        assertEquals(19,stored.input().get("value").intValue());
        assertEquals(identity,V002Journal.readAt(store,"controlled-run","journal",2)
                .readInput(V002Journal.SupplementIdentity.class,mapper));
        assertThrows(com.tradeevo.core.error.ConflictException.class,() -> journal.save(store,"controlled-run","journal"));
    }

    @Test void failedLifecycleWindowRetainsAttemptAndActualWatermarks() {
        var journal = new V002Journal();
        var execution = new com.tradeevo.strategies.spxv001.Execution() {
            @Override public void submit(Order order) { fail("No orders expected"); }
            @Override public void cancel(Order order,java.time.Instant requested) { fail("No cancel expected"); }
        };
        var session = new V002Session(new SessionContext(day,LocalTime.of(16,0),null,"controlled"),
                new V002Journal.Identity(V002Session.VERSION,V002Session.REVISION,V002Session.SOURCE_COMMIT,
                        "controlled","controlled",Map.of(),Variant.E0_F,V002Journal.effectiveParameters()),
                Evidence.CONTROLLED,new Designation(null,null,null,Evidence.CONTROLLED),List.of(),null,execution,journal);
        var at = day.at(LocalTime.of(9,31));
        var event = new com.tradeevo.strategies.spxv001.Execution.Report(1,99,
                com.tradeevo.strategies.spxv001.Execution.Status.WORKING,at,at,List.of(),null,null);
        var receipt = new V002Session.Receipt(at,1,Evidence.CONTROLLED,event,event);
        assertThrows(IllegalArgumentException.class,() -> session.advanceTo(at,List.of(receipt)));
        var failure = session.lastIncompleteAdvance();
        assertEquals(V002Session.AdvanceStage.LIFECYCLE,failure.stage());
        assertEquals(1,failure.journaledReceipts());
        assertEquals(at,failure.forwardWatermark());
        assertNull(failure.sessionWatermark());
        assertNull(failure.lifecycleWatermark());
        assertEquals(event,failure.attempt().receipts().getFirst().original());
        assertTrue(journal.records().stream().anyMatch(r -> r.input().equals(failure)));
    }

    @Test void cyclicAndIdentityKeyedPayloadsAreExplicitlyCaptured() {
        var self = new java.util.ArrayList<Object>();
        self.add(self);
        var copied = (List<?>) RecordedPayload.copy(self);
        assertEquals("CYCLIC_REFERENCE_NOT_LOSSLESS",((RecordedPayload.OpaqueCapture) copied.getFirst()).captureStatus());
        var identityMap = new java.util.IdentityHashMap<Object,Object>();
        identityMap.put(new String("same"),1);
        identityMap.put(new String("same"),2);
        var captured = (RecordedPayload.ContainerCapture) RecordedPayload.copy(identityMap);
        assertEquals("MAP_KEY_IDENTITY_NOT_RETAINED",captured.captureStatus());
        assertEquals(2,captured.elements().size());
    }

    @Test void durableJournalDistinguishesDirectDecodersAndStructuredDomainKeys(
            @org.junit.jupiter.api.io.TempDir java.nio.file.Path directory) {
        var journal = new V002Journal();
        var mapper = new ObjectMapper().findAndRegisterModules();
        var store = new com.tradeevo.store.RunArtifactStore(directory,mapper);
        var key = new NativeKey(new byte[]{0,1,2});
        journal.append(V002Journal.Requirement.R1,null,null,null,null,Evidence.CONTROLLED,key);
        var series = new com.tradeevo.strategies.spxv001.Valuations.Series("fixture",day.date());
        var leg = new com.tradeevo.strategies.spxv001.Valuations.Leg(series,com.tradeevo.pricing.OptionType.PUT,
                new java.math.BigDecimal("100"));
        var at = day.at(LocalTime.of(10,0));
        var snapshot = new com.tradeevo.strategies.spxv001.Valuations.Snapshot(at,at,
                com.tradeevo.strategies.spxv001.Valuations.Source.MODEL,Map.of(),
                Map.of(leg,new com.tradeevo.strategies.spxv001.Valuations.Value(java.math.BigDecimal.ONE,at,true)),"controlled");
        journal.append(V002Journal.Requirement.R7,at,null,null,null,Evidence.CONTROLLED,snapshot);
        journal.save(store,"controlled-run","mixed");
        assertEquals(key,V002Journal.readAt(store,"controlled-run","mixed",1).readInput(NativeKey.class,mapper));
        var stored = V002Journal.readAt(store,"controlled-run","mixed",2);
        assertThrows(IllegalArgumentException.class,() -> stored.readInput(snapshot.getClass(),mapper));
        var map = stored.structuredMaps().stream().filter(m -> m.path().equals("input.legValues")).findFirst().orElseThrow();
        assertEquals("fixture",map.entries().getFirst().key().path("series").path("id").asText());
        assertEquals(100,map.entries().getFirst().key().path("strike").asInt());
        assertEquals(1,map.entries().getFirst().value().path("points").asInt());
    }

    @Test void sharedEarlyCloseTransitionAuditDoesNotChangeOutcome() {
        var calendar = new CalendarDay(day.date(),Day.EARLY_CLOSE);
        var execution = new com.tradeevo.strategies.spxv001.Execution() {
            @Override public void submit(Order order) { fail("No orders expected"); }
            @Override public void cancel(Order order,java.time.Instant requested) { fail("No cancel expected"); }
        };
        var audits = new java.util.ArrayList<com.tradeevo.strategies.spxv001.V001Session.LifecycleAudit>();
        var policy = new com.tradeevo.strategies.spxv001.V001Session.GridPolicy() {
            @Override public LocalTime lastEntry() { return LocalTime.NOON; }
            @Override public LocalTime lastGrid() { return LocalTime.of(15,45); }
            @Override public java.math.BigDecimal selectionCap() { return java.math.BigDecimal.ONE; }
            @Override public Directive evaluate(LocalTime nominal,java.time.Instant cutoff,
                    com.tradeevo.strategies.spxv001.V001Session.State state,
                    com.tradeevo.strategies.spxv001.V001Session.Position position,
                    com.tradeevo.strategies.spxv001.V001Session.History history,List<BarCheck> bars) {
                throw new AssertionError("Early-close policy must not evaluate");
            }
            @Override public void lifecycleAudit(com.tradeevo.strategies.spxv001.V001Session.LifecycleAudit audit) { audits.add(audit); }
        };
        var history = new com.tradeevo.strategies.spxv001.V001Session.History(List.of(),List.of(),List.of(),List.of());
        var plain = new com.tradeevo.strategies.spxv001.V001Session(calendar,
                com.tradeevo.strategies.spxv001.Valuations.Source.MODEL,execution);
        var observed = new com.tradeevo.strategies.spxv001.V001Session(calendar,
                com.tradeevo.strategies.spxv001.Valuations.Source.MODEL,execution,policy);
        var at = cutoff(calendar,1);
        assertEquals(plain.advanceTo(at,history,List.of()),observed.advanceTo(at,history,List.of()));
        assertEquals(List.of(new com.tradeevo.strategies.spxv001.V001Session.StateTransition(
                com.tradeevo.strategies.spxv001.V001Session.State.OBSERVE,
                com.tradeevo.strategies.spxv001.V001Session.State.DONE_NO_TRADE)),audits.getFirst().transitions());
        assertEquals(plain.state(),observed.state());
    }
}
