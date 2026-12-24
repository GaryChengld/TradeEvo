package com.tradeevo.strategies.spxv001;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalTime;
import java.util.ArrayList;
import java.util.EnumSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.TreeSet;

import com.fasterxml.jackson.databind.JsonNode;
import com.tradeevo.core.json.CanonicalJson;
import com.tradeevo.market.RadarsHistory;
import com.tradeevo.market.StartLabeledBarGrid;
import com.tradeevo.pricing.OptionType;
import com.tradeevo.strategies.spxv001.Execution.Settlement;
import com.tradeevo.strategies.spxv001.Execution.SettlementSource;
import com.tradeevo.strategies.spxv001.SessionInputs.BarStatus;
import com.tradeevo.strategies.spxv001.SessionInputs.Bars;
import com.tradeevo.strategies.spxv001.SessionInputs.CalendarDay;
import com.tradeevo.strategies.spxv001.SessionInputs.Day;
import com.tradeevo.strategies.spxv001.SessionInputs.Missing;
import com.tradeevo.strategies.spxv001.SessionInputs.Timing;
import com.tradeevo.strategies.spxv001.Valuations.Leg;
import com.tradeevo.strategies.spxv001.Valuations.Listing;
import com.tradeevo.strategies.spxv001.Valuations.Series;
import com.tradeevo.strategies.spxv001.Valuations.Snapshot;
import com.tradeevo.strategies.spxv001.Valuations.Source;
import com.tradeevo.strategies.spxv001.Valuations.Value;

import static com.tradeevo.strategies.spxv001.SessionInputs.*;

/** Adapt caller-supplied, evidenced daily inputs without changing the RADARS payload. */
final class V001HistoricalInputs {
    enum BarLabel { INTERVAL_START_ET, INTERVAL_END_ET }
    enum PointLabel { OBSERVATION_ET, CAPTURE_MINUTE_PROXY_ET, UNVERIFIED_RADARS_LABEL }
    static final long EXPLORATORY_DELAY_SECONDS = 90;
    enum Vintage { FIRST_RELEASE_EVIDENCED, ARCHIVED_VINTAGE_UNKNOWN }
    enum ListingKind { ARCHIVED, SIMULATED_FIVE_POINT }
    enum SettlementKind { OFFICIAL, FINAL_CLOSE_PROXY }
    enum Issue { MISSING_RADARS, SERIES_UNAVAILABLE, MISSING_BAR, INVALID_BAR, VIX_WINDOW_UNAVAILABLE,
        NO_LISTING, NO_MODEL_SNAPSHOT, MISSING_SETTLEMENT, CONFLICTING_SETTLEMENT, EARLY_CLOSE }

    record Calendar(String revision, String provenance, Map<LocalDate, Day> sessions) {
        Calendar {
            if (revision.isBlank() || provenance.isBlank()) {
                throw new IllegalArgumentException("Versioned calendar evidence is required");
            }
            sessions = Map.copyOf(sessions);
        }

        CalendarDay forDate(LocalDate date) {
            Day day = sessions.get(date);
            if (day == null) throw new IllegalArgumentException("Calendar classification unavailable for " + date);
            return new CalendarDay(date, day);
        }
    }

    record Labels(BarLabel bars, PointLabel vix, Vintage barVintage, Vintage vixVintage, String provenance) {
        Labels {
            Objects.requireNonNull(bars);
            Objects.requireNonNull(vix);
            Objects.requireNonNull(barVintage);
            Objects.requireNonNull(vixVintage);
            if (provenance.isBlank()) throw new IllegalArgumentException("Label provenance is required");
        }
    }

    /** Row-specific published timing and quality, keyed by row index so revisions stay distinct. */
    record Arrival(Instant available, boolean usable, String evidence) {
        Arrival {
            Objects.requireNonNull(available);
            if (evidence.isBlank()) throw new IllegalArgumentException("Arrival evidence reference is required");
        }
    }

