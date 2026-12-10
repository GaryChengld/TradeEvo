"""Owner-gated, bounded recovery for PKC-C-S2-001 on native Windows.

Template mode is metadata-only. Execution requires a separately authorized
canonical receipt. PRIMARY Java pricing is never invoked by this runner.
"""
import argparse
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from iracs.artifacts import canonical, sha, strict_json
from iracs.calendar import CLOCKS
from iracs.data import DELAY, extract_raw
from iracs.package_c import GEOMETRY_SCHEMA
from iracs.package_c_census import (CONTRACTS, SIDES, compare_contracts,
                                    inventory_record, summarize_geometry,
                                    validate_geometry_rows, validate_projection)
from iracs.package_c_s2_recovery import (ORIGINAL_EXECUTION_COMMIT, ORIGINAL_RECEIPT_SHA256, RUN_ID,
    load_existing_contract, open_or_create_recovery_checkpoint,
    preserve_failed_stage, recover_primary,
    recovery_receipt_template, verify_java_geometry,
    verify_original_receipt, vix_availability_from_projection,
    verify_recovery_authorization,
)
from iracs.windows_runtime import (assert_no_reparse_components, ntfs_preflight,
                                   ntfs_publication_inventory, publish_geometry_ntfs,
                                   publish_ntfs)

from package_c_s2 import ROOT, effective_config
from package_c_s2_windows import (ACTIVE_ROOT, GEOMETRY_CLASS, IRACS,
                                  SOURCE_ROOT, _java_classpath, _java_worker,
                                  _manifest, _runtime_preflight, _source_bytes,
                                  _windows_projection, runtime_manifest)

ORIGINAL_AUTH_PATH = ACTIVE_ROOT / "authorization/PKC-C-S2-001-windows.json"
RECOVERY_AUTH_PATH = ACTIVE_ROOT / "authorization/PKC-C-S2-001-recovery.json"


def _checkout():
    def git(*args):
        return subprocess.check_output(["git", "-C", str(ROOT), *args], text=True).strip()
    if git("symbolic-ref", "--short", "HEAD") != "strategy/iracs" or git("status", "--porcelain"):
        raise PermissionError("recovery requires a clean strategy/iracs checkout")
    return git("rev-parse", "HEAD")


def _pricer_identity(config):
    code = ((IRACS / "src/python/iracs/package_c.py").read_bytes() +
            (ROOT / "tradeevo-app/src/main/java/com/tradeevo/strategies/iracs/PackageCGeometryBridge.java").read_bytes() +
            (ROOT / "tradeevo-app/src/main/java/com/tradeevo/strategies/iracs/PackageCGeometryCli.java").read_bytes())
    return "sha256:" + hashlib.sha256(code).hexdigest()


def _original_lineage(config, runtime, original_receipt_sha, contract, pricer):
    return {"run_id": RUN_ID, "commit": ORIGINAL_EXECUTION_COMMIT,
            "scientific_configuration": sha(canonical(config)),
            "runtime_manifest": sha(canonical(runtime)),
            "owner_authorization": original_receipt_sha,
            "mode": "STANDARD_RESEARCH_MODE_NO_OS_ENFORCED_FILESYSTEM_ISOLATION",
            "contract": DELAY if contract == "DELAY5" else "IRACS-DATA-0.2",
            "pricer": pricer}


def _inside(path, parent):
    resolved, base = Path(path).resolve(strict=True), Path(parent).resolve(strict=True)
    if not resolved.is_relative_to(base):
        raise PermissionError("explicit recovery artifact path is outside the run quarantine")
    assert_no_reparse_components(resolved)
    return resolved


def _read_jsonl(path):
    return [strict_json(line) for line in Path(path).read_bytes().splitlines()]


def _find_pinned_quarantine_file(run_root, filename, digest):
    quarantine = Path(run_root) / "quarantine"
    matches = []
    for path in quarantine.rglob(filename):
        assert_no_reparse_components(path)
        if path.is_file() and sha(path.read_bytes()) == digest:
            matches.append(path.resolve(strict=True))
    if len(matches) != 1:
        raise ValueError(f"expected exactly one authenticated {filename}; found {len(matches)}")
    return matches[0]


