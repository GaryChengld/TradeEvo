import contextlib
import importlib.util
import io
import json
import math
import random
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).parent


def _load(name, filename):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


m = _load("m002_feature_effectiveness", "m002-feature-effectiveness.py")
d10 = m.d10
d12 = d10.d12
VALID = {k: {"status": "VALID"} for k in ("spx", "vix", "add", "walls")}


def label(minute):
    return f"{minute // 60:02d}:{minute % 60:02d}"


def bars(price=6000.0, skip=(), override=None):
    """Valid flat bars 09:30..16:00 as (label, high, low, close); override maps label -> (h, l, c)."""
    out = []
    for x in range(570, 961, 5):
        lab = label(x)
        if lab in skip:
            continue
        h, l, c = (override or {}).get(lab, (price + 1, price - 1, price))
        out.append((lab, h, l, c))
    return out


def facts(**kw):
    f = {"spx": 6000.0, "vix": 20.0, "emDay": 75.0, "spxChange30mEm": 0.1, "changeFromOpenPct": 0.2,
         "rallyFromLowEm": 0.5, "dropFromHighEm": 0.2, "trendEfficiency30m": 0.4, "openingRangeEm": 0.3,
         "spxVsVwapPct": 0.05, "vixChange": -0.3, "vixChange15mPct": -1.0, "vixChange30mPct": -2.0,
         "add": 500.0, "addChange15m": 100.0, "addChange30mStrict": 150.0, "distCallWallPts": 50.0,
         "distPutWallPts": -30.0, "gammaRegime": "positive", "realizedVsImplied30m": 1.1, "realizedVol30m": 0.002}
    f.update(kw)
    return f


def row(date, time, quality=None, **kw):
    return {"date": date, "time": time, "decision": "NO_TRADE", "quality": quality or VALID, "facts": facts(**kw)}


# ---------------------------------------------------------------- Task 1


class WindowTest(unittest.TestCase):

    def test_window_60(self):
        start, labels, end_label, h = m.window(630, 60)
        self.assertEqual((start, labels[0], labels[-1], end_label, h), (630, 635, 690, 690, 60))
        self.assertEqual(label(labels[-1]), "11:30")

    def test_window_exit_by(self):
        start, labels, end_label, h = m.window(630, "exitBy")
        self.assertEqual((labels[0], labels[-1], end_label, h), (635, 940, 940, 310))


class BaseTest(unittest.TestCase):

    def test_base_ok(self):
        self.assertEqual(m.base_ok(row("2026-08-04", "10:30:00"), bars(), 630), (True, None))

    def test_base_rejects_spx_mismatch(self):
        ok, reason = m.base_ok(row("2026-08-04", "10:30:00", spx=6001.0), bars(), 630)
        self.assertFalse(ok)
        self.assertIn("T - 5", reason)

    def test_base_rejects_missing_bars(self):
        self.assertFalse(m.base_ok(row("2026-08-04", "10:30:00"), bars(skip=("10:25",)), 630)[0])
        self.assertFalse(m.base_ok(row("2026-08-04", "10:30:00"), bars(skip=("10:30",)), 630)[0])

    def test_base_rejects_invalid_quality(self):
        q = dict(VALID, vix={"status": "STALE"})
        self.assertFalse(m.base_ok(row("2026-08-04", "10:30:00", quality=q), bars(), 630)[0])
        q = dict(VALID, add={"status": "MISSING"}, walls={"status": "MISSING"})   # not required by the base
        self.assertTrue(m.base_ok(row("2026-08-04", "10:30:00", quality=q), bars(), 630)[0])


