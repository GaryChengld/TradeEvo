package com.tradeevo.strategies.spxv002;

import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalTime;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;

import com.fasterxml.jackson.databind.JsonNode;
import com.tradeevo.market.RadarsHistory;
import com.tradeevo.market.StartLabeledBarGrid;
import com.tradeevo.strategies.spxv001.RadarsV001Adapter;
import com.tradeevo.strategies.spxv001.SessionInputs.CalendarDay;
import com.tradeevo.strategies.spxv001.V001Session;
import com.tradeevo.strategies.spxv002.ForwardObservations.*;

import static com.tradeevo.strategies.spxv002.V002Inputs.*;

/** Modeled historical inputs from existing RADARS schema, without archive access. */
public final class HistoricalObservations {
    public enum Representation { RAW_ELIGIBLE, MATCHED_ELIGIBLE, INELIGIBLE }
    public enum Match { RAW, MATCHED, UNMATCHED, ABSENT, AMBIGUOUS }
    public record AddRow(Instant label, BigDecimal value, String archiveIdentity) {}
    public record SpyRow(int slot, Match match, BigDecimal volume, String archiveIdentity) {}
    public record SpyArchive(String identity, Representation representation, boolean sessionQualified,
                             List<SpyRow> rows) {
        public SpyArchive { rows = List.copyOf(rows); }
        public boolean eligible() {
            return identity != null && representation != null && representation != Representation.INELIGIBLE
                    && sessionQualified && rows.stream().noneMatch(r -> r.match() == null || r.match() == Match.AMBIGUOUS
                    || r.slot() < 1 || r.slot() > 78
                    || (representation == Representation.RAW_ELIGIBLE && r.match() == Match.MATCHED)
                    || (representation == Representation.MATCHED_ELIGIBLE && r.match() == Match.RAW));
        }
    }
    public record Projection(V001Session.History history, List<AddRow> addRows) {
        public Projection { addRows = List.copyOf(addRows); }
    }

    private HistoricalObservations() {}

    /** Caller supplies JSON, not a file or an archive path. */
    public static Projection project(JsonNode payload, CalendarDay day, V002Journal journal, Evidence evidence) {
        if (evidence == Evidence.OBSERVED) throw new IllegalArgumentException("Archive projection has modeled availability");
        journal.append(V002Journal.Requirement.R1,null,null,null,null,evidence,payload.deepCopy());
        RadarsHistory raw = RadarsHistory.read(payload);
        var grid = StartLabeledBarGrid.project(raw.candles(),
                day.at(com.tradeevo.strategies.spxv001.SessionInputs.OPEN).atZone(com.tradeevo.strategies.spxv001.SessionInputs.EXCHANGE),
                com.tradeevo.strategies.spxv001.SessionInputs.CLOSE);
        var candleEvidence = grid.bars().stream().map(b -> new RadarsV001Adapter.CandleEvidence(
                b.candle().label(), b.end(), b.end().plusSeconds(30), true)).toList();
        var vixEvidence = raw.indexPoints().stream().map(p -> {
            Instant label = day.at(p.label());
            return new RadarsV001Adapter.VixEvidence(p.label(), label, label.plusSeconds(90), true);
        }).toList();
        var regular = new RadarsHistory(grid.bars().stream().map(StartLabeledBarGrid.Bar::candle).toList(), raw.indexPoints());
        var history = new RadarsV001Adapter().adapt(day, regular, candleEvidence, vixEvidence,
                List.of(), List.of(), List.of());
        var rows = payload.path("market_data").path("other_indexes_history");
        List<AddRow> add = new ArrayList<>();
        for (int i = 0; i < raw.indexPoints().size(); i++) {
            var label = day.at(raw.indexPoints().get(i).label());
            var value = rows.get(i).path("add");
            if (value.isNumber()) add.add(new AddRow(label, value.decimalValue(), day.date() + "/" + label));
        }
        return new Projection(history, add);
    }

    public static AddView addAt(CalendarDay day, Variant variant, List<AddRow> input, int origin, int slot) {
        if (variant.forward() || !variant.participation())
            throw new IllegalArgumentException("Expected a participating historical variant");
        List<AddRow> rows = input.stream().filter(r -> r.value() != null
                && r.label().isAfter(end(day, origin - 1)) && !r.label().isAfter(end(day, 78)))
                .sorted(Comparator.comparing(AddRow::label)).toList();
        boolean present = rows.stream().anyMatch(r -> !r.label().isBefore(end(day, slot).minusSeconds(600))
                && !r.label().plusSeconds(90).isAfter(cutoff(day, slot)));
        List<Sample> samples = new ArrayList<>();
        for (int target = 1; target <= slot; target++) {
            int source = variant == Variant.EP_H3 ? target - 1 : target;
            AddRow selected = null;
            AddRow previous = null;
            if (source >= origin) {
                for (AddRow row : rows) {
                    boolean repeat = previous != null && row.value().compareTo(previous.value()) == 0;
                    previous = row;
                    if (row.label().isAfter(end(day, source - 1)) && !row.label().isAfter(end(day, source))
                            && !row.label().plusSeconds(90).isAfter(cutoff(day, source))
                            && (variant != Variant.EP_H2 || !repeat)) selected = row;
                }
            }
            samples.add(selected == null ? null : new Sample(selected.value(), selected.label(),
                    selected.label().plusSeconds(90), List.of(), source, selected.archiveIdentity()));
        }
        return new AddView(present, samples, List.of());
    }

    public static List<SpySlot> spyAt(CalendarDay day, SpyArchive archive, int slot) {
        if (archive == null || !archive.eligible()) return List.of();
        List<SpySlot> slots = new ArrayList<>();
        for (int j = 1; j <= slot; j++) {
            final int index = j;
            List<SpyRow> present = archive.rows().stream().filter(r -> r.slot() == index
                    && (r.match() == Match.RAW || r.match() == Match.MATCHED)).toList();
            List<SpyRow> valid = present.stream().filter(r -> ForwardObservations.positiveInteger(r.volume())).toList();
            if (valid.isEmpty()) {
                slots.add(new SpySlot(SpyState.SPY_PENDING,
                        present.isEmpty() ? Pending.NO_RECORD : Pending.ONLY_INVALID, null, null));
            } else {
                BigDecimal first = valid.getFirst().volume();
                boolean conflict = valid.stream().anyMatch(r -> r.volume().compareTo(first) != 0);
                slots.add(new SpySlot(conflict ? SpyState.SPY_CONFLICT : SpyState.SPY_VALID, null,
                        conflict ? null : first, end(day, j).plusSeconds(30)));
            }
        }
        return List.copyOf(slots);
    }
}
