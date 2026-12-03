import contextlib
import io
import json
import math
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import importlib.util
import numpy as np

SCRIPTS = Path(__file__).parent
_spec = importlib.util.spec_from_file_location("m006_power_mde", SCRIPTS / "m006-power-mde.py")
m = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(m)

CELLS = m.CELLS
D1, D2, D3 = "2026-04-06", "2026-04-07", "2026-04-08"


def trade(date, t="10:00:00", side="PUT", short=5000.0, long=4990.0, pnl=10.0, dist=1.0):
    out = {"date": date, "entryTime": t, "side": side, "shortStrike": short, "longStrike": long, "netPnl": pnl}
    if dist is not None:
        out["distanceAt60mEm"] = dist
    return out


def run(rid, dates, trades, cell=CELLS[0], trace=True, missing=(), errors=()):
    details = {"trades": trades, "days": [{"date": d} for d in dates],
               "dataErrors": [{"date": d, "error": "x"} for d in errors]}
    if trace:
        details["trace"] = [{"date": d, "time": "10:00:00"} for d in dates]
    assumptions = {} if tuple(cell) == CELLS[0] else {
        "priceScenario": {"entryMultiplier": cell[0], "markMultiplier": cell[1]}}
    return {"runId": rid, "status": "COMPLETED", "startDate": (list(errors) + list(dates))[0],
            "endDate": dates[-1], "dataDates": list(errors) + list(dates), "details": details,
            "manifest": {"missingDates": list(missing), "closedDates": [], "assumptions": assumptions}}


def cells_of(dates, trades, scale=(1.0, 0.6, 0.5, 1.2)):
    out = {}
    for k, c in enumerate(CELLS):
        tr = [dict(t, netPnl=None if t["netPnl"] is None else t["netPnl"] * scale[k]) for t in trades]
        out[c] = run(f"r{k}", dates, tr, cell=c, trace=(k == 0))
    return out


def days_from(rows, codes=None):
    """rows: list of (date, pnl or None [no trade], near, ident_key)."""
    codes = codes or m.Codes()
    n = len(rows)
    d = m.Days(dates=[r[0] for r in rows], pnl=np.zeros((n, 4)), trade=np.zeros(n, bool),
               ident=np.zeros(n, np.int64), near=np.zeros(n, np.int8), entry=[None] * n, side=[None] * n)
    for i, (date, pnl, near, key) in enumerate(rows):
        if pnl is not None:
            d.pnl[i] = pnl
            d.trade[i] = True
            d.ident[i] = codes.code({"date": date, "entryTime": key, "side": "PUT", "shortStrike": 1.0,
                                     "longStrike": 0.0})
            d.near[i] = near
            d.entry[i] = key
            d.side[i] = "PUT"
    return d


