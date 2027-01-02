package com.tradeevo.strategies.spxv002;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

import java.io.IOException;
import java.io.PrintWriter;
import java.io.StringWriter;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.LocalDate;
import java.util.List;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.tradeevo.AppTestSupport;
import com.tradeevo.cli.BacktestCommand;

import picocli.CommandLine;

/** V002 profiles through the Standard Backtest, the evaluation API and the CLI, over synthetic raw data. */
@SpringBootTest
@AutoConfigureMockMvc
@DirtiesContext
class V002ExecutionTest {

    private static final LocalDate MONDAY = LocalDate.of(2030, 1, 7);
    private static final LocalDate TUESDAY = LocalDate.of(2030, 1, 8);
    private static final Path CONFIG = AppTestSupport.STRATEGIES.resolve("spx-v002/V002.json");
    private static final String RANGE = "\"startDate\":\"2030-01-08\",\"endDate\":\"2030-01-08\"";

    static Path dataDir;

    @DynamicPropertySource
    static void properties(DynamicPropertyRegistry registry) throws IOException {
        Path storeDir = Files.createTempDirectory("tradeevo-v002-store");
        dataDir = Files.createTempDirectory("tradeevo-v002-data");
        Path raw = Files.createDirectories(dataDir.resolve("rawdata"));
        for (LocalDate date : List.of(MONDAY, TUESDAY)) {
            Files.writeString(raw.resolve(date + ".json"), new V002StrategyTest().day(date, 6000).toString());
        }
        registry.add("tradeevo.store-dir", storeDir::toString);
        registry.add("tradeevo.data-dir", dataDir::toString);
        registry.add("tradeevo.pricing-file", () -> AppTestSupport.PRICING_FILE.toAbsolutePath().toString());
    }

    @Autowired
    MockMvc mvc;

    @Autowired
    ObjectMapper mapper;

    @Autowired
    ObjectProvider<BacktestCommand> commands;

    private JsonNode call(String url, String body, int status) throws Exception {
        var response = mvc.perform(post(url).contentType(MediaType.APPLICATION_JSON).content(body))
                .andReturn().getResponse();
        assertThat(response.getStatus()).as(response.getContentAsString()).isEqualTo(status);
        return mapper.readTree(response.getContentAsString());
    }

    @Test
    void theApiSelectsProfilesForBacktestsAndEvaluations() throws Exception {
        call("/api/strategies", Files.readString(CONFIG), 201);
        String data = Files.readString(dataDir.resolve("rawdata/" + TUESDAY + ".json")).replace("16:00 ET", "16:20 ET");

        for (String profile : List.of("A0", "A2")) {
            String selected = "\"strategyId\":\"spx-v002\",\"version\":1,\"profile\":\"" + profile + "\"";
            JsonNode backtest = call("/api/backtests", "{" + selected + "," + RANGE + "}", 200);
            JsonNode evaluation = call("/api/evaluations",
                    "{\"strategy\":{" + selected + "},\"data\":" + data + "}", 200);
            JsonNode assumptions = backtest.at("/manifest/assumptions");
            assertThat(assumptions.path("strategyVersion").asText()).isEqualTo("V002");
            assertThat(assumptions.path("variant").asText()).isEqualTo("E0_H");
            assertThat(assumptions.path("profile").asText()).isEqualTo(profile);
            assertThat(assumptions.path("harvestEnabled").asBoolean()).isEqualTo(profile.equals("A0"));
            assertThat(backtest.at("/manifest/priorDataFiles/0/date").asText()).isEqualTo(MONDAY.toString());
            assertThat(evaluation.path("details")).isEqualTo(backtest.path("details"));
        }
        assertThat(call("/api/backtests", "{\"strategyId\":\"spx-v002\"," + RANGE + "}", 200)
                .at("/manifest/assumptions/profile").asText()).isEqualTo("A2");

        assertThat(call("/api/backtests", "{\"strategyId\":\"spx-v002\",\"profile\":\"A1\"," + RANGE + "}", 400)
                .toString()).contains("A1");
        assertThat(call("/api/backtests", "{\"strategyId\":\"spx-v002\",\"startDate\":\"2030-01-07\","
                + "\"endDate\":\"2030-01-08\"}", 200).at("/metrics/daysSkipped").asInt()).isEqualTo(1);
    }

    @Test
    void aLargeClosedDayFileIsABadRequest() throws Exception {
        Files.writeString(dataDir.resolve("rawdata/2030-01-09.json"),
                "{\"reason\":\"" + "r".repeat(10_000) + "\",\"session\":\"closed\"}");
        String data = Files.readString(dataDir.resolve("rawdata/" + TUESDAY + ".json"))
                .replace("2030-01-08 16:00 ET", "2030-01-09 16:20 ET");

        assertThat(call("/api/evaluations", "{\"strategy\":" + Files.readString(CONFIG) + ",\"data\":" + data + "}",
                400).toString()).contains("not a trading session");
    }

    @Test
    void theBacktestCommandSelectsAProfile(@TempDir Path out) throws Exception {
        StringWriter stderr = new StringWriter();
        CommandLine command = new CommandLine(commands.getObject());
        command.setOut(new PrintWriter(new StringWriter()));
        command.setErr(new PrintWriter(stderr));
        int exit = command.execute("--config", CONFIG.toString(), "--profile", "A0", "--from", TUESDAY.toString(),
                "--to", TUESDAY.toString(), "--out", out.toString());

        assertThat(exit).as(stderr.toString()).isZero();
        try (var files = Files.list(out)) {
            Path result = files.filter(f -> f.toString().endsWith(".json")).findFirst().orElseThrow();
            assertThat(mapper.readTree(result.toFile()).at("/manifest/assumptions/profile").asText()).isEqualTo("A0");
        }
    }
}
