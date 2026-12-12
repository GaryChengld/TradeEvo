"""IR011 S4 pre-scoring gates: binding negative checks and the completeness rule. Invented identities only; no artifact is read."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(HERE), str(ROOT / "strategies/iracs/src/python")]

from iracs import s3_receipts as rc  # noqa: E402
from iracs import s4_preflight as pf  # noqa: E402

H = lambda c: c * 64  # noqa: E731
EXPECTED = {"protocol_core_hash": H("a"), "registration_hash": H("b"), "calendar_hash": H("c"), "stream_registry_hash": H("d"),
            "traceability_matrix_sha256": H("e"), "s4_preflight_hash": H("f"), "artifact_manifest_sha256": H("1"),
            "census_decision_seal_sha256": H("2"), "s4_implementation_commit": "3" * 40, "amendment_id": "IRACS-SEQDECISION-0.1-A001"}
GOOD = dict(EXPECTED, method_id="IRACS-JDMB-1", stream_registry_tier="EXPLORATORY")
LITERAL = ("amendment_id", "method_id", "stream_registry_tier")


class Bindings(unittest.TestCase):
    def test_matching_bindings_have_no_mismatch(self):
        self.assertEqual(pf.binding_mismatches(GOOD, EXPECTED), [])

    def test_every_binding_is_rejected_when_changed_missing_or_malformed(self):
        for key in GOOD:
            wrong = "OTHER" if key in LITERAL else ("0" * 40 if key == "s4_implementation_commit" else "0" * 64)
            self.assertTrue(pf.binding_mismatches(dict(GOOD, **{key: wrong}), EXPECTED), f"changed {key}")
            self.assertTrue(pf.binding_mismatches({k: v for k, v in GOOD.items() if k != key}, EXPECTED), f"missing {key}")
            self.assertTrue(pf.binding_mismatches(dict(GOOD, **{key: None}), EXPECTED), f"null {key}")
        malformed = dict(EXPECTED, protocol_core_hash="XYZ")
        self.assertTrue(pf.binding_mismatches(dict(GOOD, protocol_core_hash="XYZ"), malformed))  # malformed even when equal

    def test_a_draft_with_null_bindings_can_never_pass_and_a_scoring_receipt_never_validates(self):
        nulls = {k: None for k in GOOD}
        self.assertEqual(len(pf.binding_mismatches(nulls, nulls)), len(GOOD))
        draft = rc.draft_receipt(rc.SCORING, GOOD, [])
        with self.assertRaises(rc.ReceiptError):
            rc.validate_receipt(draft, rc.SCORING, {})
        self.assertFalse(rc.HISTORICAL_EXECUTION_ENABLED)


def unit(name, mapped=True, inference_required=False, inference_done=True, reverify=False, deferred=False, preflight=False,
         evidence=("x",), grant=None):
    return {"unit": name, "owner_grant_required": grant, "real_artifact_evidence": list(evidence),
            "requires": {"production_code_mapping": not deferred, "independent_inference_verification": inference_required,
                         "real_artifact_structural_preflight": preflight},
            "state": {"code_and_test_mapped": mapped, "independent_inference_verified": inference_done,
                      "needs_reverification": reverify, "deferred_not_verified": deferred}}


def matrix(units, unmarked=()):
    return {"units": list(units), "unmarked_amended_text_requiring_markers_or_owner_decision": list(unmarked)}


class Completeness(unittest.TestCase):
    def test_the_completeness_gate_blocks_every_unmapped_partial_or_unmarked_unit_and_ignores_only_deferrals(self):
        clean = matrix([unit("A"), unit("B", inference_required=True), unit("D", mapped=False, deferred=True)])
        self.assertEqual(pf.completeness_blockers(clean), [])
        pf.completeness_gate(clean)
        cases = {"NOT_MAPPED_TO_CODE_AND_TEST": unit("U", mapped=False),
                 "INDEPENDENT_INFERENCE_NOT_VERIFIED": unit("U", inference_required=True, inference_done=False),
                 "NEEDS_REVERIFICATION": unit("U", reverify=True),
                 "REAL_ARTIFACT_PREFLIGHT_OUTSTANDING": unit("U", preflight=True, evidence=()),
                 "OWNER_GRANT_REQUIRED: g": unit("U", grant="g")}
        for expected, bad in cases.items():
            self.assertIn({"unit": "U", "blocker": expected}, pf.completeness_blockers(matrix([unit("A"), bad])))
            with self.assertRaises(pf.PreflightError):
                pf.completeness_gate(matrix([bad]))
        self.assertEqual(pf.completeness_blockers(matrix([unit("A")], ["HEADER-1"])),
                         [{"unit": "HEADER-1", "blocker": "AMENDED_TEXT_WITHOUT_REGISTERED_MARKER"}])


class Manifest(unittest.TestCase):
    @staticmethod
    def draft():
        return {"status": "DRAFT_UNAUTHORIZED_NOT_INVENTORIED", "authorization": None,
                "outcome_inputs": [{"role": "OUTCOME", "artifact_identity": None, "sha256": None, "path": None,
                                    "length_bytes": None, "owner_grant_required": "g"}]}

    def test_a_draft_manifest_never_names_an_inventoried_outcome_artifact(self):
        pf.validate_scoring_manifest_draft(self.draft())
        for field in ("artifact_identity", "sha256", "path", "length_bytes"):
            bad = self.draft()
            bad["outcome_inputs"][0][field] = "x"
            with self.assertRaises(pf.PreflightError):
                pf.validate_scoring_manifest_draft(bad)
        no_grant = self.draft()
        no_grant["outcome_inputs"][0]["owner_grant_required"] = None
        with self.assertRaises(pf.PreflightError):
            pf.validate_scoring_manifest_draft(no_grant)
        for edit in ({"status": "AUTHORIZED"}, {"authorization": {"owner": "x"}}):
            with self.assertRaises(pf.PreflightError):
                pf.validate_scoring_manifest_draft(dict(self.draft(), **edit))


class InventoriedManifest(unittest.TestCase):
    @staticmethod
    def manifest():
        def files(n, role):
            return [{"path": f"p/{i}.jsonl", "day": f"2026-04-{i + 1:02d}", "sha256": H("a"), "length_bytes": 10 + i, "role": role} for i in range(n)]
        return {"status": "INVENTORIED_UNAUTHORIZED_NO_SCORING_ACCESS", "authorization": None, "calendar_dates": 3,
                "decision_inputs": {"files": files(3, "WORKER_DAY")},
                "outcome_inputs": {"files": files(3, "VALUE_RECORDS"), "value_access": "NOT_GRANTED", "inventory_sha256": H("b"),
                                   "scoring_receipt_required": "SCIENTIFIC_SCORING_RECEIPT"}}

    def test_a_complete_inventory_without_authorization_passes(self):
        m = self.manifest()
        m["decision_inputs"]["files"] += [{"path": "decision-seal.json", "day": "ALL", "sha256": H("c"), "length_bytes": 5, "role": "RUN_LEVEL"},
                                          {"path": "census-result.json", "day": "ALL", "sha256": H("d"), "length_bytes": 6, "role": "RUN_LEVEL"}]
        pf.validate_scoring_manifest_inventoried(m)

    def test_incomplete_granted_or_authorized_inventories_are_refused(self):
        def edit(fn):
            m = self.manifest()
            fn(m)
            with self.assertRaises(pf.PreflightError):
                pf.validate_scoring_manifest_inventoried(m)
        edit(lambda m: m.update(status="DRAFT_UNAUTHORIZED_NOT_INVENTORIED"))
        edit(lambda m: m.update(authorization={"owner": "x"}))
        edit(lambda m: m["outcome_inputs"].update(value_access="GRANTED"))
        edit(lambda m: m["outcome_inputs"].pop("scoring_receipt_required"))
        edit(lambda m: m["outcome_inputs"].pop("inventory_sha256"))
        edit(lambda m: m["outcome_inputs"]["files"].pop())  # does not cover the calendar
        edit(lambda m: m["outcome_inputs"]["files"][0].update(sha256="short"))
        edit(lambda m: m["outcome_inputs"]["files"][1].update(day="2026-04-01"))  # duplicated date
        edit(lambda m: m["decision_inputs"]["files"][0].update(length_bytes=0))
        edit(lambda m: m["decision_inputs"].update(files=[]))

    def test_a_manifest_with_every_binding_filled_still_cannot_authorize_scoring(self):
        bindings = dict(GOOD)
        self.assertEqual(pf.binding_mismatches(bindings, EXPECTED), [])
        draft = rc.draft_receipt(rc.SCORING, bindings, [])
        with self.assertRaises(rc.ReceiptError):
            rc.validate_receipt(draft, rc.SCORING, EXPECTED)


if __name__ == "__main__":
    unittest.main()
