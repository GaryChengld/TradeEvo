package com.tradeevo.strategies.spxv002;

import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalTime;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Map;
import java.util.Set;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.tradeevo.execution.FillLedger;
import com.tradeevo.pricing.OptionType;
import com.tradeevo.pricing.SpreadDirection;
import com.tradeevo.store.RunArtifactStore;
import com.tradeevo.strategies.spxv001.Execution;
import com.tradeevo.strategies.spxv001.SessionInputs.*;
import com.tradeevo.strategies.spxv001.V001Session;
import com.tradeevo.strategies.spxv001.Valuations.*;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import static com.tradeevo.strategies.spxv002.V002Inputs.*;
import static org.junit.jupiter.api.Assertions.*;

/** Supplemental engineering fixtures, not frozen acceptance examples. O1 source only. */
class V002CategoryARecordingPreparationTest {
    private final CalendarDay day = new CalendarDay(LocalDate.of(2000,1,3),Day.NORMAL);
    private final Instant at = day.at(LocalTime.of(10,0));

    @Test void rawEnvelopeFailureRetainsOriginalBeforeParserAndNoAcceptedReceipt() {
        var journal = new V002Journal();
        var raw = new ObjectMapper().createObjectNode().put("fixture",7);
        var capture = SourceEnvelope.capture(V002Journal.Requirement.R7,"fixture-provider",at,1L,Evidence.CONTROLLED,null,raw);
        raw.put("fixture",99);
        var failure = new IllegalArgumentException("invalid listing");
        assertSame(failure,assertThrows(IllegalArgumentException.class,() ->
                SourceEnvelope.receipt(journal,capture,() -> { throw failure; })));
        assertEquals(7,((ObjectNode) journal.inputAt(1,SourceEnvelope.Captured.class).original()).get("fixture").asInt());
        var outcome = journal.inputAt(2,SourceEnvelope.Projection.class);
        assertEquals(1L,outcome.captureOrdinal());
        assertEquals("PROJECTION_FAILED",outcome.disposition());
        assertNull(journal.lastReceiptSequence());
    }

    @Test void typedReceiptAndNestedDecisionGraphRetainExactEvidence(@TempDir java.nio.file.Path dir) throws Exception {
        var journal = new V002Journal();
        var mapper = new ObjectMapper().findAndRegisterModules();
        var raw = mapper.createObjectNode().put("value",new BigDecimal("0.000000000000000000123456789"));
        raw.put("binary",new byte[]{1,2,3});
        var receipt = new V002Session.Receipt(at,1,Evidence.CONTROLLED,raw,new Vix(20,at,at,true),null,V002Journal.Requirement.R1);
        journal.recordReceipt(receipt,V002Journal.ProjectionStatus.PROJECTED,null);
        var snapshot = new V002Session.DecisionSnapshot(LocalTime.of(10,0),at,1,5.0,null,null,
                List.of(),null,null,List.of(),List.of(),List.of(),null,Map.of(),null,null,null,"fixture",
                V001Session.State.SEEK,null,null);
        var id = new V002Session.DecisionIdentity(new V002Session.DecisionId(day.date(),LocalTime.of(10,0),at),snapshot);
        journal.append(V002Journal.Requirement.R5,at,null,null,null,Evidence.CONTROLLED,id);
        var store = new RunArtifactStore(dir,mapper);
        journal.save(store,"fixture","recording");
        var decoded = V002Journal.readAt(store,"fixture","recording",1).readInput(V002Journal.ReceiptAudit.class,mapper);
        var retrieved = (ObjectNode) decoded.receipt().original();
        assertEquals(new BigDecimal("0.000000000000000000123456789"),retrieved.get("value").decimalValue());
        assertArrayEquals(new byte[]{1,2,3},retrieved.get("binary").binaryValue());
        retrieved.put("value",99);
        assertEquals(raw,decoded.receipt().original());
        assertEquals(id,V002Journal.readAt(store,"fixture","recording",3).readInput(V002Session.DecisionIdentity.class,mapper));
    }

    @Test void opaqueCaptureRemainsExplicitAfterRoundTrip(@TempDir java.nio.file.Path dir) {
        var journal = new V002Journal();
        var mapper = new ObjectMapper().findAndRegisterModules();
        var raw = new StringBuilder("fixture");
        var receipt = new V002Session.Receipt(at,1,Evidence.CONTROLLED,raw,null,null,V002Journal.Requirement.R1);
        journal.recordReceipt(receipt,V002Journal.ProjectionStatus.UNPROJECTED,null);
        raw.append("changed");
        var store = new RunArtifactStore(dir,mapper);
        journal.save(store,"fixture","opaque");
        var stored = V002Journal.readAt(store,"fixture","opaque",1);
        assertEquals(V002Journal.ReconstructionStatus.CAPTURE_LIMITED,stored.reconstructionStatus(V002Journal.ReceiptAudit.class));
        assertInstanceOf(RecordedPayload.OpaqueCapture.class,stored.readInput(V002Journal.ReceiptAudit.class,mapper).receipt().original());
    }

