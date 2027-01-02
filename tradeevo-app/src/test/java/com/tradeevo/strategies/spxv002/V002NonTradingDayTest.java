package com.tradeevo.strategies.spxv002;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;
import java.util.Optional;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import org.junit.jupiter.params.provider.ValueSource;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.tradeevo.AppTestSupport;
import com.tradeevo.core.data.DataFile;
import com.tradeevo.core.data.DataRepository;
import com.tradeevo.core.data.DataSet;
import com.tradeevo.core.data.SessionSource;
import com.tradeevo.core.engine.RunRecord;
import com.tradeevo.core.engine.RunStatus;
import com.tradeevo.core.engine.StrategyEngine;
import com.tradeevo.core.error.BadRequestException;
import com.tradeevo.core.observe.ExecutionObserver;
import com.tradeevo.core.strategy.RunMode;
import com.tradeevo.core.strategy.StrategyConfig;
import com.tradeevo.pricing.SpreadPricers;

/** Non-trading dates are neither traded nor read as previous sessions, however their files look. */
class V002NonTradingDayTest {

    // Monday 2030-01-21 is Martin Luther King Jr. Day.
    private static final LocalDate THURSDAY = LocalDate.of(2030, 1, 17);
    private static final LocalDate FRIDAY = LocalDate.of(2030, 1, 18);
    private static final LocalDate HOLIDAY = LocalDate.of(2030, 1, 21);
    private static final LocalDate TUESDAY = LocalDate.of(2030, 1, 22);

    @TempDir
    Path root;

    private final ObjectMapper mapper = new ObjectMapper().findAndRegisterModules();
    private final V002StrategyTest days = new V002StrategyTest();
    private final PreviousSessionLevels cache = new PreviousSessionLevels();
    private final StrategyEngine engine = StrategyEngine.create(
            List.of(new V002Strategy(new SpreadPricers(AppTestSupport.PRICING_FILE, mapper), cache)));
    private final List<LocalDate> looked = new ArrayList<>();
    private DataRepository repository;
    private SessionSource source;

    @BeforeEach
    void setUp() throws IOException {
        Files.createDirectories(root.resolve("rawdata"));
        repository = new DataRepository(root, mapper);
        source = new SessionSource() {
            @Override
            public Optional<DataFile> find(String dataset, LocalDate date) {
                looked.add(date);
                return repository.find(dataset, date);
            }

            @Override
            public Optional<Stamp> stamp(String dataset, LocalDate date) {
                looked.add(date);
                return repository.stamp(dataset, date);
            }

            @Override
            public boolean isClosed(String dataset, LocalDate date) {
                looked.add(date);
                return repository.isClosed(dataset, date);
            }
        };
    }

    private void write(LocalDate date, String content) throws IOException {
        Files.writeString(root.resolve("rawdata/" + date + ".json"), content);
    }

    private void calm(LocalDate date) throws IOException {
        write(date, days.day(date, 6000).toString());
    }

    private StrategyConfig config() throws IOException {
        return mapper.readValue(AppTestSupport.STRATEGIES.resolve("spx-v002/V002.json").toFile(), StrategyConfig.class);
    }

    private RunRecord backtest(LocalDate from, LocalDate to, ExecutionObserver observer) throws IOException {
        DataSet data = repository.load("rawdata", from, to);
        RunRecord r = engine.run(config(), data, RunMode.BACKTEST, from, to, observer, source);
        assertThat(r.status()).as(r.error()).isEqualTo(RunStatus.COMPLETED);
        return r;
    }

    private RunRecord backtest(LocalDate from, LocalDate to) throws IOException {
        return backtest(from, to, ExecutionObserver.NONE);
    }

    private RunRecord evaluate(LocalDate date, ObjectNode payload) throws IOException {
        payload.put("timestamp", date + " 16:20 ET");
        return engine.run(config(), List.of(new DataFile(null, payload)), RunMode.EVALUATION, null, null, source);
    }

    private static JsonNode session(RunRecord r, int index) {
        return r.details().path("sessions").path(index);
    }

