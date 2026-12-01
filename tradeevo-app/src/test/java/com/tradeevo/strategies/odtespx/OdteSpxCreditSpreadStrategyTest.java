package com.tradeevo.strategies.odtespx;

import static com.tradeevo.strategies.odtespx.OdteFixtures.candles;
import static com.tradeevo.strategies.odtespx.OdteFixtures.flatDay;
import static com.tradeevo.strategies.odtespx.OdteFixtures.history;
import static org.assertj.core.api.Assertions.assertThat;

import java.io.IOException;
import java.time.LocalDate;
import java.util.List;

import org.junit.jupiter.api.Test;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.tradeevo.AppTestSupport;
import com.tradeevo.core.data.DataFile;
import com.tradeevo.core.engine.RunRecord;
import com.tradeevo.core.engine.RunStatus;
import com.tradeevo.core.engine.StrategyEngine;
import com.tradeevo.core.strategy.RunMode;
import com.tradeevo.core.strategy.StrategyConfig;
import com.tradeevo.pricing.SpreadPricers;

class OdteSpxCreditSpreadStrategyTest {

    static final OdteSpxCreditSpreadStrategy STRATEGY =
            new OdteSpxCreditSpreadStrategy(new SpreadPricers(AppTestSupport.PRICING_FILE, AppTestSupport.MAPPER));
    static final StrategyEngine ENGINE = StrategyEngine.create(List.of(STRATEGY));

    static final java.nio.file.Path CONFIG =
            AppTestSupport.STRATEGIES.resolve("odte-spx-credit-spread").resolve("odte-spx-credit-spread.json");

    static StrategyConfig example(String asOf, boolean trace) {
        try {
            StrategyConfig c = AppTestSupport.MAPPER.readValue(CONFIG.toFile(), StrategyConfig.class);
            ObjectNode s = (ObjectNode) c.settingsOrEmpty();
            if (asOf != null) {
                s.put("asOf", asOf);
            }
            s.put("trace", trace);
            return new StrategyConfig(c.id(), null, c.description(), c.strategyClass(), c.dataset(), s, c.rules());
        } catch (IOException e) {
            throw new java.io.UncheckedIOException(e);
        }
    }

    private static RunRecord evaluate(ObjectNode day, String asOf) {
        return ENGINE.run(example(asOf, false), List.of(new DataFile(null, day)), RunMode.EVALUATION, null, null);
    }

    private static void position(ObjectNode day, String status, String type, String strike, int remaining,
            String entryTime) {
        day.withArray("positions").addObject().put("status", status).put("optionType", type).put("strike", strike)
                .put("quantityRemaining", remaining).put("quantityInitial", 1).put("entryPrice", 1.00)
                .put("entryTime", entryTime);
    }

    @Test
    void evaluationWithoutPositionReportsTheDecisionAndScores() {
        RunRecord r = evaluate(flatDay(), "11:30");
        assertThat(r.status()).as(r.error()).isEqualTo(RunStatus.COMPLETED);
        JsonNode d = r.details();
        assertThat(d.get("asOf").asText()).isEqualTo("11:30");
        assertThat(d.get("decision").asText()).isEqualTo("NO_TRADE");
        assertThat(d.get("reason").asText()).isEqualTo("BELOW_THRESHOLD");
        assertThat(d.get("callScore").asInt()).isEqualTo(1); // positive-gamma
        assertThat(d.get("putScore").asInt()).isEqualTo(2); // put-add-strong + positive-gamma
        assertThat(d.get("threshold").asInt()).isEqualTo(5);
        assertThat(d.get("items")).hasSize(11);
        assertThat(d.at("/items/0/rule").asText()).isEqualTo("call-below-vwap");
        assertThat(d.at("/items/0/result").asText()).isEqualTo("FALSE");
        assertThat(d.at("/items/0/points").asInt()).isEqualTo(2);
        assertThat(d.at("/dataQuality/add/status").asText()).isEqualTo("VALID");
        assertThat(d.at("/candidates/call/shortStrike").asDouble()).isGreaterThan(6000);
        assertThat(d.get("warnings").toString()).contains("prices and deltas are model estimates");
        assertThat(r.metrics().get("putScore").intValue()).isEqualTo(2);
        assertThat(r.manifest().assumptions().path("pricing").path("model").asText()).isEqualTo("black-scholes");
    }

    private static JsonNode item(JsonNode details, String rule) {
        for (JsonNode item : details.get("items")) {
            if (item.get("rule").asText().equals(rule)) {
                return item;
            }
        }
        throw new AssertionError("no item " + rule);
    }

