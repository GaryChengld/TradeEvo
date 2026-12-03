import contextlib
import copy
import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).parent
_spec = importlib.util.spec_from_file_location("e015_cross_divergence", SCRIPTS / "e015-cross-divergence.py")
m = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(m)

VALIDQ = {k: {"status": "VALID"} for k in ("spx", "vix", "add", "walls")}
V3_SETTINGS = {"scoreThreshold": 5, "slippage": 0.05, "trace": True, "points": {"a": 5}}
V3_RULES = [{"name": "a", "rule": "Compare", "params": {}, "action": "SCORE_PUT"}]


def cands(price=1.0):
    return {"call": {"direction": "BEAR_CALL", "shortStrike": 6100.0, "longStrike": 6110.0, "price": price},
            "put": {"direction": "BULL_PUT", "shortStrike": 5900.0, "longStrike": 5890.0, "price": price}}


def step(date, time, call, put, vix15=None, add15=None, reason="BELOW_THRESHOLD", quality=None, price=1.0):
    facts = {}
    if vix15 is not None:
        facts["vixChange15mPct"] = vix15
    if add15 is not None:
        facts["addChange15m"] = add15
    return {"date": date, "time": time, "decision": "NO_TRADE", "reason": reason, "callScore": call,
            "putScore": put, "quality": quality or VALIDQ, "facts": facts, "candidates": cands(price)}


def trade(date, time, side, pnl=10.0, d60=1.0, short=None):
    short = short or (5900.0 if side == "PUT" else 6100.0)
    return {"date": date, "entryTime": time, "side": side, "shortStrike": short,
            "longStrike": short - 10 if side == "PUT" else short + 10, "netPnl": pnl, "distanceAt60mEm": d60,
            "exitReason": "TAKE_PROFIT" if (pnl or 0) > 0 else "STOP_LOSS", "entryFill": 1.0,
            "exitTime": "11:00:00"}


# ---------------------------------------------------------------- Task 2: veto and replay


class VetoTest(unittest.TestCase):

    def test_strict_and_missing(self):
        self.assertTrue(m.veto("PUT", {"vixChange15mPct": 0.1, "addChange15m": -1}))
        self.assertFalse(m.veto("PUT", {"vixChange15mPct": 0.0, "addChange15m": -1}))
        self.assertFalse(m.veto("PUT", {"vixChange15mPct": 0.1, "addChange15m": 0}))
        self.assertFalse(m.veto("PUT", {"addChange15m": -1}))
        self.assertTrue(m.veto("CALL", {"vixChange15mPct": -0.1, "addChange15m": 1}))
        self.assertFalse(m.veto("CALL", {"vixChange15mPct": 0.1, "addChange15m": -1}))


class ReplayTest(unittest.TestCase):

    def test_unvetoed_day_equals_v3(self):
        rows = [step("d", "10:00:00", 0, 3), step("d", "10:05:00", 0, 6, reason=None)]
        e = m.replay_day(rows, 5, 0.05, use_veto=True)
        self.assertEqual((e["time"], e["side"], e["shortStrike"]), ("10:05:00", "PUT", 5900.0))

    def test_vetoed_step_falls_through_to_later(self):
        rows = [step("d", "10:00:00", 0, 6, vix15=0.2, add15=-5), step("d", "10:05:00", 0, 6, vix15=-0.1, add15=-5)]
        e = m.replay_day(rows, 5, 0.05, use_veto=True)
        self.assertEqual((e["time"], e["side"]), ("10:05:00", "PUT"))
        self.assertEqual(m.replay_day(rows, 5, 0.05, use_veto=False)["time"], "10:00:00")

    def test_other_side_at_same_step(self):
        rows = [step("d", "10:00:00", 5, 6, vix15=0.2, add15=-5)]
        e = m.replay_day(rows, 5, 0.05, use_veto=True)
        self.assertEqual((e["time"], e["side"]), ("10:00:00", "CALL"))

    def test_tie_break_flagged(self):
        rows = [step("d", "10:00:00", 6, 6, vix15=0.2, add15=-5, reason="TIED_SCORES")]
        e = m.replay_day(rows, 5, 0.05, use_veto=True)
        self.assertEqual(e["side"], "CALL")
        self.assertTrue(e["tieBreak"])
        self.assertIsNone(m.replay_day(rows, 5, 0.05, use_veto=False))

    def test_data_window_and_price(self):
        q = dict(VALIDQ, walls={"status": "MISSING"})
        rows = [step("d", "09:55:00", 0, 6, reason="OUTSIDE_ENTRY_WINDOW"),
                step("d", "10:00:00", 0, 6, quality=q, reason="DATA_INSUFFICIENT: walls=MISSING"),
                step("d", "10:05:00", 0, 6, price=0.05), step("d", "10:10:00", 0, 6, reason=None),
                step("d", "15:05:00", 0, 6, reason="OUTSIDE_ENTRY_WINDOW")]
        self.assertEqual(m.replay_day(rows, 5, 0.05, use_veto=False)["time"], "10:10:00")

    def test_data_error_day(self):
        rows = [step("d", "10:00:00", 0, 6, reason="DATA_ERROR: bad file")]
        self.assertIsNone(m.replay_day(rows, 5, 0.05, use_veto=False))


