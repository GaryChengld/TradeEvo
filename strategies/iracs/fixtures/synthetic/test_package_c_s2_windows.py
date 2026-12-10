"""Synthetic-only checks for native Windows Standard Research Mode."""
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sys
import tempfile
import unittest
import uuid

IRACS = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(IRACS / "tools"))
sys.path.insert(0, str(IRACS / "src/python"))
sys.path.insert(0, str(IRACS / "fixtures/synthetic"))

from iracs.artifacts import canonical, publish, sha, strict_json, read_verified
from iracs.calendar import Session
from iracs.data import PRIMARY
from iracs.windows_runtime import (ConflictingCommitMarkersError, UncommittedPublicationError,
                                   begin_ntfs_attempt_for_test,
                                   ntfs_inventory, ntfs_preflight, ntfs_publication_inventory,
                                   publish_ntfs, read_ntfs_verified, verify_ntfs_inventory)
from package_c_s2 import _projection, effective_config
from package_c_s2_windows import (_manifest, _windows_projection, runtime_manifest,
                                  windows_receipt, windows_recovery_receipt_template)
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
        recovery = windows_recovery_receipt_template(config, runtime, "b" * 40)
        self.assertEqual(recovery["status"], "OWNER_AUTHORIZATION_REQUIRED")
        self.assertEqual(recovery["scope"], "REUSE_VERIFIED_PRIMARY_OUTPUT_WITHOUT_REPRICING; RESUME_DELAY5_ONLY")
        self.assertEqual(recovery["outcome_access"], "NONE")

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
            _, rows = read_ntfs_verified(artifact_root, first, row["schema"], key_fields=("id",))
            self.assertEqual(rows, [row])
            inventory = ntfs_inventory(artifact_root)
            self.assertEqual(verify_ntfs_inventory(artifact_root, inventory), inventory)
            marker_inventory = ntfs_publication_inventory(artifact_root)
            self.assertEqual(len(marker_inventory["committedArtifacts"]), 1)
            self.assertEqual(marker_inventory["uncommittedAttempts"], [])
            nested = artifact_root / "geometry" / "PRIMARY" / "invented-date"
            nested_identity = publish_ntfs(nested, [dict(row, id="nested")], schema=row["schema"],
                                           key_fields=("id",), lineage={"fixture": "nested-synthetic"})
            recursive = ntfs_publication_inventory(artifact_root)
            self.assertEqual(len(recursive["committedArtifacts"]), 2)
            self.assertTrue(any(item["root"] == "geometry/PRIMARY/invented-date"
                                and item["identity"] == nested_identity
                                for item in recursive["committedArtifacts"]))

    @unittest.skipUnless(os.name == "nt", "native NTFS checks require Windows")
    def test_marker_protocol_interruption_corruption_legacy_and_idempotency(self):
        root = Path(r"C:\Workspaces\sharedData\IRACS")
        with tempfile.TemporaryDirectory(prefix="iracs-marker-recovery-synthetic-", dir=root) as temp:
            artifact_root = Path(temp) / "store"
            row = {"schema": "IRACS-WINDOWS-SYNTHETIC-0.1", "id": "fault-fixture", "value": "invented"}
            identity = begin_ntfs_attempt_for_test(artifact_root, [row], schema=row["schema"],
                                                   key_fields=("id",), lineage={"fixture": "synthetic"},
                                                   stop_before_marker=True)
            with self.assertRaises(UncommittedPublicationError):
                read_ntfs_verified(artifact_root, identity, row["schema"], key_fields=("id",))
            state = ntfs_publication_inventory(artifact_root)
            self.assertEqual(len(state["uncommittedAttempts"]), 1)
            self.assertEqual(state["committedArtifacts"], [])

            committed = publish_ntfs(artifact_root, [row], schema=row["schema"], key_fields=("id",),
                                     lineage={"fixture": "synthetic"})
            before = ntfs_publication_inventory(artifact_root)
            self.assertEqual(committed, identity)
            self.assertEqual(publish_ntfs(artifact_root, [row], schema=row["schema"], key_fields=("id",),
                                          lineage={"fixture": "synthetic"}), identity)
            after = ntfs_publication_inventory(artifact_root)
            self.assertEqual(len(before["committedArtifacts"]), len(after["committedArtifacts"]))
            self.assertEqual(len(before["uncommittedAttempts"]), len(after["uncommittedAttempts"]))

            marker_files = list((artifact_root / ".iracs-commits" / identity).glob("commit-*.json"))
            marker = strict_json(marker_files[0].read_bytes())
            payload = artifact_root / marker["attemptPath"] / "records.jsonl"
            payload.write_bytes(canonical(dict(row, value="tampered")))
            with self.assertRaisesRegex(ValueError, "payload hash"):
                read_ntfs_verified(artifact_root, identity, row["schema"], key_fields=("id",))

            marker_case_root = artifact_root / "marker-case"
            marker_row = {"schema": row["schema"], "id": "marker-corruption", "value": "invented"}
            marker_identity = publish_ntfs(marker_case_root, [marker_row], schema=row["schema"], key_fields=("id",),
                                           lineage={"fixture": "marker-corruption"})
            damaged_marker = next((marker_case_root / ".iracs-commits" / marker_identity).glob("commit-*.json"))
            damaged_marker.write_bytes(b'{"schema":"damaged"}\n')
            with self.assertRaises(UncommittedPublicationError):
                read_ntfs_verified(marker_case_root, marker_identity, row["schema"], key_fields=("id",))
            damaged_state = ntfs_publication_inventory(marker_case_root)
            self.assertTrue(any(item["reason"] == "INCOMPLETE_OR_CORRUPT_MARKER"
                                and item["path"].endswith(damaged_marker.name)
                                for item in damaged_state["uncommittedAttempts"]))

            canonical_case_root = artifact_root / "canonical-case"
            canonical_row = {"schema": row["schema"], "id": "canonical-marker", "value": "invented"}
            canonical_identity = publish_ntfs(canonical_case_root, [canonical_row], schema=row["schema"],
                                              key_fields=("id",), lineage={"fixture": "canonical-marker"})
            canonical_marker_path = next((canonical_case_root / ".iracs-commits" / canonical_identity).glob(
                "commit-*.json"))
            canonical_marker = strict_json(canonical_marker_path.read_bytes())
            other_attempt = uuid.uuid4().hex
            noncanonical = dict(canonical_marker, attemptId=other_attempt,
                                attemptPath=f".iracs-attempts/{canonical_identity}/{other_attempt}")
            noncanonical_bytes = canonical(noncanonical).rstrip(b"\n")
            noncanonical_path = canonical_marker_path.parent / f"commit-{other_attempt}-{sha(noncanonical_bytes)}.json"
            noncanonical_path.write_bytes(noncanonical_bytes)
            with self.assertRaisesRegex(ValueError, "not canonical"):
                read_ntfs_verified(canonical_case_root, canonical_identity, row["schema"], key_fields=("id",))

    @unittest.skipUnless(os.name == "nt", "native NTFS checks require Windows")
    def test_marker_protocol_concurrent_publication_and_conflicting_marker(self):
        root = Path(r"C:\Workspaces\sharedData\IRACS")
        with tempfile.TemporaryDirectory(prefix="iracs-marker-concurrency-synthetic-", dir=root) as temp:
            artifact_root = Path(temp) / "store"
            row = {"schema": "IRACS-WINDOWS-SYNTHETIC-0.1", "id": "concurrent", "value": "invented"}
            def publish_once(_):
                return publish_ntfs(artifact_root, [row], schema=row["schema"], key_fields=("id",),
                                    lineage={"fixture": "concurrent-synthetic"})
            with ThreadPoolExecutor(max_workers=6) as pool:
                identities = list(pool.map(publish_once, range(12)))
            self.assertEqual(len(set(identities)), 1)
            identity = identities[0]
            _, rows = read_ntfs_verified(artifact_root, identity, row["schema"], key_fields=("id",))
            self.assertEqual(rows, [row])

            marker_path = next((artifact_root / ".iracs-commits" / identity).glob("commit-*.json"))
            marker = strict_json(marker_path.read_bytes())
            new_attempt = uuid.uuid4().hex
            conflict = dict(marker, attemptId=new_attempt,
                            attemptPath=f".iracs-attempts/{identity}/{new_attempt}", rowsSha256="0" * 64)
            conflict_bytes = canonical(conflict)
            conflict_path = marker_path.parent / f"commit-{new_attempt}-{sha(conflict_bytes)}.json"
            conflict_path.write_bytes(conflict_bytes)
            with self.assertRaises(ConflictingCommitMarkersError):
                read_ntfs_verified(artifact_root, identity, row["schema"], key_fields=("id",))

    @unittest.skipUnless(os.name == "nt", "native NTFS checks require Windows")
    def test_legacy_artifact_compatibility(self):
        root = Path(r"C:\Workspaces\sharedData\IRACS")
        with tempfile.TemporaryDirectory(prefix="iracs-marker-legacy-synthetic-", dir=root) as temp:
            artifact_root = Path(temp) / "store"
            row = {"schema": "IRACS-WINDOWS-SYNTHETIC-0.1", "id": "legacy", "value": "invented"}
            identity = publish(artifact_root, [row], schema=row["schema"], key_fields=("id",),
                               lineage={"fixture": "legacy-synthetic"})
            _, rows = read_ntfs_verified(artifact_root, identity, row["schema"], key_fields=("id",))
            self.assertEqual(rows, [row])


if __name__ == "__main__":
    unittest.main()
