package com.tradeevo.strategies.spxv002;

import java.time.Instant;
import java.time.LocalTime;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import com.tradeevo.strategies.spxv001.HistoricalRunConfig;
import com.tradeevo.strategies.spxv001.SessionInputs;
import com.tradeevo.strategies.spxv001.SessionInputs.CalendarDay;
import com.tradeevo.strategies.spxv001.V001Session;
import com.tradeevo.strategies.spxv001.Valuations;
import com.tradeevo.strategies.spxv001.Valuations.Leg;
import com.tradeevo.strategies.spxv001.Valuations.Pair;
import com.tradeevo.strategies.spxv001.Valuations.Source;

import static com.tradeevo.strategies.spxv002.V002Inputs.*;

/** EXP-V002-A input inspection from a recorded entry to the close. No rule, order or session is run. */
public final class LifecycleCoverage {
    private LifecycleCoverage() {}

    /** One row per check after the entry decision through slot 76, listing only what is unavailable. */
    public static List<Map<String,Object>> gaps(CalendarDay day, V001Session.History history, Pair pair,
                                                LocalTime entryDecision, HistoricalRunConfig config) {
        var bars = new SessionInputs.Bars(day,SessionInputs.Timing.R4.barGrace());
        List<Map<String,Object>> result = new ArrayList<>();
        for (int slot = 1; slot <= 76; slot++) {
            Instant cutoff = cutoff(day,slot);
            bars.advance(end(slot),cutoff,history.bars());
            if (!end(slot).isAfter(entryDecision)) continue;
            List<String> missing = new ArrayList<>();
            var status = bars.checks().get(slot - 1).status();
            if (status != SessionInputs.BarStatus.VALID) missing.add("BAR_" + status);
            var vix = PressureEvidence.vixWindow(history.vix(),"CURRENT",end(day,slot).minusSeconds(600),
                    cutoff,cutoff,false,new ArrayList<>(),new ArrayList<>());
            if (vix == null) missing.add("VIX_UNDETERMINED");
            var snapshot = Valuations.snapshotAt(history.snapshots(),end(day,slot),cutoff,
                    SessionInputs.Timing.R4.valuationAge(),Source.MODEL).snapshot();
            if (snapshot == null || snapshot.mark(pair) == null) missing.add("DECISION_MARK_UNAVAILABLE");
            // An order submitted at this check first matches one delay later.
            Instant match = cutoff.plus(config.firstMatchDelay());
            if (match.isBefore(day.at(LocalTime.of(16,0))) && !executable(history,pair,match,config))
                missing.add("EXECUTION_MARK_UNAVAILABLE");
            if (!missing.isEmpty()) {
                Map<String,Object> row = new LinkedHashMap<>();
                row.put("date",day.date().toString());
                row.put("slot",slot);
                row.put("nominal",end(slot).toString());
                row.put("missing",missing);
                result.add(row);
            }
        }
        return result;
    }

    private static boolean executable(V001Session.History history, Pair pair, Instant at, HistoricalRunConfig config) {
        var latest = Valuations.snapshotAt(history.snapshots(),at,at,config.executionMarkAge(),Source.MODEL).snapshot();
        if (latest == null || latest.mark(pair) == null) return false;
        for (var strike : List.of(pair.shortStrike(),pair.longStrike())) {
            var value = latest.legValues().get(new Leg(pair.series(),pair.side().optionType(),strike));
            if (value == null || !value.usable() || value.points() == null) return false;
        }
        return true;
    }
}
