package com.tradeevo.strategies.odtespx;

import static com.tradeevo.AppTestSupport.json;
import static com.tradeevo.strategies.odtespx.EvaluatorEntryTest.CLOSE;
import static com.tradeevo.strategies.odtespx.EvaluatorEntryTest.DELTAS;
import static com.tradeevo.strategies.odtespx.EvaluatorEntryTest.rules;
import static com.tradeevo.strategies.odtespx.OdteFixtures.flatCandles;
import static com.tradeevo.strategies.odtespx.OdteFixtures.flatDay;
import static com.tradeevo.strategies.odtespx.OdteFixtures.flatPoints;
import static com.tradeevo.strategies.odtespx.OdteFixtures.parse;
import static com.tradeevo.strategies.odtespx.OdteFixtures.t;
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.within;

import java.time.LocalTime;

import org.junit.jupiter.api.Test;

import com.fasterxml.jackson.databind.node.ObjectNode;
import com.tradeevo.core.rule.RuleConfig;
import com.tradeevo.pricing.SpreadDirection;
import com.tradeevo.pricing.SpreadPricer;

/**
 * E023 strategy interaction and execution on small fixture days. Expected values are derived by hand from the frozen
 * definitions (C = min(width, a*G) - 0.05; D = mark + 0.05; take profit D <= 0.30 C; stop D >= 2.00 C).
 */
class CreditStrategyTest {

    private static final String CREDIT = "'strikeSelection':'CREDIT','targetCredit':1.10,'creditBandLow':1.00,"
            + "'creditBandHigh':1.20";
    private static final RuleConfig CALL_WALL = new RuleConfig("w", "In",
            json("{'field':'callShortAboveWall','values':[true]}"), "SCORE_CALL");

    private static Evaluator evaluator(String settings, SpreadPricer pricer, RuleConfig... extra) {
        OdteSettings s = OdteFixtures.settings(settings);
        return new Evaluator(rules("", "", extra), s, new StrikeSelector(s, pricer, DELTAS), pricer);
    }

    private static Decision entry(Evaluator e, String settings, ObjectNode day, String at) {
        return e.evaluate(MarketView.at(parse(day), t(at), OdteFixtures.settings(settings), CLOSE), TradingState.FLAT);
    }

    // ---- Gamma Wall, direction, daily cap, window ----

    @Test
    void theWallRuleUsesTheCreditSelectedStrikeAndCanChangeEligibility() {
        // wall 6100. credit selects the call short 6105 (above the wall); delta selection would take 6080 (below it)
        SpreadPricer pricer = (spx, vix, now, d, shortK, longK) ->
                d == SpreadDirection.BEAR_CALL ? (shortK == 6105 ? 1.15 : 3.0) : 3.0;
        String credit = "{'points':{'c':1,'p':0,'w':2},'scoreThreshold':3,'slippage':0.05," + CREDIT + "}";
        Decision d = entry(evaluator(credit, pricer, CALL_WALL), credit, flatDay(), "11:30");
        assertThat(d.facts()).containsEntry("callShortStrike", 6105.0).containsEntry("callShortAboveWall", true);
        assertThat(d.callScore()).isEqualTo(3); // c 1 + wall 2
        assertThat(d.decision()).isEqualTo(Decision.OPEN);
        assertThat(d.candidate().shortStrike()).isEqualTo(6105);
        assertThat(d.facts()).containsEntry("callSelectionStatus", "FEASIBLE");
        // the same rules with DELTA selection: short 6080 is below the wall, no wall point, below the threshold
        String delta = "{'points':{'c':1,'p':0,'w':2},'scoreThreshold':3,'slippage':0.05}";
        SpreadPricer flat = (spx, vix, now, dd, shortK, longK) -> 1.0;
        Decision dd = entry(evaluator(delta, flat, CALL_WALL), delta, flatDay(), "11:30");
        assertThat(dd.facts()).containsEntry("callShortStrike", 6080.0).containsEntry("callShortAboveWall", false);
        assertThat(dd.callScore()).isEqualTo(1);
        assertThat(dd.decision()).isEqualTo(Decision.NO_TRADE);
        assertThat(dd.facts()).doesNotContainKey("callSelectionStatus"); // DELTA adds no new facts
    }

