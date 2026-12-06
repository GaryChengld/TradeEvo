"""Synthetic tests for scripts/e008-replay.py (E008 outcome-free layer). No real run file is read."""
import copy
import importlib.util
import itertools
import json
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("e008_replay", HERE / "e008-replay.py")
x = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(x)
rnd = x.rnd

STEPS = rnd.STEPS
CALL, PUT = x.CALL_RULE, x.PUT_RULE
V3_RULES = [
    ("call-below-vwap", "SCORE_CALL", 2), ("call-up-exhaustion", "SCORE_CALL", 2), ("call-vix-rising", "SCORE_CALL", 1),
    (CALL, "SCORE_CALL", 1), ("call-short-above-wall", "SCORE_CALL", 2), ("put-above-vwap", "SCORE_PUT", 2),
    ("put-down-exhaustion", "SCORE_PUT", 2), ("put-vix-falling", "SCORE_PUT", 1), (PUT, "SCORE_PUT", 1),
    ("put-short-below-wall", "SCORE_PUT", 2), ("positive-gamma", "SCORE_BOTH", 1)]
ADD_PARAMS = {CALL: {"field": "add", "operator": "<", "value": 0}, PUT: {"field": "add", "operator": ">", "value": 0}}


def strategy(**settings):
    s = {"entryStart": "10:00", "entryEnd": "15:00", "exitBy": "15:45", "stepMinutes": 5, "maxEntriesPerDay": 1,
         "scoreThreshold": 5, "slippage": 0.05, "enforceMinCredit": False, "trace": True,
         "points": {n: p for n, _, p in V3_RULES}}
    s.update(settings)
    rules = [{"name": n, "rule": "Compare", "params": ADD_PARAMS.get(n, {"field": "x", "operator": ">", "value": 0}),
              "action": a} for n, a, _ in V3_RULES]
    return {"id": "odte-spx-credit-spread", "version": 3, "settings": s, "rules": rules}


def row(date, time, c0=4, p0=4, add=0.0, valid=True, cand_ok=True, vwap="CALL", extra=None):
    """A trace row whose real scores are c0/p0 plus the real ADD point; VWAP rule results follow ``vwap``."""
    rr = {n: "FALSE" for n, _, _ in V3_RULES}
    rr["call-below-vwap"] = "TRUE" if vwap == "CALL" else "FALSE"
    rr["put-above-vwap"] = "TRUE" if vwap == "PUT" else "FALSE"
    q = {k: {"status": "VALID", "ageMinutes": 0} for k in ("spx", "vix", "walls")}
    facts = {"time": time[:5], "spx": 5000.0, "vwap": 4999.0}
    if add is None or not valid:
        q["add"] = {"status": "STALE" if add is not None else "MISSING"}
        rr[CALL] = rr[PUT] = "UNKNOWN"
        c, p = c0, p0
    else:
        q["add"] = {"status": "VALID", "ageMinutes": 0}
        facts["add"] = add
        rr[CALL] = "TRUE" if add < 0 else "FALSE"
        rr[PUT] = "TRUE" if add > 0 else "FALSE"
        c, p = c0 + (add < 0), p0 + (add > 0)
    price = 0.80 if cand_ok else 0.04
    r = {"date": date, "time": time if time.count(":") == 2 else time + ":00", "decision": "NO_TRADE", "side": None,
         "candidate": None, "callScore": c, "putScore": p, "ruleResults": rr, "reason": "x", "warnings": [],
         "facts": facts, "quality": q, "markPrice": 0.33,
         "candidates": {"call": {"direction": "BEAR_CALL", "shortStrike": 5050.0, "longStrike": 5060.0,
                                 "shortDelta": 0.1, "price": price},
                        "put": {"direction": "BULL_PUT", "shortStrike": 4950.0, "longStrike": 4940.0,
                                "shortDelta": 0.1, "price": price}}}
    if extra:
        r.update(extra)
    return r


