"""Tests for m011-v3-diagnosis.py (M011 Phase 1). Synthetic inputs only; no market data is read."""

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

_spec = importlib.util.spec_from_file_location("m011_v3_diagnosis", Path(__file__).with_name("m011-v3-diagnosis.py"))
m = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(m)


def trade(date="2026-05-04", side="CALL", entry="10:30:00", exit_time="11:00:00", reason="STOP_LOSS", pnl=-50.0,
          short=6050.0, long=6060.0, entry_price=0.60, entry_fill=0.55, call=5, put=3, exit_fill=1.10):
    return {"date": date, "side": side, "entryTime": entry, "exitTime": exit_time, "exitReason": reason,
            "netPnl": pnl, "shortStrike": short, "longStrike": long, "entryPrice": entry_price,
            "entryFill": entry_fill, "exitFill": exit_fill, "callScore": call, "putScore": put}


def run(trades, scenario=None, commit="6974ee9", dirty=False, data_hash="h", pricing="p"):
    assumptions = {"pricingHash": pricing}
    if scenario:
        assumptions["priceScenario"] = {"entryMultiplier": scenario[0], "markMultiplier": scenario[1]}
    return {"runId": "r", "status": "COMPLETED", "startDate": "2026-04-01", "endDate": "2026-11-24",
            "dataDates": ["2026-05-04"],
            "manifest": {"engineCommit": commit, "engineDirty": dirty, "dataHash": data_hash, "dataFiles": {},
                         "closedDates": [], "missingDates": [], "assumptions": assumptions},
            "details": {"trades": trades, "trace": [], "days": [], "dataErrors": []}}


def four(trades_by_cell=None, base=None):
    base = base if base is not None else [trade()]
    t = trades_by_cell or {}
    return {"1-1": run(t.get("1-1", base)), "0.6-0.6": run(t.get("0.6-0.6", base), (0.6, 0.6)),
            "0.6-1.0": run(t.get("0.6-1.0", base), (0.6, 1.0)), "1.0-0.6": run(t.get("1.0-0.6", base), (1.0, 0.6))}


def bars(spec):
    """[(label, high, low)] -> candles (label, high, low, close) with close = (high + low) / 2."""
    return [(lab, h, low, (h + low) / 2) for lab, h, low in spec]


def flat(from_label, to_label, price=6000.0):
    out, mnt = [], int(from_label[:2]) * 60 + int(from_label[3:])
    end = int(to_label[:2]) * 60 + int(to_label[3:])
    while mnt <= end:
        out.append((f"{mnt // 60:02d}:{mnt % 60:02d}", price + 1, price - 1, price))
        mnt += 5
    return out


def replace(candles, label, high, low, close=None):
    return [(lab, high, low, close if close is not None else (high + low) / 2) if lab == label else c
            for c, lab in ((c, c[0]) for c in candles)]


# ---------------------------------------------------------------- Task 2

class InputsTest(unittest.TestCase):
    def test_period_boundaries(self):
        self.assertEqual(m.period_of("2026-08-31"), "development")
        self.assertEqual(m.period_of("2026-09-01"), "reference")
        self.assertIsNone(m.period_of("2026-11-25"))

    def test_resolved_drops_null_pnl_and_counts(self):
        kept, n = m.resolved([trade(), trade(pnl=None), trade(pnl=10.0)])
        self.assertEqual((len(kept), n), (2, 1))

    def test_run_problems_flags_dirty_or_other_commit(self):
        runs = four()
        runs["0.6-0.6"]["manifest"]["engineDirty"] = True
        runs["1.0-0.6"]["manifest"]["engineCommit"] = "abc1234"
        problems = m.run_problems(runs, run([trade()]))
        self.assertTrue(any("0.6-0.6" in p and "clean" in p for p in problems))
        self.assertTrue(any("1.0-0.6" in p and "abc1234" in p for p in problems))

    def test_run_problems_flags_wrong_scenario(self):
        runs = four()
        runs["0.6-1.0"] = run([trade()], (1.0, 0.6))
        self.assertTrue(any("0.6-1.0" in p and "scenario" in p for p in m.run_problems(runs, run([trade()]))))

    def test_run_problems_pass_and_d015_trades(self):
        self.assertEqual(m.run_problems(four(), run([trade()])), [])
        self.assertTrue(any("D015" in p for p in m.run_problems(four(), run([trade(pnl=-49.0)]))))

    def test_entry_identity_flags_strike_mismatch(self):
        runs = four({"0.6-1.0": [trade(short=6055.0, long=6065.0)]})
        self.assertTrue(any("0.6-1.0" in p for p in m.entry_identity_problems(runs)))
        self.assertEqual(m.entry_identity_problems(four()), [])


