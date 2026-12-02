import importlib.util
import json
import math
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).parent / "d012-replacement-diagnostics.py"


def load_module():
    spec = importlib.util.spec_from_file_location("d012_replacement_diagnostics", SCRIPT)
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


def raw_file(directory, day, candles):
    content = {"market_data": {"spx": {"candles_5m": [
        {"t": t, "o": c, "h": h, "l": l, "c": c, "vwap": c} for t, h, l, c in candles]}}}
    Path(directory, f"{day}.json").write_text(json.dumps(content), encoding="utf-8")


def run_with(trades, trace=None, run_id="run-1"):
    return {"runId": run_id, "strategy": {"settings": {"exitBy": "15:45"}},
            "manifest": {"assumptions": {"pricing": {"time": {"open": "09:30", "expiration": "16:00"}}}},
            "details": {"trades": trades, "trace": trace or []}}


def engine_trade(m, day, time, side, short, spx, vix, long=None):
    """A trade as the engine would write it, from the port's measures."""
    return {"date": day, "entryTime": time, "side": side, "shortStrike": short,
            "longStrike": long if long is not None else (short + 10 if side == "CALL" else short - 10),
            "entryEmPts": m["emPts"], "distanceAt30mEm": m["d30"], "distanceAt60mEm": m["d60"],
            "distanceAt120mEm": m["d120"], "closeDistanceEm": m["close"], "closeDistancePts": m["closePts"],
            "closeOtm": None if m["itmClose"] is None else not m["itmClose"],
            "spxAtEntry": spx, "vixAtEntry": vix, "entryFacts": {"spx": spx, "vix": vix}}


class EmTest(unittest.TestCase):

    def test_em_formula(self):
        expected = 6000 * 20 / 100 * math.sqrt(240 / (252 * 390.0))
        self.assertEqual(d.entry_em(6000.0, 20.0, "12:00:00"), expected)
        self.assertEqual(d.entry_em(6000.0, 20.0, "12:00"), expected)
        # at or after the close the engine uses one minute
        one = 6000 * 20 / 100 * math.sqrt(1 / (252 * 390.0))
        self.assertEqual(d.entry_em(6000.0, 20.0, "16:00:00"), one)
        self.assertEqual(d.entry_em(6000.0, 20.0, "15:59:30"), one)
        self.assertEqual(d.entry_em(6000.0, 20.0, "16:10:00"), one)
        # the real numbers of the control's first trade
        self.assertEqual(d.entry_em(6774.07, 21.01, "10:10:00"), 84.93314008609848)


class MeasureTest(unittest.TestCase):

    def test_fixed_horizon_reference_candle(self):
        spx, vix, short = 6000.0, 20.0, 6030.0
        candles = flat_day(spx)
        # entry 11:00, 60 minutes: target 12:00, cutoff 11:55, window [11:50, 11:55]
        candles = with_bar(candles, "11:50", 6011, 6009, 6010)
        candles = with_bar(candles, "11:55", 6021, 6019, 6020)
        candles = with_bar(candles, "12:00", 6031, 6029, 6030)  # after the cutoff: never read
        em = d.entry_em(spx, vix, "11:00:00")
        m = d.measures(candles, "11:00:00", "CALL", short, spx, vix)
        self.assertEqual(m["d60Pts"], short - 6020)
        self.assertEqual(m["d60"], (short - 6020) / em)
        # the 11:55 bar is invalid: the latest valid bar in the window is 11:50
        bad = with_bar(candles, "11:55", 6019, 6021, 6020)  # high < low
        m = d.measures(bad, "11:00:00", "CALL", short, spx, vix)
        self.assertEqual(m["d60Pts"], short - 6010)
        # neither bar in the window is valid: null (11:45 is too early to stand in)
        bad = with_bar(bad, "11:50", 6011, 6009, float("nan"))
        m = d.measures(bad, "11:00:00", "CALL", short, spx, vix)
        self.assertIsNone(m["d60"])
        self.assertIsNone(m["d60Pts"])
        self.assertIsNone(m["near60"])
        # put distance is close - short
        m = d.measures(candles, "11:00:00", "PUT", 5970.0, spx, vix)
        self.assertEqual(m["d60Pts"], 6020 - 5970.0)
        self.assertEqual(m["initialPts"], spx - 5970.0)
        # no bar in the window (the data ends early): null
        m = d.measures(flat_day(spx, end=10 * 60 + 45), "10:30:00", "CALL", short, spx, vix)
        self.assertIsNone(m["d30"])

    def test_parity_null_horizon(self):
        spx, vix = 6000.0, 20.0
        candles = flat_day(spx)
        m = d.measures(candles, "14:50:00", "CALL", 6030.0, spx, vix)
        self.assertIsNotNone(m["d30"])  # 15:20 <= 15:45
        self.assertIsNone(m["d60"])  # 15:50 > 15:45
        self.assertIsNone(m["d120"])
        self.assertIsNone(m["d60Pts"])
        self.assertIsNone(m["move60Pts"])
        self.assertIsNone(m["near60"])
        m = d.measures(candles, "13:50:00", "CALL", 6030.0, spx, vix)
        self.assertIsNotNone(m["d60"])
        self.assertIsNone(m["d120"])  # 15:50 > 15:45
        m = d.measures(candles, "13:45:00", "CALL", 6030.0, spx, vix)
        self.assertIsNotNone(m["d120"])  # 15:45 is not after exitBy
        # a non-positive EM nulls every EM field and the fixed horizons, but not the close points
        m = d.measures(candles, "11:00:00", "CALL", 6030.0, spx, 0.0)
        for key in ("d30", "d60", "d120", "close", "d30Pts", "d60Pts", "d120Pts", "near60"):
            self.assertIsNone(m[key], key)
        self.assertEqual(m["closePts"], 30.0)

    def test_close_distance_window(self):
        spx, vix, short = 6000.0, 20.0, 6030.0
        em = d.entry_em(spx, vix, "11:00:00")
        m = d.measures(flat_day(spx), "11:00:00", "CALL", short, spx, vix)
        self.assertEqual(m["closePts"], 30.0)
        self.assertEqual(m["close"], 30.0 / em)
        self.assertFalse(m["itmClose"])
        # last bar 15:55 still counts; 15:50 does not
        self.assertEqual(d.measures(flat_day(spx, end=15 * 60 + 55), "11:00:00", "CALL", short, spx, vix)["closePts"],
                         30.0)
        m = d.measures(flat_day(spx, end=15 * 60 + 50), "11:00:00", "CALL", short, spx, vix)
        self.assertIsNone(m["closePts"])
        self.assertIsNone(m["close"])
        self.assertIsNone(m["itmClose"])
        # the last valid bar is what counts: an invalid 16:00 bar falls back to 15:55
        candles = with_bar(flat_day(spx), "15:55", 6036, 6034, 6035)
        candles = with_bar(candles, "16:00", 6001, 6002, 6000)  # high < low
        m = d.measures(candles, "11:00:00", "CALL", short, spx, vix)
        self.assertEqual(m["closePts"], -5.0)
        self.assertTrue(m["itmClose"])
        # a bar after 16:00 is the last valid bar and lies outside the window
        candles = flat_day(spx, end=16 * 60 + 5)
        self.assertIsNone(d.measures(candles, "11:00:00", "CALL", short, spx, vix)["closePts"])
        # exactly at the strike is not out of the money
        m = d.measures(flat_day(short), "11:00:00", "PUT", short, spx, vix)
        self.assertEqual(m["closePts"], 0.0)
        self.assertTrue(m["itmClose"])

    def test_decomposition_identity(self):
        spx, vix = 6003.17, 18.3
        candles = with_bar(flat_day(6000.0), "12:25", 6012.9, 6000.1, 6011.43)
        for side, short in (("CALL", 6040.0), ("PUT", 5965.0)):
            m = d.measures(candles, "11:30:00", side, short, spx, vix)
            self.assertEqual(m["d60Pts"], m["initialPts"] - m["move60Pts"])
            adverse = 6011.43 - spx if side == "CALL" else spx - 6011.43
            self.assertAlmostEqual(m["move60Pts"], adverse, delta=1e-9)
            self.assertEqual(m["near60"], m["d60"] <= 0.5)
        # near-strike at exactly 0.5 EM
        em = d.entry_em(6000.0, 20.0, "11:00:00")
        price = 6000.0
        short = price + 0.5 * em
        m = d.measures(flat_day(price), "11:00:00", "CALL", short, 6000.0, 20.0)
        self.assertEqual(m["near60"], m["d60"] <= 0.5)


