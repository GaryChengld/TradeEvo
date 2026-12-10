"""Synthetic-only checks for native Windows Standard Research Mode."""
import os
from pathlib import Path
import sys
import tempfile
import unittest

IRACS = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(IRACS / "tools"))
sys.path.insert(0, str(IRACS / "src/python"))
sys.path.insert(0, str(IRACS / "fixtures/synthetic"))

from iracs.artifacts import canonical, sha, strict_json, read_verified
from iracs.calendar import Session
from iracs.data import PRIMARY
from iracs.windows_runtime import ntfs_inventory, ntfs_preflight, publish_ntfs, verify_ntfs_inventory
from package_c_s2 import _projection, effective_config
from package_c_s2_windows import _manifest, _windows_projection, runtime_manifest, windows_receipt
from test_foundation import synthetic_rows


class WindowsStandardModeTest(unittest.TestCase):
    def test_runtime_manifest_preserves_scientific_identity_and_disclaims_sandbox(self):
        config = effective_config()
        runtime = runtime_manifest(config)
        self.assertEqual(runtime["execution_mode"], "STANDARD_RESEARCH_MODE")
        self.assertEqual(runtime["isolation_assurance"], "NO_OS_ENFORCED_FILESYSTEM_ISOLATION")
        self.assertEqual(runtime["scientific_configuration_sha256"],
                         "4813ae4ee4c5ee2bc738fa68ea900b965d35fb1c6a524113e03f2e500f7c4d4d")
        self.assertEqual(runtime["scientific_configuration_sha256"], sha(canonical(config)))
        receipt = windows_receipt(config, runtime, "a" * 40, "OWNER_AUTHORIZATION_REQUIRED")
        self.assertEqual(receipt["status"], "OWNER_AUTHORIZATION_REQUIRED")
        self.assertEqual(receipt["mode"], "STANDARD_RESEARCH_MODE")
        self.assertEqual(receipt["calendar_sha256"], config["calendar_sha256"].lower())
        self.assertEqual(receipt["pricing_config_sha256"], config["pricing_config_sha256"])
        self.assertEqual(receipt["source_manifest_sha256"], config["source_manifest_sha256"])
        self.assertNotIn("worker_isolation", receipt)
        dates, entries = _manifest(config, runtime)
        self.assertEqual(len(dates), 148)
        self.assertEqual(len(entries), 148)

    def test_windows_projection_matches_shared_projection(self):
        config = effective_config()
        entry = {"date": "2000-01-03", "close_minute": 960}
        session = Session(entry["date"], entry["close_minute"])
        bars, vix = synthetic_rows()
        shared = _projection((bars, vix), entry, "PRIMARY", PRIMARY)
        windows = _windows_projection((bars, vix), entry, "PRIMARY", PRIMARY,
                                      config["pricing_config_sha256"])
        self.assertEqual(len(shared), 48)
        self.assertEqual(len(windows), 48)
        expected_identity = "sha256:" + config["pricing_config_sha256"].lower()
        self.assertTrue(all(row["pricingConfigIdentity"] == expected_identity for row in windows))
        for row in shared:
            row["pricingConfigIdentity"] = expected_identity
        self.assertEqual(windows, shared)

    @unittest.skipUnless(os.name == "nt", "native NTFS checks require Windows")
    def test_ntfs_preflight_and_write_once_publication_on_synthetic_root(self):
        root = Path(r"C:\Workspaces\sharedData\IRACS")
        self.assertTrue(root.is_dir(), "owner-approved synthetic artifact root must exist")
        preflight = ntfs_preflight(root)
        self.assertEqual(preflight["filesystem"].upper(), "NTFS")
        self.assertEqual(preflight["runtimeMode"], "STANDARD_RESEARCH_MODE_NO_OS_ENFORCED_FILESYSTEM_ISOLATION")

        with tempfile.TemporaryDirectory(prefix="iracs-windows-synthetic-", dir=root) as temp:
            artifact_root = Path(temp) / "artifacts"
            row = {"schema": "IRACS-WINDOWS-SYNTHETIC-0.1", "id": "fixture-1", "value": "invented"}
            first = publish_ntfs(artifact_root, [row], schema=row["schema"], key_fields=("id",),
                                 lineage={"fixture": "synthetic-only"})
            self.assertEqual(first, publish_ntfs(artifact_root, [row], schema=row["schema"],
                                                  key_fields=("id",),
                                                  lineage={"fixture": "synthetic-only"}))
            _, rows = read_verified(artifact_root, first, row["schema"], key_fields=("id",))
            self.assertEqual(rows, [row])
            inventory = ntfs_inventory(artifact_root)
            self.assertEqual(verify_ntfs_inventory(artifact_root, inventory), inventory)
            manifest = strict_json((artifact_root / first / "manifest.json").read_bytes())
            self.assertEqual(manifest["rowsSha256"], sha(canonical(row)))
            (artifact_root / first / "records.jsonl").write_bytes(canonical(dict(row, value="corrupt")))
            with self.assertRaises(ValueError):
                verify_ntfs_inventory(artifact_root, inventory)


if __name__ == "__main__":
    unittest.main()
