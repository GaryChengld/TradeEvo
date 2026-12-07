package com.tradeevo.strategies.odtespx;

import static com.tradeevo.strategies.odtespx.OdteFixtures.t;

import java.time.LocalTime;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.tradeevo.AppTestSupport;
import com.tradeevo.core.rule.RuleConfig;
import com.tradeevo.core.rule.RuleFactory;
import com.tradeevo.core.rule.RuleRegistry;
import com.tradeevo.core.rule.RuleSet;
import com.tradeevo.core.rule.types.CoreRuleTypes;
import com.tradeevo.pricing.OptionDeltas;
import com.tradeevo.pricing.SpreadPricer;

/**
 * Synthetic tests of the E023 entry-only coverage harness. Plain main method (research tool, outside the Maven build);
 * no historical data. Exit code 1 when any check fails.
 */
public final class E023CoverageTest {

    private static final OptionDeltas DELTAS = (spx, strike, vix, now, type) -> 0.12;
    private static final LocalTime CLOSE = LocalTime.of(16, 0);
    private static final List<String> FAILED = new ArrayList<>();
    private static int checks;

    /** Both sides: exactly one strike per side is in the band (adjusted 1.10), everything else is far below it. */
    private static final SpreadPricer FEASIBLE =
            (spx, vix, now, d, shortK, longK) -> shortK == 6050 || shortK == 5950 ? 1.15 : 0.20;

    private static void check(boolean ok, String name) {
        checks++;
        if (!ok) {
            FAILED.add(name);
        }
    }

    private static String compare(String name, String field, String op, Object value, String action) {
        String v = value instanceof String ? "\"" + value + "\"" : value.toString();
        return "{\"name\":\"" + name + "\",\"rule\":\"Compare\",\"params\":{\"field\":\"" + field + "\",\"operator\":\""
                + op + "\",\"value\":" + v + "},\"action\":\"" + action + "\"}";
    }

    private static RuleSet rules(String... json) throws Exception {
        List<RuleConfig> configs = AppTestSupport.MAPPER.readValue("[" + String.join(",", json) + "]",
                new TypeReference<List<RuleConfig>>() {
                });
        return new RuleFactory(new RuleRegistry(CoreRuleTypes.builtIns())).buildRuleSet(configs);
    }

    private static OdteSettings credit(String extra) {
        return OdteFixtures.settings("{'points':{'c':5,'p':5},'scoreThreshold':5,'strikeSelection':'CREDIT',"
                + "'targetCredit':1.10,'creditBandLow':1.00,'creditBandHigh':1.20,'slippage':0.05" + extra + "}");
    }

    private static String call(double fromMinutesToClose) {
        return compare("c", "minutesToClose", "<=", fromMinutesToClose, "SCORE_CALL");
    }

    private static Evaluator evaluator(OdteSettings s, RuleSet rules, SpreadPricer pricer) {
        return new Evaluator(rules, s, new StrikeSelector(s, pricer, DELTAS), pricer);
    }

    private static List<E023Coverage.Step> scan(OdteSettings s, RuleSet rules, SpreadPricer pricer, ObjectNode day) {
        return E023Coverage.scan(evaluator(s, rules, pricer), s, CLOSE, OdteFixtures.parse(day));
    }

    private static long admitted(List<E023Coverage.Step> steps) {
        return steps.stream().filter(E023Coverage.Step::admitted).count();
    }

    private static void noEntry() throws Exception {
        List<E023Coverage.Step> steps = scan(credit(""), rules(call(-1)), FEASIBLE, OdteFixtures.flatDay());
        check(steps.size() == 61, "no entry: 61 scheduled steps from 10:00 to 15:00");
        check(admitted(steps) == 0, "no entry: nothing admitted");
        check(steps.stream().allMatch(E023Coverage.Step::reachable), "no entry: every step reachable");
        check(steps.stream().allMatch(x -> "BELOW_THRESHOLD".equals(x.decision().reason())), "no entry: reason");
        check(steps.stream().allMatch(x -> x.chosenSide() == null), "no entry: no chosen side");
    }