class LoadTest(unittest.TestCase):

    def test_load_candles_parses_like_the_engine(self):
        content = {"market_data": {"spx": {"candles_5m": [
            {"t": "9:35", "o": 1, "h": 2, "l": 1, "c": 1.5, "vwap": 1},  # one-digit hour
            {"t": "09：40", "o": 1, "h": 2, "l": 1, "c": 1.5, "vwap": 1},  # full-width colon
            {"t": "09:45:00", "o": 1, "h": 2, "l": 1, "c": 1.5, "vwap": 1},
            {"t": "09:50", "o": 1, "h": 2, "l": 1, "c": 1.5},  # no vwap: dropped
            {"t": "09:55", "o": 1, "h": "2", "l": 1, "c": 1.5, "vwap": 1},  # text: dropped
            {"t": "10:00", "o": 1, "h": True, "l": 1, "c": 1.5, "vwap": 1},  # boolean: dropped
            {"t": "bad", "o": 1, "h": 2, "l": 1, "c": 1.5, "vwap": 1},  # no time: dropped
            {"t": "10:05", "o": 1, "h": 1, "l": 2, "c": 1.5, "vwap": 1},  # invalid bar: kept
        ]}}}
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "2026-05-04.json").write_text(json.dumps(content, ensure_ascii=False), encoding="utf-8")
            Path(tmp, "2026-05-05.json").write_text('{"session":"closed"}', encoding="utf-8")
            candles = d.load_candles(tmp, "2026-05-04")
            self.assertEqual(d.load_candles(tmp, "2026-05-05"), [])
        self.assertEqual(candles, [("09:35", 2.0, 1.0, 1.5), ("09:40", 2.0, 1.0, 1.5), ("09:45", 2.0, 1.0, 1.5),
                                   ("10:05", 1.0, 2.0, 1.5)])


class ParityTest(unittest.TestCase):

    def test_parity_detects_mismatch_and_null_mismatch(self):
        spx, vix = 6000.0, 20.0
        candles = flat_day(spx)
        with tempfile.TemporaryDirectory() as tmp:
            raw_file(tmp, "2026-05-04", candles)
            good = [engine_trade(d.measures(candles, t, "CALL", 6030.0, spx, vix), "2026-05-04", t, "CALL",
                                 6030.0, spx, vix) for t in ("11:00:00", "14:50:00")]
            self.assertEqual(d.parity_problems(run_with(good), tmp), [])

            off = json.loads(json.dumps(good))
            off[0]["distanceAt60mEm"] += 2e-9
            problems = d.parity_problems(run_with(off), tmp)
            self.assertEqual(len(problems), 1)
            self.assertIn("distanceAt60mEm", problems[0])
            close = json.loads(json.dumps(good))
            close[0]["distanceAt60mEm"] += 5e-10  # within the tolerance
            self.assertEqual(d.parity_problems(run_with(close), tmp), [])

            null = json.loads(json.dumps(good))
            null[1]["distanceAt60mEm"] = 0.1  # the engine has a value where the port has none
            null[0]["closeDistancePts"] = None  # and the other way round
            problems = d.parity_problems(run_with(null), tmp)
            self.assertEqual(len(problems), 2)
            self.assertTrue(any("distanceAt60mEm" in p and "14:50" in p for p in problems))
            self.assertTrue(any("closeDistancePts" in p for p in problems))

            em = json.loads(json.dumps(good))
            em[0]["entryEmPts"] *= 1.001
            self.assertTrue(any("entryEmPts" in p for p in d.parity_problems(run_with(em), tmp)))

            otm = json.loads(json.dumps(good))
            otm[0]["closeOtm"] = False
            self.assertTrue(any("closeOtm" in p for p in d.parity_problems(run_with(otm), tmp)))

            missing = json.loads(json.dumps(good))
            missing[0]["date"] = "2026-05-06"
            self.assertTrue(any("2026-05-06" in p for p in d.parity_problems(run_with(missing), tmp)))

            other_exit = run_with(good)
            other_exit["strategy"]["settings"]["exitBy"] = "15:30"
            self.assertTrue(any("exitBy" in p for p in d.parity_problems(other_exit, tmp)))

    def test_parity_checks_expiration_and_entry_facts(self):
        spx, vix = 6000.0, 20.0
        candles = flat_day(spx)
        with tempfile.TemporaryDirectory() as tmp:
            raw_file(tmp, "2026-05-04", candles)
            good = [engine_trade(d.measures(candles, "11:00:00", "CALL", 6030.0, spx, vix), "2026-05-04",
                                 "11:00:00", "CALL", 6030.0, spx, vix)]
            self.assertEqual(d.parity_problems(run_with(good), tmp), [])

            other_close = run_with(good)
            other_close["manifest"]["assumptions"]["pricing"]["time"]["expiration"] = "16:15"
            problems = d.parity_problems(other_close, tmp)
            self.assertEqual(len(problems), 1)
            self.assertIn("expiration", problems[0])
            no_manifest = run_with(good)
            del no_manifest["manifest"]
            self.assertTrue(any("expiration" in p for p in d.parity_problems(no_manifest, tmp)))

            spx_off = json.loads(json.dumps(good))
            spx_off[0]["spxAtEntry"] = spx + 0.01
            problems = d.parity_problems(run_with(spx_off), tmp)
            self.assertEqual(len(problems), 1)
            self.assertIn("spxAtEntry", problems[0])
            vix_off = json.loads(json.dumps(good))
            vix_off[0]["vixAtEntry"] = vix + 0.01
            problems = d.parity_problems(run_with(vix_off), tmp)
            self.assertEqual(len(problems), 1)
            self.assertIn("vixAtEntry", problems[0])


