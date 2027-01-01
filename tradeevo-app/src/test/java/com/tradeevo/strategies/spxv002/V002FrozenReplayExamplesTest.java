package com.tradeevo.strategies.spxv002;

import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalTime;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.EnumSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.nio.file.Path;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.tradeevo.execution.FillLedger;
import com.tradeevo.pricing.OptionType;
import com.tradeevo.pricing.SpreadDirection;
import com.tradeevo.store.RunArtifactStore;
import com.tradeevo.strategies.spxv001.Execution;
import com.tradeevo.strategies.spxv001.SessionInputs.*;
import com.tradeevo.strategies.spxv001.Valuations.*;
import com.tradeevo.strategies.spxv001.V001Session;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import static com.tradeevo.strategies.spxv002.V002Inputs.*;
import static org.junit.jupiter.api.Assertions.*;

// Restricted D14 and N1 exact controlled scenarios. No provider or archive accessed.
class V002FrozenReplayExamplesTest {
    @TempDir Path directory;
    final CalendarDay day=new CalendarDay(LocalDate.of(2000,1,3),Day.NORMAL);
    final ObjectMapper mapper=new ObjectMapper().findAndRegisterModules();
    private BigDecimal bd(String value){return new BigDecimal(value);}

    private final class Fixture {
        final V002Journal journal=new V002Journal();
        final List<Execution.Order> orders=new ArrayList<>();
        final List<Object> pending=new ArrayList<>();
        final Series series=new Series("fixture",day.date());
        final Pair pair=new Pair(series,SpreadDirection.BULL_PUT,bd("5955"),bd("5945"));
        final V002Session session;
        long sequence;
        Fixture(int listingSlot) {
            var execution=new Execution(){
                @Override public void submit(Order order){orders.add(order);}
                @Override public void cancel(Order order,Instant requested){}
            };
            session=new V002Session(new SessionContext(day,LocalTime.of(16,0),null,"fixture"),
                    new V002Journal.Identity("V002","r5",V002Session.SOURCE_COMMIT,"fixture","fixture",Map.of(),Variant.EP_F,V002Journal.effectiveParameters()),
                    Evidence.CONTROLLED,new Designation("ADD","SPY",day.at(LocalTime.of(9,0)),Evidence.CONTROLLED),
                    List.of(),null,execution,journal);
            for(int j=1;j<=32;j++){
                double close=j==1||j>=30?6000:j==29?5990:5994;
                double high=j==29?5994:6000;
                double low=j==1?5982:j==29?5986:j==30?5988:j==31?5991:5988;
                var e=end(day,j);
                pending.add(new Delivery(e,e.plusSeconds(20),close,high,low,close,true));
                pending.add(new Vix(14.02,e,e.plusSeconds(10),true));
                long add=j==1?-1000:j==2?-500:j%2==0?-750:-760;
                pending.add(read(Symbol.ADD,j,e,null,BigDecimal.valueOf(add),e,e.plusSeconds(5)));
                long volume=j<=27?700000:j==28?1100000:j==31?2000000:1000000;
                Instant observed=e;
                Instant visible=j==29?day.at(LocalTime.of(12,2)):e.plusSeconds(40);
                Instant commit=j==29?day.at(LocalTime.of(11,58)):e.plusSeconds(20);
                pending.add(read(Symbol.SPY,j,observed,new Interval(end(day,j-1),e),BigDecimal.valueOf(volume),commit,visible));
            }
            Instant t=end(day,listingSlot),a=t.plusSeconds(20);
            pending.add(new Listing(series,OptionType.PUT,Set.of(pair.shortStrike(),pair.longStrike()),a));
            pending.add(new Snapshot(t,a,Source.MODEL,Map.of(pair,new com.tradeevo.strategies.spxv001.Valuations.Value(bd("1.12"),a,true)),Map.of(),"fixture-model"));
        }
        Reading read(Symbol symbol,int slot,Instant observed,Interval interval,BigDecimal value,Instant commit,Instant available){
            String key=symbol+"-"+slot;
            return new Reading(day.date(),symbol,symbol.name(),new NativeKey(key.getBytes(java.nio.charset.StandardCharsets.UTF_8)),
                    observed,interval==null?Semantics.INSTANT:Semantics.INTERVAL,interval,key,0,null,Origin.AUTOMATED,ClockStatus.SYNCHRONIZED,
                    observed,commit,available,slot,true,value,value.toPlainString(),Evidence.CONTROLLED);
        }
        Instant available(Object item){
            if(item instanceof BarEvent bar)return bar.available();
            if(item instanceof Vix vix)return vix.available();
            if(item instanceof Reading reading)return reading.available();
            if(item instanceof Listing listing)return listing.available();
            if(item instanceof Snapshot snapshot)return snapshot.completed();
            return ((Execution.Event)item).available();
        }
        void advance(Instant through){
            List<Object> due=pending.stream().filter(x->!available(x).isAfter(through)).sorted(Comparator.comparing(this::available)).toList();
            List<V002Session.Receipt> receipts=new ArrayList<>();
            for(Object item:due)receipts.add(new V002Session.Receipt(available(item),++sequence,Evidence.CONTROLLED,item,item));
            pending.removeAll(due);
            session.advanceTo(through,receipts);
        }
        V002Session.DecisionSnapshot at(int slot){return session.snapshots().stream().filter(s->s.nominal().equals(end(slot))).findFirst().orElseThrow();}
        void fill(){
            assertEquals(1,orders.size());
            var order=orders.getFirst();
            assertEquals(pair,order.pair());
            assertEquals(cutoff(day,30),order.submitted());
            Instant at=day.at(LocalTime.of(12,1,30));
            List<FillLedger.Fill<Leg>> fills=new ArrayList<>();
            Map<Leg,Integer> quantities=new LinkedHashMap<>();
            for(var leg:order.legs()){
                fills.add(new FillLedger.Fill<>("fill-"+leg.leg().strike(),order.id(),leg.leg(),leg.quantity(),
                        leg.quantity()<0?bd("3.08"):bd("2.00"),at));
                quantities.put(leg.leg(),Math.abs(leg.quantity()));
            }
            pending.add(new Execution.Report(1,order.id(),Execution.Status.FILLED,at,at,fills,quantities,bd("3.00")));
            advance(at);
        }
        List<V002Journal.StoredRecord> stored(String id){
            var store=new RunArtifactStore(directory,mapper);
            journal.save(store,id,"journal");
            return V002Journal.read(store,id,"journal");
        }
    }
    private void initialVwap(V002Session.DecisionSnapshot initial){
        assertEquals(Vwap.Status.AVAILABLE,initial.vwap().get(27).status());
        assertEquals(5994.0,initial.vwap().get(27).value(),1e-10);
        assertEquals(Vwap.Status.PREFIX_PENDING,initial.vwap().get(28).status());
        assertNull(initial.vwap().get(28).value());
        assertEquals(Vwap.Status.PREFIX_PENDING,initial.vwap().get(29).status());
        assertNull(initial.vwap().get(29).value());
    }
    @Test void D14(){
        var fixture=new Fixture(31);
        fixture.advance(cutoff(day,30));
        var initial=fixture.at(30);
        initialVwap(initial);
        assertTrue(initial.sides().values().stream().noneMatch(s->s.attempt()!=null&&s.attempt().flags().stream().anyMatch(f->f.type()==PressureEvidence.Flag.VWAP_RECLAIM&&f.occurrence()==30)));
        fixture.advance(cutoff(day,31));
        var recovered=fixture.at(31);
        assertEquals(125870.0/21,recovered.vwap().get(28).value(),1e-10);
        assertEquals(131866.0/22,recovered.vwap().get(29).value(),1e-10);
        assertEquals(143860.0/24,recovered.vwap().get(30).value(),1e-10);
        assertEquals("ENTER_PCS",recovered.reason());
        assertEquals(TradingDecisions.LineType.VWAP,recovered.storedEntry().line().type());
        assertEquals(143860.0/24,recovered.storedEntry().line().price(),1e-10);
        fixture.advance(cutoff(day,32));assertEquals(recovered.storedEntry().line(),fixture.at(32).storedEntry().line());
        initialVwap(initial);
    }
    @Test void N1(){
        var fixture=new Fixture(30);
        fixture.advance(cutoff(day,30));
        var initial=fixture.at(30);
        initialVwap(initial);
        assertEquals("ENTER_PCS",initial.reason());
        assertEquals(V001Session.State.ENTRY_PENDING,fixture.session.state());
        var decisionOnly=fixture.stored("n1-without-fill-capture");
        fixture.fill();
        assertEquals(V001Session.State.IN_POSITION,fixture.session.state());
        fixture.advance(cutoff(day,31));
        var first=fixture.at(31);
        assertEquals(bd("1.08"),first.positionDiagnostics().openingCredit());
        assertEquals(LocalTime.of(12,5),first.nominal());
        assertTrue(fixture.journal.records().stream().map(V002Journal.Record::input).filter(V002Session.AccountingChange.class::isInstance)
                .map(V002Session.AccountingChange.class::cast).anyMatch(a->a.after()==V001Session.State.IN_POSITION&&a.allowanceUsed()&&a.position().credit().compareTo(bd("1.08"))==0));
        var stored=fixture.stored("n1");
        var complete=EnumSet.allOf(V002Journal.Requirement.class);
        var a=DecisionReplay.verify(ReplayPrerequisites.Mode.A,stored,complete,false);
        assertEquals(LifecycleReplay.Status.MATCH,a.status(),a.toString());
        var b1=DecisionReplay.verify(ReplayPrerequisites.Mode.B1,stored,complete,false);
        assertEquals(LifecycleReplay.Status.MATCH,b1.status(),b1.toString());
        // Remove runtime visibility from the accepted receipt while retaining producer commit, with the recorded snapshot intact.
        List<V002Journal.StoredRecord> missing=new ArrayList<>();
        boolean replaced=false;
        for(var record:stored){
            Object capture=record.readCapturedEvidence();
            if(record.requirement()==V002Journal.Requirement.R2&&capture instanceof V002Journal.ReceiptAudit audit
                    &&audit.receipt().projected() instanceof Reading reading&&reading.symbol()==Symbol.SPY
                    &&reading.interval().end().equals(end(day,29))){
                var r=audit.receipt();
                var projected=reading.visibleAt(null,r.runtimeSequence(),r.evidence());
                assertEquals(day.at(LocalTime.of(11,58)),projected.producerCommit());
                var replacement=new V002Journal.ReceiptAudit(new V002Session.Receipt(null,r.runtimeSequence(),r.evidence(),r.original(),projected,r.metadata(),r.category()),audit.status(),audit.detail());
                missing.add(new V002Journal.StoredRecord(record.ordinal(),record.requirement(),null,record.runtimeSequence(),record.occurred(),
                        record.providerSequence(),record.evidence(),record.inputType(),record.input(),record.structuredMaps(),record.schemaVersion(),JournalTypedEvidence.encode(replacement)));
                replaced=true;
            }else missing.add(record);
        }
        assertTrue(replaced);
        assertEquals(LifecycleReplay.Status.INCOMPLETE,DecisionReplay.verify(ReplayPrerequisites.Mode.B1,missing,complete,false).status());
        var b2=LifecycleReplay.verify(stored,complete,false);
        assertEquals(LifecycleReplay.Status.MATCH,b2.status(),b2.toString());
        complete.remove(V002Journal.Requirement.R8);
        assertEquals(LifecycleReplay.Status.MATCH,DecisionReplay.verify(ReplayPrerequisites.Mode.B1,decisionOnly,complete,false).status());
        assertEquals(LifecycleReplay.Status.INCOMPLETE,LifecycleReplay.verify(decisionOnly,complete,false).status());
        initialVwap(initial);
        assertEquals("ENTER_PCS",initial.reason());
    }
}
