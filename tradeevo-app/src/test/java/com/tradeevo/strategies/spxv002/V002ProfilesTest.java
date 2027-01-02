package com.tradeevo.strategies.spxv002;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.LocalDate;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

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
import com.tradeevo.core.error.InvalidDataException;
import com.tradeevo.core.strategy.RunMode;
import com.tradeevo.core.strategy.StrategyConfig;
import com.tradeevo.pricing.SpreadPricers;
import com.tradeevo.service.Profiles;

/** The official V002 configuration, its profiles and the previous-session requirement. */
class V002ProfilesTest {

    private static final LocalDate TUESDAY = LocalDate.of(2030, 1, 8);
    private static final LocalDate MONDAY = LocalDate.of(2030, 1, 7);
    private static final LocalDate FRIDAY = LocalDate.of(2030, 1, 4);

    private final ObjectMapper mapper = new ObjectMapper().findAndRegisterModules();
    private final StrategyEngine engine = StrategyEngine.create(
            List.of(new V002Strategy(new SpreadPricers(AppTestSupport.PRICING_FILE, mapper))));
    private final V002StrategyTest days = new V002StrategyTest();
    private final Map<LocalDate, DataFile> stored = new HashMap<>();
    private final SessionSource source = (dataset, date) -> Optional.ofNullable(stored.get(date));

    private StrategyConfig official() throws IOException {
        return mapper.readValue(AppTestSupport.STRATEGIES.resolve("spx-v002/V002.json").toFile(), StrategyConfig.class);
    }

    private StrategyConfig official(String variant, String profile) throws IOException {
        StrategyConfig config = official();
        ObjectNode settings = (ObjectNode) config.settings();
        settings.put("variant", variant);
        return Profiles.select(with(config, settings), profile);
    }

    private static StrategyConfig with(StrategyConfig c, JsonNode settings) {
        return new StrategyConfig(c.id(), c.version(), c.description(), c.strategyClass(), c.dataset(), settings,
                c.rules());
    }

    private StrategyConfig plain(String settings) throws IOException {
        return with(official(), mapper.readTree(settings));
    }

    private DataFile store(LocalDate date, ObjectNode content) {
        DataFile file = new DataFile(date, content);
        stored.put(date, file);
        return file;
    }

    private DataFile calm(LocalDate date) {
        return store(date, days.day(date, 6000));
    }

    private RunRecord backtest(StrategyConfig config, LocalDate date) {
        RunRecord r = engine.run(config, List.of(new DataFile(date, days.day(date, 6000))), RunMode.BACKTEST, date, date,
                source);
        assertThat(r.status()).as(r.error()).isEqualTo(RunStatus.COMPLETED);
        return r;
    }

    private static ObjectNode asOf(ObjectNode payload, LocalDate date, String time) {
        return payload.put("timestamp", date + " " + time + " ET");
    }

    private static JsonNode trade(RunRecord r) {
        return r.details().path("trades").path(0);
    }

    @Test
    void theOfficialConfigDefaultsToA2AndAnExplicitProfileWins() throws IOException {
        calm(MONDAY);
        JsonNode byDefault = backtest(official(), TUESDAY).manifest().assumptions();
        assertThat(byDefault.path("strategyVersion").asText()).isEqualTo("V002");
        assertThat(byDefault.path("variant").asText()).isEqualTo("E0_H");
        assertThat(byDefault.path("profile").asText()).isEqualTo("A2");
        assertThat(byDefault.path("harvestEnabled").asBoolean(true)).isFalse();

        JsonNode a0 = backtest(Profiles.select(official(), "A0"), TUESDAY).manifest().assumptions();
        assertThat(a0.path("profile").asText()).isEqualTo("A0");
        assertThat(a0.path("harvestEnabled").asBoolean(false)).isTrue();
    }