    @Test
    void aSideWithoutAContractHasNoWallFactAndScoresNoWallPoint() {
        SpreadPricer pricer = (spx, vix, now, d, shortK, longK) ->
                d == SpreadDirection.BEAR_CALL ? Double.NaN : (shortK == 5995 ? 1.10 : 3.0);
        String settings = "{'points':{'c':1,'p':3,'w':2},'scoreThreshold':3,'slippage':0.05," + CREDIT + "}";
        Decision d = entry(evaluator(settings, pricer, CALL_WALL), settings, flatDay(), "11:30");
        assertThat(d.facts()).doesNotContainKey("callShortStrike").doesNotContainKey("callShortAboveWall");
        assertThat(d.facts()).containsEntry("callSelectionStatus", "INVALID_PRICING").containsEntry("callSelectionReason", "IP2");
        assertThat(d.ruleResults().get("w")).isEqualTo("UNKNOWN");
        assertThat(d.callScore()).isEqualTo(1); // the wall rule gave no point
        // the put side wins by the existing scoring (3 >= 3 and call 1 < 3): a natural effect, not a fallback
        assertThat(d.decision()).isEqualTo(Decision.OPEN);
        assertThat(d.side()).isEqualTo(SpreadDirection.BULL_PUT);
    }

    @Test
    void theWinningSideWithoutAContractDoesNotEnterAndTheOtherSideIsNotTaken() {
        // call 5 wins on score (put 3 also passes the threshold 3? no: put only 1) but the call has no priced contract
        SpreadPricer pricer = (spx, vix, now, d, shortK, longK) ->
                d == SpreadDirection.BEAR_CALL ? Double.NaN : (shortK == 5995 ? 1.10 : 3.0);
        String settings = "{'points':{'c':5,'p':1},'scoreThreshold':3,'slippage':0.05," + CREDIT + "}";
        Decision d = entry(evaluator(settings, pricer), settings, flatDay(), "11:30");
        assertThat(d.callScore()).isEqualTo(5);
        assertThat(d.putScore()).isEqualTo(1);
        assertThat(d.decision()).isEqualTo(Decision.NO_TRADE);
        assertThat(d.reason()).isEqualTo("INVALID_PRICE");
        assertThat(d.candidate()).isNull();
        // and the put side, which has a contract, was priced and recorded but not used
        assertThat(d.facts()).containsEntry("putShortStrike", 5995.0);
    }

    @Test
    void aProvisionalIc2CandidateIsNeverTraded() {
        SpreadPricer pricer = (spx, vix, now, d, shortK, longK) ->
                d == SpreadDirection.BEAR_CALL ? (shortK == 6005 ? 1.15 : shortK == 6010 ? Double.NaN : 3.0) : 3.0;
        String settings = "{'points':{'c':6,'p':2},'slippage':0.05," + CREDIT + "}";
        Decision d = entry(evaluator(settings, pricer), settings, flatDay(), "11:30");
        assertThat(d.decision()).isEqualTo(Decision.NO_TRADE);
        assertThat(d.facts()).containsEntry("callSelectionReason", "IC2").containsEntry("callProvisionalShortStrike", 6005.0);
        assertThat(d.facts()).doesNotContainKey("callShortStrike");
    }

    @Test
    void theDailyEntryLimitHolds() {
        SpreadPricer pricer = (spx, vix, now, d, shortK, longK) -> shortK == 6005 || shortK == 5995 ? 1.15 : 3.0;
        String settings = "{'points':{'c':6,'p':2},'slippage':0.05," + CREDIT + "}";
        Decision d = evaluator(settings, pricer).evaluate(
                MarketView.at(parse(flatDay()), t("11:30"), OdteFixtures.settings(settings), CLOSE),
                new TradingState(null, 1));
        assertThat(d.decision()).isEqualTo(Decision.NO_TRADE);
        assertThat(d.reason()).isEqualTo("MAX_ENTRIES_REACHED");
    }

