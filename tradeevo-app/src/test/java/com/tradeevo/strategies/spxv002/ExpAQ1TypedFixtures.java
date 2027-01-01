package com.tradeevo.strategies.spxv002;

import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalTime;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.tradeevo.pricing.OptionType;
import com.tradeevo.pricing.SpreadDirection;
import com.tradeevo.strategies.spxv001.EntryEvaluation.ListingAssessment;
import com.tradeevo.strategies.spxv001.EntryEvaluation.ListingTrace;
import com.tradeevo.strategies.spxv001.V001Session;
import com.tradeevo.strategies.spxv001.Valuations.Listing;
import com.tradeevo.strategies.spxv001.Valuations.Pair;
import com.tradeevo.strategies.spxv001.Valuations.Series;

/** Entry-selection evidence built from the production records and written as the journal and rows write it. */
public final class ExpAQ1TypedFixtures {
    private static final ObjectMapper JSON = FixedEntry.mapper()
            .disable(com.fasterxml.jackson.databind.SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);
    private static final LocalDate DATE = LocalDate.of(2000, 1, 3);
    private static final Instant AT = Instant.parse("2000-01-03T15:30:00Z");

    private ExpAQ1TypedFixtures() {}

    private static Listing listing(String... strikes) {
        var set = new LinkedHashSet<BigDecimal>();
        for (var strike : strikes) set.add(new BigDecimal(strike));
        return new Listing(new Series("SPXW:2000-01-03:PM", DATE), OptionType.PUT, set, AT);
    }

    /** A selection with one passing side, whose trace holds two listings of the same strikes. */
    public static TradingDecisions.Entry entry() {
        var pair = new Pair(new Series("SPXW:2000-01-03:PM", DATE), SpreadDirection.BULL_PUT, new BigDecimal("5990"),
                new BigDecimal("5985"));
        var reference = new TradingDecisions.EntryReference(pair, 6000.25, 15.5, 2.5,
                new TradingDecisions.Line(5990.5, TradingDecisions.LineType.VWAP), 1.25, PressureEvidence.State.QUIET,
                "v");
        var trace = new TradingDecisions.ContractTrace(new ListingTrace(listing("5985", "5990"), "SELECTED",
                List.of(new ListingAssessment(listing("5985", "5990"), "SELECTED"))), List.of(), List.of(), 12.5, 1.5,
                0.5);
        var side = new TradingDecisions.SideEntry(SpreadDirection.BULL_PUT, 8, "PASS", List.of(), pair, 2.5, reference,
                List.of(), trace);
        return new TradingDecisions.Entry("ENTER_PCS", List.of(side), reference, "v",
                List.of(new TradingDecisions.StepEvaluation(2, "PASS", null)),
                List.of(new TradingDecisions.StepEvaluation(9, "PASS", "ONLY_ELIGIBLE_SIDE")), "ONLY_ELIGIBLE_SIDE");
    }

    public static V002Session.DecisionSnapshot snapshot(String nominal, TradingDecisions.Entry entry) {
        return snapshot(nominal, entry, null);
    }

    public static V002Session.DecisionSnapshot snapshot(String nominal, TradingDecisions.Entry entry,
            TradingDecisions.ExitCheck exit) {
        var stored = entry == null ? entry().selected() : entry.selected();
        return new V002Session.DecisionSnapshot(LocalTime.parse(nominal), AT, null, null, null, null, List.of(), null,
                null, List.of(), List.of(), List.of(), null, Map.of(), entry, exit, stored,
                entry == null ? "ENTER_PCS" : entry.reason(), V001Session.State.SEEK, null, null);
    }

    /** A snapshot of a selection that found no valuation, or the replay's written null for it. */
    public static V002Session.DecisionSnapshot waiting(String nominal, boolean block) {
        var side = new TradingDecisions.SideEntry(SpreadDirection.BULL_PUT, 8, "WAIT_NO_VALUATION", List.of(), null,
                null, null, List.of(), null);
        var entry = new TradingDecisions.Entry("WAIT_NO_VALUATION", List.of(side), null, null, List.of(), List.of(),
                null);
        return new V002Session.DecisionSnapshot(LocalTime.parse(nominal), AT, null, null, null, null, List.of(), null,
                null, List.of(), List.of(), List.of(), null, Map.of(), block ? entry : null, null, null,
                "WAIT_NO_VALUATION", V001Session.State.SEEK, null, null);
    }

    public static TradingDecisions.ExitCheck held() {
        return new TradingDecisions.ExitCheck(null, List.of(), null, true, false, false, null, null, null, null, null,
                0, null, List.of(), null, null);
    }

    public static V002Session.DecisionIdentity identity(V002Session.DecisionSnapshot snapshot) {
        return new V002Session.DecisionIdentity(new V002Session.DecisionId(DATE, snapshot.nominal(), snapshot.cutoff()),
                snapshot);
    }

    /** The three stored parts of a journal record that repeat its input. */
    public static ObjectNode stored(Object input) {
        var typed = JournalTypedEvidence.encode(input);
        var out = JSON.createObjectNode();
        out.put("inputType", input.getClass().getName());
        out.set("input", JournalTypedEvidence.display(typed));
        out.set("typedEvidence", JSON.valueToTree(typed));
        return out;
    }

    /** The entry block as a decision row writes it. */
    public static ObjectNode rowBlock() {
        return JSON.valueToTree(entry());
    }
}
