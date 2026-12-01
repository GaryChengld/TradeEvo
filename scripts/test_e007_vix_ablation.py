import contextlib
import copy
import importlib.util
import io
import json
import tempfile
import unittest
from datetime import date, timedelta
from fractions import Fraction
from pathlib import Path

SCRIPT = Path(__file__).parent / "e007-vix-ablation.py"
CELLS = [0.6, 0.8, 1.2]
VERSIONS = {"control": 3, "vix": 9}

# version 3's score rules and weights (rule bodies are irrelevant to the script)
RULES = [("call-below-vwap", "SCORE_CALL", 2), ("call-up-exhaustion", "SCORE_CALL", 2),
         ("call-vix-rising", "SCORE_CALL", 1), ("call-add-weak", "SCORE_CALL", 1),
         ("call-short-above-wall", "SCORE_CALL", 2),
         ("put-above-vwap", "SCORE_PUT", 2), ("put-down-exhaustion", "SCORE_PUT", 2),
         ("put-vix-falling", "SCORE_PUT", 1), ("put-add-strong", "SCORE_PUT", 1),
         ("put-short-below-wall", "SCORE_PUT", 2),
         ("positive-gamma", "SCORE_BOTH", 1)]
POINTS = {name: p for name, _, p in RULES}
ZEROED = ("call-vix-rising", "put-vix-falling")

# rule sets giving typical scores
CALL5_VIX = ("call-below-vwap", "call-up-exhaustion", "call-vix-rising")  # call 5 with its own VIX point
CALL5 = ("call-below-vwap", "call-up-exhaustion", "call-add-weak")  # call 5 without a VIX point
PUT5_VIX = ("put-above-vwap", "put-down-exhaustion", "put-vix-falling")  # put 5 with its own VIX point
PUT5 = ("put-above-vwap", "put-down-exhaustion", "put-add-strong")  # put 5 without a VIX point
CALL5_PUT_VIX = CALL5 + ("put-vix-falling",)  # call 5, put 1: only the losing side's VIX rule TRUE
CALL6_VIX = CALL5 + ("call-vix-rising",)  # call 6 with the call VIX point


