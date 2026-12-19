package com.tradeevo.strategies.spxv002;

import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;
import com.tradeevo.pricing.SpreadDirection;
import com.tradeevo.strategies.spxv001.SessionInputs.*;
import org.junit.jupiter.api.Test;
import static com.tradeevo.strategies.spxv002.V002Inputs.*;
import static org.junit.jupiter.api.Assertions.*;

/** Generic engineering checks; the frozen supplemental fixtures are retained separately. */
class RetracementDiagnosticsPreparationTest {
    private final CalendarDay day = new CalendarDay(LocalDate.of(2000,1,3),Day.NORMAL);

    private BarCheck valid(int slot,double close) {
        var delivery = new Delivery(end(day,slot),end(day,slot).plusSeconds(20),close,close+1,close-1,close,true);
        return new BarCheck(end(day,slot),BarStatus.VALID,delivery.available(),delivery);
    }

    @Test void diagnosticAnchorAndExactOccurrenceAreExplicit() {
        var checks = List.of(valid(1,140),valid(2,102),valid(3,102),valid(4,98));
        var actual = RetracementDiagnostics.at(SpreadDirection.BULL_PUT,2,4,cutoff(day,4),checks,2.0);
        assertEquals(2,actual.entrySlot());
        assertEquals(Integer.valueOf(2),actual.occurrenceSlot());
        assertEquals(Double.valueOf(102),actual.favorableClose());
        assertEquals(Integer.valueOf(2),actual.elapsedSlots());
        double expected = 4.0/(2.0*Math.sqrt(2));
        assertTrue(Math.abs(actual.retracement()-expected) <= 1e-12+1e-12*Math.abs(expected));
    }

    @Test void diagnosticValueRetainsPriorAsOfReference() {
        var checks = new ArrayList<>(List.of(valid(1,100),new BarCheck(end(day,2),BarStatus.PENDING,null,null)));
        var prior = RetracementDiagnostics.at(SpreadDirection.BEAR_CALL,1,2,cutoff(day,2),checks,2.0);
        checks.set(1,valid(2,96));
        checks.add(valid(3,99));
        var later = RetracementDiagnostics.at(SpreadDirection.BEAR_CALL,1,3,cutoff(day,3),checks,2.0);
        assertEquals(RetracementDiagnostics.Reason.CURRENT_CLOSE_NOT_VALID,prior.reason());
        assertEquals(Integer.valueOf(1),prior.occurrenceSlot());
        assertNull(prior.retracement());
        assertEquals(Integer.valueOf(2),later.occurrenceSlot());
        assertEquals(RetracementDiagnostics.Status.DEFINED,later.status());
    }

    @Test void laterVisibleBarCannotEnterAnEarlierDiagnostic() {
        var delivered = new Delivery(end(day,2),cutoff(day,2).plusSeconds(1),110,111,109,110,true);
        var checks = List.of(valid(1,100),new BarCheck(end(day,2),BarStatus.VALID,delivered.available(),delivered),valid(3,105));
        var earlier = RetracementDiagnostics.at(SpreadDirection.BULL_PUT,1,2,cutoff(day,2),checks,2.0);
        assertEquals(RetracementDiagnostics.Reason.CURRENT_CLOSE_NOT_VALID,earlier.reason());
        assertEquals(Integer.valueOf(1),earlier.occurrenceSlot());
        var later = RetracementDiagnostics.at(SpreadDirection.BULL_PUT,1,3,cutoff(day,3),checks,2.0);
        assertEquals(Integer.valueOf(2),later.occurrenceSlot());
        assertEquals(Integer.valueOf(1),earlier.occurrenceSlot());
    }
}
