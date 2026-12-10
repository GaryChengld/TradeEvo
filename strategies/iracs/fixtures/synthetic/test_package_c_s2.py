"""Synthetic-only C-S2 contract, isolation-envelope and output tests."""
import unittest
import json
import sys
import tempfile
from pathlib import Path

from iracs.package_c_census import (compare_contracts, receipt, summarize_geometry,
                                    credit_flag_names, inventory_record,
                                    validate_geometry_rows, validate_projection)
sys.path.insert(0, str(Path(__file__).parents[2] / "tools"))
from package_c_s2 import _bwrap_prefix, effective_config
from iracs.artifacts import publish, read_verified


def rows(contract, config="sha256:config", pricer="sha256:pricer"):
    observation = "IRACS-DATA-0.2" if contract == "PRIMARY" else "IRACS-DATA-0.2-DELAY5"
    result = []
    for minute in range(600, 720, 5):
        for side in ("PCS", "CCS"):
            result.append({"schema": "IRACS-CANDIDATE-GEOMETRY-0.1", "day": "2026-04-01", "minute": minute,
                           "side": side, "sessionEligibility": "ELIGIBLE", "state": "VALID", "reason": "OK",
                           "spot": "5000", "shortStrike": "4990", "longStrike": "4980",
                           "shortPremium": "1.20", "longPremium": "0.20", "rawNetCredit": "1.00",
                           "normalizedCredit": "1.00", "boundaryNormalization": "NONE", "ISD": "10",
                           "targetDeviation": "0.10", "observationContract": observation,
                           "pricingConfigIdentity": config, "pricerIdentity": pricer})
    return result


