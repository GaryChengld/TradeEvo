package com.tradeevo.strategies.spxv002;

import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalTime;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import com.tradeevo.strategies.spxv001.SessionInputs.*;
import com.tradeevo.pricing.SpreadDirection;
import static com.tradeevo.strategies.spxv002.V002Inputs.*;
import static com.tradeevo.strategies.spxv002.ForwardObservations.*;
import static org.junit.jupiter.api.Assertions.*;

// Restricted source; exact frozen acceptance inputs and outcomes, never executed in O1.
class V002FrozenUnifiedOriginalExamplesTest {
    private final CalendarDay day=new CalendarDay(LocalDate.of(2000,1,3),Day.NORMAL);
    private ForwardObservations forward() {
        return new ForwardObservations(day,new Designation("ADD","SPY",day.at(LocalTime.of(9,0)),Evidence.CONTROLLED),
                new V002Journal());
    }
    private Reading volume(int slot,int revision,BigDecimal value,Instant available,long sequence) {
        return new Reading(day.date(),Symbol.SPY,"SPY",
                new NativeKey(("slot-"+slot).getBytes(java.nio.charset.StandardCharsets.UTF_8)),
                end(day,slot),Semantics.INTERVAL,new Interval(end(day,slot-1),end(day,slot)),
                "record-"+sequence,revision,null,Origin.AUTOMATED,ClockStatus.SYNCHRONIZED,
                available,available,available,sequence,true,value,value==null?null:value.toPlainString(),Evidence.CONTROLLED);
    }
    private List<Reading> completePrefix(int endSlot) {
        List<Reading> rows=new ArrayList<>();
        for(int j=1;j<=endSlot;j++) rows.add(volume(j,0,new BigDecimal("1000000"),end(day,j).plusSeconds(30),j));
        return rows;
    }
    private List<BarCheck> bars(int n) {
        List<BarCheck> result=new ArrayList<>();
        for(int j=1;j<=n;j++) {
            var delivery=new Delivery(end(day,j),end(day,j).plusSeconds(20),6000,6001,5999,6000,true);
            result.add(new BarCheck(end(day,j),BarStatus.VALID,delivery.available(),delivery));
        }
        return result;
    }
    @Test void D16() {
        for(BigDecimal invalid:java.util.Arrays.asList(BigDecimal.ZERO,new BigDecimal("-1"),new BigDecimal("1.5"),null)) {
            var data=forward();
            var received=completePrefix(28);
            received.add(volume(29,0,invalid,day.at(LocalTime.of(11,55,40)),29));
            data.receive(received,cutoff(day,29));
            var before=data.spyAt(29);
            assertEquals(SpyState.SPY_PENDING,before.get(28).state());
            assertEquals(Pending.ONLY_INVALID,before.get(28).pending());
            assertTrue(data.spyNoticesAt(29).stream().anyMatch(n -> "SPY_VOLUME_INVALID_RECORD".equals(n.code())));
            assertEquals(Vwap.Status.PREFIX_PENDING,Vwap.asOf(bars(29),before,true).get(28).status());
            data.receive(List.of(volume(29,1,new BigDecimal("1000000"),day.at(LocalTime.of(11,57)),30),
                    volume(30,0,new BigDecimal("1000000"),end(day,30).plusSeconds(30),31)),cutoff(day,30));
            var after=data.spyAt(30);
            assertEquals(SpyState.SPY_VALID,after.get(28).state());
            assertEquals(new BigDecimal("1000000"),after.get(28).volume());
            assertEquals(day.at(LocalTime.of(11,57)),after.get(28).decisiveAt());
            assertEquals(Vwap.Status.AVAILABLE,Vwap.asOf(bars(30),after,true).get(28).status());
            assertEquals(SpyState.SPY_PENDING,before.get(28).state());
        }
    }
    @Test void D17() {
        Instant first=day.at(LocalTime.of(11,55,40));
        for(int subcase=0;subcase<4;subcase++) {
            BigDecimal next=new BigDecimal(switch(subcase){case 0 -> "1000000";case 3 -> "1050000";default -> "1200000";});
            Instant nextAt=subcase==2?first:subcase==3?day.at(LocalTime.of(11,58)):day.at(LocalTime.of(11,56));
            int revision=subcase==3?1:0;
            for(boolean reverse:new boolean[]{false,true}) {
                var data=forward();
                var rows=completePrefix(28);
                var a=volume(29,0,new BigDecimal("1000000"),first,29);
                var b=volume(29,revision,next,nextAt,30);
                rows.add(reverse?b:a);
                rows.add(reverse?a:b);
                rows.add(volume(30,0,new BigDecimal("1000000"),end(day,30).plusSeconds(30),31));
                data.receive(rows,cutoff(day,30));
                var result=data.spyAt(30);
                var notices=data.spyNoticesAt(30);
                if(subcase==2) {
                    assertEquals(SpyState.SPY_CONFLICT,result.get(28).state());
                    assertEquals(Vwap.Status.PREFIX_TERMINAL,Vwap.asOf(bars(30),result,true).get(28).status());
                    assertEquals(Vwap.Status.PREFIX_TERMINAL,Vwap.asOf(bars(30),result,true).get(29).status());
                } else {
                    assertEquals(SpyState.SPY_VALID,result.get(28).state());
                    assertEquals(new BigDecimal("1000000"),result.get(28).volume());
                }
                if(subcase==1||subcase==2) assertTrue(notices.stream().anyMatch(n -> "SPY_VOLUME_CONFLICT".equals(n.code())));
                if(subcase==3) assertTrue(notices.stream().anyMatch(n -> "SPY_VOLUME_REVISION_IGNORED".equals(n.code())));
                if(subcase==0) assertFalse(notices.stream().anyMatch(n -> "SPY_VOLUME_CONFLICT".equals(n.code())));
            }
        }
    }
    @Test void G17() {
        var supplied=new ArrayList<>(bars(30));
        var extreme=new Delivery(end(day,19),end(day,19).plusSeconds(20),6000,6025.25,5974.75,6000,true);
        supplied.set(18,new BarCheck(end(day,19),BarStatus.VALID,extreme.available(),extreme));
        double sigma=6.0;
        double activity=PressureEvidence.activity(supplied,1,30,sigma);
        assertEquals(50.50/(1.5958*6.0*Math.sqrt(12)),activity,1e-12);
        Map<SpreadDirection,PressureEvidence.SideView> quiet=new java.util.EnumMap<>(SpreadDirection.class);
        for(var side:SpreadDirection.values()) {
            var classification=PressureEvidence.classifyDetailed(Variant.E0_F,true,PressureEvidence.Price.NONE,
                    PressureEvidence.Volatility.N,null,false);
            quiet.put(side,new PressureEvidence.SideView(side,true,PressureEvidence.Price.NONE,
                    new PressureEvidence.VixSummary(PressureEvidence.Volatility.N,null,null,null,null,null),null,
                    classification.state(),classification,null,null,null,null,false,false,List.of()));
        }
        var entry=TradingDecisions.enter(Variant.E0_F,day.date(),1,30,cutoff(day,30),supplied,
                new Vix(14.02,end(day,30),end(day,30).plusSeconds(20),true),activity,quiet,quiet,List.of(),
                () -> fail("No valuation request expected"),List.of(),null);
        assertEquals("WAIT_ACTIVITY",entry.reason());
        assertNull(entry.selected());
        for(var side:quiet.keySet()) {
            assertEquals(PressureEvidence.State.QUIET,quiet.get(side).state());
            assertTrue(entry.sideSteps().get(side).stream().allMatch(step -> "NOT_EVALUABLE".equals(step.status())));
        }
        assertTrue(entry.authorizationSteps().stream().allMatch(step -> "NOT_EVALUABLE".equals(step.status())));
    }

