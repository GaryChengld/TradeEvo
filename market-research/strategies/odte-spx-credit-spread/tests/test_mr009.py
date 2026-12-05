"""MR009 clock, data support, label separation, and reproducibility tests."""

from copy import deepcopy
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "opportunities"))

from market_context.analysis import Contrasts, POLICY, SIDES, SPREADS, link_options, market_outcomes, option_measures
from market_context.features import EXPOSED, REFERENCE, gamma_features, indicator_features, point
from phase1.data import clock, label
from run_mr009 import tape

DAY = "2026-04-01"
T = clock("10:00")


def grid():
    return {nominal: {"at": nominal + 10,
                      "candle": {"open": 100, "spx": 100, "high": 101, "low": 99, "vwap": 100},
                      "indicator_label_et": label(nominal), "indicator_available_et": label(nominal + 10),
                      "add": 30 + (nominal - T) / 300, "tick": -100 + (nominal - T) / 300,
                      "vix": 20, "vix_raw": 20, "vix_status": "accepted"}
            for nominal in range(clock("09:35"), clock("11:05"), 300)}


def policy_cell(side, spread, *, baseline="favorable", stress="unfavorable", label_="baseline_only_failure"):
    def frame(status):
        return {"status": status, "event": None if status == "unassessable" else {
            "reason": "profit_target" if status == "favorable" else "stop_loss",
            "net_pnl_dollars": 12 if status == "favorable" else -25, "mae_dollars": 33,
            "assessable": True, "ambiguous": False}}

    return {"policy_key": "D", "date": DAY, "policy": POLICY, "side": side, "spread": spread,
            "entry_second": T + 10, "spot": 100, "candidate_id": f"{side}/{spread}", "short": 95, "long": 90,
            "clocks": {"0": {"class": label_, "baseline": frame(baseline), "conservative": frame(stress)}}}


class ContextTests(unittest.TestCase):
    def test_use_label_at_decision_and_block_late_row_and_gaps(self):
        rows = grid()
        visible = indicator_features(rows, T, T + 10)
        self.assertEqual(visible["add"]["change_15m"], 3)
        self.assertEqual(visible["tick"]["min_15m"], -103)
        self.assertEqual(visible["tick"]["negative_fraction"], 1)
        self.assertIsNone(indicator_features(rows, T, T + 9)["vix"]["level"])
        rows[T - 600]["tick"] = None
        self.assertIsNone(indicator_features(rows, T, T + 10)["tick"]["change_15m"])
        self.assertEqual(indicator_features(rows, T, T + 10)["tick"]["change_5m"], 1)
        rows[T]["indicator_label_et"] = label(T + 300)
        self.assertIsNone(indicator_features(rows, T, T + 10)["add"]["level"])

    def test_future_observations_cannot_modify_features(self):
        rows = grid()
        p = point(rows, T, rows[T], {}, DAY)
        altered = deepcopy(rows)
        altered[T + 300]["candle"]["spx"] = 500
        altered[T + 300]["candle"]["high"] = 500
        altered[T + 300]["vix"] = 75
        self.assertEqual(p, point(altered, T, altered[T], {}, DAY))
        self.assertNotEqual(market_outcomes(rows, p)["5"], market_outcomes(altered, p)["5"])
        self.assertEqual(p["flags"]["PUT"]["add_persistent"], EXPOSED)
        self.assertEqual(p["flags"]["CALL"]["add_persistent"], REFERENCE)

    def test_opening_range_and_forward_path_require_all_bars(self):
        rows = grid()
        rows[clock("09:35")]["candle"] = None
        p = point(rows, T, rows[T], {}, DAY)
        self.assertEqual(p["market"]["or_region"], "incomplete")
        self.assertIsNone(p["market"]["or_width_bp"])
        rows[T + 600]["candle"] = None
        measured = market_outcomes(rows, p)
        self.assertIn("5", measured)
        self.assertNotIn("10", measured)
        self.assertNotIn("30", measured)

    def test_reported_gamma_markers_levels_and_gap(self):
        report = {"timestamp": DAY + "T10:00:10-04:00",
                  "fields": {"gamma_flip": 100.5, "put_wall": 99.5, "call_wall": 0,
                             "net_gex_min": -0.1, "net_gex_max": 0.2}}
        self.assertFalse(gamma_features(report, DAY, T + 9, 100)["marker_eligible"])
        result = gamma_features(report, DAY, T + 10, 100)
        self.assertEqual(result["state"], 0)
        self.assertEqual(result["distance_bp"]["gamma_flip"], -50)
        self.assertIsNone(result["levels"]["call_wall"])
        self.assertFalse(gamma_features(report, "2026-04-02", T + 10, 100)["marker_eligible"])
        rows = grid()
        rows[T + 300]["candle"].update(low=101, high=103, spx=102)
        p = point(rows, T, rows[T], report, DAY)
        out = market_outcomes(rows, p)["5"]["levels"]["gamma_flip"]
        self.assertTrue(out["cross_to_other_side"])
        self.assertFalse(out["touch"])

    def test_option_stress_has_separate_assessment_denominator(self):
        candidate = policy_cell("PUT", "d10w5", stress="unassessable", label_="baseline_only_uncertain")
        measures = option_measures(candidate)
        self.assertEqual(measures["baseline"]["favorable"], 1)
        self.assertFalse(measures["paired"])
        self.assertIsNone(measures["stable_robust"])
        self.assertIsNone(measures["conservative"]["losing"])
        ambiguous = {"assessable": True, "ambiguous": True, "reason": "ambiguous_target_and_stop"}
        candidate["clocks"]["0"]["conservative"]["event"] = ambiguous
        unresolved = option_measures(candidate)["conservative"]
        self.assertFalse(unresolved["valid_exit"])
        self.assertIsNone(unresolved["stop"])
        self.assertEqual(unresolved["stop_reason"], "ambiguous_target_and_stop")

    def test_join_requires_complete_side_and_configuration_lineage(self):
        rows = grid()
        points = [point(rows, T, rows[T], {}, DAY)]
        cells = [policy_cell(s, w) for s in SIDES for w in SPREADS]
        self.assertEqual(len(link_options(DAY, points, cells)), 6)
        with self.assertRaisesRegex(ValueError, "universe"):
            link_options(DAY, points, cells[:-1])
        with self.assertRaisesRegex(ValueError, "provenance"):
            link_options(DAY, points, cells + cells[:1])
        self.assertEqual(points[0]["flags"]["PUT"]["combined"], "outside")

    def test_between_session_reference_and_deterministic_outputs(self):
        dates = [f"2026-04-{d:02d}" for d in range(1, 23)]
        records = [((1,), day, i < 11, float(i < 11)) for i, day in enumerate(dates)]
        summary = Contrasts(dates)
        self.assertIsNone(summary.compare(records)["mean"])
        result = summary.compare(records, between=True)
        self.assertEqual(result["mean"], 1)
        self.assertEqual((result["ci_low"], result["ci_high"]), (1, 1))
        self.assertEqual(result["reference_days_adjusted"], 11)
        self.assertTrue(result["supported"])
        self.assertEqual(result, Contrasts(dates).compare(records, between=True))
        with TemporaryDirectory() as folder:
            a, b = Path(folder) / "a.jsonl.gz", Path(folder) / "b.jsonl.gz"
            tape(a, [{"day": DAY, "observed": True}])
            tape(b, [{"day": DAY, "observed": True}])
            self.assertEqual(a.read_bytes(), b.read_bytes())


if __name__ == "__main__":
    unittest.main()
