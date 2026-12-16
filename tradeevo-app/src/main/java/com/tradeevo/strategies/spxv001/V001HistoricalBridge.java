package com.tradeevo.strategies.spxv001;

import java.io.IOException;
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.Duration;
import java.time.LocalDate;
import java.time.LocalTime;
import java.util.HexFormat;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.tradeevo.market.RadarsHistory;
import com.tradeevo.market.StartLabeledBarGrid;
import com.tradeevo.pricing.SpreadPricers;
import com.tradeevo.strategies.spxv001.SessionInputs.BarStatus;
import com.tradeevo.strategies.spxv001.SessionInputs.CalendarDay;
import com.tradeevo.strategies.spxv001.SessionInputs.Day;
import com.tradeevo.strategies.spxv001.V001HistoricalInputs.Calendar;
import com.tradeevo.strategies.spxv001.V001HistoricalInputs.DayInput;
import com.tradeevo.strategies.spxv001.V001HistoricalInputs.Labels;
import com.tradeevo.strategies.spxv001.Valuations.Series;

import static com.tradeevo.strategies.spxv001.SessionInputs.*;

/** Source-only filesystem entry point. The execution driver is exercised separately with synthetic inputs. */
public final class V001HistoricalBridge {
    private static final ObjectMapper JSON = new ObjectMapper();
    static final LocalDate START = LocalDate.parse("2026-04-01");
    static final LocalDate END = LocalDate.parse("2026-11-24");
    static final String POPULATION_SHA = "090b7d57c6587fe969e43d3a6ffbffb1605ec00d7144f1124976c9aed497047e";
    static final String SETTLEMENT_SHA = "535a00e94a38e39a65c553315e820517bfa89898d738a443e74ce9d20d60765b";
    private static final String PRICING_SHA = "932458277ec0ab178bdc57680235cbc46d5dcce2e34372d643bf443cfe3815ce";
    private static final Duration DELIVERY_DELAY = Duration.ofSeconds(30);
    private static final Duration SETTLEMENT_DELAY = Duration.ofSeconds(1200);
    private static final Labels ARCHIVE_LABELS = new Labels(V001HistoricalInputs.BarLabel.INTERVAL_START_ET,
            V001HistoricalInputs.PointLabel.OBSERVATION_ET, V001HistoricalInputs.Vintage.ARCHIVED_VINTAGE_UNKNOWN,
            V001HistoricalInputs.Vintage.ARCHIVED_VINTAGE_UNKNOWN, "SPX Owner-confirmed; VIX archive ET capture label only");

    enum Mode { PREFLIGHT, SYNTHETIC, HISTORICAL }
    enum SourceState { PRESENT, ABSENT_FILE, CALENDAR_CLOSED }
    record SourceCheck(SourceState source, Map<BarStatus, Integer> slots, BarStatus first, BarStatus second,
                       int excludedCloseRows, boolean modeledVixRulerWindow, int availableVixDecisionWindows) {}

    record Economics(BigDecimal gross, BigDecimal executionFeeAdjusted, BigDecimal fullNet, String status) {}

    private V001HistoricalBridge() {}

    public static void main(String[] args) throws IOException {
        if (args.length == 0) throw new IllegalArgumentException("Expected PREFLIGHT and four input paths");
        if (Mode.valueOf(args[0]) == Mode.HISTORICAL) {
            V001HistoricalRunner.historical(args);
            return;
        }
        requireMode(Mode.valueOf(args[0]), Mode.PREFLIGHT);
        if (args.length != 5) {
            throw new IllegalArgumentException("Expected population, settlement, pricing and RADARS directory paths");
        }
        var result = preflight(Path.of(args[1]), Path.of(args[2]), Path.of(args[3]), Path.of(args[4]));
        long present = result.values().stream().filter(r -> r.source() == SourceState.PRESENT).count();
        long absent = result.values().stream().filter(r -> r.source() == SourceState.ABSENT_FILE).count();
        long ruler = result.values().stream().filter(SourceCheck::modeledVixRulerWindow).count();
        int windows = result.values().stream().mapToInt(SourceCheck::availableVixDecisionWindows).sum();
        int boundary = result.values().stream().mapToInt(SourceCheck::excludedCloseRows).sum();
        System.out.printf("PREPARATION_ONLY dates=%d present=%d absent=%d closed=%d closeBoundary=%d "
                + "modeledVixRulerWindows=%d modeledVixDecisionWindows=%d%n",
                result.size(), present, absent, result.size() - present - absent, boundary, ruler, windows);
    }

