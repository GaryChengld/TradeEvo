"""Synthetic tests of m021-rapid-loss.py (no real data). Run from scripts/: python -B -m unittest test_m021_rapid_loss"""
import importlib.util
import json
import tempfile
import unittest
from fractions import Fraction as F
from pathlib import Path

spec = importlib.util.spec_from_file_location("m021", Path(__file__).with_name("m021-rapid-loss.py"))
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

R = {"slip": F(1, 20), "sl": F(2), "points": {"call-add-weak": 1, "put-add-strong": 1}, "threshold": 5}


def trade(date="2026-05-04", side="CALL", short=6840.0, long_=6850.0, entry="10:10:00", exit_="10:35:00", reason="STOP_LOSS",
          fill=0.7, exit_fill=1.65, hold=25, add=-600.0, call_add="TRUE", put_add="FALSE", cs=5, ps=1, em=80.0, spx=6800.0, vix=20.0):
    pnl = round((fill - exit_fill) * 100, 10)
    return {"date": date, "side": side, "shortStrike": short, "longStrike": long_, "entryTime": entry, "exitTime": exit_,
            "exitReason": reason, "entryFill": fill, "exitFill": exit_fill, "entryPrice": fill + 0.05, "netPnl": pnl,
            "holdMinutes": hold, "entryEmPts": em, "spxAtEntry": spx, "vixAtEntry": vix, "callScore": cs, "putScore": ps,
            "ruleResults": {"call-add-weak": call_add, "put-add-strong": put_add, "call-below-vwap": "TRUE", "positive-gamma": "FALSE"},
            "entryFacts": {"add": add, "minutesToClose": 350.0}}


def rows(date, entry, marks, spxs, vixs, decisions=None):
    out = []
    for i, (mk, sp, vx) in enumerate(zip(marks, spxs, vixs)):
        mm = m.minutes(entry) + 5 * (i + 1)
        last = i == len(marks) - 1
        out.append({"date": date, "time": f"{mm // 60:02d}:{mm % 60:02d}:00", "decision": "CLOSE" if last else "HOLD",
                    "markPrice": mk, "facts": {"spx": sp, "vix": vx}})
    return out


class Overshoot(unittest.TestCase):
    def test_decomposition_identity_is_exact(self):
        t = trade()
        d = m.decompose(t, R)
        self.assertEqual((d["threshold"], d["overshoot"], d["slippage"], d["residual"]), (F(70), F(20), F(5), F(0)))

    def test_overshoot_is_clipped_at_zero_and_zero_for_non_stops(self):
        self.assertEqual(m.overshoot(trade(exit_fill=1.45, reason="STOP_LOSS"), R), F(5) - F(5))
        self.assertEqual(m.overshoot(trade(reason="TAKE_PROFIT", exit_fill=0.2), R), F(0))

    def test_a_residual_would_be_visible(self):
        t = trade()
        t["netPnl"] = -96.0
        self.assertEqual(m.decompose(t, R)["residual"], F(1))


class Rapid(unittest.TestCase):
    def test_rapid_boundaries_use_hold_minutes(self):
        ts = [trade(hold=5), trade(hold=10, date="2026-05-05"), trade(hold=15, date="2026-05-06"),
              trade(hold=5, reason="TAKE_PROFIT", exit_fill=0.2, date="2026-05-07")]
        out = m.metrics(ts, ["d"] * 4, R)
        self.assertEqual((out["stops"], out["rapid5"], out["rapid10"]), (3, 1, 2))
        self.assertAlmostEqual(out["rapid10OfStops"], 2 / 3)
        self.assertAlmostEqual(out["rapid10OfTrades"], 0.5)


