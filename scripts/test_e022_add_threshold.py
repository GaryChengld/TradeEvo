"""Unit tests of the E022 driver (design revision 1, section 21) on synthetic traces. No real data is read.

Run from scripts/: python -B -m unittest test_e022_add_threshold
"""
import contextlib
import copy
import importlib.util
import io
import json
import math
import tempfile
import unittest
from fractions import Fraction as F
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
STRAT = REPO / "strategies" / "odte-spx-credit-spread"


def _load(name, filename):
    spec = importlib.util.spec_from_file_location(name, HERE / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


e22 = _load("e022", "e022-add-threshold.py")
rp, sc, drv = e22.rp, e22.sc, e22.drv
Stop = e22.Stop
V3 = json.loads((STRAT / "odte-spx-credit-spread.json").read_bytes())
REFS = {c: (V3 if c == e22.BASE else json.loads((STRAT / "experiments" / "E004" / f"{c}.json").read_bytes()))
        for c in e22.CELLS}


# --- synthetic trace fixture ----------------------------------------------------------------------------------------

def code_of(status, add, t):
    """The fixture's own threshold code, independent of the module under test."""
    if status != "VALID":
        return "-"
    return "C" if add < -t else "P" if add > t else "0"


def row(date, i, add=0, status="VALID", age=0, c0=0, p0=0, q=True, price=1.0, t=0, src=None):
    code = code_of(status, add, t)
    rr = rp.RULE_RESULTS[code]
    quality = {k: {"status": "VALID", "ageMinutes": 0} for k in rp.QUALITY_KEYS}
    if not q:
        quality["walls"] = {"status": "MISSING"}
    quality["add"] = {"status": status} if status == "MISSING" else {"status": status, "ageMinutes": age}
    facts = {"spx": 5000.0, "time": rp.STEPS[i]}
    if status == "VALID":
        facts["add"] = add
    return {"date": date, "time": rp.HMS[i], "callScore": c0 + (code == "C"), "putScore": p0 + (code == "P"),
            "ruleResults": {e22.CALL_RULE: rr[0], e22.PUT_RULE: rr[1], "call-below-vwap": "FALSE"},
            "quality": quality, "facts": facts, "decision": "NO_TRADE", "reason": None, "side": None,
            "candidate": None, "markPrice": None, "warnings": [],
            "candidates": {"call": {"shortStrike": 5100, "longStrike": 5110, "price": price},
                           "put": {"shortStrike": 4900, "longStrike": 4890, "price": price}}}


def day(date, spec=None):
    """spec: step index -> keyword arguments of row(); every other step has a VALID ADD of 0 and no score."""
    spec = spec or {}
    return [row(date, i, **spec.get(i, {})) for i in range(len(rp.HMS))]


DAYS = {
    "2026-05-04": {2: {"c0": 5, "add": -100}},                                  # score-only change
    "2026-05-05": {2: {"c0": 4, "add": -100}},                                  # cancelled
    "2026-05-06": {0: {"c0": 4, "add": -100}, 6: {"c0": 5, "add": -100}},       # delayed
    "2026-05-07": {0: {"c0": 4, "p0": 5, "add": -100}, 3: {"c0": 4, "add": -200}},   # tie broken earlier
    "2026-09-08": {1: {"c0": 5, "p0": 4, "add": 100}},                          # added day
    "2026-09-09": {0: {"add": 16.5}, 1: {"p0": 4, "add": 16.5, "age": 5}, 2: {"add": 16.5, "age": 10},
                   3: {"add": 16.5, "age": 15, "status": "STALE"}, 12: {"add": 17.25},
                   20: {"add": 16.5}},                           # contaminated; 11:40 is not the 10:00 point
    "2026-09-10": {0: {"c0": 4, "add": -600}},                                  # strong ADD, kept
    "2026-09-11": {0: {"c0": 5, "add": 200}},                                   # own side not triggered
}
for k in range(6):
    DAYS[f"2026-10-0{k + 1}"] = {0: {"c0": 4, "add": -800}}
VIX = {("2026-09-09", "10:00"): 16.5}                  # the field-swap evidence of the 10:00 record


def raw_day(date, spec=None, extra=()):
    """The raw ADD history a day's trace implies: one record per distinct source (step time - age, or the step's
    'src' time), with the trace's value; VIX 18 unless VIX says otherwise. extra: additional (time, add, vix)."""
    spec = spec or {}
    pts = {}
    for i in range(len(rp.HMS)):
        a = dict(status="VALID", age=0, add=0)
        a.update({k: v for k, v in spec.get(i, {}).items() if k in ("status", "age", "add", "src")})
        if a["status"] == "MISSING":
            continue
        if "src" in a:
            t = a["src"]
        else:
            m = int(rp.STEPS[i][:2]) * 60 + int(rp.STEPS[i][3:]) - a["age"]
            t = f"{m // 60:02d}:{m % 60:02d}"
        if t in pts and pts[t]["add"] != a["add"]:
            raise AssertionError(f"{date} {t}: two values for one record")
        pts[t] = {"time": t, "add": a["add"], "vix": VIX.get((date, t), 18.0)}
    for t, add, vix in extra:
        pts[t] = {"time": t, "add": add, "vix": vix}
    hist = [pts[k] for k in sorted(pts, key=lambda x: e22.engine_time(x))]
    return json.dumps({"market_data": {"other_indexes_history": hist}}).encode()


BLOBS = {d: raw_day(d, DAYS[d]) for d in DAYS}


def make_run(days=None, strategy=V3):
    days = days or DAYS
    trace = [r for d in sorted(days) for r in day(d, days[d])]
    run = {"runId": "synthetic", "status": "COMPLETED", "strategy": copy.deepcopy(strategy),
           "dataDates": sorted(days), "manifest": {"dataHash": "h", "engineDirty": False, "engineCommit": "3ffa7cc"},
           "details": {"trace": trace, "trades": [], "dataErrors": []}}
    view = rp.outcome_free_view(run)
    a = rp.replay(view, rp.real_codes(view))
    run["details"]["trades"] = [{"date": d, "entryTime": e[0], "side": e[1], "shortStrike": e[2], "longStrike": e[3]}
                                for d, e in sorted(a.items()) if e]
    return run


def cand_run(run, t, strategy=None):
    """The candidate trace a threshold t produces: ADD rule results and scores recomputed, all else equal."""
    out = copy.deepcopy(run)
    if strategy is not None:
        out["strategy"] = strategy
    for r in out["details"]["trace"]:
        q = r["quality"]["add"]
        k0 = code_of(q["status"], r["facts"].get("add"), 0)
        k = code_of(q["status"], r["facts"].get("add"), t)
        r["callScore"] -= (k0 == "C") - (k == "C")
        r["putScore"] -= (k0 == "P") - (k == "P")
        r["ruleResults"][e22.CALL_RULE], r["ruleResults"][e22.PUT_RULE] = rp.RULE_RESULTS[k]
    return out


RUN = make_run()
COV = None


def setUpModule():
    global COV
    COV = e22.coverage_record(RUN, BLOBS, REFS)


def ent(arm, d):
    e = COV["entries"][arm][d]
    return tuple(e) if e else None


# --- threshold codes ------------------------------------------------------------------------------------------------

class Codes(unittest.TestCase):
    def test_boundaries_are_neutral_and_strict_outside(self):
        for t in (150, 300, 500):
            with self.subTest(t=t):
                self.assertEqual(e22.threshold_code("VALID", t, t), "0")
                self.assertEqual(e22.threshold_code("VALID", -t, t), "0")
                self.assertEqual(e22.threshold_code("VALID", t + 1, t), "P")
                self.assertEqual(e22.threshold_code("VALID", -t - 1, t), "C")
                self.assertEqual(e22.threshold_code("VALID", t + 0.5, t), "P")
                self.assertEqual(e22.threshold_code("VALID", -t - 0.5, t), "C")
                self.assertEqual(e22.threshold_code("VALID", t - 1, t), "0")

    def test_add_zero_scores_no_point_under_v3_and_every_threshold(self):
        for t in (0, 150, 300, 500):
            self.assertEqual(e22.threshold_code("VALID", 0, t), "0")

    def test_missing_stale_invalid_add_is_unknown(self):
        for st in ("MISSING", "STALE", "INVALID"):
            self.assertEqual(e22.threshold_code(st, 999, 150), "-")

    def test_non_finite_valid_add_stops(self):
        for v in (float("nan"), float("inf"), None, True):
            with self.assertRaises(Stop):
                e22.threshold_code("VALID", v, 150)

    def test_projection_at_zero_must_reproduce_v3_codes(self):
        view = rp.outcome_free_view(RUN)
        proj = e22.add_projection(RUN, view["validDays"])
        self.assertEqual(e22.arm_codes(view, proj)["A"], rp.real_codes(view))
        proj["2026-05-04"][2]["add"] = 50       # v3 recorded CALL at this step; the projected value says PUT
        with self.assertRaises(Stop):
            e22.arm_codes(view, proj)

    def test_projection_rejects_bad_age(self):
        run = copy.deepcopy(RUN)
        run["details"]["trace"][0]["quality"]["add"]["ageMinutes"] = 11
        with self.assertRaises(Stop):
            e22.add_projection(run, sorted(DAYS))


# --- replay, transitions, mechanism ---------------------------------------------------------------------------------

class Replay(unittest.TestCase):
    def test_neutral_zone_is_not_a_gate(self):
        # 2026-05-04: |ADD| = 100 is neutral under C, yet the other rules (call 5) still open the entry
        self.assertEqual(ent("C", "2026-05-04"), ("10:10:00", "CALL", 5100, 5110))

    def test_score_only_change_is_not_a_changed_day(self):
        self.assertEqual(COV["transitions"]["C"]["2026-05-04"], "pointRemovedEntryKept")
        self.assertEqual(ent("C", "2026-05-04"), ent("A", "2026-05-04"))

    def test_cancelled_entry(self):
        self.assertEqual(COV["transitions"]["C"]["2026-05-05"], "lostDayNoTrade")
        self.assertIsNone(ent("C", "2026-05-05"))
        self.assertTrue(COV["lostAtEntryStep"]["C"]["2026-05-05"])

    def test_delayed_entry(self):
        self.assertEqual(COV["transitions"]["C"]["2026-05-06"], "lostReplacedLater")
        self.assertEqual(ent("C", "2026-05-06")[0], "10:30:00")

    def test_tie_broken_earlier_entry_is_legitimate(self):
        self.assertEqual(COV["transitions"]["C"]["2026-05-07"], "keptDisplacedByEarlier")
        self.assertEqual(ent("C", "2026-05-07"), ("10:00:00", "PUT", 4900, 4890))
        self.assertEqual(COV["transitions"]["D"]["2026-05-07"], "lostReplacedEarlier")

    def test_added_day(self):
        self.assertIsNone(ent("A", "2026-09-08"))
        self.assertEqual(COV["transitions"]["C"]["2026-09-08"], "addedTradeDay")
        self.assertEqual(ent("C", "2026-09-08")[1], "CALL")

    def test_strong_add_keeps_entry_in_every_arm(self):
        for arm in "CDE":
            self.assertEqual(COV["transitions"][arm]["2026-09-10"], "unchanged")

    def test_arm_b_matches_zero_weight_replay(self):
        self.assertIsNone(ent("B", "2026-05-05"))
        self.assertEqual(ent("B", "2026-09-08")[1], "CALL")

    def test_counts_separate_point_removed_from_decision_changed(self):
        c = COV["transitionCounts"]["C"]["combined"]
        self.assertEqual(c["changedDays"], 5)
        self.assertGreater(c["addPointRemovedAtEntryStep"], c["entryNotOpenAtItsStep"])
        self.assertEqual(c["entryNotOpenAtItsStep"], 3)

    def _mech(self, mutate):
        view = rp.outcome_free_view(RUN)
        proj = e22.add_projection(RUN, view["validDays"])
        applied = e22.arm_codes(view, proj)
        outcomes = rp.step_outcomes(view)
        v3 = rp.check_v3(view, outcomes, applied["A"])
        binding = {t["date"]: t["decisionBinding"] for t in rp.binding_count(view, e22.periods_of(view["validDays"]))
                   ["trades"]}
        entries = rp.replay(view, applied["C"], outcomes)
        args = [view, outcomes, applied["A"], applied["C"], v3, entries, binding]
        mutate(args)
        return e22.transitions(*args)

    def test_mechanism_flip_at_v3_step_stops(self):
        def m(a):
            a[1] = copy.deepcopy(a[1])
            a[1]["2026-05-04"][2]["0"] = ("10:10:00", "PUT", 4900, 4890)
            a[5] = rp.replay(a[0], a[3], a[1])
        with self.assertRaisesRegex(Stop, "changes the OPEN at v3's own step"):
            self._mech(m)

    def test_mechanism_lost_non_binding_stops(self):
        def m(a):
            a[6] = dict(a[6], **{"2026-05-05": False})
        with self.assertRaises(Stop):
            self._mech(m)

    def test_mechanism_new_open_without_tie_stops(self):
        d = "2026-09-08"                                   # no v3 trade; its only tie (10:05) is made to stay shut
        def m(a):
            a[1] = copy.deepcopy(a[1])
            a[1][d][1]["0"] = None
            a[1][d][5]["P"] = ("10:25:00", "PUT", 4900, 4890)          # an OPEN where v3 had no tie
            a[3] = dict(a[3], **{d: a[3][d][:5] + "P" + a[3][d][6:]})
            a[5] = rp.replay(a[0], a[3], a[1])
        with self.assertRaisesRegex(Stop, "does not come from a v3 tie"):
            self._mech(m)

    def test_e008_binding_mismatch_stops(self):
        good = {"binding": {"trades": [{"date": d, "decisionBinding": b, "netPnl": 1}
                                       for d, b in COV["binding"]["verdicts"].items()]}, "other": {"exitFill": 1}}
        verdicts = e22.e008_binding_verdicts(json.dumps(good).encode())
        self.assertEqual(verdicts, COV["binding"]["verdicts"])          # only date -> verdict is kept
        bad = {d: not b for d, b in verdicts.items()}
        with self.assertRaises(Stop):
            e22.coverage_record(RUN, BLOBS, REFS, bad)
        self.assertTrue(e22.coverage_record(RUN, BLOBS, REFS, verdicts)["binding"]["e008Reproduced"])

    def test_arm_b_transitions_and_table(self):
        t = COV["transitions"]["B"]
        self.assertEqual(t["2026-05-04"], "pointRemovedEntryKept")      # not binding: kept without ADD
        self.assertEqual(t["2026-09-10"], "lostDayNoTrade")
        rows = {r["arm"]: r for r in COV["phase2aTable"]}
        self.assertEqual(list(rows), ["C", "D", "E", "B"])
        c = rows["C"]
        self.assertEqual((c["originalOpenInvalidatedAtItsStep"], c["removedTrades"], c["earlierEntries"],
                          c["laterEntries"], c["addedTradeDays"], c["changedDaysCombined"]), (3, 2, 1, 1, 1, 5))
        self.assertEqual(c["originalBindingTradesLosingAddPoint"], 3)
        self.assertEqual(c["sideChanges"], 1)                           # 2026-05-07: CALL -> earlier PUT
        self.assertEqual(c["finalTradeCount"], COV["transitionCounts"]["C"]["combined"]["armTrades"])
        self.assertGreaterEqual(COV["transitionCounts"]["C"]["combined"]["criticalDays"], 5)


# --- reach, strength, monthly ---------------------------------------------------------------------------------------

class Reach(unittest.TestCase):
    def r(self, comb, dev, ref):
        return e22.reach({"C": {"combined": comb, "development": dev, "reference": ref}})

    def test_combined_boundary_9_10(self):
        self.assertTrue(self.r(9, 5, 4)["insufficientReach"])
        self.assertFalse(self.r(10, 5, 5)["insufficientReach"])

    def test_period_boundary_2_3(self):
        self.assertTrue(self.r(12, 2, 10)["insufficientReach"])
        self.assertTrue(self.r(12, 10, 2)["insufficientReach"])
        self.assertFalse(self.r(12, 3, 9)["insufficientReach"])

    def test_label_reachability(self):
        none = self.r(0, 0, 0)["labelReachability"]["C"]
        self.assertTrue(none["R2"].startswith("cannot"))
        self.assertFalse(none["advantagePossible"])
        one_period = self.r(4, 4, 0)["labelReachability"]["C"]
        self.assertTrue(one_period["R3"].startswith("cannot"))
        self.assertTrue(one_period["R8a"].startswith("possible"))
        single = self.r(1, 1, 0)["labelReachability"]["C"]
        self.assertTrue(single["R8a"].startswith("cannot"))
        full = e22.reach({"C": {"combined": 12, "development": 6, "reference": 6}}, {"C": 140}, 111)
        self.assertTrue(full["labelReachability"]["C"]["R6"].startswith("cannot"))      # 140 > 133
        self.assertFalse(full["labelReachability"]["C"]["advantagePossible"])
        low = e22.reach({"C": {"combined": 12, "development": 6, "reference": 6}}, {"C": 88}, 111)
        self.assertTrue(low["labelReachability"]["C"]["R6"].startswith("cannot"))       # 88 < 89
        ok = e22.reach({"C": {"combined": 12, "development": 6, "reference": 6}}, {"C": 133}, 111)
        self.assertTrue(ok["labelReachability"]["C"]["advantagePossible"])

    def test_fixture_reach_is_insufficient(self):
        self.assertEqual(COV["reach"]["changedDays"]["C"], {"development": 3, "reference": 2, "combined": 5})
        self.assertTrue(COV["reach"]["insufficientReach"])


class Strength(unittest.TestCase):
    def test_groups(self):
        for s, g in ((-5, "S<=0"), (0, "S<=0"), (0.5, "(0,150]"), (150, "(0,150]"), (150.5, "(150,300]"),
                     (300, "(150,300]"), (500, "(300,500]"), (1000, "(500,1000]"), (1000.5, ">1000")):
            self.assertEqual(e22.group_of(s), g, s)

    def test_side_sign(self):
        self.assertEqual(e22.strength("CALL", -200), 200)
        self.assertEqual(e22.strength("PUT", -200), -200)

    def test_populations_sum(self):
        p = COV["strength"]["populations"]
        n = p["allTrades"]["combined"]["n"]
        self.assertEqual(n, sum(p[k]["combined"]["n"] for k in ("G1_decisionBinding", "G2_triggeredNotBinding",
                                                                 "G3_ownSideNotTriggered")))
        self.assertEqual(p["G3_ownSideNotTriggered"]["combined"]["n"], 1)      # 2026-09-11
        self.assertEqual(COV["tradeStrengthGroup"]["2026-09-11"], "S<=0")
        self.assertEqual(COV["tradeStrengthGroup"]["2026-10-01"], "(500,1000]")


class Monthly(unittest.TestCase):
    def test_denominators_and_decisive_points(self):
        may = COV["monthly"]["months"]["2026-05"]
        self.assertEqual(may["validAdd"]["n"], 4 * 61)
        self.assertEqual(may["dataGate"]["n"], 4 * 61)
        self.assertEqual(may["entryPossible"]["n"], 6)
        self.assertEqual(may["entryPossible"]["decisiveV3Point"]["n"], 4)
        self.assertEqual(may["entryPossible"]["decisiveV3Point"]["removedShare"], {"C": 0.75, "D": 1.0, "E": 1.0})
        # step-level binding is not trade binding: of the 4 decisive steps, 3 are v3's actual entries (05-05 10:10,
        # 05-06 10:00, 05-07 10:15); 05-07 10:00 is a tie, not an entry
        self.assertEqual(may["entryPossible"]["actualEntryBinding"]["n"], 3)
        self.assertEqual(may["entryPossible"]["actualEntryBinding"]["removedShare"]["C"], F(2, 3).__float__())

    def test_data_gate_excludes_quality_failures(self):
        run = make_run({"2026-05-04": {k: {"q": False} for k in range(10)}})
        cov = e22.coverage_record(run, {"2026-05-04": raw_day("2026-05-04")}, REFS)
        m = cov["monthly"]["months"]["2026-05"]
        self.assertEqual((m["validAdd"]["n"], m["dataGate"]["n"]), (61, 51))


# --- contamination ---------------------------------------------------------------------------------------------------

class Contamination(unittest.TestCase):
    def test_labels(self):
        pts = {(p["time"], p["label"]) for p in COV["contamination"]["points"]}
        self.assertEqual(pts, {("10:00", "CONFIRMED CONTAMINATION"), ("11:00", "SUSPECTED CONTAMINATION"),
                               ("11:40", "SUSPECTED CONTAMINATION")})

    def test_source_matching_is_engine_as_of_everywhere(self):
        m = COV["contamination"]["sourceMatching"]
        self.assertEqual(m["inconsistentWithTrace"], 0)
        self.assertEqual(m["steps"], len(DAYS) * 61)

    def test_one_point_used_at_several_steps_then_stale_then_replaced(self):
        p = next(p for p in COV["contamination"]["points"] if p["time"] == "10:00")
        self.assertEqual([s["step"] for s in p["steps"]], ["10:00:00", "10:05:00", "10:10:00", "10:15:00"])
        self.assertEqual([s["status"] for s in p["steps"]], ["VALID"] * 3 + ["STALE"])     # expired at age 15
        self.assertEqual([s["ageMinutes"] for s in p["steps"]], [0, 5, 10, 15])          # 10:20 has a newer record
        self.assertEqual({s["matchMethod"] for s in p["steps"]}, {"ENGINE AS-OF SOURCE"})
        s = p["steps"][1]
        self.assertEqual(s["v3"]["code"], "P")
        self.assertEqual(s["arms"]["C"]["scoreChange"], {"call": 0, "put": -1})
        self.assertTrue(s["arms"]["C"]["openDecisionChanged"])
        self.assertTrue(s["arms"]["C"]["dayEntryIdentityDiffers"])

    def test_same_value_in_different_records_is_not_conflated(self):
        p10 = next(p for p in COV["contamination"]["points"] if p["time"] == "10:00")
        p1140 = next(p for p in COV["contamination"]["points"] if p["time"] == "11:40")
        self.assertEqual((p10["value"], p1140["value"]), (16.5, 16.5))
        self.assertEqual(p10["otherRecordsWithSameValue"], 1)
        self.assertNotIn("11:40:00", [s["step"] for s in p10["steps"]])
        self.assertEqual([s["step"] for s in p1140["steps"]], ["11:40:00"])

    def test_seconds_and_age_truncation(self):
        spec = {0: {"status": "MISSING"}, 1: {"add": 16.5, "age": 4, "src": "10:00:30"},
                2: {"add": 16.5, "age": 9, "src": "10:00:30"}}
        run = make_run({"2026-09-14": spec})
        cov = e22.coverage_record(run, {"2026-09-14": raw_day("2026-09-14", spec)}, REFS)
        p = cov["contamination"]["points"][0]
        self.assertEqual(p["time"], "10:00:30")
        self.assertEqual([(s["step"], s["ageMinutes"]) for s in p["steps"]], [("10:05:00", 4), ("10:10:00", 9)])
        self.assertEqual(cov["contamination"]["sourceMatching"]["inconsistentWithTrace"], 0)
        self.assertEqual(e22.engine_time("9:05:30"), F(9 * 60 + 5) + F(1, 2))
        self.assertEqual(e22.engine_time("10\uff1a05"), F(605))
        self.assertIsNone(e22.engine_time("1005"))

    def test_stale_only_selection_is_not_level_2(self):
        spec = {0: {"status": "STALE", "add": 16.5, "age": 11, "src": "09:49"}}
        run = make_run({"2026-09-14": spec})
        cov = e22.coverage_record(run, {"2026-09-14": raw_day("2026-09-14", spec)}, REFS)
        lv = cov["contamination"]["levels"]
        self.assertEqual(lv["L1_daysWithContaminatedRecord"], ["2026-09-14"])
        self.assertEqual(lv["L2_daysWithValidEvaluationUsingIt"], [])
        self.assertEqual(lv["L2_daysSelectingItOnlyAsStale"], ["2026-09-14"])

    def test_inconsistent_trace_falls_back_to_inferred_match(self):
        spec = {0: {"add": 16.5}, 1: {"add": 16.5, "age": 5}}
        run = make_run({"2026-09-14": spec})
        # the raw file has the 10:00 record and a newer 10:03 record the trace does not reflect
        blob = raw_day("2026-09-14", spec, extra=[("10:03", 7, 18.0)])
        cov = e22.coverage_record(run, {"2026-09-14": blob}, REFS)
        m = cov["contamination"]["sourceMatching"]
        self.assertEqual(m["inconsistentWithTrace"], 1)
        p = next(p for p in cov["contamination"]["points"] if p["time"] == "10:00")
        self.assertEqual([(s["step"], s["matchMethod"], s.get("inferredCandidates")) for s in p["steps"]],
                         [("10:00:00", "ENGINE AS-OF SOURCE", None), ("10:05:00", "INFERRED SOURCE MATCH", 1)])

    def test_levels(self):
        lv = COV["contamination"]["levels"]
        self.assertEqual(lv["L1_daysWithContaminatedRecord"], ["2026-09-09"])
        self.assertEqual(lv["L2_daysWithValidEvaluationUsingIt"], ["2026-09-09"])
        self.assertEqual(lv["L3_daysDecisionChangedAndIdentityDiffers"]["C"], ["2026-09-09"])
        self.assertEqual(lv["L3_daysDecisionChangedAndIdentityDiffers"]["B"], ["2026-09-09"])

    def test_level_3_needs_a_changed_identity(self):
        # 10:00 opens CALL without ADD; the contaminated -16.5 at 10:05 changes that step's own decision under C
        # (v3 code C: 4 + 1 opens; code 0: 4 does not) but the day's entry stays the 10:00 CALL
        spec = {0: {"c0": 5}, 1: {"c0": 4, "add": -16.5}}
        run = make_run({"2026-09-14": spec})
        cov = e22.coverage_record(run, {"2026-09-14": raw_day("2026-09-14", spec)}, REFS)
        p = cov["contamination"]["points"][0]
        self.assertTrue(p["steps"][0]["arms"]["C"]["openDecisionChanged"])
        self.assertFalse(p["steps"][0]["arms"]["C"]["dayEntryIdentityDiffers"])
        lv = cov["contamination"]["levels"]
        self.assertEqual(lv["L2_daysWithValidEvaluationUsingIt"], ["2026-09-14"])
        self.assertEqual(lv["L3_daysDecisionChangedAndIdentityDiffers"]["C"], [])

    def test_points_are_kept_not_excluded(self):
        self.assertIn("no exclusion", COV["contamination"]["policy"])
        self.assertTrue(any("does not find every" in x for x in COV["contamination"]["limitations"]))


# --- scenario fill, isolation, provenance, create-only ---------------------------------------------------------------

class Fill(unittest.TestCase):
    def test_no_invalid_fill_in_fixture(self):
        self.assertFalse(COV["scenarioFill"]["stop"])
        self.assertEqual(set(COV["scenarioFill"]["cells"]), set(e22.CELLS))

    def test_zero_fill_stops(self):
        run = make_run({"2026-05-05": {2: {"c0": 4, "add": -100, "price": 0.06}}})
        cov = e22.coverage_record(run, {"2026-05-05": raw_day("2026-05-05", {2: {"add": -100}})}, REFS)
        self.assertTrue(cov["scenarioFill"]["stop"])                 # 0.6 x 0.06 - 0.05 <= 0 in the a0.6 cells
        self.assertEqual(cov["scenarioFill"]["cells"][e22.BASE]["selected"]["A"]["invalid"], 0)


class Isolation(unittest.TestCase):
    def test_forbidden_keys_found(self):
        bad = e22.forbidden_keys({"a": [{"netPnl": 1}], "exitTime": 0, "x": {"maxDrawdown": 1, "markPrice": 2,
                                                                                "overshootGross": 3}})
        self.assertEqual(len(bad), 5)

    def test_coverage_record_has_no_outcome_field(self):
        self.assertEqual(e22.forbidden_keys(COV), [])
        text = json.dumps(drv.jsonable(COV))
        for k in ("netPnl", "exitFill", "entryFill", "price"):
            self.assertNotIn(f'"{k}"', text)


class Provenance(unittest.TestCase):
    def test_bindings_hash_mismatch_stops(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "b.json"
            p.write_bytes(b"{}")
            with self.assertRaises(Stop):
                e22.read_bindings(p, "0" * 64)
            self.assertEqual(e22.read_bindings(p, drv.sha256_bytes(b"{}")), {})

    def test_bound_file_hash_checked_before_parse(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "x.json"
            p.write_bytes(b"not json")
            with self.assertRaises(Stop):
                e22.verified_bytes({"path": str(p), "sha256": "0" * 64}, "x")

    def test_raw_overall_and_seal(self):
        with tempfile.TemporaryDirectory() as t:
            (Path(t) / "2026-05-04.json").write_bytes(b"{}")
            ok = drv.sha256_bytes(f"2026-05-04:{drv.sha256_bytes(b'{}')}\n".encode())
            self.assertEqual(list(e22.raw_blobs(t, "2026-05-01", "2026-05-31", ok)), ["2026-05-04"])
            with self.assertRaises(Stop):
                e22.raw_blobs(t, "2026-05-01", "2026-05-31", "0" * 64)
            with self.assertRaises(e22.Invalid):
                e22.raw_blobs(t, "2026-05-01", "2026-11-25", ok)

    def test_real_bindings_need_a_clean_checkout(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "b.json"
            p.write_bytes(b"{}")
            saved = drv.provenance
            try:
                drv.provenance = lambda: {"commit": "x", "clean": False, "autocrlf": ""}
                with contextlib.redirect_stderr(io.StringIO()) as err:
                    code = e22.main(["coverage", "--bindings", str(p), "--bindings-sha256", drv.sha256_bytes(b"{}"),
                                     "--out", str(Path(t) / "c.json")])
            finally:
                drv.provenance = saved
            self.assertEqual(code, 3)
            self.assertIn("clean checkout", err.getvalue())
            self.assertFalse((Path(t) / "c.json").exists())

    def test_code_binding_checked_first(self):
        with self.assertRaisesRegex(Stop, "Python modules"):
            e22.load_bound({"synthetic": True, "code": {"e022-add-threshold.py": "0" * 64}}, "coverage")

    def test_code_binding_covers_every_loaded_module(self):
        import re
        todo, seen = ["e022-add-threshold.py"], set()
        while todo:                               # static closure of the _load(...) calls, independent of the module
            f = todo.pop()
            if f not in seen:
                seen.add(f)
                todo += re.findall(r"_load\(\s*[\"'][^\"']+[\"']\s*,\s*[\"']([^\"']+\.py)[\"']",
                                   (Path(e22.__file__).parent / f).read_text(encoding="utf-8"))
        self.assertEqual(set(e22.code_binding()), seen)
        self.assertIn("m011-v3-diagnosis.py", seen)

    def _e008(self, root, tamper=None):
        """A miniature of E008's frozen records with the real repository configs; FROZEN_DAYS and RAW_FILES are
        scaled down by the caller."""
        import tempfile as _t
        e8, raw = root / "E008", root / "raw"
        raw.mkdir()
        dev, ref = ["2026-05-04", "2026-05-05"], ["2026-09-08"]
        for d in ("2026-04-01", *dev, *ref, "2026-11-24"):
            (raw / f"{d}.json").write_bytes(b"{}")
        names = sorted(x.name for x in raw.iterdir())
        overall = drv.sha256_bytes("".join(f"{n[:-5]}:{drv.sha256_file(raw / n)}\n" for n in names).encode())
        runs, storage = {}, []
        for cell, key in e22.E008_RUN_KEYS.items():
            v3 = root / f"v3-{cell}.json"
            v3.write_bytes(b'{"v3": 1}')
            runs[key] = {"path": str(v3), "sha256": drv.sha256_file(v3)}
            d = e8 / "phase2" / "p3" / f"run-{cell}"
            d.mkdir(parents=True)
            (d / "r.json").write_bytes(b'{"v22": 1}')
            storage.append({"path": f"p3/run-{cell}/r.json", "sha256": drv.sha256_file(d / "r.json")})
        (e8 / "phase2" / "coverage-full.json").write_bytes(b'{"binding": {"trades": []}}')
        storage.append({"path": "coverage-full.json", "sha256": drv.sha256_file(e8 / "phase2" / "coverage-full.json")})
        man = json.dumps({"periods": {"development": dev, "reference": ref}}).encode()
        (e8 / "phase2" / "manifest.json").write_bytes(man)
        (e8 / "phase2" / "manifest.sha256").write_text(drv.sha256_bytes(man) + "\n", encoding="utf-8")
        strat = e22.STRATEGY_DIR / "experiments" / "E008"
        files = {f"E008/{n}": {"sha256": drv.sha256_file(strat / n)} for n in
                 ["odte-spx-credit-spread-v22.json"] + [f"v22-{c}.json" for c in e22.CELLS if c != e22.BASE]}
        if tamper == "storage":
            storage[0]["sha256"] = "0" * 64
        if tamper == "prefix":                      # the first defect: manifest paths written with a phase2/ prefix
            storage = [dict(f, path="phase2/" + f["path"]) for f in storage]
        if tamper == "duplicate":
            storage.append(dict(storage[0]))
        if tamper == "missing":
            storage = [f for f in storage if f["path"] != "coverage-full.json"]
        fmt = "other/1" if tamper == "format" else e22.STORAGE_FORMAT
        (e8 / "storage-phase2.json").write_text(json.dumps({"format": fmt, "files": storage}), encoding="utf-8")
        prov = {"rawData": {"first": "2026-04-01", "last": "2026-11-24", "files": len(names), "overall": overall},
                "runs": runs, "files": files}
        (e8 / "phase3").mkdir()
        (e8 / "phase3" / "provenance.json").write_text(json.dumps(prov), encoding="utf-8")
        jar = root / "x.jar"
        jar.write_bytes(b"jar")
        return e8, raw, jar, len(names)

    def _build(self, tamper=None, prov=None, days=(3, 2, 1), storage_sha=None):
        import tempfile
        saved = (e22.FROZEN_DAYS, e22.RAW_FILES, e22.E008_STORAGE_SHA)
        with tempfile.TemporaryDirectory() as td:
            e8, raw, jar, n = self._e008(Path(td), tamper)
            e22.FROZEN_DAYS = dict(zip(("count", "development", "reference"), days))
            e22.RAW_FILES = n
            e22.E008_STORAGE_SHA = drv.sha256_file(e8 / "storage-phase2.json") if storage_sha is None else storage_sha
            try:
                return e22.build_bindings(e8, drv.sha256_file(e8 / "phase3" / "provenance.json"), raw, jar,
                                          prov=prov or {"clean": True, "autocrlf": "false", "commit": "c" * 40})
            finally:
                e22.FROZEN_DAYS, e22.RAW_FILES, e22.E008_STORAGE_SHA = saved

    def test_build_bindings(self):
        b = self._build()
        self.assertFalse(b["synthetic"])
        self.assertEqual(b["devEnd"], drv.DEV_END)
        self.assertTrue(all(k in b for k in e22.REAL_REQUIRED))
        self.assertEqual((b["validDays"]["count"], b["validDays"]["development"], b["validDays"]["reference"]),
                         (3, 2, 1))
        self.assertEqual(len(b["candConfigs"]), 12)
        self.assertTrue(all(len(v["sha256"]) == 64 for v in b["v3Runs"].values()))

    def test_build_bindings_refuses(self):
        with self.assertRaisesRegex(Stop, "clean"):
            self._build(prov={"clean": False, "autocrlf": "false", "commit": "c" * 40})
        with self.assertRaisesRegex(Stop, "clean"):
            self._build(prov={"clean": True, "autocrlf": "true", "commit": "c" * 40})
        with self.assertRaisesRegex(Stop, "storage record"):
            self._build(tamper="storage")
        with self.assertRaisesRegex(Stop, "no entry for 'p3/"):
            self._build(tamper="prefix")                  # a phase2/ prefix must never be added or tolerated
        with self.assertRaisesRegex(Stop, "duplicate entry"):
            self._build(tamper="duplicate")
        with self.assertRaisesRegex(Stop, "no entry for 'coverage-full.json'"):
            self._build(tamper="missing")
        with self.assertRaisesRegex(Stop, "unexpected format"):
            self._build(tamper="format")
        with self.assertRaisesRegex(Stop, "storage manifest: SHA-256 differs"):
            self._build(storage_sha="0" * 64)
        with self.assertRaisesRegex(Stop, "frozen valid days"):
            self._build(days=(146, 95, 51))

    FIXTURE = (Path(e22.__file__).resolve().parent.parent / "strategies" / "odte-spx-credit-spread" / "experiments"
               / "E022" / "fixtures" / "e008-storage-phase2-entries.json")

    def test_storage_manifest_contract_of_the_real_e008_record(self):
        """The frozen, non-economic projection of E008's real storage-phase2.json: the contract the reader relies on."""
        fx = json.loads(self.FIXTURE.read_text(encoding="utf-8"))
        self.assertEqual(fx["format"], e22.STORAGE_FORMAT)
        self.assertEqual(fx["manifestSha256"], e22.E008_STORAGE_SHA)
        self.assertTrue({"path", "sha256"} <= set(fx["entryKeys"]))
        paths = [e["path"] for e in fx["entries"]]
        self.assertEqual(paths.count("coverage-full.json"), 1)
        nested = sorted(p for p in paths if p.startswith("p3/run-"))
        self.assertEqual([p.split("/")[1] for p in nested], sorted(f"run-{c}" for c in e22.CELLS))
        for e in fx["entries"]:                       # manifest-relative: no prefix, no drive, no escape, full hash
            self.assertFalse(e["path"].startswith(("phase2/", "/")), e["path"])
            self.assertEqual(len(e["sha256"]), 64)
        # the reader resolves every real path against a tree laid out like E008/phase2/ and finds each file
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            entries = {}
            for e in fx["entries"]:
                (root / e["path"]).parent.mkdir(parents=True, exist_ok=True)
                (root / e["path"]).write_bytes(e["path"].encode())
                entries[e["path"]] = drv.sha256_file(root / e["path"])
            for e in fx["entries"]:
                self.assertEqual(e22.resolve_stored(entries, root, e["path"], "x"), (root / e["path"]).resolve())

    def test_real_e008_storage_manifest_if_present(self):
        real = Path("C:/Workspaces/sharedData/ODTE-SPX/backtest-results/E008/storage-phase2.json")
        if not real.exists():
            self.skipTest("E008 storage-phase2.json is not on this machine (reported as skipped, not passed)")
        fx = json.loads(self.FIXTURE.read_text(encoding="utf-8"))
        got = e22.load_storage_manifest(real, e22.E008_STORAGE_SHA)
        self.assertEqual(len(got), fx["entryCount"])
        for e in fx["entries"]:
            self.assertEqual(got[e["path"]], e["sha256"])

    def test_resolve_stored(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t) / "phase2"
            (root / "p3").mkdir(parents=True)
            (root / "p3" / "r.json").write_bytes(b"x")
            (Path(t) / "outside.json").write_bytes(b"x")
            h = drv.sha256_bytes(b"x")
            ok = {"p3/r.json": h}
            self.assertEqual(e22.resolve_stored(ok, root, "p3/r.json", "w"), (root / "p3" / "r.json").resolve())
            bad = (("phase2/p3/r.json", {"phase2/p3/r.json": h}),     # wrongly prefixed: no such file
                   ("p3/r.json", {}),                                  # no manifest entry
                   ("p3/gone.json", {"p3/gone.json": h}),              # entry without a file
                   ("p3/r.json", {"p3/r.json": "0" * 64}),             # SHA-256 mismatch
                   ("../outside.json", {"../outside.json": h}),        # escapes the storage root
                   ("/p3/r.json", {"/p3/r.json": h}), ("p3\\r.json", {"p3\\r.json": h}),
                   ("C:/x.json", {"C:/x.json": h}), ("p3//r.json", {"p3//r.json": h}))
            for rel, ents in bad:
                with self.assertRaises(Stop, msg=rel):
                    e22.resolve_stored(ents, root, rel, "w")
            # no search: the same file name elsewhere under the root is never accepted for another path
            (root / "other").mkdir()
            (root / "other" / "r.json").write_bytes(b"x")
            with self.assertRaises(Stop):
                e22.resolve_stored({"r.json": h}, root, "r.json", "w")

    def test_storage_manifest_loader(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "m.json"
            good = json.dumps({"format": e22.STORAGE_FORMAT, "files": [{"path": "a", "sha256": "1" * 64}]}).encode()
            p.write_bytes(good)
            self.assertEqual(e22.load_storage_manifest(p, drv.sha256_bytes(good)), {"a": "1" * 64})
            for bad in ({"format": e22.STORAGE_FORMAT, "files": [{"path": "a", "sha256": "1" * 64}] * 2},
                        {"format": e22.STORAGE_FORMAT, "files": [{"path": "a", "sha256": "short"}]},
                        {"format": "x", "files": []}):
                b = json.dumps(bad).encode()
                p.write_bytes(b)
                with self.assertRaises(Stop):
                    e22.load_storage_manifest(p, drv.sha256_bytes(b))

    def test_real_bindings_need_every_frozen_input(self):
        with self.assertRaisesRegex(e22.Invalid, "lack"):
            e22.load_bound({"code": e22.code_binding()}, "coverage")

    def test_valid_day_list(self):
        days = sorted(DAYS)
        per = e22.periods_of(days)
        spec = {"count": len(days), "development": 4, "reference": len(days) - 4, "first": days[0], "last": days[-1],
                "sha256": drv.sha256_bytes("\n".join(days).encode())}
        e22.check_valid_days(days, per, spec)
        for k, v in (("count", 146), ("development", 95), ("sha256", "0" * 64), ("last", "2026-11-24")):
            with self.assertRaises(Stop):
                e22.check_valid_days(days, per, dict(spec, **{k: v}))

    def test_e008_records_are_projected(self):
        prov = json.dumps({"rawData": {"overall": "abc", "files": {"x": 1}}, "economics": {"netPnl": 5}}).encode()
        self.assertEqual(e22.e008_raw_overall(prov), "abc")
        with self.assertRaises(Stop):
            e22.e008_binding_verdicts(json.dumps({"binding": {"trades": [{"date": "d"}]}}).encode())

    def test_base_run_strategy_must_equal_reference(self):
        run = copy.deepcopy(RUN)
        run["strategy"]["settings"]["width"] = 15
        with self.assertRaises(Stop):
            e22.coverage_record(run, BLOBS, REFS)


class CommitIdentity(unittest.TestCase):
    """Design 22.12: the engine writes a short commit; the bound identity is the full one."""
    FULL = "3ffa7ccbc4de50eb62fbc079ae4835210a556f73"
    FIXTURE = (Path(e22.__file__).resolve().parent.parent / "strategies" / "odte-spx-credit-spread" / "experiments"
               / "E022" / "fixtures" / "engine-manifest-commit-r2.json")

    @classmethod
    def resolver(cls, short):
        return cls.FULL if cls.FULL.startswith(short) else None

    def problems(self, manifest_commit, bound="FULL", resolver=True):
        return e22.commit_identity_problems(manifest_commit, self.FULL if bound == "FULL" else bound,
                                            self.resolver if resolver else None)

    def test_accepted_forms(self):
        for n in (7, 8, 12, 39, 40):
            self.assertEqual(self.problems(self.FULL[:n]), [], n)

    def test_rejected_forms(self):
        f = self.FULL
        cases = {"wrong 7": "1234567", "6 match, 7th differs": f[:6] + ("a" if f[6] != "a" else "b"),
                 "6 characters": f[:6], "empty": "", "null": None, "non-hex": f[:6] + "g", "upper case": f[:7].upper(),
                 "longer than 40": f + "0", "middle substring": f[3:12], "spaces": " " + f[:7],
                 "a non-string": 3855276}
        for what, c in cases.items():
            self.assertNotEqual(self.problems(c), [], what)
            self.assertNotEqual(self.problems(c, resolver=False), [], what)

    def test_missing_field_is_a_problem(self):
        run = copy.deepcopy(RUN)
        del run["manifest"]["engineCommit"]
        self.assertTrue(any("missing" in x for x in e22.verify_run(run, V3, RUN, self.FULL)))

    def test_bound_commit_must_be_a_full_sha(self):
        for bad in (self.FULL[:7], self.FULL.upper(), None, "", self.FULL + "0", self.FULL[:39] + "g"):
            for r in (True, False):                    # with and without the resolver: the bound value is checked itself
                self.assertNotEqual(self.problems(self.FULL[:7], bound=bad, resolver=r), [], repr(bad))

    def test_short_commit_must_resolve_uniquely_to_the_bound_commit(self):
        self.assertNotEqual(e22.commit_identity_problems(self.FULL[:7], self.FULL, lambda s: None), [])          # ambiguous
        other = "3ffa7cc" + "0" * 33
        self.assertNotEqual(e22.commit_identity_problems(self.FULL[:7], self.FULL, lambda s: other), [])          # elsewhere
        self.assertEqual(e22.commit_identity_problems(self.FULL[:7], self.FULL, lambda s: self.FULL), [])

    def test_dirty_engine_is_a_problem(self):
        run = copy.deepcopy(RUN)
        run["manifest"]["engineDirty"] = True
        self.assertTrue(any("dirty" in x for x in e22.verify_run(run, V3, RUN, self.FULL, resolver=self.resolver)))
        self.assertFalse(any("dirty" in x for x in
                             e22.verify_run(run, V3, RUN, self.FULL, require_clean=False, resolver=self.resolver)))

    def test_execution_identity(self):
        with tempfile.TemporaryDirectory() as t:
            jar = Path(t) / "x.jar"
            jar.write_bytes(b"jar")
            ok = {"implementationCommit": self.FULL, "jar": {"path": str(jar), "sha256": drv.sha256_bytes(b"jar")}}
            prov = {"commit": self.FULL, "clean": True, "autocrlf": "false"}
            self.assertEqual(e22.execution_identity_problems(ok, prov), [])
            self.assertTrue(any("HEAD" in x for x in e22.execution_identity_problems(ok, dict(prov, commit="0" * 40))))
            self.assertTrue(any("HEAD" in x for x in e22.execution_identity_problems(ok, dict(prov, commit=self.FULL[:7]))))
            self.assertTrue(any("JAR" in x for x in e22.execution_identity_problems(
                dict(ok, jar=dict(ok["jar"], sha256="0" * 64)), prov)))
            self.assertTrue(any("JAR" in x for x in e22.execution_identity_problems(
                dict(ok, jar={"path": str(Path(t) / "gone.jar"), "sha256": "0" * 64}), prov)))
            self.assertTrue(any("40-character" in x for x in e22.execution_identity_problems(
                dict(ok, implementationCommit=self.FULL[:7]), prov)))
            self.assertTrue(any("clean" in x for x in e22.execution_identity_problems(ok, dict(prov, clean=False))))
            self.assertTrue(any("clean" in x for x in e22.execution_identity_problems(ok, dict(prov, autocrlf="true"))))

    def test_real_engine_output_format(self):
        """The 16 real run manifests of the phase2-r2 attempt (non-economic projection) against the full commit
        that was bound independently of those runs."""
        fx = json.loads(self.FIXTURE.read_text(encoding="utf-8"))
        self.assertEqual(fx["engineCommitLengths"], [7])
        self.assertEqual(len(fx["runs"]), 16)
        for r in fx["runs"]:
            self.assertEqual(e22.commit_identity_problems(r["engineCommit"], fx["boundFullCommit"]), [], r["run"])
            self.assertFalse(r["engineDirty"])
            flipped = fx["boundFullCommit"][:-1] + ("0" if fx["boundFullCommit"][-1] != "0" else "1")
            self.assertEqual(e22.commit_identity_problems(r["engineCommit"], flipped), [])      # same 7-char prefix
            other = ("0" if fx["boundFullCommit"][0] != "0" else "1") + fx["boundFullCommit"][1:]
            self.assertNotEqual(e22.commit_identity_problems(r["engineCommit"], other), [])

    def test_git_resolver_in_a_temporary_repository(self):
        """Executed everywhere (never skipped): a one-commit repository made by the test itself."""
        import subprocess
        with tempfile.TemporaryDirectory() as t:
            def git(*a):
                return subprocess.run(["git", "-C", t, "-c", "user.name=t", "-c", "user.email=t@example.invalid",
                                       "-c", "commit.gpgsign=false", *a], capture_output=True, text=True, check=True).stdout.strip()
            git("init", "-q")
            (Path(t) / "f").write_text("x", encoding="utf-8")
            git("add", "f")
            git("commit", "-q", "-m", "one")
            full = git("rev-parse", "HEAD")
            resolve = e22.git_resolver(t)
            self.assertEqual(resolve(full[:7]), full)
            self.assertEqual(resolve(full), full)
            self.assertIsNone(resolve("0000000"))
            self.assertIsNone(resolve("zzzzzzz"))
            self.assertIsNone(resolve(""))

    def test_git_resolver_on_the_repository(self):
        if not (e22.REPO / ".git").exists():
            self.skipTest("not a git checkout (reported as skipped, not passed)")
        fx = json.loads(self.FIXTURE.read_text(encoding="utf-8"))
        resolve = e22.git_resolver()
        if resolve(fx["boundFullCommit"]) != fx["boundFullCommit"]:
            self.skipTest("the r2 implementation commit is not in this repository")
        self.assertEqual(resolve(fx["engineCommits"][0]), fx["boundFullCommit"])
        self.assertIsNone(resolve("0000000"))
        self.assertIsNone(resolve("not-a-commit"))


class ArtifactAudit(unittest.TestCase):
    """scripts/e022-artifact-audit.py (design 22.12): a run in the real engine's schema passes; each doctored field is
    reported."""
    FULL = CommitIdentity.FULL

    @staticmethod
    def _audit():
        spec = importlib.util.spec_from_file_location("e022_audit_t", Path(e22.__file__).parent / "e022-artifact-audit.py")
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        return m

    def _run(self):
        h = "a" * 64
        cfg = {"version": 23, "settings": {"trace": False, "priceScenario": {"entryMultiplier": 0.6, "markMultiplier": 1.0}}}
        run = {"runId": "r", "status": "COMPLETED", "mode": "BACKTEST", "ruleStats": {}, "startDate": "2026-04-01",
               "endDate": "2026-11-24", "dataDates": ["2026-04-01", "2026-04-02"],
               "strategy": copy.deepcopy(cfg),
               "manifest": {"engineVersion": "v", "engineCommit": "3ffa7cc", "engineDirty": False, "dataHash": h,
                            "strategyHash": h, "strategyClass": "c", "dataset": "d"},
               "details": {"trades": [{f: 1 for f in e22.TRADE_FIELDS}], "dataErrors": []}}
        return run, cfg

    def test_valid_and_doctored(self):
        au = self._audit()
        run, cfg = self._run()
        self.assertEqual(au.audit_run("x", run, cfg, "a0.6-b1.0", self.FULL, False), [])
        edits = {"status": lambda r: r.update(status="FAILED"),
                 "engineCommit": lambda r: r["manifest"].update(engineCommit="1234567"),
                 "engineCommit short": lambda r: r["manifest"].update(engineCommit="3ffa7"),
                 "engineDirty": lambda r: r["manifest"].update(engineDirty=True),
                 "version": lambda r: r["strategy"].update(version=3),
                 "priceScenario": lambda r: r["strategy"]["settings"]["priceScenario"].update(entryMultiplier=1.0),
                 "trace": lambda r: r["details"].update(trace=[]),
                 "dates": lambda r: r.update(dataDates=["2026-04-02", "2026-04-01"]),
                 "range": lambda r: r.update(endDate="2026-12-31"),
                 "trade field": lambda r: r["details"]["trades"][0].pop("netPnl"),
                 "hash": lambda r: r["manifest"].update(dataHash="A" * 64)}
        for what, edit in edits.items():
            r, c = self._run()
            edit(r)
            self.assertNotEqual(au.audit_run("x", r, c, "a0.6-b1.0", self.FULL, False), [], what)


class CoverageCompare(unittest.TestCase):
    @staticmethod
    def _mod():
        spec = importlib.util.spec_from_file_location("e022_cmp_t", Path(e22.__file__).parent / "e022-coverage-compare.py")
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        return m

    def test_only_registered_provenance_may_differ(self):
        m = self._mod()
        a = {"entries": {"C": {"2026-05-04": ["11:00", "PUT", 4700, 4690]}}, "reach": {"decision": "x"},
             "provenance": {"commit": "1"}, "code": {"f": "1"}, "bindingsSha256": "1"}
        b = copy.deepcopy(a)
        b.update(provenance={"commit": "2"}, code={"f": "2"}, bindingsSha256="2")
        r = m.compare(a, b)
        self.assertTrue(r["identical"])
        self.assertEqual(sorted(r["sections"]), ["entries", "reach"])
        for edit in (lambda x: x["entries"]["C"].update({"2026-05-04": ["11:05", "PUT", 4700, 4690]}),
                     lambda x: x["entries"]["C"]["2026-05-04"].__setitem__(1, "CALL"),
                     lambda x: x["entries"]["C"].update({"2026-05-05": None}),
                     lambda x: x["reach"].update(decision="y"),
                     lambda x: x.update(extra=1),
                     lambda x: x.pop("reach"),
                     lambda x: x["entries"]["C"]["2026-05-04"].__setitem__(2, 4700.0)):
            c = copy.deepcopy(a)
            edit(c)
            self.assertFalse(m.compare(a, c)["identical"])


class CreateOnly(unittest.TestCase):
    def test_configs_refuse_existing_output(self):
        with tempfile.TemporaryDirectory() as t:
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(e22.main(["configs", "--out-dir", t]), 0)
                self.assertEqual(len(list(Path(t).glob("v2*.json"))), 12)
                self.assertEqual(e22.main(["configs", "--out-dir", t]), 2)

    def test_write_json_refuses_existing(self):
        with tempfile.TemporaryDirectory() as t:
            drv.write_json(Path(t) / "a.json", {"x": 1})
            with self.assertRaises(FileExistsError):
                drv.write_json(Path(t) / "a.json", {"x": 2})


# --- parity ---------------------------------------------------------------------------------------------------------

class Parity(unittest.TestCase):
    def test_p7_generated_configs_pass(self):
        for arm in "CDE":
            for cell, ref in REFS.items():
                self.assertEqual(e22.p7_config(ref, e22.candidate_config(ref, arm), arm), [], (arm, cell))

    def test_p7_rejects_any_other_difference(self):
        ref = REFS[e22.BASE]
        good = e22.candidate_config(ref, "C")
        muts = [lambda c: c["settings"]["points"].__setitem__("call-add-weak", 2),
                lambda c: c.__setitem__("id", "other"),
                lambda c: c.__setitem__("version", 24),
                lambda c: c["rules"][[r["name"] for r in c["rules"]].index("put-add-strong")]["params"]
                .__setitem__("value", 151),
                lambda c: c["rules"][[r["name"] for r in c["rules"]].index("put-add-strong")]["params"]
                .__setitem__("value", 150.0),
                lambda c: c["rules"][[r["name"] for r in c["rules"]].index("call-add-weak")]["params"]
                .__setitem__("operator", "<="),
                lambda c: c.__setitem__("description", "v23"),
                lambda c: c["settings"].__setitem__("extra", 1),
                lambda c: c["rules"].reverse(),
                lambda c: c["settings"].__setitem__("scoreThreshold", 4)]
        for i, m in enumerate(muts):
            c = copy.deepcopy(good)
            m(c)
            self.assertNotEqual(e22.p7_config(ref, c, "C"), [], i)

    def test_candidate_config_refuses_non_v3_reference(self):
        ref = copy.deepcopy(V3)
        ref["rules"][[r["name"] for r in ref["rules"]].index("call-add-weak")]["params"]["value"] = -10
        with self.assertRaises(e22.Invalid):
            e22.candidate_config(ref, "C")

    def test_p4_and_p5_pass_for_a_true_candidate_trace(self):
        for arm, t in e22.THRESHOLDS.items():
            c = cand_run(RUN, t)
            self.assertEqual(e22.p4_rule_results(c, sorted(DAYS), t)["mismatches"], 0)
            self.assertEqual(e22.p5_trace(RUN, c, sorted(DAYS))["mismatches"], 0)

    def test_p5_ignores_position_fields_but_not_market_facts(self):
        c = cand_run(RUN, 150)
        r = c["details"]["trace"][5]
        r["decision"], r["side"], r["markPrice"], r["warnings"] = "HOLD", "CALL", 1.23, ["w"]
        self.assertEqual(e22.p5_trace(RUN, c, sorted(DAYS))["mismatches"], 0)
        for mutate in (lambda x: x["facts"].__setitem__("spx", 5001.0),
                       lambda x: x["ruleResults"].__setitem__("call-below-vwap", "TRUE"),
                       lambda x: x["candidates"]["put"].__setitem__("price", 2.0),
                       lambda x: x["quality"]["spx"].__setitem__("ageMinutes", 3),
                       lambda x: x.__setitem__("callScore", x["callScore"] + 1)):
            c2 = cand_run(RUN, 150)
            mutate(c2["details"]["trace"][7])
            self.assertEqual(e22.p5_trace(RUN, c2, sorted(DAYS))["mismatches"], 1)

    def test_p5_rejects_an_added_add_point(self):
        c = cand_run(RUN, 150)
        r = next(x for x in c["details"]["trace"] if x["ruleResults"][e22.CALL_RULE] == "FALSE")
        r["ruleResults"][e22.CALL_RULE] = "TRUE"
        r["callScore"] += 1
        self.assertGreater(e22.p5_trace(RUN, c, sorted(DAYS))["mismatches"], 0)

    def test_p4_detects_wrong_threshold(self):
        self.assertGreater(e22.p4_rule_results(cand_run(RUN, 300), sorted(DAYS), 150)["mismatches"], 0)

    def test_engine_entries_and_cell_consistency(self):
        ents = e22.engine_entries(RUN, sorted(DAYS))
        self.assertEqual({d: e for d, e in ents.items()}, {d: ent("A", d) for d in DAYS})

    def test_verify_run(self):
        pinned = RUN
        self.assertEqual(e22.verify_run(self._with_trades(RUN), V3, pinned, CommitIdentity.FULL), [])
        bad = self._with_trades(RUN)
        bad["manifest"]["engineDirty"] = True
        self.assertTrue(any("dirty" in p for p in e22.verify_run(bad, V3, pinned)))
        self.assertEqual(e22.verify_run(bad, V3, pinned, require_clean=False), [])     # synthetic bindings only
        self.assertTrue(any("bound commit" in p for p in e22.verify_run(self._with_trades(RUN), V3, pinned, "xyz")))
        self.assertTrue(any("engineCommit" in p for p in e22.verify_run(self._with_trades(RUN), V3, pinned, "0" * 40)))
        other = copy.deepcopy(V3)
        other["version"] = 99
        self.assertTrue(any("strategy" in p for p in e22.verify_run(self._with_trades(RUN), other, pinned)))
        two = self._with_trades(RUN)
        two["details"]["trades"].append(dict(two["details"]["trades"][0]))
        self.assertTrue(any("more than one" in p for p in e22.verify_run(two, V3, pinned)))
        nan = self._with_trades(RUN)
        nan["details"]["trades"][0]["netPnl"] = float("nan")
        self.assertTrue(any("non-finite" in p for p in e22.verify_run(nan, V3, pinned)))
        dh = self._with_trades(RUN)
        dh["manifest"]["dataHash"] = "other"
        self.assertTrue(any("dataHash" in p for p in e22.verify_run(dh, V3, pinned)))

    @staticmethod
    def _with_trades(run):
        r = copy.deepcopy(run)
        for t in r["details"]["trades"]:
            t.update({"netPnl": 10.0, "exitReason": "TAKE_PROFIT", "exitFill": 0.2, "entryFill": 0.9,
                      "holdMinutes": 30})
        return r


# --- scoring ----------------------------------------------------------------------------------------------------------

def trade(d, net, ident=("10:00:00", "CALL", 5100, 5110), stop=False, entry=1.0, exit_=None):
    return {"date": d, "entryTime": ident[0], "side": ident[1], "shortStrike": ident[2], "longStrike": ident[3],
            "netPnl": net, "exitReason": "STOP_LOSS" if stop else "TAKE_PROFIT", "entryFill": entry,
            "exitFill": exit_ if exit_ is not None else (2.5 if stop else 0.2), "holdMinutes": 20}


DEV = [f"2026-05-{k:02d}" for k in range(1, 13)]
REF = [f"2026-09-{k:02d}" for k in range(1, 13)]
PER = {"development": DEV, "reference": REF}
SETTINGS = {c: REFS[c]["settings"] for c in e22.CELLS}


def arm(nets, stops=()):
    return [trade(d, n, stop=d in stops) for d, n in zip(DEV + REF, nets) if n is not None]


class Criteria(unittest.TestCase):
    def cells(self, trades):
        return {c: trades for c in e22.CELLS}

    def base(self):
        return [-50] * 4 + [20] * 8 + [-50] * 4 + [20] * 8

    def test_all_pass(self):
        a = arm(self.base())
        x = arm([-40] * 4 + [20] * 8 + [-40] * 4 + [20] * 8)
        r, v, _ = e22.criteria(self.cells(a), self.cells(x), PER, SETTINGS)
        self.assertTrue(all(r.values()), r)
        self.assertEqual(e22.classify(True, r), ("ADVANTAGE", []))

    def test_r3_needs_both_periods(self):
        a = arm(self.base())
        x = arm([-40] * 4 + [20] * 8 + [-50] * 4 + [19] + [20] * 7)        # development better, reference worse
        r, v, _ = e22.criteria(self.cells(a), self.cells(x), PER, SETTINGS)
        self.assertTrue(r["R2"])
        self.assertFalse(r["R3"])

    def test_r5_tolerance(self):
        a = arm([10, -20] + [5] * 22)
        dd_a = 20
        for extra, ok in ((F(1, 10 ** 6), True), (F(2, 10 ** 6), False)):
            x = arm([10, float(-20 - extra)] + [5] * 22)
            x[1]["netPnl"] = -20 - extra                         # an exact fraction, no float rounding
            r, v, _ = e22.criteria(self.cells(a), self.cells(x), PER, SETTINGS)
            self.assertEqual(v["drawdown"]["development"]["X"] - v["drawdown"]["development"]["A"], extra)
            self.assertEqual(r["R5"], ok, extra)
            self.assertEqual(v["drawdown"]["development"]["A"], dd_a)

    def test_r7a_five_percent_boundary(self):
        # A: one stop with overshoot (2.5 - 0.05 - 2 x 1.0) x 100 = 45; X at exactly 1.05 x 45 = 47.25 passes
        a = arm(self.base(), stops={DEV[0]})
        for exit_, ok in ((2.5225, True), (2.52251, False)):
            x = arm(self.base(), stops={DEV[0]})
            x[0]["exitFill"] = exit_
            r, v, _ = e22.criteria(self.cells(a), self.cells(x), PER, SETTINGS)
            self.assertEqual(v["overshoot"]["A"], 45)
            self.assertEqual(r["R7a"], ok, (exit_, v["overshoot"]))

    def test_r7a_zero_overshoot(self):
        a = arm(self.base())
        x = arm(self.base(), stops={DEV[0]})
        r, v, _ = e22.criteria(self.cells(a), self.cells(x), PER, SETTINGS)
        self.assertEqual(v["overshoot"]["A"], 0)
        self.assertFalse(r["R7a"])

    def test_r7b_signed_w10(self):
        # W10_A = 8 x -50 + 2 x 20 = -360; allowance 5 % of 360 = 18 -> X >= -378
        a = arm(self.base())
        for worst, ok in ((-68, True), (F(-6800001, 100000), False)):
            x = arm(self.base())
            x[0]["netPnl"] = worst                               # W10_X = -360 - 50 + worst
            r, v, _ = e22.criteria(self.cells(a), self.cells(x), PER, SETTINGS)
            self.assertEqual(v["W10"]["A"], -360)
            self.assertEqual(r["R7b"], ok, v["W10"])

    def test_r7b_positive_w10(self):
        a = arm([10] * 24)          # W10 = +100: X must stay >= 95
        x_ok = arm([9.5] * 10 + [10] * 14)
        x_bad = arm([9.49] * 10 + [10] * 14)
        self.assertTrue(e22.criteria(self.cells(a), self.cells(x_ok), PER, SETTINGS)[0]["R7b"])
        self.assertFalse(e22.criteria(self.cells(a), self.cells(x_bad), PER, SETTINGS)[0]["R7b"])

    def test_r8a_single_day_and_ties(self):
        a = arm(self.base())
        one = self.base()
        one[0] = 0                                                    # one day carries the whole gain
        r, v, d_t = e22.criteria(self.cells(a), self.cells(arm(one)), PER, SETTINGS)
        self.assertEqual(v["maxD"], v["sumD"]["combined"])
        self.assertFalse(r["R8a"])
        two = self.base()
        two[0] = two[12] = -25                                        # two equal best days
        r, v, d_t = e22.criteria(self.cells(a), self.cells(arm(two)), PER, SETTINGS)
        self.assertTrue(r["R8a"])
        lo = e22.leave_out(d_t, DEV + REF, a)
        self.assertEqual(lo["top3"]["dates"][:2], [DEV[0], REF[0]])    # ties: date ascending

    def test_r6_band(self):
        a = arm([5] * 20 + [None] * 4)                                # 20 trades: 16 <= N_X <= 24
        for n, ok in ((16, True), (15, False), (24, True)):
            x = arm([5] * n + [None] * (24 - n))
            self.assertEqual(e22.criteria(self.cells(a), self.cells(x), PER, SETTINGS)[0]["R6"], ok, n)

    def test_r4_needs_base_cell(self):
        a = arm(self.base())
        better = arm([-40] * 4 + [20] * 8 + [-40] * 4 + [20] * 8)
        xs = {c: better for c in e22.CELLS}
        xs[e22.BASE] = a
        r, v, _ = e22.criteria(self.cells(a), xs, PER, SETTINGS)
        self.assertFalse(r["R4"])

    def test_missing_or_non_finite_metric_stops(self):
        a = arm(self.base())
        x = arm(self.base())
        x[3]["netPnl"] = float("nan")
        with self.assertRaises(Stop):
            e22.criteria(self.cells(a), self.cells(x), PER, SETTINGS)
        with self.assertRaises(Stop):
            e22.criteria(self.cells(a), self.cells(arm([5] * 9 + [None] * 15)), PER, SETTINGS)

    def test_classification_priority(self):
        allp = dict.fromkeys(("R2", "R3", "R4", "R5", "R6", "R7a", "R7b", "R8a"), True)
        self.assertEqual(e22.classify(False, allp)[0], "INVALID")
        self.assertEqual(e22.classify(True, dict(allp, R2=False, R5=False))[0], "NO ADVANTAGE")
        self.assertEqual(e22.classify(True, allp)[0], "ADVANTAGE")
        self.assertEqual(e22.classify(True, dict(allp, R8a=False)), ("MIXED", ["R8a"]))


class Score(unittest.TestCase):
    """score_record on the fixture's coverage: P8 decomposition, R1 identity checks, contamination share."""

    def trades(self, nets):
        out = {}
        for a in e22.ARMS:
            out[a] = {}
            for c in e22.CELLS:
                out[a][c] = [trade(d, nets(d, tuple(e)), tuple(e)) for d, e in COV["entries"][a].items() if e]
        return out

    @staticmethod
    def nets(d, e):
        lost = {"2026-05-05": -100, "2026-05-06": -80, "2026-09-09": -60}
        return lost.get(d, 30) if e[0] == "10:00:00" or d in lost else 25

    def test_decomposition_and_label(self):
        rec = e22.score_record(COV, {"status": "PASS"}, self.trades(self.nets), SETTINGS)
        self.assertTrue(rec["R1"]["pass"])
        p8 = rec["P8"][f"C:{e22.BASE}"]
        self.assertEqual(p8["filterEffect"] + p8["reselectionEffect"], p8["totalDifference"])
        lost = [d for d, v in COV["lostAtEntryStep"]["C"].items() if v]
        self.assertEqual(p8["filterEffect"], -sum(F(self.nets(d, ent("A", d))) for d in lost))
        self.assertIn(rec["label"], ("ADVANTAGE", "MIXED", "NO ADVANTAGE"))
        self.assertTrue(rec["insufficientReach"])
        self.assertNotIn("label", rec["arms"]["D"])
        c = rec["arms"]["C"]["contamination"]
        self.assertEqual(c["days"]["L3"], ["2026-09-09"])
        self.assertEqual(c["signedSumD"]["L3"], 60)

    def test_caveat_rule(self):
        def nets(d, e):              # the only improvement is the contaminated day's avoided loss
            return -60 if d == "2026-09-09" else 0
        rec = e22.score_record(COV, {"status": "PASS"}, self.trades(nets), SETTINGS)
        c = rec["arms"]["C"]["contamination"]
        self.assertEqual(rec["arms"]["C"]["values"]["sumD"]["combined"], 60)
        self.assertTrue(c["mitigationCaveat"])
        self.assertEqual(rec["caveat"], "POTENTIAL DATA-CONTAMINATION MITIGATION EFFECT")

        def minor(d, e):             # contaminated day is a minority of the improvement (60 of 260): no caveat
            return -60 if d == "2026-09-09" else -200 if d == "2026-05-05" else 0
        rec = e22.score_record(COV, {"status": "PASS"}, self.trades(minor), SETTINGS)
        c = rec["arms"]["C"]["contamination"]
        self.assertEqual(rec["arms"]["C"]["values"]["sumD"]["combined"], 260)
        self.assertEqual(c["signedSumD"]["L3"], 60)
        self.assertFalse(c["mitigationCaveat"])
        self.assertNotIn("caveat", rec)

        def worse(d, e):             # no improvement: signed sums only, no share
            return 50 if d == "2026-09-09" else -10 if e[0] != "10:00:00" else 0
        rec = e22.score_record(COV, {"status": "PASS"}, self.trades(worse), SETTINGS)
        c = rec["arms"]["C"]["contamination"]
        self.assertLessEqual(rec["arms"]["C"]["values"]["sumD"]["combined"], 0)
        self.assertIsNone(c["shareOfImprovementL3"])
        self.assertFalse(c["mitigationCaveat"])
        self.assertNotIn("caveat", rec)

    def test_parity_failure_is_invalid(self):
        rec = e22.score_record(COV, {"status": "STOP"}, self.trades(self.nets), SETTINGS)
        self.assertEqual(rec["label"], "INVALID")

    def test_trades_must_match_coverage_entries(self):
        t = self.trades(self.nets)
        t["C"]["a0.6-b0.6"] = t["A"]["a0.6-b0.6"]
        self.assertEqual(e22.score_record(COV, {"status": "PASS"}, t, SETTINGS)["label"], "INVALID")


if __name__ == "__main__":
    unittest.main()