# ---------------------------------------------------------------- Task 3

class AttributionTest(unittest.TestCase):
    def test_time_bucket_edges(self):
        self.assertEqual(m.time_bucket("10:00:00"), "10:00")
        self.assertEqual(m.time_bucket("10:55:00"), "10:05-10:55")
        self.assertEqual(m.time_bucket("11:00:00"), "11:00-11:55")
        self.assertEqual(m.time_bucket("12:00:00"), "12:00+")
        self.assertEqual(m.time_bucket("14:35:00"), "12:00+")

    def test_score_uses_opened_side(self):
        self.assertEqual(m.group_keys(trade(side="CALL", call=5, put=7), "STOP_LOSS")["score"], "5")
        self.assertEqual(m.group_keys(trade(side="PUT", call=5, put=7), "STOP_LOSS")["score"], "6+")
        self.assertEqual(m.group_keys(trade(), "TAKE_PROFIT")["exit"], "TAKE_PROFIT")

    def test_dominant_groups_within_one_dimension(self):
        self.assertEqual(m.dominant_groups({"A": -60.0, "B": 30.0, "C": 10.0}), ["A"])
        self.assertEqual(m.dominant_groups({"A": -40.0, "B": 35.0, "C": 25.0}), ["A", "B"])
        self.assertEqual(m.dominant_groups({"A": 0.0}), [])

    def test_one_day_dependent(self):
        c = m.concentration([100.0, -30.0, -30.0, -30.0])
        self.assertEqual(c["dropBest1"], -90.0)
        self.assertTrue(c["oneDayDependent"])
        c2 = m.concentration([-10.0, -20.0, -30.0, 5.0])
        self.assertFalse(c2["oneDayDependent"])
        self.assertAlmostEqual(c2["worstShare"]["1"], 0.5)

    def test_drop_to_zero_is_one_day_dependent(self):
        # user 2026-12-03: after dropping any one day the net must stay strictly negative; zero does not qualify
        c = m.concentration([-30.0, 10.0, -10.0])
        self.assertEqual(c["dropWorst1"], 0.0)
        self.assertTrue(c["oneDayDependent"])

    def test_sign_flag(self):
        self.assertTrue(m.sign_flag([1.0, 2.0, -1.0, 3.0]))
        self.assertFalse(m.sign_flag([1.0, 2.0, 0.5, 3.0]))

    def test_attribution_uses_base_exit_membership(self):
        base = [trade(date="2026-05-04", reason="STOP_LOSS", pnl=-50.0),
                trade(date="2026-09-08", reason="TAKE_PROFIT", pnl=20.0)]
        other = [trade(date="2026-05-04", reason="TAKE_PROFIT", pnl=10.0),
                 trade(date="2026-09-08", reason="TAKE_PROFIT", pnl=20.0)]
        a = m.attribution(four({"0.6-0.6": other}, base))
        self.assertEqual(a["cells"]["0.6-0.6"]["combined"]["exit"]["STOP_LOSS"]["net"], 10.0)
        self.assertTrue(a["signFlags"]["combined"]["exit"]["STOP_LOSS"])
        self.assertEqual(a["cells"]["0.6-0.6"]["combined"]["exitOwn"]["TAKE_PROFIT"]["n"], 2)


