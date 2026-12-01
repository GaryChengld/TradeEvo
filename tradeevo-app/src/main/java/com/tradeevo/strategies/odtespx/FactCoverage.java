package com.tradeevo.strategies.odtespx;

import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Set;

import com.fasterxml.jackson.databind.node.JsonNodeFactory;
import com.fasterxml.jackson.databind.node.ObjectNode;

/**
 * How often each diagnostic fact was available (v3 design §6), over the entry window, over the steps where an entry
 * was possible, and at the actual entries. Diagnostic output only; it never feeds a decision.
 */
final class FactCoverage {

    private static final class Counts {
        int available;
        int total;

        void add(boolean present) {
            total++;
            if (present) {
                available++;
            }
        }

        ObjectNode json() {
            ObjectNode n = JsonNodeFactory.instance.objectNode();
            n.put("available", available);
            n.put("total", total);
            if (total == 0) {
                n.putNull("coverage");
            } else {
                n.put("coverage", (double) available / total);
            }
            return n;
        }
    }

    private static final class PerFact {
        final Counts entryWindow = new Counts();
        final Counts eligibleEntry = new Counts();
        final Counts actualEntry = new Counts();
        int lookbackExact;
        int lookbackExtended;
        int notYetAvailable;
    }

    private final Map<String, PerFact> facts = new LinkedHashMap<>();
    private int trades;
    private int horizonComplete;
    private int breachedTrue;
    private int breachedFalse;
    private int breachedUnknown;
    private int closeOtmAvailable;

    FactCoverage() {
        for (String name : DiagnosticFacts.NAMES) {
            facts.put(name, new PerFact());
        }
    }

    /** Records one entry-window step; {@code eligible} and {@code opened} are as of this step's evaluation. */
    void step(Map<String, Object> stepFacts, Map<String, Long> lookbackMinutes, Set<String> notYetAvailable,
            boolean eligible, boolean opened) {
        for (Map.Entry<String, PerFact> e : facts.entrySet()) {
            String name = e.getKey();
            PerFact f = e.getValue();
            boolean present = stepFacts.get(name) != null;
            f.entryWindow.add(present);
            if (eligible) {
                f.eligibleEntry.add(present);
            }
            if (opened) {
                f.actualEntry.add(present);
            }
            if (DiagnosticFacts.LOOKBACK.contains(name) && present) {
                Long minutes = lookbackMinutes.get(name);
                if (minutes != null) {
                    int nominal = name.contains("15m") ? 15 : 30;
                    if (minutes == nominal) {
                        f.lookbackExact++;
                    } else if (minutes > nominal) {
                        f.lookbackExtended++;
                    }
                }
            }
            if (DiagnosticFacts.SPX_HISTORY.contains(name) && notYetAvailable.contains(name)) {
                f.notYetAvailable++;
            }
        }
    }

    void trade(Trade t) {
        trades++;
        Horizon h = t.horizon();
        if (h == null) {
            breachedUnknown++;
            return;
        }
        if (h.horizonComplete()) {
            horizonComplete++;
        }
        if (h.horizonBreached() == null) {
            breachedUnknown++;
        } else if (h.horizonBreached()) {
            breachedTrue++;
        } else {
            breachedFalse++;
        }
        if (h.closeOtm() != null) {
            closeOtmAvailable++;
        }
    }

    ObjectNode toJson() {
        ObjectNode root = JsonNodeFactory.instance.objectNode();
        ObjectNode factsJson = root.putObject("facts");
        for (Map.Entry<String, PerFact> e : facts.entrySet()) {
            String name = e.getKey();
            PerFact f = e.getValue();
            ObjectNode n = factsJson.putObject(name);
            n.set("entryWindow", f.entryWindow.json());
            n.set("eligibleEntry", f.eligibleEntry.json());
            n.set("actualEntry", f.actualEntry.json());
            if (DiagnosticFacts.LOOKBACK.contains(name)) {
                n.put("lookbackExact", f.lookbackExact);
                n.put("lookbackExtended", f.lookbackExtended);
            }
            if (DiagnosticFacts.SPX_HISTORY.contains(name)) {
                n.put("notYetAvailable", f.notYetAvailable);
            }
        }
        ObjectNode t = root.putObject("trades");
        t.put("total", trades);
        t.put("horizonComplete", horizonComplete);
        ObjectNode b = t.putObject("horizonBreached");
        b.put("true", breachedTrue);
        b.put("false", breachedFalse);
        b.put("unknown", breachedUnknown);
        t.put("closeOtmAvailable", closeOtmAvailable);
        return root;
    }
}