    @Test void typedMapPreservesNullKeyAndReportsConcreteCaptureLimitation(@TempDir java.nio.file.Path dir) {
        var journal = new V002Journal();
        var original = new java.util.LinkedHashMap<Object,Object>();
        original.put(null,"null-key");
        original.put("null","text-key");
        journal.append(V002Journal.Requirement.R1,at,null,null,null,Evidence.CONTROLLED,original);
        var store=new RunArtifactStore(dir,new ObjectMapper().findAndRegisterModules());
        journal.save(store,"fixture","map");
        var stored=V002Journal.readAt(store,"fixture","map",1);
        assertEquals(V002Journal.ReconstructionStatus.CAPTURE_LIMITED,stored.reconstructionStatus(original.getClass()));
        assertEquals(original,stored.readCapturedEvidence());
        assertTrue(stored.input().isArray());
    }

    @Test void tracedSharedListingGridAndSnapshotMatchUntracedFoundations() {
        var series=new Series("fixture",day.date());
        var pair=new Pair(series,SpreadDirection.BULL_PUT,BigDecimal.valueOf(95),BigDecimal.valueOf(85));
        var listing=new Listing(series,OptionType.PUT,Set.of(pair.shortStrike(),pair.longStrike(),BigDecimal.valueOf(100)),at);
        var listingTrace=new ArrayList<com.tradeevo.strategies.spxv001.EntryEvaluation.ListingTrace>();
        var selected=com.tradeevo.strategies.spxv001.EntryEvaluation.listingAt(List.of(listing),pair.side(),day.date(),at,listingTrace::add);
        assertEquals(com.tradeevo.strategies.spxv001.EntryEvaluation.listingAt(List.of(listing),pair.side(),day.date(),at),selected);
        assertEquals("SELECTED",listingTrace.getFirst().disposition());
        var grid=new ArrayList<StrikeAssessment>();
        var pairs=com.tradeevo.strategies.spxv001.Valuations.candidatePairs(listing,pair.side(),100,5,grid::add);
        assertEquals(com.tradeevo.strategies.spxv001.Valuations.candidatePairs(listing,pair.side(),100,5),pairs);
        assertEquals(List.of(pair),pairs);
        assertTrue(grid.stream().anyMatch(a -> "NOT_ADVERSE_SIDE".equals(a.disposition())));
        var snapshot=new Snapshot(at,at,Source.MODEL,Map.of(pair,new Value(BigDecimal.ONE,at,true)),Map.of(),"fixture");
        var markTrace=new ArrayList<MarkAssessment>();
        assertEquals(snapshot.mark(pair),snapshot.mark(pair,markTrace::add));
        assertEquals("DIRECT",markTrace.getFirst().disposition());
        var choices=new ArrayList<SnapshotTrace>();
        assertEquals(com.tradeevo.strategies.spxv001.Valuations.snapshotAt(List.of(snapshot),at,at,java.time.Duration.ofMinutes(1),Source.MODEL),
                com.tradeevo.strategies.spxv001.Valuations.snapshotAt(List.of(snapshot),at,at,java.time.Duration.ofMinutes(1),Source.MODEL,choices::add));
        assertEquals("SELECTED",choices.getFirst().assessments().getFirst().disposition());
    }

    @Test void nativeFixedAssignmentAndSpyRecoveryRetainEarlierEvidence() {
        var data=new ForwardObservations(day,new Designation("ADD","SPY",day.at(LocalTime.of(9,0)),Evidence.CONTROLLED),new V002Journal());
        Instant e=end(day,1);
        var key=new NativeKey(new byte[]{1});
        var add=new Reading(day.date(),Symbol.ADD,"ADD",key,e,Semantics.INSTANT,null,"a",0,null,
                Origin.AUTOMATED,ClockStatus.SYNCHRONIZED,e,e,e,1,true,BigDecimal.ONE,"1",Evidence.CONTROLLED);
        var invalid=new Reading(day.date(),Symbol.SPY,"SPY",key,e,Semantics.INTERVAL,new Interval(end(day,0),e),"v0",0,null,
                Origin.AUTOMATED,ClockStatus.SYNCHRONIZED,e,e,e,2,true,BigDecimal.ZERO,"0",Evidence.CONTROLLED);
        data.receive(List.of(add,invalid),cutoff(day,1));
        var fixed=data.addAt(1,1).forwardAssignments().getFirst();
        var pending=data.spyEvaluationAt(1);
        assertEquals("SELECTED_EQUIVALENCE_MEMBER",fixed.candidates().getFirst().disposition());
        assertEquals(ForwardObservations.SpyState.SPY_PENDING,pending.slots().getFirst().state());
        var valid=new Reading(day.date(),Symbol.SPY,"SPY",key,e,Semantics.INTERVAL,new Interval(end(day,0),e),"v1",1,"v0",
                Origin.AUTOMATED,ClockStatus.SYNCHRONIZED,e,e,e.plusSeconds(700),3,true,BigDecimal.TEN,"10",Evidence.CONTROLLED);
        data.receive(List.of(valid),cutoff(day,4));
        var recovered=data.spyEvaluationAt(4);
        assertEquals(ForwardObservations.SpyState.SPY_VALID,recovered.slots().getFirst().state());
        assertEquals(e.plusSeconds(700),recovered.slots().getFirst().decisiveAt());
        assertTrue(recovered.assessments().stream().anyMatch(a -> a.reading().sequence()==3 && "DECISIVE_VALID".equals(a.disposition())));
        assertEquals(ForwardObservations.SpyState.SPY_PENDING,pending.slots().getFirst().state());
        assertEquals(fixed,data.addAt(4,1).forwardAssignments().getFirst());
    }