def day_rows(date, spec):
    """spec: step index -> row kwargs; other steps: no entry possible (both 4, ADD 0)."""
    return [row(date, t, **spec.get(i, {})) for i, t in enumerate(STEPS)]


def run(days, trades=(), errors=(), strat=None):
    trace = [r for d, spec in days.items() for r in day_rows(d, spec)]
    return {"runId": "r", "status": "COMPLETED", "strategy": strat or strategy(),
            "dataDates": sorted(set(days) | set(errors)),
            "details": {"trace": trace, "trades": [dict(t) for t in trades],
                        "dataErrors": [{"date": d, "error": "x"} for d in errors], "days": []}}


def trade(date, time, side, net=12.5):
    short, long_ = (5050.0, 5060.0) if side == "CALL" else (4950.0, 4940.0)
    return {"date": date, "entryTime": time + ":00", "side": side, "shortStrike": short, "longStrike": long_,
            "netPnl": net, "entryFill": 0.75, "exitFill": 0.1, "exitReason": "TAKE_PROFIT", "mae": 1.0}


D1, D2, D3, R1, R2 = "2020-01-02", "2020-01-03", "2020-01-06", "2020-02-03", "2020-02-04"
PERIODS = {"development": [D1, D2, D3], "reference": [R1, R2]}


class View(unittest.TestCase):
    def test_the_view_carries_no_economic_field(self):
        r = run({D1: {0: {"add": -10.0}}}, trades=[trade(D1, "10:00", "CALL")])
        v = x.outcome_free_view(r)
        text = repr(v)
        for word in ("netPnl", "entryFill", "exitFill", "exitReason", "markPrice", "mae", "price", "0.8", "0.33",
                     "spx", "vwap", "facts"):
            self.assertNotIn(word, text, word)
        self.assertEqual(v["trades"], [{"date": D1, "entryTime": "10:00:00", "side": "CALL", "shortStrike": 5050.0,
                                        "longStrike": 5060.0}])
        row0 = v["rows"][D1][0]
        self.assertEqual(set(row0), {"time", "c", "p", "rr", "q", "add", "cand"})
        self.assertEqual(row0["cand"]["CALL"], [5050.0, 5060.0, True])

    def test_data_error_days_are_not_valid_days(self):
        v = x.outcome_free_view(run({D1: {}, D2: {}}, errors=[D3]))
        self.assertEqual(v["validDays"], [D1, D2])
        self.assertNotIn(D3, v["rows"])

    def test_a_missing_window_row_stops(self):
        r = run({D1: {}})
        del r["details"]["trace"][7]
        with self.assertRaises(x.Stop):
            x.outcome_free_view(r)

    def test_mechanism_problems(self):
        self.assertEqual(x.mechanism_problems(strategy()), [])
        bad = [strategy(scoreThreshold=4), strategy(enforceMinCredit=True), strategy(maxEntriesPerDay=2),
               strategy(entryConfirmationSteps=2), strategy(entryEnd="14:00")]
        gate = strategy()
        gate["rules"].append({"name": "g", "rule": "Compare", "params": {}, "action": "GATE"})
        weight = strategy()
        weight["settings"]["points"][CALL] = 2
        unknown = strategy()
        unknown["rules"][3]["onUnknown"] = "MATCH"
        param = strategy()
        param["rules"][3]["params"] = {"field": "add", "operator": "<=", "value": 0}
        for s in bad + [gate, weight, unknown, param]:
            self.assertTrue(x.mechanism_problems(s), s["settings"])