    @Test
    void theEntryWindow1000To1200IsInclusiveAtBothEnds() {
        SpreadPricer pricer = (spx, vix, now, d, shortK, longK) -> shortK == 6005 || shortK == 5995 ? 1.15 : 3.0;
        String settings = "{'points':{'c':6,'p':2},'entryEnd':'12:00','slippage':0.05," + CREDIT + "}";
        Evaluator e = evaluator(settings, pricer);
        for (String at : new String[] {"10:00", "11:55", "12:00"}) {
            assertThat(entry(e, settings, flatDay(), at).decision()).as(at).isEqualTo(Decision.OPEN);
        }
        assertThat(entry(e, settings, flatDay(), "12:05").reason()).isEqualTo("OUTSIDE_ENTRY_WINDOW");
        assertThat(entry(e, settings, flatDay(), "09:55").reason()).isEqualTo("OUTSIDE_ENTRY_WINDOW");
        int points = 0; // 10:00, 10:05, ... 12:00 is 25 evaluation points
        for (LocalTime tt = t("10:00"); !tt.isAfter(t("12:00")); tt = tt.plusMinutes(5)) {
            points++;
        }
        assertThat(points).isEqualTo(25);
    }

    @Test
    void anInvalidMarketInputIsRecordedAsMissingMarketDataAndNothingIsPriced() {
        SpreadPricer pricer = (spx, vix, now, d, shortK, longK) -> {
            throw new AssertionError("nothing may be priced without market data");
        };
        String settings = "{'points':{'c':6,'p':2},'slippage':0.05," + CREDIT + "}";
        ObjectNode badVix = flatDay();
        for (com.fasterxml.jackson.databind.JsonNode p : OdteFixtures.history(badVix)) {
            ((ObjectNode) p).put("vix", 154.0); // above vixMax: no valid VIX at all
        }
        Decision vix = entry(evaluator(settings, pricer), settings, badVix, "11:30");
        assertThat(vix.facts()).containsEntry("callSelectionStatus", "MISSING_MARKET_DATA")
                .containsEntry("callSelectionReason", "MD2").containsEntry("putSelectionReason", "MD2");
        assertThat(vix.decision()).isEqualTo(Decision.NO_TRADE);
        Decision none = entry(evaluator(settings, pricer), settings, OdteFixtures.day(), "11:30");
        assertThat(none.facts()).containsEntry("callSelectionReason", "MD1").containsEntry("putSelectionReason", "MD1");
        // DELTA adds no new fact in the same situation
        String delta = "{'points':{'c':6,'p':2}}";
        assertThat(entry(evaluator(delta, pricer), delta, OdteFixtures.day(), "11:30").facts())
                .doesNotContainKey("callSelectionStatus");
    }

    // ---- exits ----

    /** Evaluator exit with the position of the design example: C = 1.10, slippage 0.05. */
    private static Decision exit(String basis, double mark) {
        String settings = "{'points':{'c':6,'p':2},'slippage':0.05,'takeProfitFraction':0.30,'exitTriggerBasis':'" + basis + "'}";
        SpreadPricer pricer = (spx, vix, now, d, shortK, longK) -> mark;
        TradingState holding = new TradingState(
                new TradingState.Position(SpreadDirection.BEAR_CALL, 6105, 6115, 1.10, t("10:00"), 1), 1);
        return evaluator(settings, pricer).evaluate(
                MarketView.at(parse(flatDay()), t("12:00"), OdteFixtures.settings(settings), CLOSE), holding);
    }

    @Test
    void takeProfitOnTheAdjustedDebitIsInclusiveAtTheDesignExample() {
        // C = 1.10: D <= 0.33  <=>  mark <= 0.28
        assertThat(exit("ADJUSTED_DEBIT", 0.28).reason()).isEqualTo("TAKE_PROFIT");
        assertThat(exit("ADJUSTED_DEBIT", 0.2799).reason()).isEqualTo("TAKE_PROFIT");
        assertThat(exit("ADJUSTED_DEBIT", 0.2801).decision()).isEqualTo(Decision.HOLD);
    }

