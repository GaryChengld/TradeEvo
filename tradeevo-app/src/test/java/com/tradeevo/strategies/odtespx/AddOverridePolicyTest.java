package com.tradeevo.strategies.odtespx;

import static com.tradeevo.AppTestSupport.json;
import static com.tradeevo.strategies.odtespx.EvaluatorEntryTest.CLOSE;
import static com.tradeevo.strategies.odtespx.EvaluatorEntryTest.DELTAS;
import static com.tradeevo.strategies.odtespx.OdteFixtures.DATE;
import static com.tradeevo.strategies.odtespx.OdteFixtures.parse;
import static com.tradeevo.strategies.odtespx.OdteFixtures.t;
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.time.LocalDate;
import java.time.LocalTime;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.function.Function;
import org.junit.jupiter.api.Test;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.tradeevo.core.rule.RuleConfig;
import com.tradeevo.core.rule.RuleFactory;
import com.tradeevo.core.rule.RuleRegistry;
import com.tradeevo.core.rule.RuleSet;
import com.tradeevo.core.rule.types.CoreRuleTypes;
import com.tradeevo.pricing.SpreadDirection;
import com.tradeevo.pricing.SpreadPricer;

/**
 * E008: the ADD rule override layer. Two base rules score both sides on VIX > 0; the two ADD rules are v3's
 * ({@code add < 0} for CALL, {@code add > 0} for PUT), 1 point each. Everything except the ADD contribution must stay
 * v3's.
 */
class AddOverridePolicyTest {

    static final String CALL_ADD = "call-add-weak";
    static final String PUT_ADD = "put-add-strong";
    static final int STEPS = 61; // 10:00 .. 15:00 every 5 minutes

    static RuleSet rules(String onUnknown) {
        List<RuleConfig> rules = new ArrayList<>();
        rules.add(new RuleConfig("c", "Compare", json("{'field':'vix','operator':'>','value':0}"), "SCORE_CALL"));
        rules.add(new RuleConfig("p", "Compare", json("{'field':'vix','operator':'>','value':0}"), "SCORE_PUT"));
        rules.add(addRule(CALL_ADD, "<", "SCORE_CALL", onUnknown));
        rules.add(addRule(PUT_ADD, ">", "SCORE_PUT", onUnknown));
        return new RuleFactory(new RuleRegistry(CoreRuleTypes.builtIns())).buildRuleSet(rules);
    }

    static RuleSet rules() {
        return rules(null);
    }

    static RuleConfig addRule(String name, String op, String action, String onUnknown) {
        ObjectNode n = OdteFixtures.F.objectNode();
        n.put("name", name).put("rule", "Compare").put("action", action);
        n.putObject("params").put("field", "add").put("operator", op).put("value", 0);
        if (onUnknown != null) {
            n.put("onUnknown", onUnknown);
        }
        return com.tradeevo.AppTestSupport.MAPPER.convertValue(n, RuleConfig.class);
    }

    static OdteSettings settings(int call, int put) {
        return OdteFixtures.settings("{'points':{'c':" + call + ",'p':" + put + ",'" + CALL_ADD + "':1,'" + PUT_ADD
                + "':1}}");
    }

    /** SPX 6000 flat 09:35-16:00, VIX 20 and ADD from {@code add} every 5 minutes 09:30-15:55 (null = no point). */
    static ObjectNode day(Function<LocalTime, Double> add) {
        ObjectNode day = OdteFixtures.day();
        OdteFixtures.flatCandles(day, "09:35", "16:00", 6000);
        for (LocalTime x = t("09:30"); !x.isAfter(t("15:55")); x = x.plusMinutes(5)) {
            OdteFixtures.point(day, x.toString(), 20.0, add.apply(x));
        }
        return day;
    }

    static String all(char c) {
        return String.valueOf(c).repeat(STEPS);
    }

    static AddOverride armC(String bits) {
        return AddOverride.seededC(CALL_ADD, PUT_ADD, "C0000", Map.of(DATE, bits));
    }

    static AddOverride armD(LocalDate donor) {
        return AddOverride.seededD(CALL_ADD, PUT_ADD, "D0000", Map.of(DATE, donor));
    }

    static EntryPolicy.Step step(AddOverridePolicy policy, ObjectNode day, String at, OdteSettings s) {
        MarketView view = MarketView.at(parse(day), t(at), s, CLOSE);
        return policy.evaluate(view, view.facts());
    }