    @Test void historicalSpyAssignmentsDistinguishZeroMissingConflictAndUnqualified() {
        var rows = List.of(
                new HistoricalObservations.SpyRow(1,HistoricalObservations.Match.MATCHED,BigDecimal.ZERO,"zero"),
                new HistoricalObservations.SpyRow(2,HistoricalObservations.Match.UNMATCHED,BigDecimal.ZERO,"missing"),
                new HistoricalObservations.SpyRow(3,HistoricalObservations.Match.MATCHED,BigDecimal.valueOf(10),"left"),
                new HistoricalObservations.SpyRow(3,HistoricalObservations.Match.MATCHED,BigDecimal.valueOf(11),"right"));
        var archive = new HistoricalObservations.SpyArchive("fixture",HistoricalObservations.Representation.MATCHED_ELIGIBLE,true,rows);
        var result = HistoricalObservations.evaluateSpy(day,archive,3);
        assertEquals(ForwardObservations.Pending.ONLY_INVALID,result.slots().get(0).pending());
        assertEquals("ZERO_VOLUME",result.assignments().get(0).candidates().getFirst().disposition());
        assertEquals(ForwardObservations.Pending.NO_RECORD,result.slots().get(1).pending());
        assertNull(result.assignments().get(1).candidates().getFirst().modeledVisibility());
        assertEquals(ForwardObservations.SpyState.SPY_CONFLICT,result.slots().get(2).state());
        assertEquals(List.of(2,3),result.assignments().get(2).candidates().stream().map(HistoricalObservations.SpyCandidate::rowOrdinal).toList());
        assertTrue(result.assignments().get(2).candidates().stream().allMatch(c -> "SAME_AVAILABILITY_CONFLICT".equals(c.disposition())));
        var unqualified = HistoricalObservations.evaluateSpy(day,new HistoricalObservations.SpyArchive("fixture",
                HistoricalObservations.Representation.INELIGIBLE,false,rows),3);
        assertTrue(unqualified.slots().isEmpty());
        assertTrue(unqualified.assignments().stream().flatMap(a -> a.candidates().stream())
                .allMatch(c -> c.modeledVisibility()==null && "SPY_PROVENANCE_UNVERIFIED".equals(c.disposition())));
    }

    @Test void sameEarliestSpyConflictRetainsBothActualCandidates() {
        var data=new ForwardObservations(day,new Designation("ADD","SPY",day.at(LocalTime.of(9,0)),Evidence.CONTROLLED),new V002Journal());
        Instant e=end(day,1);
        var interval=new Interval(end(day,0),e);
        var left=new Reading(day.date(),Symbol.SPY,"SPY",new NativeKey(new byte[]{1}),e,Semantics.INTERVAL,interval,
                "left",0,null,Origin.AUTOMATED,ClockStatus.SYNCHRONIZED,e,e,e,1,true,BigDecimal.TEN,"10",Evidence.CONTROLLED);
        var right=new Reading(day.date(),Symbol.SPY,"SPY",new NativeKey(new byte[]{2}),e,Semantics.INTERVAL,interval,
                "right",0,null,Origin.AUTOMATED,ClockStatus.SYNCHRONIZED,e,e,e,2,true,BigDecimal.ONE,"1",Evidence.CONTROLLED);
        data.receive(List.of(left,right),cutoff(day,1));
        var result=data.spyEvaluationAt(1);
        assertEquals(ForwardObservations.SpyState.SPY_CONFLICT,result.slots().getFirst().state());
        assertEquals(List.of(1L,2L),result.assessments().stream().filter(a -> "DECISIVE_CONFLICT".equals(a.disposition()))
                .map(a -> a.reading().sequence()).toList());
        assertNull(result.slots().getFirst().volume());
    }

