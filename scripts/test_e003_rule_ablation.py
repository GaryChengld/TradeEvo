import contextlib
import copy
import importlib.util
import io
import json
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

SCRIPT = Path(__file__).parent / "e003-rule-ablation.py"
CELLS = [0.6, 0.8, 1.2]
VERSIONS = {"control": 3, "3a": 7, "3b": 8}

# version 3's score rules and weights (rule bodies are irrelevant to the script)
RULES = [("call-below-vwap", "SCORE_CALL", 2), ("call-up-exhaustion", "SCORE_CALL", 2),
         ("call-vix-rising", "SCORE_CALL", 1), ("call-add-weak", "SCORE_CALL", 1),
         ("call-short-above-wall", "SCORE_CALL", 2),
         ("put-above-vwap", "SCORE_PUT", 2), ("put-down-exhaustion", "SCORE_PUT", 2),
         ("put-vix-falling", "SCORE_PUT", 1), ("put-add-strong", "SCORE_PUT", 1),
         ("put-short-below-wall", "SCORE_PUT", 2),
         ("positive-gamma", "SCORE_BOTH", 1)]
POINTS = {name: p for name, _, p in RULES}
ZEROED = {"3a": ("positive-gamma",), "3b": ("call-short-above-wall", "put-short-below-wall")}

# rule sets giving typical scores
CALL5 = ("call-below-vwap", "call-up-exhaustion", "call-vix-rising")  # call 5, no ablated rule
PUT5 = ("put-above-vwap", "put-down-exhaustion", "put-vix-falling")  # put 5, no ablated rule
CALL_GAMMA5 = ("call-below-vwap", "call-up-exhaustion", "positive-gamma")  # call 5, put 1 (gamma)
CALL_WALL5 = ("call-below-vwap", "call-vix-rising", "call-short-above-wall")  # call 5 with the call wall
CALL6 = ("call-below-vwap", "call-up-exhaustion", "call-vix-rising", "call-add-weak")  # call 6


