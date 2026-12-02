import contextlib
import importlib.util
import io
import json
import math
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path

SCRIPTS = Path(__file__).parent


def _load(name, filename):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


m = _load("m001_strategy_edge", "m001-strategy-edge.py")
d10 = m.d10
d12 = d10.d12

VALID = {k: {"status": "VALID"} for k in ("spx", "vix", "add", "walls")}


def label(minute):
    return f"{minute // 60:02d}:{minute % 60:02d}"


def cand(side, short, price=0.6):
    call = side == "call"
    return {"direction": "BEAR_CALL" if call else "BULL_PUT", "shortStrike": short,
            "longStrike": short + 10 if call else short - 10, "price": price, "shortDelta": 0.1}


def row(date, time, vwap=0.1, decision="NO_TRADE", side=None, quality=None, call_price=0.6, put_price=0.6,
        candidates=True, spx=6000.0, vix=20.0):
    r = {"date": date, "time": time, "decision": decision, "side": side, "reason": None,
         "quality": quality if quality is not None else VALID,
         "facts": {"spx": spx, "vix": vix, "spxVsVwapPct": vwap},
         "candidates": {"call": cand("call", 6050.0, call_price), "put": cand("put", 5950.0, put_price)}
         if candidates else {}}
    if decision == "OPEN":
        r["candidate"] = dict(r["candidates"][side.lower()])
    return r


def trade(r):
    c = r["candidate"]
    return {"date": r["date"], "entryTime": r["time"], "side": r["side"], "shortStrike": c["shortStrike"],
            "longStrike": c["longStrike"]}


def run_of(trace, trades=None):
    return {"runId": "run-m", "strategy": {"settings": {"slippage": 0.05, "exitBy": "15:45"}},
            "manifest": {"assumptions": {"pricing": {"time": {"open": "09:30", "expiration": "16:00"}}}},
            "details": {"trace": trace, "trades": trades if trades is not None else
                        [trade(r) for r in trace if r["decision"] == "OPEN"]}}


def raw_file(directory, day, skip=(), price=6000.0):
    bars = [{"t": label(x), "o": price, "h": price + 1, "l": price - 1, "c": price, "vwap": price}
            for x in range(570, 961, 5) if label(x) not in skip]
    Path(directory, f"{day}.json").write_text(json.dumps({"market_data": {"spx": {"candles_5m": bars}}}),
                                              encoding="utf-8")


# ---------------------------------------------------------------- Task 1