    @Test void causalVixWindowExcludesLaterReceiptAndReportsInvalidVisiblePoint() {
        var selected=new Vix(20,at.minusSeconds(10),at,true);
        var invalid=new Vix(Double.NaN,at.minusSeconds(5),at,true);
        var later=new Vix(21,at,at.plusSeconds(1),true);
        var conflicts=new ArrayList<PressureEvidence.VixConflict>();
        var windows=new ArrayList<PressureEvidence.VixWindow>();
        assertEquals(selected,PressureEvidence.vixWindow(List.of(selected,invalid,later),"fixture",
                at.minusSeconds(60),at,at,false,conflicts,windows));
        assertEquals(List.of(selected,invalid),windows.getFirst().visible());
        assertFalse(windows.getFirst().visible().getLast().valid());
        assertTrue(conflicts.isEmpty());
    }

    @Test void earlyCloseCensusRecordsAvailableEvidenceWithoutInventingDecision() {
        var journal=new V002Journal();
        var early=new CalendarDay(day.date(),Day.EARLY_CLOSE);
        var session=new V002Session(new SessionContext(early,LocalTime.of(13,0),null,"fixture"),
                new V002Journal.Identity("V002","r5",V002Session.SOURCE_COMMIT,"fixture","supplied",Map.of(),
                        Variant.E0_F,V002Journal.effectiveParameters()),Evidence.CONTROLLED,
                new Designation(null,null,null,Evidence.CONTROLLED),List.of(),null,new Execution() {
                    @Override public void submit(Order order) { fail("No order expected"); }
                    @Override public void cancel(Order order,Instant requested) { fail("No cancellation expected"); }
                },journal);
        Instant visible=early.at(LocalTime.of(9,31));
        var vix=new Vix(Double.NaN,visible,visible,true);
        session.advanceTo(early.at(LocalTime.of(9,36)),List.of(new V002Session.Receipt(visible,1,Evidence.CONTROLLED,vix,vix)));
        var quality=journal.records().stream().map(V002Journal.Record::input).filter(V002Session.SessionQuality.class::isInstance)
                .map(V002Session.SessionQuality.class::cast).findFirst().orElseThrow();
        assertTrue(quality.decisions().isEmpty());
        assertEquals("INVALID_LABEL_VALUE",quality.marketReceipts().getFirst().rawValidity());
        assertFalse(quality.marketReceipts().getFirst().matchesSelectedVixValue());
        assertEquals(V001Session.State.DONE_NO_TRADE,session.state());
    }

    private final class LifecycleFixture {
        final V002Journal journal = new V002Journal();
        final List<Execution.Order> submitted = new ArrayList<>();
        final List<Execution.Order> cancelled = new ArrayList<>();
        final Series series = new Series("fixture",day.date());
        final Pair pair = new Pair(series,SpreadDirection.BULL_PUT,BigDecimal.valueOf(5950),BigDecimal.valueOf(5940));
        final Leg shortLeg = new Leg(series,OptionType.PUT,pair.shortStrike());
        final Leg longLeg = new Leg(series,OptionType.PUT,pair.longStrike());
        long runtimeSequence, providerSequence;
        boolean failSubmit;
        final V002Session session = new V002Session(
                new SessionContext(day,LocalTime.of(16,0),null,"fixture"),
                new V002Journal.Identity("V002","r5",V002Session.SOURCE_COMMIT,"fixture","supplied",Map.of(),
                        Variant.E0_F,V002Journal.effectiveParameters()),Evidence.CONTROLLED,
                new Designation(null,null,null,Evidence.CONTROLLED),List.of(),null,new Execution() {
            @Override public void submit(Order order) {
                submitted.add(order);
                if (failSubmit) throw new IllegalStateException("controlled execution callback failure");
            }
            @Override public void cancel(Order order,Instant requested) { cancelled.add(order); }
        },journal);

        void advance(Instant through,List<?> values) {
            var receipts = new ArrayList<V002Session.Receipt>();
            for (Object value : values) {
                Instant when = switch (value) {
                    case BarEvent b -> b.available();
                    case Vix v -> v.available();
                    case Listing l -> l.available();
                    case Snapshot s -> s.completed();
                    case Execution.Event e -> e.available();
                    default -> throw new IllegalArgumentException("fixture type");
                };
                receipts.add(new V002Session.Receipt(when,++runtimeSequence,Evidence.CONTROLLED,value,value));
            }
            session.advanceTo(through,receipts);
        }

