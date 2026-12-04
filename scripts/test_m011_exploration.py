"""Tests for scripts/m011-exploration.py (M011 Phase 2, E020 / X1)."""
import copy
import importlib.util
import unittest
from pathlib import Path


def _load(name, filename):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(filename))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


x = _load("m011_exploration", "m011-exploration.py")


def trade(date="2026-05-04", entry="10:00:00", side="CALL", short=6080.0, long=6090.0, reason="TAKE_PROFIT",
          exit="11:00:00", net=40.0, fill=0.95, exit_fill=0.25, hold=60, near=1.0):
    return {"date": date, "entryTime": entry, "side": side, "shortStrike": short, "longStrike": long,
            "entryPrice": 1.0, "entryFill": fill, "exitReason": reason, "exitTime": exit, "exitFill": exit_fill,
            "netPnl": net, "holdMinutes": hold, "distanceAt60mEm": near}


def bars(touch_label=None, side="CALL", short=6080.0, close_from="09:35", close_to="15:55", price=6000.0,
         invalid=None):
    """(label, high, low, close) for a day; one bar reaches the short strike when touch_label is given."""
    out = []
    h, m = map(int, close_from.split(":"))
    end = tuple(map(int, close_to.split(":")))
    while (h, m) <= end:
        label = f"{h:02d}:{m:02d}"
        hi, lo = price, price
        if label == touch_label:
            hi, lo = (short, price) if side == "CALL" else (price, short)
        if label == invalid:
            hi, lo = short, short + 50  # low above high: not a valid bar
        out.append((label, hi, lo, price))
        m += 5
        if m == 60:
            h, m = h + 1, 0
    return out


class StopChangeTest(unittest.TestCase):

    def test_classes(self):
        v = trade(reason="STOP_LOSS", exit="11:00:00")
        self.assertEqual(x.stop_change(v, trade(reason="STOP_LOSS", exit="11:00:00")), "stop same time")
        self.assertEqual(x.stop_change(v, trade(reason="STOP_LOSS", exit="12:00:00")), "stop delayed")
        self.assertEqual(x.stop_change(v, trade(reason="STOP_LOSS", exit="10:30:00")), "stop earlier")
        self.assertEqual(x.stop_change(v, trade(reason="TAKE_PROFIT", exit="13:00:00")), "stop cancelled")
        tp = trade(reason="TAKE_PROFIT", exit="11:00:00")
        self.assertEqual(x.stop_change(tp, trade(reason="STOP_LOSS", exit="10:40:00")), "new stop")
        self.assertEqual(x.stop_change(tp, copy.deepcopy(tp)), "unchanged")
        self.assertEqual(x.stop_change(tp, trade(reason="TIME", exit="15:45:00")), "other change")