class InputTest(unittest.TestCase):

    def write(self, d, runs):
        for r in runs:
            Path(d, f"{r['runId']}.json").write_text(json.dumps(r), encoding="utf-8")

    def test_load_and_fingerprint(self):
        with tempfile.TemporaryDirectory() as d:
            cs = cells_of([D1, D2], [trade(D1)])
            runs = []
            for k, c in enumerate(CELLS):
                r = dict(cs[c], runId=f"x{k}")
                runs.append(r)
            self.write(d, runs)
            got, shas = m.load_runs(Path(d), {("E015", "v3"): ["x2", "x0", "x3", "x1"]}, None)
            self.assertEqual(set(got), {("E015", "v3", c) for c in CELLS})
            self.assertEqual(got[("E015", "v3", (0.6, 1.0))]["runId"], "x2")
            self.assertTrue(all(len(v) == 64 for v in shas.values()))

    def test_duplicate_cell_stops(self):
        with tempfile.TemporaryDirectory() as d:
            a = run("a", [D1], [], cell=(0.6, 0.6))
            b = run("b", [D1], [], cell=(0.6, 0.6))
            self.write(d, [a, b])
            with self.assertRaises(ValueError):
                m.load_runs(Path(d), {("E015", "v3"): ["a", "b"]}, None)

    def test_seal_refuses_late_date(self):
        r = run("a", [D1], [trade("2026-11-25")])
        self.assertTrue(any("2026-11-25" in p for p in m.seal_problems(r)))
        r = run("a", [D1, "2026-12-01"], [])
        self.assertTrue(any("2026-12-01" in p for p in m.seal_problems(r)))
        r = run("a", [D1], [], errors=["2026-11-30"])
        self.assertTrue(any("2026-11-30" in p for p in m.seal_problems(r)))
        r = run("a", [D1], [])
        r["details"]["trace"].append({"date": "2026-11-26", "time": "10:00:00"})
        self.assertTrue(any("2026-11-26" in p for p in m.seal_problems(r)))
        self.assertEqual(m.seal_problems(run("a", [D1, "2026-11-24"], [trade(D1)])), [])

    def test_missing_dates_not_days(self):
        cs = cells_of([D1, D3], [trade(D1)])
        for c in CELLS:
            cs[c]["manifest"]["missingDates"] = [D2]
            cs[c]["dataDates"] = ["2026-04-01"] + cs[c]["dataDates"]
            cs[c]["details"]["dataErrors"] = [{"date": "2026-04-01"}]
        d = m.day_records(cs, m.Codes())
        self.assertEqual(d.dates, [D1, D3])

    def test_day_record_fields(self):
        cs = cells_of([D1, D2], [trade(D1, pnl=10.0, dist=0.4)])
        d = m.day_records(cs, m.Codes())
        self.assertEqual(int(d.near[0]), 1)
        self.assertEqual(list(d.pnl[0]), [10.0, 6.0, 5.0, 12.0])
        self.assertNotEqual(int(d.ident[0]), 0)
        self.assertEqual(list(d.pnl[1]), [0.0] * 4)
        self.assertEqual(int(d.ident[1]), 0)
        self.assertFalse(d.trade[1])
        cs = cells_of([D1], [trade(D1, dist=None)])
        self.assertEqual(int(m.day_records(cs, m.Codes()).near[0]), -1)
        cs = cells_of([D1], [trade(D1, dist=0.6)])
        self.assertEqual(int(m.day_records(cs, m.Codes()).near[0]), 0)

    def test_cell_identity_mismatch_raises(self):
        cs = cells_of([D1], [trade(D1)])
        cs[CELLS[2]]["details"]["trades"][0]["entryTime"] = "10:05:00"
        with self.assertRaises(ValueError):
            m.day_records(cs, m.Codes())

    def test_cell_days_must_equal_trace_dates(self):
        cs = cells_of([D1, D2], [trade(D1)])
        cs[CELLS[1]]["details"]["days"] = [{"date": D1}]
        with self.assertRaises(ValueError):
            m.day_records(cs, m.Codes())

    def test_exchange_calendar(self):
        self.assertEqual(m.exchange_days("2026-04-01", "2026-11-24", m.HOLIDAYS), m.EXCHANGE_DAYS)
        self.assertEqual(m.EXCHANGE_DAYS, 165)
        self.assertEqual(m.USABLE_DAYS, 146)


class ReconcileLibraryTest(unittest.TestCase):

    def test_reconcile_detects_pnl_mismatch(self):
        codes = m.Codes()
        d015 = days_from([(D1, 10.0, 0, "10:00:00"), (D2, None, 0, None)], codes)
        same = days_from([(D1, 10.0, 0, "10:00:00"), (D2, None, 0, None)], codes)
        other = days_from([(D1, 11.0, 0, "10:00:00"), (D2, None, 0, None)], codes)
        self.assertEqual(m.reconcile({("E015", "v3"): same}, d015), [])
        self.assertTrue(m.reconcile({("E015", "v3"): other}, d015))

    def test_reconcile_unresolved_stops(self):
        runs = {("E016", "cand", CELLS[3]): run("rid", [D1], [trade(D1, pnl=None)], cell=CELLS[3])}
        probs = m.unresolved_problems(runs)
        self.assertEqual(len(probs), 1)
        self.assertIn("rid", probs[0])
        self.assertIn(D1, probs[0])
        self.assertIn("(1.0, 0.6)", probs[0])

    def _lib(self):
        codes = m.Codes()
        v = days_from([(D1, 10.0, 0, "11:00:00"), (D2, None, 0, None), (D3, 5.0, 0, "11:00:00")], codes)
        c = days_from([(D1, 10.0, 0, "11:00:00"), (D2, -20.0, 0, "10:00:00"), (D3, 8.0, 0, "10:30:00")], codes)
        c.side[2] = "CALL"
        return m.build_library({("E015", "v3"): v, ("E015", "cand"): c})

    def test_library_pairs_and_class(self):
        lib = self._lib()
        self.assertEqual(list(lib.v3.dates), [D2, D3])
        self.assertEqual(lib.cls, ["added", "earlier, side switch"])
        self.assertEqual(list(lib.diff), [-20.0, 3.0])
        self.assertEqual(list(lib.added), [True, False])

    def test_library_problems_count_and_sum(self):
        lib = self._lib()
        self.assertEqual(m.library_problems(lib, {("E015", "development"): (2, -17.0)}), [])
        self.assertTrue(m.library_problems(lib, {("E015", "development"): (3, -17.0)}))
        self.assertTrue(m.library_problems(lib, {("E015", "development"): (2, -17.1)}))
        self.assertEqual(m.library_problems(lib, {("E015", "development"): (2, -17.01)}), [])
        self.assertTrue(m.library_problems(lib, {("E015", "development"): (2, -17.02)}))

    def test_repeated_date_weights(self):
        codes = m.Codes()
        v = days_from([(D1, None, 0, None)], codes)
        c = days_from([(D1, 5.0, 0, "10:00:00")], codes)
        lib = m.build_library({("E015", "v3"): v, ("E015", "cand"): c, ("E016", "v3"): v, ("E016", "cand"): c})
        s = m.library_summary(lib)
        self.assertEqual(s["distinctDates"], 1)
        self.assertEqual(s["repeatedDates"], {D1: 2.0})


