package com.tradeevo.strategies.spxv001;

import static com.tradeevo.strategies.spxv001.ExampleFixture.at;

import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

import com.tradeevo.strategies.spxv001.SessionInputs.Vix;

/** Synthetic VIX rows for the frozen VIX-Q1 examples. Availability is label + 90 s unless stated. */
final class VixQ1Fixture {
    private VixQ1Fixture() {}

    /** "10:54=16.00"; "10:54=-" is a missing value; a trailing "x" marks a ledger exclusion. */
    static List<Vix> rows(String... specs) {
        List<Vix> rows = new ArrayList<>();
        for (String spec : specs) {
            boolean excluded = spec.endsWith("x");
            String[] part = (excluded ? spec.substring(0, spec.length() - 1) : spec).split("=");
            Instant label = at(part[0]);
            rows.add(new Vix(part[1].equals("-") ? Double.NaN : Double.parseDouble(part[1]), label,
                    label.plusSeconds(90), !excluded));
        }
        return rows;
    }

    static String statuses(List<Vix> rows) {
        return String.join(",", VixQ1.qualify(rows).stream().map(r -> r.status().name()).toList());
    }

    /** Current VIX at decision label T: window [T - 10 min, T + 1 min], latest. */
    static Double current(List<Vix> qualified, String decision) {
        Instant label = at(decision);
        Vix selected = SessionInputs.vixAt(qualified, label.minusSeconds(600), label.plusSeconds(60),
                label.plusSeconds(60), false, ignored -> {});
        return selected == null ? null : selected.value();
    }
}
