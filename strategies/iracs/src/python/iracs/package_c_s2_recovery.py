"""Bounded recovery primitives for the failed native-Windows C-S2 run.

The module is inert on import. Its production entry point is deliberately
separate from the normal runner; it never invokes PRIMARY pricing.
"""
from __future__ import annotations

from pathlib import Path
import re

from .artifacts import canonical, sha, strict_json
from .package_c import GEOMETRY_SCHEMA
from .windows_runtime import (UncommittedPublicationError,
                              assert_no_reparse_components, ntfs_inventory,
                              publish_geometry_ntfs, read_ntfs_verified)

RUN_ID = "PKC-C-S2-001"
ORIGINAL_EXECUTION_COMMIT = "0ad2ced5e0db099e2ff44574145f7f05b91fb1c2"
ORIGINAL_RECEIPT_SHA256 = "2e491d6b8d338cadb32417fc142f645f854e36f4361e08a4ef05e383949ebcc0"
PARTIAL_INVENTORY_SHA256 = "210d3a645bb577c863ea4c73c882c400087aa7c2511ce0f3936a4dba241c423a"
PRIMARY_OUTPUT_SHA256 = "d5109f7103361599ccda2dd1fc5ab0112f2bf97633931a3761eaab2ac5a51222"
PRIMARY_INPUT_SHA256 = "729fa37376eee5c2259763e65a9f30c2be0fe87da17c944a56ebfb226e5619b9"
FAILED_MAY29_MANIFEST_SHA256 = "55136660b27f25bdc8f65b143b426845fc04336f25845439742e795f22420a1c"
FAILED_MAY29_ROWS_SHA256 = "89196494948f664762ff8bb6b901fc1056f863252288b10df12ed638e3a035ae"
PRICER_CONFIG_SHA256 = "932458277ec0ab178bdc57680235cbc46d5dcce2e34372d643bf443cfe3815ce"
RECOVERY_SCHEMA = "IRACS-PKC-C-S2-RECOVERY-RECEIPT-0.1"
AUTHORIZATION_SCHEMA = "IRACS-OWNER-PKC-C-S2-RECOVERY-AUTHORIZATION-0.1"


def _expected_original_receipt(config, runtime):
    from package_c_s2_windows import windows_receipt
    return windows_receipt(config, runtime, ORIGINAL_EXECUTION_COMMIT, "OWNER_AUTHORIZED")


def original_inventory_digest(run_root):
    """Digest the original whole-run inventory without changing it."""
    return sha(canonical(ntfs_inventory(Path(run_root))))


def verify_original_receipt(path, config, runtime):
    path = Path(path)
    assert_no_reparse_components(path)
    raw = path.read_bytes()
    if sha(raw) != ORIGINAL_RECEIPT_SHA256:
        raise ValueError("original owner receipt SHA-256 mismatch")
    if strict_json(raw) != _expected_original_receipt(config, runtime):
        raise ValueError("original owner receipt does not match the frozen C-S2 run")
    return sha(raw)


def verify_original_inventory(run_root):
    observed = original_inventory_digest(run_root)
    if observed != PARTIAL_INVENTORY_SHA256:
        raise ValueError(f"original partial inventory mismatch: {observed}")
    return observed


