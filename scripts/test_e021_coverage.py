"""Synthetic tests for scripts/e021-coverage.py (no real data)."""
import importlib.util
import json
import sys
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("e021", HERE / "e021-coverage.py")
m = importlib.util.module_from_spec(spec)
sys.modules["e021"] = m
spec.loader.exec_module(m)
D = Decimal


def bar(t, h, l, c=None, **kw):
    c = (D(h) + D(l)) / 2 if c is None else D(c)
    rec = {"t": t, "o": c, "h": D(h), "l": D(l), "c": c, "vwap": c}
    rec.update(kw)
    return rec


def day(bars):
    return {"market_data": {"spx": {"candles_5m": bars}}}


FULL = [bar("09:30", 105, 100), bar("09:35", 104, 101), bar("09:40", 103, 102), bar("09:45", 103, 102),
        bar("09:50", 103, 102), bar("09:55", 103, 102)]


class RangeTests(unittest.TestCase):
    def test_full(self):
        r = m.opening_range(day(FULL + [bar("10:00", 200, 50)]))
        self.assertEqual((r["or1000Status"], r["or1000High"], r["or1000Low"], r["or1000Mid"]),
                         ("FULL", D(105), D(100), D("102.5")))
        self.assertEqual(max(r["labels"]), "09:55")                  # the 10:00 bar never counts

    def test_short_fallback_only_when_0930_absent(self):
        r = m.opening_range(day(FULL[1:]))
        self.assertEqual((r["or1000Status"], r["or1000High"], r["or1000Low"]), ("SHORT", D(104), D(101)))
        self.assertFalse(r["has0930"])

    def test_invalid_0930_is_unknown_without_fallback(self):
        bad = [bar("09:30", 99, 100)] + FULL[1:]                       # h < l
        r = m.opening_range(day(bad))
        self.assertEqual((r["or1000Status"], r["or1000Reason"], r["or1000Type"]), ("UNKNOWN", "INVALID_BAR", "FULL"))
        nulls = [dict(FULL[0], vwap=None)] + FULL[1:]
        self.assertEqual(m.opening_range(day(nulls))["or1000Reason"], "INVALID_BAR")

    def test_reasons(self):
        self.assertEqual(m.opening_range(day(FULL[2:]))["or1000Reason"], "NO_OPENING_BAR")
        self.assertEqual(m.opening_range(day(FULL[:3] + FULL[4:]))["or1000Reason"], "MISSING_BAR")
        self.assertEqual(m.opening_range(day(FULL + [FULL[2]]))["or1000Reason"], "INVALID_BAR")   # duplicate
        flat = [bar(b["t"], 100, 100) for b in FULL]
        self.assertEqual(m.opening_range(day(flat))["or1000Reason"], "ZERO_WIDTH")
        self.assertEqual(m.opening_range({})["or1000Reason"], "NO_OPENING_BAR")

    def test_pre_open_bar_ignored(self):
        r = m.opening_range(day([bar("09:25", 500, 1)] + FULL))
        self.assertEqual((r["or1000High"], r["or1000Low"]), (D(105), D(100)))


class EntryTests(unittest.TestCase):
    def setUp(self):
        self.days = {"2026-05-04": m.opening_range(day(FULL))}

    def entry(self, side, spx, pct="0.1", time="10:00:00", date="2026-05-04"):
        return m.classify_entry({"date": date, "entryTime": time, "side": side, "spx": spx, "vwap": "102",
                                 "spxVsVwapPct": pct, "emDay": "10"}, self.days, {})

    def test_positions_and_block(self):
        cases = [("CALL", "106", "ABOVE", True), ("CALL", "103", "UPPER", True), ("CALL", "102.5", "MID", False),
                 ("CALL", "101", "LOWER", False), ("PUT", "99", "BELOW", True), ("PUT", "101", "LOWER", True),
                 ("PUT", "102.5", "MID", False), ("PUT", "105", "UPPER", False)]
        for side, spx, pos, blocked in cases:
            r = self.entry(side, spx)
            self.assertEqual((r["position"], r["blocked"]), (pos, blocked), (side, spx))

    def test_vwap_agree(self):
        self.assertTrue(self.entry("CALL", "101", pct="-0.2")["vwapAgree"])
        self.assertFalse(self.entry("PUT", "101", pct="-0.2")["vwapAgree"])
        self.assertIsNone(self.entry("PUT", "101", pct="0")["vwapAgree"])
        self.assertIsNone(self.entry("PUT", "101", pct=None)["vwapAgree"])

    def test_unknown_entries(self):
        self.assertEqual(self.entry("CALL", None)["reason"], "NO_SPX")
        self.assertEqual(self.entry("CALL", "103", time="09:55:00")["reason"], "NOT_YET")
        r = m.classify_entry({"date": "2026-05-04", "entryTime": "10:00:00", "side": "CALL", "spx": "103",
                              "vwap": None, "spxVsVwapPct": None, "emDay": None}, self.days, {"2026-05-04": "x"})
        self.assertEqual((r["reason"], r["blocked"]), ("EXCLUDED_DAY", False))