def _verify_failed_stage_rows(rows, dates, *, config_identity, pricer_identity):
    from iracs.package_c import GEOMETRY_FIELDS, normalize_geometry_record
    checked = [normalize_geometry_record(row) for row in rows]
    expected = {("2026-05-29", minute, side) for minute in CLOCKS for side in SIDES}
    observed = set()
    for row in checked:
        if set(row) != GEOMETRY_FIELDS or row.get("schema") != GEOMETRY_SCHEMA:
            raise ValueError("failed May 29 payload has an invalid geometry schema")
        key = (row["day"], row["minute"], row["side"])
        if key not in expected or key in observed:
            raise ValueError("failed May 29 payload contains an unexpected geometry identity")
        if (row["observationContract"] != "IRACS-DATA-0.2" or
                row["pricingConfigIdentity"] != config_identity or
                row["pricerIdentity"] != pricer_identity):
            raise ValueError("failed May 29 payload lineage mismatch")
        observed.add(key)
    if observed != expected or len(checked) != 48:
        raise ValueError("failed May 29 payload is not the exact 48-row partition")
    return checked


def _publish_missing_contract(run_root, contract, rows, dates, lineage):
    existing = load_existing_contract(run_root, contract, dates)
    by_day = {}
    for row in rows:
        by_day.setdefault(row["day"], []).append(row)
    if set(by_day) != set(dates) or any(len(by_day[day]) != 48 for day in dates):
        raise ValueError(f"{contract} geometry output is not a full 148 x 48 grid")
    for day, current in existing.items():
        if [canonical(row) for row in current] != [canonical(row) for row in by_day[day]]:
            raise ValueError(f"committed {contract} artifact conflicts with authorized Java output: {day}")
    newly = []
    for day in dates:
        if day not in existing:
            publish_geometry_ntfs(Path(run_root) / "geometry" / contract / day,
                                  by_day[day], lineage=lineage)
            newly.append(day)
    verified = load_existing_contract(run_root, contract, dates)
    if len(verified) != 148 or sum(map(len, verified.values())) != 7104:
        raise ValueError(f"{contract} date artifacts do not reconcile to 7,104 rows")
    return [row for day in dates for row in verified[day]], newly


def _execute_delay5(config, runtime, run_root, dates, entries, original_receipt_sha,
                    pricer_identity, work_root):
    source_root = Path(runtime["source_root"])
    if not source_root.is_dir():
        raise FileNotFoundError("approved source root is unavailable")
    assert_no_reparse_components(source_root)
    projections, vix_state = [], {}
    for entry in entries:
        bars, vix = extract_raw(_source_bytes(source_root, entry, dates))
        day_rows = _windows_projection((bars, vix), entry, "DELAY5", DELAY,
                                       config["pricing_config_sha256"])
        projections.extend(day_rows)
        for row in day_rows:
            vix_state[(row["day"], row["minute"], row["side"])] = (
                "AVAILABLE" if row["vix"] is not None else "MISSING_OR_UNSUPPORTED")
    projection = validate_projection(projections, dates, contract="DELAY5",
                                     pricing_config_identity="sha256:" + config["pricing_config_sha256"].lower())
    input_path, output_path = work_root / "DELAY5.input.jsonl", work_root / "DELAY5.geometry.jsonl"
    input_path.write_bytes(b"".join(canonical(row) for row in projection))
    java, classpath = _java_classpath(work_root)
    _java_worker(java, classpath, input_path, output_path, config, pricer_identity)
    rows = validate_geometry_rows(_read_jsonl(output_path), dates, contract="DELAY5",
                                  config_identity="sha256:" + config["pricing_config_sha256"].lower(),
                                  pricer_identity=pricer_identity)
    lineage = _original_lineage(config, runtime, original_receipt_sha, "DELAY5", pricer_identity)
    all_rows, newly = _publish_missing_contract(run_root, "DELAY5", rows, dates, lineage)
    return all_rows, newly, vix_state


