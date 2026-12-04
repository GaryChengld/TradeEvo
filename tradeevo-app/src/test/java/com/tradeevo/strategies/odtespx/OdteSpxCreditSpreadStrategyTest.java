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
    void realTimeIgnoresClosedRealTradesForEntry() {
        ObjectNode day = flatDay();
        position(day, "CLOSED", "CALL", "6090/6100", 0, "2026-04-02T10:25");
        JsonNode d = evaluate(day, "11:30").details();
        assertThat(d.get("decision").asText()).isIn("OPEN", "NO_TRADE");
        assertThat(d.has("position")).isFalse();
        assertThat(d.path("reason").asText("")).isNotEqualTo("MAX_ENTRIES_REACHED");
        assertThat(d.has("entriesToday")).isFalse();
    }

    @Test
    void realTimeStateIsTheOpenOneOfTwoTradesToday() {
        ObjectNode day = flatDay();
        position(day, "CLOSED", "CALL", "6090/6100", 0, "2026-04-02T10:25");
        position(day, "OPEN", "PUT", "5940/5950", 1, "2026-04-02T11:00");
        JsonNode d = evaluate(day, "11:30").details();
        assertThat(d.get("decision").asText()).isIn("HOLD", "CLOSE");
        assertThat(d.at("/position/shortStrike").asDouble()).isEqualTo(5950);
    }

    @Test
    void backtestIgnoresWrongTypePositions() {
        ObjectNode day = flatDay();
        day.put("positions", "not an array");
        RunRecord r = ENGINE.run(example(null, false), List.of(new DataFile(LocalDate.of(2026, 4, 2), day)),
                RunMode.BACKTEST, LocalDate.of(2026, 4, 2), LocalDate.of(2026, 4, 2));
        assertThat(r.status()).as(r.error()).isEqualTo(RunStatus.COMPLETED);
        assertThat(r.warnings()).noneMatch(w -> w.contains("positions"));
    }

    @Test
    void realTimePositionsOfWrongTypeFail() {
        ObjectNode day = flatDay();
        day.putObject("positions").put("optionType", "PUT");
        RunRecord r = evaluate(day, "11:30");
        assertThat(r.status()).isEqualTo(RunStatus.FAILED);
        assertThat(r.error()).contains("positions: must be an array");
    }

    @Test
    void realTimeEmptyPositionsIsNoPosition() {
        ObjectNode day = flatDay();
        day.putArray("positions");
        RunRecord r = evaluate(day, "11:30");
        assertThat(r.status()).isEqualTo(RunStatus.COMPLETED);
        assertThat(r.details().has("position")).isFalse();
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
        assertThat(d.has("entriesToday")).isFalse();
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
        assertThat(d.has("realTrades")).isFalse(); // the backtest ignores real trades
        assertThat(r.warnings()).noneMatch(w -> w.contains("positions")); // the bad file's positions are not read
        r.ruleStats().forEach((name, c) -> assertThat(c.matched() + c.notMatched() + c.unknown())
                .as(name).isEqualTo(140)); // one evaluation per replay step, none for real trades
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
    void defaultDecisionJsonHasNoConfirmationKey() {
        assertThat(evaluate(flatDay(), "11:30").details().has("confirmation")).isFalse();
        RunRecord r = ENGINE.run(example(null, true), List.of(new DataFile(LocalDate.of(2026, 4, 2), flatDay())),
                RunMode.BACKTEST, LocalDate.of(2026, 4, 2), LocalDate.of(2026, 4, 2));
        assertThat(r.details().get("trace")).isNotEmpty();
        for (JsonNode entry : r.details().get("trace")) {
            assertThat(entry.has("confirmation")).isFalse();
        }
        Decision withConfirmation = new Decision(java.time.LocalTime.of(10, 0), Decision.NO_TRADE, null, null, 0, 0,
                java.util.Map.of(), "AWAITING_CONFIRMATION", List.of(), java.util.Map.of(), java.util.Map.of(),
                java.util.Map.of(), null, new Decision.Confirmation(1, 2, "CALL", "PENDING", null));
        JsonNode traced = ResultJson.trace(withConfirmation, LocalDate.of(2026, 4, 2));
        assertThat(traced.at("/confirmation/confirmationCount").asInt()).isEqualTo(1);
        assertThat(traced.at("/confirmation/requiredConfirmationSteps").asInt()).isEqualTo(2);
        assertThat(traced.at("/confirmation/pendingEntryDirection").asText()).isEqualTo("CALL");
        assertThat(traced.at("/confirmation/confirmationStatus").asText()).isEqualTo("PENDING");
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
    void assumptionsRecordTheStopTriggerOnlyWhenNotMark() {
        List<DataFile> files = List.of(new DataFile(LocalDate.of(2026, 4, 2), flatDay()));
        JsonNode plain = ENGINE.run(withScenario(example(null, false), null), files, RunMode.BACKTEST,
                LocalDate.of(2026, 4, 2), LocalDate.of(2026, 4, 2)).manifest().assumptions();
        StrategyConfig base = withScenario(example(null, false), null);
        ObjectNode settings = ((ObjectNode) base.settingsOrEmpty()).deepCopy();
        settings.put("stopTrigger", "STRIKE_TOUCH");
        RunRecord r = ENGINE.run(new StrategyConfig(base.id(), null, base.description(), base.strategyClass(),
                base.dataset(), settings, base.rules()), files, RunMode.BACKTEST, LocalDate.of(2026, 4, 2),
                LocalDate.of(2026, 4, 2));
        assertThat(r.status()).as(r.error()).isEqualTo(RunStatus.COMPLETED);
        assertThat(plain.has("stopTrigger")).isFalse();
        assertThat(r.manifest().assumptions().get("stopTrigger").asText()).isEqualTo("STRIKE_TOUCH");
    }

    @Test
    void evaluationRejectsPriceScenario() {
        RunRecord r = ENGINE.run(withScenario(example("11:30", false),
                "{'entryMultiplier':0.6,'markMultiplier':1.2}"), List.of(new DataFile(null, flatDay())),
                RunMode.EVALUATION, null, null);
        assertThat(r.status()).isEqualTo(RunStatus.FAILED);
        assertThat(r.error()).contains("settings.priceScenario: backtest only");
    }

    // ---- E009 entry confirmation in real-time evaluation -------------------------------------------------

    private static final String POINTS = "'points':{'c':2,'addCall':4,'addPut':6}";
    private static final String CONFIRM2 = "{" + POINTS + ",'entryConfirmationSteps':2}";
    private static final String CONFIRM2_PRE = "{" + POINTS + ",'entryConfirmationSteps':2,"
            + "'entryConfirmationPreWindow':true}";
    private static final String CONFIRM2_TWO = "{" + POINTS + ",'entryConfirmationSteps':2,'maxEntriesPerDay':2}";
    private static final String CONFIRM2_PRE_TWO = "{" + POINTS + ",'entryConfirmationSteps':2,"
            + "'entryConfirmationPreWindow':true,'maxEntriesPerDay':2}";
    private static final String CONFIRM3 = "{" + POINTS + ",'entryConfirmationSteps':3,'maxEntriesPerDay':2}";
    private static final java.time.LocalTime CLOSE_TIME = OdteFixtures.t("16:00");
    private static final java.util.function.Function<java.time.LocalTime, Double> DROP_AT_1030 =
            now -> now.isBefore(OdteFixtures.t("10:30")) ? 1.00 : 0.20;

    private static com.tradeevo.core.rule.RuleSet addRules() {
        return EvaluatorEntryTest.rules("", "",
                new com.tradeevo.core.rule.RuleConfig("addCall", "Compare",
                        AppTestSupport.json("{'field':'add','operator':'<','value':550}"), "SCORE_CALL"),
                new com.tradeevo.core.rule.RuleConfig("addPut", "Compare",
                        AppTestSupport.json("{'field':'add','operator':'>=','value':650}"), "SCORE_PUT"),
                new com.tradeevo.core.rule.RuleConfig("calm", "Compare",
                        AppTestSupport.json("{'field':'add','operator':'<','value':800}"), "GATE"));
    }

    private static Evaluator addEvaluator(OdteSettings s, java.util.function.Function<java.time.LocalTime, Double> price) {
        com.tradeevo.pricing.SpreadPricer pricer = (spx, vix, now, d, shortK, longK) -> price.apply(now);
        return new Evaluator(addRules(), s, new StrikeSelector(s, pricer, EvaluatorEntryTest.DELTAS), pricer);
    }

    /** Sets ADD at each listed time ("10:05", 700); every other point keeps ADD 500 (a call signal). */
    private static ObjectNode withAdd(Object... timeAndValue) {
        ObjectNode day = flatDay();
        for (int i = 0; i < timeAndValue.length; i += 2) {
            for (JsonNode p : history(day)) {
                if (p.get("time").asText().equals(timeAndValue[i])) {
                    ((ObjectNode) p).put("add", ((Number) timeAndValue[i + 1]).doubleValue());
                }
            }
        }
        return day;
    }

    private static Decision realTimeAt(ObjectNode day, String settings,
            java.util.function.Function<java.time.LocalTime, Double> price, String at) {
        OdteSettings s = OdteFixtures.settings(settings);
        DayData parsed = OdteFixtures.parse(day);
        java.time.LocalTime t = OdteFixtures.t(at);
        return OdteSpxCreditSpreadStrategy.decideAt(addEvaluator(s, price), s, parsed, CLOSE_TIME, t,
                OdteSpxCreditSpreadStrategy.stateAt(parsed, t));
    }

    private static String strikes(Trade trade) {
        int shortK = (int) trade.shortStrike();
        int longK = (int) trade.longStrike();
        return trade.side() == com.tradeevo.pricing.SpreadDirection.BEAR_CALL ? shortK + "/" + longK
                : longK + "/" + shortK;
    }

    /** The day with the positions the replay had before its decision at {@code t}: no fill at {@code t}. */
    private static ObjectNode withReplayPositions(ObjectNode base, DayResult replay, java.time.LocalTime t) {
        ObjectNode day = base.deepCopy();
        for (Trade trade : replay.trades()) {
            if (!trade.entryTime().isBefore(t)) {
                continue;
            }
            boolean closed = trade.exitTime().isBefore(t);
            String type = trade.side() == com.tradeevo.pricing.SpreadDirection.BEAR_CALL ? "CALL" : "PUT";
            position(day, closed ? "CLOSED" : "OPEN", type, strikes(trade), closed ? 0 : 1,
                    OdteFixtures.DATE + "T" + trade.entryTime());
            if (closed) { // the real exit comes just after the replay's exit step, which still saw the position
                ((ObjectNode) day.get("positions").get(day.get("positions").size() - 1)).putArray("exits")
                        .addObject().put("exitQuantity", 1)
                        .put("exitTime", OdteFixtures.DATE + "T" + trade.exitTime().plusMinutes(1) + ":00");
            }
        }
        return day;
    }

    private static boolean heldBefore(DayResult replay, java.time.LocalTime t) {
        return replay.trades().stream().anyMatch(x -> x.entryTime().isBefore(t) && !x.exitTime().isBefore(t));
    }

    private static int parityChecks;
    private static int dailyLimitSteps;

    private static void assertParity(ObjectNode day, String settings,
            java.util.function.Function<java.time.LocalTime, Double> price) {
        OdteSettings s = OdteFixtures.settings(settings);
        DayResult replay = new BacktestReplay(addEvaluator(s, price), s, CLOSE_TIME).replay(OdteFixtures.parse(day));
        boolean limitReached = false;
        for (Decision expected : replay.trace()) {
            java.time.LocalTime t = expected.time();
            if (t.isBefore(s.entryStart()) || heldBefore(replay, t)) {
                continue;
            }
            Decision actual = realTimeAt(withReplayPositions(day, replay, t), settings, price, t.toString());
            limitReached |= "MAX_ENTRIES_REACHED".equals(expected.reason());
            if (limitReached) {
                // From the replay's daily limit on, real time differs by design: it has no daily count (the user
                // decides whether to open), so it keeps evaluating entries and its confirmation history diverges.
                assertThat(actual.reason()).as(settings + " at " + t).isNotEqualTo("MAX_ENTRIES_REACHED");
                dailyLimitSteps++;
                continue;
            }
            assertThat(actual).as(settings + " at " + t).isEqualTo(expected);
            parityChecks++;
        }
    }

    @Test
    void realTimeMatchesReplayOnGrid() {
        parityChecks = 0;
        dailyLimitSteps = 0;
        ObjectNode[] days = {withAdd(), // opens after one pending step (9a: after the pre-window step)
                withAdd("10:05", 700, "10:10", 700, "10:15", 700), // side change, then opens
                withAdd("10:05", 600), // a reset by BELOW_THRESHOLD
                withAdd("09:55", 600), // an ineligible pre-window step
                withAdd("10:00", 600, "10:05", 900)}; // a gate failure
        for (ObjectNode day : days) {
            for (String settings : new String[] {CONFIRM2, CONFIRM2_PRE, CONFIRM2_TWO, CONFIRM2_PRE_TWO, CONFIRM3}) {
                assertParity(day, settings, now -> 1.00);
                assertParity(day, settings, DROP_AT_1030);
            }
        }
        // exact parity up to the replay's daily limit; after it, only "no MAX_ENTRIES_REACHED in real time" is checked
        assertThat(parityChecks).isGreaterThan(150);
        assertThat(dailyLimitSteps).isGreaterThan(150); // the intended difference is exercised
        assertThat(parityChecks + dailyLimitSteps).isGreaterThan(500);
    }

    @Test
    void realTimeOpensAfterAPendingStepAndOnASideChange() {
        ObjectNode day = withAdd("10:05", 700, "10:10", 700);
        Decision pending = realTimeAt(day, CONFIRM2, now -> 1.00, "10:00");
        assertThat(pending.reason()).isEqualTo("AWAITING_CONFIRMATION");
        assertThat(pending.confirmation()).isEqualTo(new Decision.Confirmation(1, 2, "BEAR_CALL", "PENDING", null));
        Decision flip = realTimeAt(day, CONFIRM2, now -> 1.00, "10:05");
        assertThat(flip.decision()).isEqualTo(Decision.NO_TRADE);
        assertThat(flip.confirmation())
                .isEqualTo(new Decision.Confirmation(1, 2, "BULL_PUT", "RESET", "SIDE_CHANGED"));
        Decision open = realTimeAt(day, CONFIRM2, now -> 1.00, "10:10");
        assertThat(open.decision()).isEqualTo(Decision.OPEN);
        assertThat(open.side()).isEqualTo(com.tradeevo.pricing.SpreadDirection.BULL_PUT);
        assertThat(open.confirmation()).isEqualTo(new Decision.Confirmation(2, 2, "BULL_PUT", "CONFIRMED", null));
    }

    @Test
    void realTimeUsesThePreWindowStepOnlyFor9a() {
        ObjectNode day = withAdd();
        assertThat(realTimeAt(day, CONFIRM2_PRE, now -> 1.00, "10:00").decision()).isEqualTo(Decision.OPEN);
        assertThat(realTimeAt(day, CONFIRM2, now -> 1.00, "10:00").reason()).isEqualTo("AWAITING_CONFIRMATION");
        Decision pre = realTimeAt(day, CONFIRM2_PRE, now -> 1.00, "09:55"); // before entryStart: off the grid
        assertThat(pre.reason()).isEqualTo("OUTSIDE_ENTRY_WINDOW");
    }

    @Test
    void realTimeHeldPositionBeforeT() {
        // a position entered at 10:05 and closed at 10:30 (the replay's exit step); two entries a day
        OdteSettings s = OdteFixtures.settings(CONFIRM2_TWO);
        ObjectNode base = withAdd();
        DayResult replay = new BacktestReplay(addEvaluator(s, DROP_AT_1030), s, CLOSE_TIME)
                .replay(OdteFixtures.parse(base));
        assertThat(replay.trades().get(0).entryTime()).isEqualTo(OdteFixtures.t("10:05"));
        assertThat(replay.trades().get(0).exitTime()).isEqualTo(OdteFixtures.t("10:30"));
        ObjectNode day = withReplayPositions(base, replay, OdteFixtures.t("10:35"));
        // 10:35: the previous step 10:30 still held the position, so the count restarts at this step
        Decision first = realTimeAt(day, CONFIRM2_TWO, DROP_AT_1030, "10:35");
        assertThat(first.reason()).isEqualTo("AWAITING_CONFIRMATION");
        assertThat(first.confirmation()).isEqualTo(new Decision.Confirmation(1, 2, "BEAR_CALL", "PENDING", null));
        ObjectNode later = withReplayPositions(base, replay, OdteFixtures.t("10:40"));
        Decision second = realTimeAt(later, CONFIRM2_TWO, DROP_AT_1030, "10:40");
        assertThat(second.decision()).isEqualTo(Decision.OPEN);
        // while the position is held there is no confirmation
        ObjectNode held = withReplayPositions(base, replay, OdteFixtures.t("10:20"));
        Decision hold = realTimeAt(held, CONFIRM2_TWO, DROP_AT_1030, "10:20");
        assertThat(hold.decision()).isEqualTo(Decision.HOLD);
        assertThat(hold.confirmation()).isNull();
    }

    @Test
    void offGridDoesNotOpen() {
        ObjectNode day = withAdd();
        Decision d = realTimeAt(day, CONFIRM2, now -> 1.00, "11:32");
        assertThat(d.decision()).isEqualTo(Decision.NO_TRADE);
        assertThat(d.reason()).isEqualTo("OFF_GRID_CONFIRMATION");
        assertThat(d.side()).isNull();
        assertThat(d.candidate()).isNull();
        assertThat(realTimeAt(day, CONFIRM2, now -> 1.00, "11:30").decision()).isEqualTo(Decision.OPEN); // on the grid, 11:25 eligible
        // only a would-be entry changes: other reasons stay
        Decision below = realTimeAt(withAdd("11:30", 600), CONFIRM2, now -> 1.00, "11:32");
        assertThat(below.reason()).isEqualTo("BELOW_THRESHOLD");
        // with a single step nothing changes
        assertThat(realTimeAt(day, "{" + POINTS + "}", now -> 1.00, "11:32").decision()).isEqualTo(Decision.OPEN);
    }

    @Test
    void offGridExitStillEvaluated() {
        ObjectNode day = withAdd();
        position(day, "OPEN", "CALL", "6090/6100", 1, "2026-04-02T10:25");
        Decision d = realTimeAt(day, CONFIRM2, now -> 1.00, "11:32");
        assertThat(d.decision()).isEqualTo(Decision.HOLD);
        Decision close = realTimeAt(day, CONFIRM2, now -> 5.00, "11:32"); // a mark beyond the stop
        assertThat(close.decision()).isIn(Decision.CLOSE, Decision.HOLD);
        assertThat(close.confirmation()).isNull();
    }

    @Test
    void defaultRealTimeUnchanged() {
        ObjectNode day = withAdd();
        OdteSettings s = OdteFixtures.settings("{" + POINTS + "}");
        DayData parsed = OdteFixtures.parse(day);
        for (String at : new String[] {"10:00", "10:03", "11:32", "09:50"}) {
            java.time.LocalTime t = OdteFixtures.t(at);
            TradingState state = OdteSpxCreditSpreadStrategy.stateAt(parsed, t);
            Evaluator ev = addEvaluator(s, now -> 1.00);
            assertThat(OdteSpxCreditSpreadStrategy.decideAt(ev, s, parsed, CLOSE_TIME, t, state))
                    .isEqualTo(ev.evaluate(MarketView.at(parsed, t, s, CLOSE_TIME), state));
        }
    }

    @Test
    void realTimeDetailsIncludeTheConfirmationObject() {
        StrategyConfig base = example("11:30", false);
        ObjectNode settings = (ObjectNode) base.settingsOrEmpty();
        settings.put("entryConfirmationSteps", 2);
        StrategyConfig config = new StrategyConfig(base.id(), null, base.description(), base.strategyClass(),
                base.dataset(), settings, base.rules());
        RunRecord r = ENGINE.run(config, List.of(new DataFile(null, flatDay())), RunMode.EVALUATION, null, null);
        assertThat(r.status()).as(r.error()).isEqualTo(RunStatus.COMPLETED);
        JsonNode c = r.details().get("confirmation");
        assertThat(c).isNotNull();
        assertThat(c.get("confirmationStatus").asText()).isEqualTo("NOT_ELIGIBLE");
        assertThat(c.get("requiredConfirmationSteps").asInt()).isEqualTo(2);
        assertThat(c.get("confirmationCount").asInt()).isZero();
    }
}