        void seedEntry() {
            List<Object> values = new ArrayList<>();
            for (int slot=1;slot<=12;slot++) {
                Instant end=end(day,slot);
                values.add(new Delivery(end,end.plusSeconds(20),6000,6001,5999,6000,true));
                values.add(new Vix(14.02,end,end.plusSeconds(20),true));
            }
            values.add(new Listing(series,OptionType.PUT,Set.of(pair.shortStrike(),pair.longStrike()),day.at(LocalTime.of(10,29))));
            Instant markAt = day.at(LocalTime.of(10,30,20));
            values.add(new Snapshot(markAt,markAt,Source.MODEL,Map.of(pair,new Value(new BigDecimal("1.10"),markAt,true)),Map.of(),"entry"));
            values.sort(Comparator.comparing(v -> switch(v) {
                case BarEvent b -> b.available();
                case Vix x -> x.available();
                case Listing l -> l.available();
                case Snapshot s -> s.completed();
                default -> throw new IllegalArgumentException("fixture type");
            }));
            advance(cutoff(day,12),values);
            assertEquals(1,submitted.size());
            assertEquals(Execution.Action.SELL_LIMIT,submitted.getFirst().action());
        }

        Execution.Report report(Execution.Order order,Execution.Status status,Instant when,
                               List<FillLedger.Fill<Leg>> fills,Map<Leg,Integer> finalQuantities,BigDecimal costs) {
            return new Execution.Report(++providerSequence,order.id(),status,when,when,fills,finalQuantities,costs);
        }

        FillLedger.Fill<Leg> fill(String id,Execution.Order order,Leg leg,int quantity,String price,Instant when) {
            return new FillLedger.Fill<>(id,order.id(),leg,quantity,new BigDecimal(price),when);
        }

        List<V002Session.ReconciliationRecord> boundaries() {
            return journal.records().stream().map(V002Journal.Record::input).filter(V002Session.ReconciliationRecord.class::isInstance)
                    .map(V002Session.ReconciliationRecord.class::cast).toList();
        }

        void fee(Execution.Order order,String id,String supersedes,String dollars,Instant when) {
            var fee = new V002Session.FillFee("opening-short",new BigDecimal(dollars),when,Evidence.CONTROLLED);
            var metadata = new V002Session.SourceMetadata("FEE","fixture",null,id,null,null,null,null,supersedes,
                    null,null,null,null,null,null,null,null);
            session.advanceTo(when,List.of(new V002Session.Receipt(when,++runtimeSequence,Evidence.CONTROLLED,fee,fee,
                    metadata,V002Journal.Requirement.R9)));
        }

        void open() {
            var order=submitted.getFirst();
            Instant when=day.at(LocalTime.of(10,31,30));
            var fills=List.of(fill("opening-short",order,shortLeg,-1,"2.00",when),
                    fill("opening-long",order,longLeg,1,"0.90",when));
            advance(when,List.of(report(order,Execution.Status.FILLED,when,fills,Map.of(shortLeg,1,longLeg,1),new BigDecimal("1.50"))));
            assertEquals(V001Session.State.IN_POSITION,session.state());
            Instant duplicate=when.plusSeconds(1);
            advance(duplicate,List.of(report(order,Execution.Status.FILLED,duplicate,fills,Map.of(shortLeg,1,longLeg,1),new BigDecimal("1.50"))));
            assertEquals(2,boundaries().stream().filter(b -> "FILL_LEDGER_APPLIED".equals(b.boundary().disposition())).count());
            assertEquals(2,boundaries().stream().filter(b -> "FILL_DUPLICATE".equals(b.boundary().disposition())).count());
        }

        void triggerHarvest() {
            Instant end=end(day,13), visible=end.plusSeconds(20);
            advance(cutoff(day,13),List.of(new Delivery(end,visible,6000,6001,5999,6000,true),
                    new Vix(14.02,end,visible,true),new Snapshot(visible,visible,Source.MODEL,
                            Map.of(pair,new Value(new BigDecimal("0.30"),visible,true)),Map.of(),"exit")));
            assertEquals(V001Session.State.EXIT_PENDING,session.state());
        }
    }