class TouchAuditTest(unittest.TestCase):

    def test_first_touch_ignores_bars_before_entry_and_invalid_bars(self):
        self.assertIsNone(x.first_touch(trade(), bars("09:55")))
        self.assertEqual(x.first_touch(trade(), bars("10:00")), 600)
        self.assertIsNone(x.first_touch(trade(), bars(invalid="10:30")))
        put = trade(side="PUT", short=5920.0, long=5910.0)
        self.assertEqual(x.first_touch(put, bars("11:00", side="PUT", short=5920.0)), 660)
        self.assertIsNone(x.first_touch(put, bars("11:00", side="CALL", short=6080.0)))

    def test_stop_before_the_touch_bar_completes_is_look_ahead(self):
        candles = {"2026-05-04": bars("11:00")}
        early = trade(reason="STOP_LOSS", exit="11:00:00")  # bar 11:00 completes at 11:05
        audit = x.touch_audit([early], candles.get)
        self.assertTrue(any("look-ahead" in p for p in audit["problems"]))
        ok = trade(reason="STOP_LOSS", exit="11:05:00")
        self.assertEqual(x.touch_audit([ok], candles.get)["problems"], [])

    def test_stop_without_a_touch_is_a_problem(self):
        audit = x.touch_audit([trade(reason="STOP_LOSS", exit="11:05:00")], {"2026-05-04": bars()}.get)
        self.assertTrue(any("without a touch" in p for p in audit["problems"]))

    def test_late_stop_is_listed_and_checked_against_the_trace(self):
        candles = {"2026-05-04": bars("11:00")}
        late = trade(reason="STOP_LOSS", exit="11:15:00")
        audit = x.touch_audit([late], candles.get)
        self.assertEqual(audit["problems"], [])
        self.assertEqual(audit["late"][0]["status"], "UNVERIFIED (no trace)")
        trace = [{"date": "2026-05-04", "time": "11:05", "decision": "HOLD", "reason": "INVALID_PRICE"},
                 {"date": "2026-05-04", "time": "11:10", "decision": "HOLD", "reason": "DATA_INSUFFICIENT: vix=STALE"}]
        self.assertEqual(x.touch_audit([late], candles.get, trace)["late"][0]["status"], "verified")
        bad = [{"date": "2026-05-04", "time": "11:05", "decision": "HOLD", "reason": None},
               {"date": "2026-05-04", "time": "11:10", "decision": "HOLD", "reason": "INVALID_PRICE"}]
        self.assertTrue(x.touch_audit([late], candles.get, bad)["problems"])

    def test_touch_visible_before_a_non_stop_exit_is_a_problem(self):
        candles = {"2026-05-04": bars("11:00")}
        self.assertTrue(x.touch_audit([trade(reason="TAKE_PROFIT", exit="11:05:00")], candles.get)["problems"])
        self.assertEqual(x.touch_audit([trade(reason="TAKE_PROFIT", exit="11:00:00")], candles.get)["problems"], [])
        after_exit_by = {"2026-05-04": bars("15:45")}  # visible at 15:50, after exitBy: TIME comes first
        self.assertEqual(x.touch_audit([trade(reason="TIME_LATE", exit="15:50:00")], after_exit_by.get)["problems"],
                         [])


class TouchAuditFixesTest(unittest.TestCase):
    """Final review (Phase 2): legitimate late exits, off-grid labels, fills and cross-cell agreement."""

    def test_time_late_after_a_held_touch_goes_through_the_trace(self):
        candles = {"2026-05-04": bars("15:30")}  # visible at 15:35, marks invalid until after exitBy
        late = trade(reason="TIME_LATE", exit="15:50:00")
        held = [{"date": "2026-05-04", "time": f"15:{m}", "decision": "HOLD", "reason": "INVALID_PRICE"}
                for m in ("35", "40", "45")]
        audit = x.touch_audit([late], candles.get, held)
        self.assertEqual(audit["problems"], [])
        self.assertEqual(audit["late"][0]["status"], "verified")
        priced = held[:2] + [{"date": "2026-05-04", "time": "15:45", "decision": "HOLD", "reason": None}]
        self.assertTrue(x.touch_audit([late], candles.get, priced)["problems"])

    def test_unresolved_with_a_touch_is_listed_not_failed(self):
        candles = {"2026-05-04": bars("15:00")}
        unresolved = trade(reason="UNRESOLVED", exit="16:00:00", net=None)
        audit = x.touch_audit([unresolved], candles.get)
        self.assertEqual(audit["problems"], [])
        self.assertEqual(len(audit["late"]), 1)

    def test_off_grid_label_uses_exact_seconds(self):
        candles = {"2026-05-04": [(lab if lab != "11:00" else "11:00:30", h, l, c) for lab, h, l, c in bars("11:00")]}
        # bar 11:00:30 is visible only once T - 5 min >= 11:00:30, i.e. at the 11:10 step
        self.assertEqual(x.touch_visible(trade(), candles["2026-05-04"]), 670)
        self.assertEqual(x.touch_audit([trade(reason="STOP_LOSS", exit="11:10:00")], candles.get)["problems"], [])
        self.assertTrue(x.touch_audit([trade(reason="STOP_LOSS", exit="11:05:00")], candles.get)["problems"])

    def test_same_time_stop_must_have_the_same_fill(self):
        candles = {"2026-05-04": bars("10:55")}
        v = trade(reason="STOP_LOSS", exit="11:00:00", exit_fill=1.95, net=-100.0)
        same = trade(reason="STOP_LOSS", exit="11:00:00", exit_fill=1.95, net=-100.0)
        self.assertEqual(x.parity_problems([v], [same], candles.get), [])
        at_strike = trade(reason="STOP_LOSS", exit="11:00:00", exit_fill=10.0, net=-905.0)
        self.assertTrue(x.parity_problems([v], [at_strike], candles.get))

    def test_touch_stops_agree_across_cells(self):
        a = trade(reason="STOP_LOSS", exit="11:05:00")
        by_cell = {c: [copy.deepcopy(a)] for c in x.CELLS}
        self.assertEqual(x.cross_cell_problems(by_cell), [])
        by_cell["0.6-1.0"][0]["exitTime"] = "11:15:00"
        self.assertTrue(x.cross_cell_problems(by_cell))
        by_cell["0.6-1.0"][0].update(exitReason="TAKE_PROFIT", exitTime="10:30:00")  # left earlier: no constraint
        self.assertEqual(x.cross_cell_problems(by_cell), [])


