"""Seal-only finalizer for completed PKC-C-S2-001 geometry artifacts.

This tool has no source loader, pricing CLI, recovery runner, or outcome path.
It only authenticates existing receipts and committed artifacts, reconciles
the two published geometry grids, writes a superseding inventory, and seals it.
"""
from __future__ import annotations

import argparse
import hashlib
import os
from pathlib import Path
import re
import subprocess
import sys

from iracs.artifacts import canonical, sha, strict_json
from iracs.calendar import CLOCKS, authorized_calendar
from iracs.package_c import GEOMETRY_SCHEMA
from iracs.package_c_census import (CONTRACTS, SIDES, compare_contracts,
                                    validate_geometry_rows)
from iracs.windows_runtime import (assert_no_reparse_components, ntfs_preflight,
                                   ntfs_inventory, ntfs_publication_inventory,
                                   publish_ntfs, read_ntfs_verified)

ROOT = Path(__file__).resolve().parents[3]
IRACS = ROOT / "strategies/iracs"
RUN_ID = "PKC-C-S2-001"
ORIGINAL_EXECUTION_COMMIT = "0ad2ced5e0db099e2ff44574145f7f05b91fb1c2"
RECOVERY_IMPLEMENTATION_COMMIT = "232876a2492edb401d70dac54552269bbc49e1b9"
FINALIZER_IMPLEMENTATION_COMMIT = "c861442a7f66e4aa8d284604fe8671d8daa2efd2"
RECOVERY_RECEIPT_SHA256 = "79dd15428fb8686ed1164ee423f3daede2c77f87757ca5f070b3c7edc7f0a0ec"
ORIGINAL_RECEIPT_SHA256 = "2e491d6b8d338cadb32417fc142f645f854e36f4361e08a4ef05e383949ebcc0"
SCIENTIFIC_CONFIG_SHA256 = "4813ae4ee4c5ee2bc738fa68ea900b965d35fb1c6a524113e03f2e500f7c4d4d"
SOURCE_MANIFEST_SHA256 = "519b556a5a65d2d13bbbb901865d4a84902c479cd9e4e6355d65efb234535fe8"
RUNTIME_PATH = IRACS / "config/package-c-s2-windows-runtime.json"
CONFIG_PATH = IRACS / "config/package-c-s2.json"
CALENDAR_PATH = IRACS / "config/authorized-calendar.json"
ACTIVE_ROOT = Path(r"C:\Workspaces\sharedData\IRACS")
ORIGINAL_AUTH_PATH = ACTIVE_ROOT / "authorization/PKC-C-S2-001-windows.json"
RECOVERY_AUTH_PATH = ACTIVE_ROOT / "authorization/PKC-C-S2-001-recovery.json"
OLD_INVENTORY_ID = "0651085d3bf1d6c2e11b5d2360eced90fbeec0a9b5a4762894a23ef34e428086"
BASELINE_INVENTORY_SHA256 = "210d3a645bb577c863ea4c73c882c400087aa7c2511ce0f3936a4dba241c423a"
PREFLIGHT_ID = "629d5440d869633d73828aa1a33711d0d439c8c3aff5fff593f0fadd45e492c9"
CHECKPOINT_SCHEMA = "IRACS-PKC-C-S2-RECOVERY-CHECKPOINT-0.1"
SUMMARY_SCHEMA = "IRACS-PKC-C-S2-SUMMARY-0.1"
COMPARISON_SCHEMA = "IRACS-PKC-C-S2-DELAY-COMPARISON-0.1"
INVENTORY_SCHEMA = "IRACS-PKC-C-S2-INVENTORY-0.1"
SEAL_SCHEMA = "IRACS-PKC-C-S2-SEAL-0.1"
HEX64 = re.compile(r"^[0-9a-f]{64}$")