    static EntryPolicy.Step v3(ObjectNode day, String at, OdteSettings s) {
        MarketView view = MarketView.at(parse(day), t(at), s, CLOSE);
        return new ScoreEntryPolicy(rules(), s).evaluate(view, view.facts());
    }

    static AddOverridePolicy policy(AddOverride o, OdteSettings s) {
        return new AddOverridePolicy(rules(), s, o, Map.of(), new AddOverrideLog(s));
    }

    static AddOverridePolicy policy(AddOverride o, OdteSettings s, Map<LocalDate, String> donorCodes,
            AddOverrideLog log) {
        return new AddOverridePolicy(rules(), s, o, donorCodes, log);
    }

    // ---- REAL and NONE --------------------------------------------------------------------------------------------

    @Test
    void realModeIsV3AtEveryKindOfAddState() {
        OdteSettings s = settings(4, 4);
        for (Double add : new Double[] {-300.0, 0.0, 300.0, null}) {
            ObjectNode day = day(x -> add);
            for (String at : List.of("10:00", "12:30", "15:00", "15:30")) {
                EntryPolicy.Step real = v3(day, at, s);
                EntryPolicy.Step got = step(policy(AddOverride.real(CALL_ADD, PUT_ADD), s), day, at, s);
                assertThat(got.callScore()).as(add + " " + at).isEqualTo(real.callScore());
                assertThat(got.putScore()).isEqualTo(real.putScore());
                assertThat(got.ruleResults()).isEqualTo(real.ruleResults());
                assertThat(got.failedGates()).isEqualTo(real.failedGates());
            }
        }
    }

    @Test
    void staleAddIsUnknownInEveryMode() {
        OdteSettings s = settings(4, 4);
        ObjectNode day = day(x -> x.isBefore(t("11:00")) ? -300.0 : null); // last point 10:55: stale from 11:10
        for (AddOverride o : List.of(AddOverride.real(CALL_ADD, PUT_ADD), AddOverride.none(CALL_ADD, PUT_ADD),
                armC(all('P')))) {
            EntryPolicy.Step got = step(policy(o, s), day, "11:30", s);
            assertThat(got.ruleResults()).as(o.mode().name()).containsEntry(CALL_ADD, "UNKNOWN")
                    .containsEntry(PUT_ADD, "UNKNOWN").doesNotContainKey(CALL_ADD + AddOverridePolicy.REAL_SUFFIX);
            assertThat(got.callScore()).isEqualTo(4);
            assertThat(got.putScore()).isEqualTo(4);
        }
    }

    @Test
    void noneModeRemovesOnlyTheAddPointsAndKeepsTheRealResults() {
        OdteSettings s = settings(4, 4);
        for (double add : new double[] {-300, 300, 0}) {
            ObjectNode day = day(x -> add);
            EntryPolicy.Step real = v3(day, "10:30", s);
            EntryPolicy.Step got = step(policy(AddOverride.none(CALL_ADD, PUT_ADD), s), day, "10:30", s);
            assertThat(got.callScore()).isEqualTo(4);
            assertThat(got.putScore()).isEqualTo(4);
            assertThat(got.ruleResults()).isEqualTo(real.ruleResults()); // v22 keeps evaluating the rules
        }
    }

    // ---- SEEDED: arm C -------------------------------------------------------------------------------------------

    @Test
    void armCGivesTheDrawnSideOnePointAndNeverBoth() {
        OdteSettings s = settings(4, 4);
        for (double add : new double[] {-300, 300}) {
            ObjectNode day = day(x -> add);
            EntryPolicy.Step call = step(policy(armC(all('C')), s), day, "10:30", s);
            assertThat(call.callScore()).isEqualTo(5);
            assertThat(call.putScore()).isEqualTo(4);
            assertThat(call.ruleResults()).containsEntry(CALL_ADD, "TRUE").containsEntry(PUT_ADD, "FALSE");
            EntryPolicy.Step put = step(policy(armC(all('P')), s), day, "10:30", s);
            assertThat(put.callScore()).isEqualTo(4);
            assertThat(put.putScore()).isEqualTo(5);
            assertThat(put.ruleResults()).containsEntry(CALL_ADD, "FALSE").containsEntry(PUT_ADD, "TRUE");
        }
    }

