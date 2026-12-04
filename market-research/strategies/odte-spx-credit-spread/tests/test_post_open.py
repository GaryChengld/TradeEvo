"""Boundary, regrouping, coverage and retrospective selection tests for MR002-S01."""

import sys
from pathlib import Path
import unittest

STRATEGY = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(STRATEGY / "src" / "opportunities"))

from phase1.data import clock
from post_open.analysis import cells_from, restrict, selection, state_for, validate_selection
from post_open.source import EXTENDED, OPEN, PRIMARY, START, interval
from post_open.summary import coverage, first_summary


def fixture(t, *, spread="d10w5", side="PUT", baseline="favorable", conservative="favorable",
            mae=10, duration=5, conservative_duration=5):
    mark = clock(t[:5]) + int(t[6:])
    def scenario(status, mins):
        return {"exit_second": mark + 60 * mins, "assessable": True, "ambiguous": False,
                "net_pnl_dollars": 22, "mae_dollars": mae, "return_on_risk": .1, "hold_minutes": mins
                } if status != "unassessable" else None

    row = {"entry_second": mark, "entry_et": t, "date": "2026-04-01", "direction": side, "spread_id": spread,
           "candidate_ref": f"{side}/{spread}/{t}"}
    event = {"baseline": scenario(baseline, duration), "conservative": scenario(conservative, conservative_duration),
             "status": baseline, "scenario_status": {"baseline": baseline, "conservative": conservative},
             "paired_assessable": baseline != "unassessable" and conservative != "unassessable",
             "robust": baseline == conservative == "favorable", "baseline_entry_credit_points": 1}
    return {**row, "events": {"fixed": event}}


class Boundaries(unittest.TestCase):
    def test_entry_cutoffs_use_actual_available_at(self):
        self.assertTrue(interval(START, START, PRIMARY))
        rows = [fixture(t) for t in ("09:55:10", "10:00:00", "10:00:10", "11:55:10",
                                       "12:00:00", "12:00:10", "12:30:00", "12:30:10")]
        self.assertEqual([row["entry_et"] for row, _, _ in cells_from(rows, START, PRIMARY)],
                         ["10:00:00", "10:00:10", "11:55:10"])
        self.assertEqual([row["entry_et"] for row, _, _ in cells_from(rows, PRIMARY, EXTENDED)],
                         ["12:00:00", "12:00:10"])

    def test_reject_exit_after_deadline(self):
        with self.assertRaisesRegex(ValueError, "exit outside approved interval"):
            cells_from([fixture("12:25:10", duration=35)], START, EXTENDED)

    def test_robustness_must_match_the_same_candidate_policy(self):
        row = fixture("10:00:10", conservative="unfavorable")
        row["events"]["fixed"]["robust"] = True
        with self.assertRaisesRegex(ValueError, "policy status mismatch"):
            cells_from([row], START, PRIMARY)


class ZonesAndCoverage(unittest.TestCase):
    def test_trim_crossing_window_and_reclassify_singleton(self):
        rows = [fixture("09:55:10"), fixture("10:00:10")]
        cells = cells_from(rows, OPEN, PRIMARY)
        original, _, _, _ = state_for("2026-04-01", "original", cells, detail=True)
        filtered, robust, zones, windows = state_for("2026-04-01", "post_open", restrict(cells, START, PRIMARY),
                                                      detail=True)
        self.assertTrue(original["stable_robust"])
        self.assertFalse(filtered["stable_robust"])
        self.assertTrue(filtered["robust"])
        self.assertEqual(filtered["isolated_robust_zones"], 1)
        for record in zones + windows:
            self.assertEqual(record["entry_slots"], 1)
            self.assertEqual(record["start_et"], "10:00:10")
            self.assertEqual(record["duration_minutes"], 0)
            self.assertEqual(record["representative_earliest"]["entry_et"], "10:00:10")
        self.assertEqual(len(robust), 1)

    def test_gap_and_opposite_direction_do_not_merge(self):
        rows = [fixture("10:00:10"), fixture("10:05:10", baseline="unfavorable"), fixture("10:10:10"),
                fixture("10:10:10", side="CALL"), fixture("10:15:10", side="CALL")]
        state, _, zones, _ = state_for("2026-04-01", "post_open", cells_from(rows, START, PRIMARY))
        self.assertEqual(state["robust_zones"], 3)
        self.assertEqual(state["stable_robust_zones"], 1)
        self.assertEqual(state["first"]["stable_robust"], clock("10:10") + 10)
        self.assertEqual({z["side"] for z in zones}, {"PUT", "CALL"})

    def test_absence_conditioned_on_coverage_and_quartiles(self):
        missed, *_ = state_for("2026-04-02", "cutoff", cells_from(
            [fixture("10:00:10", baseline="unassessable", conservative="unassessable")], START, PRIMARY))
        known, *_ = state_for("2026-04-03", "cutoff", cells_from(
            [fixture("10:00:10", baseline="unfavorable", conservative="unfavorable")], START, PRIMARY))
        found, *_ = state_for("2026-04-01", "cutoff", cells_from([fixture("10:05:10")], START, PRIMARY))
        result = coverage([missed, known, found])
        self.assertEqual(result["robust"], 1)
        self.assertEqual(result["robust_conditional_pct"], 1 / 2)
        self.assertEqual(result["insufficient_robust_absence"], 1)
        self.assertEqual(result["without_robust_with_complete_coverage"], 1)
        stats, bins = first_summary([missed, known, found])
        self.assertEqual(stats["robust_any"]["p90"], clock("10:05") + 10)
        self.assertTrue(any(row["days"] == 2 and row["bin_start_et"] == "none" for row in bins))


class Representatives(unittest.TestCase):
    def test_one_trade_uses_selector_priority_and_both_models_block_overlap(self):
        rows = [fixture("10:00:10", conservative_duration=30, mae=12),
                fixture("10:10:10", side="CALL", mae=5), fixture("10:35:10", mae=7)]
        state, robust, _, _ = state_for("2026-04-01", "post_open", cells_from(rows, START, PRIMARY))
        self.assertTrue(state["two_robust"])
        early = selection("2026-04-01", "post_open", robust, "earliest", 2)
        quality = selection("2026-04-01", "post_open", robust, "quality", 1)
        self.assertEqual([x["entry_et"] for x in early["selected"]], ["10:00:10", "10:35:10"])
        self.assertEqual([x["entry_et"] for x in quality["selected"]], ["10:10:10"])
        validate_selection(early, START, PRIMARY)
        validate_selection(quality, START, PRIMARY)


if __name__ == "__main__":
    unittest.main()