def trace_row(day, time, call=(6030.0, 6040.0), put=(5970.0, 5960.0)):
    def cand(direction, strikes):
        return None if strikes is None else {"direction": direction, "shortStrike": strikes[0],
                                             "longStrike": strikes[1]}
    return {"date": day, "time": time, "candidates": {"call": cand("BEAR_CALL", call), "put": cand("BULL_PUT", put)}}


class StrikeTest(unittest.TestCase):

    def test_strike_problems(self):
        control = run_with([], trace=[trace_row("2026-05-04", "11:00:00"), trace_row("2026-05-04", "11:05:00"),
                                      trace_row("2026-05-05", "11:00:00", put=None)], run_id="control")

        def trade(day, time, side, short, long):
            return {"date": day, "entryTime": time, "side": side, "shortStrike": short, "longStrike": long}

        ok = run_with([trade("2026-05-04", "11:05:00", "CALL", 6030.0, 6040.0),
                       trade("2026-05-04", "11:00:00", "PUT", 5970.0, 5960.0)], run_id="cand")
        self.assertEqual(d.strike_problems(control, ok), [])

        bad = run_with([trade("2026-05-04", "11:05:00", "CALL", 6035.0, 6045.0),  # other strikes
                        trade("2026-05-04", "11:00:00", "PUT", 5970.0, 5965.0),  # other long strike
                        trade("2026-05-04", "11:10:00", "CALL", 6030.0, 6040.0),  # no control trace row
                        trade("2026-05-05", "11:00:00", "PUT", 5970.0, 5960.0)],  # no put candidate
                       run_id="cand")
        problems = d.strike_problems(control, bad)
        self.assertEqual(len(problems), 4)
        self.assertTrue(any("11:10" in p for p in problems))
        self.assertTrue(any("2026-05-05" in p for p in problems))


# ---------------------------------------------------------------- Task 2: units, pairs, cells, arms, overlap

DAY = "2026-05-04"
DEV = ("2026-04-01", "2026-08-31")
CALL_1100, PUT_1100 = (6030.0, 6040.0), (5970.0, 5960.0)
CALL_1130, PUT_1130 = (6040.0, 6050.0), (5980.0, 5970.0)


def scored_row(day, time, spx, vix, call, put, call_score=0, put_score=0, rules=None):
    row = trace_row(day, time, call=call, put=put)
    row.update({"callScore": call_score, "putScore": put_score, "ruleResults": rules or {"positive-gamma": "TRUE"},
                "facts": {"spx": spx, "vix": vix, "add": 100.0}})
    return row


def plain_trade(day, time, side, short, long=None, spx=6000.0, vix=20.0, d60=0.8, otm=True, em=50.0):
    return {"date": day, "entryTime": time, "side": side, "shortStrike": short,
            "longStrike": long if long is not None else (short + 10 if side == "CALL" else short - 10),
            "spxAtEntry": spx, "vixAtEntry": vix, "entryFacts": {"spx": spx, "vix": vix}, "entryEmPts": em,
            "distanceAt30mEm": d60, "distanceAt60mEm": d60, "distanceAt120mEm": d60,
            "closeDistanceEm": None if otm is None else (1.0 if otm else -1.0), "closeOtm": otm}


def market_day():
    """A day whose path moves, so that every cell has its own values."""
    candles = flat_day(6000.0)
    candles = with_bar(candles, "11:20", 6006, 6004, 6005)
    candles = with_bar(candles, "11:55", 6016, 6014, 6015)
    candles = with_bar(candles, "12:25", 5991, 5989, 5990)
    return candles


def control_trace(day=DAY, put_1100=PUT_1100, with_1130=True):
    rows = [scored_row(day, "11:00:00", 6000.0, 20.0, CALL_1100, put_1100, call_score=6, put_score=2,
                       rules={"call-below-vwap": "TRUE", "put-above-vwap": "FALSE"})]
    if with_1130:
        rows.append(scored_row(day, "11:30:00", 6010.0, 19.0, CALL_1130, PUT_1130, call_score=3, put_score=5,
                               rules={"call-below-vwap": "FALSE", "put-above-vwap": "TRUE"}))
    return rows


def candidate_trace(day=DAY):
    return [scored_row(day, "11:30:00", 6010.0, 19.0, CALL_1130, PUT_1130, call_score=1, put_score=6,
                       rules={"call-below-vwap": "FALSE", "put-above-vwap": "TRUE"})]


class ClassifyTest(unittest.TestCase):

    def test_classes(self):
        control = run_with([plain_trade("2026-05-04", "11:00:00", "CALL", 6030.0),
                            plain_trade("2026-05-05", "11:00:00", "CALL", 6030.0),
                            plain_trade("2026-05-06", "11:00:00", "CALL", 6030.0),
                            plain_trade("2026-05-07", "11:00:00", "PUT", 5970.0)], run_id="control")
        candidate = run_with([plain_trade("2026-05-04", "11:00:00", "CALL", 6030.0),  # identical
                              plain_trade("2026-05-05", "11:30:00", "CALL", 6040.0),  # replaced, same side
                              plain_trade("2026-05-06", "11:15:00", "PUT", 5970.0),  # replaced, other side
                              plain_trade("2026-05-08", "11:00:00", "PUT", 5970.0)],  # added
                             run_id="cand")
        classes = d.classify(control, candidate)
        self.assertEqual(classes["identical"], ["2026-05-04"])
        self.assertEqual(classes["replaced"], ["2026-05-05", "2026-05-06"])
        self.assertEqual(classes["removed"], ["2026-05-07"])
        self.assertEqual(classes["added"], ["2026-05-08"])
        self.assertEqual(classes["earlier"], [])
        self.assertEqual(classes["problems"], [])
        # same time and side, other strikes: not identical
        other = run_with([plain_trade("2026-05-04", "11:00:00", "CALL", 6030.0, long=6045.0)], run_id="cand")
        self.assertEqual(d.classify(control, other)["replaced"], ["2026-05-04"])

    def test_earlier_entry_reported_and_excluded(self):
        control = run_with([plain_trade(DAY, "11:30:00", "CALL", 6040.0),
                            plain_trade("2026-05-05", "11:00:00", "CALL", 6030.0)], run_id="control")
        candidate = run_with([plain_trade(DAY, "11:00:00", "PUT", 5970.0),
                              plain_trade("2026-05-05", "11:30:00", "CALL", 6040.0)], run_id="cand")
        classes = d.classify(control, candidate)
        self.assertEqual(classes["earlier"], [DAY])
        self.assertEqual(classes["replaced"], ["2026-05-05"])
        self.assertEqual(len(classes["problems"]), 1)
        self.assertIn(DAY, classes["problems"][0])
        self.assertIn("earlier", classes["problems"][0])
        with tempfile.TemporaryDirectory() as tmp:
            for day in (DAY, "2026-05-05"):
                raw_file(tmp, day, market_day())
            control["details"]["trace"] = control_trace() + control_trace("2026-05-05")
            candidate["details"]["trace"] = candidate_trace() + candidate_trace("2026-05-05")
            pairs = d.pairs(control, candidate, "E005", tmp)
        self.assertEqual([p["date"] for p in pairs], ["2026-05-05"])


