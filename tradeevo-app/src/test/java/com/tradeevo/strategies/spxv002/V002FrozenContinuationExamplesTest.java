package com.tradeevo.strategies.spxv002;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.LocalTime;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import com.tradeevo.pricing.SpreadDirection;
import com.tradeevo.strategies.spxv001.SessionInputs.*;
import com.tradeevo.strategies.spxv002.HistoricalObservations.AddRow;
import org.junit.jupiter.api.Test;
import static com.tradeevo.strategies.spxv002.V002Inputs.*;
import static com.tradeevo.strategies.spxv002.V002Inputs.Variant.*;
import static com.tradeevo.strategies.spxv002.PressureEvidence.*;
import static org.junit.jupiter.api.Assertions.*;

// Private frozen examples; do not publish or execute without the relevant authorization.
class V002FrozenContinuationExamplesTest {
    private final CalendarDay day = new CalendarDay(LocalDate.of(2000,1,3),Day.NORMAL);

    private List<BarCheck> bars(double referenceClose) {
        List<BarCheck> list = new ArrayList<>();
        for (int j=1; j<=30; j++) {
            double c = j==24 ? referenceClose : 6000.0;
            var delivery = new Delivery(end(day,j),end(day,j).plusSeconds(20),c,c+1,c-1,c,true);
            list.add(new BarCheck(end(day,j),BarStatus.VALID,delivery.available(),delivery));
        }
        return List.copyOf(list);
    }

    private Vix vix(String time,double value) {
        var label = day.at(LocalTime.parse(time));
        return new Vix(value,label,label.plusSeconds(20),true);
    }

    private VixSummary volatility(List<Vix> input,List<BarCheck> bars,int side) {
        return PressureEvidence.volatility(day,input,bars,30,side,6.0,
                displacement(bars,1,30,6,side,6.0));
    }

    @Test void F1() {
        var points = List.of(vix("11:30",14.02),vix("12:00",14.74));
        var b = bars(6002.0);
        var pcs = volatility(points,b,-1);
        assertEquals(0.050080,pcs.deltaV(),0.000001);
        assertEquals(-2.0,pcs.deltaS());
        assertEquals(Volatility.Y,pcs.state());
        assertEquals(State.BUILDING_OBSERVED,classify(EP_F,true,Price.NONE,pcs.state(),Add.NEUTRAL,false));
        assertEquals(Volatility.N,volatility(points,b,1).state());
    }

    @Test void F2() {
        var points = List.of(vix("11:30",14.02),vix("12:00",14.72));
        var b = bars(6002.0);
        assertEquals(0.048722,volatility(points,b,-1).deltaV(),0.000001);
        assertEquals(Volatility.N,volatility(points,b,-1).state());
        assertEquals(Volatility.N,volatility(points,b,1).state());
    }

    @Test void F3() {
        var points = List.of(vix("11:30",14.02),vix("12:00",14.74));
        var b = bars(5996.0);
        assertEquals(4.0,volatility(points,b,-1).deltaS());
        assertEquals(Volatility.Y,volatility(points,b,-1).state());
        assertEquals(Volatility.Y,volatility(points,b,1).state());
    }

    @Test void F4() {
        var actual = volatility(List.of(vix("11:18",14.00),vix("12:00",14.74)),bars(6002),-1);
        assertEquals(14.00,actual.reference().value());
        assertEquals(day.at(LocalTime.of(11,25)),actual.referenceTime());
    }

    @Test void F5() {
        var actual = volatility(List.of(vix("12:00",14.74)),bars(6002),-1);
        assertNull(actual.reference());
        assertEquals(Volatility.U,actual.state());
        var state = classifyDetailed(EP_F,true,Price.NONE,actual.state(),Add.NEUTRAL,false);
        assertEquals(State.CONFLICTED_DATA,state.state());
        assertTrue(state.reasons().contains("VIX_UNDETERMINED"));
        assertEquals(State.BUILDING_OBSERVED,classify(EP_F,true,Price.P,actual.state(),Add.NEUTRAL,false));
    }

    @Test void F6() {
        var result = TradingDecisions.enter(EP_F,day.date(),1,30,cutoff(day,30),bars(6002),
                null,0.70,Map.of(),Map.of(),List.of(),() -> fail("G3 prevents valuation"),List.of(),null);
        assertEquals("WAIT_VIX_STALE",result.reason());
    }

    private List<AddRow> baseline() {
        List<AddRow> rows = new ArrayList<>();
        for (int j=1; j<=28; j++) {
            var t=end(day,j).minusSeconds(60);
            rows.add(new AddRow(t,BigDecimal.valueOf(j==12 ? -850 : -800+j),"baseline-"+j));
        }
        return rows;
    }