# ---------------------------------------------------------------- Task 4

class StopPathTest(unittest.TestCase):
    def day(self):
        return flat("09:35", "15:55")

    def test_contract_close_early_table(self):
        self.assertEqual(m.contract_close("2026-05-04"), 16 * 60)
        self.assertEqual(m.contract_close("2026-11-27"), 13 * 60)

    def test_stop_at_first_step_complete_empty(self):
        t = trade(entry="14:05:00", exit_time="14:10:00", short=6050.0)
        c = m.stop_class(t, "14:10:00", self.day(), "2026-05-04")
        self.assertEqual((c["before"]["touched"], c["before"]["complete"]), (False, True))
        self.assertEqual(c["cls"], "M")

    def test_touch_after_decision_is_late(self):
        candles = replace(self.day(), "11:00", 6051.0, 6000.0)  # the bar labelled at the decision time
        c = m.stop_class(trade(entry="10:30:00", exit_time="11:00:00"), "11:00:00", candles, "2026-05-04")
        self.assertEqual(c["cls"], "L")

    def test_touch_before_decision_is_T(self):
        candles = replace(self.day(), "10:55", 6051.0, 6000.0)
        self.assertEqual(m.stop_class(trade(), "11:00:00", candles, "2026-05-04")["cls"], "T")

    def test_truncated_day_is_U_not_M(self):
        candles = flat("09:35", "15:00")
        c = m.stop_class(trade(), "11:00:00", candles, "2026-05-04")
        self.assertTrue(c["truncated"])
        self.assertIsNone(c["proxyIntrinsic"])
        self.assertEqual(c["cls"], "U")

    def test_missing_bar_without_touch_is_U(self):
        candles = [c for c in self.day() if c[0] != "10:45"]
        self.assertEqual(m.stop_class(trade(), "11:00:00", candles, "2026-05-04")["cls"], "U")

    def test_touch_observed_despite_gap_is_T(self):
        candles = [c for c in replace(self.day(), "10:40", 6051.0, 6000.0) if c[0] != "10:45"]
        self.assertEqual(m.stop_class(trade(), "11:00:00", candles, "2026-05-04")["cls"], "T")

    def test_close_beyond_short_is_a_late_touch_not_N(self):
        # a valid bar has low <= close <= high, so a proxy in the money is always observed as a touch (L, not N)
        candles = replace(self.day(), "15:55", 6049.0, 6000.0, close=6049.0)
        c = m.stop_class(trade(short=6048.9, long=6058.9), "11:00:00", candles, "2026-05-04")
        self.assertEqual(c["cls"], "L")
        self.assertGreater(c["proxyIntrinsic"], 0)
        put = trade(side="PUT", short=5950.0, long=5940.0)
        candles2 = replace(self.day(), "15:55", 6001.0, 5951.0, close=5951.0)
        self.assertEqual(m.stop_class(put, "11:00:00", candles2, "2026-05-04")["cls"], "M")

    def test_intrinsic_clamped_to_width(self):
        self.assertEqual(m.proxy_intrinsic("CALL", 6050.0, 6060.0, 6100.0), 10.0)
        self.assertEqual(m.proxy_intrinsic("PUT", 5950.0, 5940.0, 5945.0), 5.0)
        self.assertEqual(m.proxy_intrinsic("CALL", 6050.0, 6060.0, 6000.0), 0.0)

    def test_x1_gate_own_stops_and_undecidable(self):
        stop_dev = trade(date="2026-05-04", reason="STOP_LOSS", pnl=-60.0)
        tp_ref = trade(date="2026-09-08", reason="TAKE_PROFIT", pnl=20.0)
        runs = four(base=[stop_dev, tp_ref])
        gate = m.x1_gate(runs, lambda date: flat("09:35", "15:55"))
        self.assertEqual(gate["1-1"]["development"]["mShare"], 1.0)
        self.assertIsNone(gate["1-1"]["reference"]["mShare"])
        self.assertEqual(gate["1-1"]["reference"]["status"], "UNDECIDABLE")