def batch(rows_v, rows_c):
    return m.batch_from_days(days_from(rows_v, CODES)), m.batch_from_days(days_from(rows_c, CODES))


CODES = m.Codes()


def same_days(k, pnl=10.0, near=0):
    return [(f"2026-05-{i + 1:02d}", pnl, near, "10:00:00") for i in range(k)]


class ScorerTest(unittest.TestCase):

    def test_pf_inf_when_no_losses(self):
        v, c = batch([(D1, 5.0, 0, "10:00:00")], [(D1, 7.0, 0, "10:05:00")])
        s = m.score_batch(v, c, "reference")
        self.assertTrue(s["crit_pf"][0])

    def test_drawdown_in_day_order(self):
        self.assertEqual(float(m.max_drawdown(np.array([[10.0, -30.0, 5.0]]))[0]), 30.0)

    def test_drawdown_first_day_loss(self):
        self.assertEqual(float(m.max_drawdown(np.array([[-20.0, 5.0]]))[0]), 20.0)

    def _freq(self, nv, nc, rules):
        rv = same_days(nv) + [(f"2026-06-{i + 1:02d}", None, 0, None) for i in range(20)]
        rc = [(d, p, n, "10:00:00" if p is not None else None) for d, p, n, _ in same_days(nc)] + \
             [(f"2026-06-{i + 1:02d}", None, 0, None) for i in range(20)]
        rc = rc[:len(rv)] if len(rc) >= len(rv) else rc + [(f"2026-07-{i + 1:02d}", None, 0, None)
                                                           for i in range(len(rv) - len(rc))]
        v, c = batch(rv, rc)
        return bool(m.score_batch(v, c, rules)["crit_freq"][0])

    def test_freq_band_bounds(self):
        self.assertTrue(self._freq(10, 8, "reference"))
        self.assertTrue(self._freq(10, 12, "reference"))
        self.assertFalse(self._freq(10, 7, "reference"))
        self.assertFalse(self._freq(10, 13, "reference"))
        self.assertTrue(self._freq(10, 13, "E015"))

    def test_near_counts_only_traded_observed_days(self):
        rows_v = [(D1, 5.0, 1, "10:00:00"), (D2, 5.0, 0, "10:00:00"), (D3, None, 0, None)]
        rows_c = [(D1, 5.0, 1, "10:00:00"), (D2, 5.0, 0, "10:00:00"), (D3, None, 0, None)]
        v, c = batch(rows_v, rows_c)
        s = m.score_batch(v, c, "reference")
        self.assertEqual((int(s["near_k_v3"][0]), int(s["near_n_v3"][0])), (1, 2))
        self.assertTrue(s["crit_near"][0])

    def test_near_missing_on_changed_day_fails(self):
        v, c = batch([(D1, 5.0, 0, "10:00:00"), (D2, 5.0, 0, "10:00:00")],
                     [(D1, 5.0, -1, "10:05:00"), (D2, 5.0, 0, "10:00:00")])
        self.assertFalse(m.score_batch(v, c, "reference")["crit_near"][0])

    def _verdict(self, rows_v, rows_c, rules="reference", drop=frozenset()):
        v, c = batch(rows_v, rows_c)
        return int(m.score_batch(v, c, rules, drop)["verdict"][0])

    def test_verdict_order_and_minimums(self):
        base = same_days(25)
        four = [(d, p + 1, n, "10:05:00") for d, p, n, _ in base[:4]] + base[4:]
        self.assertEqual(self._verdict(base, four), m.INSUFFICIENT)
        five_worse = [(d, p - 1, n, "10:05:00") for d, p, n, _ in base[:5]] + base[5:]
        self.assertEqual(self._verdict(base, five_worse), m.REJECT_ROW2)
        small = same_days(19) + [(f"2026-06-{i + 1:02d}", None, 0, None) for i in range(6)]
        small_c = [(d, p + 1, n, "10:05:00") for d, p, n, _ in small[:5]] + small[5:]
        self.assertEqual(self._verdict(small, small_c), m.INSUFFICIENT)
        self.assertNotEqual(self._verdict(small, small_c, "development"), m.INSUFFICIENT)
        mixed = [(d, p - 30, n, "10:05:00") for d, p, n, _ in base[:2]] + \
                [(d, p + 1, n, "10:05:00") for d, p, n, _ in base[2:5]] + base[5:]
        self.assertEqual(self._verdict(base, mixed), m.REJECT_ROW3)

    def test_drop_net_removes_row3(self):
        base = same_days(25)
        mixed = [(d, p - 30, n, "10:05:00") for d, p, n, _ in base[:2]] + \
                [(d, p + 1, n, "10:05:00") for d, p, n, _ in base[2:5]] + base[5:]
        self.assertNotEqual(self._verdict(base, mixed, drop=frozenset({"net"})), m.REJECT_ROW3)

    def test_drop_days_removes_row2(self):
        base = same_days(25)
        worse = [(d, p - 1, n, "10:05:00") for d, p, n, _ in base[:5]] + base[5:]
        self.assertNotEqual(self._verdict(base, worse, drop=frozenset({"days"})), m.REJECT_ROW2)

    def test_insufficient_kept_when_dropping(self):
        base = same_days(25)
        four = [(d, p + 1, n, "10:05:00") for d, p, n, _ in base[:4]] + base[4:]
        self.assertEqual(self._verdict(base, four, drop=frozenset(m.CRITERIA)), m.INSUFFICIENT)

    def test_all_pass_validated(self):
        base = same_days(25)
        better = [(d, p + 1, n, "10:05:00") for d, p, n, _ in base[:5]] + base[5:]
        self.assertEqual(self._verdict(base, better), m.PASS)