def open_or_create_recovery_checkpoint(run_root, *, receipt_sha256, implementation_commit,
                                      inventory_digest=PARTIAL_INVENTORY_SHA256,
                                      allow_delay5=False, publish=None):
    """Pin the untouched baseline once; later retries accept only recovery-owned additions."""
    from .windows_runtime import publish_ntfs
    publish = publish or publish_ntfs
    run_root = Path(run_root)
    checkpoint_root = run_root / "recovery-checkpoint"
    marker_ids = _date_artifact_identities(checkpoint_root) if checkpoint_root.is_dir() else []
    current = ntfs_inventory(run_root)
    if not marker_ids:
        observed = sha(canonical(current))
        if observed != inventory_digest:
            raise ValueError(f"original partial inventory mismatch: {observed}")
        row = {"schema": "IRACS-PKC-C-S2-RECOVERY-CHECKPOINT-0.1", "run_id": RUN_ID,
               "baseline_inventory_sha256": observed, "baseline_inventory": current,
               "recovery_receipt_sha256": receipt_sha256,
               "delay5_authorized_at_checkpoint": bool(allow_delay5),
               "implementation_commit": implementation_commit,
               "original_execution_commit": ORIGINAL_EXECUTION_COMMIT}
        publish(checkpoint_root, [row], schema=row["schema"], key_fields=("run_id",),
                lineage={"receipt": receipt_sha256, "baseline": observed})
        return row
    if len(marker_ids) != 1:
        raise ValueError("recovery checkpoint contains conflicting committed identities")
    _manifest, rows = read_ntfs_verified(checkpoint_root, marker_ids[0],
                                         "IRACS-PKC-C-S2-RECOVERY-CHECKPOINT-0.1",
                                         key_fields=("run_id",))
    if len(rows) != 1:
        raise ValueError("recovery checkpoint population is invalid")
    row = rows[0]
    same_receipt = row.get("recovery_receipt_sha256") == receipt_sha256
    later_delay_authorization = (allow_delay5 and
                                 row.get("delay5_authorized_at_checkpoint") is False)
    if (row.get("baseline_inventory_sha256") != inventory_digest or
            sha(canonical(row.get("baseline_inventory"))) != inventory_digest or
            not (same_receipt or later_delay_authorization) or
            row.get("implementation_commit") != implementation_commit or
            row.get("original_execution_commit") != ORIGINAL_EXECUTION_COMMIT):
        raise ValueError("recovery checkpoint lineage mismatch")
    baseline_files = row["baseline_inventory"]["files"]
    for relative, digest_record in baseline_files.items():
        if current["files"].get(relative) != digest_record:
            raise ValueError(f"a pre-recovery artifact changed or disappeared: {relative}")
    baseline_dirs = set(row["baseline_inventory"]["directories"])
    if not baseline_dirs.issubset(set(current["directories"])):
        raise ValueError("a pre-recovery directory disappeared")
    for relative in set(current["files"]) - set(baseline_files):
        if relative.startswith("recovery-checkpoint/"):
            continue
        allowed_contracts = "PRIMARY|DELAY5" if allow_delay5 else "PRIMARY"
        if re.fullmatch(rf"geometry/(?:{allowed_contracts})/\d{{4}}-\d{{2}}-\d{{2}}/\.iracs-(?:attempts|commits)/.+", relative):
            continue
        raise ValueError(f"unexpected file appeared after recovery began: {relative}")
    for relative in set(current["directories"]) - baseline_dirs:
        if relative == "recovery-checkpoint" or relative.startswith("recovery-checkpoint/"):
            continue
        allowed_contracts = "PRIMARY|DELAY5" if allow_delay5 else "PRIMARY"
        if relative == "geometry" or relative == "geometry/PRIMARY" or (allow_delay5 and relative == "geometry/DELAY5"):
            continue
        if re.fullmatch(rf"geometry/(?:{allowed_contracts})/\d{{4}}-\d{{2}}-\d{{2}}(?:/\.iracs-(?:attempts|commits)(?:/.+)?)?", relative):
            continue
        raise ValueError(f"unexpected directory appeared after recovery began: {relative}")
    return row


def verify_java_geometry(input_path, output_path, *, dates, validate_inputs,
                         validate_outputs, expected_input=PRIMARY_INPUT_SHA256,
                         expected_output=PRIMARY_OUTPUT_SHA256):
    """Read only the explicitly supplied preserved PRIMARY Java artifacts."""
    input_path, output_path = Path(input_path), Path(output_path)
    for path in (input_path, output_path):
        assert_no_reparse_components(path)
        if not path.is_file():
            raise FileNotFoundError(path)
    input_bytes, output_bytes = input_path.read_bytes(), output_path.read_bytes()
    if sha(input_bytes) != expected_input or sha(output_bytes) != expected_output:
        raise ValueError("preserved PRIMARY Java input/output digest mismatch")
    inputs = [strict_json(line) for line in input_bytes.splitlines()]
    outputs = [strict_json(line) for line in output_bytes.splitlines()]
    checked_inputs = validate_inputs(inputs, dates)
    checked_outputs = validate_outputs(outputs, dates)
    if len(checked_inputs) != 7104 or len(checked_outputs) != 7104:
        raise ValueError("PRIMARY Java population must contain exactly 7,104 rows")
    keys_in = [(r["day"], r["minute"], r["side"]) for r in checked_inputs]
    keys_out = [(r["day"], r["minute"], r["side"]) for r in checked_outputs]
    if keys_in != keys_out:
        raise ValueError("PRIMARY Java input/output identities differ")
    return checked_inputs, checked_outputs


def vix_availability_from_projection(rows):
    """Recreate VIX availability summaries from authenticated T-only input rows."""
    return {(row["day"], row["minute"], row["side"]):
            ("AVAILABLE" if row["vix"] is not None else "MISSING_OR_UNSUPPORTED")
            for row in rows}


def load_published_primary(run_root, dates, *, schema=GEOMETRY_SCHEMA,
                           key_fields=("day", "minute", "side")):
    """Verify pre-existing per-date PRIMARY artifacts, never replacing them."""
    root = Path(run_root) / "geometry" / "PRIMARY"
    found = {}
    for day in dates:
        day_root = root / day
        rows = _load_published_date(day_root, day, schema=schema, key_fields=key_fields)
        if rows is None:
            continue
        if len(rows) != 48 or any(row.get("day") != day for row in rows):
            raise ValueError(f"published PRIMARY artifact has wrong date/population: {day}")
        found[day] = rows
    if not 35 <= len(found) <= 148 or sum(map(len, found.values())) != len(found) * 48:
        raise ValueError("verified PRIMARY recovery checkpoint must contain 35 to 148 complete date partitions")
    return found


