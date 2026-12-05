"""Synthetic tests for scripts/m017-late-session-risk.py (no real run, raw file or probe output is read)."""
import copy
import hashlib
import importlib.util
import json
import math
import random
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent


def _load(name, filename):
    spec = importlib.util.spec_from_file_location(name, HERE / filename)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


m = _load("m017", "m017-late-session-risk.py")
m16 = m.m16
CFG = json.loads((m.REPO / m.CELL_CONFIGS["1-1"]).read_text(encoding="utf-8"))
ST = m16.exit_settings(CFG)
HOLD_MARK = 0.8          # between TP (0.2375) and SL (1.9) for an entry price of 1.0 in the base cell


def trade(t0=600, side="CALL", short=5050.0, long=5060.0, price=1.0, date="2026-05-04", em=20.0):
    return {"date": date, "side": side, "shortStrike": short, "longStrike": long, "entryTime": f"{m.hhmm(t0)}:00",
            "entryPrice": price, "entryEmPts": em, "callScore": 7 if side == "CALL" else 0,
            "putScore": 7 if side == "PUT" else 0}


def at(v, t):
    return v(t) if callable(v) else v


def mark_at(marks, t, default):
    v = marks.get(t, default)
    if v == "INVALID":
        return None, m16.INVALID_PRICE
    if v is None:
        return None, m16.DATA_INSUFFICIENT
    return float(v), None


def path_of(marks, t0, spx=5000.0, vix=20.0, default=HOLD_MARK):
    out = []
    for t in m16.held_steps(t0):
        raw, reason = mark_at(marks, t, default)
        out.append({"t": t, "raw": raw, "reason": reason, "spx": at(spx, t), "vix": at(vix, t), "source": "trace"})
    return out


def quality(spx_ok=True, vix_ok=True):
    return {"spx": {"status": "VALID" if spx_ok else "STALE", "ageMinutes": 5},
            "vix": {"status": "VALID" if vix_ok else "MISSING", "ageMinutes": 0}}


def trace_row(tr, t, spx, vix=20.0):
    return {"date": tr["date"], "time": f"{m.hhmm(t)}:00", "side": tr["side"],
            "facts": {"time": m.hhmm(t), "spx": spx, "vix": vix, "minutesToClose": 960 - t},
            "quality": quality(spx is not None, vix is not None)}


def ctx_of(tr, marks, spx=5000.0, vix=20.0, default=HOLD_MARK, last_bar=(955, 5000.0)):
    t0 = m.step(tr["entryTime"])
    entry = {"decision": "OPEN", "facts": {"spx": at(spx, t0), "vix": at(vix, t0), "minutesToClose": 960 - t0},
             "candidate": {"shortStrike": tr["shortStrike"], "longStrike": tr["longStrike"], "price": tr["entryPrice"]}}
    return {"trace": {t0: entry}, "path": path_of(marks, t0, spx, vix, default), "lastBar": last_bar}


def analyze(tr, marks, spx=5000.0, vix=20.0, scenario=None, default=HOLD_MARK, last_bar=(955, 5000.0)):
    st = m16.exit_settings(CFG, scenario)
    return m.analyze_trade(tr, ctx_of(tr, marks, spx, vix, default, last_bar), scenario, st)


def row_at(r, t):
    return next(x for x in r["rows"] if x["t"] == t)


# ---------------------------------------------------------------- distance (design 4.4)

class Distance(unittest.TestCase):
    def test_signed_distance_call_put_mirror(self):
        c, p = trade(side="CALL", short=5020.0, long=5030.0), trade(side="PUT", short=4980.0, long=4970.0)
        for spx, want in ((5000.0, 20.0), (5020.0, 0.0), (5030.0, -10.0)):
            self.assertEqual(m.distance_state(c, spx, 20.0, 900)["rawDistance"], want)
        for spx, want in ((5000.0, 20.0), (4980.0, 0.0), (4970.0, -10.0)):
            self.assertEqual(m.distance_state(p, spx, 20.0, 900)["rawDistance"], want)
        a, b = m.distance_state(c, 5000.0, 20.0, 900), m.distance_state(p, 5000.0, 20.0, 900)
        self.assertEqual(a["d3"], b["d3"])
        self.assertEqual(a["distanceEntryEm"], 1.0)        # 20 / entryEmPts 20

    def test_em_remaining_uses_the_engine_expiration_and_shrinks(self):
        self.assertEqual(m.EXPIRATION, 960)
        em = m.em_remaining(5000.0, 20.0, 900)
        self.assertAlmostEqual(em, 5000 * 0.2 * math.sqrt(60 / (252 * 390)), places=12)
        series = [m.em_remaining(5000.0, 20.0, t) for t in range(900, 945, 5)]
        self.assertTrue(all(a > b for a, b in zip(series, series[1:])))
        d3 = [m.distance_state(trade(), 5000.0, 20.0, t)["d3"] for t in range(900, 945, 5)]
        self.assertTrue(all(a < b for a, b in zip(d3, d3[1:])), d3)   # an unmoved OTM position looks farther
        self.assertEqual(m.distance_state(trade(), 5000.0, 20.0, 900)["remainingMinutes"], 60)

    def test_validity(self):
        tr = trade()
        self.assertIsNone(m.distance_state(tr, 5000.0, 20.0, 900)["invalid"])
        for spx in (None, float("nan"), 0.0, -1.0, float("inf")):
            s = m.distance_state(tr, spx, 20.0, 900)
            self.assertEqual(s["invalid"], "SPX_INVALID")
            self.assertIsNone(s["d3"])
        for vix in (None, float("nan"), 0.0, -3.0, float("inf")):
            s = m.distance_state(tr, 5000.0, vix, 900)
            self.assertEqual(s["invalid"], "VIX_INVALID")
            self.assertIsNone(s["d3"])
            self.assertEqual(s["rawDistance"], 50.0)          # D1 is still reported
        self.assertEqual(m.distance_state(tr, 5000.0, 20.0, 960)["invalid"], "EM_INVALID")

    def test_near_is_inclusive_at_k(self):
        self.assertEqual(m.K, 1.0)
        self.assertTrue(m.near(1.0))
        self.assertFalse(m.near(math.nextafter(1.0, 2.0)))
        self.assertTrue(m.near(0.0))
        self.assertTrue(m.near(-0.4))
        self.assertFalse(m.near(None))

    def test_distance_and_pnl_groups(self):
        self.assertEqual(m.distance_group(-1.0, -0.1), "ITM_OR_ATM")
        self.assertEqual(m.distance_group(0.0, 0.0), "ITM_OR_ATM")
        self.assertEqual(m.distance_group(0.0, None), "ITM_OR_ATM")
        self.assertEqual(m.distance_group(5.0, 1.0), "NEAR")
        self.assertEqual(m.distance_group(5.0, 1.01), "FAR")
        self.assertEqual(m.distance_group(5.0, None), "UNKNOWN")
        self.assertEqual(m.distance_group(None, None), "UNKNOWN")
        self.assertEqual(m.BREAKEVEN_USD, 10.0)
        for pnl, want in ((10.0, "BREAKEVEN"), (-10.0, "BREAKEVEN"), (10.01, "PROFIT"), (-10.01, "LOSS"),
                          (None, None)):
            self.assertEqual(m.pnl_group(pnl), want)

    def test_expiration_comes_from_the_pricing_config(self):
        self.assertEqual(m.expiration_minute({"time": {"expiration": "16:00"}}), 960)
        with self.assertRaisesRegex(ValueError, "16:00"):
            m.expiration_minute({"time": {"expiration": "13:00"}})


# ---------------------------------------------------------------- groups (design 3)

class Groups(unittest.TestCase):
    def test_each_trade_is_in_one_group(self):
        self.assertEqual(analyze(trade(600), {700: 0.2})["group"], "CLOSED_BEFORE_1500")
        self.assertEqual(analyze(trade(900), {})["group"], "ENTRY_1500")
        self.assertEqual(analyze(trade(600), {900: 2.0})["group"], "V3_EXIT_AT_1500")
        self.assertEqual(analyze(trade(895), {})["group"], "HELD_PAST_1500")
        self.assertEqual(analyze(trade(600), {900: None})["group"], "HELD_PAST_1500")

    def test_an_entry_after_1500_stops(self):
        with self.assertRaisesRegex(ValueError, "after 15:00"):
            analyze(trade(905), {})