class Groups(unittest.TestCase):
    def test_strength_sign_and_boundaries(self):
        self.assertEqual(m.strength_group(trade(side="CALL", add=-150.0)), "(0,150]")
        self.assertEqual(m.strength_group(trade(side="CALL", add=-150.5)), "(150,300]")
        self.assertEqual(m.strength_group(trade(side="PUT", add=1000.0)), "(500,1000]")
        self.assertEqual(m.strength_group(trade(side="PUT", add=1000.5)), ">1000")
        self.assertEqual(m.strength_group(trade(side="PUT", add=-20.0)), "S<=0")
        self.assertEqual(m.strength_group(trade(side="CALL", add=0.0)), "S<=0")
        t = trade()
        t["entryFacts"]["add"] = None
        self.assertIsNone(m.strength_group(t))

    def test_time_band_boundaries_and_the_fixed_after_14_group(self):
        self.assertEqual(m.time_band(trade(entry="13:59:00")), "13:00-14:00")
        self.assertEqual(m.time_band(trade(entry="14:00:00")), "14:00-15:00")
        self.assertEqual(m.time_band(trade(entry="15:00:00")), "14:00-15:00")

    def test_distance_bands(self):
        self.assertEqual(m.dist_band(trade(short=6830.0, spx=6800.0, em=80.0)), "[0,0.5)")
        self.assertEqual(m.dist_band(trade(short=6840.0, spx=6800.0, em=80.0)), "[0.5,1.0)")
        self.assertEqual(m.dist_band(trade(short=6880.0, spx=6800.0, em=80.0)), "[1.0,1.5)")
        self.assertEqual(m.dist_band(trade(short=6920.0, spx=6800.0, em=80.0)), "[1.5,inf)")
        self.assertIsNone(m.dist_band(trade(em=0.0)))

    def test_missing_values_are_counted_not_dropped_silently(self):
        t1, t2 = trade(), trade(date="2026-05-05")
        t2["entryFacts"]["add"] = None
        out = m.group_table([t1, t2], m.strength_group, R, ["a", "b"])
        self.assertEqual((out["denominator"], out["missing"]), (2, 1))

    def test_rule_combination_uses_the_trades_side_and_positive_gamma(self):
        t = trade()
        t["ruleResults"]["put-above-vwap"] = "TRUE"
        t["ruleResults"]["positive-gamma"] = "TRUE"
        self.assertEqual(m.combo(t), "call-add-weak+call-below-vwap+positive-gamma")


class Binding(unittest.TestCase):
    def test_binding_needs_the_add_point(self):
        self.assertTrue(m.binding(trade(cs=5), R))
        self.assertFalse(m.binding(trade(cs=6), R))
        self.assertFalse(m.binding(trade(cs=5, call_add="FALSE"), R))
        self.assertTrue(m.binding(trade(side="PUT", ps=5, put_add="TRUE"), R))

    def test_the_label_is_per_version_and_never_inherited(self):
        v3 = trade(cs=5, call_add="TRUE")
        v25 = trade(cs=6, call_add="FALSE", add=-100.0)
        self.assertTrue(m.binding(v3, R))
        self.assertFalse(m.binding(v25, R))


class Identity(unittest.TestCase):
    def test_seven_classes(self):
        a = trade()
        self.assertEqual(m.classify_day(None, None), "NO_TRADE_BOTH")
        self.assertEqual(m.classify_day(a, None), "NO_TRADE_AFTER_REMOVAL")
        self.assertEqual(m.classify_day(None, a), "NEW_AFTER_NO_TRADE")
        self.assertEqual(m.classify_day(a, dict(a)), "COMMON_IDENTITY")
        self.assertEqual(m.classify_day(a, trade(side="PUT")), "OPPOSITE_SIDE_REPLACEMENT")
        self.assertEqual(m.classify_day(a, trade(entry="10:30:00")), "ENTRY_TIME_CHANGE")
        self.assertEqual(m.classify_day(a, trade(short=6845.0, long_=6855.0)), "SAME_SIDE_REPLACEMENT")

    def test_a_common_identity_with_different_results_is_a_stop(self):
        a, b = trade(), trade()
        b["netPnl"] = -90.0
        with self.assertRaises(m.Stop):
            m.daily_comparison([a], [b], R, R, ["2026-05-04"], {"development": ["2026-05-04"], "reference": []})

    def test_presence_and_magnitude_are_separate_and_replacement_is_not_resolution(self):
        per = {"development": ["d1", "d2", "d3", "d4"], "reference": []}
        a = [trade(date="d1"), trade(date="d2"), trade(date="d3", reason="TAKE_PROFIT", exit_fill=0.2, hold=40)]
        b = [trade(date="d1", entry="10:30:00", exit_fill=1.60), trade(date="d2", side="PUT", entry="10:40:00", exit_fill=1.90),
             trade(date="d4", reason="STOP_LOSS", exit_fill=1.70)]
        out, rws = m.daily_comparison(a, b, R, R, ["d1", "d2", "d3", "d4"], per)
        by = {r["date"]: r for r in rws}
        self.assertEqual(by["d1"]["identity"], "ENTRY_TIME_CHANGE")
        self.assertEqual((by["d1"]["stop"], by["d1"]["overshoot"]), ("COMMON", "COMMON_REDUCED"))
        self.assertEqual((by["d2"]["identity"], by["d2"]["stop"], by["d2"]["overshoot"]),
                         ("OPPOSITE_SIDE_REPLACEMENT", "COMMON", "COMMON_INCREASED"))   # a replaced severe loss stays COMMON
        self.assertEqual((by["d3"]["stop"], by["d3"]["identity"]), ("NONE", "NO_TRADE_AFTER_REMOVAL"))
        self.assertEqual((by["d4"]["stop"], by["d4"]["overshoot"]), ("NEW", "NEW"))
        self.assertEqual(out["identityCounts"]["combined"]["ENTRY_TIME_CHANGE"], 1)
        self.assertEqual(out["cross"]["combined"]["identityByStopPresence"]["OPPOSITE_SIDE_REPLACEMENT"], {"COMMON": 1})

    def test_alleviated_when_the_event_disappears(self):
        a = [trade(date="d1")]
        out, rws = m.daily_comparison(a, [], R, R, ["d1"], {"development": ["d1"], "reference": []})
        self.assertEqual((rws[0]["stop"], rws[0]["r10"], rws[0]["overshoot"], rws[0]["loss"]), ("ALLEVIATED", "NONE", "ALLEVIATED", "ALLEVIATED"))

    def test_one_trade_per_day_and_valid_days_only(self):
        with self.assertRaises(m.Stop):
            m.by_day([trade(), trade()], ["2026-05-04"])
        with self.assertRaises(m.Stop):
            m.by_day([trade(date="2026-05-09")], ["2026-05-04"])


