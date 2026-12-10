"""Owner-gated frozen C-S4 evaluator and sealed publication; never scores before receipt validation."""
import argparse
import json
import subprocess
import sys
from pathlib import Path

REPO_IRACS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_IRACS / "src/python"))
sys.path.insert(0, str(REPO_IRACS / "tools"))

from iracs.artifacts import canonical, sha, strict_json
from iracs.calendar import authorized_calendar
from iracs.package_c_evaluator import (BUNDLE_SCHEMA, CS2_SEAL, IR010_D02_REPORT,
    IR010_INVENTORY_SHA256, IR010_PREDICTION_SEAL, RESULT_SCHEMA,
    evaluate_package_c, load_cs2_geometry, load_ir010_official_p90,
    load_ir010_source_bundle)
from iracs.windows_runtime import (ntfs_preflight, ntfs_publication_inventory,
                                   ntfs_inventory, publish_ntfs, read_ntfs_verified)
from package_c_s2_seal_windows import _snapshot_without_seal, _state_without_seal

AUTH_SCHEMA = "IRACS-PKC-C-S4-OWNER-AUTHORIZATION-0.1"
INPUT_SCHEMA = "IRACS-PKC-C-S4-INPUT-MANIFEST-0.1"
SEAL_SCHEMA = "IRACS-PKC-C-S4-FINAL-SEAL-0.1"


def _git(*args):
    return subprocess.check_output(["git", *args], text=True).strip()


def _verify_frozen_identities(config):
    frozen = {
        "specification.md": "8045b0b5e24230270169ce138682e4b01158947de2a0cc639f601aedc0a90342",
        "amendment-001.md": "1b6e50e0abff6484780c5a78f1e246c79f6c34aef811c2637ebf87aefe2e06a2",
        "amendment-002.md": "a285773d29e3da06dabc8c778fab10b38dda3dfcfff2ce2ce1c42cfb1932be04",
        "geometry-and-pricing-design.md": "4dad8f4ea3916e903eb489d55badc97cfcc07db1319265c80f9ed090a738ff51",
        "validation-design.md": "b054affa09615cccf88bafd9f02f375fbb36adeff233afbb524b38da53e7a950",
    }
    if config.get("frozen_design_sha256") != frozen:
        raise ValueError("C-S4 config does not carry all accepted frozen design identities")
    if (config.get("archive_sha256") != "3bf12dceff42e2116dcf97c0bf5c6d3c3b93c380b87c6e5cb4ea869543db7aac" or
        not config.get("input_manifest_sha256") or
        config.get("ir010_inventory_sha256") != IR010_INVENTORY_SHA256 or
        config.get("ir010_prediction_seal") != IR010_PREDICTION_SEAL or
        config.get("ir010_d02_report") != IR010_D02_REPORT or
        config.get("c_s2_seal") != CS2_SEAL):
        raise ValueError("C-S4 config artifact identity differs from the accepted sealed inputs")
    if (config.get("python") != r"C:\Workspaces\sharedData\IRACS\venvs\pkc-c-s2\Scripts\python.exe" or
        config.get("pythonpath") != ["strategies/iracs/src/python", "strategies/iracs/tools"] or
        config.get("calendar") != "strategies/iracs/config/authorized-calendar.json"):
        raise ValueError("C-S4 Python or module search path differs from the approved runtime")
    for name, expected in config["frozen_design_sha256"].items():
        observed = sha((REPO_IRACS / "research/PKC-package-c-research-design" / name).read_bytes())
        if observed != expected:
            raise ValueError(f"frozen design identity mismatch: {name}")
    if sha((REPO_IRACS / "config/authorized-calendar.json").read_bytes()) != config["calendar_sha256"]:
        raise ValueError("authorized calendar identity mismatch")
    if sha((REPO_IRACS / "config/package-c-s2.json").read_bytes()) != config["c_s2_configuration_sha256"]:
        raise ValueError("C-S2 configuration identity mismatch")