# ---------------------------------------------------------------- candidate A (design 4.2)

def late_marks():
    return {900: 0.5, 905: 0.9, 910: 0.6, **{t: 0.4 for t in range(915, 945, 5)}, 945: 0.3}


class CandidateA(unittest.TestCase):
    def test_a_1455_entry_is_closed_at_1500(self):
        r = analyze(trade(895), late_marks())
        self.assertEqual((r["trade"]["exitTime"], r["trade"]["exitReason"]), (945, "TIME"))
        self.assertAlmostEqual(r["trade"]["netPnl"], 60.0, places=9)
        a = r["A"]
        self.assertTrue(a["executed"])
        self.assertEqual((a["scheduled"], a["exitTime"], a["delay"], a["status"]), (900, 900, 0, "EXACT_1500"))
        self.assertEqual(a["missingSteps"], [])
        t = a["trade"]
        self.assertEqual((t["exitTime"], t["exitReason"], t["holdMinutes"], t["lateMinutes"]), (900, "EARLY_A", 5, 0))
        self.assertAlmostEqual(t["exitFill"], 0.55, places=12)
        self.assertAlmostEqual(t["netPnl"], 40.0, places=9)
        self.assertEqual({k: t[k] for k in ("date", "side", "entryTime", "shortStrike", "longStrike", "entryPrice",
                                             "entryFill")},
                         {k: r["trade"][k] for k in ("date", "side", "entryTime", "shortStrike", "longStrike",
                                                     "entryPrice", "entryFill")})
        self.assertFalse(r["B"]["executed"])
        self.assertEqual(r["B"]["trade"], r["trade"])

    def test_a_1500_entry_keeps_v3_in_both_variants(self):
        r = analyze(trade(900), {945: 0.7}, spx=5045.0)          # near the strike from the start
        self.assertEqual(r["group"], "ENTRY_1500")
        self.assertEqual(r["trade"]["exitTime"], 945)
        for v in ("A", "B"):
            self.assertFalse(r[v]["executed"])
            self.assertEqual(r[v]["trade"], r["trade"])
        self.assertEqual(r["A"]["notExecutedReason"], "ENTRY_1500")
        self.assertEqual(r["rows"][0]["t"], 905)                   # no evaluation at the entry step

    def test_stop_or_take_profit_at_1500_keeps_v3(self):
        for mark, reason in ((2.0, "STOP_LOSS"), (0.2, "TAKE_PROFIT")):
            r = analyze(trade(600), {900: mark}, spx=5045.0)
            self.assertEqual(r["group"], "V3_EXIT_AT_1500")
            self.assertEqual((r["trade"]["exitTime"], r["trade"]["exitReason"]), (900, reason))
            self.assertEqual(r["A"]["notExecutedReason"], "V3_EXIT_AT_1500")
            self.assertIsNone(r["A"]["status"])
            for v in ("A", "B"):
                self.assertFalse(r[v]["executed"])
                self.assertEqual(r[v]["trade"], r["trade"])

    def test_missing_mark_at_1500_defers_to_the_first_valid_hold_step(self):
        r = analyze(trade(600), {900: None, 905: "INVALID", 910: 0.6})
        a = r["A"]
        self.assertTrue(a["executed"])
        self.assertEqual((a["scheduled"], a["exitTime"], a["delay"], a["status"]),
                         (900, 910, 10, "DELAYED_VALID_STEP"))
        self.assertEqual(a["missingSteps"], [{"t": 900, "reason": "DATA_INSUFFICIENT"},
                                             {"t": 905, "reason": "INVALID_PRICE"}])
        self.assertEqual(a["missingMarkReason"], "DATA_INSUFFICIENT")
        self.assertIsNone(a["notExecutedReason"])
        self.assertAlmostEqual(a["trade"]["exitFill"], 0.65, places=12)    # the 15:10 mark, never back-filled
        r2 = analyze(trade(600), {900: "INVALID", 905: 0.6})
        self.assertEqual(r2["A"]["missingMarkReason"], "INVALID_PRICE")
        self.assertEqual(r2["A"]["exitTime"], 905)

    def test_no_valid_step_before_1545_keeps_v3(self):
        r = analyze(trade(600), {t: None for t in range(900, 945, 5)} | {945: 0.7})
        self.assertEqual((r["trade"]["exitTime"], r["trade"]["exitReason"]), (945, "TIME"))
        a = r["A"]
        self.assertFalse(a["executed"])
        self.assertEqual(a["notExecutedReason"], "NO_VALID_STEP_BEFORE_1545")
        self.assertEqual(a["status"], "NO_VALID_EXIT")
        self.assertEqual([x["t"] for x in a["missingSteps"]], list(range(900, 945, 5)))   # recorded, not filled
        self.assertEqual(a["missingMarkReason"], "DATA_INSUFFICIENT")
        self.assertIsNone(a["exitTime"])
        self.assertEqual(a["trade"], r["trade"])

    def test_a_v3_exit_before_the_deferred_step_keeps_v3(self):
        r = analyze(trade(600), {900: None, 905: 2.0})
        self.assertEqual((r["trade"]["exitTime"], r["trade"]["exitReason"]), (905, "STOP_LOSS"))
        self.assertFalse(r["A"]["executed"])
        self.assertEqual(r["A"]["notExecutedReason"], "V3_EXIT_FIRST")
        self.assertEqual(r["A"]["status"], "NO_VALID_EXIT")
        self.assertEqual(r["continuation"]["kind"], "NO_VALID_EXIT")
        self.assertEqual(r["A"]["trade"], r["trade"])

    def test_positions_closed_before_1500_are_identical(self):
        r = analyze(trade(600), {700: 0.2}, spx=5060.0)
        self.assertEqual(r["group"], "CLOSED_BEFORE_1500")
        for v in ("A", "B"):
            self.assertFalse(r[v]["executed"])
            self.assertEqual(r[v]["trade"], r["trade"])
        self.assertIsNone(r["state1500"])
        self.assertIsNone(r["continuation"])


# ---------------------------------------------------------------- candidate B (design 4.3)

