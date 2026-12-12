"""S4 readiness tools: the matrix never counts changed, new or deferred units as verified; identities recompute independently; a scoring draft never validates."""
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1] / "tools"


def load(name):
    spec = importlib.util.spec_from_file_location(name, TOOLS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Readiness(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.matrix = load("generate_ir011_a001_matrix").generate()
        cls.units = {u["unit"]: u for u in cls.matrix["units"]}

    def test_changed_units_are_not_reused_or_counted_as_verified(self):
        changed = [u for u in self.matrix["units"] if u["text_status"] == "CHANGED_BY_AMENDMENT_001"]
        self.assertEqual({u["unit"] for u in changed}, {"SD-STA-1", "SD-GATE-5", "SD-EVO-1", "SD-EVO-2", "SD-EVO-3", "SD-HASH-1"})
        for u in changed:
            self.assertFalse(u["s2_evidence_reusable"])
            self.assertEqual(u["test_refs"], [])
            self.assertTrue(u["state"]["needs_reverification"])
            self.assertFalse(u["state"]["code_and_test_mapped"])

    def test_new_units_and_deferred_units_are_not_verified(self):
        for unit in ("SD-STA-7", "SV-24", "SV-25", "SV-26"):
            u = self.units[unit]
            self.assertEqual(u["text_status"], "NEW_IN_AMENDMENT_001")
            self.assertFalse(u["state"]["code_and_test_mapped"] or u["state"]["independent_inference_verified"])
        deferred = [u for u in self.matrix["units"] if u["state"]["deferred_not_verified"]]
        self.assertEqual(len(deferred), 12)
        self.assertFalse(any(u["state"]["code_and_test_mapped"] or u["state"]["independent_inference_verified"] for u in deferred))

    def test_completeness_is_not_overstated(self):
        c = self.matrix["coverage"]
        self.assertFalse(c["traceability_100_percent_established"])
        self.assertFalse(c["independent_inference_100_percent_established"])
        self.assertEqual(c["units"], 185)
        self.assertEqual(c["code_and_test_mapped"], sum(u["state"]["code_and_test_mapped"] for u in self.matrix["units"]))
        self.assertIn("HEADER-1", self.matrix["unmarked_amended_text_requiring_markers_or_owner_decision"])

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
            self.assertFalse(draft["bindings"]["traceability_complete"])


if __name__ == "__main__":
    unittest.main()