class CalibrationTest(unittest.TestCase):

    def lib(self):
        codes = m.Codes()
        v = days_from([(f"2026-05-{i + 1:02d}", p, 0, "11:00:00" if p is not None else None)
                       for i, p in enumerate([10.0, None, -5.0, None, 20.0])], codes)
        c = days_from([(f"2026-05-{i + 1:02d}", p, 0, "10:00:00")
                       for i, p in enumerate([-30.0, 15.0, 5.0, -10.0, 25.0])], codes)
        return m.build_library({("E017", "v3"): v, ("E017", "cand"): c})

    def test_shift_hits_target(self):
        lib = self.lib()
        cal = m.calibrate(lib, "A", 4.0)
        self.assertAlmostEqual(float(cal.probs @ (lib.diff + cal.shift * lib.cand.trade)), 4.0, places=9)

    def test_tilt_hits_target_and_keeps_pairs(self):
        lib = self.lib()
        before = lib.diff.copy()
        cal = m.calibrate(lib, "B", 7.5)
        self.assertAlmostEqual(float(cal.probs @ lib.diff), 7.5, places=9)
        self.assertTrue(np.array_equal(before, lib.diff))

    def test_tilt_unreachable_outside_range(self):
        lib = self.lib()
        self.assertIsNone(m.calibrate(lib, "B", float(lib.diff.max()) + 1))
        self.assertIsNone(m.calibrate(lib, "B", float(lib.diff.max())))
        self.assertIsNotNone(m.calibrate(lib, "B", float(lib.diff.max()) - 1e-3))

    def test_c_negative_uses_b_label(self):
        cal = m.calibrate(self.lib(), "C", -3.0)
        self.assertEqual((cal.mech, cal.label, cal.q), ("C", "B", 0.0))

    def test_c_q_linear_and_capped(self):
        lib = self.lib()
        c1, c2 = m.calibrate(lib, "C", 1.0), m.calibrate(lib, "C", 2.0)
        self.assertAlmostEqual(c2.q, 2 * c1.q, places=12)
        self.assertIsNone(m.calibrate(lib, "C", 1e6))

    def test_d_only_added_pairs(self):
        lib = self.lib()
        cal = m.calibrate(lib, "D", 0.0)
        self.assertTrue(np.all(cal.probs[~lib.added] == 0))
        self.assertAlmostEqual(float(cal.probs @ lib.diff), 0.0, places=9)

    def test_d_null_unreachable_but_positive_reachable(self):
        codes = m.Codes()
        v = days_from([(f"2026-05-{i + 1:02d}", None, 0, None) for i in range(3)], codes)
        c = days_from([(f"2026-05-{i + 1:02d}", p, 0, "10:00:00") for i, p in enumerate([5.0, 10.0, 20.0])], codes)
        lib = m.build_library({("E017", "v3"): v, ("E017", "cand"): c})
        self.assertIsNone(m.calibrate(lib, "D", 0.0))
        self.assertIsNotNone(m.calibrate(lib, "D", 12.0))

    def test_wide_target_is_bracketed(self):
        codes = m.Codes()
        v = days_from([(f"2026-05-{i + 1:02d}", 0.0, 0, "11:00:00") for i in range(3)], codes)
        c = days_from([(f"2026-05-{i + 1:02d}", p, 0, "10:00:00")
                       for i, p in enumerate([-1000.0, 0.001, 0.002])], codes)
        lib = m.build_library({("E017", "v3"): v, ("E017", "cand"): c})
        cal = m.calibrate(lib, "B", 0.0019)
        self.assertAlmostEqual(float(cal.probs @ lib.diff), 0.0019, places=9)

    def test_switch_unreachable_if_one_period_fails(self):
        codes = m.Codes()
        dates = ["2026-05-01", "2026-05-04", "2026-09-01", "2026-09-02"]
        v = days_from([(d, 0.0, 0, "11:00:00") for d in dates], codes)
        c = days_from([(d, p, 0, "10:00:00") for d, p in zip(dates, [-10.0, 10.0, 1.0, 2.0])], codes)
        lib = m.build_library({("E017", "v3"): v, ("E017", "cand"): c})
        self.assertIsNone(m.calibrate_switch(lib, "B", 5.0))
        self.assertIsNotNone(m.calibrate_switch(lib, "B", 1.5))


