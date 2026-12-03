import contextlib
import copy
import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).parent
_spec = importlib.util.spec_from_file_location("e017_trend_continuation", SCRIPTS / "e017-trend-continuation.py")
m = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(m)

VALIDQ = {k: {"status": "VALID"} for k in ("spx", "vix", "add", "walls")}
EM = 50.0
CANDS = {"call": {"direction": "BEAR_CALL", "shortStrike": 6100.0, "longStrike": 6110.0, "price": 1.0},
         "put": {"direction": "BULL_PUT", "shortStrike": 5900.0, "longStrike": 5890.0, "price": 1.0}}
DAY_A, DAY_B = "2026-04-02", "2026-04-03"
CANDLES = {DAY_A: [("09:35", 6000), ("09:40", 6001), ("09:45", 6010), ("09:50", 6012), ("09:55", 6025),
                   ("10:00", 6030)],
           DAY_B: [(t, 6000) for t in ("09:35", "09:40", "09:45", "09:50", "09:55", "10:00")]}


def write_raw(d, candles=None, extra=()):
    for date, bars in (candles or CANDLES).items():
        cs = [{"t": t, "o": c, "h": c + 1, "l": c - 1, "c": c, "vwap": c} for t, c in bars]
        cs += list(extra)
        Path(d, f"{date}.json").write_text(json.dumps({"market_data": {"spx": {"candles_5m": cs}}}), encoding="utf-8")


def row(date, time, call, put, old_call=False, old_put=False, reason="BELOW_THRESHOLD", decision="NO_TRADE"):
    return {"date": date, "time": time, "decision": decision, "reason": reason, "side": None, "candidate": None,
            "callScore": call, "putScore": put, "quality": VALIDQ, "candidates": copy.deepcopy(CANDS),
            "facts": {"emDay": EM},
            "ruleResults": {"call-up-exhaustion": "TRUE" if old_call else "FALSE",
                            "put-down-exhaustion": "TRUE" if old_put else "FALSE"}}


def baseline_trace():
    return [row(DAY_A, "10:00:00", 0, 3), row(DAY_A, "10:05:00", 0, 5, reason=None, decision="OPEN"),
            row(DAY_B, "10:00:00", 0, 5, old_put=True, reason=None, decision="OPEN"),
            row(DAY_B, "10:05:00", 0, 5, reason="MAX_ENTRIES_REACHED")]


def trade(date, time, side, pnl=10.0, d60=1.0):
    c = CANDS[side.lower()]
    return {"date": date, "entryTime": time, "side": side, "shortStrike": c["shortStrike"],
            "longStrike": c["longStrike"], "netPnl": pnl, "distanceAt60mEm": d60, "closeOtm": True,
            "exitReason": "TAKE_PROFIT" if (pnl or 0) > 0 else "STOP_LOSS", "entryFill": 1.0, "exitTime": "11:00:00"}


def run_file(version, trades, trace, start="2026-04-01", end="2026-08-31", scenario=None, cfg=None):
    s = copy.deepcopy(cfg["settings"])
    if scenario:
        s["priceScenario"] = {"entryMultiplier": scenario[0], "markMultiplier": scenario[1]}
        s["trace"] = False
    return {"runId": f"r{version}{scenario}", "startDate": start, "endDate": end,
            "dataDates": sorted({t["date"] for t in trades} | {r["date"] for r in trace}),
            "strategy": dict(copy.deepcopy(cfg), settings=s),
            "manifest": {"engineCommit": "abc", "engineDirty": False, "dataHash": "h",
                         "assumptions": {"pricingHash": "p", "priceScenario": None if not scenario else
                                         {"entryMultiplier": scenario[0], "markMultiplier": scenario[1]}}},
            "details": {"trades": trades, "trace": trace if not scenario else []}}