class PairTest(unittest.TestCase):

    def run_pair(self, cand_side, label="E005", control_facts_spx=6000.0, trace=None, cand_trace=None):
        candles = market_day()
        ct = plain_trade(DAY, "11:00:00", "CALL", CALL_1100[0], CALL_1100[1], spx=control_facts_spx, vix=20.0)
        strikes = CALL_1130 if cand_side == "CALL" else PUT_1130
        kt = plain_trade(DAY, "11:30:00", cand_side, strikes[0], strikes[1], spx=6010.0, vix=19.0)
        control = run_with([ct], trace=trace if trace is not None else control_trace(), run_id="control")
        candidate = run_with([kt], trace=cand_trace if cand_trace is not None else candidate_trace(),
                             run_id="cand")
        with tempfile.TemporaryDirectory() as tmp:
            raw_file(tmp, DAY, candles)
            return candles, d.pairs(control, candidate, label, tmp)

    def test_same_direction_cells_coincide(self):
        candles, pairs = self.run_pair("CALL")
        self.assertEqual(len(pairs), 1)
        p = pairs[0]
        self.assertEqual((p["date"], p["label"], p["family"], p["period"]), (DAY, "E005", "E005", "dev"))
        self.assertEqual((p["direction"], p["delay"]), ("same", 30))
        cells = p["cells"]
        self.assertEqual(cells["OO"], d.measures(candles, "11:00:00", "CALL", CALL_1100[0], 6000.0, 20.0))
        self.assertEqual(cells["RR"], d.measures(candles, "11:30:00", "CALL", CALL_1130[0], 6010.0, 19.0))
        self.assertNotEqual(cells["OO"], cells["RR"])
        self.assertEqual(cells["OR"], cells["OO"])
        self.assertEqual(cells["RO"], cells["RR"])
        self.assertEqual(p["unavailable"], [])
        self.assertEqual(d.cell_problems(pairs), [])
        # both direction contrasts are exactly zero
        self.assertEqual(cells["RR"]["d60Pts"] - cells["RO"]["d60Pts"], 0.0)
        self.assertEqual(cells["OR"]["d60"] - cells["OO"]["d60"], 0.0)
        # a control trade whose entry facts differ from its trace row breaks OR = OO: reported
        _, pairs = self.run_pair("CALL", control_facts_spx=6000.5)
        problems = d.cell_problems(pairs)
        self.assertEqual(len(problems), 1)
        self.assertIn(DAY, problems[0])
        self.assertIn("OR", problems[0])

    def test_opposite_direction_cells_use_named_direction(self):
        candles, pairs = self.run_pair("PUT", label="E009-9b")
        p = pairs[0]
        self.assertEqual((p["direction"], p["delay"], p["family"]), ("opposite", 30, "E009"))
        cells, specs = p["cells"], p["cellSpecs"]
        # RO: replacement time, the original direction (CALL), from the control trace row at 11:30
        self.assertEqual(cells["RO"], d.measures(candles, "11:30:00", "BEAR_CALL", CALL_1130[0], 6010.0, 19.0))
        self.assertEqual((specs["RO"]["time"], specs["RO"]["side"], specs["RO"]["shortStrike"],
                          specs["RO"]["longStrike"]), ("11:30:00", "CALL", *CALL_1130))
        # OR: original time, the replacement direction (PUT), from the control trace row at 11:00
        self.assertEqual(cells["OR"], d.measures(candles, "11:00:00", "BULL_PUT", PUT_1100[0], 6000.0, 20.0))
        self.assertEqual((specs["OR"]["time"], specs["OR"]["side"], specs["OR"]["shortStrike"]),
                         ("11:00:00", "PUT", PUT_1100[0]))
        self.assertEqual(cells["RR"], d.measures(candles, "11:30:00", "PUT", PUT_1130[0], 6010.0, 19.0))
        self.assertNotEqual(cells["RO"], cells["RR"])
        self.assertNotEqual(cells["OR"], cells["OO"])
        self.assertEqual(d.cell_problems(pairs), [])
        # the trace rows: control at both times, candidate at the replacement time
        self.assertEqual(p["controlOriginal"]["callScore"], 6)
        self.assertEqual(p["controlOriginal"]["ruleResults"]["call-below-vwap"], "TRUE")
        self.assertEqual(p["controlOriginal"]["facts"]["spx"], 6000.0)
        self.assertEqual((p["controlReplacement"]["callScore"], p["controlReplacement"]["putScore"]), (3, 5))
        self.assertEqual((p["candidateReplacement"]["callScore"], p["candidateReplacement"]["putScore"]), (1, 6))
        self.assertEqual(p["candidateReplacement"]["ruleResults"]["put-above-vwap"], "TRUE")
        # a missing hypothetical candidate or row gives None and is listed, not dropped
        _, pairs = self.run_pair("PUT", trace=control_trace(put_1100=None))
        self.assertEqual(len(pairs), 1)
        self.assertIsNone(pairs[0]["cells"]["OR"])
        self.assertEqual(pairs[0]["unavailable"], ["OR"])
        _, pairs = self.run_pair("PUT", trace=control_trace(with_1130=False))
        self.assertIsNone(pairs[0]["cells"]["RO"])
        self.assertIsNone(pairs[0]["controlReplacement"])
        self.assertEqual(pairs[0]["unavailable"], ["RO"])
        self.assertEqual(d.cell_problems(pairs), [])


def experiment_pairs(tmp, specs):
    """pairs() for several labels on DAY: specs = [(label, side, time, strikes)]."""
    raw_file(tmp, DAY, market_day())
    control = run_with([plain_trade(DAY, "11:00:00", "CALL", *CALL_1100)],
                       trace=control_trace() + [scored_row(DAY, "11:45:00", 6012.0, 19.0, (6045.0, 6055.0),
                                                           (5985.0, 5975.0))], run_id="control")
    facts = {"11:30:00": (6010.0, 19.0), "11:45:00": (6012.0, 19.0)}
    out = []
    for label, side, time, strikes in specs:
        spx, vix = facts[time]
        candidate = run_with([plain_trade(DAY, time, side, *strikes, spx=spx, vix=vix)],
                             trace=[scored_row(DAY, time, spx, vix, CALL_1130, PUT_1130)], run_id=label)
        out += d.pairs(control, candidate, label, tmp)
    return out


