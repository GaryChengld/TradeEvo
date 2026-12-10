"""Strict C-S3 evaluator adapter tests over invented production-format rows."""
import copy
import unittest

from iracs.package_c_evaluator import (_compact_provenance, _validate_bundle,
                                       evaluate_package_c, load_ir010_source_bundle)
from package_c_s3_inputs import synthetic_bundles


class PackageCS3EvaluatorTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bundles, cls.geometry = synthetic_bundles(days=40)

    def test_production_grid_and_exact_joint_side_mates_validate(self):
        for condition in ("PRIMARY", "DELAY5"):
            forecasts, values, support = _validate_bundle(self.bundles[condition], allow_synthetic=True)
            self.assertEqual(len(forecasts), 5 * 40 * 24 * 2)
            self.assertEqual(len(values), 40 * 24 * 2)
            self.assertEqual(len(support), 40 * 24)

    def test_rejects_changed_c_s2_seal(self):
        bundle = copy.deepcopy(self.bundles["PRIMARY"])
        bundle["cS2Seal"] = "0" * 64
        with self.assertRaises(ValueError):
            _validate_bundle(bundle, allow_synthetic=True)

    def test_ir010_adapter_rejects_nonfrozen_prediction_seal_identity(self):
        with self.assertRaisesRegex(ValueError, "seal or completion-inventory identity"):
            load_ir010_source_bundle(prediction_artifacts={}, value_artifacts={},
                support_artifacts={}, prediction_seal="0" * 64,
                inventory_sha256="0" * 64, dates=[])

    def test_rejects_wrong_selected_support_digest(self):
        bundle = copy.deepcopy(self.bundles["PRIMARY"])
        row = next(row for row in bundle["forecastRows"] if row["state"] == "SUPPORTED")
        row["selected"][0][2] = "0" * 64
        with self.assertRaises(ValueError):
            _validate_bundle(bundle, allow_synthetic=True)

    def test_historical_mode_cannot_use_reduced_bootstrap_draws(self):
        bundles = copy.deepcopy(self.bundles)
        for bundle in bundles.values():
            bundle["mode"] = "HISTORICAL"
            bundle["runId"] = "IR010-001"
            bundle["dates"] = ["2026-01-01"] * 148
        # Draw count is rejected before historical rows or identities are opened.
        with self.assertRaises(ValueError):
            evaluate_package_c(bundles, self.geometry, draws=25)

    def test_compact_provenance_round_trips_ordered_source_identities(self):
        keys = [("2026-07-01", 600, "PCS")]
        support = ["a" * 64, "b" * 64]
        values = ["c" * 64, "d" * 64]
        record = {"J": 1, "n": 2, "probability": {"numerator": 1, "denominator": 2},
                  "marginalPassingCounts": {"H15": 1}, "vectorVersion": "IRACS-RLV-0.1",
                  "orderedPathIdentities": ["e" * 64, "f" * 64],
                  "supportArtifactIdentity": {"candidate": "a" * 64, "orderedSelected": support},
                  "valueArtifactIdentity": {"candidate": "c" * 64, "orderedSelected": values}}
        compact = _compact_provenance(keys, "R0", {("R0", *keys[0]): record}, {})
        indexed = compact["records"]["2026-07-01/600"]
        self.assertEqual([compact["pathIdentityTable"][i] for i in indexed["orderedPathIdentityRefs"]],
                         record["orderedPathIdentities"])
        self.assertEqual([compact["supportArtifactIdentityTable"][i]
                          for i in indexed["supportArtifactIdentityRefs"]["orderedSelected"]], support)
        self.assertEqual([compact["valueArtifactIdentityTable"][i]
                          for i in indexed["valueArtifactIdentityRefs"]["orderedSelected"]], values)


if __name__ == "__main__":
    unittest.main()