V3_CFG = {"id": "x", "version": 3, "strategyClass": "C", "dataset": "rawdata",
          "settings": {"scoreThreshold": 5, "slippage": 0.05, "trace": True,
                       "points": {"call-up-exhaustion": 2, "put-down-exhaustion": 2}},
          "rules": [{"name": "call-up-exhaustion", "rule": "All", "params": {}, "action": "SCORE_CALL"},
                    {"name": "put-down-exhaustion", "rule": "All", "params": {}, "action": "SCORE_PUT"}]}
E17_CFG = {"id": "x", "version": 17, "strategyClass": "C", "dataset": "rawdata",
           "settings": {"scoreThreshold": 5, "slippage": 0.05, "trace": True,
                        "points": {"call-down-continuation": 2, "put-up-continuation": 2}},
           "rules": [{"name": "call-down-continuation", "rule": "All", "params": {}, "action": "SCORE_CALL"},
                     {"name": "put-up-continuation", "rule": "All", "params": {}, "action": "SCORE_PUT"}]}
FIXTURE_EXPECTED = {"v3 trades": 2, "E017 trades": 2, "earlier": 1, "earlier, same side": 1, "earlier, other side": 0,
                    "added": 0, "later, same side": 1, "later, other side": 0, "removed": 0, "remove-only changed": 1,
                    "remove-only removed": 0, "remove-only later, same side": 1, "tie breaks": 0,
                    "differs from remove-only": 1, "10:00 steps with the facts": 2, "entry time shifts (min)": [-5, 5],
                    "activations CALL": 0, "activations PUT": 2, "activations at 10:00 CALL": 0,
                    "activations at 10:00 PUT": 1, "activations with the VWAP side": 0}


def java_traces(raw_dir, baseline):
    """The traces a Java run would write: v3 rows with the momentum facts; E016 rows with the new rule results."""
    pv = m.preview(baseline, raw_dir)
    v3, e16 = [], []
    for r in baseline["details"]["trace"]:
        f = pv["stepFacts"].get((r["date"], r["time"]))
        facts = dict(r["facts"], **({} if f is None else dict(zip(m.FACTS, f))))
        v3.append(dict(copy.deepcopy(r), facts=facts))
        e = copy.deepcopy(r)
        e["facts"] = dict(facts)
        old = e.pop("ruleResults")
        e["ruleResults"] = {name: m.expected_rule_result(side, facts) for side, name in m.NEW_RULES.items()}
        e["callScore"], e["putScore"] = m.adjusted_scores(r, facts, "e017")
        del old
        e16.append(e)
    return v3, e16


def matrix(d, e_trades=None, v_trades=None, cell_pnl=None):
    write_raw(d)
    v_trades = v_trades or [trade(DAY_A, "10:05:00", "PUT", 30), trade(DAY_B, "10:00:00", "PUT", -50)]
    e_trades = e_trades or [trade(DAY_A, "10:00:00", "PUT", 40), trade(DAY_B, "10:05:00", "PUT", 20)]
    baseline = run_file(3, v_trades, baseline_trace(), end="2026-11-24", cfg=V3_CFG)
    v3_trace, e16_trace = java_traces(d, baseline)
    runs = {"v3": {None: run_file(3, v_trades, v3_trace, cfg=V3_CFG)},
            "e017": {None: run_file(17, e_trades, e16_trace, cfg=E17_CFG)}}
    for cell in m.CELLS[1:]:
        f = (cell_pnl or {}).get(cell, 1.0)
        scale = lambda ts: [dict(t, netPnl=None if t["netPnl"] is None else t["netPnl"] * f) for t in ts]
        runs["v3"][cell] = run_file(3, scale(v_trades), [], scenario=cell, cfg=V3_CFG)
        runs["e017"][cell] = run_file(17, scale(e_trades), [], scenario=cell, cfg=E17_CFG)
    ids = json.loads(json.dumps(m.preview(baseline, d)["identities"]))
    return runs, ids, baseline


def analyse(d, runs, ids, baseline, **kw):
    return m.analyse(runs, ids, baseline, d, v3_config=V3_CFG, e017_config=E17_CFG,
                     min_changed=kw.get("min_changed", 1), expected=kw.get("expected", FIXTURE_EXPECTED))