    @Test
    void armCKeepsTheRealResultsOnlyAsUnscoredDiagnostics() {
        OdteSettings s = settings(4, 4);
        ObjectNode day = day(x -> -300.0); // real: CALL
        EntryPolicy.Step put = step(policy(armC(all('P')), s), day, "10:30", s);
        assertThat(put.ruleResults()).containsEntry(CALL_ADD + AddOverridePolicy.REAL_SUFFIX, "TRUE")
                .containsEntry(PUT_ADD + AddOverridePolicy.REAL_SUFFIX, "FALSE");
        assertThat(put.callScore() + put.putScore()).as("one ADD point in total, not the real one too").isEqualTo(9);
        assertThat(put.ruleResults()).containsEntry("c", "TRUE").containsEntry("p", "TRUE");
    }

    @Test
    void armCKeepsARealZeroAsNone() {
        OdteSettings s = settings(4, 4);
        ObjectNode day = day(x -> 0.0);
        for (char c : new char[] {'C', 'P'}) {
            EntryPolicy.Step got = step(policy(armC(all(c)), s), day, "10:30", s);
            assertThat(got.callScore()).isEqualTo(4);
            assertThat(got.putScore()).isEqualTo(4);
            assertThat(got.ruleResults()).containsEntry(CALL_ADD, "FALSE").containsEntry(PUT_ADD, "FALSE");
        }
    }

    @Test
    void armCReadsTheDrawForTheStepIndex() {
        OdteSettings s = settings(4, 4);
        ObjectNode day = day(x -> 300.0);
        char[] bits = all('P').toCharArray();
        bits[6] = 'C'; // 10:30
        AddOverridePolicy p = policy(armC(new String(bits)), s);
        assertThat(step(p, day, "10:25", s).putScore()).isEqualTo(5);
        assertThat(step(p, day, "10:30", s).callScore()).isEqualTo(5);
        assertThat(step(p, day, "10:35", s).putScore()).isEqualTo(5);
    }

    @Test
    void stepsOutsideTheWindowKeepTheRealStep() {
        OdteSettings s = settings(4, 4);
        ObjectNode day = day(x -> 300.0); // real PUT
        for (String at : List.of("09:55", "15:05", "15:45")) {
            EntryPolicy.Step got = step(policy(armC(all('C')), s), day, at, s);
            EntryPolicy.Step real = v3(day, at, s);
            assertThat(got.callScore()).as(at).isEqualTo(real.callScore());
            assertThat(got.putScore()).isEqualTo(real.putScore());
            assertThat(got.ruleResults()).isEqualTo(real.ruleResults());
        }
    }

    @Test
    void anOffGridStepKeepsTheRealStep() {
        OdteSettings s = settings(4, 4);
        ObjectNode day = day(x -> 300.0);
        EntryPolicy.Step got = step(policy(armC(all('C')), s), day, "10:32", s);
        assertThat(got.putScore()).isEqualTo(5);
    }

    @Test
    void aSeededDayWithoutADrawFails() {
        OdteSettings s = settings(4, 4);
        AddOverride other = AddOverride.seededC(CALL_ADD, PUT_ADD, "C0000", Map.of(DATE.plusDays(1), all('C')));
        assertThatThrownBy(() -> step(policy(other, s), day(x -> 300.0), "10:30", s))
                .isInstanceOf(IllegalArgumentException.class).hasMessageContaining(DATE.toString());
    }

    // ---- SEEDED: arm D -------------------------------------------------------------------------------------------

    static final LocalDate DONOR = DATE.plusDays(7);

    @Test
    void armDTakesTheDonorsDirectionAtTheSameStep() {
        OdteSettings s = settings(4, 4);
        ObjectNode day = day(x -> 0.0); // the target's real ADD is zero
        char[] codes = all('P').toCharArray();
        codes[0] = 'C';
        codes[1] = '0';
        codes[2] = '-';
        AddOverridePolicy p = policy(armD(DONOR), s, Map.of(DONOR, new String(codes)), new AddOverrideLog(s));
        EntryPolicy.Step c = step(p, day, "10:00", s);
        assertThat(c.callScore()).isEqualTo(5);
        assertThat(c.putScore()).isEqualTo(4);
        EntryPolicy.Step zero = step(p, day, "10:05", s);
        assertThat(zero.callScore() + zero.putScore()).as("donor zero: NONE").isEqualTo(8);
        EntryPolicy.Step missing = step(p, day, "10:10", s);
        assertThat(missing.callScore() + missing.putScore()).as("donor missing: NONE, never the target's own")
                .isEqualTo(8);
        assertThat(missing.ruleResults()).containsEntry(CALL_ADD, "FALSE").containsEntry(PUT_ADD, "FALSE");
        EntryPolicy.Step put = step(p, day, "10:15", s);
        assertThat(put.putScore()).as("target zero, donor PUT: arm D uses the donor (unlike arm C)").isEqualTo(5);
    }