    record Eligibility(Series series, Instant available, String evidence) {
        Eligibility {
            Objects.requireNonNull(series);
            Objects.requireNonNull(available);
            if (evidence.isBlank()) throw new IllegalArgumentException("Same-day PM series evidence is required");
        }
    }

    record Official(Series series, BigDecimal spot, Instant occurred, Instant available, String evidence) {
        Official {
            Objects.requireNonNull(series);
            requireArrival(occurred, available);
            if (spot.signum() <= 0 || evidence.isBlank()) {
                throw new IllegalArgumentException("Official value and provenance are required");
            }
        }
    }

    record DayInput(LocalDate date, JsonNode radars, String observedSource, Labels labels, Eligibility eligibility,
                    Map<Integer, Arrival> barArrivals, Map<Integer, Arrival> vixArrivals,
                    List<Missing> declarations, ListingKind listingKind, List<Listing> archive, String listingEvidence,
                    SettlementKind settlementKind, List<Official> official, Set<Integer> qualifiedCaptureRows,
                    Map<Integer, ExploratoryVixQuality.Flag> exploratoryVixFlags) {
        DayInput(LocalDate date, JsonNode radars, String observedSource, Labels labels, Eligibility eligibility,
                 Map<Integer, Arrival> barArrivals, Map<Integer, Arrival> vixArrivals,
                 List<Missing> declarations, ListingKind listingKind, List<Listing> archive, String listingEvidence,
                 SettlementKind settlementKind, List<Official> official) {
            this(date, radars, observedSource, labels, eligibility, barArrivals, vixArrivals, declarations,
                    listingKind, archive, listingEvidence, settlementKind, official, Set.of(), Map.of());
        }

        DayInput(LocalDate date, JsonNode radars, String observedSource, Labels labels, Eligibility eligibility,
                 Map<Integer, Arrival> barArrivals, Map<Integer, Arrival> vixArrivals,
                 List<Missing> declarations, ListingKind listingKind, List<Listing> archive, String listingEvidence,
                 SettlementKind settlementKind, List<Official> official, Set<Integer> qualifiedCaptureRows) {
            this(date, radars, observedSource, labels, eligibility, barArrivals, vixArrivals, declarations,
                    listingKind, archive, listingEvidence, settlementKind, official, qualifiedCaptureRows, Map.of());
        }

        DayInput {
            Objects.requireNonNull(date);
            Objects.requireNonNull(labels);
            Objects.requireNonNull(listingKind);
            Objects.requireNonNull(settlementKind);
            if (observedSource.isBlank() || listingEvidence.isBlank()) {
                throw new IllegalArgumentException("Observation and listing provenance are required");
            }
            radars = CanonicalJson.copy(radars);
            barArrivals = Map.copyOf(barArrivals);
            vixArrivals = Map.copyOf(vixArrivals);
            declarations = List.copyOf(declarations);
            archive = List.copyOf(archive);
            official = List.copyOf(official);
            qualifiedCaptureRows = Set.copyOf(qualifiedCaptureRows);
            exploratoryVixFlags = Map.copyOf(exploratoryVixFlags);
            if (!qualifiedCaptureRows.isEmpty() && labels.vix() != PointLabel.CAPTURE_MINUTE_PROXY_ET) {
                throw new IllegalArgumentException("Capture row evidence requires a capture-minute clock");
            }
            if (labels.vix() == PointLabel.UNVERIFIED_RADARS_LABEL ? !vixArrivals.isEmpty() : !exploratoryVixFlags.isEmpty()) {
                throw new IllegalArgumentException("OD-H05 flags and assumed timing must be isolated from actual arrivals");
            }
            if (listingKind == ListingKind.SIMULATED_FIVE_POINT && !archive.isEmpty()) {
                throw new IllegalArgumentException("Do not mix a synthetic grid with historical listings");
            }
        }

        @Override
        public JsonNode radars() {
            return CanonicalJson.copy(radars);
        }
    }