class DedupTest(unittest.TestCase):

    def test_identical_replacements_collapse(self):
        with tempfile.TemporaryDirectory() as tmp:
            pairs = experiment_pairs(tmp, [("E009-9a", "CALL", "11:30:00", CALL_1130),
                                           ("E009-9b", "CALL", "11:30:00", CALL_1130),
                                           ("E005", "CALL", "11:30:00", CALL_1130),
                                           ("E003a", "CALL", "11:45:00", (6045.0, 6055.0))])
        self.assertEqual(len(pairs), 4)
        distinct = d.distinct_by_date(pairs)
        self.assertEqual(list(distinct), [DAY])
        records = distinct[DAY]
        self.assertEqual(len(records), 2)
        first = next(r for r in records if r["replacement"]["entryTime"] == "11:30:00")
        self.assertEqual(first["labels"], ["E009-9a", "E009-9b", "E005"])
        self.assertEqual(first["families"], ["E009", "E005"])
        self.assertEqual(sorted(first["candidateByLabel"]), ["E005", "E009-9a", "E009-9b"])
        self.assertEqual(first["cells"], pairs[0]["cells"])
        other = next(r for r in records if r["replacement"]["entryTime"] == "11:45:00")
        self.assertEqual(other["labels"], ["E003a"])
        # one value per date: the median over the distinct replacements, not over the four records
        values = d.date_values(distinct, lambda r: r["cells"]["RR"]["d60Pts"] - r["cells"]["OO"]["d60Pts"])
        expected = (first["cells"]["RR"]["d60Pts"] - first["cells"]["OO"]["d60Pts"]
                    + other["cells"]["RR"]["d60Pts"] - other["cells"]["OO"]["d60Pts"]) / 2
        self.assertEqual(values, {DAY: expected})
        # a record without a value does not count; a date without any value is left out
        self.assertEqual(d.date_values(distinct, lambda r: None), {})

    def test_mixed_direction_date_in_both_subgroups(self):
        with tempfile.TemporaryDirectory() as tmp:
            pairs = experiment_pairs(tmp, [("E005", "CALL", "11:30:00", CALL_1130),
                                           ("E003a", "PUT", "11:30:00", PUT_1130),
                                           ("E003b", "PUT", "11:30:00", PUT_1130)])
        distinct = d.distinct_by_date(pairs)
        groups = d.direction_subgroups(distinct)
        self.assertEqual([len(groups["same"][DAY]), len(groups["opposite"][DAY])], [1, 1])
        self.assertEqual(groups["same"][DAY][0]["labels"], ["E005"])
        self.assertEqual(groups["opposite"][DAY][0]["labels"], ["E003a", "E003b"])
        self.assertEqual(d.mixed_dates(distinct), [DAY])
        only_same = d.distinct_by_date([p for p in pairs if p["direction"] == "same"])
        self.assertEqual(d.mixed_dates(only_same), [])
        self.assertEqual(d.direction_subgroups(only_same)["opposite"], {})


class ThreeArmsTest(unittest.TestCase):

    def runs(self):
        control = run_with([plain_trade("2026-05-04", "11:00:00", "CALL", 6030.0, d60=0.3, otm=True),
                            plain_trade("2026-05-05", "11:00:00", "CALL", 6030.0, d60=0.8, otm=True),
                            plain_trade("2026-05-06", "11:00:00", "CALL", 6030.0, d60=0.4, otm=False),
                            plain_trade("2026-05-08", "11:00:00", "CALL", 6030.0, d60=None, otm=None),
                            plain_trade("2026-09-02", "11:00:00", "CALL", 6030.0, d60=0.1, otm=False)],
                           run_id="control")
        candidate = run_with([plain_trade("2026-05-04", "11:00:00", "CALL", 6030.0, d60=0.3, otm=True),
                              plain_trade("2026-05-05", "11:30:00", "PUT", 5970.0, d60=0.2, otm=False),
                              plain_trade("2026-05-07", "11:00:00", "CALL", 6030.0, d60=0.1, otm=True),
                              plain_trade("2026-05-08", "11:30:00", "CALL", 6040.0, d60=0.9, otm=True)],
                             run_id="cand")
        return control, candidate

    def test_three_arms_decomposition(self):
        control, candidate = self.runs()
        arms = d.three_arms(control, candidate, DEV)
        self.assertEqual(arms["arms"]["B"], {"trades": 4, "near": (2, 3), "itm": (1, 3)})
        self.assertEqual(arms["arms"]["F"], {"trades": 1, "near": (1, 1), "itm": (0, 1)})
        self.assertEqual(arms["arms"]["C"], {"trades": 4, "near": (3, 4), "itm": (1, 4)})
        near, itm = arms["decomposition"]["near"], arms["decomposition"]["itm"]
        self.assertEqual(near, {"B": 2, "F": 1, "C": 3, "CminusB": 1, "FminusB": -1, "CminusF": 2,
                                "replacedDays": 1, "addedDays": 1})
        self.assertEqual(itm, {"B": 1, "F": 0, "C": 1, "CminusB": 0, "FminusB": -1, "CminusF": 1,
                               "replacedDays": 1, "addedDays": 0})
        self.assertEqual(arms["exposure"], {"near": 2, "itm": 1})
        self.assertEqual(arms["classes"], {"identical": 1, "replaced": 2, "removed": 1, "added": 1, "earlier": 0})
        q60 = arms["quality"]["60"]
        self.assertEqual((q60["n"], q60["better"], q60["worse"], q60["tie"]), (1, 0, 1, 0))
        self.assertEqual(arms["quality"]["itm"]["worse"], 1)
        # the reference period has one version 3 trade only
        ref = d.three_arms(control, candidate, ("2026-09-01", "2026-11-24"))
        self.assertEqual(ref["arms"]["B"]["trades"], 1)
        self.assertEqual(ref["decomposition"]["near"]["FminusB"], -1)
        # an "identical" candidate trade with other outcomes breaks the identity: assertion
        candidate["details"]["trades"][0]["distanceAt60mEm"] = 0.9
        with self.assertRaises(AssertionError):
            d.three_arms(control, candidate, DEV)


class OverlapTest(unittest.TestCase):

    def test_overlap_matrix(self):
        classes = {"A": {"replaced": ["2026-05-01", "2026-05-02", "2026-09-10"], "removed": ["2026-05-03"],
                         "earlier": []},
                   "B": {"replaced": ["2026-05-02"], "removed": ["2026-05-01", "2026-05-04"], "earlier": []}}
        table = d.overlap(classes)
        self.assertEqual(table["labels"], ["A", "B"])
        self.assertEqual(table["blocked"], [[4, 2], [2, 3]])
        self.assertEqual(table["replaced"], [[3, 1], [1, 1]])
        self.assertEqual(table["removed"], [[1, 0], [0, 2]])
        dev = d.overlap(classes, DEV)
        self.assertEqual(dev["blocked"], [[3, 2], [2, 3]])
        self.assertEqual(dev["replaced"], [[2, 1], [1, 1]])