    @Test
    void bothProfilesRunWithEveryVariantAndOnlyA0Harvests() throws IOException {
        calm(MONDAY);
        int harvested = 0;
        for (String variant : List.of("E0_H", "EP_H1", "EP_H2", "EP_H3")) {
            RunRecord a0 = backtest(official(variant, "A0"), TUESDAY);
            RunRecord a2 = backtest(official(variant, "A2"), TUESDAY);
            assertThat(a2.metrics().get("trades")).as(variant).isEqualTo(a0.metrics().get("trades"));
            for (String entry : List.of("side", "shortStrike", "longStrike", "entryTime", "entryCredit")) {
                assertThat(trade(a2).path(entry)).as(variant + " " + entry).isEqualTo(trade(a0).path(entry));
            }
            assertThat(trade(a2).path("exitReason").asText()).as(variant).isNotEqualTo("EXIT_HARVEST");
            if (trade(a0).path("exitReason").asText().equals("EXIT_HARVEST")) {
                harvested++;
            }
        }
        assertThat(harvested).isPositive();
    }

    @Test
    void anOmittedParameterBehavesAsProfileA0() throws IOException {
        calm(MONDAY);
        RunRecord omitted = backtest(plain("{\"variant\":\"EP_H1\"}"), TUESDAY);
        RunRecord explicit = backtest(plain("{\"variant\":\"EP_H1\",\"harvestEnabled\":true}"), TUESDAY);
        RunRecord disabled = backtest(plain("{\"variant\":\"EP_H1\",\"harvestEnabled\":false}"), TUESDAY);
        assertThat(omitted.manifest().assumptions().path("harvestEnabled").asBoolean(false)).isTrue();
        assertThat(omitted.manifest().assumptions().has("profile")).isFalse();
        assertThat(omitted.details()).isEqualTo(explicit.details());
        assertThat(trade(omitted).path("exitReason").asText()).isEqualTo("EXIT_HARVEST");
        assertThat(trade(disabled).path("exitReason").asText()).isNotEqualTo("EXIT_HARVEST");
    }

    @Test
    void invalidProfilesAndValuesAreRejected() throws IOException {
        assertThatThrownBy(() -> Profiles.select(official(), "A1")).isInstanceOf(BadRequestException.class)
                .hasMessageContaining("A1");
        assertThat(engine.validate(plain("{\"variant\":\"E0_H\",\"harvestEnabled\":\"no\"}")))
                .containsExactly("settings.harvestEnabled: must be true or false");
        assertThat(engine.validate(plain("{\"variant\":\"E0_H\",\"defaultProfile\":\"A2\"}")))
                .containsExactly("settings.defaultProfile: must name one of settings.profiles");
        assertThat(engine.validate(plain("{\"variant\":\"E0_H\",\"profiles\":{\"A0\":{}},\"profile\":\"A9\"}")))
                .containsExactly("settings.profile: must name one of settings.profiles");
        assertThat(engine.validate(plain("{\"variant\":\"E0_H\",\"harvestEnabled\":true,"
                + "\"profiles\":{\"A0\":{\"width\":5},\"A2\":{\"harvestEnabled\":0}}}"))).hasSize(3);
    }

    @Test
    void thePreviousSessionIsTheLatestEarlierFile() throws IOException {
        calm(FRIDAY);
        RunRecord weekend = backtest(official(), MONDAY);
        assertThat(weekend.manifest().priorDataFiles()).extracting(f -> f.date()).containsExactly(FRIDAY);
        assertThat(weekend.details().at("/sessions/0/previousSession").asText()).isEqualTo(FRIDAY.toString());
        assertThat(weekend.warnings()).noneMatch(w -> w.contains("without a file"));

        // a closed-day file is passed over silently
        LocalDate thursday = FRIDAY.minusDays(1);
        stored.clear();
        calm(thursday);
        store(FRIDAY, mapper.createObjectNode().put("session", "closed"));
        RunRecord closed = backtest(official(), MONDAY);
        assertThat(closed.details().at("/sessions/0/previousSession").asText()).isEqualTo(thursday.toString());
        assertThat(closed.warnings()).noneMatch(w -> w.contains("without a file"));

        // a date with no file is passed over too, and reported
        stored.remove(FRIDAY);
        RunRecord gap = backtest(official(), MONDAY);
        assertThat(gap.details().at("/sessions/0/previousSession").asText()).isEqualTo(thursday.toString());
        assertThat(gap.warnings()).anyMatch(w -> w.contains("2030-01-07 used 2030-01-03"));
    }