def _checkout():
    def git(*args):
        return subprocess.check_output(["git", "-C", str(ROOT), *args], text=True).strip()
    if git("symbolic-ref", "--short", "HEAD") != "strategy/iracs" or git("status", "--porcelain"):
        raise PermissionError("seal-only finalization requires a clean strategy/iracs checkout")
    return git("rev-parse", "HEAD")


def _load_repository_contract():
    config = strict_json(CONFIG_PATH.read_bytes())
    runtime = strict_json(RUNTIME_PATH.read_bytes())
    if (config.get("run_id") != RUN_ID or config.get("dates") != 148 or
            config.get("contracts") != ["PRIMARY", "DELAY5"] or
            sha(canonical(config)) != SCIENTIFIC_CONFIG_SHA256):
        raise ValueError("frozen C-S2 scientific configuration identity mismatch")
    if (runtime.get("run_id") != RUN_ID or runtime.get("artifact_root") != str(ACTIVE_ROOT) or
            runtime.get("execution_mode") != "STANDARD_RESEARCH_MODE" or
            runtime.get("isolation_assurance") != "NO_OS_ENFORCED_FILESYSTEM_ISOLATION" or
            runtime.get("scientific_configuration_sha256") != SCIENTIFIC_CONFIG_SHA256):
        raise ValueError("approved native Windows runtime contract mismatch")
    calendar_bytes = CALENDAR_PATH.read_bytes().replace(b"\r\n", b"\n")
    if sha(calendar_bytes) != config["calendar_sha256"].lower():
        raise ValueError("authorized calendar artifact identity mismatch")
    dates = authorized_calendar(CALENDAR_PATH)
    if len(dates) != 148:
        raise ValueError("authorized date population mismatch")
    return config, runtime, dates


def _verify_receipts(config, runtime, original_path, recovery_path):
    for path in (original_path, recovery_path):
        assert_no_reparse_components(path)
    original_raw = original_path.read_bytes()
    if sha(original_raw) != ORIGINAL_RECEIPT_SHA256:
        raise ValueError("original C-S2 receipt digest mismatch")
    original = strict_json(original_raw)
    if (canonical(original) != original_raw or original.get("status") != "OWNER_AUTHORIZED" or
            original.get("run_id") != RUN_ID or
            original.get("implementation_commit") != ORIGINAL_EXECUTION_COMMIT or
            original.get("scientific_configuration_sha256") != SCIENTIFIC_CONFIG_SHA256 or
            original.get("runtime_manifest_sha256") != sha(canonical(runtime)) or
            original.get("source_manifest_sha256") != config["source_manifest_sha256"] or
            original.get("artifact_root") != runtime["artifact_root"] or
            original.get("mode") != "STANDARD_RESEARCH_MODE"):
        raise ValueError("original C-S2 receipt fields do not match the frozen run")
    recovery_raw = recovery_path.read_bytes()
    if sha(recovery_raw) != RECOVERY_RECEIPT_SHA256:
        raise ValueError("supplemental recovery receipt digest mismatch")
    recovery = strict_json(recovery_raw)
    if (canonical(recovery) != recovery_raw or recovery.get("status") != "OWNER_AUTHORIZED" or
            recovery.get("run_id") != RUN_ID or recovery.get("task") != "PKC-C-S2-RECOVERY" or
            recovery.get("recovery_implementation_commit") != RECOVERY_IMPLEMENTATION_COMMIT or
            recovery.get("original_execution_commit") != ORIGINAL_EXECUTION_COMMIT or
            recovery.get("original_owner_authorization_sha256") != ORIGINAL_RECEIPT_SHA256 or
            recovery.get("scientific_configuration_sha256") != SCIENTIFIC_CONFIG_SHA256 or
            recovery.get("runtime_manifest_sha256") != sha(canonical(runtime)) or
            recovery.get("source_manifest_sha256") != config["source_manifest_sha256"] or
            recovery.get("delay5_authorization") != "OWNER_AUTHORIZED" or
            recovery.get("primary_pricing") != "PROHIBITED_REUSE_OUTPUT_ONLY" or
            recovery.get("outcome_access") != "NONE"):
        raise ValueError("supplemental recovery receipt fields do not match the completed run")
    return sha(original_raw), sha(recovery_raw)