    private static void firstValidEntryAndDailyCap() throws Exception {
        // minutesToClose <= 345 holds from 10:15 on
        List<E023Coverage.Step> steps = scan(credit(""), rules(call(345)), FEASIBLE, OdteFixtures.flatDay());
        check(admitted(steps) == 1, "first entry: exactly one admission per day");
        E023Coverage.Step first = steps.stream().filter(E023Coverage.Step::admitted).findFirst().orElseThrow();
        check(first.decision().time().equals(t("10:15")), "first entry: at the first valid step");
        check(first.decision().candidate().shortStrike() == 6050, "first entry: short strike");
        check(steps.stream().filter(x -> x.decision().time().isAfter(t("10:15")))
                .allMatch(x -> !x.reachable() && !x.admitted()), "daily cap: later steps are neither reachable nor admitted");
        check(steps.stream().filter(x -> !x.decision().time().isAfter(t("10:15"))).allMatch(E023Coverage.Step::reachable),
                "first entry: steps up to the entry are reachable");
        check(steps.stream().filter(x -> x.decision().time().isAfter(t("10:15")))
                .allMatch(x -> "OPEN".equals(x.decision().decision())), "daily cap: later potential candidates stay visible");
        check(steps.stream().allMatch(x -> x.decision().markPrice() == null && x.decision().side() == null
                == !"OPEN".equals(x.decision().decision())), "entry only: no mark price and no held position anywhere");
    }

    private static void sameFirstEntryAsTheReplay() throws Exception {
        OdteSettings s = credit("");
        RuleSet r = rules(call(300));
        DayData day = OdteFixtures.parse(OdteFixtures.flatDay());
        DayResult replayed = new BacktestReplay(evaluator(s, r, FEASIBLE), s, CLOSE).replay(day);
        E023Coverage.Step mine = E023Coverage.scan(evaluator(s, r, FEASIBLE), s, CLOSE, day).stream()
                .filter(E023Coverage.Step::admitted).findFirst().orElseThrow();
        check(replayed.trades().size() == 1, "replay: one trade");
        Trade trade = replayed.trades().get(0);
        check(trade.entryTime().equals(mine.decision().time()) && trade.shortStrike() == mine.decision().candidate().shortStrike()
                && trade.longStrike() == mine.decision().candidate().longStrike()
                && trade.entryFill() == E023Coverage.entryFill(s, mine.decision().candidate().price())
                && trade.entryFacts().equals(mine.decision().facts()), "replay: identical entry, fill and facts");
    }

    private static void rejectedCandidate() throws Exception {
        List<E023Coverage.Step> steps = scan(credit(""), rules(call(360)), (spx, vix, now, d, a, b) -> 0.20,
                OdteFixtures.flatDay());
        check(admitted(steps) == 0, "rejected: nothing admitted");
        E023Coverage.Step x = steps.get(0);
        check("INVALID_PRICE".equals(x.decision().reason()) && "call".equals(x.chosenSide()), "rejected: reason and side");
        check("SUPPORTED_NO_FEASIBLE_SPREAD".equals(x.decision().facts().get("callSelectionStatus"))
                && "NF1".equals(x.decision().facts().get("callSelectionReason")), "rejected: NF1 in facts");
    }

    private static void missingData() throws Exception {
        ObjectNode day = OdteFixtures.day();
        OdteFixtures.flatCandles(day, "09:35", "16:00", 6000);
        List<E023Coverage.Step> steps = scan(credit(""), rules(call(360)), FEASIBLE, day);
        check(admitted(steps) == 0 && steps.size() == 61, "missing data: no admission, all steps recorded");
        check("MISSING_MARKET_DATA".equals(steps.get(0).decision().facts().get("callSelectionStatus"))
                && "MD2".equals(steps.get(0).decision().facts().get("callSelectionReason")), "missing data: MD2");
    }

    private static void incompleteSearch() throws Exception {
        List<E023Coverage.Step> steps = scan(credit(""), rules(call(360)),
                (spx, vix, now, d, a, b) -> a == 6100 || a == 5900 ? Double.NaN : a == 6050 || a == 5950 ? 1.15 : 0.20,
                OdteFixtures.flatDay());
        check(admitted(steps) == 0, "incomplete: nothing admitted");
        Map<String, Object> f = steps.get(0).decision().facts();
        check("INCOMPLETE_SEARCH".equals(f.get("callSelectionStatus")) && "IC2".equals(f.get("callSelectionReason"))
                && f.containsKey("callProvisionalShortStrike"), "incomplete: IC2 with a provisional candidate, not traded");
    }

    private static void directionTie() throws Exception {
        List<E023Coverage.Step> steps = scan(credit(""),
                rules(call(360), compare("p", "minutesToClose", "<=", 360, "SCORE_PUT")), FEASIBLE, OdteFixtures.flatDay());
        check(admitted(steps) == 0, "tie: nothing admitted");
        check("TIED_SCORES".equals(steps.get(0).decision().reason()) && steps.get(0).chosenSide() == null, "tie: reason");
    }

