"""IR011-S3-B2 structural preparation: build the real artifact manifest from sealed metadata only.

Reads only: the two sealed completion inventories (hash-pinned), the sealed C-S4 PRIMARY input manifest
(hash-pinned) and the registered calendar. Uses os.stat for existence and size. It never opens a records file,
an evaluation artifact or anything under DELAY5, and it hashes no value file (D10).
Usage: python s3b2_build_manifest.py OUTPUT.json
"""
import hashlib
import json
import os
import re
import sys
from pathlib import Path

BASE = Path(r"C:\Workspaces\sharedData\IRACS")
PINS = {  # independently registered identities (authorization PKC-C-S4-PRIMARY-001 and the frozen configuration)
    "ir010_inventory": ("inputs/IR010-001/completion-inventory.json", "71971ce39c92a4f8f8a5ef70cb3f8985e16d7ef3dcf8d86c24fbac3b9e2c7c8f"),
    "ir009_inventory": ("inputs/IR009-S01-001/completion-inventory.json", "97f87247b914bbfaabb77034ce369d896d4837a31be77199820c62e0455aed78"),
    "s4_input_manifest": ("inputs/PKC-C-S4-PRIMARY-001/input-manifest.json", "15e7058748208e07783bf9e72a3da28d7b6408701763a4fa67eb011bd254b791"),
}
CALENDAR_SHA = "f3744cefd4e64643c9729ce58dd0df54da84062cc8e4fbbe4306436a3f830e75"
HEX = re.compile(r"^[0-9a-f]{64}$")
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def read_pinned(key):
    rel, pin = PINS[key]
    raw = (BASE / rel).read_bytes()
    if hashlib.sha256(raw).hexdigest() != pin:
        raise SystemExit(f"STOP: {key} identity mismatch")
    return json.loads(raw)


def main(out):
    cal_path = Path(__file__).resolve().parents[1] / "config" / "authorized-calendar.json"
    cal_raw = cal_path.read_bytes()
    if hashlib.sha256(cal_raw).hexdigest() != CALENDAR_SHA:
        raise SystemExit("STOP: calendar identity mismatch")
    calendar = json.loads(cal_raw)["dates"]
    inv10, inv9, s4 = read_pinned("ir010_inventory")["files"], read_pinned("ir009_inventory")["files"], read_pinned("s4_input_manifest")
    prim = s4["conditions"]["PRIMARY"]
    findings, entries = [], {"forecast": {}, "support": {}, "value": {}}
    roots = {"forecast": "inputs/IR010-001", "value": "inputs/IR010-001", "support": "inputs/IR009-S01-001/run"}
    invs = {"forecast": inv10, "value": inv10, "support": inv9}
    if s4["calendar"] != calendar:
        findings.append("S4 input manifest calendar differs from the registered calendar")
    for kind in ("forecast", "support", "value"):
        for day in calendar:
            e = prim[kind].get(day)
            if not e or not HEX.fullmatch(e.get("identity", "")):
                findings.append(f"{kind} {day}: no sealed identity")
                continue
            root = Path(e["root"])
            rel_root = os.path.relpath(root, BASE / roots[kind] / "..") if False else None
            # the sealed root must lie in the pinned run root; recompute the inventory-relative prefix from it
            run_root = (BASE / roots[kind]).resolve()
            try:
                rel_prefix = root.resolve().relative_to(run_root).as_posix()
            except ValueError:
                findings.append(f"{kind} {day}: sealed root escapes the pinned run root")
                continue
            if ".." in rel_prefix.split("/") or not DATE.fullmatch(day) or day not in rel_prefix:
                findings.append(f"{kind} {day}: unexpected sealed root layout")
                continue
            files = {}
            for role, name in (("manifest", "manifest.json"), ("records", "records.jsonl")):
                rel = f"{rel_prefix}/{e['identity']}/{name}"
                meta = invs[kind].get(rel)
                if meta is None:
                    findings.append(f"{kind} {day}: {name} absent from the sealed inventory")
                    continue
                path = root / e["identity"] / name
                st = os.stat(path)
                if st.st_size != meta["bytes"]:
                    findings.append(f"{kind} {day}: {name} size differs from the sealed inventory")
                if os.path.islink(path):
                    findings.append(f"{kind} {day}: {name} is a symbolic link")
                files[role] = {"path": rel, "bytes": meta["bytes"], "sha256": meta["sha256"]}
            if len(files) == 2:
                if files["manifest"]["sha256"] != e["identity"]:
                    findings.append(f"{kind} {day}: manifest hash differs from the directory identity")
                entries[kind][day] = {"identity": e["identity"], "files": files}
    ids = [v["identity"] for k in entries for v in entries[k].values()]
    if len(set(ids)) != len(ids):
        findings.append("duplicate artifact identities across dates or kinds")
    manifest = {
        "schema": "IRACS-IR011-S3-ARTIFACT-MANIFEST-0.2", "kind": "STRUCTURAL_AND_CENSUS_INPUT_MANIFEST",
        "roots": {k: v for k, v in roots.items()}, "base_root_policy": "relative to the artifact base root; absolute roots are refused",
        "pins": {k: {"relative_path": PINS[k][0], "sha256": PINS[k][1]} for k in PINS},
        "calendar_sha256": CALENDAR_SHA, "calendar_dates": len(calendar),
        "primary_condition_only": True, "denied": ["evaluation", "DELAY5", "OPEN", "DECIDE", "RELEASE", "SEAL"],
        "counts": {k: len(v) for k, v in entries.items()},
        "artifacts": entries,
        "value_files": "IDENTITY_AND_SIZE_FROM_SEALED_INVENTORY_ONLY_NOT_OPENED_NOT_HASHED",
        "geometry": "NOT_IN_THIS_MANIFEST_C_S2_PRIMARY_GEOMETRY_IS_A_SEPARATE_RUN_AND_IS_ADDED_AT_THE_RECEIPT_STAGE",
        "value_contract": None, "exact_quantile_capability": None,
        "declarations_note": "value_contract and exact_quantile_capability are declared only from authorized schema evidence (structural receipt)",
        "findings": findings}
    body = json.dumps(manifest, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode() + b"\n"
    manifest_sha = hashlib.sha256(body).hexdigest()
    Path(out).write_bytes(json.dumps(manifest, sort_keys=True, indent=1).encode() + b"\n")
    print(json.dumps({"counts": manifest["counts"], "findings": findings, "canonical_sha256": manifest_sha}, indent=1))


if __name__ == "__main__":
    main(sys.argv[1])
