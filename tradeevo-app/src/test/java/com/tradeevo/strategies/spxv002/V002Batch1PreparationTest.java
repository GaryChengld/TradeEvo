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
}