    private void row(List<AddRow> rows,String label,Integer value) {
        rows.add(new AddRow(day.at(LocalTime.parse(label)),value==null?null:BigDecimal.valueOf(value),label));
    }

    private Sample sample(Variant variant,List<AddRow> rows,int j) {
        return HistoricalObservations.addAt(day,variant,rows,1,j).samples().get(j-1);
    }

    @Test void HX1() {
        var rows=baseline();
        row(rows,"11:59",-700);
        row(rows,"12:00",-900);
        assertEquals("11:59",sample(EP_H1,rows,30).archiveIdentity());
        assertEquals(new BigDecimal("-700"),sample(EP_H1,rows,30).value());
        var later=HistoricalObservations.addAt(day,EP_H1,rows,1,31);
        assertTrue(later.present());
        assertEquals("11:59",later.samples().get(29).archiveIdentity());
    }

    private List<AddRow> hx2() {
        var rows=baseline();
        row(rows,"11:55",-650);
        row(rows,"11:56",-650);
        row(rows,"11:57",-680);
        row(rows,"11:58",-680);
        row(rows,"11:59",-680);
        return rows;
    }

    @Test void HX2() {
        var rows=hx2();
        assertEquals("11:57",sample(EP_H2,rows,30).archiveIdentity());
        assertEquals(new BigDecimal("-680"),sample(EP_H2,rows,30).value());
        assertEquals("11:59",sample(EP_H1,rows,30).archiveIdentity());
        assertEquals(new BigDecimal("-680"),sample(EP_H1,rows,30).value());
    }

    @Test void HX3() {
        var rows=hx2();
        row(rows,"12:01",-690);
        row(rows,"12:02",-680);
        var later=HistoricalObservations.addAt(day,EP_H2,rows,1,31);
        assertEquals("11:57",later.samples().get(29).archiveIdentity());
        assertEquals("12:02",later.samples().get(30).archiveIdentity());
    }

    @Test void HX4() {
        var rows=baseline();
        row(rows,"11:57",-680);
        row(rows,"11:58",null);
        row(rows,"11:59",-680);
        assertEquals("11:57",sample(EP_H2,rows,30).archiveIdentity());
        assertEquals("11:59",sample(EP_H1,rows,30).archiveIdentity());
    }

    private List<ForwardObservations.SpySlot> proxyVolumes() {
        return List.of(new ForwardObservations.SpySlot(ForwardObservations.SpyState.SPY_VALID,null,
                        new BigDecimal("1000000"),end(day,1).plusSeconds(30)),
                new ForwardObservations.SpySlot(ForwardObservations.SpyState.SPY_VALID,null,
                        new BigDecimal("500000"),end(day,2).plusSeconds(30)),
                new ForwardObservations.SpySlot(ForwardObservations.SpyState.SPY_VALID,null,
                        new BigDecimal("500000"),end(day,3).plusSeconds(30)));
    }

    private List<BarCheck> proxyBars(int secondVolume) throws Exception {
        var mapper=new com.fasterxml.jackson.databind.ObjectMapper();
        var payload=mapper.readTree("""
                {"market_data":{"spx":{"candles_5m":[
                 {"t":"09:30","o":6000,"h":6003,"l":5996,"c":6000,"v":1},
                 {"t":"09:35","o":6002,"h":6004,"l":5998,"c":6002,"v":%d},
                 {"t":"09:40","o":5999.58,"h":6002,"l":5995,"c":5999.58,"v":1}
                ]},"other_indexes_history":[]}}
                """.formatted(secondVolume));
        var history=HistoricalObservations.project(payload,day,new V002Journal(),Evidence.CONTROLLED).history();
        var grid=new Bars(day,Timing.R4.barGrace());
        grid.advance(LocalTime.of(9,45),cutoff(day,3),history.bars());
        return grid.checks();
    }

    @Test void D11() throws Exception {
        var b=proxyBars(1);
        var values=Vwap.asOf(b,proxyVolumes(),true);
        assertEquals(17999.0/3,values.get(0).value(),1e-9);
        assertEquals(54002.0/9,values.get(1).value(),1e-9);
        assertEquals(71998.58/12,values.get(2).value(),1e-9);
        assertTrue(close(b,1)>values.get(0).value());
        assertTrue(close(b,2)>values.get(1).value());
        assertTrue(close(b,3)<values.get(2).value());
    }

    @Test void D13() throws Exception {
        var values=Vwap.asOf(proxyBars(0),proxyVolumes(),true);
        assertEquals(54002.0/9,values.get(1).value(),1e-9);
        assertEquals(71998.58/12,values.get(2).value(),1e-9);
        assertEquals(Vwap.asOf(proxyBars(1),proxyVolumes(),true),values);
    }
}