class CandidateB(unittest.TestCase):
    def test_first_trigger_at_1540(self):
        r = analyze(trade(600), {940: 1.2, 945: 1.5}, spx=lambda t: 5040.0 if t >= 940 else 5000.0)
        b = r["B"]
        self.assertTrue(b["executed"])
        self.assertEqual(b["trigger"], 940)
        self.assertEqual([c["t"] for c in b["checks"]], list(range(900, 945, 5)))
        self.assertTrue(all(not c["near"] for c in b["checks"][:-1]))
        self.assertLessEqual(b["checks"][-1]["d3"], 1.0)
        self.assertEqual((b["trade"]["exitTime"], b["trade"]["exitReason"]), (940, "EARLY_B"))
        self.assertAlmostEqual(b["trade"]["netPnl"], -30.0, places=9)
        self.assertAlmostEqual(r["trade"]["netPnl"], -60.0, places=9)
        self.assertEqual(r["A"]["exitTime"], 900)

    def test_no_dynamic_exit_at_1545(self):
        r = analyze(trade(600), {945: 0.7}, spx=lambda t: 5048.0 if t >= 945 else 5000.0)
        self.assertEqual((r["trade"]["exitTime"], r["trade"]["exitReason"]), (945, "TIME"))
        self.assertFalse(r["B"]["executed"])
        self.assertEqual(r["B"]["trade"], r["trade"])
        self.assertEqual(r["B"]["checks"][-1]["t"], 940)

    def test_no_check_after_1540_when_v3_holds_past_1545(self):
        r = analyze(trade(600), {945: None, 950: 0.7}, spx=lambda t: 5048.0 if t >= 945 else 5000.0)
        self.assertEqual((r["trade"]["exitTime"], r["trade"]["exitReason"]), (950, "TIME_LATE"))
        self.assertFalse(r["B"]["executed"])
        self.assertEqual(r["B"]["checks"][-1]["t"], 940)
        self.assertEqual(r["B"]["trade"], r["trade"])

    def test_itm_and_atm_trigger_at_1500(self):
        for spx in (5050.0, 5060.0):
            r = analyze(trade(600), {}, spx=lambda t, s=spx: s if t >= 900 else 5000.0)
            self.assertEqual(r["B"]["trigger"], 900)
            self.assertLessEqual(r["B"]["checks"][0]["d3"], 0.0)
        p = trade(600, side="PUT", short=4950.0, long=4940.0)
        r = analyze(p, {}, spx=lambda t: 4945.0 if t >= 900 else 5000.0)
        self.assertEqual(r["B"]["trigger"], 900)

    def test_far_otm_keeps_v3(self):
        r = analyze(trade(600), late_marks())
        self.assertFalse(r["B"]["executed"])
        self.assertEqual(len(r["B"]["checks"]), 9)
        self.assertEqual(r["B"]["trade"], r["trade"])

    def test_d3_exactly_one_triggers(self):
        with mock.patch.object(m, "em_remaining", return_value=50.0):
            r = analyze(trade(600), {})                        # D1 = 50 at spx 5000
            self.assertEqual(r["B"]["checks"][0]["d3"], 1.0)
            self.assertEqual(r["B"]["trigger"], 900)
        with mock.patch.object(m, "em_remaining", return_value=math.nextafter(50.0, 0.0)):
            r = analyze(trade(600), {})
            self.assertFalse(r["B"]["executed"])

    def test_unknown_vix_waits_for_the_next_valid_step(self):
        vix = {900: None, 905: float("nan"), 910: 0.0}
        r = analyze(trade(600), {}, spx=5045.0, vix=lambda t: vix.get(t, 20.0))
        b = r["B"]
        self.assertEqual(b["trigger"], 915)
        self.assertEqual([c["invalid"] for c in b["checks"]], ["VIX_INVALID"] * 3 + [None])
        self.assertTrue(all(c["d3"] is None for c in b["checks"][:3]))

    def test_missing_mark_blocks_b_at_that_step(self):
        r = analyze(trade(600), {900: None, 905: "INVALID"}, spx=5045.0)
        b = r["B"]
        self.assertEqual(b["trigger"], 910)
        self.assertEqual([c["invalid"] for c in b["checks"]],
                         ["MARK_DATA_INSUFFICIENT", "MARK_INVALID_PRICE", None])
        self.assertEqual(r["A"]["exitTime"], 910)

    def test_b_needs_nothing_else(self):
        r = analyze(trade(600), {900: 0.3}, spx=5045.0)        # in profit, no worsening, no VIX rise
        self.assertEqual(r["B"]["trigger"], 900)
        self.assertGreater(r["B"]["trade"]["netPnl"], 0)

    def test_v3_exit_on_the_same_step_keeps_v3(self):
        r = analyze(trade(600), {905: 0.2}, spx=lambda t: 5045.0 if t >= 905 else 5000.0)
        self.assertEqual((r["trade"]["exitTime"], r["trade"]["exitReason"]), (905, "TAKE_PROFIT"))
        self.assertFalse(r["B"]["executed"])
        self.assertEqual(r["B"]["trade"], r["trade"])

    def test_call_put_mirror(self):
        c = analyze(trade(600, short=5040.0, long=5050.0), {}, spx=lambda t: 5028.0 if t >= 920 else 5000.0)
        p = analyze(trade(600, side="PUT", short=4960.0, long=4950.0), {},
                    spx=lambda t: 4972.0 if t >= 920 else 5000.0)
        self.assertEqual(c["B"]["trigger"], p["B"]["trigger"])
        self.assertEqual(c["B"]["trigger"], 920)


# ---------------------------------------------------------------- the four cells

class Cells(unittest.TestCase):
    def test_four_cells_use_their_own_marks_and_fills(self):
        tr = trade(600)
        spx = lambda t: 5040.0 if t >= 920 else 5000.0          # noqa: E731
        for cell in m.CELLS:
            sc = m.CELL_SCENARIOS[cell]
            st = m16.exit_settings(CFG, sc)
            r = analyze(tr, {}, spx=spx, scenario=sc)
            fill = m16.entry_fill(1.0, sc, st)
            self.assertAlmostEqual(r["trade"]["entryFill"], fill, places=12)
            mark900 = m16.cell_mark(HOLD_MARK, 5000.0, "CALL", 5050.0, 5060.0, sc, st["width"])
            self.assertAlmostEqual(r["A"]["trade"]["exitFill"], mark900 + 0.05, places=12)
            self.assertAlmostEqual(r["A"]["trade"]["netPnl"], (fill - mark900 - 0.05) * 100, places=9)
            self.assertEqual(r["B"]["trigger"], 920, cell)


# ---------------------------------------------------------------- diagnostics (design 5)

class Diagnostics(unittest.TestCase):
    def test_state_at_1500_and_exact_continuation(self):
        r = analyze(trade(895), late_marks())
        s = r["state1500"]
        self.assertEqual((s["entryTime"], s["holdingMinutes"], s["markValid"]), ("14:55:00", 5, True))
        self.assertAlmostEqual(s["entryFill"], 0.95, places=12)
        self.assertAlmostEqual(s["estExitFill"], 0.55, places=12)
        self.assertAlmostEqual(s["estPnl"], 40.0, places=9)
        self.assertEqual((s["originalExitTime"], s["originalExitReason"]), ("15:45", "TIME"))
        self.assertAlmostEqual(s["originalNetPnl"], 60.0, places=9)
        self.assertEqual((s["rawDistance"], s["distanceEntryEm"], s["remainingMinutes"], s["vix"]),
                         (50.0, 2.5, 60, 20.0))
        self.assertAlmostEqual(s["d3"], 50.0 / m.em_remaining(5000.0, 20.0, 900), places=12)
        self.assertAlmostEqual(s["remainingProfitPotential"], 50.0, places=9)   # (0.55 - 0.05) x 100
        self.assertEqual((s["pnlGroup"], s["distanceGroup"]), ("PROFIT", "FAR"))
        c = r["continuation"]
        self.assertEqual((c["kind"], c["anchor"], c["unvaluedMinutes"]), ("EXACT_1500", 900, 0))
        self.assertAlmostEqual(c["value"], 20.0, places=9)

    def test_delayed_continuation_is_labelled_with_its_step(self):
        r = analyze(trade(600), {900: None, 905: 0.6, 945: 0.3})
        self.assertFalse(r["state1500"]["markValid"])
        self.assertIsNone(r["state1500"]["estPnl"])
        c = r["continuation"]
        self.assertEqual((c["kind"], c["anchor"], c["unvaluedMinutes"]), ("DELAYED_VALID_STEP", 905, 5))
        self.assertAlmostEqual(c["value"], 60.0 - 30.0, places=9)       # holding on from 15:05, not from 15:00
        k = r["risk"]
        self.assertEqual((k["anchor"], k["unvaluedMinutesBeforeAnchor"]), (905, 5))
        r2 = analyze(trade(600), {t: None for t in range(900, 945, 5)} | {945: 0.7})
        self.assertEqual(r2["continuation"], {"kind": "NO_VALID_EXIT", "anchor": None, "value": None,
                                              "unvaluedMinutes": None})
        self.assertIsNone(r2["risk"])

    def test_v3_exit_at_1500_has_zero_continuation(self):
        r = analyze(trade(600), {900: 2.0})
        self.assertEqual(r["continuation"]["kind"], "EXACT_1500")
        self.assertEqual(r["continuation"]["value"], 0.0)

    def test_unresolved_and_settled(self):
        none_after = {t: None for t in range(905, 965, 5)}
        r = analyze(trade(600), {900: 0.5, **none_after}, last_bar=None)
        self.assertEqual(r["trade"]["exitReason"], "UNRESOLVED")
        self.assertEqual(r["continuation"]["kind"], "EXACT_1500")
        self.assertIsNone(r["continuation"]["value"])
        self.assertTrue(r["A"]["executed"])
        r = analyze(trade(600), {900: 0.5, **none_after}, last_bar=(955, 5000.0))
        self.assertEqual(r["trade"]["exitReason"], "SETTLED_AT_CLOSE")
        self.assertAlmostEqual(r["continuation"]["value"], 95.0 - 40.0, places=9)

    def test_late_risk_uses_only_the_holding_path(self):
        r = analyze(trade(600), {900: 0.5, 905: 0.4, 910: 0.2, 915: 3.0},
                    spx=lambda t: 5060.0 if t >= 915 else 5000.0)
        self.assertEqual((r["trade"]["exitTime"], r["trade"]["exitReason"]), (910, "TAKE_PROFIT"))
        k = r["risk"]
        self.assertEqual((k["anchor"], k["pathEnd"], k["steps"]), (900, 910, 3))
        self.assertEqual(k["maxAdverseMarkUsd"], 0.0)
        self.assertAlmostEqual(k["maxFavorableMarkUsd"], 30.0, places=9)
        self.assertEqual(k["maxStepAdverseUsd"], 0.0)
        self.assertEqual(k["maxAdverseMovePts"], 0.0)
        self.assertFalse(k["touchedShortStrike"])               # the 15:15 touch is after v3's exit

    def test_late_risk_on_a_held_path(self):
        r = analyze(trade(895), late_marks(), spx=lambda t: {905: 5030.0, 910: 5052.0}.get(t, 5000.0))
        k = r["risk"]
        self.assertEqual((k["anchor"], k["pathEnd"], k["steps"]), (900, 945, 10))
        self.assertAlmostEqual(k["maxAdverseMarkUsd"], 40.0, places=9)
        self.assertAlmostEqual(k["maxFavorableMarkUsd"], 20.0, places=9)
        self.assertAlmostEqual(k["maxStepAdverseUsd"], 40.0, places=9)
        self.assertAlmostEqual(k["maxAdverseMovePts"], 52.0, places=9)
        self.assertTrue(k["touchedShortStrike"])

    def test_remaining_profit_uses_the_same_fill_and_cost_model(self):
        self.assertAlmostEqual(m.remaining_profit(0.95, 0.55, ST), 50.0, places=9)
        with_fees = dict(ST, commission=0.65)
        self.assertAlmostEqual(m.remaining_profit(0.95, 0.55, with_fees), 50.0, places=9)   # the fees cancel
        self.assertAlmostEqual(m.remaining_profit(0.95, 0.05, ST), 0.0, places=12)          # zero mark already
        self.assertAlmostEqual(m.remaining_profit(0.95, 0.06, ST), 1.0, places=9)           # very little left

    def test_risk_groups_keep_exact_and_delayed_apart(self):
        res = [analyze(trade(600, date="2026-05-04"), {900: 0.5, 905: 0.9, 945: 0.3}),
               analyze(trade(600, date="2026-05-05"), {900: None, 905: 0.6, 910: 1.0, 945: 0.3}),
               analyze(trade(600, date="2026-05-06"), {t: None for t in range(900, 945, 5)} | {945: 0.7})]
        g = m.risk_groups(res)["combined"]
        self.assertEqual((g["EXACT_1500"]["count"], g["DELAYED_VALID_STEP"]["count"]), (1, 1))
        self.assertAlmostEqual(g["EXACT_1500"]["maxAdverseMarkUsd"]["max"], 40.0, places=9)
        self.assertAlmostEqual(g["DELAYED_VALID_STEP"]["maxAdverseMarkUsd"]["max"], 40.0, places=9)  # from 15:05

    def test_a_gap_breaks_the_step_change(self):
        r = analyze(trade(600), {900: 0.5, 905: None, 910: 1.5, 915: 1.6, 945: 0.3})
        self.assertAlmostEqual(r["risk"]["maxStepAdverseUsd"], 10.0, places=9)   # 1.5 -> 1.6 only
        self.assertAlmostEqual(r["risk"]["maxAdverseMarkUsd"], 110.0, places=9)