def pool_days(n=30, start=1):
    rows = []
    d0 = np.datetime64("2026-05-01")
    k = 0
    i = 0
    while k < n:
        d = d0 + np.timedelta64(i, "D")
        i += 1
        if d.astype("datetime64[D]").item().weekday() >= 5:
            continue
        rows.append((str(d), float((k % 7) - 3) if k % 3 else None, 0, "10:00:00" if k % 3 else None))
        k += 1
    return days_from(rows, m.Codes())


class SimulatorTest(unittest.TestCase):

    def setUp(self):
        self.pool = m.Pool(pool_days(30))
        self.lib = CalibrationTest().lib()

    def test_weekly_keeps_week_order(self):
        rng = np.random.default_rng(1)
        idx = m.base_index(rng, self.pool, 40, 5, "weekly")
        weeks = {tuple(w) for w in self.pool.weeks}
        for row in idx:
            k = 0
            while k < len(row):
                w = next(w for w in self.pool.weeks if w[0] == row[k])
                seg = tuple(row[k:k + len(w)])
                self.assertTrue(seg == tuple(w[:len(seg)]))
                self.assertIn(tuple(w), weeks)
                k += len(w)

    def test_daily_and_weekly_shapes(self):
        cal = m.calibrate(self.lib, "B", 0.0)
        for scheme in m.SCHEMES:
            v, c, drawn = m.simulate(self.pool, self.lib, cal, 17, 0.3, 6, scheme, np.random.default_rng(2))
            self.assertEqual(v.pnl.shape, (6, 17, 4))
            self.assertEqual(c.ident.shape, (6, 17))
            self.assertEqual(drawn.shape, (6, 17))

    def test_drawn_rate(self):
        cal = m.calibrate(self.lib, "B", 0.0)
        _, _, drawn = m.simulate(self.pool, self.lib, cal, 200, 0.25, 50, "daily", np.random.default_rng(3))
        se = math.sqrt(0.25 * 0.75 / drawn.size)
        self.assertLess(abs(drawn.mean() - 0.25), 4 * se)

    def test_c_drop_added_not_changed(self):
        codes = m.Codes()
        v = days_from([("2026-05-01", None, 0, None), ("2026-05-04", 0.0, 0, "11:00:00")], codes)
        c = days_from([("2026-05-01", -50.0, 0, "10:00:00"), ("2026-05-04", 60.0, 0, "10:00:00")], codes)
        lib = m.build_library({("E017", "v3"): v, ("E017", "cand"): c})
        cal = m.Calib("C", "C", np.array([1.0, 0.0]), 0.0, 1.0, 50.0)
        vb, cb, drawn = m.simulate(self.pool, lib, cal, 30, 1.0, 4, "daily", np.random.default_rng(4))
        s = m.score_batch(vb, cb, "reference")
        self.assertTrue(np.all(s["changed"] == 0))
        self.assertTrue(np.all(s["diff"] == 0))

    def test_switch_uses_one_period_per_replicate(self):
        codes = m.Codes()
        dates = ["2026-05-01", "2026-05-04", "2026-09-01", "2026-09-02"]
        v = days_from([(d, 0.0, 0, "11:00:00") for d in dates], codes)
        c = days_from([(d, p, 0, "10:00:00") for d, p in zip(dates, [-10.0, 10.0, 1.0, 2.0])], codes)
        lib = m.build_library({("E017", "v3"): v, ("E017", "cand"): c})
        cal = m.calibrate_switch(lib, "B", 1.5)
        pools = {"development": m.Pool(pool_days(10)), "reference": m.Pool(pool_days(10))}
        vb, cb, drawn = m.simulate(pools, lib, cal, 20, 1.0, 40, "daily", np.random.default_rng(5))
        pairdiff = cb.pnl[:, :, 0] - vb.pnl[:, :, 0]
        dev = np.isin(pairdiff, [-10.0, 10.0]).all(1)
        ref = np.isin(pairdiff, [1.0, 2.0]).all(1)
        self.assertTrue(np.all(dev | ref))
        self.assertTrue(dev.any() and ref.any())

    def test_schemes_share_draws_equal_diff(self):
        cal = m.calibrate(self.lib, "C", 2.0)
        sums = {}
        for scheme in m.SCHEMES:
            rng = np.random.default_rng(9)
            draws = m.make_draws(np.random.default_rng(7), 10, 50, 0.3, cal.probs)
            v, c, _ = m.simulate(self.pool, self.lib, cal, 50, 0.3, 10, scheme, rng, draws=draws)
            sums[scheme] = m.score_batch(v, c, "reference")["diff"]
        self.assertTrue(np.allclose(sums["daily"], sums["weekly"], atol=1e-9))

    def test_self_test_all_pass_on_synthetic(self):
        checks = m.self_test(m.Pool(pool_days(60)), CalibrationTest().lib(), reps=200)
        bad = [c for c in checks if not c[1]]
        self.assertEqual(bad, [])


