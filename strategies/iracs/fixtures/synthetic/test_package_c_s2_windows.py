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
                                   publish_geometry_ntfs, publish_ntfs, read_ntfs_verified,
                                   verify_ntfs_inventory)
from package_c_s2 import _projection, effective_config
from package_c_s2_windows import (_manifest, _windows_projection, runtime_manifest,
                                  windows_receipt, windows_recovery_receipt_template)
from iracs.package_c_s2_recovery import (recovery_receipt_template,
                                         open_or_create_recovery_checkpoint,
                                         preserve_failed_stage,
                                         recover_primary,
                                         verify_recovery_authorization,
                                         vix_availability_from_projection,
                                         _load_published_date)
from iracs.package_c_census import summarize_geometry
from test_foundation import synthetic_rows


def _date_identity_for_test(root):
    marker_root = Path(root) / ".iracs-commits"
    return next(path.name for path in marker_root.iterdir() if path.is_dir())


class WindowsStandardModeTest(unittest.TestCase):
    @unittest.skipUnless(os.name == "nt", "native NTFS recovery publication checks require Windows")
    def test_synthetic_recovery_reuses_existing_dates_and_publishes_only_missing_primary(self):
        root = Path(r"C:\Workspaces\sharedData\IRACS")
        self.assertTrue(root.is_dir(), "owner-approved synthetic artifact root must exist")
        # Invented calendar identities and geometry rows; no repository market data is used.
        dates = [f"2000-{month:02d}-{day:02d}" for month in range(1, 7)
                 for day in range(1, 29)][:148]
        config = effective_config()
        pricer = "sha256:" + "a" * 64
        config_identity = "sha256:" + config["pricing_config_sha256"].lower()
        lineage = {"run_id": "PKC-C-S2-SYNTHETIC", "commit": "b" * 40,
                   "scientific_configuration": "c" * 64, "runtime_manifest": "d" * 64,
                   "owner_authorization": "e" * 64,
                   "mode": "SYNTHETIC", "contract": "IRACS-DATA-0.2", "pricer": pricer}
        with tempfile.TemporaryDirectory(prefix="iracs-cs2-recovery-synthetic-", dir=root) as temp:
            run_root = Path(temp) / "run"
            all_rows = []
            fields = {"schema", "day", "minute", "side", "sessionEligibility", "state", "reason",
                      "spot", "shortStrike", "longStrike", "shortPremium", "longPremium", "rawNetCredit",
                      "normalizedCredit", "boundaryNormalization", "ISD", "targetDeviation",
                      "observationContract", "pricingConfigIdentity", "pricerIdentity"}
            for day in dates:
                for minute in range(600, 720, 5):
                    for side in ("PCS", "CCS"):
                        row = {name: None for name in fields}
                        row.update({"schema": "IRACS-CANDIDATE-GEOMETRY-0.1", "day": day,
                                    "minute": minute, "side": side,
                                    "sessionEligibility": "ELIGIBLE", "state": "SYNTHETIC",
                                    "reason": None, "observationContract": "IRACS-DATA-0.2",
                                    "pricingConfigIdentity": config_identity, "pricerIdentity": pricer})
                        all_rows.append(row)
            for day, rows in zip(dates[:35], [all_rows[i * 48:(i + 1) * 48] for i in range(148)]):
                publish_geometry_ntfs(run_root / "geometry" / "PRIMARY" / day, rows, lineage=lineage)
            # Reproduce the failed run: a date directory exists, but contains only
            # the legacy publisher's uncommitted .quarantine-* stage.
            staged_day = dates[35]
            stage = run_root / "geometry" / "PRIMARY" / staged_day / ".quarantine-synthetic"
            stage.mkdir(parents=True)
            staged_rows = b'{"synthetic":"uncommitted"}\n'
            staged_manifest = canonical({"rowsSha256": sha(staged_rows)})
            (stage / "records.jsonl").write_bytes(staged_rows)
            (stage / "manifest.json").write_bytes(staged_manifest)
            self.assertIsNone(_load_published_date(stage.parent, staged_day))
            before_ids = {}
            for day in dates[:35]:
                day_root = run_root / "geometry" / "PRIMARY" / day
                before_ids[day] = _date_identity_for_test(day_root)
            result = recover_primary(run_root, all_rows, dates=dates, lineage=lineage)
            self.assertEqual(result["published_before"], 35)
            self.assertEqual(result["published_after"], 148)
            self.assertEqual(result["rows"], 7104)
            self.assertEqual(result["recovered_rows"], 113 * 48)
            self.assertTrue(stage.is_dir(), "uncommitted legacy evidence must be retained")
            self.assertEqual(len(_load_published_date(stage.parent, staged_day)), 48)
            for day, identity in before_ids.items():
                self.assertEqual(_date_identity_for_test(run_root / "geometry" / "PRIMARY" / day), identity)

    @unittest.skipUnless(os.name == "nt", "native NTFS legacy staging checks require Windows")
    def test_exact_legacy_failed_date_stage_is_found_and_corrupt_commit_fails_closed(self):
        root = Path(r"C:\Workspaces\sharedData\IRACS")
        with tempfile.TemporaryDirectory(prefix="iracs-cs2-legacy-stage-synthetic-", dir=root) as temp:
            run_root = Path(temp) / "run"
            day_root = run_root / "geometry" / "PRIMARY" / "2026-05-29"
            stage = day_root / ".quarantine-13f10394"
            stage.mkdir(parents=True)
            rows = b'{"fixture":"failed-date-stage"}\n'
            manifest = canonical({"rowsSha256": sha(rows), "fixture": "synthetic"})
            (stage / "records.jsonl").write_bytes(rows)
            (stage / "manifest.json").write_bytes(manifest)
            found = preserve_failed_stage(run_root, expected_manifest=sha(manifest),
                                          expected_rows=sha(rows))
            self.assertEqual(found["manifest"], stage / "manifest.json")
            self.assertIsNone(_load_published_date(day_root, "2026-05-29"))

            committed_root = run_root / "geometry" / "PRIMARY" / "2000-01-03"
            geometry = {"schema": "IRACS-CANDIDATE-GEOMETRY-0.1", "day": "2000-01-03",
                        "minute": 600, "side": "PCS", "sessionEligibility": "ELIGIBLE",
                        "state": "SYNTHETIC", "reason": None, "spot": None,
                        "shortStrike": None, "longStrike": None, "shortPremium": None,
                        "longPremium": None, "rawNetCredit": None, "normalizedCredit": None,
                        "boundaryNormalization": None, "ISD": None, "targetDeviation": None,
                        "observationContract": "IRACS-DATA-0.2",
                        "pricingConfigIdentity": "sha256:" + "a" * 64,
                        "pricerIdentity": "sha256:" + "b" * 64}
            identity = publish_geometry_ntfs(committed_root, [geometry], lineage={"synthetic": True})
            records = next((committed_root / ".iracs-attempts" / identity).rglob("records.jsonl"))
            records.write_bytes(b"corrupted\n")
            with self.assertRaisesRegex(ValueError, "hash mismatch"):
                _load_published_date(committed_root, "2000-01-03")

    def test_primary_vix_availability_is_rebuilt_from_authenticated_projection(self):
        rows = [{"day": "2000-01-03", "minute": 600, "side": "PCS", "vix": "17.2"},
                {"day": "2000-01-03", "minute": 600, "side": "CCS", "vix": None}]
        states = vix_availability_from_projection(rows)
        self.assertEqual(states, {
            ("2000-01-03", 600, "PCS"): "AVAILABLE",
            ("2000-01-03", 600, "CCS"): "MISSING_OR_UNSUPPORTED"})
        geometry = [{"day": row["day"], "minute": row["minute"], "side": row["side"],
                     "state": "INELIGIBLE", "reason": "SYNTHETIC"} for row in rows]
        summary = summarize_geometry(geometry, run_id="synthetic", contract="PRIMARY",
                                     config_identity="synthetic", pricer_identity="synthetic",
                                     vix_state_by_key=states)
        self.assertEqual({row["vixAvailability"] for row in summary["stateReasonCounts"]},
                         {"AVAILABLE", "MISSING_OR_UNSUPPORTED"})

    def test_recovery_receipt_is_bounded_and_non_authorizing(self):
        config = effective_config()
        runtime = runtime_manifest(config)
        receipt = recovery_receipt_template(config, runtime, "f" * 40)
        self.assertEqual(receipt["status"], "OWNER_AUTHORIZATION_REQUIRED")
        self.assertEqual(receipt["published_primary_dates"], 35)
        self.assertEqual(receipt["primary_java_output_sha256"],
                         "d5109f7103361599ccda2dd1fc5ab0112f2bf97633931a3761eaab2ac5a51222")
        self.assertEqual(receipt["authorized_dates"], 148)
        self.assertEqual(receipt["failed_may29_artifact_identity"], receipt["failed_may29_manifest_sha256"])
        self.assertEqual(receipt["delay5_authorization"], "OWNER_AUTHORIZATION_REQUIRED")
        self.assertEqual(receipt["primary_pricing"], "PROHIBITED_REUSE_OUTPUT_ONLY")
        authorized = dict(receipt, status="OWNER_AUTHORIZED", delay5_authorization="OWNER_AUTHORIZED")
        authorized_bytes = canonical(authorized)
        self.assertEqual(verify_recovery_authorization(authorized_bytes, sha(authorized_bytes), receipt),
                         authorized)
        with self.assertRaisesRegex(PermissionError, "noncanonical|canonical"):
            verify_recovery_authorization(authorized_bytes.rstrip(b"\n"),
                                          sha(authorized_bytes.rstrip(b"\n")), receipt)
        tampered = dict(authorized, primary_pricing="REPRICE_PRIMARY")
        tampered_bytes = canonical(tampered)
        with self.assertRaisesRegex(PermissionError, "differs"):
            verify_recovery_authorization(tampered_bytes, sha(tampered_bytes), receipt)

    @unittest.skipUnless(os.name == "nt", "native NTFS recovery checkpoint checks require Windows")
    def test_recovery_checkpoint_restarts_only_with_append_only_marker_outputs(self):
        root = Path(r"C:\Workspaces\sharedData\IRACS")
        with tempfile.TemporaryDirectory(prefix="iracs-cs2-checkpoint-synthetic-", dir=root) as temp:
            run_root = Path(temp) / "run"
            baseline = publish_ntfs(run_root / "preexisting", [
                {"schema": "IRACS-SYNTHETIC-BASELINE-0.1", "id": "baseline"}],
                schema="IRACS-SYNTHETIC-BASELINE-0.1", key_fields=("id",),
                lineage={"synthetic": True})
            from iracs.windows_runtime import ntfs_inventory
            from iracs.artifacts import sha
            baseline_hash = sha(canonical(ntfs_inventory(run_root)))
            first = open_or_create_recovery_checkpoint(run_root,
                receipt_sha256="a" * 64, implementation_commit="b" * 40,
                inventory_digest=baseline_hash)
            row = {"schema": "IRACS-WINDOWS-SYNTHETIC-0.1", "id": "later-primary"}
            publish_ntfs(run_root / "geometry" / "PRIMARY" / "2000-01-03", [row],
                         schema=row["schema"], key_fields=("id",), lineage={"synthetic": True})
            resumed = open_or_create_recovery_checkpoint(run_root,
                receipt_sha256="a" * 64, implementation_commit="b" * 40,
                inventory_digest=baseline_hash)
            self.assertEqual(first, resumed)
            separately_authorized = open_or_create_recovery_checkpoint(run_root,
                receipt_sha256="c" * 64, implementation_commit="b" * 40,
                inventory_digest=baseline_hash, allow_delay5=True)
            self.assertEqual(first, separately_authorized)
            with self.assertRaisesRegex(ValueError, "pre-recovery artifact changed"):
                next((run_root / "preexisting" / ".iracs-attempts").rglob("records.jsonl")).write_bytes(b"corrupt\n")
                open_or_create_recovery_checkpoint(run_root,
                    receipt_sha256="a" * 64, implementation_commit="b" * 40,
                    inventory_digest=baseline_hash)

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
