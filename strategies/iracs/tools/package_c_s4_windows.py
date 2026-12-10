"""Owner-gated frozen C-S4 evaluator and sealed publication; never scores before receipt validation."""
import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

from iracs.artifacts import canonical, sha, strict_json
from iracs.calendar import authorized_calendar
from iracs.package_c_evaluator import (BUNDLE_SCHEMA, CS2_SEAL, IR010_D02_REPORT,
    IR010_INVENTORY_SHA256, IR010_PREDICTION_SEAL, RESULT_SCHEMA,
    evaluate_package_c, load_cs2_geometry, load_ir010_official_p90,
    load_ir010_source_bundle)
from iracs.windows_runtime import (ntfs_preflight, ntfs_publication_inventory,
                                   ntfs_inventory, publish_ntfs)
from package_c_s2_seal_windows import _snapshot_without_seal, _state_without_seal

AUTH_SCHEMA = "IRACS-PKC-C-S4-OWNER-AUTHORIZATION-0.1"
INPUT_SCHEMA = "IRACS-PKC-C-S4-INPUT-MANIFEST-0.1"
SEAL_SCHEMA = "IRACS-PKC-C-S4-FINAL-SEAL-0.1"


def _git(*args):
    return subprocess.check_output(["git", *args], text=True).strip()


def _authorize(config_path, receipt_path, manifest_path, expected_receipt_sha):
    config_bytes, receipt_bytes, manifest_bytes = (Path(config_path).read_bytes(),
        Path(receipt_path).read_bytes(), Path(manifest_path).read_bytes())
    if sha(receipt_bytes) != expected_receipt_sha:
        raise PermissionError("owner authorization receipt SHA-256 mismatch")
    config, receipt, manifest = (strict_json(config_bytes), strict_json(receipt_bytes),
                                 strict_json(manifest_bytes))
    if config.get("schema") != "IRACS-PKC-C-S4-CONFIG-0.1" or config.get("status") != "FROZEN_CONFIGURATION_OWNER_AUTHORIZATION_REQUIRED":
        raise ValueError("C-S4 configuration identity or status mismatch")
    if receipt.get("schema") != AUTH_SCHEMA or receipt.get("status") != "OWNER_AUTHORIZED":
        raise PermissionError("C-S4 owner receipt is not explicitly authorized")
    if (not receipt.get("owner_identity") or not receipt.get("authorized_at_utc") or
        receipt.get("authorized_branch") != "strategy/iracs" or
        receipt.get("implementation_commit") != _git("rev-parse", "HEAD") or
        _git("branch", "--show-current") != "strategy/iracs" or _git("status", "--porcelain")):
        raise PermissionError("receipt owner, branch, clean implementation commit, or time binding failed")
    if (receipt.get("configuration_sha256") != sha(config_bytes) or
        receipt.get("input_manifest_sha256") != sha(manifest_bytes) or
        receipt.get("ir010_prediction_seal") != IR010_PREDICTION_SEAL or
        receipt.get("ir010_inventory_sha256") != IR010_INVENTORY_SHA256 or
        receipt.get("ir010_d02_report") != IR010_D02_REPORT or
        receipt.get("c_s2_seal") != CS2_SEAL):
        raise PermissionError("receipt does not bind the frozen configuration, input manifest, and artifact seals")
    if (manifest.get("schema") != INPUT_SCHEMA or manifest.get("predictionSeal") != IR010_PREDICTION_SEAL or
        manifest.get("cS2Seal") != CS2_SEAL or manifest.get("d02ReportIdentity") != IR010_D02_REPORT or
        manifest.get("inventorySha256") != IR010_INVENTORY_SHA256):
        raise ValueError("input manifest seal identity mismatch")
    return config, receipt, manifest


