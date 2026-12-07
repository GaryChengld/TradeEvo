"""MR036 synthetic-only archive writer regressions."""
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from practical_selection import pricing_settings
from realistic_exit.policy import prepare
from valuation_archive_integration import EARLY, NORMAL, STRESS, material, lifecycle
from valuation_archive_prototype import schedule
from valuation_archive_reader import ask, open_channels
from valuation_archive_schema import validate
from valuation_archive_writer import publish, read_partition, validate_bundle


class ArchiveWriterTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.complete, cls.phase = material("complete")

    def publish(self, directory, fixture=None, **kwargs):
        p, r, proof, _, _ = self.complete if fixture is None else fixture
        return publish(Path(directory), [(p, r, proof)], close=EARLY, capture_delay=10, **kwargs)

    def test_schedule_and_recording(self):
        p, r, proof, _, _ = self.complete
        self.assertEqual(schedule(p["entryAvailableAt"], NORMAL, 10)[-1], 53710)
        self.assertEqual(schedule(p["entryAvailableAt"], EARLY, 10)[-1], 46510)
        self.assertEqual(tuple(x["availableAt"] for x in r), validate_bundle(p, r, proof, EARLY, 10))
        self.assertEqual(r[0]["rawLongOptionValue"], "0.0")
        self.assertTrue(r[-1]["intervalValuationSupport"]["policyExempt"])
        self.assertEqual(r[-1]["intervalValuationSupport"]["status"], "SUPPORTED")

    def test_missingness_and_scenario_knownness(self):
        (_, r, _, _, _), _ = material("incomplete")
        flags = ("SPX_ABSENT", "SPX_INVALID", "VIX_ABSENT", "VIX_NON_NUMERIC", "VIX_REJECTED",
                 "VIX_NOT_AVAILABLE_AT_CLOCK", "UNKNOWN", "REQUIRED_INTERVAL_INPUT_MISSING",
                 "TIMESTAMP_ALIGNMENT_FAILURE", "UNKNOWN")
        self.assertEqual(len(flags), len(STRESS))
        for row, flag in zip(r[1:], flags):
            self.assertIn(flag, row["missingReasonCodes"])
        self.assertEqual(r[8]["valuationStatus"], "PARTIAL")
        self.assertIsNotNone(r[8]["rawSpreadDebit"])
        self.assertEqual(r[8]["intervalValuationSupport"]["status"], "MISSING")
        self.assertIn("PREVIOUS_PRICING_CLOCK_UNAVAILABLE", r[8]["missingReasonCodes"])
        self.assertEqual(r[1]["vixValue"], "18.0")
        self.assertIsNone(r[6]["vixValue"])
        self.assertEqual(r[3]["scenarioValuations"][0]["adjustedLiquidationDebit"], None)

    def test_calculator_failure_taxonomy(self):
        for mode, reason in (("request_failure", "CALCULATOR_REQUEST_FAILURE"),
                             ("response_failure", "CALCULATOR_RESPONSE_FAILURE")):
            (p, r, proof, raw, _), _ = material(mode)
            self.assertEqual(raw, [])
            self.assertTrue(all(reason in row["missingReasonCodes"] and row["rawSpreadDebit"] is None for row in r))
            validate_bundle(p, r, proof, EARLY, 10)

    def test_duplicate_nonfinite_and_inconsistent_lineage_rejected(self):
        p, r, proof, _, _ = deepcopy(self.complete)
        with self.assertRaisesRegex(ValueError, "duplicate"):
            validate_bundle(p, [*r, r[-1]], proof, EARLY, 10)
        r[0]["archiveIdentity"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "identity mismatch"):
            validate_bundle(p, r, proof, EARLY, 10)
        r[0]["archiveIdentity"] = p["archiveIdentity"]
        r[0]["rawSpreadDebit"] = "NaN"
        from jsonschema import ValidationError
        with self.assertRaises(ValidationError):
            validate("PositionValuationRecord", r[0])

    def test_partition_quarantine_and_immutable_reproduction(self):
        def interrupt(_):
            raise OSError("synthetic interrupted publication")
        with TemporaryDirectory() as a, TemporaryDirectory() as b:
            with self.assertRaisesRegex(OSError, "interrupted"):
                self.publish(a, before_publish=interrupt)
            failure = next(Path(a).rglob("failure.json"))
            self.assertIn(".quarantine-", failure.parent.name)
            self.assertEqual(json.loads(failure.read_bytes())["reason"], "INCOMPLETE_PARTITION_WRITE")
            with self.assertRaisesRegex(ValueError, "quarantined"):
                read_partition(failure.parent)
            self.assertFalse(any(p for p in Path(a).rglob("partition.json") if ".quarantine-" not in str(p)))
            first, second = self.publish(a), self.publish(b)
            self.assertEqual(read_partition(first), read_partition(second))
            with self.assertRaisesRegex(FileExistsError, "immutable"):
                self.publish(a)
            self.assertEqual(read_partition(first), read_partition(second))

    def test_completeness_classifications(self):
        for mode, classification in (("complete", "COMPLETE"), ("incomplete", "DISCONTINUOUS"),
                                     ("partial", "PARTIAL_CONTIGUOUS"), ("response_failure", "UNSUPPORTED")):
            fixture, _ = material(mode)
            with TemporaryDirectory() as directory:
                path = self.publish(directory, fixture)
                rows = json.loads((path / "completeness.json").read_bytes())
                self.assertTrue(all(m["classification"] == classification for m in rows))
                self.assertTrue(all(m["expectedObservationCount"] == m["presentObservationCount"] for m in rows))

    def test_separate_trusted_clock_and_scenario(self):
        with TemporaryDirectory() as directory:
            p, r, _, _, _ = self.complete
            path = self.publish(directory)
            with open_channels(path, p["positionId"], "conservative") as (clock, consumer):
                self.assertEqual(ask(consumer, ["next"]), {"error": "CLOCK_NOT_RELEASED"})
                self.assertEqual(ask(consumer, ["release", r[0]["availableAt"]]),
                                 {"error": "UNSUPPORTED_CONSUMER_COMMAND"})
                self.assertEqual(ask(clock, ["release", r[1]["availableAt"]]), {"error": "INVALID_CLOCK_ADVANCE"})
                for row in r[:2]:
                    t = row["availableAt"]
                    self.assertEqual(ask(clock, ["release", t]), {"released": t})
                    got = ask(consumer, ["next"])
                    self.assertEqual(got["debit"], row["scenarioValuations"][1]["adjustedLiquidationDebit"])
                    self.assertNotIn("scenarioValuations", got)
                    self.assertEqual(ask(consumer, ["next"]), {"error": "CLOCK_NOT_RELEASED"})

    def test_policy_boundaries_precedence_and_cost(self):
        expected = {"boundary": ("profit_target", "RESOLVED"),
                    "deadline": ("deadline_liquidation", "RESOLVED"),
                    "ambiguity": ("ambiguous_target_and_stop", "UNRESOLVED"),
                    "wide_gap": ("profit_target", "UNRESOLVED"),
                    "partial": ("unresolved", "UNRESOLVED")}
        for mode, result in expected.items():
            fixture, phase = material(mode)
            p, _, _, raw, _ = fixture
            with TemporaryDirectory() as directory:
                path = self.publish(directory, fixture)
                row = lifecycle(path, p, "baseline", raw, phase, EARLY)
                self.assertEqual((row["reason"], row["status"]), result)
                if mode == "boundary":
                    credit, marks = prepare(raw, pricing_settings(phase)["baseline"], 10., 900, 100)
                    self.assertEqual(marks[0][2], 2 * credit)
                    self.assertEqual(marks[1][2], .30 * credit)
                    self.assertEqual(float(row["grossPayoff"]) - float(row["netPayoff"]), 2.)
                if mode == "deadline":
                    self.assertEqual(float(row["adjustedExitDebit"]), 10.)
