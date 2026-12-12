"""IR011-S4 production runner: receipt gate, sealed-decision reuse, publication and independent verification. Invented data only."""
import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(ROOT / "strategies/iracs/src/python"), str(HERE), str(ROOT)]

import ir011_repair002b_fixtures as fixtures  # noqa: E402
import verify_ir011_synthetic_result as verifier  # noqa: E402
from iracs import s4_runner  # noqa: E402
from iracs.s3_broker import canonical  # noqa: E402
from iracs.s3_receipts import SCORING, ReceiptError, draft_receipt  # noqa: E402
from iracs.s4_receipts import G1  # noqa: E402
from iracs.seqdecision_config import load_engine_config, validate_engine_config  # noqa: E402
from iracs.seqdecision_engine import build_stream_registry  # noqa: E402
from iracs.seqdecision_protocol import canonical_json_bytes, load_and_validate_registration  # noqa: E402

SIDES, HORIZONS = ("PCS", "CCS"), (15, 30, 60, 120)
VERIFIER = HERE / "verify_ir011_synthetic_result.py"


def exploratory_guards():
    cells = [f"{s}:H{h}" for s in SIDES for h in HORIZONS]
    return {"R0": {c: "ADEQUATE" for c in cells}, "REF": {c: "ADEQUATE" for c in cells}, "REF-ALL": {c: "NOT_RECORDED" for c in cells}}


class Gate(unittest.TestCase):
    def kwargs(self, calls):
        return dict(data=(), load_outcomes=lambda: calls.append("outcomes opened") or {}, config={}, registration={}, registration_hash="0" * 64,
                    guards={}, reuse={})

    def test_every_existing_receipt_class_is_refused_before_any_outcome_is_loaded(self):
        draft = draft_receipt(SCORING, {"protocol_core_hash": "1" * 64}, [])
        authorized_looking = {**draft, "status": "AUTHORIZED", "authorization": {"authorized": True, "owner_identity": "x", "authorized_at_utc": "2026-12-11T00:00:00Z",
                                                                                 "signature": "s", "acknowledgement": "a"}}
        others = [{"class": G1}, {"class": "STRUCTURAL_INSPECTION_RECEIPT"}, {"class": "OUTCOME_FREE_CENSUS_RECEIPT"}, {}, draft, authorized_looking]
        for receipt in others:
            calls = []
            with self.assertRaises(ReceiptError, msg=receipt.get("class")):
                s4_runner.run_scoring(receipt, {}, **self.kwargs(calls))
            self.assertEqual(calls, [])

    def test_scoring_is_disabled_and_has_no_public_bypass(self):
        self.assertFalse(s4_runner.SCORING_EXECUTION_ENABLED)
        with self.assertRaises(ReceiptError):
            s4_runner.execute_authorized("not an authority", (), {}, {}, {}, "0" * 64, {}, {})
        public = [n for n in dir(s4_runner) if not n.startswith("_") and callable(getattr(s4_runner, n)) and getattr(getattr(s4_runner, n), "__module__", "") == s4_runner.__name__]
        self.assertIn("run_scoring", public)


class S4Config(unittest.TestCase):
    def test_s4_config_differs_from_s2_only_in_scope_flags_and_amendment_identities(self):
        s2, s4 = load_engine_config(ROOT), s4_runner.load_s4_context(ROOT)[0]
        self.assertEqual({k for k in s2 if s2[k] != s4[k]},
                         {"execution_scope", "historical_access", "historical_scoring", "protocol_core_hash", "registration_hash"})
        self.assertEqual(s4["protocol_core_hash"], "aa0a236aeda22070db5df548eb9ad00e55330cfd27aa9e1387efdd381beda200")
        with self.assertRaises(ValueError):
            validate_engine_config(s4)  # an S4 config never validates as the synthetic S2 scope
        with self.assertRaises(ValueError):
            validate_engine_config(s2, scope="S4")  # and the synthetic S2 config never validates as S4