class ParityTest(unittest.TestCase):

    def test_trade_without_x1_action_must_equal_v3(self):
        candles = {"2026-05-04": bars("13:00")}
        v = trade(reason="TAKE_PROFIT", exit="11:00:00")  # the touch becomes visible only at 13:05
        self.assertEqual(x.parity_problems([v], [copy.deepcopy(v)], candles.get), [])
        changed = trade(reason="TAKE_PROFIT", exit="11:05:00")
        self.assertTrue(x.parity_problems([v], [changed], candles.get))

    def test_no_claim_when_x1_acts(self):
        candles = {"2026-05-04": bars("10:30")}
        v = trade(reason="TAKE_PROFIT", exit="11:00:00")  # touch visible at 10:35, before v3's exit
        self.assertEqual(x.parity_problems([v], [trade(reason="STOP_LOSS", exit="10:35:00")], candles.get), [])
        stop = trade(reason="STOP_LOSS", exit="11:00:00", net=-80.0)  # v3 stopped: X1 may run past it
        self.assertEqual(x.parity_problems([stop], [trade(reason="TIME", exit="15:45:00")], candles.get), [])


class EvaluationTest(unittest.TestCase):

    def test_paired_days_use_common_dates(self):
        a = {"dataDates": ["2026-05-04", "2026-05-05", "2026-05-06"], "details": {"dataErrors": []}}
        b = {"dataDates": ["2026-05-04", "2026-05-06", "2026-05-07"],
             "details": {"dataErrors": [{"date": "2026-05-06"}]}}
        self.assertEqual(x.common_days(a, b), ["2026-05-04"])
        v = [trade(date="2026-05-04", net=-50.0)]
        e = [trade(date="2026-05-04", net=10.0), trade(date="2026-05-05", net=99.0)]
        self.assertEqual(x.paired_daily(e, v, ["2026-05-04", "2026-05-05"]), [60.0, 99.0])  # no-trade day is 0
        self.assertEqual(x.paired_daily(e, v, ["2026-05-08"]), [0.0])

    def test_bootstrap_interval_is_deterministic_and_brackets_a_constant(self):
        xs = [1.0, -2.0, 3.0, 0.5, -1.0, 2.0, 0.0, 1.5, -0.5, 1.0, 2.5, -1.5]
        self.assertEqual(x.block_bootstrap_ci(xs), x.block_bootstrap_ci(xs))
        lo, hi = x.block_bootstrap_ci([2.0] * 12)
        self.assertAlmostEqual(lo, 2.0)
        self.assertAlmostEqual(hi, 2.0)
        self.assertIsNone(x.block_bootstrap_ci([]))

    def test_worst_k_sum_and_drawdown(self):
        ts = [trade(date=f"2026-05-0{i}", net=n) for i, n in zip(range(1, 8), (10, -30, 5, -60, 20, -10, -5))]
        self.assertEqual(x.worst_k_sum(ts, 5), -30 - 60 - 10 - 5 + 5)
        self.assertEqual(x.max_drawdown(ts), 85.0)  # cumulative 10, -20, -15, -75: peak 10 to trough -75

    def test_tail_offset_flags_many_small_gains_against_few_large_losses(self):
        v = [trade(date=f"2026-05-{d:02d}", net=-50.0) for d in range(1, 7)]
        e = [trade(date=f"2026-05-{d:02d}", net=-40.0) for d in range(1, 6)] + [trade(date="2026-05-06", net=-120.0)]
        t = x.tail_offset(v, e)
        self.assertEqual((t["improved"], t["worsened"]), (5, 1))
        self.assertAlmostEqual(t["improvedSum"], 50.0)
        self.assertAlmostEqual(t["worsenedSum"], -70.0)
        self.assertTrue(t["fewLargeOffsetMany"])
        self.assertEqual(t["beyondV3Worst"], 1)