class GridTest(unittest.TestCase):

    def lib3(self):
        codes = m.Codes()
        v = days_from([(f"2026-05-{i + 1:02d}", 0.0, 0, "11:00:00") for i in range(3)], codes)
        c = days_from([(f"2026-05-{i + 1:02d}", p, 0, "10:00:00") for i, p in enumerate([-2.0, 1.0, 3.0])], codes)
        return m.build_library({("E017", "v3"): v, ("E017", "cand"): c})

    def test_size_with_ties(self):
        pool = m.Pool(pool_days(60))
        lib = self.lib3()
        nulls = {}
        pt = m.grid_point(pool, lib, "B", 0.0, 50, 0.10, "daily", "S-all", 400, nulls, {})
        self.assertLessEqual(pt["size"], m.size_limit(400))
        self.assertAlmostEqual(m.size_limit(400), 0.05 + 3 * math.sqrt(2 * 0.05 * 0.95 / 400))
        pt0 = m.grid_point(pool, lib, "B", 0.0, 50, 0.0, "daily", "S-all", 200, nulls, {})
        self.assertEqual(pt0["size"], 0.0)
        self.assertEqual(pt0["power"], 0.0)

    def test_unreachable_not_interpolated(self):
        pts = [{"delta": d, "reachable": d <= 3, "power": None if d > 3 else min(1.0, 0.2 * d)}
               for d in m.DELTAS]
        out = m.stat_mde(pts)
        self.assertEqual(out["state"], "below")
        pts = [{"delta": d, "reachable": d not in (2,), "power": 0.0 if d < 3 else 0.9} for d in m.DELTAS]
        for p in pts:
            if not p["reachable"]:
                p["power"] = None
        out = m.stat_mde(pts)
        self.assertEqual(out, {"state": "reached", "at": 3, "interpolated": False})

    def test_first_reaching_states(self):
        self.assertEqual(m.first_reaching([(1, True, 0.5), (2, True, 0.85), (3, True, 0.7)])["at"], 2)
        out = m.first_reaching([(1, True, 0.5), (2, True, 0.6)])
        self.assertEqual((out["state"], out["max"]), ("below", 0.6))
        self.assertEqual(m.first_reaching([(1, False, None), (2, False, None)])["state"], "unreachable")
        self.assertEqual(m.first_reaching([(1, True, None)])["state"], "not estimable")

    def test_stat_mde_interpolation_flag(self):
        pts = [{"delta": d, "reachable": True, "power": {0: 0.05, 1: 0.3, 2: 0.6, 3: 0.9}.get(d, 0.05 if d < 0 else 1.0)}
               for d in m.DELTAS]
        out = m.stat_mde(pts)
        self.assertEqual(out["state"], "reached")
        self.assertTrue(out["interpolated"])
        self.assertAlmostEqual(out["at"], 2 + (0.8 - 0.6) / 0.3)

    def test_normal_mde_formula(self):
        lib = self.lib3()
        cal = m.calibrate(lib, "B", 0.0)
        e2 = float(cal.probs @ lib.diff ** 2)
        self.assertAlmostEqual(m.normal_mde(lib, cal, 100, 0.25), m.Z * math.sqrt(0.25 * e2) / 10)

    def test_loo_only_on_subgrid(self):
        pool = m.Pool(pool_days(60))
        lib = self.lib3()
        on = m.grid_point(pool, lib, "B", 0.5, 50, 0.25, "daily", "S-all", 50, {}, {})
        off = m.grid_point(pool, lib, "B", 0.5, 100, 0.25, "daily", "S-all", 50, {}, {})
        self.assertTrue(on["reachable"])
        self.assertEqual(set(on["loo"]), set(m.CRITERIA))
        self.assertIsNone(off["loo"])

    def test_null_not_estimable_but_gate_scored(self):
        codes = m.Codes()
        v = days_from([(f"2026-05-{i + 1:02d}", None, 0, None) for i in range(3)], codes)
        c = days_from([(f"2026-05-{i + 1:02d}", p, 0, "10:00:00") for i, p in enumerate([5.0, 10.0, 20.0])], codes)
        lib = m.build_library({("E017", "v3"): v, ("E017", "cand"): c})
        pt = m.grid_point(m.Pool(pool_days(60)), lib, "D", 3.0, 50, 0.25, "daily", "S-all", 50, {}, {})
        self.assertTrue(pt["reachable"])
        self.assertEqual(pt["power"], "not estimable")
        self.assertIn("PASS", pt["shares"])


