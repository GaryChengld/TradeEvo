import unittest
from unittest.mock import patch

from valuation_reconstruction_audit import capability, raw_source, tally_gates


class CapabilityTest(unittest.TestCase):
    def setUp(self):
        self.position = {"position_id": "exact", "entry": 36005, "nominal": 36000,
                         "width": 10, "raw_credit": 1.1}
        self.window = {"deadline": 36905, "original_exits": [36305, 36605],
                       "historical_common_end": 36305}
        self.path = [(36005, 36000, 1.1, None, None), (36305, 36300, 1.2, .8, 1.3),
                     (36605, 36600, 1.4, .9, 1.5), (36905, 36900, 1.6, None, None)]

    def audit(self, raw):
        return capability(raw, self.position, self.window, 5)

    def test_complete_and_after_original_exits(self):
        row = self.audit(self.path)
        self.assertEqual(("A", 36905, 1), (row["status"], row["last_contiguous"], row["post_both"]))
        self.assertTrue(row["deadline_close"])
        self.assertFalse(row["deadline_interval"])

    def test_gap_cannot_be_bridged(self):
        row = self.audit(self.path[:1] + self.path[2:])
        self.assertEqual(("C", [36305], 36005), (row["status"], row["missing_intermediate"], row["last_contiguous"]))
        self.assertEqual("B", self.audit(self.path[:2])["status"])

    def test_missing_interval_and_deadline(self):
        no_interval = (36305, 36300, 1.2, None, None)
        row = self.audit([self.path[0], no_interval, *self.path[2:]])
        self.assertEqual(("D", [36305]), (row["status"], row["missing_interval"]))
        self.assertEqual("E", self.audit(self.path[:-1])["status"])

    def test_exact_clock_entry_and_bounds(self):
        for replacement in ((36306, 36300, 1.2, .8, 1.3), (36305, 36300, 10.1, .8, 1.3),
                            (36305, 36300, 1.2, 1.3, .8), (36305, 36300, 1.2, None, 1.3)):
            with self.subTest(replacement=replacement), self.assertRaises(ValueError):
                self.audit([self.path[0], replacement, *self.path[2:]])
        with self.assertRaises(ValueError):
            self.audit([(36005, 36000, 1.2, None, None), *self.path[1:]])

    def test_only_exact_archived_identity_and_geometry(self):
        record = {"position": self.position, "value_source_position": None}
        fresh = {("exact",): {"marks": self.path}}
        self.assertEqual(("MR019-S01", "exact", self.path), raw_source(record, {}, fresh, {}))
        with self.assertRaises(KeyError):
            raw_source(record, {}, {("neighbor",): {"marks": self.path}}, {})
        record["value_source_position"] = "old"
        previous = {("old",): {"marks": self.path}}
        geometry = {"old": {"position": {"width": 5}}}
        with patch("valuation_reconstruction_audit.same_geometry", return_value=False):
            with self.assertRaises(ValueError):
                raw_source(record, previous, {}, geometry)

    def test_each_side_and_transition_gate_is_required(self):
        row = {"total": 10, "complete": 8}
        sides = {side: {"all": row, "deadline_to_stop": row} for side in ("PUT", "CALL")}
        thresholds = {"gate_numerator": 4, "gate_denominator": 5}
        self.assertEqual("GO", tally_gates(sides, thresholds)[1])
        for side in sides:
            for cohort in sides[side]:
                sides[side][cohort] = {"total": 10, "complete": 7}
                self.assertEqual("STOP", tally_gates(sides, thresholds)[1])
                sides[side][cohort] = row