    @Test void actualLifecycleBoundariesFeesRetryAndTerminalAccounting(@TempDir java.nio.file.Path dir) {
        var f=new LifecycleFixture();
        f.seedEntry();
        f.open();
        var opening=f.submitted.getFirst();
        f.fee(opening,"fee1",null,"0.75",day.at(LocalTime.of(10,32)));
        f.fee(opening,"fee2","fee1","0.80",day.at(LocalTime.of(10,33)));
        var correction=f.journal.records().stream().map(V002Journal.Record::input).filter(V002Session.FeeAssociation.class::isInstance)
                .map(V002Session.FeeAssociation.class::cast).filter(a -> "fee2".equals(a.correction().declaredRecordId())).findFirst().orElseThrow();
        assertEquals("DECLARED_CORRECTION_LINKED",correction.correction().disposition());
        assertEquals(opening.id(),correction.orderAccounting().order().id());
        f.triggerHarvest();
        var exit=f.submitted.getLast();
        Instant zero=day.at(LocalTime.of(10,36,20));
        f.advance(zero,List.of(f.report(exit,Execution.Status.CANCELLED,zero,List.of(),Map.of(),BigDecimal.ZERO)));
        var retry=f.submitted.getLast();
        assertNotEquals(exit.id(),retry.id());
        var parent=f.journal.records().stream().map(V002Journal.Record::input).filter(V002Session.RecordedOrderEvent.class::isInstance)
                .map(V002Session.RecordedOrderEvent.class::cast).filter(r -> r.event().type()==V001Session.OrderEventType.SUBMIT
                        && r.event().order().id()==retry.id()).findFirst().orElseThrow().submissionCause();
        assertEquals(exit.id(),parent.parentOrder());
        assertEquals(LocalTime.of(10,35),parent.originalDecision().nominal());
        Instant closed=day.at(LocalTime.of(10,37));
        f.advance(closed,List.of(f.report(retry,Execution.Status.FILLED,closed,
                List.of(f.fill("closing-short",retry,f.shortLeg,1,"0.50",closed),
                        f.fill("closing-long",retry,f.longLeg,-1,"0.20",closed)),
                Map.of(f.shortLeg,1,f.longLeg,1),new BigDecimal("1.50"))));
        assertEquals(V001Session.State.CLOSED,f.session.state());
        assertEquals(0,new BigDecimal("80.00").compareTo(f.session.closure().gross()));
        assertEquals(0,new BigDecimal("77.00").compareTo(f.session.closure().net()));
        var store=new RunArtifactStore(dir,new ObjectMapper().findAndRegisterModules());
        f.journal.save(store,"fixture","lifecycle");
        var stored=V002Journal.read(store,"fixture","lifecycle").stream()
                .filter(r -> r.inputType().equals(V002Session.TerminalAccounting.class.getName())).findFirst().orElseThrow();
        var terminal=stored.readInput(V002Session.TerminalAccounting.class,new ObjectMapper().findAndRegisterModules());
        assertEquals(f.session.closure(),terminal.closure());
        assertEquals(4,terminal.ledger().fills().size());
    }

    @Test void lifecycleReplayComparesCausalFeesRetryAndTerminalAccounting(@TempDir java.nio.file.Path dir) {
        var f=new LifecycleFixture();
        f.seedEntry();
        f.open();
        var opening=f.submitted.getFirst();
        f.fee(opening,"fee1",null,"0.75",day.at(LocalTime.of(10,32)));
        f.fee(opening,"fee2","fee1","0.80",day.at(LocalTime.of(10,33)));
        f.triggerHarvest();
        var exit=f.submitted.getLast();
        Instant zero=day.at(LocalTime.of(10,36,20));
        f.advance(zero,List.of(f.report(exit,Execution.Status.CANCELLED,zero,List.of(),Map.of(),BigDecimal.ZERO)));
        var retry=f.submitted.getLast();
        Instant closed=day.at(LocalTime.of(10,37));
        f.advance(closed,List.of(f.report(retry,Execution.Status.FILLED,closed,
                List.of(f.fill("closing-short",retry,f.shortLeg,1,"0.50",closed),f.fill("closing-long",retry,f.longLeg,-1,"0.20",closed)),
                Map.of(f.shortLeg,1,f.longLeg,1),new BigDecimal("1.50"))));
        assertEquals(0,new BigDecimal("80.00").compareTo(f.session.closure().gross()));
        assertEquals(0,new BigDecimal("77.00").compareTo(f.session.closure().net()));
        var mapper=new ObjectMapper().findAndRegisterModules();
        var store=new RunArtifactStore(dir,mapper);
        f.journal.save(store,"fixture","full-replay");
        var replay=LifecycleReplay.verify(V002Journal.read(store,"fixture","full-replay"),
                java.util.EnumSet.allOf(V002Journal.Requirement.class),false);
        assertEquals(LifecycleReplay.Status.MATCH,replay.status(),replay.toString());
        assertEquals(f.session.snapshots().size(),replay.reconstructedDecisions());
    }