class PathMeasures(unittest.TestCase):
    def build(self, side="CALL", marks=(0.9, 1.6), spxs=(6805.0, 6812.0), vixs=(20.5, 21.0)):
        exit_fill = marks[-1] + 0.05
        hold = 5 * len(marks)
        mm = m.minutes("10:10:00") + hold
        t = trade(side=side, hold=hold, exit_=f"{mm // 60:02d}:{mm % 60:02d}:00", exit_fill=round(exit_fill, 10))
        return t, m.index_trace(rows(t["date"], t["entryTime"], marks, spxs, vixs))

    def test_call_adverse_is_up_and_put_adverse_is_down(self):
        t, tbd = self.build("CALL")
        p, why = m.path_of(t, tbd, R)
        self.assertEqual((p["spxAdverseAtExit"], p["spxAdverseMax"], p["vixMoveAtExit"]), (F(12), F(12), F(1)))
        t, tbd = self.build("PUT")
        p, why = m.path_of(t, tbd, R)
        self.assertEqual((p["spxAdverseAtExit"], p["spxAdverseMax"]), (F(-12), F(-5)))

    def test_one_step_stop_and_final_step_share(self):
        t, tbd = self.build(marks=(1.6,), spxs=(6812.0,), vixs=(21.0,))
        p, _ = m.path_of(t, tbd, R)
        self.assertTrue(p["oneStep"])
        self.assertEqual(p["steps"], 1)
        self.assertEqual(p["finalStepShare"], F(1))
        t, tbd = self.build()
        p, _ = m.path_of(t, tbd, R)
        self.assertFalse(p["oneStep"])
        self.assertEqual(p["stepsInLossBeforeExit"], 1)   # 0.9 > the entry model price 0.75
        self.assertEqual(p["finalStepShare"], (F(16, 10) - F(9, 10)) / (F(16, 10) - F(75, 100)))

    def test_unsupported_paths_are_unanswerable_not_interpolated(self):
        t, tbd = self.build()
        self.assertEqual(m.path_of(t, {}, R), (None, "NO_STEPS"))
        t2 = dict(t, holdMinutes=15)
        self.assertEqual(m.path_of(t2, tbd, R)[1], "STEPS_INCOMPLETE")
        t3 = dict(t, exitFill=1.0)
        self.assertEqual(m.path_of(t3, tbd, R)[1], "EXIT_MARK_MISMATCH")
        tbd2 = m.index_trace(rows(t["date"], t["entryTime"], (0.9, 1.6), (6805.0, 6812.0), (20.5, 21.0)))
        tbd2[t["date"]][0]["markPrice"] = None
        self.assertEqual(m.path_of(t, tbd2, R)[1], "FIELD_MISSING")

    def test_outcome_groups(self):
        self.assertEqual(m.outcome_group(trade(hold=10)), "RAPID_STOP")
        self.assertEqual(m.outcome_group(trade(hold=15)), "OTHER_STOP")
        self.assertEqual(m.outcome_group(trade(reason="TAKE_PROFIT")), "TAKE_PROFIT")
        self.assertEqual(m.outcome_group(trade(reason="TIME")), "OTHER_EXIT")