class FeatureTest(unittest.TestCase):

    def test_tick_latest_and_mean(self):
        points = [{"min": x, "tick": float(x - 600)} for x in range(600, 631, 5)]   # 10:00..10:30, 7 points
        f = m.features(row("2026-08-04", "10:30:00"), points, 630)
        self.assertEqual(f["tick"], 30.0)
        self.assertEqual(f["tick_mean30"], sum(range(0, 31, 5)) / 7)

    def test_tick_stale_and_too_few(self):
        f = m.features(row("2026-08-04", "10:30:00"), [{"min": 615, "tick": 5.0}], 630)
        self.assertIsNone(f["tick"])                    # 15 minutes old
        f = m.features(row("2026-08-04", "10:30:00"), [{"min": x, "tick": 1.0} for x in (610, 615, 620, 625)], 630)
        self.assertEqual(f["tick"], 1.0)
        self.assertIsNone(f["tick_mean30"])             # 4 of 7

    def test_walls_absolute_and_skew(self):
        f = m.features(row("2026-08-04", "10:30:00", distCallWallPts=50.0, distPutWallPts=-30.0), [], 630)
        self.assertAlmostEqual(f["wall_skew"], (50 - 30) / 75.0)
        self.assertAlmostEqual(f["nearest_wall"], 30 / 75.0)

    def test_signs(self):
        f = m.features(row("2026-08-04", "10:30:00"), [], 630)
        self.assertEqual(f["vix_from_open_neg"], 0.3)
        self.assertEqual(f["spx_range_pos"], 0.5 - 0.2)
        self.assertEqual(f["abs_vwap_dev"], 0.05)

    def test_availability_by_quality(self):
        q = dict(VALID, add={"status": "STALE"}, walls={"status": "MISSING"})
        f = m.features(row("2026-08-04", "10:30:00", quality=q), [], 630)
        self.assertIsNone(f["add"])
        self.assertIsNone(f["abs_add"])
        self.assertIsNone(f["wall_skew"])
        self.assertIsNone(f["nearest_wall"])


class ObservabilityTest(unittest.TestCase):

    def test_r_without_x(self):
        cs = bars(skip=("11:00",))                      # start 10:30 and end 11:30 valid, a middle bar missing
        self.assertTrue(m.observable_r(cs, 630, 60))
        self.assertFalse(m.observable_x(cs, 630, 60))
        o = m.outcomes(row("2026-08-04", "10:30:00"), cs, 630, 60)
        self.assertIsNotNone(o["R_em"])
        self.assertIsNone(o["X_em"])

    def test_start_bar_required(self):
        cs = bars(skip=("10:30",))
        self.assertFalse(m.observable_r(cs, 630, 60))
        self.assertFalse(m.observable_x(cs, 630, 60))


class ReadPointsTest(unittest.TestCase):

    def test_read_points_guard(self):
        with tempfile.TemporaryDirectory() as d:
            for day in ("2026-08-31", "2026-09-01"):
                Path(d, f"{day}.json").write_text(json.dumps({"market_data": {"other_indexes_history": [
                    {"time": "10:00", "tick": 100}, {"time": "10:05", "vix": 20}]}}), encoding="utf-8")
            self.assertEqual(m.read_points(d, "2026-08-31"), [{"min": 600, "tick": 100.0}])
            with self.assertRaises(d10.ReadGuardError):
                m.read_points(d, "2026-09-01")


# ---------------------------------------------------------------- Task 2