# ---------------------------------------------------------------- candles and facts


class CandleTest(unittest.TestCase):

    def test_exact_labels_with_seconds(self):
        with tempfile.TemporaryDirectory() as d:
            write_raw(d, {DAY_A: [("09:35", 6000), ("09:45:30", 6010), ("09:55", 6005)]})
            idx = m.load_exact(d, DAY_A)
            self.assertNotIn(m.sec("09:45:00"), idx)
            self.assertIn(m.sec("09:45:30"), idx)
            self.assertIsNone(m.momentum(idx, m.sec("10:00:00"), EM))

    def test_momentum_values_and_absence(self):
        with tempfile.TemporaryDirectory() as d:
            write_raw(d)
            idx = m.load_exact(d, DAY_A)
            r1, r0, ch, m20 = m.momentum(idx, m.sec("10:00:00"), EM)
            self.assertAlmostEqual(r1, (6025 - 6010) / EM)
            self.assertAlmostEqual(r0, (6010 - 6000) / EM)
            self.assertAlmostEqual(ch, r1 - r0)
            self.assertEqual(m20, (6025.0 - 6000.0) / EM)          # from the outer endpoints directly
            for em in (None, 0.0, -1.0, float("nan"), float("inf")):
                self.assertIsNone(m.momentum(idx, m.sec("10:00:00"), em))
            self.assertIsNone(m.momentum(idx, m.sec("10:07:00"), EM))     # lookup from T

    def test_guard(self):
        with tempfile.TemporaryDirectory() as d:
            write_raw(d, {"2026-09-01": [("09:35", 6000)]})
            with self.assertRaises(m.d10.ReadGuardError):
                m.load_exact(d, "2026-09-01")


class RuleTest(unittest.TestCase):

    def test_rule_boundaries(self):
        f = lambda r0, r1, m20: {"spxMomPrev10mEm": r0, "spxMom10mEm": r1, "spxMom20mEm": m20}
        self.assertTrue(m.new_rule("PUT", f(0.1, 0.13, 0.23)))
        self.assertFalse(m.new_rule("PUT", f(0.1, 0.13, 0.229)))
        self.assertFalse(m.new_rule("PUT", f(0.0, 0.3, 0.3)))
        self.assertFalse(m.new_rule("PUT", f(0.3, 0.0, 0.3)))
        self.assertTrue(m.new_rule("PUT", f(0.08, 0.16, 0.24)))
        self.assertTrue(m.new_rule("CALL", f(-0.1, -0.13, -0.23)))
        self.assertFalse(m.new_rule("CALL", f(-0.1, -0.13, -0.229)))
        self.assertFalse(m.new_rule("CALL", f(0.0, -0.3, -0.3)))
        self.assertFalse(m.new_rule("CALL", f(-0.3, 0.0, -0.3)))
        self.assertFalse(m.new_rule("CALL", {}))
        self.assertEqual(m.expected_rule_result("PUT", {}), "UNKNOWN")

    def test_state_groups_and_sum_check(self):
        self.assertEqual(m.state_group(0.16, 0.08, 1), "previous window with the trend but below 0.16")
        self.assertEqual(m.state_group(0.30, 0.20, 1), "not decelerating")
        self.assertEqual(m.state_group(0.10, 0.20, 1), "stall")
        self.assertIsNone(m.state_group(0.30, -0.05, 1))
        rows = [("up", "stall", 5, 2), ("down", "reversal", 3, 1)]
        self.assertEqual(m.state_sum_problems(rows, 3), [])
        self.assertTrue(m.state_sum_problems(rows, 4))