    private void assertSkipped(StrategyConfig config, String reason) {
        RunRecord r = backtest(config, TUESDAY);
        assertThat(r.metrics().get("daysSkipped")).isEqualTo(1);
        assertThat(r.metrics().get("trades")).isEqualTo(0);
        JsonNode session = r.details().path("sessions").path(0);
        assertThat(session.path("outcome").asText()).isEqualTo("SKIPPED_NO_PREVIOUS_SESSION");
        assertThat(session.path("reason").asText()).contains("2030-01-08", reason);
        assertThat(r.warnings()).anyMatch(w -> w.contains("skipped") && w.contains("2030-01-08"));
    }

    @Test
    void aBacktestSkipsADayWithoutAUsablePreviousSession() throws IOException {
        assertSkipped(official(), "is missing");

        ObjectNode gap = days.day(MONDAY, 6000);
        ((ArrayNode) gap.path("market_data").path("spx").path("candles_5m")).remove(10);
        store(MONDAY, gap);
        assertSkipped(official(), "10:20");

        store(MONDAY, mapper.createObjectNode());
        assertSkipped(official(), "previous session");
    }

    @Test
    void aSkippedDayDoesNotStopTheRange() throws IOException {
        // Monday has no previous session; Tuesday has Monday.
        RunRecord r = engine.run(official(), List.of(new DataFile(MONDAY, days.day(MONDAY, 6000)),
                new DataFile(TUESDAY, days.day(TUESDAY, 6000))), RunMode.BACKTEST, MONDAY, TUESDAY, source);
        assertThat(r.status()).as(r.error()).isEqualTo(RunStatus.COMPLETED);
        assertThat(r.metrics().get("daysSkipped")).isEqualTo(1);
        assertThat(r.metrics().get("trades")).isEqualTo(1);
        assertThat(trade(r).path("date").asText()).isEqualTo(TUESDAY.toString());
    }

    @Test
    void anEvaluationWithoutAPreviousSessionIsRejected() {
        assertThatThrownBy(() -> engine.run(official(), List.of(new DataFile(null, asOf(days.day(TUESDAY, 6000), TUESDAY, "16:20"))),
                RunMode.EVALUATION, null, null, source)).isInstanceOf(InvalidDataException.class)
                .hasMessageContaining("previous session 2030-01-07 required by 2030-01-08 is missing");
    }

    @Test
    void aMalformedFileOutsideTheRangeIsReportedAsSuchAndNoOlderSessionReplacesIt(@TempDir Path root)
            throws IOException {
        Path raw = Files.createDirectories(root.resolve("rawdata"));
        Files.writeString(raw.resolve(FRIDAY + ".json"), days.day(FRIDAY, 6000).toString());
        Files.writeString(raw.resolve(MONDAY + ".json"), "{not json");
        DataRepository repository = new DataRepository(root, mapper);

        LocalDate wednesday = TUESDAY.plusDays(1);
        RunRecord r = engine.run(official(), List.of(new DataFile(TUESDAY, days.day(TUESDAY, 6000)),
                new DataFile(wednesday, days.day(wednesday, 6000))), RunMode.BACKTEST, TUESDAY, wednesday, repository);

        assertThat(r.status()).as(r.error()).isEqualTo(RunStatus.COMPLETED);
        JsonNode first = r.details().path("sessions").path(0);
        assertThat(first.path("outcome").asText()).isEqualTo("SKIPPED_NO_PREVIOUS_SESSION");
        assertThat(first.path("reason").asText()).contains("2030-01-07", "is invalid", "not valid JSON")
                .doesNotContain("is missing");
        // the next day goes on
        assertThat(r.details().at("/sessions/1/previousSession").asText()).isEqualTo(TUESDAY.toString());
        assertThat(r.metrics().get("daysSkipped")).isEqualTo(1);

        assertThatThrownBy(() -> engine.run(official(),
                List.of(new DataFile(null, days.day(TUESDAY, 6000))), RunMode.EVALUATION, null, null, repository))
                .isInstanceOf(InvalidDataException.class).hasMessageContaining("not valid JSON");
        // inside the requested range the range itself is invalid input
        assertThatThrownBy(() -> repository.load("rawdata", FRIDAY, TUESDAY))
                .isInstanceOf(InvalidDataException.class).hasMessageContaining("not valid JSON");
    }