    /** Holiday, observed holiday, exceptional closure and weekend. */
    @ParameterizedTest
    @ValueSource(strings = {"2030-01-21", "2027-07-05", "2025-01-09", "2030-01-19"})
    void aPopulatedNonTradingDayIsSkippedByABacktestAndRejectedByAnEvaluation(LocalDate date) throws IOException {
        calm(date.minusDays(7));
        calm(date);
        List<String> events = new ArrayList<>();

        RunRecord r = backtest(date, date, (type, data) -> events.add(type));

        assertThat(session(r, 0).path("outcome").asText()).isEqualTo("NON_TRADING_DAY_NOT_TRADED");
        assertThat(session(r, 0).has("state")).isFalse();
        assertThat(events).isEmpty();
        assertThat(r.details().path("trades")).isEmpty();
        assertThat(r.metrics().get("sessions")).isEqualTo(0);
        assertThat(r.metrics().get("trades")).isEqualTo(0);
        assertThat(r.metrics().get("netPnlTotal").doubleValue()).isZero();
        assertThat(r.metrics().get("daysSkipped")).isEqualTo(0);
        assertThat(r.warnings()).anyMatch(w -> w.contains("non-trading") && w.contains(date.toString()));
        assertThat(looked).isEmpty();

        assertThatThrownBy(() -> evaluate(date, days.day(date, 6000))).isInstanceOf(BadRequestException.class)
                .hasMessageContaining("not a trading session");
    }

    @Test
    void aClosedDayFileIsNeitherTradedNorUsed() throws IOException {
        calm(THURSDAY);
        write(FRIDAY, "{\"session\":\"closed\",\"reason\":\"" + "x".repeat(10_000) + "\"}");
        calm(TUESDAY);

        RunRecord r = backtest(FRIDAY, TUESDAY);

        assertThat(r.manifest().closedDates()).contains(FRIDAY);
        assertThat(r.details().path("sessions")).hasSize(1);
        assertThat(session(r, 0).path("previousSession").asText()).isEqualTo(THURSDAY.toString());
    }

    @ParameterizedTest
    @CsvSource({"true", "false"})
    void aFileOnAHolidayIsNotThePreviousSession(boolean insideTheRange) throws IOException {
        calm(FRIDAY);
        calm(TUESDAY);
        LocalDate from = insideTheRange ? HOLIDAY : TUESDAY;
        RunRecord without = backtest(TUESDAY, TUESDAY);
        write(HOLIDAY, days.day(HOLIDAY, 5990).toString());
        looked.clear();

        RunRecord with = backtest(from, TUESDAY);

        int traded = insideTheRange ? 1 : 0;
        assertThat(session(with, traded)).isEqualTo(session(without, 0));
        assertThat(session(with, traded).path("previousSession").asText()).isEqualTo(FRIDAY.toString());
        assertThat(with.details().path("trades")).isEqualTo(without.details().path("trades"));
        assertThat(with.metrics().get("sessions")).isEqualTo(1);
        assertThat(with.manifest().priorDataFiles()).extracting(f -> f.date()).containsExactly(FRIDAY);
        // the same warning as for a holiday without a file
        assertThat(with.warnings()).anyMatch(w -> w.contains("2030-01-22 used 2030-01-18"));
        assertThat(evaluate(TUESDAY, days.day(TUESDAY, 6000)).details().path("trades"))
                .isEqualTo(with.details().path("trades"));
    }

    @Test
    void aClosedDayFileOnAHolidayStaysSilent() throws IOException {
        calm(FRIDAY);
        write(HOLIDAY, "{\"session\":\"closed\"}");
        calm(TUESDAY);

        RunRecord r = backtest(TUESDAY, TUESDAY);

        assertThat(r.warnings()).noneMatch(w -> w.contains("without a usable file"));
        assertThat(r.manifest().priorDataFiles()).extracting(f -> f.date()).containsExactly(FRIDAY, HOLIDAY);
    }

    @Test
    void aMissingTradingSessionStillFallsBackInABacktestOnly() throws IOException {
        calm(THURSDAY); // Friday is missing
        write(HOLIDAY, days.day(HOLIDAY, 5990).toString());
        calm(TUESDAY);

        RunRecord r = backtest(TUESDAY, TUESDAY);

        assertThat(session(r, 0).path("previousSession").asText()).isEqualTo(THURSDAY.toString());
        assertThatThrownBy(() -> evaluate(TUESDAY, days.day(TUESDAY, 6000)))
                .hasMessageContaining("previous session 2030-01-18");
    }

