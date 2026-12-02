import contextlib
import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).parent


def _load(name, filename):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


m = _load("d005_market_regime", "d005-market-regime.py")
d10 = m.d10  # the same module instance, so ReadGuardError and READ_DATES are shared


def label(minute):
    return f"{minute // 60:02d}:{minute % 60:02d}"


def flat_day(price=6000.0, start=9 * 60 + 30, end=16 * 60):
    """Valid 5-minute bars at a constant close, labels start..end."""
    return [(label(mm), price + 1, price - 1, price) for mm in range(start, end + 1, 5)]


def with_close(candles, at, close):
    return [(t, close + 1, close - 1, close) if t == at else (t, h, l, c) for t, h, l, c in candles]


def raw_file(directory, day, candles, market_summary=None, daily_stats=None):
    spx = {"candles_5m": [{"t": t, "o": c, "h": h, "l": l, "c": c, "vwap": c} for t, h, l, c in candles]}
    if daily_stats is not None:
        spx["daily_stats"] = daily_stats
    content = {"market_data": {"spx": spx}}
    if market_summary is not None:
        content["market_summary"] = market_summary
    Path(directory, f"{day}.json").write_text(json.dumps(content), encoding="utf-8")


def summary(stamp, close=6000.0, high=6010.0, low=5990.0, vix=20.0):
    return {"timestamp": stamp, "previous_day": {"spx": {"close": close, "daily_high": high, "daily_low": low},
                                                 "vix": vix}}


def trace_row(day, time="10:00:00", em=50.0, vix=20.0):
    facts = {"spx": 6000.0, "vix": vix}
    if em is not None:
        facts["emDay"] = em
    return {"date": day, "time": time, "facts": facts}


def run_with(rows):
    return {"runId": "run-1", "details": {"trades": [], "trace": rows}}


def load_inputs(directory, day):
    return m.day_inputs(m.load_raw(directory, day))