class DataLayerTest(unittest.TestCase):

    def test_dev_run_drops_other_periods(self):
        run = run_of([row("2026-08-31", "10:00:00"), row("2026-09-01", "10:00:00"), row("2026-03-31", "10:00:00")])
        self.assertEqual([r["date"] for r in m.dev_run(run)["details"]["trace"]], ["2026-08-31"])

    def test_guarded_loaders(self):
        with tempfile.TemporaryDirectory() as d:
            raw_file(d, "2026-08-31")
            raw_file(d, "2026-09-01")
            originals = (d10.load_candles, d12.load_candles)
            with m.guarded_loaders():
                self.assertTrue(d10.load_candles(d, "2026-08-31"))
                for loader in (d10.load_candles, d12.load_candles):
                    with self.assertRaises(d10.ReadGuardError):
                        loader(d, "2026-09-01")
            self.assertEqual((d10.load_candles, d12.load_candles), originals)

    def test_data_eligible(self):
        self.assertTrue(m.data_eligible(row("2026-08-04", "10:00:00")))
        self.assertFalse(m.data_eligible(row("2026-08-04", "09:55:00")))
        self.assertFalse(m.data_eligible(row("2026-08-04", "15:05:00")))
        bad = dict(VALID, walls={"status": "MISSING"})
        self.assertFalse(m.data_eligible(row("2026-08-04", "10:00:00", quality=bad)))
        self.assertFalse(m.data_eligible(row("2026-08-04", "10:00:00", candidates=False)))

    def test_tradable_per_side(self):
        r = row("2026-08-04", "10:00:00", call_price=0.05, put_price=0.06)
        self.assertFalse(m.tradable(r, "CALL", 0.05))  # 0.05 - 0.05 is not > 0
        self.assertTrue(m.tradable(r, "PUT", 0.05))

    def test_vwap_side(self):
        self.assertEqual(m.vwap_side(row("2026-08-04", "10:00:00", vwap=0.2)), "PUT")
        self.assertEqual(m.vwap_side(row("2026-08-04", "10:00:00", vwap=-0.2)), "CALL")
        self.assertIsNone(m.vwap_side(row("2026-08-04", "10:00:00", vwap=0.0)))
        self.assertIsNone(m.vwap_side(row("2026-08-04", "10:00:00", vwap=None)))

    def test_reconcile_entries(self):
        o = row("2026-08-04", "10:05:00", decision="OPEN", side="PUT")
        run = run_of([row("2026-08-04", "10:00:00"), o])
        entries, problems = m.v3_entries(run)
        self.assertEqual(problems, [])
        self.assertEqual([(e["date"], e["time"], e["side"]) for e in entries], [("2026-08-04", "10:05:00", "PUT")])
        bad = trade(o)
        bad["longStrike"] = 5945.0
        self.assertEqual(len(m.v3_entries(run_of([o], [bad]))[1]), 1)
        self.assertEqual(len(m.v3_entries(run_of([o], []))[1]), 1)                  # an OPEN row without a trade
        self.assertEqual(len(m.v3_entries(run_of([o], [trade(o), trade(o)]))[1]), 1)  # an extra trade

    def test_candle_ok(self):
        candles = [("10:55", 6001.0, 5999.0, 6000.0), ("11:00", 5999.0, 6001.0, 6000.0)]  # the second: high < low
        self.assertTrue(m.candle_ok(candles, 655))
        self.assertFalse(m.candle_ok(candles, 660))
        self.assertFalse(m.candle_ok(candles, 665))

    def test_locked_b_steps(self):
        with tempfile.TemporaryDirectory() as d:
            raw_file(d, "2026-08-04", skip=("11:55",))  # 11:00 has no T + 55 candle
            raw_file(d, "2026-08-05")
            o = row("2026-08-04", "10:00:00", decision="OPEN", side="CALL")
            trace = [o, row("2026-08-04", "10:30:00"), row("2026-08-04", "11:00:00"),
                     row("2026-08-04", "11:30:00", call_price=0.04, put_price=0.04),  # v3 side untradable
                     row("2026-08-04", "14:50:00"),                                  # after 14:45
                     row("2026-08-05", "10:00:00", decision="OPEN", side="PUT")]     # the only step: excluded
            run = run_of(trace)
            entries, _ = m.v3_entries(run)
            with m.guarded_loaders():
                b = m.locked_b_steps(run, d, entries, 0.05)
        self.assertEqual(b["2026-08-04"], {"steps": ["10:00:00", "10:30:00"], "status": "included"})
        self.assertEqual(b["2026-08-05"]["status"], "no alternative step")

    def test_locked_b_excludes_entry_not_locked(self):
        with tempfile.TemporaryDirectory() as d:
            raw_file(d, "2026-08-04", skip=("10:55",))
            trace = [row("2026-08-04", "10:00:00", decision="OPEN", side="CALL"), row("2026-08-04", "10:30:00"),
                     row("2026-08-04", "11:00:00")]
            run = run_of(trace)
            with m.guarded_loaders():
                b = m.locked_b_steps(run, d, m.v3_entries(run)[0], 0.05)
        self.assertEqual(b["2026-08-04"]["status"], "v3 entry not locked")

    def test_c_inclusion(self):
        with tempfile.TemporaryDirectory() as d:
            for day in ("2026-08-03", "2026-08-04", "2026-08-05", "2026-08-06", "2026-08-07"):
                raw_file(d, day, skip=("13:00",) if day == "2026-08-07" else ())
            trace = [row("2026-08-03", "10:30:00", vwap=0.3),
                     row("2026-08-04", "10:30:00", vwap=0.0),                        # no VWAP side
                     row("2026-08-05", "10:00:00"),                                  # no 10:30 step
                     row("2026-08-06", "10:30:00", vwap=0.3, put_price=0.03),        # VWAP side untradable
                     row("2026-08-07", "10:30:00", vwap=-0.3, decision="OPEN", side="CALL")]  # breach not observable
            run = run_of(trace)
            entries, _ = m.v3_entries(run)
            with m.guarded_loaders():
                c = m.c_inclusion(run, d, entries, 0.05)
        self.assertEqual(c["2026-08-03"], {"group": "skipped", "status": "included", "side": "PUT"})
        self.assertEqual(c["2026-08-04"]["status"], "no VWAP side")
        self.assertEqual(c["2026-08-05"]["status"], "10:30 not data-eligible")
        self.assertEqual(c["2026-08-06"]["status"], "VWAP side untradable")
        self.assertEqual(c["2026-08-07"], {"group": "traded", "status": "breach not observable", "side": "CALL"})


