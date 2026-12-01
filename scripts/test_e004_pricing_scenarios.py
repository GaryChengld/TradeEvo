import contextlib
import copy
import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).parent / "e004-pricing-scenarios.py"
GRID = [0.6, 0.8, 1.0, 1.2]
CELLS = [(a, b) for a in GRID for b in GRID]


def load_module():
    spec = importlib.util.spec_from_file_location("e004_pricing_scenarios", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def trade(date="2026-04-01", time="10:00:00", side="CALL", price=1.0, a=1.0, reason="TAKE_PROFIT",
          pnl=10.0, close_dist=20.0, breached=False, close_otm=True, score=5, rules=None):
    """Width 10 spread; the entry fill follows the entry multiplier a, slippage 0.05."""
    short, long_ = (6800.0, 6810.0) if side == "CALL" else (6800.0, 6790.0)
    return {
        "date": date, "side": side, "entryTime": time, "shortStrike": short, "longStrike": long_,
        "entryPrice": price, "entryFill": min(10, a * price) - 0.05, "exitReason": reason,
        "exitFill": 0.1, "netPnl": pnl, "callScore": score if side == "CALL" else 1,
        "putScore": score if side == "PUT" else 1, "horizonBreached": breached,
        "closeOtm": close_otm, "closeDistancePts": close_dist,
        "ruleResults": rules or {"call-short-above-wall": "FALSE", "put-short-below-wall": "FALSE",
                                 "positive-gamma": "FALSE"},
    }


def make_run(trades, scenario=None, commit="c1", dirty=False, data="d1", pricing="p1", commission=0):
    assumptions = {"pricingHash": pricing, "commission": commission}
    if scenario is not None:
        assumptions["priceScenario"] = {"entryMultiplier": scenario[0], "markMultiplier": scenario[1]}
    settings = {"stopLossMultiple": 2.0, "takeProfitFraction": 0.25, "exitBy": "15:45", "trace": scenario is None}
    if scenario is not None:
        settings["priceScenario"] = {"entryMultiplier": scenario[0], "markMultiplier": scenario[1]}
    return {"strategy": {"id": "s", "version": 3, "settings": settings,
                         "rules": [{"name": "r1", "rule": "Compare", "params": {"value": 0}}]},
            "manifest": {"engineCommit": commit, "engineDirty": dirty, "dataHash": data,
                         "assumptions": assumptions},
            "details": {"trades": copy.deepcopy(trades), "days": [{}] * 10}}


def base_trades(a=1.0):
    return [
        trade("2026-04-01", "10:00:00", "CALL", 1.0, a, "STOP_LOSS", -100.0, 20.0, True, True),
        trade("2026-04-02", "10:05:00", "PUT", 1.0, a, "TAKE_PROFIT", 30.0, 20.0),
        trade("2026-09-01", "10:10:00", "CALL", 1.0, a, "TAKE_PROFIT", 40.0, 20.0),
    ]


def grid_runs(trades_for=lambda a, b: base_trades(a)):
    control = make_run(base_trades(1.0))
    cells = [make_run(trades_for(a, b), scenario=(a, b)) for a, b in CELLS]
    return control, cells


def check_map(report):
    return {name: ok for name, ok, _ in report["checks"]}


class AcceptanceChecksTest(unittest.TestCase):
    def setUp(self):
        self.m = load_module()

    def test_clean_grid_passes(self):
        control, cells = grid_runs()
        report = self.m.analyse(control, cells)
        failed = [c for c in report["checks"] if not c[1]]
        # the a = 0.6 value (+7.05) does not hold for this fixture, everything else does
        self.assertEqual([c[0] for c in failed], ["hold-to-close at a = 0.6 is 7.05"])

    def test_entry_difference_fails(self):
        control, cells = grid_runs()
        cells[5]["details"]["trades"][1]["shortStrike"] = 6805.0
        report = self.m.analyse(control, cells)
        self.assertFalse(check_map(report)["entries equal the control in every cell"])

    def test_identity_cell_must_equal_control(self):
        control, cells = grid_runs()
        identity = [c for c in cells if c["manifest"]["assumptions"]["priceScenario"]
                    == {"entryMultiplier": 1.0, "markMultiplier": 1.0}][0]
        identity["details"]["trades"][0]["netPnl"] = -99.0
        report = self.m.analyse(control, cells)
        self.assertFalse(check_map(report)["(1.0, 1.0) cell equals the control trade for trade"])

    def test_missing_or_duplicate_cell_fails(self):
        control, cells = grid_runs()
        missing = self.m.analyse(control, cells[:-1])
        self.assertFalse(check_map(missing)["exactly the 16 grid cells, no duplicates"])
        duplicate = self.m.analyse(control, cells[:-1] + [copy.deepcopy(cells[0])])
        self.assertFalse(check_map(duplicate)["exactly the 16 grid cells, no duplicates"])

    def test_different_commit_or_dirty_fails(self):
        control, cells = grid_runs()
        cells[3]["manifest"]["engineCommit"] = "other"
        self.assertFalse(check_map(self.m.analyse(control, cells))["same engine commit in all runs"])
        control, cells = grid_runs()
        cells[3]["manifest"]["engineDirty"] = True
        self.assertFalse(check_map(self.m.analyse(control, cells))["all runs from a clean tree"])
        control, cells = grid_runs()
        cells[3]["manifest"]["dataHash"] = "x"
        self.assertFalse(check_map(self.m.analyse(control, cells))["same data hash in all runs"])
        control, cells = grid_runs()
        cells[3]["manifest"]["assumptions"]["pricingHash"] = "x"
        self.assertFalse(check_map(self.m.analyse(control, cells))["same pricing hash in all runs"])

    def test_strategy_config_must_match_except_trace_and_scenario(self):
        name = "same strategy config"
        control, cells = grid_runs()
        self.assertTrue(check_map(self.m.analyse(control, cells))[name])  # trace/priceScenario differ only
        cells[2]["strategy"]["settings"]["stopLossMultiple"] = 3.0
        self.assertFalse(check_map(self.m.analyse(control, cells))[name])
        control, cells = grid_runs()
        cells[7]["strategy"]["rules"][0]["params"]["value"] = 1
        self.assertFalse(check_map(self.m.analyse(control, cells))[name])
        control, cells = grid_runs()
        del cells[0]["strategy"]
        self.assertFalse(check_map(self.m.analyse(control, cells))[name])

    def test_scores_and_rule_results_are_compared_with_the_control(self):
        key = "entries equal the control in every cell"
        for field, value in [("callScore", 9), ("ruleResults", {"positive-gamma": "TRUE"})]:
            control, cells = grid_runs()
            cells[4]["details"]["trades"][0][field] = value
            self.assertFalse(check_map(self.m.analyse(control, cells))[key], field)

    def test_null_pnl_or_close_distance_fails_clearly(self):
        for field in ["netPnl", "closeDistancePts"]:
            control, cells = grid_runs()
            cells[3]["details"]["trades"][1][field] = None
            report = self.m.analyse(control, cells)
            failed = [c for c in report["checks"] if not c[1] and "netPnl" in c[0]]
            self.assertEqual(len(failed), 1, field)
            self.assertIn("2026-04-02", failed[0][2])
            self.assertIn("PASS", "PASS" + self.m.render(report))  # rendering must not crash

    def test_missing_hashes_or_commit_fail(self):
        for where, name, check in [("assumptions", "pricingHash", "same pricing hash in all runs"),
                                   ("manifest", "dataHash", "same data hash in all runs"),
                                   ("manifest", "engineCommit", "same engine commit in all runs")]:
            control, cells = grid_runs()
            for run in [control] + cells:
                holder = run["manifest"] if where == "manifest" else run["manifest"]["assumptions"]
                holder.pop(name)
            self.assertFalse(check_map(self.m.analyse(control, cells))[check], name)

    def test_hold_to_close_rounded_once(self):
        # one trade: (0.6 * 1.0 - 0.05 - 0.479482) * 100 = 7.0518 -> 7.05
        def trades_for(a, b):
            return [trade(a=a, close_dist=-0.479482)]
        control, cells = grid_runs(trades_for)
        control["details"]["trades"] = trades_for(1.0, 1.0)
        report = self.m.analyse(control, cells)
        self.assertEqual(report["holdAll"][(0.6, 1.0)], 7.05)
        self.assertTrue(check_map(report)["hold-to-close at a = 0.6 is 7.05"])
        self.assertTrue(check_map(report)["hold-to-close equal across b for each a"])

    def test_hold_to_close_independent_of_mark_multiplier(self):
        def trades_for(a, b):
            ts = base_trades(a)
            ts[0]["netPnl"] = -100.0 * b  # exits (and so actual P&L) may differ with b
            return ts
        control, cells = grid_runs(trades_for)
        control["details"]["trades"] = trades_for(1.0, 1.0)
        self.assertTrue(check_map(self.m.analyse(control, cells))["hold-to-close equal across b for each a"])
        # a hold-to-close that changes with b is flagged
        cells[1]["details"]["trades"][2]["closeDistancePts"] = -3.0
        self.assertFalse(check_map(self.m.analyse(control, cells))["hold-to-close equal across b for each a"])

    def test_settled_at_close_equals_intrinsic(self):
        control, cells = grid_runs()
        for c in [control] + cells:
            c["details"]["trades"][1]["exitReason"] = "SETTLED_AT_CLOSE"
            c["details"]["trades"][1]["exitFill"] = 0.0
            c["details"]["trades"][1]["netPnl"] = 0.0
        self.assertTrue(check_map(self.m.analyse(control, cells))["SETTLED_AT_CLOSE exits equal the close intrinsic"])
        cells[0]["details"]["trades"][1]["exitFill"] = 0.3
        self.assertFalse(check_map(self.m.analyse(control, cells))["SETTLED_AT_CLOSE exits equal the close intrinsic"])

    def test_commission_in_hold_to_close(self):
        t = [trade(a=1.0, close_dist=20.0)]  # intrinsic 0, fill 0.95 -> 95 - 2 * 1.5
        run = make_run(t, commission=1.5)
        self.assertAlmostEqual(self.m.hold_to_close(run["details"]["trades"][0], 1.5), 92.0)


class ConclusionTest(unittest.TestCase):
    def setUp(self):
        self.m = load_module()

    def test_tie_counts_as_fail_and_empty_group_untestable(self):
        m = self.m
        # C6: PUT expectancy 30 vs CALL expectancy (-100 + 40) / 2 = -30 -> pass
        trades = base_trades()
        self.assertEqual(m.test_c6(trades)[0], True)
        # exact tie fails
        tie = [trade(side="CALL", pnl=10.0), trade(side="PUT", pnl=10.0, time="10:05:00")]
        self.assertEqual(m.test_c6(tie)[0], False)
        # no PUT trades: not testable
        self.assertIsNone(m.test_c6([trade(side="CALL")])[0])
        # C5: no 10:00 entries
        self.assertIsNone(m.test_c5([trade(time="10:05:00")])[0])
        # entries after 10:55 belong to neither group
        self.assertIsNone(m.test_c5([trade(time="10:00:00"), trade(time="11:00:00")])[0])
        self.assertEqual(m.test_c5([trade(time="10:00:00", pnl=1.0), trade(time="10:55:00", pnl=5.0),
                                    trade(time="11:00:00", pnl=-500.0)])[0], True)
        # C1 tie (net exactly 0) fails, no trades is not testable
        self.assertEqual(m.test_c1([trade(pnl=0.0)])[0], False)
        self.assertIsNone(m.test_c1([])[0])
        # C2: exactly half of the losses are unconfirmed stops -> fails (needs more than 50 %)
        losses = [trade(reason="STOP_LOSS", pnl=-1.0), trade(reason="TAKE_PROFIT", pnl=-1.0)]
        self.assertEqual(m.test_c2(losses)[0], False)
        self.assertIsNone(m.test_c2([trade(pnl=5.0)])[0])
        # C3: no stops -> not testable
        self.assertIsNone(m.test_c3([trade()], 0)[0])

    def test_c2_requires_all_three_conditions(self):
        m = self.m
        ok = trade(reason="STOP_LOSS", pnl=-5.0, breached=False, close_otm=True)
        touched = trade(reason="STOP_LOSS", pnl=-5.0, breached=True, close_otm=True)
        itm = trade(reason="STOP_LOSS", pnl=-5.0, breached=False, close_otm=False)
        tp = trade(reason="TAKE_PROFIT", pnl=-5.0)
        self.assertEqual(m.test_c2([ok, ok, touched, itm, tp])[1], "2 of 5 losses = 40.0 %")
        self.assertEqual(m.test_c2([ok, ok, ok, touched])[0], True)

    def test_c3_paired_difference_on_stops(self):
        # stop with fill 0.95, intrinsic 0 -> hold +95 versus actual -100: difference +195 > 0
        t = [trade(reason="STOP_LOSS", pnl=-100.0, close_dist=20.0)]
        ok, text = self.m.test_c3(t, 0)
        self.assertTrue(ok)
        self.assertIn("+195.0", text)
        # stop that would have finished in the money at the full width: hold -905 vs actual -100
        t = [trade(reason="STOP_LOSS", pnl=-100.0, close_dist=-30.0)]
        self.assertFalse(self.m.test_c3(t, 0)[0])

    def test_c4_needs_both_periods(self):
        m = self.m
        dev_loss = trade(date="2026-05-01", pnl=-5.0)
        ref_win = trade(date="2026-10-01", pnl=5.0)
        self.assertEqual(m.test_c4([dev_loss, ref_win])[0], True)
        self.assertEqual(m.test_c4([dev_loss])[0], None)
        self.assertEqual(m.test_c4([trade(date="2026-05-01", pnl=5.0), ref_win])[0], False)

    def test_c7_subgroups_and_baseline_sign(self):
        m = self.m
        wall = {"call-short-above-wall": "TRUE", "put-short-below-wall": "FALSE", "positive-gamma": "FALSE"}
        control = [trade(date="2026-05-01", pnl=10.0, rules=wall),
                   trade(date="2026-05-02", pnl=-10.0, time="10:05:00")]
        signs = m.c7_baseline_signs(control)
        self.assertEqual(signs["C7a"], 1)   # wall TRUE beats not TRUE in the development period
        self.assertIsNone(signs["C7b"])     # no score >= 6 trades: baseline not testable
        cell_same = [trade(date="2026-05-01", pnl=3.0, rules=wall), trade(date="2026-05-02", pnl=-1.0, time="10:05:00")]
        self.assertEqual(m.test_c7(cell_same, signs, "C7a")[0], True)
        cell_flip = [trade(date="2026-05-01", pnl=-3.0, rules=wall), trade(date="2026-05-02", pnl=1.0, time="10:05:00")]
        self.assertEqual(m.test_c7(cell_flip, signs, "C7a")[0], False)
        cell_tie = [trade(date="2026-05-01", pnl=1.0, rules=wall), trade(date="2026-05-02", pnl=1.0, time="10:05:00")]
        self.assertEqual(m.test_c7(cell_tie, signs, "C7a")[0], False)
        self.assertIsNone(m.test_c7(cell_same, signs, "C7b")[0])
        # a PUT uses its own wall rule and its own score
        put = trade(side="PUT", rules={"call-short-above-wall": "FALSE", "put-short-below-wall": "TRUE",
                                       "positive-gamma": "FALSE"}, score=6)
        self.assertTrue(m.wall_true(put))
        self.assertEqual(m.score_group(put), ">=6")

    def test_classification_robust_sensitive_reversed_incomplete(self):
        m = self.m
        sym = [(g, g) for g in GRID]

        def results(default, overrides=None):
            out = {cell: default for cell in CELLS}
            out.update(overrides or {})
            return out

        robust = results(True)
        self.assertEqual(m.classify(robust)[0], "ROBUST")
        self.assertEqual(m.classify(robust)[1], (16, 0, 0))
        self.assertEqual(m.classify(results(True, {(0.6, 1.2): False}))[0], "SENSITIVE")
        self.assertEqual(m.classify(results(True, {sym[1]: False}))[0], "REVERSED")
        # a failing symmetric cell wins even when other cells are untestable
        self.assertEqual(m.classify(results(True, {sym[1]: False, (0.6, 1.2): None}))[0], "REVERSED")
        # untestable asymmetric cell, nothing failing: ROBUST cannot be shown
        incomplete = m.classify(results(True, {(0.6, 1.2): None}))
        self.assertEqual(incomplete[0], "INCOMPLETE")
        self.assertEqual(incomplete[1], (15, 0, 1))
        # untestable symmetric cell, asymmetric failure: SENSITIVE needs all symmetric cells
        self.assertEqual(m.classify(results(True, {sym[0]: None, (0.6, 1.2): False}))[0], "INCOMPLETE")
        # all symmetric cells pass, one asymmetric fails and another is untestable: still SENSITIVE
        self.assertEqual(m.classify(results(True, {(0.6, 1.2): False, (0.8, 1.0): None}))[0], "SENSITIVE")
        self.assertEqual(m.classify(results(None))[0], "INCOMPLETE")


class CliTest(unittest.TestCase):
    def setUp(self):
        self.m = load_module()
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def write(self, name, data):
        path = Path(self.tmp.name) / name
        path.write_text(json.dumps(data), encoding="utf-8")
        return str(path)

    def run_main(self, args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = self.m.main(args)
        return code, out.getvalue(), err.getvalue()

    def test_cli_exit_codes(self):
        def trades_for(a, b):
            return [trade(a=a, close_dist=-0.479482)]
        control, cells = grid_runs(trades_for)
        control["details"]["trades"] = trades_for(1.0, 1.0)
        paths = [self.write("control.json", control)]
        paths += [self.write(f"cell{i}.json", c) for i, c in enumerate(cells)]
        code, out, _ = self.run_main(paths)
        self.assertEqual(code, 0)
        self.assertIn("Classification: **ROBUST**", out)
        self.assertIn("## C1 ", out)
        self.assertIn("PASS", out)

        # an acceptance check fails: exit 1
        bad = copy.deepcopy(cells)
        bad[0]["manifest"]["engineCommit"] = "other"
        bad_paths = [paths[0]] + [self.write(f"bad{i}.json", c) for i, c in enumerate(bad)]
        self.assertEqual(self.run_main(bad_paths)[0], 1)

        # usage and IO errors: exit 2
        self.assertEqual(self.run_main([])[0], 2)
        self.assertEqual(self.run_main(paths[:1])[0], 2)
        self.assertEqual(self.run_main([paths[0], str(Path(self.tmp.name) / "missing.json")])[0], 2)
        # a cell file without priceScenario is an error
        no_scenario = self.write("noscenario.json", make_run(base_trades()))
        self.assertEqual(self.run_main([paths[0], no_scenario])[0], 2)


if __name__ == "__main__":
    unittest.main()
