"""Synthetic tests for scripts/m016-conditional-early-exit.py (no real run, raw file or probe output is read)."""
import copy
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


m = _load("m016", "m016-conditional-early-exit.py")
CFG = json.loads((m.REPO / m.CELL_CONFIGS["1-1"]).read_text(encoding="utf-8"))
ST = m.exit_settings(CFG)
CALL_ITEMS = m.side_items(CFG, "CALL")
PUT_ITEMS = m.side_items(CFG, "PUT")
RULES = [r["name"] for r in CFG["rules"]]


def truths(**on):
    """All 11 rule results FALSE except the given ones (name with _ for -)."""
    out = {r: "FALSE" for r in RULES}
    for k, v in on.items():
        out[k.replace("_", "-")] = v
    return out


ENTRY_CALL = truths(call_below_vwap="TRUE", call_up_exhaustion="TRUE", call_vix_rising="TRUE")   # + wall = 7


def row(t, rules=None, spx=5000.0, vix=20.0, call_wall=5000.0, put_wall=4900.0, decision="HOLD", mark=None,
        reason=None, date="2026-05-04", candidate=None):
    facts = {"spx": spx, "vix": vix}
    if call_wall is not None:
        facts.update(callWall=call_wall, putWall=put_wall)
    r = {"date": date, "time": f"{m.hhmm(t)}:00", "decision": decision, "ruleResults": dict(rules or ENTRY_CALL),
         "facts": facts, "markPrice": mark, "reason": reason, "candidate": candidate}
    if facts.get("callWall") is not None:
        r["ruleResults"]["call-short-above-wall"] = "TRUE" if 5050 >= facts["callWall"] else "FALSE"
    return r


def trade(t0=600, side="CALL", short=5050.0, long=5060.0, price=1.0, date="2026-05-04", score=7, **k):
    t = {"date": date, "side": side, "shortStrike": short, "longStrike": long, "entryTime": f"{m.hhmm(t0)}:00",
         "entryPrice": price, "entryFill": price - 0.05, "callScore": score if side == "CALL" else 0,
         "putScore": score if side == "PUT" else 0, "entryEmPts": 20.0}
    t.update(k)
    return t


def path_of(marks, t0=600, spx=5000.0, vix=20.0):
    """marks: {minute: raw or None or 'INVALID'}; steps without an entry hold with DATA_INSUFFICIENT."""
    out = []
    for t in m.held_steps(t0):
        v = marks.get(t)
        raw = v if isinstance(v, float) else None
        reason = None if raw is not None else (m.INVALID_PRICE if v == "INVALID" else m.DATA_INSUFFICIENT)
        s = spx(t) if callable(spx) else spx
        out.append({"t": t, "raw": raw, "reason": reason, "spx": s, "vix": vix, "source": "trace"})
    return out


def ctx_for(tr, marks, rules_at=None, spx=5000.0, vix=20.0, wall_at=None, bt=None):
    t0 = m.step(tr["entryTime"])
    cand = {"shortStrike": tr["shortStrike"], "longStrike": tr["longStrike"], "price": tr["entryPrice"]}
    trace = {t0: row(t0, decision="OPEN", candidate=cand, spx=spx(t0) if callable(spx) else spx)}
    for t in range(t0 + 5, m.EXIT_BY + 1, 5):
        rules = (rules_at or {}).get(t, ENTRY_CALL)
        wall = (wall_at or {}).get(t, 5000.0)
        trace[t] = row(t, rules=rules, call_wall=wall, spx=spx(t) if callable(spx) else spx)
    return {"trace": trace, "path": path_of(marks, t0, spx, vix), "items": CALL_ITEMS, "lastBar": (955, 5000.0),
            "bt": bt or {}}


INVALID = truths(call_vix_rising="TRUE")      # 1 + wall 2 = 3 < 5


class Config(unittest.TestCase):
    def test_side_items_follow_v3(self):
        self.assertEqual([i["name"] for i in CALL_ITEMS], ["call-below-vwap", "call-up-exhaustion",
                                                           "call-vix-rising", "call-add-weak",
                                                           "call-short-above-wall", "positive-gamma"])
        self.assertEqual(sum(i["points"] for i in CALL_ITEMS), 9)
        self.assertEqual([i["wall"] for i in PUT_ITEMS if i["wall"]], ["putWall"])
        self.assertEqual((ST["stopLossMultiple"], ST["takeProfitFraction"], ST["slippage"], ST["width"],
                          ST["threshold"]), (2.0, 0.25, 0.05, 10.0, 5))

    def test_a_non_v3_config_is_refused(self):
        for change in ({"action": "GATE"}, {"onUnknown": "MATCH"}):
            cfg = copy.deepcopy(CFG)
            cfg["rules"][0].update(change)
            with self.assertRaises(ValueError):
                m.side_items(cfg, "CALL")
        cfg = copy.deepcopy(CFG)
        next(r for r in cfg["rules"] if r["name"] == "call-short-above-wall")["params"]["field"] = "other"
        with self.assertRaises(ValueError):
            m.side_items(cfg, "CALL")

    def test_cell_configs_differ_only_in_scenario_and_trace(self):
        cfgs = {c: copy.deepcopy(CFG) for c in m.CELLS}
        for c in m.CELLS[1:]:
            a, b = m.CELL_SCENARIOS[c]
            cfgs[c]["settings"]["priceScenario"] = {"entryMultiplier": a, "markMultiplier": b}
        self.assertEqual(m.config_problems(CFG, cfgs), [])
        cfgs["0.6-0.6"]["settings"]["slippage"] = 0.1
        self.assertTrue(m.config_problems(CFG, cfgs))


