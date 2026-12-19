package com.tradeevo.strategies.spxv002;

import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalTime;
import java.util.List;

import org.junit.jupiter.api.Test;
import com.tradeevo.strategies.spxv001.SessionInputs;
import com.tradeevo.strategies.spxv001.SessionInputs.BarCheck;
import com.tradeevo.strategies.spxv001.SessionInputs.BarStatus;
import com.tradeevo.strategies.spxv001.SessionInputs.CalendarDay;
import com.tradeevo.strategies.spxv001.SessionInputs.Day;
import com.tradeevo.strategies.spxv001.SessionInputs.Delivery;
import com.tradeevo.strategies.spxv002.ForwardObservations.*;
import com.tradeevo.strategies.spxv002.HistoricalObservations.*;
import com.tradeevo.strategies.spxv002.V002Inputs.*;
import static org.junit.jupiter.api.Assertions.*;
import static com.tradeevo.strategies.spxv002.V002Inputs.*;

class V002Phase1PreparationTest {
    private final CalendarDay day = new CalendarDay(LocalDate.of(2020,2,3),Day.NORMAL);

    private Reading observation(Symbol symbol, String key, String id, int revision, Instant time, Interval interval,
                                Instant available, BigDecimal value, long sequence) {
        return new Reading(day.date(),symbol,symbol.name(),new NativeKey(key.getBytes(java.nio.charset.StandardCharsets.UTF_8)),
                time,interval == null ? Semantics.INSTANT : Semantics.INTERVAL,interval,id,revision,null,
                Origin.AUTOMATED,ClockStatus.SYNCHRONIZED,time,time,available,sequence,true,value,
                value.toPlainString(),Evidence.CONTROLLED);
    }

    private ForwardObservations forward() {
        return new ForwardObservations(day,new Designation("ADD","SPY",day.at(LocalTime.of(9,0)),Evidence.CONTROLLED),
                new V002Journal());
    }

    @Test void fixedAddSnapshotSurvivesLaterRevision() {
        ForwardObservations data = forward();
        Instant time = end(day,1);
        Reading first = observation(Symbol.ADD,"key","id0",0,time,null,time.plusSeconds(1),BigDecimal.TEN,1);
        data.receive(List.of(first),cutoff(day,1));
        Sample original = data.addAt(1,1).samples().getFirst();
        Reading revision = observation(Symbol.ADD,"key","id1",1,time,null,time.plusSeconds(75),BigDecimal.ONE,2);
        data.receive(List.of(revision),cutoff(day,2));
        assertEquals(original,data.addAt(2,1).samples().getFirst());
    }

    @Test void equivalentReadingsRetainDeliveredKeyOrder() {
        ForwardObservations data = forward();
        Instant time = end(day,1);
        Reading second = observation(Symbol.ADD,"z","id-z",0,time,null,time,BigDecimal.ONE,1);
        Reading first = observation(Symbol.ADD,"a","id-a",0,time,null,time,BigDecimal.ONE,2);
        data.receive(List.of(second,first),cutoff(day,1));
        Sample sample = data.addAt(1,1).samples().getFirst();
        assertEquals(List.of(first.identity(),second.identity()), sample.provenance().stream().map(Provenance::identity).toList());
    }

    @Test void invalidSpyRemainsPendingAndCanRecoverAfterTenMinutes() {
        ForwardObservations data = forward();
        Instant finish = end(day,1);
        Interval interval = new Interval(end(day,0),finish);
        Reading invalid = observation(Symbol.SPY,"bar","invalid",0,finish,interval,finish,BigDecimal.ZERO,1);
        data.receive(List.of(invalid),cutoff(day,1));
        assertEquals(SpyState.SPY_PENDING,data.spyAt(1).getFirst().state());
        Reading valid = observation(Symbol.SPY,"bar","valid",1,finish,interval,finish.plusSeconds(700),BigDecimal.TEN,2);
        data.receive(List.of(valid),cutoff(day,4));
        assertEquals(SpyState.SPY_VALID,data.spyAt(4).getFirst().state());
    }

    @Test void historicalAmbiguousRowInvalidatesSessionRepresentation() {
        SpyArchive archive = new SpyArchive("controlled",Representation.MATCHED_ELIGIBLE,true,List.of(
                new SpyRow(1,Match.MATCHED,BigDecimal.TEN,"one"),new SpyRow(2,Match.AMBIGUOUS,BigDecimal.ZERO,"two")));
        assertFalse(archive.eligible());
        assertTrue(HistoricalObservations.spyAt(day,archive,2).isEmpty());
    }

    @Test void h3RetainsOriginalObservationSlot() {
        var row = new AddRow(end(day,1).minusSeconds(60),BigDecimal.ONE,"controlled-key");
        var view = HistoricalObservations.addAt(day,Variant.EP_H3,List.of(row),1,2);
        assertNull(view.samples().getFirst());
        assertEquals(Integer.valueOf(1),view.samples().get(1).sourceSlot());
        assertEquals("controlled-key",view.samples().get(1).archiveIdentity());
    }

    @Test void vwapPendingThenAvailableUsesIntervalVolume() {
        Instant end1 = end(day,1);
        Delivery bar = new Delivery(end1,end1.plusSeconds(1),100,106,99,102,true);
        var bars = List.of(new BarCheck(end1,BarStatus.VALID,bar.available(),bar));
        var pending = List.of(new SpySlot(SpyState.SPY_PENDING,Pending.NO_RECORD,null,null));
        var valid = List.of(new SpySlot(SpyState.SPY_VALID,null,BigDecimal.TEN,end1));
        assertEquals(Vwap.Status.PREFIX_PENDING,Vwap.asOf(bars,pending,true).getFirst().status());
        assertEquals((106.0+99+102)/3,Vwap.asOf(bars,valid,true).getFirst().value(),1e-12);
    }

    @Test void comparatorHasIndependentMissingAddBehavior() {
        assertEquals(PressureEvidence.State.CONFLICTED_DATA,PressureEvidence.classify(Variant.EP_F,true,
                PressureEvidence.Price.NONE,PressureEvidence.Volatility.N,PressureEvidence.Add.MISSING,false));
        assertEquals(PressureEvidence.State.QUIET,PressureEvidence.classify(Variant.E0_F,true,
                PressureEvidence.Price.NONE,PressureEvidence.Volatility.N,null,false));
    }

    @Test void sharedOriginRetainsInvalidOpeningDistinction() {
        assertNull(SessionInputs.openingOrigin(BarStatus.INVALID,BarStatus.VALID));
        assertEquals(Integer.valueOf(2),SessionInputs.openingOrigin(BarStatus.MISSING,BarStatus.VALID));
        assertEquals(Integer.valueOf(1),SessionInputs.openingOrigin(BarStatus.VALID,BarStatus.MISSING));
    }
}