# ---------------------------------------------------------------- Task 2


class OutcomeTest(unittest.TestCase):

    def test_observation60_exact_no_fallback(self):
        r = row("2026-08-04", "10:00:00")
        candles = [(label(x), 6001.0, 5999.0, 6000.0) for x in range(570, 961, 5) if label(x) != "10:55"]
        self.assertIsNone(m.observation60(r, "CALL", candles))  # T + 55 missing; 10:50 is not used

    def test_observation60_values(self):
        r = row("2026-08-04", "10:00:00", spx=6000.0, vix=20.0)
        em60 = 6000 * 20 / 100 * math.sqrt(60 / (252 * 390))
        candles = [("10:55", 6025.0, 6020.0, 6020.0)]
        call = m.observation60(r, "CALL", candles)
        self.assertAlmostEqual(call["em60"], em60)
        self.assertAlmostEqual(call["d60"], (6050.0 - 6020.0) / em60)  # positive = out of the money
        self.assertEqual(call["near"], call["d60"] <= 1.0)
        put = m.observation60(r, "PUT", candles)
        self.assertAlmostEqual(put["d60"], (6020.0 - 5950.0) / em60)

    def test_near_boundary(self):
        r = row("2026-08-04", "10:00:00")
        em60 = 6000 * 20 / 100 * math.sqrt(60 / (252 * 390))
        inside = 6050.0 - em60 + 0.001
        at = [("10:55", inside + 1, inside - 1, inside)]
        self.assertTrue(m.observation60(r, "CALL", at)["near"])           # just inside 1.0
        outside = 6050.0 - em60 - 0.01
        above = [("10:55", outside + 1, outside - 1, outside)]
        self.assertFalse(m.observation60(r, "CALL", above)["near"])

    def test_events_and_double_count(self):
        u = {"complete": True, "breached": True, "near60": True}
        self.assertEqual(m.events(u), (1, 1))
        self.assertEqual(m.m_of(u), 2)
        self.assertEqual(m.events({"complete": False, "breached": None, "near60": None}), (None, None))
        self.assertIsNone(m.m_of({"complete": False, "breached": None, "near60": False}))  # needs both observable

    def test_observable_signature(self):
        a = {"complete": True, "breached": False, "near60": False}
        b = {"complete": True, "breached": True, "near60": None}
        self.assertNotEqual(m.observable(a), m.observable(b))

    def test_p_share_ties(self):
        self.assertEqual(m.p_share(5, [5, 5, 6, 7]), Fraction(3, 5))
        self.assertEqual(m.p_share(4, [5, 6]), Fraction(1, 3))

    def test_unit_at_uses_row_inputs(self):
        r = row("2026-08-04", "10:00:00", spx=6000.0, vix=20.0)
        candles = [(label(x), 6001.0, 5999.0, 6000.0) for x in range(570, 961, 5)]
        u = m.unit_at(r, "CALL", candles)
        self.assertTrue(u["complete"])
        self.assertIs(u["breached"], False)
        self.assertIsNotNone(u["near60"])


# ---------------------------------------------------------------- Task 3