class MainTest(unittest.TestCase):

    def test_main_stops_at_failed_stage(self):
        with tempfile.TemporaryDirectory() as d:
            r = run("x", [D1, "2026-11-27"], [])
            Path(d, "x.json").write_text(json.dumps(r), encoding="utf-8")
            out_md, out_js = Path(d, "o.md"), Path(d, "o.json")
            with mock.patch.object(m, "RUNS", {("E015", "v3"): ["x"]}), mock.patch.object(m, "D015", "x"), \
                    contextlib.redirect_stdout(io.StringIO()):
                code = m.main(["--results-dir", d, "--out-md", str(out_md), "--out-json", str(out_js),
                               "--self-test-only"])
            self.assertEqual(code, 1)
            text = out_md.read_text(encoding="utf-8")
            self.assertIn("Stage 1", text)
            self.assertIn("2026-11-27", text)
            self.assertNotIn("Main grid", text)

    def test_main_refuses_untracked_or_dirty(self):
        with tempfile.TemporaryDirectory() as d, \
                mock.patch.object(m, "trace_problems", return_value=["scripts/m006-power-mde.py not tracked"]), \
                contextlib.redirect_stdout(io.StringIO()):
            code = m.main(["--results-dir", d, "--out-md", str(Path(d, "o.md")), "--out-json",
                           str(Path(d, "o.json"))])
        self.assertEqual(code, 2)

    def test_local_modules_found(self):
        mods = m.local_modules()
        names = {p.name for p in mods}
        self.assertTrue({"m006-power-mde.py", "e015-cross-divergence.py", "e017-validation.py",
                         "compare-entry-candidate.py"} <= names)


