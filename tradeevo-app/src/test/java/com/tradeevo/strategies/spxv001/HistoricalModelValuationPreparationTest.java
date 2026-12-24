package com.tradeevo.strategies.spxv001;

import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;
import java.util.Set;

import com.tradeevo.pricing.OptionType;
import com.tradeevo.strategies.spxv001.Valuations.*;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

/** Controlled source regression for the shared extraction. No model or test execution in O1. */
class HistoricalModelValuationPreparationTest {
    @Test void pricesOnlyVisibleListedLegsOnceWithUnchangedAvailabilityAndUsability() {
        var series=new Series("fixture",LocalDate.of(2000,1,3));
        Instant asOf=Instant.parse("2000-01-03T17:01:00Z");
        Instant completion=asOf.plusSeconds(1);
        var first=new BigDecimal("100");
        var second=new BigDecimal("105");
        var third=new BigDecimal("110");
        var listings=List.of(new Listing(series,OptionType.PUT,Set.of(first),asOf.minusSeconds(1)),
                new Listing(series,OptionType.PUT,Set.of(first,second),asOf),
                new Listing(series,OptionType.PUT,Set.of(third),completion),
                new Listing(series,OptionType.CALL,Set.of(first),asOf));
        List<Leg> calls=new ArrayList<>();
        var marks=HistoricalModelValuation.priceVisibleLegs(series,listings,asOf,completion,leg -> {
            calls.add(leg);
            return leg.type()==OptionType.CALL?null:leg.strike().equals(second)?new BigDecimal("-0.01"):new BigDecimal("1.23");
        });
        var put=new Leg(series,OptionType.PUT,first);
        var negative=new Leg(series,OptionType.PUT,second);
        var call=new Leg(series,OptionType.CALL,first);
        assertEquals(3,calls.size());
        assertEquals(Set.of(put,negative,call),Set.copyOf(calls));
        assertEquals(new Value(new BigDecimal("1.23"),completion,true),marks.get(put));
        assertEquals(new Value(new BigDecimal("-0.01"),completion,false),marks.get(negative));
        assertEquals(new Value(null,completion,false),marks.get(call));
        assertFalse(marks.containsKey(new Leg(series,OptionType.PUT,third)));
    }
}
