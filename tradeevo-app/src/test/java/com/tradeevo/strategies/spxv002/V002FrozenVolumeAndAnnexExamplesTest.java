package com.tradeevo.strategies.spxv002;

import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalTime;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Set;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.tradeevo.pricing.OptionType;
import com.tradeevo.pricing.SpreadDirection;
import com.tradeevo.strategies.spxv001.Execution;
import com.tradeevo.strategies.spxv001.SessionInputs.*;
import com.tradeevo.strategies.spxv001.Valuations.*;
import com.tradeevo.strategies.spxv002.ForwardObservations.*;
import com.tradeevo.strategies.spxv002.HistoricalObservations.*;
import org.junit.jupiter.api.Test;
import static com.tradeevo.strategies.spxv002.V002Inputs.*;
import static com.tradeevo.strategies.spxv002.PressureEvidence.*;
import static org.junit.jupiter.api.Assertions.*;

// Restricted historical representation, pending volume and recovery fixture sources.
class V002FrozenVolumeAndAnnexExamplesTest {
    final CalendarDay day=new CalendarDay(LocalDate.of(2000,1,3),Day.NORMAL);
    private Reading spy(int slot,long volume,Instant visibility,String key){
        var end=end(day,slot);return new Reading(day.date(),Symbol.SPY,"SPY",new NativeKey(key.getBytes(java.nio.charset.StandardCharsets.UTF_8)),end,
                Semantics.INTERVAL,new Interval(end(day,slot-1),end),"id-"+key,0,null,Origin.AUTOMATED,ClockStatus.SYNCHRONIZED,
                end,end,visibility,slot,true,BigDecimal.valueOf(volume),Long.toString(volume),Evidence.CONTROLLED);
    }
    private ForwardObservations source(){return new ForwardObservations(day,new Designation("ADD","SPY",day.at(LocalTime.of(9,0)),Evidence.CONTROLLED),new V002Journal());}
    private List<BarCheck> bars(int n){
        var list=new ArrayList<BarCheck>();
        for(int j=1;j<=n;j++){
            double c=j==29?5990:j==30?5996:j==31?5997:j<=28?5994:6000;
            var d=new Delivery(end(day,j),end(day,j).plusSeconds(20),c,c+1,c-1,c,true);
            list.add(new BarCheck(d.end(),BarStatus.VALID,d.available(),d));
        }
        return list;
    }
    private List<Reading> volumes(int last,int missing){
        var list=new ArrayList<Reading>();for(int j=1;j<=last;j++)if(j!=missing){
            long v=j<=27?700000:j==28?1100000:j==31?2000000:1000000;
            list.add(spy(j,v,end(day,j).plusSeconds(40),"slot-"+j));
        }return list;
    }
    private List<Vwap.Value> asOf(ForwardObservations f,int slot,List<BarCheck> bars){return Vwap.asOf(bars.subList(0,slot),f.spyAt(slot),true);}
    private void pending(List<Vwap.Value> values,int from){for(int j=from;j<=values.size();j++){assertEquals(Vwap.Status.PREFIX_PENDING,values.get(j-1).status());assertNull(values.get(j-1).value());}}
    private void available(List<Vwap.Value> values){assertTrue(values.stream().allMatch(v->v.status()==Vwap.Status.AVAILABLE));}
    private void unresolved(int missing,List<Reading> rows,List<BarCheck> checks){
        var journal=new V002Journal();var execution=new Execution(){
            @Override public void submit(Order order){fail("No ruler/listing supplied");}
            @Override public void cancel(Order order,Instant requested){fail("No order");}
        };
        var session=new V002Session(new SessionContext(day,LocalTime.of(16,0),null,"fixture"),
                new V002Journal.Identity("V002","r5",V002Session.SOURCE_COMMIT,"fixture","fixture",Map.of(),Variant.EP_F,V002Journal.effectiveParameters()),
                Evidence.CONTROLLED,new Designation("ADD","SPY",day.at(LocalTime.of(9,0)),Evidence.CONTROLLED),List.of(),null,execution,journal);
        List<V002Session.Receipt> receipts=new ArrayList<>();
        List<Object> all=new ArrayList<>(rows);for(var b:checks)if(b.firstDelivery()!=null)all.add(b.firstDelivery());
        all.sort(java.util.Comparator.comparing(o->o instanceof Reading r?r.available():((BarEvent)o).available()));
        for(Object item:all){var at=item instanceof Reading r?r.available():((BarEvent)item).available();receipts.add(new V002Session.Receipt(at,receipts.size()+1L,Evidence.CONTROLLED,item,item));}
        session.advanceTo(day.at(LocalTime.of(16,10)),receipts);
        var unresolved=journal.records().stream().map(V002Journal.Record::input).filter(V002Session.UnresolvedSpy.class::isInstance).map(V002Session.UnresolvedSpy.class::cast).findFirst().orElseThrow();
        assertEquals(List.of(missing),unresolved.slots());
    }
    @Test void D15(){
        var f=source();var b=bars(76);f.receive(volumes(31,29),cutoff(day,31));var before=asOf(f,31,b);pending(before,29);
        f.receive(List.of(spy(29,1000000,day.at(LocalTime.of(12,7)),"late-29"),spy(32,1000000,end(day,32).plusSeconds(40),"slot-32")),cutoff(day,32));
        var after=asOf(f,32,b);available(after);assertEquals(125870.0/21,after.get(28).value(),1e-10);assertEquals(131866.0/22,after.get(29).value(),1e-10);assertEquals(143860.0/24,after.get(30).value(),1e-10);
        pending(before,29);
        var never=source();never.receive(volumes(76,29),cutoff(day,76));for(int j=29;j<=76;j++)pending(asOf(never,j,b),29);
        unresolved(29,volumes(76,29),b);
    }
    @Test void D18(){
        var b=bars(76);var complete=source();complete.receive(volumes(76,0),cutoff(day,76));
        var fallback=new ArrayList<>(b);fallback.set(0,new BarCheck(end(day,1),BarStatus.MISSING,end(day,1).plusSeconds(600),null));
        assertTrue(Vwap.asOf(fallback,complete.spyAt(76),true).stream().allMatch(v->v.status()==Vwap.Status.OPENING_INCOMPLETE));
        var recovery=source();recovery.receive(volumes(8,1),cutoff(day,8));var before=asOf(recovery,8,b);pending(before,1);
        var arrivals=new ArrayList<>(volumes(9,1).subList(7,8));arrivals.add(spy(1,700000,day.at(LocalTime.of(10,12)),"recover-1"));
        recovery.receive(arrivals,cutoff(day,9));available(asOf(recovery,9,b));pending(before,1);
        var missing=new ArrayList<>(b);missing.set(19,new BarCheck(end(day,20),BarStatus.MISSING,end(day,20).plusSeconds(600),null));
        var terminal=Vwap.asOf(missing,complete.spyAt(76),true);for(int j=1;j<=76;j++)assertEquals(j<20?Vwap.Status.AVAILABLE:Vwap.Status.PREFIX_TERMINAL,terminal.get(j-1).status());
        var conflict=source();var conflicting=new ArrayList<>(volumes(76,1));conflicting.add(spy(1,700000,end(day,1).plusSeconds(30),"a"));conflicting.add(spy(1,710000,end(day,1).plusSeconds(30),"b"));
        conflict.receive(conflicting,cutoff(day,76));assertEquals(SpyState.SPY_CONFLICT,conflict.spyAt(76).getFirst().state());assertTrue(asOf(conflict,76,b).stream().allMatch(v->v.status()==Vwap.Status.OPENING_INCOMPLETE));
        unresolved(1,volumes(76,1),b);
    }
    private List<AddRow> addBaseline(int last){
        var rows=new ArrayList<AddRow>();for(int j=1;j<=last;j++){var label=end(day,j).minusSeconds(60);rows.add(new AddRow(label,BigDecimal.valueOf(j==12?-850:-800+j),"row-"+j));}return rows;
    }
    private List<BarCheck> newLow(){
        var b=new ArrayList<BarCheck>();for(int j=1;j<=30;j++){
            double c=j==30?5981:6000;var d=new Delivery(end(day,j),end(day,j).plusSeconds(30),c,c+1,c-1,c,true);
            b.add(new BarCheck(d.end(),BarStatus.VALID,d.available(),d));
        }return b;
    }
    @Test void HX5(){
        var rows=addBaseline(25);rows.add(new AddRow(day.at(LocalTime.of(11,39)),BigDecimal.valueOf(-650),"first"));
        for(var o=day.at(LocalTime.of(11,40));!o.isAfter(day.at(LocalTime.of(12,0)));o=o.plusSeconds(60))rows.add(new AddRow(o,BigDecimal.valueOf(-650),"repeat-"+o));
        var h2=HistoricalObservations.addAt(day,Variant.EP_H2,rows,1,30);assertTrue(h2.present());assertNull(h2.samples().get(29));
        var a=addSummary(newLow(),h2,1,30,-1);assertEquals(Add.UNMATCHED,a.outcome());assertEquals(State.CONFLICTED_DATA,classify(Variant.EP_H2,true,Price.B,Volatility.N,a.outcome(),false));
        var h1=HistoricalObservations.addAt(day,Variant.EP_H1,rows,1,30);assertEquals(Add.DIVERGENCE,addSummary(newLow(),h1,1,30,-1).outcome());
    }
    @Test void HX6(){
        var rows=addBaseline(28);rows.add(new AddRow(day.at(LocalTime.of(11,54)),BigDecimal.valueOf(-600),"29"));rows.add(new AddRow(day.at(LocalTime.of(11,59)),BigDecimal.valueOf(-900),"30"));
        var a=HistoricalObservations.addAt(day,Variant.EP_H1,rows,1,30);var b=HistoricalObservations.addAt(day,Variant.EP_H3,rows,1,30);
        assertEquals(Add.CONFIRMATION,addSummary(newLow(),a,1,30,-1).outcome());assertEquals(Add.DIVERGENCE,addSummary(newLow(),b,1,30,-1).outcome());
        var s=b.samples().get(29);assertEquals(29,s.sourceSlot());assertEquals(day.at(LocalTime.of(11,54)),s.observed());assertEquals(day.at(LocalTime.of(11,55,30)),s.firstAvailable());
        assertEquals(State.BUILDING_OBSERVED,classify(Variant.EP_H1,true,Price.B,Volatility.N,Add.CONFIRMATION,false));
        assertEquals(State.CONFLICTED_ATTEMPT,classify(Variant.EP_H3,true,Price.B,Volatility.N,Add.DIVERGENCE,false));
    }
    @Test void HX9(){
        var mapper=new ObjectMapper();var root=mapper.createObjectNode();var market=root.putObject("market_data");var candles=market.putObject("spx").putArray("candles_5m");
        for(int j=1;j<=18;j++)candles.addObject().put("t",end(j-1).toString()).put("o",6000).put("h",6001).put("l",5999).put("c",6000).put("vwap",1);
        var points=market.putArray("other_indexes_history");points.addObject().put("time","10:59").put("vix",14.10);points.addObject().put("time","11:00").put("vix",14.20);
        var projection=HistoricalObservations.project(root,day,new V002Journal(),Evidence.MODELED);
        var current=PressureEvidence.vixWindow(projection.history().vix(),"CURRENT",day.at(LocalTime.of(10,50)),cutoff(day,18),cutoff(day,18),false,new ArrayList<>(),new ArrayList<>());
        assertEquals(14.10,current.value());assertEquals(day.at(LocalTime.of(10,59)),current.observed());
        assertEquals(day.at(LocalTime.of(11,0,30)),current.available());
        var grid=new Bars(day,Timing.R4.barGrace());grid.advance(end(18),cutoff(day,18),projection.history().bars());
        var spyRows=new ArrayList<SpyRow>();for(int j=1;j<=18;j++)spyRows.add(new SpyRow(j,Match.RAW,BigDecimal.TEN,"spy-"+j));
        var values=HistoricalObservations.evaluateSpy(day,new SpyArchive("fixture",Representation.RAW_ELIGIBLE,true,spyRows),18);
        assertEquals(SpyState.SPY_VALID,values.slots().getLast().state());assertEquals(day.at(LocalTime.of(11,0,30)),values.slots().getLast().decisiveAt());
        var v=Vwap.asOf(grid.checks(),values.slots(),true);assertEquals(6000.0,v.getLast().value(),1e-10);
    }
    @Test void HX10(){
        var rows=List.of(new SpyRow(1,Match.MATCHED,BigDecimal.TEN,"positive"),new SpyRow(2,Match.AMBIGUOUS,BigDecimal.ZERO,"ambiguous"));
        var archives=List.of(new SpyArchive("representation",Representation.INELIGIBLE,false,rows),new SpyArchive("session",Representation.MATCHED_ELIGIBLE,true,rows));
        for(var archive:archives){
            var evaluation=HistoricalObservations.evaluateSpy(day,archive,30);assertFalse(evaluation.eligible());assertTrue(evaluation.slots().isEmpty());
            var b=newLow();var vwap=Vwap.asOf(b,List.of(),false);assertTrue(vwap.stream().allMatch(v->v.status()==Vwap.Status.SPY_PROVENANCE_UNVERIFIED&&v.value()==null));
            var pcs=SpreadDirection.BULL_PUT;var ccs=SpreadDirection.BEAR_CALL;
            var quiet=new SideView(pcs,true,Price.NONE,new VixSummary(Volatility.N,null,null,null,null,null),null,State.QUIET,null,null,null,null,null,false,false,List.of());
            var blocked=new SideView(ccs,true,Price.P,quiet.volatility(),null,State.BUILDING_OBSERVED,null,null,null,null,null,false,true,List.of());
            var views=Map.of(pcs,quiet,ccs,blocked);var series=new Series("fixture",day.date());var pair=new Pair(series,pcs,BigDecimal.valueOf(5950),BigDecimal.valueOf(5940));
            var t=end(day,30);var avail=t.plusSeconds(30);
            var listing=new Listing(series,OptionType.PUT,Set.of(pair.shortStrike(),pair.longStrike()),avail);
            var mark=new Snapshot(t,avail,Source.MODEL,Map.of(pair,new com.tradeevo.strategies.spxv001.Valuations.Value(new BigDecimal("1.08"),avail,true)),Map.of(),"fixture");
            var entry=TradingDecisions.enter(Variant.EP_H1,day.date(),1,30,cutoff(day,30),b,new Vix(14.02,t.minusSeconds(60),avail,true),.70,views,views,List.of(listing),()->mark,vwap,PriorLevels.from(null));
            assertEquals("ENTER_PCS",entry.reason());assertTrue(entry.sides().getFirst().lines().stream().anyMatch(l->l.type()==TradingDecisions.LineType.VWAP&&"SPY_PROVENANCE_UNVERIFIED".equals(l.availability())));
        }
        var other=new SpyArchive("other",Representation.MATCHED_ELIGIBLE,true,List.of(new SpyRow(1,Match.MATCHED,BigDecimal.TEN,"positive")));
        assertTrue(HistoricalObservations.evaluateSpy(day,other,1).eligible());
    }
}
