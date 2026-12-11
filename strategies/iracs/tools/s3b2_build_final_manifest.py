"""IR011-S3-B2: assemble the final structural broker manifest from sealed metadata (no record content opened).

Inputs: candidate manifest, derived geometry inventory, the sealed IR009/IR010 completion inventories (pinned) and the
declarations file. Control files are the ledger phase records of the PRIMARY condition; the guard files are the
registered D02 report pair plus the sealed IR010 inventory used to authenticate them.
Usage: python s3b2_build_final_manifest.py CANDIDATE GEOMETRY DECLARATIONS OUT
"""
import hashlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "python"))
from iracs.s3_structural import build_broker_manifest  # noqa: E402
from iracs.s3_guard_reader import D02_IDENTITY, INVENTORY_SHA256  # noqa: E402

BASE = Path(r"C:\Workspaces\sharedData\IRACS")


def main(candidate_path, geometry_path, decl_path, out):
    candidate = json.loads(Path(candidate_path).read_bytes())
    geometry = json.loads(Path(geometry_path).read_bytes())
    decl = json.loads(Path(decl_path).read_bytes())
    inv10_raw = (BASE / "inputs/IR010-001/completion-inventory.json").read_bytes()
    inv9_raw = (BASE / "inputs/IR009-S01-001/completion-inventory.json").read_bytes()
    if hashlib.sha256(inv10_raw).hexdigest() != INVENTORY_SHA256 or hashlib.sha256(inv9_raw).hexdigest() != candidate["pins"]["ir009_inventory"]["sha256"]:
        raise SystemExit("STOP: sealed inventory identity mismatch")
    inv10, inv9 = json.loads(inv10_raw)["files"], json.loads(inv9_raw)["files"]
    cal = set(candidate["artifacts"]["forecast"])
    control = {"files": {}}
    pat10 = re.compile(r"^ledgers/PRIMARY/[0-9a-f]{64}/(\d{4}-\d{2}-\d{2})/(OPEN|DECIDE|RELEASE)/[0-9a-f]{64}/records\.jsonl$")
    pat9 = re.compile(r"^journal/[0-9a-f]{64}/(\d{4}-\d{2}-\d{2})/(OPEN|DECIDE|RELEASE|SEAL)/[0-9a-f]{64}/records\.jsonl$")
    for prefix, inv, pat in (("IR010-001/", inv10, pat10), ("IR009-S01-001/run/", inv9, pat9)):
        for rel, meta in inv.items():
            m = pat.match(rel)
            if m and m.group(1) in cal:
                control["files"][prefix + rel] = {"sha256": meta["sha256"], "bytes": meta["bytes"], "day": m.group(1), "role": "records"}
    guard = {"files": {}}
    for name in ("manifest.json", "records.jsonl"):
        rel = f"evaluation/{D02_IDENTITY}/{name}"
        guard["files"][rel] = {"sha256": inv10[rel]["sha256"], "bytes": inv10[rel]["bytes"], "role": "manifest" if name == "manifest.json" else "records"}
    guard["files"]["completion-inventory.json"] = {"sha256": INVENTORY_SHA256, "bytes": len(inv10_raw), "role": "inventory"}
    manifest = build_broker_manifest(candidate, geometry, control, guard, decl)
    Path(out).write_bytes(json.dumps(manifest, sort_keys=True, indent=1).encode() + b"\n")
    print(json.dumps({"manifest_sha256": manifest["manifest_sha256"], "control_files": len(control["files"]),
                      "inventory": {k: len(v) for k, v in manifest["inventory"].items()}}))


if __name__ == "__main__":
    main(*sys.argv[1:5])