class OutcomeTest(unittest.TestCase):

    def test_start_bar_extremes_not_in_x(self):
        cs = bars(override={"10:30": (6100.0, 5900.0, 6000.0)})   # a huge start bar
        o = m.outcomes(row("2026-08-04", "10:30:00"), cs, 630, 60)
        em = 6000 * 20 / 100 * math.sqrt(60 / (252 * 390))
        self.assertAlmostEqual(o["X_em"], 1.0 / em)                 # only the +/-1 window bars count

    def test_bar_at_end_label_excluded(self):
        cs = bars(override={"11:35": (6100.0, 5900.0, 6000.0)})   # labelled at the window's end
        o = m.outcomes(row("2026-08-04", "10:30:00"), cs, 630, 60)
        em = 6000 * 20 / 100 * math.sqrt(60 / (252 * 390))
        self.assertAlmostEqual(o["X_em"], 1.0 / em)

    def test_r_uses_end_minus_5_close_and_both_scales(self):
        cs = bars(override={"11:30": (6011.0, 6009.0, 6010.0), "10:30": (6001.0, 5999.0, 6000.0)})
        o = m.outcomes(row("2026-08-04", "10:30:00"), cs, 630, 60)
        em = 6000 * 20 / 100 * math.sqrt(60 / (252 * 390))
        self.assertAlmostEqual(o["R_em"], 10.0 / em)
        self.assertAlmostEqual(o["R_pct"], 10.0 / 6000.0 * 100)
        self.assertAlmostEqual(o["X_pct"], 11.0 / 6000.0 * 100)     # the 11:30 high

    def test_exit_by_h(self):
        cs = bars(override={"15:40": (6020.0, 6019.0, 6020.0)})
        o = m.outcomes(row("2026-08-04", "10:30:00"), cs, 630, "exitBy")
        em = 6000 * 20 / 100 * math.sqrt(310 / (252 * 390))
        self.assertAlmostEqual(o["R_em"], 20.0 / em)

    def test_x_two_sided(self):
        cs = bars(override={"11:00": (6003.0, 5990.0, 6000.0)})
        o = m.outcomes(row("2026-08-04", "10:30:00"), cs, 630, 60)
        self.assertAlmostEqual(o["X_pct"], 10.0 / 6000.0 * 100)


# ---------------------------------------------------------------- Task 3


class StatsTest(unittest.TestCase):

    def test_ranks_ties(self):
        self.assertEqual(m.ranks([3.0, 1.0, 3.0, 2.0]), [3.5, 1.0, 3.5, 2.0])

    def test_spearman(self):
        self.assertAlmostEqual(m.spearman([1, 2, 3, 4], [10, 20, 30, 40]), 1.0)
        self.assertAlmostEqual(m.spearman([1, 2, 3, 4], [4, 3, 2, 1]), -1.0)
        self.assertIsNone(m.spearman([1, 1, 1], [1, 2, 3]))

    def test_partial_spearman(self):
        rng = random.Random(1)
        z = [rng.random() for _ in range(300)]
        x = [rng.random() for _ in range(300)]
        y = [a + b for a, b in zip(x, z)]
        self.assertGreater(m.partial_spearman(x, y, z), 0.8)
        self.assertIsNone(m.partial_spearman(z, y, z))          # x = z: zero residuals

    def test_bootstrap_discards(self):
        cells = {("c1",): {"d1": (1.0, 1.0), "d2": (2.0, 2.0), "d3": (3.0, 3.0)}}
        res = m.bootstrap_rho(cells, 50, random.Random(2))
        self.assertGreater(res["discarded"], 0)                  # e.g. all draws of one day: constant ranks
        self.assertEqual(res["discarded"] + len(res["values"]), 50)

    def test_bootstrap_same_day_counts(self):
        cells = {"a": {"d1": (1.0, 1.0), "d2": (2.0, 3.0)}, "b": {"d1": (5.0, 1.0), "d2": (1.0, 2.0)}}
        draws = m.draw_days(sorted({"d1", "d2"}), 1, random.Random(4))[0]
        a = m.resample_cell(cells["a"], draws)
        b = m.resample_cell(cells["b"], draws)
        self.assertEqual(len(a[0]), len(b[0]))                   # each day drawn the same number of times

    def stats(self, **kw):
        base = {"question": "direction", "benchmark": False, "locked": 8, "undefined": 0, "discarded": 0,
                "draws": 2000, "rho_em": 0.15, "lo": 0.05, "hi": 0.25, "same_sign": 7, "partial_em": 0.08,
                "rho_pct": 0.12, "partial_pct": 0.06}
        base.update(kw)
        return base

    def test_classify_order(self):
        self.assertEqual(m.classify(self.stats())[0], "CANDIDATE")
        self.assertEqual(m.classify(self.stats(locked=5))[0], "INSUFFICIENT")
        self.assertEqual(m.classify(self.stats(undefined=1))[0], "INSUFFICIENT")
        self.assertEqual(m.classify(self.stats(discarded=101))[0], "INSUFFICIENT")
        rev = self.stats(rho_em=-0.15, lo=-0.25, hi=-0.05, partial_em=-0.08, rho_pct=-0.12, partial_pct=-0.06)
        self.assertEqual(m.classify(rev)[0], "REVERSED")
        rev_no_p = dict(rev, partial_pct=0.01)
        self.assertEqual(m.classify(rev_no_p)[0], "SCALE-RELATED")
        sr = m.classify(self.stats(rho_pct=0.01))
        self.assertEqual(sr[0], "SCALE-RELATED")
        self.assertIn("raw-scale rho", sr[1])
        sr2 = m.classify(self.stats(partial_pct=-0.02))
        self.assertEqual(sr2[0], "SCALE-RELATED")
        self.assertIn("raw-scale partial", sr2[1])
        self.assertEqual(m.classify(self.stats(rho_em=0.08))[0], "WEAK")
        self.assertEqual(m.classify(self.stats(rho_em=0.08, same_sign=5))[0], "NONE")

    def test_classify_risk_and_benchmark(self):
        risk = self.stats(question="risk", rho_em=-0.15, lo=-0.25, hi=-0.05, partial_em=-0.08, rho_pct=-0.12,
                          partial_pct=-0.06)
        self.assertEqual(m.classify(risk)[0], "CANDIDATE")          # no expected sign for risk
        bench = self.stats(benchmark=True, partial_em=None, partial_pct=None)
        self.assertEqual(m.classify(bench)[0], "CANDIDATE")