def _identities(root):
    root = Path(root)
    found = {child.name for child in root.iterdir()
             if child.is_dir() and HEX64.fullmatch(child.name)} if root.is_dir() else set()
    marker_root = root / ".iracs-commits"
    if marker_root.is_dir():
        found.update(child.name for child in marker_root.iterdir()
                     if child.is_dir() and HEX64.fullmatch(child.name))
    return sorted(found)


def _read_single(root, schema, key_fields):
    identities = _identities(root)
    if len(identities) != 1:
        raise ValueError(f"expected one committed {schema} artifact at {root}; found {len(identities)}")
    identity = identities[0]
    _manifest, rows = read_ntfs_verified(root, identity, schema, key_fields=key_fields)
    if len(rows) != 1:
        raise ValueError(f"expected one {schema} record at {root}")
    return identity, rows[0]


def _verify_baseline_and_receipts(run_root, config, runtime, original_receipt_sha,
                                  recovery_receipt_sha):
    inventory = ntfs_inventory(run_root)
    checkpoint_id, checkpoint = _read_single(run_root / "recovery-checkpoint", CHECKPOINT_SCHEMA,
                                             ("run_id",))
    if (checkpoint["run_id"] != RUN_ID or
            checkpoint["baseline_inventory_sha256"] != BASELINE_INVENTORY_SHA256 or
            sha(canonical(checkpoint["baseline_inventory"])) != BASELINE_INVENTORY_SHA256 or
            checkpoint["recovery_receipt_sha256"] != recovery_receipt_sha or
            checkpoint["implementation_commit"] != RECOVERY_IMPLEMENTATION_COMMIT or
            checkpoint["original_execution_commit"] != ORIGINAL_EXECUTION_COMMIT):
        raise ValueError("recovery checkpoint lineage mismatch")
    baseline = checkpoint["baseline_inventory"]
    for relative, record in baseline["files"].items():
        if inventory["files"].get(relative) != record:
            raise ValueError(f"baseline artifact changed or missing: {relative}")
    if not set(baseline["directories"]).issubset(inventory["directories"]):
        raise ValueError("baseline directory disappeared")
    # The original inventory is one artifact among several now; authenticate its
    # pinned identity directly and retain it unchanged.
    _old_manifest, old_rows = read_ntfs_verified(run_root / "inventory", OLD_INVENTORY_ID,
                                                 INVENTORY_SCHEMA, key_fields=("run_id",))
    if len(old_rows) != 1 or old_rows[0].get("run_id") != RUN_ID:
        raise ValueError("pinned original inventory artifact is invalid")
    preflight_id = _identities(run_root / "preflight")
    if PREFLIGHT_ID not in preflight_id:
        raise ValueError("authenticated preflight artifact is missing")
    _preflight_manifest, preflight_rows = read_ntfs_verified(run_root / "preflight", PREFLIGHT_ID,
        "IRACS-PKC-C-S2-PREFLIGHT-0.1", key_fields=("run_id",))
    if (len(preflight_rows) != 1 or preflight_rows[0].get("run_id") != RUN_ID or
            preflight_rows[0].get("owner_authorization") != original_receipt_sha or
            preflight_rows[0].get("scientific_configuration") != SCIENTIFIC_CONFIG_SHA256):
        raise ValueError("preflight receipt does not match original authorization")
    return {"checkpoint_artifact_identity": checkpoint_id,
            "baseline_inventory_sha256": BASELINE_INVENTORY_SHA256,
            "original_inventory_artifact_identity": OLD_INVENTORY_ID,
            "preflight_artifact_identity": PREFLIGHT_ID}