def run_file(version, trades, trace=None, start="2026-04-01", end="2026-08-31", scenario=None, settings=None,
             rules=None, commit="abc1234"):
    s = copy.deepcopy(settings or V3_SETTINGS)
    if scenario:
        s["priceScenario"] = {"entryMultiplier": scenario[0], "markMultiplier": scenario[1]}
        s["trace"] = False
    return {"runId": f"r{version}{scenario}", "startDate": start, "endDate": end,
            "dataDates": sorted({t["date"] for t in trades} | {r["date"] for r in (trace or [])}),
            "strategy": {"id": "x", "version": version, "settings": s, "rules": copy.deepcopy(rules or V3_RULES)},
            "manifest": {"engineCommit": commit, "engineDirty": False, "dataHash": "h",
                         "assumptions": {"pricingHash": "p", "priceScenario": None if not scenario else
                                         {"entryMultiplier": scenario[0], "markMultiplier": scenario[1]}}},
            "details": {"trades": trades, "trace": trace or []}}


class PreviewTest(unittest.TestCase):

    def test_preview_counts_and_identities(self):
        trace = [step("2026-04-02", "10:00:00", 0, 6, vix15=0.2, add15=-5, reason=None),
                 step("2026-04-02", "10:05:00", 0, 6),
                 step("2026-04-03", "10:00:00", 0, 6, reason=None),
                 step("2026-09-02", "10:00:00", 0, 6, reason=None)]          # reference: ignored
        trace[0]["decision"] = "OPEN"
        trace[2]["decision"] = "OPEN"
        base = run_file(3, [trade("2026-04-02", "10:00:00", "PUT"), trade("2026-04-03", "10:00:00", "PUT"),
                            trade("2026-09-02", "10:00:00", "PUT")], trace, end="2026-11-24")
        rep = m.preview(base)
        self.assertTrue(rep["ok"], rep["checks"])
        self.assertEqual(rep["counts"]["v3 trades"], 2)
        self.assertEqual(rep["counts"]["vetoed v3 entry steps"], 1)
        self.assertEqual(rep["counts"]["later, same side"], 1)
        self.assertEqual(rep["identities"]["e015"]["2026-04-02"][0], "10:05:00")
        self.assertNotIn("2026-09-02", rep["identities"]["v3"])


# ---------------------------------------------------------------- Task 3: identity gate, scoring, verdict


class Raising(dict):
    """A trade whose P&L fields raise when read (the identity stage must not touch them)."""

    def __getitem__(self, k):
        if k not in m.IDENTITY_KEYS:
            raise AssertionError(f"identity stage read {k}")
        return dict.__getitem__(self, k)

    def get(self, k, default=None):
        if k not in m.IDENTITY_KEYS:
            raise AssertionError(f"identity stage read {k}")
        return dict.get(self, k, default)


