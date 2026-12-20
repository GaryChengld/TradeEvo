package com.tradeevo.strategies.spxv002;

import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalTime;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import com.tradeevo.pricing.SpreadDirection;
import com.tradeevo.strategies.spxv001.Execution;
import com.tradeevo.strategies.spxv001.SessionInputs.*;
import static com.tradeevo.strategies.spxv002.V002Inputs.*;
import static org.junit.jupiter.api.Assertions.*;

// Restricted original frozen examples. Prepared only; no execution authority in O1.
class V002FrozenFocusedOriginalExamplesTest {
    private final CalendarDay day = new CalendarDay(LocalDate.of(2000,1,3),Day.NORMAL);

    private Delivery bar(CalendarDay calendar,int slot,double close,boolean usable) {
        return new Delivery(end(calendar,slot),end(calendar,slot).plusSeconds(20),close,close+1,close-1,close,usable);
    }
    private record Input(Instant time,Object value) {}
    private record Result(V002Session session,V002Journal journal) {}
    private Result initialize(BarEvent first,BarEvent second) {
        var journal=new V002Journal();
        var execution=new Execution() {
            @Override public void submit(Order order) { fail("No order expected during initialization"); }
            @Override public void cancel(Order order,Instant at) { fail("No cancellation expected"); }
        };
        var session=new V002Session(new SessionContext(day,LocalTime.of(16,0),null,"fixture"),
                new V002Journal.Identity(V002Session.VERSION,V002Session.REVISION,V002Session.SOURCE_COMMIT,
                        "fixture","supplied-model",Map.of(),Variant.EP_F,V002Journal.effectiveParameters()),
                Evidence.CONTROLLED,new Designation("ADD","SPY",day.at(LocalTime.of(9,0)),Evidence.CONTROLLED),
                List.of(),null,execution,journal);
        List<Input> events=new ArrayList<>();
        if(first!=null) events.add(new Input(first.available(),first));
        if(second!=null) events.add(new Input(second.available(),second));
        for(int j=3;j<=6;j++) {
            var bar=bar(day,j,6000,true);
            events.add(new Input(bar.available(),bar));
        }
        var one=new Vix(14.02,end(day,1),end(day,1).plusSeconds(10),true);
        var two=new Vix(14.10,end(day,2),end(day,2).plusSeconds(10),true);
        events.add(new Input(one.available(),one));
        events.add(new Input(two.available(),two));
        events.sort(java.util.Comparator.comparing(Input::time));
        List<V002Session.Receipt> receipts=new ArrayList<>();
        long sequence=0;
        for(var item:events) receipts.add(new V002Session.Receipt(item.time(),++sequence,Evidence.CONTROLLED,item.value(),item.value()));
        session.advanceTo(cutoff(day,6),receipts);
        return new Result(session,journal);
    }
    private V002Session.DecisionSnapshot init(Result result) {
        return result.session().snapshots().getLast();
    }
    private void assertSeek(Result result,int origin,String path) {
        var decision=init(result);
        assertEquals(LocalTime.of(10,0),decision.nominal());
        assertEquals(Integer.valueOf(origin),decision.origin());
        assertEquals(path,decision.diagnostics().openingPath());
        assertEquals(6000.0,decision.diagnostics().referenceSpot());
        assertEquals(14.02,decision.rulerVix().value());
        assertEquals(6000.0*(14.02/100.0)/Math.sqrt(19656.0),decision.ruler(),1e-12);
        assertEquals(com.tradeevo.strategies.spxv001.V001Session.State.SEEK,result.session().state());
    }
    @Test void A1() {
        var first=new Delivery(end(day,1),day.at(LocalTime.of(9,35,20)),5998,6003,5996,6000,true);
        assertSeek(initialize(first,bar(day,2,6000,true)),1,"BAR1");
    }
    @Test void A2() {
        var late=new Delivery(end(day,1),day.at(LocalTime.of(9,47)),5998,6003,5996,6000,true);
        var result=initialize(late,bar(day,2,6000,true));
        assertSeek(result,2,"BAR2_FALLBACK");
        var first=init(result).bars().getFirst();
        assertEquals(BarStatus.MISSING,first.status());
        assertEquals(day.at(LocalTime.of(9,45)),first.statusTime());
        assertTrue(init(result).diagnostics().barExceptions().stream().anyMatch(e -> e.flag()==BarFlag.LATE_BAR));
    }
    private void noTrade(Result result) {
        assertNull(init(result).origin());
        assertEquals("NO_TRADE_DATA_GAP",init(result).reason());
        assertEquals(com.tradeevo.strategies.spxv001.V001Session.State.DONE_NO_TRADE,result.session().state());
    }
    @Test void A3() {
        var invalid=new Delivery(end(day,1),end(day,1).plusSeconds(20),5998,5999,5996,6000,true);
        var result=initialize(invalid,bar(day,2,6000,true));
        assertEquals(BarStatus.INVALID,init(result).bars().getFirst().status());
        noTrade(result);
    }
    @Test void A4() {
        var result=initialize(null,null);
        assertEquals(BarStatus.MISSING,init(result).bars().get(0).status());
        assertEquals(BarStatus.MISSING,init(result).bars().get(1).status());
        noTrade(result);
    }
    @Test void A5() {
        var result=initialize(null,bar(day,2,6000,false));
        assertEquals(BarStatus.MISSING,init(result).bars().get(0).status());
        assertEquals(BarStatus.INVALID,init(result).bars().get(1).status());
        noTrade(result);
    }
    private List<BarCheck> priorBars(CalendarDay prior,int count) {
        List<BarCheck> result=new ArrayList<>();
        for(int j=1;j<=count;j++){
            var event=bar(prior,j,6000+j,true);
            result.add(new BarCheck(event.end(),BarStatus.VALID,event.available(),event));
        }
        return result;
    }
    @Test void D8() {
        var prior=new CalendarDay(day.date().minusDays(1),Day.NORMAL);
        var bars=priorBars(prior,78);
        bars.set(39,new BarCheck(end(prior,40),BarStatus.MISSING,end(prior,40).plusSeconds(600),null));
        var levels=PriorLevels.from(new PriorSession(prior.date(),LocalTime.of(16,0),false,bars,Evidence.CONTROLLED,"fixture"));
        assertEquals(Integer.valueOf(1),levels.origin());
        assertEquals("PREV_RANGE_GAP",levels.rangeReason());
        assertNull(levels.high());
        assertNull(levels.low());
        assertEquals(6078.0,levels.close());
    }
    @Test void D9() {
        var regular=new CalendarDay(day.date().minusDays(1),Day.NORMAL);
        var regularBars=priorBars(regular,78);
        var invalid=bar(regular,78,6078,false);
        regularBars.set(77,new BarCheck(invalid.end(),BarStatus.INVALID,invalid.available(),invalid));
        var a=PriorLevels.from(new PriorSession(regular.date(),LocalTime.of(16,0),false,regularBars,Evidence.CONTROLLED,"fixture"));
        assertEquals("PREV_RANGE_GAP",a.rangeReason());
        assertEquals("PREV_CLOSE_UNAVAILABLE",a.closeReason());
        assertNull(a.high()); assertNull(a.low()); assertNull(a.close());
        var early=new CalendarDay(regular.date(),Day.EARLY_CLOSE);
        var b=PriorLevels.from(new PriorSession(early.date(),LocalTime.of(13,0),true,priorBars(early,42),Evidence.CONTROLLED,"fixture"));
        assertEquals(6042.0,b.close());
        assertEquals(6043.0,b.high());
        assertEquals(6000.0,b.low());
        var c=PriorLevels.from(null);
        assertEquals("PREV_UNAVAILABLE",c.rangeReason());
        assertNull(c.high());assertNull(c.low());assertNull(c.close());
    }
    @Test void G20() {
        List<BarCheck> supplied=new ArrayList<>();
        for(int j=1;j<30;j++) {
            var delivery=bar(day,j,6000,true);
            supplied.add(new BarCheck(delivery.end(),BarStatus.VALID,delivery.available(),delivery));
        }
        supplied.add(new BarCheck(end(day,30),BarStatus.PENDING,null,null));
        Map<SpreadDirection,PressureEvidence.SideView> sides=new java.util.EnumMap<>(SpreadDirection.class);
        Map<SpreadDirection,PressureEvidence.SideView> previous=new java.util.EnumMap<>(SpreadDirection.class);
        for(var side:SpreadDirection.values()) {
            var quiet=PressureEvidence.classifyDetailed(Variant.EP_F,true,PressureEvidence.Price.NONE,
                    PressureEvidence.Volatility.N,PressureEvidence.Add.NEUTRAL,false);
            previous.put(side,new PressureEvidence.SideView(side,true,PressureEvidence.Price.NONE,
                    new PressureEvidence.VixSummary(PressureEvidence.Volatility.N,null,null,null,null,null),
                    null,quiet.state(),quiet,null,null,null,null,false,false,List.of()));
            var actual=new PressureEvidence(Variant.EP_F).advance(side,day,supplied,List.of(),null,List.of(),1,30,6.0,false);
            assertEquals(PressureEvidence.State.CONFLICTED_DATA,actual.state());
            assertTrue(actual.classification().reasons().contains("PRICE_UNOBSERVED"));
            sides.put(side,actual);
        }
        var entry=TradingDecisions.enter(Variant.EP_F,day.date(),1,30,cutoff(day,30),supplied,null,null,sides,previous,
                List.of(),()->fail("No valuation request"),List.of(),null);
        assertEquals("WAIT_BAR_PENDING",entry.reason());
        assertNull(entry.selected());
    }
}
