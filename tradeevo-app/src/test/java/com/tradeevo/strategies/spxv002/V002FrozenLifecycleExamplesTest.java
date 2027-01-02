package com.tradeevo.strategies.spxv002;

import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalTime;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import com.tradeevo.execution.FillLedger;
import com.tradeevo.pricing.OptionType;
import com.tradeevo.pricing.SpreadDirection;
import com.tradeevo.strategies.spxv001.Execution;
import com.tradeevo.strategies.spxv001.SessionInputs.*;
import com.tradeevo.strategies.spxv001.Valuations.*;
import com.tradeevo.strategies.spxv001.V001Session;
import org.junit.jupiter.api.Test;
import static com.tradeevo.strategies.spxv002.V002Inputs.*;
import static com.tradeevo.strategies.spxv002.TradingDecisions.ExitReason.*;
import static org.junit.jupiter.api.Assertions.*;

// Restricted exact lifecycle, gap and settlement fixtures. All expected outputs from frozen examples.
class V002FrozenLifecycleExamplesTest {
    final CalendarDay day=new CalendarDay(LocalDate.of(2000,1,3),Day.NORMAL);
    final SpreadDirection PCS=SpreadDirection.BULL_PUT,CCS=SpreadDirection.BEAR_CALL;
    private BigDecimal bd(String x){return new BigDecimal(x);}
    private Instant t(String time){return day.at(LocalTime.parse(time));}