class ClassifyTest(unittest.TestCase):

    def _means(self, value=1.0):
        return {c: {"development": value, "reference": value, "combined": value} for c in x.CELLS}

    def _dd(self, v=100.0, e=100.0):
        return {p: {"v3": v, "E020": e} for p in ("development", "reference")}

    def test_advantage_needs_all_cells_and_periods(self):
        self.assertEqual(x.classify(self._means(), self._dd()), "ADVANTAGE")
        m = self._means()
        m["0.6-1.0"]["reference"] = -0.1
        self.assertEqual(x.classify(m, self._dd()), "MIXED")
        m["0.6-1.0"]["reference"] = None  # unresolved: not > 0
        self.assertEqual(x.classify(m, self._dd()), "MIXED")

    def test_advantage_blocked_by_larger_base_drawdown(self):
        dd = self._dd()
        dd["reference"]["E020"] = 100.01
        self.assertEqual(x.classify(self._means(), dd), "MIXED")

    def test_mixed_when_only_base_combined_positive(self):
        m = self._means(-1.0)
        m["1-1"]["combined"] = 0.5
        self.assertEqual(x.classify(m, self._dd()), "MIXED")
        m["1-1"]["combined"] = 0.0
        self.assertEqual(x.classify(m, self._dd()), "NO ADVANTAGE")


