package com.tradeevo.strategies.spxv001;

import static com.tradeevo.strategies.spxv001.ExampleFixture.at;
import static com.tradeevo.strategies.spxv001.ExampleFixture.bd;

import java.io.BufferedWriter;
import java.io.IOException;
import java.io.StringWriter;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.LocalTime;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.TreeMap;
import java.util.UUID;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.tradeevo.pricing.OptionType;
import com.tradeevo.store.RunArtifactStore;
import com.tradeevo.strategies.spxv001.SessionInputs.Day;
import com.tradeevo.strategies.spxv001.V001HistoricalInputs.Calendar;
import com.tradeevo.strategies.spxv002.FixedEntry;
import com.tradeevo.strategies.spxv002.HistoricalRun;
import com.tradeevo.strategies.spxv002.V002Inputs.*;
import com.tradeevo.strategies.spxv002.V002Journal;

/** A synthetic flat 6000 day through the exploratory historical preparation path. No historical input is read. */
final class VixQ1SessionDay {
    static final ObjectMapper MAPPER = FixedEntry.mapper();
    private static final Calendar CALENDAR =
            new Calendar("synthetic", "synthetic", Map.of(ExampleFixture.DATE, Day.NORMAL));

    private VixQ1SessionDay() {}

    static HistoricalRunConfig config() {
        Path pricing = Path.of("config", "pricing-models.json");
        if (!Files.exists(pricing)) pricing = Path.of("..").resolve(pricing);
        return HistoricalRunConfig.candidate(new HistoricalRunConfig.Fees(HistoricalRunConfig.FeeKind.CONFIGURED,
                bd("1.50"), "synthetic"), HistoricalRunConfig.Model.from(
                new com.tradeevo.pricing.SpreadPricers(pricing, new ObjectMapper()).create(null), "synthetic"));
    }

    /** 16.00 every five minutes from 09:35 through 15:55. */
    static Map<String, Double> flat() {
        Map<String, Double> rows = new TreeMap<>();
        for (LocalTime t = LocalTime.of(9, 35); t.isBefore(LocalTime.of(16, 0)); t = t.plusMinutes(5))
            rows.put(t.toString(), 16.0);
        return rows;
    }

    static ObjectNode archive(Map<String, Double> vixRows) {
        var archive = MAPPER.createObjectNode();
        var market = archive.putObject("market_data");
        var bars = market.putObject("spx").putArray("candles_5m");
        var vix = market.putArray("other_indexes_history");
        for (int i = 0; i < 78; i++) {
            bars.addObject().put("t", LocalTime.of(9, 30).plusMinutes(5L * i).toString())
                    .put("o", 6000).put("h", 6003).put("l", 5997).put("c", 6000);
        }
        new TreeMap<>(vixRows).forEach((label, value) -> vix.addObject().put("time", label).put("vix", value));
        return archive;
    }

    /** Puts from 5970 carry no credit before {@code creditFrom} and 1.20 from then on. */
    static V001HistoricalInputs.LegModel model(String creditFrom, Map<LocalTime, Double> vixByNominal) {
        LocalTime from = LocalTime.parse(creditFrom);
        return (spot, vix, time, leg) -> {
            if (vixByNominal != null) vixByNominal.put(time, vix);
            if (leg.type() != OptionType.PUT || leg.strike().compareTo(bd("5970")) < 0) return bd("2.00");
            return bd("2.00").add(bd(time.isBefore(from) ? "0.00" : "1.20"));
        };
    }

    private static V001HistoricalInputs.DayInput input(Map<String, Double> vixRows) {
        var official = new V001HistoricalInputs.Official(ExampleFixture.SERIES, bd("6000"), at("16:00"), at("16:20"),
                "synthetic");
        return V001HistoricalRunner.exploratoryInput(ExampleFixture.DATE, archive(vixRows), "synthetic",
                new V001HistoricalInputs.Eligibility(ExampleFixture.SERIES, at("09:00"), "synthetic"), official, Map.of());
    }

    static V001HistoricalInputs.Prepared prepare(Map<String, Double> vixRows, VixInputPolicy policy,
                                                 V001HistoricalInputs.LegModel model) {
        return V001HistoricalInputs.prepare(CALENDAR, input(vixRows), config(), model, "synthetic", policy);
    }

    static V001HistoricalInputs.Prepared prepare(Map<String, Double> vixRows, VixInputPolicy policy) {
        return prepare(vixRows, policy, model("10:45", null));
    }

    /** The preparation as callers that name no policy make it. */
    static V001HistoricalInputs.Prepared prepareUnnamed(Map<String, Double> vixRows) {
        return V001HistoricalInputs.prepare(CALENDAR, input(vixRows), config(), model("10:45", null), "synthetic");
    }

    record Run(Map<String, JsonNode> decisions, JsonNode session) {
        /** The decision row of a New York label such as "11:00". */
        JsonNode at(String label) {
            JsonNode row = decisions.get(LocalTime.parse(label).toString());
            if (row == null) throw new IllegalStateException("No decision at " + label + ": " + decisions.keySet());
            return row;
        }
    }

    static Run run(Map<String, Double> vixRows, VixInputPolicy policy, String creditFrom, Path output)
            throws IOException {
        var prepared = prepare(vixRows, policy, model(creditFrom, null));
        var identity = new V002Journal.Identity("V002", "r5", com.tradeevo.strategies.spxv002.V002Session.SOURCE_COMMIT,
                "fixture", "fixture", Map.of(), Variant.E0_H, V002Journal.effectiveParameters());
        var binding = new HistoricalRun.Binding(UUID.randomUUID(), identity,
                new SessionContext(prepared.day(), SessionInputs.CLOSE, null, "synthetic"), prepared.series(), config(),
                prepared.day().at(SessionInputs.CLOSE).plusSeconds(1200));
        var journal = new V002Journal();
        var result = HistoricalRun.runPrepared(binding, archive(vixRows), null, prepared.history(),
                prepared.settlement(), journal, new RunArtifactStore(output, MAPPER));
        if (result.status() != HistoricalRun.Status.COMPLETED)
            throw new IllegalStateException(result.status() + " " + result.failureMessage());
        var sessions = new StringWriter();
        var decisions = new StringWriter();
        try (var s = new BufferedWriter(sessions); var d = new BufferedWriter(decisions)) {
            V002HistoricalPopulation.summarize(s, d, result, journal);
        }
        Map<String, JsonNode> rows = new LinkedHashMap<>();
        for (String line : decisions.toString().split("\\R")) {
            if (line.isBlank()) continue;
            JsonNode row = MAPPER.readTree(line);
            rows.put(LocalTime.parse(row.path("nominal").asText()).toString(), row);
        }
        return new Run(rows, MAPPER.readTree(sessions.toString()));
    }
}