    record CoverageIssue(Issue issue, Instant at) {}
    record InputProvenance(String observations, String radarsPayloadSha256, Labels labels,
                           int recordedBarArrivalRows, int modeledBarArrivalRows,
                           int recordedVixArrivalRows, int modeledVixArrivalRows, String seriesEvidence,
                           ListingKind listings, String listingEvidence, String valuation,
                           SettlementKind settlement, String settlementEvidence,
                           Map<Integer, Arrival> barEvidence, Map<Integer, Arrival> vixEvidence,
                           List<StartLabeledBarGrid.Boundary> excludedCloseRows) {}
    record PricingEvidence(String snapshot, Instant nominal, Instant completed, Instant barEnd, Instant barAvailable,
                           Instant vixObserved, Instant vixAvailable) {}
    record Prepared(CalendarDay day, Series series, V001Session.History history, Settlement settlement,
                    List<CoverageIssue> issues, InputProvenance provenance, List<PricingEvidence> pricingEvidence) {}
    @FunctionalInterface
    interface LegModel {
        BigDecimal price(double spot, double vix, LocalTime nominal, Leg leg);
    }

    private V001HistoricalInputs() {}

    static Prepared prepare(Calendar calendar, DayInput input, HistoricalRunConfig config, LegModel model,
                            String modelEvidence) {
        return prepare(calendar, input, config, model, modelEvidence, VixInputPolicy.LEDGER_ONLY);
    }

    static Prepared prepare(Calendar calendar, DayInput input, HistoricalRunConfig config, LegModel model,
                            String modelEvidence, VixInputPolicy policy) {
        Objects.requireNonNull(policy);
        if (policy == VixInputPolicy.VIX_Q1 && input.labels().vix() != PointLabel.UNVERIFIED_RADARS_LABEL) {
            throw new IllegalArgumentException("VIX-Q1 is approved only for exploratory historical MODEL inputs");
        }
        CalendarDay day = calendar.forDate(input.date());
        var issues = new ArrayList<CoverageIssue>();
        if (day.day() != Day.NORMAL) {
            if (day.day() == Day.EARLY_CLOSE) issues.add(new CoverageIssue(Issue.EARLY_CLOSE, day.at(OPEN)));
            return unprocessed(day, input, issues, modelEvidence);
        }
        Eligibility eligibility = input.eligibility();
        if (eligibility == null) {
            issues.add(new CoverageIssue(Issue.SERIES_UNAVAILABLE, day.at(OPEN)));
            return unprocessed(day, input, issues, modelEvidence);
        }
        Series series = eligibility.series();
        if (!series.expiration().equals(input.date())) {
            throw new IllegalArgumentException("Verified series must expire on the session date");
        }
        var payload = input.radars();
        if (payload == null) issues.add(new CoverageIssue(Issue.MISSING_RADARS, day.at(OPEN)));
        RadarsHistory raw = payload == null ? new RadarsHistory(List.of(), List.of()) : RadarsHistory.read(payload);
        validateRows(input.barArrivals(), raw.candles().size());
        validateRows(input.vixArrivals(), raw.indexPoints().size());
        if (input.qualifiedCaptureRows().stream().anyMatch(i -> i < 0 || i >= raw.indexPoints().size())) {
            throw new IllegalArgumentException("Capture evidence references an absent RADARS row");
        }
        if (input.exploratoryVixFlags().keySet().stream().anyMatch(i -> i < 0 || i >= raw.indexPoints().size())) {
            throw new IllegalArgumentException("OD-H05 quality flag references an absent RADARS row");
        }
        var startGrid = input.labels().bars() == BarLabel.INTERVAL_START_ET
                ? StartLabeledBarGrid.project(raw.candles(), day.at(OPEN).atZone(EXCHANGE), CLOSE) : null;
        V001Session.History joined = join(day, raw, input, config, startGrid);
        if (policy == VixInputPolicy.VIX_Q1) {
            joined = new V001Session.History(joined.bars(), VixQ1.apply(joined.vix()), joined.listings(),
                    joined.snapshots());
        }
        var listings = new ArrayList<>(input.archive());
        for (Listing listing : listings) {
            if (!listing.series().equals(series) || listing.available().isBefore(eligibility.available())) {
                throw new IllegalArgumentException("Archived listing must match verified as-of PM series");
            }
        }
        var pricingEvidence = new ArrayList<PricingEvidence>();
        var snapshots = buildSnapshots(day, input, config, model, series, joined, listings, issues, pricingEvidence);
        var finalBars = new Bars(day, Timing.R4.barGrace());
        finalBars.advance(CLOSE, day.at(CLOSE).plus(Timing.R4.barGrace()), joined.bars());
        for (var bar : finalBars.checks()) {
            if (bar.status() == BarStatus.MISSING) issues.add(new CoverageIssue(Issue.MISSING_BAR, bar.end()));
            if (bar.status() == BarStatus.INVALID) issues.add(new CoverageIssue(Issue.INVALID_BAR, bar.end()));
        }

        var settlement = settlement(input, day, series, finalBars.checks().getLast(), issues);
        String settlementEvidence = settlement == null ? null : input.settlementKind() == SettlementKind.OFFICIAL
                ? input.official().stream().distinct().findFirst().orElseThrow().evidence()
                : input.observedSource() + " / final completed SPX close and selected bar availability";
        return new Prepared(day, series, new V001Session.History(joined.bars(), joined.vix(), listings, snapshots),
                settlement, List.copyOf(issues), provenance(input, raw.candles().size(), raw.indexPoints().size(),
                        settlementEvidence, modelEvidence, true, startGrid), List.copyOf(pricingEvidence));
    }

