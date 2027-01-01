package com.tradeevo.strategies.spxv002;

import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalTime;
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;
import com.tradeevo.pricing.SpreadDirection;
import com.tradeevo.strategies.spxv001.SessionInputs.*;
import static com.tradeevo.strategies.spxv002.V002Inputs.*;
import static com.tradeevo.strategies.spxv002.RetracementDiagnostics.*;
import static org.junit.jupiter.api.Assertions.*;

// Restricted exact S1 fixture source. No execution authorized.
class V002FrozenS1FullDiagnosticsExamplesTest {
    private final CalendarDay day = new CalendarDay(LocalDate.of(2000,1,3),Day.NORMAL);
    private static final double SIGMA = 6000.0 * (14.02 / 100.0) / Math.sqrt(19656.0);
    private static final SpreadDirection PCS = SpreadDirection.BULL_PUT;
    private static final SpreadDirection CCS = SpreadDirection.BEAR_CALL;

    private Delivery delivery(int slot,double close,Instant available,boolean usable) {
        return new Delivery(end(day,slot),available,close,close+1,close-1,close,usable);
    }
    private List<BarEvent> history(double... closes) {
        List<BarEvent> result = new ArrayList<>();
        for (int j=1;j<30;j++) result.add(delivery(j,6000,end(day,j).plusSeconds(20),true));
        for (int i=0; i<closes.length; i++) {
            int slot=30+i;
            if (Double.isFinite(closes[i])) result.add(delivery(slot,closes[i],end(day,slot).plusSeconds(20),true));
        }
        return result;
    }
    private List<BarCheck> checks(Bars grid,int slot,List<BarEvent> events) {
        grid.advance(end(slot),cutoff(day,slot),events);
        return grid.checks();
    }
    private Value value(SpreadDirection side,int slot,List<BarEvent> events) {
        return at(side,30,slot,cutoff(day,slot),checks(new Bars(day,Timing.R4.barGrace()),slot,events),SIGMA);
    }
    private void checkValue(Value actual,SpreadDirection side,int n,Double favorable,Integer q,
                            Double numerator,Reason reason) {
        assertEquals(30,actual.entrySlot());
        assertEquals(n,actual.checkSlot());
        assertEquals(cutoff(day,n),actual.cutoff());
        assertEquals(side == PCS ? -1 : 1,actual.sideSign());
        assertEquals(favorable,actual.favorableClose());
        assertEquals(q,actual.occurrenceSlot());
        assertEquals(q == null ? null : Integer.valueOf(n-q),actual.elapsedSlots());
        assertEquals(favorable == null ? ReferenceStatus.UNAVAILABLE : ReferenceStatus.AVAILABLE,actual.favorableCloseStatus());
        assertEquals(q == null ? ReferenceStatus.UNAVAILABLE : ReferenceStatus.AVAILABLE,actual.occurrenceStatus());
        assertEquals(reason,actual.reason());
        if (reason != null) {
            assertEquals(Status.UNDEFINED,actual.status());
            assertNull(actual.retracement());
            return;
        }
        assertEquals(Status.DEFINED,actual.status());
        assertEquals(SIGMA,actual.ruler());
        assertNotNull(actual.retracement());
        double result=actual.retracement();
        assertTrue(Double.isFinite(result) && result >= 0);
        double expected=numerator/(SIGMA*Math.sqrt(n-q));
        assertTrue(Double.isFinite(expected) && expected >= 0);
        if (expected==0.0) assertTrue(result==0.0);
        else assertTrue(Math.abs(result-expected)<=1e-12+1e-12*Math.abs(expected));
    }
    @Test void ZF1() {
        checkValue(value(PCS,34,history(6000,6004,6006,6003,5998)),PCS,34,6006.0,32,8.0,null);
    }
    @Test void ZF2() {
        checkValue(value(CCS,34,history(6000,5996,5994,5997,6002)),CCS,34,5994.0,32,8.0,null);
    }
    @Test void ZF3() {
        checkValue(value(PCS,31,history(6000,6004)),PCS,31,6004.0,31,null,Reason.ZERO_ELAPSED_SLOT);
    }
    @Test void ZF4() {
        checkValue(value(PCS,33,history(6000,6004,6002,6004)),PCS,33,6004.0,31,0.0,null);
    }
    @Test void ZF5() {
        checkValue(value(PCS,34,history(6000,6005,6001,6005,6002)),PCS,34,6005.0,31,3.0,null);
    }
    @Test void ZF6() {
        var pending=history(6000,6004,6001);
        var missing=new ArrayList<BarEvent>(pending);
        missing.add(new Missing(end(day,33),end(day,33).plusSeconds(30)));
        var invalid=new ArrayList<BarEvent>(pending);
        invalid.add(delivery(33,6002,end(day,33).plusSeconds(20),false));
        List<List<BarEvent>> cases=List.of(pending,missing,invalid);
        List<BarStatus> expected=List.of(BarStatus.PENDING,BarStatus.MISSING,BarStatus.INVALID);
        for (int i=0; i<cases.size(); i++) {
            var b=checks(new Bars(day,Timing.R4.barGrace()),33,cases.get(i));
            assertEquals(expected.get(i),b.get(32).status());
            checkValue(at(PCS,30,33,cutoff(day,33),b,SIGMA),PCS,33,6004.0,31,null,Reason.CURRENT_CLOSE_NOT_VALID);
            var side=new PressureEvidence(Variant.E0_F).advance(PCS,day,b,List.of(),null,List.of(),
                    1,33,SIGMA,true);
            assertEquals(PressureEvidence.State.CONFLICTED_DATA,side.state());
            var series=new com.tradeevo.strategies.spxv001.Valuations.Series("fixture",day.date());
            var pair=new com.tradeevo.strategies.spxv001.Valuations.Pair(series,PCS,
                    new java.math.BigDecimal("5955"),new java.math.BigDecimal("5945"));
            var entry=new TradingDecisions.EntryReference(pair,6000,14.02,1.0,null,1.0,
                    PressureEvidence.State.QUIET,"fixture");
            var result=TradingDecisions.exit(33,entry,new java.math.BigDecimal("1.08"),b,side,null,List.of(),null,false);
            for (String rule : List.of("R2","R3","H"))
                assertTrue(result.evaluated().stream().anyMatch(r -> rule.equals(r.rule()) && "NOT_EVALUABLE".equals(r.status())));
        }
    }
    @Test void ZF7() {
        var b=checks(new Bars(day,Timing.R4.barGrace()),31,List.of());
        checkValue(at(PCS,30,31,cutoff(day,31),b,SIGMA),PCS,31,null,null,null,Reason.NO_ELIGIBLE_REFERENCE);
        checkValue(at(PCS,30,31,cutoff(day,31),b,null),PCS,31,null,null,null,Reason.NO_ELIGIBLE_REFERENCE);
    }
    @Test void ZF8() {
        var events=history(6000,6003,Double.NaN,6004);
        events.add(delivery(32,6008,day.at(LocalTime.of(12,13)),true));
        var grid=new Bars(day,Timing.R4.barGrace());
        var before=at(PCS,30,32,cutoff(day,32),checks(grid,32,events),SIGMA);
        checkValue(before,PCS,32,6003.0,31,null,Reason.CURRENT_CLOSE_NOT_VALID);
        checkValue(at(PCS,30,33,cutoff(day,33),checks(grid,33,events),SIGMA),PCS,33,6008.0,32,4.0,null);
        checkValue(before,PCS,32,6003.0,31,null,Reason.CURRENT_CLOSE_NOT_VALID);
    }
    @Test void ZF9() {
        var events=history(6000,Double.NaN,6006,6001);
        events.add(delivery(31,6006,day.at(LocalTime.of(12,13)),true));
        var grid=new Bars(day,Timing.R4.barGrace());
        var first=at(PCS,30,31,cutoff(day,31),checks(grid,31,events),SIGMA);
        checkValue(first,PCS,31,6000.0,30,null,Reason.CURRENT_CLOSE_NOT_VALID);
        var before=at(PCS,30,32,cutoff(day,32),checks(grid,32,events),SIGMA);
        checkValue(before,PCS,32,6006.0,32,null,Reason.ZERO_ELAPSED_SLOT);
        checkValue(at(PCS,30,33,cutoff(day,33),checks(grid,33,events),SIGMA),PCS,33,6006.0,31,5.0,null);
        checkValue(before,PCS,32,6006.0,32,null,Reason.ZERO_ELAPSED_SLOT);
    }
    @Test void ZF10() {
        var events=history(6000,6006,Double.NaN,6003,6002);
        var grid=new Bars(day,Timing.R4.barGrace());
        assertEquals(BarStatus.PENDING,checks(grid,32,events).get(31).status());
        assertEquals(BarStatus.PENDING,checks(grid,33,events).get(31).status());
        var b=checks(grid,34,events);
        assertEquals(BarStatus.MISSING,b.get(31).status());
        checkValue(at(PCS,30,34,cutoff(day,34),b,SIGMA),PCS,34,6006.0,31,4.0,null);
        assertFalse(TradingDecisions.dataGap(b));
    }
    @Test void ZF11_diagnosticComponent() {
        checkValue(value(PCS,33,history(6000,6007,6004,6002)),PCS,33,6007.0,31,5.0,null);
    }
    @Test void ZF12_diagnosticComponent() {
        double[] closes=new double[47];
        java.util.Arrays.fill(closes,6000);
        closes[30]=6010;
        closes[45]=6006;
        closes[46]=6007;
        var events=history(closes);
        checkValue(value(PCS,75,events),PCS,75,6010.0,60,4.0,null);
        checkValue(value(PCS,76,events),PCS,76,6010.0,60,3.0,null);
        closes[46]=Double.NaN;
        checkValue(value(PCS,76,history(closes)),PCS,76,6010.0,60,null,Reason.CURRENT_CLOSE_NOT_VALID);
    }
    @Test void ZF16() {
        var b=checks(new Bars(day,Timing.R4.barGrace()),34,history(6000,6004,6006,6003,5998));
        for (Double ruler : java.util.Arrays.asList(null,0.0,-1.0,Double.NaN,Double.POSITIVE_INFINITY)) {
            var actual=at(PCS,30,34,cutoff(day,34),b,ruler);
            checkValue(actual,PCS,34,6006.0,32,null,Reason.RULER_UNAVAILABLE);
            assertNull(actual.ruler());
        }
    }
    @Test void ZF17_componentReconstruction() {
        var events=history(6000,6003,Double.NaN,6004);
        events.add(delivery(32,6008,day.at(LocalTime.of(12,13)),true));
        checkValue(value(PCS,32,events),PCS,32,6003.0,31,null,Reason.CURRENT_CLOSE_NOT_VALID);
        checkValue(value(PCS,33,events),PCS,33,6008.0,32,4.0,null);
    }
    @Test void ZF18() {
        var closes=new double[]{6000,6004,6006,6003,5998};
        for (Variant variant:Variant.values()) {
            List<BarEvent> events=new ArrayList<>();
            for (int i=0;i<closes.length;i++) {
                int slot=30+i;
                events.add(delivery(slot,closes[i],end(day,slot).plusSeconds(variant.forward()?20:30),true));
            }
            checkValue(value(PCS,34,events),PCS,34,6006.0,32,8.0,null);
            if (!variant.forward()) {
                events.set(4,delivery(34,5998,cutoff(day,34).plusSeconds(1),true));
                checkValue(value(PCS,34,events),PCS,34,6006.0,32,null,Reason.CURRENT_CLOSE_NOT_VALID);
            }
        }
    }