class Rescoring(unittest.TestCase):
    def test_wall_uses_the_held_strike(self):
        self.assertEqual(m.wall_truth("CALL", 5050, {"callWall": 5050}, "callWall"), "TRUE")
        self.assertEqual(m.wall_truth("CALL", 5050, {"callWall": 5050.5}, "callWall"), "FALSE")
        self.assertEqual(m.wall_truth("PUT", 4950, {"putWall": 4950}, "putWall"), "TRUE")
        self.assertEqual(m.wall_truth("PUT", 4950, {"putWall": 4949}, "putWall"), "FALSE")
        self.assertEqual(m.wall_truth("CALL", 5050, {}, "callWall"), "UNKNOWN")

    def test_trace_candidate_wall_result_is_not_used(self):
        r = row(605, call_wall=5100.0)
        r["ruleResults"]["call-short-above-wall"] = "TRUE"      # the trace's candidate strike, above the wall
        self.assertEqual(m.held_truths(r, "CALL", 5050.0, CALL_ITEMS)["call-short-above-wall"], "FALSE")

    def test_three_valued_score_and_thesis(self):
        t = {"call-below-vwap": "TRUE", "call-up-exhaustion": "UNKNOWN", "call-vix-rising": "FALSE",
             "call-add-weak": "FALSE", "call-short-above-wall": "TRUE", "positive-gamma": "FALSE"}
        lo, hi = m.score_bounds(t, CALL_ITEMS)
        self.assertEqual((lo, hi), (4, 6))
        self.assertEqual(m.thesis_state(lo, hi, 5), "UNKNOWN")          # missing data could decide: no trigger
        self.assertEqual(m.thesis_state(4, 4, 5), "INVALIDATED")
        self.assertEqual(m.thesis_state(5, 7, 5), "HOLDS")

    def test_condition_change_and_clr(self):
        entry = m.held_truths(row(600), "CALL", 5050.0, CALL_ITEMS)
        now = dict(entry, **{"call-below-vwap": "FALSE", "call-add-weak": "TRUE"})
        c = m.condition_change(entry, now, CALL_ITEMS)
        self.assertEqual(c["lost"], ["call-below-vwap"])
        self.assertEqual(c["new"], ["call-add-weak"])
        self.assertEqual(set(c["kept"]), {"call-up-exhaustion", "call-vix-rising", "call-short-above-wall"})
        self.assertAlmostEqual(c["clr"], 2 / 7)
        now["call-short-above-wall"] = "UNKNOWN"
        c = m.condition_change(entry, now, CALL_ITEMS)
        self.assertIsNone(c["clr"])
        self.assertEqual(c["clrBounds"], [2 / 7, 4 / 7])
        self.assertEqual(c["unknown"], ["call-short-above-wall"])

    def test_entry_identity(self):
        tr = trade()
        r = row(600, decision="OPEN", candidate={"shortStrike": 5050.0, "longStrike": 5060.0})
        self.assertEqual(m.entry_identity(tr, r, CALL_ITEMS), [])
        self.assertTrue(m.entry_identity(dict(tr, callScore=6), r, CALL_ITEMS))
        bad = copy.deepcopy(r)
        bad["ruleResults"]["call-short-above-wall"] = "FALSE"
        self.assertTrue(any("items differ" in x for x in m.entry_identity(tr, bad, CALL_ITEMS)))
        self.assertTrue(m.entry_identity(tr, dict(r, decision="HOLD"), CALL_ITEMS))


class Prices(unittest.TestCase):
    def test_intrinsic_and_cell_mark(self):
        self.assertEqual(m.intrinsic("CALL", 5055, 5050, 5060), 5)
        self.assertEqual(m.intrinsic("CALL", 5070, 5050, 5060), 10)
        self.assertEqual(m.intrinsic("PUT", 4995, 5000, 4990), 5)
        self.assertEqual(m.cell_mark(1.3, 5000, "CALL", 5050, 5060, None, 10), 1.3)
        self.assertEqual(m.cell_mark(1.3, 5000, "CALL", 5050, 5060, (0.6, 1.0), 10), 1.3)
        self.assertAlmostEqual(m.cell_mark(1.0, 5000, "CALL", 5050, 5060, (0.6, 0.6), 10), 0.6)
        self.assertAlmostEqual(m.cell_mark(7.0, 5055, "CALL", 5050, 5060, (1.0, 0.6), 10), 5 + 0.6 * 2)

    def test_fills_and_pnl(self):
        self.assertAlmostEqual(m.entry_fill(1.0, None, ST), 0.95)
        self.assertAlmostEqual(m.entry_fill(1.0, (0.6, 0.6), ST), 0.55)
        self.assertEqual(m.entry_fill(20.0, (1.0, 0.6), ST), 10 - 0.05)
        self.assertEqual(m.exit_fill(-0.2, ST), 0.0)
        self.assertEqual(m.net_pnl(0.95, 1.5, dict(ST, commission=1.0)), (0.95 - 1.5) * 100 - 4.0)

    def test_probe_mark(self):
        self.assertEqual(m.probe_mark({"step": "10:05", "modelPrice": 1.2, "reason": None}, 605, 10), (1.2, None))
        self.assertEqual(m.probe_mark({"step": "10:00", "modelPrice": 1.2, "reason": None}, 605, 10),
                         (None, "DATA_INSUFFICIENT"))
        self.assertEqual(m.probe_mark(None, 605, 10), (None, "DATA_INSUFFICIENT"))
        self.assertEqual(m.probe_mark({"step": "10:05", "modelPrice": None, "reason": "PRICER_REFUSED"}, 605, 10),
                         (None, "INVALID_PRICE"))
        self.assertEqual(m.probe_mark({"step": "10:05", "modelPrice": 10.5, "reason": None}, 605, 10),
                         (None, "INVALID_PRICE"))


class ReplayV3(unittest.TestCase):
    def test_stop_at_twice_the_entry_fill_after_a_gap(self):
        ex, rows = m.replay_v3(trade(), path_of({605: 1.2, 615: 1.9}), 0.95, None, ST)
        self.assertEqual((ex["exitTime"], ex["exitReason"]), (615, "STOP_LOSS"))
        self.assertAlmostEqual(ex["exitFill"], 1.95)
        self.assertEqual(ex["netPnl"], (0.95 - (1.9 + 0.05)) * 100)
        self.assertEqual([r["action"] for r in rows], ["HOLD", "HOLD", "STOP_LOSS"])
        self.assertIsNone(rows[1]["mark"])

    def test_take_profit_time_and_time_late(self):
        ex, _ = m.replay_v3(trade(), path_of({605: 0.2375}), 0.95, None, ST)
        self.assertEqual(ex["exitReason"], "TAKE_PROFIT")
        ex, _ = m.replay_v3(trade(), path_of({945: 1.0}), 0.95, None, ST)
        self.assertEqual((ex["exitTime"], ex["exitReason"], ex["lateMinutes"]), (945, "TIME", 0))
        ex, _ = m.replay_v3(trade(), path_of({955: 1.0}), 0.95, None, ST)
        self.assertEqual((ex["exitTime"], ex["exitReason"], ex["lateMinutes"]), (955, "TIME_LATE", 10))

    def test_stop_comes_before_time_at_exit_by(self):
        ex, _ = m.replay_v3(trade(), path_of({945: 1.95}), 0.95, None, ST)
        self.assertEqual(ex["exitReason"], "STOP_LOSS")

    def test_settled_and_unresolved(self):
        ex, _ = m.replay_v3(trade(), path_of({}), 0.95, None, ST, last_bar=(955, 5053.0))
        self.assertEqual((ex["exitTime"], ex["exitReason"]), (960, "SETTLED_AT_CLOSE"))
        self.assertAlmostEqual(ex["exitFill"], 3.0)
        self.assertEqual(ex["netPnl"], (0.95 - 3.0) * 100 - 2 * ST["commission"])
        ex, _ = m.replay_v3(trade(), path_of({}), 0.95, None, ST, last_bar=(600, 5053.0))
        self.assertEqual((ex["exitReason"], ex["netPnl"]), ("UNRESOLVED", None))

    def test_scenario_mark_sets_the_thresholds(self):
        # cell (0.6, 0.6): fill 0.55, stop at 1.10 on the cell mark 0.6 x raw
        ex, _ = m.replay_v3(trade(), path_of({605: 1.8, 610: 1.84}), 0.55, (0.6, 0.6), ST)
        self.assertEqual((ex["exitTime"], ex["exitReason"]), (610, "STOP_LOSS"))
        self.assertAlmostEqual(ex["exitFill"], 0.6 * 1.84 + 0.05)


