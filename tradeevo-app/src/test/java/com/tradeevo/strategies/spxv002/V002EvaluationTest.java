package com.tradeevo.strategies.spxv002;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.LocalDate;
import java.time.LocalTime;
import java.util.ArrayList;
import java.util.List;
import java.util.Optional;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.tradeevo.AppTestSupport;
import com.tradeevo.core.data.DataFile;
import com.tradeevo.core.data.DataRepository;
import com.tradeevo.core.data.SessionSource;
import com.tradeevo.core.engine.RunRecord;
import com.tradeevo.core.engine.RunStatus;
import com.tradeevo.core.engine.StrategyEngine;
import com.tradeevo.core.error.BadRequestException;
import com.tradeevo.core.strategy.RunMode;
import com.tradeevo.core.strategy.StrategyConfig;
import com.tradeevo.pricing.SpreadPricers;
import com.tradeevo.service.Profiles;

/** Evaluations as of an instant, on trading days only, with session times from the market calendar. */
class V002EvaluationTest {

    private static final LocalDate MONDAY = LocalDate.of(2030, 1, 7);
    private static final LocalDate TUESDAY = LocalDate.of(2030, 1, 8);

    @TempDir
    Path root;

    private final ObjectMapper mapper = new ObjectMapper().findAndRegisterModules();
    private final V002StrategyTest days = new V002StrategyTest();
    private final PreviousSessionLevels cache = new PreviousSessionLevels();
    private final StrategyEngine engine = StrategyEngine.create(
            List.of(new V002Strategy(new SpreadPricers(AppTestSupport.PRICING_FILE, mapper), cache)));
    private final List<LocalDate> asked = new ArrayList<>();
    private SessionSource source;

    @BeforeEach
    void setUp() throws IOException {
        Files.createDirectories(root.resolve("rawdata"));
        DataRepository repository = new DataRepository(root, mapper);
        source = new SessionSource() {
            @Override
            public Optional<DataFile> find(String dataset, LocalDate date) {
                asked.add(date);
                return repository.find(dataset, date);
            }

            @Override
            public Optional<Stamp> stamp(String dataset, LocalDate date) {
                asked.add(date);
                return repository.stamp(dataset, date);
            }
        };
        write(MONDAY, days.day(MONDAY, 6000).toString());
    }

    private void write(LocalDate date, String content) throws IOException {
        Files.writeString(root.resolve("rawdata/" + date + ".json"), content);
    }

    private StrategyConfig config(String profile) throws IOException {
        ObjectNode file = (ObjectNode) mapper.readTree(AppTestSupport.STRATEGIES.resolve("spx-v002/V002.json").toFile());
        ((ObjectNode) file.get("settings")).put("variant", "EP_H1");
        return Profiles.select(mapper.treeToValue(file, StrategyConfig.class), profile);
    }

    private RunRecord evaluate(String profile, ObjectNode payload, String timestamp) throws IOException {
        payload.put("timestamp", timestamp);
        RunRecord r = engine.run(config(profile), List.of(new DataFile(null, payload)), RunMode.EVALUATION, null, null,
                source);
        assertThat(r.status()).as(r.error()).isEqualTo(RunStatus.COMPLETED);
        return r;
    }

    private RunRecord at(String profile, String time) throws IOException {
        return evaluate(profile, days.day(TUESDAY, 6000), TUESDAY + " " + time + " ET");
    }

    private static JsonNode trade(RunRecord r) {
        return r.details().path("trades").path(0);
    }

    private static String exit(RunRecord r) {
        return trade(r).path("exitReason").asText();
    }

    /** The wall-clock time a second either side of {@code time}. */
    private static String shift(String time, int seconds) {
        return LocalTime.parse(time).plusSeconds(seconds).format(java.time.format.DateTimeFormatter.ofPattern("HH:mm:ss"));
    }