class Decisions(unittest.TestCase):
    def setUp(self):
        self.v = x.outcome_free_view(run({D1: {0: {"add": -5.0}, 1: {"add": 0.0, "c0": 5, "p0": 5},
                                               2: {"add": None}, 3: {"add": 3.0, "cand_ok": False},
                                               4: {"add": 7.0, "c0": 3, "p0": 4}}}))
        self.rows = self.v["rows"][D1]

    def test_real_codes(self):
        self.assertEqual("".join(x.real_code(r) for r in self.rows[:6]), "C0-PP0")

    def test_base_scores_remove_only_the_real_add_point(self):
        self.assertEqual(x.base_scores(self.rows[0], self.v), (4, 4))
        self.assertEqual(x.base_scores(self.rows[4], self.v), (3, 4))
        self.assertEqual(x.base_scores(self.rows[2], self.v), (4, 4))

    def test_decide(self):
        r = self.rows[0]
        self.assertEqual(x.decide(r, 5, 4, self.v), ("10:00:00", "CALL", 5050.0, 5060.0))
        self.assertEqual(x.decide(r, 4, 5, self.v)[1:], ("PUT", 4950.0, 4940.0))
        self.assertIsNone(x.decide(r, 5, 5, self.v))          # tie
        self.assertIsNone(x.decide(r, 4, 4, self.v))          # below threshold
        self.assertEqual(x.decide(r, 6, 5, self.v)[1], "CALL")   # both pass, higher wins
        self.assertIsNone(x.decide(self.rows[2], 9, 0, self.v))  # ADD not valid: gate
        self.assertIsNone(x.decide(self.rows[3], 0, 9, self.v))  # candidate price <= slippage

    def test_applied_codes_per_arm(self):
        real = x.real_codes(self.v)
        self.assertEqual(x.applied_codes(self.v, "A", None, real)[D1][:5], "C0-PP")
        self.assertEqual(x.applied_codes(self.v, "B", None, real)[D1][:5], "00-00")
        entry = {"calls": {D1: "P" * 61}}
        self.assertEqual(x.applied_codes(self.v, "C", entry, real)[D1][:5], "P0-PP")
        donor_real = dict(real, **{D2: "C0-P" + "0" * 57})
        entry = {"donors": {D1: D2}}
        self.assertEqual(x.applied_codes(self.v, "D", entry, donor_real)[D1][:5], "C0-P0")

    def test_replay_takes_the_first_eligible_step(self):
        real = x.real_codes(self.v)
        a = x.replay(self.v, x.applied_codes(self.v, "A", None, real))
        self.assertEqual(a[D1], ("10:00:00", "CALL", 5050.0, 5060.0))
        b = x.replay(self.v, x.applied_codes(self.v, "B", None, real))
        self.assertIsNone(b[D1])  # 10:05 is a 5:5 tie, 10:15 has no valid candidate, 10:20 is 3:4

    def test_digest_matches_the_engine_log_format(self):
        real = x.real_codes(self.v)
        applied = x.applied_codes(self.v, "C", {"calls": {D1: "P" * 61}}, real)
        want = rnd.log_digest({D1: (real[D1], applied[D1])})
        self.assertEqual(x.digest(real, applied), want)


