package com.tradeevo.strategies.spxv001;

import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalTime;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.function.Function;

import com.tradeevo.strategies.spxv001.SessionInputs.*;
import com.tradeevo.strategies.spxv001.Valuations.*;

/** Strategy-independent historical leg marks using the existing V001 pricing convention. */
public final class HistoricalModelValuation {
    public record Generation(Instant nominal,Instant available,BarCheck bar,Vix vix,Snapshot snapshot,String disposition) {}

    private HistoricalModelValuation() {}

    static Map<Leg,Value> priceVisibleLegs(Series series,List<Listing> listings,Instant asOf,Instant available,
                                           Function<Leg,BigDecimal> model) {
        Map<Leg,Value> marks=new HashMap<>();
        for (Listing listing:listings) if (!listing.available().isAfter(asOf)) {
            for (BigDecimal strike:listing.strikes()) {
                var leg=new Leg(series,listing.type(),strike);
                marks.computeIfAbsent(leg,key -> {
                    BigDecimal value=model.apply(key);
                    return new Value(value,available,value!=null && value.signum()>=0);
                });
            }
        }
        return marks;
    }

    /** Generate snapshots only on the supplied listing universe and causal market input. No listing or
     * settlement assumptions are introduced here. Execution requires separate historical authority. */
    public static List<Generation> generate(CalendarDay day,Series series,HistoricalRunConfig config,
                                             V001Session.History history,List<Listing> listings) {
        if (listings.stream().anyMatch(l -> !l.series().equals(series)))
            throw new IllegalArgumentException("Listing series differs from the supplied historical series");
        var model=config.model().pricer();
        var bars=new Bars(day,Timing.R4.barGrace());
        List<Generation> result=new ArrayList<>();
        if (day.day()!=Day.NORMAL) return List.of();
        for (LocalTime time=SessionInputs.OPEN.plusMinutes(5);time.isBefore(SessionInputs.CLOSE);time=time.plusMinutes(5)) {
            Instant nominal=day.at(time);
            Instant asOf=nominal.plus(Timing.R4.evaluationDelay());
            Instant available=asOf.plus(config.snapshotLatency());
            bars.advance(time,asOf,history.bars());
            BarCheck last=bars.checks().getLast();
            Vix vix=SessionInputs.vixAt(history.vix(),nominal.minusSeconds(600),asOf,asOf,false);
            if (last.status()!=BarStatus.VALID || vix==null) {
                result.add(new Generation(nominal,available,last,vix,null,"NO_MODEL_SNAPSHOT"));
                continue;
            }
            double spot=last.firstDelivery().close();
            LocalTime markTime=time;
            Map<Leg,Value> marks=priceVisibleLegs(series,listings,asOf,available,leg -> BigDecimal.valueOf(
                    model.price(spot,leg.strike().doubleValue(),vix.value(),markTime,leg.type())));
            Snapshot snapshot=marks.isEmpty()?null:new Snapshot(nominal,available,Source.MODEL,Map.of(),marks,"MODEL:"+nominal);
            result.add(new Generation(nominal,available,last,vix,snapshot,
                    marks.values().stream().noneMatch(Value::usable)?"NO_USABLE_MODEL_MARK":"MODEL_SNAPSHOT"));
        }
        return List.copyOf(result);
    }
}