    @Test
    void nothingAfterTheTimestampIsProcessedEvenWithTheWholeDayInTheRequest() throws IOException {
        RunRecord whole = at("A0", "16:20");
        String entry = trade(whole).path("entryTime").asText();
        String closed = trade(whole).path("closedAt").asText();
        assertThat(exit(whole)).isEqualTo("EXIT_HARVEST");

        RunRecord morning = at("A0", "10:00");
        assertThat(morning.details().path("trades")).isEmpty();
        assertThat(morning.manifest().assumptions().path("evaluationAsOf").asText()).isEqualTo("2030-01-08T15:00:00Z");

        // the order is decided at the entry time and filled later
        assertThat(at("A0", shift(entry, -1)).details().path("trades")).isEmpty();
        assertThat(at("A0", shift(entry, 0)).details().path("trades")).isEmpty();
        assertThat(exit(at("A0", shift(closed, -1)))).startsWith("UNRESOLVED_");
        RunRecord after = at("A0", shift(closed, 0));
        assertThat(exit(after)).isEqualTo("EXIT_HARVEST");
        assertThat(trade(after)).isEqualTo(trade(whole));
    }

    @Test
    void whatIsAvailableAfterTheTimestampChangesNothing() throws IOException {
        ObjectNode future = days.day(TUESDAY, 6000);
        for (JsonNode row : future.path("market_data").path("spx").path("candles_5m")) {
            if (row.path("t").asText().compareTo("12:00") >= 0) {
                ((ObjectNode) row).put("h", 6200).put("l", 5800).put("c", 6100);
            }
        }
        for (JsonNode row : future.path("market_data").path("other_indexes_history")) {
            if (row.path("time").asText().compareTo("12:00") >= 0) {
                ((ObjectNode) row).put("vix", 70.0).put("add", 2500);
            }
        }
        RunRecord plain = at("A2", "12:00");
        RunRecord changed = evaluate("A2", future, TUESDAY + " 12:00 ET");
        assertThat(changed.details()).isEqualTo(plain.details());
        assertThat(changed.metrics()).isEqualTo(plain.metrics());
    }

    @Test
    void anObservationIsNotUsedBeforeItsModeledAvailability() throws IOException {
        // the 09:30 bar ends 09:35 and is available 09:35:30; the reading labelled 09:34 at 09:35:30
        ObjectNode broken = days.day(TUESDAY, 6000);
        ((ObjectNode) broken.path("market_data").path("other_indexes_history").get(0)).put("vix", 1000.0);
        assertThat(evaluate("A2", broken.deepCopy(), TUESDAY + " 09:35:29 ET").metrics().get("vixRejections"))
                .isEqualTo(0);
        assertThat(evaluate("A2", broken, TUESDAY + " 09:35:30 ET").metrics().get("vixRejections")).isEqualTo(1);
    }

    @Test
    void feedsMayEndAtDifferentTimes() throws IOException {
        ObjectNode uneven = days.day(TUESDAY, 6000);
        ArrayNode candles = (ArrayNode) uneven.path("market_data").path("spx").path("candles_5m");
        while (candles.size() > 50) {
            candles.remove(candles.size() - 1);
        }
        // up to the last bar it makes no difference that readings go on
        assertThat(evaluate("A2", uneven.deepCopy(), TUESDAY + " 13:41 ET").details())
                .isEqualTo(at("A2", "13:41").details());
        // beyond it the missing bars are missing, as they would be in a live feed
        RunRecord later = evaluate("A2", uneven, TUESDAY + " 14:30 ET");
        assertThat(exit(later)).as(later.details().toString()).isNotBlank().isNotEqualTo("UNRESOLVED_IN_POSITION");
    }

    /** A day whose position cannot be marked after the entry, so it is held to the settlement. */
    private ObjectNode held() {
        ObjectNode payload = days.day(TUESDAY, 6000);
        ArrayNode readings = (ArrayNode) payload.path("market_data").path("other_indexes_history");
        for (int i = 39; i < readings.size(); i++) {
            ((ObjectNode) readings.get(i)).put("vix", 1000.0);
        }
        return payload;
    }

    @Test
    void theSettlementNeedsATimestampAtWhichTheClosingBarIsAvailable() throws IOException {
        // the completed snapshot carries the whole day, but its closing bar is available at 16:00:30
        assertThat(exit(evaluate("A2", held(), TUESDAY + " 16:00 ET"))).startsWith("UNRESOLVED_");
        assertThat(exit(evaluate("A2", held(), TUESDAY + " 16:00:29 ET"))).startsWith("UNRESOLVED_");
        RunRecord settled = evaluate("A2", held(), TUESDAY + " 16:20 ET");
        assertThat(exit(settled)).isEqualTo("EXIT_TIME_SETTLED");
        assertThat(evaluate("A2", held(), TUESDAY + " 23:00 ET").details()).isEqualTo(settled.details());
    }