# ---------------------------------------------------------------- logic consistency (design 6)

def some_results(scenario=None):
    spx_near = lambda t: 5045.0 if t >= 920 else 5000.0          # noqa: E731
    cases = [(trade(600, date="2026-05-04"), {700: 0.2}, 5000.0),
             (trade(895, date="2026-05-05"), late_marks(), 5000.0),
             (trade(900, date="2026-06-01"), {945: 0.7}, 5045.0),
             (trade(600, date="2026-06-02"), {900: 2.0}, 5000.0),
             (trade(600, date="2026-09-14"), {920: 1.1, 945: 1.4}, spx_near),
             (trade(600, side="PUT", short=4950.0, long=4940.0, date="2026-10-05"), {900: None, 905: 0.6}, 5000.0)]
    return [analyze(tr, mk, spx=s, scenario=scenario) for tr, mk, s in cases]


class Consistency(unittest.TestCase):
    def test_clean_results(self):
        self.assertEqual(m.consistency_problems(some_results()), [])

    def test_violations_are_reported(self):
        res = some_results()
        bad = copy.deepcopy(res)
        bad[1]["A"]["exitTime"] = 945                 # not strictly before v3's exit
        bad[4]["A"]["executed"] = False               # B without A
        bad[0]["B"]["trade"] = dict(bad[0]["B"]["trade"], netPnl=1.0)   # an unaffected trade changed
        bad[2]["A"]["executed"] = True                # a 15:00 entry closed by A
        msgs = " | ".join(m.consistency_problems(bad))
        for part in ("not a HOLD step strictly before", "B executed without A", "differs from v3", "ENTRY_1500"):
            self.assertIn(part, msgs)

    def test_groups_cover_every_trade_once(self):
        res = some_results()
        self.assertEqual(m.group_count_problems(res, 6), [])
        self.assertEqual(len(m.group_count_problems(res, 7)), 1)
        bad = copy.deepcopy(res)
        bad[0]["group"] = "OTHER"
        self.assertEqual(len(m.group_count_problems(bad, 6)), 2)          # unknown group; five of six held

    def test_wrong_group_or_status_is_reported(self):
        res = some_results()
        bad = copy.deepcopy(res)
        bad[3]["group"] = "HELD_PAST_1500"           # v3 exits at 15:00: V3_EXIT_AT_1500
        bad[1]["A"]["status"] = "DELAYED_VALID_STEP"
        msgs = " | ".join(m.consistency_problems(bad))
        self.assertIn("vs V3_EXIT_AT_1500 from the v3 trade", msgs)
        self.assertIn("status DELAYED_VALID_STEP vs EXACT_1500", msgs)

    def test_no_variant_exit_at_or_after_1545(self):
        res = some_results()
        bad = copy.deepcopy(res)
        bad[4]["B"]["exitTime"] = 945
        bad[4]["B"]["trade"]["exitTime"] = 945
        self.assertIn("not a HOLD step strictly before", " | ".join(m.consistency_problems(bad)))

    def test_coverage_relationship_and_denominators(self):
        res = some_results() + [analyze(trade(600, date="2026-10-06"), {}, spx=5050.0),     # A and B at 15:00
                                analyze(trade(600, date="2026-10-07"), {900: None, 905: 2.0})]  # v3 first, no A
        x = m.coverage_cell(res)
        self.assertEqual((x["trades"], x["heldPast1500"], x["groupsTotal"]), (8, 5, 8))
        ab = {k: v["count"] for k, v in x["AB"].items() if isinstance(v, dict) and "count" in v}
        self.assertEqual(ab, {"both": 2, "aNotB": 2, "bNotA": 0, "neither": 1, "sameStep": 1, "bLaterThanA": 1})
        self.assertEqual(x["AB"]["bMinusAMinutes"], {0: 1, 20: 1})
        self.assertEqual(x["AB"]["sameStep"], {"count": 1, "ofAll": 1 / 8, "ofHeldPast": 1 / 5})
        self.assertEqual((x["B"]["at1500"]["count"], x["B"]["from1505to1540"]["count"]), (1, 1))
        self.assertEqual((x["A"]["V3_EXIT_FIRST"]["count"], x["A"]["NO_VALID_EXIT"]["count"],
                          x["A"]["DELAYED_VALID_STEP"]["count"]), (1, 1, 1))
        self.assertEqual(x["A"]["delayMinutes"], {5: 1})
        self.assertEqual((x["B"]["neverTriggered"]["count"], x["B"]["neverTriggeredChecksTo1540"]["count"],
                          x["B"]["neverTriggeredV3ExitFirst"]["count"]), (3, 2, 1))
        self.assertEqual(x["dataAt1500"]["markValid"]["count"], 3)
        self.assertEqual(x["dataAt1500"]["missingMark"], {"DATA_INSUFFICIENT": 2})

    def test_random_paths_are_consistent(self):
        rng = random.Random(11)
        for cell in m.CELLS:
            res = []
            for i in range(60):
                t0 = rng.choice([600, 840, 890, 895, 900])
                marks = {t: rng.choice([None, "INVALID"]) if rng.random() < 0.1 else round(rng.uniform(0.1, 2.2), 2)
                         for t in range(t0 + 5, 965, 5)}
                side = rng.choice(["CALL", "PUT"])
                tr = trade(t0, side=side, short=5050.0 if side == "CALL" else 4950.0,
                           long=5060.0 if side == "CALL" else 4940.0, date=f"2026-05-{1 + i % 28:02d}")
                spx = {t: 5000.0 + rng.uniform(-60, 60) for t in range(t0, 965, 5)}
                vix = {t: rng.choice([None, 20.0, 20.0, 20.0]) for t in range(t0, 965, 5)}
                res.append(analyze(tr, marks, spx=lambda t, s=spx: s[t], vix=lambda t, v=vix: v[t],
                                   scenario=m.CELL_SCENARIOS[cell], last_bar=rng.choice([None, (955, 5000.0)])))
            self.assertEqual(m.consistency_problems(res), [], cell)
            self.assertEqual(m.group_count_problems(res, 60), [], cell)