# ---------------------------------------------------------------- Task 5

class CostTest(unittest.TestCase):
    def test_settled_trade_pays_half(self):
        self.assertEqual(m.fill_units(trade(reason="SETTLED_AT_CLOSE")), 0.5)
        self.assertEqual(m.stressed_net([trade(reason="SETTLED_AT_CLOSE", pnl=100.0)], 0.10), 95.0)

    def test_break_even_zeroes_net(self):
        ts = [trade(pnl=30.0), trade(pnl=-10.0, reason="TAKE_PROFIT"), trade(pnl=5.0, reason="SETTLED_AT_CLOSE")]
        self.assertAlmostEqual(m.stressed_net(ts, m.break_even(ts)), 0.0, places=9)

    def test_break_even_none_without_trades(self):
        self.assertIsNone(m.break_even([]))


# ---------------------------------------------------------------- Task 6

class PositionsTest(unittest.TestCase):
    def position(self, exits, entry="2026-05-06T10:37", qty=2, strike="6040/6050", option="CALL", extra=None):
        p = {"id": 1, "tradeDate": "2026-05-06", "status": "CLOSED", "symbol": "SPX", "tradeType": "SPREAD",
             "spreadType": "CREDIT", "optionType": option, "strike": strike, "quantityInitial": qty,
             "quantityRemaining": 0, "entryPrice": 0.50, "entryTime": entry, "exits": exits}
        p.update(extra or {})
        return p

    def test_exit_time_with_z_is_new_york(self):
        self.assertEqual(m.parse_ny_time("2026-05-06T14:20:00.000Z"), ("2026-05-06", "14:20:00"))
        self.assertEqual(m.parse_ny_time("2026-05-06T14:20"), ("2026-05-06", "14:20:00"))

    def test_partial_exits_matched_separately(self):
        rows = m.inventory_rows("2026-05-06", [self.position([
            {"exitTime": "2026-05-06T11:00:00", "exitQuantity": 1, "exitPrice": 0.30},
            {"exitTime": "2026-05-06T12:00:00Z", "exitQuantity": 1, "exitPrice": 0.20}])])
        reqs = m.probe_requests(rows, [])
        self.assertEqual([r["id"] for r in reqs], ["pos:2026-05-06:0:entry", "pos:2026-05-06:0:exit:0",
                                                   "pos:2026-05-06:0:exit:1"])
        self.assertEqual(reqs[2]["time"], "12:00:00")

    def test_held_to_expiry_quantity_unmatched(self):
        rows = m.inventory_rows("2026-05-06", [self.position([
            {"exitTime": "2026-05-06T11:00:00", "exitQuantity": 1, "exitPrice": 0.30}], qty=3)])
        self.assertEqual(rows[0]["heldToExpiry"], 2)

    def test_no_expiry_field_is_unverified(self):
        rows = m.inventory_rows("2026-05-06", [self.position([])])
        self.assertEqual(rows[0]["zeroDte"], "unverified")
        rows2 = m.inventory_rows("2026-05-06", [self.position([], extra={"expiration": "2026-05-07"})])
        self.assertEqual(rows2[0]["zeroDte"], "not 0DTE")

    def _compare(self, entry_price, entry_model, exit_price, exit_model, gap=0, reason=None):
        rows = m.inventory_rows("2026-05-06", [self.position([
            {"exitTime": "2026-05-06T11:00:00", "exitQuantity": 2, "exitPrice": exit_price}],
            extra={"entryPrice": entry_price})])
        probe = {"pos:2026-05-06:0:entry": {"id": "pos:2026-05-06:0:entry", "step": "10:35", "gapMinutes": gap,
                                            "modelPrice": entry_model, "reason": reason},
                 "pos:2026-05-06:0:exit:0": {"id": "pos:2026-05-06:0:exit:0", "step": "11:00", "gapMinutes": 0,
                                             "modelPrice": exit_model, "reason": None}}
        return m.compare(rows, probe)

    def test_entry_adverse_sign(self):
        c = self._compare(0.50, 0.65, 0.40, 0.35)  # simulated entry fill 0.60
        self.assertAlmostEqual(c["entry"]["rows"][0]["adverse"], 0.10)
        self.assertAlmostEqual(c["entry"]["rows"][0]["diffMid"], -0.15)

    def test_exit_adverse_sign(self):
        c = self._compare(0.50, 0.65, 0.40, 0.25)  # simulated exit fill 0.30
        self.assertAlmostEqual(c["exit"]["rows"][0]["adverse"], 0.10)
        self.assertEqual(c["exit"]["rows"][0]["quantity"], 2)

    def test_grid_needs_zero_seconds(self):
        rows = m.inventory_rows("2026-05-06", [self.position([])])
        probe = {"pos:2026-05-06:0:entry": {"id": "x", "step": "10:35", "gapMinutes": 0, "gapSeconds": 40,
                                            "modelPrice": 0.6, "reason": None}}
        self.assertFalse(m.compare(rows, probe)["entry"]["rows"][0]["grid"])
        probe["pos:2026-05-06:0:entry"]["gapSeconds"] = 0
        self.assertTrue(m.compare(rows, probe)["entry"]["rows"][0]["grid"])

    def test_gap_over_limit_unmatched_reason(self):
        c = self._compare(0.50, None, 0.40, 0.25, reason="NO_VALID_STEP_WITHIN_GAP")
        self.assertEqual(c["unmatched"]["entry"]["no valid step within 10 minutes"], 1)
        self.assertEqual(c["entry"]["rows"], [])

    def test_reproduction_mismatch_reported(self):
        base = [trade(date="2026-05-04", entry_price=0.61)]
        probe = {"v3:2026-05-04": {"id": "v3:2026-05-04", "modelPrice": 0.6100000001, "reason": None}}
        self.assertEqual(len(m.reproduction_problems(probe, base)), 1)
        probe["v3:2026-05-04"]["modelPrice"] = 0.61
        self.assertEqual(m.reproduction_problems(probe, base), [])