    @Test
    void stopLossOnTheAdjustedDebitIsInclusiveAtTheDesignExample() {
        // C = 1.10: D >= 2.20  <=>  mark >= 2.15
        assertThat(exit("ADJUSTED_DEBIT", 2.15).reason()).isEqualTo("STOP_LOSS");
        assertThat(exit("ADJUSTED_DEBIT", 2.1501).reason()).isEqualTo("STOP_LOSS");
        assertThat(exit("ADJUSTED_DEBIT", 2.1499).decision()).isEqualTo(Decision.HOLD);
    }

    @Test
    void theMarkBasisKeepsTheHistoricalComparison() {
        // MARK: take profit mark <= 0.30*1.10 = 0.33 ; stop mark >= 2.20
        assertThat(exit("MARK", 0.33).reason()).isEqualTo("TAKE_PROFIT");
        assertThat(exit("MARK", 0.34).decision()).isEqualTo(Decision.HOLD);
        assertThat(exit("MARK", 2.20).reason()).isEqualTo("STOP_LOSS");
        assertThat(exit("MARK", 2.15).decision()).isEqualTo(Decision.HOLD);
        // the two bases disagree on a mark of 0.30 (MARK: take profit; ADJUSTED_DEBIT: D = 0.35 > 0.33, hold)
        assertThat(exit("MARK", 0.30).reason()).isEqualTo("TAKE_PROFIT");
        assertThat(exit("ADJUSTED_DEBIT", 0.30).decision()).isEqualTo(Decision.HOLD);
    }

    // ---- replay: cost accounting, 15:45, missing mark, late exit, settlement, unresolved ----

    private static final String D_SETTINGS = "{'points':{'c':6,'p':2},'slippage':0.05,'takeProfitFraction':0.30,"
            + "'exitTriggerBasis':'ADJUSTED_DEBIT'," + CREDIT + "%s}";

    private static BacktestReplay replay(String settings, java.util.function.BiFunction<SpreadDirection, Double, Double> gross,
            java.util.function.Function<LocalTime, Double> mark) {
        OdteSettings s = OdteFixtures.settings(settings);
        // before entry the selection prices strikes; once held, the position strike 6105 is marked by time
        SpreadPricer pricer = (spx, vix, now, d, shortK, longK) -> {
            if (d == SpreadDirection.BEAR_CALL && shortK == 6105) {
                return now.equals(t("10:00")) ? 1.15 : mark.apply(now);
            }
            return gross.apply(d, shortK);
        };
        Evaluator e = new Evaluator(rules("", ""), s, new StrikeSelector(s, pricer, DELTAS), pricer);
        return new BacktestReplay(e, s, CLOSE);
    }

    private static Trade run(String extra, java.util.function.Function<LocalTime, Double> mark, ObjectNode day) {
        String settings = String.format(D_SETTINGS, extra);
        return replay(settings, (d, k) -> 3.0, mark).replay(parse(day)).trades().get(0);
    }

    @Test
    void entryAndExitSlippageAreEachChargedOncePerSpreadAndCommissionOnce() {
        Trade tp = run("", now -> now.isBefore(t("10:30")) ? 1.15 : 0.28, flatDay());
        assertThat(tp.entryFill()).isCloseTo(1.10, within(1e-12)); // 1.15 - 0.05
        assertThat(tp.exitReason()).isEqualTo("TAKE_PROFIT");
        assertThat(tp.exitFill()).isCloseTo(0.33, within(1e-12)); // 0.28 + 0.05
        assertThat(tp.exitTime()).isEqualTo(t("10:30"));
        assertThat(tp.netPnl()).isCloseTo(77.0, within(1e-9)); // (1.10 - 0.33) * 100, commission 0
        Trade fee = run(",'commission':0.5", now -> now.isBefore(t("10:30")) ? 1.15 : 0.28, flatDay());
        assertThat(fee.netPnl()).isCloseTo(75.0, within(1e-9)); // minus 4 fills * 0.5, outside every trigger
        assertThat(fee.exitReason()).isEqualTo("TAKE_PROFIT"); // commission does not move the trigger
    }

