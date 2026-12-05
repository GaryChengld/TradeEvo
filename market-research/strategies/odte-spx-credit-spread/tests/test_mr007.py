"""MR007 timestamp, risk and matched-reference tests."""

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "opportunities"))

from underlying_risk.market import (DEADLINE, boundary, directional, forward_paths, groups_for, market_rows,
                                    scheduled_deadline, signal_flags)
from phase1.data import clock


def grid():
    return {nominal: {"at": nominal + 10, "candle": {"open": 100, "spx": 100, "high": 101, "low": 99,
                                                       "vwap": 100}}
            for nominal in range(clock("09:35"), clock("16:00") + 1, 300)}


class MarketRisk(unittest.TestCase):
    def test_deadline_and_gap_validation(self):
        tape = grid()
        entry = clock("11:00")
        scheduled, observed = scheduled_deadline(tape)
        self.assertEqual(observed, scheduled)
        self.assertEqual(observed, DEADLINE - 300)
        result = forward_paths(tape, entry, observed)
        self.assertEqual(result["deadline"]["duration_minutes"], 235)
        self.assertLess(result["deadline"]["endpoint"], DEADLINE)
        self.assertIn("120", result)
        tape[entry + 35 * 60]["candle"] = None
        result = forward_paths(tape, entry, observed)
        self.assertIn("30", result)
        self.assertNotIn("60", result)
        self.assertIsNone(result["deadline"])
        tape[scheduled]["candle"] = None
        self.assertEqual(scheduled_deadline(tape), (scheduled, scheduled - 300))

    def test_boundaries_and_ohlc_excursions(self):
        path = forward_paths(grid(), clock("11:00"), clock("14:55"))["30"]
        self.assertEqual(boundary([97, 99, 102], 100, "PUT"), 99)
        self.assertEqual(boundary([97, 99, 102], 100, "CALL"), 102)
        self.assertIsNone(boundary([101], 100, "PUT"))
        self.assertFalse(directional(path, "PUT", 99)["boundary_penetrated"])
        self.assertTrue(directional(path, "CALL", 100)["boundary_penetrated"])
        self.assertFalse(directional(path, "CALL", 100)["boundary_close_penetrated"])

    def test_feature_frozen_before_forward_changes(self):
        tape = grid()
        config = {"variants": [["E01", "CALL", "consolidation", 0, False]]}
        original = market_rows("2026-04-01", tape, config)["rows"][0]
        tape[clock("10:05")]["candle"].update(spx=107, high=108)
        changed = market_rows("2026-04-01", tape, config)["rows"][0]
        self.assertEqual({k: v for k, v in original.items() if k != "paths"},
                         {k: v for k, v in changed.items() if k != "paths"})
        self.assertNotEqual(original["paths"]["5"], changed["paths"]["5"])

    def test_persistence_missing_keeps_reference_unknown(self):
        start = clock("10:00") + 10
        ticks = [start, start + 300, start + 600]
        patterns = {ticks[0]: "consolidation", ticks[1]: "missing_history", ticks[2]: "consolidation"}
        flags, refs = signal_flags(ticks, patterns, {"variants": [["delay", "CALL", "consolidation", 2, True]]})
        self.assertNotIn(ticks[-1], flags["delay"])
        self.assertNotIn(ticks[-1], refs["delay"])

    def test_h02_control_signed_to_each_direction(self):
        rows = [{"day": "2026-04-01", "segment": 1, "levels": {"PUT": None, "CALL": None},
                 "flag": flag, "dir": direction, "paths": {"30": {"close_return_bp": ret}}}
                for flag, direction, ret in ((False, 1, 1), (True, 1, 3), (True, -1, -7))]
        _, paired = groups_for(rows, "30", lambda r: (r["flag"], "PUT" if r["dir"] > 0 else "CALL", r["dir"]),
                               lambda p, _, d, __: p["close_return_bp"] * d)
        self.assertEqual(paired, {"2026-04-01": [2, 8]})