def _load_geometry(run_root, dates, config):
    config_identity = "sha256:" + config["pricing_config_sha256"].lower()
    result = {}
    expected_days = set(dates)
    for contract in CONTRACTS:
        base = run_root / "geometry" / contract
        observed_days = sorted(child.name for child in base.iterdir() if child.is_dir())
        if set(observed_days) != expected_days:
            raise ValueError(f"{contract} date directories differ from authorized calendar")
        contract_rows = []
        pricer_identities = set()
        for day in dates:
            ids = _identities(base / day)
            if len(ids) != 1:
                raise ValueError(f"{contract} {day} must have exactly one artifact identity")
            _manifest, date_rows = read_ntfs_verified(base / day, ids[0], GEOMETRY_SCHEMA,
                                                       key_fields=("day", "minute", "side"))
            if len(date_rows) != 48:
                raise ValueError(f"{contract} {day} does not contain 48 geometry records")
            pricer_identities.update(row.get("pricerIdentity") for row in date_rows)
            contract_rows.extend(date_rows)
        if len(pricer_identities) != 1 or None in pricer_identities:
            raise ValueError(f"{contract} has inconsistent pricer identity")
        pricer_id = next(iter(pricer_identities))
        checked = validate_geometry_rows(contract_rows, dates, contract=contract,
                                         config_identity=config_identity,
                                         pricer_identity=pricer_id)
        if len(checked) != 7104:
            raise ValueError(f"{contract} geometry does not reconcile to 7,104 rows")
        result[contract] = (checked, pricer_id)
    if result["PRIMARY"][1] != result["DELAY5"][1]:
        raise ValueError("PRIMARY and DELAY5 pricer identities differ")
    return result


def _verify_existing_summaries(run_root, geometry):
    for contract in CONTRACTS:
        identity, summary = _read_single(run_root / "summary" / contract, SUMMARY_SCHEMA,
                                         ("run_id", "contract"))
        if (summary.get("run_id") != RUN_ID or summary.get("contract") != contract or
                summary.get("rowCount") != 7104 or summary.get("expectedRows") != 7104 or
                summary.get("outcomeAccess") != "NONE" or
                summary.get("breachFrequencies") != "NOT_COMPUTED" or
                sum(item.get("count", 0) for item in summary.get("stateReasonCounts", [])) != 7104 or
                len(summary.get("absoluteRiskLimits", [])) !=
                sum(item.get("valid", 0) for item in summary.get("distributions", []))):
            raise ValueError(f"{contract} summary is incomplete or violates outcome boundary")
        if len(geometry[contract][0]) != summary["rowCount"]:
            raise ValueError(f"{contract} summary geometry count mismatch")
    comparison_id, comparison = _read_single(run_root / "comparison", COMPARISON_SCHEMA, ("run_id",))
    expected = compare_contracts(geometry["PRIMARY"][0], geometry["DELAY5"][0], run_id=RUN_ID)
    if comparison != expected or comparison.get("populationRows") != 7104 or comparison.get("outcomeAccess") != "NONE":
        raise ValueError("published PRIMARY/DELAY5 comparison does not match verified geometry")
    audit_id, audit = _read_single(run_root / "recovery-audit", "IRACS-PKC-C-S2-RECOVERY-AUDIT-0.1",
                                  ("run_id",))
    if (audit.get("run_id") != RUN_ID or audit.get("recoveryReceiptSha256") != RECOVERY_RECEIPT_SHA256 or
            audit.get("primaryRows") != 7104 or audit.get("delay5Rows") != 7104 or
            audit.get("geometryRows") != 14208 or audit.get("primaryPricingInvoked") is not False or
            audit.get("outcomeAccess") != "NONE" or len(audit.get("recoveredPrimaryDates", [])) != 113 or
            len(audit.get("recoveredDelay5Dates", [])) != 148):
        raise ValueError("recovery audit does not reconcile the authorized completion")
    return {"summary_artifact_identities": {contract: _read_single(
                run_root / "summary" / contract, SUMMARY_SCHEMA, ("run_id", "contract"))[0]
                for contract in CONTRACTS},
            "comparison_artifact_identity": comparison_id,
            "recovery_audit_artifact_identity": audit_id}