class AnalysisCoreTest(unittest.TestCase):

    def test_a_core_known_p_edge(self):
        pairs = [(0, 1)] * 3                       # v3 always on the safe side
        draws = [[False, False, False]] * 9        # every draw worse than v3
        m_v3, null, p = m.a_core(pairs, draws)
        self.assertEqual((m_v3, null[0], p), (0, 3, Fraction(1, 10)))
        self.assertEqual(m.classify(p, 30, m.MIN_A), "EDGE")          # p = 0.10 is EDGE

    def test_a_core_ties_count_for_the_benchmark(self):
        pairs = [(1, 1), (0, 1)]
        draws = [[True, True], [False, False], [True, False], [False, True]]
        m_v3, null, p = m.a_core(pairs, draws)
        self.assertEqual(null, [1, 2, 2, 1])
        self.assertEqual(p, Fraction(3, 5))                            # 1 + two draws <= 1, over 5
        self.assertEqual(m.classify(p, 30, m.MIN_A), "NO EDGE")

    def test_classify_boundaries(self):
        self.assertEqual(m.classify(Fraction(1, 10), 30, 30), "EDGE")
        self.assertEqual(m.classify(Fraction(11, 100), 30, 30), "INCONCLUSIVE")
        self.assertEqual(m.classify(Fraction(1, 2), 30, 30), "INCONCLUSIVE")   # 0.5 is not > 0.5
        self.assertEqual(m.classify(Fraction(51, 100), 30, 30), "NO EDGE")
        self.assertEqual(m.classify(Fraction(1, 100), 29, 30), "INSUFFICIENT")
        self.assertEqual(m.classify(None, 40, 30), "INSUFFICIENT")

    def test_random_picks_reproducible(self):
        import random
        a = m.random_picks(5, 3, random.Random(7))
        self.assertEqual(a, m.random_picks(5, 3, random.Random(7)))
        self.assertEqual((len(a), len(a[0])), (3, 5))

    def test_b_core_same_days(self):
        days = [{"v3": 0, "options": [0, 1]}, {"v3": 0, "options": [0, 1]}]
        count, null, p = m.b_core(days, [[1, 1], [0, 0], [0, 1]])
        self.assertEqual((count, null, p), (0, [2, 0, 1], Fraction(2, 4)))

    def test_b_draws_keep_days(self):
        import random
        days = [{"v3": 0, "options": [0, 1, 0]}, {"v3": 1, "options": [1, 0]}]
        for d in m.b_draws(days, 20, random.Random(3)):
            self.assertEqual(len(d), 2)
            self.assertTrue(0 <= d[0] < 3 and 0 <= d[1] < 2)

    def test_c_core_and_permutations(self):
        import random
        perms = m.c_permutations(3, 1, 50, random.Random(5))
        self.assertTrue(all(sum(p) == 1 and len(p) == 4 for p in perms))
        stat, null, p = m.c_core([0, 0, 0], [2], [[False, False, False, True], [True, False, False, False]])
        self.assertEqual(stat, 2.0)
        self.assertEqual(null, [2.0, -2 / 3])
        self.assertEqual(p, Fraction(2, 3))                            # ties (>=) count

    def test_d_row_labels_and_denominators(self):
        units = [{"complete": True, "breached": True, "near60": False, "itmClose": False},
                 {"complete": False, "breached": None, "near60": True, "itmClose": None},
                 {"complete": True, "breached": False, "near60": None, "itmClose": True}]
        r = m.d_row("x", "sample label", units, {"traded": 3, "not traded": 1})
        self.assertEqual(r["statuses"]["traded, breach missing"], 1)
        self.assertEqual(r["statuses"]["traded, near-60 missing"], 1)
        self.assertEqual(r["sample"], "sample label")
        self.assertEqual(r["trades"], 3)
        self.assertEqual((r["mN"], r["mSum"]), (1, 1))                  # only the first has both components
        self.assertEqual(r["breach"], (1, 2))
        self.assertEqual(r["near60"], (1, 2))
        self.assertEqual(r["itm"], (1, 2))


# ---------------------------------------------------------------- Task 4


def fixture(directory):
    """Two development days and one reference day; every step data-eligible."""
    days = ["2026-08-04", "2026-08-05"]
    trace = []
    for day in days:
        raw_file(directory, day)
        for x in range(600, 901, 30):
            t = label(x) + ":00"
            if day == "2026-08-04" and t == "10:00:00":
                trace.append(row(day, t, decision="OPEN", side="CALL", vwap=-0.1))
            else:
                trace.append(row(day, t, vwap=0.1))
    trace.append(row("2026-09-02", "10:00:00", decision="OPEN", side="PUT"))  # reference: must be dropped
    return run_of(trace)