class RunChecksTest(unittest.TestCase):

    def _run(self, label, cell, trades, commit="abc1234"):
        scen = x.m11.CELL_SCENARIOS[cell]
        a = {"pricingHash": "p"}
        if scen:
            a["priceScenario"] = {"entryMultiplier": scen[0], "markMultiplier": scen[1]}
        if label == "E020":
            a["stopTrigger"] = "STRIKE_TOUCH"
        return {"status": "COMPLETED", "startDate": "2026-04-01", "endDate": "2026-11-24", "dataDates": ["2026-05-04"],
                "strategy": {"label": label, "cell": cell},
                "manifest": {"engineCommit": commit, "engineDirty": False, "dataFiles": 1, "dataHash": "h",
                             "closedDates": [], "missingDates": [], "assumptions": a},
                "details": {"trades": trades, "dataErrors": []}}

    def _all(self):
        t = [trade()]
        runs = {(lab, c): self._run(lab, c, copy.deepcopy(t)) for lab in x.LABELS for c in x.CELLS}
        d015 = self._run("v3", "1-1", copy.deepcopy(t))
        a024 = {c: self._run("v3", c, copy.deepcopy(t), commit="6974ee9") for c in x.CELLS}
        configs = {(lab, c): {"label": lab, "cell": c} for lab in x.LABELS for c in x.CELLS}
        return runs, d015, a024, configs

    def test_clean_inputs_pass(self):
        runs, d015, a024, configs = self._all()
        self.assertEqual(x.run_problems(runs, d015, a024, configs, "abc1234"), [])

    def test_config_mismatch_stop_trigger_and_entries_are_caught(self):
        runs, d015, a024, configs = self._all()
        runs[("E020", "0.6-0.6")]["strategy"] = {"label": "other"}
        runs[("v3", "1.0-0.6")]["manifest"]["assumptions"]["stopTrigger"] = "STRIKE_TOUCH"
        runs[("E020", "0.6-1.0")]["details"]["trades"][0]["entryFill"] = 0.90
        runs[("v3", "0.6-1.0")]["details"]["trades"][0]["netPnl"] = 1.0
        p = "\n".join(x.run_problems(runs, d015, a024, configs, "abc1234"))
        self.assertIn("E020 0.6-0.6: strategy config differs", p)
        self.assertIn("v3 1.0-0.6: stopTrigger", p)
        self.assertIn("E020 0.6-1.0: entries differ from v3", p)
        self.assertIn("v3 0.6-1.0: trades differ from A024", p)

    def test_wrong_commit_and_late_dates_are_caught(self):
        runs, d015, a024, configs = self._all()
        runs[("E020", "1-1")]["manifest"]["engineCommit"] = "zzz"
        runs[("v3", "1-1")]["dataDates"] = ["2026-11-25"]
        p = "\n".join(x.run_problems(runs, d015, a024, configs, "abc1234"))
        self.assertIn("engine commit zzz", p)
        self.assertIn("after 2026-11-24", p)


class ScoreSmokeTest(unittest.TestCase):

    def test_score_and_render_end_to_end(self):
        import json
        import tempfile
        rc = RunChecksTest()
        runs, d015, a024, configs = rc._all()
        # v3 stops at 11:00 on a mark; the short strike is touched by the 13:00 bar, so E020 stops at 13:05
        v3_trade = trade(reason="STOP_LOSS", exit="11:00:00", net=-80.0, hold=60)
        x1_trade = trade(reason="STOP_LOSS", exit="13:05:00", net=-120.0, hold=185)
        for c in x.CELLS:
            runs[("v3", c)]["details"]["trades"] = [copy.deepcopy(v3_trade)]
            a024[c]["details"]["trades"] = [copy.deepcopy(v3_trade)]
            runs[("E020", c)]["details"]["trades"] = [copy.deepcopy(x1_trade)]
        with tempfile.TemporaryDirectory() as raw:
            day = {"market_data": {"spx": {"candles_5m": [
                {"t": lab, "o": cl, "h": hi, "l": lo, "c": cl, "vwap": cl} for lab, hi, lo, cl in bars("13:00")]}}}
            Path(raw, "2026-05-04.json").write_text(json.dumps(day), encoding="utf-8")
            rep = x.score(runs, d015, a024, configs, raw, "abc1234")
        self.assertTrue(rep["ok"], rep["checks"])
        cell = rep["evaluation"]["cells"]["1-1"]["combined"]
        self.assertEqual(cell["changes"]["stop delayed"], 1)
        self.assertAlmostEqual(cell["meanDiff"], -40.0)
        self.assertEqual(cell["classes"]["L"]["n"], 1)  # no touch before 11:00, touched after: class L
        self.assertEqual(cell["E020"]["exposureMinutes"], 185)
        self.assertEqual(rep["evaluation"]["classification"], "NO ADVANTAGE")
        rep["commit"] = "abc1234"
        md = x.render(rep)
        self.assertIn("Classification: **NO ADVANTAGE**", md)
        self.assertIn("| 1-1 | combined | L | 1 |", md)

    def test_look_ahead_stops_the_scoring(self):
        import json
        import tempfile
        rc = RunChecksTest()
        runs, d015, a024, configs = rc._all()
        early = trade(reason="STOP_LOSS", exit="13:00:00", net=-120.0)  # the 13:00 bar is not complete at 13:00
        for c in x.CELLS:
            runs[("E020", c)]["details"]["trades"] = [copy.deepcopy(early)]
        with tempfile.TemporaryDirectory() as raw:
            day = {"market_data": {"spx": {"candles_5m": [
                {"t": lab, "o": cl, "h": hi, "l": lo, "c": cl, "vwap": cl} for lab, hi, lo, cl in bars("13:00")]}}}
            Path(raw, "2026-05-04.json").write_text(json.dumps(day), encoding="utf-8")
            rep = x.score(runs, d015, a024, configs, raw, "abc1234")
        self.assertFalse(rep["ok"])
        self.assertNotIn("evaluation", rep)
        self.assertTrue(any("look-ahead" in p for _, ps in rep["checks"] for p in ps))