class IdentityTest(unittest.TestCase):

    def test_identity_reads_no_pnl(self):
        a = [Raising(trade("2026-04-02", "10:00:00", "PUT"))]
        ids = m.identities(a)
        self.assertEqual(ids["2026-04-02"], ["10:00:00", "PUT", 5900.0, 5890.0])

    def test_compare_identities(self):
        exp = {"2026-04-02": ["10:00:00", "PUT", 5900.0, 5890.0], "2026-04-03": None}
        self.assertEqual(m.compare_identities(exp, {"2026-04-02": ["10:00:00", "PUT", 5900.0, 5890.0]}, "x"), [])
        problems = m.compare_identities(exp, {"2026-04-02": ["10:05:00", "PUT", 5900.0, 5890.0]}, "x")
        self.assertIn("2026-04-02", problems[0])


def matrix(e_trades=None, v_trades=None, cell_pnl=None, **kw):
    v_trades = v_trades or [trade("2026-04-02", "10:00:00", "PUT", -50), trade("2026-04-03", "10:00:00", "PUT", 20)]
    e_trades = e_trades or [trade("2026-04-02", "10:05:00", "PUT", 30), trade("2026-04-03", "10:00:00", "PUT", 20)]
    trace = [step("2026-04-02", "10:00:00", 0, 6, vix15=0.2, add15=-5, reason=None),
             step("2026-04-02", "10:05:00", 0, 6, reason="MAX_ENTRIES_REACHED"),
             step("2026-04-03", "10:00:00", 0, 6, reason=None)]
    e_trace = copy.deepcopy(trace)
    e_trace[0]["putScore"] = -4
    e_trace[0]["ruleResults"] = {"put-cross-divergence": "TRUE", "call-cross-divergence": "FALSE"}
    e_rules = V3_RULES + [{"name": n, "rule": "All", "params": {}, "action": a}
                          for n, a in (("put-cross-divergence", "SCORE_PUT"), ("call-cross-divergence", "SCORE_CALL"))]
    e_settings = copy.deepcopy(V3_SETTINGS)
    e_settings["points"].update({"put-cross-divergence": -10, "call-cross-divergence": -10})
    runs = {"v3": {None: run_file(3, v_trades, trace)}, "e015": {None: run_file(15, e_trades, e_trace, settings=e_settings,
                                                                                  rules=e_rules)}}
    for cell in m.CELLS[1:]:
        f = (cell_pnl or {}).get(cell, 1.0)
        runs["v3"][cell] = run_file(3, [dict(t, netPnl=None if t["netPnl"] is None else t["netPnl"] * f) for t in v_trades], scenario=cell)
        runs["e015"][cell] = run_file(15, [dict(t, netPnl=None if t["netPnl"] is None else t["netPnl"] * f) for t in e_trades], scenario=cell,
                                      settings=e_settings, rules=e_rules)
    baseline = run_file(3, v_trades, trace, end="2026-11-24")
    preview_ids = json.loads(json.dumps(m.preview(baseline)["identities"]))
    return runs, preview_ids, baseline


FIXTURE_EXPECTED = {"trades": 2, "changed": 1, "same side": 1, "other side": 0, "added": 0, "earlier": 0,
                    "tie breaks": 0, "delay": (5, 20)}