def rows_of(marks, t0=600):
    return [{"t": t0 + 5 * (i + 1), "mark": v} for i, v in enumerate(marks)]


class Progression(unittest.TestCase):
    def w(self, marks, entry=1.0):
        return [r["worsening"] for r in m.progression(rows_of(marks), 600, entry)]

    def test_entry_is_the_first_observation_and_earliest_is_t0_plus_10(self):
        self.assertEqual(self.w([1.1, 1.2]), [False, True])

    def test_equal_is_not_a_rise_and_a_fall_resets(self):
        self.assertEqual(self.w([1.1, 1.1, 1.2, 1.3]), [False, False, False, True])
        self.assertEqual(self.w([1.1, 1.2, 1.15, 1.25, 1.3]), [False, True, False, False, True])

    def test_a_gap_breaks_the_chain(self):
        self.assertEqual(self.w([1.1, None, 1.2, 1.3]), [False, False, False, False])
        self.assertEqual(self.w([1.1, None, 1.2, 1.3, 1.4]), [False, False, False, False, True])
        self.assertEqual(self.w([1.1, 1.2, None, 1.3]), [False, True, False, False])

    def test_new_high_excludes_the_current_mark(self):
        rows = m.progression(rows_of([1.5, 1.2, 1.3, 1.4, 1.6]), 600, 1.0)
        self.assertEqual([r["worsening"] for r in rows], [False, False, False, False, True])
        self.assertEqual(rows[3]["prevMax"], 1.5)
        self.assertEqual(rows[3]["rises"], 2)

    def test_rise_sizes(self):
        rows = m.progression(rows_of([1.1, 1.25]), 600, 1.0)
        self.assertAlmostEqual(rows[1]["rise"], 0.15)
        self.assertAlmostEqual(rows[1]["rise2"], 0.25)


class Signals(unittest.TestCase):
    def run_(self, marks, rules_at=None, scenario=None, t0=600, wall_at=None, spx=5000.0, bt=None):
        tr = trade(t0)
        st = m.exit_settings(CFG, scenario)
        return m.analyze_trade(tr, ctx_for(tr, marks, rules_at, wall_at=wall_at, spx=spx, bt=bt), scenario, st)

    def test_a_b_c_first_triggers(self):
        r = self.run_({605: 1.05, 610: 1.10, 615: 1.15, 620: 1.95}, rules_at={615: INVALID, 620: INVALID})
        sig = {s: r["signals"][s]["trigger"] for s in m.SIGNALS}
        self.assertEqual(sig, {"A": 615, "B": 610, "C": 615})
        self.assertEqual(r["trade"]["exitReason"], "STOP_LOSS")
        b = r["signals"]["B"]
        self.assertEqual(b["trade"]["exitReason"], "EARLY_B")
        self.assertAlmostEqual(b["trade"]["exitFill"], 1.15)
        self.assertEqual(b["trade"]["netPnl"], (0.95 - (1.10 + 0.05)) * 100)
        self.assertEqual(b["minutesEarlier"], 10)
        self.assertEqual(r["diagnostics"]["firstThesisInvalidated"], 615)

    def test_unknown_thesis_never_triggers(self):
        unk = truths(call_below_vwap="TRUE", call_vix_rising="TRUE", call_up_exhaustion="UNKNOWN")
        r = self.run_({605: 1.05, 610: 1.10, 615: 1.15, 620: 1.95}, rules_at={615: unk}, wall_at={615: None})
        self.assertIsNone(r["signals"]["A"]["trigger"])
        self.assertIsNone(r["signals"]["C"]["trigger"])
        self.assertTrue(next(x for x in r["rows"] if x["t"] == 615)["thesisUnknownBlocked"])

    def test_improving_loss_gives_no_b_or_c(self):
        r = self.run_({605: 1.05, 610: 1.04, 615: 1.03, 620: 1.95}, rules_at={610: INVALID, 615: INVALID})
        self.assertIsNone(r["signals"]["B"]["trigger"])
        self.assertIsNone(r["signals"]["C"]["trigger"])
        self.assertEqual(r["signals"]["A"]["trigger"], 610)

    def test_no_new_exit_where_v3_exits_or_at_exit_by(self):
        r = self.run_({605: 1.05, 610: 1.95})                      # worsening first holds at the stop step
        self.assertIsNone(r["signals"]["B"]["trigger"])
        r = self.run_({940: 1.05, 945: 1.10}, t0=935)              # worsening first holds at 15:45 (v3 TIME)
        self.assertIsNone(r["signals"]["B"]["trigger"])
        self.assertEqual(r["trade"]["exitReason"], "TIME")

    def test_no_trigger_without_a_loss(self):
        r = self.run_({605: 0.80, 610: 0.85, 615: 0.88, 620: 0.2}, rules_at={605: INVALID})
        self.assertTrue(all(r["signals"][s]["trigger"] is None for s in m.SIGNALS))   # mark + slip < fill

    def test_scenario_cell_uses_its_own_marks_and_fill(self):
        r = self.run_({605: 1.05, 610: 1.10, 615: 1.15, 620: 3.0}, scenario=(0.6, 0.6))
        b = r["signals"]["B"]
        self.assertEqual(b["trigger"], 610)
        self.assertAlmostEqual(b["trade"]["exitFill"], 0.6 * 1.10 + 0.05)
        self.assertAlmostEqual(r["trade"]["entryFill"], 0.55)

    def test_early_exits_are_always_losses_and_earlier(self):
        rng = random.Random(3)
        for _ in range(40):
            marks = {t: round(max(0.05, 1 + rng.gauss(0, 0.3)), 3) for t in range(605, 960, 5) if rng.random() > 0.1}
            rules = {t: INVALID for t in range(605, 950, 5) if rng.random() > 0.5}
            r = self.run_(marks, rules_at=rules)
            for s in m.SIGNALS:
                g = r["signals"][s]
                if g["trigger"] is not None:
                    self.assertLess(g["trade"]["netPnl"], 0)
                    self.assertLess(g["trigger"], r["trade"]["exitTime"])
                    self.assertLess(g["trigger"], m.EXIT_BY)

    def test_broken_toward_first_appearance_and_recovery(self):
        r = self.run_({605: 1.05, 610: 1.0, 615: 1.0, 620: 1.95}, bt={605: False, 610: True, 615: False})
        self.assertEqual(r["diagnostics"]["firstBrokenToward"], 610)
        self.assertEqual(r["diagnostics"]["persistence"]["firstBrokenToward"],
                         {"onAtLastHeldStep": False, "endedAt": 615})


