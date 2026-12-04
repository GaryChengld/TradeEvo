"""Regression tests for the morning study's timing and retrospective selection."""

import json
from pathlib import Path
import sys
import unittest

STRATEGY = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(STRATEGY / "src" / "opportunities"))

from morning.audit import opened_file
from morning.replay import liquidation_time
from morning.study import Study, morning_coverage
from morning.zones import compatible_groups, has_two, representatives
from phase1.data import clock
from phase1.scan import evaluate_path

MR001 = json.loads((STRATEGY / "config" / "phase-01.json").read_bytes())
MR002 = json.loads((STRATEGY / "config" / "morning-opportunities.json").read_bytes())
BASE = MR001["scenarios"][0]
AT = clock("12:35") + 10
LIMIT = clock("12:55") + 10


def pts(observations):
    return [(AT + minutes * 60, AT - 10 + minutes * 60, value, None, None) for minutes, value in observations]


def candidate(stamp, spread, exit_at, stress_exit=None, zone="zone"):
    def outcome(end, mae):
        return {"exit_second": end, "mae_dollars": mae, "return_on_risk": .1, "net_pnl_dollars": 100}

    return {"entry": stamp, "side": "PUT", "spread": spread, "policy": "policy", "ref": str(stamp),
            "robust": stress_exit is not None, "baseline": outcome(exit_at, 10), "credit": 1.0,
            "conservative": outcome(stress_exit, 16) if stress_exit is not None else None,
            "zone": zone, "zone_slots": 2}


class TimingTests(unittest.TestCase):
    def test_deadline_cannot_use_delayed_same_minute_mark(self):
        self.assertEqual(liquidation_time(clock("13:00"), 10), LIMIT)
        self.assertEqual(liquidation_time(clock("13:00"), 0), clock("13:00"))

    def test_revalue_to_deadline_and_ignore_future_gain(self):
        path = pts([(0, 1), (5, .90), (20, .80), (25, .01), (60, .01)])
        capped = evaluate_path(1, 5, path, BASE, MR001, clock("15:50"), clock("16:00"), liquidation_mark=LIMIT)
        full = evaluate_path(1, 5, path, BASE, MR001, clock("15:50"), clock("16:00"))
        for policy in MR001["policies"]:
            event = capped["fixed"][policy["id"]]
            self.assertEqual(event["reason"], "deadline_liquidation")
            self.assertEqual(event["exit_second"], LIMIT)
            self.assertEqual(full["fixed"][policy["id"]]["reason"], "profit_target")
        self.assertEqual(capped["oracle"]["exit_second"], LIMIT)

    def test_missing_liquidation_does_not_use_future_or_carry(self):
        path = pts([(0, 1), (5, .90), (15, .8), (25, .01)])
        capped = evaluate_path(1, 5, path, BASE, MR001, clock("15:50"), clock("16:00"), liquidation_mark=LIMIT)
        self.assertTrue(all(event is None for event in capped["fixed"].values()))
        self.assertLess(capped["oracle"]["exit_second"], LIMIT)

    def test_earlier_stop_retained_with_missing_liquidation(self):
        path = pts([(0, 1), (5, 3), (25, .01)])
        capped = evaluate_path(1, 5, path, BASE, MR001, clock("15:50"), clock("16:00"), liquidation_mark=LIMIT)
        self.assertEqual(capped["fixed"]["half-credit-60m"]["reason"], "stop_loss")
        self.assertEqual(capped["fixed"]["half-credit-60m"]["exit_second"], AT + 300)

    def test_opened_scope_checked_before_file_access(self):
        with self.assertRaisesRegex(ValueError, "outside opened MR001 date scope"):
            opened_file(Path("does-not-exist"), "daily", "2026-11-25", ".json")

    def test_segment_boundary_and_opening_period(self):
        study = Study(MR002, "test")
        self.assertEqual(study.segment(clock("09:35") + 10), "opening")
        self.assertEqual(study.segment(clock("10:00")), "primary_morning")
        self.assertEqual(study.segment(clock("12:30")), "early_afternoon")


class ZoneTests(unittest.TestCase):
    def test_one_compatible_cohort_can_bridge_overlapping_zones(self):
        rows = [candidate(300, "a", 400), candidate(600, "a", 700), candidate(600, "b", 700),
                candidate(900, "b", 1000), candidate(1200, "c", 1300), candidate(1800, "c", 1900)]
        self.assertEqual([len(group) for group in compatible_groups(rows)], [4, 1, 1])

    def test_distinct_trade_checks_both_robust_holding_periods(self):
        rows = [candidate(300, "a", 550, 650, "one"), candidate(600, "b", 750, 800, "two"),
                candidate(950, "b", 1300, 1400, "three")]
        self.assertTrue(has_two(rows[:2]))
        self.assertFalse(has_two(rows[:2], robust=True))
        self.assertTrue(has_two(rows, robust=True))
        for method in ("earliest", "quality"):
            self.assertEqual(len(representatives(rows, method)), 2)
            self.assertEqual({row["zone"] for row in representatives(rows, method)}, {"one", "three"})

    def test_incomplete_coverage_cannot_establish_absence(self):
        slots = {clock("09:35"): [True, True], clock("09:40"): [False, False]}
        coverage = morning_coverage([], [], slots, clock("12:00"))
        self.assertTrue(coverage["insufficient_for_morning_absence"])
        self.assertTrue(coverage["no_favorable_observed"])
        self.assertFalse(coverage["no_favorable_with_complete_coverage"])


if __name__ == "__main__":
    unittest.main()