class UnverifiedTest(unittest.TestCase):
    """User, 2026-12-04: an unverified late exit is never counted as passed; if the classification depends on the
    unverified trades, the classification is withheld for manual review."""

    def _day(self, raw, touch="13:00"):
        import json
        day = {"market_data": {"spx": {"candles_5m": [
            {"t": lab, "o": cl, "h": hi, "l": lo, "c": cl, "vwap": cl} for lab, hi, lo, cl in bars(touch)]}}}
        Path(raw, "2026-05-04.json").write_text(json.dumps(day), encoding="utf-8")

    def _score(self, x1_trade):
        import tempfile
        runs, d015, a024, configs = RunChecksTest()._all()
        v3_trade = trade(reason="STOP_LOSS", exit="11:00:00", net=-80.0, hold=60)
        for c in x.CELLS:
            runs[("v3", c)]["details"]["trades"] = [copy.deepcopy(v3_trade)]
            a024[c]["details"]["trades"] = [copy.deepcopy(v3_trade)]
            runs[("E020", c)]["details"]["trades"] = [copy.deepcopy(x1_trade)]
        with tempfile.TemporaryDirectory() as raw:
            self._day(raw)
            return x.score(runs, d015, a024, configs, raw, "abc1234")

    def test_untraced_late_stop_is_unverified(self):
        audit = x.touch_audit([trade(reason="STOP_LOSS", exit="13:15:00")], {"2026-05-04": bars("13:00")}.get)
        self.assertEqual(audit["late"][0]["status"], "UNVERIFIED (no trace)")

    def test_base_cell_trace_verifies_the_same_exit_in_another_cell(self):
        row = {"date": "2026-05-04", "entryTime": "10:00:00", "side": "CALL", "exitTime": "13:15:00",
               "exitReason": "STOP_LOSS"}
        late = {c: [dict(row, status="UNVERIFIED (no trace)")] for c in x.CELLS}
        late["1-1"][0]["status"] = "verified"
        late["0.6-1.0"][0]["exitTime"] = "13:20:00"  # a different exit: not verified by the base cell
        out = x.verify_by_base(late)
        self.assertEqual(out["0.6-0.6"][0]["status"], "verified (base-cell trace)")
        self.assertEqual(out["0.6-1.0"][0]["status"], "UNVERIFIED (no trace)")
        self.assertEqual(out["1-1"][0]["status"], "verified")

    def test_classification_withheld_when_it_depends_on_unverified_trades(self):
        rep = self._score(trade(reason="STOP_LOSS", exit="13:15:00", net=-40.0, hold=195))
        self.assertTrue(rep["ok"], rep["checks"])
        ev = rep["evaluation"]
        self.assertEqual(ev["computedClassification"], "MIXED")
        self.assertEqual(ev["classificationWithoutUnverified"], "NO ADVANTAGE")
        self.assertEqual(ev["classification"], "WITHHELD (manual review)")
        self.assertEqual(rep["unverified"], 4)
        md = x.render(dict(rep, commit="abc1234"))
        self.assertIn("4 UNVERIFIED", md)
        self.assertIn("WITHHELD (manual review)", md)

    def test_classification_stands_without_unverified_trades(self):
        rep = self._score(trade(reason="STOP_LOSS", exit="13:05:00", net=-40.0, hold=185))
        self.assertEqual(rep["unverified"], 0)
        self.assertEqual(rep["evaluation"]["classification"], "MIXED")