    @Test void lateDecisionExpiryRetryAndResidualSettlementAreCausallyRecorded() {
        var f=new LifecycleFixture();
        f.seedEntry(); f.open();
        List<Object> later=new ArrayList<>();
        for (int slot=13;slot<=75;slot++) {
            Instant end=end(day,slot), visible=end.plusSeconds(20);
            later.add(new Delivery(end,visible,6000,6001,5999,6000,true));
            later.add(new Vix(14.02,end,visible,true));
        }
        f.advance(cutoff(day,75),later);
        assertEquals(V001Session.State.LATE_HOLD,f.session.state());
        Instant late=end(day,76), visible=late.plusSeconds(20);
        f.advance(cutoff(day,76),List.of(new Delivery(late,visible,6000,6001,5999,6000,true),
                new Vix(14.02,late,visible,true),new Snapshot(visible,visible,Source.MODEL,
                Map.of(f.pair,new Value(new BigDecimal("4.50"),visible,true)),Map.of(),"late")));
        var order=f.submitted.getLast();
        assertEquals(day.at(LocalTime.of(15,51)),order.submitted());
        assertEquals(day.at(LocalTime.of(15,56)),order.validUntil());
        assertEquals(V001Session.State.EXIT_PENDING,f.session.state());
        f.advance(order.validUntil(),List.of());
        assertTrue(f.cancelled.contains(order));
        Instant zero=day.at(LocalTime.of(15,57));
        f.advance(zero,List.of(f.report(order,Execution.Status.CANCELLED,zero,List.of(),Map.of(),BigDecimal.ZERO)));
        var retry=f.submitted.getLast();
        assertNotEquals(order.id(),retry.id());
        assertEquals(zero,retry.submitted());
        Instant close=day.at(LocalTime.of(16,0));
        f.advance(close,List.of());
        assertTrue(f.cancelled.contains(retry));
        Instant settlementAt=close.plusSeconds(20);
        var settlement=new Execution.Settlement(++f.providerSequence,f.series,BigDecimal.valueOf(6000),settlementAt,settlementAt,
                Execution.SettlementSource.MODELED_PROXY);
        f.advance(settlementAt,List.of(settlement));
        assertNull(f.session.closure());
        Instant finalAt=close.plusSeconds(30);
        f.advance(finalAt,List.of(f.report(retry,Execution.Status.CANCELLED,finalAt,List.of(),Map.of(),BigDecimal.ZERO)));
        assertEquals(V001Session.State.CLOSED,f.session.state());
        assertEquals(com.tradeevo.strategies.spxv001.EntryEvaluation.Reason.EXIT_SURVIVAL_CAP_SETTLED,f.session.closure().reason());
        assertEquals(finalAt,f.session.closure().terminalAt());
        assertEquals(0,new BigDecimal("110.00").compareTo(f.session.closure().gross()));
        assertEquals(0,new BigDecimal("108.50").compareTo(f.session.closure().net()));
        assertEquals(3,f.submitted.size());
        f.advance(day.at(LocalTime.of(16,10)),List.of());
        var quality=f.journal.records().stream().map(V002Journal.Record::input)
                .filter(V002Session.SessionQuality.class::isInstance).map(V002Session.SessionQuality.class::cast)
                .reduce((a,b) -> b).orElseThrow();
        assertEquals(78,quality.finalizedBars().size());
        assertEquals(V002Session.RunStatus.ACTIVE,quality.runStatus());
        assertTrue(quality.decisions().stream().anyMatch(d -> d.decision().nominal().equals(LocalTime.of(15,50))));
        assertTrue(f.boundaries().stream().anyMatch(b -> "ORDER_EXPIRY".equals(b.boundary().disposition())
                && b.boundary().order().id()==order.id()));
    }

    @Test void latePostFinalFillSupersedesClosureAndRetainsActualSettlement() {
        var f=new LifecycleFixture();
        f.seedEntry(); f.open(); f.triggerHarvest();
        var exit=f.submitted.getLast();
        Instant firstClose=day.at(LocalTime.of(10,36,30));
        f.advance(firstClose,List.of(f.report(exit,Execution.Status.FILLED,firstClose,
                List.of(f.fill("closing-short",exit,f.shortLeg,1,"0.50",firstClose),
                        f.fill("closing-long",exit,f.longLeg,-1,"0.20",firstClose)),
                Map.of(f.shortLeg,1,f.longLeg,1),new BigDecimal("1.50"))));
        var first=f.session.closure();
        assertNotNull(first);
        Instant late=day.at(LocalTime.of(16,0,1));
        var entry=f.submitted.getFirst();
        var additional=f.fill("post-final-short",entry,f.shortLeg,-1,"2.00",day.at(LocalTime.of(15,59)));
        f.advance(late,List.of(f.report(entry,Execution.Status.FILLED,late,List.of(additional),
                Map.of(f.shortLeg,2,f.longLeg,1),new BigDecimal("1.50"))));
        assertEquals(V001Session.State.EXCEPTION,f.session.state());
        assertNull(f.session.closure());
        assertEquals(2,f.submitted.size());
        var supersession=f.journal.records().stream().map(V002Journal.Record::input)
                .filter(V002Session.TerminalSupersession.class::isInstance).map(V002Session.TerminalSupersession.class::cast)
                .findFirst().orElseThrow();
        assertEquals(first,supersession.superseded());
        assertNotNull(supersession.supersededTerminalOrdinal());
        Instant settled=late.plusSeconds(2);
        var settlement=new Execution.Settlement(++f.providerSequence,f.series,BigDecimal.valueOf(5940),settled,settled,
                Execution.SettlementSource.MODELED_PROXY);
        f.advance(settled,List.of(settlement));
        assertEquals(V001Session.State.CLOSED,f.session.state());
        assertEquals(com.tradeevo.strategies.spxv001.EntryEvaluation.Reason.EXCEPTION_SETTLED,f.session.closure().reason());
        assertEquals(List.of(settlement),f.session.closure().settlementsApplied());
        assertEquals(0,new BigDecimal("-720.00").compareTo(f.session.closure().gross()));
        assertEquals(0,new BigDecimal("-723.00").compareTo(f.session.closure().net()));
        assertEquals(2,f.journal.records().stream().map(V002Journal.Record::input)
                .filter(V002Session.TerminalAccounting.class::isInstance).count());
    }