class Binding(unittest.TestCase):
    def test_categories_at_the_entry_step_and_over_the_whole_day(self):
        days = {
            D1: {0: {"add": -1.0}},                                   # self: 4+1 -> 4 below: no trade at T
            D2: {0: {"add": -1.0, "c0": 5, "p0": 5}},                 # tie after removal (6:5 -> 5:5)
            D3: {0: {"add": 1.0, "c0": 4, "p0": 6}, 1: {"add": 0.0}}, # PUT 7 -> 6, still opens: not binding
            R1: {0: {"add": -1.0, "c0": 5, "p0": 6, "vwap": "PUT"}},  # CALL loses 6:6? no: real 6:6 tie, v3 skips
            R2: {0: {"add": 1.0, "c0": 6, "p0": 4}, 1: {"add": -1.0, "c0": 5, "p0": 4}},
        }
        # R1 real is 6:6 tie at 10:00 -> no v3 entry; R2: 10:00 6:5 CALL opens (the PUT point is the other side's)
        r = run(days, trades=[trade(D1, "10:00", "CALL"), trade(D2, "10:00", "CALL"), trade(D3, "10:00", "PUT"),
                              trade(R2, "10:00", "CALL")])
        v = x.outcome_free_view(r)
        rep = x.binding_count(v, PERIODS)
        per = {t["date"]: t for t in rep["trades"]}
        self.assertEqual(per[D1]["category"], "SELF_BELOW")
        self.assertTrue(per[D1]["triggered"])
        self.assertTrue(per[D1]["decisionBinding"])
        self.assertEqual(per[D2]["category"], "TIE")
        self.assertEqual(per[D3]["category"], "NOT_BINDING")
        self.assertTrue(per[D3]["triggered"])
        self.assertTrue(per[D3]["armBUnchanged"])
        self.assertEqual(per[R2]["category"], "NOT_BINDING")
        self.assertFalse(per[R2]["triggered"])
        self.assertTrue(per[R2]["otherSideAddTrue"])
        self.assertEqual(rep["counts"]["combined"]["all"]["trades"], 4)
        self.assertEqual(rep["counts"]["combined"]["all"]["decisionBinding"], 2)
        self.assertEqual(rep["counts"]["reference"]["all"]["trades"], 1)
        self.assertEqual(rep["counts"]["combined"]["CALL"]["scoreAtThreshold"], 1)

    def test_removing_the_other_sides_point_can_enter_earlier(self):
        days = {D1: {0: {"add": 1.0, "c0": 5, "p0": 4}, 2: {"add": -1.0, "c0": 5, "p0": 4}}}
        # v3: 10:00 is 5:5 tie (PUT point), 10:05 4:4, 10:10 CALL 6:4 opens. Arm B: 10:00 5:4 CALL opens earlier.
        v = x.outcome_free_view(run(days, trades=[trade(D1, "10:10", "CALL")]))
        t = x.binding_count(v, PERIODS)["trades"][0]
        self.assertEqual(t["category"], "NOT_BINDING")
        self.assertEqual(t["armB"], "EARLIER")
        self.assertFalse(t["armBUnchanged"])


class Reach(unittest.TestCase):
    def test_exact_arm_c_reach_equals_brute_force(self):
        spec = {0: {"add": 1.0, "c0": 4, "p0": 4}, 1: {"add": -1.0, "c0": 4, "p0": 3},
                2: {"add": 0.0, "c0": 5, "p0": 3}, 3: {"add": 2.0, "c0": 4, "p0": 4}}
        v = x.outcome_free_view(run({D1: spec}))
        real = x.real_codes(v)
        got = x.reach_c(v, real)[D1]
        brute = set()
        for bits in itertools.product("CP", repeat=4):
            calls = {D1: "".join(bits) + "C" * 57}
            e = x.replay(v, x.applied_codes(v, "C", {"calls": calls}, real))[D1]
            brute.add(e)
        self.assertEqual(got, brute)

    def test_a_real_zero_stays_zero_in_arm_c_reach(self):
        v = x.outcome_free_view(run({D1: {}}))      # every step: ADD 0, scores 4:4 (a point would open)
        real = x.real_codes(v)
        self.assertEqual(x.reach_c(v, real)[D1], {None})

    def test_exact_arm_d_reach_is_the_union_over_donors(self):
        days = {D1: {0: {"add": 0.0, "c0": 4, "p0": 4}}, D2: {0: {"add": -1.0}}, D3: {0: {"add": 1.0}},
                R1: {}, R2: {}}
        v = x.outcome_free_view(run(days))
        real = x.real_codes(v)
        got = x.reach_d(v, real, PERIODS)[D1]
        self.assertEqual(got, {("10:00:00", "CALL", 5050.0, 5060.0), ("10:00:00", "PUT", 4950.0, 4940.0)})
        self.assertEqual(x.reach_d(v, real, PERIODS)[R1], {None})

    def test_grid_report_and_universe_sizes(self):
        days = {D1: {0: {"add": 0.0}, 3: {"add": None, "c0": 9}}, D2: {0: {"add": -1.0}}, D3: {}, R1: {}, R2: {}}
        v = x.outcome_free_view(run(days, trades=[trade(D2, "10:00", "CALL")]))
        rep = x.reach(v, PERIODS)
        self.assertGreaterEqual(rep["universe"]["gridSuperset"], rep["universe"]["reachableUnion"])
        # the same identity on two days counts twice: every day's default steps can open at 10:05 on both sides
        self.assertGreaterEqual(rep["universe"]["gridSuperset"], 5 * 2)
        self.assertTrue(all(len(e) == 5 for e in rep["grid"]))
        self.assertEqual(rep["universe"]["label"]["gridSuperset"], "conservative superset")
        self.assertEqual(rep["steps"]["blockedOnlyByAdd"], 1)
        self.assertIn("possibleAdded", rep["days"]["C"])
        self.assertEqual(rep["days"]["B"]["removed"], 1)
        self.assertGreaterEqual(rep["pivotal"]["steps"], 2)