class PathLens(unittest.TestCase):
    def test_distances_and_move(self):
        p = m.path_row(trade(), 5010.0, 20.0, 900, 5000.0)
        self.assertEqual(p["rawDistance"], 40.0)
        self.assertEqual(p["distanceEntryEm"], 2.0)
        emr = 5010 * 0.2 * math.sqrt(60 / (252 * 390))
        self.assertAlmostEqual(p["distanceRemainingEm"], 40 / emr)
        self.assertEqual(p["moveTowardPts"], 10.0)
        pp = m.path_row(trade(side="PUT", short=4950.0, long=4940.0), 4990.0, 20.0, 900, 5000.0)
        self.assertEqual((pp["rawDistance"], pp["moveTowardPts"]), (40.0, 10.0))

    def test_confirmation_strict_and_reasons(self):
        dist = {600: 50, 605: 45, 610: 40}
        self.assertTrue(m.path_confirmation(dist, 610))
        self.assertTrue(m.path_strict(dist, 610, 600))
        self.assertFalse(m.path_confirmation({600: 40, 605: 30, 610: 40}, 610))
        self.assertIsNone(m.path_confirmation({600: None, 610: 40}, 610))
        self.assertEqual(m.path_direction({600: 40, 610: 45}, 610), "AWAY")
        self.assertEqual(m.path_direction({600: 40, 610: 40}, 610), "UNCHANGED")
        self.assertEqual(m.path_direction({600: 40, 610: 30}, 610), "TOWARD")
        self.assertEqual(m.path_direction({600: None, 610: 30}, 610), "UNKNOWN")
        self.assertEqual(m.change10({600: 20.0, 610: 21.5}, 610), 1.5)
        self.assertIsNone(m.change10({610: 21.5}, 610))

    def test_trigger_reports_both_lenses(self):
        spx = {600: 5000.0, 605: 5005.0, 610: 5010.0}
        tr = trade()
        r = m.analyze_trade(tr, ctx_for(tr, {605: 1.05, 610: 1.1, 615: 1.95}, spx=lambda t: spx.get(t, 5010.0)),
                            None, ST)
        b = r["signals"]["B"]
        self.assertTrue(b["pathConfirmed"])
        self.assertEqual((b["pathDirection"], b["spxChange10"], b["rawDistanceChange10"]), ("TOWARD", 10.0, -10.0))
        self.assertEqual(b["vixChange10"], 0.0)
        r = m.analyze_trade(tr, ctx_for(tr, {605: 1.05, 610: 1.1, 615: 1.95}), None, ST)
        self.assertFalse(r["signals"]["B"]["pathConfirmed"])
        self.assertEqual(r["signals"]["B"]["pathDirection"], "UNCHANGED")
        away = {600: 5000.0, 605: 4995.0, 610: 4990.0}       # SPX moves away from the call strike: not "no move"
        r = m.analyze_trade(tr, ctx_for(tr, {605: 1.05, 610: 1.1, 615: 1.95}, spx=lambda t: away.get(t, 4990.0)),
                            None, ST)
        self.assertEqual(r["signals"]["B"]["pathDirection"], "AWAY")
        self.assertFalse(r["signals"]["B"]["pathConfirmed"])
        self.assertEqual(r["signals"]["B"]["rawDistanceChange10"], 10.0)


class BrokenToward(unittest.TestCase):
    def test_states_as_of_each_step(self):
        snap = lambda s: {"state": s, "since": 600, "last": None}
        recs = [{"step": 600, "valid": True, "HIGH": snap("UNTESTED"), "LOW": snap("HELD")},
                {"step": 605, "valid": True, "HIGH": snap("BREAK_PENDING"), "LOW": snap("FAILED")},
                {"step": 610, "valid": False, "HIGH": snap("HELD"), "LOW": snap("HELD")}]
        self.assertEqual(m.broken_toward(recs, "CALL"), {600: False, 605: True, 610: None})
        self.assertEqual(m.broken_toward(recs, "PUT"), {600: True, 605: False, 610: None})


def base_trace(tr, marks, exit_t):
    t0 = m.step(tr["entryTime"])
    rows = {t0: row(t0, decision="OPEN", candidate={"shortStrike": tr["shortStrike"],
                                                    "longStrike": tr["longStrike"], "price": tr["entryPrice"]})}
    for t in range(t0 + 5, max(m.EXIT_BY, exit_t) + 1, 5):
        if t <= exit_t:
            v = marks.get(t)
            rows[t] = row(t, decision="CLOSE" if t == exit_t else "HOLD", mark=v,
                          reason=None if v is not None else "DATA_INSUFFICIENT: spx=STALE")
        else:
            rows[t] = row(t, decision="NO_TRADE")
    return rows


def probe_of(tr, marks, spx=5000.0):
    t0 = m.step(tr["entryTime"])
    out = {m.probe_id(tr["date"], t0): {"step": m.hhmm(t0), "modelPrice": tr["entryPrice"], "spx": spx}}
    for t in m.held_steps(t0):
        v = marks.get(t)
        out[m.probe_id(tr["date"], t)] = ({"step": m.hhmm(t), "modelPrice": v, "spx": spx, "vix": 20.0}
                                          if v is not None else {"step": None, "reason": "NO_VALID_STEP_WITHIN_GAP"})
    return out