    private static void noFallbackDirection() throws Exception {
        List<E023Coverage.Step> steps = scan(credit(""), rules(call(360)),
                (spx, vix, now, d, a, b) -> a == 5950 ? 1.15 : 0.20, OdteFixtures.flatDay());
        check(admitted(steps) == 0, "no fallback: nothing admitted although the put side is feasible");
        Map<String, Object> f = steps.get(0).decision().facts();
        check("call".equals(steps.get(0).chosenSide()) && "FEASIBLE".equals(f.get("putSelectionStatus"))
                && !"FEASIBLE".equals(f.get("callSelectionStatus")), "no fallback: call chosen, put feasible");
    }

    private static void guards() {
        for (String bad : new String[] {",'entryConfirmationSteps':2", ",'maxEntriesPerDay':2"}) {
            boolean refused = false;
            try {
                E023Coverage.requireSupported(credit(bad), OdteSpxCreditSpreadStrategy.class.getName());
            } catch (IllegalArgumentException e) {
                refused = true;
            }
            check(refused, "guard refuses " + bad);
        }
        boolean refused = false;
        try {
            E023Coverage.requireSupported(credit(""), "com.tradeevo.strategies.odtespx.ModularOdteStrategy");
        } catch (IllegalArgumentException e) {
            refused = true;
        }
        check(refused, "guard refuses another strategy class");
    }

    private static void valuationAndFacts() {
        OdteSettings stressed = credit(",'priceScenario':{'entryMultiplier':0.6,'markMultiplier':1.0}");
        check(Math.abs(E023Coverage.entryFill(stressed, 1.15) - (0.6 * 1.15 - 0.05)) < 1e-15, "scenario entry fill");
        check(E023Coverage.entryFill(credit(""), 1.15) == 1.15 - 0.05, "base entry fill");
        check(!E023Coverage.evaluable(E023Coverage.entryFill(stressed, 0.08)), "non-positive fill is not evaluable");
        check(E023Coverage.vixGroup(14.99).equals("LOW") && E023Coverage.vixGroup(15).equals("MEDIUM")
                && E023Coverage.vixGroup(24.99).equals("MEDIUM") && E023Coverage.vixGroup(25).equals("HIGH"), "VIX groups");
        check(E023Coverage.expectedMove(6000, 20, t("10:30"), CLOSE) == 6000 * 20.0 / 100 * Math.sqrt(330 / (252 * 390.0)),
                "expected move as the engine computes it");
        Map<String, Object> kept = E023Coverage.marketFacts(Map.of("spx", 1.0, "callShortStrike", 2.0, "putCredit", 1.0,
                "callShortAboveWall", true, "putSelectionStatus", "x", "callLongDelta", 0.1, "callWall", 3.0,
                "putProvisionalShortStrike", 1.0));
        check(kept.keySet().equals(java.util.Set.of("spx", "callWall")), "market facts drop candidate-dependent keys");
    }

    private static void definitions() throws Exception {
        OdteSettings s = credit("");
        E023Coverage.Step x = scan(s, rules(call(360)), FEASIBLE, OdteFixtures.flatDay()).get(0);
        check(E023Coverage.definitionViolations(s, x.decision()).isEmpty(), "new facts: no violation on a feasible step");
        Map<String, Object> broken = new java.util.LinkedHashMap<>(x.decision().facts());
        broken.put("callSelectionReason", "IC2");
        broken.remove("putLongDelta");
        Decision d = x.decision();
        Decision bad = new Decision(d.time(), d.decision(), d.side(), d.candidate(), d.callScore(), d.putScore(),
                d.ruleResults(), d.reason(), d.warnings(), broken, d.quality(), d.candidates(), d.markPrice(), null);
        // call: reason does not belong to the status, and IC2 without a provisional candidate; put: long delta missing
        check(E023Coverage.definitionViolations(s, bad).size() == 3, "new facts: every injected violation is found");
    }

    public static void main(String[] args) throws Exception {
        noEntry();
        firstValidEntryAndDailyCap();
        sameFirstEntryAsTheReplay();
        rejectedCandidate();
        missingData();
        incompleteSearch();
        directionTie();
        noFallbackDirection();
        guards();
        valuationAndFacts();
        definitions();
        FAILED.forEach(name -> System.out.println("FAIL " + name));
        System.out.println("checks " + checks + ", failed " + FAILED.size());
        System.exit(FAILED.isEmpty() ? 0 : 1);
    }
}