def build_corrected_inventory_record(run_id, snapshot, state, *, old_identity,
                                     old_snapshot_sha256, original_receipt_sha256,
                                     recovery_receipt_sha256, finalizer_commit):
    row = {"schema": INVENTORY_SCHEMA, "run_id": run_id,
           "inventory_sha256": sha(canonical(snapshot)),
           "directories": snapshot["directories"], "files": snapshot["files"],
           "file_count": len(snapshot["files"]),
           "scope": "ALL_PUBLISHED_FILES_BEFORE_SUPERSEDING_INVENTORY_AND_FINAL_SEAL",
           "publicationProtocol": state["protocol"],
           "committedArtifacts": state["committedArtifacts"],
           "uncommittedAttempts": state["uncommittedAttempts"],
           "publicationStateSha256": sha(canonical(state)),
           "supersedesInventoryArtifactIdentity": old_identity,
           "supersedesInventorySnapshotSha256": old_snapshot_sha256,
           "supersessionReason": "LEGACY_ONLY_PUBLICATION_ROOTS_WERE_OMITTED_FROM_PRIOR_INVENTORY",
           "originalExecutionCommit": ORIGINAL_EXECUTION_COMMIT,
           "recoveryImplementationCommit": RECOVERY_IMPLEMENTATION_COMMIT,
           "finalizerImplementationCommit": finalizer_commit,
           "originalAuthorizationSha256": original_receipt_sha256,
           "recoveryAuthorizationSha256": recovery_receipt_sha256}
    return row


def build_final_seal(run_id, *, finalizer_commit, config_sha256, runtime_sha256,
                     source_manifest_sha256, original_receipt_sha256,
                     recovery_receipt_sha256, inventory_identity, snapshot, state,
                     dates, primary_rows, delay5_rows):
    return {"schema": SEAL_SCHEMA, "run_id": run_id,
            "original_execution_commit": ORIGINAL_EXECUTION_COMMIT,
            "recovery_implementation_commit": RECOVERY_IMPLEMENTATION_COMMIT,
            "finalizer_implementation_commit": finalizer_commit,
            "configuration_sha256": config_sha256,
            "runtime_manifest_sha256": runtime_sha256,
            "original_authorization_sha256": original_receipt_sha256,
            "recovery_authorization_sha256": recovery_receipt_sha256,
            "source_manifest_sha256": source_manifest_sha256,
            "superseding_inventory_artifact_identity": inventory_identity,
            "inventory_sha256": sha(canonical(snapshot)),
            "directories": snapshot["directories"], "files": snapshot["files"],
            "file_count": len(snapshot["files"]),
            "publicationProtocol": state["protocol"],
            "committedArtifacts": state["committedArtifacts"],
            "uncommittedAttempts": state["uncommittedAttempts"],
            "publicationStateSha256": sha(canonical(state)),
            "inventory_scope": "ALL_FILES_AND_PUBLICATION_STATE_BEFORE_FINAL_SEAL",
            "contracts": ["PRIMARY", "DELAY5"], "dates": len(dates),
            "clocks_per_date": len(CLOCKS), "scheduled_clocks": len(dates) * len(CLOCKS),
            "primary_dates": len({row["day"] for row in primary_rows}),
            "primary_geometry_records": len(primary_rows),
            "delay5_dates": len({row["day"] for row in delay5_rows}),
            "delay5_geometry_records": len(delay5_rows),
            "geometry_records": len(primary_rows) + len(delay5_rows),
            "outcomeAccess": "NONE", "sourceAccessDuringFinalization": "NONE",
            "javaExecutionDuringFinalization": "NONE", "executionMode": "STANDARD_RESEARCH_MODE",
            "isolationAssurance": "NO_OS_ENFORCED_FILESYSTEM_ISOLATION"}