    @Test
    void evaluationItemsExplainEachRuleResult() {
        JsonNode d = evaluate(flatDay(), "11:30").details();

        JsonNode vwap = item(d, "call-below-vwap");
        assertThat(vwap.get("action").asText()).isEqualTo("SCORE_CALL");
        assertThat(vwap.get("side").asText()).isEqualTo("call");
        assertThat(vwap.at("/condition/rule").asText()).isEqualTo("Compare");
        assertThat(vwap.at("/condition/params/field").asText()).isEqualTo("spxVsVwapPct");
        assertThat(vwap.at("/condition/params/operator").asText()).isEqualTo("<");
        assertThat(vwap.at("/facts/spxVsVwapPct").asDouble()).isEqualTo(d.at("/facts/spxVsVwapPct").asDouble());
        assertThat(vwap.get("matched").asBoolean()).isFalse();
        assertThat(vwap.get("earned").asInt()).isZero();
        assertThat(vwap.get("missingFacts")).isEmpty();
        assertThat(vwap.get("onUnknown").asText()).isEqualTo("NO_MATCH");

        JsonNode add = item(d, "put-add-strong");
        assertThat(add.get("result").asText()).isEqualTo("TRUE");
        assertThat(add.get("side").asText()).isEqualTo("put");
        assertThat(add.at("/facts/add").asDouble()).isEqualTo(d.at("/facts/add").asDouble());
        assertThat(add.get("earned").asInt()).isEqualTo(1);

        JsonNode exhaustion = item(d, "call-up-exhaustion");
        assertThat(exhaustion.get("facts").properties()).extracting(java.util.Map.Entry::getKey)
                .containsExactly("minutesSinceHigh", "rallyFromLowEm");

        assertThat(item(d, "positive-gamma").get("side").asText()).isEqualTo("both");
        int callEarned = 0;
        int putEarned = 0;
        for (JsonNode item : d.get("items")) {
            String side = item.get("side").asText();
            callEarned += side.equals("put") ? 0 : item.get("earned").asInt();
            putEarned += side.equals("call") ? 0 : item.get("earned").asInt();
        }
        assertThat(callEarned).isEqualTo(d.get("callScore").asInt());
        assertThat(putEarned).isEqualTo(d.get("putScore").asInt());
    }

    @Test
    void unknownItemsNameTheMissingFacts() {
        ObjectNode day = flatDay();
        history(day).removeAll(); // no VIX or ADD at all
        JsonNode add = item(evaluate(day, "11:30").details(), "put-add-strong");
        assertThat(add.get("result").asText()).isEqualTo("UNKNOWN");
        assertThat(add.get("matched").asBoolean()).isFalse();
        assertThat(add.get("earned").asInt()).isZero();
        assertThat(add.get("missingFacts")).extracting(JsonNode::asText).containsExactly("add");
        assertThat(add.at("/facts/add").isNull()).isTrue();
    }

    @Test
    void evaluationWithOpenPositionReturnsHoldOrClose() {
        ObjectNode day = flatDay();
        position(day, "OPEN", "PUT", "5940/5950", 1, "2026-04-02T10:25");
        RunRecord r = evaluate(day, "11:30");
        assertThat(r.status()).as(r.error()).isEqualTo(RunStatus.COMPLETED);
        JsonNode d = r.details();
        assertThat(d.get("decision").asText()).isIn("HOLD", "CLOSE");
        assertThat(d.get("side").asText()).isEqualTo("PUT");
        assertThat(d.at("/position/shortStrike").asDouble()).isEqualTo(5950);
        assertThat(d.at("/position/longStrike").asDouble()).isEqualTo(5940);
        double mark = d.get("markPrice").asDouble();
        assertThat(d.get("unrealizedPnl").asDouble()).isEqualTo((1.00 - (mark + 0.05)) * 100);
    }

    @Test
    void evaluationCountsClosedTradesTowardMaxEntries() {
        ObjectNode day = flatDay();
        position(day, "CLOSED", "CALL", "6090/6100", 0, "2026-04-02T10:25");
        JsonNode d = evaluate(day, "11:30").details();
        assertThat(d.get("decision").asText()).isEqualTo("NO_TRADE");
        assertThat(d.get("reason").asText()).isEqualTo("MAX_ENTRIES_REACHED");
    }

    @Test
    void evaluationAsOfDefaultsFromData() {
        ObjectNode day = flatDay();
        candles(day).removeIf(c -> c.get("t").asText().compareTo("11:25") > 0);
        history(day).removeIf(p -> p.get("time").asText().compareTo("11:30") > 0);
        OdteFixtures.point(day, "11:32", 20.0, 500.0);
        RunRecord r = evaluate(day, null);
        assertThat(r.details().get("asOf").asText()).isEqualTo("11:32"); // the latest of the two feeds
        assertThat(r.warnings()).anyMatch(w -> w.contains("settings.asOf not set") && w.contains("11:32"));
    }