# ---------------------------------------------------------------- Task 7

class VerdictTest(unittest.TestCase):
    def test_pricing_priority_on_base_flip(self):
        self.assertEqual(m.pricing_verdict(True, False, False, None, 0), "PRIORITY")
        self.assertEqual(m.pricing_verdict(False, False, True, None, 0), "OPEN")
        self.assertEqual(m.pricing_verdict(False, False, False, 1.0, 12), "NOT INDICATED")

    def test_pricing_ratio_needs_ten_entries(self):
        self.assertEqual(m.pricing_verdict(False, False, False, 0.5, 9), "NOT INDICATED")
        self.assertEqual(m.pricing_verdict(False, False, False, 0.5, 10), "PRIORITY")
        self.assertEqual(m.pricing_verdict(False, False, False, 1.30, 10), "PRIORITY")

    def test_execution_ignores_favourable_fills(self):
        x = {"combined": 0.30, "development": 0.20, "reference": 0.40}
        self.assertEqual(m.execution_verdict(x, -0.50, 15), "NOT INDICATED")
        self.assertEqual(m.execution_verdict(x, 0.15, 15), "PRIORITY")
        self.assertEqual(m.execution_verdict(x, 0.15, 5), "OPEN")

    def test_execution_priority_below_0_10(self):
        self.assertEqual(m.execution_verdict({"combined": 0.05, "development": -0.1, "reference": 0.3}, None, 0),
                         "PRIORITY")
        self.assertEqual(m.execution_verdict({"combined": 0.20, "development": 0.05, "reference": 0.3}, None, 0),
                         "OPEN")

    def gate(self, passes):
        out = {}
        for cell, (dev, ref) in zip(m.CELLS, passes):
            out[cell] = {"development": {"pass": dev}, "reference": {"pass": ref}}
        return out

    def test_x1_needs_same_three_cells_both_periods(self):
        self.assertTrue(m.x1_qualifies(self.gate([(True, True)] * 3 + [(False, True)])))
        self.assertFalse(m.x1_qualifies(self.gate([(True, True), (True, True), (True, False), (False, True)])))

    def test_x1_undecidable_cell_fails(self):
        g = self.gate([(True, True)] * 2 + [(True, None), (True, True)])
        self.assertTrue(m.x1_qualifies(g))
        g2 = self.gate([(True, True)] * 2 + [(True, None), (False, True)])
        self.assertFalse(m.x1_qualifies(g2))

    def attr(self, groups):
        """groups: {(dim, name): (base_combined_net, n, nets_negative_everywhere, one_day_dependent)}"""
        cells = {}
        for cell in m.CELLS:
            cells[cell] = {}
            for period in ("development", "reference", "combined"):
                cells[cell][period] = {}
                for (dim, name), (net, n, neg, dep) in groups.items():
                    v = net if (period == "combined" and cell == "1-1") else (-1.0 if neg else 1.0)
                    cells[cell][period].setdefault(dim, {})[name] = {"n": n, "net": v,
                                                                     "concentration": {"oneDayDependent": dep}}
        return {"cells": cells}

    def test_x2_rejects_one_day_dependent_group(self):
        a = self.attr({("time", "10:00"): (-100.0, 12, True, True)})
        self.assertIsNone(m.x2_choice(a))

    def test_x2_tie_order(self):
        a = self.attr({("side", "PUT"): (-100.0, 12, True, False), ("time", "12:00+"): (-100.0, 12, True, False),
                       ("score", "5"): (-100.0, 12, True, False)})
        self.assertEqual(m.x2_choice(a), ("time", "12:00+"))
        b = self.attr({("side", "PUT"): (-120.0, 12, True, False), ("time", "12:00+"): (-100.0, 12, True, False)})
        self.assertEqual(m.x2_choice(b), ("side", "PUT"))

    def test_pricing_flip_in_one_period_counts(self):
        dev_flip = [trade(date="2026-05-04", pnl=-50.0), trade(date="2026-09-08", pnl=200.0)]
        dev_pos = [trade(date="2026-05-04", pnl=10.0), trade(date="2026-09-08", pnl=200.0)]
        a = m.attribution(four({"0.6-0.6": dev_pos}, dev_flip))
        self.assertTrue(a["baseFlip"]["development"])
        self.assertFalse(a["baseFlip"]["combined"])
        cost = m.cost_table(four({"0.6-0.6": dev_pos}, dev_flip))
        empty = {"entry": {"summary": {"all": {"n": 0, "ratioMid": {"median": None}, "adverse": {"median": None}}}}}
        gate = {c: {"development": {"pass": False}, "reference": {"pass": False}} for c in m.CELLS}
        self.assertEqual(m.verdicts(a, cost, empty, gate)["pricing"], "PRIORITY")

    def test_x2_needs_ten_trades(self):
        self.assertIsNone(m.x2_choice(self.attr({("side", "PUT"): (-120.0, 9, True, False)})))

    def test_exit_reason_group_never_x2(self):
        self.assertIsNone(m.x2_choice(self.attr({("exit", "STOP_LOSS"): (-500.0, 34, True, False)})))