class Coverage(unittest.TestCase):
    def test_outcome_free_and_unanswerable_for_a_cell_without_a_trace(self):
        t, tbd = PathMeasures.build(PathMeasures(), "CALL")
        runs = {("v3", "a1.0-b1.0"): {"trades": [t], "trace": [x for v in tbd.values() for x in v]},
                ("v25", "a0.6-b0.6"): {"trades": [trade()], "trace": None}}
        out = m.coverage(runs)
        text = json.dumps(out).lower()
        for w in m.FORBIDDEN_COVERAGE_WORDS:
            self.assertNotIn(w, text)
        self.assertEqual(out["cells"]["v3:a1.0-b1.0"]["tradesWithCompleteStepPath"], 1)
        self.assertFalse(out["cells"]["v25:a0.6-b0.6"]["traceAvailable"])
        self.assertIn("unanswerable", out["cells"]["v25:a0.6-b0.6"])

    def test_missing_fields_are_counted(self):
        t = trade()
        del t["entryEmPts"]
        out = m.coverage({("v3", "a1.0-b1.0"): {"trades": [t], "trace": None}})
        self.assertEqual(out["cells"]["v3:a1.0-b1.0"]["missingTradeField"]["entryEmPts"], 1)


class Provenance(unittest.TestCase):
    def test_a_hash_mismatch_is_a_stop_before_any_parse(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "x.json"
            p.write_text("{not json", encoding="utf-8")
            with self.assertRaises(m.Stop):
                m.read_verified(p, "0" * 64, "x")
            self.assertEqual(m.read_verified(p, m.sha(p.read_bytes()), "x"), b"{not json")

    def test_outputs_are_create_only(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "o.json"
            m.create_only(p, {"a": 1})
            with self.assertRaises(FileExistsError):
                m.create_only(p, {"a": 2})
            b = p.read_bytes()
            self.assertTrue(b.endswith(b"\n") and b"\r" not in b and not b.startswith(b"\xef\xbb\xbf"))

    def test_cross_check_detects_a_tampered_total(self):
        ts = [trade()]
        runs = {(a, c): {"trades": ts, **R} for a in ("v3", "v25") for c in m.CELLS}
        mm = m.metrics(ts, ["d"], R)
        cell = {"trades": mm["trades"], "total": mm["net"], "stopCount": mm["stops"], "first5": mm["rapid5"], "first10": mm["rapid10"],
                "overshootGross": mm["overshootTotal"], "worst5": mm["worst5"], "worst10": mm["worst10"]}
        desc = {"comparison": {"cells": {c: {"A": {"combined": dict(cell)}, "E": {"combined": dict(cell)}} for c in m.CELLS}}}
        self.assertEqual(m.cross_checks(runs, desc, {}, ["d"]), [])
        desc["comparison"]["cells"]["a0.6-b1.0"]["E"]["combined"]["total"] += 0.01
        self.assertTrue(m.cross_checks(runs, desc, {}, ["d"]))

    def test_the_decision_binding_count_is_checked(self):
        ts = [trade()]
        runs = {(a, c): {"trades": ts, "trace": None, **R} for a in ("v3", "v25") for c in m.CELLS}
        mm = m.metrics(ts, ["d"], R)
        cell = {"trades": mm["trades"], "total": mm["net"], "stopCount": mm["stops"], "first5": mm["rapid5"], "first10": mm["rapid10"],
                "overshootGross": mm["overshootTotal"], "worst5": mm["worst5"], "worst10": mm["worst10"]}
        desc = {"comparison": {"cells": {c: {"A": {"combined": dict(cell)}, "E": {"combined": dict(cell)}} for c in m.CELLS}}}
        with self.assertRaises(m.Stop) as cm:
            m.analyze(runs, desc, {"development": ["d"], "reference": []}, ["d"])
        self.assertIn("decision-binding", str(cm.exception))


class Stats(unittest.TestCase):
    def test_empty_groups_give_none(self):
        self.assertIsNone(m.mean([]))
        self.assertIsNone(m.median([]))
        self.assertEqual(m.mean([F(1), F(2)]), 1.5)

    def test_period_split_and_exact_numbers(self):
        per = {"development": ["a"], "reference": ["b"]}
        ts = [trade(date="a"), trade(date="b")]
        s = m.split_periods(ts, per)
        self.assertEqual((len(s["combined"]), len(s["development"]), len(s["reference"])), (2, 1, 1))
        self.assertEqual(m.ex(0.1) + m.ex(0.2), F(3, 10))


if __name__ == "__main__":
    unittest.main()