    private static Prepared unprocessed(CalendarDay day, DayInput input, List<CoverageIssue> issues,
                                        String modelEvidence) {
        return new Prepared(day, null, new V001Session.History(List.of(), List.of(), List.of(), List.of()),
                null, List.copyOf(issues), provenance(input, 0, 0, null, modelEvidence, false, null), List.of());
    }

    static V001Session.History join(CalendarDay day, RadarsHistory raw, DayInput input,
                                            HistoricalRunConfig config, StartLabeledBarGrid.Projection startGrid) {
        var sourceBars = new ArrayList<RadarsHistory.Candle>();
        var candles = new ArrayList<RadarsV001Adapter.CandleEvidence>();
        if (startGrid == null) {
            for (int i = 0; i < raw.candles().size(); i++) {
                var row = raw.candles().get(i);
                sourceBars.add(row);
                candles.add(candleEvidence(row, day.at(row.label()), input.barArrivals().get(i), config.barDelay()));
            }
        } else {
            for (var row : startGrid.bars()) {
                sourceBars.add(row.candle());
                candles.add(candleEvidence(row.candle(), row.end(), input.barArrivals().get(row.sourceRow()),
                        config.barDelay()));
            }
        }
        var points = new ArrayList<RadarsV001Adapter.VixEvidence>();
        boolean capture = input.labels().vix() == PointLabel.CAPTURE_MINUTE_PROXY_ET;
        boolean exploratory = input.labels().vix() == PointLabel.UNVERIFIED_RADARS_LABEL;
        for (int i = 0; i < raw.indexPoints().size(); i++) {
            var row = raw.indexPoints().get(i);
            Instant observed = day.at(row.label());
            Arrival actual = input.vixArrivals().get(i);
            boolean qualified = !capture || input.qualifiedCaptureRows().contains(i);
            Instant modeled = exploratory ? observed.plusSeconds(EXPLORATORY_DELAY_SECONDS)
                    : (capture ? observed.plusSeconds(60) : observed).plus(config.vixDelay());
            boolean usable = qualified && (actual == null || actual.usable())
                    && input.exploratoryVixFlags().get(i) != ExploratoryVixQuality.Flag.SUSPECTED_ADD_SHIFT;
            points.add(new RadarsV001Adapter.VixEvidence(row.label(), observed,
                    actual == null ? modeled : actual.available(), usable));
        }
        var regularHistory = new RadarsHistory(sourceBars, raw.indexPoints());
        return new RadarsV001Adapter().adapt(day, regularHistory, candles, points, input.declarations(), List.of(), List.of());
    }