class Parity(unittest.TestCase):
    def setUp(self):
        self.tr = trade()
        self.marks = {605: 1.2, 615: 1.3, 620: 1.95}
        self.trace = base_trace(self.tr, self.marks, 620)
        self.probe = probe_of(self.tr, {**self.marks, 625: 2.0})

    def test_p1_passes_on_agreement(self):
        self.assertEqual(m.p1_problems(self.tr, self.trace, self.probe, 620, 10), [])

    def test_p1_scenario_rebuilds_the_exit_mark_in_each_cell(self):
        tr = trade()
        for cell in m.CELLS:
            sc = m.CELL_SCENARIOS[cell]
            st = m.exit_settings(CFG, sc)
            r = m.analyze_trade(tr, ctx_for(tr, {605: 1.2, 610: 1.9, 615: 3.5}), sc, st)
            self.assertEqual(r["trade"]["exitReason"], "STOP_LOSS", cell)
            actual = {**tr, **r["trade"], "exitTime": m.hhmm(r["trade"]["exitTime"]) + ":00"}
            self.assertEqual(m.p1_scenario_problems(actual, r, st), [], cell)
            bad = {**actual, "exitFill": actual["exitFill"] + 1e-6}
            self.assertEqual(len(m.p1_scenario_problems(bad, r, st)), 1, cell)
            bad = {**actual, "entryFill": actual["entryFill"] + 1e-6}
            self.assertEqual(len(m.p1_scenario_problems(bad, r, st)), 1, cell)

    def test_p1_detects_each_difference(self):
        bad = copy.deepcopy(self.probe)
        bad[m.probe_id(self.tr["date"], 615)]["modelPrice"] = 1.3 + 1e-6
        self.assertTrue(m.p1_problems(self.tr, self.trace, bad, 620, 10))
        bad = copy.deepcopy(self.probe)
        bad[m.probe_id(self.tr["date"], 615)]["step"] = "15:10"                 # a fallback step: no mark
        self.assertTrue(m.p1_problems(self.tr, self.trace, bad, 620, 10))
        bad = copy.deepcopy(self.probe)
        bad[m.probe_id(self.tr["date"], 610)] = {"step": "10:10", "modelPrice": 1.25, "spx": 5000.0}
        self.assertTrue(m.p1_problems(self.tr, self.trace, bad, 620, 10))      # trace held without a mark
        bad = copy.deepcopy(self.probe)
        bad[m.probe_id(self.tr["date"], 630)] = {"step": "10:30", "modelPrice": 2.0, "spx": 5001.0}
        self.assertTrue(m.p1_problems(self.tr, self.trace, bad, 620, 10))      # spx differs after the exit
        bad = copy.deepcopy(self.probe)
        bad[m.probe_id(self.tr["date"], 600)]["modelPrice"] = 1.01
        self.assertTrue(m.p1_problems(self.tr, self.trace, bad, 620, 10))      # entry price
        tr = copy.deepcopy(self.trace)
        tr[600]["candidate"]["price"] = 1.02
        self.assertTrue(m.p1_problems(self.tr, tr, self.probe, 620, 10))       # entry model mark initialisation

    def test_p2(self):
        ex, _ = m.replay_v3(self.tr, path_of(self.marks), 0.95, None, ST)
        rep = {**self.tr, "entryFill": 0.95, **ex}
        actual = dict(self.tr, entryFill=0.95, exitTime="10:20:00", exitReason="STOP_LOSS", exitFill=2.0,
                      netPnl=(0.95 - 2.0) * 100, lateMinutes=0)
        self.assertEqual(m.p2_problems(actual, rep), [])
        for k, v in (("exitTime", "10:25:00"), ("exitReason", "TIME"), ("exitFill", 2.0 + 1e-6),
                     ("netPnl", actual["netPnl"] + 1e-5), ("lateMinutes", 5), ("entryFill", 0.9),
                     ("shortStrike", 5055.0), ("longStrike", 5065.0), ("side", "PUT"), ("entryTime", "10:05:00"),
                     ("date", "2026-05-05"), ("entryPrice", 1.01)):
            self.assertTrue(m.p2_problems(dict(actual, **{k: v}), rep), k)

    def test_raw_path_switches_to_the_probe_after_the_base_exit(self):
        path = m.raw_path(self.tr, self.trace, self.probe, 620, 10)
        by = {p["t"]: p for p in path}
        self.assertEqual((by[615]["raw"], by[615]["source"]), (1.3, "trace"))
        self.assertEqual((by[610]["raw"], by[610]["reason"]), (None, "DATA_INSUFFICIENT"))
        self.assertEqual((by[625]["raw"], by[625]["source"]), (2.0, "probe"))
        self.assertEqual(by[630]["reason"], "DATA_INSUFFICIENT")
        self.assertEqual(path[-1]["t"], 960)

    def test_probe_requests_and_command(self):
        reqs = m.probe_requests([self.tr])
        self.assertEqual(reqs[0]["time"], "10:00")
        self.assertEqual(reqs[-1]["time"], "16:00")
        self.assertEqual(len(reqs), 1 + (960 - 600) // 5)
        with tempfile.TemporaryDirectory() as d:
            cfg = Path(d, "c.json")
            cfg.write_text(json.dumps({"dataset": "rawdata"}), encoding="utf-8")
            Path(d, "m016-probe-results.json").write_text("[]", encoding="utf-8")
            with mock.patch.object(m.subprocess, "run", return_value=mock.Mock(returncode=0)) as run:
                m.java_probe("java", "x.jar", cfg, Path(d, "rawdata"), d)(reqs)
        cmd = run.call_args[0][0]
        self.assertEqual(cmd[cmd.index("--max-gap") + 1], "0")
        self.assertEqual(cmd[cmd.index("--to") + 1], "2026-11-24")


def mk(date, entry, pnl, exit_reason="TAKE_PROFIT", fill=0.95, hold=30):
    return {"date": date, "entryTime": entry, "netPnl": pnl, "exitReason": exit_reason, "entryFill": fill,
            "holdMinutes": hold, "side": "CALL"}


class Measures(unittest.TestCase):
    def test_winners_use_v3_winners_as_denominator(self):
        v3 = [mk("2026-05-01", "10:00:00", 50), mk("2026-05-02", "10:00:00", 40), mk("2026-05-03", "10:00:00", -90)]
        cf = [mk("2026-05-01", "10:00:00", -10, "EARLY_C"), v3[1], mk("2026-05-03", "10:00:00", -30, "EARLY_C")]
        w = m.winners(v3, cf)
        self.assertEqual((w["v3Winners"], w["exitedEarly"], w["rate"], w["turnedToLoss"],
                          w["stillProfitableReduced"], w["winnerShareOfEarlyExits"]), (2, 1, 0.5, 1, 0, 0.5))
        bc = m.benefit_cost(v3, cf)
        self.assertEqual((bc["all"]["benefit"], bc["all"]["cost"], bc["all"]["net"]), (60, 60, 0))
        self.assertEqual((bc["lossReduction"], bc["profitSacrifice"]), (60, 60))

    def test_tail(self):
        ts = [mk("2026-05-01", "10:00:00", -100), mk("2026-05-02", "10:00:00", 30), mk("2026-05-03", "10:00:00", -20)]
        t = m.tail(ts)
        self.assertEqual((t["maxLoss"], t["avgLoss"], t["lossesOverOneCredit"], t["worst5"], t["maxDrawdown"]),
                         (-100, -60, 1, -90, 100))

    def test_classification(self):
        def D(v, base_comb=None):
            out = {c: {p: v for p in m.PERIOD_NAMES} for c in m.CELLS}
            if base_comb is not None:
                out["1-1"]["combined"] = base_comb
            return out
        dd_ok = {"development": (10, 20), "reference": (5, 5)}
        dd_bad = {"development": (30, 20), "reference": (5, 5)}
        self.assertEqual(m.classify(D(1.0), dd_ok), "ADVANTAGE")
        self.assertEqual(m.classify(D(1.0), dd_bad), "MIXED")
        d = D(1.0)
        d["0.6-1.0"]["reference"] = -0.1
        self.assertEqual(m.classify(d, dd_ok), "MIXED")
        d["1-1"]["combined"] = None
        self.assertEqual(m.classify(d, dd_ok), "NO ADVANTAGE")
        self.assertEqual(m.classify(D(-1.0), dd_ok), "NO ADVANTAGE")

    def test_joint_value(self):
        ca = {c: 1.0 for c in m.CELLS}
        cb = dict(ca)
        rates = {"A": 0.3, "B": 0.2, "C": 0.1}
        self.assertEqual(m.joint_value(ca, cb, rates), "JOINT VALUE")
        self.assertEqual(m.joint_value(ca, cb, dict(rates, C=0.25)), "NO JOINT VALUE")
        self.assertEqual(m.joint_value(dict(ca, **{"1-1": -1.0}), cb, rates), "NO JOINT VALUE")
        two = dict(ca, **{"0.6-0.6": -1, "0.6-1.0": -1})
        self.assertEqual(m.joint_value(two, cb, rates), "NO JOINT VALUE")
        self.assertEqual(m.joint_value(dict(ca, **{"0.6-0.6": -1}), cb, rates), "JOINT VALUE")

    def test_path_label_and_fast_stops(self):
        def res(conf, cf, v3):
            return {"trade": {"netPnl": v3}, "signals": {"C": {"trigger": 610, "pathConfirmed": conf,
                                                               "trade": {"netPnl": cf}}}}
        self.assertEqual(m.path_label([res(True, -20, -100), res(False, -20, 50)], "C")["label"], "PATH-CONSISTENT")
        self.assertEqual(m.path_label([res(True, -20, 50), res(False, -20, -100)], "C")["label"], "MARK-DEPENDENT")
        tr = trade()
        one = m.analyze_trade(tr, ctx_for(tr, {605: 0.5, 610: 1.95}), None, ST)
        fast = m.analyze_trade(tr, ctx_for(tr, {605: 1.05, 610: 1.0, 615: 1.95}), None, ST)
        slow = m.analyze_trade(tr, ctx_for(tr, {605: 1.05, 610: 1.10, 615: 1.95}), None, ST)
        fs = m.fast_stops([one, fast, slow])
        self.assertEqual([(x["oneStep"], x["fast"]) for x in fs], [(True, False), (False, True), (False, False)])
        self.assertAlmostEqual(fs[2]["lastMarkOfStopLevel"], 1.10 / 1.9)


class EntryQuantities(unittest.TestCase):
    """The five quantities in every cell; the scenario entry mark starts from the raw model price, uses the entry
    intrinsic once, and is never the scenario entry price or the fill (review 2)."""

    def q(self, cell, raw=1.0, spx0=5000.0):
        sc = m.CELL_SCENARIOS[cell]
        return m.entry_quantities(raw, spx0, "CALL", 5050.0, 5060.0, sc, m.exit_settings(CFG, sc))

    def test_all_four_cells_out_of_the_money(self):
        want = {"1-1": (1.0, 1.0, 0.95, 1.0), "0.6-0.6": (1.0, 0.6, 0.55, 0.6),
                "0.6-1.0": (1.0, 0.6, 0.55, 1.0), "1.0-0.6": (1.0, 1.0, 0.95, 0.6)}
        for cell, w in want.items():
            q = self.q(cell)
            got = (q["rawEntryModelPrice"], q["scenarioEntryPrice"], q["entryFill"], q["scenarioEntryMark"])
            for a, b in zip(got, w):
                self.assertAlmostEqual(a, b, msg=cell)

    def test_unequal_multipliers_use_the_entry_intrinsic_once(self):
        q = self.q("1.0-0.6", raw=6.0, spx0=5055.0)              # intrinsic 5
        self.assertAlmostEqual(q["scenarioEntryMark"], 5 + 0.6 * (6.0 - 5))
        self.assertNotAlmostEqual(q["scenarioEntryMark"], 0.6 * q["scenarioEntryPrice"])
        q = self.q("0.6-1.0", raw=6.0, spx0=5055.0)
        self.assertAlmostEqual(q["scenarioEntryPrice"], 3.6)
        self.assertEqual(q["scenarioEntryMark"], 6.0)            # b = 1: the raw price, not a x raw
        q = self.q("0.6-0.6", raw=6.0, spx0=5055.0)
        self.assertAlmostEqual(q["scenarioEntryMark"], 5 + 0.6 * 1.0)
        self.assertAlmostEqual(q["entryFill"], 3.6 - 0.05)

    def run_cell(self, cell, marks):
        tr = trade()
        sc = m.CELL_SCENARIOS[cell]
        return m.analyze_trade(tr, ctx_for(tr, marks), sc, m.exit_settings(CFG, sc))

    def test_progression_starts_at_the_scenario_entry_mark(self):
        # 0.6-1.0: entry mark 1.0 (not the fill 0.55): 0.9 < 0.95 < 1.0 is no new high
        r = self.run_cell("0.6-1.0", {605: 0.9, 610: 0.95, 615: 1.0, 620: 3.0})
        self.assertFalse(any(x["worsening"] for x in r["rows"] if x["t"] < 620))   # from the fill it would be 610
        self.assertEqual(r["trade"]["exitReason"], "STOP_LOSS")
        self.assertEqual(r["entry"]["scenarioEntryMark"], 1.0)
        # 1.0-0.6: entry mark 0.6 on the cell scale: 0.63 < 0.66 is a new high above 0.6
        r = self.run_cell("1.0-0.6", {605: 1.05, 610: 1.10, 620: 0.1})
        self.assertTrue(next(x for x in r["rows"] if x["t"] == 610)["worsening"])
        self.assertAlmostEqual(r["entry"]["scenarioEntryMark"], 0.6)
        for cell in m.CELLS:
            r = self.run_cell(cell, {605: 1.05})
            self.assertEqual(r["entry"]["entryFill"], r["trade"]["entryFill"])


class UnknownSources(unittest.TestCase):
    def test_missing_rule_is_unknown_never_invalidated(self):
        r = row(605, rules=truths(call_vix_rising="TRUE", positive_gamma="TRUE"))
        del r["ruleResults"]["call-below-vwap"]
        t, why = m.held_truths_detail(r, "CALL", 5050.0, CALL_ITEMS)
        self.assertEqual(why, {"call-below-vwap": "RULE_NOT_IN_TRACE"})
        lo, hi = m.score_bounds(t, CALL_ITEMS)
        self.assertEqual((lo, hi), (4, 6))
        self.assertEqual(m.thesis_state(lo, hi, 5), "UNKNOWN")

    def test_engine_unknown_keeps_the_invalid_inputs_and_walls(self):
        r = row(605, rules=truths(call_add_weak="UNKNOWN"), call_wall=None)
        r["quality"] = {"spx": {"status": "VALID"}, "add": {"status": "STALE"}, "walls": {"status": "MISSING"}}
        _, why = m.held_truths_detail(r, "CALL", 5050.0, CALL_ITEMS)
        self.assertEqual(why["call-short-above-wall"], "WALLS_NOT_VALID")
        self.assertIn("add", why["call-add-weak"])
        self.assertTrue(why["call-add-weak"].startswith("RULE_UNKNOWN_IN_TRACE"))

    def test_steps_after_1545_have_no_trace(self):
        tr = trade(940)
        r = m.analyze_trade(tr, ctx_for(tr, {955: 1.0}), None, ST)
        late = next(x for x in r["rows"] if x["t"] == 950)
        self.assertEqual(late["unknownSources"], {"*": "NO_TRACE_STEP"})
        self.assertIsNone(late["thesis"])


class StopTimingAndConsistency(unittest.TestCase):
    def res(self, marks, rules_at=None):
        tr = trade()
        return m.analyze_trade(tr, ctx_for(tr, marks, rules_at), None, ST)

    def test_stop_timing_counts(self):
        a = self.res({605: 1.95})                                        # stop at +5, no worsening
        b = self.res({605: 1.05, 610: 1.95})                             # first worsening at the stop (+10)
        c = self.res({605: 1.05, 610: 1.10, 615: 1.95}, {610: INVALID})  # worsening and C before the stop
        st = m.stop_timing([a, b, c])
        self.assertEqual(st, {"stops": 3, "at5": 1, "at10": 1, "noWorseningBeforeOrAtStop": 1,
                              "firstWorseningAtStop": 1, "worseningBeforeStop": 1, "cStrictlyBeforeStop": 1})
        self.assertTrue(b["availability"]["B"]["sameStepAsV3Exit"])
        self.assertIsNone(b["signals"]["B"]["trigger"])
        self.assertFalse(c["availability"]["C"]["sameStepAsV3Exit"])

    def test_consistency(self):
        r = self.res({605: 1.05, 610: 1.10, 615: 1.15, 620: 1.95}, {615: INVALID, 620: INVALID})
        self.assertEqual(m.consistency_problems([r]), [])
        bad = copy.deepcopy(r)
        bad["signals"]["C"]["trigger"] = 605
        self.assertTrue(m.consistency_problems([bad]))
        bad = copy.deepcopy(r)
        bad["rows"][0]["C"] = True
        self.assertTrue(m.consistency_problems([bad]))
        bad = copy.deepcopy(r)
        bad["signals"]["A"]["estPnl"] = 1.0
        self.assertTrue(m.consistency_problems([bad]))

    def test_random_paths_are_consistent(self):
        rng = random.Random(11)
        for _ in range(60):
            marks = {t: round(max(0.05, 1 + rng.gauss(0, 0.3)), 3) for t in range(605, 960, 5) if rng.random() > 0.1}
            rules = {t: INVALID for t in range(605, 950, 5) if rng.random() > 0.5}
            self.assertEqual(m.consistency_problems([self.res(marks, rules)]), [])


class Pins(unittest.TestCase):
    def test_pin_problems(self):
        rec = {"runs": {c: {"sha256": m.PINNED["runs"][c]} for c in m.CELLS},
               "configs": {c: {"sha256": m.PINNED["configs"][c]} for c in m.CELLS},
               "pricingConfig": {"sha256": m.PINNED["pricingConfig"]}}
        self.assertEqual(m.pin_problems(rec), [])
        rec["runs"]["0.6-1.0"]["sha256"] = "0" * 64
        rec["pricingConfig"]["sha256"] = "1" * 64
        self.assertEqual(len(m.pin_problems(rec)), 2)

    def test_pinned_values_are_a025s_and_the_commit_blobs(self):
        self.assertEqual(m.PINNED["runs"]["1-1"][:8], "55c1a97a")
        self.assertEqual(m.PINNED["configs"]["1-1"][:8], "7051c913")
        self.assertEqual(m.PINNED["pricingConfig"][:8], "93245827")

    def test_parity_stops_on_a_pin_mismatch_before_parsing_a_run(self):
        with tempfile.TemporaryDirectory() as d:
            w = World(d)
            with mock.patch.object(m.m12, "_read_json", side_effect=AssertionError("parsed")):
                with self.assertRaisesRegex(ValueError, "pinned manifest"):
                    m.run_parity(w.runs, w.raw, "java", None, d, Path(d, "p"), require_clean=False,
                                 probe=w.fake_probe())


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
spec = orig("m016_fresh", here / "m016-conditional-early-exit.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
binding = mod.code_binding()
print(json.dumps({"loaded": sorted(set(seen)), "binding": binding}))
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
        h, l = round(max(o, c) + rng.random(), 2), round(min(o, c) - rng.random(), 2)
        cs.append({"t": m.hhmm(lab), "o": round(o, 2), "h": h, "l": l, "c": c, "vwap": round((h + l + c) / 3, 2)})
    hist = [{"time": f"{m.hhmm(570 + i)}:00", "vix": 20.0, "add": 0} for i in range(390)]
    Path(raw_dir, f"{date}.json").write_text(json.dumps(
        {"market_data": {"spx": {"candles_5m": cs}, "other_indexes_history": hist}}), encoding="utf-8")
    return (570 + 5 * 77, cs[-1]["c"])


class World:
    """Four synthetic runs (two trades each), raw files and a fake probe. The cells' trades are produced with
    the module's replay, so P2 tests the wiring; the replay itself is tested by hand above."""

    DAYS = (("2026-05-04", {605: 1.05, 610: 1.10, 615: 1.15, 620: 1.95, 625: 2.4}),
            ("2026-09-14", {605: 0.9, 610: 0.6, 615: 0.2, 620: 0.1}))

    def __init__(self, d):
        self.d = Path(d)
        self.runs, self.raw = self.d / "runs", self.d / "rawdata"
        self.runs.mkdir()
        self.raw.mkdir()
        rng = random.Random(7)
        base_trades, trace, self.probe = [], [], []
        cell_trades = {c: [] for c in m.CELLS}
        for date, marks in self.DAYS:
            last_bar = write_raw(self.raw, date, rng)
            tr = trade(date=date)
            t0 = 600
            ex, _ = m.replay_v3(tr, path_of(marks), 0.95, None, ST)
            for t, r in base_trace(tr, marks, ex["exitTime"]).items():
                r["date"] = date
                trace.append(r)
            self.probe += list(probe_of(tr, marks).values())
            for i, k in enumerate(list(probe_of(tr, marks))):
                self.probe[-len(probe_of(tr, marks)) + i]["id"] = k
            for c in m.CELLS:
                sc = m.CELL_SCENARIOS[c]
                st = m.exit_settings(CFG, sc)
                fill = m.entry_fill(1.0, sc, st)
                e, _ = m.replay_v3(tr, path_of(marks), fill, sc, st, last_bar)
                cell_trades[c].append(dict(tr, entryFill=fill, exitTime=f"{m.hhmm(e['exitTime'])}:00",
                                           exitReason=e["exitReason"], exitFill=e["exitFill"], netPnl=e["netPnl"],
                                           lateMinutes=e["lateMinutes"], holdMinutes=e["holdMinutes"]))
            base_trades.append(cell_trades["1-1"][-1])
        for c in m.CELLS:
            sc = m.CELL_SCENARIOS[c]
            a = {"pricingHash": "h"}
            if sc:
                a["priceScenario"] = {"entryMultiplier": sc[0], "markMultiplier": sc[1]}
            run = {"runId": m.RUNS[c], "status": "COMPLETED", "dataDates": [x[0] for x in self.DAYS],
                   "manifest": {"assumptions": a}, "details": {"trades": cell_trades[c], "dataErrors": []}}
            if c == "1-1":
                run["details"]["trace"] = trace
            (self.runs / f"{m.RUNS[c]}.json").write_text(json.dumps(run), encoding="utf-8")
        self.stops = sum(1 for t in base_trades if t["exitReason"] == "STOP_LOSS")

    def pinned(self):
        rec = m.inputs_record(self.runs, m.CELL_CONFIGS)
        return {"runs": {c: v["sha256"] for c, v in rec["runs"].items()},
                "configs": {c: v["sha256"] for c, v in rec["configs"].items()},
                "pricingConfig": rec["pricingConfig"]["sha256"]}

    def fake_probe(self):
        def run(requests):
            by = {r["id"]: r for r in self.probe}
            res = [by.get(q["id"], {"id": q["id"], "step": None, "reason": "NO_VALID_STEP_WITHIN_GAP"})
                   for q in requests]
            p = self.d / "probe-results.json"
            p.write_text(json.dumps(res), encoding="utf-8")
            return res, {"results": {"path": str(p), "sha256": m.m12.sha256(p)}}
        return run


class Provenance(unittest.TestCase):
    def test_binding_lists_every_loaded_project_module(self):
        out = fresh_binding()
        paths = [x["path"] for x in out["binding"]["scripts"]]
        self.assertEqual(paths, sorted(paths))
        self.assertEqual(set(out["loaded"]) | {"scripts/m016-conditional-early-exit.py"}, set(paths))
        self.assertTrue(all(len(x["sha256"]) == 64 for x in out["binding"]["scripts"]))
        self.assertEqual(out["binding"]["design"]["path"],
                         "strategies/odte-spx-credit-spread/research/M016-conditional-early-exit.md")

    def test_in_process_binding_equals_fresh_process_binding(self):
        self.assertEqual(m.code_binding(), fresh_binding()["binding"])

    def test_require_same_code(self):
        b = m.code_binding()
        m.require_same_code(b)
        changed = copy.deepcopy(b)
        changed["scripts"][0]["sha256"] = "0" * 64
        with self.assertRaises(ValueError):
            m.require_same_code(changed)

    def test_runs_stop_on_failed_provenance_before_reading_data(self):
        bad = {"commit": "x", "clean": False, "autocrlf": "true", "ok": False}
        with mock.patch.object(m.m12, "provenance", return_value=bad), \
                mock.patch.object(m.m12, "_read_json", side_effect=AssertionError("data read")):
            for call in (lambda: m.run_parity("nowhere", "nowhere", "java", "x.jar", ".", "p"),
                         lambda: m.run_coverage("nowhere", "nowhere", "p.json", "q.json", "p"),
                         lambda: m.run_score("nowhere", "nowhere", "c.json", "q.json", "p")):
                with self.assertRaisesRegex(ValueError, "provenance not confirmed"):
                    call()

    def test_check_runs(self):
        with tempfile.TemporaryDirectory() as d:
            w = World(d)
            runs = {c: json.loads((w.runs / f"{m.RUNS[c]}.json").read_text()) for c in m.CELLS}
        with mock.patch.object(m, "EXPECTED_TRADES", 2), mock.patch.object(m, "EXPECTED_STOPS", w.stops):
            self.assertEqual(m.check_runs(runs), [])
            bad = copy.deepcopy(runs)
            bad["0.6-0.6"]["manifest"]["assumptions"]["pricingHash"] = "other"
            bad["1.0-0.6"]["manifest"]["assumptions"]["priceScenario"]["markMultiplier"] = 0.8
            bad["0.6-1.0"]["details"]["trades"][0]["shortStrike"] = 5055.0
            bad["1-1"]["dataDates"].append("2026-11-25")
            msgs = " ".join(m.check_runs(bad))
            for part in ("pricing hashes", "price scenario", "entries differ", "dates after"):
                self.assertIn(part, msgs)


class EndToEnd(unittest.TestCase):
    def test_parity_coverage_and_score(self):
        with tempfile.TemporaryDirectory() as d:
            w = World(d)
            out = Path(d, "out")
            out.mkdir()
            with mock.patch.object(m, "EXPECTED_TRADES", 2), mock.patch.object(m, "EXPECTED_STOPS", w.stops), \
                    mock.patch.object(m, "PINNED", w.pinned()):
                par = m.run_parity(w.runs, w.raw, "java", None, d, out / "parity", require_clean=False,
                                   probe=w.fake_probe())
                self.assertTrue(par["parity"]["ok"], par["parity"])
                probe_path = Path(d, "probe-results.json")
                cov = m.run_coverage(w.runs, w.raw, out / "parity.json", probe_path, out / "coverage",
                                     require_clean=False)
                c = cov["coverage"]["1-1"]
                self.assertEqual(c["trades"], 2)
                md = (out / "coverage.md").read_text(encoding="utf-8").split("## 1. Data", 1)[1]
                text = json.dumps(cov["coverage"]) + md
                for word in ("netPnl", "estPnl", "benefit", "classification", "ADVANTAGE", "maxDrawdown",
                             "lossReduction", "profitSacrifice", "worst5", "expectancy", "profitFactor"):
                    self.assertNotIn(word, text)
                self.assertEqual(cov["coverage"]["1-1"]["consistency"], [])
                # a logic consistency violation stops coverage with no output
                with mock.patch.object(m, "consistency_problems", return_value=["C before A"]):
                    with self.assertRaisesRegex(ValueError, "logic consistency failed"):
                        m.run_coverage(w.runs, w.raw, out / "parity.json", probe_path, out / "cov-bad",
                                       require_clean=False)
                self.assertFalse((out / "cov-bad.json").exists())
                sc = m.run_score(w.runs, w.raw, out / "coverage.json", probe_path, out / "score",
                                 require_clean=False)
                self.assertIn(sc["measures"]["classification"]["C"], ("ADVANTAGE", "MIXED", "NO ADVANTAGE"))
                first = sc["trades"]["1-1"][0]
                self.assertEqual(first["signals"]["B"]["trigger"], "10:10")
                with self.assertRaises(FileExistsError):
                    m.run_score(w.runs, w.raw, out / "coverage.json", probe_path, out / "score",
                                require_clean=False)
                # a changed probe result file is refused
                probe_path.write_text("[]", encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "probe results differ"):
                    m.run_score(w.runs, w.raw, out / "coverage.json", probe_path, out / "score2",
                                require_clean=False)
                # a failed parity report blocks coverage
                rep = json.loads((out / "parity.json").read_text())
                rep["parity"]["ok"] = False
                (out / "parity-bad.json").write_text(json.dumps(rep), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "parity did not pass"):
                    m.run_coverage(w.runs, w.raw, out / "parity-bad.json", probe_path, out / "cov2",
                                   require_clean=False)
                # a report from other code is refused
                rep = json.loads((out / "coverage.json").read_text())
                rep["code"]["scripts"][0]["sha256"] = "0" * 64
                (out / "coverage-other.json").write_text(json.dumps(rep), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "differs from the coverage run"):
                    m.run_score(w.runs, w.raw, out / "coverage-other.json", probe_path, out / "score3",
                                require_clean=False)

    def test_parity_reports_a_replay_difference(self):
        with tempfile.TemporaryDirectory() as d:
            w = World(d)
            f = w.runs / f"{m.RUNS['0.6-0.6']}.json"
            run = json.loads(f.read_text())
            run["details"]["trades"][0]["netPnl"] += 0.01
            f.write_text(json.dumps(run), encoding="utf-8")
            with mock.patch.object(m, "EXPECTED_TRADES", 2), mock.patch.object(m, "EXPECTED_STOPS", w.stops), \
                    mock.patch.object(m, "PINNED", w.pinned()):
                par = m.run_parity(w.runs, w.raw, "java", None, d, Path(d, "parity"), require_clean=False,
                                   probe=w.fake_probe())
            self.assertFalse(par["parity"]["ok"])
            self.assertEqual(len(par["parity"]["P2"]["0.6-0.6"]), 1)


if __name__ == "__main__":
    unittest.main()