    @Test
    void aStalledFeedIsStaleWithoutAsOf() {
        ObjectNode day = flatDay();
        candles(day).removeIf(c -> c.get("t").asText().compareTo("14:00") > 0);
        history(day).removeIf(p -> p.get("time").asText().compareTo("10:00") > 0);
        JsonNode d = evaluate(day, null).details();
        assertThat(d.get("asOf").asText()).isEqualTo("14:05");
        assertThat(d.at("/dataQuality/vix/status").asText()).isEqualTo("STALE");
        assertThat(d.get("decision").asText()).isEqualTo("NO_TRADE");
        assertThat(d.get("reason").asText()).startsWith("DATA_INSUFFICIENT");
    }

    @Test
    void evaluationIgnoresAPositionEnteredAfterAsOf() {
        ObjectNode day = flatDay();
        position(day, "OPEN", "PUT", "5940/5950", 1, "2026-04-02T11:00");
        JsonNode d = evaluate(day, "10:30").details();
        assertThat(d.get("decision").asText()).isIn("OPEN", "NO_TRADE");
        assertThat(d.has("position")).isFalse();
        assertThat(d.get("entriesToday").asInt()).isZero();
    }

    @Test
    void evaluationHoldsAPositionThatClosedAfterAsOf() {
        ObjectNode day = flatDay();
        position(day, "CLOSED", "PUT", "5940/5950", 0, "2026-04-02T10:25");
        ((ObjectNode) day.get("positions").get(0)).putArray("exits").addObject().put("exitQuantity", 1)
                .put("exitTime", "2026-04-02T12:00:00");
        JsonNode d = evaluate(day, "11:30").details();
        assertThat(d.get("decision").asText()).isIn("HOLD", "CLOSE");
        assertThat(d.at("/position/shortStrike").asDouble()).isEqualTo(5950);
    }

    @Test
    void malformedStrikeNamesThePosition() {
        ObjectNode day = flatDay();
        position(day, "OPEN", "PUT", "abc", 1, "2026-04-02T10:25");
        RunRecord r = evaluate(day, "11:30");
        assertThat(r.status()).isEqualTo(RunStatus.FAILED);
        assertThat(r.error()).contains("positions[0].strike");
    }

    @Test
    void backtestOverTwoDaysProducesMetricsDetailsAndAssumptions() {
        ObjectNode second = flatDay();
        ObjectNode bad = flatDay();
        position(bad, "CLOSED", "CALL", "abc", 0, "2026-04-03T10:25");
        position(second, "CLOSED", "CALL", "6090/6100", 0, "2026-04-02T10:25");
        List<DataFile> files = List.of(new DataFile(LocalDate.of(2026, 4, 2), second),
                new DataFile(LocalDate.of(2026, 4, 3), bad));
        RunRecord r = ENGINE.run(example(null, true), files, RunMode.BACKTEST, LocalDate.of(2026, 4, 2),
                LocalDate.of(2026, 4, 3));
        assertThat(r.status()).as(r.error()).isEqualTo(RunStatus.COMPLETED);
        assertThat(r.metrics()).containsKeys("trades", "netPnlTotal", "profitFactor", "stepsDataInsufficient");
        JsonNode d = r.details();
        assertThat(d.get("days")).hasSize(2);
        assertThat(d.at("/days/0/opened").asBoolean()).isFalse();
        assertThat(d.has("groups")).isTrue();
        assertThat(d.at("/dataQuality/walls/MISSING").asInt()).isEqualTo(70); // the 04-03 file's GEX is dated 04-02
        assertThat(d.get("trace")).hasSize(140);
        assertThat(d.get("realTrades")).hasSize(1);
        assertThat(d.at("/realTrades/0/strikes").asText()).isEqualTo("6090/6100");
        assertThat(d.at("/realTrades/0/modelPrice").isNumber()).isTrue();
        assertThat(r.warnings()).anyMatch(w -> w.startsWith("2026-04-03: positions[0].strike"));
        JsonNode a = r.manifest().assumptions();
        assertThat(a.get("candleRule").asText()).isEqualTo("t <= T - 5min");
        assertThat(a.get("commission").asDouble()).isZero();
        assertThat(a.get("commissionUnit").asText()).isEqualTo("per contract per leg per fill");
        assertThat(a.get("prices").asText()).isEqualTo("model estimates, not real fills");
        assertThat(a.at("/vixValidation/vixMin").asDouble()).isEqualTo(5);
        assertThat(a.at("/vixValidation/vixMax").asDouble()).isEqualTo(100);
        assertThat(a.at("/vixValidation/maxVixStepChange").asDouble()).isEqualTo(0.5);
    }