class ScoringTest(unittest.TestCase):

    def analyse(self, runs, preview_ids, baseline, **kw):
        return m.analyse(runs, preview_ids, baseline, v3_config=runs["v3"][None]["strategy"],
                         e015_config=runs["e015"][None]["strategy"], min_changed=kw.get("min_changed", 1),
                         expected=kw.get("expected", FIXTURE_EXPECTED))

    def test_identity_failure_stops_before_pnl(self):
        runs, ids, base = matrix()
        ids["e015"]["2026-04-02"] = ["10:10:00", "PUT", 5900.0, 5890.0]
        rep = self.analyse(runs, ids, base)
        self.assertFalse(rep["ok"])
        self.assertNotIn("arms", rep)
        self.assertNotIn("netPnl", m.render(rep))

    def test_preview_is_regenerated_and_expectation_enforced(self):
        runs, ids, base = matrix()
        rep = self.analyse(runs, ids, base, expected=dict(FIXTURE_EXPECTED, trades=3))
        self.assertFalse(rep["ok"])
        self.assertNotIn("arms", rep)
        runs, ids, base = matrix()
        rep = self.analyse(runs, ids, base, expected=dict(FIXTURE_EXPECTED, delay=(10, 20)))
        self.assertFalse(rep["ok"])

    def test_base_runs_need_a_trace_and_a_clean_flag(self):
        runs, ids, base = matrix()
        runs["v3"][None]["details"]["trace"] = []
        self.assertFalse(self.analyse(runs, ids, base)["ok"])
        runs, ids, base = matrix()
        runs["e015"][None]["details"]["trace"] = []
        self.assertFalse(self.analyse(runs, ids, base)["ok"])
        runs, ids, base = matrix()
        del runs["e015"][m.CELLS[2]]["manifest"]["engineDirty"]
        self.assertFalse(self.analyse(runs, ids, base)["ok"])

    def test_outputs_tie_breaks_itm_and_ten(self):
        runs, ids, base = matrix()
        rep = self.analyse(runs, ids, base)
        self.assertEqual(rep["tieBreaks"], [])
        self.assertEqual(rep["vetoedDates"], ["2026-04-02"])
        self.assertIn("itm", rep["guards"])
        self.assertEqual(rep["entriesAt10"], {"v3": 2, "E015": 1})
        text = m.render(rep)
        self.assertIn("Tie breaks", text)
        self.assertIn("in the money at the close", text)

    def test_criterion_7_needs_observations(self):
        runs, ids, base = matrix(e_trades=[trade("2026-04-02", "10:05:00", "PUT", 30, d60=None),
                                           trade("2026-04-03", "10:00:00", "PUT", 20, d60=None)],
                                 v_trades=[trade("2026-04-02", "10:00:00", "PUT", -50, d60=None),
                                           trade("2026-04-03", "10:00:00", "PUT", 20, d60=None)])
        self.assertFalse(self.analyse(runs, ids, base)["criteria"][7]["pass"])

    def test_cell_mismatch_and_dates_and_config(self):
        runs, ids, base = matrix()
        runs["e015"][m.CELLS[1]]["details"]["trades"][0]["entryTime"] = "10:10:00"
        self.assertFalse(self.analyse(runs, ids, base)["ok"])
        runs, ids, base = matrix()
        runs["v3"][m.CELLS[2]]["endDate"] = "2026-09-30"
        self.assertFalse(self.analyse(runs, ids, base)["ok"])
        runs, ids, base = matrix()
        runs["e015"][m.CELLS[3]]["strategy"]["settings"]["slippage"] = 0.1
        self.assertFalse(self.analyse(runs, ids, base)["ok"])

    def test_decomposition_and_metrics(self):
        runs, ids, base = matrix()
        rep = self.analyse(runs, ids, base)
        self.assertTrue(rep["ok"], rep["checks"])
        arms = rep["arms"][m.CELLS[0]]
        self.assertEqual(arms["v3"]["netPnl"], -30.0)
        self.assertEqual(arms["v3 - vetoed"]["netPnl"], 20.0)
        self.assertEqual(arms["v3 - vetoed"]["trades"], 1)
        self.assertEqual(arms["E015"]["netPnl"], 50.0)
        self.assertEqual(rep["changed"][0]["date"], "2026-04-02")

    def test_day_pnl_zero_and_unresolved(self):
        self.assertEqual(m.day_pnl([], "2026-04-02"), 0.0)
        self.assertIsNone(m.day_pnl([trade("2026-04-02", "10:00:00", "PUT", None)], "2026-04-02"))
        runs, ids, base = matrix(e_trades=[trade("2026-04-02", "10:05:00", "PUT", None),
                                           trade("2026-04-03", "10:00:00", "PUT", 20)])
        rep = self.analyse(runs, ids, base)
        c6 = rep["criteria"][6]
        self.assertFalse(c6["pass"])
        self.assertIn("unresolved", c6["detail"])

    def test_missing_60_blocks_criterion_7(self):
        runs, ids, base = matrix(e_trades=[trade("2026-04-02", "10:05:00", "PUT", 30, d60=None),
                                           trade("2026-04-03", "10:00:00", "PUT", 20)])
        rep = self.analyse(runs, ids, base)
        self.assertFalse(rep["criteria"][7]["pass"])
        self.assertEqual(rep["verdict"], "INCONCLUSIVE")

    def test_verdicts(self):
        runs, ids, base = matrix()
        self.assertEqual(self.analyse(runs, ids, base)["verdict"], "PENDING_VALIDATION")
        self.assertEqual(self.analyse(runs, ids, base, min_changed=5)["verdict"], "INSUFFICIENT")
        runs, ids, base = matrix(e_trades=[trade("2026-04-02", "10:05:00", "PUT", -80),
                                           trade("2026-04-03", "10:00:00", "PUT", 20)])
        self.assertEqual(self.analyse(runs, ids, base)["verdict"], "REJECTED")
        runs, ids, base = matrix(cell_pnl={m.CELLS[1]: -1.0, m.CELLS[2]: -1.0})
        rep = self.analyse(runs, ids, base)
        self.assertFalse(rep["criteria"][2]["pass"])
        self.assertEqual(rep["verdict"], "INCONCLUSIVE")

    def test_metrics(self):
        t = [trade("d1", "10:00:00", "PUT", 10), trade("d2", "10:00:00", "CALL", -30),
             trade("d3", "10:00:00", "PUT", -5), trade("d4", "10:00:00", "PUT", 40)]
        x = m.metrics(t)
        self.assertEqual((x["trades"], x["netPnl"], x["winRate"]), (4, 15.0, 0.5))
        self.assertEqual((x["avgWin"], x["avgLoss"]), (25.0, -17.5))
        self.assertAlmostEqual(x["profitFactor"], 50 / 35)
        self.assertEqual((x["maxDrawdown"], x["maxLosingStreak"]), (35.0, 2))