class PreviewTest(unittest.TestCase):

    def test_preview_counts(self):
        with tempfile.TemporaryDirectory() as d:
            write_raw(d)
            base = run_file(3, [trade(DAY_A, "10:05:00", "PUT"), trade(DAY_B, "10:00:00", "PUT")], baseline_trace(),
                            end="2026-11-24", cfg=V3_CFG)
            pv = m.preview(base, d)
            self.assertTrue(pv["ok"], pv["checks"])
            ids = pv["identities"]
            self.assertEqual(ids["e017"][DAY_A][0], "10:00:00")
            self.assertEqual(ids["remove"][DAY_A][0], "10:05:00")
            self.assertEqual(ids["e017"][DAY_B][0], "10:05:00")
            self.assertEqual(pv["counts"]["earlier"], 1)
            self.assertEqual(pv["counts"]["earlier, same side"], 1)
            self.assertEqual(pv["counts"]["remove-only changed"], 1)
            self.assertEqual((pv["counts"]["activations CALL"], pv["counts"]["activations PUT"]), (0, 2))
            self.assertEqual(m.state_sum_problems(pv["states"], 2), [])


# ---------------------------------------------------------------- full mode


class Raising(dict):
    def __getitem__(self, k):
        if k in ("netPnl", "exitReason", "exitTime", "entryFill", "distanceAt60mEm", "closeOtm"):
            raise AssertionError(f"read {k} before the identity checks")
        return dict.__getitem__(self, k)

    def get(self, k, default=None):
        if k in ("netPnl", "exitReason", "exitTime", "entryFill", "distanceAt60mEm", "closeOtm"):
            raise AssertionError(f"read {k} before the identity checks")
        return dict.get(self, k, default)


