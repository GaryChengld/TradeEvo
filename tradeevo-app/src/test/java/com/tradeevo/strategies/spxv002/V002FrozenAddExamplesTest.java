package com.tradeevo.strategies.spxv002;

import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalTime;
import java.util.ArrayList;
import java.util.List;
import com.tradeevo.strategies.spxv001.SessionInputs.*;
import com.tradeevo.strategies.spxv002.ForwardObservations.*;
import org.junit.jupiter.api.Test;
import static com.tradeevo.strategies.spxv002.V002Inputs.*;
import static com.tradeevo.strategies.spxv002.PressureEvidence.*;
import static org.junit.jupiter.api.Assertions.*;

// Restricted frozen ADD fixtures. Source-level preparation only.
class V002FrozenAddExamplesTest {
    final CalendarDay day=new CalendarDay(LocalDate.of(2000,1,3),Day.NORMAL);
    long sequence;
    private Instant t(String time){return day.at(LocalTime.parse(time));}
    private ForwardObservations source(){return new ForwardObservations(day,new Designation("S1","SPY",t("09:00"),Evidence.CONTROLLED),new V002Journal());}
    private Reading reading(String source,String key,Instant o,Interval interval,int revision,int value,Instant available,
                            Origin origin,ClockStatus clock,String supersedes,Instant commit){
        return new Reading(day.date(),Symbol.ADD,source,new NativeKey(key.getBytes(java.nio.charset.StandardCharsets.UTF_8)),
                o,interval==null?Semantics.INSTANT:Semantics.INTERVAL,interval,key+"-"+revision+"-"+(++sequence),revision,supersedes,
                origin,clock,o,commit,available,sequence,true,BigDecimal.valueOf(value),Integer.toString(value),Evidence.CONTROLLED);
    }
    private Reading row(String key,String observed,int value,String available){
        Instant o=t(observed);return reading("S1",key,o,null,0,value,t(available),Origin.AUTOMATED,ClockStatus.SYNCHRONIZED,null,o);
    }
    private Reading rev(String key,int revision,int value,String available,String supersedes){
        var o=t("12:00");return reading("S1",key,o,null,revision,value,t(available),Origin.AUTOMATED,ClockStatus.SYNCHRONIZED,supersedes,o);
    }
    private List<Reading> baseline(int last){
        List<Reading> rows=new ArrayList<>();
        for(int j=1;j<=last;j++){
            Instant o=end(day,j);int v=j==12?-850:j==29?-600:-800+j;
            rows.add(reading("S1","base-"+j,o,null,0,v,o.plusSeconds(5),Origin.AUTOMATED,ClockStatus.SYNCHRONIZED,null,o));
        }return rows;
    }
    private List<Reading> plus(List<Reading> base,Reading... rows){var result=new ArrayList<>(base);result.addAll(List.of(rows));return result;}
    private List<BarCheck> prices(int n,boolean c2,boolean flat){
        List<BarCheck> bars=new ArrayList<>();
        double[] c={6002,6003,6004,6000,5996,5992,5989,5994,5998,6000};
        double[] l={6000,6001,6002,5999,5995.5,5991,5988,5987.5,5993,5998.5};
        for(int j=1;j<=n;j++){
            double close=j==10?5982:j>=17&&j<=23?6001:j>=24&&j<=33?c[j-24]:6000;
            double low=j==10?5980:j>=24&&j<=33?l[j-24]:close-1;
            if(c2&&j==30){close=5981;low=5978;}
            if(flat&&j>=17){close=6001;low=5999;}
            var bar=new Delivery(end(day,j),end(day,j).plusSeconds(20),close,close+1,low,close,true);
            bars.add(new BarCheck(bar.end(),BarStatus.VALID,bar.available(),bar));
        }
        return bars;
    }
    private AddView view(ForwardObservations source,List<Reading> rows,int slot,int origin){
        source.receive(rows,cutoff(day,slot));return source.addAt(slot,origin);
    }
    private AddSummary outcome(AddView view,int slot,int origin,boolean c2,boolean flat){
        return addSummary(prices(slot,c2,flat),view,origin,slot,-1);
    }
    private void value(AddView v,int slot,int value){assertEquals(BigDecimal.valueOf(value),v.samples().get(slot-1).value());}
    private void code(AddView v,String code){assertTrue(v.notices().stream().anyMatch(n->n.code().equals(code)),code);}
    private void outcome(AddView v,Add expected){assertEquals(expected,outcome(v,30,1,true,false).outcome());}
    private State state(Price p,Add a,boolean holding){return classify(Variant.EP_F,true,p,Volatility.N,a,holding);}
    private void div(AddView v,int value){value(v,30,value);outcome(v,Add.DIVERGENCE);}
    private void conf(AddView v,int value){value(v,30,value);outcome(v,Add.CONFIRMATION);assertEquals(State.BUILDING_OBSERVED,state(Price.B,Add.CONFIRMATION,false));}
    @Test void A10(){
        var rows=baseline(19);
        rows.set(0,row("old","09:35",-1200,"09:35:05"));
        rows.add(row("current","11:10",-1000,"11:10:05"));
        var v=view(source(),rows,20,2);
        assertNull(v.samples().getFirst());
        assertEquals(Add.CONFIRMATION,outcome(v,20,2,false,false).outcome());
    }
    @Test void C8(){A10();}
    @Test void C1(){var v=view(source(),plus(baseline(29),row("K30","12:00",-900,"12:00:05")),30,1);
        assertEquals(Add.CONFIRMATION,outcome(v,30,1,false,false).outcome());assertEquals(State.BUILDING_OBSERVED,state(Price.B,Add.CONFIRMATION,false));}
    @Test void C3(){var v=view(source(),plus(baseline(27),row("K28","11:50",-900,"11:50:05")),28,1);
        var a=outcome(v,28,1,false,false);assertEquals(Add.CONFIRMATION,a.outcome());assertEquals(State.CONFLICTED_LEADING,state(Price.NONE,a.outcome(),false));}
    @Test void C4(){var v=view(source(),baseline(29),30,1);assertTrue(v.present());assertNull(v.samples().get(29));
        var a=outcome(v,30,1,true,false);assertEquals(List.of(30),a.priceNew());assertEquals(Add.UNMATCHED,a.outcome());
        assertEquals(State.CONFLICTED_DATA,state(Price.B,a.outcome(),false));assertEquals(State.BUILDING_CONSERVATIVE,state(Price.B,a.outcome(),true));}
    @Test void C5(){var v=view(source(),baseline(27),30,1);assertFalse(v.present());var a=outcome(v,30,1,false,false).outcome();
        assertEquals(Add.MISSING,a);assertEquals(State.CONFLICTED_DATA,state(Price.B,a,false));assertEquals(State.BUILDING_CONSERVATIVE,state(Price.B,a,true));
        assertEquals(State.CONFLICTED_DATA,state(Price.NONE,a,true));}
    @Test void C6(){var v=view(source(),List.of(row("first","11:52",-600,"11:52:05"),row("second","12:00",-900,"12:00:05")),30,1);
        outcome(v,Add.INSUFFICIENT);assertEquals(State.CONFLICTED_DATA,state(Price.B,Add.INSUFFICIENT,false));}
    @Test void C7(){var v=view(source(),plus(baseline(28),row("K29","11:55",-900,"11:55:05"),row("K30","12:00",-700,"12:00:05")),30,1);
        var a=outcome(v,30,1,false,true).outcome();assertEquals(Add.CONFIRMATION,a);assertEquals(State.CONFLICTED_LEADING,state(Price.NONE,a,false));}
    @Test void C9(){var f=source();var initial=view(f,plus(baseline(29),row("previous","11:59",-700,"11:59:05"),row("next","12:00:40",-900,"12:00:45")),30,1);
        div(initial,-700);f.receive(List.of(),cutoff(day,31));value(f.addAt(31,1),31,-900);value(initial,30,-700);}
    @Test void C10(){
        value(view(source(),List.of(row("R1","12:00",-700,"12:00:05")),30,1),30,-700);
        var o=t("12:00");
        var interval=reading("S1","R2",t("11:59"),new Interval(t("11:59"),o),0,-700,t("12:00:05"),Origin.AUTOMATED,ClockStatus.SYNCHRONIZED,null,o);
        value(view(source(),List.of(interval),30,1),30,-700);
        var cross=reading("S1","R3",t("11:59:30"),new Interval(t("11:59:30"),t("12:00:30")),0,-900,t("12:00:35"),Origin.AUTOMATED,ClockStatus.SYNCHRONIZED,null,t("12:00:30"));
        var f=source();var v=view(f,List.of(row("previous","11:59",-650,"11:59:05"),cross),30,1);
        assertTrue(v.present());value(v,30,-650);f.receive(List.of(),cutoff(day,31));var later=f.addAt(31,1);
        assertNull(later.samples().get(30));code(later,"ADD_SAMPLE_NOT_CONTAINED");
    }
    @Test void C11(){
        for(boolean manual:new boolean[]{true,false}){
            var rows=baseline(27);
            for(int minutes=0;minutes<=15;minutes++){
                var o=t("11:46").plusSeconds(minutes*60L);
                rows.add(reading(manual?"S1":null,"unattested-"+minutes,o,null,0,-900,o.plusSeconds(5),manual?Origin.MANUAL:Origin.AUTOMATED,ClockStatus.SYNCHRONIZED,null,o));
            }
            // Exclude receipt after current cutoff, including the 12:01 label at +5 seconds.
            rows.removeIf(r->r.available().isAfter(cutoff(day,30)));
            var v=view(source(),rows,30,1);outcome(v,Add.MISSING);
            assertFalse(v.present());code(v,"ADD_UNATTESTED");assertEquals(State.CONFLICTED_DATA,state(Price.B,Add.MISSING,false));
        }}
    @Test void C12(){assertEquals(State.BUILDING_OBSERVED,state(Price.P,Add.MISSING,false));assertEquals(State.BUILDING_OBSERVED,state(Price.P,Add.MISSING,true));}
    @Test void C13(){assertEquals(State.CONFLICTED_DATA,state(Price.A_CONTRADICTED,Add.UNMATCHED,false));
        assertEquals(State.DEFICIT,classify(Variant.E0_F,true,Price.A_CONTRADICTED,Volatility.N,null,false));}
    @Test void C14(){var rows=new ArrayList<Reading>();
        for(int j=1;j<=28;j++){var o=end(day,j);rows.add(reading("S1","manual-"+j,o,null,0,-850,o.plusSeconds(5),Origin.MANUAL,ClockStatus.SYNCHRONIZED,null,o));}
        rows.add(row("first","11:52",-600,"11:52:05"));rows.add(row("K30","12:00",-900,"12:00:05"));
        var v=view(source(),rows,30,1);outcome(v,Add.INSUFFICIENT);code(v,"ADD_UNATTESTED");assertEquals(State.CONFLICTED_DATA,state(Price.B,Add.INSUFFICIENT,false));}
    @Test void C15(){var v=view(source(),plus(baseline(28),row("K29","11:55",-600,"11:55:05"),row("K29","11:55",-600,"12:00:20")),30,1);
        value(v,29,-600);assertTrue(v.present());assertNull(v.samples().get(29));outcome(v,Add.UNMATCHED);}
    @Test void C16(){for(boolean early:new boolean[]{false,true}){
        var f=source();var r0=rev("K30",0,-700,"12:00:05",null);var r1=rev("K30",1,-900,early?"12:00:50":"12:03",r0.recordId());
        var rows=plus(baseline(29),r0);if(early)rows.add(r1);
        var initial=view(f,rows,30,1);
        if(early)conf(initial,-900);else{div(initial,-700);f.receive(List.of(r1),cutoff(day,31));var later=f.addAt(31,1);value(later,30,-700);code(later,"ADD_REVISION_AFTER_SNAPSHOT");value(initial,30,-700);}
    }}
    @Test void C17(){var f=source();var initial=view(f,plus(baseline(29),row("previous","11:59",-700,"11:59:05")),30,1);
        div(initial,-700);f.receive(List.of(row("late","12:00",-900,"12:01:20")),cutoff(day,31));var v=f.addAt(31,1);
        value(v,30,-700);assertNull(v.samples().get(30));assertTrue(v.present());code(v,"ADD_LATE_OBSERVATION");}
    @Test void C18(){var a=view(source(),plus(baseline(29),row("A","12:00",-700,"12:00:05"),row("B","12:00",-720,"12:00:20")),30,1);div(a,-720);
        var b=view(source(),plus(baseline(29),row("previous","11:59",-650,"11:59:05"),row("K30","12:00",-700,"12:00:05"),row("K30","12:00",-900,"12:00:05")),30,1);
        div(b,-650);code(b,"ADD_OBS_CONFLICT");}
    @Test void C19(){
        for(ClockStatus clock:new ClockStatus[]{ClockStatus.SYNCHRONIZED,ClockStatus.UNSYNCHRONIZED,ClockStatus.UNKNOWN,null}){
            var f=source();var o=t("12:00");var r=reading("S1","K30",o,null,0,-900,t("12:00:05"),Origin.AUTOMATED,clock,null,o);
            var initial=view(f,plus(baseline(29),row("previous","11:59",-700,"11:59:05"),r),30,1);
            if(clock==ClockStatus.SYNCHRONIZED){conf(initial,-900);f.clockNotice(new ClockNotice(r.identity(),"S1",t("12:03"),"unsynchronized 11:58–12:02",Evidence.CONTROLLED));f.receive(List.of(),cutoff(day,31));var later=f.addAt(31,1);code(later,"CLOCK_STATUS_NOTICE");value(later,30,-900);value(initial,30,-900);}
            else{div(initial,-700);assertEquals(clock==null?"FIELD_MISSING":"CLOCK_NOT_SYNCHRONIZED",r.unattestedReason());code(initial,"ADD_UNATTESTED");}
        }}
    @Test void C20(){for(boolean boundary:new boolean[]{true,false}){
        var f=source();var o=t("12:00");var r=reading("S1","K30",o,null,0,-900,boundary?cutoff(day,30):cutoff(day,30).plusMillis(1),Origin.AUTOMATED,ClockStatus.SYNCHRONIZED,null,t("12:00:50"));
        var base=plus(baseline(29),row("previous","11:59",-700,"11:59:05"));if(boundary)base.add(r);
        var v=view(f,base,30,1);if(boundary)conf(v,-900);else{div(v,-700);f.receive(List.of(r),cutoff(day,31));var later=f.addAt(31,1);value(later,30,-700);code(later,"ADD_LATE_OBSERVATION");assertTrue(later.present());}
    }}
    @Test void C21(){
        var o=t("12:00");var other=reading("S2","K30",o,null,0,-900,t("12:00:05"),Origin.AUTOMATED,ClockStatus.SYNCHRONIZED,null,o);
        var v=view(source(),plus(baseline(29),other,row("K30","12:00",-700,"12:00:05")),30,1);div(v,-700);code(v,"SOURCE_NOT_DESIGNATED");
        var f=source();var base=baseline(26);base.add(row("last","11:44",-700,"11:44:05"));
        for(int i=0;i<=15;i++){var label=t("11:45").plusSeconds(i*60L);base.add(reading("S2","foreign-"+i,label,null,0,-900,label.plusSeconds(5),Origin.AUTOMATED,ClockStatus.SYNCHRONIZED,null,label));}
        var outage=view(f,base,30,1);outcome(outage,Add.MISSING);assertFalse(outage.present());
        f.receive(List.of(row("resumed","12:10",-700,"12:10:05")),cutoff(day,32));var later=f.addAt(32,1);
        assertTrue(later.present());value(later,12,-850);for(int j=28;j<=31;j++)assertNull(later.samples().get(j-1));value(later,32,-700);
        var bars=prices(32,true,false);var b=bars.get(30);var delivery=new Delivery(b.end(),b.firstDelivery().available(),5970,5971,5969,5970,true);
        bars.set(30,new BarCheck(b.end(),BarStatus.VALID,delivery.available(),delivery));
        // A new closing extreme at a missing aligned slot remains unmatched (no reset).
        var summary=addSummary(bars,later,1,32,-1);assertEquals(List.of(31),summary.priceNew());assertEquals(Add.UNMATCHED,summary.outcome());
        assertNull(later.samples().get(29));
    }
    @Test void C22(){for(boolean early:new boolean[]{true,false}){
        var f=source();var o=t("12:00");var manual=reading("S1","K30",o,null,0,-900,t("12:00:05"),Origin.MANUAL,ClockStatus.SYNCHRONIZED,null,o);
        var attested=rev("K30",1,-900,early?"12:00:30":"12:01:30",manual.recordId());
        var rows=plus(baseline(29),row("previous","11:59",-700,"11:59:05"),manual);if(early)rows.add(attested);
        var v=view(f,rows,30,1);if(early){conf(v,-900);assertEquals(t("12:00:30"),v.samples().get(29).firstAvailable());}
        else{div(v,-700);f.receive(List.of(attested),cutoff(day,31));var later=f.addAt(31,1);code(later,"ADD_LATE_OBSERVATION");assertTrue(later.present());value(later,30,-700);}
    }}
    @Test void C23(){for(boolean reverse:new boolean[]{false,true}){
        var r2=rev("K30",2,-750,"12:00:20","missing");var r0=rev("K30",0,-900,"12:00:40",null);
        var v=view(source(),plus(baseline(29),reverse?r0:r2,reverse?r2:r0),30,1);div(v,-750);assertEquals(t("12:00:20"),v.samples().get(29).firstAvailable());code(v,"REVISION_CHAIN_ANOMALY");
    }}
    @Test void C24(){
        for(int scenario=0;scenario<3;scenario++){
            var rows=plus(baseline(29),row("previous","11:59",-650,"11:59:05"));
            if(scenario==0)rows.addAll(List.of(rev("K30",0,-700,"12:00:05",null),rev("K30",1,-900,"12:00:30",null),rev("K30",1,-950,"12:00:40",null)));
            if(scenario==1)rows.addAll(List.of(rev("K30",0,-700,"12:00:05",null),rev("K30",0,-900,"12:00:05",null),rev("K30",1,-900,"12:00:30",null)));
            if(scenario==2)rows.addAll(List.of(row("K30","12:00",-700,"12:00:05"),row("K30","12:00:30",-900,"12:00:35")));
            var f=source();var v=view(f,rows,30,1);if(scenario==1)conf(v,-900);else{div(v,-650);code(v,scenario==0?"ADD_OBS_CONFLICT":"ADD_IDENTITY_CONFLICT");}
            if(scenario==2){f.receive(List.of(),cutoff(day,31));code(f.addAt(31,1),"ADD_IDENTITY_CONFLICT");}
        }}
    @Test void C26(){for(int sub=0;sub<6;sub++){
        var f=source();var a=row("K100","12:00",-900,"12:00:05");var b=row("K101","12:00",-900,"12:00:05");
        var rows=plus(baseline(29),row("previous","11:59",-700,"11:59:05"),sub==1?b:a,sub==1?a:b);
        if(sub==3||sub==4)rows.add(rev("K101",1,sub==3?-900:-950,"12:00:40",b.recordId()));
        var v=view(f,rows,30,1);
        if(sub==4){div(v,-700);code(v,"ADD_OBS_CONFLICT");continue;}
        conf(v,-900);var selected=v.samples().get(29);
        assertEquals(t("12:00:05"),selected.firstAvailable());
        assertEquals(List.of(a.identity(),b.identity()),selected.provenance().stream().map(Provenance::identity).toList());
        assertEquals(List.of(0,sub==3?1:0),selected.provenance().stream().map(Provenance::revision).toList());
        if(sub==2||sub==5){var laterReading=sub==2?rev("K101",1,-1000,"12:03",b.recordId()):row("K101","12:00:30",-900,"12:04");
            f.receive(List.of(laterReading),cutoff(day,31));var later=f.addAt(31,1);
            assertEquals(selected,later.samples().get(29));code(later,sub==2?"ADD_REVISION_AFTER_SNAPSHOT":"ADD_IDENTITY_CONFLICT");assertTrue(later.present());assertEquals(selected,v.samples().get(29));}
    }}
}
