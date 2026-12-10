"""Synthetic-only regression checks for C-S2 seal and legacy inventory handling."""
import os
from pathlib import Path
import sys
import tempfile
import unittest

IRACS = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(IRACS / "tools"))
sys.path.insert(0, str(IRACS / "src/python"))

from iracs.artifacts import canonical, publish, sha, strict_json
from iracs.windows_runtime import (ntfs_publication_inventory, publish_ntfs,
                                   read_ntfs_verified, _payload, _publish_ntfs_attempt)
from package_c_s2_seal_windows import (INVENTORY_SCHEMA, SEAL_SCHEMA,
                                       OLD_INVENTORY_ID, _verify_published_seal,
                                       build_corrected_inventory_record,
                                       build_final_seal, verify_final_seal)


@unittest.skipUnless(os.name == "nt", "legacy publication inventory requires native Windows NTFS")
class C2SealSyntheticTest(unittest.TestCase):
    def _temporary_root(self):
        temp = tempfile.TemporaryDirectory(prefix="iracs-cs2-seal-synthetic-")
        self.addCleanup(temp.cleanup)
        return Path(temp.name)

    def test_inventory_discovers_legacy_only_geometry_and_preflight_roots(self):
        root = self._temporary_root()
        legacy_row = {"schema": "IRACS-SYNTHETIC-LEGACY-0.1", "id": "legacy-geometry"}
        identity = publish(root / "geometry" / "PRIMARY" / "2000-01-03", [legacy_row],
                           schema=legacy_row["schema"], key_fields=("id",),
                           lineage={"fixture": "invented"})
        preflight_row = {"schema": "IRACS-SYNTHETIC-PREFLIGHT-0.1", "id": "synthetic-run"}
        preflight_id = publish(root / "preflight", [preflight_row], schema=preflight_row["schema"],
                               key_fields=("id",), lineage={"fixture": "invented"})
        inventory = ntfs_publication_inventory(root)
        committed = {(item["root"], item["identity"], item["protocol"])
                     for item in inventory["committedArtifacts"]}
        self.assertIn(("geometry/PRIMARY/2000-01-03", identity, "IRACS-MANIFEST-0.1-LEGACY"), committed)
        self.assertIn(("preflight", preflight_id, "IRACS-MANIFEST-0.1-LEGACY"), committed)

    def test_inventory_discovers_mixed_legacy_and_marker_publication_once(self):
        root = self._temporary_root() / "store"
        row = {"schema": "IRACS-SYNTHETIC-MIXED-0.1", "id": "same-payload"}
        lineage = {"fixture": "invented"}
        identity = publish(root, [row], schema=row["schema"], key_fields=("id",), lineage=lineage)
        computed, manifest, rows = _payload([row], row["schema"], ("id",), lineage)
        self.assertEqual(computed, identity)
        _publish_ntfs_attempt(root, identity, manifest, rows)
        _manifest, observed = read_ntfs_verified(root, identity, row["schema"], key_fields=("id",))
        self.assertEqual(observed, [row])
        inventory = ntfs_publication_inventory(root.parent)
        matches = [item for item in inventory["committedArtifacts"]
                   if item["root"] == "store" and item["identity"] == identity]
        self.assertEqual(len(matches), 1)
        self.assertEqual(matches[0]["protocol"], "IRACS-MANIFEST-0.1-LEGACY+IRACS-WINDOWS-COMMIT-MARKER-0.1")

    def test_corrected_inventory_has_explicit_supersession_lineage(self):
        snapshot = {"directories": ["geometry"], "files": {"geometry/a": {"bytes": 1, "sha256": "a" * 64}}}
        state = {"filesystem": snapshot, "committedArtifacts": [], "uncommittedAttempts": [],
                 "protocol": "IRACS-WINDOWS-COMMIT-MARKER-0.1"}
        row = build_corrected_inventory_record("synthetic-run", snapshot, state,
            old_identity="b" * 64, old_snapshot_sha256="c" * 64,
            original_receipt_sha256="d" * 64, recovery_receipt_sha256="e" * 64,
            finalizer_commit="f" * 40)
        self.assertEqual(row["schema"], INVENTORY_SCHEMA)
        self.assertEqual(row["supersedesInventoryArtifactIdentity"], "b" * 64)
        self.assertEqual(row["supersedesInventorySnapshotSha256"], "c" * 64)
        self.assertEqual(row["inventory_sha256"], sha(canonical(snapshot)))

    def test_final_seal_generation_publication_and_verification(self):
        dates = [f"2000-{month:02d}-{day:02d}" for month in range(1, 7)
                 for day in range(1, 29)][:148]
        def geometry(contract):
            return [{"day": day, "minute": minute, "side": side, "contract": contract}
                    for day in dates for minute in range(600, 720, 5) for side in ("PCS", "CCS")]
        primary, delay5 = geometry("PRIMARY"), geometry("DELAY5")
        snapshot = {"directories": ["geometry", "seal"], "files": {"geometry/x": {
            "bytes": 1, "sha256": "1" * 64}}}
        state = {"filesystem": snapshot, "committedArtifacts": [], "uncommittedAttempts": [],
                 "protocol": "IRACS-WINDOWS-COMMIT-MARKER-0.1"}
        row = build_final_seal("PKC-C-S2-001", finalizer_commit="a" * 40,
            config_sha256="b" * 64, runtime_sha256="c" * 64, source_manifest_sha256="d" * 64,
            original_receipt_sha256="e" * 64, recovery_receipt_sha256="f" * 64,
            inventory_identity="1" * 64, snapshot=snapshot, state=state,
            dates=dates, primary_rows=primary, delay5_rows=delay5)
        self.assertEqual(row["schema"], SEAL_SCHEMA)
        self.assertEqual(row["geometry_records"], 14208)
        self.assertTrue(verify_final_seal(row, seal_identity="2" * 64, finalizer_commit="a" * 40))
        root = self._temporary_root() / "seal"
        identity = publish_ntfs(root, [row], schema=SEAL_SCHEMA, key_fields=("run_id",),
                                lineage={"fixture": "invented"})
        _manifest, reread = read_ntfs_verified(root, identity, SEAL_SCHEMA, key_fields=("run_id",))
        self.assertEqual(reread, [row])
        self.assertTrue(verify_final_seal(reread[0], seal_identity=identity, finalizer_commit="a" * 40))
        damaged = dict(row, geometry_records=14207)
        with self.assertRaisesRegex(ValueError, "final seal fields"):
            verify_final_seal(damaged, seal_identity=identity, finalizer_commit="a" * 40)

    def test_corrupt_legacy_payload_fails_inventory_closed(self):
        root = self._temporary_root()
        row = {"schema": "IRACS-SYNTHETIC-CORRUPT-0.1", "id": "corrupt"}
        identity = publish(root / "legacy", [row], schema=row["schema"], key_fields=("id",),
                           lineage={"fixture": "invented"})
        (root / "legacy" / identity / "records.jsonl").write_bytes(b"corrupt\n")
        with self.assertRaisesRegex(ValueError, "bad rows hash"):
            ntfs_publication_inventory(root)

    def test_actual_post_publication_verifier_and_fail_closed_mutations(self):
        dates = [f"2000-{month:02d}-{day:02d}" for month in range(1, 7)
                 for day in range(1, 29)][:148]
        primary = [{"day": day, "minute": minute, "side": side}
                   for day in dates for minute in range(600, 720, 5) for side in ("PCS", "CCS")]
        delay5 = [dict(row) for row in primary]
        run_root = self._temporary_root() / "run"
        (run_root / "seal").mkdir(parents=True)
        inventory_row = {"schema": INVENTORY_SCHEMA, "run_id": "PKC-C-S2-001",
                         "supersedesInventoryArtifactIdentity": OLD_INVENTORY_ID,
                         "finalizerImplementationCommit": "a" * 40,
                         "originalAuthorizationSha256": "b" * 64,
                         "recoveryAuthorizationSha256": "c" * 64}
        inventory_identity = publish_ntfs(run_root / "inventory", [inventory_row],
            schema=INVENTORY_SCHEMA, key_fields=("run_id",), lineage={"fixture": "invented"})
        before = ntfs_publication_inventory(run_root)
        seal = build_final_seal("PKC-C-S2-001", finalizer_commit="a" * 40,
            config_sha256="d" * 64, runtime_sha256="e" * 64, source_manifest_sha256="f" * 64,
            original_receipt_sha256="b" * 64, recovery_receipt_sha256="c" * 64,
            inventory_identity=inventory_identity, snapshot=before["filesystem"], state=before,
            dates=dates, primary_rows=primary, delay5_rows=delay5)
        seal_identity = publish_ntfs(run_root / "seal", [seal], schema=SEAL_SCHEMA,
            key_fields=("run_id",), lineage={"fixture": "invented"})

        self.assertEqual(_verify_published_seal(run_root, seal_identity, "a" * 40), seal)

        unrelated = run_root / "unexpected.txt"
        unrelated.write_text("invented extra file", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "post-publication tree differs"):
            _verify_published_seal(run_root, seal_identity, "a" * 40)
        unrelated.unlink()

        marker = next((run_root / "seal" / ".iracs-commits" / seal_identity).glob("commit-*.json"))
        marker_obj = strict_json(marker.read_bytes())
        payload = run_root / "seal" / marker_obj["attemptPath"] / "records.jsonl"
        payload.write_bytes(b"corrupted synthetic seal payload\n")
        with self.assertRaisesRegex(ValueError, "payload hash mismatch"):
            _verify_published_seal(run_root, seal_identity, "a" * 40)


if __name__ == "__main__":
    unittest.main()