    @Test
    void armDKeepsTheTargetsOwnValidityGate() {
        OdteSettings s = settings(4, 4);
        ObjectNode day = day(x -> null); // no ADD on the target
        AddOverridePolicy p = policy(armD(DONOR), s, Map.of(DONOR, all('C')), new AddOverrideLog(s));
        EntryPolicy.Step got = step(p, day, "10:30", s);
        assertThat(got.ruleResults()).containsEntry(CALL_ADD, "UNKNOWN");
        assertThat(got.callScore()).isEqualTo(4);
    }

    // ---- the applied-direction log ------------------------------------------------------------------------------

    @Test
    void theLogRecordsRealAndAppliedCodesPerWindowStep() {
        OdteSettings s = settings(4, 4);
        ObjectNode day = day(x -> x.isBefore(t("10:10")) ? -300.0 : x.isBefore(t("10:20")) ? 0.0 : 300.0);
        AddOverrideLog log = new AddOverrideLog(s);
        AddOverridePolicy p = policy(armC(all('P')), s, Map.of(), log);
        for (String at : List.of("10:00", "10:05", "10:10", "10:15", "10:20", "15:30")) {
            step(p, day, at, s);
        }
        assertThat(log.real(DATE)).startsWith("CC00P.");
        assertThat(log.applied(DATE)).startsWith("PP00P.");
        assertThat(log.real(DATE)).hasSize(STEPS);
        AddOverrideLog again = new AddOverrideLog(s);
        AddOverridePolicy q = policy(armC(all('P')), s, Map.of(), again);
        for (String at : List.of("10:00", "10:05", "10:10", "10:15", "10:20")) {
            step(q, day, at, s);
        }
        assertThat(again.digest()).isEqualTo(log.digest()).hasSize(64);
        assertThat(log.counts()).containsEntry("appliedC", 0).containsEntry("appliedP", 3)
                .containsEntry("applied0", 2).containsEntry("realC", 2).containsEntry("realP", 1);
    }

    @Test
    void theDigestIsSha256OfTheCanonicalLines() throws Exception {
        OdteSettings s = settings(4, 4);
        AddOverrideLog log = new AddOverrideLog(s);
        log.record(DATE, 0, 'C', 'P');
        String real = "C" + ".".repeat(STEPS - 1);
        String applied = "P" + ".".repeat(STEPS - 1);
        byte[] line = (DATE + "|" + real + "|" + applied + "\n").getBytes(java.nio.charset.StandardCharsets.UTF_8);
        String expected = java.util.HexFormat.of()
                .formatHex(java.security.MessageDigest.getInstance("SHA-256").digest(line));
        assertThat(log.digest()).isEqualTo(expected);
    }

    // ---- the decision path: choose is v3's, the gate is v3's ------------------------------------------------------

    static Evaluator evaluator(AddOverridePolicy p, OdteSettings s) {
        SpreadPricer pricer = (spx, vix, now, d, shortK, longK) -> 1.00;
        return new Evaluator(rules(), s, new StrikeSelector(s, pricer, DELTAS), pricer, p);
    }

    static DayResult replay(ObjectNode day, OdteSettings s, AddOverride o) {
        return new BacktestReplay(evaluator(policy(o, s), s), s, CLOSE).replay(parse(day));
    }

    static DayResult replayV3(ObjectNode day, OdteSettings s) {
        SpreadPricer pricer = (spx, vix, now, d, shortK, longK) -> 1.00;
        return new BacktestReplay(new Evaluator(rules(), s, new StrikeSelector(s, pricer, DELTAS), pricer), s, CLOSE)
                .replay(parse(day));
    }

    @Test
    void anInvalidTargetAddStillBlocksEntryWhateverTheOverride() {
        OdteSettings s = settings(5, 4); // CALL already reaches 5 without ADD
        ObjectNode day = day(x -> null);
        for (AddOverride o : List.of(AddOverride.none(CALL_ADD, PUT_ADD), armC(all('C')))) {
            DayResult r = replay(day, s, o);
            assertThat(r.trades()).isEmpty();
            assertThat(r.trace().stream().filter(d -> !d.time().isAfter(t("15:00"))).map(Decision::reason))
                    .allMatch(x -> x.startsWith("DATA_INSUFFICIENT"));
        }
    }