class ReviewFixTest(unittest.TestCase):
    """Fixes from the independent review (I1 and the re-graded M1, M3, M5, M6, M7, M9, M10)."""

    def test_seal_walks_every_string(self):
        r = run("a", [D1], [])
        r["warnings"] = ["file for 2026-11-30 skipped"]
        r["details"]["vixRejections"] = [{"date": "2026-11-27"}]
        r["startedAt"] = "2026-12-03T06:57:11Z"
        probs = " ".join(m.seal_problems(r))
        self.assertIn("2026-11-30", probs)
        self.assertIn("2026-11-27", probs)
        self.assertNotIn("2026-12-03", probs)

    def test_first_reaching_lists_unreachable(self):
        out = m.first_reaching([(1, False, None), (2, True, 0.9)])
        self.assertEqual((out["state"], out["at"], out["unreachable"]), ("reached", 2, [1]))
        out = m.first_reaching([(1, True, 0.5), (2, False, None)])
        self.assertEqual((out["state"], out["unreachable"]), ("below", [2]))
        self.assertIn("unreachable", m._state(out))

    def test_c_negative_rows_are_b_rows(self):
        pool = m.Pool(pool_days(60))
        lib = GridTest().lib3()
        nulls, calibs = {}, {}
        b = m.grid_point(pool, lib, "B", -0.2, 50, 0.25, "daily", "S-all", 100, nulls, calibs)
        c = m.grid_point(pool, lib, "C", -0.2, 50, 0.25, "daily", "S-all", 100, nulls, calibs)
        self.assertEqual((c["mech"], c["label"]), ("C", "B"))
        self.assertEqual(c["shares"], b["shares"])
        self.assertEqual(c["power"], b["power"])

    def test_mcse_for_every_probability(self):
        pool = m.Pool(pool_days(60))
        pt = m.grid_point(pool, GridTest().lib3(), "B", 0.5, 50, 0.25, "daily", "S-all", 60, {}, {})
        for k in ("power", "shares", "fail", "sole", "loo", "changedRate", "drawnRate", "size"):
            self.assertIn(k, pt["mcse"])
        self.assertEqual(set(pt["mcse"]["fail"]), set(m.CRITERIA))

    def _env(self, d, runs):
        for r in runs:
            Path(d, f"{r['runId']}.json").write_text(json.dumps(r), encoding="utf-8")

    def test_official_refuses_existing_output_or_foreign_name(self):
        with tempfile.TemporaryDirectory() as d:
            out_md = Path(d, "result-abc1234.md")
            out_md.write_text("old", encoding="utf-8")
            args = ["--results-dir", d, "--out-md", str(out_md), "--out-json", str(Path(d, "result-abc1234.json"))]
            with mock.patch.object(m, "trace_problems", return_value=[]), \
                    mock.patch.object(m, "head_commit", return_value="abc1234"), \
                    contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(m.main(args), 2)
                self.assertEqual(out_md.read_text(encoding="utf-8"), "old")
                self.assertEqual(m.main(["--results-dir", d, "--out-md", str(Path(d, "r.md")),
                                         "--out-json", str(Path(d, "r.json"))]), 2)

    def test_official_stage_failure_writes_nothing(self):
        with tempfile.TemporaryDirectory() as d:
            self._env(d, [run("x", [D1, "2026-11-27"], [])])
            out_md = Path(d, "result-abc1234.md")
            with mock.patch.object(m, "trace_problems", return_value=[]), \
                    mock.patch.object(m, "head_commit", return_value="abc1234"), \
                    mock.patch.object(m, "RUNS", {("E015", "v3"): ["x"]}), mock.patch.object(m, "D015", "x"), \
                    contextlib.redirect_stdout(io.StringIO()) as out:
                code = m.main(["--results-dir", d, "--out-md", str(out_md),
                               "--out-json", str(Path(d, "result-abc1234.json"))])
            self.assertEqual(code, 1)
            self.assertFalse(out_md.exists())
            self.assertIn("Stage 1", out.getvalue())

    def test_stage2_key_error_is_a_failed_stage(self):
        with tempfile.TemporaryDirectory() as d:
            self._env(d, [run("x", [D1, D2], [trade(D1)])])
            out_md = Path(d, "o.md")
            with mock.patch.object(m, "RUNS", {("E015", "v3"): ["x"]}), mock.patch.object(m, "D015", "x"), \
                    contextlib.redirect_stdout(io.StringIO()):
                code = m.main(["--results-dir", d, "--out-md", str(out_md), "--out-json", str(Path(d, "o.json")),
                               "--self-test-only"])
            self.assertEqual(code, 1)
            self.assertIn("Stage 2: reconciliation and library — FAIL", out_md.read_text(encoding="utf-8"))

    def test_grid_render_path(self):
        pool = m.Pool(pool_days(60))
        lib = GridTest().lib3()
        pools = {"S-all": pool, "S-dev": pool, "S-ref": pool, "S-switch": {"development": pool, "reference": pool}}
        with mock.patch.object(m, "N_GRID", (50,)), mock.patch.object(m, "P_GRID", (0.25,)), \
                mock.patch.object(m, "DELTAS", (-3, 0, 0.5, 2)), mock.patch.object(m, "SUB_N", (50,)):
            rep = {"mode": "test", "commit": "abc", "reps": 20, "stages": [], "inputs": {},
                   "library": m.library_summary(lib)}
            rep["grid"] = m.run_grid(pools, lib, 20)
            rep["summaries"] = m.summaries(rep["grid"], lib, pools)
            rep["v3Reference"] = m.v3_reference({"all": pool}, 20)
            text = m.render(rep)
            json.dumps(rep, default=m._json_default)
        for s in ("Main grid", "per 100 days", "exchange days", "Rank", "decided by row 2", "Day quantiles",
                  "MCSE ≤ 0.112"):
            self.assertIn(s, text)


class RealDataTest(unittest.TestCase):

    @unittest.skipUnless(m.RESULTS_DIR.exists(), "results directory absent")
    def test_historical_on_real_runs(self):
        runs, _ = m.load_runs(m.RESULTS_DIR, m.RUNS, m.D015)
        days, d015 = m.all_days(runs)
        checks = m.historical(days)
        self.assertTrue(all(ok for _, ok, _ in checks), checks)


if __name__ == "__main__":
    unittest.main()