# ---------------------------------------------------------------- Task 4


def write_fixture(d, n_days=70, gap_day=None, reference=True):
    """Development days with random candles, TICK points and trace rows at the four times; facts.spx equals the
    T - 5 bar's close. gap_day loses its 11:00 bar (inside 10:30/60). A reference-dated row has no raw file."""
    rng = random.Random(7)
    import datetime
    start = datetime.date(2026, 4, 1)
    trace = []
    for i in range(n_days):
        date = (start + datetime.timedelta(days=i)).isoformat()
        price, candles, closes = 6000.0, [], {}
        for x in range(570, 961, 5):
            o = price
            price = price + rng.uniform(-5, 5)
            if not (date == gap_day and x == 660):
                candles.append({"t": label(x), "o": o, "h": max(o, price) + 1, "l": min(o, price) - 1, "c": price,
                                "vwap": price})
            closes[x] = price
        points = [{"time": label(x), "vix": 20, "add": rng.randint(-900, 900), "tick": rng.randint(-600, 600)}
                  for x in range(570, 961, 5)]
        Path(d, f"{date}.json").write_text(json.dumps({"market_data": {"spx": {"candles_5m": candles},
                                                                       "other_indexes_history": points}}),
                                           encoding="utf-8")
        for t in m.TIMES:
            tm = m._min(t)
            f = {k: rng.uniform(-1, 1) for k in ("spxChange30mEm", "changeFromOpenPct", "rallyFromLowEm",
                                                 "dropFromHighEm", "spxVsVwapPct", "vixChange", "vixChange15mPct",
                                                 "vixChange30mPct", "addChange15m", "addChange30mStrict",
                                                 "distCallWallPts", "distPutWallPts")}
            f.update(spx=closes[tm - 5], vix=rng.uniform(12, 30), emDay=70.0, add=rng.uniform(-900, 900),
                     trendEfficiency30m=rng.random(), openingRangeEm=rng.random(),
                     realizedVsImplied30m=rng.uniform(0.5, 1.5), realizedVol30m=rng.uniform(0.001, 0.003),
                     gammaRegime=rng.choice(["positive", "negative"]))
            trace.append({"date": date, "time": f"{t}:00", "decision": "NO_TRADE", "quality": VALID, "facts": f})
    if reference:
        trace.append({"date": "2026-09-15", "time": "10:30:00", "decision": "NO_TRADE", "quality": VALID,
                      "facts": facts()})
    return {"runId": "fixture", "details": {"trades": [], "trace": trace}}