def _seal_complete_run(run_root, config, runtime, recovery_receipt_sha,
                       primary_rows, delay_rows, dates, pricer_identity,
                       primary_new_dates, delay_new_dates, primary_vix_state, delay_vix_state):
    original_lineage = {"run_id": RUN_ID, "commit": ORIGINAL_EXECUTION_COMMIT,
                        "scientific_configuration": sha(canonical(config)),
                        "runtime_manifest": sha(canonical(runtime))}
    config_identity = "sha256:" + config["pricing_config_sha256"].lower()
    for contract, rows in (("PRIMARY", primary_rows), ("DELAY5", delay_rows)):
        summary = summarize_geometry(rows, run_id=RUN_ID, contract=contract,
                                     config_identity=config_identity,
                                     pricer_identity=pricer_identity,
                                     vix_state_by_key=(primary_vix_state if contract == "PRIMARY"
                                                       else delay_vix_state))
        publish_ntfs(Path(run_root) / "summary" / contract, [summary], schema=summary["schema"],
                     key_fields=("run_id", "contract"),
                     lineage={**original_lineage, "contract": contract, "pricer": pricer_identity})
    comparison = compare_contracts(primary_rows, delay_rows, run_id=RUN_ID)
    publish_ntfs(Path(run_root) / "comparison", [comparison], schema=comparison["schema"],
                 key_fields=("run_id",), lineage={**original_lineage, "comparison": "PRIMARY_VS_DELAY5"})
    recovery_audit = {"schema": "IRACS-PKC-C-S2-RECOVERY-AUDIT-0.1", "run_id": RUN_ID,
                      "recoveryReceiptSha256": recovery_receipt_sha,
                      "recoveredPrimaryDates": primary_new_dates,
                      "recoveredDelay5Dates": delay_new_dates,
                      "primaryRows": len(primary_rows), "delay5Rows": len(delay_rows),
                      "geometryRows": len(primary_rows) + len(delay_rows),
                      "primaryPricingInvoked": False, "outcomeAccess": "NONE"}
    publish_ntfs(Path(run_root) / "recovery-audit", [recovery_audit],
                 schema=recovery_audit["schema"], key_fields=("run_id",),
                 lineage={"recovery_receipt": recovery_receipt_sha})
    before = ntfs_publication_inventory(run_root)
    inventory_row = inventory_record(RUN_ID, before["filesystem"])
    inventory_row.update({"publicationProtocol": before["protocol"],
                          "committedArtifacts": before["committedArtifacts"],
                          "uncommittedAttempts": before["uncommittedAttempts"],
                          "publicationStateSha256": sha(canonical(before))})
    inventory_id = publish_ntfs(Path(run_root) / "inventory", [inventory_row],
                                schema=inventory_row["schema"], key_fields=("run_id",),
                                lineage=original_lineage)
    complete = ntfs_publication_inventory(run_root)
    seal = {"schema": "IRACS-PKC-C-S2-SEAL-0.1", "run_id": RUN_ID,
            "implementation_commit": _checkout(),
            "configuration_sha256": sha(canonical(config)),
            "runtime_manifest_sha256": sha(canonical(runtime)),
            "original_authorization_sha256": ORIGINAL_RECEIPT_SHA256,
            "recovery_authorization_sha256": recovery_receipt_sha,
            "source_manifest_sha256": config["source_manifest_sha256"],
            "inventory_sha256": sha(canonical(complete["filesystem"])),
            "inventory_artifact_identity": inventory_id,
            "directories": complete["filesystem"]["directories"],
            "files": complete["filesystem"]["files"],
            "file_count": len(complete["filesystem"]["files"]),
            "publicationProtocol": complete["protocol"],
            "committedArtifacts": complete["committedArtifacts"],
            "uncommittedAttempts": complete["uncommittedAttempts"],
            "publicationStateSha256": sha(canonical(complete)),
            "inventory_scope": "ALL_FILES_AND_COMMITTED_UNCOMMITTED_PUBLICATION_STATE_BEFORE_FINAL_SEAL",
            "contracts": list(CONTRACTS), "dates": len(dates), "clocks": len(dates) * len(CLOCKS),
            "geometry_rows": len(dates) * len(CLOCKS) * len(SIDES) * len(CONTRACTS),
            "outcomeAccess": "NONE", "executionMode": "STANDARD_RESEARCH_MODE",
            "isolationAssurance": "NO_OS_ENFORCED_FILESYSTEM_ISOLATION"}
    seal_id = publish_ntfs(Path(run_root) / "seal", [seal], schema=seal["schema"],
                           key_fields=("run_id",), lineage={"inventory": seal["inventory_sha256"],
                                                            "configuration": seal["configuration_sha256"]})
    return seal_id


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--receipt-template", metavar="FULL_IMPLEMENTATION_COMMIT")
    group.add_argument("--authorization-sha256")
    parser.add_argument("--authorization", type=Path, default=RECOVERY_AUTH_PATH)
    parser.add_argument("--original-authorization", type=Path, default=ORIGINAL_AUTH_PATH)
    args = parser.parse_args()
    config, runtime = effective_config(), runtime_manifest(effective_config())
    if args.receipt_template:
        if _checkout() != args.receipt_template:
            raise PermissionError("receipt template must bind the clean current strategy/iracs commit")
        print(canonical(recovery_receipt_template(config, runtime, args.receipt_template)).decode(), end="")
        return

    commit = _checkout()
    expected_template = recovery_receipt_template(config, runtime, commit)
    for path in (args.authorization, args.original_authorization):
        assert_no_reparse_components(path)
    recovery_path = args.authorization.resolve(strict=True)
    if recovery_path.parent != Path(runtime["authorization_root"]).resolve(strict=True):
        raise PermissionError("recovery receipt must reside in the configured authorization directory")
    receipt_raw = recovery_path.read_bytes()
    receipt = verify_recovery_authorization(receipt_raw, args.authorization_sha256.lower(), expected_template)
    original_receipt_sha = verify_original_receipt(args.original_authorization, config, runtime)
    _runtime_preflight(config, runtime)
    if ntfs_preflight(Path(runtime["artifact_root"]))["filesystem"].upper() != "NTFS":
        raise RuntimeError("recovery requires the approved NTFS artifact root")

    run_root = Path(runtime["artifact_root"]) / "runs" / RUN_ID
    assert_no_reparse_components(run_root)
    checkpoint = open_or_create_recovery_checkpoint(
        run_root, receipt_sha256=args.authorization_sha256.lower(),
        implementation_commit=commit,
        allow_delay5=receipt["delay5_authorization"] == "OWNER_AUTHORIZED")
    observed_inventory = checkpoint["baseline_inventory_sha256"]
    failed = preserve_failed_stage(run_root)
    dates, entries = _manifest(config, runtime)
    quarantine = run_root / "quarantine"
    primary_input_path = _find_pinned_quarantine_file(run_root, "PRIMARY.input.jsonl",
                                                       "729fa37376eee5c2259763e65a9f30c2be0fe87da17c944a56ebfb226e5619b9")
    primary_output_path = _find_pinned_quarantine_file(run_root, "PRIMARY.geometry.jsonl",
                                                        "d5109f7103361599ccda2dd1fc5ab0112f2bf97633931a3761eaab2ac5a51222")
    _inside(primary_input_path, quarantine)
    _inside(primary_output_path, quarantine)
    if primary_input_path.resolve() == primary_output_path.resolve():
        raise ValueError("PRIMARY input and output paths must differ")
    pricer_identity = _pricer_identity(config)
    checked_inputs, primary_output = verify_java_geometry(
        primary_input_path, primary_output_path, dates=dates,
        validate_inputs=lambda rows, date_ids: validate_projection(
            rows, date_ids, contract="PRIMARY",
            pricing_config_identity="sha256:" + config["pricing_config_sha256"].lower()),
        validate_outputs=lambda rows, date_ids: validate_geometry_rows(
            rows, date_ids, contract="PRIMARY",
            config_identity="sha256:" + config["pricing_config_sha256"].lower(),
            pricer_identity=pricer_identity))
    # Ensure the known failed stage is byte-authenticated and preserve it as evidence.
    failed_rows = _verify_failed_stage_rows(
        _read_jsonl(failed["rows"]), dates,
        config_identity="sha256:" + config["pricing_config_sha256"].lower(),
        pricer_identity=pricer_identity)
    original_lineage = _original_lineage(config, runtime, original_receipt_sha,
                                         "PRIMARY", pricer_identity)
    primary_result = recover_primary(run_root, primary_output, dates=dates,
                                     lineage=original_lineage)
    primary_vix_state = vix_availability_from_projection(checked_inputs)
    primary_rows = load_existing_contract(run_root, "PRIMARY", dates)
    primary_rows_flat = [row for day in dates for row in primary_rows[day]]
    print(canonical({"status": "PRIMARY_RECOVERED", "run_id": RUN_ID,
                     "original_inventory_sha256": observed_inventory,
                     "failed_stage_preserved": True,
                     "primary": primary_result,
                     "delay5_authorized": receipt["delay5_authorization"] == "OWNER_AUTHORIZED"}).decode(),
          flush=True)
    if receipt["delay5_authorization"] != "OWNER_AUTHORIZED":
        print("DELAY5 remains pending separate owner authorization; no source files were read.", flush=True)
        return

    # DELAY5 is the only phase that reads historical source files or invokes Java.
    work_root = Path(tempfile.mkdtemp(prefix="pkc-c-s2-recovery-", dir=run_root / "quarantine"))
    try:
        delay_rows, delay_new_dates, vix_state = _execute_delay5(
            config, runtime, run_root, dates, entries, original_receipt_sha,
            pricer_identity, work_root)
    except BaseException:
        # Preserve failed recovery workspace as evidence; never auto-clean/retry.
        raise
    else:
        shutil.rmtree(work_root)
    seal_id = _seal_complete_run(run_root, config, runtime, args.authorization_sha256.lower(),
                                 primary_rows_flat, delay_rows, dates, pricer_identity,
                                 primary_result["recovered_dates"], delay_new_dates,
                                 primary_vix_state, vix_state)
    print(canonical({"status": "SEALED", "run_id": RUN_ID, "seal_identity": seal_id,
                     "geometry_records": len(primary_rows_flat) + len(delay_rows),
                     "dates": len(dates), "contracts": list(CONTRACTS),
                     "original_partial_inventory_sha256": observed_inventory,
                     "primary_pricing_invoked": False, "failed_stage_preserved": True}).decode(),
          flush=True)


if __name__ == "__main__":
    main()