class Seeds(unittest.TestCase):
    def test_categories_against_v3(self):
        v3 = {D1: ("10:10:00", "CALL", 1, 2), D2: ("10:00:00", "CALL", 1, 2), D3: None, R1: ("10:00:00", "PUT", 3, 4),
              R2: ("10:30:00", "PUT", 3, 4)}
        s = {D1: ("10:00:00", "CALL", 1, 2), D2: None, D3: ("11:00:00", "PUT", 3, 4), R1: ("10:00:00", "PUT", 3, 4),
             R2: ("10:30:00", "CALL", 1, 2)}
        cats = x.day_categories(v3, s)
        self.assertEqual(cats, {D1: "EARLIER_SAME_SIDE", D2: "REMOVED", D3: "ADDED", R1: "UNCHANGED",
                                R2: "SAME_TIME_OPPOSITE_SIDE"})

    def test_seed_summary_counts_unique_sequences_with_full_weights(self):
        v3 = {D1: ("10:00:00", "CALL", 1, 2), D2: None}
        seeds = {"C0000": dict(v3), "C0001": dict(v3), "C0002": {D1: None, D2: None}}
        rep = x.seed_summary(seeds, v3, PERIODS)
        self.assertEqual(rep["seeds"], 3)
        self.assertEqual(rep["identicalToV3"], 2)
        self.assertEqual(rep["uniqueSequences"], 2)
        self.assertEqual(rep["trades"]["values"], [1, 1, 0])


class Shuffle(unittest.TestCase):
    def test_frequencies_runs_and_alignment(self):
        real = {D1: "CCPP0-" + "0" * 55}
        applied = {D1: "PPPP0-" + "0" * 55}
        rr = {D1: [{"call-below-vwap": "TRUE", "put-above-vwap": "FALSE"}] * 61}
        st = x.code_stats(real, applied, rr, None)
        self.assertEqual(st["counts"], {"C": 0, "P": 4, "0": 56, "-": 1})
        self.assertAlmostEqual(st["lag1Agreement"], 57 / 58)  # consecutive pairs of valid steps only
        self.assertEqual(st["runLengths"]["P"], [4])
        self.assertAlmostEqual(st["alignment"]["vwap"], 0.0)
        st2 = x.code_stats(real, real, rr, None)
        self.assertAlmostEqual(st2["alignment"]["vwap"], 0.5)
        self.assertAlmostEqual(st2["lag1Agreement"], 56 / 58)



def mixed_days():
    """Five days with varied ADD paths, ties and invalid steps (synthetic)."""
    import random
    g = random.Random(7)
    days = {}
    for d in (D1, D2, D3, R1, R2):
        spec = {}
        for i in range(61):
            k = g.random()
            spec[i] = {"add": None if k < 0.05 else g.choice((-3.0, 0.0, 2.0)), "c0": g.choice((3, 4, 4, 5)),
                       "p0": g.choice((3, 4, 4, 5)), "cand_ok": g.random() > 0.05}
        days[d] = spec
    return days


def v3_trades(days):
    v = x.outcome_free_view(run(days))
    real = x.real_codes(v)
    a = x.replay(v, x.applied_codes(v, "A", None, real))
    return [trade(d, e[0][:5], e[1]) for d, e in a.items() if e]