class AnalyseTest(unittest.TestCase):

    def test_preview_computes_no_outcome(self):
        with tempfile.TemporaryDirectory() as d:
            run = write_fixture(d)
            original = m.outcomes

            def boom(*a, **k):
                raise AssertionError("outcome computed in preview")
            m.outcomes = boom
            try:
                rep = m.analyse(run, d, preview=True)
            finally:
                m.outcomes = original
            self.assertTrue(rep["ok"], rep["checks"])
            self.assertNotIn("results", rep)
            self.assertEqual(rep["base"]["10:30"], {"base sample": 70})
            text = m.render(rep)
            self.assertIn("Preview: no outcome is computed.", text)
            self.assertIn("Locked cells", text)

    def test_separate_direction_and_risk_locking(self):
        with tempfile.TemporaryDirectory() as d:
            run = write_fixture(d, gap_day="2026-04-05")
            rep = m.analyse(run, d, preview=True)
            r = rep["locks"]["direction|spx_chg30_em|10:30|60"]
            x = rep["locks"]["risk|trend_eff|10:30|60"]
            self.assertEqual((r[0], x[0]), (70, 69))

    def test_preview_and_scoring_lock_the_same_cells(self):
        with tempfile.TemporaryDirectory() as d:
            run = write_fixture(d, gap_day="2026-04-05")
            pre = m.analyse(run, d, preview=True)
            full = m.analyse(run, d, preview=False, draws=40)
            self.assertTrue(full["ok"], full["checks"])
            self.assertEqual(pre["locks"], full["locks"])
            names = [r["feature"] for r in full["results"]["direction"]]
            self.assertEqual(names, list(m.DIRECTION))
            self.assertIn("## Direction", m.render(full))

    def test_reference_row_never_reaches_outcomes(self):
        with tempfile.TemporaryDirectory() as d:
            run = write_fixture(d)
            seen = []
            original = m.outcomes

            def spy(row, *a, **k):
                seen.append(row["date"])
                return original(row, *a, **k)
            m.outcomes = spy
            try:
                rep = m.analyse(run, d, preview=False, draws=20)
            finally:
                m.outcomes = original
            self.assertTrue(rep["ok"], rep["checks"])
            self.assertTrue(seen)
            self.assertLessEqual(max(seen), m.DEV_LAST)

    def test_candle_guard_during_analyse(self):
        with tempfile.TemporaryDirectory() as d:
            run = write_fixture(d, n_days=3)
            original = m.m001.dev_run
            m.m001.dev_run = lambda r: r          # let the reference row through: the loaders must refuse it
            try:
                rep = m.analyse(run, d, preview=True)
            finally:
                m.m001.dev_run = original
            self.assertFalse(rep["ok"])
            self.assertIn("2026-09-15", rep["checks"][0][2])

    def test_cli_exit_codes(self):
        with tempfile.TemporaryDirectory() as d:
            run = write_fixture(d, n_days=3)
            path = Path(d, "run.json")
            path.write_text(json.dumps(run), encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(m.main(["--control", str(path), "--raw-dir", d, "--preview"]), 0)
                self.assertEqual(m.main(["--help"]), 0)
                self.assertEqual(m.main(["--control", str(path)]), 2)
                self.assertEqual(m.main(["--control", str(Path(d, "none.json")), "--raw-dir", d]), 2)
            bad = dict(run)
            original = m.m001.dev_run
            m.m001.dev_run = lambda r: r
            try:
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(m.main(["--control", str(path), "--raw-dir", d, "--preview"]), 1)
            finally:
                m.m001.dev_run = original


# ---------------------------------------------------------------- review fixes


class ReviewFixTest(unittest.TestCase):

    def test_tick_duplicate_minute_keeps_last(self):
        f = m.features(row("2026-08-04", "10:30:00"), [{"min": 630, "tick": 1.0}, {"min": 630, "tick": 2.0}], 630)
        self.assertEqual(f["tick"], 2.0)

    def test_risk_cell_collinear_with_control_not_locked(self):
        records = {}
        for i in range(65):
            date = f"2026-05-{i:03d}"
            for t in m.TIMES:
                feats = {k: float(i) for k in m.DIRECTION + m.RISK}
                feats.update(rvi=float(i), rv=float(i * i % 17), gamma=None, vwap_dev=float(i % 13))
                records[(date, t)] = {"base": True, "feats": feats,
                                      "obsR": {h: True for h in m.HORIZONS}, "obsX": {h: True for h in m.HORIZONS}}
        locks = m.lock_cells(records)
        lk = locks[("risk", "vix", "10:30", 60)]
        self.assertFalse(lk["locked"])
        self.assertIn("collinear", lk["reason"])

    def test_insufficient_stats_are_none(self):
        res, _ = m._score_feature("risk", "vix", {}, {}, random.Random(1), 10)
        self.assertEqual(res["class"], "INSUFFICIENT")
        self.assertIsNone(res["stats"]["rho_em"])
        self.assertIsNone(res["stats"]["lo"])

    def test_full_report_outputs_and_order_independence(self):
        with tempfile.TemporaryDirectory() as d:
            run = write_fixture(d)
            a = m.analyse(run, d, draws=30)
            original = m.DIRECTION
            m.DIRECTION = tuple(reversed(original))
            try:
                b = m.analyse(run, d, draws=30)
            finally:
                m.DIRECTION = original
            ia = {r["feature"]: (r["stats"]["lo"], r["stats"]["hi"]) for r in a["results"]["direction"]}
            ib = {r["feature"]: (r["stats"]["lo"], r["stats"]["hi"]) for r in b["results"]["direction"]}
            self.assertEqual(ia, ib)
            self.assertIn("locked cells identical in the preview and the scoring", [c[0] for c in a["checks"]])
            text = m.render(a)
            self.assertIn("Hit rate per locked cell", text)
            self.assertIn("Terciles per locked cell", text)
            self.assertIn("## Ranking", text)
            self.assertIn("undefined cells", text)


# ---------------------------------------------------------------- second acceptance round


class AcceptanceTest(unittest.TestCase):

    def test_bootstrap_discards_on_undefined_partial(self):
        # x and z coincide unless d4 is drawn: raw EM rho is defined, the partial is undefined
        full = {"c": {"d1": (1.0, 1.0, 1.0, 1.0, 1.0), "d2": (2.0, 3.0, 3.0, 2.0, 2.0),
                      "d3": (3.0, 2.0, 2.0, 3.0, 3.0), "d4": (4.0, 4.0, 4.0, 1.0, 1.0)}}
        raw_only = {"c": {d: v[:2] for d, v in full["c"].items()}}
        a = m.bootstrap_rho(full, 200, random.Random(3))
        b = m.bootstrap_rho(raw_only, 200, random.Random(3))
        self.assertGreater(a["discarded"], b["discarded"] + 20)
        self.assertEqual(a["discarded"] + len(a["values"]), 200)

    def test_benchmark_bootstrap_checks_both_raw_scales(self):
        cells = {"c": {"d1": (1.0, 1.0, 5.0), "d2": (2.0, 2.0, 5.0), "d3": (3.0, 3.0, 5.0)}}   # pct constant
        res = m.bootstrap_rho(cells, 30, random.Random(1))
        self.assertEqual(res["discarded"], 30)

    def test_lock_check_uses_dates_actually_scored(self):
        with tempfile.TemporaryDirectory() as d:
            run = write_fixture(d)
            original = m.outcomes

            def drop_one(row, *a, **k):
                o = original(row, *a, **k)
                return {k_: None for k_ in o} if row["date"] == "2026-04-10" else o
            m.outcomes = drop_one
            try:
                rep = m.analyse(run, d, draws=10)
            finally:
                m.outcomes = original
            check = {c[0]: c for c in rep["checks"]}["locked cells identical in the preview and the scoring"]
            self.assertEqual(check[1], "FAIL")
            self.assertIn("2026-04-10", check[2])


if __name__ == "__main__":
    unittest.main()
