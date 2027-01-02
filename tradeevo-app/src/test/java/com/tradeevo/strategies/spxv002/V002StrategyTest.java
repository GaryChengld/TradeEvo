package com.tradeevo.strategies.spxv002;

import static org.assertj.core.api.Assertions.assertThat;

import java.time.LocalDate;
import java.time.LocalTime;
import java.util.ArrayList;
import java.util.List;
import java.util.Optional;

import org.junit.jupiter.api.Test;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.tradeevo.AppTestSupport;
import com.tradeevo.core.data.DataFile;
import com.tradeevo.core.data.SessionSource;
import com.tradeevo.core.engine.RunRecord;
import com.tradeevo.core.engine.RunStatus;
import com.tradeevo.core.engine.StrategyEngine;
import com.tradeevo.core.strategy.RunMode;
import com.tradeevo.core.strategy.StrategyConfig;
import com.tradeevo.pricing.SpreadPricers;

/** The V002 backtest adapter over synthetic days. */
class V002StrategyTest {

    private final ObjectMapper mapper = new ObjectMapper().findAndRegisterModules();
    private final StrategyEngine engine = StrategyEngine.create(
            List.of(new V002Strategy(new SpreadPricers(AppTestSupport.PRICING_FILE, mapper))));

    private StrategyConfig config(String settings) throws Exception {
        return mapper.readValue("{\"id\":\"v002\",\"strategyClass\":\"" + V002Strategy.class.getName()
                + "\",\"dataset\":\"rawdata\",\"settings\":" + settings + "}", StrategyConfig.class);
    }

    /** A flat, calm day with a shallow morning range, so that V002 sells one spread and holds it to the close. */
    ObjectNode day(LocalDate date, double finalClose) {
        return day(date, finalClose, 4);
    }

    /** {@code stamp}: minutes after each bar's start at which its VIX and ADD readings are labelled. */
    private ObjectNode day(LocalDate date, double finalClose, int stamp) {
        ObjectNode root = mapper.createObjectNode().put("timestamp", date + " 16:00 ET");
        ObjectNode market = root.putObject("market_data");
        ArrayNode candles = market.putObject("spx").putArray("candles_5m");
        ArrayNode history = market.putArray("other_indexes_history");
        for (int slot = 1; slot <= 78; slot++) {
            LocalTime start = LocalTime.of(9, 30).plusMinutes(5L * (slot - 1));
            double close = slot == 78 ? finalClose : 6000;
            candles.addObject().put("t", start.toString()).put("o", 6000).put("h", 6000).put("l", Math.min(5975, close))
                    .put("c", close);
            history.addObject().put("time", start.plusMinutes(stamp).toString()).put("vix", 30.0)
                    .put("add", slot == 1 ? -1000 : slot == 2 ? -500 : slot % 2 == 0 ? -750 : -760);
        }
        return root;
    }

    /** The same calm day for any earlier date that is asked for. */
    SessionSource previousSessions() {
        return (dataset, date) -> Optional.of(new DataFile(date, day(date, 6000)));
    }

    private RunRecord run(StrategyConfig config, List<DataFile> files) {
        RunRecord r = engine.run(config, files, RunMode.BACKTEST, files.getFirst().date(), files.getLast().date(),
                previousSessions());
        assertThat(r.status()).as(r.error()).isEqualTo(RunStatus.COMPLETED);
        return r;
    }

    @Test
    void sellsASpreadAndTakesProfitAtTheTarget() throws Exception {
        LocalDate d1 = LocalDate.of(2030, 1, 7);
        RunRecord r = run(config("{\"variant\":\"EP_H1\"}"), List.of(new DataFile(d1, day(d1, 6000))));

        JsonNode trade = r.details().path("trades").path(0);
        assertThat(r.details().path("trades")).as(r.details().path("sessions").toString()).hasSize(1);
        assertThat(trade.path("side").asText()).isEqualTo("BEAR_CALL");
        assertThat(trade.path("exitReason").asText()).isEqualTo("EXIT_HARVEST");
        assertThat(trade.path("shortStrike").toString()).matches("\\d+");
        // four filled contract legs at the default 1.50 each
        assertThat(trade.path("netPnl").asDouble()).isEqualTo(trade.path("grossPnl").asDouble() - 6.0);
        assertThat(r.metrics().get("netPnlTotal").doubleValue()).isEqualTo(trade.path("netPnl").asDouble());
        assertThat(r.metrics().get("unresolved")).isEqualTo(0);
    }