class AcceptanceTest(unittest.TestCase):

    def analyse(self, runs, ids, base):
        return ScoringTest.analyse(self, runs, ids, base)

    def test_duplicate_dates_rejected(self):
        with self.assertRaises(m.DuplicateDateError):
            m.identities([trade("2026-04-02", "10:00:00", "PUT"), trade("2026-04-02", "11:00:00", "CALL")])
        runs, ids, base = matrix()
        cell = runs["e015"][m.CELLS[1]]["details"]["trades"]
        cell.append(dict(cell[1], entryTime="12:00:00"))
        rep = self.analyse(runs, ids, base)
        self.assertFalse(rep["ok"])
        self.assertNotIn("arms", rep)
        self.assertIn("duplicate", m.render(rep))

    def test_date_boundaries_of_new_runs(self):
        for mutate in (lambda r: r["dataDates"].append("2026-09-01"),
                       lambda r: r["dataDates"].clear(),
                       lambda r: r["details"]["trace"].append(dict(r["details"]["trace"][0], date="2026-09-01")),
                       lambda r: r["details"]["trades"].append(dict(r["details"]["trades"][0], date="2026-03-31"))):
            runs, ids, base = matrix()
            mutate(runs["v3"][None])
            rep = self.analyse(runs, ids, base)
            self.assertFalse(rep["ok"])
            self.assertNotIn("arms", rep)

    def test_unchanged_days_must_match_before_decomposition(self):
        for field, value in (("netPnl", 25.0), ("exitTime", "12:00:00"), ("exitReason", "TIME"), ("entryFill", 0.9)):
            runs, ids, base = matrix()
            runs["e015"][m.CELLS[2]]["details"]["trades"][1][field] = value      # 2026-04-03, unchanged day
            rep = self.analyse(runs, ids, base)
            self.assertFalse(rep["ok"], field)
            self.assertNotIn("arms", rep)
            self.assertIn("unchanged", m.render(rep))
        runs, ids, base = matrix()
        rep = self.analyse(runs, ids, base)
        self.assertTrue(rep["ok"], rep["checks"])


class CliTest(unittest.TestCase):

    def test_exit_codes(self):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(m.main(["--help"]), 0)
            self.assertEqual(m.main(["--preview"]), 2)
            with tempfile.TemporaryDirectory() as d:
                self.assertEqual(m.main(["--preview", "--control", str(Path(d, "none.json")),
                                         "--identities-out", str(Path(d, "ids.json"))]), 2)


if __name__ == "__main__":
    unittest.main()