class Coverage(unittest.TestCase):
    def setUp(self):
        days = mixed_days()
        self.run_ = run(days, trades=v3_trades(days))
        self.v = x.outcome_free_view(self.run_)
        self.m = rnd.build_manifest(PERIODS, n_seeds=6)
        self.align = x.alignment_rows(self.run_, self.v["validDays"])
        self.cov = x.coverage(self.v, self.m, self.align)

    def test_every_seed_is_replayed_and_digested(self):
        ids = [f"C{i:04d}" for i in range(6)] + [f"D{i:04d}" for i in range(6)]
        self.assertEqual(sorted(self.cov["entries"]), ids)
        self.assertEqual(sorted(self.cov["digests"]), ["A", "B"] + ids)
        self.assertEqual(self.cov["arms"]["C"]["summary"]["seeds"], 6)
        real = x.real_codes(self.v)
        e = self.m["arms"]["D"][2]
        self.assertEqual(self.cov["digests"]["D0002"], x.digest(real, x.applied_codes(self.v, "D", e, real)))

    def test_seed_entries_lie_in_the_exact_reach_sets_and_the_grid(self):
        sets = self.cov["reach"]["exactSets"]
        grid = set(map(tuple, self.cov["reach"]["grid"]))
        for sid, seq in self.cov["entries"].items():
            for d, e in seq.items():
                self.assertIn(e, [tuple(z) if z else None for z in sets[sid[0]][d]], (sid, d))
                if e:
                    self.assertIn((d,) + e, grid)

    def test_identical_seeds_keep_their_weight(self):
        m = dict(self.m)
        m["arms"] = {"C": [self.m["arms"]["C"][0]] * 2 + self.m["arms"]["C"][2:], "D": self.m["arms"]["D"]}
        m["arms"]["C"] = [dict(e, seedId=f"C{i:04d}") for i, e in enumerate(m["arms"]["C"])]
        cov = x.coverage(self.v, m, self.align)
        vals = cov["arms"]["C"]["summary"]["trades"]["values"]
        self.assertEqual(len(vals), 6)
        self.assertEqual(vals[0], vals[1])

    def test_manifest_problems_stop(self):
        bad = dict(self.m, periods={"development": [D1, D2], "reference": [R1, R2]})
        with self.assertRaises(x.Stop):
            x.coverage(self.v, bad, self.align)
        dup = dict(self.m)
        dup["arms"] = {"C": self.m["arms"]["C"][:5] + [self.m["arms"]["C"][0]], "D": self.m["arms"]["D"]}
        with self.assertRaises(x.Stop):
            x.coverage(self.v, dup, self.align)
        short = dict(self.m)
        short["arms"] = {"C": self.m["arms"]["C"][:5], "D": self.m["arms"]["D"]}
        with self.assertRaises(x.Stop):
            x.coverage(self.v, short, self.align)

    def test_v3_trades_must_equal_the_replay(self):
        r = copy.deepcopy(self.run_)
        r["details"]["trades"] = r["details"]["trades"][1:]
        with self.assertRaises(x.Stop):
            x.coverage(x.outcome_free_view(r), self.m, self.align)

    def test_reach_facts_are_reported_without_a_decision(self):
        f = self.cov["insufficientReachFacts"]
        for k in ("decisionBinding", "pivotalSteps", "pivotalDays", "C.uniqueSequences", "D.identicalToV3Share",
                  "C.tradeIqr"):
            self.assertIn(k, f)
        self.assertIn("Coverage Review", f["decision"])

    def test_the_summary_drops_only_the_bulk_parts(self):
        s = x.coverage_summary(self.cov)
        for k in ("entries", "digests", "v3", "armBEntries"):
            self.assertNotIn(k, s)
        self.assertNotIn("exactSets", s["reach"])
        self.assertNotIn("grid", s["reach"])
        self.assertEqual(s["binding"], self.cov["binding"])
        self.assertEqual(s["arms"], self.cov["arms"])
        self.assertEqual(s["format"], "e008-coverage-summary/1")

    def test_the_coverage_record_has_no_economic_field(self):
        text = repr(self.cov)
        for word in ("netPnl", "entryFill", "exitFill", "price", "mae", "markPrice"):
            self.assertNotIn(word, text)


