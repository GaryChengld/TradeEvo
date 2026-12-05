"""Check causal price paths, indicator availability, and the feature freeze boundary."""

from copy import deepcopy
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "opportunities"))

from daily_structure_features import classify, indicator_path, price_metrics, session_features
from phase1.data import BAR, clock, label
from run_mr015_features import frozen_features

T = clock("10:30")
DAY = "2026-04-01"


def fixtures():
    grid = {n: {"at": n+10, "candle": {"open": 1000, "spx": 1000+(n-T)/300, "high": 1050,
                                       "low": 950, "vwap": 1000},
                "indicator_label_et": label(n), "indicator_available_et": label(n+10),
                "add": (n-T)/300, "tick": 4, "vix": 20}
            for n in range(clock("09:35"), T+2*BAR, BAR)}
    state = {"entry": T+10, "spot": 1000, "segment": T, "core": True, "opening": None, "state": None,
             "age_seconds": None, "episode": None, "transition": None, "known_transitions": 0,
             "distances": None, "events": {}, "gamma": {"levels": {}}}
    return grid, {T: state}


class FeatureTests(unittest.TestCase):
    def test_future_bars_cannot_change_features_or_aligned_path(self):
        grid, inherited = fixtures()
        before = session_features(DAY, grid, inherited, {})
        grid[T+BAR]["candle"]["spx"] = 90
        grid[T+BAR]["add"] = 99999
        self.assertEqual(before, session_features(DAY, grid, inherited, {}))
        feat, path = before[0][0], before[1][0]
        self.assertEqual(path["observations"][-1]["bp"], 0)
        self.assertEqual(len(path["observations"]), 10)
        self.assertEqual(path["observations"][0]["offset_minutes"], -45)
        self.assertIsNone(feat["or_state"])
        self.assertTrue(all(x["available_at"] <= T+10 for x in path["observations"]))
        self.assertNotIn("outcomes", feat)

    def test_late_candle_and_missing_indicator_are_unavailable(self):
        grid, _ = fixtures()
        self.assertIsNone(price_metrics(grid, T, T+9, 1000, 5))
        feature = {str(k): price_metrics(grid, T, T+10, 1000, k) for k in (5,15,30)}
        self.assertEqual(indicator_path(grid, T, T+10, feature)["add"]["change_15m"], 3)
        grid[T-2*BAR]["indicator_available_et"] = label(T+10)
        current = indicator_path(grid, T, T+10, feature)
        self.assertIsNone(current["add"]["change_15m"])
        self.assertEqual(current["add"]["change_5m"], 1)
        self.assertEqual(current["add"]["available_15m"], 3)

    def test_stabilization_overlap_is_preserved(self):
        p = {"prior_trend_25m_bp": 12, "return_5m_bp": 3, "range_15m_bp": 7.5, "pattern": "consolidation"}
        tags, flag = classify(p, None, [{"pattern":"continuation", "adjacent_expansion": False}, {"pattern":"consolidation"}], None)
        self.assertTrue(flag)
        self.assertIn("stabilize_up", tags)
        self.assertIn("narrow_consolidation", tags)
        self.assertIn("move_then_stabilize", tags)

    def test_no_outcomes_opened_before_commit_gate(self):
        with patch("run_mr015_features.registered", return_value="x"), patch("run_mr015_features.git", return_value=""), \
                patch("run_mr015_features.read_bytes") as reads:
            with self.assertRaisesRegex(ValueError, "commit feature definitions"):
                frozen_features()
            reads.assert_not_called()


if __name__ == "__main__":
    unittest.main()
