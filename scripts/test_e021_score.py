"""Synthetic tests for scripts/e021-score.py (no real data)."""
import copy
import hashlib
import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("e021score", HERE / "e021-score.py")
m = importlib.util.module_from_spec(spec)
sys.modules["e021score"] = m
spec.loader.exec_module(m)

TYPES_A = ("SHORT", "SHORT", "SHORT", "FULL", "FULL", "FULL", "SHORT", "SHORT", "FULL")
TYPES_B = ("SHORT", "SHORT", "FULL", "FULL", "FULL", "FULL", "FULL", "SHORT", "FULL", "FULL", "SHORT", "SHORT",
           "SHORT", "SHORT", "SHORT")
RETAINED = (("2026-04-06", "10:00:00", "PUT", "FULL"), ("2026-06-01", "10:00:00", "CALL", "SHORT"),
            ("2026-07-01", "11:00:00", "PUT", "FULL"), ("2026-09-15", "10:00:00", "CALL", "SHORT"),
            ("2026-10-20", "10:30:00", "PUT", "FULL"), ("2026-11-10", "10:00:00", "PUT", "SHORT"))
EMPTY_DAYS = ("2026-04-07", "2026-08-20", "2026-09-10", "2026-11-12")


def coverage():
    rows = []
    for keys, types, agree in ((m.GROUP_A, TYPES_A, False), (m.GROUP_B, TYPES_B, True)):
        for (d, tm, s), ty in zip(keys, types):
            rows.append({"date": d, "entryTime": tm, "side": s, "status": ty, "blocked": True, "vwapAgree": agree})
    for d, tm, s, ty in RETAINED:
        rows.append({"date": d, "entryTime": tm, "side": s, "status": ty, "blocked": False, "vwapAgree": True})
    return {"entryRows": rows}


def trade(k, pnl, breached=False, stop=False, mae=0.5):
    return {"date": k[0], "entryTime": k[1], "side": k[2], "netPnl": pnl, "breached": breached,
            "exitReason": m.STOP if stop else "TAKE_PROFIT", "maxMoveTowardShortEm": mae, "entryEmPts": 20.0,
            "entryFacts": {"emDay": 40.0}}


def runs(blocked_pnl=lambda k, c: -10.0, retained_pnl=lambda k, c: 5.0, blocked_kw=None, retained_kw=None):
    blocked_kw = blocked_kw or (lambda k: {"breached": True, "stop": True, "mae": 1.0})
    retained_kw = retained_kw or (lambda k: {})
    dates = sorted({k[0] for k in m.GROUP_A + m.GROUP_B} | {r[0] for r in RETAINED} | set(EMPTY_DAYS))
    out = {}
    for c in m.CELLS:
        blocked = [trade(k, blocked_pnl(k, c), **blocked_kw(k)) for k in m.GROUP_A + m.GROUP_B]
        kept = [trade(r[:3], retained_pnl(r[:3], c), **retained_kw(r[:3])) for r in RETAINED]
        v3 = sorted(blocked + kept, key=lambda t: (t["date"], t["entryTime"]))
        v21 = copy.deepcopy(kept)
        for t in v21:  # as the engine writes them: plus the opening-range facts and the guard rule results
            t["entryFacts"].update({"or1000Type": "FULL", "or1000Mid": 6000.5, "spxVsOr1000Mid": -0.5})
            t["ruleResults"] = {"or-mid-block-call": "FALSE", "or-mid-block-put": "FALSE"}
        for t in kept:
            t["ruleResults"] = {}
        for label, ts in (("v3", v3), ("v21", v21)):
            out[(label, c)] = {"dataDates": dates, "details": {"trades": ts, "dataErrors": []}}
    return out


def score(r):
    return m.score(coverage(), r)