# ---------------------------------------------------------------- measures and classification (design 7, 8)

class Measures(unittest.TestCase):
    def test_metrics(self):
        ts = [{"date": "2026-05-04", "netPnl": 30.0, "entryTime": "10:00:00", "entryFill": 0.95, "holdMinutes": 10},
              {"date": "2026-05-05", "netPnl": -10.0, "entryTime": "10:00:00", "entryFill": 0.95, "holdMinutes": 20},
              {"date": "2026-05-06", "netPnl": -20.0, "entryTime": "10:00:00", "entryFill": 0.95, "holdMinutes": 30},
              {"date": "2026-05-07", "netPnl": None, "entryTime": "10:00:00", "entryFill": 0.95, "holdMinutes": 40}]
        x = m.metrics(ts)
        self.assertEqual((x["trades"], x["resolved"], x["wins"], x["losses"]), (4, 3, 1, 2))
        self.assertAlmostEqual(x["netPnl"], 0.0)
        self.assertAlmostEqual(x["winRate"], 1 / 3)
        self.assertAlmostEqual(x["profitFactor"], 1.0)
        self.assertAlmostEqual(x["expectancy"], 0.0)
        self.assertEqual((x["maxLoss"], x["avgLoss"]), (-20.0, -15.0))
        self.assertEqual(x["meanHoldMinutes"], 25.0)
        self.assertIsNone(m.metrics(ts[:1])["profitFactor"])

    def test_dynamic_value(self):
        self.assertEqual(m.dynamic_value({"1-1": 1.0, "0.6-0.6": 1.0, "0.6-1.0": 2.0, "1.0-0.6": -1.0}),
                         "DYNAMIC VALUE")
        self.assertEqual(m.dynamic_value({"1-1": 1.0, "0.6-0.6": 1.0, "0.6-1.0": -2.0, "1.0-0.6": -1.0}),
                         "NO DYNAMIC VALUE")
        self.assertEqual(m.dynamic_value({"1-1": 0.0, "0.6-0.6": 1.0, "0.6-1.0": 2.0, "1.0-0.6": 1.0}),
                         "NO DYNAMIC VALUE")
        self.assertEqual(m.dynamic_value({"1-1": None, "0.6-0.6": 1.0, "0.6-1.0": 2.0, "1.0-0.6": 1.0}),
                         "NO DYNAMIC VALUE")

    def test_measures_and_populations(self):
        res = {c: some_results(m.CELL_SCENARIOS[c]) for c in m.CELLS}
        days = sorted({r["trade"]["date"] for r in res["1-1"]} | {"2026-07-01"})
        out = m.measures(res, {c: days for c in m.CELLS})
        for v in ("A", "B"):
            self.assertIn(out["classification"][v], ("ADVANTAGE", "MIXED", "NO ADVANTAGE"))
        self.assertIn(out["dynamicValue"], ("DYNAMIC VALUE", "NO DYNAMIC VALUE"))
        cell = out["cells"]["1-1"]
        self.assertEqual(set(cell["variants"]), {"A", "B"})
        self.assertEqual(set(cell["variants"]["A"]["periods"]), {"development", "reference", "combined"})
        self.assertEqual(cell["variants"]["A"]["periods"]["combined"]["paired"]["days"], 7)
        pops = cell["populations"]
        n = {k: pops[k]["combined"]["v3"]["trades"] for k in pops}
        self.assertEqual(n, {"all": 6, "heldAt1500": 4, "aTriggered": 3, "bTriggered": 1, "aNotB": 2,
                             "bAfter1500": 1, "entry1500": 1})
        a_all = cell["variants"]["A"]["periods"]["combined"]
        self.assertEqual(a_all["earlyExits"]["count"], 3)
        self.assertIn("lossReduction", a_all["benefitCost"])
        self.assertIn("profitSacrifice", a_all["benefitCost"])
        self.assertEqual(set(cell["BminusA"]), {"development", "reference", "combined"})
        self.assertIn("continuationGroups", cell)
        self.assertLessEqual(len(cell["tail"]), 10)


# ---------------------------------------------------------------- parity and probe reuse (design 6)

class Parity(unittest.TestCase):
    def test_expiration_check(self):
        tr = trade(895)
        rows = {t: {"facts": {"minutesToClose": 960 - t}} for t in range(895, 950, 5)}
        self.assertEqual(m.expiration_problems(tr, rows), [])
        rows[905]["facts"]["minutesToClose"] = 54
        rows[910]["facts"].pop("minutesToClose")
        self.assertEqual(len(m.expiration_problems(tr, rows)), 2)

    def test_asof_check(self):
        tr = trade(895)
        rows = {t: trace_row(tr, t, 5000.0) for t in range(895, 950, 5)}
        rows[895].update(decision="OPEN", candidate={"shortStrike": 5050.0, "longStrike": 5060.0, "price": 1.0})
        probe = {m16.probe_id(tr["date"], t): {"step": m.hhmm(t), "vix": 20.0} for t in range(895, 965, 5)}
        self.assertEqual(m.asof_problems(tr, rows, probe), [])
        bad = copy.deepcopy(rows)
        bad[900]["facts"]["time"] = "15:05"                        # facts not as of the step
        bad[905]["facts"].pop("spx")                               # VALID status without the fact
        bad[910]["quality"]["vix"]["ageMinutes"] = -5              # a source after T
        bad[915].pop("quality")
        bad[895]["candidate"]["shortStrike"] = 5055.0              # not the held strike
        bad_probe = dict(probe, **{m16.probe_id(tr["date"], 920): {"step": "15:20", "vix": 21.0}})
        msgs = m.asof_problems(tr, bad, bad_probe)
        self.assertEqual(len(msgs), 6, msgs)
        for part in ("facts time", "spx status VALID", "vix age -5", "without facts or quality", "probe vix 21.0",
                     "not the trade's"):
            self.assertIn(part, " | ".join(msgs))
        invalid = copy.deepcopy(rows)
        invalid[925]["facts"]["vix"] = None
        invalid[925]["quality"]["vix"]["status"] = "MISSING"
        self.assertEqual(m.asof_problems(tr, invalid, {}), [])     # a missing VIX stated as such is consistent

    def test_em_remaining_check(self):
        tr = trade(600)
        r = analyze(tr, {})
        rows = {t: trace_row(tr, t, 5000.0) for t in range(600, 950, 5)}
        self.assertEqual(m.em_problems(r, rows), [])
        bad = copy.deepcopy(rows)
        bad[910]["facts"]["minutesToClose"] = 45                   # a different expiration reference
        bad[920]["facts"]["vix"] = 21.0                            # replay input not the trace's
        msgs = m.em_problems(r, bad)
        self.assertEqual(len(msgs), 2, msgs)
        self.assertEqual(m.em_problems(analyze(trade(600), {700: 0.2}), bad), [])   # only HELD_PAST_1500

    def test_reuse_problems(self):
        inputs = {"runs": {"1-1": {"runId": "r", "sha256": "a"}}}
        pins = {"parityRecord": "p", "requests": "q", "results": "s", "jar": "j", "rawOverall": "w"}
        files = {"parityRecord": "p", "requests": "q", "results": "s"}
        rec = {"probe": {"requests": {"sha256": "q"}, "results": {"sha256": "s"}}, "jar": {"sha256": "j"},
               "inputs": inputs, "pricingHash": "h", "rawData": {"overall": "w"}}
        self.assertEqual(m.reuse_problems(files, rec, inputs, "h", pins), [])
        bad = copy.deepcopy(rec)
        bad["jar"]["sha256"] = "k"
        bad["pricingHash"] = "g"
        bad["inputs"] = {"runs": {}}
        bad["probe"]["results"]["sha256"] = "t"
        self.assertEqual(len(m.reuse_problems(dict(files, requests="x"), bad, inputs, "h", pins)), 5)

    def test_probe_coverage_problems(self):
        trades = [trade(930, date="2026-05-04")]
        needed = m16.probe_requests(trades)
        results = [{"id": q["id"], "step": q["time"]} for q in needed]
        self.assertEqual(m.probe_coverage_problems(needed, needed, results), [])
        other = copy.deepcopy(needed)
        other[1]["shortStrike"] = 5055.0
        del other[2]
        res = results[:-1] + [results[0]]
        msgs = m.probe_coverage_problems(needed, other, res)
        self.assertEqual(len(msgs), 4, msgs)     # changed request, missing request, missing result, duplicate result

    def test_fresh_probe_command(self):
        with tempfile.TemporaryDirectory() as d:
            raw = Path(d, "rawdata")
            raw.mkdir()
            seen = {}

            def fake_run(cmd, capture_output, text):
                seen["cmd"] = cmd
                Path(cmd[cmd.index("--out") + 1]).write_text("[]", encoding="utf-8")
                return subprocess.CompletedProcess(cmd, 0, "", "")
            with mock.patch.object(m.subprocess, "run", side_effect=fake_run):
                res, files = m.java_probe("java", Path(d, "x.jar"), m.REPO / m.CELL_CONFIGS["1-1"], raw, d)([])
            cmd = seen["cmd"]
            self.assertEqual(res, [])
            for k, v in (("--max-gap", "0"), ("--to", "2026-11-24"), ("--data-dir", str(Path(d)))):
                self.assertEqual(cmd[cmd.index(k) + 1], v)
            self.assertTrue(files["requests"]["path"].endswith("m017-probe-requests.json"))
            self.assertEqual(files["source"], "fresh")