    @Test
    void aMissingOpeningBarIsAccepted() throws IOException {
        ObjectNode noOpening = days.day(MONDAY, 6000);
        ((ArrayNode) noOpening.path("market_data").path("spx").path("candles_5m")).remove(0);
        store(MONDAY, noOpening);
        backtest(official(), TUESDAY);

        ObjectNode halfDay = days.day(MONDAY, 6000);
        ArrayNode candles = (ArrayNode) halfDay.path("market_data").path("spx").path("candles_5m");
        while (candles.size() > 42) {
            candles.remove(candles.size() - 1);
        }
        store(MONDAY, halfDay);
        assertSkipped(official(), "incomplete");
    }

    @Test
    void thePreviousSessionIsPartOfTheDataHash() throws IOException {
        calm(MONDAY);
        RunRecord first = backtest(official(), TUESDAY);
        store(MONDAY, days.day(MONDAY, 5990));
        RunRecord second = backtest(official(), TUESDAY);
        assertThat(second.manifest().dataHash()).isNotEqualTo(first.manifest().dataHash());
        assertThat(second.manifest().dataFiles()).isEqualTo(first.manifest().dataFiles());
    }

    @Test
    void anEvaluationOfAFullDayMatchesItsBacktest() throws IOException {
        calm(MONDAY);
        for (String profile : List.of("A0", "A2")) {
            StrategyConfig config = official("EP_H1", profile);
            RunRecord evaluation = engine.run(config, List.of(new DataFile(null, asOf(days.day(TUESDAY, 6000), TUESDAY, "16:20"))),
                    RunMode.EVALUATION, null, null, source);
            assertThat(evaluation.status()).as(evaluation.error()).isEqualTo(RunStatus.COMPLETED);
            assertThat(evaluation.details()).isEqualTo(backtest(config, TUESDAY).details());
            assertThat(evaluation.manifest().assumptions().path("profile").asText()).isEqualTo(profile);
        }
    }

    @Test
    void anEvaluationOfAPartialDayStopsAtItsData() throws IOException {
        calm(MONDAY);
        ObjectNode partial = days.day(TUESDAY, 6000);
        ArrayNode candles = (ArrayNode) partial.path("market_data").path("spx").path("candles_5m");
        ArrayNode readings = (ArrayNode) partial.path("market_data").path("other_indexes_history");
        while (candles.size() > 50) {
            candles.remove(candles.size() - 1);
            readings.remove(readings.size() - 1);
        }
        asOf(partial, TUESDAY, "13:41");
        RunRecord r = engine.run(official("EP_H1", "A2"), List.of(new DataFile(null, partial)), RunMode.EVALUATION,
                null, null, source);
        assertThat(r.status()).as(r.error()).isEqualTo(RunStatus.COMPLETED);
        assertThat(trade(r).path("exitReason").asText()).as(r.details().toString()).isEqualTo("UNRESOLVED_IN_POSITION");
    }
}