class PackageCS2SyntheticTest(unittest.TestCase):
    def test_exact_owner_receipt_binds_config_and_scoped_roots(self):
        config_path = (Path(__file__).parents[2] / "config" / "package-c-s2.json")
        config = json.loads(config_path.read_text(encoding="utf-8"))
        claim = receipt(config, "a" * 40, "OWNER_AUTHORIZED")
        self.assertEqual(claim["task"], "PKC-C-S2")
        self.assertEqual(claim["input_boundary"], "SPX_VIX_DECISION_TIME_ONLY")
        self.assertEqual(receipt(config, "a" * 40, "OWNER_AUTHORIZATION_REQUIRED")["status"],
                         "OWNER_AUTHORIZATION_REQUIRED")
        with self.assertRaises(ValueError):
            receipt(config, "deadbeef", "OWNER_AUTHORIZED")

    def test_ir003_credit_flags_use_exact_fractional_boundaries(self):
        self.assertIn("BASELINE_TARGET_STRUCTURALLY_IMPOSSIBLE",
                      credit_flag_names("0.1083333333333333333333333333"))
        self.assertNotIn("BASELINE_TARGET_STRUCTURALLY_IMPOSSIBLE",
                         credit_flag_names("0.1083333333333333333333333334"))
        self.assertIn("CONSERVATIVE_TARGET_STRUCTURALLY_IMPOSSIBLE",
                      credit_flag_names("0.2708333333333333333333333333"))
        self.assertNotIn("CONSERVATIVE_TARGET_STRUCTURALLY_IMPOSSIBLE",
                         credit_flag_names("0.2708333333333333333333333334"))
        self.assertNotIn("BASELINE_STOP_ALREADY_MET_AT_UNCHANGED_VALUE", credit_flag_names("0.025"))
        self.assertIn("BASELINE_STOP_ALREADY_MET_AT_UNCHANGED_VALUE", credit_flag_names("0.075"))
        self.assertNotIn("CONSERVATIVE_STOP_ALREADY_MET_AT_UNCHANGED_VALUE", credit_flag_names("0.0625"))
        self.assertIn("CONSERVATIVE_STOP_ALREADY_MET_AT_UNCHANGED_VALUE", credit_flag_names("0.375"))

    def test_inventory_record_persists_all_listed_files_and_hash(self):
        snapshot = {"directories": ["geometry/PRIMARY"],
                    "files": {"geometry/PRIMARY/records.jsonl": {"bytes": 3, "sha256": "a" * 64}}}
        record = inventory_record("PKC-C-S2-SYNTHETIC", snapshot)
        self.assertEqual(record["files"], snapshot["files"])
        self.assertEqual(record["file_count"], 1)
        self.assertEqual(record["scope"], "ALL_PUBLISHED_FILES_BEFORE_INVENTORY_AND_FINAL_SEAL")
        with tempfile.TemporaryDirectory() as temp:
            identity = publish(Path(temp) / "inventory", [record], schema=record["schema"],
                               key_fields=("run_id",), lineage={"fixture": "synthetic"})
            _, loaded = read_verified(Path(temp) / "inventory", identity, record["schema"],
                                      key_fields=("run_id",))
            self.assertEqual(loaded[0]["files"], snapshot["files"])
            self.assertEqual(identity, publish(Path(temp) / "inventory", [record], schema=record["schema"],
                                               key_fields=("run_id",), lineage={"fixture": "synthetic"}))

    def test_runtime_config_pins_ir003_pricer_and_pid_isolation(self):
        config = effective_config()
        self.assertEqual(config["pricing_config_sha256"].lower(),
                         "932458277ec0ab178bdc57680235cbc46d5dcce2e34372d643bf443cfe3815ce")
        self.assertIn("--unshare-pid", _bwrap_prefix("bwrap"))
        self.assertIn("--unshare-net", _bwrap_prefix("bwrap"))

    def test_full_synthetic_geometry_grid_is_exact_and_outcome_blind(self):
        primary = validate_geometry_rows(rows("PRIMARY"), ("2026-04-01",), contract="PRIMARY",
                                         config_identity="sha256:config", pricer_identity="sha256:pricer")
        delayed = validate_geometry_rows(rows("DELAY5"), ("2026-04-01",), contract="DELAY5",
                                         config_identity="sha256:config", pricer_identity="sha256:pricer")
        self.assertEqual(len(primary), 48)
        summary = summarize_geometry(primary, run_id="PKC-C-S2-SYNTHETIC", contract="PRIMARY",
                                      config_identity="sha256:config", pricer_identity="sha256:pricer")
        self.assertEqual(summary["rowCount"], 48)
        self.assertEqual(summary["outcomeAccess"], "NONE")
        self.assertEqual(summary["breachFrequencies"], "NOT_COMPUTED")
        self.assertEqual(len(summary["absoluteRiskLimits"]), 48)
        comparison = compare_contracts(primary, delayed, run_id="PKC-C-S2-SYNTHETIC")
        self.assertEqual(comparison["jointValidRows"], 48)
        self.assertEqual(comparison["stateChanges"], 0)

    def test_projection_allowlist_accepts_only_timed_spx_vix_and_complete_grid(self):
        projection = []
        for minute in range(600, 720, 5):
            for side in ("PCS", "CCS"):
                projection.append({"schema": "IRACS-PKC-GEOMETRY-INPUT-0.1", "day": "2026-04-01",
                    "minute": minute, "side": side, "sessionEligibility": "ELIGIBLE", "spot": "5000",
                    "vix": "15", "observationContract": "IRACS-DATA-0.2",
                    "pricingConfigIdentity": "sha256:config"})
        self.assertEqual(len(validate_projection(projection, ("2026-04-01",), contract="PRIMARY",
                                                 pricing_config_identity="sha256:config")), 48)
        projection[0]["future_high"] = "5001"
        with self.assertRaises(ValueError):
            validate_projection(projection, ("2026-04-01",), contract="PRIMARY",
                                pricing_config_identity="sha256:config")

    def test_geometry_input_field_identity_population_and_lineage_are_fail_closed(self):
        candidate = rows("PRIMARY")
        with self.assertRaises(ValueError):
            validate_geometry_rows(candidate[:-1], ("2026-04-01",), contract="PRIMARY",
                                   config_identity="sha256:config", pricer_identity="sha256:pricer")
        candidate[0]["NSLR"] = "0/30"
        with self.assertRaises(ValueError):
            validate_geometry_rows(candidate, ("2026-04-01",), contract="PRIMARY",
                                   config_identity="sha256:config", pricer_identity="sha256:pricer")
        candidate = rows("PRIMARY")
        candidate[0]["pricingConfigIdentity"] = "sha256:wrong"
        with self.assertRaises(ValueError):
            validate_geometry_rows(candidate, ("2026-04-01",), contract="PRIMARY",
                                   config_identity="sha256:config", pricer_identity="sha256:pricer")


if __name__ == "__main__":
    unittest.main()