    @Test void interruptedSubmissionRecordsIntentWithoutClaimingProviderReturnOrRetry() {
        var f=new LifecycleFixture();
        f.failSubmit=true;
        assertThrows(IllegalStateException.class,f::seedEntry);
        assertEquals(1,f.submitted.size());
        assertEquals(V002Session.RunStatus.TECHNICALLY_INCOMPLETE,f.session.runStatus());
        assertTrue(f.boundaries().stream().anyMatch(b -> "SUBMISSION_INTENT".equals(b.boundary().disposition())));
        assertFalse(f.boundaries().stream().anyMatch(b -> "SUBMISSION_RETURNED".equals(b.boundary().disposition())));
        var partial=f.session.lastIncompleteAdvance().partialLifecycle();
        assertEquals("SUBMISSION_INTENT",partial.lastBoundary().disposition());
        assertNull(partial.closure());
        assertThrows(IllegalStateException.class,() -> f.session.advanceTo(cutoff(day,13),List.of()));
        assertEquals(1,f.submitted.size());
    }

    @Test void interruptedNonzeroFillKeepsActiveCauseAndAppliedLedgerWithoutFabricatedClosure() {
        var f=new LifecycleFixture();
        f.seedEntry();
        var order=f.submitted.getFirst();
        f.journal.controlledAppendProbe(record -> {
            if (record.input() instanceof V002Session.ReconciliationRecord rec
                    && "FILL_ORDER_RECONCILED".equals(rec.boundary().disposition()))
                throw new IllegalStateException("controlled ledger recording failure");
        });
        Instant when=day.at(LocalTime.of(10,31,30));
        var fill=f.fill("partial-short",order,f.shortLeg,-1,"2.00",when);
        assertThrows(IllegalStateException.class,() -> f.advance(when,List.of(f.report(order,
                Execution.Status.WORKING,when,List.of(fill),null,null))));
        assertEquals(V002Session.RunStatus.TECHNICALLY_INCOMPLETE,f.session.runStatus());
        var partial=f.session.lastIncompleteAdvance().partialLifecycle();
        assertEquals(-1,partial.exposure().get(f.shortLeg));
        assertEquals(fill,partial.fills().get(fill.id()));
        assertEquals("FILL_ORDER_RECONCILED",partial.lastBoundary().disposition());
        assertEquals(order.id(),((Execution.Report) partial.activeCause().event()).orderId());
        assertNull(partial.closure());
        assertThrows(IllegalStateException.class,() -> f.session.advanceTo(when.plusSeconds(1),List.of()));
        assertEquals(1,f.submitted.size());
        assertTrue(f.cancelled.isEmpty());
    }

    @Test void abnormalPartialFillFinalityFlattensActualResidualWithoutNewEngine() {
        var f=new LifecycleFixture();
        f.seedEntry();
        var order=f.submitted.getFirst();
        Instant when=day.at(LocalTime.of(10,31,30));
        var fill=f.fill("partial-short",order,f.shortLeg,-1,"2.00",when);
        f.advance(when,List.of(f.report(order,Execution.Status.WORKING,when,List.of(fill),null,null)));
        assertEquals(V001Session.State.EXCEPTION,f.session.state());
        assertEquals(List.of(order),f.cancelled);
        Instant terminal=when.plusSeconds(5);
        f.advance(terminal,List.of(f.report(order,Execution.Status.CANCELLED,terminal,List.of(),Map.of(f.shortLeg,1),new BigDecimal("0.75"))));
        var flatten=f.submitted.getLast();
        assertEquals(Execution.Action.FLATTEN_RESIDUAL,flatten.action());
        assertEquals(List.of(new Execution.Exposure(f.shortLeg,1)),flatten.legs());
        Instant done=terminal.plusSeconds(5);
        f.advance(done,List.of(f.report(flatten,Execution.Status.FILLED,done,
                List.of(f.fill("flatten",flatten,f.shortLeg,1,"2.10",done)),Map.of(f.shortLeg,1),new BigDecimal("0.75"))));
        assertEquals(V001Session.State.CLOSED,f.session.state());
        assertEquals(com.tradeevo.strategies.spxv001.EntryEvaluation.Reason.EXCEPTION_FLATTENED,f.session.closure().reason());
        assertEquals(0,new BigDecimal("-10.00").compareTo(f.session.closure().gross()));
        assertEquals(0,new BigDecimal("-11.50").compareTo(f.session.closure().net()));
    }
}
