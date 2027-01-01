package com.tradeevo.strategies.spxv002;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import com.tradeevo.pricing.SpreadDirection;
import com.tradeevo.strategies.spxv001.SessionInputs.*;
import com.tradeevo.strategies.spxv002.ForwardObservations.AddView;
import org.junit.jupiter.api.Test;
import static com.tradeevo.strategies.spxv002.V002Inputs.*;
import static com.tradeevo.strategies.spxv002.PressureEvidence.*;
import static org.junit.jupiter.api.Assertions.*;

// Restricted frozen attempt examples. Pure supplied-input sources, never executed in O1.
class V002FrozenAttemptExamplesTest {
    final CalendarDay day=new CalendarDay(LocalDate.of(2000,1,3),Day.NORMAL);
    final SpreadDirection side=SpreadDirection.BULL_PUT;
    final double sigma=6000*0.1402/Math.sqrt(19656);
    private BarCheck bar(int j,double close,double low){
        var d=new Delivery(end(day,j),end(day,j).plusSeconds(20),close,close+1,low,close,true);
        return new BarCheck(d.end(),BarStatus.VALID,d.available(),d);
    }
    private List<BarCheck> path(int last){
        double[] c={6002,6003,6004,6000,5996,5992,5989,5994,5998,6000};
        double[] l={6000,6001,6002,5999,5995.50,5991,5988,5987.50,5993,5998.50};
        var result=new ArrayList<BarCheck>();
        for(int j=1;j<=last;j++){
            double close=j==10?5982:j>=17&&j<=23?6001:j>=24&&j<=33?c[j-24]:6000;
            double low=j==10?5980:j>=24&&j<=33?l[j-24]:close-1;
            result.add(bar(j,close,low));
        }
        return result;
    }
    private AddView add(int n,boolean c2){
        List<Sample> result=new ArrayList<>();
        for(int j=1;j<=n;j++){
            long value=j==12?-850:j==29?-600:j==30&&c2?-700:-750;
            result.add(new Sample(BigDecimal.valueOf(value),end(day,j),end(day,j).plusSeconds(5),List.of(),j,"fixture-"+j));
        }
        return new AddView(true,result,List.of(),List.of(),List.of(),List.of());
    }
    private List<Vix> vix(int n){var values=new ArrayList<Vix>();for(int j=1;j<=n;j++)values.add(new Vix(14.02,end(day,j),end(day,j).plusSeconds(10),true));return values;}
    private SideView evaluate(PressureEvidence evidence,List<BarCheck> bars,int n,boolean c2){
        var values=java.util.Collections.nCopies(n,new Vwap.Value(Vwap.Status.AVAILABLE,6005.0));
        return evidence.advance(side,day,bars.subList(0,n),vix(n),add(n,c2),values,1,n,sigma,false);
    }
    private void near(double expected,double actual){assertEquals(expected,actual,1e-12);}
    private SideView through(PressureEvidence engine,List<BarCheck> bars,int last,boolean c2){
        SideView result=null;for(int j=28;j<=last;j++)result=evaluate(engine,bars,j,c2);return result;
    }
    private PressureEvidence engine(){return new PressureEvidence(Variant.EP_F);}
    private void state(SideView v,State expected){assertEquals(expected,v.state());}
    private void event(SideView v,String expected){assertTrue(v.events().contains(expected),v.events().toString());}
    @Test void B1(){var v=through(engine(),path(28),28,false);near(7/(sigma*Math.sqrt(3)),v.z3().z());near(5/(sigma*Math.sqrt(6)),v.z6().z());assertNull(v.attempt());state(v,State.QUIET);}
    @Test void B2(){var v=through(engine(),path(29),29,false);near(12/(sigma*Math.sqrt(3)),v.z3().z());near(9/(sigma*Math.sqrt(6)),v.z6().z());near(9/(sigma*Math.sqrt(12)),v.z12().z());event(v,"OPEN");assertEquals(1,v.attempt().id());assertEquals(27,v.attempt().start());assertEquals(5991.0,v.attempt().extreme());assertEquals(29,v.attempt().extremeSlot());state(v,State.CONFLICTED_ATTEMPT);}
    @Test void B3(){var v=through(engine(),path(30),30,false);near(11/(sigma*Math.sqrt(3)),v.z3().z());event(v,"CONTINUE");assertEquals(30,v.attempt().lastActive());assertEquals(5988.0,v.attempt().extreme());assertEquals(30,v.attempt().extremeSlot());assertTrue(v.attempt().flags().isEmpty());state(v,State.CONFLICTED_ATTEMPT);}
    @Test void B4(){var v=through(engine(),path(31),31,false);near(2/(sigma*Math.sqrt(3)),v.z3().z());assertFalse(v.burst());assertEquals(5987.5,v.attempt().extreme());assertEquals(31,v.attempt().extremeSlot());assertTrue(v.attempt().flags().isEmpty());state(v,State.CONFLICTED_UNRESOLVED);}
    @Test void B5(){var v=through(engine(),path(32),32,false);near(-6/(sigma*Math.sqrt(3)),v.z3().z());assertTrue(v.attempt().flags().contains(new EvidenceFlag(Flag.REVERSAL,32)));state(v,State.DEFICIT);}
    @Test void B6(){var bars=path(32);bars.set(31,bar(32,5997.85,5993));var v=through(engine(),bars,32,false);assertTrue(v.attempt().flags().isEmpty());state(v,State.CONFLICTED_UNRESOLVED);}
    @Test void B7(){var e=engine();var b=path(33);var before=through(e,b,32,false);var v=evaluate(e,b,33,false);state(before,State.DEFICIT);state(v,State.DEFICIT);
        var ccs=SpreadDirection.BEAR_CALL;
        var blocked=new SideView(ccs,true,Price.P,v.volatility(),null,State.BUILDING_OBSERVED,null,null,null,null,null,false,true,List.of());
        var result=TradingDecisions.enter(Variant.EP_F,day.date(),1,33,cutoff(day,33),b,new Vix(14.02,end(day,33),end(day,33).plusSeconds(10),true),.70,Map.of(side,v,ccs,blocked),Map.of(side,before,ccs,blocked),List.of(),()->fail("No listing"),java.util.Collections.nCopies(33,new Vwap.Value(Vwap.Status.AVAILABLE,6005.0)),PriorLevels.from(null));
        var check=result.sides().stream().filter(s->s.side()==side).findFirst().orElseThrow();
        assertTrue(check.steps().stream().anyMatch(s->s.step()==5&&"PASS".equals(s.status())));
        assertTrue(check.steps().stream().anyMatch(s->s.step()==6&&"PASS".equals(s.status())));
    }
    @Test void B8(){var b=path(32);b.set(29,bar(30,5989,5978));b.set(30,bar(31,5994,5990));var e=engine();
        var v=through(e,b,30,false);event(v,"EVIDENCE_INELIGIBLE(REVERSAL,30)");state(v,State.CONFLICTED_ATTEMPT);
        var next=evaluate(e,b,31,false);assertTrue(next.attempt().flags().contains(new EvidenceFlag(Flag.REVERSAL,31)));state(next,State.CONFLICTED_ATTEMPT);state(evaluate(e,b,32,false),State.DEFICIT);}
    @Test void B9(){var b=path(34);b.set(33,bar(34,5990,5987));var v=through(engine(),b,34,false);event(v,"EXTEND");event(v,"FLAGS_CLEARED");assertEquals(5987.0,v.attempt().extreme());assertTrue(v.attempt().flags().isEmpty());state(v,State.CONFLICTED_UNRESOLVED);}
    @Test void B10(){var b=path(34);b.set(33,bar(34,5983,5982.5));var v=through(engine(),b,34,false);event(v,"REPLACE");assertEquals(2,v.attempt().id());assertEquals(32,v.attempt().start());assertEquals(5982.5,v.attempt().extreme());assertTrue(v.attempt().flags().isEmpty());state(v,State.CONFLICTED_ATTEMPT);}
    @Test void B11(){var b=path(34);b.set(33,bar(34,5993,5980));var v=through(engine(),b,34,false);assertFalse(v.burst());}
    @Test void B12(){var b=path(42);var e=engine();var v=through(e,b,41,false);assertEquals(30,v.attempt().lastActive());state(v,State.DEFICIT);var next=evaluate(e,b,42,false);event(next,"EXPIRE");assertNull(next.attempt());state(next,State.QUIET);}
    private PressureEvidence seeded(Attempt attempt){return PressureEvidence.withSuppliedAttempt(Variant.EP_F,side,attempt,true);}
    private List<BarCheck> interruption(){var b=path(43);b.set(40,bar(41,6000,5988));var late=new Delivery(end(day,42),day.at(java.time.LocalTime.of(13,3)),5998,5999,5997,5998,true);b.set(41,new BarCheck(late.end(),BarStatus.VALID,late.available(),late));b.set(42,bar(43,5988,5987));return b;}
    private SideView pending(PressureEvidence engine,List<BarCheck> delivered){var b=new ArrayList<>(delivered);b.set(41,new BarCheck(end(day,42),BarStatus.PENDING,null,null));return evaluate(engine,b,42,false);}
    @Test void B13(){var b=interruption();var e=seeded(new Attempt(1,39,37,41,5988,41,List.of(),true));var frozen=pending(e,b);state(frozen,State.CONFLICTED_DATA);event(frozen,"FROZEN");var next=evaluate(e,b,43,false);event(next,"REPLACE");assertEquals(41,next.attempt().start());assertEquals(5987.0,next.attempt().extreme());assertTrue(next.attempt().flags().isEmpty());state(next,State.CONFLICTED_ATTEMPT);}
    @Test void B14(){var b=interruption();var e=seeded(new Attempt(1,29,27,30,5987.5,31,List.of(new EvidenceFlag(Flag.REVERSAL,32)),false));pending(e,b);var next=evaluate(e,b,43,false);assertEquals(List.of("EXPIRE","OPEN"),next.events().subList(0,2));assertEquals(2,next.attempt().id());state(next,State.CONFLICTED_ATTEMPT);}
    @Test void B15(){var b=path(30);b.set(29,bar(30,5979,5978));var v=through(engine(),b,30,false);near(23/(sigma*Math.sqrt(6)),v.z6().z());assertTrue(v.persistent());assertEquals(Price.P,v.price());state(v,State.BUILDING_OBSERVED);for(Add a:Add.values())assertEquals(State.BUILDING_OBSERVED,classify(Variant.EP_F,true,Price.P,Volatility.N,a,false));}
    @Test void B16(){var v=through(new PressureEvidence(Variant.E0_F),path(29),29,false);assertEquals(Price.B,v.price());state(v,State.BUILDING_OBSERVED);}
    @Test void C2(){var b=path(32);b.set(29,bar(30,5981,5978));var e=engine();
        var v=through(e,b,30,true);near(19/(sigma*Math.sqrt(3)),v.z3().z());near(21/(sigma*Math.sqrt(6)),v.z6().z());near(20/(sigma*Math.sqrt(12)),v.z12().z());
        assertEquals(Add.DIVERGENCE,v.add().outcome());assertEquals(List.of(30),v.add().priceNew());assertTrue(v.attempt().flags().contains(new EvidenceFlag(Flag.ADD_DIV,30)));state(v,State.CONFLICTED_ATTEMPT);
        var next=evaluate(e,b,31,true);assertTrue(next.attempt().flags().contains(new EvidenceFlag(Flag.REVERSAL,31)));state(next,State.CONFLICTED_ATTEMPT);state(evaluate(e,b,32,true),State.DEFICIT);}
    private List<BarCheck> flat(int n,double priorClose,double priorLow){
        List<BarCheck> result=new ArrayList<>();for(int j=1;j<=n;j++)result.add(bar(j,j==10?priorClose:6000,j==10?priorLow:5999));return result;
    }
    private void set(List<BarCheck> b,int slot,double close,double low){b.set(slot-1,bar(slot,close,low));}
    private void late(List<BarCheck> b,int slot,double close,double low,java.time.LocalTime available){
        var d=new Delivery(end(day,slot),day.at(available),close,close+1,low,close,true);b.set(slot-1,new BarCheck(d.end(),BarStatus.VALID,d.available(),d));
    }
    private List<Vwap.Value> vwaps(int n,double defaultValue){return new ArrayList<>(java.util.Collections.nCopies(n,new Vwap.Value(Vwap.Status.AVAILABLE,defaultValue)));}
    private void vwap(List<Vwap.Value> values,int slot,Double value){values.set(slot-1,new Vwap.Value(value==null?Vwap.Status.PREFIX_PENDING:Vwap.Status.AVAILABLE,value));}
    private SideView supplied(PressureEvidence engine,List<BarCheck> b,int slot,AddView inputs,List<Vwap.Value> values){
        return engine.advance(side,day,b.subList(0,slot),vix(slot),inputs,values,1,slot,sigma,false);
    }
    @Test void B17(){
        var b=flat(30,5982,5970);set(b,27,5988,5987);set(b,28,5985,5980);set(b,29,5981,5981);set(b,30,5985,5979);
        var e=seeded(new Attempt(1,28,26,28,5980,28,List.of(new EvidenceFlag(Flag.ADD_DIV,29)),false));
        var v=evaluate(e,b,30,false);assertFalse(v.burst());assertEquals(Add.DIVERGENCE,v.add().outcome());assertEquals(List.of(29),v.add().priceNew());
        event(v,"EXTEND");event(v,"FLAGS_CLEARED");event(v,"EVIDENCE_INELIGIBLE(ADD_DIV,29)");assertTrue(v.attempt().flags().isEmpty());state(v,State.CONFLICTED_UNRESOLVED);
    }
    @Test void B18(){
        var b=flat(47,5982,5980);set(b,35,5980,5970);set(b,43,6005,6004);set(b,44,5992,5990);set(b,45,5990,5988);set(b,46,5987,5986);set(b,47,5995,5984);
        var e=engine();var first=evaluate(e,b,46,false);assertEquals(44,first.attempt().start());assertEquals(5986.0,first.attempt().extreme());state(first,State.CONFLICTED_ATTEMPT);
        var second=evaluate(e,b,47,false);event(second,"EXTEND");event(second,"EVIDENCE_INELIGIBLE(REVERSAL,47)");assertEquals(5984.0,second.attempt().extreme());state(second,State.CONFLICTED_UNRESOLVED);
    }
    @Test void B19(){
        var b=flat(43,5982,5975);set(b,38,5992,5990);set(b,39,5990,5985);set(b,40,5992,5991);set(b,41,5992,5990);
        late(b,42,5984,5981,java.time.LocalTime.of(13,3));set(b,43,5993,5990);
        var e=seeded(new Attempt(1,40,38,40,5985,39,List.of(new EvidenceFlag(Flag.REVERSAL,41)),false));
        var missing=new ArrayList<>(b);missing.set(41,new BarCheck(end(day,42),BarStatus.PENDING,null,null));state(evaluate(e,missing,42,false),State.CONFLICTED_DATA);
        var v=evaluate(e,b,43,false);event(v,"EXTEND");event(v,"FLAGS_CLEARED");event(v,"CONTRADICT(REVERSAL,43)");assertEquals(5981.0,v.attempt().extreme());assertEquals(42,v.attempt().extremeSlot());state(v,State.DEFICIT);
    }
    @Test void B20(){
        var b=path(36);set(b,34,5990,5987);set(b,35,5998,5996);set(b,36,5992,5991);
        var e=seeded(new Attempt(1,29,27,30,5987,34,List.of(),false));var a=evaluate(e,b,35,false);event(a,"CONTRADICT(REVERSAL,35)");state(a,State.DEFICIT);
        var v=evaluate(e,b,36,false);assertTrue(v.attempt().flags().contains(new EvidenceFlag(Flag.REVERSAL,35)));state(v,State.DEFICIT);
    }
    @Test void B21(){
        var b=path(32);set(b,30,5990,5988);set(b,31,5996,5986);set(b,32,5996.5,5994);
        var e=seeded(new Attempt(1,29,27,30,5988,30,List.of(),false));
        var a=vwaps(31,6005);vwap(a,30,5995.0);vwap(a,31,5995.0);
        var first=supplied(e,b,31,add(31,false),a);event(first,"EVIDENCE_INELIGIBLE(VWAP_RECLAIM,31)");state(first,State.CONFLICTED_UNRESOLVED);
        a.add(new Vwap.Value(Vwap.Status.AVAILABLE,5995.0));var second=supplied(e,b,32,add(32,false),a);event(second,"CONTRADICT(VWAP_RECLAIM,32)");state(second,State.DEFICIT);
    }
    @Test void B22(){
        var b=flat(41,5982,5980);set(b,38,5992,5990);late(b,39,5990,5985,java.time.LocalTime.of(12,53));set(b,40,5990,5985);set(b,41,5996,5994);
        var e=seeded(new Attempt(1,40,38,40,5985,40,List.of(),true));var v=evaluate(e,b,41,false);
        assertEquals(5985.0,v.attempt().extreme());assertEquals(40,v.attempt().extremeSlot());assertTrue(v.attempt().flags().contains(new EvidenceFlag(Flag.REVERSAL,41)));state(v,State.DEFICIT);
    }
    @Test void B23(){
        var b=flat(41,5987,5980);set(b,38,5992,5990);late(b,39,5990,5983,java.time.LocalTime.of(12,53));set(b,40,5986,5985);set(b,41,5992,5989);
        var e=seeded(new Attempt(1,40,38,40,5985,40,List.of(new EvidenceFlag(Flag.ADD_DIV,40)),true));var v=evaluate(e,b,41,false);
        event(v,"EXTEND");event(v,"FLAGS_CLEARED");event(v,"CONTRADICT(ADD_DIV,40)");assertEquals(39,v.attempt().extremeSlot());state(v,State.DEFICIT);
    }
    private List<BarCheck> b24(boolean extension){
        var b=flat(41,5990,5980);set(b,38,5991,5988);late(b,40,5985,5984,java.time.LocalTime.of(12,53));set(b,41,5987,extension?5982:5986);return b;
    }
    private PressureEvidence b24engine(){return seeded(new Attempt(1,38,36,38,5988,38,List.of(),false));}
    private List<BarCheck> pending40(List<BarCheck> b){var copy=new ArrayList<>(b);copy.set(39,new BarCheck(end(day,40),BarStatus.PENDING,null,null));return copy;}
    @Test void B24(){for(boolean extension:new boolean[]{false,true}){
        var b=b24(extension);var e=b24engine();var before=evaluate(e,pending40(b),40,false);state(before,State.CONFLICTED_DATA);event(before,"FROZEN");
        var after=evaluate(e,b,41,false);event(after,"EXTEND");assertEquals(List.of(40),after.add().priceNew());assertEquals(Add.DIVERGENCE,after.add().outcome());
        if(extension){event(after,"EVIDENCE_INELIGIBLE(ADD_DIV,40)");assertEquals(41,after.attempt().extremeSlot());state(after,State.CONFLICTED_UNRESOLVED);}
        else{event(after,"CONTRADICT(ADD_DIV,40)");assertEquals(40,after.attempt().extremeSlot());state(after,State.DEFICIT);}
    }}
    private Reading addReading(int j,int revision,long value,java.time.Instant visible,String supersedes){
        var t=end(day,j);return new Reading(day.date(),Symbol.ADD,"ADD",new NativeKey(("K"+j).getBytes(java.nio.charset.StandardCharsets.UTF_8)),t,
                Semantics.INSTANT,null,"K"+j+"r"+revision,revision,supersedes,Origin.AUTOMATED,ClockStatus.SYNCHRONIZED,t,t,visible,j+revision*100L,true,BigDecimal.valueOf(value),Long.toString(value),Evidence.CONTROLLED);
    }
    @Test void C25(){
        for(boolean revisionFirst:new boolean[]{true,false}){
            var b=b24(false);
            var f=new ForwardObservations(day,new Designation("ADD","SPY",day.at(java.time.LocalTime.of(9,0)),Evidence.CONTROLLED),new V002Journal());
            var rows=new ArrayList<Reading>();for(int j=1;j<=40;j++)rows.add(addReading(j,0,j==12?-850:j==40?-520:-750,end(day,j).plusSeconds(5),null));
            f.receive(rows,cutoff(day,40));var initial=f.addAt(40,1);assertEquals(BigDecimal.valueOf(-520),initial.samples().get(39).value());
            var e=b24engine();state(supplied(e,pending40(b),40,initial,vwaps(40,6005)),State.CONFLICTED_DATA);
            f.receive(List.of(addReading(40,1,-1000,day.at(java.time.LocalTime.of(12,revisionFirst?52:54)),"K40r0"),addReading(41,0,-600,end(day,41).plusSeconds(5),null)),cutoff(day,41));
            var after=f.addAt(41,1);assertEquals(initial.samples().get(39),after.samples().get(39));assertTrue(after.notices().stream().anyMatch(n->n.code().equals("ADD_REVISION_AFTER_SNAPSHOT")));
            var actual=supplied(e,b,41,after,vwaps(41,6005));assertEquals(Add.DIVERGENCE,actual.add().outcome());event(actual,"CONTRADICT(ADD_DIV,40)");state(actual,State.DEFICIT);
        }
    }
    @Test void D1(){
        var b=path(32);set(b,32,5997,5993);var e=seeded(new Attempt(1,29,27,30,5987.5,31,List.of(),false));
        var values=vwaps(32,6005);vwap(values,30,5995.0);vwap(values,31,5995.5);vwap(values,32,5996.0);
        var v=supplied(e,b,32,add(32,false),values);event(v,"CONTRADICT(VWAP_RECLAIM,32)");state(v,State.DEFICIT);
        var comparator=PressureEvidence.withSuppliedAttempt(Variant.E0_F,side,new Attempt(1,29,27,30,5987.5,31,List.of(),false),true);
        state(supplied(comparator,b,32,add(32,false),values),State.CONFLICTED_UNRESOLVED);
    }
    @Test void D2(){
        var b=path(32);set(b,32,5997,5993);var e=seeded(new Attempt(1,29,27,30,5987.5,31,List.of(),false));
        var values=vwaps(32,6005);vwap(values,30,null);vwap(values,31,null);vwap(values,32,5996.0);
        var v=supplied(e,b,32,add(32,false),values);state(v,State.CONFLICTED_UNRESOLVED);assertTrue(v.diagnostics().reclaimComparisons().stream().anyMatch(r->r.disposition().equals("VWAP_UNAVAILABLE")));
    }
    @Test void D12(){
        var b=flat(32,5980,5975);set(b,30,6000,5999);set(b,31,5999.58,5999);set(b,32,6001,6000);
        for(boolean rounded:new boolean[]{false,true}){
            var e=seeded(new Attempt(1,29,27,29,5999,29,List.of(),false));
            var values=vwaps(32,5999.0);vwap(values,31,rounded?5999.58:71995.0/12);vwap(values,32,6000.0);
            var v=supplied(e,b,32,add(32,false),values);var comparison=v.diagnostics().reclaimComparisons().stream().filter(r->r.slot()==31).findFirst().orElseThrow();
            assertEquals(rounded?"NOT_ADVERSE":"ADVERSE",comparison.disposition());
        }
    }
    private AddView ccsAdd(int n,int current){
        var values=new ArrayList<Sample>();for(int j=1;j<=n;j++)values.add(new Sample(BigDecimal.valueOf(j==12?900:j==29?600:j==n?current:700),
                end(day,j),end(day,j).plusSeconds(5),List.of(),j,"fixture-"+j));return new AddView(true,values,List.of(),List.of(),List.of(),List.of());
    }
    private void ccsBar(List<BarCheck> b,int slot,double close,double high){
        var d=new Delivery(end(day,slot),end(day,slot).plusSeconds(20),close,high,close-1,close,true);
        b.set(slot-1,new BarCheck(d.end(),BarStatus.VALID,d.available(),d));
    }
    private List<BarCheck> m8(){var b=flat(31,5982,5980);ccsBar(b,9,6015,6020);ccsBar(b,26,6000,6001);ccsBar(b,27,6002,6003);ccsBar(b,29,6011,6012);ccsBar(b,30,6001.5,6005);ccsBar(b,31,6004,6015);return b;}
    private SideView ccs(PressureEvidence engine,List<BarCheck> b,int n,List<Vwap.Value> values){
        return engine.advance(SpreadDirection.BEAR_CALL,day,b.subList(0,n),vix(n),ccsAdd(n,700),values,1,n,sigma,false);
    }
    @Test void M8(){
        var b=m8();var e=engine();var a=ccs(e,b,29,vwaps(29,5900));state(a,State.CONFLICTED_ATTEMPT);assertEquals(27,a.attempt().start());assertEquals(6012.0,a.attempt().extreme());
        var v=ccs(e,b,30,vwaps(30,5900));event(v,"CONTRADICT(REVERSAL,30)");state(v,State.DEFICIT);
    }
    @Test void M9(){var b=m8();var e=engine();ccs(e,b,29,vwaps(29,5900));ccs(e,b,30,vwaps(30,5900));var v=ccs(e,b,31,vwaps(31,5900));event(v,"EXTEND");event(v,"FLAGS_CLEARED");event(v,"EVIDENCE_INELIGIBLE(REVERSAL,31)");state(v,State.CONFLICTED_UNRESOLVED);}
    @Test void M10(){var b=flat(30,5982,5980);ccsBar(b,29,6000,6001);ccsBar(b,30,6010,6011);
        var a=addSummary(b,ccsAdd(30,700),1,30,1);assertEquals(List.of(30),a.priceNew());assertEquals(Add.DIVERGENCE,a.outcome());
        var c=addSummary(b,ccsAdd(30,950),1,30,1);assertEquals(Add.CONFIRMATION,c.outcome());assertEquals(State.BUILDING_OBSERVED,classify(Variant.EP_F,true,Price.B,Volatility.N,c.outcome(),false));}
    @Test void M11(){
        var b=flat(30,5982,5980);ccsBar(b,9,6000,6020);ccsBar(b,28,6005,6008);ccsBar(b,29,6006,6007);ccsBar(b,30,6001,6002);
        var e=PressureEvidence.withSuppliedAttempt(Variant.EP_F,SpreadDirection.BEAR_CALL,new Attempt(1,28,26,28,6008,28,List.of(),false),true);
        var values=vwaps(30,5900);vwap(values,29,6004.0);vwap(values,30,6004.50);var v=ccs(e,b,30,values);event(v,"CONTRADICT(VWAP_RECLAIM,30)");
    }
    @Test void HX8(){
        for(Variant variant:List.of(Variant.EP_H1,Variant.EP_H3)){
            var rows=new ArrayList<HistoricalObservations.AddRow>();for(int j=1;j<=41;j++){
                var label=end(day,j).minusSeconds(60);rows.add(new HistoricalObservations.AddRow(label,BigDecimal.valueOf(j==12?-850:j==39?-500:j==40?-520:-750),"row-"+j));}
            var b=b24(false);var e=PressureEvidence.withSuppliedAttempt(variant,side,new Attempt(1,38,36,38,5988,38,List.of(),false),true);
            var initial=HistoricalObservations.addAt(day,variant,rows,1,40);state(supplied(e,pending40(b),40,initial,vwaps(40,6005)),State.CONFLICTED_DATA);
            var after=HistoricalObservations.addAt(day,variant,rows,1,41);assertEquals(variant==Variant.EP_H3?39:40,after.samples().get(39).sourceSlot());
            assertEquals(BigDecimal.valueOf(variant==Variant.EP_H3?-500:-520),after.samples().get(39).value());
            var v=supplied(e,b,41,after,vwaps(41,6005));assertEquals(Add.DIVERGENCE,v.add().outcome());event(v,"CONTRADICT(ADD_DIV,40)");state(v,State.DEFICIT);
        }
    }

