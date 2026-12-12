"""S4 readiness tools: the matrix counts only reviewed evidence that exists, never counts deferred units as verified, and states its completeness
honestly; identities recompute independently; the scoring draft, its manifest and its receipt never authorize anything."""
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

IR = Path(__file__).resolve().parents[1]
TOOLS = IR / "tools"


def load(name):
    spec = importlib.util.spec_from_file_location(name, TOOLS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Readiness(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.generator = load("generate_ir011_a001_matrix")
        cls.matrix = cls.generator.generate()
        cls.units = {u["unit"]: u for u in cls.matrix["units"]}

    def test_changed_units_are_not_reused_and_are_mapped_only_through_reviewed_resolutions(self):
        changed = [u for u in self.matrix["units"] if u["text_status"] == "CHANGED_BY_AMENDMENT_001"]
        self.assertEqual({u["unit"] for u in changed}, {"SD-STA-1", "SD-GATE-5", "SD-EVO-1", "SD-EVO-2", "SD-EVO-3", "SD-HASH-1", "VT-4", "CP-2"})
        for u in changed:
            self.assertFalse(u["s2_evidence_reusable"], u["unit"])
            if u["state"]["deferred_not_verified"]:  # VT-4 and CP-2: changed text on a later-stage obligation, still deferred and unverified
                self.assertTrue(u["amendment_001_changed_text_for_deferred_unit"])
                self.assertFalse(u["state"]["code_and_test_mapped"])
                self.assertTrue(u["state"]["needs_reverification"])
            else:
                self.assertIsNotNone(u["resolution_class"], u["unit"])
                self.assertTrue(u["state"]["code_and_test_mapped"], u["unit"])

    def test_every_reference_in_the_matrix_exists_and_a_mapped_unit_has_code_and_a_test(self):
        for u in self.matrix["units"]:
            for ref in u["code_refs"]:
                self.assertTrue(self.generator.check_code_ref(ref), (u["unit"], ref))
            for ref in u["test_refs"]:
                self.assertTrue(self.generator.check_test_ref(ref), (u["unit"], ref))
            if u["state"]["code_and_test_mapped"]:
                self.assertTrue(u["code_refs"] and u["test_refs"], u["unit"])

    def test_new_units_and_deferred_units(self):
        for unit in ("SD-STA-7", "SV-24", "SV-25", "SV-26"):
            u = self.units[unit]
            self.assertEqual(u["text_status"], "NEW_IN_AMENDMENT_001")
            self.assertIsNotNone(u["resolution_class"])
            self.assertTrue(u["state"]["code_and_test_mapped"] and u["state"]["independent_inference_verified"], unit)
        deferred = [u for u in self.matrix["units"] if u["state"]["deferred_not_verified"]]
        self.assertEqual(len(deferred), 12)
        self.assertFalse(any(u["state"]["code_and_test_mapped"] or u["state"]["independent_inference_verified"] for u in deferred))

    def test_completeness_is_computed_not_asserted_and_no_blocker_remains_after_g1(self):
        c = self.matrix["coverage"]
        mapped = sum(u["requires"]["production_code_mapping"] and u["state"]["code_and_test_mapped"] for u in self.matrix["units"])
        required = sum(u["requires"]["production_code_mapping"] for u in self.matrix["units"])
        self.assertEqual((c["code_and_test_mapped"], c["require_code_and_test_mapping"]), (mapped, required))
        self.assertEqual(c["units"], 191)
        self.assertEqual(c["applicable_to_s4_pre_scoring_stage"], 191 - 12)
        self.assertEqual(c["traceability_100_percent_established"], mapped == required)
        # the S4 completeness rule is stricter than mapping; SD-SCO-2 was its last blocker and G1 structural evidence resolved it
        self.assertTrue(c["s4_completeness_rule_satisfied"])
        self.assertEqual(self.matrix["completeness_blockers"], [])
        self.assertEqual(c["owner_grant_required"], 0)
        sco2 = self.units["SD-SCO-2"]
        self.assertEqual(sco2["resolution_class"], "MAPPED_REAL_ARTIFACT_STRUCTURE_VERIFIED_UNDER_G1")
        self.assertIsNone(sco2["owner_grant_required"])
        self.assertTrue(any("RUN-002" in e for e in sco2["real_artifact_evidence"]))
        self.assertEqual(self.matrix["unmarked_amended_text_requiring_markers_or_owner_decision"], [])
        self.assertEqual(set(self.matrix["amended_text_units_mapped_through_the_amendment_record"]),
                         {"HEADER-1", "HEADER-2", "SD-STA-0", "VER-STRUCT", "VER-FIELDS", "CONF-1"})

    def test_identities_recompute_and_a_scoring_draft_cannot_validate(self):
        tool = load("ir011_s4_readiness")
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            matrix_path = out / "matrix.json"
            matrix_path.write_text(json.dumps(self.matrix))
            tool.main(str(out / "o"), str(matrix_path))
            verification = json.loads((out / "o/stream-registry-verification.json").read_text())
            self.assertTrue(verification["all_checks_passed"], verification["checks"])
            self.assertEqual(verification["streams"], len(json.loads((out / "o/stream-registry-exploratory-148.json").read_text())["streams"]))
            self.assertEqual(verification["registered_secondary_ids_without_a_stream"], [])
            draft = json.loads((out / "o/draft-scoring-receipt-v4-unauthorized.json").read_text())
            self.assertFalse(draft["authorization"]["authorized"])
            self.assertEqual(draft["status"], "DRAFT_UNAUTHORIZED")
            self.assertIsNone(draft["bindings"]["s4_implementation_commit"])
            self.assertTrue(draft["bindings"]["s4_completeness_rule_satisfied"])
            self.assertEqual(draft["bindings"]["s4_completeness_rule_blockers"], [])
            self.assertEqual(draft["access"]["outcome_artifacts"], "NOT_GRANTED")
            manifest = json.loads((out / "o/scoring-artifact-manifest-draft-unauthorized.json").read_text())
            self.assertEqual(manifest["status"], "DRAFT_UNAUTHORIZED_NOT_INVENTORIED")
            self.assertTrue(all(item["sha256"] is None and item["path"] is None for item in manifest["outcome_inputs"]))
            stage_a = json.loads((out / "o/preflight-stage-a-report.json").read_text())
            self.assertEqual(stage_a["stage_b_real_artifact_preflight"]["status"], "NOT_RUN")
            self.assertTrue(stage_a["checks"]["scoring_receipt_draft_refused_by_validate_receipt"])
            self.assertTrue(stage_a["checks"]["a_receipt_bound_to_the_superseded_core_is_refused"])


if __name__ == "__main__":
    unittest.main()