def verify_final_seal(seal, *, seal_identity, finalizer_commit):
    if (seal.get("schema") != SEAL_SCHEMA or seal.get("run_id") != RUN_ID or
            seal.get("finalizer_implementation_commit") != finalizer_commit or
            seal.get("original_execution_commit") != ORIGINAL_EXECUTION_COMMIT or
            seal.get("recovery_implementation_commit") != RECOVERY_IMPLEMENTATION_COMMIT or
            seal.get("configuration_sha256") != SCIENTIFIC_CONFIG_SHA256 or
            seal.get("source_manifest_sha256") != SOURCE_MANIFEST_SHA256 or
            seal.get("original_authorization_sha256") != ORIGINAL_RECEIPT_SHA256 or
            seal.get("recovery_authorization_sha256") != RECOVERY_RECEIPT_SHA256 or
            seal.get("dates") != 148 or seal.get("clocks_per_date") != 24 or
            seal.get("scheduled_clocks") != 3552 or seal.get("primary_dates") != 148 or
            seal.get("primary_geometry_records") != 7104 or seal.get("delay5_dates") != 148 or
            seal.get("delay5_geometry_records") != 7104 or seal.get("geometry_records") != 14208 or
            seal.get("outcomeAccess") != "NONE" or seal.get("sourceAccessDuringFinalization") != "NONE" or
            seal.get("javaExecutionDuringFinalization") != "NONE" or
            seal.get("superseding_inventory_artifact_identity") == OLD_INVENTORY_ID or
            not HEX64.fullmatch(seal.get("superseding_inventory_artifact_identity", "")) or
            seal.get("inventory_sha256") != sha(canonical({"directories": seal.get("directories"),
                                                            "files": seal.get("files")}))):
        raise ValueError("final seal fields or population are invalid")
    if not HEX64.fullmatch(seal_identity):
        raise ValueError("invalid final seal artifact identity")
    return True


def _state_without_seal(state):
    return {**state,
            "filesystem": _snapshot_without_seal(state["filesystem"]),
            "committedArtifacts": [item for item in state["committedArtifacts"] if item["root"] != "seal"],
            "uncommittedAttempts": [item for item in state["uncommittedAttempts"]
                                    if not item["path"].startswith("seal/")]}


def _snapshot_without_seal(snapshot):
    return {"directories": [path for path in snapshot["directories"]
                             if path == "seal" or not path.startswith("seal/")],
            "files": {path: record for path, record in snapshot["files"].items()
                      if not path.startswith("seal/")}}


def _find_seal(run_root):
    return _read_single(run_root / "seal", SEAL_SCHEMA, ("run_id",))


