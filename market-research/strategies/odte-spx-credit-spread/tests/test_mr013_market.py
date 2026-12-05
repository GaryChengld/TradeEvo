"""Synthetic tests for the frozen MR013 market stage."""

from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "opportunities"))

from opening_range import opening_range, session
from opening_range_stats import comparison, match_distance, selected_pairs, verdict
from phase1.data import BAR, clock
from run_mr013_market import tape

DAY = "2026-04-01"


def candle(close, hi=None, lo=None):
    return {"open": close, "spx": close, "low": close if lo is None else lo,
            "high": close if hi is None else hi, "vwap": 1000}


def grid_with(overrides=None):
    grid = {t: {"at": t + 10, "candle": candle(1000, 1005, 995)}
            for t in range(clock("09:35"), clock("15:05"), BAR)}
    for stamp, bar in (overrides or {}).items():
        grid[clock(stamp)]["candle"] = bar
    return grid


def find(result, stamp):
    return next(r for r in result["features"] if r["nominal"] == clock(stamp))


class OpeningRangeTests(unittest.TestCase):
    def test_exact_opening_bars_and_final_availability(self):
        opening, missing = opening_range(grid_with())
        self.assertEqual((opening["low"], opening["midpoint"], opening["high"]), (995, 1000, 1005))
        self.assertEqual(opening["available_at"], clock("10:00") + 10)
        self.assertFalse(missing)
        row = find(session(DAY, grid_with(), {}), "10:00")
        self.assertEqual(row["seconds_since_opening"], 0)
        self.assertEqual(row["events"], {})
        gapped = session(DAY, grid_with({"09:35": None}), {})
        self.assertEqual(gapped["missing_opening"], [clock("09:35")])
        self.assertTrue(all(not r["opening_complete"] and r["opening"] is None and not r["events"]
                            for r in gapped["features"]))

    def test_bar_before_completion_is_rejected(self):
        grid = grid_with()
        grid[clock("10:05")]["at"] -= 11
        with self.assertRaisesRegex(ValueError, "available-at"):
            session(DAY, grid, {})

    def test_penetration_equality_retest_acceptance_failure_and_opposite(self):
        result = session(DAY, grid_with({"10:05": candle(1005, 1007, 1003), "10:10": candle(1007),
                                         "10:15": candle(1008, 1009, 1005), "10:20": candle(1005),
                                         "10:25": candle(1008), "10:30": candle(994)}), {})
        touch = find(result, "10:05")
        self.assertEqual(touch["region"], "inside")
        self.assertTrue(touch["events"]["U"]["penetration"])
        self.assertFalse(touch["events"]["U"]["breakout"])
        first = find(result, "10:10")
        self.assertTrue(first["events"]["U"]["first"])
        self.assertNotIn("accepted", first["episode"])
        accepted = find(result, "10:15")
        self.assertTrue(accepted["events"]["U"]["accepted"])
        self.assertEqual(accepted["events"]["U"]["retest"], "outside")
        returned = find(result, "10:20")
        self.assertTrue(returned["events"]["U"]["failure"])
        self.assertEqual(returned["events"]["U"]["retest"], "inside")
        self.assertTrue(comparison(returned, "H02", "U"))
        self.assertFalse(find(result, "10:30")["events"]["U"]["failure"])
        self.assertEqual(find(result, "10:30")["events"]["L"]["breakout_kind"], "opposite")
        self.assertEqual(result["episodes"][1]["termination"], "opposite")

    def test_gap_censors_event_and_forward_path(self):
        result = session(DAY, grid_with({"10:05": candle(1008), "10:10": None,
                                         "10:15": candle(1009), "10:20": candle(1008)}), {})
        resumed = find(result, "10:15")
        self.assertEqual(resumed["events"]["U"]["breakout_kind"], "left_censored")
        self.assertFalse(resumed["events"]["U"]["breakout"])
        self.assertFalse(find(result, "10:20")["events"]["U"]["accepted"])
        self.assertEqual(result["episodes"][0]["termination"], "missing")
        paths = {r["entry"]: r["paths"] for r in result["paths"]}
        self.assertFalse(paths[clock("10:05") + 10])

    def test_two_post_or_tests_use_only_completed_candles(self):
        result = session(DAY, grid_with({"10:05": candle(1004.7), "10:10": candle(1003),
                                         "10:15": candle(1003, 1005, 1002)}), {})
        self.assertFalse(find(result, "10:10")["events"]["U"]["repeat_test"])
        self.assertTrue(find(result, "10:15")["events"]["U"]["repeat_test"])
        self.assertIsNone(comparison(find(result, "10:10"), "H05", "U"))

    def test_future_change_cannot_change_prior_features(self):
        a = session(DAY, grid_with({"10:05": candle(1007)}), {})
        b = session(DAY, grid_with({"10:05": candle(1007), "10:10": candle(990, 1010, 985)}), {})
        self.assertEqual(find(a, "10:05"), find(b, "10:05"))
        early_path = b["paths"][1]["paths"]["5"]
        self.assertEqual((early_path["up_points"], early_path["down_points"]), (3, 22))
        self.assertTrue(early_path["by_side"]["U"]["opposite_close"])
        self.assertTrue(early_path["by_side"]["U"]["outward_adverse_exceeds"]["20"])
        self.assertEqual(b["paths"][1]["paths"]["deadline"]["end_at"], clock("14:55") + 10)

    def test_matching_and_verdict_support(self):
        result = session(DAY, grid_with({"10:05": candle(1007), "10:10": candle(1004)}), {})
        paths = {(r["day"], r["entry"]): r["paths"] for r in result["paths"]}
        first, ref = (find(result, t) for t in ("10:05", "10:10"))
        self.assertIsNone(match_distance(first, ref, "U"))
        _, pairs = selected_pairs([first, ref], paths, "H01", "U", "30", calipers=False)
        self.assertEqual(pairs, [(first, ref)])
        self.assertEqual(verdict({"sessions": 19, "pairs": 400}), "insufficient_support")
        stable = {"sessions": 25, "pairs": 55, "mean": -8, "holm_p": .01, "hypothesis": "H01",
                  "chronology": {"a": {"sessions": 12, "mean": -9}, "b": {"sessions": 7, "mean": -8}}}
        self.assertEqual(verdict(stable), "contradictory")

    def test_tapes_are_byte_identical(self):
        with tempfile.TemporaryDirectory() as tmp:
            a, b = (Path(tmp) / name for name in ("one.gz", "two.gz"))
            tape(a, [{"a": 3}])
            tape(b, [{"a": 3}])
            self.assertEqual(a.read_bytes(), b.read_bytes())


if __name__ == "__main__":
    unittest.main()