class DiagnosticsTest(unittest.TestCase):
    """The user's extra diagnostics (2026-12-04); descriptive, they do not change the classification."""

    def setUp(self):
        self.v = [trade(entry="10:00:00", reason="STOP_LOSS", exit="11:00:00", net=-80.0, hold=60),
                  trade(entry="10:05:00", reason="TAKE_PROFIT", net=40.0, hold=60),
                  trade(entry="10:10:00", reason="TAKE_PROFIT", net=30.0, hold=50),
                  trade(entry="10:15:00", reason="STOP_LOSS", exit="11:00:00", net=-90.0, hold=45)]
        self.e = [trade(entry="10:00:00", reason="TAKE_PROFIT", exit="12:00:00", net=35.0, hold=120),
                  trade(entry="10:05:00", reason="TAKE_PROFIT", net=40.0, hold=60),
                  trade(entry="10:10:00", reason="STOP_LOSS", exit="10:40:00", net=-60.0, hold=30),
                  trade(entry="10:15:00", reason="STOP_LOSS", exit="13:00:00", net=-300.0, hold=165)]
        self.classes = {x._key(self.v[0]): "M", x._key(self.v[3]): "L"}

    def test_trade_rows_and_their_summary(self):
        rows = x.trade_rows(self.v, self.e, self.classes)
        self.assertEqual(len(rows), 4)
        self.assertEqual((rows[3]["class"], rows[3]["change"], rows[3]["diff"], rows[3]["holdDelta"]),
                         ("L", "stop delayed", -210.0, 120))
        s = x.row_summary(rows)
        self.assertEqual(s["L"]["stop delayed"], {"n": 1, "diff": -210.0})
        self.assertEqual(s["M"]["stop cancelled"], {"n": 1, "diff": 115.0})
        self.assertEqual(s["not stopped (v3)"]["new stop"], {"n": 1, "diff": -90.0})

    def test_v3_winners(self):
        w = x.winners_summary(self.v, self.e)
        self.assertEqual((w["n"], w["changed"], w["turnedToLoss"], w["diff"]), (2, 1, 1, -90.0))

    def test_worst_trades_both_ways(self):
        w = x.worst_trades(self.v, self.e, 2)
        self.assertEqual([(r["E020"], r["v3"]) for r in w["E020"]], [(-300.0, -90.0), (-60.0, 30.0)])
        self.assertEqual([(r["v3"], r["E020"]) for r in w["v3"]], [(-90.0, -300.0), (-80.0, 35.0)])

    def test_hold_and_risk(self):
        h = x.hold_risk(self.v, self.e)
        self.assertEqual((h["longer"]["n"], h["longer"]["extraMinutes"], h["longer"]["diff"]), (2, 180, -95.0))
        self.assertEqual((h["longer"]["worsened"], h["longer"]["worstDiff"]), (1, -210.0))
        self.assertEqual((h["shorter"]["n"], h["shorter"]["diff"]), (1, -90.0))

    def test_improvement_without_the_largest_gains(self):
        t = x.tail_offset(self.v, self.e)
        self.assertEqual((t["top3Improvements"], t["totalWithoutTop3"]), (115.0, -300.0))


if __name__ == "__main__":
    unittest.main()