    private Reading add(String key,int revision,Instant observed,Instant available,BigDecimal value,long seq) {
        return new Reading(day.date(),Symbol.ADD,"S1",
                new NativeKey(key.getBytes(java.nio.charset.StandardCharsets.UTF_8)),observed,Semantics.INSTANT,null,
                key+"-"+revision+"-"+seq,revision,null,
                Origin.AUTOMATED,ClockStatus.SYNCHRONIZED,observed,observed,available,seq,true,value,
                value.toPlainString(),Evidence.CONTROLLED);
    }
    private List<Reading> c26Prior() {
        List<Reading> result=new ArrayList<>();
        for(int minute=1;minute<150;minute++) {
            var t=day.at(LocalTime.of(9,30).plusMinutes(minute));
            result.add(add("minute-"+minute,0,t,t.plusSeconds(5),
                    BigDecimal.valueOf(minute==60?-850:minute==149?-700:-600),minute));
        }
        return result;
    }
    private List<BarCheck> c26Price() {
        var result=new ArrayList<>(bars(30));
        double[] closes={6002,6003,6004,6000,5996,5992,5981};
        double[] lows={6000,6001,6002,5999,5995.5,5991,5978};
        var earlier=new Delivery(end(day,10),end(day,10).plusSeconds(20),5982,5983,5980,5982,true);
        result.set(9,new BarCheck(end(day,10),BarStatus.VALID,earlier.available(),earlier));
        for(int i=17;i<=23;i++) result.set(i-1,new BarCheck(end(day,i),BarStatus.VALID,end(day,i).plusSeconds(20),
                new Delivery(end(day,i),end(day,i).plusSeconds(20),6001,6002,5999,6001,true)));
        for(int j=24;j<=30;j++) {
            double close=closes[j-24];
            var d=new Delivery(end(day,j),end(day,j).plusSeconds(20),close,close+1,lows[j-24],close,true);
            result.set(j-1,new BarCheck(end(day,j),BarStatus.VALID,d.available(),d));
        }
        return result;
    }
    @Test void C26() {
        Instant observed=day.at(LocalTime.of(12,0)), arrival=observed.plusSeconds(5);
        for(int subcase=0;subcase<6;subcase++) {
            var data=new ForwardObservations(day,new Designation("S1","SPY",day.at(LocalTime.of(9,0)),Evidence.CONTROLLED),new V002Journal());
            var input=c26Prior();
            var a=add("K100",0,observed,arrival,new BigDecimal("-900"),150);
            var b=add("K101",0,observed,arrival,new BigDecimal("-900"),151);
            input.add(subcase==1?b:a);
            input.add(subcase==1?a:b);
            if(subcase==3||subcase==4)
                input.add(add("K101",1,observed,observed.plusSeconds(40),
                        new BigDecimal(subcase==3?"-900":"-950"),152));
            data.receive(input,cutoff(day,30));
            var view=data.addAt(30,1);
            var sample=view.samples().get(29);
            var outcomes=PressureEvidence.addSummary(c26Price(),view,1,30,-1);
            if(subcase==4) {
                assertEquals(new BigDecimal("-700"),sample.value());
                assertEquals(PressureEvidence.Add.DIVERGENCE,outcomes.outcome());
                assertEquals(PressureEvidence.State.CONFLICTED_ATTEMPT,PressureEvidence.classify(Variant.EP_F,true,
                        PressureEvidence.Price.B,PressureEvidence.Volatility.N,outcomes.outcome(),false));
                assertTrue(view.notices().stream().anyMatch(n -> "ADD_OBS_CONFLICT".equals(n.code())));
            } else {
                assertEquals(new BigDecimal("-900"),sample.value());
                assertEquals(observed,sample.observed());
                assertEquals(arrival,sample.firstAvailable());
                assertEquals(List.of(a.identity(),b.identity()),sample.provenance().stream().map(Provenance::identity).toList());
                assertEquals(List.of(0,subcase==3?1:0),sample.provenance().stream().map(Provenance::revision).toList());
                assertEquals(PressureEvidence.Add.CONFIRMATION,outcomes.outcome());
                assertEquals(PressureEvidence.State.BUILDING_OBSERVED,PressureEvidence.classify(Variant.EP_F,true,
                        PressureEvidence.Price.B,PressureEvidence.Volatility.N,outcomes.outcome(),false));
            }
            if(subcase==2||subcase==5) {
                Reading later=subcase==2 ? add("K101",1,observed,day.at(LocalTime.of(12,3)),new BigDecimal("-1000"),153)
                        : add("K101",0,observed.plusSeconds(30),day.at(LocalTime.of(12,4)),new BigDecimal("-900"),153);
                data.receive(List.of(later),cutoff(day,31));
                var next=data.addAt(31,1);
                assertEquals(sample,next.samples().get(29));
                assertTrue(next.present());
                String code=subcase==2?"ADD_REVISION_AFTER_SNAPSHOT":"ADD_IDENTITY_CONFLICT";
                assertTrue(next.notices().stream().anyMatch(n -> code.equals(n.code()) && b.identity().equals(n.identity())));
            }
        }
    }