    @Test
    void removingTheOtherSidesPointBreaksATieAndEntersEarlier() {
        OdteSettings s = settings(5, 4);
        ObjectNode day = day(x -> x.isBefore(t("11:00")) ? 300.0 : -300.0); // PUT point ties 5:5 until 11:00
        assertThat(replayV3(day, s).trades().getFirst().entryTime()).isEqualTo(t("11:00"));
        Trade none = replay(day, s, AddOverride.none(CALL_ADD, PUT_ADD)).trades().getFirst();
        assertThat(none.entryTime()).isEqualTo(t("10:00"));
        assertThat(none.side()).isEqualTo(SpreadDirection.BEAR_CALL);
    }

    @Test
    void removingTheOwnPointDelaysRemovesOrSwitchesTheEntry() {
        OdteSettings s = settings(4, 4);
        ObjectNode day = day(x -> -300.0); // v3: CALL 5 at 10:00
        assertThat(replayV3(day, s).trades()).hasSize(1);
        assertThat(replay(day, s, AddOverride.none(CALL_ADD, PUT_ADD)).trades()).as("removed").isEmpty();
        char[] pFirst = all('C').toCharArray();
        pFirst[0] = 'P';
        Trade switched = replay(day, s, armC(new String(pFirst))).trades().getFirst();
        assertThat(switched.side()).as("side change").isEqualTo(SpreadDirection.BULL_PUT);
        assertThat(switched.entryTime()).isEqualTo(t("10:00"));
    }

    @Test
    void aRandomPointCanAddATradeDayAndMoveAnEntryLater() {
        OdteSettings s = settings(4, 4);
        ObjectNode none = day(x -> 300.0);
        ObjectNode zero = day(x -> 0.0);
        assertThat(replayV3(zero, s).trades()).as("v3 has no trade with ADD = 0").isEmpty();
        assertThat(replay(none, s, armC(all('C'))).trades().getFirst().side()).isEqualTo(SpreadDirection.BEAR_CALL);
        AddOverride dDonor = armD(DONOR);
        AddOverridePolicy p = policy(dDonor, s, Map.of(DONOR, "0".repeat(12) + "C".repeat(STEPS - 12)),
                new AddOverrideLog(s));
        DayResult added = new BacktestReplay(evaluator(p, s), s, CLOSE).replay(parse(zero));
        assertThat(added.trades()).as("added day").hasSize(1);
        assertThat(added.trades().getFirst().entryTime()).as("later than any v3 step").isEqualTo(t("11:00"));
    }

    @Test
    void atMostOneTradePerDayAndTheTieRuleIsV3s() {
        OdteSettings s = settings(4, 4);
        ObjectNode day = day(x -> 300.0);
        DayResult r = replay(day, s, armC("CP".repeat(30) + "C"));
        assertThat(r.trades()).hasSize(1);
        OdteSettings tie = settings(5, 5);
        DayResult tied = replay(day(x -> 0.0), tie, armC(all('C')));
        assertThat(tied.trades()).as("real zero: 5:5 tie stays a tie").isEmpty();
        assertThat(tied.trace().getFirst().reason()).isEqualTo("TIED_SCORES");
    }

    @Test
    void anOnUnknownMatchAddRuleIsRefused() {
        OdteSettings s = settings(4, 4);
        assertThatThrownBy(() -> new AddOverridePolicy(rules("MATCH"), s, AddOverride.none(CALL_ADD, PUT_ADD),
                Map.of(), new AddOverrideLog(s))).isInstanceOf(IllegalArgumentException.class)
                .hasMessageContaining("onUnknown");
    }

    @Test
    void separateRunsShareNoState() {
        OdteSettings s = settings(4, 4);
        ObjectNode day = day(x -> 300.0);
        Map<String, List<Trade>> first = new LinkedHashMap<>();
        for (String bits : List.of(all('C'), all('P'), all('C'))) {
            first.put(bits + first.size(), replay(day, s, armC(bits)).trades());
        }
        List<List<Trade>> runs = new ArrayList<>(first.values());
        assertThat(runs.get(0).getFirst().side()).isEqualTo(SpreadDirection.BEAR_CALL);
        assertThat(runs.get(1).getFirst().side()).isEqualTo(SpreadDirection.BULL_PUT);
        assertThat(runs.get(2)).isEqualTo(runs.get(0));
    }
}