class GuardTest(unittest.TestCase):
    def test_positions_reader_refuses_after_last_open(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, "2026-11-25.json").write_text(json.dumps({"positions": []}), encoding="utf-8")
            with self.assertRaises(m.d10.ReadGuardError):
                m.load_positions(d, "2026-11-25")

    def test_inventory_lists_only_opened_dates(self):
        with tempfile.TemporaryDirectory() as d:
            for date in ("2026-03-31", "2026-05-06", "2026-11-25"):
                Path(d, f"{date}.json").write_text(json.dumps({"positions": []}), encoding="utf-8")
            self.assertEqual(m.position_dates(d), ["2026-05-06"])


class ScoreSmokeTest(unittest.TestCase):
    """score() and render() end to end on one synthetic day, with the CLI probe stubbed."""

    def test_score_and_render(self):
        candles = [{"t": f"{mn // 60:02d}:{mn % 60:02d}", "o": 6000, "h": 6001, "l": 5999, "c": 6000, "vwap": 6000}
                   for mn in range(575, 960, 5)]
        position = {"id": 7, "tradeDate": "2026-05-04", "status": "CLOSED", "optionType": "CALL",
                    "strike": "6040/6050", "quantityInitial": 1, "quantityRemaining": 0, "entryPrice": 0.40,
                    "entryTime": "2026-05-04T10:37", "exits": [{"exitTime": "2026-05-04T11:02:00.000Z",
                                                                "exitQuantity": 1, "exitPrice": 0.10}]}
        base = [trade(date="2026-05-04", entry_price=0.60)]
        runs = four(base=base)
        stub_calls = []

        def fake_probe(java, jar, config, raw_dir, requests, workdir, tag):
            stub_calls.append([r["id"] for r in requests])
            res = {r["id"]: {"id": r["id"], "step": "10:35", "gapMinutes": 2, "gapSeconds": 120, "modelPrice": 0.50,
                             "reason": None} for r in requests}
            if "v3:2026-05-04" in res:
                res["v3:2026-05-04"]["modelPrice"] = 0.60
            return res, "req-sha", "res-sha"

        original = m.run_probe
        m.run_probe = fake_probe
        try:
            with tempfile.TemporaryDirectory() as d:
                Path(d, "2026-05-04.json").write_text(json.dumps(
                    {"market_data": {"spx": {"candles_5m": candles}}, "positions": [position]}), encoding="utf-8")
                rep = m.score(runs, run(base), d, "java", "jar", "cfg", d)
        finally:
            m.run_probe = original
        self.assertTrue(rep["ok"], rep["checks"])
        self.assertEqual(stub_calls, [["v3:2026-05-04"], ["pos:2026-05-04:0:entry", "pos:2026-05-04:0:exit:0"]])
        self.assertEqual(rep["positions"]["zeroDte"], {"unverified": 1})
        self.assertEqual(rep["fixedList"][0]["class"]["cls"], "M")
        self.assertAlmostEqual(rep["compare"]["entry"]["rows"][0]["adverse"], 0.05)
        text = m.render(rep)
        self.assertIn("## Verdicts", text)
        self.assertIn("| Pricing |", text)

    def test_score_stops_on_reproduction_mismatch(self):
        base = [trade(date="2026-05-04", entry_price=0.60)]

        calls = []

        def fake_probe(java, jar, config, raw_dir, requests, workdir, tag):
            calls.append(tag)
            return {r["id"]: {"id": r["id"], "modelPrice": 0.59, "reason": None, "gapMinutes": 0, "gapSeconds": 0,
                              "step": "10:30"} for r in requests}, "a", "b"

        original = m.run_probe
        m.run_probe = fake_probe
        try:
            with tempfile.TemporaryDirectory() as d:
                rep = m.score(four(base=base), run(base), d, "java", "jar", "cfg", d)
        finally:
            m.run_probe = original
        self.assertFalse(rep["ok"])
        self.assertNotIn("attribution", rep)
        self.assertEqual(calls, ["v3"])  # no real position is priced after a failed reproduction


if __name__ == "__main__":
    unittest.main()
