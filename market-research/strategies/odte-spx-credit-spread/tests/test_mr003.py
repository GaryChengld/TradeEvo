"""MR003 timing, population and descriptive reproducibility regression tests."""

import copy
from pathlib import Path
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "opportunities"))

from feature_analysis.association import N_RESAMPLES, circular_weights
from feature_analysis.features import features_at, indicator_context, snapshot_stack
from feature_analysis.inputs import gamma_context
from feature_analysis.matching import dedup, match_paths
from phase1.data import clock, label


def example():
    ticks = [(100, 102, 99, 101), (101, 104, 100, 103), (103, 105, 102, 104), (104, 106, 103, 105),
             (105, 108, 104, 107), (107, 110, 106, 109), (109, 112, 108, 111), (111, 114, 109, 112),
             (112, 113, 108, 109), (109, 110, 105, 107)]
    return {
        clock("09:35") + i * 300: {
            "at": clock("09:35") + i * 300 + 10,
            "candle": {"open": a, "high": b, "low": c, "spx": d, "vwap": 105.0},
            "vix": 20 + i, "add": 2 * i, "tick": 3 * i,
        } for i, (a, b, c, d) in enumerate(ticks)
    }


class Causality(unittest.TestCase):
    def test_complete_or_only_after_last_bar_available(self):
        obs = example()
        stamp = clock("10:00")
        close = features_at(obs, stamp, stamp)
        arrived = features_at(obs, stamp, stamp + 10)
        self.assertIsNone(close["or_width_bp"])
        self.assertTrue(arrived["opening_range_complete"])
        self.assertAlmostEqual(arrived["or_width_bp"], 1100)
        self.assertIsNone(snapshot_stack(obs, stamp, stamp + 10)["5"]["or_width_bp"])

    def test_partial_or_is_separate(self):
        obs = example()
        del obs[clock("09:35")]
        f = features_at(obs, clock("10:00"), clock("10:00") + 10)
        self.assertFalse(f["opening_range_complete"])
        self.assertIsNone(f["or_width_bp"])
        self.assertIsNotNone(f["partial_or_width_bp"])

    def test_breakout_retest_and_failure_are_causal(self):
        obs = example()
        before = features_at(obs, clock("10:05"), clock("10:05") + 10)
        retest = features_at(obs, clock("10:10"), clock("10:10") + 10)
        failed = features_at(obs, clock("10:15"), clock("10:15") + 10)
        self.assertEqual((before["outside_run_bars"], before["failed_up_seen"]), (1, 0))
        self.assertEqual((retest["outside_run_bars"], retest["retest_seen"]), (2, 1))
        self.assertEqual((failed["inside_run_bars"], failed["failed_up_seen"]), (1, 1))

    def test_future_bar_and_indicator_changes_do_not_change_features(self):
        obs = example()
        at = clock("10:05")
        changed = copy.deepcopy(obs)
        changed[clock("10:10")]["candle"]["spx"] = 12
        changed[at]["vix"] = 99
        changed[at]["add"] = -100_000
        self.assertEqual(snapshot_stack(obs, at, at + 10), snapshot_stack(changed, at, at + 10))
        self.assertEqual(indicator_context(obs, at, 10), indicator_context(changed, at, 10))

    def test_late_middle_observation_blocks_path_state(self):
        obs = example()
        obs[clock("10:05")]["at"] = clock("10:30")
        f = features_at(obs, clock("10:10"), clock("10:10") + 10)
        self.assertIsNone(f["outside_run_bars"])
        self.assertIsNone(f["return_5m_bp"])

    def test_gamma_marker_is_only_context_and_future_marker_is_unavailable(self):
        profile = {"data": {"date": "2026-10-12"},
                   "gamma_source": {"timestamp": "2026-10-12T10:30:00-04:00", "fields": {"gamma_flip": 5000}}}
        self.assertEqual(gamma_context(profile, clock("10:00"), 5010)["state"], "unavailable_at_reported_marker")
        self.assertEqual(gamma_context(profile, clock("10:45"), 5010)["state"], "reported_marker_only")


class Matching(unittest.TestCase):
    def test_matching_uses_one_negative_timestamp_and_exact_spread_policy_direction(self):
        def row(minute, outcome, spread, side="PUT"):
            at = clock("10:00") + minute * 60 + 10
            slot = "2026-10-12/" + label(at)
            return {"date": "2026-10-12", "scope": "core", "segment": "10:00–10:15", "side": side, "spread": spread,
                    "policy": "fixed", "entry_second": at, "candidate_id": f"{slot}/{spread}/{side}",
                    "feature_id": slot, "population": outcome, "net_pnl_dollars": 1e20}

        rows = [row(0, "stable_robust", "a"), row(0, "stable_robust", "b"), row(5, "unfavorable", "a"),
                row(5, "stable_robust", "b"), row(10, "unfavorable", "a", "CALL")]
        slots = dedup(rows)
        features = {r["feature_id"]: {"snapshots": {"0": {"close_minus_vwap_bp": 0, "return_5m_bp": 1,
                                                        "range_15m_bp": 2}}} for r in rows}
        normal, _ = match_paths(rows, features, slots)
        strict, _ = match_paths(rows, features, slots, strict_negative=True)
        self.assertEqual(len(normal), 1)
        self.assertEqual(normal[0]["spread"], "a")
        self.assertEqual(len(strict), 0)
        self.assertEqual(normal, match_paths(list(reversed(rows)), features, slots)[0])

    def test_session_resample_is_deterministic_and_preserves_count(self):
        weights = circular_weights(13)
        np.testing.assert_array_equal(weights, circular_weights(13))
        self.assertEqual(weights.shape, (N_RESAMPLES, 13))
        np.testing.assert_array_equal(weights.sum(axis=1), np.full(N_RESAMPLES, 13))


if __name__ == "__main__":
    unittest.main()