def run(config_path, receipt_path, manifest_path, expected_receipt_sha):
    config, receipt, manifest = _authorize(config_path, receipt_path, manifest_path, expected_receipt_sha)
    if sys.platform != "win32" or sys.version_info[:2] != (3, 12) or sys.prefix == sys.base_prefix:
        raise RuntimeError("C-S4 requires native Windows Python 3.12 in the approved venv")
    root = Path(config["ir010_run_root"]).resolve()
    inventory_path = Path(config["ir010_completion_inventory"]).resolve()
    if Path(manifest["sourceRunRoot"]).resolve() != root or Path(manifest["completionInventory"]).resolve() != inventory_path:
        raise ValueError("input manifest paths differ from the frozen configured roots")
    dates = authorized_calendar(Path(config["calendar"]))
    if (sha(Path(config["calendar"]).read_bytes()) != config["calendar_sha256"] or
        config["c_s2_configuration_sha256"] != "932458277ec0ab178bdc57680235cbc46d5dcce2e34372d643bf443cfe3815ce"):
        raise ValueError("frozen calendar or C-S2 configuration digest mismatch")
    if len(dates) != 148 or set(manifest["conditions"]) != {"PRIMARY", "DELAY5"}:
        raise ValueError("input manifest calendar or condition set is incomplete")
    bundles = {}
    for condition in ("PRIMARY", "DELAY5"):
        references = manifest["conditions"][condition]
        p90 = load_ir010_official_p90(manifest["reportRoot"], condition=f"{condition}_1.00")
        bundles[condition] = load_ir010_source_bundle(
            prediction_artifacts=references["forecast"], value_artifacts=references["value"],
            support_artifacts=references["support"], source_run_root=root,
            inventory_path=inventory_path, condition=condition, dates=dates,
            official_p90_calibration=p90)
    cs2_root = Path(config["c_s2_root"])
    geometry = {condition: load_cs2_geometry(cs2_root, contract=condition)
                for condition in ("PRIMARY", "DELAY5")}
    output = Path(config["output_root"])
    preflight = ntfs_preflight(output, create=True)
    if ntfs_inventory(output) != {"directories": [], "files": {}}:
        raise FileExistsError("C-S4 output root is not empty; refusing append or overwrite")
    result = evaluate_package_c(bundles, geometry, draws=10_000)
    result.update({"runId": config["run_id"], "ownerAuthorizationSha256": expected_receipt_sha,
                   "implementationCommit": receipt["implementation_commit"],
                   "runtimeMode": preflight["runtimeMode"], "syntheticOnly": False})
    result_id = publish_ntfs(output / "result", [result], schema=RESULT_SCHEMA,
        key_fields=("runId",), lineage={"runId": config["run_id"], "predictionSeal": IR010_PREDICTION_SEAL,
        "cS2Seal": CS2_SEAL, "authorization": expected_receipt_sha})
    (output / "seal").mkdir(exist_ok=True)
    state = ntfs_publication_inventory(output)
    snapshot = _snapshot_without_seal(state["filesystem"])
    state = _state_without_seal(state)
    seal = {"schema": SEAL_SCHEMA, "runId": config["run_id"], "resultArtifactIdentity": result_id,
            "resultSha256": sha(canonical(result)), "predictionSeal": IR010_PREDICTION_SEAL,
            "cS2Seal": CS2_SEAL, "authorizationSha256": expected_receipt_sha,
            "inventory": snapshot, "inventorySha256": sha(canonical(snapshot)),
            "publicationState": state, "publicationStateSha256": sha(canonical(state))}
    seal_id = publish_ntfs(output / "seal", [seal], schema=SEAL_SCHEMA,
        key_fields=("runId",), lineage={"result": result_id, "inventory": seal["inventorySha256"]})
    return {"result": result_id, "seal": seal_id, "runtimeMode": preflight["runtimeMode"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True)
    parser.add_argument("--authorization", required=True)
    parser.add_argument("--input-manifest", required=True)
    parser.add_argument("--authorization-sha256", required=True)
    args = parser.parse_args()
    print(run(args.config, args.authorization, args.input_manifest, args.authorization_sha256))

if __name__ == "__main__":
    main()