def expected_of(run):
    dev = m.dev_run(run)
    entries, _ = m.v3_entries(dev)
    return m.expected_values(dev, entries)


class AnalyseTest(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def patch(self, module, name, fn):
        original = getattr(module, name)
        setattr(module, name, fn)
        self.addCleanup(setattr, module, name, original)

    def test_preview_computes_no_outcome(self):
        run = fixture(self.tmp.name)
        exp = expected_of(run)

        def forbidden(*a, **k):
            raise AssertionError("an outcome was computed in preview")
        for module, name in ((d10, "_unit"), (d10, "full_horizon"), (d10, "measures"), (d12, "measures"),
                             (m, "observation60"), (m, "unit_at"), (d10, "parity_problems"),
                             (d12, "parity_problems")):
            self.patch(module, name, forbidden)
        report = m.analyse(run, self.tmp.name, preview=True, expected=exp, draws=20)
        self.assertTrue(report["ok"], report["checks"])
        text = m.render(report)
        self.assertIn("## Preview", text)
        self.assertNotIn("## A. Direction", text)
        self.assertNotIn("2026-09-02", d10.READ_DATES)

    def test_reference_rows_never_reach_outcomes(self):
        run = fixture(self.tmp.name)
        exp = expected_of(run)
        raw_file(self.tmp.name, "2026-09-02")  # a reserved-period file exists; it must never be read
        seen = []

        def parity(name):
            def record(run, raw):
                seen.extend((name, t["date"]) for t in run["details"]["trades"])
                return []
            return record
        self.patch(d10, "parity_problems", parity("d10 parity"))
        self.patch(d12, "parity_problems", parity("d12 parity"))
        for module, name in ((m, "unit_at"), (m, "observation60"), (d10, "_unit")):
            original = getattr(module, name)

            def spy(*args, _o=original, _n=name):
                row_or_date = args[0]
                seen.append((_n, row_or_date["date"] if isinstance(row_or_date, dict) else row_or_date))
                return _o(*args)
            self.patch(module, name, spy)
        report = m.analyse(run, self.tmp.name, expected=exp, draws=20)
        self.assertTrue(report["ok"], report["checks"])
        self.assertEqual({n for n, _ in seen}, {"d10 parity", "d12 parity", "unit_at", "observation60", "_unit"})
        self.assertTrue(all(d <= m.DEV_LAST for _, d in seen), seen)
        self.assertNotIn("2026-09-02", d10.READ_DATES)
        self.assertIn("bUntradableSteps", report["previewCounts"])
        text = m.render(report)
        for heading in ("## A. Direction", "## B. Timing", "## C. No-trade", "## D. Benchmark strategies"):
            self.assertIn(heading, text)

    def test_expected_value_mismatch_fails(self):
        run = fixture(self.tmp.name)
        exp = dict(expected_of(run), eligibleSteps=999)
        report = m.analyse(run, self.tmp.name, preview=True, expected=exp, draws=20)
        self.assertFalse(report["ok"])
        self.assertNotIn("## Preview", m.render(report))

    def test_cli_exit_codes(self):
        run = fixture(self.tmp.name)
        self.patch(m, "EXPECTED", expected_of(run))
        good = Path(self.tmp.name, "run.json")
        good.write_text(json.dumps(run), encoding="utf-8")
        bad = json.loads(json.dumps(run))
        bad["details"]["trades"] = []
        badf = Path(self.tmp.name, "bad.json")
        badf.write_text(json.dumps(bad), encoding="utf-8")
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(m.main(["--control", str(good), "--raw-dir", self.tmp.name, "--preview"]), 0)
            self.assertEqual(m.main(["--control", str(badf), "--raw-dir", self.tmp.name, "--preview"]), 1)
            self.assertEqual(m.main(["--control", str(Path(self.tmp.name, "x.json")), "--raw-dir",
                                     self.tmp.name]), 2)
            self.assertEqual(m.main(["--control", str(good)]), 2)
            self.assertEqual(m.main(["--help"]), 0)


if __name__ == "__main__":
    unittest.main()
