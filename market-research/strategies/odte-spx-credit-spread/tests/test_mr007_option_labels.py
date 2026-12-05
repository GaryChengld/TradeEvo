"""MR007 policy support, chronological order and survival tests."""

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "opportunities"))

from phase1.data import clock
from underlying_risk.books import checkpoint_state, ordered
from underlying_risk.labels import collapse, population


class OptionLabels(unittest.TestCase):
    def test_robust_mismatch_requires_assessable_counterpart(self):
        robust = {"paired": True, "robust": True, "baseline_favorable": True}
        unknown = {"paired": False, "robust": False, "baseline_favorable": False}
        unfavorable = {**unknown, "paired": True}
        self.assertEqual(population(robust, unknown, "A"), "unassessable")
        self.assertEqual(population(robust, unfavorable, "A"), "A_only_robust")
        self.assertEqual(population(unfavorable, robust, "Legacy"), "D_only_robust")
        self.assertEqual(population(robust, robust, "A"), "both_robust")

    def test_dedup_preserves_distinct_configuration_overlap(self):
        row = {"day": "2026-04-01", "entry": 36010, "side": "PUT", "common": True, "short": 99}
        a = {**row, "spread": "d10w5", "old_robust": True, "new_robust": False, "population": "A_only_robust"}
        d = {**row, "spread": "d10w10", "old_robust": False, "new_robust": True, "population": "D_only_robust"}
        collapsed, = collapse([a, d], "A")
        self.assertEqual(collapsed["population"], "both_robust")
        self.assertFalse(collapsed["shared_robust_configuration"])
        self.assertIsNone(collapsed["short"])

    @staticmethod
    def example():
        return {"day": "2026-04-01", "variant": "E01", "side": "CALL", "spread": "d10w10",
                "policy_key": "D", "clock": "0", "pricing": "baseline", "cap": 2, "entry": clock("10:00") + 10,
                "resolved": True, "outcome": {"exit_second": clock("10:40") + 10}}

    def test_second_trade_is_an_actual_admission(self):
        first = self.example()
        second = {**first, "entry": clock("10:45") + 10}
        self.assertEqual(list(ordered([second, first])), [(first, 1), (second, 2)])
        unresolved_first = {**first, "resolved": False, "outcome": None}
        with self.assertRaises(ValueError):
            list(ordered([unresolved_first, second]))

    def test_missing_exit_distinct_from_known_afternoon_survival(self):
        wall = clock("13:00")
        positive = {**self.example(), "risk": {"open_at": {str(wall): True}, "proxy_exit": True,
                                             "unresolved_cutoff": False}}
        missing = {**positive, "resolved": False, "risk": {**positive["risk"], "proxy_exit": False,
                                                           "unresolved_cutoff": True}}
        for time in (wall, clock("15:00")):
            self.assertEqual(checkpoint_state(positive, time), "confirmed")
            self.assertEqual(checkpoint_state(missing, time), "unresolved")