    @Test
    void anEarlyCloseIsStillAPreviousSessionAndTheRangeGoesOn() throws IOException {
        LocalDate halfDay = LocalDate.of(2030, 11, 29);
        LocalDate thanksgiving = halfDay.minusDays(1);
        LocalDate monday = LocalDate.of(2030, 12, 2);
        calm(thanksgiving);
        ObjectNode early = days.day(halfDay, 6000);
        var candles = (com.fasterxml.jackson.databind.node.ArrayNode) early.path("market_data").path("spx")
                .path("candles_5m");
        while (candles.size() > 42) {
            candles.remove(candles.size() - 1);
        }
        write(halfDay, early.toString());
        calm(monday);

        RunRecord r = backtest(thanksgiving, monday);

        assertThat(session(r, 0).path("outcome").asText()).isEqualTo("NON_TRADING_DAY_NOT_TRADED");
        assertThat(session(r, 1).path("outcome").asText()).isEqualTo("EARLY_CLOSE_NOT_TRADED");
        assertThat(session(r, 2).path("previousSession").asText()).isEqualTo(halfDay.toString());
        assertThat(r.metrics().get("trades")).isEqualTo(1);
        assertThat(r.metrics().get("sessions")).isEqualTo(2);
    }

    /** A weekday the calendar trades, marked closed by a file of each size and shape. */
    @ParameterizedTest
    @CsvSource({"size,100", "size,4096", "size,4097", "size,1000000", "late-field,20000", "whitespace,20000"})
    void aClosedMarkerOfAnySizeRejectsAnEvaluationBeforeAnythingElseIsRead(String shape, int size) throws IOException {
        calm(FRIDAY);
        String marker = switch (shape) {
            case "late-field" -> "{\"reason\":\"" + "r".repeat(size) + "\",\"extra\":{\"session\":1},"
                    + "\"session\":\"closed\"}";
            case "whitespace" -> "  \n{" + " ".repeat(size) + "\"session\"" + "\n".repeat(size) + ": \"closed\" }\n";
            default -> {
                String start = "{\"session\":\"closed\",\"reason\":\"";
                yield start + "r".repeat(size - start.length() - 2) + "\"}";
            }
        };
        if (shape.equals("size")) {
            assertThat(marker).hasSize(size);
        }
        write(TUESDAY, marker);

        assertThatThrownBy(() -> evaluate(TUESDAY, days.day(TUESDAY, 6000))).isInstanceOf(BadRequestException.class)
                .hasMessageContaining("not a trading session");
        assertThat(looked).containsOnly(TUESDAY);
        assertThat(cache.size()).isZero();
    }

    @Test
    void aLargeOrdinaryTargetFileIsNotAMarker() throws IOException {
        calm(FRIDAY);
        ObjectNode ordinary = days.day(TUESDAY, 6000).put("padding", "p".repeat(100_000));
        ordinary.putObject("nested").put("session", "closed");
        write(TUESDAY, ordinary.toString());

        assertThat(repository.isClosed("rawdata", TUESDAY)).isFalse();
        RunRecord r = evaluate(TUESDAY, days.day(TUESDAY, 6000));
        assertThat(r.status()).as(r.error()).isEqualTo(RunStatus.COMPLETED);
        assertThat(session(r, 0).path("previousSession").asText()).isEqualTo(FRIDAY.toString());
    }

    @Test
    void streamingRecognitionAgreesWithTheRepositoryContract() throws IOException {
        for (String content : List.of("{\"session\":\"closed\"}", "{\"session\":\"open\"}", "{\"session\":true}",
                "{\"a\":{\"session\":\"closed\"}}", "[{\"session\":\"closed\"}]", "\"closed\"", "{}",
                "{\"session\":\"closed\",\"session\":\"open\"}", "{\"session\":\"closed\"} trailing")) {
            write(TUESDAY, content);
            boolean parsed = DataRepository.isClosedMarker(mapper.readTree(content));
            assertThat(repository.isClosed("rawdata", TUESDAY)).as(content).isEqualTo(parsed);
        }
        write(TUESDAY, "{\"session\":\"closed\", broken");
        assertThat(repository.isClosed("rawdata", TUESDAY)).isFalse();
        assertThat(repository.isClosed("rawdata", HOLIDAY)).isFalse();
    }
}