# ---------------------------------------------------------------- provenance and the phases end to end

FRESH = r"""
import importlib.util, json, sys
from pathlib import Path
here = Path(sys.argv[1])
seen = []
orig = importlib.util.spec_from_file_location
def record(name, location=None, *a, **k):
    seen.append(Path(location).resolve().relative_to(here.parent).as_posix())
    return orig(name, location, *a, **k)
importlib.util.spec_from_file_location = record
spec = orig("m017_fresh", here / "m017-late-session-risk.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
print(json.dumps({"loaded": sorted(set(seen)), "binding": mod.code_binding()}))
"""


def fresh_binding():
    with tempfile.TemporaryDirectory() as d:
        probe = Path(d, "probe.py")
        probe.write_text(FRESH, encoding="utf-8")
        r = subprocess.run([sys.executable, str(probe), str(HERE)], capture_output=True, text=True)
    if r.returncode != 0:
        raise AssertionError(r.stderr)
    return json.loads(r.stdout)


def write_raw(raw_dir, date, rng):
    price, cs = 5000.0, []
    for i in range(78):
        lab = 570 + 5 * i
        o = price
        price += rng.gauss(0, 3)
        c = round(price, 2)
        h, low = round(max(o, c) + rng.random(), 2), round(min(o, c) - rng.random(), 2)
        cs.append({"t": m.hhmm(lab), "o": round(o, 2), "h": h, "l": low, "c": c, "vwap": round((h + low + c) / 3, 2)})
    hist = [{"time": f"{m.hhmm(570 + i)}:00", "vix": 20.0, "add": 0} for i in range(390)]
    p = Path(raw_dir, f"{date}.json")
    p.write_text(json.dumps({"market_data": {"spx": {"candles_5m": cs}, "other_indexes_history": hist}}),
                 encoding="utf-8")
    return (570 + 5 * 77, cs[-1]["c"]), hashlib.sha256(p.read_bytes()).hexdigest()


class World:
    """Four synthetic runs (four trades each: held past 15:00 with A only, closed before 15:00, a 15:00 entry, and a
    PUT that B closes at 15:30), raw files and a probe. The cells' trades come from the replay, so P2 tests the
    wiring; the replay itself is tested by hand above."""

    def __init__(self, d):
        self.d = Path(d)
        self.runs, self.raw = self.d / "runs", self.d / "rawdata"
        self.runs.mkdir()
        self.raw.mkdir()
        rng = random.Random(7)
        near_put = lambda t: 4960.0 if t >= 930 else 5000.0           # noqa: E731
        days = [(trade(895, date="2026-05-04"), late_marks(), 5000.0),
                (trade(600, date="2026-06-01"), {700: 0.2}, 5000.0),
                (trade(900, date="2026-09-14"), {945: 0.7}, 5000.0),
                (trade(600, side="PUT", short=4950.0, long=4940.0, date="2026-10-05"), {930: 1.0, 945: 1.3},
                 near_put)]
        self.dates = [tr["date"] for tr, _, _ in days]
        trace, self.probe, raw_hashes = [], [], {}
        cell_trades = {c: [] for c in m.CELLS}
        for tr, marks, spx in days:
            last_bar, raw_hashes[tr["date"]] = write_raw(self.raw, tr["date"], rng)
            t0 = m.step(tr["entryTime"])
            path = path_of(marks, t0, spx)
            base_exit, _ = m16.replay_v3(tr, path, 0.95, None, ST, last_bar)
            for t in range(t0, max(m.EXIT_BY, base_exit["exitTime"]) + 1, 5):
                raw, reason = mark_at(marks, t, HOLD_MARK)
                r = dict(trace_row(tr, t, at(spx, t)), markPrice=None, reason=None)
                if t == t0:
                    r.update(decision="OPEN", candidate={"shortStrike": tr["shortStrike"],
                                                         "longStrike": tr["longStrike"], "price": tr["entryPrice"]})
                elif t <= base_exit["exitTime"]:
                    r.update(decision="CLOSE" if t == base_exit["exitTime"] else "HOLD", markPrice=raw,
                             reason=None if raw is not None else (reason if reason == m16.INVALID_PRICE else
                                                                  "DATA_INSUFFICIENT: spx=STALE"))
                else:
                    r["decision"] = "NO_TRADE"
                trace.append(r)
            self.probe.append({"id": m16.probe_id(tr["date"], t0), "step": m.hhmm(t0), "modelPrice": tr["entryPrice"],
                               "spx": at(spx, t0), "vix": 20.0})
            for t in m16.held_steps(t0):
                raw, reason = mark_at(marks, t, HOLD_MARK)
                pid = m16.probe_id(tr["date"], t)
                self.probe.append({"id": pid, "step": m.hhmm(t), "modelPrice": raw, "spx": at(spx, t), "vix": 20.0,
                                   "reason": None if raw is not None else "PRICER_REFUSED"})
            for c in m.CELLS:
                sc = m.CELL_SCENARIOS[c]
                st = m16.exit_settings(CFG, sc)
                fill = m16.entry_fill(1.0, sc, st)
                e, _ = m16.replay_v3(tr, path, fill, sc, st, last_bar)
                cell_trades[c].append(dict(tr, entryFill=fill, exitTime=f"{m.hhmm(e['exitTime'])}:00",
                                           exitReason=e["exitReason"], exitFill=e["exitFill"], netPnl=e["netPnl"],
                                           lateMinutes=e["lateMinutes"], holdMinutes=e["holdMinutes"]))
        self.base_trades = cell_trades["1-1"]
        for c in m.CELLS:
            sc = m.CELL_SCENARIOS[c]
            a = {"pricingHash": "h"}
            if sc:
                a["priceScenario"] = {"entryMultiplier": sc[0], "markMultiplier": sc[1]}
            run = {"runId": m.RUNS[c], "status": "COMPLETED", "dataDates": self.dates + ["2026-07-01"],
                   "manifest": {"assumptions": a}, "details": {"trades": cell_trades[c], "dataErrors": []}}
            if c == "1-1":
                run["details"]["trace"] = trace
            (self.runs / f"{m.RUNS[c]}.json").write_text(json.dumps(run), encoding="utf-8")
        self.stops = sum(1 for t in self.base_trades if t["exitReason"] == "STOP_LOSS")
        self.raw_overall = hashlib.sha256("".join(f"{d}:{raw_hashes[d]}\n" for d in sorted(raw_hashes))
                                          .encode()).hexdigest()

    def pinned(self, m016=None):
        rec = m16.inputs_record(self.runs, m.CELL_CONFIGS)
        return {"runs": {c: v["sha256"] for c, v in rec["runs"].items()},
                "configs": {c: v["sha256"] for c, v in rec["configs"].items()},
                "pricingConfig": rec["pricingConfig"]["sha256"],
                "m016Probe": m016 or dict(m.PINNED["m016Probe"])}

    def fake_probe(self):
        def run(requests):
            by = {r["id"]: r for r in self.probe}
            res = [by.get(q["id"], {"id": q["id"], "step": None, "reason": "NO_VALID_STEP_WITHIN_GAP"})
                   for q in requests]
            p = self.d / "probe-results.json"
            p.write_text(json.dumps(res), encoding="utf-8")
            return res, {"source": "fresh", "results": {"path": str(p), "sha256": m.m12.sha256(p)}}
        return run

    def m016_files(self, jar="j" * 64):
        req, res, par = self.d / "m016-requests.json", self.d / "m016-results.json", self.d / "m016-parity.json"
        req.write_text(json.dumps(m16.probe_requests(self.base_trades), indent=1) + "\n", encoding="utf-8")
        res.write_text(json.dumps(self.probe, indent=1) + "\n", encoding="utf-8")
        rec = {"probe": {"requests": {"sha256": m.m12.sha256(req)}, "results": {"sha256": m.m12.sha256(res)}},
               "jar": {"sha256": jar}, "inputs": m16.inputs_record(self.runs, m.CELL_CONFIGS), "pricingHash": "h",
               "rawData": {"overall": self.raw_overall}}
        par.write_text(json.dumps({"provenanceRecord": rec}), encoding="utf-8")
        pins = {"parityRecord": m.m12.sha256(par), "requests": m.m12.sha256(req), "results": m.m12.sha256(res),
                "jar": jar, "rawOverall": self.raw_overall}
        return {"parity": par, "requests": req, "results": res}, pins