class GuardAndOutputTests(unittest.TestCase):
    def test_date_guard(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, "2026-11-25.json").write_text("{}", encoding="utf-8")
            with self.assertRaises(m.ReadGuardError):
                m.load_raw(d, "2026-11-25")
            self.assertEqual(m.raw_dates(d), [])

    def test_count_end_to_end_and_create_only(self):
        with tempfile.TemporaryDirectory() as d:
            raw = Path(d, "raw")
            raw.mkdir()
            for date, bars in (("2026-05-04", FULL), ("2026-09-02", FULL[1:])):
                Path(raw, f"{date}.json").write_text(json.dumps(day(bars), default=float), encoding="utf-8")
            ex = {"source": {"runId": m.BASE_RUN}, "excludedDates": [],
                  "entries": [{"date": "2026-05-04", "entryTime": "10:00:00", "side": "CALL", "spx": "103",
                               "vwap": "102", "spxVsVwapPct": "-0.1", "emDay": "10"},
                              {"date": "2026-09-02", "entryTime": "10:30:00", "side": "PUT", "spx": "103",
                               "vwap": "102", "spxVsVwapPct": "0.1", "emDay": "10"}],
                  "steps": [{"date": "2026-05-04", "time": "10:00:00", "spx": "103", "vwap": "102",
                             "spxVsVwapPct": "0.1", "emDay": "10"}]}
            Path(d, "ex.json").write_text(json.dumps(ex), encoding="utf-8")
            check = {"days": {"2026-05-04": {"status": "FULL", "reason": None, "has0930": True, "high": "105",
                                             "low": "100"},
                              "2026-09-02": {"status": "SHORT", "reason": None, "has0930": False, "high": "104",
                                             "low": "101"}},
                     "entries": [{"date": "2026-05-04", "entryTime": "10:00:00", "side": "CALL", "status": "FULL",
                                  "reason": None, "position": "UPPER", "blocked": True, "vwapAgree": True},
                                 {"date": "2026-09-02", "entryTime": "10:30:00", "side": "PUT", "status": "SHORT",
                                  "reason": None, "position": "UPPER", "blocked": False, "vwapAgree": True}]}
            Path(d, "check.json").write_text(json.dumps(check), encoding="utf-8")
            prefix = str(Path(d, "out"))
            rep = m.run_count(str(raw), str(Path(d, "ex.json")), str(Path(d, "check.json")), prefix,
                              [HERE / "e021-coverage.py"])
            self.assertEqual(rep["checkProblems"], [])
            self.assertTrue(rep["criteria"]["A1"]["independentCount"] == "agrees")
            self.assertEqual(rep["blocked"]["combined"]["blocked"], 1)
            self.assertEqual(rep["blocked"]["combined"]["vwapAgree"], {"True": 1})
            self.assertFalse(rep["criteria"]["all"])                     # tiny sample fails A1-A3
            with self.assertRaises(FileExistsError):
                m.run_count(str(raw), str(Path(d, "ex.json")), str(Path(d, "check.json")), prefix, [])

    def test_compare_detects_a_difference(self):
        days = {"2026-05-04": m.opening_range(day(FULL))}
        check = {"days": {"2026-05-04": {"status": "FULL", "reason": None, "has0930": True, "high": "105",
                                         "low": "99"}}, "entries": []}
        self.assertTrue(any("low" in p for p in m.compare_check(days, [], check)))


if __name__ == "__main__":
    unittest.main()
