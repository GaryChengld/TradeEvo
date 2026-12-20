package com.tradeevo.strategies.spxv002;

import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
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
    public record AddRow(Instant label, BigDecimal value, String archiveIdentity, ArchiveSource source) {
        public AddRow(Instant label,BigDecimal value,String archiveIdentity) { this(label,value,archiveIdentity,null); }
    }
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
    /** Archived row locator and original representation; does not assert source-native identity. */
    public record ArchiveSource(LocalDate session, String array, int ordinal, JsonNode original) {
        public ArchiveSource { original = RecordedPayload.copyJson(original); }
        @Override public JsonNode original() { return RecordedPayload.copyJson(original); }
    }

    /** A modeled visibility, not a recovered provider arrival or delivery sequence. */
    public record ModeledInput(String symbol, Instant visibleAt, ArchiveSource source, Object projected,
                               Instant storedLabel, Interval interval, String disposition) {
        public ModeledInput { projected = RecordedPayload.copy(projected); }
        @Override public Object projected() { return RecordedPayload.copy(projected); }
    }

    public record ArchiveObservation(String symbol, String archiveIdentity, Object row,
                                     Instant modeledVisibility, String disposition, Integer archiveRowOrdinal) {
        public ArchiveObservation(String symbol,String archiveIdentity,Object row,Instant modeledVisibility,String disposition) {
            this(symbol,archiveIdentity,row,modeledVisibility,disposition,null);
        }
        public ArchiveObservation { row = RecordedPayload.copy(row); }
        @Override public Object row() { return RecordedPayload.copy(row); }
    }
    public record SpyCandidate(int rowOrdinal,SpyRow row,Instant modeledVisibility,String disposition) {}
    public record SpyAssignment(int slot,SpySlot actual,List<SpyCandidate> candidates,String representationDisposition) {
        public SpyAssignment { candidates = List.copyOf(candidates); }
    }
    public record SpyEvaluation(String archiveIdentity,Representation representation,boolean sessionQualified,
                                boolean eligible,List<SpySlot> slots,List<SpyAssignment> assignments) {
        public SpyEvaluation { slots = List.copyOf(slots); assignments = List.copyOf(assignments); }
    }

    public record HistoricalCandidate(AddRow row, Instant modeledVisibility, boolean repeat,
                                      String disposition,int archiveRowOrdinal) {}
    public record SampleAssignment(Variant variant,int targetSlot,int sourceSlot,Instant sourceCutoff,
                                   Sample selected,List<HistoricalCandidate> candidates,String disposition) {
        public SampleAssignment { candidates = List.copyOf(candidates); }
    }

    public record AddRowAudit(AddRow row, Instant modeledVisibility, Boolean repeat, boolean afterNominalEnd) {}

    /** Descriptive history, bounded by modeled visibility. No additional eligibility rule. */
    public static List<AddRowAudit> addAuditAt(CalendarDay day, List<AddRow> input, int origin, int slot) {
        List<AddRowAudit> result = new ArrayList<>();
        AddRow prior = null;
        for (AddRow row : input.stream().filter(r -> r.label() != null && r.value() != null
                && r.label().isAfter(end(day,origin-1)) && !r.label().isAfter(end(day,78))
                && !r.label().plusSeconds(90).isAfter(cutoff(day,slot)))
                .sorted(Comparator.comparing(AddRow::label)).toList()) {
            result.add(new AddRowAudit(row,row.label().plusSeconds(90),
                    prior == null ? null : row.value().compareTo(prior.value()) == 0,
                    row.label().isAfter(end(day,slot))));
            prior = row;
        }
        return List.copyOf(result);
    }

    public record Projection(V001Session.History history, List<AddRow> addRows, List<ModeledInput> modeledInputs) {
        public Projection {
            addRows = List.copyOf(addRows);
            modeledInputs = List.copyOf(modeledInputs);
        }
    }

    private HistoricalObservations() {}

    /** Caller supplies JSON, not a file or an archive path. */
    public static Projection project(JsonNode payload, CalendarDay day, V002Journal journal, Evidence evidence) {
        return project(payload,day,journal,evidence,null);
    }

    /** Use the inherited historical preparation's exact normalized market events when supplied. */
    static Projection project(JsonNode payload, CalendarDay day, V002Journal journal, Evidence evidence,
                              V001Session.History sharedHistory) {
        if (evidence == Evidence.OBSERVED) throw new IllegalArgumentException("Archive projection has modeled availability");
        return SourceEnvelope.project(journal,SourceEnvelope.capture(V002Journal.Requirement.R1,"RADARS_ARCHIVE",
                null,null,evidence,null,payload),() -> projectCaptured(payload,day,journal,evidence,sharedHistory));
    }

    private static Projection projectCaptured(JsonNode payload,CalendarDay day,V002Journal journal,Evidence evidence,
                                              V001Session.History sharedHistory) {
        journal.append(V002Journal.Requirement.R1,null,null,null,null,evidence,payload.deepCopy());
        var market = payload.path("market_data");
        var candleRows = market.path("spx").path("candles_5m");
        var historyRows = market.path("other_indexes_history");
        var candleSources = archiveSources(day,"market_data.spx.candles_5m",candleRows,journal,evidence);
        var historySources = archiveSources(day,"market_data.other_indexes_history",historyRows,journal,evidence);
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
        var history = sharedHistory==null ? new RadarsV001Adapter().adapt(day, regular, candleEvidence, vixEvidence,
                List.of(), List.of(), List.of()) : sharedHistory;
        if (history.bars().size()!=grid.bars().size() || history.vix().size()!=raw.indexPoints().size())
            throw new IllegalArgumentException("Inherited market events do not concord with archive rows");
        List<ModeledInput> modeled = new ArrayList<>();
        for (int i = 0; i < grid.bars().size(); i++) {
            var bar = grid.bars().get(i);
            var event = history.bars().get(i);
            if (!event.end().equals(bar.end())) throw new IllegalArgumentException("Inherited bar interval differs");
            modeled.add(new ModeledInput("SPX",event.available(),candleSources.get(bar.sourceRow()),event,
                    day.at(bar.candle().label()),new Interval(bar.end().minusSeconds(300),bar.end()),"PROJECTED"));
        }
        // The close-boundary row is retained but is not turned into a bar or an invented receipt.
        for (var boundary : grid.closeBoundaryRows()) {
            journal.append(V002Journal.Requirement.R1,null,null,null,null,evidence,
                    new ModeledInput("SPX",null,candleSources.get(boundary.sourceRow()),null,
                            day.at(boundary.label()),null,"CLOSE_BOUNDARY_EXCLUDED"));
        }
        List<AddRow> add = new ArrayList<>();
        for (int i = 0; i < raw.indexPoints().size(); i++) {
            var label = day.at(raw.indexPoints().get(i).label());
            var value = historyRows.get(i).path("add");
            var point = history.vix().get(i);
            if (!point.observed().equals(label)) throw new IllegalArgumentException("Inherited VIX label differs");
            modeled.add(new ModeledInput("VIX",point.available(),historySources.get(i),point,label,null,
                    sharedHistory!=null&&!point.usable()?"SOURCE_UNUSABLE":"PROJECTED"));
            if (value.isNumber()) {
                var row = new AddRow(label,value.decimalValue(),day.date() + "/" + label,historySources.get(i));
                add.add(row);
                modeled.add(new ModeledInput("ADD",label.plusSeconds(90),historySources.get(i),row,label,null,"PROJECTED"));
            } else {
                journal.append(V002Journal.Requirement.R1,null,null,null,null,evidence,
                        new ModeledInput("ADD",null,historySources.get(i),null,label,null,"NO_NUMERIC_OBSERVATION"));
            }
        }
        return new Projection(history,add,modeled);
    }

    private static List<ArchiveSource> archiveSources(CalendarDay day, String array, JsonNode rows,
                                                      V002Journal journal, Evidence evidence) {
        List<ArchiveSource> sources = new ArrayList<>();
        if (rows.isArray()) for (int i = 0; i < rows.size(); i++) {
            var source = new ArchiveSource(day.date(),array,i,rows.get(i));
            sources.add(source);
            journal.append(V002Journal.Requirement.R1,null,null,null,null,evidence,source);
        }
        return List.copyOf(sources);
    }

    public static List<ArchiveObservation> archiveObservations(CalendarDay day, List<AddRow> add, SpyArchive spy) {
        List<ArchiveObservation> result = new ArrayList<>();
        for (int i=0;i<add.size();i++) {
            AddRow row = add.get(i);
            result.add(new ArchiveObservation("ADD",row.archiveIdentity(),row,
                    row.value() == null || row.label() == null ? null : row.label().plusSeconds(90),
                    row.value() == null || row.label() == null ? "NO_NUMERIC_OBSERVATION" : "MODELED_LABEL",i));
        }
        if (spy != null) for (int i=0;i<spy.rows().size();i++) {
            SpyRow row = spy.rows().get(i);
            boolean hasRecord = spy.eligible() && (row.match() == Match.RAW || row.match() == Match.MATCHED);
            String reason = !spy.eligible() ? "SPY_PROVENANCE_UNVERIFIED" : !hasRecord ? "NO_RECORD"
                    : ForwardObservations.positiveInteger(row.volume()) ? "MODELED_INTERVAL" : "INVALID_VOLUME";
            result.add(new ArchiveObservation("SPY",row.archiveIdentity(),row,
                    hasRecord ? end(day,row.slot()).plusSeconds(30) : null,reason,i));
        }
        return List.copyOf(result);
    }

    public static AddView addAt(CalendarDay day, Variant variant, List<AddRow> input, int origin, int slot) {
        if (variant.forward() || !variant.participation())
            throw new IllegalArgumentException("Expected a participating historical variant");
        List<Integer> rowOrdinals = java.util.stream.IntStream.range(0,input.size()).boxed()
                .filter(i -> { var r = input.get(i); return r.value()!=null && r.label()!=null
                        && r.label().isAfter(end(day,origin-1)) && !r.label().isAfter(end(day,78)); })
                .sorted(Comparator.comparing(i -> input.get(i).label())).toList();
        boolean present = rowOrdinals.stream().map(input::get).anyMatch(r -> !r.label().isBefore(end(day, slot).minusSeconds(600))
                && !r.label().plusSeconds(90).isAfter(cutoff(day, slot)));
        List<Sample> samples = new ArrayList<>();
        List<SampleAssignment> assignments = new ArrayList<>();
        for (int target = 1; target <= slot; target++) {
            int source = variant == Variant.EP_H3 ? target - 1 : target;
            AddRow selected = null;
            AddRow previous = null;
            List<HistoricalCandidate> candidates = new ArrayList<>();
            int selectedIndex = -1;
            if (source >= origin) {
                for (int rowOrdinal : rowOrdinals) {
                    AddRow row = input.get(rowOrdinal);
                    boolean repeat = previous != null && row.value().compareTo(previous.value()) == 0;
                    previous = row;
                    if (row.label().isAfter(end(day, source - 1)) && !row.label().isAfter(end(day, source))) {
                        Instant visible = row.label().plusSeconds(90);
                        // Capture at the current decision boundary; later archive rows remain separate R1 evidence.
                        if (visible.isAfter(cutoff(day,slot))) continue;
                        String disposition = visible.isAfter(cutoff(day,source)) ? "AFTER_SOURCE_CUTOFF"
                                : variant == Variant.EP_H2 && repeat ? "REPEAT_EXCLUDED" : "ELIGIBLE";
                        if ("ELIGIBLE".equals(disposition)) {
                            if (selectedIndex >= 0) {
                                var former = candidates.get(selectedIndex);
                                candidates.set(selectedIndex,new HistoricalCandidate(former.row(),former.modeledVisibility(),
                                        former.repeat(),"SUPERSEDED_BY_LATER_ELIGIBLE",former.archiveRowOrdinal()));
                            }
                            selected = row;
                            selectedIndex = candidates.size();
                        }
                        candidates.add(new HistoricalCandidate(row,visible,repeat,disposition,rowOrdinal));
                    }
                }
            }
            Sample sample = selected == null ? null : new Sample(selected.value(), selected.label(),
                    selected.label().plusSeconds(90), List.of(), source, selected.archiveIdentity());
            samples.add(sample);
            if (selectedIndex >= 0) {
                var candidate = candidates.get(selectedIndex);
                candidates.set(selectedIndex,new HistoricalCandidate(candidate.row(),candidate.modeledVisibility(),
                        candidate.repeat(),"SELECTED",candidate.archiveRowOrdinal()));
            }
            assignments.add(new SampleAssignment(variant,target,source,source < origin ? null : cutoff(day,source),
                    sample,candidates,source < origin ? "SOURCE_BEFORE_ORIGIN" : sample == null ? "NO_SAMPLE" : "SELECTED"));
        }
        return new AddView(present, samples, List.of(),List.of(),assignments);
    }

    public static List<SpySlot> spyAt(CalendarDay day, SpyArchive archive, int slot) {
        return evaluateSpy(day,archive,slot).slots();
    }

    /** The same historical classification used by VWAP, with actual row-level evidence retained. */
    public static SpyEvaluation evaluateSpy(CalendarDay day,SpyArchive archive,int slot) {
        boolean qualified = archive != null && archive.eligible();
        List<SpySlot> slots = new ArrayList<>();
        List<SpyAssignment> assignments = new ArrayList<>();
        for (int j=1;j<=slot;j++) {
            final int index = j;
            List<SpyRow> present = qualified ? archive.rows().stream().filter(r -> r.slot() == index
                    && (r.match() == Match.RAW || r.match() == Match.MATCHED)).toList() : List.of();
            List<SpyRow> valid = present.stream().filter(r -> ForwardObservations.positiveInteger(r.volume())).toList();
            SpySlot actual = null;
            if (qualified) {
                if (valid.isEmpty()) actual = new SpySlot(SpyState.SPY_PENDING,
                        present.isEmpty() ? Pending.NO_RECORD : Pending.ONLY_INVALID,null,null);
                else {
                    BigDecimal first = valid.getFirst().volume();
                    boolean conflict = valid.stream().anyMatch(r -> r.volume().compareTo(first) != 0);
                    actual = new SpySlot(conflict ? SpyState.SPY_CONFLICT : SpyState.SPY_VALID,null,
                            conflict ? null : first,end(day,j).plusSeconds(30));
                }
                slots.add(actual);
            }
            List<SpyCandidate> candidates = new ArrayList<>();
            if (archive != null) for (int i=0;i<archive.rows().size();i++) {
                var row = archive.rows().get(i);
                if (row.slot()!=j) continue;
                boolean hasRecord = qualified && (row.match()==Match.RAW || row.match()==Match.MATCHED);
                String status = !qualified ? "SPY_PROVENANCE_UNVERIFIED" : !hasRecord ? "NO_RECORD"
                        : row.volume()==null ? "NON_NUMERIC" : row.volume().signum()==0 ? "ZERO_VOLUME"
                        : !ForwardObservations.positiveInteger(row.volume()) ? "INVALID_VOLUME"
                        : actual.state()==SpyState.SPY_CONFLICT ? "SAME_AVAILABILITY_CONFLICT" : "DECISIVE_VALID";
                candidates.add(new SpyCandidate(i,row,hasRecord ? end(day,j).plusSeconds(30) : null,status));
            }
            assignments.add(new SpyAssignment(j,actual,candidates,qualified ? "ELIGIBLE" : "SPY_PROVENANCE_UNVERIFIED"));
        }
        return new SpyEvaluation(archive==null ? null : archive.identity(),archive==null ? null : archive.representation(),
                archive!=null && archive.sessionQualified(),qualified,slots,assignments);
    }
}
