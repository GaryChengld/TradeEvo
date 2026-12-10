"""Fail-closed C-S4 configuration, receipt, and manifest readiness checks."""
import unittest
from pathlib import Path
from unittest.mock import patch

from iracs.artifacts import sha, strict_json
import package_c_s4_windows as s

ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / "config/package-c-s4.json"
TEMPLATE = ROOT / "research/PKC-C-S3-evaluator-integration/authorization-template.json"


class PackageCS4ReadinessTest(unittest.TestCase):
    def test_all_frozen_design_identities_verify(self):
        from iracs.artifacts import strict_json
        config = strict_json(CONFIG.read_bytes())
        s._verify_frozen_identities(config)

    def test_malformed_design_hash_fails_closed(self):
        from iracs.artifacts import strict_json
        config = strict_json(CONFIG.read_bytes())
        config["frozen_design_sha256"]["validation-design.md"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "frozen design identities"):
            s._verify_frozen_identities(config)

    def test_non_authorizing_receipt_cannot_enter_historical_path(self):
        input_manifest = Path(r"C:\Workspaces\sharedData\IRACS\inputs\IR010-001\package-c-s4-input-manifest.json")
        with self.assertRaisesRegex(PermissionError, "not explicitly authorized"):
            s._authorize(CONFIG, TEMPLATE, input_manifest, sha(TEMPLATE.read_bytes()))

    def test_incomplete_sealed_manifest_is_rejected_before_scoring(self):
        input_manifest = Path(r"C:\Workspaces\sharedData\IRACS\inputs\IR010-001\package-c-s4-input-manifest.json")
        config_bytes, manifest_bytes = CONFIG.read_bytes(), input_manifest.read_bytes()
        config = strict_json(config_bytes)
        receipt = {"schema": s.AUTH_SCHEMA, "status": "OWNER_AUTHORIZED",
            "owner_identity": "synthetic-test-owner", "authorized_at_utc": "2026-12-10T00:00:00Z",
            "authorized_branch": "strategy/iracs", "implementation_commit": "a" * 40,
            "configuration_sha256": sha(config_bytes), "input_manifest_sha256": sha(manifest_bytes),
            "ir010_prediction_seal": config["ir010_prediction_seal"],
            "ir010_inventory_sha256": config["ir010_inventory_sha256"],
            "ir010_d02_report": config["ir010_d02_report"], "c_s2_seal": config["c_s2_seal"]}
        import tempfile
        with tempfile.TemporaryDirectory(prefix="iracs-receipt-test-") as temp:
            receipt_path = Path(temp) / "receipt.json"
            receipt_path.write_bytes(__import__("json").dumps(receipt).encode())
            with patch.object(s, "_git", side_effect=["a" * 40, "strategy/iracs", ""]):
                with self.assertRaisesRegex(ValueError, "input manifest seal identity"):
                    s._authorize(CONFIG, receipt_path, input_manifest, sha(receipt_path.read_bytes()))


if __name__ == "__main__":
    unittest.main()
