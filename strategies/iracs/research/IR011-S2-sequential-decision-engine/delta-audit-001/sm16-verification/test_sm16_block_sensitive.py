"""Executable SM-16 test: a verdict that differs between block lengths 5 and 10 is reported as BLOCK_SENSITIVE.

Artifacts (invented fixture, production run) come from ``run_sm16_production.py``. Set
``SM16_ARTIFACTS`` to a directory holding them to reuse a previous run; otherwise the production
run is executed once in a temporary directory (about 2 to 3 minutes).
Run: python -I -B -X utf8 test_sm16_block_sensitive.py
"""

from __future__ import annotations

import copy
from fractions import Fraction
import gzip
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import sm16_fixture as fx  # noqa: E402,F401  (sets sys.path for iracs and the verifier)
import verify_ir011_synthetic_result as verifier  # noqa: E402
import verify_sm16  # noqa: E402
from iracs.seqdecision_config import load_engine_config  # noqa: E402
from iracs.seqdecision_resampler import stream_identity  # noqa: E402

ROOT = fx.ROOT
PY = sys.executable
_ARTIFACTS: Path | None = None
_TMP = []


def artifacts() -> Path:
    global _ARTIFACTS
    if _ARTIFACTS:
        return _ARTIFACTS
    given = os.environ.get("SM16_ARTIFACTS")
    if given and (Path(given) / "sm16-result.json").exists():
        _ARTIFACTS = Path(given)
        return _ARTIFACTS
    tmp = tempfile.TemporaryDirectory()
    _TMP.append(tmp)
    subprocess.run([PY, "-I", "-B", "-X", "utf8", str(HERE / "run_sm16_production.py"), tmp.name],
                   check=True, capture_output=True, text=True)
    _ARTIFACTS = Path(tmp.name)
    return _ARTIFACTS


def load(name: str):
    return json.loads((artifacts() / name).read_bytes().decode("utf-8"))


def frac(text: str) -> Fraction:
    return Fraction(text)