    // Controlled integration source for the supplied position/lifecycle assumptions.
    private final class Scenario {
        final V002Journal journal=new V002Journal();
        final List<com.tradeevo.strategies.spxv001.Execution.Order> orders=new ArrayList<>();
        final List<Object> pending=new ArrayList<>();
        final com.tradeevo.strategies.spxv001.Valuations.Series series=
                new com.tradeevo.strategies.spxv001.Valuations.Series("fixture",day.date());
        final com.tradeevo.strategies.spxv001.Valuations.Pair pair=
                new com.tradeevo.strategies.spxv001.Valuations.Pair(series,PCS,
                        new java.math.BigDecimal("5955"),new java.math.BigDecimal("5945"));
        final V002Session session;
        long runtime,provider;
        final Evidence evidence;
        Scenario(List<BarEvent> bars) { this(bars,null); }
        Scenario(List<BarEvent> bars,java.util.function.UnaryOperator<RetracementDiagnostics.Value> diagnosticProjection) {
            this(bars,diagnosticProjection,Variant.E0_F,Evidence.CONTROLLED);
        }
        Scenario(List<BarEvent> bars,java.util.function.UnaryOperator<RetracementDiagnostics.Value> diagnosticProjection,
                 Variant variant,Evidence evidence) {
            this.evidence=evidence;
            var execution=new com.tradeevo.strategies.spxv001.Execution() {
                @Override public void submit(Order order) { orders.add(order); }
                @Override public void cancel(Order order,Instant requested) {}
            };
            List<HistoricalObservations.AddRow> archivedAdd=new ArrayList<>();
            if (variant.participation()) for (int j=1;j<=78;j++) {
                var label=end(day,j).minusSeconds(60);
                var raw=java.math.BigDecimal.valueOf(j==1?-1000:j==2?-500:j%2==0?-750:-760);
                if (variant.forward()) {
                    pending.add(new Reading(day.date(),Symbol.ADD,"fixture-add",
                            new NativeKey(("slot-"+j).getBytes(java.nio.charset.StandardCharsets.UTF_8)),
                            label,Semantics.INSTANT,null,"reading-"+j,0,null,Origin.AUTOMATED,
                            ClockStatus.SYNCHRONIZED,label,label,label.plusSeconds(20),j,true,raw,raw.toPlainString(),evidence));
                } else archivedAdd.add(new HistoricalObservations.AddRow(label,raw,"row-"+j));
            }
            if (!variant.forward()) pending.addAll(HistoricalObservations.archiveObservations(day,archivedAdd,null));
            Designation designation=variant.forward()?new Designation(variant.participation()?"fixture-add":null,
                    null,variant.participation()?day.at(LocalTime.of(9,0)):null,evidence):null;
            session=new V002Session(new SessionContext(day,LocalTime.of(16,0),null,"fixture"),
                    new V002Journal.Identity(V002Session.VERSION,V002Session.REVISION,V002Session.SOURCE_COMMIT,
                            "fixture","supplied-model",java.util.Map.of(),variant,V002Journal.effectiveParameters()),
                    evidence,designation,archivedAdd,null,execution,journal,diagnosticProjection);
            pending.addAll(bars);
            for(int j=1;j<=78;j++) {
                var label=variant.forward()?end(day,j):end(day,j).minusSeconds(60);
                pending.add(new Vix(14.02,label,label.plusSeconds(variant.forward()?20:90),true));
            }
            var quoteAt=day.at(LocalTime.of(12,0));
            var available=quoteAt.plusSeconds(20);
            pending.add(new com.tradeevo.strategies.spxv001.Valuations.Listing(series,
                    com.tradeevo.pricing.OptionType.PUT,java.util.Set.of(pair.shortStrike(),pair.longStrike()),available));
            pending.add(new com.tradeevo.strategies.spxv001.Valuations.Snapshot(quoteAt,available,
                    com.tradeevo.strategies.spxv001.Valuations.Source.MODEL,java.util.Map.of(pair,
                    new com.tradeevo.strategies.spxv001.Valuations.Value(new java.math.BigDecimal("1.08"),available,true)),
                    java.util.Map.of(),"fixture-entry"));
        }
        Instant available(Object item) {
            if(item instanceof BarEvent bar) return bar.available();
            if(item instanceof Vix vix) return vix.available();
            if(item instanceof Reading reading) return reading.available();
            if(item instanceof HistoricalObservations.ArchiveObservation row) return row.modeledVisibility();
            if(item instanceof com.tradeevo.strategies.spxv001.Valuations.Listing listing) return listing.available();
            if(item instanceof com.tradeevo.strategies.spxv001.Valuations.Snapshot s) return s.completed();
            return ((com.tradeevo.strategies.spxv001.Execution.Event)item).available();
        }
        void advance(Instant through) {
            var due=pending.stream().filter(item -> !available(item).isAfter(through))
                    .sorted(java.util.Comparator.comparing(this::available)).toList();
            List<V002Session.Receipt> receipts=new ArrayList<>();
            for(Object item:due) receipts.add(new V002Session.Receipt(available(item),++runtime,evidence,item,item));
            pending.removeAll(due);
            session.advanceTo(through,receipts);
        }
        void enterAt12() {
            advance(cutoff(day,30));
            assertEquals(1,orders.size());
            assertEquals(com.tradeevo.strategies.spxv001.Execution.Action.SELL_LIMIT,orders.getFirst().action());
            assertEquals(LocalTime.of(12,0),orders.getFirst().nominal());
            assertEquals(pair,orders.getFirst().pair());
        }
        void fullFill(int orderIndex,LocalTime time,String creditOrDebit) {
            var order=orders.get(orderIndex);
            var at=day.at(time);
            List<com.tradeevo.execution.FillLedger.Fill<com.tradeevo.strategies.spxv001.Valuations.Leg>> fills=new ArrayList<>();
            var totals=new java.util.LinkedHashMap<com.tradeevo.strategies.spxv001.Valuations.Leg,Integer>();
            for(var leg:order.legs()) {
                var price=leg.leg().strike().equals(pair.shortStrike())
                        ? new java.math.BigDecimal("2.00").add(new java.math.BigDecimal(creditOrDebit))
                        : new java.math.BigDecimal("2.00");
                fills.add(new com.tradeevo.execution.FillLedger.Fill<>(order.id()+"-"+leg.leg().strike(),order.id(),
                        leg.leg(),leg.quantity(),price,at));
                totals.put(leg.leg(),Math.abs(leg.quantity()));
            }
            pending.add(new com.tradeevo.strategies.spxv001.Execution.Report(++provider,order.id(),
                    com.tradeevo.strategies.spxv001.Execution.Status.FILLED,at,at,fills,totals,new java.math.BigDecimal("3.00")));
            advance(at);
        }
        List<V002Session.DecisionSnapshot> positionChecks() {
            return session.snapshots().stream().filter(s -> s.positionDiagnostics()!=null).toList();
        }
    }
    @Test void ZF11_lifecycle() {
        var fixture=new Scenario(history(6000,6007,6004,6002));
        fixture.enterAt12();
        fixture.advance(cutoff(day,31));
        fixture.fullFill(0,LocalTime.of(12,12),"1.08");
        fixture.advance(cutoff(day,33));
        assertEquals(1,fixture.positionChecks().size());
        var actual=fixture.positionChecks().getFirst();
        assertEquals(LocalTime.of(12,15),actual.nominal());
        checkValue(actual.positionDiagnostics().retracement(),PCS,33,6007.0,31,5.0,null);
        assertTrue(fixture.journal.records().stream().map(V002Journal.Record::input)
                .filter(V002Session.AccountingChange.class::isInstance).map(V002Session.AccountingChange.class::cast)
                .flatMap(a->a.causes().stream())
                .anyMatch(n->"LATE_ENTRY_FILL".equals(n.reason().name())));
    }
    @Test void ZF12_lifecycle() {
        for(boolean validLate : new boolean[]{true,false}) {
            double[] closes=new double[49];
            java.util.Arrays.fill(closes,6000);
            closes[30]=6010;
            closes[45]=6006;
            closes[46]=validLate ? 6007 : Double.NaN;
            var fixture=new Scenario(history(closes));
            fixture.enterAt12();
            fixture.fullFill(0,LocalTime.of(12,1,30),"1.08");
            fixture.advance(cutoff(day,75));
            assertEquals(com.tradeevo.strategies.spxv001.V001Session.State.LATE_HOLD,fixture.session.state());
            checkValue(fixture.positionChecks().getLast().positionDiagnostics().retracement(),
                    PCS,75,6010.0,60,4.0,null);
            fixture.advance(cutoff(day,76));
            var late=fixture.positionChecks().getLast();
            assertEquals(LocalTime.of(15,50),late.nominal());
            checkValue(late.positionDiagnostics().retracement(),PCS,76,6010.0,60,validLate?3.0:null,
                    validLate?null:Reason.CURRENT_CLOSE_NOT_VALID);
            if(validLate) assertNull(late.exit().reason());
            else assertEquals(TradingDecisions.ExitReason.EXIT_LATE_DATA,late.exit().reason());
        }
    }
    private Scenario closedScenario() {
        double[] closes=new double[49];
        java.util.Arrays.fill(closes,6000);
        closes[12]=5958;
        var fixture=new Scenario(history(closes));
        fixture.enterAt12();
        fixture.fullFill(0,LocalTime.of(12,1,30),"1.08");
        fixture.advance(cutoff(day,42));
        assertEquals(com.tradeevo.strategies.spxv001.V001Session.State.EXIT_PENDING,fixture.session.state());
        assertEquals(TradingDecisions.ExitReason.EXIT_DEEP_BREAK,fixture.positionChecks().getLast().exit().reason());
        assertEquals(2,fixture.orders.size());
        fixture.advance(cutoff(day,43));
        fixture.fullFill(1,LocalTime.of(13,8),"0.85");
        fixture.advance(day.at(LocalTime.of(16,10)));
        return fixture;
    }
    @Test void ZF13() {
        var fixture=closedScenario();
        assertEquals(java.util.stream.IntStream.rangeClosed(31,42).mapToObj(V002Inputs::end).toList(),
                fixture.positionChecks().stream().map(V002Session.DecisionSnapshot::nominal).toList());
        assertEquals(2,fixture.orders.size());
        assertEquals(LocalTime.of(13,0),fixture.positionChecks().getLast().nominal());
    }
    @Test void ZF14() {
        var fixture=closedScenario();
        assertEquals(com.tradeevo.strategies.spxv001.V001Session.State.CLOSED,fixture.session.state());
        assertEquals(day.at(LocalTime.of(13,8)),fixture.session.closure().terminalAt());
        assertEquals(LocalTime.of(13,0),fixture.positionChecks().getLast().nominal());
        var path=fixture.journal.records().stream().map(V002Journal.Record::input)
                .filter(V002Session.PostExitPath.class::isInstance).map(V002Session.PostExitPath.class::cast)
                .reduce((a,b)->b).orElseThrow();
        assertEquals(end(day,78),path.bars().getLast().end());
        assertEquals(day.at(LocalTime.of(13,8)),path.closure().terminalAt());
    }