    // Frozen D21 with approved V002-r5-E1 sections 9 and 11.
    // Frozen ceabb539e313e7a03694e6b6f98583b9df845628; S1 ec7187825dc77f9589b3acddac7dadff3e807a33;
    // E1 8ccd72c291f933b224c36234b95944e2bbe30843. All market inputs are controlled.
    @Test void D21(){
        var history=new ArrayList<BarEvent>();
        var spyRecords=new ArrayList<Reading>();
        var forward=new ForwardObservations(day,
                new Designation("ADD","SPY",day.at(java.time.LocalTime.of(9,0)),Evidence.CONTROLLED),
                new V002Journal());
        for(int j=1;j<=31;j++){
            // A consistent realization of the inherited aggregate prefix: every TP through 28 is 5994.
            double open=5994,high=5998,low=5990,close=5994;
            if(j==1){open=6000;high=6000;low=5982;close=6000;}
            if(j==10){open=5994;high=6009;low=5985;close=5988;}
            if(j==28){open=5994;high=6002;low=5988;close=5992;}
            if(j==29){open=5991;high=5992.5;low=5988.5;close=5989;}
            if(j==30){open=5995;high=6002;low=5992.5;close=5993.5;}
            if(j==31){open=5994;high=6003;low=5993;close=5995;}
            var endTime=end(day,j);
            history.add(new Delivery(endTime,endTime.plusSeconds(20),open,high,low,close,true));
            long volume=j<=27?700000:j==28?1100000:j==31?2000000:1000000;
            var visible=j==29?day.at(java.time.LocalTime.of(12,5,30)):endTime.plusSeconds(40);
            var key="D21-SPY-"+j;
            var value=BigDecimal.valueOf(volume);
            spyRecords.add(new Reading(day.date(),Symbol.SPY,"SPY",
                    new NativeKey(key.getBytes(java.nio.charset.StandardCharsets.UTF_8)),
                    endTime,Semantics.INTERVAL,new Interval(end(day,j-1),endTime),key,0,null,
                    Origin.AUTOMATED,ClockStatus.SYNCHRONIZED,endTime,endTime.plusSeconds(20),
                    visible,j==29?30:j==30?29:j,true,value,value.toPlainString(),Evidence.CONTROLLED));
        }
        var barLedger=new Bars(day,Timing.R4.barGrace());
        var suppliedAttempt=new Attempt(1,25,23,28,5988,28,List.of(),false);
        var pcs=seeded(suppliedAttempt);
        var ccs=new PressureEvidence(Variant.EP_F);
        var opposite=SpreadDirection.BEAR_CALL;
        var priorLevels=PriorLevels.from(null); // No structural selection is reached.
        V002Session.DecisionSnapshot initial=null;
        for(int n=30;n<=31;n++){
            var cutoffTime=cutoff(day,n);
            var previousCutoff=n==30?null:cutoff(day,30);
            var arrivals=spyRecords.stream().filter(r->!r.available().isAfter(cutoffTime)
                    &&(previousCutoff==null||r.available().isAfter(previousCutoff)))
                    .sorted(java.util.Comparator.comparing(Reading::available)).toList();
            forward.receive(arrivals,cutoffTime);
            barLedger.advance(end(n),cutoffTime,history);
            var bars=barLedger.checks();
            assertEquals(n,bars.size());
            assertTrue(bars.stream().allMatch(b->b.status()==BarStatus.VALID));
            var spy=forward.spyAt(n);
            var values=Vwap.asOf(bars,spy,true);
            var addInput=add(n,false);
            var vixInput=vix(n);
            var view=pcs.advance(side,day,bars,vixInput,addInput,values,1,n,sigma,false);
            var other=ccs.advance(opposite,day,bars,vixInput,addInput,values,1,n,sigma,false);
            var sides=Map.of(side,view,opposite,other);
            var activity=PressureEvidence.activity(bars,1,n,sigma);
            assertTrue(activity<=1.50);
            var entry=TradingDecisions.enter(Variant.EP_F,day.date(),1,n,cutoffTime,bars,
                    view.volatility().current(),activity,sides,initial==null?null:initial.sides(),
                    List.of(),()->fail("D21 must stop before listing/valuation selection"),values,priorLevels);
            var snapshot=new V002Session.DecisionSnapshot(end(n),cutoffTime,1,sigma,vixInput.getFirst(),
                    activity,bars,view.volatility().current(),addInput,spy,forward.spyNoticesAt(n,spy),
                    values,priorLevels,sides,entry,null,null,entry.reason(),
                    com.tradeevo.strategies.spxv001.V001Session.State.SEEK,null,null);
            assertEquals(Add.NEUTRAL,view.add().outcome());
            assertEquals(Volatility.N,view.volatility().state());
            assertFalse(view.burst());assertFalse(view.persistent());
            assertEquals(25,view.attempt().openSlot());assertEquals(23,view.attempt().start());
            assertEquals(28,view.attempt().lastActive());assertEquals(5988.0,view.attempt().extreme());
            assertEquals(28,view.attempt().extremeSlot());assertFalse(view.attempt().active());
            assertFalse(view.events().contains("EXTEND"));
            assertFalse(view.attempt().flags().stream().anyMatch(f->f.type()==Flag.REVERSAL));
            assertEquals(Vwap.Status.AVAILABLE,snapshot.vwap().get(27).status());
            assertEquals(5994.0,snapshot.vwap().get(27).value(),1e-10);
            assertEquals(20000000L,spy.subList(0,28).stream().mapToLong(s->s.volume().longValueExact()).sum());
            assertTrue(bars.subList(22,27).stream().allMatch(b->b.firstDelivery().low()>5988));
            assertEquals(5988.0,bars.get(27).firstDelivery().low());
            if(n==30){
                assertEquals(day.at(java.time.LocalTime.of(12,1)),snapshot.cutoff());
                assertEquals(ForwardObservations.SpyState.SPY_PENDING,spy.get(28).state());
                assertEquals(ForwardObservations.Pending.NO_RECORD,spy.get(28).pending());
                assertEquals(ForwardObservations.SpyState.SPY_VALID,spy.get(29).state());
                for(int i=28;i<=29;i++){
                    assertEquals(Vwap.Status.PREFIX_PENDING,snapshot.vwap().get(i).status());
                    assertNull(snapshot.vwap().get(i).value());
                }
                assertEquals(Price.A_UNRESOLVED,view.price());
                state(view,State.CONFLICTED_UNRESOLVED);
                assertTrue(view.attempt().flags().isEmpty());
                assertEquals(5.5,view.diagnostics().reversalDistance(),1e-12);
                initial=snapshot;
            }else{
                assertEquals(day.at(java.time.LocalTime.of(12,6)),snapshot.cutoff());
                assertEquals(ForwardObservations.SpyState.SPY_VALID,spy.get(28).state());
                assertEquals(day.at(java.time.LocalTime.of(12,5,30)),spy.get(28).decisiveAt());
                double[] expected={125870.0/21,131866.0/22,143860.0/24};
                for(int i=28;i<=30;i++){
                    assertEquals(Vwap.Status.AVAILABLE,snapshot.vwap().get(i).status());
                    assertEquals(expected[i-28],snapshot.vwap().get(i).value(),1e-10);
                }
                assertTrue(bars.get(28).firstDelivery().close()<values.get(28).value());
                assertTrue(bars.get(29).firstDelivery().close()<values.get(29).value());
                assertTrue(bars.get(30).firstDelivery().close()>values.get(30).value());
                assertEquals(List.of(new EvidenceFlag(Flag.VWAP_RECLAIM,31)),view.attempt().flags());
                event(view,"CONTRADICT(VWAP_RECLAIM,31)");
                assertTrue(31>view.attempt().extremeSlot());
                assertEquals(7.0,view.diagnostics().reversalDistance(),1e-12);
                assertEquals(Price.A_CONTRADICTED,view.price());
                state(view,State.DEFICIT);
                var pcsEntry=entry.sides().stream().filter(s->s.side()==side).findFirst().orElseThrow();
                assertEquals(6,pcsEntry.step());
                assertEquals("WAIT_PERSISTENCE",pcsEntry.reason());
                assertNull(entry.selected());
                assertNotNull(initial);
                assertEquals(30,initial.bars().size());
                assertEquals(ForwardObservations.SpyState.SPY_PENDING,initial.spy().get(28).state());
                for(int i=28;i<=29;i++){
                    assertEquals(Vwap.Status.PREFIX_PENDING,initial.vwap().get(i).status());
                    assertNull(initial.vwap().get(i).value());
                }
                assertEquals(Price.A_UNRESOLVED,initial.sides().get(side).price());
                state(initial.sides().get(side),State.CONFLICTED_UNRESOLVED);
                assertTrue(initial.sides().get(side).attempt().flags().isEmpty());
                assertEquals(5994.0,initial.vwap().get(27).value(),1e-10);
            }
        }
    }
}
