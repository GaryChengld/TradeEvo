package com.tradeevo.strategies.odtespx;

import java.util.LinkedHashMap;
import java.util.Map;

/**
 * The run's execution totals: trade count, realized P&L and data-quality counts. Days are added one at a time, so
 * nothing of a processed day is kept. Performance analysis is not done here.
 */
final class RunTotals {

    private int trades;
    private int unresolved;
    private double netPnl;
    private int dataErrors;
    private int belowMinCredit;
    private long insufficient;
    private long earlierVix;
    private long holdEarlierVix;
    private long holdInsufficient;

    void add(DayResult day) {
        if (day.dataError() != null) {
            dataErrors++;
        }
        for (Trade t : day.trades()) {
            trades++;
            if (t.resolved()) {
                netPnl += t.netPnl();
            } else {
                unresolved++;
            }
            belowMinCredit += t.belowMinCredit() ? 1 : 0;
        }
        for (Decision d : day.trace()) {
            boolean holding = Decision.HOLD.equals(d.decision()) || Decision.CLOSE.equals(d.decision());
            Object vix = d.quality() == null ? null : d.quality().get("vix");
            if (vix instanceof Map<?, ?> m && m.containsKey("rejected")) {
                earlierVix++;
                holdEarlierVix += holding ? 1 : 0;
            }
            boolean missingData = d.reason() != null && d.reason().startsWith("DATA_INSUFFICIENT");
            insufficient += missingData ? 1 : 0;
            holdInsufficient += missingData && Decision.HOLD.equals(d.decision()) ? 1 : 0;
        }
    }

    Map<String, Number> metrics() {
        Map<String, Number> m = new LinkedHashMap<>();
        m.put("trades", trades);
        m.put("netPnlTotal", netPnl);
        m.put("unresolved", unresolved);
        m.put("daysWithDataErrors", dataErrors);
        m.put("entriesBelowMinCredit", belowMinCredit);
        m.put("stepsDataInsufficient", insufficient);
        m.put("stepsUsingEarlierVix", earlierVix);
        m.put("holdStepsUsingEarlierVix", holdEarlierVix);
        m.put("holdStepsDataInsufficient", holdInsufficient);
        return m;
    }
}
