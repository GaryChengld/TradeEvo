package com.tradeevo.strategies.odtespx;

import static com.tradeevo.strategies.odtespx.OdteFixtures.DATE;
import static com.tradeevo.strategies.odtespx.OdteFixtures.day;
import static com.tradeevo.strategies.odtespx.OdteFixtures.flatCandles;
import static com.tradeevo.strategies.odtespx.OdteFixtures.flatDay;
import static com.tradeevo.strategies.odtespx.OdteFixtures.flatPoints;
import static com.tradeevo.strategies.odtespx.OdteFixtures.parse;
import static com.tradeevo.strategies.odtespx.OdteFixtures.t;
import static org.assertj.core.api.Assertions.assertThat;

import java.time.LocalDate;
import java.time.LocalTime;
import java.util.ArrayList;
import java.util.List;
import java.util.Optional;

import org.junit.jupiter.api.Test;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.tradeevo.AppTestSupport;
import com.tradeevo.pricing.SpreadDirection;
import com.tradeevo.pricing.SpreadPricer;
import com.tradeevo.pricing.SpreadPricers;
import com.tradeevo.strategies.odtespx.SpreadPriceProbe.Request;
import com.tradeevo.strategies.odtespx.SpreadPriceProbe.Result;

class SpreadPriceProbeTest {

    /** A price that depends on SPX, VIX, time and strikes, so the step used is visible in the value. */
    static final SpreadPricer PRICER = (spx, vix, now, d, shortK, longK) ->
            spx / 10000 + vix / 100 + now.getMinute() / 1000.0 + Math.abs(longK - shortK) / 100
                    + (d == SpreadDirection.BEAR_CALL ? 0.001 : 0.002);

    static final String SETTINGS = "{'points':{'c':6,'p':2}}";

    static Request request(String time, String side) {
        return new Request("r", DATE, t(time), side, 6080, 6090);
    }

    @Test
    void reproducesEvaluatorEntryPrice() {
        ObjectNode file = flatDay();
        OdteSettings s = OdteFixtures.settings(SETTINGS);
        Evaluator evaluator = new Evaluator(EvaluatorEntryTest.rules("", ""), s,
                new StrikeSelector(s, PRICER, EvaluatorEntryTest.DELTAS), PRICER);
        Decision d = evaluator.evaluate(MarketView.at(parse(file), t("11:30"), s, EvaluatorEntryTest.CLOSE),
                TradingState.FLAT);
        assertThat(d.decision()).isEqualTo(Decision.OPEN);

        Result r = SpreadPriceProbe.priceOne(parse(file), s, PRICER, EvaluatorEntryTest.CLOSE,
                new Request("v3", DATE, t("11:30"), "CALL", d.candidate().shortStrike(), d.candidate().longStrike()),
                10);
        assertThat(r.reason()).isNull();
        assertThat(r.modelPrice()).isEqualTo(d.candidate().price());
        assertThat(r.step()).isEqualTo(t("11:30"));
        assertThat(r.gapMinutes()).isZero();
    }

    @Test
    void fillBetweenStepsUsesEarlierStep() {
        Result r = SpreadPriceProbe.priceOne(parse(flatDay()), OdteFixtures.settings(SETTINGS), PRICER,
                EvaluatorEntryTest.CLOSE, request("10:37", "PUT"), 10);
        assertThat(r.reason()).isNull();
        assertThat(r.step()).isEqualTo(t("10:35"));
        assertThat(r.gapMinutes()).isEqualTo(2);
        assertThat(r.spx()).isEqualTo(6000.0);
        assertThat(r.vix()).isEqualTo(20.0);
        assertThat(r.modelPrice()).isEqualTo(PRICER.price(6000, 20, t("10:35"), SpreadDirection.BULL_PUT, 6080, 6090));
    }

    @Test
    void staleStepsBeyondTenMinutesAreUnmatched() {
        ObjectNode file = day();
        flatCandles(file, "09:35", "10:10", 6000); // SPX stops at the bar labelled 10:10
        flatPoints(file, "09:30", "15:55", 20, 500);
        Result r = SpreadPriceProbe.priceOne(parse(file), OdteFixtures.settings(SETTINGS), PRICER,
                EvaluatorEntryTest.CLOSE, request("10:50", "CALL"), 10);
        assertThat(r.reason()).isEqualTo(SpreadPriceProbe.NO_VALID_STEP);
        assertThat(r.modelPrice()).isNull();
        assertThat(r.step()).isNull();
    }

    @Test
    void gapIsMeasuredInSeconds() {
        ObjectNode file = day();
        // the bar labelled 10:30 is the last; SPX age counts from the label (max 10), so 10:40 is the last valid step
        flatCandles(file, "09:35", "10:30", 6000);
        flatPoints(file, "09:30", "15:55", 20, 500);
        Result late = SpreadPriceProbe.priceOne(parse(file), OdteFixtures.settings(SETTINGS), PRICER,
                EvaluatorEntryTest.CLOSE, new Request("r", DATE, LocalTime.parse("10:50:40"), "CALL", 6080, 6090), 10);
        assertThat(late.reason()).isEqualTo(SpreadPriceProbe.NO_VALID_STEP); // 10 min 40 s after 10:40
        Result edge = SpreadPriceProbe.priceOne(parse(file), OdteFixtures.settings(SETTINGS), PRICER,
                EvaluatorEntryTest.CLOSE, new Request("r", DATE, LocalTime.parse("10:50:00"), "CALL", 6080, 6090), 10);
        assertThat(edge.step()).isEqualTo(t("10:40"));
        assertThat(edge.gapSeconds()).isEqualTo(600);
        Result within = SpreadPriceProbe.priceOne(parse(flatDay()), OdteFixtures.settings(SETTINGS), PRICER,
                EvaluatorEntryTest.CLOSE, new Request("r", DATE, LocalTime.parse("10:35:40"), "CALL", 6080, 6090), 10);
        assertThat(within.step()).isEqualTo(t("10:35"));
        assertThat(within.gapSeconds()).isEqualTo(40);
        assertThat(within.gapMinutes()).isZero();
    }

    @Test
    void refusesDatesAfterTo() {
        List<LocalDate> opened = new ArrayList<>();
        JsonNode config = AppTestSupport.json("{'settings':{'points':{}}}");
        SpreadPricers pricers = new SpreadPricers(AppTestSupport.PRICING_FILE, AppTestSupport.MAPPER);
        List<Result> out = SpreadPriceProbe.price(pricers, config.path("settings"), date -> {
            opened.add(date);
            return Optional.empty();
        }, LocalDate.of(2026, 11, 24), 10, List.of(
                new Request("late", LocalDate.of(2026, 11, 25), t("10:00"), "CALL", 6080, 6090),
                new Request("none", LocalDate.of(2026, 11, 24), t("10:00"), "CALL", 6080, 6090)));
        assertThat(out).extracting(Result::reason).containsExactly(SpreadPriceProbe.AFTER_TO, SpreadPriceProbe.NO_FILE);
        assertThat(opened).containsExactly(LocalDate.of(2026, 11, 24));
    }
}