def _verify_published_seal(run_root, seal_identity, finalizer_commit, *, config=None, runtime=None):
    observed_identity, seal = _find_seal(run_root)
    if observed_identity != seal_identity:
        raise ValueError("published final seal identity differs from requested identity")
    verify_final_seal(seal, seal_identity=observed_identity, finalizer_commit=finalizer_commit)
    if config is not None and seal.get("configuration_sha256") != sha(canonical(config)):
        raise ValueError("final seal scientific configuration lineage mismatch")
    if runtime is not None and seal.get("runtime_manifest_sha256") != sha(canonical(runtime)):
        raise ValueError("final seal runtime manifest lineage mismatch")
    current = ntfs_publication_inventory(run_root)
    current_snapshot = _snapshot_without_seal(current["filesystem"])
    current_state = _state_without_seal(current)
    if (current_snapshot != {"directories": seal["directories"], "files": seal["files"]} or
            sha(canonical(current_snapshot)) != seal["inventory_sha256"] or
            sha(canonical(current_state)) != seal["publicationStateSha256"] or
            current_state != {"filesystem": current_snapshot,
                              "committedArtifacts": seal["committedArtifacts"],
                              "uncommittedAttempts": seal["uncommittedAttempts"],
                              "protocol": seal["publicationProtocol"]}):
        raise ValueError("post-publication tree differs from the final seal inventory")
    inventory_identity = seal["superseding_inventory_artifact_identity"]
    _manifest, inventory_rows = read_ntfs_verified(run_root / "inventory", inventory_identity,
                                                   INVENTORY_SCHEMA, key_fields=("run_id",))
    if len(inventory_rows) != 1:
        raise ValueError("final seal corrected inventory population is invalid")
    inventory = inventory_rows[0]
    if inventory.get("supersedesInventoryArtifactIdentity") != OLD_INVENTORY_ID:
        raise ValueError("corrected inventory supersession lineage mismatch")
    _old_manifest, old_rows = read_ntfs_verified(run_root / "inventory", OLD_INVENTORY_ID,
                                                 INVENTORY_SCHEMA, key_fields=("run_id",))
    if len(old_rows) != 1:
        raise ValueError("superseded original inventory population is invalid")
    inventory_snapshot = {"directories": inventory.get("directories"), "files": inventory.get("files")}
    inventory_state = {"filesystem": inventory_snapshot,
                       "committedArtifacts": inventory.get("committedArtifacts"),
                       "uncommittedAttempts": inventory.get("uncommittedAttempts"),
                       "protocol": inventory.get("publicationProtocol")}
    if (old_rows[0].get("inventory_sha256") != inventory.get("supersedesInventorySnapshotSha256") or
            inventory.get("inventory_sha256") != sha(canonical(inventory_snapshot)) or
            inventory.get("file_count") != len(inventory_snapshot["files"]) or
            inventory.get("publicationStateSha256") != sha(canonical(inventory_state))):
        raise ValueError("corrected inventory snapshot or supersession digest mismatch")
    if (inventory.get("finalizerImplementationCommit") != FINALIZER_IMPLEMENTATION_COMMIT or
            inventory.get("originalExecutionCommit") != ORIGINAL_EXECUTION_COMMIT or
            inventory.get("recoveryImplementationCommit") != RECOVERY_IMPLEMENTATION_COMMIT or
            inventory.get("originalAuthorizationSha256") != seal["original_authorization_sha256"] or
            inventory.get("recoveryAuthorizationSha256") != seal["recovery_authorization_sha256"]):
        raise ValueError("corrected inventory implementation or authorization lineage mismatch")
    return seal


