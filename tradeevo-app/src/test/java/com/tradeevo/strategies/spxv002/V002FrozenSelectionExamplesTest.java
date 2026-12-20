package com.tradeevo.strategies.spxv002;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.LocalTime;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import com.tradeevo.pricing.OptionType;
import com.tradeevo.pricing.SpreadDirection;
import com.tradeevo.strategies.spxv001.SessionInputs.*;
import com.tradeevo.strategies.spxv001.Valuations.*;
import org.junit.jupiter.api.Test;
import static com.tradeevo.strategies.spxv002.V002Inputs.*;
import static com.tradeevo.strategies.spxv002.TradingDecisions.*;
import static com.tradeevo.strategies.spxv002.PressureEvidence.*;
import static org.junit.jupiter.api.Assertions.*;

// Restricted entry/structural-line rule and component fixtures.
class V002FrozenSelectionExamplesTest {
    final CalendarDay day=new CalendarDay(LocalDate.of(2000,1,3),Day.NORMAL);
    final SpreadDirection PCS=SpreadDirection.BULL_PUT,CCS=SpreadDirection.BEAR_CALL;
    final Series series=new Series("fixture",day.date());
    private BigDecimal bd(String x){return new BigDecimal(x);}
    private Map<Integer,String> credits(Object... values){
        Map<Integer,String> map=new LinkedHashMap<>();for(int i=0;i<values.length;i+=2)map.put((Integer)values[i],(String)values[i+1]);return map;
    }
    private Pair pair(SpreadDirection side,int strike){return new Pair(series,side,BigDecimal.valueOf(strike),BigDecimal.valueOf(strike+(side==PCS?-10:10)));}
    private SideView side(SpreadDirection side,State state){
        var attempt=state==State.DEFICIT?new Attempt(1,29,27,29,side==PCS?5987.5:6012,29,List.of(new EvidenceFlag(Flag.REVERSAL,30)),false):null;
        return new SideView(side,true,state==State.DEFICIT?Price.A_CONTRADICTED:state.building()?Price.P:Price.NONE,
                new VixSummary(Volatility.N,null,null,null,null,null),null,state,null,attempt,null,null,null,false,state.building(),List.of());
    }
    private List<BarCheck> bars(int n,int f,double spot,double low,double high){
        List<BarCheck> result=new ArrayList<>();
        for(int j=1;j<=n;j++){
            if(j==1&&f==2){result.add(new BarCheck(end(day,j),BarStatus.MISSING,end(day,j).plusSeconds(600),null));continue;}
            double c=j==n?spot:6000;
            double l=j==10?low:Math.min(c,6000)-1,h=j==10?high:Math.max(c,6000)+1;
            var b=new Delivery(end(day,j),end(day,j).plusSeconds(20),c,h,l,c,true);
            result.add(new BarCheck(b.end(),BarStatus.VALID,b.available(),b));
        }
        return result;
    }
    private PriorLevels prior(boolean fallback,Evidence evidence){
        var previous=new CalendarDay(day.date().minusDays(1),Day.NORMAL);
        List<BarCheck> bars=new ArrayList<>();
        for(int j=1;j<=78;j++){
            if(j==1&&fallback){bars.add(new BarCheck(end(previous,j),BarStatus.MISSING,end(previous,j).plusSeconds(600),null));continue;}
            double c=j==78?6010:6000;
            var d=new Delivery(end(previous,j),end(previous,j).plusSeconds(20),c,j==12?6025:c+1,j==12?5988:c-1,c,true);
            bars.add(new BarCheck(d.end(),BarStatus.VALID,d.available(),d));
        }
        return PriorLevels.from(new PriorSession(previous.date(),LocalTime.of(16,0),false,bars,evidence,"fixture"));
    }
    private Entry enter(int n,int f,double spot,double low,double high,State pcs,State ccs,State previousPcs,State previousCcs,
                        Map<Integer,String> puts,Map<Integer,String> calls,Double vwap,PriorLevels prior){
        var t=end(day,n);var a=t.plusSeconds(20);
        Map<Pair,com.tradeevo.strategies.spxv001.Valuations.Value> marks=new LinkedHashMap<>();
        List<Listing> listings=new ArrayList<>();
        for(var side:List.of(PCS,CCS)){
            var prices=side==PCS?puts:calls;
            if(prices.isEmpty())continue;
            var strikes=new LinkedHashSet<BigDecimal>();
            for(var e:prices.entrySet()){
                var p=pair(side,e.getKey());strikes.add(p.shortStrike());strikes.add(p.longStrike());
                marks.put(p,new com.tradeevo.strategies.spxv001.Valuations.Value(bd(e.getValue()),a,true));
            }
            listings.add(new Listing(series,side==PCS?OptionType.PUT:OptionType.CALL,strikes,a));
        }
        var snapshot=new Snapshot(t,a,Source.MODEL,marks,Map.of(),"fixture-model");
        var views=Map.of(PCS,side(PCS,pcs),CCS,side(CCS,ccs));
        var previous=Map.of(PCS,side(PCS,previousPcs),CCS,side(CCS,previousCcs));
        var vwaps=java.util.Collections.nCopies(n,new Vwap.Value(vwap==null?Vwap.Status.PREFIX_PENDING:Vwap.Status.AVAILABLE,vwap));
        return TradingDecisions.enter(Variant.EP_F,day.date(),f,n,cutoff(day,n),bars(n,f,spot,low,high),
                new Vix(14.02,t,a,true),.70,views,previous,listings,()->snapshot,vwaps,prior);
    }
    private Entry single(int n,int f,double spot,State state,Map<Integer,String> puts,Double vwap,PriorLevels prior){
        return enter(n,f,spot,5975,6030,state,State.BUILDING_OBSERVED,state,State.BUILDING_OBSERVED,puts,Map.of(),vwap,prior);
    }
    private SideEntry pcs(Entry entry){return entry.sides().stream().filter(s->s.side()==PCS).findFirst().orElseThrow();}
    private void selected(Entry e,SpreadDirection side,int strike){assertNotNull(e.selected());assertEquals(pair(side,strike),e.selected().pair());}
    private Map<Integer,String> puts(){return credits(5970,"2.05",5965,"1.62",5960,"1.31",5955,"1.08",5950,"0.92");}
    private Map<Integer,String> calls(){return credits(6035,"1.41",6040,"1.12",6045,"0.97");}
    private Entry g(double high,State p,State c){return enter(30,1,6000,5975,high,p,c,p,c,puts(),calls(),5992.0,prior(false,Evidence.CONTROLLED));}
    @Test void A7(){var entry=enter(13,2,6000,5990,6030,State.QUIET,State.BUILDING_OBSERVED,State.QUIET,State.BUILDING_OBSERVED,
            credits(5950,"1.21",5945,"1.03",5940,"0.94"),Map.of(),5992.0,prior(false,Evidence.CONTROLLED));
        selected(entry,PCS,5945);assertEquals("ENTER_PCS",entry.reason());assertTrue(entry.globalSteps().stream().anyMatch(s->s.step()==2&&"PASS".equals(s.status())));}
    @Test void D3(){var e=single(30,1,6000,State.DEFICIT,credits(5955,"1.08"),5992.0,prior(false,Evidence.CONTROLLED));selected(e,PCS,5955);assertEquals(new Line(5992,LineType.VWAP),e.selected().line());
        assertTrue(pcs(e).lines().stream().anyMatch(l->l.type()==LineType.SESSION_EXTREME&&Boolean.FALSE.equals(l.qualifies())));}
    @Test void D4(){var e=single(30,1,6000,State.DEFICIT,credits(5955,"1.08"),null,prior(false,Evidence.CONTROLLED));assertEquals(new Line(5988,LineType.PREV_LOW),e.selected().line());}
    @Test void D5(){var e=single(30,1,5991,State.DEFICIT,credits(5955,"1.08"),5992.0,prior(false,Evidence.CONTROLLED));assertTrue(pcs(e).lines().stream().anyMatch(l->l.type()==LineType.VWAP&&!Boolean.TRUE.equals(l.qualifies())));}
    @Test void D7(){var p=prior(true,Evidence.CONTROLLED);assertNull(p.low());assertEquals(5988.0,p.observedLow());assertEquals("PREV_RANGE_INCOMPLETE_FALLBACK",p.rangeReason());assertEquals(6010.0,p.close());
        var e=single(30,1,6000,State.DEFICIT,credits(5955,"1.08"),null,p);assertEquals(new Line(5987.5,LineType.ATTEMPT),e.selected().line());}
    @Test void D10(){var a=single(30,2,6000,State.DEFICIT,credits(5955,"1.08"),null,prior(false,Evidence.CONTROLLED));assertEquals(new Line(5988,LineType.PREV_LOW),a.selected().line());
        var b=enter(30,2,6000,5975,6030,State.QUIET,State.BUILDING_OBSERVED,State.QUIET,State.BUILDING_OBSERVED,credits(5955,"1.08"),Map.of(),null,prior(true,Evidence.CONTROLLED));selected(b,PCS,5955);assertNull(b.selected().line());assertEquals("ENTER_PCS",b.reason());}
    @Test void D19(){for(Evidence evidence:List.of(Evidence.OBSERVED,Evidence.MODELED)){
        var pd=new CalendarDay(day.date().minusDays(1),Day.EARLY_CLOSE);var priorBars=new ArrayList<BarCheck>();for(int j=1;j<=42;j++){var d=new Delivery(end(pd,j),end(pd,j).plusSeconds(20),6000,6001,5999,6000,true);priorBars.add(new BarCheck(d.end(),BarStatus.VALID,d.available(),d));}var context=new PriorSession(pd.date(),null,true,priorBars,evidence,"fixture early close");
        var p=PriorLevels.from(context);assertNull(p.high());assertNull(p.low());assertNull(p.close());assertEquals("PREV_CLOSE_TIME_UNKNOWN",p.rangeReason());assertEquals("PREV_CLOSE_TIME_UNKNOWN",p.closeReason());assertEquals(evidence,p.finality());
        assertEquals("ENTER_PCS",single(30,1,6000,State.QUIET,credits(5955,"1.08"),null,p).reason());
    }}
    @Test void G3(){var e=g(6030,State.QUIET,State.QUIET);assertEquals("WAIT_SIDE_TIE",e.reason());assertNull(e.selected());}
    @Test void G4(){var e=g(6035,State.QUIET,State.QUIET);selected(e,PCS,5955);assertEquals("RANGE_BUFFER",e.sideSelectionRule());}
    @Test void G5(){var p=new EntryReference(pair(PCS,5955),6000,14.02,1.08,null,.75,State.QUIET,"fixture");var c=new EntryReference(pair(CCS,6045),6000,14.02,1.08,null,.50,State.QUIET,"fixture");
        var result=selectSide(List.of(p,c));assertEquals(p,result.selected());assertEquals("RANGE_BUFFER",result.rule());}
    @Test void G6(){var e=single(30,1,6000,State.QUIET,credits(5960,"1.31",5955,"1.00",5950,"0.99"),5992.0,prior(false,Evidence.CONTROLLED));selected(e,PCS,5955);}
    @Test void G7(){var e=single(30,1,6000,State.QUIET,credits(5960,"0.99",5955,"0.98",5950,"0.97"),5992.0,prior(false,Evidence.CONTROLLED));assertEquals("NO_CONTRACT(FLOOR)",pcs(e).reason());}
    @Test void G8(){var a=single(30,1,6000,State.QUIET,credits(5960,"1.51",5955,"0.96"),5992.0,prior(false,Evidence.CONTROLLED));assertEquals("NO_CONTRACT(CAP)",pcs(a).reason());assertEquals(pair(PCS,5960),pcs(a).selected());
        var b=single(30,1,6000,State.QUIET,credits(5960,"1.50",5955,"0.96"),5992.0,prior(false,Evidence.CONTROLLED));selected(b,PCS,5960);}
    @Test void G9(){var e=single(42,1,6000,State.QUIET,credits(5985,"1.03",5980,"0.97"),5992.0,prior(false,Evidence.CONTROLLED));selected(e,PCS,5985);assertTrue(e.selected().cushion()>.40&&e.selected().cushion()<=.70);assertNull(e.selected().line());}
    @Test void G10(){var e=single(42,1,6000,State.QUIET,credits(5990,"1.02",5985,"0.95"),5992.0,prior(false,Evidence.CONTROLLED));assertEquals("NO_CONTRACT(PLACEMENT)",pcs(e).reason());assertTrue(placementRejected(.40));}
    @Test void G16(){var e=g(6030,State.QUIET,State.BUILDING_OBSERVED);selected(e,PCS,5955);assertEquals("ONLY_ELIGIBLE_SIDE",e.sideSelectionRule());}
    @Test void G28(){var e=single(30,1,6000,State.QUIET,credits(5975,"1.02",5970,"0.96"),5992.0,prior(false,Evidence.CONTROLLED));selected(e,PCS,5975);assertTrue(e.selected().cushion()>.40&&e.selected().cushion()<=.70);assertNull(e.selected().line());
        var b=bars(31,1,6000,5975,6030);var actual=TradingDecisions.exit(31,e.selected(),bd("1.02"),b,side(PCS,State.BUILDING_OBSERVED),.70,List.of(),null,false);assertEquals(ExitReason.EXIT_DETERIORATION,actual.reason());assertEquals("CUSHION",actual.deterioration());}
    @Test void G29(){var label=day.at(LocalTime.of(10,55));var received=new Vix(14.02,label,label.plusSeconds(5),true);
        var actual=PressureEvidence.vixWindow(List.of(received),"CURRENT",day.at(LocalTime.of(10,50)),cutoff(day,18),cutoff(day,18),false,new ArrayList<>(),new ArrayList<>());
        assertEquals(received,actual);assertEquals(14.02,actual.value());var q=Map.of(PCS,side(PCS,State.QUIET),CCS,side(CCS,State.BUILDING_OBSERVED));var entry=direct(18,bars(18,1,6000,5975,6030),actual,.70,q,q,()->mark(18));assertTrue(entry.globalSteps().stream().anyMatch(s->s.step()==3&&"PASS".equals(s.status())));}
    @Test void M1(){var e=enter(30,1,6000,5990,6030,State.BUILDING_OBSERVED,State.QUIET,State.BUILDING_OBSERVED,State.QUIET,Map.of(),credits(6040,"1.21",6045,"1.06",6050,"0.94"),5992.0,prior(false,Evidence.CONTROLLED));selected(e,CCS,6045);assertEquals("ENTER_CCS",e.reason());}
    @Test void M2(){var e=enter(30,1,6000,5990,6030,State.QUIET,State.DEFICIT,State.QUIET,State.DEFICIT,credits(5955,"1.08"),credits(6045,"1.06"),5992.0,prior(false,Evidence.CONTROLLED));selected(e,CCS,6045);assertEquals("DEFICIT_PREFERENCE",e.sideSelectionRule());}
    @Test void M3(){var e=enter(30,1,6000,5980,6005,State.QUIET,State.QUIET,State.QUIET,State.QUIET,credits(5955,"1.08"),credits(6045,"1.06"),5992.0,prior(false,Evidence.CONTROLLED));selected(e,CCS,6045);assertEquals("RANGE_BUFFER",e.sideSelectionRule());}
    @Test void G1(){
        var first=enter(30,1,6000,5975,6030,State.QUIET,State.BUILDING_OBSERVED,State.CONFLICTED_ATTEMPT,State.BUILDING_OBSERVED,
                puts(),Map.of(),5992.0,prior(false,Evidence.CONTROLLED));assertEquals("WAIT_PERSISTENCE",pcs(first).reason());assertNull(first.selected());
        var next=enter(31,1,6000,5975,6030,State.QUIET,State.BUILDING_OBSERVED,State.QUIET,State.BUILDING_OBSERVED,
                puts(),Map.of(),5992.0,prior(false,Evidence.CONTROLLED));assertTrue(pcs(next).steps().stream().anyMatch(s->s.step()==6&&"PASS".equals(s.status())));
    }
    @Test void G2(){
        var selection=g(6030,State.DEFICIT,State.QUIET);selected(selection,PCS,5955);assertEquals("DEFICIT_PREFERENCE",selection.sideSelectionRule());
        List<com.tradeevo.strategies.spxv001.Execution.Order> orders=new ArrayList<>();
        List<LocalTime> holdingChecks=new ArrayList<>();
        var port=new com.tradeevo.strategies.spxv001.Execution(){
            @Override public void submit(Order order){orders.add(order);}
            @Override public void cancel(Order order,java.time.Instant at){}
        };
        // Component-level supplied side summaries drive the actual selected directive into the shared lifecycle.
        var policy=new com.tradeevo.strategies.spxv001.V001Session.GridPolicy(){
            public LocalTime lastEntry(){return LocalTime.of(13,30);}
            public LocalTime lastGrid(){return LocalTime.of(15,50);}
            public BigDecimal selectionCap(){return CREDIT_CAP;}
            public Directive evaluate(LocalTime nominal,java.time.Instant cutoff,com.tradeevo.strategies.spxv001.V001Session.State state,
                    com.tradeevo.strategies.spxv001.V001Session.Position position,com.tradeevo.strategies.spxv001.V001Session.History history,List<BarCheck> checks){
                if(nominal.equals(LocalTime.of(10,0)))return new Directive(Action.SEEK,null,null,null);
                if(nominal.equals(LocalTime.NOON))return new Directive(Action.ENTER,com.tradeevo.strategies.spxv001.EntryEvaluation.Reason.ENTER_PCS,selection.selected().pair(),selection.selected().spot());
                if(position!=null)holdingChecks.add(nominal);
                return new Directive(Action.NONE,null,null,null);
            }
        };
        var shared=new com.tradeevo.strategies.spxv001.V001Session(day,Source.MODEL,port,policy);
        var history=new com.tradeevo.strategies.spxv001.V001Session.History(bars(31,1,6000,5975,6030).stream().map(BarCheck::firstDelivery).map(BarEvent.class::cast).toList(),List.of(),List.of(),List.of());
        shared.advanceTo(cutoff(day,30),history,List.of());var order=orders.getFirst();assertEquals(pair(PCS,5955),order.pair());
        assertEquals(0,bd("1.00").compareTo(order.minimumCredit()));assertEquals(cutoff(day,30),order.submitted());assertEquals(cutoff(day,31),order.validUntil());
        var at=day.at(LocalTime.of(12,1,30));var fills=new ArrayList<com.tradeevo.execution.FillLedger.Fill<Leg>>();var finality=new LinkedHashMap<Leg,Integer>();
        for(var leg:order.legs()){fills.add(new com.tradeevo.execution.FillLedger.Fill<>("fill-"+leg.leg().strike(),order.id(),leg.leg(),leg.quantity(),leg.quantity()<0?bd("3.08"):bd("2.00"),at));finality.put(leg.leg(),1);}
        shared.advanceTo(at,history,List.of(new com.tradeevo.strategies.spxv001.Execution.Report(1,order.id(),com.tradeevo.strategies.spxv001.Execution.Status.FILLED,at,at,fills,finality,bd("3.00"))));
        assertEquals(com.tradeevo.strategies.spxv001.V001Session.State.IN_POSITION,shared.state());shared.advanceTo(cutoff(day,31),history,List.of());assertEquals(List.of(LocalTime.of(12,5)),holdingChecks);
    }
    private Entry direct(int slot,List<BarCheck> bars,Vix vix,double activity,Map<SpreadDirection,SideView> current,Map<SpreadDirection,SideView> previous,
                         java.util.function.Supplier<Snapshot> valuation){
        var p=pair(PCS,5955);var at=end(day,slot).plusSeconds(20);
        return TradingDecisions.enter(Variant.EP_F,day.date(),1,slot,cutoff(day,slot),bars,vix,activity,current,previous,
                List.of(new Listing(series,OptionType.PUT,Set.of(p.shortStrike(),p.longStrike()),at)),valuation,
                java.util.Collections.nCopies(slot,new Vwap.Value(Vwap.Status.AVAILABLE,5992.0)),prior(false,Evidence.CONTROLLED));
    }
    private Snapshot mark(int slot){var at=end(day,slot).plusSeconds(20);return new Snapshot(end(day,slot),at,Source.MODEL,Map.of(pair(PCS,5955),new com.tradeevo.strategies.spxv001.Valuations.Value(bd("1.08"),at,true)),Map.of(),"fixture");}
    private Vix current(int slot){return new Vix(14.02,end(day,slot),end(day,slot).plusSeconds(20),true);}
    @Test void G19(){
        var q=Map.of(PCS,side(PCS,State.QUIET),CCS,side(CCS,State.QUIET));
        var conflicted=classify(Variant.EP_F,true,Price.NONE,Volatility.U,Add.NEUTRAL,false);assertEquals(State.CONFLICTED_DATA,conflicted);
        var prev=Map.of(PCS,side(PCS,conflicted),CCS,side(CCS,conflicted));
        var missing=direct(30,bars(30,1,6000,5975,6030),null,.70,prev,q,()->fail("G3 fails"));assertEquals("WAIT_VIX_STALE",missing.reason());
        var recovered=direct(31,bars(31,1,6000,5975,6030),current(31),.70,q,prev,()->fail("S6 fails"));
        assertTrue(recovered.sides().stream().allMatch(s->"WAIT_PERSISTENCE".equals(s.reason())));assertNull(recovered.selected());
        var next=direct(32,bars(32,1,6000,5975,6030),current(32),.70,q,q,()->mark(32));assertEquals("ENTER_PCS",next.reason());
    }
    @Test void G25(){
        var b=bars(29,1,6000,5975,6030);var d=new Delivery(end(day,20),end(day,20).plusSeconds(20),6000,6025.5,5975,6000,true);
        b.set(19,new BarCheck(d.end(),BarStatus.VALID,d.available(),d));
        double ruler=6000*.1402/Math.sqrt(19656);double activity=PressureEvidence.activity(b,1,29,ruler);assertTrue(activity>1.50);
        var views=Map.of(PCS,side(PCS,State.DEFICIT),CCS,side(CCS,State.QUIET));
        var blocked=direct(29,b,current(29),activity,views,views,()->fail("G4 fails"));assertEquals("WAIT_ACTIVITY",blocked.reason());
        var next=g(6030,State.DEFICIT,State.QUIET);assertEquals("ENTER_PCS",next.reason());assertTrue(pcs(next).steps().stream().anyMatch(s->s.step()==6&&"PASS".equals(s.status())));
    }
    private void persistence(int lateSlot,java.time.LocalTime delivered,boolean expectedPassAt30){
        var original=bars(31,1,6000,5975,6030);var events=new ArrayList<BarEvent>();for(var b:original)events.add(b.firstDelivery());
        var late=original.get(lateSlot-1).firstDelivery();events.set(lateSlot-1,new Delivery(late.end(),day.at(delivered),late.open(),late.high(),late.low(),late.close(),true));
        var grid=new Bars(day,Timing.R4.barGrace());grid.advance(end(29),cutoff(day,29),events);
        var b29=grid.checks();assertEquals(BarStatus.PENDING,b29.get(lateSlot-1).status());boolean evaluable=b29.getLast().status()==BarStatus.VALID;
        var before=classify(Variant.EP_F,evaluable,Price.NONE,Volatility.N,Add.NEUTRAL,false);
        assertEquals(expectedPassAt30?State.QUIET:State.CONFLICTED_DATA,before);
        var previous=Map.of(PCS,side(PCS,before),CCS,side(CCS,before));
        var q=Map.of(PCS,side(PCS,State.QUIET),CCS,side(CCS,State.QUIET));
        var blocked=direct(29,b29,current(29),.70,previous,previous,()->fail("Pending bar"));assertEquals("WAIT_BAR_PENDING",blocked.reason());
        grid.advance(end(30),cutoff(day,30),events);assertEquals(BarStatus.VALID,grid.checks().get(lateSlot-1).status());
        var next=direct(30,grid.checks(),current(30),.70,q,previous,()->mark(30));
        if(expectedPassAt30)assertEquals("ENTER_PCS",next.reason());
        else{assertTrue(next.sides().stream().allMatch(s->"WAIT_PERSISTENCE".equals(s.reason())));grid.advance(end(31),cutoff(day,31),events);assertEquals("ENTER_PCS",direct(31,grid.checks(),current(31),.70,q,q,()->mark(31)).reason());}
        assertEquals(BarStatus.PENDING,b29.get(lateSlot-1).status());
    }
    @Test void G26(){persistence(28,LocalTime.of(11,58),true);}
    @Test void G27(){persistence(29,LocalTime.of(11,57),false);}}