class InputsTest(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def test_open_sources(self):
        t = self.tmp.name
        candles = flat_day(6000.0)
        raw_file(t, "2026-05-04", candles)
        i = load_inputs(t, "2026-05-04")
        self.assertEqual((i["open"], i["openSource"], i["bar930Open"]), (6000.0, "bar", 6000.0))
        # starts at 09:35: the open comes from daily_stats.o, not from the first candle
        late = flat_day(6010.0, start=9 * 60 + 35)
        raw_file(t, "2026-05-05", late, daily_stats={"o": 6003.5})
        i = load_inputs(t, "2026-05-05")
        self.assertEqual((i["open"], i["openSource"], i["bar930Open"], i["dailyOpen"]),
                         (6003.5, "daily_stats", None, 6003.5))
        raw_file(t, "2026-05-06", late)
        i = load_inputs(t, "2026-05-06")
        self.assertEqual((i["open"], i["openSource"]), (None, None))
        raw_file(t, "2026-05-07", late, daily_stats={"o": 0})
        self.assertIsNone(load_inputs(t, "2026-05-07")["open"])
        # a 09:30 bar wins over daily_stats.o
        raw_file(t, "2026-05-08", candles, daily_stats={"o": 6001.0})
        i = load_inputs(t, "2026-05-08")
        self.assertEqual((i["open"], i["openSource"], i["dailyOpen"]), (6000.0, "bar", 6001.0))

    def test_nonpositive_bar_open_falls_through(self):
        t = self.tmp.name
        late = flat_day(6010.0, start=9 * 60 + 35)
        for k, bad in enumerate((0.0, -5.0)):
            day = f"2026-05-1{k + 1}"
            raw_file(t, day, [("09:30", 1.0, -1.0, bad)] + late, daily_stats={"o": 6003.5})
            i = load_inputs(t, day)
            self.assertEqual((i["open"], i["openSource"], i["bar930Open"]), (6003.5, "daily_stats", None), bad)
        raw_file(t, "2026-05-13", [("09:30", 1.0, -1.0, 0.0)] + late)
        i = load_inputs(t, "2026-05-13")
        self.assertEqual((i["open"], i["openSource"]), (None, None))

    def test_as_of_check(self):
        t = self.tmp.name
        day = "2026-05-12"
        cases = {"ok": (summary(f"{day}T08:41:00-04:00"), True),
                 "ten": (summary(f"{day}T10:00:00-04:00"), True),
                 "next": (summary("2026-05-13T08:41:00-04:00"), False),
                 "prev": (summary("2026-05-11T08:41:00-04:00"), False),
                 "late": (summary(f"{day}T10:05:00-04:00"), False),
                 "string": ("market closed", False),
                 "nostamp": ({"previous_day": {"vix": 1.0}}, False),
                 "badstamp": ({"timestamp": 5, "previous_day": {}}, False)}
        for name, (ms, expected) in cases.items():
            raw_file(t, day, flat_day(6000.0), market_summary=ms)
            i = load_inputs(t, day)
            self.assertIs(i["asOf"], expected, name)
            if expected:
                self.assertEqual((i["prevClose"], i["prevHigh"], i["prevLow"], i["prevVix"]),
                                 (6000.0, 6010.0, 5990.0, 20.0))
            else:
                self.assertEqual((i["prevClose"], i["prevHigh"], i["prevLow"], i["prevVix"]),
                                 (None, None, None, None), name)
        raw_file(t, day, flat_day(6000.0))  # no summary at all
        self.assertIs(load_inputs(t, day)["asOf"], False)
        bad = summary(f"{day}T08:41:00-04:00", close="x", high=float("nan"), low=None, vix=True)
        raw_file(t, day, flat_day(6000.0), market_summary=bad)
        i = load_inputs(t, day)
        self.assertTrue(i["asOf"])
        self.assertEqual((i["prevClose"], i["prevHigh"], i["prevLow"], i["prevVix"]), (None, None, None, None))

    def test_facts_formulas(self):
        inputs = {"open": 6000.0, "prevClose": 5980.0, "prevHigh": 6030.0, "prevLow": 5970.0, "prevVix": 20.0,
                  "close955": 6010.0}
        row = trace_row("2026-05-04", em=40.0, vix=22.0)
        f = m.facts_of(inputs, row)
        self.assertAlmostEqual(f["F1"], 0.5)
        self.assertAlmostEqual(f["F2"], 0.25)
        self.assertAlmostEqual(f["F3"], 1.5)
        self.assertAlmostEqual(f["F4"], 0.1)
        # missing emDay: F1-F3 None, F4 defined
        f = m.facts_of(inputs, trace_row("2026-05-04", em=None, vix=22.0))
        self.assertEqual((f["F1"], f["F2"], f["F3"]), (None, None, None))
        self.assertAlmostEqual(f["F4"], 0.1)
        for bad in (0.0, -1.0, float("nan"), float("inf"), True, "5"):
            f = m.facts_of(inputs, trace_row("2026-05-04", em=bad))
            self.assertEqual((f["F1"], f["F2"], f["F3"]), (None, None, None), bad)
        # no 10:00 row: all None
        self.assertEqual(m.facts_of(inputs, None), {"F1": None, "F2": None, "F3": None, "F4": None})
        # missing 09:55 candle: F2 None only
        f = m.facts_of(dict(inputs, close955=None), row)
        self.assertIsNone(f["F2"])
        self.assertIsNotNone(f["F1"])
        # missing open, prevClose, prevHigh/Low, prevVix
        self.assertIsNone(m.facts_of(dict(inputs, open=None), row)["F1"])
        self.assertIsNone(m.facts_of(dict(inputs, open=None), row)["F2"])
        self.assertIsNone(m.facts_of(dict(inputs, prevClose=None), row)["F1"])
        self.assertIsNone(m.facts_of(dict(inputs, prevLow=None), row)["F3"])
        self.assertIsNone(m.facts_of(dict(inputs, prevVix=None), row)["F4"])
        self.assertIsNone(m.facts_of(dict(inputs, prevVix=0.0), row)["F4"])
        self.assertIsNone(m.facts_of(inputs, trace_row("2026-05-04", vix=None))["F4"])

    def test_close955_needs_a_valid_bar(self):
        t = self.tmp.name
        raw_file(t, "2026-05-04", with_close(flat_day(6000.0), "09:55", 6007.0))
        self.assertEqual(load_inputs(t, "2026-05-04")["close955"], 6007.0)
        bad = [(tm, 5990.0, 6010.0, 6000.0) if tm == "09:55" else (tm, h, l, c) for tm, h, l, c in flat_day()]
        raw_file(t, "2026-05-05", bad)
        self.assertIsNone(load_inputs(t, "2026-05-05")["close955"])
        raw_file(t, "2026-05-06", [c for c in flat_day() if c[0] != "09:55"])
        self.assertIsNone(load_inputs(t, "2026-05-06")["close955"])

    def test_prev_session_and_cross_check(self):
        self.assertEqual(m.prev_session("2026-04-06"), "2026-04-02")
        self.assertEqual(m.prev_session("2026-07-06"), "2026-07-02")
        self.assertEqual(m.prev_session("2026-04-07"), "2026-04-06")
        self.assertEqual(m.prev_session("2026-09-08"), "2026-09-04")
        t = self.tmp.name
        raw_file(t, "2026-04-02", flat_day(6000.0), daily_stats={"price": 6000.0})
        self.assertIs(m.cross_check_failed(t, "2026-04-06", 6001.5), True)
        self.assertIs(m.cross_check_failed(t, "2026-04-06", 6000.5), False)
        self.assertIs(m.cross_check_failed(t, "2026-04-06", 6001.0), False)  # exactly 1.0 agrees
        self.assertIsNone(m.cross_check_failed(t, "2026-04-06", None))
        self.assertIsNone(m.cross_check_failed(t, "2026-04-07", 6000.0))  # 04-06 file absent
        raw_file(t, "2026-04-06", flat_day(6000.0))  # no daily_stats price
        self.assertIsNone(m.cross_check_failed(t, "2026-04-07", 6000.0))

    def test_read_guard(self):
        t = self.tmp.name
        raw_file(t, "2026-11-25", flat_day(6000.0))
        d10.READ_DATES.clear()
        with self.assertRaises(d10.ReadGuardError):
            m.load_raw(t, "2026-11-25")
        with self.assertRaises(OSError):
            m.load_raw(t, "2026-05-01")
        raw_file(t, "2026-11-24", flat_day(6000.0))
        self.assertIn("market_data", m.load_raw(t, "2026-11-24"))
        # day_facts never asks for a date after the last data date
        raw_file(t, "2026-11-23", flat_day(6000.0), market_summary=summary("2026-11-23T08:00:00-04:00"))
        asked = []
        original = m.load_raw

        def spy(raw_dir, date):
            asked.append(date)
            return original(raw_dir, date)

        m.load_raw = spy
        try:
            facts = m.day_facts(run_with([trace_row("2026-11-24")]), t)
        finally:
            m.load_raw = original
        self.assertTrue(asked)
        self.assertTrue(all(a <= "2026-11-24" for a in asked), asked)
        self.assertNotIn("2026-11-25", facts)
        self.assertEqual(facts["2026-11-24"]["period"], "ref")

    def test_coverage_counts_facts_not_inputs(self):
        t = self.tmp.name
        day = "2026-05-12"
        raw_file(t, day, flat_day(6000.0), market_summary=summary(f"{day}T08:41:00-04:00"))
        facts = m.day_facts(run_with([trace_row(day, em=None)]), t)
        self.assertEqual(m.coverage(facts), {"dev": {"F1": 0, "F2": 0, "F3": 0, "F4": 1},
                                             "ref": {"F1": 0, "F2": 0, "F3": 0, "F4": 0}})

    def test_day_facts_selection_disputed_and_mismatch(self):
        t = self.tmp.name
        # 04-02 (Thursday) is the previous session of 04-06
        raw_file(t, "2026-04-02", flat_day(6000.0), daily_stats={"price": 6000.0})
        a = "2026-04-06"
        raw_file(t, a, flat_day(6000.0), market_summary=summary(f"{a}T08:00:00-04:00", close=6002.0),
                 daily_stats={"o": 6000.5})
        b = "2026-04-07"
        raw_file(t, b, flat_day(6000.0), market_summary=summary(f"{b}T08:00:00-04:00", close=6000.0))
        Path(t, "2026-04-08.json").write_text(json.dumps({"session": "closed"}), encoding="utf-8")
        raw_file(t, "2026-03-31", flat_day(6000.0))  # outside the periods
        raw_file(t, "2026-12-01", flat_day(6000.0))  # after the last data date
        Path(t, "notes.json").write_text("{}", encoding="utf-8")
        c = "2026-04-09"  # no 10:00 row
        raw_file(t, c, flat_day(6000.0), market_summary=summary(f"{c}T08:00:00-04:00"))
        rows = [trace_row(a), trace_row(b), trace_row(c, time="10:05:00"), trace_row("2026-04-08")]
        facts = m.day_facts(run_with(rows), t)
        self.assertEqual(sorted(facts), ["2026-04-02", a, b, c])
        self.assertEqual(facts[a]["period"], "dev")
        self.assertTrue(facts[a]["disputed"])  # prevClose 6002 vs session price 6000
        self.assertTrue(facts[a]["openMismatch"])  # 6000 vs 6000.5: differs by 0.5 > 0.01
        self.assertAlmostEqual(facts[a]["F1"], (6000.0 - 6002.0) / 50.0)
        self.assertFalse(facts[b]["disputed"])  # 04-06 file has no price: not evaluable, not disputed
        self.assertEqual({k: facts[c][k] for k in ("F1", "F2", "F3", "F4")},
                         {"F1": None, "F2": None, "F3": None, "F4": None})
        self.assertFalse(facts[c]["disputed"])

    def test_open_mismatch_flag(self):
        t = self.tmp.name
        day = "2026-04-06"
        raw_file(t, day, flat_day(6000.0), daily_stats={"o": 6000.5})
        self.assertTrue(m.day_facts(run_with([]), t)[day]["openMismatch"])
        raw_file(t, day, flat_day(6000.0), daily_stats={"o": 6000.005})
        self.assertFalse(m.day_facts(run_with([]), t)[day]["openMismatch"])
        raw_file(t, day, flat_day(6000.0))
        self.assertFalse(m.day_facts(run_with([]), t)[day]["openMismatch"])


# ---------------------------------------------------------------- task 2 fixtures

CUTS = {"F1": 1.0, "F2": (-1.0, 1.0), "F3": 1.0, "F4": 0.1}


def record(period="dev", F1=0.0, F2=0.0, F3=0.0, F4=0.0, disputed=False):
    return {"period": period, "F1": F1, "F2": F2, "F3": F3, "F4": F4, "disputed": disputed, "openMismatch": False}


def h_unit(day, side, breached, period="dev", dist=50.0, complete=True, near60=False):
    return {"date": day, "period": period, "side": side, "complete": complete, "breached": breached,
            "minDistPts": dist, "near60": near60}


def dev_day(i):
    from datetime import date, timedelta
    return (date(2026, 4, 1) + timedelta(days=i)).isoformat()


def ref_day(i):
    from datetime import date, timedelta
    return (date(2026, 9, 1) + timedelta(days=i)).isoformat()


def scenario(days):
    """days: (date, period, flagged, (call breach, put breach), (v3 breached, v3 near60), disputed) -> K1-vix inputs."""
    facts, h, v3 = {}, [], []
    for day, period, flagged, (cb, pb), (vb, vn), disputed in days:
        facts[day] = record(period, F4=0.5 if flagged else 0.0, disputed=disputed)
        dist = 10.0 if flagged else 50.0
        h += [h_unit(day, "CALL", cb, period, dist), h_unit(day, "PUT", pb, period, dist)]
        v3.append(h_unit(day, "CALL", vb, period, dist, near60=vn))
    return facts, h, v3


def stats(fd=12, ft=8, flagged=((6, 12), (3, 6), (3, 6)), unflagged=((2, 24), (1, 12), (1, 12)), med=(10.0, 50.0),
          v3_breach=((3, 12), (1, 20)), v3_near=((4, 12), (2, 20))):
    groups = lambda t: dict(zip(("ALL", "CALL", "PUT"), t))
    return {"flagged_dates": fd, "evaluable_dates": fd + 24, "not_evaluable_dates": 0, "flagged_trades": ft,
            "h": {"flagged": groups(flagged), "unflagged": groups(unflagged)},
            "h_median_pts": {"flagged": med[0], "unflagged": med[1]},
            "v3": {"flagged": {"breach": v3_breach[0], "near60": v3_near[0]},
                   "other": {"breach": v3_breach[1], "near60": v3_near[1]}}}


class CutsFlagsTest(unittest.TestCase):

    def test_cuts_development_only(self):
        facts = {}
        for i, v in enumerate((1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0)):
            facts[dev_day(i)] = record("dev", F1=-v, F2=v, F3=v, F4=v / 10)
        facts[dev_day(20)] = record("dev", F1=None, F2=None, F3=None, F4=None)
        for i in range(5):
            facts[ref_day(i)] = record("ref", F1=100.0, F2=-100.0, F3=100.0, F4=100.0)
        cuts = m.cuts_of(facts)
        self.assertEqual(cuts["F2"], (3.0, 5.0))  # inclusive tercile boundaries of 1..7
        self.assertEqual(cuts["F1"], 5.0)  # upper cut of |F1|
        self.assertEqual(cuts["F3"], 5.0)
        self.assertAlmostEqual(cuts["F4"], 0.5)
        self.assertEqual(cuts["F2"], d10.tercile_cuts([1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0]))

    def test_flags_strict_and_missing(self):
        self.assertIs(m.flag("K1-gap", record(F1=-1.0), CUTS), False)  # equal to the cut
        self.assertIs(m.flag("K1-gap", record(F1=-1.5), CUTS), True)
        self.assertIsNone(m.flag("K1-gap", record(F1=None), CUTS))
        self.assertIs(m.flag("K1-range", record(F3=1.0), CUTS), False)
        self.assertIs(m.flag("K1-range", record(F3=1.01), CUTS), True)
        self.assertIs(m.flag("K1-vix", record(F4=0.1), CUTS), False)
        self.assertIsNone(m.flag("K1-vix", record(F4=None), CUTS))
        self.assertIs(m.flag("K2-call", record(F1=0.0, F2=2.0), CUTS), False)  # F1 = 0 is not up
        self.assertIs(m.flag("K2-call", record(F1=0.2, F2=2.0), CUTS), True)
        self.assertIs(m.flag("K2-call", record(F1=0.2, F2=1.0), CUTS), False)
        self.assertIsNone(m.flag("K2-call", record(F1=0.2, F2=None), CUTS))
        self.assertIsNone(m.flag("K2-call", record(F1=None, F2=2.0), CUTS))
        self.assertIs(m.flag("K2-put", record(F1=-0.2, F2=-1.0), CUTS), False)
        self.assertIs(m.flag("K2-put", record(F1=-0.2, F2=-1.5), CUTS), True)
        self.assertIs(m.flag("K2-put", record(F1=0.0, F2=-1.5), CUTS), False)
        self.assertIsNone(m.flag("K1-vix", record(F4=0.5), dict(CUTS, F4=None)))  # no cut: not evaluable

    def test_binding_counts_k2_vetoed_side_only(self):
        up = "2026-05-04"
        facts = {up: record(F1=1.5, F2=2.0, F3=0.0, F4=0.0), "2026-05-05": record(F1=0.0, F2=0.0, F4=None),
                 "2026-09-02": record("ref", F1=1.5, F2=2.0)}
        trades = [{"date": up, "side": "CALL"}, {"date": up, "side": "PUT"}, {"date": "2026-09-02", "side": "CALL"}]
        run = {"details": {"trades": trades, "trace": []}}
        b = m.binding_counts(run, facts, CUTS, "dev")
        self.assertEqual(set(b), {"K1-gap", "K1-range", "K1-vix", "K2-call", "K2-put"})
        self.assertEqual(b["K2-call"], (2, 1, 1))
        self.assertEqual(b["K1-gap"], (2, 1, 2))
        self.assertEqual(b["K2-put"], (2, 0, 0))
        self.assertEqual(b["K1-vix"], (1, 0, 0))
        self.assertEqual(m.binding_counts(run, facts, CUTS, "dev", exclude={up})["K1-gap"], (1, 0, 0))
        self.assertEqual(m.binding_counts(run, facts, CUTS, "ref")["K1-gap"], (1, 1, 1))


class SamplesTest(unittest.TestCase):

    def test_v3_units_keeps_1000_entries(self):
        with tempfile.TemporaryDirectory() as t:
            day = "2026-05-04"
            raw_file(t, day, flat_day(6000.0))
            base = {"date": day, "entryTime": "10:00:00", "side": "CALL", "shortStrike": 6050.0,
                    "longStrike": 6060.0, "spxAtEntry": 6000.0, "entryEmPts": 30.0}
            trades = [dict(base, entryFacts={"spx": 6000.0, "vix": 20.0}),  # no realizedVsImplied30m
                      dict(base, side="PUT", shortStrike=5950.0, entryFacts={"spx": 6000.0}),  # no VIX
                      dict(base, date="2026-03-31", entryFacts={"spx": 6000.0, "vix": 20.0})]  # outside
            units, exclusions = m.v3_units({"details": {"trades": trades, "trace": []}}, t)
            self.assertEqual(len(units), 2)
            call, put = units
            self.assertEqual((call["date"], call["period"], call["side"]), (day, "dev", "CALL"))
            self.assertIs(call["complete"], True)
            self.assertIs(call["breached"], False)
            self.assertEqual(call["minDistPts"], 49.0)
            self.assertIs(call["near60"], False)
            self.assertIs(put["complete"], True)
            self.assertIs(put["breached"], False)
            self.assertIsNone(put["near60"])
            self.assertEqual(sum(exclusions.values()), 1)

    def test_k1_stats_excludes_not_evaluable(self):
        a, b, c = "2026-05-04", "2026-05-05", "2026-05-06"
        facts = {a: record(F4=0.5), b: record(F4=0.0), c: record(F4=None), "2026-09-01": record("ref", F4=0.5)}
        h = [h_unit(a, "CALL", True, dist=5.0), h_unit(a, "PUT", False, dist=7.0),
             h_unit(a, "PUT", None, dist=1.0, complete=False),
             h_unit(b, "CALL", False, dist=40.0), h_unit(b, "PUT", False, dist=60.0),
             h_unit(c, "CALL", True, dist=0.0), h_unit(c, "PUT", True, dist=0.0),
             h_unit("2026-09-01", "CALL", True, "ref")]
        v3 = [h_unit(a, "CALL", True, near60=True), h_unit(b, "PUT", False, near60=None),
              h_unit(b, "CALL", False, near60=False), h_unit(c, "CALL", True, near60=True)]
        s = m.k1_stats("K1-vix", h, v3, facts, CUTS, "dev")
        self.assertEqual((s["flagged_dates"], s["evaluable_dates"], s["not_evaluable_dates"], s["flagged_trades"]),
                         (1, 2, 1, 1))
        self.assertEqual(s["h"]["flagged"], {"ALL": (1, 2), "CALL": (1, 1), "PUT": (0, 1)})
        self.assertEqual(s["h"]["unflagged"], {"ALL": (0, 2), "CALL": (0, 1), "PUT": (0, 1)})
        self.assertEqual(s["h_median_pts"], {"flagged": 6.0, "unflagged": 50.0})
        self.assertEqual(s["v3"]["flagged"], {"breach": (1, 1), "near60": (1, 1)})
        self.assertEqual(s["v3"]["other"], {"breach": (0, 2), "near60": (0, 1)})
        # counts of all and incomplete units (incomplete: not in the breach rate / no near60 value)
        self.assertEqual(s["h_units"]["flagged"], {"ALL": (3, 1), "CALL": (1, 0), "PUT": (2, 1)})
        self.assertEqual(s["h_units"]["unflagged"], {"ALL": (2, 0), "CALL": (1, 0), "PUT": (1, 0)})
        self.assertEqual(s["v3_units"]["flagged"], {"units": 1, "noBreach": 0, "noNear60": 0})
        self.assertEqual(s["v3_units"]["other"], {"units": 2, "noBreach": 0, "noNear60": 1})
        s = m.k1_stats("K1-vix", h, v3, facts, CUTS, "dev", exclude={a})
        self.assertEqual((s["flagged_dates"], s["flagged_trades"]), (0, 0))
        self.assertEqual(s["h"]["flagged"]["ALL"], (0, 0))
        self.assertIsNone(s["h_median_pts"]["flagged"])
        self.assertEqual(s["h_units"]["flagged"]["ALL"], (0, 0))

    def test_k1_stats_counts_breached_not_bool_as_incomplete(self):
        a, b = "2026-05-04", "2026-05-05"
        facts = {a: record(F4=0.5), b: record(F4=0.0)}
        h = [h_unit(a, "CALL", None), h_unit(a, "PUT", "yes"), h_unit(a, "PUT", True, complete="true"),
             h_unit(b, "CALL", False), h_unit(b, "PUT", None, complete=False)]
        v3 = [h_unit(a, "CALL", None, near60=None), h_unit(a, "PUT", True, near60=True),
              h_unit(b, "CALL", True, complete=False, near60=None), h_unit(b, "PUT", False, near60=False)]
        s = m.k1_stats("K1-vix", h, v3, facts, CUTS, "dev")
        self.assertEqual(s["h"]["flagged"]["ALL"], (0, 0))
        self.assertEqual(s["h_units"]["flagged"], {"ALL": (3, 3), "CALL": (1, 1), "PUT": (2, 2)})
        self.assertEqual(s["h_units"]["unflagged"], {"ALL": (2, 1), "CALL": (1, 0), "PUT": (1, 1)})
        self.assertEqual(s["v3_units"]["flagged"], {"units": 2, "noBreach": 1, "noNear60": 1})
        self.assertEqual(s["v3_units"]["other"], {"units": 2, "noBreach": 1, "noNear60": 1})
        # the rates and the classification ignore the counts
        self.assertEqual(s["v3"]["flagged"], {"breach": (1, 1), "near60": (1, 1)})


class ClassifyTest(unittest.TestCase):

    def test_classify_order(self):
        self.assertEqual(m.classify_k1(stats(fd=11))[0], "INSUFFICIENT")
        self.assertEqual(m.classify_k1(stats(ft=7))[0], "INSUFFICIENT")
        self.assertEqual(m.classify_k1(stats(flagged=((2, 24), (1, 12), (1, 12))))[0], "NOT SUPPORTED")
        self.assertEqual(m.classify_k1(stats())[0], "SUPPORTED")
        result, reason = m.classify_k1(stats(flagged=((3, 24), (2, 12), (1, 12))))  # 3/24 < 2 x 2/24
        self.assertEqual(result, "INCONCLUSIVE")
        self.assertIn("A1", reason)
        result, reason = m.classify_k1(stats(flagged=((6, 12), (6, 6), (0, 6))))  # PUT 0 < 1/12
        self.assertEqual(result, "INCONCLUSIVE")
        self.assertIn("A1", reason)
        self.assertIn("PUT", reason)
        result, reason = m.classify_k1(stats(med=(50.0, 50.0)))
        self.assertEqual(result, "INCONCLUSIVE")
        self.assertIn("A2", reason)
        result, reason = m.classify_k1(stats(v3_breach=((1, 20), (1, 20))))
        self.assertEqual(result, "INCONCLUSIVE")
        self.assertIn("A3", reason)
        result, reason = m.classify_k1(stats(v3_near=((1, 20), (2, 20))))
        self.assertEqual(result, "INCONCLUSIVE")
        self.assertIn("A3", reason)

    def test_classify_unflagged_zero(self):
        zero = ((0, 24), (0, 12), (0, 12))
        self.assertEqual(m.classify_k1(stats(flagged=((2, 12), (1, 6), (1, 6)), unflagged=zero))[0], "INCONCLUSIVE")
        self.assertEqual(m.classify_k1(stats(flagged=((3, 12), (2, 6), (1, 6)), unflagged=zero))[0], "SUPPORTED")

    def test_classify_undefined_rates(self):
        self.assertEqual(m.classify_k1(stats(flagged=((0, 0), (0, 0), (0, 0))))[0], "INSUFFICIENT")
        self.assertEqual(m.classify_k1(stats(unflagged=((0, 0), (0, 0), (0, 0))))[0], "INSUFFICIENT")
        self.assertEqual(m.classify_k1(stats(unflagged=((1, 12), (1, 12), (0, 0))))[0], "INCONCLUSIVE")
        self.assertEqual(m.classify_k1(stats(v3_near=((0, 0), (2, 20))))[0], "INCONCLUSIVE")
        self.assertEqual(m.classify_k1(stats(v3_breach=((3, 12), (0, 0))))[0], "INCONCLUSIVE")
        self.assertEqual(m.classify_k1(stats(med=(None, 50.0)))[0], "INCONCLUSIVE")

    def test_risk_difference_exact(self):
        from fractions import Fraction
        self.assertEqual(m.risk_difference(stats()), Fraction(6, 12) - Fraction(2, 24))

    def test_select_rank_and_ties(self):
        big, small = stats(flagged=((8, 12), (4, 6), (4, 6))), stats()
        self.assertEqual(m.select({"K1-gap": big, "K1-vix": small, "K1-range": small}), "K1-gap")
        self.assertEqual(m.select({"K1-gap": small, "K1-vix": small, "K1-range": small}), "K1-vix")
        self.assertEqual(m.select({"K1-gap": small, "K1-range": small}), "K1-range")
        self.assertEqual(m.select({"K1-gap": big, "K1-vix": stats(fd=11)}), "K1-gap")  # vix not SUPPORTED
        self.assertIsNone(m.select({"K1-gap": stats(fd=11), "K1-vix": stats(med=(50.0, 50.0))}))

    def test_reference_check_rows(self):
        self.assertEqual(m.reference_check(stats(fd=5))[0], "DEVELOPMENT ONLY")
        self.assertEqual(m.reference_check(stats(fd=6, unflagged=((0, 0), (0, 0), (0, 0))))[0], "INSUFFICIENT")
        self.assertEqual(m.reference_check(stats(fd=6, flagged=((0, 0), (0, 0), (0, 0))))[0], "INSUFFICIENT")
        self.assertEqual(m.reference_check(stats(fd=6, ft=0))[0], "PASS")
        self.assertEqual(m.reference_check(stats(fd=6, flagged=((2, 24), (1, 12), (1, 12))))[0], "FAIL")


class SensitivityTest(unittest.TestCase):

    def base_days(self, dev_disputed_breach=False, ref_disputed_breach=False):
        days = []
        # development: 13 flagged dates (both sides breach), 12 unflagged (one call breach)
        for i in range(13):
            v3 = (dev_disputed_breach and i == 0, True) if dev_disputed_breach else (True, True)
            days.append((dev_day(i), "dev", True, (True, True), v3, i == 0))
        for i in range(12):
            days.append((dev_day(20 + i), "dev", False, (i == 0, False), (False, False), False))
        # reference: 7 flagged, 7 unflagged
        for i in range(7):
            h = (ref_disputed_breach and i == 0, False) if ref_disputed_breach else (True, False)
            days.append((ref_day(i), "ref", True, h, (False, False), i == 0))
        for i in range(7):
            days.append((ref_day(20 + i), "ref", False, (False, False), (False, False), False))
        return scenario(days)

    def test_sensitivity_requires_both(self):
        facts, h, v3 = self.base_days()
        self.assertEqual(m.sensitivity("K1-vix", h, v3, facts, CUTS)[0], True)
        # the only flagged v3 breach is on the disputed date: removing it fails A3 (INCONCLUSIVE)
        facts, h, v3 = self.base_days(dev_disputed_breach=True)
        self.assertEqual(m.classify_k1(m.k1_stats("K1-vix", h, v3, facts, CUTS, "dev"))[0], "SUPPORTED")
        passed, reason = m.sensitivity("K1-vix", h, v3, facts, CUTS)
        self.assertIs(passed, False)
        self.assertIn("INCONCLUSIVE", reason)
        # the only flagged reference breach is on the disputed date: removing it gives equal rates (FAIL)
        facts, h, v3 = self.base_days(ref_disputed_breach=True)
        self.assertEqual(m.reference_check(m.k1_stats("K1-vix", h, v3, facts, CUTS, "ref"))[0], "PASS")
        passed, reason = m.sensitivity("K1-vix", h, v3, facts, CUTS)
        self.assertIs(passed, False)
        self.assertIn("FAIL", reason)

    def test_sensitivity_keeps_cuts(self):
        facts, h, v3 = self.base_days()

        def boom(*args, **kwargs):
            raise AssertionError("cuts recomputed")

        originals = m.cuts_of, d10.tercile_cuts
        m.cuts_of, d10.tercile_cuts = boom, boom
        try:
            passed, _ = m.sensitivity("K1-vix", h, v3, facts, CUTS)
        finally:
            m.cuts_of, d10.tercile_cuts = originals
        self.assertIs(passed, True)
        # a cut above every flagged value: nothing is flagged, so it cannot pass
        self.assertIs(m.sensitivity("K1-vix", h, v3, facts, dict(CUTS, F4=0.9))[0], False)


# ---------------------------------------------------------------- task 3: analyse, render, CLI

def ten_row(day, candidates=True):
    row = trace_row(day)
    if candidates:
        row["candidates"] = {"call": {"shortStrike": 6050.0}, "put": {"shortStrike": 5950.0}}
    return row


def preview_fixture(directory):
    """Raw files and a run for day_facts (real reads, no candles needed in preview)."""
    days = [dev_day(i) for i in range(5, 12)] + [ref_day(i) for i in range(1, 4)]
    rows, trades = [], []
    for k, day in enumerate(days):
        if _weekday(day) >= 5:
            continue
        raw_file(directory, day, with_close(flat_day(6000.0), "09:55", 6000.0 + k * 3),
                 market_summary=summary(f"{day}T08:00:00-04:00", close=6000.0 - k, high=6010.0 + k,
                                        vix=20.0 - k * 0.3))
        rows.append(ten_row(day, candidates=k % 3 != 0))
        trades.append({"date": day, "side": "CALL" if k % 2 else "PUT", "entryTime": "10:00:00"})
    return {"runId": "run-p", "details": {"trades": trades, "trace": rows}}


def _weekday(day):
    from datetime import date
    return date.fromisoformat(day).weekday()


def patch_expected(test, run, facts, cuts):
    """Set the expected-count constants to the fixture's own values."""
    binding = m.binding_counts(run, facts, cuts, "dev")
    disputed = {d for d, r in facts.items() if r["disputed"]}
    for name, value in (("EXPECTED_COVERAGE", m.coverage(facts)), ("EXPECTED_DEV_BINDING", binding),
                        ("EXPECTED_DISPUTED", disputed)):
        original = getattr(m, name)
        setattr(m, name, value)
        test.addCleanup(setattr, m, name, original)


def measured_trade(directory, day, side, spx=6000.0, vix=20.0):
    """A trade on a flat raw day whose stored fixed-horizon measures equal the D012 port's (the file is written)."""
    candles = flat_day(spx)
    raw_file(directory, day, candles)
    short = spx + 50.0 if side == "CALL" else spx - 50.0
    mm = d10.d12.measures(candles, "10:00:00", side, short, spx, vix)
    return {"date": day, "side": side, "entryTime": "10:00:00", "shortStrike": short, "spxAtEntry": spx,
            "vixAtEntry": vix, "entryFacts": {"spx": spx, "vix": vix}, "entryEmPts": mm["emPts"],
            "distanceAt30mEm": mm["d30"], "distanceAt60mEm": mm["d60"], "distanceAt120mEm": mm["d120"],
            "closeDistanceEm": mm["close"], "closeDistancePts": mm["closePts"], "closeOtm": not mm["itmClose"]}


def full_fixture(test, extra_supported=True):
    """A patched full run: K1-vix (and K1-range when extra_supported) SUPPORTED in development and PASS on the
    reference; K1-gap and K2 never flagged. Facts, cuts, H and V3 are injected; no candle is read."""
    days = []
    for i in range(13):
        days.append((dev_day(i), "dev", True, (True, True), (True, True), i == 0))
    for i in range(12):
        days.append((dev_day(20 + i), "dev", False, (i == 0, False), (False, False), False))
    for i in range(7):
        days.append((ref_day(i), "ref", True, (True, False), (False, False), i == 0))
    for i in range(7):
        days.append((ref_day(20 + i), "ref", False, (False, False), (False, False), False))
    facts, h, v3 = scenario(days)
    for r in facts.values():
        r["F3"] = 1.5 if extra_supported and r["F4"] > 0.1 else 0.0
    for u in h + v3:
        u["minDistEm"] = u["minDistPts"] / 30.0
    run = {"runId": "run-f", "strategy": {"settings": {"exitBy": "15:45"}},
           "manifest": {"assumptions": {"pricing": {"time": {"expiration": "16:00"}}}},
           "details": {"trades": [measured_trade(test.tmp.name, u["date"], u["side"]) for u in v3],
                       "trace": [ten_row(d) for d in facts]}}
    patches = {(m, "day_facts"): lambda run, raw_dir: facts, (m, "cuts_of"): lambda f: dict(CUTS),
               (d10, "s3_units"): lambda run, raw_dir: (list(h), {}),
               (m, "v3_units"): lambda run, raw_dir: (list(v3), {}),
               (d10, "parity_problems"): lambda run, raw_dir: []}
    for (module, name), fn in patches.items():
        original = getattr(module, name)
        setattr(module, name, fn)
        test.addCleanup(setattr, module, name, original)
    patch_expected(test, run, facts, CUTS)
    return run, facts, h, v3


RESULT_KEYS = ("stageA",)


class AnalyseTest(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def test_preview_reads_no_outcomes(self):
        t = self.tmp.name
        run = preview_fixture(t)
        facts = m.day_facts(run, t)
        patch_expected(self, run, facts, m.cuts_of(facts))

        def forbidden(*args, **kwargs):
            raise AssertionError("an outcome input was read in preview")

        for module, name in ((d10, "load_candles"), (d10, "s3_units"), (m, "v3_units"), (d10, "parity_problems"),
                             (d10.d12, "parity_problems"), (d10.d12, "load_candles"), (d10, "full_horizon"), (d10, "measures"), (m, "k1_stats"), (m, "classify_k1"),
                             (m, "select"), (m, "reference_check"), (m, "sensitivity")):
            original = getattr(module, name)
            setattr(module, name, forbidden)
            self.addCleanup(setattr, module, name, original)
        report = m.analyse(run, t, preview=True)
        self.assertTrue(report["ok"], report["checks"])
        self.assertEqual(report["coverage"], m.coverage(facts))
        self.assertEqual(report["binding"], m.EXPECTED_DEV_BINDING)
        self.assertIn("hDates", report)
        self.assertNotIn("stageA", report)
        text = repr(report)
        for word in ("rate", "SUPPORTED", "INCONCLUSIVE", "winner", "breach", "median", "ADVANCE"):
            self.assertNotIn(word, text)
        # flagged dates in H come from the trace: dates with both 10:00 candidates
        cuts = m.cuts_of(facts)
        with_both = {r["date"] for r in run["details"]["trace"] if r.get("candidates")}
        for v in m.VARIANTS:
            flagged = {d for d, r in facts.items() if r["period"] == "dev" and m.flag(v, r, cuts) is True}
            self.assertEqual(report["hDates"][v], len(flagged & with_both))
        rendered = m.render(report)
        self.assertIn("## Binding preview", rendered)
        self.assertNotIn("## Development statistics", rendered)
        self.assertNotIn("## Outcome", rendered)

    def test_render_reference_only_for_winner(self):
        run, facts, h, v3 = full_fixture(self)
        calls = []
        original = m.k1_stats

        def spy(variant, *args, **kwargs):
            calls.append((variant, args[4] if len(args) > 4 else kwargs.get("period")))
            return original(variant, *args, **kwargs)

        m.k1_stats = spy
        self.addCleanup(setattr, m, "k1_stats", original)
        report = m.analyse(run, self.tmp.name)
        self.assertTrue(report["ok"], report["checks"])
        a = report["stageA"]
        self.assertEqual([v for v in m.K1_VARIANTS if a["k1"][v]["classification"][0] == "SUPPORTED"],
                         ["K1-range", "K1-vix"])
        self.assertEqual(a["winner"], "K1-vix")  # an exact tie: TIE_ORDER
        self.assertTrue(all(v == "K1-vix" for v, p in calls if p == "ref"), calls)
        self.assertTrue(any(p == "ref" for _, p in calls))
        text = m.render(report)
        tail = text[text.index("## Reference check"):]
        self.assertIn("K1-vix", tail)
        self.assertNotIn("K1-range", tail)
        self.assertNotIn("K1-gap", tail)
        self.assertIn("ADVANCE K1-vix to the E013 design", text)
        for d in sorted(m.EXPECTED_DISPUTED):
            self.assertIn(d, text[text.index("## Sensitivity"):])

    def _development_only_patches(self, h, v3):
        """Outcome builders that build units only for the dates of the run they get, and record those dates;
        k1_stats raises on the reference period."""
        seen = []

        def from_run(units):
            def build(run, raw_dir):
                dates = {r["date"] for r in run["details"]["trace"]} | {t["date"] for t in run["details"]["trades"]}
                seen.extend(sorted(dates))
                return [u for u in units if u["date"] in dates], {}
            return build

        original_k1 = m.k1_stats

        def k1_dev_only(variant, *args, **kwargs):
            if (args[4] if len(args) > 4 else kwargs.get("period")) == "ref":
                raise AssertionError("a reference-period result was computed")
            return original_k1(variant, *args, **kwargs)

        for module, name, fn in ((d10, "s3_units", from_run(h)), (m, "v3_units", from_run(v3)),
                                 (m, "k1_stats", k1_dev_only)):
            original = getattr(module, name)
            setattr(module, name, fn)
            self.addCleanup(setattr, module, name, original)
        return seen

    def test_development_only_does_not_compute_reference(self):
        run, facts, h, v3 = full_fixture(self)
        seen = self._development_only_patches(h, v3)
        report = m.analyse(run, self.tmp.name, development_only=True)
        self.assertTrue(report["ok"], report["checks"])
        self.assertTrue(seen)
        self.assertTrue(all(d10.period_of(x) == "dev" for x in seen), seen)
        a = report["stageA"]
        self.assertEqual(a["winner"], "K1-vix")
        self.assertIsNone(a["reference"])
        self.assertIsNone(a["sensitivity"])
        self.assertEqual(a["outcome"], "DEVELOPMENT ONLY: K1-vix SUPPORTED in development; reference check not run "
                                       "(user decision)")

    def test_development_only_cli_with_winner(self):
        run, facts, h, v3 = full_fixture(self)
        self._development_only_patches(h, v3)
        run_file = Path(self.tmp.name, "run.json")
        run_file.write_text(json.dumps(run), encoding="utf-8")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = m.main(["--control", str(run_file), "--raw-dir", self.tmp.name, "--development-only"])
        text = out.getvalue()
        self.assertEqual(code, 0, text)
        self.assertIn("DEVELOPMENT ONLY: K1-vix SUPPORTED in development", text)
        self.assertIn("Not run: development-only mode", text)
        self.assertNotIn("## Sensitivity", text)
        self.assertNotIn("Reference check (K1-vix", text)

    def test_development_only_without_winner_same_outcome(self):
        run, facts, h, v3 = full_fixture(self, extra_supported=False)
        for u in h:
            u["breached"] = False
        self._development_only_patches(h, v3)
        report = m.analyse(run, self.tmp.name, development_only=True)
        self.assertIsNone(report["stageA"]["winner"])
        text = m.render(report)
        self.assertIn("NOTHING ADVANCES (no K1 variant is SUPPORTED in development)", text)
        self.assertNotIn("## Reference check", text)

    def test_no_winner_outcome_and_undefined_risk_difference(self):
        run, facts, h, v3 = full_fixture(self, extra_supported=False)
        # no breach anywhere among flagged H units: K1-vix NOT SUPPORTED; K1-range and K1-gap flag nothing
        for u in h:
            u["breached"] = False
        report = m.analyse(run, self.tmp.name)
        self.assertTrue(report["ok"], report["checks"])
        self.assertIsNone(report["stageA"]["winner"])
        text = m.render(report)
        self.assertIn("NOTHING ADVANCES (no K1 variant is SUPPORTED in development)", text)
        self.assertNotIn("## Reference check", text)
        self.assertIn("n/a", text)  # K1-gap's risk difference: no flagged H unit

    def test_render_sections(self):
        run, *_ = full_fixture(self)
        text = m.render(m.analyse(run, self.tmp.name, path="run.json"))
        order = ["## Inputs", "## Checks", "## Coverage", "Not-evaluable dates", "Disputed dates",
                 "## Binding preview", "## Development statistics", "## Selection", "## Reference check",
                 "## Sensitivity", "## Outcome"]
        positions = [text.index(s) for s in order]
        self.assertEqual(positions, sorted(positions))
        dev = text[text.index("## Development statistics"):text.index("## Selection")]
        for v in m.K1_VARIANTS:
            self.assertIn(f"### {v}", dev)
        self.assertEqual(dev.count("H breach rates (hypothetical"), 3)
        self.assertIn("Risk difference", dev)
        self.assertIn("Median minimum distance", dev)
        self.assertIn("Version 3", dev)
        self.assertIn("hypothetical", text[text.index("## Reference check"):])
        self.assertIn("run.json", text)

    def test_check_failures_hide_tables(self):
        run, *_ = full_fixture(self)
        m.EXPECTED_COVERAGE = {"dev": {"F1": 1, "F2": 1, "F3": 1, "F4": 1}, "ref": {"F1": 1, "F2": 1, "F3": 1, "F4": 1}}
        report = m.analyse(run, self.tmp.name)
        self.assertFalse(report["ok"])
        self.assertNotIn("stageA", report)
        self.assertNotIn("coverage", report)
        text = m.render(report)
        self.assertIn("FAIL", text)
        for s in ("## Coverage", "## Binding preview", "## Development statistics", "## Outcome"):
            self.assertNotIn(s, text)

    def test_parity_failure_hides_tables(self):
        run, *_ = full_fixture(self)
        d10.parity_problems = lambda run, raw_dir: ["2026-04-01 10:00:00 CALL: horizonBreached differs"]
        report = m.analyse(run, self.tmp.name)
        self.assertFalse(report["ok"])
        self.assertNotIn("stageA", report)
        self.assertNotIn("## Development statistics", m.render(report))

    def test_measures_parity_check(self):
        run, *_ = full_fixture(self)
        report = m.analyse(run, self.tmp.name)
        self.assertTrue(report["ok"], report["checks"])
        self.assertTrue(any("measures" in c[0] and c[1] == "PASS" for c in report["checks"]), report["checks"])
        # one stored measure differs from the D012 port: the check fails, no tables
        run["details"]["trades"][3]["distanceAt60mEm"] += 0.01
        report = m.analyse(run, self.tmp.name)
        self.assertFalse(report["ok"])
        failed = [c for c in report["checks"] if c[1] == "FAIL"]
        self.assertEqual(len(failed), 1, report["checks"])
        self.assertIn("measures", failed[0][0])
        self.assertIn("distanceAt60mEm", failed[0][2])
        self.assertNotIn("stageA", report)
        self.assertNotIn("## Development statistics", m.render(report))

    def test_reference_check_not_pass_outcome(self):
        run, facts, h, v3 = full_fixture(self, extra_supported=False)
        for u in h:
            if u["period"] == "ref":
                u["breached"] = False  # equal reference rates: FAIL
        report = m.analyse(run, self.tmp.name)
        self.assertTrue(report["ok"], report["checks"])
        a = report["stageA"]
        self.assertEqual(a["winner"], "K1-vix")
        self.assertEqual(a["reference"]["check"][0], "FAIL")
        self.assertIsNone(a["sensitivity"])
        self.assertEqual(a["outcome"], "NOTHING ADVANCES (reference check of K1-vix: FAIL, "
                                       "H flagged breach rate <= unflagged rate)")
        text = m.render(report)
        self.assertIn("Not run: the reference check did not pass.", text[text.index("## Sensitivity"):])
        self.assertIn(a["outcome"], text[text.index("## Outcome"):])

    def test_sensitivity_failure_outcome(self):
        run, facts, h, v3 = full_fixture(self, extra_supported=False)
        for u in h:
            if u["period"] == "ref" and u["date"] != ref_day(0):
                u["breached"] = False  # the only flagged reference breach is on the disputed date
        report = m.analyse(run, self.tmp.name)
        self.assertTrue(report["ok"], report["checks"])
        a = report["stageA"]
        self.assertEqual(a["reference"]["check"][0], "PASS")
        self.assertIs(a["sensitivity"]["passed"], False)
        self.assertTrue(a["outcome"].startswith("NOTHING ADVANCES (sensitivity of K1-vix failed: without 2 "
                                                "disputed dates"), a["outcome"])
        self.assertIn("reference FAIL", a["outcome"])
        text = m.render(report)
        self.assertIn("| FAIL |", text[text.index("## Sensitivity"):text.index("## Outcome")])
        self.assertIn(a["outcome"], text[text.index("## Outcome"):])

    def test_render_unit_counts(self):
        run, facts, h, v3 = full_fixture(self)
        h[0]["complete"], h[0]["breached"] = False, None  # dev_day(0) CALL, flagged
        v3[0]["near60"] = None
        report = m.analyse(run, self.tmp.name)
        self.assertTrue(report["ok"], report["checks"])
        text = m.render(report)
        dev = text[text.index("### K1-vix"):text.index("## Selection")]
        ref = text[text.index("## Reference check"):text.index("## Sensitivity")]
        for section in (dev, ref):
            self.assertIn("ALL units (incomplete)", section)
            self.assertIn("CALL units (incomplete)", section)
            self.assertIn("units without a complete path", section)
            self.assertIn("units without a near60 value", section)
        self.assertIn("| 26 (1) | 13 (1) | 13 (0) |", dev)  # flagged H: 13 dates x 2 sides
        self.assertIn("| flagged | 13/13 (1.000) | 12/12 (1.000) | 13 | 0 | 1 |", dev)  # V3: one without near60

    def test_preview_wording(self):
        import contextlib
        import io
        phrase = ("no outcome is computed; the raw files are read only for the session open, the 09:55 close and "
                  "the previous-session inputs")
        t = self.tmp.name
        run = preview_fixture(t)
        facts = m.day_facts(run, t)
        patch_expected(self, run, facts, m.cuts_of(facts))
        report = m.analyse(run, t, preview=True)
        texts = {"docstring": " ".join(m.__doc__.split()), "render": m.render(report),
                 "checks": repr([c for c in report["checks"] if c[1] == "SKIP"])}
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = m.main(["--help"])
        texts["help"] = " ".join(out.getvalue().split())
        self.assertEqual(code, 0)
        for name, text in texts.items():
            self.assertNotIn("candle file", text, name)
            self.assertIn(phrase, text, name)

    def test_h_dates_skips_rows_without_date_or_time(self):
        cands = {"call": {}, "put": {}}
        run = {"details": {"trace": [{"time": "10:00:00", "candidates": cands},
                                     {"date": dev_day(1), "candidates": cands},
                                     {"date": dev_day(2), "time": "10:00:00", "candidates": cands}]}}
        facts = {dev_day(1): record(F4=0.5), dev_day(2): record(F4=0.5)}
        self.assertEqual(m.h_dates(run, facts, CUTS)["K1-vix"], 1)

    def test_flagged_trades_check(self):
        run, facts, h, v3 = full_fixture(self)
        dropped = [u for u in v3 if u["date"] != dev_day(1)]  # one flagged development trade missing from V3
        m.v3_units = lambda run, raw_dir: (list(dropped), {})
        report = m.analyse(run, self.tmp.name)
        self.assertFalse(report["ok"])
        self.assertTrue(any("flagged" in c[0] and c[1] == "FAIL" for c in report["checks"]), report["checks"])
        self.assertNotIn("stageA", report)

    def test_k2_must_be_insufficient(self):
        run, facts, *_ = full_fixture(self)
        for name in ("MIN_FLAGGED_DATES", "MIN_FLAGGED_TRADES"):
            self.addCleanup(setattr, m, name, getattr(m, name))
            setattr(m, name, 0)
        report = m.analyse(run, self.tmp.name)
        self.assertFalse(report["ok"])
        self.assertTrue(any("K2" in c[0] and c[1] == "FAIL" for c in report["checks"]), report["checks"])

    def test_read_guard_fails_check(self):
        run, *_ = full_fixture(self)

        def guard(run, raw_dir):
            raise d10.ReadGuardError("2026-11-25 is after 2026-11-24")

        m.v3_units = guard
        report = m.analyse(run, self.tmp.name)
        self.assertFalse(report["ok"])
        self.assertTrue(any(c[1] == "FAIL" and "2026-11-25" in c[2] for c in report["checks"]), report["checks"])
        self.assertNotIn("stageA", report)

    def test_cli_exit_codes(self):
        import contextlib
        import io
        run, *_ = full_fixture(self)
        t = self.tmp.name
        run_file = Path(t, "run.json")

        def cli(*argv):
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                code = m.main(list(argv))
            return code, out.getvalue(), err.getvalue()

        def write(content):
            run_file.write_text(json.dumps(content), encoding="utf-8")

        write(run)
        code, out, _ = cli("--control", str(run_file), "--raw-dir", t)
        self.assertEqual(code, 0)
        self.assertIn("## Outcome", out)
        code, out, _ = cli("--control", str(run_file), "--raw-dir", t, "--preview")
        self.assertEqual(code, 0)
        self.assertNotIn("## Outcome", out)
        # a failed check: exit 1, no tables
        saved = m.EXPECTED_DISPUTED
        m.EXPECTED_DISPUTED = {"2026-04-02"}
        code, out, _ = cli("--control", str(run_file), "--raw-dir", t)
        m.EXPECTED_DISPUTED = saved
        self.assertEqual(code, 1)
        self.assertNotIn("## Coverage", out)
        # a trade after 2026-11-24 would need a later file: exit 1
        late = json.loads(json.dumps(run))
        late["details"]["trades"].append({"date": "2026-11-25", "side": "CALL", "entryTime": "10:00:00"})
        write(late)
        d10.READ_DATES.clear()
        code, out, _ = cli("--control", str(run_file), "--raw-dir", t)
        self.assertEqual(code, 1)
        self.assertIn("2026-11-25", out)
        self.assertNotIn("## Coverage", out)
        self.assertTrue(all(day <= d10.LAST_DATA_DATE for day in d10.READ_DATES))
        # usage, IO and malformed-control errors: exit 2
        write(run)
        self.assertEqual(cli()[0], 2)
        self.assertEqual(cli("--control", str(run_file))[0], 2)
        self.assertEqual(cli("--control", str(run_file), "--raw-dir", str(Path(t, "nope")))[0], 2)
        self.assertEqual(cli("--control", str(Path(t, "missing.json")), "--raw-dir", t)[0], 2)
        for bad in ({"runId": "x"}, [], {"details": {"trades": "x", "trace": []}}, "text"):
            write(bad)
            code, out, err = cli("--control", str(run_file), "--raw-dir", t)
            self.assertEqual(code, 2, bad)
            self.assertIn("error", err)

    def test_cli_preview_on_raw_files(self):
        import contextlib
        import io
        t = self.tmp.name
        run = preview_fixture(t)
        facts = m.day_facts(run, t)
        patch_expected(self, run, facts, m.cuts_of(facts))
        run_file = Path(t, "control.json")
        run_file.write_text(json.dumps(run), encoding="utf-8")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = m.main(["--control", str(run_file), "--raw-dir", t, "--preview"])
        self.assertEqual(code, 0, out.getvalue())
        self.assertIn("## Binding preview", out.getvalue())


if __name__ == "__main__":
    unittest.main()
