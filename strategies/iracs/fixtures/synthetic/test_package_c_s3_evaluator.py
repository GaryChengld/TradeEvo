"""Strict C-S3 evaluator adapter tests over invented production-format rows."""
import copy
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from iracs.artifacts import publish
from iracs.calendar import authorized_calendar
from iracs.package_c_evaluator import (_compact_provenance, _discrimination_disposition,
    BUNDLE_SCHEMA, CS2_SEAL, IR010_D02_REPORT, IR010_INVENTORY_SHA256,
    IR010_PREDICTION_SEAL, _points_estimate, _validate_anchor_consistency,
    _validate_bundle, _verdict, evaluate_package_c, load_ir010_official_p90,
    load_cs2_geometry, load_ir010_source_bundle)
from fractions import Fraction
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

    @classmethod
    def authorized_dates(cls):
        iracs = Path(__file__).resolve().parents[2]
        return authorized_calendar(iracs / "config/authorized-calendar.json")

    def test_ir010_adapter_compares_real_calendar_tuple_exactly(self):
        dates = list(self.authorized_dates())
        self.assertEqual(len(dates), 148)
        with tempfile.TemporaryDirectory() as directory:
            missing_inventory = Path(directory) / "not-read-after-calendar-check.json"
            with self.assertRaises(FileNotFoundError):
                load_ir010_source_bundle(prediction_artifacts={}, value_artifacts={},
                    support_artifacts={}, source_run_root=directory,
                    inventory_path=missing_inventory, dates=dates)
            changed = list(dates)
            changed[-1] = "2026-11-25"
            with self.assertRaisesRegex(ValueError, "calendar differs"):
                load_ir010_source_bundle(prediction_artifacts={}, value_artifacts={},
                    support_artifacts={}, source_run_root=directory,
                    inventory_path=missing_inventory, dates=changed)

    def test_historical_bundle_compares_real_calendar_tuple_exactly(self):
        dates = list(self.authorized_dates())

        def bundle(calendar):
            return {"schema": BUNDLE_SCHEMA, "runId": "IR010-001",
                "mode": "HISTORICAL", "condition": "PRIMARY",
                "predictionSeal": IR010_PREDICTION_SEAL, "cS2Seal": CS2_SEAL,
                "predictionInventorySha256": IR010_INVENTORY_SHA256,
                "d02ReportIdentity": IR010_D02_REPORT, "dates": calendar,
                "artifactBindings": {}, "forecastRows": [], "valueRows": [],
                "supportRows": [], "officialP90Calibration": {}}

        self.assertEqual(len(dates), 148)
        with self.assertRaisesRegex(ValueError, "artifact binding fields mismatch"):
            _validate_bundle(bundle(dates))
        changed = list(dates)
        changed[-1] = "2026-11-25"
        with self.assertRaisesRegex(ValueError, "historical bundle differs"):
            _validate_bundle(bundle(changed))

    def test_c_s2_geometry_loader_uses_package_relative_census_validator(self):
        seal_verifier = SimpleNamespace(
            FINALIZER_IMPLEMENTATION_COMMIT="synthetic-finalizer",
            _verify_published_seal=Mock(return_value={"geometry_records": 14208}),
            _load_geometry=Mock(return_value={"PRIMARY": ([], "synthetic-pricer")}))
        validated = [{"synthetic": True}]
        with tempfile.TemporaryDirectory() as directory, \
                patch.dict(sys.modules, {"package_c_s2_seal_windows": seal_verifier}), \
                patch("iracs.package_c_census.validate_geometry_rows", return_value=validated) as validate:
            observed = load_cs2_geometry(directory, contract="PRIMARY")
        self.assertIs(observed, validated)
        self.assertEqual(validate.call_args.kwargs["contract"], "PRIMARY")
        self.assertEqual(len(validate.call_args.args[1]), 148)

    def test_official_p90_loader_reads_original_six_clock_report_schema(self):
        summary = {"status": "ADEQUATE", "dates": 5, "inclusive": "0.9",
                   "strict": "0.9", "interval": ["0.8", "1.0"],
                   "exceedance_count": 0, "relative_exceedance_count": 0,
                   "exceedance_bp": None, "relative_exceedance": None,
                   "boundary_disagreements": 0}
        cells = {f"{side}_{horizon}": dict(summary)
                 for side in ("PCS", "CCS")
                 for horizon in ("H15", "H30", "H60", "H120")}
        frozen = {"aggregate": dict(summary), "cells": cells}
        row = {"schema": "IRACS-IR010-REPORT-0.1", "run_id": "IR010-001",
               "seal": "a" * 64,
               "conditions": {"PRIMARY_1.00": {"comparisons": {"C1": {
                   "six_clock": {"calibration": {"R0": {"90": frozen}}}}}}}}
        with tempfile.TemporaryDirectory() as directory:
            identity = publish(Path(directory), [row], schema="IRACS-IR010-REPORT-0.1",
                               key_fields=("run_id",), lineage={})
            with patch("iracs.package_c_evaluator.IR010_D02_REPORT", identity), \
                    patch("iracs.package_c_evaluator.IR010_PREDICTION_SEAL", "a" * 64):
                observed = load_ir010_official_p90(directory, report_identity=identity,
                    prediction_seal="a" * 64, condition="PRIMARY_1.00")
        self.assertEqual(observed["PCS"], {"aggregate": "ADEQUATE",
            "officialAggregate": "ADEQUATE", "H15": "ADEQUATE", "H30": "ADEQUATE",
            "H60": "ADEQUATE", "H120": "ADEQUATE"})
        self.assertEqual(observed["CCS"], observed["PCS"])

    def test_official_p90_loader_rejects_missing_six_clock_horizon_cell(self):
        summary = {"status": "ADEQUATE", "dates": 5, "inclusive": "0.9",
                   "strict": "0.9", "interval": ["0.8", "1.0"],
                   "exceedance_count": 0, "relative_exceedance_count": 0,
                   "exceedance_bp": None, "relative_exceedance": None,
                   "boundary_disagreements": 0}
        cells = {f"{side}_{horizon}": dict(summary)
                 for side in ("PCS", "CCS")
                 for horizon in ("H15", "H30", "H60", "H120")}
        del cells["CCS_H120"]
        frozen = {"aggregate": dict(summary), "cells": cells}
        row = {"schema": "IRACS-IR010-REPORT-0.1", "run_id": "IR010-001",
               "seal": "b" * 64,
               "conditions": {"PRIMARY_1.00": {"comparisons": {"C1": {
                   "six_clock": {"calibration": {"R0": {"90": frozen}}}}}}}}
        with tempfile.TemporaryDirectory() as directory:
            identity = publish(Path(directory), [row], schema="IRACS-IR010-REPORT-0.1",
                               key_fields=("run_id",), lineage={})
            with patch("iracs.package_c_evaluator.IR010_D02_REPORT", identity), \
                    patch("iracs.package_c_evaluator.IR010_PREDICTION_SEAL", "b" * 64):
                with self.assertRaisesRegex(ValueError, "calibration schema mismatch"):
                    load_ir010_official_p90(directory, report_identity=identity,
                        prediction_seal="b" * 64, condition="PRIMARY_1.00")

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

    def test_points_estimate_uses_eight_cells_and_equal_side_weight(self):
        forecasts, labels, keys = {}, {}, []
        for side, challenger, reference in (("PCS", 150, 200), ("CCS", 250, 300)):
            key = ("2026-07-01", 600, side)
            keys.append(key)
            labels[key] = {"anchor": "1000", "horizons": {
                horizon: {"state": "COMPLETE", "mae": "100"}
                for horizon in ("H15", "H30", "H60", "H120")}}
            for model, estimate in (("R0", challenger), ("REF", reference)):
                forecasts[(model, *key)] = {"quantiles": {
                    horizon: {str(level): {"bp": str(estimate * 10)} for level in (80, 90)}
                    for horizon in ("H15", "H30", "H60", "H120")}}
        self.assertAlmostEqual(_points_estimate(keys, forecasts, labels, "R0", "REF"), 0.375)
        self.assertAlmostEqual(_points_estimate(keys[:1], forecasts, labels, "R0", "REF"), 0.5)
        self.assertAlmostEqual(_points_estimate(keys[1:], forecasts, labels, "R0", "REF"), 0.25)

    def test_unavailable_block10_interval_is_a_local_inconclusive_verdict(self):
        verdict, reasons = _verdict(
            {"status": "ASSESSABLE", "reasons": []},
            {"estimate": Fraction(1, 20), "interval": (Fraction(1, 40), Fraction(1, 10))},
            {"estimate": Fraction(1, 20)}, {"estimate": Fraction(1, 20)},
            {"estimate": Fraction(1, 20)}, {"status": "INCONCLUSIVE", "interval": None},
            Fraction(1, 20), "PASS")
        self.assertEqual(verdict, "INCONCLUSIVE")
        self.assertEqual(reasons, ("GUARD_OR_PRECISION",))

    def test_anchor_mismatch_fails_geometry_label_join(self):
        key = ("2026-07-01", 600, "PCS")
        with self.assertRaisesRegex(ValueError, "geometry spot and joint value anchor"):
            _validate_anchor_consistency(
                {key: {"anchor": "5000"}},
                {key: {"state": "VALID", "spot": "5000.01"}})

    def test_discrimination_requires_local_support_floor(self):
        auc = {"interval": (Fraction(3, 5), Fraction(4, 5))}
        self.assertEqual(_discrimination_disposition(
            auc, event_ok=True, support_status="INCONCLUSIVE"), "INCONCLUSIVE")
        self.assertEqual(_discrimination_disposition(
            auc, event_ok=True, support_status="ASSESSABLE"), "DISCRIMINATION_SUPPORTED")


if __name__ == "__main__":
    unittest.main()