class SealedReuse(unittest.TestCase):
    CAL = ("2026-04-01", "2026-04-02")
    CAPABILITY = {"R0": False, "REF": False, "RALL": False}

    def body(self, day):
        clocks = [f"{m // 60:02d}:{m % 60:02d}" for m in range(600, 720, 5)]
        records, geometry = [], []
        for clock in clocks:
            for side in ("PCS", "CCS"):
                geometry.append({"minute": clock, "side": side, "state": "VALID", "spot": "5000", "ISD": "20"})
                for predictor in ("R0", "REF", "RALL"):
                    records.append({"day": day, "clock": clock, "side": side, "predictor": predictor, "sessionValid": True,
                                    "normalizedEstimateStatus": "PREDICTION_UNKNOWN", "reasonCode": "FEATURE_UNAVAILABLE", "n": None, "J": None,
                                    "marginalPassingCounts": {}, "selectedPathIdentities": [], "causalAvailable": False, "exactQ": {}})
        return {"day": day, "records": records, "geometry": geometry}

    def test_decisions_recomputed_from_worker_bodies_equal_the_sealed_file_and_tampering_is_caught(self):
        from iracs.s3_census import decision_rows
        data = s4_runner.rebuild_day_inputs([self.body(d) for d in self.CAL], self.CAL, self.CAPABILITY)
        records = sorted([r for item in data for r in decision_rows(item)[2]], key=lambda r: (r["day"], r["variant_id"]))
        sealed = {"calendar": list(self.CAL), "records": records}
        raw = json.dumps(sealed, sort_keys=True).encode()
        import hashlib
        digest = hashlib.sha256(raw).hexdigest()
        report = s4_runner.verify_sealed_reuse(data, sealed, digest, raw)
        self.assertTrue(report["decisions_equal_sealed"])
        self.assertEqual(report["dates"], 2)
        bad = copy.deepcopy(sealed)
        bad["records"][3]["action"] = "ENTER" if bad["records"][3]["action"] != "ENTER" else "NO_TRADE"
        raw_bad = json.dumps(bad, sort_keys=True).encode()
        with self.assertRaises(s4_runner.SealedReuseError):
            s4_runner.verify_sealed_reuse(data, bad, hashlib.sha256(raw_bad).hexdigest(), raw_bad)
        with self.assertRaises(s4_runner.SealedReuseError):
            s4_runner.verify_sealed_reuse(data, sealed, "0" * 64, raw)
        with self.assertRaises(s4_runner.SealedReuseError):
            s4_runner.rebuild_day_inputs([self.body(self.CAL[1]), self.body(self.CAL[0])], self.CAL, self.CAPABILITY)


class ProductionPathOnInventedData(unittest.TestCase):
    """The authorized path (shared evaluator, EXPLORATORY streams, publication, independent verification) exercised only on invented inputs."""

    @classmethod
    def setUpClass(cls):
        cls.calendar = fixtures.SMALL_CALENDAR
        cls.days = fixtures.build_days("small", cls.calendar, r0_exact_quantiles=False)
        cls.outcomes = fixtures.build_outcomes("small", cls.days)
        cls.config, cls.registration, cls.reg_hash = s4_runner.load_s4_context(ROOT)
        authority = s4_runner.Authority("a" * 64)
        cls.result = s4_runner.execute_authorized(authority, cls.days, cls.outcomes, cls.config, cls.registration, cls.reg_hash,
                                                  exploratory_guards(), {"records": 0, "decisions_equal_sealed": True})

    def test_result_is_labelled_exploratory_historical_with_the_receipt_identity(self):
        r = self.result
        self.assertEqual((r["schema"], r["data_tier"]), (s4_runner.RESULT_SCHEMA, "EXPLORATORY_HISTORICAL"))
        self.assertTrue(r["historical_access"] and r["historical_scoring"])
        self.assertEqual(r["scoring_receipt_identity_sha256"], "a" * 64)
        self.assertEqual(r["preflight"]["tier"], "EXPLORATORY")
        self.assertFalse(r["preflight"]["scoring_started"])

    def test_stream_identities_use_the_exploratory_tier_and_differ_from_synthetic(self):
        explore = build_stream_registry(self.registration["protocol_core_hash"], self.calendar, "EXPLORATORY")
        synthetic = build_stream_registry(self.registration["protocol_core_hash"], self.calendar)
        self.assertEqual(set(explore), set(synthetic))
        self.assertTrue(all(explore[k] != synthetic[k] for k in explore))

    def test_publication_is_create_only_and_the_independent_verifier_passes_the_published_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            published = s4_runner.publish_result(self.result, tmp, "RUN-T1")
            with self.assertRaises(FileExistsError):
                s4_runner.publish_result(self.result, tmp, "RUN-T1")
            self.assertEqual(Path(published["path"]).read_bytes(), canonical(self.result))
            registry = build_stream_registry(self.registration["protocol_core_hash"], self.calendar, "EXPLORATORY")
            summary = s4_runner.verify_published(published["path"], VERIFIER, outcomes=fixtures.export_outcomes(self.outcomes),
                                                 inputs=fixtures.export_inputs(self.days), receipt={"stream_registry": registry}, root=ROOT,
                                                 profile="EXPLORATORY", only_comparisons={"PCMP1", "SCMP11-V03-PCS"})
            self.assertEqual(summary["status"], "PASS")
            self.assertEqual(summary["result_sha256"], published["sha256"])

    def test_verifier_profiles_do_not_cross_accept(self):
        raw = canonical(self.result)
        result = json.loads(raw)
        with self.assertRaises(verifier.VerificationError):
            verifier.verify_object(result, root=ROOT, profile="SYNTHETIC", skip_bootstrap=True)
        synthetic_like = copy.deepcopy(result)
        synthetic_like["historical_access"] = synthetic_like["historical_scoring"] = False
        with self.assertRaises(verifier.VerificationError):
            verifier.verify_object(synthetic_like, root=ROOT, profile="EXPLORATORY", skip_bootstrap=True)
        no_receipt = copy.deepcopy(result)
        no_receipt.pop("scoring_receipt_identity_sha256")
        with self.assertRaises(verifier.VerificationError):
            verifier.verify_object(no_receipt, root=ROOT, profile="EXPLORATORY", skip_bootstrap=True)


if __name__ == "__main__":
    unittest.main()