    @Test
    void backtestListsEveryRejectedVixPointAndCountsTheStepsThatSkippedOne() {
        ObjectNode day = flatDay();
        for (JsonNode p : history(day)) {
            if (p.get("time").asText().equals("12:00")) {
                ((ObjectNode) p).put("vix", 493.0);
            }
        }
        RunRecord r = ENGINE.run(example(null, true), List.of(new DataFile(LocalDate.of(2026, 4, 2), day)),
                RunMode.BACKTEST, LocalDate.of(2026, 4, 2), LocalDate.of(2026, 4, 2));
        assertThat(r.status()).as(r.error()).isEqualTo(RunStatus.COMPLETED);
        JsonNode d = r.details();
        assertThat(d.get("vixRejections")).hasSize(1);
        assertThat(d.at("/vixRejections/0/date").asText()).isEqualTo("2026-04-02");
        assertThat(d.at("/vixRejections/0/time").asText()).isEqualTo("12:00");
        assertThat(d.at("/vixRejections/0/value").asDouble()).isEqualTo(493.0);
        assertThat(d.at("/vixRejections/0/reference").asDouble()).isEqualTo(20.0);
        assertThat(d.at("/vixRejections/0/reason").asText()).isEqualTo("OUT_OF_RANGE");
        assertThat(d.at("/dataQuality/vix/REJECTED").asInt()).isEqualTo(1); // only the 12:00 step skips it
        assertThat(r.metrics().get("vixRejections").intValue()).isEqualTo(1);
        assertThat(r.metrics().get("stepsUsingEarlierVix").intValue()).isEqualTo(1);
        assertThat(r.metrics()).containsKeys("holdStepsUsingEarlierVix", "holdStepsDataInsufficient");
    }

    @Test
    void backtestReportsFactCoverageWithTraceOff() {
        RunRecord r = ENGINE.run(example(null, false), List.of(new DataFile(LocalDate.of(2026, 4, 2), flatDay())),
                RunMode.BACKTEST, LocalDate.of(2026, 4, 2), LocalDate.of(2026, 4, 2));
        assertThat(r.status()).as(r.error()).isEqualTo(RunStatus.COMPLETED);
        JsonNode d = r.details();
        assertThat(d.has("trace")).isFalse();
        JsonNode facts = d.at("/factCoverage/facts");
        for (String name : DiagnosticFacts.NAMES) {
            assertThat(facts.has(name)).as(name).isTrue();
        }
        assertThat(d.at("/factCoverage/trades/total").asInt()).isEqualTo(d.get("trades").size());
        assertThat(d.at("/factCoverage/facts/vixChange15mPct/entryWindow/total").asInt()).isPositive();
    }

    private static StrategyConfig withScenario(StrategyConfig base, String scenario) {
        ObjectNode s = (ObjectNode) base.settingsOrEmpty();
        if (scenario != null) {
            s.set("priceScenario", AppTestSupport.json(scenario));
        }
        return new StrategyConfig(base.id(), null, base.description(), base.strategyClass(), base.dataset(), s,
                base.rules());
    }

    @Test
    void assumptionsRecordThePriceScenarioOnlyWhenSet() {
        List<DataFile> files = List.of(new DataFile(LocalDate.of(2026, 4, 2), flatDay()));
        JsonNode plain = ENGINE.run(withScenario(example(null, false), null), files, RunMode.BACKTEST,
                LocalDate.of(2026, 4, 2), LocalDate.of(2026, 4, 2)).manifest().assumptions();
        RunRecord r = ENGINE.run(withScenario(example(null, false), "{'entryMultiplier':0.6,'markMultiplier':1.2}"),
                files, RunMode.BACKTEST, LocalDate.of(2026, 4, 2), LocalDate.of(2026, 4, 2));
        assertThat(r.status()).as(r.error()).isEqualTo(RunStatus.COMPLETED);
        JsonNode scenario = r.manifest().assumptions();
        assertThat(plain.has("priceScenario")).isFalse();
        assertThat(scenario.at("/priceScenario/entryMultiplier").asDouble()).isEqualTo(0.6);
        assertThat(scenario.at("/priceScenario/markMultiplier").asDouble()).isEqualTo(1.2);
        assertThat(scenario.get("priceScenario").size()).isEqualTo(2);
        assertThat(scenario.get("pricingHash").asText()).isEqualTo(plain.get("pricingHash").asText());
    }

    @Test
    void evaluationRejectsPriceScenario() {
        RunRecord r = ENGINE.run(withScenario(example("11:30", false),
                "{'entryMultiplier':0.6,'markMultiplier':1.2}"), List.of(new DataFile(null, flatDay())),
                RunMode.EVALUATION, null, null);
        assertThat(r.status()).isEqualTo(RunStatus.FAILED);
        assertThat(r.error()).contains("settings.priceScenario: backtest only");
    }
}