def _execute(run_root, config, runtime, dates, finalizer_commit, original_receipt_sha,
             recovery_receipt_sha, seal_identity=None):
    if seal_identity:
        return _verify_published_seal(run_root, seal_identity, FINALIZER_IMPLEMENTATION_COMMIT,
                                      config=config, runtime=runtime)
    if _identities(run_root / "seal"):
        raise ValueError("a final seal already exists; use --verify-only and do not republish")
    preflight = ntfs_preflight(run_root)
    if preflight["filesystem"].upper() != "NTFS":
        raise RuntimeError("seal-only finalization requires the approved NTFS filesystem")
    evidence = _verify_baseline_and_receipts(run_root, config, runtime,
                                            original_receipt_sha, recovery_receipt_sha)
    # Read-only loads: no raw sources, Java, recovery, or pricing are imported or called.
    geometry = _load_geometry(run_root, dates, config)
    summaries = _verify_existing_summaries(run_root, geometry)
    old_inventory_id, old_inventory = OLD_INVENTORY_ID, read_ntfs_verified(
        run_root / "inventory", OLD_INVENTORY_ID, INVENTORY_SCHEMA, key_fields=("run_id",))[1][0]
    if old_inventory.get("run_id") != RUN_ID:
        raise ValueError("original inventory run identity mismatch")
    run_root.joinpath("seal").mkdir(exist_ok=True)
    before = ntfs_publication_inventory(run_root)
    corrected = build_corrected_inventory_record(
        RUN_ID, before["filesystem"], before, old_identity=old_inventory_id,
        old_snapshot_sha256=old_inventory["inventory_sha256"],
        original_receipt_sha256=original_receipt_sha,
        recovery_receipt_sha256=recovery_receipt_sha, finalizer_commit=finalizer_commit)
    new_inventory_id = publish_ntfs(run_root / "inventory", [corrected], schema=INVENTORY_SCHEMA,
                                    key_fields=("run_id",), lineage={
                                        "run_id": RUN_ID, "supersedes": old_inventory_id,
                                        "finalizer_commit": finalizer_commit,
                                        "recovery_authorization": recovery_receipt_sha})
    latest_inventory = ntfs_publication_inventory(run_root)
    seal = build_final_seal(
        RUN_ID, finalizer_commit=finalizer_commit, config_sha256=sha(canonical(config)),
        runtime_sha256=sha(canonical(runtime)), source_manifest_sha256=config["source_manifest_sha256"],
        original_receipt_sha256=original_receipt_sha,
        recovery_receipt_sha256=recovery_receipt_sha, inventory_identity=new_inventory_id,
        snapshot=latest_inventory["filesystem"], state=latest_inventory, dates=dates,
        primary_rows=geometry["PRIMARY"][0], delay5_rows=geometry["DELAY5"][0])
    seal_identity = publish_ntfs(run_root / "seal", [seal], schema=SEAL_SCHEMA,
                                 key_fields=("run_id",), lineage={
                                     "inventory": seal["inventory_sha256"],
                                     "configuration": seal["configuration_sha256"],
                                     "finalizer_commit": finalizer_commit})
    _verify_published_seal(run_root, seal_identity, FINALIZER_IMPLEMENTATION_COMMIT,
                           config=config, runtime=runtime)
    return {"seal_identity": seal_identity,
            "corrected_inventory_identity": new_inventory_id,
            "geometry_records": seal["geometry_records"],
            "primary_geometry_records": seal["primary_geometry_records"],
            "delay5_geometry_records": seal["delay5_geometry_records"],
            "evidence": evidence, "verified_artifacts": summaries}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--authorization-sha256", required=True)
    parser.add_argument("--recovery-authorization-sha256", required=True)
    parser.add_argument("--original-authorization", type=Path, default=ORIGINAL_AUTH_PATH)
    parser.add_argument("--recovery-authorization", type=Path, default=RECOVERY_AUTH_PATH)
    parser.add_argument("--verify-only", action="store_true")
    parser.add_argument("--seal-identity")
    args = parser.parse_args(argv)
    if args.verify_only != bool(args.seal_identity):
        parser.error("--verify-only requires --seal-identity, and --seal-identity requires --verify-only")
    if sys.platform != "win32" or sys.version_info[:2] != (3, 12) or sys.prefix == sys.base_prefix:
        raise RuntimeError("seal finalizer requires the approved native Windows Python 3.12 virtual environment")
    finalizer_commit = _checkout()
    config, runtime, dates = _load_repository_contract()
    if str(ACTIVE_ROOT) != runtime["artifact_root"]:
        raise PermissionError("artifact root differs from the approved C-S2 root")
    original_sha, recovery_sha = _verify_receipts(
        config, runtime, args.original_authorization, args.recovery_authorization)
    if args.authorization_sha256.lower() != original_sha:
        raise PermissionError("original authorization SHA argument mismatch")
    if args.recovery_authorization_sha256.lower() != recovery_sha:
        raise PermissionError("recovery authorization SHA argument mismatch")
    run_root = ACTIVE_ROOT / "runs" / RUN_ID
    assert_no_reparse_components(run_root)
    result = _execute(run_root, config, runtime, dates, finalizer_commit,
                      original_sha, recovery_sha, args.seal_identity if args.verify_only else None)
    print(canonical({"status": "SEALED_AND_VERIFIED" if not args.verify_only else "INDEPENDENTLY_VERIFIED",
                     "run_id": RUN_ID,
                     "finalizer_commit": (FINALIZER_IMPLEMENTATION_COMMIT if args.verify_only else finalizer_commit),
                     "verification_implementation_commit": finalizer_commit, **result}).decode(), flush=True)


if __name__ == "__main__":
    main()