    @Test
    void aPositionThatCannotBeMarkedIsSettledAgainstTheFinalClose() throws Exception {
        LocalDate d1 = LocalDate.of(2030, 1, 7);
        ObjectNode held = day(d1, 6000);
        ArrayNode readings = (ArrayNode) held.path("market_data").path("other_indexes_history");
        // an implausible VIX after the entry is rejected, so no further leg prices exist
        for (int i = 39; i < readings.size(); i++) {
            ((ObjectNode) readings.get(i)).put("vix", 1000.0);
        }
        RunRecord r = run(config("{\"variant\":\"EP_H1\"}"), List.of(new DataFile(d1, held)));

        JsonNode trade = r.details().path("trades").path(0);
        assertThat(trade.path("exitReason").asText()).as(trade.toString()).isEqualTo("EXIT_TIME_SETTLED");
        assertThat(trade.path("settlement").asText()).isEqualTo("FINAL_SPX_CLOSE_PROXY");
        assertThat(trade.path("settlementSpot").asDouble()).isEqualTo(6000);
        assertThat(trade.path("grossPnl").asDouble()).isEqualTo(trade.path("entryCredit").asDouble() * 100);
        // only the two entry legs pay fees
        assertThat(trade.path("netPnl").asDouble()).isEqualTo(trade.path("grossPnl").asDouble() - 3.0);
        assertThat(r.metrics().get("vixRejections").intValue()).isPositive();
    }

    @Test
    void addReadingsStampedOnTheBarEndNeverCountForTheParticipationVariants() throws Exception {
        LocalDate d1 = LocalDate.of(2030, 1, 7);
        List<DataFile> files = List.of(new DataFile(d1, day(d1, 6000, 5)));
        for (String variant : List.of("EP_H1", "EP_H2", "EP_H3")) {
            assertThat(run(config("{\"variant\":\"" + variant + "\"}"), files).metrics().get("trades"))
                    .as(variant).isEqualTo(0);
        }
        assertThat(run(config("{\"variant\":\"E0_H\"}"), files).metrics().get("trades")).isEqualTo(1);
    }

    @Test
    void theSameInputsGiveTheSameResult() throws Exception {
        LocalDate d1 = LocalDate.of(2030, 1, 7);
        List<DataFile> files = List.of(new DataFile(d1, day(d1, 6000)),
                new DataFile(d1.plusDays(1), day(d1.plusDays(1), 6000)));
        StrategyConfig config = config("{\"variant\":\"E0_H\",\"feePerContractLeg\":0}");
        RunRecord first = run(config, files);
        RunRecord second = run(config, files);
        assertThat(first.details()).isEqualTo(second.details());
        assertThat(first.metrics()).isEqualTo(second.metrics());
        assertThat(first.details().path("sessions")).hasSize(2);
    }

    @Test
    void anUnreadableDayIsReportedAndNotTraded() throws Exception {
        LocalDate d1 = LocalDate.of(2030, 1, 7);
        RunRecord r = run(config("{\"variant\":\"EP_H1\"}"),
                List.of(new DataFile(d1, mapper.createObjectNode())));
        assertThat(r.details().path("dataErrors")).hasSize(1);
        assertThat(r.metrics().get("trades")).isEqualTo(0);
    }

    @Test
    void theExampleConfigIsValid() throws Exception {
        StrategyConfig example = mapper.readValue(
                AppTestSupport.STRATEGIES.resolve("spx-v002/V002.json").toFile(), StrategyConfig.class);
        assertThat(engine.validate(example)).isEmpty();
    }

    @Test
    void theConfigSelectsOnlyWhatCanVary() throws Exception {
        assertThat(engine.validate(config("{\"variant\":\"EP_F\",\"width\":5}")))
                .anyMatch(e -> e.startsWith("settings.variant"))
                .anyMatch(e -> e.startsWith("settings.width"));
        assertThat(engine.validate(config("{\"variant\":\"EP_H2\",\"earlyCloseDates\":[\"2030-01-01\"]}"))).isEmpty();
    }
}