    static Map<LocalDate, SourceCheck> preflight(Path population, Path settlement, Path pricing, Path archive)
            throws IOException {
        if (!Files.isDirectory(archive)) throw new IllegalArgumentException("RADARS archive directory unavailable");
        JsonNode populationData = JSON.readTree(readPinnedText(population, POPULATION_SHA));
        JsonNode settlements = readPinned(settlement, SETTLEMENT_SHA);
        if (!settlements.required("extractSha256").equals(populationData.required("officialExtractSha256"))) {
            throw new IllegalArgumentException("Settlement extract does not match population provenance");
        }
        var config = approvedSettings(pricing);
        var dates = populationData.required("dates");
        var series = populationData.required("series");
        var values = settlements.required("dates");
        var census = new TreeMap<LocalDate, SourceCheck>();
        for (LocalDate date = START; !date.isAfter(END); date = date.plusDays(1)) {
            String key = date.toString();
            JsonNode row = dates.required(key);
            var file = archive.resolve(key + ".json");
            boolean closed = switch (row.required("calendar").asText()) {
                case "NORMAL" -> false;
                case "CLOSED_WEEKEND", "CLOSED_HOLIDAY" -> true;
                default -> throw new IllegalArgumentException("Unexpected calendar classification for " + key);
            };
            if (closed) {
                if (series.has(key) || values.has(key) || !row.required("archiveSha256").isNull()) {
                    throw new IllegalArgumentException("Unexpected normal-session evidence on closed date " + key);
                }
                census.put(date, noSource(SourceState.CALENDAR_CLOSED));
                continue;
            }
            official(date, series.required(key), values.required(key));
            var digest = row.required("archiveSha256");
            if (digest.isNull()) {
                if (Files.exists(file)) throw new IllegalArgumentException("Archive census changed for " + key);
                census.put(date, noSource(SourceState.ABSENT_FILE));
                continue;
            }
            JsonNode raw = readPinned(file, digest.asText());
            var input = new DayInput(date, raw, "RADARS sha256 " + digest.asText(), ARCHIVE_LABELS, null,
                    Map.of(), Map.of(), List.of(), V001HistoricalInputs.ListingKind.SIMULATED_FIVE_POINT, List.of(),
                    "HC03 synthetic strikes", V001HistoricalInputs.SettlementKind.OFFICIAL, List.of());
            SourceCheck check = inspect(input, config);
            if (check.excludedCloseRows() != row.required("excludedCloseBoundaryRows").asInt()) {
                throw new IllegalArgumentException("Close-boundary evidence mismatch for " + key);
            }
            census.put(date, check);
        }
        if (census.size() != dates.size() || series.size() != 165 || values.size() != 165) {
            throw new IllegalArgumentException("Unexpected population or mapping size");
        }
        return Map.copyOf(census);
    }

    static SourceCheck inspect(DayInput input, HistoricalRunConfig config) {
        if (input.radars() == null) return noSource(SourceState.ABSENT_FILE);
        var day = new CalendarDay(input.date(), Day.NORMAL);
        var raw = RadarsHistory.read(input.radars());
        var grid = StartLabeledBarGrid.project(raw.candles(), day.at(OPEN).atZone(EXCHANGE), CLOSE);
        var history = V001HistoricalInputs.join(day, raw, input, config, grid);
        var bars = new Bars(day, Timing.R4.barGrace());
        var initCut = day.at(FIRST_ENTRY).plus(Timing.R4.evaluationDelay());
        bars.advance(FIRST_ENTRY, initCut, history.bars());
        var first = bars.status(0);
        var second = bars.status(1);
        bars.advance(CLOSE, day.at(CLOSE).plus(Timing.R4.barGrace()), history.bars());
        Map<BarStatus, Integer> slots = new LinkedHashMap<>();
        bars.checks().forEach(b -> slots.merge(b.status(), 1, Integer::sum));
        int vixWindows = 0;
        for (LocalTime time = FIRST_ENTRY; !time.isAfter(LAST_ENTRY); time = time.plusMinutes(5)) {
            var nominal = day.at(time);
            var cut = nominal.plus(Timing.R4.evaluationDelay());
            if (vixAt(history.vix(), nominal.minus(Duration.ofMinutes(10)), cut, cut, false) != null) vixWindows++;
        }
        boolean rulerWindow = vixAt(history.vix(), day.at(LocalTime.of(9, 35)), day.at(LocalTime.of(9, 55)),
                initCut, true) != null;
        return new SourceCheck(SourceState.PRESENT, Map.copyOf(slots), first, second, grid.closeBoundaryRows().size(),
                rulerWindow, vixWindows);
    }

