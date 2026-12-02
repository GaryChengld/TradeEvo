import importlib.util
import json
import math
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SCRIPT = Path(__file__).parent / "d010-realized-volatility.py"


def load_module():
    spec = importlib.util.spec_from_file_location("d010_realized_volatility", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


d = load_module()


def label(minute):
    return f"{minute // 60:02d}:{minute % 60:02d}"


def flat_day(price=6000.0, start=9 * 60 + 30, end=16 * 60):
    """Valid 5-minute bars at a constant close, labels start..end."""
    return [(label(m), price + 1, price - 1, price) for m in range(start, end + 1, 5)]


def with_bar(candles, at, high, low, close):
    return [(t, high, low, close) if t == at else (t, h, l, c) for t, h, l, c in candles]


def with_close(candles, at, close):
    return with_bar(candles, at, close + 1, close - 1, close)


def raw_file(directory, day, candles):
    content = {"market_data": {"spx": {"candles_5m": [
        {"t": t, "o": c, "h": h, "l": l, "c": c, "vwap": c} for t, h, l, c in candles]}}}
    Path(directory, f"{day}.json").write_text(json.dumps(content), encoding="utf-8")


def run_with(trades, trace=None, run_id="run-1"):
    return {"runId": run_id, "strategy": {"settings": {"exitBy": "15:45"}},
            "manifest": {"assumptions": {"pricing": {"time": {"open": "09:30", "expiration": "16:00"}}}},
            "details": {"trades": trades, "trace": trace or []}}


KEYS = (("horizonExpectedBars", "expectedBars"), ("horizonObservedBars", "observedBars"),
        ("horizonComplete", "complete"), ("horizonBreached", "breached"), ("horizonMinDistancePts", "minDistPts"),
        ("horizonMinDistanceEm", "minDistEm"), ("horizonMaePts", "maePts"), ("horizonMaeEm", "maeEm"),
        ("horizonMfePts", "mfePts"), ("horizonMfeEm", "mfeEm"), ("nearShortBarCount", "nearBars"))


def engine_trade(candles, day, time, side, short, spx, em):
    """A trade as the engine would write it, from the port."""
    h = d.full_horizon(candles, time, side, short, spx, em)
    t = {"date": day, "entryTime": time, "side": side, "shortStrike": short, "spxAtEntry": spx, "entryEmPts": em}
    t.update({run_key: h[key] for run_key, key in KEYS})
    return t


class FullHorizonTest(unittest.TestCase):

    def test_full_horizon_complete_path(self):
        candles = with_bar(flat_day(6000.0), "11:00", 6020.0, 5990.0, 6000.0)
        h = d.full_horizon(candles, "10:00:00", "CALL", 6030.0, 6000.0, 50.0)
        self.assertEqual(h["expectedBars"], 69)  # 10:00..15:40 (D015: the bar starting at entry is included)
        self.assertEqual(h["observedBars"], 69)
        self.assertTrue(h["complete"])
        self.assertIs(h["breached"], False)
        self.assertEqual(h["minDistPts"], 10.0)
        self.assertEqual(h["minDistEm"], 0.2)
        self.assertEqual(h["maePts"], 20.0)
        self.assertEqual(h["maeEm"], 0.4)
        self.assertEqual(h["mfePts"], 10.0)
        self.assertEqual(h["mfeEm"], 0.2)
        self.assertEqual(h["nearBars"], 1)  # only 11:00 is within 0.25 EM = 12.5 points
        put = d.full_horizon(candles, "10:00", "PUT", 5970.0, 6000.0, 50.0)
        self.assertEqual(put["minDistPts"], 5990.0 - 5970.0)
        self.assertEqual(put["maePts"], 10.0)
        self.assertEqual(put["mfePts"], 20.0)
        self.assertEqual(put["nearBars"], 0)
        touched = d.full_horizon(with_bar(candles, "12:00", 6030.0, 5999.0, 6000.0), "10:00", "CALL", 6030.0,
                                 6000.0, 50.0)
        self.assertIs(touched["breached"], True)
        self.assertEqual(touched["minDistPts"], 0.0)
        # the bar before entry and the bar after exitBy - 5 are not observed
        edge = with_bar(with_bar(candles, "09:55", 6100.0, 5900.0, 6000.0), "15:45", 6100.0, 5900.0, 6000.0)
        self.assertEqual(d.full_horizon(edge, "10:00", "CALL", 6030.0, 6000.0, 50.0)["observedBars"], 69)

    def test_full_horizon_incomplete_path(self):
        candles = with_bar(flat_day(6000.0), "11:00", 5990.0, 6010.0, 6000.0)  # high < low: invalid
        h = d.full_horizon(candles, "10:00", "CALL", 6030.0, 6000.0, 50.0)
        self.assertEqual((h["expectedBars"], h["observedBars"]), (69, 68))
        self.assertFalse(h["complete"])
        self.assertIsNone(h["breached"])
        self.assertEqual(h["minDistPts"], 29.0)  # over the observed bars only
        self.assertEqual(h["maePts"], 1.0)
        self.assertEqual(h["mfePts"], 1.0)
        touched = with_bar(candles, "12:00", 6031.0, 5999.0, 6000.0)
        self.assertIs(d.full_horizon(touched, "10:00", "CALL", 6030.0, 6000.0, 50.0)["breached"], True)
        # a missing bar is incomplete too
        gap = [c for c in flat_day(6000.0) if c[0] != "11:00"]
        self.assertFalse(d.full_horizon(gap, "10:00", "CALL", 6030.0, 6000.0, 50.0)["complete"])

    # ---- D015 shared acceptance cases (the same cases are in HorizonTest.java)

    def _call(self, entry, candles):
        return d.full_horizon(candles, entry, "CALL", 6050.0, 6000.0, 20.0)

    def _day(self):
        return [(label(m), 6010.0, 5990.0, 6000.0) for m in range(570, 956, 5)]  # 09:30..15:55

    def _summary(self, h):
        return h["expectedBars"], h["observedBars"], h["complete"], h["breached"]

    def test_first_bar_after_entry_is_in_the_horizon(self):
        self.assertEqual(self._summary(self._call("10:00", self._day())), (69, 69, True, False))

    def test_off_grid_entry_starts_at_next_grid_point(self):
        self.assertEqual(self._summary(self._call("10:02", self._day())), (68, 68, True, False))

    def test_missing_first_bar_makes_horizon_incomplete(self):
        day = [c for c in self._day() if c[0] != "10:00"]
        self.assertEqual(self._summary(self._call("10:00", day)), (69, 68, False, None))

    def test_breach_only_in_first_bar_is_a_breach(self):
        day = with_bar(self._day(), "10:00", 6050.0, 5990.0, 6000.0)
        self.assertEqual(self._summary(self._call("10:00", day)), (69, 69, True, True))

    def test_entry_at_last_label_has_one_bar(self):
        self.assertEqual(self._summary(self._call("15:40:00", self._day())), (1, 1, True, False))

    def test_entry_just_after_last_label_has_no_bar(self):
        h = self._call("15:40:01", self._day())
        self.assertEqual(self._summary(h), (0, 0, False, None))
        self.assertIsNone(h["maePts"])

    def test_entry_with_seconds_skips_straddling_bar(self):
        self.assertEqual(self._summary(self._call("10:00:30", self._day())), (68, 68, True, False))

    def test_first_label_rounds_up(self):
        self.assertEqual([d.first_label(x) for x in ("10:00", "10:00:00", "10:00:30", "10:02", "15:40:01")],
                         [600, 600, 605, 605, 945])

    def test_full_horizon_no_observed_bar(self):
        h = d.full_horizon(flat_day(6000.0), "15:40:01", "CALL", 6030.0, 6000.0, 50.0)
        self.assertEqual((h["expectedBars"], h["observedBars"]), (0, 0))
        self.assertFalse(h["complete"])
        for key in ("breached", "minDistPts", "minDistEm", "maePts", "maeEm", "mfePts", "mfeEm", "nearBars"):
            self.assertIsNone(h[key], key)

    def test_full_horizon_em_unusable(self):
        for em in (0.0, -1.0, float("nan"), float("inf")):
            h = d.full_horizon(flat_day(6000.0), "10:00", "CALL", 6030.0, 6000.0, em)
            self.assertEqual(h["minDistPts"], 29.0)
            for key in ("minDistEm", "maeEm", "mfeEm", "nearBars"):
                self.assertIsNone(h[key], key)


def path_day(closes, start="10:05"):
    """Flat day with the given closes from start, 5 minutes apart."""
    candles = flat_day(6000.0)
    m = d._minute(start)
    for i, c in enumerate(closes):
        candles = with_close(candles, label(m + 5 * i), c)
    return candles


CLOSES = [6000.0, 6003.0, 5998.0, 6004.0, 6001.0, 6006.0, 6002.0]  # 10:05..10:35


def reference_vol(closes):
    return math.sqrt(sum(math.log(b / a) ** 2 for a, b in zip(closes, closes[1:])))


class RvRatioTest(unittest.TestCase):

    def test_rv_ratio_formula(self):
        vol, ratio = d.rv_ratio(path_day(CLOSES), "10:40:00", 20.0, 30)
        expected = reference_vol(CLOSES)
        self.assertAlmostEqual(vol, expected, places=15)
        self.assertAlmostEqual(ratio, expected / (0.20 * math.sqrt(30 / (252 * 390))), places=12)
        vol, ratio = d.rv_ratio(path_day(CLOSES), "10:40", None, 30)
        self.assertAlmostEqual(vol, expected, places=15)
        self.assertIsNone(ratio)
        self.assertIsNone(d.rv_ratio(path_day(CLOSES), "10:40", 0.0, 30)[1])
        self.assertIsNone(d.rv_ratio(path_day(CLOSES), "10:40", -3.0, 30)[1])

    def test_rv_ratio_missing_bar(self):
        gap = [c for c in path_day(CLOSES) if c[0] != "10:20"]
        self.assertEqual(d.rv_ratio(gap, "10:40", 20.0, 30), (None, None))
        invalid = with_bar(path_day(CLOSES), "10:20", 5990.0, 6010.0, 6000.0)
        self.assertEqual(d.rv_ratio(invalid, "10:40", 20.0, 30), (None, None))
        # the last visible bar must be valid
        last_bad = with_bar(path_day(CLOSES), "10:35", 5990.0, 6010.0, 6000.0)
        self.assertEqual(d.rv_ratio(last_bad, "10:40", 20.0, 30), (None, None))
        self.assertEqual(d.rv_ratio(path_day(CLOSES), "09:30", 20.0, 30), (None, None))
        self.assertEqual(d.rv_ratio([], "10:40", 20.0, 30), (None, None))

    def test_rv_ratio_uses_candle_delay(self):
        candles = with_close(path_day(CLOSES), "10:40", 6050.0)
        at_1035 = d.rv_ratio(candles, "10:35", 20.0, 30)  # visible: label <= 10:30, closes 10:00..10:30
        window = [6000.0] + CLOSES[:-1]
        self.assertAlmostEqual(at_1035[0], reference_vol(window), places=15)
        # at 10:40 the 10:35 bar is visible; the 10:40 bar is not
        self.assertAlmostEqual(d.rv_ratio(candles, "10:40", 20.0, 30)[0], reference_vol(CLOSES), places=15)

    def test_p3_at_1000(self):
        closes = [6000.0, 6002.0, 5999.0, 6004.0, 6001.0, 6003.0]  # 9:30..9:55
        candles = path_day(closes, start="09:30")
        expected = reference_vol(closes) / (0.25 * math.sqrt(25 / (252 * 390)))
        self.assertAlmostEqual(d.p3(candles, 25.0), expected, places=12)
        self.assertEqual(d.p3(candles, 25.0), d.rv_ratio(candles, "10:00", 25.0, 25)[1])
        self.assertIsNone(d.p3(candles, None))
        self.assertIsNone(d.p3([c for c in candles if c[0] != "09:40"], 25.0))


class StatisticsTest(unittest.TestCase):

    def test_spearman_ties_and_undefined(self):
        xs = list(range(1, 11))
        self.assertEqual(d.spearman(xs, [x * x for x in xs]), 1.0)
        self.assertEqual(d.spearman(xs, [-x for x in xs]), -1.0)
        self.assertIsNone(d.spearman(xs[:9], xs[:9]))  # n < 10
        self.assertIsNone(d.spearman(xs, [5] * 10))  # constant
        self.assertIsNone(d.spearman([2] * 10, xs))
        # ties get average ranks, then Pearson on the ranks
        a = [1, 1, 2, 3, 3, 3, 4, 5, 6, 7]
        b = [2, 1, 1, 5, 4, 6, 7, 7, 9, 8]

        def ranks(v):
            order = sorted(v)
            return [sum(i + 1 for i, y in enumerate(order) if y == x) / order.count(x) for x in v]

        ra, rb = ranks(a), ranks(b)
        ma, mb = sum(ra) / 10, sum(rb) / 10
        expected = (sum((x - ma) * (y - mb) for x, y in zip(ra, rb))
                    / math.sqrt(sum((x - ma) ** 2 for x in ra) * sum((y - mb) ** 2 for y in rb)))
        self.assertAlmostEqual(d.spearman(a, b), expected, places=12)

    def test_tercile_cuts_and_band(self):
        values = [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0]
        cuts = d.tercile_cuts(values)
        self.assertEqual(cuts, (3.0, 5.0))  # statistics.quantiles(n=3, method="inclusive")
        self.assertEqual(d.band(3.0, cuts), "bottom")
        self.assertEqual(d.band(2.5, cuts), "bottom")
        self.assertEqual(d.band(5.0, cuts), "middle")
        self.assertEqual(d.band(4.0, cuts), "middle")
        self.assertEqual(d.band(5.0001, cuts), "top")
        self.assertIsNone(d.tercile_cuts([]))
        self.assertIsNone(d.band(1.0, None))
        self.assertIsNone(d.band(None, cuts))


class ParityTest(unittest.TestCase):

    def test_parity_detects_mismatch(self):
        candles = with_bar(flat_day(6000.0), "11:00", 6020.0, 5990.0, 6000.0)
        gap = [c for c in candles if c[0] != "12:00"]
        spx, em = 6000.0, 50.0
        with tempfile.TemporaryDirectory() as tmp:
            raw_file(tmp, "2026-05-04", candles)
            raw_file(tmp, "2026-05-05", gap)
            good = [engine_trade(candles, "2026-05-04", "10:00:00", "CALL", 6030.0, spx, em),
                    engine_trade(gap, "2026-05-05", "10:00:00", "PUT", 5970.0, spx, em)]
            self.assertEqual(d.parity_problems(run_with(good), tmp), [])

            off = json.loads(json.dumps(good))
            off[0]["horizonMaeEm"] += 2e-9
            problems = d.parity_problems(run_with(off), tmp)
            self.assertEqual(len(problems), 1)
            self.assertIn("horizonMaeEm", problems[0])
            close = json.loads(json.dumps(good))
            close[0]["horizonMaeEm"] += 5e-10
            self.assertEqual(d.parity_problems(run_with(close), tmp), [])

            null = json.loads(json.dumps(good))
            null[0]["horizonMinDistancePts"] = None  # run null, port value
            null[1]["horizonBreached"] = False  # run value, port None (incomplete, untouched)
            problems = d.parity_problems(run_with(null), tmp)
            self.assertEqual(len(problems), 2)
            self.assertTrue(any("horizonMinDistancePts" in p and "null mismatch" in p for p in problems))
            self.assertTrue(any("horizonBreached" in p and "null mismatch" in p for p in problems))

            exact = json.loads(json.dumps(good))
            exact[0]["horizonObservedBars"] += 1
            exact[0]["horizonComplete"] = False
            exact[0]["nearShortBarCount"] += 1
            self.assertEqual(len(d.parity_problems(run_with(exact), tmp)), 3)

            missing = json.loads(json.dumps(good))
            missing[0]["date"] = "2026-05-06"
            self.assertTrue(any("2026-05-06" in p for p in d.parity_problems(run_with(missing), tmp)))

            other_exit = run_with(good)
            other_exit["strategy"]["settings"]["exitBy"] = "15:30"
            self.assertTrue(any("exitBy" in p for p in d.parity_problems(other_exit, tmp)))

    def test_rv_parity_detects_mismatch(self):
        candles = path_day(CLOSES)
        vol, ratio = d.rv_ratio(candles, "10:40:00", 20.0, 30)

        def row(time="10:40:00", vol_value=vol, ratio_value=ratio, vix=20.0):
            return {"date": "2026-05-04", "time": time,
                    "facts": {"spx": 6000.0, "vix": vix, "realizedVol30m": vol_value,
                              "realizedVsImplied30m": ratio_value}}

        no_ratio = {"date": "2026-05-04", "time": "10:45:00", "facts": {"spx": 6000.0, "vix": 20.0}}
        with tempfile.TemporaryDirectory() as tmp:
            raw_file(tmp, "2026-05-04", candles)
            self.assertEqual(d.rv_parity_problems(run_with([], [row(), no_ratio]), tmp), [])

            problems = d.rv_parity_problems(run_with([], [row(ratio_value=ratio * 1.001)]), tmp)
            self.assertEqual(len(problems), 1)
            self.assertIn("realizedVsImplied30m", problems[0])
            problems = d.rv_parity_problems(run_with([], [row(vol_value=vol + 1e-6)]), tmp)
            self.assertEqual(len(problems), 1)
            self.assertIn("realizedVol30m", problems[0])
            # the port has a value where the run has null, and the other way round
            problems = d.rv_parity_problems(run_with([], [row(vol_value=None)]), tmp)
            self.assertTrue(any("realizedVol30m" in p and "null mismatch" in p for p in problems))
            # 10:35: the window 10:00..10:30 differs from the run's values, 10:25 has no bar of the run's window
            problems = d.rv_parity_problems(run_with([], [row(time="09:50:00")]), tmp)
            self.assertTrue(any("null mismatch" in p for p in problems))
            self.assertTrue(d.rv_parity_problems(run_with([], [row(time="10:40:00", vix=None)]), tmp))

            missing = row()
            missing["date"] = "2026-05-07"
            self.assertTrue(any("2026-05-07" in p for p in d.rv_parity_problems(run_with([], [missing]), tmp)))


# ---------------------------------------------------------------- samples, association, classification

def cand(call=True):
    return ({"shortStrike": 6030.0, "longStrike": 6040.0, "shortDelta": 0.1, "price": 1.0} if call
            else {"shortStrike": 5970.0, "longStrike": 5960.0, "shortDelta": 0.1, "price": 1.0})


def trace_row(day, time, p1=0.5, vix=20.0, spx=6000.0, call=True, put=True):
    facts = {"spx": spx, "vix": vix, "realizedVol30m": 0.001, "realizedVsImplied30m": p1}
    return {"date": day, "time": time, "decision": "NO_ENTRY", "facts": facts,
            "candidates": {"call": cand(True) if call else None, "put": cand(False) if put else None},
            "quality": "OK"}


SLOT_TIMES = ("10:30:00", "11:00:00", "12:00:00", "13:00:00")


def day_rows(day):
    return [trace_row(day, t) for t in SLOT_TIMES] + [trace_row(day, "10:35:00")]  # a non-slot row is ignored


def unit(day, slot, side, p1, outcome=0.0, complete=True, breached=None, vix=20.0, period="dev"):
    return {"date": day, "period": period, "slot": slot, "side": side, "p1": p1, "p2": 0.001, "vix": vix,
            "complete": complete, "breached": breached, "minDistEm": -outcome, "minDistPts": -outcome * 10,
            "maeEm": outcome, "d30": -outcome}


class SamplesTest(unittest.TestCase):

    def test_s2_units_and_exclusions(self):
        rows = day_rows("2026-05-04") + day_rows("2026-05-05")
        with tempfile.TemporaryDirectory() as tmp:
            for day in ("2026-05-04", "2026-05-05"):
                raw_file(tmp, day, flat_day(6000.0))
            units, exclusions = d.s2_units(run_with([], rows), tmp)
            self.assertEqual(len(units), 16)
            self.assertEqual(exclusions, {})
            per_date = {}
            for u in units:
                per_date[u["date"]] = per_date.get(u["date"], 0) + 1
            self.assertEqual(per_date, {"2026-05-04": 8, "2026-05-05": 8})
            u = next(u for u in units if u["slot"] == "10:30" and u["side"] == "PUT" and u["date"] == "2026-05-04")
            self.assertEqual((u["period"], u["p1"], u["p2"], u["vix"]), ("dev", 0.5, 0.001, 20.0))
            self.assertTrue(d.complete(u))
            self.assertIs(u["breached"], False)
            self.assertEqual(u["minDistPts"], 29.0)  # flat day low 5999 - short 5970
            self.assertAlmostEqual(u["emPts"], d.entry_em(6000.0, 20.0, "10:30:00"))
            self.assertIn("d60", u)

            rows[6]["facts"]["realizedVsImplied30m"] = None  # 2026-05-05 11:00 has no P1
            units, exclusions = d.s2_units(run_with([], rows), tmp)
            self.assertEqual(len(units), 14)
            self.assertEqual(exclusions, {("no P1", "11:00", "dev"): 1})

    def test_s2_other_exclusions(self):
        rows = [trace_row("2026-05-04", "10:30:00", call=False), trace_row("2026-05-04", "11:00:00", spx=0.0),
                trace_row("2026-05-04", "12:00:00", vix=-1.0), trace_row("2026-05-04", "13:00:00", vix=None),
                trace_row("2026-09-02", "10:30:00"), trace_row("2026-12-24", "10:30:00")]
        with tempfile.TemporaryDirectory() as tmp:
            raw_file(tmp, "2026-05-04", flat_day(6000.0))
            raw_file(tmp, "2026-09-02", flat_day(6000.0))
            units, exclusions = d.s2_units(run_with([], rows), tmp)
            self.assertEqual(len(units), 2)  # 2026-09-02 call and put
            self.assertEqual({u["period"] for u in units}, {"ref"})
            self.assertEqual(exclusions, {("candidate missing", "10:30", "dev"): 1,
                                          ("invalid entry spx/vix", "11:00", "dev"): 1,
                                          ("invalid entry spx/vix", "12:00", "dev"): 1,
                                          ("invalid entry spx/vix", "13:00", "dev"): 1,
                                          ("outside periods", "10:30", "none"): 1})

    def test_s1_and_s3_units(self):
        candles = path_day([6000.0, 6002.0, 5999.0, 6004.0, 6001.0, 6003.0], start="09:30")
        trade = engine_trade(candles, "2026-05-04", "10:00:00", "CALL", 6030.0, 6000.0,
                             d.entry_em(6000.0, 25.0, "10:00:00"))
        trade["entryFacts"] = {"spx": 6000.0, "vix": 25.0, "realizedVsImplied30m": 0.7, "realizedVol30m": 0.002}
        late = engine_trade(candles, "2026-05-04", "10:30:00", "PUT", 5970.0, 6000.0,
                            d.entry_em(6000.0, 25.0, "10:30:00"))
        late["entryFacts"] = dict(trade["entryFacts"])
        nop1 = json.loads(json.dumps(late))
        nop1["entryFacts"]["realizedVsImplied30m"] = None
        row = trace_row("2026-05-04", "10:00:00", p1=None, vix=25.0)
        with tempfile.TemporaryDirectory() as tmp:
            raw_file(tmp, "2026-05-04", candles)
            run = run_with([trade, late, nop1], [row, trace_row("2026-05-04", "10:30:00")])
            s1, ex = d.s1_units(run, tmp)
            self.assertEqual(len(s1), 2)
            self.assertEqual(ex, {("no P1", "10:30", "dev"): 1})
            first = next(u for u in s1 if u["slot"] == "10:00")
            self.assertEqual((first["side"], first["p1"], first["vix"]), ("CALL", 0.7, 25.0))
            self.assertAlmostEqual(first["p3"], d.p3(candles, 25.0), places=15)
            self.assertIsNone(next(u for u in s1 if u["slot"] == "10:30")["p3"])
            self.assertEqual(first["minDistPts"], trade["horizonMinDistancePts"])
            s3, ex = d.s3_units(run, tmp)
            self.assertEqual(len(s3), 2)
            self.assertEqual({u["side"] for u in s3}, {"CALL", "PUT"})
            self.assertAlmostEqual(s3[0]["p3"], d.p3(candles, 25.0), places=15)
            self.assertTrue(all(u["slot"] == "10:00" and u["p1"] is None for u in s3))


class ReadGuardTest(unittest.TestCase):

    def test_wrapper_refuses_dates_after_last_data_date(self):
        d.READ_DATES.clear()
        with tempfile.TemporaryDirectory() as tmp:
            raw_file(tmp, "2026-11-25", flat_day(6000.0))  # the file exists and must still not be read
            with self.assertRaises(d.ReadGuardError):
                d.load_candles(tmp, "2026-11-25")
            self.assertEqual(d.READ_DATES, [])
            raw_file(tmp, "2026-11-24", flat_day(6000.0))
            self.assertTrue(d.load_candles(tmp, "2026-11-24"))
            self.assertEqual(d.READ_DATES, ["2026-11-24"])
        d.READ_DATES.clear()


class BreachRatioTest(unittest.TestCase):

    def test_ratio_text(self):
        self.assertEqual(d.ratio_text((30, 100), (20, 100)), "1.50")
        self.assertEqual(d.ratio_text((10, 50), (20, 100)), "1.00")
        self.assertEqual(d.ratio_text((5, 100), (0, 100)), "∞")
        self.assertEqual(d.ratio_text((0, 100), (0, 100)), "n/a")
        self.assertEqual(d.ratio_text((5, 0), (4, 100)), "n/a")
        self.assertEqual(d.ratio_text((5, 100), (4, 0)), "n/a")


class SlotCutsTest(unittest.TestCase):

    def test_slot_cuts_count_each_date_slot_once_development_only(self):
        units = []
        for i in range(1, 8):  # P1 1..7 on seven development dates, both sides
            for side in d.SIDES:
                units.append(unit(f"2026-05-{i:02d}", "10:30", side, float(i)))
        units.append(unit("2026-09-01", "10:30", "CALL", 100.0, period="ref"))
        cuts = d.slot_cuts(units)
        self.assertEqual(cuts["10:30"], (3.0, 5.0))  # not doubled by the two sides, not moved by the reference
        self.assertIsNone(cuts["11:00"])


def signal_units(offset=100.0):
    """Four slots x two sides x 12 dates. Within a cell the outcome is a shuffle of the P1 order; the two sides of a
    slot have opposite orders, so the eight within-cell correlations cancel. Slot levels move both variables."""
    shuffle = [3, 7, 1, 9, 5, 11, 0, 4, 10, 2, 8, 6]
    units = []
    for k, slot in enumerate(d.SLOTS):
        for i in range(12):
            day = f"2026-05-{i + 1:02d}"
            units.append(unit(day, slot, "CALL", k * offset + i, k * offset + shuffle[i]))
            units.append(unit(day, slot, "PUT", k * offset + i, k * offset + (11 - shuffle[i])))
    return units


class AssociationTest(unittest.TestCase):

    def test_rbar_ignores_between_slot_correlation(self):
        units = signal_units()
        rhos = d.cells(units, d.O2)
        self.assertEqual(len(rhos), 8)
        mean, n = d.rbar(rhos)
        self.assertEqual(n, 8)
        self.assertLess(abs(mean), 0.05)
        pooled = d.spearman([u["p1"] for u in units], [d.O2(u) for u in units])
        self.assertGreater(pooled, 0.5)

    def test_cells_drop_incomplete_and_small_cells(self):
        units = signal_units()
        incomplete = [dict(u, complete=False) if (u["slot"], u["side"]) == ("10:30", "CALL") else u for u in units]
        rhos = d.cells(incomplete, d.O2)
        self.assertIsNone(rhos[("10:30", "CALL")])
        self.assertIsNotNone(rhos[("10:30", "PUT")])
        self.assertEqual(d.rbar(rhos)[1], 7)
        self.assertEqual(d.rbar({}), (None, 0))
        self.assertEqual(d.rbar({("a", "b"): None}), (None, 0))
        # a descriptive outcome may keep incomplete units and drops its own nulls
        self.assertIsNotNone(d.cells(incomplete, d.OUTCOMES["d30"], complete_only=False)[("10:30", "CALL")])
        nulled = [dict(u, d30=None) if u["date"] < "2026-05-04" else u for u in units]
        self.assertIsNone(d.cells(nulled, d.OUTCOMES["d30"], complete_only=False)[("11:00", "PUT")])  # 9 left

    def test_bootstrap_resamples_dates(self):
        # one date (the 12th) carries all the signal: every other date has the same outcome in every cell
        units = []
        for slot in d.SLOTS:
            for i in range(12):
                day = f"2026-05-{i + 1:02d}"
                for side in d.SIDES:
                    units.append(unit(day, slot, side, float(i), 5.0 if i < 11 else 9.0))
        dates = sorted({u["date"] for u in units})
        self.assertIsNotNone(d.rbar(d.cells(units, d.O2))[0])
        p5, undefined = d.bootstrap_rbar(units, d.O2, dates)
        self.assertEqual((p5, undefined), d.bootstrap_rbar(units, d.O2, dates))  # fixed seed: reproducible
        # a draw without the signal date has constant outcomes everywhere: undefined (P(missing) = (11/12)^12 = 0.35)
        self.assertTrue(0.25 * d.BOOT < undefined < 0.45 * d.BOOT, undefined)
        self.assertGreater(p5, 0.0)
        draws = d.bootstrap_draws(units, d.O2, dates)
        self.assertEqual(len(draws), d.BOOT)
        self.assertEqual(sum(x is None for x in draws), undefined)
        # a date set that excludes the signal date has no defined draw
        p5, undefined = d.bootstrap_rbar(units, d.O2, dates[:11])
        self.assertIsNone(p5)
        self.assertEqual(undefined, d.BOOT)

    def test_breach_rates_complete_only(self):
        cuts = {"10:30": (3.0, 5.0)}
        units = [unit("2026-05-01", "10:30", "CALL", 1.0, breached=True),
                 unit("2026-05-02", "10:30", "PUT", 2.0, breached=False),
                 unit("2026-05-03", "10:30", "CALL", 1.0, breached=True, complete=False),  # witnessed, incomplete
                 unit("2026-05-04", "10:30", "CALL", 4.0, breached=False),
                 unit("2026-05-05", "10:30", "PUT", 6.0, breached=True),
                 unit("2026-05-06", "10:30", "PUT", 9.0, breached=False),
                 unit("2026-05-07", "11:00", "PUT", 9.0, breached=True)]  # no cuts for 11:00: unassigned
        self.assertEqual(d.breach_rates(units, cuts), {"bottom": (1, 2), "middle": (0, 1), "top": (1, 2)})

    def test_vix_halves_split_at_development_median_per_slot(self):
        units = []
        for i, vix in enumerate((10.0, 12.0, 14.0, 16.0, 18.0)):
            for side in d.SIDES:
                units.append(unit(f"2026-05-{i + 1:02d}", "10:30", side, 1.0, vix=vix))
        units.append(unit("2026-09-01", "10:30", "CALL", 1.0, vix=14.0, period="ref"))
        units.append(unit("2026-09-02", "10:30", "CALL", 1.0, vix=14.5, period="ref"))
        low, high = d.vix_halves(units)
        self.assertEqual(sorted({u["vix"] for u in low if u["period"] == "dev"}), [10.0, 12.0, 14.0])
        self.assertEqual(sorted({u["vix"] for u in high if u["period"] == "dev"}), [16.0, 18.0])
        self.assertEqual([u["vix"] for u in low if u["period"] == "ref"], [14.0])
        self.assertEqual([u["vix"] for u in high if u["period"] == "ref"], [14.5])
        self.assertEqual(len(low) + len(high), len(units))


def base_dev(**over):
    dev = {"n_complete": 300, "n_defined_cells": 8, "breaches": {"bottom": (10, 100), "middle": (20, 100),
                                                                 "top": (30, 100)},
           "rbar": 0.25, "boot_p5": 0.05, "side_means": {"CALL": 0.2, "PUT": 0.3}, "slots_positive": 4,
           "rbar_vix_low": 0.2, "rbar_vix_high": 0.3, "rbar_pts": 0.2}
    dev.update(over)
    return dev


def base_ref(**over):
    ref = {"n_complete": 100, "rbar": 0.1, "breaches": {"bottom": (5, 30), "middle": (8, 30), "top": (10, 30)}}
    ref.update(over)
    return ref


class ClassifyTest(unittest.TestCase):

    def test_supported_all_criteria(self):
        result, reason = d.classify(base_dev(), base_ref())
        self.assertEqual(result, "SUPPORTED", reason)
        # boundaries: R-bar exactly 0.15, ratio exactly 1.5, reference exactly 60 units
        result, _ = d.classify(base_dev(rbar=0.15, breaches={"bottom": (10, 100), "middle": (20, 100),
                                                             "top": (15, 100)}), base_ref(n_complete=60))
        self.assertEqual(result, "SUPPORTED")

    def test_decision_order_adverse_is_not_supported(self):
        # an adverse development R-bar gives NOT SUPPORTED only, although S1-S5 also fail
        result, reason = d.classify(base_dev(rbar=-0.05, boot_p5=-0.2), base_ref(rbar=-0.3))
        self.assertEqual(result, "NOT SUPPORTED")
        self.assertIn("R-bar", reason)
        self.assertEqual(d.classify(base_dev(rbar=0.0), base_ref())[0], "NOT SUPPORTED")
        # the top rate not above the bottom rate
        flat = {"bottom": (20, 100), "middle": (20, 100), "top": (20, 100)}
        self.assertEqual(d.classify(base_dev(breaches=flat), base_ref())[0], "NOT SUPPORTED")
        # insufficient comes first
        self.assertEqual(d.classify(base_dev(rbar=-0.05, n_complete=10), base_ref())[0], "INSUFFICIENT")

    def test_insufficient_fewer_than_150_units(self):
        self.assertEqual(d.classify(base_dev(n_complete=150), base_ref())[0], "SUPPORTED")
        result, reason = d.classify(base_dev(n_complete=149), base_ref())
        self.assertEqual(result, "INSUFFICIENT")
        self.assertIn("150", reason)

    def test_insufficient_fewer_than_6_defined_cells(self):
        self.assertEqual(d.classify(base_dev(n_defined_cells=6), base_ref())[0], "SUPPORTED")
        result, reason = d.classify(base_dev(n_defined_cells=5), base_ref())
        self.assertEqual(result, "INSUFFICIENT")
        self.assertIn("cells", reason)

    def test_insufficient_empty_development_tercile(self):
        for band in ("bottom", "middle", "top"):
            breaches = dict(base_dev()["breaches"], **{band: (0, 0)})
            result, reason = d.classify(base_dev(breaches=breaches), base_ref())
            self.assertEqual(result, "INSUFFICIENT", band)
            self.assertIn("empty", reason)

    def test_insufficient_fewer_than_15_top_plus_bottom_breaches(self):
        ok = {"bottom": (5, 100), "middle": (0, 100), "top": (10, 100)}
        self.assertEqual(d.classify(base_dev(breaches=ok), base_ref())[0], "SUPPORTED")
        few = {"bottom": (5, 100), "middle": (50, 100), "top": (9, 100)}
        result, reason = d.classify(base_dev(breaches=few), base_ref())
        self.assertEqual(result, "INSUFFICIENT")
        self.assertIn("15", reason)

    def test_breach_ratio_bottom_zero(self):
        self.assertFalse(d.breach_ratio_met((4, 100), (0, 100)))
        self.assertTrue(d.breach_ratio_met((5, 100), (0, 100)))
        self.assertTrue(d.breach_ratio_met((15, 100), (10, 100)))
        self.assertFalse(d.breach_ratio_met((14, 100), (10, 100)))
        criteria = d.support_criteria(base_dev(breaches={"bottom": (0, 100), "middle": (0, 100), "top": (4, 100)}),
                                      base_ref())
        self.assertFalse(criteria["S2"][0])
        criteria = d.support_criteria(base_dev(breaches={"bottom": (0, 100), "middle": (0, 100), "top": (5, 100)}),
                                      base_ref())
        self.assertTrue(criteria["S2"][0])
        # a breach ratio below 1.5 at full data is INCONCLUSIVE
        result, reason = d.classify(base_dev(breaches={"bottom": (10, 100), "middle": (20, 100),
                                                       "top": (14, 100)}), base_ref())
        self.assertEqual(result, "INCONCLUSIVE")
        self.assertIn("S2", reason)

    def test_reference_undefined_rbar_fails_s5(self):
        result, reason = d.classify(base_dev(), base_ref(rbar=None))
        self.assertEqual(result, "INCONCLUSIVE")
        self.assertIn("S5", reason)
        self.assertEqual(d.classify(base_dev(), base_ref(rbar=0.0))[0], "INCONCLUSIVE")

    def test_reference_empty_tercile_fails_s5(self):
        for band in ("bottom", "middle", "top"):
            breaches = dict(base_ref()["breaches"], **{band: (0, 0)})
            result, reason = d.classify(base_dev(), base_ref(breaches=breaches))
            self.assertEqual(result, "INCONCLUSIVE", band)
            self.assertIn("S5", reason)
        # top above 0 with a bottom of 0 counts as above; top not above bottom fails
        zero = {"bottom": (0, 30), "middle": (3, 30), "top": (1, 30)}
        self.assertEqual(d.classify(base_dev(), base_ref(breaches=zero))[0], "SUPPORTED")
        level = {"bottom": (4, 30), "middle": (3, 30), "top": (4, 30)}
        self.assertEqual(d.classify(base_dev(), base_ref(breaches=level))[0], "INCONCLUSIVE")

    def test_development_only_below_60_reference_units(self):
        result, reason = d.classify(base_dev(), base_ref(n_complete=59))
        self.assertEqual(result, "INCONCLUSIVE (development only)")
        self.assertIn("60", reason)
        # a failing S1-S4 is plain INCONCLUSIVE even with a small reference
        self.assertEqual(d.classify(base_dev(rbar_pts=-0.1), base_ref(n_complete=59))[0], "INCONCLUSIVE")

    def test_s1_failures(self):
        for over in ({"rbar": 0.149}, {"boot_p5": 0.0}, {"boot_p5": None}):
            result, reason = d.classify(base_dev(**over), base_ref())
            self.assertEqual(result, "INCONCLUSIVE", over)
            self.assertIn("S1", reason)

    def test_s3_vix_half_and_points_failures(self):
        failing = ({"side_means": {"CALL": 0.0, "PUT": 0.3}}, {"side_means": {"CALL": 0.2, "PUT": None}},
                   {"slots_positive": 2}, {"rbar_vix_low": 0.0}, {"rbar_vix_high": None})
        for over in failing:
            result, reason = d.classify(base_dev(**over), base_ref())
            self.assertEqual(result, "INCONCLUSIVE", over)
            self.assertIn("S3", reason)
        self.assertEqual(d.classify(base_dev(slots_positive=3), base_ref())[0], "SUPPORTED")
        for over in ({"rbar_pts": 0.0}, {"rbar_pts": None}):
            result, reason = d.classify(base_dev(**over), base_ref())
            self.assertEqual(result, "INCONCLUSIVE", over)
            self.assertIn("S4", reason)


class PeriodStatisticsTest(unittest.TestCase):

    def test_period_statistics_feeds_classify(self):
        units = signal_units()
        for u in units:
            u["breached"] = u["p1"] % 100 > 7  # breaches in the upper P1 part
        cuts = d.slot_cuts(units)
        dev = d.period_statistics(units, cuts, "dev", bootstrap=False)
        self.assertEqual(dev["n_complete"], 96)
        self.assertEqual(dev["n_defined_cells"], 8)
        self.assertEqual(set(dev["breaches"]), {"bottom", "middle", "top"})
        self.assertEqual(sum(n for _, n in dev["breaches"].values()), 96)
        self.assertLess(abs(dev["rbar"]), 0.05)
        self.assertIsNone(dev["boot_p5"])
        ref = d.period_statistics(units, cuts, "ref", bootstrap=False)
        self.assertEqual(ref["n_complete"], 0)
        self.assertIsNone(ref["rbar"])
        self.assertEqual(d.classify(dev, ref)[0], "INSUFFICIENT")  # 96 development units
        boot = d.period_statistics(units, cuts, "dev", bootstrap=True)
        self.assertEqual(boot["boot_undefined"], 0)
        self.assertIsNotNone(boot["boot_p5"])


# ---------------------------------------------------------------- replay (analysis D), report, CLI

import contextlib
import io


def replay_run(rows, trades=(), errors=()):
    settings = {"exitBy": "15:45", "entryStart": "10:00", "entryEnd": "15:00", "scoreThreshold": 3, "slippage": 0.0,
                "points": {}, "enforceMinCredit": False, "maxEntriesPerDay": 1}
    return {"runId": "run-r", "strategy": {"settings": settings, "rules": []},
            "manifest": {"assumptions": {}},
            "details": {"trades": list(trades), "trace": rows, "days": [], "dataErrors": [{"date": e} for e in errors]}}


def score_row(day, time, p1, call_score=5, put_score=0, vix=20.0):
    r = trace_row(day, time, p1=p1, vix=vix)
    r.update(callScore=call_score, putScore=put_score, ruleResults={},
             quality={k: {"status": "VALID"} for k in ("spx", "vix", "add", "walls")})
    return r


def trade_of(day, time, side="CALL", short=6030.0, long=6040.0):
    return {"date": day, "entryTime": time, "side": side, "shortStrike": short, "longStrike": long}


def cut_entry(lower=0.3, upper=0.6, n=50):
    return {"cuts": None if lower is None else (lower, upper), "n": n, "thin": n < 30}


CUTS = {t: cut_entry() for t in ("10:00:00", "10:05:00", "10:10:00", "10:15:00", "10:20:00")}
CUTS["10:00:00"] = cut_entry(None, None, 0)
DAY = "2026-05-04"


class ReplayTest(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        raw_file(self.tmp.name, DAY, flat_day(6000.0))

    def replay(self, rows, condition=True, cuts=CUTS, trades=None, errors=()):
        trades = [trade_of(DAY, "10:05:00")] if trades is None else trades
        return d.replay(replay_run(rows, trades, errors), self.tmp.name, cuts, condition)

    def test_cut_table_thin_and_unavailable(self):
        rows = [score_row(f"2026-05-{i + 4:02d}", "10:05:00", 0.1 * (i + 1)) for i in range(5)]
        rows.append(score_row("2026-05-04", "10:00:00", None))
        rows.append(score_row("2026-09-02", "10:05:00", 0.9))  # reference rows do not count
        t = d.cut_table(replay_run(rows))
        self.assertEqual(len(t), 61)  # every 5-minute time 10:00..15:00
        self.assertIn("15:00:00", t)
        self.assertIsNone(t["10:00:00"]["cuts"])  # a row without P1 is no value
        self.assertEqual(t["10:00:00"]["n"], 0)
        self.assertEqual(t["10:05:00"]["n"], 5)
        self.assertTrue(t["10:05:00"]["thin"])
        self.assertEqual(t["10:05:00"]["cuts"], d.tercile_cuts([0.1 * (i + 1) for i in range(5)]))
        self.assertEqual(t["10:10:00"]["n"], 0)

    def test_replay_no_condition_matches_entries(self):
        rows = [score_row(DAY, "10:00:00", None, call_score=0), score_row(DAY, "10:05:00", 0.9),
                score_row(DAY, "10:10:00", 0.1)]
        trades = [trade_of(DAY, "10:05:00")]
        rep = self.replay(rows, condition=False, trades=trades)
        self.assertEqual({k: (r["original"]["time"], r["original"]["side"], r["original"]["shortStrike"],
                              r["original"]["longStrike"]) for k, r in rep.items()},
                         d.e3.entries_of(replay_run(rows, trades)))
        self.assertEqual(rep[DAY]["status"], "passing")  # P1 0.9 is above the cut, but nothing is blocked
        self.assertIsNone(rep[DAY]["replacement"])
        self.assertIsNotNone(rep[DAY]["original"]["outcome"])
        # a data-error day has no entry
        self.assertEqual(self.replay(rows, condition=False, trades=[], errors=[DAY]), {})

    def test_replay_blocked_then_replacement(self):
        rows = [score_row(DAY, "10:05:00", 0.9), score_row(DAY, "10:10:00", 0.9), score_row(DAY, "10:15:00", 0.2)]
        rec = self.replay(rows)[DAY]
        self.assertEqual(rec["status"], "blocked")
        self.assertEqual(rec["original"]["time"], "10:05:00")
        rep = rec["replacement"]
        self.assertEqual((rep["time"], rep["side"], rep["shortStrike"]), ("10:15:00", "CALL", 6030.0))
        self.assertEqual(rep["status"], "passing")
        self.assertFalse(rep["fail_open"])
        self.assertTrue(rep["hypothetical"])
        self.assertIsNotNone(rep["outcome"])

    def test_replay_fail_open_replacement_flagged(self):
        rows = [score_row(DAY, "10:05:00", 0.9), score_row(DAY, "10:10:00", None)]
        rep = self.replay(rows)[DAY]["replacement"]
        self.assertEqual(rep["time"], "10:10:00")
        self.assertEqual(rep["status"], "not evaluable")
        self.assertTrue(rep["fail_open"])

    def test_replay_removed_day(self):
        rows = [score_row(DAY, "10:05:00", 0.9), score_row(DAY, "10:10:00", 0.9),
                score_row(DAY, "10:15:00", 0.2, call_score=0)]  # the last row is not eligible
        rec = self.replay(rows)[DAY]
        self.assertEqual(rec["status"], "blocked")
        self.assertEqual(rec["replacement"], "removed")

    def test_replay_unavailable_cut_fail_open(self):
        rows = [score_row(DAY, "10:00:00", None), score_row(DAY, "10:05:00", 0.9)]
        rep = self.replay(rows, trades=[trade_of(DAY, "10:00:00")])
        rec = rep[DAY]
        self.assertEqual(rec["status"], "not evaluable")  # no P1 and no cut at 10:00: passes through
        self.assertEqual(rec["original"]["time"], "10:00:00")
        self.assertIsNone(rec["replacement"])
        self.assertEqual(d.replay_counts(rep, "dev")["not evaluable"], 1)
        # a present P1 with an unavailable cut is not evaluable either
        rows = [score_row(DAY, "10:00:00", 0.99)]
        self.assertEqual(self.replay(rows, trades=[trade_of(DAY, "10:00:00")])[DAY]["status"], "not evaluable")


def synthetic_run(tmp, dev_days=8, ref_days=4):
    """A small run over real periods: rows at 10:00 (not eligible), 10:30, 11:00, 12:00, 13:00; one trade per date at
    10:30 whose horizon fields come from the port; raw candles with a little noise."""
    rows, trades = [], []
    days = [f"2026-05-{i + 4:02d}" for i in range(dev_days)] + [f"2026-09-{i + 2:02d}" for i in range(ref_days)]
    for k, day in enumerate(days):
        candles = flat_day(6000.0)
        for i in range(8):
            candles = with_close(candles, label(10 * 60 + 5 * i), 6000.0 + (i * 7 + k * 3) % 5 * (1 + k % 3))
        candles = with_bar(candles, "13:30", 6040.0, 5990.0, 6000.0)
        raw_file(tmp, day, candles)
        first = None
        for time in ("10:00:00", "10:30:00", "11:00:00", "12:00:00", "13:00:00"):
            vol, ratio = d.rv_ratio(candles, time, 20.0, 30)
            r = score_row(day, time, ratio, call_score=0 if time == "10:00:00" else 5)
            r["facts"].update(realizedVol30m=vol, realizedVsImplied30m=ratio)
            rows.append(r)
            if time == "10:30:00":
                first = r
        em = d.entry_em(6000.0, 20.0, "10:30:00")
        t = engine_trade(candles, day, "10:30:00", "CALL", 6030.0, 6000.0, em)
        t.update(longStrike=6040.0, entryFacts={"spx": 6000.0, "vix": 20.0,
                                                "realizedVol30m": first["facts"]["realizedVol30m"],
                                                "realizedVsImplied30m": first["facts"]["realizedVsImplied30m"]})
        trades.append(t)
    return replay_run(rows, trades), days


class ReportTest(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.run, self.days = synthetic_run(self.tmp.name)

    def test_render_sections(self):
        report = d.analyse(self.run, self.tmp.name, draws=20)
        self.assertTrue(report["ok"], report["checks"])
        text = d.render(report)
        for section in ("## Inputs", "## Checks", "## Method notes", "## Predictor coverage and exclusions",
                        "## S1 version 3 trades (described)", "## A. Association within time",
                        "Per-cell rho", "R-bar and bootstrap", "bootstrap 5th percentile",
                        "Breach, near-60 and minimum distance by P1 tercile", "## B. Beyond VIX", "VIX halves",
                        "VIX as a predictor", "rho(P1, VIX) per slot", "## S3 (P3, described)",
                        "## Per-month unit counts", "## D. Replay of a P1 condition on version 3", "Cut table",
                        "Filter view", "Replacement view", "not evaluable", "fail-open", "removed",
                        "## Classification", "hypothetical", "Development", "Reference"):
            self.assertIn(section, text)
        for outcome in ("O2 EM", "O2 points", "MAE EM", "-d30", "-d60", "-d120", "-close"):
            self.assertIn(outcome, text)
        self.assertIn("INSUFFICIENT", text)  # far below 150 development units

    def test_method_notes_and_caption(self):
        report = d.analyse(self.run, self.tmp.name, draws=5)
        text = d.render(report)
        self.assertIn("5 draws", text)
        self.assertNotIn("2000 draws", text)
        self.assertIn("never coincides with the engine's 30-minute window", text)
        self.assertIn("no separate parity check", text)
        self.assertIn("fewer than 2 values", text)
        self.assertIn("not evaluable (fail-open)", text)
        self.assertIn("For information: the decision table is evaluated in order and the first matching row decides; "
                      "S1–S5 decide only when steps 1 and 2 do not.", text)
        self.assertIn("Ratio top rate ÷ bottom rate", text)

    def test_read_guard_in_analyse_fails_check(self):
        late = score_row("2026-11-25", "10:30:00", 0.5)
        self.run["details"]["trace"].append(late)
        with mock.patch.object(d, "_run_dates", return_value=list(self.days)):  # bypass the data-range check
            d.READ_DATES.clear()
            report = d.analyse(self.run, self.tmp.name, draws=5)
        self.assertFalse(report["ok"])
        self.assertTrue(any(c[0] == "candle files read" and c[1] == "FAIL" for c in report["checks"]), report["checks"])
        self.assertNotIn("## A. Association", d.render(report))
        self.assertTrue(all(day <= d.LAST_DATA_DATE for day in d.READ_DATES))

    def test_failed_check_prints_no_tables(self):
        self.run["details"]["trades"][0]["horizonMinDistancePts"] += 1.0
        report = d.analyse(self.run, self.tmp.name, draws=5)
        self.assertFalse(report["ok"])
        text = d.render(report)
        self.assertIn("FAIL", text)
        self.assertNotIn("## A. Association", text)
        self.assertNotIn("## Classification", text)

    def test_replay_check_fails_when_entries_differ(self):
        for r in self.run["details"]["trace"]:
            if r["time"] == "10:30:00" and r["date"] == self.days[0]:
                r["callScore"] = 0  # the replay now enters at 11:00, the trade is at 10:30
        report = d.analyse(self.run, self.tmp.name, draws=5)
        self.assertFalse(report["ok"])
        self.assertTrue(any(c[0].startswith("replay") and c[1] == "FAIL" for c in report["checks"]), report["checks"])

    def test_cli_exit_codes(self):
        run_file = Path(self.tmp.name, "run.json")
        run_file.write_text(json.dumps(self.run), encoding="utf-8")

        def cli(*argv):
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                code = d.main(list(argv))
            return code, out.getvalue(), err.getvalue()

        code, out, _ = cli("--control", str(run_file), "--raw-dir", self.tmp.name, "--draws", "5")
        self.assertEqual(code, 0)
        self.assertIn("## A. Association within time", out)
        # a parity failure: exit 1, no tables
        self.run["details"]["trades"][0]["horizonMaePts"] = 99.0
        run_file.write_text(json.dumps(self.run), encoding="utf-8")
        code, out, _ = cli("--control", str(run_file), "--raw-dir", self.tmp.name, "--draws", "5")
        self.assertEqual(code, 1)
        self.assertNotIn("## A. Association", out)
        # a row after 2026-11-24 would need a later candle file: exit 1, and no file after the cutoff is read
        run2, _ = synthetic_run(self.tmp.name)
        run2["details"]["trace"].append(score_row("2026-11-25", "10:30:00", 0.5))
        run_file.write_text(json.dumps(run2), encoding="utf-8")
        d.READ_DATES.clear()
        code, out, _ = cli("--control", str(run_file), "--raw-dir", self.tmp.name, "--draws", "5")
        self.assertEqual(code, 1)
        self.assertIn("2026-11-25", out)
        self.assertNotIn("## A. Association", out)
        self.assertTrue(all(day <= d.LAST_DATA_DATE for day in d.READ_DATES))
        # usage and IO errors: exit 2
        self.assertEqual(cli()[0], 2)
        self.assertEqual(cli("--control", str(run_file))[0], 2)
        self.assertEqual(cli("--control", str(run_file), "--raw-dir", str(Path(self.tmp.name, "nope")))[0], 2)
        self.assertEqual(cli("--control", str(Path(self.tmp.name, "missing.json")), "--raw-dir", self.tmp.name)[0], 2)


if __name__ == "__main__":
    unittest.main()