def patched(w, pins):
    return (mock.patch.object(m16, "EXPECTED_TRADES", 4), mock.patch.object(m16, "EXPECTED_STOPS", w.stops),
            mock.patch.object(m, "PINNED", pins))


class Provenance(unittest.TestCase):
    def test_binding_lists_every_loaded_project_module(self):
        out = fresh_binding()
        paths = [x["path"] for x in out["binding"]["scripts"]]
        self.assertEqual(paths, sorted(paths))
        self.assertEqual(set(out["loaded"]) | {"scripts/m017-late-session-risk.py"}, set(paths))
        self.assertIn("scripts/m016-conditional-early-exit.py", paths)
        self.assertTrue(all(len(x["sha256"]) == 64 for x in out["binding"]["scripts"]))
        self.assertEqual(out["binding"]["design"]["path"],
                         "strategies/odte-spx-credit-spread/research/M017-late-session-risk-management.md")

    def test_in_process_binding_equals_fresh_process_binding(self):
        self.assertEqual(m.code_binding(), fresh_binding()["binding"])

    def test_require_same_code(self):
        b = m.code_binding()
        m.require_same_code(b)
        changed = copy.deepcopy(b)
        changed["scripts"][0]["sha256"] = "0" * 64
        with self.assertRaises(ValueError):
            m.require_same_code(changed)

    def test_pins(self):
        self.assertEqual({k: m.PINNED[k] for k in ("runs", "configs", "pricingConfig")},
                         {k: m16.PINNED[k] for k in ("runs", "configs", "pricingConfig")})
        self.assertEqual(m.PINNED["m016Probe"], {
            "parityRecord": "b8db7c107aca95647011bff4c85ce5a9da87ac1fa8b102b8835b5b058f520e0e",
            "requests": "97b1e5f4322266356f19b30e7e96720dc0a4cb97f9b7f18271a9a82b48a17bab",
            "results": "05c34ffcf249f20ba40711d6674ef16f4799dc99db901f5f1073904bf301d40a",
            "jar": "45e6d830beb785552f51a7fcde774c42ac396919aeab4ef58704afbdac065751",
            "rawOverall": "9b105566e58a9a96bd34a46b34db2f4e4c25a90bfd0ee39b36db96ec895e4fbe"})

    def test_runs_stop_on_failed_provenance_before_reading_data(self):
        bad = {"commit": "x", "clean": False, "autocrlf": "true", "ok": False}
        with mock.patch.object(m.m12, "provenance", return_value=bad), \
                mock.patch.object(m.m12, "_read_json", side_effect=AssertionError("data read")):
            for call in (lambda: m.run_parity("nowhere", "nowhere", "p", workdir="."),
                         lambda: m.run_coverage("nowhere", "nowhere", "p.json", "q.json", "p"),
                         lambda: m.run_score("nowhere", "nowhere", "c.json", "q.json", "p")):
                with self.assertRaisesRegex(ValueError, "provenance not confirmed"):
                    call()

    def test_parity_stops_on_a_pin_mismatch_before_parsing_a_run(self):
        with tempfile.TemporaryDirectory() as d:
            w = World(d)
            with mock.patch.object(m.m12, "_read_json", side_effect=AssertionError("parsed")):
                with self.assertRaisesRegex(ValueError, "pinned manifest"):
                    m.run_parity(w.runs, w.raw, Path(d, "p"), workdir=d, require_clean=False, probe=w.fake_probe())


