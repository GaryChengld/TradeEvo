"""Build metadata-only C-S4 bindings from the byte-verified IR010 archive restore."""
import re
from pathlib import Path

from iracs.artifacts import canonical, sha, strict_json
from iracs.calendar import authorized_calendar
from iracs.package_c_evaluator import (CS2_SEAL, IR010_D02_REPORT,
    IR010_INVENTORY_SHA256, IR010_PREDICTION_SEAL)

SCHEMA = "IRACS-PKC-C-S4-INPUT-MANIFEST-0.1"
HEX = re.compile(r"^[0-9a-f]{64}$")


def _identity_dirs(path, kind, expected_schema, inventory, run_root):
    candidates = sorted(p for p in path.iterdir() if p.is_dir() and HEX.fullmatch(p.name))
    if len(candidates) != 1:
        raise ValueError(f"expected one sealed {kind} artifact directory at {path}")
    artifact = candidates[0]
    manifest_path = artifact / "manifest.json"
    records_path = artifact / "records.jsonl"
    manifest_bytes = manifest_path.read_bytes()
    if sha(manifest_bytes) != artifact.name:
        raise ValueError(f"{kind} manifest identity differs from its content-addressed directory")
    manifest = strict_json(manifest_bytes)
    if manifest.get("recordSchema") != expected_schema:
        raise ValueError(f"{kind} manifest record schema differs from frozen adapter")
    for file_path in (manifest_path, records_path):
        relative = file_path.relative_to(run_root).as_posix()
        pinned = inventory["files"].get(relative)
        if type(pinned) is not dict or pinned.get("sha256") != sha(file_path.read_bytes()):
            raise ValueError(f"{kind} artifact file differs from sealed completion inventory")
    return {"root": str(path.resolve()), "identity": artifact.name}


def build(config_path):
    config = strict_json(Path(config_path).read_bytes())
    run_root = Path(config["ir010_run_root"]).resolve(strict=True)
    inventory_path = Path(config["ir010_completion_inventory"]).resolve(strict=True)
    inventory_bytes = inventory_path.read_bytes()
    if sha(inventory_bytes) != IR010_INVENTORY_SHA256:
        raise ValueError("restored completion inventory identity mismatch")
    inventory = strict_json(inventory_bytes)
    dates = authorized_calendar(Path(config["calendar"]))
    if len(dates) != 148:
        raise ValueError("frozen calendar population mismatch")
    conditions, lineage_roots = {}, {}
    for condition, tag in (("PRIMARY", "PRIMARY"), ("DELAY5", "DELAY5")):
        ledger_root = run_root / "ledgers" / tag
        roots = sorted(p for p in ledger_root.iterdir() if p.is_dir() and HEX.fullmatch(p.name))
        if len(roots) != 1:
            raise ValueError(f"expected one sealed {condition} value lineage")
        lineage = roots[0]
        lineage_roots[condition] = lineage.name
        forecast, value = {}, {}
        if sorted(p.name for p in lineage.iterdir() if p.is_dir()) != list(dates):
            raise ValueError(f"{condition} date artifact directories differ from frozen calendar")
        for day in dates:
            folder = lineage / day
            forecast[day] = _identity_dirs(folder / "predictions", "prediction",
                                             "IRACS-PREDICTION-0.1", inventory, run_root)
            value[day] = _identity_dirs(folder / "values", "value",
                                          "IRACS-RISK-VALUES-0.1", inventory, run_root)
        conditions[condition] = {"forecast": forecast, "value": value}
    report_root = run_root / "evaluation"
    report_path = report_root / IR010_D02_REPORT
    report_manifest = report_path / "manifest.json"
    if not report_manifest.is_file() or sha(report_manifest.read_bytes()) != IR010_D02_REPORT:
        raise ValueError("sealed D02 report artifact identity mismatch")
    seal_root = run_root / "prediction-seal"
    seal_manifest = seal_root / IR010_PREDICTION_SEAL / "manifest.json"
    if not seal_manifest.is_file() or sha(seal_manifest.read_bytes()) != IR010_PREDICTION_SEAL:
        raise ValueError("sealed IR010 prediction seal artifact identity mismatch")
    support_named = [name for name in inventory["files"]
                     if any(token in name.lower() for token in ("features", "support", "journal"))]
    manifest = {
        "schema": SCHEMA,
        "status": "BLOCKED_MISSING_SUPPORT_ARTIFACTS" if not support_named else "SEALED_COMPLETE",
        "archiveSha256": config["archive_sha256"],
        "sourceRunRoot": str(run_root),
        "completionInventory": str(inventory_path),
        "inventorySha256": IR010_INVENTORY_SHA256,
        "predictionSeal": IR010_PREDICTION_SEAL,
        "predictionSealRoot": str(seal_root),
        "d02ReportIdentity": IR010_D02_REPORT,
        "reportRoot": str(report_root),
        "cS2Seal": CS2_SEAL,
        "conditions": conditions,
        "supportArtifacts": {"status": "NOT_PRESENT_IN_VERIFIED_ARCHIVE",
            "requiredSchema": "IRACS-FEATURES-0.4", "artifactFileCount": len(support_named),
            "reason": "Archive inventory contains no feature/support/journal artifact paths."},
        "ledgerLineages": lineage_roots,
        "calendar": dates,
    }
    raw = canonical(manifest)
    destination = Path(config["input_manifest"])
    if destination.exists():
        raise FileExistsError(destination)
    destination.write_bytes(raw)
    return {"manifest": str(destination), "manifestSha256": sha(raw),
            "status": manifest["status"], "forecastArtifactCount": 2 * len(dates),
            "valueArtifactCount": 2 * len(dates), "supportArtifactCount": len(support_named),
            "archiveSha256": config["archive_sha256"], "inventorySha256": IR010_INVENTORY_SHA256}


if __name__ == "__main__":
    import argparse, json
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True)
    args = parser.parse_args()
    print(json.dumps(build(args.config), sort_keys=True, separators=(",", ":")))