# ---------------------------------------------------------------- Task 3: contrasts, classification, report, CLI

def dated(dev=(), ref=(), em=None):
    """values_by_date from development and reference values (points); EM = points / 50 unless given."""
    out = {}
    for i, v in enumerate(dev):
        out[f"2026-05-{i + 1:02d}" if i < 28 else f"2026-06-{i - 27:02d}"] = None if v is None else (
            v, v / 50 if em is None else em[i])
    for i, v in enumerate(ref):
        out[f"2026-09-{i + 1:02d}"] = None if v is None else (v, v / 50)
    return out


def loo(same=5, opposite=1, sign=-1):
    """Leave-one-family-out stats that all keep the direction (sign)."""
    values = [sign] * same + [-sign] * opposite
    stats = d.contrast(dated(values))["dev"]["pts"]
    return {family: stats for family in d.FAMILY_ORDER}


def classify(values, ref=(-1,) * 6, em=None, claimed=-1, leave=None):
    c = d.contrast(dated(values, ref, em))
    return d.classify_contrast(c["dev"]["pts"], c["dev"]["em"], c["ref"]["pts"],
                               leave if leave is not None else loo(sign=claimed), claimed)


class ContrastTest(unittest.TestCase):

    def test_minimum_counts_non_tied_only(self):
        values = [-1.0] * 9 + [0.0] * 5 + [None] * 3
        c = d.contrast(dated(values, ref=[-1, 0, None]))
        dev = c["dev"]["pts"]
        self.assertEqual((dev["n"], dev["nonTied"], dev["tie"], dev["better"], dev["worse"]), (14, 9, 5, 0, 9))
        self.assertEqual(c["dev"]["incomplete"], 3)
        self.assertEqual((c["ref"]["pts"]["n"], c["ref"]["pts"]["nonTied"], c["ref"]["incomplete"]), (2, 1, 1))
        self.assertEqual(c["dev"]["em"]["worse"], 9)
        label, reason = classify(values)
        self.assertEqual(label, "insufficient")
        self.assertIn("9", reason)
        label, _ = classify([-1.0] * 10 + [0.0] * 5 + [None] * 3)
        self.assertEqual(label, "supported")

    def test_one_third_margin(self):
        self.assertEqual(classify([-1.0] * 7 + [2.0] * 3)[0], "supported")  # 7 vs 3: 4 >= 10 / 3
        self.assertEqual(classify([-1.0] * 14 + [2.0] * 7)[0], "supported")  # 14 vs 7: 7 >= 21 / 3
        label, reason = classify([-1.0] * 6 + [2.0] * 4)  # 6 vs 4: 2 < 10 / 3
        self.assertEqual(label, "inconclusive")
        self.assertIn("no clear direction", reason)
        label, _ = classify([-1.0] * 13 + [2.0] * 7)  # 13 vs 7: 6 < 20 / 3
        self.assertEqual(label, "inconclusive")
        # the median of the non-zero values: zeros are left out
        c = d.contrast(dated([-3.0, -2.0, 0.0, 0.0, 0.0, 5.0]))["dev"]["pts"]
        self.assertEqual((c["median"], c["medianNonZero"]), (0.0, -2.0))

    def test_points_em_disagreement_caps_inconclusive(self):
        values = [-1.0] * 8 + [1.0] * 2
        label, reason = classify(values, em=[0.1] * 8 + [-0.1] * 2)  # EM clearly the other way
        self.assertEqual(label, "inconclusive")
        self.assertIn("EM", reason)
        label, reason = classify(values, em=[0.1] * 5 + [-0.1] * 5)  # EM without a clear direction
        self.assertEqual(label, "inconclusive")
        self.assertIn("EM", reason)
        self.assertEqual(classify(values)[0], "supported")

    def test_reference_development_only_below_5(self):
        values = [-1.0] * 10
        label, reason = classify(values, ref=[-1.0] * 4 + [0.0] * 3)
        self.assertEqual(label, "inconclusive (development only)")
        self.assertIn("development only", reason)
        # with another failure as well, still labelled development only
        label, reason = classify(values, ref=[-1.0] * 4, em=[0.1] * 10)
        self.assertEqual(label, "inconclusive (development only)")
        self.assertIn("EM", reason)
        self.assertEqual(classify(values, ref=[-1.0] * 5)[0], "supported")
        self.assertEqual(classify(values, ref=[-1.0] * 3 + [1.0] * 2)[0], "supported")  # strictly more, no margin

    def test_reference_disagreement(self):
        values = [-1.0] * 10
        for ref in ([-1.0] * 3 + [1.0] * 3, [1.0] * 4 + [-1.0] * 2):
            label, reason = classify(values, ref=ref)
            self.assertEqual(label, "inconclusive")
            self.assertIn("reference", reason)
            self.assertNotIn("development only", reason)

    def test_leave_one_family_out(self):
        self.assertEqual(d.FAMILY_ORDER, ("E005", "E009", "E003a", "E003b", "E007"))

        def record(day, labels, v):
            return {"date": day, "labels": labels, "v": v}

        days = [f"2026-05-{i:02d}" for i in range(1, 13)]
        by_date = {}
        for day in days[:6]:  # negative dates carried by E009 only (9a and 9b, one family)
            by_date[day] = [record(day, ["E009-9a", "E009-9b"], -1.0)]
        for day in days[6:9]:  # positive dates from E005 and E003a together
            by_date[day] = [record(day, ["E005", "E003a"], 1.0)]
        by_date[days[9]] = [record(days[9], ["E009-9a"], -1.0), record(days[9], ["E007"], 3.0)]
        value = lambda r: (r["v"], r["v"])
        out = d.leave_one_family_out(by_date, value)
        self.assertEqual(list(out), list(d.FAMILY_ORDER))
        # without E009 both 9a and 9b go; the mixed date keeps only E007's value
        self.assertEqual((out["E009"]["pos"], out["E009"]["neg"]), (4, 0))
        # without E005 the shared E005 + E003a records stay (E003a remains); the mixed date's median is +1
        self.assertEqual((out["E005"]["pos"], out["E005"]["neg"]), (4, 6))
        # without E007 the mixed date keeps only its E009 value
        self.assertEqual((out["E007"]["pos"], out["E007"]["neg"]), (3, 7))
        self.assertEqual((out["E003b"]["pos"], out["E003b"]["neg"], out["E003b"]["tie"]), (4, 6, 0))
        # a family that flips the direction makes the contrast inconclusive and is named
        leave = loo()
        leave["E009"] = out["E009"]
        label, reason = classify([-1.0] * 10, leave=leave)
        self.assertEqual(label, "inconclusive")
        self.assertIn("E009", reason)
        leave["E009"] = d.contrast(dated([-1.0] * 3 + [1.0] * 3))["dev"]["pts"]  # equal: not "more"
        self.assertEqual(classify([-1.0] * 10, leave=leave)[0], "inconclusive")

    def test_not_supported_and_insufficient(self):
        label, reason = classify([1.0] * 8 + [-1.0] * 2)  # clearly positive against a negative claim
        self.assertEqual(label, "not supported")
        self.assertIn("opposite", reason)
        self.assertEqual(classify([1.0] * 9)[0], "insufficient")
        # adverse move: claim positive
        self.assertEqual(classify([1.0] * 10, ref=[1.0] * 5, claimed=1)[0], "supported")
        self.assertEqual(classify([-1.0] * 10, claimed=1, leave=loo(sign=1))[0], "not supported")
        # a majority the other way without the margin is inconclusive, not "not supported"
        self.assertEqual(classify([1.0] * 6 + [-1.0] * 4)[0], "inconclusive")
        # median of the non-zero values exactly 0: not supported
        c = d.contrast(dated([-1.0] * 5 + [1.0] * 5))
        self.assertEqual(d.classify_contrast(c["dev"]["pts"], c["dev"]["em"], c["ref"]["pts"], loo(), -1)[0],
                         "not supported")