    static V001HistoricalInputs.Official official(LocalDate date, JsonNode series, JsonNode settlement) {
        String identity = "SPXW:" + date + ":PM";
        if (!identity.equals(series.required("seriesId").asText()) || !identity.equals(settlement.required("seriesId").asText())
                || !date.toString().equals(series.required("expiration").asText())
                || !"PM".equals(series.required("expirationType").asText())
                || !"MATCHED_RETROSPECTIVE".equals(series.required("status").asText())
                || !"OFFICIAL_CBOE_SPXW_SPX".equals(settlement.required("valueSource").asText())
                || !"MODELED_EXPIRATION_PLUS_1200S".equals(settlement.required("availabilitySource").asText())
                || !series.required("archiveResponseSha256").equals(settlement.required("archiveResponseSha256"))) {
            throw new IllegalArgumentException("Unqualified SPXW PM identity or settlement for " + date);
        }
        var expiration = new CalendarDay(date, Day.NORMAL).at(CLOSE);
        return new V001HistoricalInputs.Official(new Series(identity, date), new BigDecimal(settlement.required("value").asText()),
                expiration, expiration.plus(SETTLEMENT_DELAY), "Cboe archive " + series.required("archiveResponseSha256").asText()
                + " / official value / modeled availability at expiration +1200s");
    }

    static V001HistoricalAdapter.Result synthetic(Mode mode, Calendar calendar, DayInput input,
                                                  HistoricalRunConfig config, V001HistoricalInputs.LegModel fixture) {
        requireMode(mode, Mode.SYNTHETIC);
        if (!input.date().isBefore(START) && !input.date().isAfter(END)) {
            throw new IllegalArgumentException("Synthetic fixtures must be outside the bounded archive population");
        }
        var run = new V001HistoricalAdapter(config, calendar, fixture).prepare(input);
        run.advanceTo(calendar.forDate(input.date()).at(CLOSE).plus(SETTLEMENT_DELAY));
        return run.result();
    }

    static Economics economics(V001HistoricalAdapter.Result result) {
        var closure = result.outcome();
        if (result.terminalUnresolved() || closure == null) {
            return new Economics(null, null, null, result.terminalUnresolved() ? "UNRESOLVED" : "NO_ECONOMIC_OUTCOME");
        }
        return new Economics(closure.gross(), closure.net(), closure.settledExposure().isEmpty() ? closure.net() : null,
                closure.settledExposure().isEmpty() ? "FILL_FEES_ONLY" : "UNQUALIFIED_NON_FILL_CHARGE");
    }

    static HistoricalRunConfig approvedSettings(Path pricing) throws IOException {
        verifyPricing(pricing);
        var model = HistoricalRunConfig.Model.from(new SpreadPricers(pricing, JSON).create(null), "LF SHA-256 " + PRICING_SHA);
        return new HistoricalRunConfig("v001-r5-historical-accepted-conventions-1", DELIVERY_DELAY, DELIVERY_DELAY,
                Duration.ZERO, Duration.ofSeconds(300), Duration.ofSeconds(1), Duration.ofSeconds(1), Duration.ofSeconds(2),
                new BigDecimal("0.01"), new HistoricalRunConfig.Fees(HistoricalRunConfig.FeeKind.CONFIGURED,
                        new BigDecimal("1.50"), "Owner HC05 / USD per filled contract-leg"), model);
    }

    private static void verifyPricing(Path pricing) throws IOException {
        readPinnedText(pricing, PRICING_SHA);
    }

    static byte[] readPinnedText(Path path, String digest) throws IOException {
        byte[] normalized = Files.readString(path, StandardCharsets.UTF_8).replace("\r\n", "\n")
                .getBytes(StandardCharsets.UTF_8);
        verify(normalized, digest, path);
        return normalized;
    }

    private static SourceCheck noSource(SourceState state) {
        return new SourceCheck(state, Map.of(), null, null, 0, false, 0);
    }

    private static void requireMode(Mode actual, Mode expected) {
        if (actual == Mode.HISTORICAL) throw new IllegalStateException("Historical strategy execution is not authorized");
        if (actual != expected) throw new IllegalArgumentException("Mode unavailable for this entry point: " + actual);
    }

    static JsonNode readPinned(Path path, String digest) throws IOException {
        byte[] bytes = Files.readAllBytes(path);
        verify(bytes, digest, path);
        return JSON.readTree(bytes);
    }

    private static void verify(byte[] bytes, String expected, Path path) {
        try {
            String actual = HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(bytes));
            if (!actual.equals(expected)) throw new IllegalArgumentException("SHA-256 mismatch for " + path.getFileName());
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
    }
}