def verify_published_seal(output_root, seal_identity, config):
    """Read-only result and NTFS publication verification for a C-S4 final seal."""
    root = Path(output_root).resolve(strict=True)
    _seal_manifest, seals = read_ntfs_verified(root / "seal", seal_identity,
                                               SEAL_SCHEMA, key_fields=("runId",))
    if len(seals) != 1:
        raise ValueError("C-S4 seal must contain exactly one record")
    seal = seals[0]
    result_manifest, results = read_ntfs_verified(root / "result", seal["resultArtifactIdentity"],
        RESULT_SCHEMA, key_fields=("runId",))
    if len(results) != 1:
        raise ValueError("C-S4 sealed result must contain exactly one record")
    result = results[0]
    synthetic_test = seal.get("syntheticTest") is True
    if (seal.get("syntheticTest") not in (True, False) or
        seal.get("runId") != config["run_id"] or result.get("runId") != config["run_id"] or
        sha(canonical(result)) != seal.get("resultSha256") or
        result.get("predictionSeal") != IR010_PREDICTION_SEAL or
        result.get("cS2Seal") != CS2_SEAL or result.get("syntheticOnly") is not synthetic_test or
        seal.get("predictionSeal") != IR010_PREDICTION_SEAL or seal.get("cS2Seal") != CS2_SEAL or
        seal.get("authorizationSha256") != result.get("ownerAuthorizationSha256") or
        result_manifest.get("lineage", {}).get("predictionSeal") != IR010_PREDICTION_SEAL or
        result_manifest.get("lineage", {}).get("cS2Seal") != CS2_SEAL):
        raise ValueError("C-S4 result or sealed lineage identity mismatch")
    observed = ntfs_publication_inventory(root)
    snapshot = _snapshot_without_seal(observed["filesystem"])
    state = _state_without_seal(observed)
    if (snapshot != seal.get("inventory") or state != seal.get("publicationState") or
        sha(canonical(snapshot)) != seal.get("inventorySha256") or
        sha(canonical(state)) != seal.get("publicationStateSha256")):
        raise ValueError("C-S4 publication inventory differs from final seal")
    return {"verified": True, "seal": seal_identity,
            "result": seal["resultArtifactIdentity"], "runId": seal["runId"],
            "syntheticTest": synthetic_test}


def _authorize(config_path, receipt_path, manifest_path, expected_receipt_sha):
    config_bytes, receipt_bytes, manifest_bytes = (Path(config_path).read_bytes(),
        Path(receipt_path).read_bytes(), Path(manifest_path).read_bytes())
    if sha(receipt_bytes) != expected_receipt_sha:
        raise PermissionError("owner authorization receipt SHA-256 mismatch")
    config, receipt, manifest = (strict_json(config_bytes), strict_json(receipt_bytes),
                                 strict_json(manifest_bytes))
    if config.get("schema") != "IRACS-PKC-C-S4-CONFIG-0.1" or config.get("status") != "FROZEN_CONFIGURATION_OWNER_AUTHORIZATION_REQUIRED":
        raise ValueError("C-S4 configuration identity or status mismatch")
    _verify_frozen_identities(config)
    if Path(manifest_path).resolve() != Path(config["input_manifest"]).resolve():
        raise ValueError("input manifest path differs from the frozen configuration")
    if sha(manifest_bytes) != config.get("input_manifest_sha256"):
        raise ValueError("input manifest bytes differ from the frozen configuration identity")
    if receipt.get("schema") != AUTH_SCHEMA or receipt.get("status") != "OWNER_AUTHORIZED":
        raise PermissionError("C-S4 owner receipt is not explicitly authorized")
    if (not receipt.get("owner_identity") or not receipt.get("authorized_at_utc") or
        receipt.get("authorized_branch") != "strategy/iracs" or
        receipt.get("implementation_commit") != _git("rev-parse", "HEAD") or
        _git("rev-parse", "--abbrev-ref", "HEAD") != "strategy/iracs" or _git("status", "--porcelain")):
        raise PermissionError("receipt owner, branch, clean implementation commit, or time binding failed")
    if (receipt.get("configuration_sha256") != sha(config_bytes) or
        receipt.get("input_manifest_sha256") != sha(manifest_bytes) or
        receipt.get("ir010_prediction_seal") != IR010_PREDICTION_SEAL or
        receipt.get("ir010_inventory_sha256") != IR010_INVENTORY_SHA256 or
        receipt.get("ir010_d02_report") != IR010_D02_REPORT or
        receipt.get("c_s2_seal") != CS2_SEAL):
        raise PermissionError("receipt does not bind the frozen configuration, input manifest, and artifact seals")
    if (manifest.get("schema") != INPUT_SCHEMA or manifest.get("status") != "SEALED_COMPLETE" or
        manifest.get("archiveSha256") != config.get("archive_sha256") or
        manifest.get("predictionSeal") != IR010_PREDICTION_SEAL or
        manifest.get("cS2Seal") != CS2_SEAL or manifest.get("d02ReportIdentity") != IR010_D02_REPORT or
        manifest.get("inventorySha256") != IR010_INVENTORY_SHA256):
        raise ValueError("input manifest seal identity mismatch")
    frozen_dates = authorized_calendar(REPO_IRACS / "config/authorized-calendar.json")
    if set(manifest.get("conditions", {})) != {"PRIMARY", "DELAY5"}:
        raise ValueError("input manifest condition set is incomplete")
    for condition in ("PRIMARY", "DELAY5"):
        refs = manifest["conditions"][condition]
        if type(refs) is not dict or set(refs) != {"forecast", "value", "support"}:
            raise ValueError("input manifest artifact categories are incomplete")
        for kind, by_date in refs.items():
            if type(by_date) is not dict or set(by_date) != set(frozen_dates):
                raise ValueError(f"input manifest {condition} {kind} does not cover the frozen calendar")
            for entry in by_date.values():
                if (type(entry) is not dict or set(entry) != {"root", "identity"} or
                    not isinstance(entry["root"], str) or len(entry["identity"]) != 64 or
                    any(ch not in "0123456789abcdef" for ch in entry["identity"])):
                    raise ValueError("input manifest contains a malformed artifact reference")
    return config, receipt, manifest