class IncompleteTest(unittest.TestCase):

    def test_incomplete_dates_counted_through_the_pipeline(self):
        candles = flat_day(6000.0)
        oo = d.measures(candles, "11:00:00", "CALL", 6030.0, 6000.0, 20.0)
        rr_early = d.measures(candles, "11:30:00", "CALL", 6040.0, 6000.0, 20.0)
        rr_late = d.measures(candles, "14:00:00", "CALL", 6040.0, 6000.0, 20.0)  # 120-minute target after 15:45
        self.assertIsNone(rr_late["d120"])

        def record(day, rr, labels):
            return {"date": day, "labels": labels, "direction": "same", "delay": 30,
                    "cells": {"OO": oo, "RR": rr, "RO": rr, "OR": oo}}

        same = {"2026-05-04": [record("2026-05-04", rr_early, ["E005"])],
                "2026-05-05": [record("2026-05-05", rr_late, ["E005"])],
                "2026-09-02": [record("2026-09-02", rr_late, ["E007"])]}
        groups = {"all": same, "same": same, "opposite": {}}
        cset = d.contrast_set(groups)
        c120, c60 = cset["observed-same"]["120"], cset["observed-same"]["60"]
        self.assertEqual((c120["dev"]["pts"]["n"], c120["dev"]["incomplete"], c120["dev"]["records"]), (1, 1, 1))
        self.assertEqual((c120["ref"]["pts"]["n"], c120["ref"]["incomplete"]), (0, 1))
        self.assertEqual((c60["dev"]["pts"]["n"], c60["dev"]["incomplete"]), (2, 0))
        # a date keeps its value when at least one record is complete
        same["2026-05-04"].append(record("2026-05-04", rr_late, ["E003a"]))
        self.assertEqual(d.contrast_set(groups)["observed-same"]["120"]["dev"]["incomplete"], 1)
        # the delay-band and classification paths count them too
        rows = d.classifications(groups)
        self.assertEqual(next(r for r in rows if r["key"] == "observed-same")["contrast"]["dev"]["incomplete"], 0)
        row = next(r for r in d._contrast_rows(cset) if r[0].startswith("observed RR - OO, same") and r[1] == "120 min")
        self.assertEqual(row[2:5], [1, 1, 1])  # complete pairs, dates, incomplete dates


def full_fixture(tmp, control_spx=6000.0):
    """The control and six candidates on a development and a reference day; every check passes.

    E005 same-direction replacement at 11:30; E009-9a and 9b the same opposite replacement at 11:30 (collapsed, with
    different candidate scores); E003a identical; E003b removed; E007 opposite at 11:45."""
    days = (DAY, "2026-09-02")
    candles = market_day()
    for day in days:
        raw_file(tmp, day, candles)

    def trade(day, time, side, strikes, spx, vix):
        m = d.measures(candles, time, side, strikes[0], spx, vix)
        return engine_trade(m, day, time, side, strikes[0], spx, vix, long=strikes[1])

    call_1145, put_1145 = (6045.0, 6055.0), (5985.0, 5975.0)
    trace = []
    for day in days:
        rows = control_trace(day) + [scored_row(day, "11:45:00", 6012.0, 19.0, call_1145, put_1145)]
        rows[0]["facts"]["spx"] = control_spx
        trace += rows
    control = run_with([trade(day, "11:00:00", "CALL", CALL_1100, control_spx, 20.0) for day in days], trace=trace,
                       run_id="control-run")
    plans = {"E005": ("CALL", "11:30:00", CALL_1130), "E009-9a": ("PUT", "11:30:00", PUT_1130),
             "E009-9b": ("PUT", "11:30:00", PUT_1130), "E003a": "identical", "E003b": "removed",
             "E007": ("PUT", "11:45:00", put_1145)}
    facts = {"11:30:00": (6010.0, 19.0, CALL_1130, PUT_1130), "11:45:00": (6012.0, 19.0, call_1145, put_1145)}
    candidates = {}
    for lab, plan in plans.items():
        trades, rows = [], []
        for day in days:
            if plan == "identical":
                trades.append(trade(day, "11:00:00", "CALL", CALL_1100, control_spx, 20.0))
            elif plan != "removed":
                side, time, strikes = plan
                spx, vix, call, put = facts[time]
                trades.append(trade(day, time, side, strikes, spx, vix))
                rows.append(scored_row(day, time, spx, vix, call, put, call_score=1,
                                       put_score=5 if lab == "E009-9b" else 6,
                                       rules={"call-below-vwap": "FALSE", "put-above-vwap": "TRUE"}))
        candidates[lab] = run_with(trades, trace=rows, run_id=f"run-{lab}")
    return control, candidates


def status_of(report, word):
    return [c for c in report["checks"] if word in c[0]]


