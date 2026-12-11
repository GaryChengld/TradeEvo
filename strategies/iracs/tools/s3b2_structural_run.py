"""IR011-S3-B2 formal structural inspection entry point (Linux, WSL2, native ext4 staging).

1. The trusted launcher validates the STRUCTURAL_INSPECTION_RECEIPT against identities supplied from the trusted
   registration and owner-authorization records (never from the receipt itself).
2. It copies EXACTLY the manifest-listed files from the real artifact base to ext4, verifying size and SHA-256
   of each. Value files, the rest of evaluation/, DELAY5 and every unlisted file are never copied.
3. It applies Landlock (read access to those staged files only, writes to the output folder only) and seccomp.
4. Inside the confinement it runs the field-projected structural inspection and the restricted D02 guard reader.

Usage (WSL): python3 s3b2_structural_run.py REAL_BASE MANIFEST RECEIPT EXPECTED STAGE OUT
Historical census execution is not reachable from here.
"""
from __future__ import annotations

import json
import shutil
import sys
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "strategies/iracs/src/python")]

from iracs import sandbox  # noqa: E402
from iracs.s3_broker import Broker  # noqa: E402
from iracs.s3_guard_reader import read_guard_statuses  # noqa: E402
from iracs.s3_receipts import STRUCTURAL, validate_receipt  # noqa: E402
from iracs.s3_structural import inspect_structure  # noqa: E402


def main(real_base: str, manifest_path: str, receipt_path: str, expected_path: str, stage: str, out: str) -> dict:
    manifest = json.loads(Path(manifest_path).read_bytes())
    receipt = json.loads(Path(receipt_path).read_bytes())
    expected = json.loads(Path(expected_path).read_bytes())
    grants = validate_receipt(receipt, STRUCTURAL, expected)
    if receipt["bindings"]["artifact_manifest_sha256"] != manifest["manifest_sha256"]:
        raise SystemExit("STOP: receipt manifest identity differs from the manifest")
    base, staged_root = Path(real_base), Path(stage)
    outdir = Path(out)
    outdir.mkdir(parents=True, exist_ok=True)
    granted, staged_bytes, per_kind = [], 0, {}
    for kind, files in manifest["inventory"].items():
        root_rel = manifest["roots"][kind]
        for rel, meta in files.items():
            src, dst = base / root_rel / rel, staged_root / root_rel / rel
            data = src.read_bytes()
            if len(data) != meta["bytes"] or sha256(data).hexdigest() != meta["sha256"]:
                raise SystemExit(f"STOP: artifact identity mismatch for {kind}/{rel}")
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(data)
            granted.append(str(dst))
            staged_bytes += len(data)
            per_kind[kind] = per_kind.get(kind, 0) + 1
    sandbox.restrict(granted, str(outdir))  # confinement starts here; the launcher reads nothing further
    broker = Broker(staged_root, manifest, grants)
    report = inspect_structure(broker)
    guard = read_guard_statuses(staged_root / manifest["roots"]["guard"])
    result = {"schema": "IRACS-IR011-S3-B2-STRUCTURAL-INSPECTION-RESULT-0.1", "manifest_sha256": manifest["manifest_sha256"],
              "receipt_identity_sha256": receipt["receipt_identity_sha256"], "staged": {"files": len(granted), "bytes": staged_bytes, "by_kind": per_kind},
              "inspection": report, "guard": guard, "access_log_entries": len(broker.access_log),
              "access_log_kinds": sorted({e["kind"] for e in broker.access_log}), "value_files_staged": 0}
    (outdir / "inspection-result.json").write_bytes(json.dumps(result, sort_keys=True, indent=1).encode() + b"\n")
    return {"findings": report["findings"], "files": len(granted)}


if __name__ == "__main__":
    print(json.dumps(main(*sys.argv[1:7])))