    @Test
    void stopLossFillsAtTheObservedDebitAndKeepsTheOvershoot() {
        // the first evaluated mark past the boundary is 2.40, not the theoretical 2.15
        Trade stop = run("", now -> now.isBefore(t("11:00")) ? 1.15 : 2.40, flatDay());
        assertThat(stop.exitReason()).isEqualTo("STOP_LOSS");
        assertThat(stop.exitFill()).isCloseTo(2.45, within(1e-12)); // 2.40 + 0.05
        assertThat(stop.netPnl()).isCloseTo(-135.0, within(1e-9)); // (1.10 - 2.45) * 100
    }

    @Test
    void theLatestPlannedExitIsAt1545() {
        Trade time = run("", now -> 1.00, flatDay());
        assertThat(time.exitReason()).isEqualTo("TIME");
        assertThat(time.exitTime()).isEqualTo(t("15:45"));
        assertThat(time.exitFill()).isCloseTo(1.05, within(1e-12));
        assertThat(time.netPnl()).isCloseTo(5.0, within(1e-9)); // (1.10 - 1.05) * 100
    }

    @Test
    void withoutAValidMarkAt1545TheExitIsLateAndNeverClaimedOnTime() {
        Trade late = run("", now -> now.isAfter(t("15:45")) ? 1.00 : (now.isBefore(t("10:05")) ? 1.15 : Double.NaN),
                flatDay());
        assertThat(late.exitReason()).isEqualTo("TIME_LATE");
        assertThat(late.exitTime()).isEqualTo(t("15:50"));
        assertThat(late.lateMinutes()).isEqualTo(5);
        assertThat(late.exitFill()).isCloseTo(1.05, within(1e-12));
    }

    @Test
    void withNoValidMarkToTheCloseThePositionSettlesAtIntrinsicAsItsOwnReason() {
        Trade settled = run("", now -> now.isBefore(t("10:05")) ? 1.15 : Double.NaN, flatDay());
        assertThat(settled.exitReason()).isEqualTo("SETTLED_AT_CLOSE");
        assertThat(settled.exitFill()).isCloseTo(0.0, within(1e-12)); // SPX 6000 closes below the 6105 call short
        assertThat(settled.netPnl()).isCloseTo(110.0, within(1e-9));
    }

    @Test
    void aPositionWithNoLaterCandleIsUnresolvedWithNoPayoff() {
        ObjectNode day = OdteFixtures.day();
        flatCandles(day, "09:35", "10:00", 6000);
        flatPoints(day, "09:30", "15:55", 20, 500);
        Trade unresolved = run("", now -> 1.15, day);
        assertThat(unresolved.exitReason()).isEqualTo("UNRESOLVED");
        assertThat(unresolved.netPnl()).isNull();
        assertThat(unresolved.exitFill()).isNull();
    }

    @Test
    void theFourPricingCellsKeepTheSameEntryIdentityAndOnlyRevalue() {
        // selection ignores the scenario; the fill scales a once and the mark scales b once
        java.util.function.BiFunction<SpreadDirection, Double, Double> gross = (d, k) -> 3.0;
        java.util.function.Function<LocalTime, Double> mark = now -> now.isBefore(t("10:30")) ? 1.15 : 0.40;
        Trade base = replay(String.format(D_SETTINGS, ""), gross, mark).replay(parse(flatDay())).trades().get(0);
        for (String scenario : new String[] {"{'entryMultiplier':0.6,'markMultiplier':0.6}",
                "{'entryMultiplier':0.6,'markMultiplier':1.0}", "{'entryMultiplier':1.0,'markMultiplier':0.6}"}) {
            Trade cell = replay(String.format(D_SETTINGS, ",'priceScenario':" + scenario), gross, mark)
                    .replay(parse(flatDay())).trades().get(0);
            assertThat(cell.entryTime()).isEqualTo(base.entryTime());
            assertThat(cell.side()).isEqualTo(base.side());
            assertThat(cell.shortStrike()).isEqualTo(base.shortStrike());
            assertThat(cell.longStrike()).isEqualTo(base.longStrike());
        }
        Trade a06 = replay(String.format(D_SETTINGS, ",'priceScenario':{'entryMultiplier':0.6,'markMultiplier':1.0}"),
                gross, mark).replay(parse(flatDay())).trades().get(0);
        assertThat(a06.entryFill()).isCloseTo(0.6 * 1.15 - 0.05, within(1e-12)); // a applied once, slippage once
    }
}