class GroupTests(unittest.TestCase):
    def test_the_24_and_the_two_groups(self):
        g = m.groups(coverage())
        self.assertEqual(len(g), 24)
        self.assertEqual(sum(v[0] == "A" for v in g.values()), 9)
        self.assertEqual(sum(v[0] == "B" for v in g.values()), 15)
        rep = score(runs())
        self.assertEqual(rep["groups"]["all"]["1-1"]["combined"]["all"]["n"], 24)
        self.assertEqual(rep["groups"]["A"]["1-1"]["combined"]["all"]["n"], 9)
        self.assertEqual(rep["groups"]["B"]["1-1"]["combined"]["all"]["n"], 15)

    def test_a_moved_entry_breaks_the_registered_groups(self):
        cov = coverage()
        cov["entryRows"][0]["vwapAgree"] = True  # an A entry reclassified as B
        with self.assertRaises(m.ScoreError):
            m.groups(cov)
        cov = coverage()
        cov["entryRows"][-1]["blocked"] = True  # a 25th blocked entry
        with self.assertRaises(m.ScoreError):
            m.groups(cov)

    def test_periods_and_types_are_separate(self):
        rep = score(runs())
        a = rep["groups"]["A"]["1-1"]
        self.assertEqual(a["development"]["all"]["n"], 7)
        self.assertEqual(a["reference"]["all"]["n"], 2)
        self.assertEqual(a["combined"]["FULL"]["n"], 4)
        self.assertEqual(a["combined"]["SHORT"]["n"], 5)
        b = rep["groups"]["B"]["1-1"]
        self.assertEqual((b["development"]["all"]["n"], b["reference"]["all"]["n"]), (11, 4))
        self.assertEqual(b["reference"]["FULL"]["n"], 0)  # FULL contributes no Group B trade in reference
        self.assertEqual(b["development"]["FULL"]["n"], 7)

    def test_contribution_and_cells(self):
        r = runs(blocked_pnl=lambda k, c: {"1-1": -10.0, "0.6-0.6": -4.0, "0.6-1.0": 2.0, "1.0-0.6": -1.0}[c])
        rep = score(r)
        self.assertEqual(rep["groups"]["all"]["1-1"]["combined"]["all"]["contribution"], 240.0)
        self.assertEqual(rep["groups"]["all"]["0.6-1.0"]["combined"]["all"]["net"], 48.0)
        self.assertEqual(rep["groups"]["all"]["signs"], ["-", "-", "+", "-"])


class MetricTests(unittest.TestCase):
    def test_profit_factor_expectancy_and_more(self):
        ts = [trade(("2026-05-01", "10:00:00", "CALL"), 30.0), trade(("2026-05-02", "10:00:00", "CALL"), -10.0),
              trade(("2026-05-03", "10:00:00", "PUT"), -20.0), trade(("2026-05-04", "10:00:00", "PUT"), 10.0)]
        p = m.portfolio(ts, 8)
        self.assertEqual(p["netPnl"], 10.0)
        self.assertAlmostEqual(p["profitFactor"], 40.0 / 30.0)
        self.assertEqual(p["expectancy"], 2.5)
        self.assertEqual(p["winRate"], 0.5)
        self.assertEqual((p["avgWin"], p["avgLoss"]), (20.0, -15.0))
        self.assertEqual((p["worstTrade"], p["worstFive"]), (-20.0, 10.0))
        self.assertEqual(p["tradeFrequency"], 0.5)
        self.assertEqual(p["maxDrawdown"], 30.0)
        self.assertIsNone(m.portfolio([ts[0]], 1)["profitFactor"])  # no loss

    def test_max_drawdown_is_recomputed_in_time_order_not_subtracted(self):
        # v3: +10, -30 (blocked), +5, -20, +40. Drawdown 45 (peak 10 -> -35).
        days = ["2026-05-0" + str(i) for i in range(1, 6)]
        pnl = [10.0, -30.0, 5.0, -20.0, 40.0]
        v3 = [trade((d, "10:00:00", "CALL"), x) for d, x in zip(days, pnl)]
        self.assertEqual(m.max_drawdown(v3), 45.0)
        kept = [t for t in v3 if t["netPnl"] != -30.0]
        # recomputed: +10, +5, -20, +40 -> peak 15, trough -5: 20; "45 - 30 blocked" would wrongly give 15
        self.assertEqual(m.max_drawdown(kept), 20.0)
        # order matters: the same trades out of order give the right answer after sorting
        self.assertEqual(m.max_drawdown(list(reversed(kept))), 20.0)

    def test_paired_daily_difference_counts_days_without_a_trade_as_zero(self):
        days = ["2026-05-01", "2026-05-02", "2026-05-03", "2026-05-04"]
        a = [trade((days[0], "10:00:00", "CALL"), -10.0), trade((days[2], "10:00:00", "PUT"), 6.0)]
        c = [a[1]]
        p = m.paired(a, c, days)
        self.assertEqual((p["days"], p["changedDays"], p["sum"], p["mean"]), (4, 1, 10.0, 2.5))
        self.assertEqual(len(p["ci95"]), 2)
        self.assertEqual(m.paired(a, c, days)["ci95"], p["ci95"])  # fixed seed: reproducible

    def test_comparison_differences(self):
        rep = score(runs())
        x = rep["comparison"]["1-1"]["combined"]
        self.assertEqual(x["metrics"]["A"]["trades"], 30)
        self.assertEqual(x["metrics"]["B"]["trades"], 21)
        self.assertEqual(x["metrics"]["C"]["trades"], 6)
        self.assertEqual(x["B-A"]["netPnl"], 90.0)   # 9 Group A trades of -10 removed
        self.assertEqual(x["C-B"]["netPnl"], 150.0)  # 15 Group B trades
        self.assertEqual(x["C-A"]["netPnl"], 240.0)
        self.assertEqual(x["pairedDaily"]["C-A"]["sum"], 240.0)
        self.assertEqual(x["validDays"], len(runs()[("v3", "1-1")]["dataDates"]))
        self.assertEqual(rep["comparison"]["1-1"]["reference"]["B-A"]["netPnl"], 20.0)

    def test_data_error_days_are_not_valid_days(self):
        r = runs()
        r[("v3", "1-1")]["details"]["dataErrors"] = [{"date": EMPTY_DAYS[0]}]
        self.assertEqual(score(r)["comparison"]["1-1"]["combined"]["validDays"], len(r[("v3", "1-1")]["dataDates"]) - 1)