def run(config_path, receipt_path, manifest_path, expected_receipt_sha):
    config, receipt, manifest = _authorize(config_path, receipt_path, manifest_path, expected_receipt_sha)
    if (sys.platform != "win32" or sys.version_info[:2] != (3, 12) or sys.prefix == sys.base_prefix or
        Path(sys.executable).resolve() != Path(config["python"]).resolve()):
        raise RuntimeError("C-S4 requires native Windows Python 3.12 in the approved venv")
    root = Path(config["ir010_run_root"]).resolve()
    inventory_path = Path(config["ir010_completion_inventory"]).resolve()
    if Path(manifest["sourceRunRoot"]).resolve() != root or Path(manifest["completionInventory"]).resolve() != inventory_path:
        raise ValueError("input manifest paths differ from the frozen configured roots")
    dates = authorized_calendar(REPO_IRACS / "config/authorized-calendar.json")
    _verify_frozen_identities(config)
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
    return _publish_and_seal(output, result, config, expected_receipt_sha,
                             receipt["implementation_commit"], preflight, synthetic=False)


def _publish_and_seal(output, result, config, authorization_sha, implementation_commit,
                      preflight, *, synthetic):
    result.update({"runId": config["run_id"], "ownerAuthorizationSha256": authorization_sha,
                   "implementationCommit": implementation_commit,
                   "runtimeMode": preflight["runtimeMode"], "syntheticOnly": synthetic})
    result_id = publish_ntfs(output / "result", [result], schema=RESULT_SCHEMA,
        key_fields=("runId",), lineage={"runId": config["run_id"], "predictionSeal": IR010_PREDICTION_SEAL,
        "cS2Seal": CS2_SEAL, "authorization": authorization_sha})
    (output / "seal").mkdir(exist_ok=True)
    state = ntfs_publication_inventory(output)
    snapshot = _snapshot_without_seal(state["filesystem"])
    state = _state_without_seal(state)
    seal = {"schema": SEAL_SCHEMA, "runId": config["run_id"], "resultArtifactIdentity": result_id,
            "resultSha256": sha(canonical(result)), "predictionSeal": IR010_PREDICTION_SEAL,
            "cS2Seal": CS2_SEAL, "authorizationSha256": authorization_sha,
            "syntheticTest": synthetic,
            "inventory": snapshot, "inventorySha256": sha(canonical(snapshot)),
            "publicationState": state, "publicationStateSha256": sha(canonical(state))}
    seal_id = publish_ntfs(output / "seal", [seal], schema=SEAL_SCHEMA,
        key_fields=("runId",), lineage={"result": result_id, "inventory": seal["inventorySha256"]})
    verified = verify_published_seal(output, seal_id, config)
    return {"result": result_id, "seal": seal_id, "runtimeMode": preflight["runtimeMode"],
            "verification": verified}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True)
    parser.add_argument("--authorization")
    parser.add_argument("--input-manifest")
    parser.add_argument("--authorization-sha256")
    parser.add_argument("--verify-only", action="store_true")
    parser.add_argument("--seal-identity")
    args = parser.parse_args()
    if args.verify_only:
        if not args.seal_identity:
            parser.error("--verify-only requires --seal-identity")
        config = strict_json(Path(args.config).read_bytes())
        _verify_frozen_identities(config)
        if (sys.platform != "win32" or sys.version_info[:2] != (3, 12) or sys.prefix == sys.base_prefix or
            Path(sys.executable).resolve() != Path(config["python"]).resolve()):
            raise RuntimeError("C-S4 verification requires native Windows Python 3.12 in the approved venv")
        print(json.dumps(verify_published_seal(config["output_root"], args.seal_identity, config),
                         sort_keys=True, separators=(",", ":")))
        return
    if not args.authorization or not args.input_manifest or not args.authorization_sha256:
        parser.error("execution requires --authorization, --input-manifest, and --authorization-sha256")
    if args.seal_identity:
        parser.error("--seal-identity requires --verify-only")
    print(json.dumps(run(args.config, args.authorization, args.input_manifest,
                         args.authorization_sha256), sort_keys=True, separators=(",", ":")))

if __name__ == "__main__":
    main()