    private Scenario isolationScenario(java.util.function.UnaryOperator<RetracementDiagnostics.Value> projection) {
        double[] closes=new double[49];
        java.util.Arrays.fill(closes,6000);
        double[] supplied={6000,6004,6006,6003,5998};
        System.arraycopy(supplied,0,closes,0,supplied.length);
        closes[12]=5958;
        var fixture=new Scenario(history(closes),projection);
        fixture.enterAt12();
        fixture.fullFill(0,LocalTime.of(12,1,30),"1.08");
        fixture.advance(cutoff(day,42));
        fixture.fullFill(1,LocalTime.of(13,8),"0.85");
        fixture.advance(day.at(LocalTime.of(16,10)));
        return fixture;
    }
    @Test void ZF15() {
        var actual=isolationScenario(null);
        var without=isolationScenario(ignored -> null);
        assertEquals(actual.orders,without.orders);
        assertEquals(actual.session.state(),without.session.state());
        assertEquals(actual.session.closure(),without.session.closure());
        assertEquals(actual.session.snapshots().size(),without.session.snapshots().size());
        for(int i=0;i<actual.session.snapshots().size();i++) {
            var a=actual.session.snapshots().get(i);
            var b=without.session.snapshots().get(i);
            assertEquals(a.lifecycleState(),b.lifecycleState());
            assertEquals(a.sides(),b.sides());
            assertEquals(a.entry(),b.entry());
            assertEquals(a.exit(),b.exit());
            assertEquals(a.reason(),b.reason());
            assertEquals(a.storedEntry(),b.storedEntry());
            if(a.positionDiagnostics()!=null) {
                assertNotNull(a.positionDiagnostics().retracement());
                assertNull(b.positionDiagnostics().retracement());
            }
        }
        var aLedger=actual.journal.records().stream().map(V002Journal.Record::input)
                .filter(V002Session.AccountingChange.class::isInstance).toList();
        var bLedger=without.journal.records().stream().map(V002Journal.Record::input)
                .filter(V002Session.AccountingChange.class::isInstance).toList();
        assertEquals(aLedger,bLedger);
    }
    @Test void ZF18_recordedSnapshotComponent() {
        for (Variant variant : Variant.values()) {
            var journal = new V002Journal();
            var evidence = variant.forward() ? Evidence.CONTROLLED : Evidence.MODELED;
            journal.append(V002Journal.Requirement.R6,null,null,null,null,evidence,
                    new V002Journal.Identity("V002","r5",V002Session.SOURCE_COMMIT,"fixture","supplied-model",
                            java.util.Map.of(),variant,V002Journal.effectiveParameters()));
            var events = new ArrayList<BarEvent>();
            double[] closes = {6000,6004,6006,6003,5998};
            for (int i=0;i<closes.length;i++) {
                int slot=30+i;
                var bar=delivery(slot,closes[i],end(day,slot).plusSeconds(variant.forward()?20:30),true);
                events.add(bar);
                journal.recordReceipt(new V002Session.Receipt(bar.available(),i+1,evidence,bar,bar,null,
                                V002Journal.Requirement.R1),V002Journal.ProjectionStatus.PROJECTED,null);
            }
            var bars=checks(new Bars(day,Timing.R4.barGrace()),34,events);
            var computed=at(PCS,30,34,cutoff(day,34),bars,SIGMA);
            var position=new V002Session.PositionDiagnostics(null,null,null,null,null,null,null,null,null,null,
                    0,null,null,computed);
            var snapshot=new V002Session.DecisionSnapshot(LocalTime.of(12,20),cutoff(day,34),1,SIGMA,null,null,
                    bars,null,null,List.of(),List.of(),List.of(),null,java.util.Map.of(),null,null,null,
                    "CONTROLLED_COMPONENT",com.tradeevo.strategies.spxv001.V001Session.State.IN_POSITION,null,position);
            journal.append(V002Journal.Requirement.R5,cutoff(day,34),null,null,null,evidence,snapshot);
            var recorded=journal.inputAt(journal.lastOrdinal(),V002Session.DecisionSnapshot.class);
            assertEquals(evidence,journal.records().getLast().evidence());
            assertEquals(variant,journal.inputAt(1,V002Journal.Identity.class).variant());
            checkValue(recorded.positionDiagnostics().retracement(),PCS,34,6006.0,32,8.0,null);
        }
    }
    @Test void ZF17_b1Integration(@org.junit.jupiter.api.io.TempDir java.nio.file.Path output) {
        var events=history(6000,6003,Double.NaN,6004);
        events.add(delivery(32,6008,day.at(LocalTime.of(12,13)),true));
        var fixture=new Scenario(events);
        fixture.enterAt12();
        fixture.fullFill(0,LocalTime.of(12,1,30),"1.08");
        fixture.advance(cutoff(day,32));
        var original=fixture.positionChecks().getLast().positionDiagnostics().retracement();
        checkValue(original,PCS,32,6003.0,31,null,Reason.CURRENT_CLOSE_NOT_VALID);
        fixture.advance(cutoff(day,33));
        checkValue(fixture.positionChecks().getLast().positionDiagnostics().retracement(),PCS,33,6008.0,32,4.0,null);
        checkValue(original,PCS,32,6003.0,31,null,Reason.CURRENT_CLOSE_NOT_VALID);
        var mapper=new com.fasterxml.jackson.databind.ObjectMapper().findAndRegisterModules();
        var store=new com.tradeevo.store.RunArtifactStore(output,mapper);
        fixture.journal.save(store,"zf17","journal");
        var recorded=V002Journal.read(store,"zf17","journal");
        var replay=DecisionReplay.verify(ReplayPrerequisites.Mode.B1,recorded,
                java.util.EnumSet.allOf(V002Journal.Requirement.class),false);
        assertEquals(LifecycleReplay.Status.MATCH,replay.status(),replay.toString());
        assertEquals(fixture.session.snapshots().size(),replay.reconstructedDecisions());
    }
    @Test void ZF18_actualModeRecording() {
        double[] closes={6000,6004,6006,6003,5998};
        for (Variant variant:Variant.values()) {
            for (boolean counter:variant.forward()?new boolean[]{false}:new boolean[]{false,true}) {
                List<BarEvent> input=new ArrayList<>();
                for(int j=1;j<=34;j++) {
                    double close=j<30?6000:closes[j-30];
                    var available=counter&&j==34?cutoff(day,j).plusSeconds(1):end(day,j).plusSeconds(variant.forward()?20:30);
                    input.add(delivery(j,close,available,true));
                }
                // OBSERVED here is the synthetic fixture's supplied forward availability contract, not real provider evidence.
                Evidence evidence=variant.forward()?Evidence.OBSERVED:Evidence.MODELED;
                var scenario=new Scenario(input,null,variant,evidence);
                scenario.enterAt12();
                scenario.fullFill(0,LocalTime.of(12,1,30),"1.08");
                scenario.advance(cutoff(day,34));
                var last=scenario.positionChecks().getLast();
                assertEquals(LocalTime.of(12,20),last.nominal());
                checkValue(last.positionDiagnostics().retracement(),PCS,34,6006.0,32,counter?null:8.0,
                        counter?Reason.CURRENT_CLOSE_NOT_VALID:null);
                assertEquals(counter?BarStatus.PENDING:BarStatus.VALID,last.bars().get(33).status());
                var records=scenario.journal.records();
                var r5=records.stream().filter(r->r.requirement()==V002Journal.Requirement.R5 && r.input().equals(last)).findFirst().orElseThrow();
                assertEquals(evidence,r5.evidence());
                assertTrue(records.stream().anyMatch(r->r.requirement()==V002Journal.Requirement.R6
                        && r.input() instanceof V002Journal.Identity id && id.variant()==variant));
            }
        }
    }
}