def preserve_failed_stage(run_root, *, expected_manifest=FAILED_MAY29_MANIFEST_SHA256,
                          expected_rows=FAILED_MAY29_ROWS_SHA256):
    """Authenticate the known failed May 29 payload without publishing or altering it."""
    run_root = Path(run_root)
    manifests, rows_files = [], []
    failed_date_dir = run_root / "geometry" / "PRIMARY" / "2026-05-29"
    if not failed_date_dir.is_dir():
        raise FileNotFoundError("original failed PRIMARY date directory is missing")
    for attempt in failed_date_dir.glob(".quarantine-*"):
        if not attempt.is_dir():
            raise ValueError("unexpected non-directory legacy quarantine entry")
        for path in attempt.glob("manifest.json"):
            assert_no_reparse_components(path)
            if sha(path.read_bytes()) == expected_manifest:
                manifests.append(path)
        for path in attempt.glob("records.jsonl"):
            assert_no_reparse_components(path)
            if sha(path.read_bytes()) == expected_rows:
                rows_files.append(path)
    if len(manifests) != 1 or len(rows_files) != 1:
        raise ValueError("failed May 29 evidence is absent, duplicated or changed")
    manifest = strict_json(manifests[0].read_bytes())
    if manifest.get("rowsSha256") != expected_rows:
        raise ValueError("failed May 29 manifest does not bind the pinned rows")
    return {"manifest": manifests[0], "rows": rows_files[0],
            "manifest_sha256": expected_manifest,
            "rows_sha256": expected_rows}


def _assert_only_uncommitted_date_entries(day_root):
    """Accept legacy staging and incomplete marker attempts, never unknown contents."""
    for child in Path(day_root).iterdir():
        assert_no_reparse_components(child)
        if child.name.startswith(".quarantine-") and child.is_dir():
            continue
        if child.name in (".iracs-attempts", ".iracs-commits") and child.is_dir():
            continue
        raise ValueError(f"unexpected entry in unpublished date directory: {child.name}")


def _load_published_date(day_root, day, *, schema=GEOMETRY_SCHEMA,
                         key_fields=("day", "minute", "side")):
    day_root = Path(day_root)
    if not day_root.exists():
        return None
    if not day_root.is_dir():
        raise ValueError(f"date artifact path is not a directory: {day}")
    identities = _date_artifact_identities(day_root)
    if len(identities) > 1:
        raise ValueError(f"conflicting committed identities for {day}")
    if not identities:
        _assert_only_uncommitted_date_entries(day_root)
        return None
    try:
        _manifest, rows = read_ntfs_verified(day_root, identities[0], schema,
                                             key_fields=key_fields)
    except UncommittedPublicationError:
        # No complete commit marker: preserve the attempt and treat the day as absent.
        _assert_only_uncommitted_date_entries(day_root)
        return None
    return rows


def recover_primary(run_root, outputs, *, dates, lineage, publish=publish_geometry_ntfs):
    """Reuse existing dates and publish only date partitions absent from PRIMARY."""
    existing = load_published_primary(run_root, dates)
    by_date = {}
    for row in outputs:
        by_date.setdefault(row["day"], []).append(row)
    for day in by_date:
        by_date[day].sort(key=lambda row: (row["day"], row["minute"], row["side"]))
    if set(by_date) != set(dates) or any(len(by_date[day]) != 48 for day in dates):
        raise ValueError("verified Java output is not a complete 148 x 48 PRIMARY grid")
    for day, rows in existing.items():
        if [canonical(row) for row in rows] != [canonical(row) for row in by_date[day]]:
            raise ValueError(f"published PRIMARY differs from preserved Java output for {day}")
    recovered = []
    for day in dates:
        if day in existing:
            continue
        publish(Path(run_root) / "geometry" / "PRIMARY" / day, by_date[day], lineage=lineage)
        recovered.append(day)
    verified = load_all_primary(run_root, dates)
    if len(verified) != 7104:
        raise ValueError("PRIMARY recovery did not reconcile exactly 7,104 rows")
    return {"published_before": len(existing), "published_after": len(dates),
            "rows": len(verified), "recovered_dates": recovered,
            "recovered_rows": len(recovered) * 48}


def load_all_primary(run_root, dates):
    root = Path(run_root) / "geometry" / "PRIMARY"
    output = []
    for day in dates:
        day_root = root / day
        identities = _date_artifact_identities(day_root)
        if len(identities) != 1:
            raise ValueError(f"PRIMARY date inventory mismatch: {day}")
        _manifest, rows = read_ntfs_verified(day_root, identities[0], GEOMETRY_SCHEMA,
                                             key_fields=("day", "minute", "side"))
        output.extend(rows)
    return output


