package com.tradeevo.strategies.spxv002;

import java.time.LocalDate;
import java.time.LocalTime;
import java.util.ArrayList;
import java.util.EnumMap;
import java.util.List;
import java.util.Map;
import com.tradeevo.pricing.SpreadDirection;
import com.tradeevo.strategies.spxv001.SessionInputs.*;
import org.junit.jupiter.api.Test;
import static com.tradeevo.strategies.spxv002.V002Inputs.*;
import static org.junit.jupiter.api.Assertions.*;

// Restricted frozen example sources. O1 preparation only.
class V002FrozenCompletionOriginalExamplesTest {
    private final CalendarDay day = new CalendarDay(LocalDate.of(2000,1,3),Day.NORMAL);
    @Test void A6() {
        List<BarCheck> bars = new ArrayList<>();
        bars.add(new BarCheck(end(day,1),BarStatus.MISSING,end(day,1).plusSeconds(600),null));
        for (int j=2;j<=12;j++) {
            double close = j==6 ? 5998 : j==12 ? 5995 : 6000;
            double high = j==3 ? 6012 : close+1;
            double low = j==4 ? 5990 : close-1;
            var b = new Delivery(end(day,j),end(day,j).plusSeconds(20),close,high,low,close,true);
            bars.add(new BarCheck(b.end(),BarStatus.VALID,b.available(),b));
        }
        assertEquals(2,com.tradeevo.strategies.spxv001.SessionInputs.openingOrigin(bars.get(0).status(),bars.get(1).status()));
        double actual = PressureEvidence.activity(bars,2,12,6.0);
        assertEquals(22.0/(1.5958*6.0*Math.sqrt(11)),actual,1e-12);
        var z12 = PressureEvidence.displacement(bars,2,12,12,-1,6.0);
        var z6 = PressureEvidence.displacement(bars,2,12,6,-1,6.0);
        assertEquals(2,z12.referenceSlot());
        assertEquals(5.0/(6.0*Math.sqrt(10)),z12.z(),1e-12);
        assertEquals(6,z6.referenceSlot());
        assertEquals(3.0/(6.0*Math.sqrt(6)),z6.z(),1e-12);
        assertEquals(5990.0,PressureEvidence.extreme(bars,2,12,-1,false).price());
        var vix = new Vix(14.02,end(day,12),end(day,12).plusSeconds(10),true);
        var sides = new EnumMap<SpreadDirection,PressureEvidence.SideView>(SpreadDirection.class);
        for (var side:SpreadDirection.values()) {
            var classification = PressureEvidence.classifyDetailed(Variant.EP_F,true,PressureEvidence.Price.NONE,
                    PressureEvidence.Volatility.N,PressureEvidence.Add.NEUTRAL,false);
            sides.put(side,new PressureEvidence.SideView(side,true,PressureEvidence.Price.NONE,
                    new PressureEvidence.VixSummary(PressureEvidence.Volatility.N,null,null,null,null,null),
                    null,classification.state(),classification,null,null,null,null,false,false,List.of()));
        }
        var entry = TradingDecisions.enter(Variant.EP_F,day.date(),2,12,cutoff(day,12),bars,vix,actual,
                sides,null,List.of(),()->fail("No valuation expected"),List.of(),null);
        assertTrue(entry.globalSteps().stream().anyMatch(g -> g.step()==4 && "PASS".equals(g.status())));
    }
}