    @Test void D20() {
        for(boolean premature:new boolean[]{true,false}) {
            var data=forward();
            var rows=completePrefix(28);
            rows.add(volume(29,0,new BigDecimal("1000000"),
                    premature?day.at(LocalTime.of(11,54,50)):day.at(LocalTime.of(11,55)),29));
            data.receive(rows,cutoff(day,29));
            var result=data.spyAt(29).get(28);
            assertEquals(premature?SpyState.SPY_PENDING:SpyState.SPY_VALID,result.state());
            if(premature) {
                assertEquals(Pending.ONLY_INELIGIBLE,result.pending());
                assertTrue(data.spyNoticesAt(29).stream().anyMatch(n -> "SPY_PREMATURE".equals(n.code())));
            }
            assertEquals(premature?Vwap.Status.PREFIX_PENDING:Vwap.Status.AVAILABLE,
                    Vwap.asOf(bars(29),data.spyAt(29),true).get(28).status());
        }
        for(boolean afterCutoff:new boolean[]{false,true}) {
            var journal=new V002Journal();
            var execution=new com.tradeevo.strategies.spxv001.Execution() {
                @Override public void submit(Order order) { fail("No controlled entry expected"); }
                @Override public void cancel(Order order,Instant time) { fail("No cancellation expected"); }
            };
            var session=new V002Session(new SessionContext(day,LocalTime.of(16,0),null,"fixture"),
                    new V002Journal.Identity(V002Session.VERSION,V002Session.REVISION,V002Session.SOURCE_COMMIT,
                            "fixture","supplied-model",Map.of(),Variant.EP_F,V002Journal.effectiveParameters()),
                    Evidence.CONTROLLED,new Designation("ADD","SPY",day.at(LocalTime.of(9,0)),Evidence.CONTROLLED),
                    List.of(),null,execution,journal);
            record Input(Instant time,Object value) {}
            List<Input> inputs=new ArrayList<>();
            for(var check:bars(76)) {
                inputs.add(new Input(check.firstDelivery().available(),check.firstDelivery()));
                var vix=new Vix(14.02,check.end(),check.end().plusSeconds(20),true);
                inputs.add(new Input(vix.available(),vix));
            }
            for(int j=1;j<=76;j++) {
                if(j==75) continue;
                var r=volume(j,0,new BigDecimal("1000000"),end(day,j).plusSeconds(30),j);
                inputs.add(new Input(r.available(),r));
            }
            var late=volume(75,0,new BigDecimal("1000000"),cutoff(day,76).plusSeconds(afterCutoff?1:0),100);
            if(!afterCutoff) inputs.add(new Input(late.available(),late));
            inputs.sort(java.util.Comparator.comparing(Input::time));
            List<V002Session.Receipt> receipts=new ArrayList<>();
            long sequence=0;
            for(var input:inputs) receipts.add(new V002Session.Receipt(input.time(),++sequence,Evidence.CONTROLLED,input.value(),input.value()));
            session.advanceTo(cutoff(day,76),receipts);
            var check=session.snapshots().getLast();
            assertEquals(LocalTime.of(15,50),check.nominal());
            assertEquals(afterCutoff?SpyState.SPY_PENDING:SpyState.SPY_VALID,check.spy().get(74).state());
            assertEquals(afterCutoff?Vwap.Status.PREFIX_PENDING:Vwap.Status.AVAILABLE,check.vwap().get(74).status());
            if(afterCutoff) {
                var state=session.state();
                session.advanceTo(late.available(),List.of(new V002Session.Receipt(late.available(),sequence+1,
                        Evidence.CONTROLLED,late,late)));
                assertSame(check,session.snapshots().getLast());
                assertEquals(state,session.state());
                assertTrue(journal.records().stream().map(V002Journal.Record::input)
                        .filter(Notice.class::isInstance).map(Notice.class::cast)
                        .anyMatch(n -> "SPY_AFTER_FINAL_CUTOFF".equals(n.code())));
                assertTrue(journal.records().stream().map(V002Journal.Record::input)
                        .filter(V002Session.UnresolvedSpy.class::isInstance).map(V002Session.UnresolvedSpy.class::cast)
                        .anyMatch(n -> n.slots().contains(75)));
            }
        }
    }
}