    private final class Fixture {
        final Observed journal=new Observed();
        final List<Execution.Order> orders=new ArrayList<>();
        final List<Execution.Order> cancels=new ArrayList<>();
        final List<Instant> cancelTimes=new ArrayList<>();
        final List<Object> pending=new ArrayList<>();
        final V002Session session;
        final Series series=new Series("fixture",day.date());
        final Pair pair;
        final boolean structured;
        boolean failSubmit;
        final SpreadDirection side;
        long runtime,provider;
        Fixture(int entrySlot,boolean structured,SpreadDirection side){this(entrySlot,structured,side,true);}
        Fixture(int entrySlot,boolean structured,SpreadDirection side,boolean observed){
            this.structured=structured;this.side=side;
            pair=new Pair(series,side,bd(side==PCS?"5955":"6045"),bd(side==PCS?"5945":"6055"));
            var port=new Execution(){
                @Override public void submit(Order order){orders.add(order);if(failSubmit)throw new IllegalStateException("provider down");}
                @Override public void cancel(Order order,Instant at){cancels.add(order);cancelTimes.add(at);}
            };
            session=new V002Session(new SessionContext(day,LocalTime.of(16,0),null,"fixture"),
                    Variant.EP_F,
                    Evidence.CONTROLLED,new Designation("ADD",structured?"SPY":null,t("09:00"),Evidence.CONTROLLED),List.of(),null,port,observed?journal:com.tradeevo.core.observe.ExecutionObserver.NONE);
            for(int j=1;j<=78;j++){
                var at=end(day,j);
                double high=side==PCS?6000:structured?6024:6025;
                double low=side==PCS?(structured?5976:5975):6000;
                pending.add(new Delivery(at,at.plusSeconds(20),6000,high,low,6000,true));
                pending.add(new Vix(14.02,at,at.plusSeconds(10),true));
                var add=BigDecimal.valueOf(j==1?-1000:j==2?-500:j%2==0?-750:-760);
                pending.add(read(Symbol.ADD,j,add,at,at.plusSeconds(5),null));
                if(structured)pending.add(read(Symbol.SPY,j,bd("1000000"),at,at.plusSeconds(40),new Interval(end(day,j-1),at)));
            }
            var at=end(day,entrySlot).plusSeconds(20);
            pending.add(new Listing(series,side==PCS?OptionType.PUT:OptionType.CALL,Set.of(pair.shortStrike(),pair.longStrike()),at));
            mark(entrySlot,side==PCS?"1.08":"1.06");
        }
        Reading read(Symbol symbol,int slot,BigDecimal value,Instant at,Instant available,Interval interval){
            String id=symbol+"-"+slot;
            return new Reading(day.date(),symbol,symbol.name(),new NativeKey(id.getBytes(java.nio.charset.StandardCharsets.UTF_8)),at,
                    interval==null?Semantics.INSTANT:Semantics.INTERVAL,interval,id,0,null,Origin.AUTOMATED,ClockStatus.SYNCHRONIZED,at,at,available,slot,true,value,value.toPlainString(),Evidence.CONTROLLED);
        }
        void mark(int slot,String price){
            var at=end(day,slot);var avail=at.plusSeconds(20);
            pending.add(new Snapshot(at,avail,Source.MODEL,Map.of(pair,new com.tradeevo.strategies.spxv001.Valuations.Value(bd(price),avail,true)),Map.of(),"model-"+slot));
        }
        void absent(int... slots){for(int slot:slots)pending.removeIf(o->o instanceof BarEvent b&&b.end().equals(end(day,slot)));}
        void absentFrom(int slot){for(int j=slot;j<=78;j++)absent(j);}
        void bar(int slot,double close,double high,double low,String available,boolean usable){
            absent(slot);pending.add(new Delivery(end(day,slot),t(available),close,high,low,close,usable));
        }
        void missing(int slot,String at){absent(slot);pending.add(new Missing(end(day,slot),t(at)));}
        Instant available(Object item){
            if(item instanceof BarEvent b)return b.available();if(item instanceof Vix v)return v.available();if(item instanceof Reading r)return r.available();
            if(item instanceof Listing l)return l.available();if(item instanceof Snapshot s)return s.completed();return ((Execution.Event)item).available();
        }
        void advance(Instant through){
            var due=pending.stream().filter(o->!available(o).isAfter(through)).sorted(Comparator.comparing(this::available)).toList();
            List<V002Session.Receipt> receipts=new ArrayList<>();for(Object item:due)receipts.add(new V002Session.Receipt(available(item),++runtime,Evidence.CONTROLLED,item,item));
            pending.removeAll(due);session.advanceTo(through,receipts);
        }
        void check(int slot){advance(cutoff(day,slot));}
        V002Session.DecisionSnapshot snap(int slot){return session.snapshots().stream().filter(s->s.nominal().equals(end(slot))).findFirst().orElseThrow();}
        void enter(int slot){check(slot);assertEquals(1,orders.size());assertEquals(pair,orders.getFirst().pair());assertEquals(Execution.Action.SELL_LIMIT,orders.getFirst().action());assertEquals(cutoff(day,slot),orders.getFirst().submitted());}
        void fill(int index,String time,String creditOrDebit){fill(index,t(time),creditOrDebit);}
        void fill(int index,Instant time,String creditOrDebit){
            var order=orders.get(index);List<FillLedger.Fill<Leg>> fills=new ArrayList<>();Map<Leg,Integer> quantities=new LinkedHashMap<>();
            for(var leg:order.legs()){
                BigDecimal price=order.legs().size()==1?bd(creditOrDebit):leg.leg().strike().equals(pair.shortStrike())?bd("2.00").add(bd(creditOrDebit)):bd("2.00");
                fills.add(new FillLedger.Fill<>("fill-"+index+"-"+leg.leg().strike(),order.id(),leg.leg(),leg.quantity(),price,time));
                quantities.put(leg.leg(),Math.abs(leg.quantity()));
            }
            pending.add(new Execution.Report(++provider,order.id(),Execution.Status.FILLED,time,time,fills,quantities,bd("3.00")));advance(time);
        }
        void partial(int index,String time){
            var at=t(time);var order=orders.get(index);var leg=order.legs().stream().filter(l->l.leg().strike().equals(pair.shortStrike())).findFirst().orElseThrow();
            var fill=new FillLedger.Fill<>("partial-"+index,order.id(),leg.leg(),leg.quantity(),bd("3.00"),at);
            pending.add(new Execution.Report(++provider,order.id(),Execution.Status.CANCELLED,at,at,List.of(fill),Map.of(leg.leg(),1),bd("1.50")));advance(at);
        }
        void finalZero(int index,String time,Execution.Status status){finalZero(index,t(time),status);}
        void finalZero(int index,Instant at,Execution.Status status){
            pending.add(new Execution.Report(++provider,orders.get(index).id(),status,at,at,List.of(),Map.of(),BigDecimal.ZERO));advance(at);
        }
        void settle(String spot){
            var at=t("16:00:20");pending.add(new Execution.Settlement(++provider,series,bd(spot),t("16:00"),at,Execution.SettlementSource.OFFICIAL));advance(at);
        }
        void open(){enter(30);fill(0,"12:01:30",side==PCS?"1.08":"1.06");assertEquals(V001Session.State.IN_POSITION,session.state());}
        void trigger(int slot,TradingDecisions.ExitReason reason){check(slot);assertEquals(reason,snap(slot).exit().reason());assertEquals(V001Session.State.EXIT_PENDING,session.state());assertEquals(cutoff(day,slot),orders.getLast().submitted());}
        void hold(){check(75);assertEquals(V001Session.State.LATE_HOLD,session.state());assertTrue(snap(75).exit().hold());}
        void zeroUntilClose(){
            Instant close=t("16:00");
            for(int guard=0;guard<50;guard++){
                int index=orders.size()-1;var order=orders.get(index);Instant due=order.validUntil().isBefore(close)?order.validUntil():close;
                advance(due);
                finalZero(index,due.equals(close)?t("16:00:10"):due.plusSeconds(20),Execution.Status.CANCELLED);
                if(!orders.getLast().submitted().isBefore(close))fail("Order at or after close");
                if(orders.size()==index+1)return;
            }
            fail("Unexpected retry count");
        }
        boolean note(String code){return journal.all(V001Session.LifecycleAudit.class).stream().flatMap(a->a.notes().stream()).anyMatch(n->n.reason().name().equals(code));}
        boolean allowance(){return journal.all(V001Session.LifecycleAudit.class).stream().anyMatch(a->a.position()!=null||!a.exposure().isEmpty());}
    }
    /** Every decision field except the VIX windows, which only an observed session records. */
    private static com.fasterxml.jackson.databind.JsonNode decisionsWithoutWindows(Fixture fixture){
        com.fasterxml.jackson.databind.JsonNode tree=new com.fasterxml.jackson.databind.ObjectMapper()
                .findAndRegisterModules().valueToTree(fixture.session.snapshots());
        tree.findParents("windows").forEach(n->((com.fasterxml.jackson.databind.node.ObjectNode)n).remove("windows"));
        return tree;
    }
    @Test void observationDoesNotChangeDecisionsOrOrders(){
        var seen=new Fixture(30,true,PCS,true);var plain=new Fixture(30,true,PCS,false);
        for(var f:List.of(seen,plain)){f.open();f.check(31);}
        assertEquals(decisionsWithoutWindows(plain),decisionsWithoutWindows(seen));
        assertEquals(plain.orders,seen.orders);
        assertEquals(plain.session.state(),seen.session.state());
        assertTrue(plain.journal.data().isEmpty());
        assertTrue(seen.journal.types().containsAll(List.of("session","receipt","decision","timer","lifecycle","valuation")),
                seen.journal.types().stream().distinct().toList().toString());
    }
    @Test void everyReportedEventIsWrittenByTheResearchCollector(@org.junit.jupiter.api.io.TempDir java.nio.file.Path dir) throws Exception {
        var f=es();f.open();f.hold();f.settle("5951.00");
        var mapper=new com.fasterxml.jackson.databind.ObjectMapper().findAndRegisterModules();
        try(var writer=new com.tradeevo.research.ResearchDataWriter(dir)){
            var collector=new com.tradeevo.research.ResearchDataCollector(mapper,writer);
            for(int i=0;i<f.journal.data().size();i++){Object data=f.journal.data().get(i);collector.observe(f.journal.types().get(i),()->data);}
            assertEquals(f.journal.data().size(),java.nio.file.Files.readAllLines(writer.complete("v002")).size());
        }
    }
    @Test void anObserverFailureStopsTheSession(){
        var session=new V002Session(new SessionContext(day,LocalTime.of(16,0),null,"fixture"),Variant.EP_F,Evidence.CONTROLLED,
                new Designation("ADD",null,t("09:00"),Evidence.CONTROLLED),List.of(),null,new Execution(){
                    @Override public void submit(Order order){}
                    @Override public void cancel(Order order,Instant at){}
                },(type,data)->{if(type.equals("timer"))throw new IllegalStateException("disk full");});
        assertThrows(IllegalStateException.class,()->session.advanceTo(t("16:10"),List.of()));
        assertEquals(V002Session.RunStatus.TECHNICALLY_INCOMPLETE,session.runStatus());
        assertThrows(IllegalStateException.class,()->session.advanceTo(t("16:11"),List.of()));
    }
    @Test void anInvalidWindowIsRejectedWithoutAdvancingOrQuarantining(){
        var f=es();f.advance(t("10:00"));var completed=f.session.completedWatermark();var decisions=f.session.snapshots();
        var early=new Vix(14.02,t("09:50"),t("09:50"),true);
        var behind=new V002Session.Receipt(t("09:50"),f.runtime+1,Evidence.CONTROLLED,early,early);
        assertThrows(IllegalArgumentException.class,()->f.session.advanceTo(t("10:05"),List.of(behind)));
        assertThrows(IllegalArgumentException.class,()->f.session.advanceTo(t("09:55"),List.of()));
        assertEquals(completed,f.session.completedWatermark());
        assertEquals(decisions,f.session.snapshots());
        assertEquals(V002Session.RunStatus.ACTIVE,f.session.runStatus());
        assertEquals(2,f.journal.all(V002Session.RejectedWindow.class).size());
        f.advance(t("10:05"));assertEquals(t("10:05"),f.session.completedWatermark());
    }
    private void assertQuarantined(Fixture f){
        assertEquals(V002Session.RunStatus.TECHNICALLY_INCOMPLETE,f.session.runStatus());
        assertThrows(IllegalStateException.class,()->f.session.advanceTo(t("15:00"),List.of()));
    }
    @Test void aFailedSubmissionStopsTheSessionWithoutSubmittingAgain(){
        var f=es();f.failSubmit=true;
        assertThrows(IllegalStateException.class,()->f.enter(30));
        assertQuarantined(f);
        assertEquals(1,f.orders.size());
    }
    @Test void aReportForAnUnknownOrderStopsTheSession(){
        var f=es();f.enter(30);var completed=f.session.completedWatermark();var at=t("12:01:30");
        f.pending.add(new Execution.Report(++f.provider,999,Execution.Status.CANCELLED,at,at,List.of(),Map.of(),BigDecimal.ZERO));
        assertThrows(IllegalArgumentException.class,()->f.advance(at));
        assertEquals(completed,f.session.completedWatermark());
        assertQuarantined(f);
    }
    @Test void everyInvalidReceiptIsReportedAndTheValidOneIsWithheld(){
        var f=es();f.advance(t("10:00"));var completed=f.session.completedWatermark();long next=f.runtime+1;
        var valid=new Vix(14.02,t("10:01"),t("10:01"),true);
        var late=new Vix(14.02,t("10:06"),t("10:06"),true);
        var later=new Vix(14.02,t("10:02"),t("10:02"),true);
        var receipts=List.of(
                new V002Session.Receipt(t("10:01"),next,Evidence.CONTROLLED,valid,valid),
                new V002Session.Receipt(null,next+1,Evidence.CONTROLLED,valid,valid),
                new V002Session.Receipt(t("10:06"),next+2,Evidence.CONTROLLED,late,late),
                new V002Session.Receipt(t("10:01"),next,Evidence.CONTROLLED,valid,valid),
                new V002Session.Receipt(t("10:02"),next+3,Evidence.CONTROLLED,later,later));
        assertThrows(IllegalArgumentException.class,()->f.session.advanceTo(t("10:05"),receipts));
        var reasons=f.journal.all(V002Session.RejectedWindow.class).getFirst().reasons();
        assertEquals(Set.of(1,2,3),reasons.keySet());
        assertEquals("MISSING_RUNTIME_VISIBILITY",reasons.get(1));
        assertEquals("AFTER_REQUESTED_WATERMARK",reasons.get(2));
        assertEquals("NON_INCREASING_RUNTIME_SEQUENCE",reasons.get(3));
        assertEquals(completed,f.session.completedWatermark());
        var mismatched=new V002Session.Receipt(t("10:02"),next,Evidence.CONTROLLED,valid,valid);
        assertThrows(IllegalArgumentException.class,()->f.session.advanceTo(t("10:05"),List.of(mismatched)));
        assertEquals(completed,f.session.completedWatermark());
        assertEquals(V002Session.RunStatus.ACTIVE,f.session.runStatus());
        f.advance(t("10:05"));assertEquals(t("10:05"),f.session.completedWatermark());
    }
    @Test void aValuationIsEligibleForExactlyTheInclusiveAge(){
        var age=java.time.Duration.ofSeconds(300);var nominal=t("12:00");
        for(long seconds:new long[]{300,301}){
            var observed=nominal.minusSeconds(seconds);
            var snapshot=new Snapshot(observed,observed,Source.MODEL,Map.of(),Map.of());
            var choice=com.tradeevo.strategies.spxv001.Valuations.snapshotAt(List.of(snapshot),nominal,nominal,age,Source.MODEL);
            assertEquals(seconds==300,choice.snapshot()!=null,seconds+"s");
        }
    }
    private Fixture es(){return new Fixture(30,true,PCS);}
    private Fixture esu(){return new Fixture(30,false,PCS);}
    private void closed(Fixture f,String reason,String debit){
        assertEquals(V001Session.State.CLOSED,f.session.state());assertEquals(reason,f.session.closure().reason().name());assertEquals(0,bd(debit).compareTo(f.session.closure().debit()));
    }
    private void gap(Fixture f,int slot){f.trigger(slot,EXIT_DATA_GAP);assertTrue(f.snap(slot).exit().dataConservative());assertEquals(Execution.Action.BUY_TO_CLOSE,f.orders.getLast().action());assertNull(f.orders.getLast().minimumCredit());}
    @Test void A8(){var f=new Fixture(30,false,PCS);f.absent(1,15);f.bar(1,6000,6000,5975,"09:47",true);f.check(15);assertEquals(BarStatus.PENDING,f.snap(15).bars().get(14).status());assertEquals("WAIT_BAR_PENDING",f.snap(15).reason());f.check(16);assertEquals("WAIT_BAR_PENDING",f.snap(16).reason());f.check(17);assertEquals(BarStatus.MISSING,f.snap(17).bars().get(14).status());assertEquals("NO_TRADE_DATA_GAP",f.snap(17).reason());assertEquals(V001Session.State.DONE_NO_TRADE,f.session.state());}
    @Test void A9(){var f=es();f.absent(1);f.bar(1,6000,6000,5976,"09:47",true);f.absentFrom(37);f.open();gap(f,40);assertEquals(2,f.snap(40).origin());}
    @Test void G11(){var f=es();f.mark(32,"1.08");f.enter(30);f.check(31);assertEquals("WAIT_ENTRY_PENDING",f.snap(31).reason());assertEquals(List.of(t("12:06")),f.cancelTimes);f.finalZero(0,"12:06:10",Execution.Status.EXPIRED);assertEquals(V001Session.State.SEEK,f.session.state());assertTrue(f.note("WAIT_ENTRY_NOT_FILLED"));f.check(32);assertEquals(2,f.orders.size());}
    @Test void G12(){var f=new Fixture(48,true,PCS);f.enter(48);f.finalZero(0,"13:36:05",Execution.Status.EXPIRED);assertEquals(V001Session.State.DONE_NO_TRADE,f.session.state());assertTrue(f.note("NO_TRADE_WINDOW_EXPIRED"));}
    @Test void G13(){var f=new Fixture(48,true,PCS);f.enter(48);f.fill(0,"13:33","1.08");assertEquals(V001Session.State.IN_POSITION,f.session.state());f.check(49);assertNotNull(f.snap(49).exit());}
    @Test void G14(){var f=es();f.enter(30);f.fill(0,"12:01:30","1.55");assertTrue(f.note("FILL_ABOVE_SELECTION_BAND"));f.check(31);var s=f.snap(31);assertEquals(0,bd("6.20").compareTo(s.exit().inputs().survivalCap()));assertEquals(0,bd("55.80").compareTo(s.exit().baseHarvestNumerator()));}
    @Test void G15(){var f=es();f.enter(30);f.partial(0,"12:01:30");assertTrue(f.allowance());assertEquals(V001Session.State.EXCEPTION,f.session.state());assertTrue(f.orders.stream().anyMatch(o->o.action()==Execution.Action.FLATTEN_RESIDUAL));}
    @Test void G21(){var f=new Fixture(48,true,PCS);f.enter(48);f.check(49);assertEquals(List.of(t("13:36")),f.cancelTimes);f.fill(0,"13:37","1.08");assertTrue(f.note("LATE_ENTRY_FILL"));assertEquals(V001Session.State.IN_POSITION,f.session.state());f.check(50);assertNotNull(f.snap(50).exit());}
    @Test void G22(){var f=new Fixture(48,true,PCS);f.enter(48);f.finalZero(0,"13:36:20",Execution.Status.EXPIRED);assertEquals(V001Session.State.DONE_NO_TRADE,f.session.state());f.fill(0,"13:36:50","1.08");assertEquals(V001Session.State.EXCEPTION,f.session.state());assertTrue(f.allowance());assertTrue(f.note("SUPERSEDED"));assertTrue(f.orders.stream().anyMatch(o->o.action()==Execution.Action.FLATTEN_RESIDUAL));}
    @Test void G23(){var f=es();f.enter(30);var original=f.snap(30);
        f.pending.add(new Vix(14.02,t("11:59:30"),t("12:01:30"),true));f.pending.add(new Delivery(end(day,30),t("12:02"),6000,6000,5977,6000,true));f.check(31);
        assertEquals(original,f.snap(30));assertEquals(1,f.orders.size());}
    @Test void G24(){for(boolean rejected:new boolean[]{false,true}){var f=new Fixture(47,true,PCS);f.enter(47);if(rejected){f.finalZero(0,"13:29",Execution.Status.REJECTED);f.check(48);assertEquals(2,f.orders.size());assertEquals(end(48),f.orders.getLast().nominal());}
        else{f.check(48);assertEquals("WAIT_ENTRY_PENDING",f.snap(48).reason());f.finalZero(0,"13:31:20",Execution.Status.EXPIRED);assertEquals(V001Session.State.DONE_NO_TRADE,f.session.state());assertTrue(f.note("NO_TRADE_WINDOW_EXPIRED"));}}}
    @Test void H21(){var f=es();f.bar(42,5969,5970,5968,"13:00:20",true);f.open();f.trigger(42,EXIT_DEEP_BREAK);assertTrue(f.snap(42).exit().markUnavailable());assertNull(f.orders.getLast().minimumCredit());}
    @Test void I1(){var f=es();f.absentFrom(37);f.open();f.check(37);assertEquals(BarStatus.PENDING,f.snap(37).bars().get(36).status());f.check(39);assertEquals(BarStatus.MISSING,f.snap(39).bars().get(36).status());assertEquals(BarStatus.PENDING,f.snap(39).bars().get(37).status());gap(f,40);}
    @Test void I2(){var f=es();f.absentFrom(37);f.missing(37,"12:35:30");f.missing(38,"12:40:30");f.open();f.check(37);assertEquals(BarStatus.MISSING,f.snap(37).bars().get(36).status());gap(f,38);}
    @Test void I3(){var f=es();f.absentFrom(37);f.missing(37,"12:36:30");f.missing(38,"12:41:30");f.open();f.check(38);assertEquals(BarStatus.MISSING,f.snap(38).bars().get(36).status());assertEquals(BarStatus.PENDING,f.snap(38).bars().get(37).status());gap(f,39);}
    @Test void I4(){var f=es();f.absent(37);f.bar(40,5990,5991,5989,"12:50:20",true);f.open();f.check(38);assertFalse(f.snap(38).exit().fired().contains(EXIT_DATA_GAP));f.check(40);var v=f.snap(40).sides().get(PCS);assertEquals(36,v.z3().referenceSlot());assertEquals(4,v.z3().elapsedSlots());assertEquals(10/(6000*.1402/Math.sqrt(19656)*2),v.z3().z(),1e-12);}
    @Test void I5(){var f=es();f.absentFrom(37);f.missing(37,"12:36:30");f.missing(39,"12:46:30");f.open();f.check(39);assertFalse(f.snap(39).exit().fired().contains(EXIT_DATA_GAP));gap(f,40);}
    @Test void I6(){var f=es();f.absentFrom(37);f.missing(37,"12:36:30");f.bar(38,6000,6000,5976,"12:48",true);f.missing(39,"12:46:30");f.open();f.check(40);assertFalse(f.snap(40).exit().fired().contains(EXIT_DATA_GAP));f.check(41);assertFalse(f.snap(41).exit().fired().contains(EXIT_DATA_GAP));gap(f,42);}
    @Test void I7(){var f=es();f.absentFrom(37);f.bar(39,6000,6000,5976,"12:52",true);f.bar(40,6000,6000,5976,"12:55:30",true);f.open();gap(f,40);f.fill(1,"12:51:40","1.25");f.check(41);closed(f,"EXIT_DATA_GAP","1.25");assertTrue(f.snap(40).exit().dataConservative());}
    @Test void I8(){var f=es();f.absentFrom(37);f.mark(40,"4.40");f.open();f.trigger(40,EXIT_SURVIVAL_CAP);assertEquals(List.of(EXIT_SURVIVAL_CAP,EXIT_DATA_GAP),f.snap(40).exit().fired());}
    @Test void I9(){var f=es();f.absentFrom(73);f.open();f.trigger(75,EXIT_TIME);assertFalse(f.snap(75).exit().fired().contains(EXIT_DATA_GAP));}
    @Test void I10(){var f=es();f.absentFrom(72);f.open();gap(f,75);}
    @Test void I11(){var f=es();for(int j=37;j<=75;j+=2)f.absent(j);f.open();f.check(75);for(int j=37;j<=75;j++){var s=f.snap(j);assertFalse(s.exit().fired().contains(EXIT_DATA_GAP));assertEquals(j%2==0,s.bars().getLast().status()==BarStatus.VALID);}}
    @Test void I12(){var f=es();f.bar(37,6000,5999,5976,"12:35:20",true);f.bar(38,6000,5999,5976,"12:40:20",true);f.open();gap(f,38);}
    @Test void I13(){var f=es();f.absentFrom(37);f.bar(38,6000,6000,5976,"12:40:20",true);f.open();f.check(39);assertFalse(f.snap(39).exit().fired().contains(EXIT_DATA_GAP));f.check(41);assertEquals(BarStatus.MISSING,f.snap(41).bars().get(38).status());assertEquals(BarStatus.PENDING,f.snap(41).bars().get(39).status());gap(f,42);}
    private Fixture lateDeep(){var f=esu();f.bar(76,5958,5959,5957,"15:50:20",true);f.mark(76,"1.90");f.open();f.hold();f.trigger(76,EXIT_DEEP_BREAK);assertEquals(t("15:56"),f.orders.getLast().validUntil());return f;}
    private Fixture lateGap(boolean recovered){var f=esu();f.absent(76);if(recovered)f.bar(76,5975,5976,5974,"15:52",true);f.mark(76,"0.06");f.open();f.hold();f.trigger(76,EXIT_LATE_DATA);assertTrue(f.snap(76).exit().dataConservative());assertEquals(t("15:56"),f.orders.getLast().validUntil());return f;}
    @Test void e2MissingVixProductionPath(){
        for(String debit:List.of("0.02","0.09")) {
            var f=esu();
            // Make the adverse displacement old enough to expire before the late decision.
            for(int slot=58;slot<=75;slot++)
                f.bar(slot,5980,5981,5979,end(slot).plusSeconds(20).toString(),true);
            f.pending.removeIf(o->o instanceof Vix v&&!v.observed().isBefore(end(day,73))&&!v.observed().isAfter(end(day,75)));
            f.mark(75,debit);
            f.open();
            boolean harvest=debit.equals("0.09");
            f.trigger(75,harvest?EXIT_HARVEST:EXIT_TIME);
            var snapshot=f.snap(75);
            var side=snapshot.sides().get(PCS);
            var exit=snapshot.exit();
            assertEquals(BarStatus.VALID,snapshot.bars().getLast().status());
            assertTrue(side.evaluable());assertNull(side.volatility().current());
            assertEquals(PressureEvidence.Volatility.U,side.volatility().state());
            assertEquals(PressureEvidence.Price.NONE,side.price());
            assertEquals(PressureEvidence.State.CONFLICTED_DATA,side.state());
            assertEquals(3,side.classification().row());assertEquals(List.of("VIX_UNDETERMINED"),side.classification().reasons());
            assertEquals(List.of(PressureEvidence.Volatility.N,PressureEvidence.Volatility.N,PressureEvidence.Volatility.N,
                    PressureEvidence.Volatility.N,PressureEvidence.Volatility.N,PressureEvidence.Volatility.N,
                    PressureEvidence.Volatility.U),exit.inputs().lateWarnings());
            assertNull(snapshot.storedEntry().line());
            assertEquals(0,bd("0.324").compareTo(exit.harvestNumerator()));assertEquals(1,exit.harvestDenominator());
            assertEquals(0,bd("4.86").compareTo(exit.baseHarvestNumerator()));
            assertEquals(25/(6000*.1402/Math.sqrt(19656)*Math.sqrt(3)),exit.cushion(),1e-12);
            assertEquals(List.of(harvest?EXIT_HARVEST:EXIT_TIME),exit.fired());
            assertEquals(harvest,exit.dataConservative());assertFalse(exit.hold());
            assertEquals(List.of("NO_TRIGGER","NO_TRIGGER","NO_TRIGGER","NO_TRIGGER",harvest?"FIRED":"NO_TRIGGER",harvest?"NOT_EVALUATED":"FIRED"),
                    exit.evaluated().stream().map(TradingDecisions.RuleEvaluation::status).toList());
            if(harvest)assertNull(exit.lateConditions());
            else {
                var late=exit.lateConditions();
                assertTrue(late.priceValid());assertFalse(late.vixDeterminate());assertFalse(late.stateFavorable());
                assertNull(late.effectiveVix());assertNull(exit.lateCushion());assertNull(late.cushionPass());
                assertTrue(late.linePass());assertTrue(late.warningsPass());
            }
            assertEquals(2,f.orders.size());assertEquals(Execution.Action.BUY_TO_CLOSE,f.orders.getLast().action());
        }
    }
    @Test void J11(){lateDeep();}
    @Test void J12(){var f=lateDeep();f.advance(t("15:56"));f.finalZero(1,"15:56:20",Execution.Status.CANCELLED);assertEquals(t("15:56:20"),f.orders.getLast().submitted());assertEquals(t("16:01:20"),f.orders.getLast().validUntil());f.advance(t("16:00"));f.finalZero(2,"16:00:10",Execution.Status.CANCELLED);f.settle("5952.30");closed(f,"EXIT_DEEP_BREAK_SETTLED","2.70");assertEquals(3,f.orders.size());}
    @Test void J13(){var f=esu();f.bar(76,5975,5976,5974,"15:50:20",true);f.mark(76,"0.05");f.open();f.hold();f.check(76);assertNull(f.snap(76).exit().reason());f.settle("5978.10");closed(f,"SETTLED_LATE_HOLD","0.00");}
    @Test void J15(){var f=esu();f.bar(76,5975,5976,5974,"15:50:20",true);f.open();f.hold();f.check(76);assertTrue(f.snap(76).exit().markUnavailable());assertEquals("LATE_CHECK_UNAVAILABLE(R1)",f.snap(76).reason());assertNull(f.snap(76).exit().reason());assertEquals(V001Session.State.LATE_HOLD,f.session.state());f.settle("5978.10");closed(f,"SETTLED_LATE_HOLD","0.00");}
    @Test void J16(){lateGap(false);}
    @Test void J19(){var f=lateGap(true);f.advance(t("15:52"));assertEquals(V001Session.State.EXIT_PENDING,f.session.state());assertEquals(2,f.orders.size());f.zeroUntilClose();f.settle("5978.10");f.advance(t("16:10"));closed(f,"EXIT_LATE_DATA_SETTLED","0.00");}
    @Test void J22(){var f=lateGap(false);f.advance(t("15:56"));f.finalZero(1,"15:56:20",Execution.Status.CANCELLED);assertEquals(t("15:56:20"),f.orders.getLast().submitted());f.advance(t("16:00"));f.finalZero(2,"16:00:10",Execution.Status.CANCELLED);f.settle("5978.10");closed(f,"EXIT_LATE_DATA_SETTLED","0.00");assertEquals(3,f.orders.size());}
    @Test void J23(){assertFalse(TradingDecisions.harvestEligible(bd("0.50"),bd("0.50"),bd("0.324"),1));lateGap(false);}
    private Fixture deep(){var f=es();f.bar(42,5969,5970,5968,"13:00:20",true);f.open();f.trigger(42,EXIT_DEEP_BREAK);return f;}
    @Test void K1(){var f=deep();f.zeroUntilClose();f.settle("5951.00");closed(f,"EXIT_DEEP_BREAK_SETTLED","4.00");assertTrue(f.orders.stream().allMatch(o->o.submitted().isBefore(t("16:00"))));}
    @Test void K2(){var f=es();f.absentFrom(37);f.open();gap(f,40);assertTrue(f.snap(40).exit().markUnavailable());}
    private Fixture exception(){var f=deep();f.partial(1,"13:01:30");assertEquals(V001Session.State.EXCEPTION,f.session.state());assertTrue(f.note("EXECUTION_EXCEPTION"));var corrective=f.orders.getLast();assertEquals(Execution.Action.FLATTEN_RESIDUAL,corrective.action());assertEquals(1,corrective.legs().size());assertEquals(bd("5945"),corrective.legs().getFirst().leg().strike());assertEquals(-1,corrective.legs().getFirst().quantity());return f;}
    @Test void K3(){var f=exception();f.fill(2,"13:02","1.00");assertEquals(V001Session.State.CLOSED,f.session.state());assertEquals("EXCEPTION_FLATTENED",f.session.closure().reason().name());assertEquals("EXIT_DEEP_BREAK",f.session.closure().originalTrigger().name());}
    @Test void K4(){var f=exception();f.zeroUntilClose();f.settle("5940");assertEquals(V001Session.State.CLOSED,f.session.state());assertEquals("EXCEPTION_SETTLED",f.session.closure().reason().name());assertEquals(1,f.session.closure().settledExposure().values().iterator().next());}
    @Test void K5(){var f=deep();f.advance(t("16:00"));assertNull(f.session.closure());assertNotEquals(V001Session.State.CLOSED,f.session.state());}
    @Test void M7(){for(String[] test:new String[][]{{"6047.30","2.30"},{"6061.00","10.00"},{"6044.90","0.00"}}){var f=new Fixture(30,true,CCS);f.open();f.hold();f.settle(test[0]);closed(f,"SETTLED_LATE_HOLD",test[1]);assertEquals(0,bd("6046.06").compareTo(f.pair.shortStrike().add(bd("1.06"))));}}
    @Test void G18(){var f=es();f.absent(20);f.check(20);assertEquals("WAIT_BAR_PENDING",f.snap(20).reason());f.check(21);assertEquals("WAIT_BAR_PENDING",f.snap(21).reason());f.check(22);assertEquals("NO_TRADE_DATA_GAP",f.snap(22).reason());assertEquals(V001Session.State.DONE_NO_TRADE,f.session.state());assertTrue(f.orders.isEmpty());}}