    private static RadarsV001Adapter.CandleEvidence candleEvidence(RadarsHistory.Candle row, Instant end,
                                                                  Arrival actual, Duration modeledDelay) {
        return new RadarsV001Adapter.CandleEvidence(row.label(), end,
                actual == null ? end.plus(modeledDelay) : actual.available(), actual == null || actual.usable());
    }

    private static List<Snapshot> buildSnapshots(CalendarDay day, DayInput input, HistoricalRunConfig config,
                                                  LegModel model, Series series, V001Session.History joined,
                                                  List<Listing> listings, List<CoverageIssue> issues,
                                                  List<PricingEvidence> pricingEvidence) {
        var snapshots = new ArrayList<Snapshot>();
        var bars = new Bars(day, Timing.R4.barGrace());
        for (LocalTime time = OPEN.plusMinutes(5); time.isBefore(CLOSE); time = time.plusMinutes(5)) {
            Instant nominal = day.at(time);
            Instant asOf = nominal.plus(Timing.R4.evaluationDelay());
            bars.advance(time, asOf, joined.bars());
            var last = bars.checks().getLast();
            var vix = vixAt(joined.vix(), nominal.minus(Duration.ofMinutes(10)), asOf, asOf, false);
            if (vix == null) issues.add(new CoverageIssue(Issue.VIX_WINDOW_UNAVAILABLE, nominal));
            if (last.status() != BarStatus.VALID || vix == null || input.eligibility().available().isAfter(asOf)) {
                issues.add(new CoverageIssue(Issue.NO_MODEL_SNAPSHOT, nominal));
                continue;
            }
            double spot = last.firstDelivery().close();
            if (input.listingKind() == ListingKind.SIMULATED_FIVE_POINT) {
                Set<BigDecimal> strikes = grid(spot, vix.value(), time);
                for (OptionType type : OptionType.values()) listings.add(new Listing(series, type, strikes, asOf));
            }
            // Keep previously listed legs priceable for an open order/position even as today's modeled search range moves.
            EnumSet<OptionType> covered = EnumSet.noneOf(OptionType.class);
            Instant available = asOf.plus(config.snapshotLatency());
            for (Listing listing : listings) {
                if (!listing.available().isAfter(asOf)) {
                    if (!listing.strikes().isEmpty()) covered.add(listing.type());
                }
            }
            var markTime = time;
            Map<Leg, Value> marks = HistoricalModelValuation.priceVisibleLegs(series,listings,asOf,available,
                    leg -> model.price(spot,vix.value(),markTime,leg));
            if (covered.size() < OptionType.values().length) {
                issues.add(new CoverageIssue(Issue.NO_LISTING, nominal));
            }
            if (marks.values().stream().noneMatch(Value::usable)) {
                issues.add(new CoverageIssue(Issue.NO_MODEL_SNAPSHOT, nominal));
            }
            if (!marks.isEmpty()) {
                String id = "MODEL:" + nominal;
                snapshots.add(new Snapshot(nominal, available, Source.MODEL, Map.of(), marks, id));
                pricingEvidence.add(new PricingEvidence(id, nominal, available, last.end(),
                        last.firstDelivery().available(), vix.observed(), vix.available()));
            }
        }
        return List.copyOf(snapshots);
    }