class FullTest(unittest.TestCase):

    def test_happy_path_and_decomposition(self):
        with tempfile.TemporaryDirectory() as d:
            runs, ids, base = matrix(d)
            rep = analyse(d, runs, ids, base)
            self.assertTrue(rep["ok"], rep["checks"])
            a = rep["arms"][m.CELLS[0]]
            self.assertEqual((a["v3"]["netPnl"], a["v3 - changed"]["netPnl"], a["E017"]["netPnl"]), (-20.0, 0.0, 60.0))
            cls = {c["class"]: c for c in rep["byClass"][m.CELLS[0]]}
            self.assertEqual((cls["earlier"]["removal"], cls["earlier"]["addition"]), (-30.0, 40.0))
            self.assertEqual(rep["verdict"], "PENDING_VALIDATION")
            text = m.render(rep)
            self.assertIn("remove-only", text)
            self.assertIn("Added trades", text)
            self.assertEqual(m.added_share(0.0, 0.0), "not applicable")
            self.assertEqual(m.added_share(10.0, 40.0), 0.25)

    def test_no_pnl_before_identity(self):
        with tempfile.TemporaryDirectory() as d:
            runs, ids, base = matrix(d)
            runs["e017"][None]["details"]["trades"][0]["entryTime"] = "10:10:00"
            for arm in runs.values():
                for r in arm.values():
                    r["details"]["trades"] = [Raising(t) for t in r["details"]["trades"]]
            rep = analyse(d, runs, ids, base)
            self.assertFalse(rep["ok"])
            self.assertNotIn("arms", rep)

    def test_step_parity_and_alignment(self):
        with tempfile.TemporaryDirectory() as d:
            runs, ids, base = matrix(d)
            runs["v3"][None]["details"]["trace"][0]["callScore"] = 4
            self.assertFalse(analyse(d, runs, ids, base)["ok"])
            runs, ids, base = matrix(d)
            runs["v3"][None]["details"]["trace"].append(copy.deepcopy(runs["v3"][None]["details"]["trace"][0]))
            self.assertFalse(analyse(d, runs, ids, base)["ok"])
            runs, ids, base = matrix(d)
            runs["e017"][None]["details"]["trace"].pop()
            self.assertFalse(analyse(d, runs, ids, base)["ok"])

    def test_fact_parity(self):
        with tempfile.TemporaryDirectory() as d:
            runs, ids, base = matrix(d)
            runs["e017"][None]["details"]["trace"][0]["facts"]["spxMomPrev10mEm"] += 1e-6
            self.assertFalse(analyse(d, runs, ids, base)["ok"])
            runs, ids, base = matrix(d)
            for k in m.FACTS:
                runs["v3"][None]["details"]["trace"][0]["facts"].pop(k, None)
            self.assertFalse(analyse(d, runs, ids, base)["ok"])

    def test_expectation_enforced(self):
        with tempfile.TemporaryDirectory() as d:
            runs, ids, base = matrix(d)
            self.assertFalse(analyse(d, runs, ids, base, expected=dict(FIXTURE_EXPECTED, earlier=2))["ok"])

    def test_unresolved_rules_and_verdicts(self):
        with tempfile.TemporaryDirectory() as d:
            runs, ids, base = matrix(d, e_trades=[trade(DAY_A, "10:00:00", "PUT", None),
                                                  trade(DAY_B, "10:05:00", "PUT", -90)])
            rep = analyse(d, runs, ids, base)
            self.assertIsNone(rep["criteria"][1]["pass"])           # not evaluable
            self.assertEqual(rep["verdict"], "INCONCLUSIVE")       # C7 has an unresolved day; C1 cannot reject
            runs, ids, base = matrix(d, e_trades=[trade(DAY_A, "10:00:00", "PUT", -60),
                                                  trade(DAY_B, "10:05:00", "PUT", -90)])
            self.assertEqual(analyse(d, runs, ids, base)["verdict"], "REJECTED")
            runs, ids, base = matrix(d)
            self.assertEqual(analyse(d, runs, ids, base, min_changed=5)["verdict"], "INSUFFICIENT")
            runs, ids, base = matrix(d, cell_pnl={m.CELLS[1]: -1.0, m.CELLS[2]: -1.0})
            rep = analyse(d, runs, ids, base)
            self.assertFalse(rep["criteria"][2]["pass"])
            self.assertEqual(rep["verdict"], "INCONCLUSIVE")

    def test_c2_ignores_unresolved_cell(self):
        with tempfile.TemporaryDirectory() as d:
            runs, ids, base = matrix(d, cell_pnl={m.CELLS[1]: -1.0})
            runs["e017"][m.CELLS[2]]["details"]["trades"][0]["netPnl"] = None
            self.assertFalse(analyse(d, runs, ids, base)["criteria"][2]["pass"])

    def test_baseline_duplicate_step_fails(self):
        with tempfile.TemporaryDirectory() as d:
            runs, ids, base = matrix(d)
            base["details"]["trace"].append(copy.deepcopy(base["details"]["trace"][0]))
            self.assertFalse(analyse(d, runs, ids, base)["ok"])

    def test_stage2_failure_reads_no_pnl(self):
        with tempfile.TemporaryDirectory() as d:
            runs, ids, base = matrix(d)
            runs["v3"][None]["details"]["trace"][0]["reason"] = "X"
            for arm in runs.values():
                for r in arm.values():
                    r["details"]["trades"] = [Raising(t) for t in r["details"]["trades"]]
            rep = analyse(d, runs, ids, base)
            self.assertFalse(rep["ok"])
            self.assertNotIn("arms", rep)

    def test_verdict_row_3(self):
        with tempfile.TemporaryDirectory() as d:
            # changed days: one better, one worse (C7 not worse-dominated); net P&L lower: C1 fails -> REJECTED (row 3)
            runs, ids, base = matrix(d, e_trades=[trade(DAY_A, "10:00:00", "PUT", 40),
                                                  trade(DAY_B, "10:05:00", "PUT", -200)])
            rep = analyse(d, runs, ids, base)
            self.assertIs(rep["criteria"][1]["pass"], False)
            self.assertIn("better 1, worse 1", rep["criteria"][7]["detail"])
            self.assertEqual(rep["verdict"], "REJECTED")

    def test_outputs_unresolved_list_rule_counts_and_zero(self):
        with tempfile.TemporaryDirectory() as d:
            runs, ids, base = matrix(d, v_trades=[trade(DAY_A, "10:05:00", "PUT", 30),
                                                  trade(DAY_B, "10:00:00", "PUT", -50)])
            runs["v3"][m.CELLS[3]]["details"]["trades"][0]["netPnl"] = None
            rep = analyse(d, runs, ids, base)
            self.assertIn(("v3", m.CELLS[3], DAY_A), [tuple(x[:3]) for x in rep["unresolvedTrades"]])
            self.assertEqual(rep["ruleTrueAt10"], {"call-down-continuation": 0, "put-up-continuation": 1})
            self.assertEqual(rep["tracedStates"], rep["preview"]["states"])
            text = m.render(rep)
            self.assertNotIn("-0.00", text)
            self.assertIn("Unresolved trades", text)

    def test_fractional_second_label_is_not_an_exact_label(self):
        with tempfile.TemporaryDirectory() as d:
            write_raw(d, {DAY_A: [("09:35", 6000), ("09:45:00.5", 6010), ("09:55", 6005)]})
            self.assertIsNone(m.momentum(m.load_exact(d, DAY_A), m.sec("10:00:00"), EM))

    def test_side_switch_marked_in_daily_detail(self):
        self.assertEqual(m.switch_note(["10:30:00", "PUT", 1, 2], ["10:10:00", "CALL", 3, 4]), "side switch")
        self.assertEqual(m.switch_note(["10:30:00", "PUT", 1, 2], ["10:10:00", "PUT", 1, 2]), "")
        self.assertEqual(m.switch_note(None, ["10:10:00", "PUT", 1, 2]), "")
        with tempfile.TemporaryDirectory() as d:
            runs, ids, base = matrix(d)
            self.assertIn("Side", m.render(analyse(d, runs, ids, base)))

    def test_step_parity_compares_other_facts(self):
        with tempfile.TemporaryDirectory() as d:
            runs, ids, base = matrix(d)
            runs["v3"][None]["details"]["trace"][0]["facts"]["emDay"] = EM + 1
            rep = analyse(d, runs, ids, base)
            self.assertFalse(rep["ok"])
            self.assertIn("facts", " ".join(c[2] for c in rep["checks"] if c[1] == "FAIL"))

    def test_fact_parity_on_m20_alone(self):
        with tempfile.TemporaryDirectory() as d:
            runs, ids, base = matrix(d)
            runs["e017"][None]["details"]["trace"][0]["facts"]["spxMom20mEm"] += 1e-6
            rep = analyse(d, runs, ids, base)
            self.assertFalse(rep["ok"])
            failed = [c for c in rep["checks"] if c[1] == "FAIL"]
            self.assertEqual(len(failed), 1)
            self.assertIn("four momentum facts in the E017", failed[0][0])

    def test_step_parity_extra_fact_key(self):
        with tempfile.TemporaryDirectory() as d:
            runs, ids, base = matrix(d)
            runs["v3"][None]["details"]["trace"][0]["facts"]["someNewFact"] = 1.0
            rep = analyse(d, runs, ids, base)
            self.assertFalse(rep["ok"])
            self.assertIn("facts", " ".join(c[2] for c in rep["checks"] if c[1] == "FAIL"))

    def test_earlier_split_reported(self):
        with tempfile.TemporaryDirectory() as d:
            runs, ids, base = matrix(d)
            rep = analyse(d, runs, ids, base)
            split = {r["group"]: r for r in rep["earlierSplit"][m.CELLS[0]]}
            self.assertEqual(split["earlier, same side"]["days"], 1)
            self.assertEqual(split["earlier, other side"]["days"], 0)
            self.assertIn("earlier, same side", m.render(rep))

    def test_activation_expectation_enforced(self):
        with tempfile.TemporaryDirectory() as d:
            runs, ids, base = matrix(d)
            bad = dict(FIXTURE_EXPECTED, **{"activations PUT": 3})
            self.assertFalse(analyse(d, runs, ids, base, expected=bad)["ok"])

    def test_cli(self):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(m.main(["--help"]), 0)
            self.assertEqual(m.main(["--preview"]), 2)


if __name__ == "__main__":
    unittest.main()
