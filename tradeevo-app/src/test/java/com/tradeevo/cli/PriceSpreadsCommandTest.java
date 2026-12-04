package com.tradeevo.cli;

import static org.assertj.core.api.Assertions.assertThat;

import java.io.IOException;
import java.io.PrintWriter;
import java.io.StringWriter;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.LocalTime;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.tradeevo.AppTestSupport;
import com.tradeevo.pricing.SpreadPricers;

import picocli.CommandLine;

class PriceSpreadsCommandTest {

    static final Path V3 = AppTestSupport.STRATEGIES.resolve("odte-spx-credit-spread/odte-spx-credit-spread.json");

    @TempDir
    Path tmp;

    private final StringWriter stderr = new StringWriter();

    private int execute(String... args) {
        CommandLine cl = new CommandLine(new PriceSpreadsCommand(
                new SpreadPricers(AppTestSupport.PRICING_FILE, AppTestSupport.MAPPER), AppTestSupport.MAPPER));
        cl.setErr(new PrintWriter(stderr));
        return cl.execute(args);
    }

    /** A flat day: SPX 6000 from 09:35 to 16:00, VIX 20 and ADD 500 from 09:30 to 15:55. */
    private void writeDay(String date) throws IOException {
        ObjectNode day = AppTestSupport.MAPPER.createObjectNode();
        day.put("timestamp", date + " 16:00 ET");
        ObjectNode md = day.putObject("market_data");
        ArrayNode candles = md.putObject("spx").putArray("candles_5m");
        for (LocalTime t = LocalTime.of(9, 35); !t.isAfter(LocalTime.of(16, 0)); t = t.plusMinutes(5)) {
            candles.addObject().put("t", t.toString()).put("o", 6000).put("h", 6000).put("l", 6000).put("c", 6000)
                    .put("v", 1000).put("vwap", 6000);
        }
        ArrayNode history = md.putArray("other_indexes_history");
        for (LocalTime t = LocalTime.of(9, 30); !t.isAfter(LocalTime.of(15, 55)); t = t.plusMinutes(5)) {
            history.addObject().put("time", t.toString()).put("vix", 20).put("add", 500);
        }
        ObjectNode ms = day.putObject("market_summary");
        ms.put("timestamp", date + "T08:00:00-04:00");
        ms.putObject("gex_data").put("call_wall", 6100).put("put_wall", 5900).put("gamma_regime", "positive");
        day.putArray("positions");
        Files.createDirectories(tmp.resolve("data/rawdata"));
        AppTestSupport.MAPPER.writeValue(tmp.resolve("data/rawdata/" + date + ".json").toFile(), day);
    }

    private Path requests(String json) throws IOException {
        Path p = tmp.resolve("requests.json");
        Files.writeString(p, json.replace('\'', '"'));
        return p;
    }

    @Test
    void pricesRequestsAndRefusesLaterDates() throws IOException {
        writeDay("2026-04-02");
        Path req = requests("[{'id':'a','date':'2026-04-02','time':'10:37','side':'CALL','shortStrike':6040,"
                + "'longStrike':6050},{'id':'late','date':'2026-11-25','time':'10:00','side':'PUT','shortStrike':5960,"
                + "'longStrike':5950}]");
        Path out = tmp.resolve("out.json");
        int exit = execute("--config", V3.toString(), "--data-dir", tmp.resolve("data").toString(), "--to",
                "2026-11-24", "--requests", req.toString(), "--out", out.toString());
        assertThat(exit).as(stderr.toString()).isZero();
        JsonNode result = AppTestSupport.MAPPER.readTree(out.toFile());
        assertThat(result).hasSize(2);
        assertThat(result.get(0).path("step").asText()).isEqualTo("10:35");
        assertThat(result.get(0).path("gapMinutes").asInt()).isEqualTo(2);
        assertThat(result.get(0).path("modelPrice").isNumber()).isTrue();
        assertThat(result.get(0).path("reason").isNull()).isTrue();
        assertThat(result.get(1).path("reason").asText()).isEqualTo("AFTER_TO");
    }

    @Test
    void outputIsCreateOnly() throws IOException {
        writeDay("2026-04-02");
        Path req = requests("[]");
        Path out = tmp.resolve("out.json");
        Files.writeString(out, "keep");
        int exit = execute("--config", V3.toString(), "--data-dir", tmp.resolve("data").toString(), "--to",
                "2026-11-24", "--requests", req.toString(), "--out", out.toString());
        assertThat(exit).isEqualTo(2);
        assertThat(Files.readString(out)).isEqualTo("keep");
    }

    @Test
    void toIsRequired() throws IOException {
        Path req = requests("[]");
        int exit = execute("--config", V3.toString(), "--data-dir", tmp.toString(), "--requests", req.toString(),
                "--out", tmp.resolve("o.json").toString());
        assertThat(exit).isNotZero();
        assertThat(stderr.toString()).contains("--to");
    }
}