def load_existing_contract(run_root, contract, dates):
    """Read and verify any already committed geometry partitions for a contract."""
    root = Path(run_root) / "geometry" / contract
    found = {}
    if not root.exists():
        return found
    for day in dates:
        day_root = root / day
        if not day_root.is_dir():
            continue
        rows = _load_published_date(day_root, day)
        if rows is None:
            continue
        if len(rows) != 48 or any(row.get("day") != day for row in rows):
            raise ValueError(f"invalid committed {contract} population for {day}")
        found[day] = rows
    return found


def _date_artifact_identities(day_root):
    """Find legacy content-addressed children or marker-store identities."""
    identities = {child.name for child in Path(day_root).iterdir()
                  if child.is_dir() and len(child.name) == 64
                  and all(c in "0123456789abcdef" for c in child.name)}
    marker_root = Path(day_root) / ".iracs-commits"
    if marker_root.is_dir():
        identities.update(child.name for child in marker_root.iterdir()
                          if child.is_dir() and len(child.name) == 64
                          and all(c in "0123456789abcdef" for c in child.name))
    return sorted(identities)


def recovery_receipt_template(config, runtime, commit):
    if len(commit) != 40 or any(c not in "0123456789abcdef" for c in commit):
        raise ValueError("recovery receipt requires a full lowercase implementation commit")
    return {
        "schema": RECOVERY_SCHEMA,
        "status": "OWNER_AUTHORIZATION_REQUIRED",
        "task": "PKC-C-S2-RECOVERY",
        "run_id": RUN_ID,
        "recovery_implementation_commit": commit,
        "original_execution_commit": ORIGINAL_EXECUTION_COMMIT,
        "original_owner_authorization_sha256": ORIGINAL_RECEIPT_SHA256,
        "original_partial_inventory_sha256": PARTIAL_INVENTORY_SHA256,
        "scientific_configuration_sha256": sha(canonical(config)),
        "runtime_manifest_sha256": sha(canonical(runtime)),
        "source_manifest_sha256": config["source_manifest_sha256"],
        "pricing_config_sha256": config["pricing_config_sha256"],
        "authorized_dates": config["dates"],
        "contracts": list(config["contracts"]),
        "original_run_root": str(Path(runtime["artifact_root"]) / "runs" / RUN_ID),
        "source_root": runtime["source_root"],
        "artifact_root": runtime["artifact_root"],
        "original_preflight_artifact_identity": "629d5440d869633d73828aa1a33711d0d439c8c3aff5fff593f0fadd45e492c9",
        "primary_java_input_sha256": PRIMARY_INPUT_SHA256,
        "primary_java_output_sha256": PRIMARY_OUTPUT_SHA256,
        "primary_java_input_records": 7104,
        "primary_java_output_records": 7104,
        "geometry_schema": "IRACS-CANDIDATE-GEOMETRY-0.1",
        "primary_pricing": "PROHIBITED_REUSE_OUTPUT_ONLY",
        "published_primary_dates": 35,
        "published_primary_rows": 1680,
        "failed_may29_manifest_sha256": FAILED_MAY29_MANIFEST_SHA256,
        "failed_may29_artifact_identity": FAILED_MAY29_MANIFEST_SHA256,
        "failed_may29_rows_sha256": FAILED_MAY29_ROWS_SHA256,
        "recovery_publication": "WINDOWS_WRITE_ONCE_COMMIT_MARKER_0.1",
        "delay5_authorization": "OWNER_AUTHORIZATION_REQUIRED",
        "scope": "RECOVER_PRIMARY_FROM_AUTHENTICATED_JAVA_OUTPUT; DELAY5_ONLY_IF_SEPARATELY_AUTHORIZED",
        "outcome_access": "NONE",
    }


def verify_recovery_authorization(raw, expected_sha, expected_template):
    if sha(raw) != expected_sha:
        raise PermissionError("supplemental recovery receipt SHA-256 mismatch")
    receipt = strict_json(raw)
    if canonical(receipt) != raw:
        raise PermissionError("supplemental recovery receipt is not canonical JSON")
    expected = dict(expected_template)
    expected["status"] = "OWNER_AUTHORIZED"
    if receipt.get("delay5_authorization") not in ("OWNER_AUTHORIZATION_REQUIRED", "OWNER_AUTHORIZED"):
        raise PermissionError("invalid DELAY5 authorization status")
    expected["delay5_authorization"] = receipt["delay5_authorization"]
    if receipt != expected:
        raise PermissionError("supplemental receipt differs from the pinned recovery scope")
    return receipt