class CriteriaTests(unittest.TestCase):
    def test_go_when_everything_holds(self):
        cr = score(runs())["criteria"]
        self.assertTrue(all(cr[k]["pass"] for k in ("c2a", "c2b", "c2c", "c3")))
        self.assertEqual(cr["classification"], "GO")

    def test_a_zero_net_is_not_below_zero(self):
        ref = {k for k in m.GROUP_A + m.GROUP_B if k[0] >= "2026-09-01"}
        pnl = lambda k, c: (5.0 if k == sorted(ref)[0] else -1.0) if k in ref else -10.0  # 6 in reference
        cr = score(runs(blocked_pnl=pnl))["criteria"]
        self.assertEqual(cr["c2a"]["blockedNetBase"]["reference"], 0.0)
        self.assertFalse(cr["c2a"]["pass"])
        self.assertNotEqual(cr["classification"], "GO")

    def test_three_of_four_cells_is_enough_two_is_not(self):
        three = score(runs(blocked_pnl=lambda k, c: 1.0 if c == "0.6-1.0" else -10.0))["criteria"]
        self.assertTrue(three["c2b"]["pass"])
        two = score(runs(blocked_pnl=lambda k, c: 1.0 if c in ("0.6-1.0", "1.0-0.6") else -10.0))["criteria"]
        self.assertFalse(two["c2b"]["pass"])
        self.assertEqual(two["c2b"]["negativeCells"], 2)

    def test_leave_one_out_drops_the_largest_loss(self):
        big = ("2026-11-23", "11:05:00", "CALL")  # a reference Group A trade
        ref = {k for k in m.GROUP_A + m.GROUP_B if k[0] >= "2026-09-01"}
        pnl = lambda k, c: -100.0 if k == big else (5.0 if k in ref else -10.0)
        cr = score(runs(blocked_pnl=pnl))["criteria"]
        self.assertTrue(cr["c2a"]["pass"])           # reference: -100 + 5 * 5 < 0
        self.assertEqual(tuple(cr["c2c"]["dropped"]), big)
        self.assertFalse(cr["c2c"]["pass"])          # without it reference is +25
        self.assertEqual(cr["classification"], "NO ADVANTAGE")

    def test_path_risk_equal_is_not_worse_lower_is_worse(self):
        same = lambda k: {"breached": True, "stop": True, "mae": 1.0}
        cr = score(runs(retained_kw=same))["criteria"]
        self.assertTrue(cr["c3"]["pass"])
        lower = score(runs(blocked_kw=lambda k: {"breached": False, "stop": False, "mae": 0.2},
                           retained_kw=same))["criteria"]
        self.assertFalse(lower["c3"]["pass"])
        self.assertEqual(lower["classification"], "NO ADVANTAGE")
        self.assertIsNotNone(lower["c3"]["fisherTouch"])
        self.assertAlmostEqual(cr["c3"]["blocked"]["maeMedian"], 0.5)  # 1.0 * 20 / 40 emDay

    def test_a_result_carried_by_one_range_type_is_not_go(self):
        full = {k for keys, types in ((m.GROUP_A, TYPES_A), (m.GROUP_B, TYPES_B)) for k, t in zip(keys, types)
                if t == "FULL"}
        cr = score(runs(blocked_pnl=lambda k, c: 0.5 if k in full else -10.0))["criteria"]
        self.assertTrue(cr["c2a"]["pass"] and cr["c2b"]["pass"])
        self.assertTrue(cr["rangeType"]["carriedByOneType"])
        self.assertEqual(cr["classification"], "NO ADVANTAGE")

    def test_no_go_when_the_guard_removes_profitable_trades(self):
        cr = score(runs(blocked_pnl=lambda k, c: 10.0 if c != "1.0-0.6" else -1.0))["criteria"]
        self.assertEqual(cr["classification"], "NO-GO")