class Integrity(unittest.TestCase):
    def test_add_rule_results_must_match_the_code(self):
        r = run({D1: {0: {"add": -1.0}}})
        r["details"]["trace"][0]["ruleResults"][CALL] = "FALSE"
        with self.assertRaises(x.Stop):
            x.outcome_free_view(r)

    def test_a_failed_run_or_two_trades_a_day_stop(self):
        r = run({D1: {}})
        r["status"] = "FAILED"
        with self.assertRaises(x.Stop):
            x.outcome_free_view(r)
        r = run({D1: {}}, trades=[trade(D1, "10:00", "CALL"), trade(D1, "11:00", "PUT")])
        with self.assertRaises(x.Stop):
            x.outcome_free_view(r)

    def test_quantile7(self):
        from fractions import Fraction as F
        self.assertEqual(x.quantile7([1, 2, 3, 4], F(1, 4)), F(7, 4))
        self.assertEqual(x.quantile7([4, 1, 3, 2], F(1, 2)), F(5, 2))
        self.assertEqual(x.quantile7([5], F(3, 4)), 5)
        self.assertEqual(x.quantile7(list(range(1001)), F(95, 100)), 950)
        self.assertIsNone(x.quantile7([], F(1, 2)))

    def test_scenario_fill_check(self):
        r = run({D1: {}})
        r["details"]["trace"][0]["candidates"]["call"]["price"] = 0.08   # passes 0.08 - 0.05 > 0, fails at 0.6
        ids = [(D1, "10:00:00", "CALL", 5050.0, 5060.0), (D1, "10:05:00", "PUT", 4950.0, 4940.0)]
        self.assertEqual(x.scenario_fill_problems(r, ids, 0.6, 0.05, 10), [(D1, "10:00:00", "CALL", 5050.0, 5060.0)])
        self.assertEqual(x.scenario_fill_problems(r, ids, 1.0, 0.05, 10), [])

    def test_scenario_fill_coverage_separates_theoretical_reachable_and_selected(self):
        r = run({D1: {}})
        r["details"]["trace"][0]["candidates"]["call"]["price"] = 0.08   # 0.08 - 0.05 > 0, but 0.6 x 0.08 - 0.05 < 0
        bad = [D1, "10:00:00", "CALL", 5050.0, 5060.0]
        good = [D1, "10:05:00", "PUT", 4950.0, 4940.0]
        cov = {"reach": {"grid": [bad, good], "exactSets": {"C": {D1: [good[1:]]}}},
               "v3": {D1: good[1:]}, "armBEntries": {D1: None},
               "entries": {"C0000": {D1: good[1:]}, "C0007": {D1: None}}}
        cells = {"a1.0-b1.0": (None, 0.05, 10), "a0.6-b0.6": (0.6, 0.05, 10), "a1.0-b0.6": (1.0, 0.05, 10)}
        out = x.scenario_fill_coverage(r, cov, cells)
        c = out["cells"]["a0.6-b0.6"]
        self.assertEqual(c["theoretical"]["invalidIdentities"], [bad])      # in U, but no seed selects it
        self.assertEqual(c["theoretical"]["label"], "conservative superset of U (grid)")
        self.assertEqual(c["reachable"]["invalid"], 0)
        self.assertEqual(c["selected"]["invalid"], 0)
        self.assertFalse(out["stop"])
        self.assertEqual(out["decision"], "NO SELECTED INVALID FILL")
        self.assertEqual(out["cells"]["a1.0-b1.0"]["theoretical"]["invalid"], 0)
        self.assertEqual(out["cells"]["a1.0-b0.6"]["theoretical"]["invalid"], 0)
        cov["entries"]["C0007"] = {D1: bad[1:]}                             # now a frozen seed selects it
        cov["entries"]["C0003"] = {D1: bad[1:]}
        cov["reach"]["exactSets"]["C"][D1].append(bad[1:])
        out = x.scenario_fill_coverage(r, cov, cells)
        c = out["cells"]["a0.6-b0.6"]
        self.assertTrue(out["stop"])
        self.assertEqual(c["reachable"]["invalidIdentities"], [bad])
        self.assertEqual(c["selected"]["byArm"], {"C": {"seeds": 2, "seedIds": ["C0003", "C0007"]}})
        self.assertEqual(c["selected"]["paritySeedsAffected"], ["C0003"])
        self.assertEqual(c["selected"]["entryTimes"], ["10:00:00"])
        self.assertEqual(c["selected"]["sides"], {"CALL": 1})
        self.assertNotIn("0.08", json.dumps(out))                         # identities and verdicts only

    def test_a_scenario_fill_of_exactly_zero_is_invalid(self):
        self.assertFalse(x.scenario_entry_valid(0.05, None, 0.05, 10))      # price - slippage = 0
        self.assertFalse(x.scenario_entry_valid(1.0, 0.6, 0.05, 0.05))      # min(width, 0.6) - slippage = 0
        self.assertTrue(x.scenario_entry_valid(0.0500001, None, 0.05, 10))
        self.assertTrue(x.scenario_entry_valid(0.0834, 0.6, 0.05, 10))
        self.assertFalse(x.scenario_entry_valid(0.0833, 0.6, 0.05, 10))

    def test_lag_one_never_joins_the_last_step_of_one_day_to_the_first_of_the_next(self):
        applied = {D1: "-" * 60 + "C", D2: "C" + "-" * 60}
        self.assertIsNone(x.code_stats(applied, applied, None, None)["lag1Agreement"])
        applied = {D1: "C-C" + "-" * 58}                                   # no pair across a missing step
        self.assertIsNone(x.code_stats(applied, applied, None, None)["lag1Agreement"])
        applied = {D1: "CCP" + "-" * 58}
        self.assertEqual(x.code_stats(applied, applied, None, None)["lag1Agreement"], 1 / 2)

    def test_seed_summary_bands_each_period_by_its_own_v3_count(self):
        e = ("10:00:00", "CALL", 5050.0, 5060.0)
        v3 = {D1: e, D2: e, D3: None, R1: e, R2: None}
        seeds = {"S1": {D1: e, D2: e, R1: e, R2: e}, "S2": {D1: e}}
        s = x.seed_summary(seeds, v3, PERIODS)
        self.assertEqual(s["byPeriod"]["development"]["v3"], 2)
        self.assertEqual(s["byPeriod"]["development"]["band"], [2, 2])
        self.assertEqual(s["byPeriod"]["development"]["inBand"], 1)
        self.assertEqual(s["byPeriod"]["reference"]["band"], [1, 1])
        self.assertEqual(s["byPeriod"]["reference"]["inBand"], 0)

    def test_donor_stats(self):
        real = {D1: "0C-P" + "0" * 57, D2: "C-0C" + "0" * 57}
        s = x.donor_stats(real, {D1: D2})
        self.assertEqual(s["targetValid"], 60)
        self.assertEqual(s["targetInvalid"], 1)
        self.assertEqual(s["donorInvalid"], 1)
        self.assertEqual(s["targetZeroDonorDirection"], 1)
        self.assertEqual(s["targetDirectionDonorNone"], 1)
        self.assertEqual(s["directionChanged"], 3)  # 0->C, C->0, P->C

    def test_leaders(self):
        v = x.outcome_free_view(run({D1: {0: {"add": -1.0, "c0": 5, "p0": 4}, 1: {"c0": 3, "p0": 4}}}))
        self.assertEqual(x.leaders(v)[D1][:3], "CP=")


if __name__ == "__main__":
    unittest.main()
