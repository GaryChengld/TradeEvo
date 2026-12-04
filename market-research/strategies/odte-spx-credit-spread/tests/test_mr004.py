"""Unit and reproducibility checks for MR004 frozen clock and patterns."""

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "opportunities"))

from feature_analysis.features import features_at
from phase1.data import BAR, clock, label
from pattern_discovery.comparisons import contrasts
from pattern_discovery.market import entry_features, forward, pattern
from pattern_discovery.match_audit import match
from pattern_discovery.pricing_clock import add_zones, delayed_marks, qualify
from pattern_discovery.stats import BlockSummary

DATE = "2026-09-28"


def observations():
    return {t: {"at": t + 10, "at_et": label(t + 10), "vix": 14 + i / 10,
                "candle": {"spx": 5000 + i, "open": 4999 + i, "high": 5002 + i, "low": 4998 + i,
                           "vwap": 4999 + i}}
            for i, t in enumerate(range(clock("09:35"), clock("11:01"), BAR))}


def row(t, category, credit=.7, direction="PUT"):
    cases = {"class": category, "baseline": {"status": "unfavorable", "credit_points": credit},
             "conservative": {"status": "unfavorable"}, "vix": 16}
    return {"candidate_id": f"{DATE}/{label(t)}/{direction}/d10w5/p", "feature_id": f"{DATE}/{label(t)}",
            "entry_second": t, "side": direction, "date": DATE, "segment": "A", "spread": "d10w5", "policy": "p",
            "distance": 12, "requested_distance": 10, "expiry_minutes": (clock("16:00") - t) / 60, "width": 5,
            "clocks": {str(k): dict(cases) for k in (0, 5, 10, 15)}}


class PricingClock(unittest.TestCase):
    def test_exact_lag_does_not_carry_or_move_valuation_clock(self):
        grid = observations()
        target = clock("10:00")
        source = target - 10 * 60
        grid[source]["vix"] = None
        grid[source]["vix_status"] = "rejected"
        marks, missing = delayed_marks(grid, 10, 10, clock("10:06"))
        self.assertNotIn(target, marks)
        self.assertEqual(missing["rejected"], 1)
        mark = marks[target + BAR]
        self.assertEqual(mark.at, target + BAR + 10)
        self.assertEqual(mark.vix, grid[source + BAR]["vix"])
        self.assertNotIn(target + 2 * BAR, marks)

    def test_conservative_uncertainty_is_distinct(self):
        self.assertEqual(qualify("favorable", "unassessable"), "baseline_only_uncertain")
        self.assertEqual(qualify("favorable", "unfavorable"), "baseline_only_failure")
        self.assertEqual(qualify("unassessable", "favorable"), "unassessable")

    def test_zones_do_not_relabel_primary_with_extended_neighbor(self):
        a, b = (row(clock(t) + 10, "robust") for t in ("11:55", "12:00"))
        result = add_zones([a, b])
        self.assertEqual(a["clocks"]["0"]["class"], "isolated_robust")
        self.assertEqual(b["clocks"]["0"]["class"], "stable_robust")
        self.assertEqual([(z["scope"], z["size"]) for z in result if z["clock"] == "0"],
                         [("primary", 1), ("extended", 2)])


class Patterns(unittest.TestCase):
    def test_pattern_boundaries_and_missing_coverage(self):
        self.assertEqual(pattern(6, 4, 12, 10), "consolidation")
        self.assertEqual(pattern(18, 6, 20, 12), "continuation")
        self.assertEqual(pattern(8, -5, 20, 12), "pullback")
        self.assertEqual(pattern(0, -12, 20, 12), "reversal")
        self.assertEqual(pattern(11, 1, 21, 12), "stabilization")
        self.assertEqual(pattern(None, 9, 20, 12), "missing_history")

    def test_forward_missing_breaks_later_horizons_but_not_entry(self):
        grid = observations()
        t = clock("10:10")
        original = entry_features(grid, t, features_at(grid, t, grid[t]["at"]))
        future = forward(grid, t)
        self.assertIn("30", future)
        grid[t + 2 * BAR]["candle"] = None
        self.assertEqual(original, entry_features(grid, t, features_at(grid, t, grid[t]["at"])))
        reduced = forward(grid, t)
        self.assertIn("5", reduced)
        self.assertNotIn("10", reduced)
        self.assertNotIn("30", reduced)

    def test_aggregates_are_stratified_and_reproducible(self):
        t = clock("10:20")
        a, b, c = row(t, "stable_robust"), row(t + BAR, "unfavorable"), row(t + 2 * BAR, "stable_robust", direction="CALL")
        groups = {a["feature_id"]: "pattern", b["feature_id"]: "other", c["feature_id"]: "pattern"}
        blocks = BlockSummary([DATE, "2026-09-29"])
        fn = lambda r: groups[r["feature_id"]]
        result = contrasts([a, b, c], fn, ["pattern"], blocks)["pattern"]
        self.assertEqual(result["paired_pattern_cells"], 2)
        self.assertEqual(result["overlap_pattern_cells"], 1)
        self.assertEqual(result["mean"], 1)
        self.assertEqual(result, contrasts([c, b, a], fn, ["pattern"], blocks)["pattern"])

    def test_leave_out_feature_and_entry_only_pricing_support(self):
        t = clock("10:20")
        positive, first, later = row(t, "stable_robust"), row(t - BAR, "unfavorable", credit=1.3), row(t + BAR, "unfavorable")
        features = {r["feature_id"]: {"close_minus_vwap_bp": 0, "return_5m_bp": v, "range_15m_bp": 5}
                    for r, v in ((positive, 10), (first, -100), (later, 10))}
        records = [positive, first, later]
        self.assertEqual(match(records, features, "return_5m_bp", "0")[0][1], first)
        self.assertEqual(match(records, features, "return_10m_bp", "0")[0][1], later)
        self.assertEqual(match(records, features, "return_5m_bp", "0", control_price=True)[0][1], later)


if __name__ == "__main__":
    unittest.main()