def load_module():
    spec = importlib.util.spec_from_file_location("e003_rule_ablation", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def strategy(label="control", scenario=None):
    points = dict(POINTS)
    for name in ZEROED.get(label, ()):
        points[name] = 0
    settings = {"entryStart": "10:00", "entryEnd": "15:00", "stepMinutes": 5, "maxEntriesPerDay": 1,
                "scoreThreshold": 5, "slippage": 0.05, "trace": scenario is None, "points": points}
    if scenario is not None:
        settings["priceScenario"] = {"entryMultiplier": scenario, "markMultiplier": scenario}
    return {"id": "odte-spx-credit-spread", "version": VERSIONS[label], "settings": settings,
            "rules": [{"name": n, "rule": "In", "params": {"field": n, "values": [True]}, "action": a}
                      for n, a, _ in RULES]}


def row(day, time, true=(), decision="NO_TRADE", reason=None, walls="VALID", vix="VALID", call_price=0.8,
        put_price=0.8, candidates=True, points=None):
    points = POINTS if points is None else points
    true = set(true)
    results = {n: ("TRUE" if n in true else "FALSE") for n, _, _ in RULES}
    call = sum(points[n] for n, a, _ in RULES if n in true and a != "SCORE_PUT")
    put = sum(points[n] for n, a, _ in RULES if n in true and a != "SCORE_CALL")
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
    """A trade opened at `time`; strikes as in `row`; ruleResults from the entry row when given.

    `init` is the initial distance in EM (spxAtEntry is set from it); the outcome fields follow E009's fixtures.
    """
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


def ablate(trace, label):
    """The candidate's trace: the control rows with the zeroed rules' points removed (independent of the script)."""
    out = []
    for r in copy.deepcopy(trace):
        for name in ZEROED[label]:
            if r["ruleResults"].get(name) == "TRUE":
                action = next(a for n, a, _ in RULES if n == name)
                if action != "SCORE_PUT":
                    r["callScore"] -= POINTS[name]
                if action != "SCORE_CALL":
                    r["putScore"] -= POINTS[name]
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


def matrix(trace, control, a, b, errors=()):
    """Control, [3a, 3b] and the nine cells; the candidates' traces are the ablated control trace."""
    valid = sorted({r["date"] for r in trace} | {t["date"] for t in control + a + b}
                   | set(day_list("2026-04-01", 3)) | set(day_list("2026-09-01", 3)))
    c = make_run("control", control, valid, trace=trace, errors=errors)
    ka = make_run("3a", a, valid, trace=ablate(trace, "3a"), errors=errors)
    kb = make_run("3b", b, valid, trace=ablate(trace, "3b"), errors=errors)
    cells = [make_run(label, trades, valid, scenario=g, errors=errors)
             for label, trades in (("control", control), ("3a", a), ("3b", b)) for g in CELLS]
    return c, [ka, kb], cells


def failed(checks):
    return [name for name, ok, _ in checks if not ok]


def has_failed(checks, fragment):
    return any(fragment in name for name in failed(checks))


def base_world():
    """Three days, each run consistent with the replay.

    04-10: control CALL at 10:00 with gamma TRUE (3a falls below, enters 10:05 on PUT); 3b identical.
    04-13: control CALL at 10:00 with the call wall (3b falls below, enters PUT at 10:10); 3a identical.
    04-14: control CALL at 10:00 with no ablated rule TRUE: identical in both.
    """
    trace = [row("2026-04-10", "10:00:00", CALL_GAMMA5, "OPEN"),
             row("2026-04-10", "10:05:00", PUT5, "HOLD"),
             row("2026-04-13", "10:00:00", CALL_WALL5, "OPEN"),
             row("2026-04-13", "10:05:00", ("put-above-vwap",), "HOLD"),
             row("2026-04-13", "10:10:00", PUT5, "HOLD"),
             row("2026-04-14", "10:00:00", CALL5, "OPEN")]
    control = [trade("2026-04-10", "10:00:00", "CALL", trace[0]), trade("2026-04-13", "10:00:00", "CALL", trace[2]),
               trade("2026-04-14", "10:00:00", "CALL", trace[5])]
    a = [trade("2026-04-10", "10:05:00", "PUT"), control[1], control[2]]
    b = [control[0], trade("2026-04-13", "10:10:00", "PUT"), control[2]]
    return trace, control, a, b


class UnitTest(unittest.TestCase):
    def setUp(self):
        self.m = load_module()

    def test_constants(self):
        self.assertEqual(self.m.LABELS, ["control", "3a", "3b"])
        self.assertEqual(self.m.EXPECTED_VERSIONS, {"control": 3, "3a": 7, "3b": 8})
        self.assertEqual(self.m.ABLATED, ZEROED)

    def test_label_of(self):
        control = make_run("control", [], [])
        self.assertEqual(self.m.label_of(control, control), "control")
        self.assertEqual(self.m.label_of(make_run("3a", [], []), control), "3a")
        self.assertEqual(self.m.label_of(make_run("3b", [], [], scenario=0.6), control), "3b")
        other = make_run("3a", [], [])
        other["strategy"]["settings"]["points"]["call-add-weak"] = 0
        self.assertEqual(self.m.label_of(other, control), "other")
        half = make_run("control", [], [])
        half["strategy"]["settings"]["points"]["call-short-above-wall"] = 0
        self.assertEqual(self.m.label_of(half, control), "other")

    def test_rule_sides(self):
        sides = self.m.rule_sides(strategy())
        self.assertEqual(sides["call-below-vwap"], "call")
        self.assertEqual(sides["put-short-below-wall"], "put")
        self.assertEqual(sides["positive-gamma"], "both")
        self.assertEqual(len(sides), len(RULES))

    def test_gamma_subtracts_one_from_both_sides(self):
        sides = self.m.rule_sides(strategy())
        r = row("2026-04-10", "10:00:00", CALL_GAMMA5)
        self.assertEqual((r["callScore"], r["putScore"]), (5, 1))
        self.assertEqual(self.m.expected_scores(r, POINTS, ZEROED["3a"], sides), (4, 0))
        self.assertEqual(self.m.expected_scores(r, POINTS, ZEROED["3b"], sides), (5, 1))
        self.assertEqual(self.m.expected_scores(r, POINTS, (), sides), (5, 1))

    def test_both_walls_true_subtract_two_from_each_side(self):
        m = self.m
        sides = m.rule_sides(strategy())
        both = ("call-below-vwap", "call-up-exhaustion", "call-short-above-wall", "call-vix-rising",
                "put-above-vwap", "put-down-exhaustion", "put-short-below-wall", "put-vix-falling")
        r = row("2026-04-10", "10:00:00", both)
        self.assertEqual((r["callScore"], r["putScore"]), (7, 7))
        self.assertEqual(m.expected_scores(r, POINTS, ZEROED["3b"], sides), (5, 5))
        only_call = ("call-below-vwap", "call-up-exhaustion", "call-short-above-wall", "positive-gamma",
                     "put-above-vwap", "put-down-exhaustion", "put-vix-falling", "put-add-strong")
        r2 = row("2026-04-10", "10:00:00", only_call)
        self.assertEqual((r2["callScore"], r2["putScore"]), (7, 7))
        self.assertEqual(m.expected_scores(r2, POINTS, ZEROED["3b"], sides), (5, 7))
        run = make_run("control", [], ["2026-04-10", "2026-04-13"],
                       trace=[r, dict(copy.deepcopy(r2), date="2026-04-13")])
        replay = m.replay_entries(run, ZEROED["3b"])
        self.assertIsNone(replay["2026-04-10"])  # 5 / 5: tie, no entry
        self.assertEqual(replay["2026-04-13"], ("10:00:00", "PUT", 6700.0, 6690.0))
        # version 3 weights: 7 / 7 ties on both days
        self.assertEqual(m.replay_entries(run, ()), {"2026-04-10": None, "2026-04-13": None})

    def test_scores_consistent(self):
        sides = self.m.rule_sides(strategy())
        r = row("2026-04-10", "10:00:00", CALL_GAMMA5)
        self.assertTrue(self.m.scores_consistent(r, POINTS, sides))
        r["putScore"] = 2
        self.assertFalse(self.m.scores_consistent(r, POINTS, sides))

    def test_replay_reproduces_control(self):
        trace, control, _, _ = base_world()
        trace.append(row("2026-04-15", "10:00:00", ("call-below-vwap",)))  # a no-trade day
        valid = ["2026-04-10", "2026-04-13", "2026-04-14", "2026-04-15", "2026-04-16"]
        run = make_run("control", control, valid, trace=trace)
        replay = self.m.replay_entries(run, ())
        expected = {t["date"]: (t["entryTime"], t["side"], t["shortStrike"], t["longStrike"]) for t in control}
        expected.update({"2026-04-15": None, "2026-04-16": None})
        self.assertEqual(replay, expected)

    def test_replay_enters_on_control_hold_row(self):
        for decision, reason in (("HOLD", None), ("NO_TRADE", "MAX_ENTRIES_REACHED"), ("CLOSE", "TAKE_PROFIT")):
            trace = [row("2026-04-10", "10:00:00", CALL_GAMMA5, "OPEN"),
                     row("2026-04-10", "10:05:00", ("call-below-vwap",), "HOLD"),
                     row("2026-04-10", "10:30:00", CALL6, decision, reason),
                     row("2026-04-10", "10:35:00", PUT5, "NO_TRADE", "MAX_ENTRIES_REACHED")]
            run = make_run("control", [trade("2026-04-10", "10:00:00", "CALL")], ["2026-04-10"], trace=trace)
            self.assertEqual(self.m.replay_entries(run, ZEROED["3a"]),
                             {"2026-04-10": ("10:30:00", "CALL", 6900.0, 6910.0)}, decision)
            self.assertEqual(self.m.replay_entries(run, ()), {"2026-04-10": ("10:00:00", "CALL", 6900.0, 6910.0)})

    def test_replay_skips_invalid_rows(self):
        d, e = "2026-04-10", "2026-04-13"
        trace = [row(d, "09:55:00", CALL5),  # before the entry window
                 row(d, "10:00:00", CALL5, walls="MISSING"),
                 row(d, "10:05:00", CALL5, vix="STALE"),
                 row(d, "10:10:00", CALL5 + PUT5),  # tie 5 / 5
                 row(d, "10:15:00", ("call-below-vwap", "call-up-exhaustion")),  # below threshold
                 row(d, "10:20:00", CALL5, call_price=0.05),  # price - slippage <= 0
                 row(d, "10:25:00", CALL5, candidates=False),  # no stored candidate
                 row(d, "10:30:00", PUT5, put_price=None),  # candidate without a price
                 row(d, "10:35:00", PUT5),
                 row(e, "10:00:00", CALL5)]
        run = make_run("control", [], [d, e], trace=trace, errors=[e])
        self.assertEqual(self.m.replay_entries(run, ()), {d: ("10:35:00", "PUT", 6700.0, 6690.0), e: None})
        late = make_run("control", [], [d], trace=[row(d, "15:00:00", PUT5, call_price=0.0),
                                                   row(d, "15:05:00", CALL5)])
        self.assertEqual(self.m.replay_entries(late, ()), {d: ("15:00:00", "PUT", 6700.0, 6690.0)})
        later = make_run("control", [], [d], trace=[row(d, "15:05:00", CALL5)])
        self.assertEqual(self.m.replay_entries(later, ()), {d: None})

    def test_score_mismatches(self):
        trace, control, a, b = base_world()
        c, cands, _ = matrix(trace, control, a, b)
        self.assertEqual(self.m.score_mismatches(c, cands[0], ZEROED["3a"]), [])
        cands[0]["details"]["trace"][0]["callScore"] = 5  # 4 expected
        self.assertEqual(self.m.score_mismatches(c, cands[0], ZEROED["3a"]), ["2026-04-10 10:00:00"])


class ChecksTest(unittest.TestCase):
    def setUp(self):
        self.m = load_module()

    def run_checks(self, *args):
        checks, index = self.m.checks(*args)
        return checks

    def test_base_world_passes(self):
        checks, index = self.m.checks(*matrix(*base_world()))
        self.assertEqual(failed(checks), [])
        self.assertEqual(len(index), 12)
        self.assertEqual(index[("3b", (0.6, 0.6))][0]["strategy"]["version"], 8)

    def test_replay_mismatch_fails_check(self):
        trace, control, a, b = base_world()
        a2 = [trade("2026-04-10", "10:10:00", "PUT")] + a[1:]  # replay says 10:05
        checks = self.run_checks(*matrix(trace, control, a2, b))
        self.assertTrue(has_failed(checks, "3a entries equal the replay"), failed(checks))
        self.assertFalse(has_failed(checks, "3b entries equal the replay"))
        # the control itself must be reproduced
        control2 = [trade("2026-04-10", "10:05:00", "PUT")] + control[1:]
        checks = self.run_checks(*matrix(trace, control2, a, b))
        self.assertTrue(has_failed(checks, "replay with version 3's weights"), failed(checks))

    def test_score_mismatch_with_same_winner_fails(self):
        trace, control, a, b = base_world()
        c, cands, cells = matrix(trace, control, a, b)
        rows = cands[1]["details"]["trace"]
        r = next(x for x in rows if x["date"] == "2026-04-14")  # call 5 expected, still CALL with 6
        r["callScore"] = 6
        checks = self.run_checks(c, cands, cells)
        self.assertEqual(failed(checks), [n for n in failed(checks) if "score check" in n])
        self.assertTrue(has_failed(checks, "3b score check"), failed(checks))

    def test_stored_scores_must_match_weights(self):
        trace, control, a, b = base_world()
        trace.append(row("2026-04-15", "10:00:00", ("call-below-vwap",)))
        trace[-1]["callScore"] = 3
        checks = self.run_checks(*matrix(trace, control, a, b))
        self.assertTrue(has_failed(checks, "stored scores equal the weights"), failed(checks))

    def test_3a_added_or_earlier_trade_fails(self):
        trace, control, a, b = base_world()
        added = a + [trade("2026-04-15", "10:00:00", "CALL")]
        checks = self.run_checks(*matrix(trace, control, added, b))
        self.assertTrue(has_failed(checks, "3a has no trade on a version 3 no-trade date"), failed(checks))
        earlier = copy.deepcopy(a)
        earlier[1]["entryTime"] = "09:55:00"
        checks = self.run_checks(*matrix(trace, control, earlier, b))
        self.assertTrue(has_failed(checks, "3a entry not earlier"), failed(checks))

    def test_3b_added_and_earlier_trade_allowed(self):
        tie = ("call-below-vwap", "call-up-exhaustion", "call-short-above-wall", "positive-gamma",
               "put-above-vwap", "put-down-exhaustion", "put-vix-falling", "put-add-strong")  # 7 / 7
        trace = [row("2026-04-10", "10:00:00", tie),  # 3b: 5 / 7 -> PUT at 10:00
                 row("2026-04-10", "10:05:00", CALL5, "OPEN"),
                 row("2026-04-13", "10:00:00", tie)]  # control never trades; 3b adds a PUT
        control = [trade("2026-04-10", "10:05:00", "CALL", trace[1])]
        a = list(control)  # 3a: 6 / 6 tie at 10:00, identical at 10:05; still a tie on 04-13
        b = [trade("2026-04-10", "10:00:00", "PUT"), trade("2026-04-13", "10:00:00", "PUT")]
        checks = self.run_checks(*matrix(trace, control, a, b))
        self.assertEqual(failed(checks), [])

    def test_3a_trade_without_gamma_must_be_identical(self):
        trace, control, a, b = base_world()
        changed = copy.deepcopy(a)
        changed[2]["entryTime"] = "10:05:00"  # 04-14: no gamma at the version 3 entry step
        checks = self.run_checks(*matrix(trace, control, changed, b))
        self.assertTrue(has_failed(checks, "3a: every version 3 trade without"), failed(checks))
        # 04-10 had gamma TRUE: a later 3a entry there is fine (base world)
        self.assertFalse(has_failed(self.run_checks(*matrix(*base_world())), "3a: every version 3 trade"))

    def test_3b_trade_without_walls_kept_same_or_earlier(self):
        trace, control, a, b = base_world()
        for mutate in (lambda ts: ts.pop(2), lambda ts: ts[2].update(entryTime="10:05:00"),
                       lambda ts: ts.__setitem__(2, trade("2026-04-14", "10:00:00", "PUT"))):  # same time, other side
            b2 = copy.deepcopy(b)
            mutate(b2)
            checks = self.run_checks(*matrix(trace, control, a, b2))
            self.assertTrue(has_failed(checks, "3b: every version 3 trade without"), failed(checks))
        # 04-13 had the call wall TRUE: 3b may be later there (base world); 04-14 earlier would be allowed
        b3 = copy.deepcopy(b)
        b3[2]["entryTime"] = "09:55:00"
        self.assertFalse(has_failed(self.run_checks(*matrix(trace, control, a, b3)), "3b: every version 3 trade"))

    def test_ablated_rules_still_evaluated(self):
        trace, control, a, b = base_world()
        c, cands, cells = matrix(trace, control, a, b)
        del cands[0]["details"]["trace"][1]["ruleResults"]["positive-gamma"]
        checks = self.run_checks(c, cands, cells)
        self.assertTrue(has_failed(checks, "ablated rules are still evaluated"), failed(checks))
        c, cands, cells = matrix(trace, control, a, b)
        cands[1]["details"]["trace"] = []
        checks = self.run_checks(c, cands, cells)
        self.assertTrue(has_failed(checks, "ablated rules are still evaluated"), failed(checks))

    def test_config_differs_only_in_allowed_keys(self):
        world = base_world()
        c, cands, cells = matrix(*world)
        cands[0]["strategy"]["settings"]["points"]["call-add-weak"] = 0  # another weight changed
        checks = self.run_checks(c, cands, cells)
        self.assertTrue(has_failed(checks, "strategy configs equal except"), failed(checks))
        c, cands, cells = matrix(*world)
        cands[1]["strategy"]["version"] = 7
        checks = self.run_checks(c, cands, cells)
        self.assertTrue(has_failed(checks, "version 3 (control), 3a = version 7"), failed(checks))
        c, cands, cells = matrix(*world)
        cells[4]["strategy"]["settings"]["exitBy"] = "15:30"
        checks = self.run_checks(c, cands, cells)
        self.assertTrue(has_failed(checks, "strategy configs equal except"), failed(checks))

    def test_full_matrix_required(self):
        c, cands, cells = matrix(*base_world())
        self.assertTrue(has_failed(self.run_checks(c, cands, cells[:-1]), "run matrix"))
        self.assertTrue(has_failed(self.run_checks(c, cands, cells + [cells[0]]), "run matrix"))
        self.assertTrue(has_failed(self.run_checks(c, cands[:1], cells), "run matrix"))

    def test_pricing_run_must_match_identity(self):
        for mutate in (lambda run: run["details"]["trades"][0].update(shortStrike=6950.0),
                       lambda run: run["details"]["trades"][0].update(entryTime="10:20:00"),
                       lambda run: run["details"]["trades"][0].update(side="PUT"),
                       lambda run: run["details"]["trades"].pop(0)):
            c, cands, cells = matrix(*base_world())
            target = [r for r in cells if r["strategy"]["version"] == 8][1]
            mutate(target)
            target["details"]["days"] = [{"date": d["date"], "opened": d["date"] in
                                          {t["date"] for t in target["details"]["trades"]}}
                                         for d in target["details"]["days"]]
            checks = self.run_checks(c, cands, cells)
            self.assertTrue(has_failed(checks, "matches its identity run"), failed(checks))

    def test_same_valid_dates_required(self):
        c, cands, cells = matrix(*base_world())
        cells[2]["details"]["days"].pop()
        self.assertTrue(has_failed(self.run_checks(c, cands, cells), "same valid dates"))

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

    def test_gate_rule_is_usage_error(self):
        c, cands, cells = matrix(*base_world())
        c["strategy"]["rules"].append({"name": "g", "rule": "In", "params": {}, "action": "GATE"})
        with self.assertRaises(ValueError):
            self.m.checks(c, cands, cells)
        with self.assertRaises(ValueError):
            self.m.replay_entries(c, ())

    def test_replay_settings_are_usage_error(self):
        """The replay assumes no minimum-credit filter, one entry per day and no entry confirmation."""
        for key, value in (("enforceMinCredit", True), ("maxEntriesPerDay", 2), ("entryConfirmationSteps", 2),
                           ("entryConfirmationPreWindow", False)):
            c, cands, cells = matrix(*base_world())
            c["strategy"]["settings"][key] = value
            with self.assertRaises(ValueError, msg=key):
                self.m.checks(c, cands, cells)
            with self.assertRaises(ValueError, msg=key):
                self.m.replay_entries(c, ())
        # the defaults (enforceMinCredit false, maxEntriesPerDay absent = 1) are accepted
        c, cands, cells = matrix(*base_world())
        c["strategy"]["settings"]["enforceMinCredit"] = False
        del c["strategy"]["settings"]["maxEntriesPerDay"]
        self.m.replay_entries(c, ())


# ---------------------------------------------------------------- statistics, criteria and verdicts

DEV = ("2026-04-01", "2026-08-31")
REF = ("2026-09-01", "2026-11-24")


def world(groups, start="2026-04-01", label="3a"):
    """Control and candidate runs from (kind, n, overrides) groups, one day each.

    kind: identical, changed, removed, added or none. Overrides: d60, otm, init, side (control trade) and kd60,
    kotm, kinit, kside, ktime (candidate trade; the default candidate entry is 10:30, so a changed trade differs).
    """
    days = iter(day_list(start, 150))
    c, k, valid = [], [], []
    for kind, n, kw in groups:
        for _ in range(n):
            d = next(days)
            valid.append(d)
            ctrl = trade(d, "10:00:00", kw.get("side", "CALL"), d60=kw.get("d60", 0.8), otm=kw.get("otm", True),
                         init=kw.get("init", 0.7))
            cand = trade(d, kw.get("ktime", "10:30:00"), kw.get("kside", "CALL"), d60=kw.get("kd60", 0.8),
                         otm=kw.get("kotm", True), init=kw.get("kinit", 0.7))
            if kind == "identical":
                c.append(ctrl)
                k.append(copy.deepcopy(ctrl))
            elif kind == "changed":
                c.append(ctrl)
                k.append(cand)
            elif kind == "removed":
                c.append(ctrl)
            elif kind == "added":
                k.append(cand)
    return make_run("control", c, valid), make_run(label, k, valid)


# version 3 near 4/20, candidate 1/15; removed 3/5 near (median 0.3) vs identical 1/10 (median 0.9); 5 changed
# 60-minute pairs, all better; no trade in the money; initial distance 0.7 everywhere
GOOD = [("identical", 1, {"d60": 0.3}), ("identical", 9, {"d60": 0.9}),
        ("removed", 3, {"d60": 0.3}), ("removed", 2, {"d60": 0.6}),
        ("changed", 5, {"d60": 0.8, "kd60": 0.9})]
# GOOD, but every changed trade becomes near: candidate 6/15 > 4/20 (removed still riskier)
NEAR_WORSE = GOOD[:4] + [("changed", 5, {"d60": 0.8, "kd60": 0.3})]
# removed 0/5 vs identical 2/10: removed safer; candidate 2/15 < version 3 4/20
REMOVED_SAFER = [("identical", 2, {"d60": 0.3}), ("identical", 8, {"d60": 0.9}), ("removed", 5, {"d60": 0.9}),
                 ("changed", 2, {"d60": 0.3, "kd60": 0.9}), ("changed", 3, {"d60": 0.8, "kd60": 0.9})]
# removed safer and replacement adverse (changed near 2 -> 3)
BOTH_ADVERSE = REMOVED_SAFER[:4] + [("changed", 3, {"d60": 0.8, "kd60": 0.3})]
# removed 0/5 vs identical 0/10: a tie
TIE = [("identical", 10, {"d60": 0.9}), ("removed", 5, {"d60": 0.9}), ("changed", 5, {"d60": 0.8, "kd60": 0.9})]
# removed 2/5 vs identical 1/10 (riskier) but removed median 1.0 is not lower than identical 0.9
MEDIAN_NOT_LOWER = [("identical", 1, {"d60": 0.3}), ("identical", 9, {"d60": 0.9}), ("removed", 2, {"d60": 0.3}),
                    ("removed", 3, {"d60": 1.0}), ("changed", 5, {"d60": 0.8, "kd60": 0.9})]
# GOOD with only 4 removed trades
FOUR_REMOVED = GOOD[:3] + [("removed", 1, {"d60": 0.6}), GOOD[4]]


def stats_of(m, groups, period="dev", label="3a"):
    start, span = ("2026-04-01", DEV) if period == "dev" else ("2026-09-01", REF)
    c, k = world(groups, start, label)
    return m.period_stats(c, k, span)


class StatsTest(unittest.TestCase):
    def setUp(self):
        self.m = load_module()

    def test_day_classes(self):
        s = stats_of(self.m, [("identical", 1, {}), ("changed", 1, {"ktime": "10:30:00"}),
                              ("changed", 1, {"ktime": "10:00:00", "kside": "PUT"}), ("removed", 1, {}),
                              ("added", 1, {}), ("none", 1, {})])
        self.assertEqual(s["classes"], {"identical": 1, "changed": 2, "removed": 1, "added": 1, "none": 1})
        self.assertEqual(sorted(s["delays"]), [0, 30])
        self.assertEqual(s["changedSides"]["same"], 1)
        self.assertEqual(s["changedSides"]["other"], 1)
        self.assertEqual(s["groups"]["removed"]["n"], 1)
        self.assertEqual(s["groups"]["identical"]["n"], 1)
        self.assertEqual(s["changedPairs"]["60"]["n"], 2)

    def test_groups_and_replacement(self):
        s = stats_of(self.m, GOOD)
        g = s["groups"]
        self.assertEqual((g["removed"]["n"], g["removed"]["observed60"], g["removed"]["near"]), (5, 5, (3, 5)))
        self.assertEqual(g["removed"]["med60"], 0.3)
        self.assertEqual((g["identical"]["near"], g["identical"]["med60"]), ((1, 10), 0.9))
        self.assertEqual(s["removedDirection"], 1)
        self.assertEqual(s["near"], {"control": (4, 20), "candidate": (1, 15)})
        r = stats_of(self.m, BOTH_ADVERSE)["replacement"]
        self.assertEqual((r["candNear"], r["v3Near"], r["addedNear"], r["diff"]), (3, 2, 0, 1))
        added = stats_of(self.m, [("identical", 2, {}), ("added", 2, {"kd60": 0.2})], label="3b")["replacement"]
        self.assertEqual((added["addedNear"], added["diff"]), (2, 2))
        self.assertEqual(stats_of(self.m, TIE)["removedDirection"], 0)
        self.assertEqual(stats_of(self.m, REMOVED_SAFER)["removedDirection"], -1)
        self.assertIsNone(stats_of(self.m, FOUR_REMOVED)["removedDirection"])

    def test_each_criterion(self):
        m = self.m
        crit = lambda groups, n: stats_of(m, groups)["criteria"][n]
        good = stats_of(m, GOOD)["criteria"]
        self.assertTrue(all(good[n]["pass"] for n in range(1, 7)), good)
        # 1: 3/15 equals 4/20 exactly: neither a pass nor a rejection; 4/15 is worse
        equal = GOOD[:4] + [("changed", 2, {"kd60": 0.3}), ("changed", 3, {"kd60": 0.9})]
        s = stats_of(m, equal)
        self.assertEqual(s["near"]["candidate"], (3, 15))
        self.assertFalse(s["criteria"][1]["pass"])
        self.assertFalse(s["criteria"][1]["wrong"])
        worse = GOOD[:4] + [("changed", 3, {"kd60": 0.3}), ("changed", 2, {"kd60": 0.9})]
        self.assertTrue(crit(worse, 1)["wrong"])
        # 2: tie, median not lower, and 4 removed trades all fail
        self.assertFalse(crit(TIE, 2)["pass"])
        self.assertFalse(crit(MEDIAN_NOT_LOWER, 2)["pass"])
        four = crit(FOUR_REMOVED, 2)
        self.assertFalse(four["pass"])
        self.assertIn("4 removed trades with a 60-minute distance (need 5)", four["detail"])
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
        covered = NEAR_WORSE + [("identical", 7, {"d60": 0.9})]
        self.assertEqual(self.verdict(covered)[0], "REJECTED")

    def test_untestable_takes_precedence_over_rejection(self):
        # 5 removed trades, 4 with a 60-minute distance, and a worse candidate near-strike rate
        groups = NEAR_WORSE[:3] + [("removed", 1, {"d60": 0.6}), ("removed", 1, {"d60": None}), NEAR_WORSE[4]]
        s = stats_of(self.m, groups)
        self.assertTrue(s["criteria"][1]["wrong"])
        self.assertEqual(self.verdict(groups),
                         ("INCONCLUSIVE", "step 2: 4 removed trades with a 60-minute distance (need 5)"))

    def test_rejected_when_near_rate_worse(self):
        verdict, step = self.verdict(NEAR_WORSE)
        self.assertEqual(verdict, "REJECTED")
        self.assertIn("step 3", step)
        self.assertIn("6/15", step)

    def test_rejected_when_removed_safer(self):
        verdict, step = self.verdict(REMOVED_SAFER)
        self.assertEqual(verdict, "REJECTED")
        self.assertIn("step 3", step)
        self.assertIn("removed", step)

    def test_criteria_not_all_pass_is_inconclusive(self):
        # criterion 3 fails (3 worse, 2 better); no rejection condition holds
        verdict, step = self.verdict(GOOD[:4] + [("changed", 3, {"kd60": 0.7}), ("changed", 2, {"kd60": 0.9})])
        self.assertEqual(verdict, "INCONCLUSIVE")
        self.assertIn("step 4", step)
        self.assertIn("criterion 3", step)

    def test_pending_when_all_hold_and_reference_agrees(self):
        verdict, step = self.verdict(GOOD, GOOD)
        self.assertEqual(verdict, "PENDING_VALIDATION")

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
        verdict, step = self.verdict(GOOD, REMOVED_SAFER)
        self.assertEqual(verdict, "INCONCLUSIVE")
        self.assertIn("step 6", step)
        self.assertIn("reversal", step)

    def test_reference_too_few_removed_is_inconclusive(self):
        verdict, step = self.verdict(GOOD, FOUR_REMOVED)
        self.assertEqual(verdict, "INCONCLUSIVE")
        self.assertIn("step 6", step)
        self.assertIn("4 removed trades", step)

    def test_reference_median_not_lower_is_inconclusive(self):
        verdict, step = self.verdict(GOOD, MEDIAN_NOT_LOWER)
        self.assertEqual(verdict, "INCONCLUSIVE")
        self.assertIn("step 6", step)
        self.assertIn("median", step)


class EvidenceTest(unittest.TestCase):
    def setUp(self):
        self.m = load_module()

    def test_evidence_source_replacement_only(self):
        dev = stats_of(self.m, NEAR_WORSE)
        self.assertEqual(dev["removedDirection"], 1)
        self.assertGreater(dev["replacement"]["diff"], 0)
        self.assertEqual(self.m.verdict_for(dev, stats_of(self.m, GOOD, "ref"))[0], "REJECTED")
        self.assertEqual(self.m.evidence_source(dev), "replacement")

    def test_evidence_source_replacement_by_pairs(self):
        # no more near-strike trades, but changed 60-minute pairs worse more often than better
        dev = stats_of(self.m, GOOD[:4] + [("changed", 3, {"kd60": 0.7}), ("changed", 2, {"kd60": 0.9})])
        self.assertEqual(dev["replacement"]["diff"], 0)
        self.assertEqual(self.m.evidence_source(dev), "replacement")

    def test_evidence_source_both(self):
        self.assertEqual(self.m.evidence_source(stats_of(self.m, BOTH_ADVERSE)), "both")

    def test_evidence_source_removed(self):
        self.assertEqual(self.m.evidence_source(stats_of(self.m, REMOVED_SAFER)), "removed")

    def test_evidence_source_neither(self):
        self.assertEqual(self.m.evidence_source(stats_of(self.m, GOOD)), "neither")


# ---------------------------------------------------------------- report and CLI

class ReportTest(unittest.TestCase):
    def setUp(self):
        self.m = load_module()

    def test_no_verdict_when_a_check_fails(self):
        c, cands, cells = matrix(*base_world())
        report = self.m.analyse(c, cands, cells[:-1])
        self.assertFalse(report["ok"])
        self.assertIsNone(report["candidates"]["3a"]["verdict"])
        text = self.m.render(report)
        self.assertIn("Checks: FAIL", text)
        self.assertIn("Verdict withheld", text)
        self.assertNotIn("Verdict 3a:", text)

    def test_render_sections(self):
        report = self.m.analyse(*matrix(*base_world()))
        self.assertTrue(report["ok"], [c for c in report["checks"] if not c[1]])
        self.assertEqual(report["candidates"]["3a"]["verdict"], "INCONCLUSIVE")
        text = self.m.render(report)
        for fragment in (
                "## Checks", "| Check | Result | Detail |", "Checks: PASS",
                "# Candidate 3a", "# Candidate 3b",
                "### Development period, 3a", "### Reference period, 3b",
                "| Day class | Days |", "| identical | 2 |", "| changed | 1 |",
                "Removed against identical trades (version 3 outcomes)",
                "Changed trades, paired differences candidate - version 3",
                "Replacement trades:",
                "Rule binding",
                "| 2026-04-10 | changed | 10:00:00 | CALL | 5 | 1 | yes | 10:05:00 PUT |",
                "Direction and strikes", "call / put trades", "side changes", "median initial distance EM",
                "median initial distance points", "median short delta",
                "near-strike trades per valid day", "Entries by time",
                "Fixed-horizon distances", "Full horizon",
                "Simulated P&L, Development period", "a=b=0.6", "a=b=1.0", "a=b=1.2",
                "## Criteria", "(informational", "Reference step 5", "Reference step 6",
                "## Verdicts", "Verdict 3a: INCONCLUSIVE (step 2:", "Evidence source 3a:", "Verdict 3b:"):
            self.assertIn(fragment, text)
        # 3b's rule-binding row shows its own ablated rules
        self.assertIn("call-short-above-wall TRUE", text)
        self.assertIn("| 2026-04-13 | changed | 10:00:00 | CALL | 5 | 0 | yes | no | 10:10:00 PUT |", text)
        # full horizon: median MFE; P&L: expectancy per valid day (development: 3 trades, +30 net, 6 valid days)
        self.assertIn("| Run | horizon breached | median MAE EM | median MFE EM | median min distance EM |", text)
        self.assertIn("| version 3 | 0/3 (0.0 %) | 0.400 | 0.600 | 0.300 | 2.0 |", text)
        self.assertIn("| Stops | Expectancy per valid day |", text)
        self.assertIn("| a=b=0.6 | version 3 | 3 | +30.00 | +10.00 | n/a | 0.0 | 0 | +5.00 |", text)
        self.assertIn("| a=b=1.0 | 3a | 0 | +0.00 | n/a | n/a | 0.0 | 0 | +0.00 |", text)  # reference: 3 valid days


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
        args = ["--control", self.write("c.json", c), "--candidate", self.write("a.json", cands[0]),
                "--candidate", self.write("b.json", cands[1])]
        for i, r in enumerate(cells):
            args += ["--cell", self.write(f"cell{i}.json", r)]
        return args

    def test_cli_exit_codes(self):
        c, cands, cells = matrix(*base_world())
        args = self.files(c, cands, cells)
        days = ["--expect-dev-days", "6", "--expect-ref-days", "3"]
        code, out, _ = self.run_main(args + days)
        self.assertEqual(code, 0, out)
        self.assertIn("Checks: PASS", out)
        self.assertIn("Verdict 3a:", out)
        self.assertIn("Verdict 3b:", out)
        # the default expected day counts (95 and 51) fail on this fixture: exit 1, no verdict
        code, out, _ = self.run_main(args)
        self.assertEqual(code, 1)
        self.assertIn("Checks: FAIL", out)
        self.assertNotIn("Verdict 3a:", out)
        code, out, _ = self.run_main(self.files(c, cands, cells[:-1]) + days)
        self.assertEqual(code, 1)
        # usage and IO errors
        self.assertEqual(self.run_main([])[0], 2)
        self.assertEqual(self.run_main(["--control", args[1]])[0], 2)
        missing = str(Path(self.tmp.name) / "missing.json")
        self.assertEqual(self.run_main(["--control", missing, "--candidate", args[3]])[0], 2)
        bad = self.write("bad.json", {"strategy": {}})
        self.assertEqual(self.run_main(["--control", bad, "--candidate", args[3]])[0], 2)
        self.assertEqual(self.run_main(["--control", args[1], "--candidate", args[3], "--cell", args[1]])[0], 2)
        self.assertEqual(self.run_main(["--control", args[7], "--candidate", args[3]])[0], 2)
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