    @Test
    void repeatedRequestsAreIsolatedFromEachOther() throws IOException {
        RunRecord first = at("A0", "12:00");
        at("A0", "16:20");
        at("A2", "10:00");
        RunRecord again = at("A0", "12:00");
        assertThat(again.details()).isEqualTo(first.details());
        assertThat(again.manifest()).isEqualTo(first.manifest());
    }

    @Test
    void isoTimestampsAreAcceptedAndADateAloneIsNot() throws IOException {
        assertThat(evaluate("A2", days.day(TUESDAY, 6000), "2030-01-08T17:00:00Z").details())
                .isEqualTo(at("A2", "12:00").details());
        for (String bad : List.of("2030-01-08", "2030-01-08 16:00", "2030-02-30 12:00 ET", "")) {
            assertThatThrownBy(() -> evaluate("A2", days.day(TUESDAY, 6000), bad))
                    .isInstanceOf(BadRequestException.class).hasMessageContaining("data.timestamp");
        }
    }

    @ParameterizedTest
    @CsvSource({"2030-01-05, weekend", "2030-01-01, holiday", "2030-01-21, holiday", "2027-07-05, observed",
            "2027-12-24, observed", "2025-01-09, exceptional closure"})
    void aNonTradingDayIsRejectedBeforeAnythingEarlierIsLookedAt(String date, String why) throws IOException {
        assertThatThrownBy(() -> evaluate("A2", days.day(LocalDate.parse(date), 6000), date + " 12:00 ET"))
                .isInstanceOf(BadRequestException.class).hasMessageContaining("not a trading session");
        assertThat(asked).allMatch(LocalDate.parse(date)::equals);
        assertThat(cache.size()).isZero();
    }

    @Test
    void aClosedDayMarkerRejectsTheTargetDay() throws IOException {
        write(TUESDAY, "{\"session\":\"closed\"}");
        assertThatThrownBy(() -> at("A2", "12:00")).hasMessageContaining("not a trading session");
        assertThat(cache.size()).isZero();

        ObjectNode marker = mapper.createObjectNode().put("session", "closed");
        Files.delete(root.resolve("rawdata/" + TUESDAY + ".json"));
        assertThatThrownBy(() -> evaluate("A2", marker, TUESDAY + " 12:00 ET"))
                .hasMessageContaining("not a trading session");
    }

    @Test
    void aDateBeforeTheCalendarIsRejected() {
        assertThatThrownBy(() -> evaluate("A2", days.day(LocalDate.of(2021, 12, 30), 6000), "2021-12-30 12:00 ET"))
                .isInstanceOf(BadRequestException.class).hasMessageContaining("2022-01-01");
    }

    @ParameterizedTest
    @CsvSource({"2026-11-27", "2026-12-24", "2028-07-03", "2029-12-24"})
    void anEarlyCloseSessionIsValidNotTradedAndEndsAtOneForTheNextDay(LocalDate early) throws IOException {
        RunRecord target = evaluate("A2", days.day(early, 6000), early + " 12:00 ET");
        assertThat(target.details().at("/sessions/0/outcome").asText()).isEqualTo("EARLY_CLOSE_NOT_TRADED");

        ObjectNode halfDay = days.day(early, 6000);
        ArrayNode candles = (ArrayNode) halfDay.path("market_data").path("spx").path("candles_5m");
        while (candles.size() > 42) {
            candles.remove(candles.size() - 1);
        }
        write(early, halfDay.toString());
        LocalDate next = early.plusDays(1);
        while (!com.tradeevo.market.NyseCalendar.isTradingDay(next)) {
            next = next.plusDays(1);
        }
        RunRecord following = evaluate("A2", days.day(next, 6000), next + " 16:20 ET");
        assertThat(following.details().at("/sessions/0/previousSession").asText()).isEqualTo(early.toString());

        RunRecord backtest = engine.run(config("A2"), List.of(new DataFile(next, days.day(next, 6000))),
                RunMode.BACKTEST, next, next, source);
        assertThat(backtest.details()).isEqualTo(following.details());
    }
}