    /** V001-specific reach: cover both r4 search bounds plus the long-leg width. No eligibility filters here. */
    private static Set<BigDecimal> grid(double spot, double vix, LocalTime time) {
        double remaining = Duration.between(time, CLOSE).toMinutes() / 5.0;
        double reach = com.tradeevo.market.SessionRuler.remainingFromAnnualPoints(2.5 * spot * vix / 100, remaining)
                + Valuations.WIDTH;
        BigDecimal step = BigDecimal.valueOf(5);
        long low = Math.max(1, BigDecimal.valueOf(spot - reach).divide(step, 0, RoundingMode.FLOOR).longValueExact());
        long high = BigDecimal.valueOf(spot + reach).divide(step, 0, RoundingMode.CEILING).longValueExact();
        if (high < low || high - low > 50_000) throw new IllegalArgumentException("Invalid modeled listing bounds");
        Set<BigDecimal> strikes = new TreeSet<>();
        for (long k = low; k <= high; k++) strikes.add(step.multiply(BigDecimal.valueOf(k)));
        return Set.copyOf(strikes);
    }

    private static Settlement settlement(DayInput input, CalendarDay day, Series series, BarCheck closing,
                                         List<CoverageIssue> issues) {
        Instant close = day.at(CLOSE);
        List<Official> candidates = input.official().stream().distinct().toList();
        if (candidates.size() > 1 || candidates.stream().anyMatch(
                s -> !s.series().equals(series) || s.occurred().isBefore(close))) {
            issues.add(new CoverageIssue(Issue.CONFLICTING_SETTLEMENT, close));
            return null;
        }
        if (input.settlementKind() == SettlementKind.OFFICIAL && !candidates.isEmpty()) {
            Official evidence = candidates.getFirst();
            return new Settlement(0, series, evidence.spot(), evidence.occurred(), evidence.available(),
                    SettlementSource.OFFICIAL);
        }
        if (input.settlementKind() == SettlementKind.FINAL_CLOSE_PROXY && closing.status() == BarStatus.VALID) {
            var bar = closing.firstDelivery();
            return new Settlement(0, series, BigDecimal.valueOf(bar.close()), close, bar.available(),
                    SettlementSource.MODELED_PROXY);
        }
        issues.add(new CoverageIssue(Issue.MISSING_SETTLEMENT, close));
        return null;
    }

    static Map<LocalDate, List<CoverageIssue>> missingSessions(Calendar calendar, Set<LocalDate> supplied) {
        var missing = new LinkedHashMap<LocalDate, List<CoverageIssue>>();
        calendar.sessions().keySet().stream().sorted().filter(date -> !supplied.contains(date))
                .filter(date -> calendar.sessions().get(date) != Day.CLOSED)
                .forEach(date -> missing.put(date, List.of(new CoverageIssue(Issue.MISSING_RADARS,
                        calendar.forDate(date).at(OPEN)))));
        return Map.copyOf(missing);
    }

    private static InputProvenance provenance(DayInput input, int bars, int points, String settlementEvidence,
                                              String modelEvidence, boolean processed,
                                              StartLabeledBarGrid.Projection startGrid) {
        JsonNode payload = processed ? input.radars() : null;
        Map<Integer, Arrival> barEvidence = processed ? input.barArrivals() : Map.of();
        List<StartLabeledBarGrid.Boundary> excluded = startGrid == null ? List.of() : startGrid.closeBoundaryRows();
        int excludedArrivals = (int) excluded.stream().filter(row -> barEvidence.containsKey(row.sourceRow())).count();
        int recordedBarRows = barEvidence.size() - excludedArrivals;
        Map<Integer, Arrival> vixEvidence = processed ? input.vixArrivals() : Map.of();
        return new InputProvenance(input.observedSource(), payload == null ? null : CanonicalJson.sha256(payload),
                input.labels(),
                recordedBarRows, bars - excluded.size() - recordedBarRows, vixEvidence.size(), points - vixEvidence.size(),
                input.eligibility() == null ? null : input.eligibility().evidence(),
                input.listingKind(), input.listingEvidence(), modelEvidence, input.settlementKind(), settlementEvidence,
                barEvidence, vixEvidence, excluded);
    }

    private static void validateRows(Map<Integer, Arrival> arrivals, int count) {
        if (arrivals.keySet().stream().anyMatch(i -> i < 0 || i >= count)) {
            throw new IllegalArgumentException("Arrival evidence references an absent RADARS row");
        }
    }
}
