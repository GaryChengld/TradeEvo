package com.tradeevo.strategies.spxv002;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.LocalTime;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import com.tradeevo.strategies.spxv001.Execution;
import com.tradeevo.strategies.spxv001.SessionInputs.*;
import com.tradeevo.strategies.spxv002.HistoricalObservations.*;
import com.tradeevo.strategies.spxv002.ForwardObservations.*;
import org.junit.jupiter.api.Test;
import static com.tradeevo.strategies.spxv002.V002Inputs.*;
import static com.tradeevo.strategies.spxv002.PressureEvidence.*;
import static org.junit.jupiter.api.Assertions.*;

// Restricted frozen acceptance fixtures. Preparation only, never public.
class V002FrozenRemainingExamplesTest {
    private final CalendarDay day = new CalendarDay(LocalDate.of(2000,1,3),Day.NORMAL);

    private List<BarCheck> bars(int slots,double at24,double at30) {
        List<BarCheck> result=new ArrayList<>();
        for (int j=1;j<=slots;j++) {
            double c=j==24?at24:j==30?at30:6000;
            var b=new Delivery(end(day,j),end(day,j).plusSeconds(30),c,c+1,c-1,c,true);
            result.add(new BarCheck(b.end(),BarStatus.VALID,b.available(),b));
        }
        return result;
    }

    @Test void M12() {
        double ruler=6000*0.1402/Math.sqrt(19656);
        var ref=day.at(LocalTime.of(11,30));
        var now=day.at(LocalTime.NOON);
        var vix=List.of(new Vix(14.02,ref,ref.plusSeconds(20),true),new Vix(14.74,now,now.plusSeconds(20),true));
        var wide=bars(30,5996,6000);
        var narrow=bars(30,5996.40,6000);
        var wideCcs=volatility(day,vix,wide,30,1,ruler,displacement(wide,1,30,6,1,ruler));
        assertTrue(wideCcs.deltaV()>=0.05);
        assertEquals(4.0,wideCcs.deltaS());
        assertEquals(Volatility.Y,wideCcs.state());
        assertEquals(Volatility.N,volatility(day,vix,narrow,30,1,ruler,displacement(narrow,1,30,6,1,ruler)).state());
        assertEquals(Volatility.Y,volatility(day,vix,narrow,30,-1,ruler,displacement(narrow,1,30,6,-1,ruler)).state());
    }

    @Test void HX7() {
        List<AddRow> rows=new ArrayList<>();
        for (int j=1;j<=28;j++) rows.add(new AddRow(end(day,j).minusSeconds(60),BigDecimal.valueOf(-650),"row-"+j));
        rows.add(new AddRow(day.at(LocalTime.of(11,59)),BigDecimal.valueOf(-700),"current"));
        var h3=HistoricalObservations.addAt(day,Variant.EP_H3,rows,1,30);
        assertNull(h3.samples().getFirst());
        assertNull(h3.samples().get(29));
        var summary=addSummary(bars(30,6000,5990),h3,1,30,-1);
        assertEquals(List.of(30),summary.priceNew());
        assertEquals(Add.UNMATCHED,summary.outcome());
    }

    @Test void HX11() {
        for (String subcase:List.of("genuine","synthetic","conflict")) {
            List<SpyRow> rows=new ArrayList<>();
            for (int j=1;j<=78;j++) if (j!=20) rows.add(new SpyRow(j,Match.MATCHED,BigDecimal.valueOf(400000),"slot-"+j));
            if (subcase.equals("genuine")) rows.add(new SpyRow(20,Match.MATCHED,BigDecimal.ZERO,"zero"));
            else if (subcase.equals("synthetic")) rows.add(new SpyRow(20,Match.UNMATCHED,BigDecimal.ZERO,"unmatched"));
            else {
                rows.add(new SpyRow(20,Match.MATCHED,BigDecimal.valueOf(400000),"first"));
                rows.add(new SpyRow(20,Match.MATCHED,BigDecimal.valueOf(410000),"second"));
            }
            var archive=new SpyArchive("fixture",Representation.MATCHED_ELIGIBLE,true,rows);
            var all=bars(78,6000,6000);
            boolean conflict=subcase.equals("conflict");
            for (int n=1;n<=76;n++) {
                var evaluation=HistoricalObservations.evaluateSpy(day,archive,n);
                var vwap=Vwap.asOf(all.subList(0,n),evaluation.slots(),true);
                for (int j=1;j<=n;j++) {
                    var value=vwap.get(j-1);
                    if (j<20) {
                        assertEquals(Vwap.Status.AVAILABLE,value.status());
                        assertEquals(6000.0,value.value(),1e-10);
                    } else {
                        assertEquals(conflict?Vwap.Status.PREFIX_TERMINAL:Vwap.Status.PREFIX_PENDING,value.status());
                        assertNull(value.value());
                    }
                }
                if (n>=20) {
                    var assignment=evaluation.assignments().get(19);
                    assertEquals(conflict?SpyState.SPY_CONFLICT:SpyState.SPY_PENDING,assignment.actual().state());
                    assertEquals(conflict?null:subcase.equals("genuine")?Pending.ONLY_INVALID:Pending.NO_RECORD,assignment.actual().pending());
                    assertEquals(conflict?"SAME_AVAILABILITY_CONFLICT":subcase.equals("genuine")?"ZERO_VOLUME":"NO_RECORD",assignment.candidates().getFirst().disposition());
                    if (conflict) assertEquals(end(day,20).plusSeconds(30),assignment.actual().decisiveAt());
                }
            }
            var journal=new V002Journal();
            var identity=new V002Journal.Identity("V002","r5",V002Session.SOURCE_COMMIT,"fixture","fixture",Map.of(),Variant.EP_H1,V002Journal.effectiveParameters());
            var port=new Execution() {
                @Override public void submit(Order order) { fail("No ruler or listing in this fixture"); }
                @Override public void cancel(Order order,java.time.Instant requested) { fail("No order"); }
            };
            var session=new V002Session(new SessionContext(day,LocalTime.of(16,0),null,"fixture"),identity,Evidence.CONTROLLED,
                    null,List.of(),archive,port,journal);
            List<V002Session.Receipt> receipts=new ArrayList<>();
            for (var b:all) receipts.add(new V002Session.Receipt(b.firstDelivery().available(),receipts.size()+1L,Evidence.MODELED,b.firstDelivery(),b.firstDelivery()));
            session.advanceTo(day.at(LocalTime.of(16,10)),receipts);
            var unresolved=journal.records().stream().map(V002Journal.Record::input).filter(V002Session.UnresolvedSpy.class::isInstance)
                    .map(V002Session.UnresolvedSpy.class::cast).findFirst().orElseThrow();
            assertEquals(conflict?List.of():List.of(20),unresolved.slots());
        }
    }
}