class ReportTest(unittest.TestCase):

    def test_render_sections(self):
        with tempfile.TemporaryDirectory() as tmp:
            control, candidates = full_fixture(tmp)
            report = d.analyse(control, candidates, tmp)
            self.assertTrue(report["ok"], report["checks"])
            text = d.render(report)
        for needle in ("## Inputs", "control-run", *(f"run-{lab}" for lab in d.LABELS), "Parity summary",
                       "12 trades", "## Checks", "## F. Sample independence", "Overlap", "Mixed-direction dates",
                       "## E. Three arms", "C - B = (F - B) + (C - F)", "## Contrasts per experiment",
                       "## Pooled contrasts (unique dates)", "complete pairs", "Timing by delay band",
                       "## D. Counterfactual cells", "## C. Strikes", "initial distance", "adverse move",
                       "## B. Direction change", "## Classification", "reason", "insufficient",
                       "Development", "Reference"):
            self.assertIn(needle, text)
        # the collapsed 9a / 9b replacement shows both experiments' candidate scores
        self.assertIn("E009-9a 1/6", text)
        self.assertIn("E009-9b 1/5", text)
        # every line naming a hypothetical cell says so
        import re
        for line in text.splitlines():
            if re.search(r"\b(RO|OR)\b", line):
                self.assertIn("hypothetical", line, line)
        # no P&L
        self.assertNotIn("netPnl", text)
        self.assertNotIn("P&L", text)

    def test_check_failures_stop_tables(self):
        with tempfile.TemporaryDirectory() as tmp:
            control, candidates = full_fixture(tmp)
            # an earlier candidate entry (parity and strikes still pass)
            early_control = json.loads(json.dumps(control))
            early_control["details"]["trace"].append(scored_row(DAY, "10:55:00", 6000.0, 20.0, CALL_1100, PUT_1100))
            early = json.loads(json.dumps(candidates))
            m = d.measures(market_day(), "10:55:00", "PUT", PUT_1100[0], 6000.0, 20.0)
            early["E007"]["details"]["trades"][0] = engine_trade(m, DAY, "10:55:00", "PUT", PUT_1100[0], 6000.0,
                                                                 20.0, long=PUT_1100[1])
            # more than one trade on a day
            twice = json.loads(json.dumps(candidates))
            twice["E005"]["details"]["trades"].append(dict(twice["E005"]["details"]["trades"][0]))
            # strikes that are not the control trace's
            strikes = json.loads(json.dumps(candidates))
            strikes["E005"]["details"]["trades"][0]["longStrike"] = 6055.0
            for ctl, runs, word in ((early_control, early, "units"), (control, twice, "units"),
                                    (control, strikes, "strikes")):
                report = d.analyse(ctl, runs, tmp)
                self.assertFalse(report["ok"])
                self.assertTrue(any(s == "FAIL" for _, s, _ in status_of(report, word)), report["checks"])
                self.assertTrue(all(s == "PASS" for _, s, _ in status_of(report, "parity")), report["checks"])
                text = d.render(report)
                self.assertIn("FAIL", text)
                self.assertNotIn("## Classification", text)
                self.assertNotIn("## Pooled contrasts", text)
            # a control trade whose facts differ from its trace row breaks OR = OO on a same-direction pair
            control2, candidates2 = full_fixture(tmp, control_spx=6000.0)
            control2["details"]["trace"][0]["facts"]["spx"] = 6000.5
            report = d.analyse(control2, candidates2, tmp)
            self.assertFalse(report["ok"])
            self.assertTrue(any(s == "FAIL" for _, s, _ in status_of(report, "cells")))

    def test_missing_candidate_row_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            control, candidates = full_fixture(tmp)
            candidates["E005"]["details"]["trace"] = []
            report = d.analyse(control, candidates, tmp)
            self.assertTrue(report["ok"])
            rows = status_of(report, "candidate trace rows")
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0][1], "WARN")
            self.assertIn("2 of 8", rows[0][2])
            text = d.render(report)
        self.assertIn("E005 missing row", text)


class FinalReviewTest(unittest.TestCase):

    def test_descriptive_timing_rows_for_opposite_pairs(self):
        with tempfile.TemporaryDirectory() as tmp:
            control, candidates = full_fixture(tmp)
            report = d.analyse(control, candidates, tmp)
            text = d.render(report)
        keys = [spec[0] for spec in d.DESCRIPTIVE_CONTRASTS]
        self.assertEqual(keys, ["timing-opposite", "replacement-direction-timing"])
        for key in keys:
            self.assertEqual(list(report["pooled"][key]), list(d.METRICS))
            self.assertEqual(list(report["perExperiment"]["E007"][key]), list(d.METRICS))
        self.assertNotIn("timing-opposite", [r["key"] for r in report["classification"]])
        self.assertNotIn("replacement-direction-timing", [r["key"] for r in report["classification"]])
        # on opposite pairs RR - OO = (RO - OO) + (RR - RO): one date, one value each
        dev = lambda key: report["pooled"][key]["60"]["dev"]["pts"]["median"]
        self.assertAlmostEqual(dev("observed-opposite"), dev("timing-opposite") + dev("direction-replacement"),
                               delta=1e-9)
        self.assertEqual(report["pooled"]["timing-opposite"]["60"]["dev"]["pts"]["n"], 1)
        self.assertIn("| timing RO - OO (RO hypothetical), opposite-direction pairs | 60 min |", text)
        self.assertIn("| RR - OR (OR hypothetical), opposite-direction pairs | close |", text)
        self.assertIn("## A. Timing", text)
        for heading in ("## B.", "## C.", "## D.", "## E.", "## F."):
            self.assertIn(heading, text)
        # facts render as changes, not inequalities
        self.assertIn("100.000 -> 100.000", text)
        self.assertNotIn("100.000 > 100.000", text)
        self.assertIn("earlier", next(n for n in d.NOTES if "Earlier" in n or "earlier entr" in n))


class CliTest(unittest.TestCase):

    def run_main(self, args):
        import contextlib
        import io
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = d.main(args)
        return code, out.getvalue()

    def test_cli_exit_codes(self):
        with tempfile.TemporaryDirectory() as tmp:
            raw = Path(tmp, "raw")
            raw.mkdir()
            control, candidates = full_fixture(raw)

            def write(name, run):
                path = Path(tmp, name)
                path.write_text(json.dumps(run), encoding="utf-8")
                return str(path)

            args = ["--control", write("control.json", control), "--raw-dir", str(raw)]
            for lab, run in candidates.items():
                args += ["--candidate", f"{lab}={write(lab + '.json', run)}"]
            code, text = self.run_main(args)
            self.assertEqual(code, 0)
            self.assertIn("## Classification", text)

            bad = json.loads(json.dumps(candidates["E005"]))
            bad["details"]["trades"][0]["distanceAt60mEm"] += 1.0
            failing = [a.replace(f"E005={Path(tmp, 'E005.json')}", f"E005={write('bad.json', bad)}") for a in args]
            code, text = self.run_main(failing)
            self.assertEqual(code, 1)
            self.assertIn("FAIL", text)
            self.assertNotIn("## Classification", text)
            self.assertNotIn("## Pooled contrasts", text)

            self.assertEqual(self.run_main([])[0], 2)
            self.assertEqual(self.run_main(args[:-2])[0], 2)  # a label missing
            self.assertEqual(self.run_main(args + ["--candidate", f"E099={Path(tmp, 'E005.json')}"])[0], 2)
            self.assertEqual(self.run_main([a.replace("control.json", "nope.json") for a in args])[0], 2)


if __name__ == "__main__":
    unittest.main()