class EndToEnd(unittest.TestCase):
    def test_parity_coverage_and_score(self):
        with tempfile.TemporaryDirectory() as d:
            w = World(d)
            out = Path(d, "out")
            out.mkdir()
            a, b, c = patched(w, w.pinned())
            with a, b, c:
                par = m.run_parity(w.runs, w.raw, out / "parity", workdir=d, require_clean=False,
                                   probe=w.fake_probe())
                self.assertTrue(par["parity"]["ok"], par["parity"])
                raw = (out / "parity.json").read_bytes()
                self.assertNotIn(b"\r\n", raw)
                self.assertEqual(m.m12.sha256(out / "parity.json"), hashlib.sha256(raw).hexdigest())
                probe_path = Path(d, "probe-results.json")
                cov = m.run_coverage(w.runs, w.raw, out / "parity.json", probe_path, out / "coverage",
                                     require_clean=False)
                cc = cov["coverage"]["1-1"]
                self.assertEqual({g: x["count"] for g, x in cc["groups"].items()},
                                 {"CLOSED_BEFORE_1500": 1, "ENTRY_1500": 1, "V3_EXIT_AT_1500": 0, "HELD_PAST_1500": 2})
                self.assertEqual((cc["trades"], cc["heldPast1500"], cc["groupsTotal"]), (4, 2, 4))
                self.assertEqual(cc["groups"]["ENTRY_1500"], {"count": 1, "ofAll": 0.25, "ofHeldPast": 0.5})
                self.assertEqual(cc["A"]["executed"], {"count": 2, "ofAll": 0.5, "ofHeldPast": 1.0})
                self.assertEqual((cc["A"]["EXACT_1500"]["count"], cc["A"]["DELAYED_VALID_STEP"]["count"],
                                  cc["A"]["NO_VALID_EXIT"]["count"]), (2, 0, 0))
                self.assertEqual(cc["B"]["triggerTimes"], {"15:30": 1})
                self.assertEqual((cc["B"]["at1500"]["count"], cc["B"]["from1505to1540"]["count"],
                                  cc["B"]["neverTriggered"]["count"], cc["B"]["neverTriggeredChecksTo1540"]["count"]),
                                 (0, 1, 1, 1))
                self.assertEqual((cc["AB"]["both"]["count"], cc["AB"]["aNotB"]["count"], cc["AB"]["bNotA"]["count"],
                                  cc["AB"]["sameStep"]["count"], cc["AB"]["bLaterThanA"]["count"]), (1, 1, 0, 0, 1))
                self.assertEqual(cc["AB"]["bMinusAMinutes"], {30: 1})
                self.assertEqual(cc["dataAt1500"]["markValid"]["count"], 2)
                self.assertEqual((cc["bSteps"]["checked"], cc["bSteps"]["valid"], cc["bSteps"]["skippedInvalid"]),
                                 (16, 16, 0))
                self.assertEqual(cc["heldPastSplit"], {"byPeriod": {"development": 1, "reference": 1},
                                                       "bySide": {"CALL": 1, "PUT": 1}})
                md = (out / "coverage.md").read_text(encoding="utf-8")
                text = json.dumps(cov["coverage"]) + md
                for word in ("netPnl", "estPnl", "continuation", "Continuation", "benefit", "classification",
                             "ADVANTAGE", "DYNAMIC", "maxDrawdown", "lossReduction", "profitSacrifice", "worst5",
                             "expectancy", "profitFactor", "PROFIT", "BREAKEVEN", "pnlGroup", "remainingProfit",
                             "Profit", "riskGroups", "maxAdverse", "Pnl"):
                    self.assertNotIn(word, text)
                with mock.patch.object(m, "consistency_problems", return_value=["B without A"]):
                    with self.assertRaisesRegex(ValueError, "logic consistency failed"):
                        m.run_coverage(w.runs, w.raw, out / "parity.json", probe_path, out / "cov-bad",
                                       require_clean=False)
                self.assertFalse((out / "cov-bad.json").exists())
                sc = m.run_score(w.runs, w.raw, out / "coverage.json", probe_path, out / "score",
                                 require_clean=False)
                for v in ("A", "B"):
                    self.assertIn(sc["measures"]["classification"][v], ("ADVANTAGE", "MIXED", "NO ADVANTAGE"))
                self.assertEqual(sc["provenanceRecord"]["coverage"]["sha256"], m.m12.sha256(out / "coverage.json"))
                held = [t for t in sc["trades"]["1-1"] if t["group"] == "HELD_PAST_1500"]
                self.assertEqual(sorted(t["B"]["trigger"] for t in held if t["B"]), ["15:30"])
                with self.assertRaises(FileExistsError):
                    m.run_score(w.runs, w.raw, out / "coverage.json", probe_path, out / "score",
                                require_clean=False)
                probe_path.write_text("[]", encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "probe results differ"):
                    m.run_score(w.runs, w.raw, out / "coverage.json", probe_path, out / "score2",
                                require_clean=False)
                rep = json.loads((out / "parity.json").read_text())
                rep["parity"]["ok"] = False
                (out / "parity-bad.json").write_text(json.dumps(rep), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "parity did not pass"):
                    m.run_coverage(w.runs, w.raw, out / "parity-bad.json", probe_path, out / "cov2",
                                   require_clean=False)
                rep = json.loads((out / "coverage.json").read_text())
                rep["code"]["scripts"][0]["sha256"] = "0" * 64
                (out / "coverage-other.json").write_text(json.dumps(rep), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "differs from the coverage run"):
                    m.run_score(w.runs, w.raw, out / "coverage-other.json", probe_path, out / "score3",
                                require_clean=False)

    def test_parity_with_the_reused_m016_probe(self):
        with tempfile.TemporaryDirectory() as d:
            w = World(d)
            files, pins = w.m016_files()
            a, b, c = patched(w, w.pinned(pins))
            with a, b, c:
                par = m.run_parity(w.runs, w.raw, Path(d, "parity"), require_clean=False, reuse=files)
                self.assertTrue(par["parity"]["ok"], par["parity"])
                probe = par["provenanceRecord"]["probe"]
                self.assertEqual(probe["source"], "M016")
                self.assertEqual(probe["results"]["sha256"], pins["results"])
                self.assertEqual(par["provenanceRecord"]["jar"], {"sha256": "j" * 64})
                cov = m.run_coverage(w.runs, w.raw, Path(d, "parity.json"), files["results"], Path(d, "coverage"),
                                     require_clean=False)
                self.assertEqual(cov["coverage"]["1-1"]["trades"], 4)

    def test_reuse_is_refused_on_any_mismatch(self):
        with tempfile.TemporaryDirectory() as d:
            w = World(d)
            files, pins = w.m016_files()
            cases = [("results", dict(pins, results="0" * 64), "pinned"),
                     ("jar", dict(pins, jar="k" * 64), "JAR"),
                     ("raw", dict(pins, rawOverall="0" * 64), "raw data")]
            for name, p, msg in cases:
                a, b, c = patched(w, w.pinned(p))
                with a, b, c, self.assertRaisesRegex(ValueError, msg):
                    m.run_parity(w.runs, w.raw, Path(d, f"parity-{name}"), require_clean=False, reuse=files)
                self.assertFalse(Path(d, f"parity-{name}.json").exists())
            # a request M017 needs is missing from M016's requests
            reqs = json.loads(files["requests"].read_text())
            files["requests"].write_text(json.dumps(reqs[:-1], indent=1) + "\n", encoding="utf-8")
            rec =json.loads(files["parity"].read_text())
            rec["provenanceRecord"]["probe"]["requests"]["sha256"] = m.m12.sha256(files["requests"])
            files["parity"].write_text(json.dumps(rec), encoding="utf-8")
            p = dict(pins, requests=m.m12.sha256(files["requests"]), parityRecord=m.m12.sha256(files["parity"]))
            a, b, c = patched(w, w.pinned(p))
            with a, b, c, self.assertRaisesRegex(ValueError, "coverage"):
                m.run_parity(w.runs, w.raw, Path(d, "parity-cov"), require_clean=False, reuse=files)

    def test_parity_reports_a_replay_difference(self):
        with tempfile.TemporaryDirectory() as d:
            w = World(d)
            f = w.runs / f"{m.RUNS['0.6-0.6']}.json"
            run = json.loads(f.read_text())
            run["details"]["trades"][0]["netPnl"] += 0.01
            f.write_text(json.dumps(run), encoding="utf-8")
            a, b, c = patched(w, w.pinned())
            with a, b, c:
                par = m.run_parity(w.runs, w.raw, Path(d, "parity"), workdir=d, require_clean=False,
                                   probe=w.fake_probe())
            self.assertFalse(par["parity"]["ok"])
            self.assertEqual(len(par["parity"]["P2"]["0.6-0.6"]), 1)

    def test_parity_reports_an_asof_difference(self):
        with tempfile.TemporaryDirectory() as d:
            w = World(d)
            f = w.runs / f"{m.RUNS['1-1']}.json"
            run = json.loads(f.read_text())
            run["details"]["trace"][2]["quality"]["spx"]["ageMinutes"] = -5
            f.write_text(json.dumps(run), encoding="utf-8")
            a, b, c = patched(w, w.pinned())
            with a, b, c:
                par = m.run_parity(w.runs, w.raw, Path(d, "parity"), workdir=d, require_clean=False,
                                   probe=w.fake_probe())
            self.assertFalse(par["parity"]["ok"])
            self.assertEqual(len(par["parity"]["asOf"]), 1)
            self.assertEqual(par["parity"]["logic"], [])
            self.assertIn("As-of problems: 1", Path(d, "parity.md").read_text(encoding="utf-8"))

    def test_parity_reports_an_expiration_difference(self):
        with tempfile.TemporaryDirectory() as d:
            w = World(d)
            f = w.runs / f"{m.RUNS['1-1']}.json"
            run = json.loads(f.read_text())
            run["details"]["trace"][3]["facts"]["minutesToClose"] = 1
            f.write_text(json.dumps(run), encoding="utf-8")
            a, b, c = patched(w, w.pinned())
            with a, b, c:
                par = m.run_parity(w.runs, w.raw, Path(d, "parity"), workdir=d, require_clean=False,
                                   probe=w.fake_probe())
            self.assertFalse(par["parity"]["ok"])
            self.assertEqual(len(par["parity"]["expiration"]), 1)


if __name__ == "__main__":
    unittest.main()