def load_module():
    spec = importlib.util.spec_from_file_location("e007_vix_ablation", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def strategy(label="control", scenario=None):
    points = dict(POINTS)
    if label == "vix":
        points.update({n: 0 for n in ZEROED})
    settings = {"entryStart": "10:00", "entryEnd": "15:00", "stepMinutes": 5, "maxEntriesPerDay": 1,
                "scoreThreshold": 5, "slippage": 0.05, "trace": scenario is None, "points": points}
    if scenario is not None:
        settings["priceScenario"] = {"entryMultiplier": scenario, "markMultiplier": scenario}
    return {"id": "odte-spx-credit-spread", "version": VERSIONS[label], "settings": settings,
            "rules": [{"name": n, "rule": "In", "params": {"field": n, "values": [True]}, "action": a}
                      for n, a, _ in RULES]}


def row(day, time, true=(), decision="NO_TRADE", reason=None, walls="VALID", vix="VALID", call_price=0.8,
        put_price=0.8, candidates=True):
    true = set(true)
    results = {n: ("TRUE" if n in true else "FALSE") for n, _, _ in RULES}
    call = sum(POINTS[n] for n, a, _ in RULES if n in true and a != "SCORE_PUT")
    put = sum(POINTS[n] for n, a, _ in RULES if n in true and a != "SCORE_CALL")
    cands = {"call": {"direction": "BEAR_CALL", "shortStrike": 6900.0, "longStrike": 6910.0, "shortDelta": 0.1,
                      "price": call_price},
             "put": {"direction": "BULL_PUT", "shortStrike": 6700.0, "longStrike": 6690.0, "shortDelta": -0.1,
                     "price": put_price}} if candidates else {}
    return {"date": day, "time": time, "decision": decision, "callScore": call, "putScore": put,
            "ruleResults": results, "reason": reason,
            "quality": {"spx": {"status": "VALID"}, "vix": {"status": vix}, "add": {"status": "VALID"},
                        "walls": {"status": walls}},
            "candidates": cands}


def trade(day, time, side, entry_row=None, d60=0.8, otm=True, init=0.7, d30=0.7, d120=0.8, em=100.0, pnl=10.0):
    """A trade opened at `time`; strikes as in `row`; ruleResults and scores from the entry row when given."""
    short, long = (6900.0, 6910.0) if side == "CALL" else (6700.0, 6690.0)
    spx = short - init * em if side == "CALL" else short + init * em
    t = {"date": day, "side": side, "entryTime": time, "shortStrike": short, "longStrike": long,
         "netPnl": pnl, "distanceAt60mEm": d60, "distanceAt30mEm": d30, "distanceAt120mEm": d120,
         "spxAtEntry": spx, "entryEmPts": em, "closeOtm": otm, "closeDistanceEm": 0.5 if otm else -0.1,
         "horizonBreached": False, "horizonMaeEm": 0.4, "horizonMfeEm": 0.6, "horizonMinDistanceEm": 0.3,
         "nearShortBarCount": 2, "exitReason": "TAKE_PROFIT", "shortDelta": 0.1 if side == "CALL" else -0.1}
    if entry_row is not None:
        t["ruleResults"] = dict(entry_row["ruleResults"])
        t["callScore"], t["putScore"] = entry_row["callScore"], entry_row["putScore"]
    return t


def ablate(trace):
    """The candidate's trace: the control rows with the VIX points removed (independent of the script)."""
    out = []
    for r in copy.deepcopy(trace):
        if r["ruleResults"].get("call-vix-rising") == "TRUE":
            r["callScore"] -= POINTS["call-vix-rising"]
        if r["ruleResults"].get("put-vix-falling") == "TRUE":
            r["putScore"] -= POINTS["put-vix-falling"]
        out.append(r)
    return out


def make_run(label, trades, valid, scenario=None, trace=None, errors=(), commit="c1", dirty=False, data="d1",
             pricing="p1"):
    assumptions = {"pricingHash": pricing}
    if scenario is not None:
        assumptions["priceScenario"] = {"entryMultiplier": scenario, "markMultiplier": scenario}
    traded = {t["date"] for t in trades}
    details = {"trades": copy.deepcopy(trades), "days": [{"date": d, "opened": d in traded} for d in valid],
               "dataErrors": [{"date": d, "error": "bad"} for d in errors]}
    if scenario is None:
        details["trace"] = copy.deepcopy(trace or [])
    return {"startDate": "2026-04-01", "endDate": "2026-11-24", "strategy": strategy(label, scenario),
            "manifest": {"engineCommit": commit, "engineDirty": dirty, "dataHash": data,
                         "assumptions": assumptions},
            "details": details}


def day_list(start, n):
    d = date.fromisoformat(start)
    return [(d + timedelta(days=i)).isoformat() for i in range(n)]


def matrix(trace, control, vix, errors=()):
    """Control, [vix] and the six cells; the candidate's trace is the ablated control trace."""
    valid = sorted({r["date"] for r in trace} | {t["date"] for t in control + vix}
                   | set(day_list("2026-04-01", 3)) | set(day_list("2026-09-01", 3)))
    c = make_run("control", control, valid, trace=trace, errors=errors)
    k = make_run("vix", vix, valid, trace=ablate(trace), errors=errors)
    cells = [make_run(label, trades, valid, scenario=g, errors=errors)
             for label, trades in (("control", control), ("vix", vix)) for g in CELLS]
    return c, [k], cells


def failed(checks):
    return [name for name, ok, _ in checks if not ok]


def has_failed(checks, fragment):
    return any(fragment in name for name in failed(checks))


def base_world():
    """Five trading days, each run consistent with the replay.

    04-10: version 3 CALL 10:00 with the call VIX point (blocked); the candidate enters PUT at 10:05 (later).
    04-13: version 3 CALL 10:00 with the call VIX point (blocked); nothing else eligible: removed.
    04-14: version 3 CALL 10:00, call 5 without VIX, put VIX TRUE (losing side): passing, identical.
    04-15: 10:00 is a 5 / 5 tie with the call VIX point; version 3 enters CALL at 10:05 without VIX (passing);
           the candidate breaks the tie and enters PUT at 10:00 (earlier, pre-empting the passing trade).
    04-16: a 5 / 5 tie all day in version 3 (no trade); the candidate adds a PUT at 10:00.
    09-01: version 3 CALL 10:00 with call 6 including VIX (passing: 5 remains), identical (reference period).
    """
    trace = [row("2026-04-10", "10:00:00", CALL5_VIX, "OPEN"),
             row("2026-04-10", "10:05:00", PUT5, "HOLD"),
             row("2026-04-13", "10:00:00", CALL5_VIX, "OPEN"),
             row("2026-04-13", "10:05:00", ("put-above-vwap",), "HOLD"),
             row("2026-04-14", "10:00:00", CALL5_PUT_VIX, "OPEN"),
             row("2026-04-15", "10:00:00", CALL5_VIX + PUT5),
             row("2026-04-15", "10:05:00", CALL5, "OPEN"),
             row("2026-04-16", "10:00:00", CALL5_VIX + PUT5),
             row("2026-09-01", "10:00:00", CALL6_VIX, "OPEN")]
    control = [trade("2026-04-10", "10:00:00", "CALL", trace[0]), trade("2026-04-13", "10:00:00", "CALL", trace[2]),
               trade("2026-04-14", "10:00:00", "CALL", trace[4]), trade("2026-04-15", "10:05:00", "CALL", trace[6]),
               trade("2026-09-01", "10:00:00", "CALL", trace[8])]
    vix = [trade("2026-04-10", "10:05:00", "PUT", trace[1]), control[2],
           trade("2026-04-15", "10:00:00", "PUT", trace[5]), trade("2026-04-16", "10:00:00", "PUT", trace[7]),
           control[4]]
    return trace, control, vix


def dates(trades):
    return [t["date"] for t in trades]


class UnitTest(unittest.TestCase):
    def setUp(self):
        self.m = load_module()
        self.sides = self.m.e3.rule_sides(strategy())

    def test_constants(self):
        self.assertEqual(self.m.LABELS, ["control", "vix"])
        self.assertEqual(self.m.EXPECTED_VERSIONS, {"control": 3, "vix": 9})
        self.assertEqual(tuple(self.m.ABLATED_VIX), ZEROED)

    def test_label_of(self):
        control = make_run("control", [], [])
        self.assertEqual(self.m.label_of(control, control), "control")
        self.assertEqual(self.m.label_of(make_run("vix", [], []), control), "vix")
        self.assertEqual(self.m.label_of(make_run("vix", [], [], scenario=0.6), control), "vix")
        other = make_run("vix", [], [])
        other["strategy"]["settings"]["points"]["call-add-weak"] = 0
        self.assertEqual(self.m.label_of(other, control), "other")
        half = make_run("control", [], [])
        half["strategy"]["settings"]["points"]["call-vix-rising"] = 0
        self.assertEqual(self.m.label_of(half, control), "other")

    def test_eligible_entry_matches_e003_replay(self):
        e3 = self.m.e3
        d, e = "2026-04-10", "2026-04-13"
        rows = [row(d, "09:55:00", CALL5),  # before the entry window: eligible itself, skipped by the replay
                row(d, "10:00:00", CALL5, walls="MISSING"),
                row(d, "10:05:00", CALL5, vix="STALE"),
                row(d, "10:10:00", CALL5 + PUT5),  # tie 5 / 5
                row(d, "10:15:00", ("call-below-vwap", "call-up-exhaustion")),  # below threshold
                row(d, "10:20:00", CALL5, call_price=0.05),  # price - slippage <= 0
                row(d, "10:25:00", CALL5, candidates=False),  # no stored candidate
                row(d, "10:30:00", PUT5, put_price=None),  # candidate without a price
                row(d, "10:35:00", PUT5_VIX),
                row(e, "10:00:00", CALL5)]  # a data-error day: eligible, but the replay skips the day
        expected = [("09:55:00", "CALL", 6900.0, 6910.0), None, None, None, None, None, None, None,
                    ("10:35:00", "PUT", 6700.0, 6690.0), ("10:00:00", "CALL", 6900.0, 6910.0)]
        self.assertEqual([e3.eligible_entry(r, POINTS, (), self.sides, 5, 0.05) for r in rows], expected)
        # with the VIX points removed, the put row at 10:35 falls to 4
        self.assertIsNone(e3.eligible_entry(rows[8], POINTS, ZEROED, self.sides, 5, 0.05))
        run = make_run("control", [], [d, e], trace=rows, errors=[e])
        self.assertEqual(e3.replay_entries(run, ()), {d: ("10:35:00", "PUT", 6700.0, 6690.0), e: None})
        self.assertEqual(e3.replay_entries(run, ZEROED), {d: None, e: None})
        # the replay takes the first eligible window row of each day, by eligible_entry
        days = make_run("control", [], [d, e], trace=rows)
        first = {day: next((x for x in (e3.eligible_entry(r, POINTS, ZEROED, self.sides, 5, 0.05) for r in rows
                                         if r["date"] == day and r["time"] >= "10:00:00") if x), None)
                 for day in (d, e)}
        self.assertEqual(e3.replay_entries(days, ZEROED), first)

    def test_replay_vix_subtracts_one_on_own_side(self):
        e3 = self.m.e3
        self.assertEqual(e3.expected_scores(row("2026-04-10", "10:00:00", CALL5_VIX), POINTS, ZEROED, self.sides),
                         (4, 0))
        self.assertEqual(e3.expected_scores(row("2026-04-10", "10:00:00", PUT5_VIX), POINTS, ZEROED, self.sides),
                         (0, 4))
        losing = row("2026-04-10", "10:00:00", CALL5_PUT_VIX)
        self.assertEqual((losing["callScore"], losing["putScore"]), (5, 1))
        self.assertEqual(e3.expected_scores(losing, POINTS, ZEROED, self.sides), (5, 0))
        self.assertEqual(e3.expected_scores(row("2026-04-10", "10:00:00", CALL5), POINTS, ZEROED, self.sides),
                         (5, 0))
        # a winning side falls into a tie: call 6 with the call VIX point against put 5 -> 5 / 5
        tie = row("2026-04-10", "10:00:00", CALL6_VIX + PUT5)
        self.assertEqual(e3.expected_scores(tie, POINTS, ZEROED, self.sides), (5, 5))
        self.assertEqual(e3.eligible_entry(tie, POINTS, (), self.sides, 5, 0.05)[1], "CALL")
        self.assertIsNone(e3.eligible_entry(tie, POINTS, ZEROED, self.sides, 5, 0.05))

    def test_tie_broken_by_ablation_opens_put(self):
        e3 = self.m.e3
        r = row("2026-04-10", "10:00:00", CALL5_VIX + PUT5)
        self.assertEqual((r["callScore"], r["putScore"]), (5, 5))
        self.assertIsNone(e3.eligible_entry(r, POINTS, (), self.sides, 5, 0.05))
        self.assertEqual(e3.eligible_entry(r, POINTS, ZEROED, self.sides, 5, 0.05),
                         ("10:00:00", "PUT", 6700.0, 6690.0))
        run = make_run("control", [], ["2026-04-10"], trace=[r, row("2026-04-10", "10:05:00", CALL5)])
        self.assertEqual(e3.replay_entries(run, ()), {"2026-04-10": ("10:05:00", "CALL", 6900.0, 6910.0)})
        self.assertEqual(e3.replay_entries(run, ZEROED), {"2026-04-10": ("10:00:00", "PUT", 6700.0, 6690.0)})

    def test_blocked_and_passing(self):
        trace, control, vix = base_world()
        c, _, _ = matrix(trace, control, vix)
        blocked, passing = self.m.blocked_trades(c, ZEROED)
        self.assertEqual(dates(blocked), ["2026-04-10", "2026-04-13"])
        self.assertEqual(dates(passing), ["2026-04-14", "2026-04-15", "2026-09-01"])
        blocked, passing = self.m.blocked_trades(c, ZEROED, ("2026-04-01", "2026-08-31"))
        self.assertEqual((dates(blocked), dates(passing)),
                         (["2026-04-10", "2026-04-13"], ["2026-04-14", "2026-04-15"]))
        blocked, passing = self.m.blocked_trades(c, ZEROED, ("2026-09-01", "2026-11-24"))
        self.assertEqual((dates(blocked), dates(passing)), ([], ["2026-09-01"]))
        # with version 3's own weights nothing is blocked
        self.assertEqual(dates(self.m.blocked_trades(c, ())[0]), [])
        # eligible at the entry step, but on the other side, counts as blocked
        other = [row("2026-04-20", "10:00:00", CALL5_VIX + PUT5)]
        run = make_run("control", [trade("2026-04-20", "10:00:00", "CALL", other[0])], ["2026-04-20"], trace=other)
        self.assertEqual(dates(self.m.blocked_trades(run, ZEROED)[0]), ["2026-04-20"])


class ChecksTest(unittest.TestCase):
    def setUp(self):
        self.m = load_module()

    def run_checks(self, *args):
        checks, _ = self.m.checks(*args)
        return checks

    def test_base_world_passes(self):
        checks, index = self.m.checks(*matrix(*base_world()))
        self.assertEqual(failed(checks), [])
        self.assertEqual(len(index), 8)
        self.assertEqual(index[("vix", (0.6, 0.6))][0]["strategy"]["version"], 9)
        self.assertEqual(index[("control", None)][0]["strategy"]["version"], 3)

    def test_replay_mismatch_fails_check(self):
        trace, control, vix = base_world()
        vix2 = copy.deepcopy(vix)
        vix2[0]["entryTime"] = "10:10:00"  # the replay says 10:05
        checks = self.run_checks(*matrix(trace, control, vix2))
        self.assertTrue(has_failed(checks, "candidate entries equal the replay"), failed(checks))
        vix3 = [t for t in vix if t["date"] != "2026-04-16"]  # the added trade is required by the replay
        checks = self.run_checks(*matrix(trace, control, vix3))
        self.assertTrue(has_failed(checks, "candidate entries equal the replay"), failed(checks))
        control2 = copy.deepcopy(control)
        control2[0]["entryTime"] = "10:05:00"
        checks = self.run_checks(*matrix(trace, control2, vix))
        self.assertTrue(has_failed(checks, "replay with version 3's weights"), failed(checks))

    def test_stored_control_scores_must_match_weights(self):
        trace, control, vix = base_world()
        trace.append(row("2026-04-17", "10:00:00", ("call-below-vwap",)))
        trace[-1]["callScore"] = 3
        checks = self.run_checks(*matrix(trace, control, vix))
        self.assertTrue(has_failed(checks, "stored scores equal the weights"), failed(checks))

    def test_missing_entry_row_counts_blocked_and_fails_check(self):
        trace, control, vix = base_world()
        c, cands, cells = matrix(trace, control, vix)
        c["details"]["trace"] = [r for r in c["details"]["trace"]
                                 if (r["date"], r["time"]) != ("2026-04-14", "10:00:00")]
        blocked, passing = self.m.blocked_trades(c, ZEROED)
        self.assertIn("2026-04-14", dates(blocked))
        self.assertNotIn("2026-04-14", dates(passing))
        checks = self.run_checks(c, cands, cells)
        self.assertTrue(has_failed(checks, "entry row in the control trace"), failed(checks))
        detail = next(d for n, ok, d in checks if "entry row in the control trace" in n)
        self.assertIn("2026-04-14 10:00:00", detail)

    def test_winning_side_invariant(self):
        trace, control, vix = base_world()
        # base world: 04-14 kept identical, 04-15 pre-empted by an earlier candidate entry, 04-10 (call VIX TRUE)
        # moved later: all allowed
        self.assertFalse(has_failed(self.run_checks(*matrix(trace, control, vix)), "winning side"))
        # 04-14 has only the losing side's VIX rule TRUE: moved later, removed or on the other side fails
        for mutate in (lambda ts: ts[1].update(entryTime="10:05:00"), lambda ts: ts.pop(1),
                       lambda ts: ts.__setitem__(1, trade("2026-04-14", "10:00:00", "PUT"))):
            v = copy.deepcopy(vix)
            mutate(v)
            checks = self.run_checks(*matrix(trace, control, v))
            self.assertTrue(has_failed(checks, "winning side"), failed(checks))
        # checked per pricing cell: only one candidate cell moves the trade later
        c, cands, cells = matrix(trace, control, vix)
        cell = [r for r in cells if r["strategy"]["version"] == 9][2]
        next(t for t in cell["details"]["trades"] if t["date"] == "2026-04-14")["entryTime"] = "10:05:00"
        checks = self.run_checks(c, cands, cells)
        self.assertTrue(has_failed(checks, "winning side"), failed(checks))
        detail = next(d for n, ok, d in checks if "winning side" in n)
        self.assertIn("a=b=1.2 2026-04-14", detail)

    def test_vix_rules_still_evaluated(self):
        c, cands, cells = matrix(*base_world())
        del cands[0]["details"]["trace"][1]["ruleResults"]["put-vix-falling"]
        self.assertTrue(has_failed(self.run_checks(c, cands, cells), "still evaluated"))
        c, cands, cells = matrix(*base_world())
        cands[0]["details"]["trace"] = []
        self.assertTrue(has_failed(self.run_checks(c, cands, cells), "still evaluated"))

    def test_config_and_version_checks(self):
        world = base_world()
        c, cands, cells = matrix(*world)
        cands[0]["strategy"]["settings"]["points"]["call-add-weak"] = 0  # another weight changed
        checks = self.run_checks(c, cands, cells)
        self.assertTrue(has_failed(checks, "strategy configs equal except"), failed(checks))
        c, cands, cells = matrix(*world)
        cands[0]["strategy"]["version"] = 8
        checks = self.run_checks(c, cands, cells)
        self.assertEqual(failed(checks), [n for n in failed(checks) if "version 9" in n])
        self.assertTrue(has_failed(checks, "version 3 (control), candidate = version 9"), failed(checks))
        c, cands, cells = matrix(*world)
        cells[4]["strategy"]["settings"]["exitBy"] = "15:30"
        checks = self.run_checks(c, cands, cells)
        self.assertTrue(has_failed(checks, "strategy configs equal except"), failed(checks))
        c, cands, cells = matrix(*world)
        cells[0]["strategy"]["settings"]["scoreThreshold"] = 4
        checks = self.run_checks(c, cands, cells)
        self.assertTrue(has_failed(checks, "strategy configs equal except"), failed(checks))

    def test_stray_vix_weight_in_control_run_fails_config_check(self):
        """The VIX weights are reset for comparison only in runs labelled "vix"."""
        for value in (0, 2):
            c, cands, cells = matrix(*base_world())
            cells[0]["strategy"]["settings"]["points"]["call-vix-rising"] = value  # a version 3 cell
            checks = self.run_checks(c, cands, cells)
            self.assertTrue(has_failed(checks, "strategy configs equal except"), (value, failed(checks)))

    def test_full_matrix_required(self):
        c, cands, cells = matrix(*base_world())
        self.assertTrue(has_failed(self.run_checks(c, cands, cells[:-1]), "run matrix"))
        self.assertTrue(has_failed(self.run_checks(c, cands, cells + [cells[0]]), "run matrix"))
        self.assertTrue(has_failed(self.run_checks(c, [], cells), "run matrix"))
        self.assertTrue(has_failed(self.run_checks(c, cands + [cands[0]], cells), "run matrix"))
        identity_cell = copy.deepcopy(cells)
        del identity_cell[3]["manifest"]["assumptions"]["priceScenario"]
        self.assertTrue(has_failed(self.run_checks(c, cands, identity_cell), "run matrix"))

    def test_score_mismatch_fails(self):
        c, cands, cells = matrix(*base_world())
        r = next(x for x in cands[0]["details"]["trace"] if x["date"] == "2026-04-14")  # 5 expected, still CALL
        r["callScore"] = 6
        checks = self.run_checks(c, cands, cells)
        self.assertEqual(failed(checks), [n for n in failed(checks) if "score check" in n])
        self.assertTrue(has_failed(checks, "score check"), failed(checks))
        detail = next(d for n, ok, d in checks if "score check" in n)
        self.assertIn("2026-04-14 10:00:00", detail)

    def test_pricing_run_must_match_identity(self):
        for mutate in (lambda run: run["details"]["trades"][0].update(shortStrike=6950.0),
                       lambda run: run["details"]["trades"][0].update(entryTime="10:20:00"),
                       lambda run: run["details"]["trades"][0].update(side="CALL"),
                       lambda run: run["details"]["trades"].pop(0)):
            c, cands, cells = matrix(*base_world())
            target = [r for r in cells if r["strategy"]["version"] == 9][1]
            mutate(target)
            target["details"]["days"] = [{"date": d["date"], "opened": d["date"] in
                                          {t["date"] for t in target["details"]["trades"]}}
                                         for d in target["details"]["days"]]
            checks = self.run_checks(c, cands, cells)
            self.assertTrue(has_failed(checks, "matches its identity run"), failed(checks))

    def test_run_identity_checks(self):
        for key, value, fragment in (("engineCommit", "c2", "same engine commit"),
                                     ("engineDirty", True, "clean tree"),
                                     ("dataHash", "d2", "same data hash")):
            c, cands, cells = matrix(*base_world())
            cells[3]["manifest"][key] = value
            self.assertTrue(has_failed(self.run_checks(c, cands, cells), fragment))
        c, cands, cells = matrix(*base_world())
        cells[3]["manifest"]["assumptions"]["pricingHash"] = "p2"
        self.assertTrue(has_failed(self.run_checks(c, cands, cells), "same pricing hash"))
        c, cands, cells = matrix(*base_world())
        cands[0]["details"]["trades"][0]["netPnl"] = None
        self.assertTrue(has_failed(self.run_checks(c, cands, cells), "netPnl"))
        c, cands, cells = matrix(*base_world())
        c["endDate"] = "2026-11-20"
        self.assertTrue(has_failed(self.run_checks(c, cands, cells), "full backtest period"))
        c, cands, cells = matrix(*base_world())
        cells[2]["details"]["days"].pop()
        self.assertTrue(has_failed(self.run_checks(c, cands, cells), "same valid dates"))
        checks = self.run_checks(*matrix(*base_world()), 95, 51)
        self.assertTrue(has_failed(checks, "95 development and 51 reference valid days"), failed(checks))

    def test_replay_settings_are_usage_error(self):
        for key, value in (("enforceMinCredit", True), ("maxEntriesPerDay", 2), ("entryConfirmationSteps", 2)):
            c, cands, cells = matrix(*base_world())
            c["strategy"]["settings"][key] = value
            with self.assertRaises(ValueError, msg=key):
                self.m.checks(c, cands, cells)
        c, cands, cells = matrix(*base_world())
        c["strategy"]["rules"].append({"name": "g", "rule": "In", "params": {}, "action": "GATE"})
        with self.assertRaises(ValueError):
            self.m.checks(c, cands, cells)


# ---------------------------------------------------------------- statistics, criteria and verdicts

DEV = ("2026-04-01", "2026-08-31")
REF = ("2026-09-01", "2026-11-24")


def world(groups, start="2026-04-01"):
    """Control (with its trace) and candidate runs from (kind, n, overrides) groups, one day each.

    kind: identical (passing, kept), removed (blocked, no candidate trade), changed (blocked, candidate entry later,
    default 10:30), earlier (passing version 3 trade at 10:05 pre-empted by a candidate entry at 10:00), added
    (candidate only, default 10:30) or none. The version 3 entry row has the own-side VIX point when blocked
    (override "blocked"). Overrides: d60, otm, init, side (version 3 trade) and kd60, kotm, kinit, kside, ktime
    (candidate trade).
    """
    days = iter(day_list(start, 200))
    c, k, valid, trace = [], [], [], []
    for kind, n, kw in groups:
        for _ in range(n):
            d = next(days)
            valid.append(d)
            if kind == "none":
                continue
            side = kw.get("side", "CALL")
            ktime = kw.get("ktime", "10:00:00" if kind == "earlier" else "10:30:00")
            cand = trade(d, ktime, kw.get("kside", "CALL"), d60=kw.get("kd60", 0.8), otm=kw.get("kotm", True),
                         init=kw.get("kinit", 0.7))
            if kind == "added":
                trace.append(row(d, ktime, CALL5_VIX + PUT5))
                k.append(cand)
                continue
            blocked = kw.get("blocked", kind in ("removed", "changed"))
            rules = {("CALL", True): CALL5_VIX, ("CALL", False): CALL5, ("PUT", True): PUT5_VIX,
                     ("PUT", False): PUT5}[(side, blocked)]
            time = "10:05:00" if kind == "earlier" else "10:00:00"
            if kind == "earlier":
                trace.append(row(d, "10:00:00", CALL5_VIX + PUT5))
            trace.append(row(d, time, rules, "OPEN"))
            ctrl = trade(d, time, side, trace[-1], d60=kw.get("d60", 0.8), otm=kw.get("otm", True),
                         init=kw.get("init", 0.7))
            c.append(ctrl)
            if kind == "identical":
                k.append(copy.deepcopy(ctrl))
            elif kind in ("changed", "earlier"):
                k.append(cand)
    return make_run("control", c, valid, trace=trace), make_run("vix", k, valid)


# version 3 near 4/20, candidate 1/15; blocked (removed and changed) 3/10 near (median 0.7) vs passing 1/10 (median
# 0.9); 5 changed 60-minute pairs, all better; no trade in the money; initial distance 0.7 everywhere; 20 valid days
GOOD = [("identical", 1, {"d60": 0.3}), ("identical", 9, {"d60": 0.9}),
        ("removed", 3, {"d60": 0.3}), ("removed", 2, {"d60": 0.6}),
        ("changed", 5, {"d60": 0.8, "kd60": 0.9})]
# GOOD, but every changed trade becomes near: candidate 6/15 > 4/20 (blocked still riskier)
NEAR_WORSE = GOOD[:4] + [("changed", 5, {"d60": 0.8, "kd60": 0.3})]
# blocked 0/10 vs passing 2/10: blocked safer; candidate 2/25 (ten added trades) < version 3 2/20; pairs better
BLOCKED_SAFER = [("identical", 2, {"d60": 0.3}), ("identical", 8, {"d60": 0.9}), ("removed", 5, {"d60": 0.9}),
                 ("changed", 5, {"d60": 0.8, "kd60": 0.9}), ("added", 10, {"kd60": 0.9})]
# blocked 0/10 vs passing 0/10: a tie
TIE = [("identical", 10, {"d60": 0.9}), ("removed", 5, {"d60": 0.9}), ("changed", 5, {"d60": 0.8, "kd60": 0.9})]
# blocked 2/10 vs passing 1/10 (riskier) but the blocked median 1.0 is not lower than the passing 0.9
MEDIAN_NOT_LOWER = [("identical", 1, {"d60": 0.3}), ("identical", 9, {"d60": 0.9}), ("removed", 2, {"d60": 0.3}),
                    ("removed", 3, {"d60": 1.0}), ("changed", 5, {"d60": 1.0, "kd60": 1.0})]
# 4 blocked trades, all with a 60-minute distance
FOUR_BLOCKED = [("identical", 1, {"d60": 0.3}), ("identical", 9, {"d60": 0.9}), ("removed", 3, {"d60": 0.3}),
                ("changed", 1, {"d60": 0.6, "kd60": 0.9})]


def stats_of(m, groups, period="dev"):
    start, span = ("2026-04-01", DEV) if period == "dev" else ("2026-09-01", REF)
    c, k = world(groups, start)
    return m.period_stats(c, k, span)


class StatsTest(unittest.TestCase):
    def setUp(self):
        self.m = load_module()

    def base_stats(self, period=DEV):
        c, cands, _ = matrix(*base_world())
        return self.m.period_stats(c, cands[0], period)

    def test_day_classes_with_earlier_and_other_side(self):
        s = self.base_stats()
        # valid development days: 04-01..04-03 and 04-10, 04-13..04-16
        self.assertEqual(s["classes"], {"identical": 1, "changed": 2, "later": 1, "earlier": 1, "sameTime": 0,
                                        "otherSide": 2, "removed": 1, "added": 1, "none": 3})
        self.assertEqual(sorted(s["shifts"]), [-5, 5])
        self.assertEqual(dates(s["blockedTrades"]), ["2026-04-10", "2026-04-13"])
        self.assertEqual(dates(s["passingTrades"]), ["2026-04-14", "2026-04-15"])
        g = s["groups"]
        self.assertEqual({k: g[k]["n"] for k in ("blocked", "passing", "removed", "identical", "added")},
                         {"blocked": 2, "passing": 2, "removed": 1, "identical": 1, "added": 1})
        self.assertEqual(s["changedPairs"]["60"]["n"], 2)
        ref = self.base_stats(REF)
        self.assertEqual((ref["classes"]["identical"], ref["classes"]["changed"]), (1, 0))
        # world fixture: changed on the same side, later; same time on the other side; earlier on the same side
        s = stats_of(self.m, [("changed", 1, {}), ("changed", 1, {"ktime": "10:00:00", "kside": "PUT"}),
                              ("earlier", 1, {"kside": "CALL"})])
        self.assertEqual((s["classes"]["later"], s["classes"]["earlier"], s["classes"]["sameTime"],
                          s["classes"]["otherSide"]), (1, 1, 1, 1))

    def test_tie_broken_gives_earlier_entry(self):
        s = self.base_stats()
        earlier = [(c, k) for c, k in s["changedTrades"] if k["entryTime"] < c["entryTime"]]
        self.assertEqual([(c["date"], c["entryTime"], c["side"], k["entryTime"], k["side"]) for c, k in earlier],
                         [("2026-04-15", "10:05:00", "CALL", "10:00:00", "PUT")])
        # the pre-empted version 3 trade passes the filter; its replacement is a changed pair
        self.assertIn("2026-04-15", dates(s["passingTrades"]))
        row_ = next(r for r in s["binding"] if r[0] == "2026-04-15")
        self.assertEqual(row_, ["2026-04-15", "changed (earlier)", "passing", "10:05:00", "CALL", 5, 0, "no", "no",
                                "10:00:00 PUT"])

    def test_added_trade_reported(self):
        s = self.base_stats()
        self.assertEqual(dates(s["addedTrades"]), ["2026-04-16"])
        self.assertEqual(s["groups"]["added"]["n"], 1)
        # version 3's scores at the candidate's entry step (a 5 / 5 tie, call VIX TRUE)
        row_ = next(r for r in s["binding"] if r[0] == "2026-04-16")
        self.assertEqual(row_, ["2026-04-16", "added", "", "none", "", 5, 5, "yes", "no", "10:00:00 PUT"])
        text = "\n".join(self.m.render_period("Development", s))
        self.assertIn("Added trades (candidate only, own outcomes)", text)
        self.assertIn("| 2026-04-16 | 10:00:00 | PUT | 0.700 | 0.800 | 0.500 | no |", text)

    def test_decomposition_with_preempted_passing_trade(self):
        s = stats_of(self.m, [("identical", 1, {"d60": 0.9}),
                              ("earlier", 1, {"d60": 0.3, "otm": False, "kd60": 0.9}),
                              ("removed", 1, {"d60": 0.3, "otm": False}),
                              ("changed", 1, {"d60": 0.3, "kd60": 0.3}),
                              ("added", 1, {"kd60": 0.3, "kotm": False})])
        near, itm = s["decomposition"]["near"], s["decomposition"]["itm"]
        self.assertEqual(near, {"B": 3, "F": 1, "C": 2, "CminusB": -1, "FminusB": -2, "CminusF": 1,
                                "blockedDays": 1, "addedDays": 1, "preempted": -1})
        self.assertEqual(itm, {"B": 2, "F": 1, "C": 1, "CminusB": -1, "FminusB": -1, "CminusF": 0,
                               "blockedDays": 0, "addedDays": 1, "preempted": -1})
        for d in (near, itm):
            self.assertEqual(d["CminusB"], d["FminusB"] + d["CminusF"])
            self.assertEqual(d["CminusF"], d["blockedDays"] + d["addedDays"] + d["preempted"])

    def test_filter_only_arm_and_bounds(self):
        s = stats_of(self.m, GOOD + [("identical", 1, {"d60": None})])
        a = s["arms"]
        self.assertEqual((a["F"]["trades"], a["F"]["near"], a["F"]["itm"], a["F"]["missing60"], a["F"]["validDays"]),
                         (11, (1, 10), (0, 11), 1, 21))
        self.assertEqual((a["F"]["lower"], a["F"]["upper"]), (Fraction(1, 21), Fraction(2, 21)))
        self.assertEqual((a["B"]["trades"], a["B"]["near"], a["B"]["lower"], a["B"]["upper"]),
                         (21, (4, 20), Fraction(4, 21), Fraction(5, 21)))
        self.assertEqual((a["C"]["trades"], a["C"]["near"], a["C"]["lower"], a["C"]["upper"]),
                         (16, (1, 15), Fraction(1, 21), Fraction(2, 21)))
        # per valid day against version 3: upper 2/21 <= lower 4/21, not higher
        self.assertEqual(s["perDay"], {"F": "not higher", "C": "not higher"})
        # the filter-only arm is the passing version 3 trades with their version 3 outcomes
        self.assertTrue(all(t in s["control"] for t in s["passingTrades"]))
        self.assertEqual(len(s["passingTrades"]), 11)

    def test_criterion7_pass_fail_indeterminate(self):
        good = stats_of(self.m, GOOD)["criteria"][7]
        self.assertEqual((good["pass"], good["indeterminate"]), (True, False))
        # more risk per valid day although the per-trade rate improves (criterion 1 passes)
        s = stats_of(self.m, [("identical", 1, {"d60": 0.3}), ("identical", 3, {"d60": 0.9}),
                              ("added", 2, {"kd60": 0.3}), ("added", 8, {"kd60": 0.9}), ("none", 6, {})])
        self.assertTrue(s["criteria"][1]["pass"])
        self.assertEqual((s["arms"]["C"]["lower"], s["arms"]["B"]["upper"]), (Fraction(3, 20), Fraction(1, 20)))
        self.assertEqual((s["criteria"][7]["pass"], s["criteria"][7]["indeterminate"]), (False, False))
        self.assertIn("3/20", s["criteria"][7]["detail"])
        # bounds straddle: candidate [1/20, 2/20] against version 3 [1/20, 1/20]
        s = stats_of(self.m, [("identical", 1, {"d60": 0.3}), ("identical", 3, {"d60": 0.9}),
                              ("added", 1, {"kd60": None}), ("none", 15, {})])
        self.assertEqual((s["arms"]["C"]["lower"], s["arms"]["C"]["upper"]), (Fraction(1, 20), Fraction(2, 20)))
        self.assertEqual((s["criteria"][7]["pass"], s["criteria"][7]["indeterminate"]), (False, True))
        self.assertIn("indeterminate", s["criteria"][7]["detail"])
        # equal bounds pass (not higher)
        s = stats_of(self.m, [("identical", 1, {"d60": 0.3}), ("identical", 3, {"d60": 0.9})])
        self.assertTrue(s["criteria"][7]["pass"])

    def test_criterion7_indeterminate_blocks_pass(self):
        groups = GOOD + [("identical", 30, {"d60": 0.9}), ("changed", 4, {"d60": 0.9, "kd60": None})]
        s = stats_of(self.m, groups)
        self.assertTrue(all(s["criteria"][n]["pass"] for n in range(1, 7)), s["criteria"])
        self.assertTrue(s["criteria"][7]["indeterminate"])
        verdict, step = self.m.verdict_for(s, stats_of(self.m, GOOD, "ref"))
        self.assertEqual(verdict, "INCONCLUSIVE")
        self.assertIn("step 4", step)
        self.assertIn("criterion 7", step)

    def test_each_criterion(self):
        m = self.m
        crit = lambda groups, n: stats_of(m, groups)["criteria"][n]
        good = stats_of(m, GOOD)
        self.assertTrue(all(good["criteria"][n]["pass"] for n in range(1, 8)), good["criteria"])
        g = good["groups"]
        self.assertEqual((g["blocked"]["n"], g["blocked"]["near"], g["blocked"]["med60"]), (10, (3, 10), 0.7))
        self.assertEqual((g["passing"]["near"], g["passing"]["med60"]), ((1, 10), 0.9))
        self.assertEqual(good["filterDirection"], 1)
        self.assertEqual(good["near"], {"control": (4, 20), "candidate": (1, 15)})
        # 1: 3/15 equals 4/20 exactly: neither a pass nor a rejection; 4/15 is worse
        s = stats_of(m, GOOD[:4] + [("changed", 2, {"kd60": 0.3}), ("changed", 3, {"kd60": 0.9})])
        self.assertEqual(s["near"]["candidate"], (3, 15))
        self.assertFalse(s["criteria"][1]["pass"])
        self.assertFalse(s["criteria"][1]["wrong"])
        self.assertTrue(crit(GOOD[:4] + [("changed", 3, {"kd60": 0.3}), ("changed", 2, {"kd60": 0.9})], 1)["wrong"])
        # 2: tie, median not lower, reversal and 4 blocked trades all fail
        self.assertEqual(stats_of(m, TIE)["filterDirection"], 0)
        self.assertFalse(crit(TIE, 2)["pass"])
        self.assertFalse(crit(MEDIAN_NOT_LOWER, 2)["pass"])
        self.assertIn("median", crit(MEDIAN_NOT_LOWER, 2)["detail"])
        safer = stats_of(m, BLOCKED_SAFER)
        self.assertEqual(safer["filterDirection"], -1)
        self.assertTrue(safer["criteria"][2]["wrong"])
        four = crit(FOUR_BLOCKED, 2)
        self.assertFalse(four["pass"])
        self.assertIn("4 blocked trades with a 60-minute distance (need 5)", four["detail"])
        self.assertIsNone(stats_of(m, FOUR_BLOCKED)["filterDirection"])
        # 3: 3 worse against 2 better fails; 4 pairs all worse pass as reported only
        self.assertFalse(crit(GOOD[:4] + [("changed", 2, {"kd60": 0.9}), ("changed", 3, {"kd60": 0.7})], 3)["pass"])
        three = crit(GOOD[:4] + [("changed", 4, {"kd60": 0.7})], 3)
        self.assertTrue(three["pass"])
        self.assertIn("reported only", three["detail"])
        # 4: 3/15 equals 4/20 and passes; 3/15 against 3/20 fails
        itm = [("identical", 3, {"d60": 0.9, "otm": False}), ("identical", 7, {"d60": 0.9}),
               ("removed", 1, {"d60": 0.3, "otm": False}), ("removed", 4, {"d60": 0.3}),
               ("changed", 5, {"kd60": 0.9})]
        s = stats_of(m, itm)
        self.assertEqual(s["itm"], {"control": (4, 20), "candidate": (3, 15)})
        self.assertTrue(s["criteria"][4]["pass"])
        itm[2] = ("removed", 1, {"d60": 0.3})
        self.assertFalse(crit(itm, 4)["pass"])
        # 5: 10 of 20 passes, 9 of 20 fails
        self.assertTrue(crit([("identical", 10, {}), ("removed", 10, {})], 5)["pass"])
        self.assertFalse(crit([("identical", 9, {}), ("removed", 11, {})], 5)["pass"])
        # 6: median initial distance 0.75 against 0.7 passes, 0.76 fails
        self.assertTrue(crit([("identical", 2, {}), ("changed", 5, {"kinit": 0.75})], 6)["pass"])
        self.assertFalse(crit([("identical", 2, {}), ("changed", 5, {"kinit": 0.76})], 6)["pass"])

    def test_vix_stats(self):
        trace, control, vix = base_world()
        trace += [row("2026-04-10", "09:55:00", CALL5_VIX),  # outside the entry window
                  row("2026-04-10", "10:10:00", PUT5_VIX, vix="STALE"),  # not all quality statuses VALID
                  row("2026-04-10", "10:15:00", PUT5_VIX)]
        c, cands, _ = matrix(trace, control, vix)
        v = self.m.period_stats(c, cands[0], DEV)["vixStats"]
        # 9 valid window steps in development; call VIX TRUE at 04-10, 04-13, 04-15 and 04-16 10:00; put VIX TRUE
        # at 04-14 10:00 and 04-10 10:15
        self.assertEqual(v["steps"], 9)
        self.assertEqual(v["true"], {"call-vix-rising": 4, "put-vix-falling": 2})
        self.assertEqual((v["ownTrue"]["n"], v["notOwnTrue"]["n"]), (2, 2))
        self.assertEqual(v["ownTrue"]["near"], (0, 2))
        self.assertEqual(v["notOwnTrue"]["med60"], 0.8)
        ref = self.m.period_stats(c, cands[0], REF)["vixStats"]
        self.assertEqual((ref["steps"], ref["true"]["call-vix-rising"], ref["ownTrue"]["n"]), (1, 1, 1))
        # from the control only: the candidate does not matter
        empty = make_run("vix", [], [])
        self.assertEqual(self.m.period_stats(c, empty, DEV)["vixStats"], v)


class VerdictTest(unittest.TestCase):
    def setUp(self):
        self.m = load_module()

    def verdict(self, dev, ref=GOOD):
        return self.m.verdict_for(stats_of(self.m, dev), stats_of(self.m, ref, "ref"))

    def test_coverage_first(self):
        # version 3 24 of 27 trades with a 60-minute distance (88.9 %); otherwise REJECTED (candidate near worse)
        groups = NEAR_WORSE + [("identical", 4, {"d60": 0.9}), ("identical", 3, {"d60": None})]
        s = stats_of(self.m, groups)
        self.assertEqual(s["coverage"]["60"]["control"], (24, 27))
        verdict, step = self.verdict(groups)
        self.assertEqual(verdict, "INCONCLUSIVE")
        self.assertIn("step 1", step)
        self.assertEqual(self.verdict(NEAR_WORSE + [("identical", 7, {"d60": 0.9})])[0], "REJECTED")

    def test_untestable_takes_precedence_over_rejection(self):
        # 5 blocked trades, 4 with a 60-minute distance, and a worse candidate near-strike rate (4/31 vs 3/34)
        groups = [("identical", 3, {"d60": 0.3}), ("identical", 27, {"d60": 0.9}), ("removed", 4, {"d60": 0.9}),
                  ("changed", 1, {"d60": None, "kd60": 0.3})]
        s = stats_of(self.m, groups)
        self.assertTrue(s["criteria"][1]["wrong"])
        self.assertEqual(s["groups"]["blocked"]["n"], 5)
        self.assertEqual(self.verdict(groups),
                         ("INCONCLUSIVE", "step 2: 4 blocked trades with a 60-minute distance (need 5)"))

    def test_rejected_when_near_rate_worse(self):
        verdict, step = self.verdict(NEAR_WORSE)
        self.assertEqual(verdict, "REJECTED")
        self.assertIn("step 3", step)
        self.assertIn("6/15", step)

    def test_rejected_when_blocked_safer(self):
        s = stats_of(self.m, BLOCKED_SAFER)
        self.assertFalse(s["criteria"][1]["wrong"])
        verdict, step = self.verdict(BLOCKED_SAFER)
        self.assertEqual(verdict, "REJECTED")
        self.assertIn("step 3", step)
        self.assertIn("blocked trades strictly safer than the passing ones", step)

    def test_criteria_not_all_pass_is_inconclusive(self):
        verdict, step = self.verdict(GOOD[:4] + [("changed", 3, {"kd60": 0.7}), ("changed", 2, {"kd60": 0.9})])
        self.assertEqual(verdict, "INCONCLUSIVE")
        self.assertIn("step 4", step)
        self.assertIn("criterion 3", step)

    def test_pending_when_all_hold_and_reference_agrees(self):
        verdict, step = self.verdict(GOOD, GOOD)
        self.assertEqual(verdict, "PENDING_VALIDATION")
        self.assertIn("steps 1-6 passed", step)

    def test_reference_near_higher_downgrades(self):
        verdict, step = self.verdict(GOOD, NEAR_WORSE)
        self.assertEqual(verdict, "INCONCLUSIVE")
        self.assertIn("step 5", step)

    def test_reference_tie_is_inconclusive(self):
        verdict, step = self.verdict(GOOD, TIE)
        self.assertEqual(verdict, "INCONCLUSIVE")
        self.assertIn("step 6", step)
        self.assertIn("tie", step)

    def test_reference_reversal_is_inconclusive(self):
        verdict, step = self.verdict(GOOD, BLOCKED_SAFER)
        self.assertEqual(verdict, "INCONCLUSIVE")
        self.assertIn("step 6", step)
        self.assertIn("reversal", step)

    def test_reference_too_few_blocked_is_inconclusive(self):
        verdict, step = self.verdict(GOOD, FOUR_BLOCKED)
        self.assertEqual(verdict, "INCONCLUSIVE")
        self.assertIn("step 6", step)
        self.assertIn("4 blocked trades", step)

    def test_reference_median_not_lower_is_inconclusive(self):
        verdict, step = self.verdict(GOOD, MEDIAN_NOT_LOWER)
        self.assertEqual(verdict, "INCONCLUSIVE")
        self.assertIn("step 6", step)
        self.assertIn("median", step)


class EvidenceTest(unittest.TestCase):
    def setUp(self):
        self.m = load_module()

    def source(self, groups):
        return self.m.evidence_source(stats_of(self.m, groups))

    def test_evidence_source_labels(self):
        self.assertEqual(self.source(BLOCKED_SAFER)[0], "filter")
        replacement = GOOD[:4] + [("changed", 3, {"kd60": 0.7}), ("changed", 2, {"kd60": 0.9})]
        self.assertEqual(self.source(replacement)[0], "replacement")
        both = BLOCKED_SAFER[:3] + [("changed", 5, {"d60": 0.9, "kd60": 0.8}), BLOCKED_SAFER[4]]
        self.assertEqual(self.source(both)[0], "both")
        label, detail = self.source(GOOD)
        self.assertEqual(label, "neither")
        self.assertIn("5 complete 60-minute pairs", detail)
        self.assertIn("better 5, worse 0", detail)
        self.assertIn("replacement exposure", detail)
        # fewer than 5 complete 60-minute pairs: the label carries the suffix
        self.assertEqual(self.source(GOOD[:4] + [("changed", 4, {"kd60": 0.7})])[0],
                         "replacement (fewer than 5 pairs)")
        self.assertEqual(self.source(GOOD[:4] + [("changed", 4, {"kd60": 0.9})])[0], "neither (fewer than 5 pairs)")

    def test_exposure_alone_not_adverse(self):
        # every blocked near-strike trade is replaced by a near-strike trade: C - F = +5, C - B = 0, pairs tie
        s = stats_of(self.m, [("identical", 10, {"d60": 0.9}), ("removed", 5, {"d60": 0.9}),
                              ("changed", 5, {"d60": 0.3, "kd60": 0.3})])
        d = s["decomposition"]["near"]
        self.assertEqual((d["CminusF"], d["CminusB"]), (5, 0))
        self.assertEqual(s["changedPairs"]["60"]["tie"], 5)
        label, detail = self.m.evidence_source(s)
        self.assertEqual(label, "neither")
        self.assertIn("+5", detail)


# ---------------------------------------------------------------- report and CLI

class ReportTest(unittest.TestCase):
    def setUp(self):
        self.m = load_module()

    def test_no_verdict_when_a_check_fails(self):
        c, cands, cells = matrix(*base_world())
        report = self.m.analyse(c, cands, cells[:-1])
        self.assertFalse(report["ok"])
        self.assertIsNone(report["candidate"]["verdict"])
        self.assertIsNotNone(report["candidate"]["dev"])
        text = self.m.render(report)
        self.assertIn("Checks: FAIL", text)
        self.assertIn("Verdict withheld", text)
        self.assertNotIn("Verdict vix:", text)

    def test_render_sections(self):
        report = self.m.analyse(*matrix(*base_world()))
        self.assertTrue(report["ok"], [c for c in report["checks"] if not c[1]])
        self.assertEqual(report["candidate"]["verdict"], "INCONCLUSIVE")
        text = self.m.render(report)
        for fragment in (
                "# E007 VIX confirmation ablation", "## Checks", "| Check | Result | Detail |", "Checks: PASS",
                "### Development period", "### Reference period",
                "| Day class | Days |", "| identical | 1 |", "| changed | 2 |", "| later | 1 |", "| earlier | 1 |",
                "| on the other side | 2 |", "| removed (version 3 only) | 1 |", "| added (candidate only) | 1 |",
                "| no trade | 3 |", "Entry shift of changed trades (minutes, candidate - version 3): -5: 1, 5: 1",
                "Filter view: blocked against passing version 3 trades (version 3 outcomes)",
                "| blocked | 2 |", "| passing | 2 |", "Filter direction: blocked trades",
                "Three arms: B = version 3, F = filter-only (passing version 3 trades), C = candidate",
                "| F filter-only | 2 |", "near-strike per valid day (lower..upper)",
                "Filter-only per valid day against version 3:", "Candidate per valid day against version 3:",
                "Three-arm decomposition (event counts): C - B = (F - B) + (C - F)",
                "| C - B | F - B | C - F |",
                "Replacement quality: changed trades, paired differences candidate - version 3 (complete pairs only)",
                "Replacement exposure (C - F, reported, not by itself evidence of a worse entry)",
                "Added trades (candidate only, own outcomes)",
                "Rule binding (version 3 entry step of every blocked, changed, removed or added day;",
                "| 2026-04-10 | changed (later) | blocked | 10:00:00 | CALL | 5 | 0 | yes | no | 10:05:00 PUT |",
                "| 2026-04-13 | removed | blocked | 10:00:00 | CALL | 5 | 0 | yes | no | none |",
                "Direction and strikes", "call / put trades", "side changes", "median initial distance EM",
                "median initial distance points", "median short delta",
                "Frequency", "near-strike trades per valid day", "Entries by time",
                "Fixed-horizon distances", "Full horizon", "median MFE EM",
                "Descriptive VIX rule statistics (control only, not a criterion)",
                "| call-vix-rising | 8 |", "own side's VIX rule TRUE at entry",
                "Simulated P&L, Development period", "a=b=0.6", "a=b=0.8", "a=b=1.0", "a=b=1.2",
                "Expectancy per valid day",
                "## Criteria", "(informational", "Reference step 5", "Reference step 6",
                "| 7 |",
                "## Verdict", "Verdict vix: INCONCLUSIVE (step 2:", "Evidence source vix: neither (fewer than 5 pairs)",
                "INCONCLUSIVE: no clear answer; version 3 is unchanged."):
            self.assertIn(fragment, text)
        # P&L: expectancy per valid day (development: 4 version 3 trades, +40 net, 8 valid days)
        self.assertIn("| a=b=0.6 | version 3 | 4 | +40.00 | +10.00 | n/a | 0.0 | 0 | +5.00 |", text)

    def test_verdict_wording(self):
        report = self.m.analyse(*matrix(*base_world()))
        entry = report["candidate"]
        entry["verdict"], entry["step"] = "PENDING_VALIDATION", "steps 1-6 passed"
        text = self.m.render(report)
        self.assertIn("It does not establish a candidate-wide improvement in both periods; it is a candidate for "
                      "validation on unseen data.", text)
        self.assertIn("filter direction (blocked riskier than passing) agreed in the reference period", text)
        entry["verdict"] = "REJECTED"
        text = self.m.render(report)
        self.assertIn("REJECTED establishes only \"keep the version 3 VIX weights at threshold 5\"", text)


class CliTest(unittest.TestCase):
    def setUp(self):
        self.m = load_module()
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def write(self, name, obj):
        p = Path(self.tmp.name) / name
        p.write_text(json.dumps(obj), encoding="utf-8")
        return str(p)

    def run_main(self, args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = self.m.main(args)
        return code, out.getvalue(), err.getvalue()

    def files(self, c, cands, cells):
        args = ["--control", self.write("c.json", c), "--candidate", self.write("k.json", cands[0])]
        for i, r in enumerate(cells):
            args += ["--cell", self.write(f"cell{i}.json", r)]
        return args

    def test_cli_exit_codes(self):
        c, cands, cells = matrix(*base_world())
        args = self.files(c, cands, cells)
        days = ["--expect-dev-days", "8", "--expect-ref-days", "3"]
        code, out, _ = self.run_main(args + days)
        self.assertEqual(code, 0, out)
        self.assertIn("Checks: PASS", out)
        self.assertIn("Verdict vix:", out)
        # the default expected day counts (95 and 51) fail on this fixture: exit 1, no verdict
        code, out, _ = self.run_main(args)
        self.assertEqual(code, 1)
        self.assertIn("Checks: FAIL", out)
        self.assertNotIn("Verdict vix:", out)
        self.assertEqual(self.run_main(self.files(c, cands, cells[:-1]) + days)[0], 1)
        # usage and IO errors
        self.assertEqual(self.run_main([])[0], 2)
        self.assertEqual(self.run_main(["--control", args[1]])[0], 2)
        self.assertEqual(self.run_main(args + ["--candidate", args[3]] + days)[0], 2)  # --candidate twice
        missing = str(Path(self.tmp.name) / "missing.json")
        self.assertEqual(self.run_main(["--control", missing, "--candidate", args[3]])[0], 2)
        bad = self.write("bad.json", {"strategy": {}})
        self.assertEqual(self.run_main(["--control", bad, "--candidate", args[3]])[0], 2)
        self.assertEqual(self.run_main(["--control", args[1], "--candidate", args[3], "--cell", args[1]])[0], 2)
        self.assertEqual(self.run_main(["--control", args[5], "--candidate", args[3]])[0], 2)  # a cell as control
        # an unexpected error while rendering is an error (2), not a failed check (1)
        original = self.m.render
        self.m.render = lambda report: report["missing"]
        try:
            code, out, err = self.run_main(args + days)
        finally:
            self.m.render = original
        self.assertEqual(code, 2)
        self.assertIn("KeyError", err)
        # a GATE rule or an unsupported setting in the control is a usage error
        for mutate in (lambda s: s["rules"].append({"name": "g", "rule": "In", "params": {}, "action": "GATE"}),
                       lambda s: s["settings"].update(enforceMinCredit=True)):
            c2 = copy.deepcopy(c)
            mutate(c2["strategy"])
            code, _, err = self.run_main(self.files(c2, cands, cells) + days)
            self.assertEqual(code, 2, err)


if __name__ == "__main__":
    unittest.main()