class TestSM16BlockSensitive(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = load("sm16-result.json")
        cls.receipt = load("sm16-receipt.json")
        cls.log = load("sm16-production-log.json")
        cls.p5 = cls.result["primary_comparisons"]["PCMP5"]
        cls.p10 = cls.result["primary_block10_sensitivity"]["PCMP5"]

    # ----------------------------------------------------------------- fixture
    def test_fixture_is_invented_synthetic_and_uses_registered_parameters(self):
        self.assertEqual(self.result["data_tier"], "SYNTHETIC")
        self.assertIs(self.result["historical_access"], False)
        self.assertIs(self.result["historical_scoring"], False)
        self.assertEqual(len(self.result["calendar"]), 60)
        config = load_engine_config(ROOT)
        self.assertEqual(config["bootstrap_draws"], 10_000)
        self.assertEqual(config["block_lengths"], {"primary": 5, "sensitivity": 10})
        self.assertEqual((config["pass_tail"], config["fail_tail"]), ("1/100", "1/200"))
        self.assertEqual((self.p5["A"], self.p5["B"], self.p5["type"], self.p5["label"]),
                         ("V03", "V01", "F", "PRIMARY"))
        self.assertEqual(self.result["protocol_core_hash"],
                         "0f48fa7a496667fcf26f04c3e6a4328f3d8bb9d137ffea77e10f104f20818967")

    # ----------------------------------------------------------------- streams and draws
    def test_registered_stream_identities_and_draw_counts(self):
        calendar = tuple(self.result["calendar"])
        core = self.result["protocol_core_hash"]
        for comparison, population, block in ((self.p5, "FULL", 5), (self.p10, "FULL_BLOCK10_SENSITIVITY", 10)):
            expected, _ = stream_identity(core, "SYNTHETIC", "PCMP5", population, calendar, block, 10_000)
            self.assertEqual(comparison["stream_id"], expected)
            self.assertEqual(self.receipt["stream_registry"][f"PCMP5|{population}|{block}|10000"], expected)
            self.assertEqual(comparison["draw_count"], 10_000)
            self.assertEqual(comparison["population_id"], population)
        self.assertNotEqual(self.p5["stream_id"], self.p10["stream_id"])
        self.assertNotEqual(self.p5["index_sequence_sha256"], self.p10["index_sequence_sha256"])

    # ----------------------------------------------------------------- production verdicts
    def test_block5_and_block10_verdicts_differ_and_floors_guards_pass(self):
        self.assertEqual(self.p5["verdict"], "PASS")
        self.assertEqual((self.p10["verdict"], self.p10["reason"]), ("INCONCLUSIVE", "PRECISION"))
        self.assertNotEqual(self.p5["verdict"], self.p10["verdict"])
        for comparison in (self.p5, self.p10):
            self.assertEqual(comparison["all_failures"], [])           # floors, guard, degenerate: none
            self.assertGreaterEqual(comparison["decision_discordant_dates"], 15)
            self.assertGreaterEqual(comparison["outcome_discordant_dates"], 10)
        self.assertEqual(self.result["guard_statuses"]["R0"]["PCS:H15"], "ADEQUATE")

    def test_interval_endpoints_decide_the_two_verdicts_against_the_registered_margins(self):
        margin_uey, margin_sey = Fraction(-2, 100), Fraction(-3, 100)   # Type F: PRM-DU, PRM-ES
        ub5 = frac(self.p5["intervals"]["uey_adverse"]["interval"][1])
        lb5 = frac(self.p5["intervals"]["sey_adverse"]["interval"][0])
        ub10 = frac(self.p10["intervals"]["uey_adverse"]["interval"][1])
        lb10 = frac(self.p10["intervals"]["sey_adverse"]["interval"][0])
        self.assertTrue(ub5 <= margin_uey and lb5 >= margin_sey)       # block 5 satisfies both PASS conditions
        self.assertTrue(ub10 > margin_uey)                             # block 10 does not
        self.assertTrue(lb10 >= margin_sey)                            # the difference is the UEY bound only
        self.assertLess(ub5, ub10)

    # ----------------------------------------------------------------- production sensitivity path
    def test_block_sensitive_is_reported_by_production_and_the_primary_verdict_is_unchanged(self):
        self.assertEqual(self.p5["block10_sensitivity"], "BLOCK_SENSITIVE")
        delegated = {(c["population_id"], c["block_length"]): c for c in self.log["evaluate_comparison_calls_delegated"]}
        self.assertEqual(set(delegated), {("FULL", 5), ("FULL_BLOCK10_SENSITIVITY", 10)})
        # the verdict the real evaluator returned before the engine added the flag is the verdict reported
        self.assertEqual(delegated[("FULL", 5)]["verdict_returned_by_evaluate_comparison"], self.p5["verdict"])
        self.assertEqual(delegated[("FULL_BLOCK10_SENSITIVITY", 10)]["verdict_returned_by_evaluate_comparison"],
                         self.p10["verdict"])
        self.assertEqual(self.p5["verdict"], "PASS")
        self.assertNotIn("block10_sensitivity", self.p10)
        for other in ("PCMP1", "PCMP2", "PCMP3", "PCMP4"):               # placeholders are inert
            self.assertEqual(self.result["primary_comparisons"][other]["status"], "NOT_RUN_SM16_BOUNDED")

    # ----------------------------------------------------------------- independent verification
    def test_independent_verifier_in_a_separate_process_agrees(self):
        out = artifacts() / "independent-verification-test.json"
        proc = subprocess.run([PY, "-I", "-B", "-X", "utf8", str(HERE / "verify_sm16.py"), str(artifacts()), str(out)],
                              capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
        summary = json.loads(out.read_text(encoding="utf-8"))
        self.assertEqual(summary["status"], "PASS")
        self.assertEqual(summary["sm16"], {
            "flag_agrees": True, "independent_block10_sensitivity_flag": "BLOCK_SENSITIVE",
            "independent_block10_verdict": "INCONCLUSIVE", "independent_block5_verdict": "PASS",
            "reported_flag": "BLOCK_SENSITIVE"})
        self.assertEqual(summary["checks_performed"]["bootstrap_comparisons_recomputed"], 2)
        self.assertEqual(summary["checks_performed"]["bootstrap_draws_recomputed"], 20_000)
        self.assertEqual(summary["checks_performed"]["decision_seal_recomputed"], 1)
        self.assertEqual(summary["decision_seal_sha256"], self.result["decision_seal_sha256"])

    def test_verifier_rejects_corrupted_endpoints_verdicts_and_stream_identity(self):
        outcomes, inputs = load("verifier-outcomes.json"), load("verifier-inputs.json")

        def verify(result):
            return verifier.verify_object(result, outcomes=outcomes, inputs=inputs, receipt=self.receipt,
                                          only_comparisons={"PCMP5"})
        self.assertEqual(verify(copy.deepcopy(self.result))["status"], "PASS")
        mutations = (
            ("block-10 verdict", lambda r: r["primary_block10_sensitivity"]["PCMP5"].__setitem__("verdict", "PASS")),
            ("block-5 verdict", lambda r: r["primary_comparisons"]["PCMP5"].__setitem__("verdict", "INCONCLUSIVE")),
            ("block-10 endpoint", lambda r: r["primary_block10_sensitivity"]["PCMP5"]["intervals"]["uey_adverse"]
             ["interval"].__setitem__(1, r["primary_comparisons"]["PCMP5"]["intervals"]["uey_adverse"]["interval"][1])),
            ("block-5 endpoint", lambda r: r["primary_comparisons"]["PCMP5"]["intervals"]["sey_adverse"]["interval"]
             .__setitem__(0, "-1/2")),
            ("block-10 stream id", lambda r: r["primary_block10_sensitivity"]["PCMP5"].__setitem__("stream_id", "0" * 64)),
            ("block-10 index digest", lambda r: r["primary_block10_sensitivity"]["PCMP5"]
             .__setitem__("index_sequence_sha256", self.p5["index_sequence_sha256"])),
        )
        for label, mutate in mutations:
            with self.subTest(corruption=label):
                bad = copy.deepcopy(self.result)
                mutate(bad)
                with self.assertRaises(verifier.VerificationError):
                    verify(bad)

    def test_a_wrong_sensitivity_flag_is_detected_by_the_independent_flag_derivation(self):
        outcomes, inputs = load("verifier-outcomes.json"), load("verifier-inputs.json")
        summary = verifier.verify_object(copy.deepcopy(self.result), outcomes=outcomes, inputs=inputs,
                                         receipt=self.receipt, only_comparisons={"PCMP5"})
        self.assertEqual(verify_sm16.check_flag(summary, self.result)["independent_block10_sensitivity_flag"],
                         "BLOCK_SENSITIVE")
        wrong = copy.deepcopy(self.result)
        wrong["primary_comparisons"]["PCMP5"]["block10_sensitivity"] = "NOT_BLOCK_SENSITIVE"
        with self.assertRaisesRegex(ValueError, "flag differs"):
            verify_sm16.check_flag(summary, wrong)
        missing = copy.deepcopy(self.result)
        del missing["primary_comparisons"]["PCMP5"]["block10_sensitivity"]
        with self.assertRaisesRegex(ValueError, "flag differs"):
            verify_sm16.check_flag(summary, missing)


if __name__ == "__main__":
    unittest.main(verbosity=2)