class GateTests(unittest.TestCase):
    def test_v21_must_equal_v3_without_the_24(self):
        r = runs()
        r[("v21", "0.6-0.6")]["details"]["trades"][0]["netPnl"] += 1
        with self.assertRaises(m.ScoreError):
            score(r)
        r = runs()
        r[("v3", "1.0-0.6")]["details"]["trades"] = [t for t in r[("v3", "1.0-0.6")]["details"]["trades"]
                                                     if t["date"] != m.GROUP_B[0][0]]
        with self.assertRaises(m.ScoreError):
            score(r)

    def test_identity_gate_required_and_bound_to_the_files(self):
        with self.assertRaises(m.ScoreError):
            m.check_identity({"pass": False, "runs": {}}, {})
        with self.assertRaises(m.ScoreError):
            m.check_identity({"pass": True, "runs": {"v3:1-1": {"sha256": "a"}}}, {"v3:1-1": "b"})
        m.check_identity({"pass": True, "runs": {"v3:1-1": {"sha256": "a"}}}, {"v3:1-1": "a"})

    def test_main_end_to_end_and_create_only(self):
        with tempfile.TemporaryDirectory() as d:
            cov = Path(d, "coverage.json")
            cov.write_text(json.dumps(coverage()), encoding="utf-8")
            args, shas = ["--coverage", str(cov)], {}
            for (label, cell), r in runs().items():
                p = Path(d, f"{label}-{cell}.json")
                p.write_text(json.dumps(r), encoding="utf-8")
                shas[f"{label}:{cell}"] = {"sha256": hashlib.sha256(p.read_bytes()).hexdigest()}
                args += ["--run", f"{label}:{cell}={p}"]
            ident = Path(d, "identity.json")
            ident.write_text(json.dumps({"pass": True, "runs": shas}), encoding="utf-8")
            out = str(Path(d, "score"))
            old = m.COVERAGE_SHA
            m.COVERAGE_SHA = hashlib.sha256(cov.read_bytes()).hexdigest()
            try:
                m.main(args + ["--identity", str(ident), "--out", out])
                rep = json.loads(Path(out + ".json").read_text(encoding="utf-8"))
                self.assertEqual(rep["criteria"]["classification"], "GO")
                self.assertIn("Classification: GO", Path(out + ".md").read_text(encoding="utf-8"))
                with self.assertRaises(SystemExit):
                    m.main(args + ["--identity", str(ident), "--out", out])
                ident.write_text(json.dumps({"pass": False, "runs": shas}), encoding="utf-8")
                with self.assertRaises(SystemExit):
                    m.main(args + ["--identity", str(ident), "--out", str(Path(d, "other"))])
                self.assertFalse(Path(d, "other.json").exists())
            finally:
                m.COVERAGE_SHA = old


if __name__ == "__main__":
    unittest.main()
