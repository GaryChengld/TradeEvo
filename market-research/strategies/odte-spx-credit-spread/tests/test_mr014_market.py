"""Causal state, partial-range, matching, and market freeze coverage."""

from copy import deepcopy
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "opportunities"))

from opening_range import outcome
from opening_states import PARTIAL_MARKS, forward_record, partial_range, state_history
from opening_states_stats import cost, cross_effect, match, summarize, verdict
from phase1.data import BAR, clock
from run_mr014_market import frozen_market
from underlying_risk.market import forward_paths

DAY = "2026-04-01"
T = clock("10:00")
OPENING = {"high": 110, "low": 90, "midpoint": 100, "width": 20, "available_at": T + 10}


def mark(step, spot, day=DAY):
    t = T + BAR * step
    return {"day": day, "entry": t + 10, "nominal": t, "market": {"spx": spot, "return_15m_bp": 4,
            "range_15m_bp": 9, "or_width_bp": 20}, "segment": t // 900, "core": True,
            "opening_complete": True, "indicators": {"vix": {"review_band": "lt15"}}, "gamma": {},
            "events": {"L": {"retest": "outside"}}}


def bar(t, spot):
    return {"at": t + 10, "candle": {"spx": spot, "vwap": spot, "open": spot, "high": spot + 1, "low": spot - 1}}


class MR014MarketTests(unittest.TestCase):
    def test_fixed_partial_range_and_full_retest_separation(self):
        grid = {s: bar(s, 100) for s in PARTIAL_MARKS}
        grid[clock("09:35")] = bar(clock("09:35"), 450)
        first, missing = partial_range(grid)
        self.assertEqual(missing, [])
        self.assertEqual((first["high"], first["low"], first["count"], first["available_at"]), (101, 99, 5, T + 10))
        rows, _ = state_history([mark(0, 100), mark(1, 98)], first, partial=True)
        self.assertEqual(rows[1]["events"], {})
        del grid[clock("09:40")]
        self.assertEqual(partial_range(grid), (None, [clock("09:40")]))
        unknown, _ = state_history([mark(0, 100)], None)
        self.assertIsNone(unknown[0]["state"])

    def test_equality_availability_and_all_six_transitions(self):
        marks = [mark(i, v) for i, v in enumerate([110, 111, 89, 90, 89, 111, 105])]
        rows, _ = state_history(marks, OPENING)
        self.assertEqual([r["state"] for r in rows], ["inside", "U", "L", "inside", "L", "U", "inside"])
        self.assertEqual(len({r["transition"] for r in rows[1:]}), 6)
        self.assertEqual(rows[-1]["known_transitions"], 6)
        self.assertEqual(rows[-1]["prior_finished_duration"], BAR)
        self.assertEqual(rows[-1]["episode"], 3)
        early = mark(0, 105)
        early["entry"] = T + 9
        self.assertIsNone(state_history([early], OPENING)[0][0]["state"])

    def test_live_age_does_not_know_future_exit(self):
        sample = [mark(i, v) for i, v in enumerate([105, 111, 111, 112, 113, 114, 114, 113, 100])]
        truncated, _ = state_history(sample[:4], OPENING)
        full, episode_ends = state_history(sample, OPENING)
        self.assertEqual(full[:4], truncated)
        self.assertEqual([r["age_bin"] for r in full[1:8]], ["initial", "5–10m", "5–10m", "15–25m",
                                                            "15–25m", "15–25m", "30m+"])
        self.assertEqual(full[7]["age_seconds"], 1800)
        self.assertEqual(episode_ends[1]["termination"], "inside")

    def test_missing_mark_censors_and_hides_jump(self):
        prices = [100, 111, None, 89, 88, 100, 89]
        features, episodes = state_history([mark(i, p) for i, p in enumerate(prices)], OPENING)
        self.assertEqual(episodes[1]["termination"], "missing")
        self.assertTrue(features[3]["gap_jump"])
        self.assertIsNone(features[3]["transition"])
        self.assertIsNone(features[4]["age_seconds"])
        self.assertEqual(features[4]["observed_age_seconds"], BAR)
        self.assertEqual(features[6]["age_bin"], "initial")
        self.assertEqual(features[6]["transitions_since_gap"], 2)

    def test_forward_states_and_gaps(self):
        grid = {T + i * BAR: bar(T + i * BAR, p) for i, p in enumerate([100, 112, 89, 90, 111])}
        row = state_history([mark(0, 100), mark(1, 112)], OPENING)[0][1]
        inherited = forward_paths(grid, T + BAR, T + 4 * BAR)
        paths = {h: outcome(p, grid, T + BAR, h, OPENING) for h, p in inherited.items() if p is not None}
        full = forward_record(row, paths, grid, partial=True)
        self.assertEqual(full["15"]["first_change"], "U_to_L")
        self.assertFalse(full["15"]["persists"])
        self.assertFalse(full["15"]["changed_final"])
        self.assertEqual(full["15"]["transition_count"], 3)
        grid[T + 2 * BAR]["candle"] = None
        with self.assertRaisesRegex(ValueError, "gap"):
            forward_record(row, paths, grid, partial=True)

    def test_matching_segments_calipers_width_and_reference_reuse(self):
        a = state_history([mark(0, 100), mark(1, 89.99)], OPENING)[0][1]
        b = state_history([mark(0, 100), mark(1, 90.01)], OPENING)[0][1]
        self.assertIsNotNone(cost(a, b, "L"))
        c = deepcopy(b)
        c["day"] = "2026-04-02"
        self.assertIsNotNone(cost(a, c, "L", cross=True))
        pairs, _ = match([a, a], [c], "H01", "L", cross=True)
        self.assertEqual(len(pairs), 2)
        c["market"]["or_width_bp"] = 41
        self.assertIsNone(cost(a, c, "L", cross=True))
        b["market"]["return_15m_bp"] = -1
        self.assertIsNone(cost(a, b, "L"))

    def test_cross_reference_incidence_and_family_support(self):
        rows = [("2026-04-01", "2026-04-02", 1), ("2026-04-02", "2026-04-03", 2),
                ("2026-04-03", "2026-04-02", 6)]
        result = cross_effect(rows)
        self.assertEqual(result["mean"], 3)
        self.assertIsNone(result["interval"])
        self.assertEqual(result["leave_one_date_removed_in_both_roles"]["n"], 2)
        self.assertEqual(verdict({"source_dates": 19, "pairs": 99}), "insufficient_support")
        stats = {"mean": -8, "ci_low": -11, "ci_high": -6, "chronology": {k: {"sessions": 12, "mean": -7} for k in "ab"}}
        self.assertEqual(verdict({"source_dates": 25, "pairs": 50, "comparison": "H01", "holm_p": .04,
                                  "effects": {"adverse_bp": stats}}), "supported_exploratory")

    def test_empty_comparisons_preserve_all_four_holm_tests(self):
        _, family, ledger = summarize([], {}, [DAY])
        self.assertEqual(len(family), 4)
        self.assertFalse(ledger)
        self.assertTrue(all(r["holm_p"] == 1 and r["verdict"] == "insufficient_support" for r in family))

    def test_missing_receipt_stops_before_external_reads(self):
        with patch("run_mr014_market.registered", return_value="hash"), patch("run_mr014_market.git", return_value=""), \
             patch("run_mr014_market.read_bytes") as reads:
            with self.assertRaisesRegex(ValueError, "commit the MR014 market"):
                frozen_market()
            reads.assert_not_called()


if __name__ == "__main__":
    unittest.main()
