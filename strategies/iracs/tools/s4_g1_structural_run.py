"""IR011-S4 G1 structural inspection of the registered outcome (value-ledger) records. Linux, WSL2, native ext4 staging.

1. The trusted launcher validates the G1 receipt against identities supplied from the trusted records (never from the receipt).
2. Git gate: the committed implementation is exactly the receipt-bound commit, and the receipt, manifest and entered-key list are tracked,
   unmodified and already reachable from the pushed remote branch, so registration provably precedes the first outcome access.
3. It copies EXACTLY the manifest-listed value records files to ext4, verifying size and SHA-256 (nothing else is copied).
4. It applies Landlock (read access to those staged files only, writes to the output folder only) and seccomp.
5. Inside the confinement it runs the whitelisted structural inspection. The evaluator, outcome classifier and scoring runner are
   never imported; the report records which of those modules are loaded (must be none).

Usage (WSL): python3 s4_g1_structural_run.py REAL_BASE MANIFEST RECEIPT EXPECTED ENTERED_KEYS STAGE OUT
"""
from __future__ import annotations

import json
import subprocess
import sys
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "strategies/iracs/src/python")]

from iracs import sandbox  # noqa: E402
from iracs.s4_outcome_structure import inspect_outcome_structure  # noqa: E402
from iracs.s4_receipts import validate_g1_receipt  # noqa: E402

FORBIDDEN_MODULES = ("iracs.seqdecision_evaluation", "iracs.seqdecision_engine", "iracs.s4_runner", "iracs.s4_scoring")


def canonical(value) -> bytes:
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n").encode("utf-8")


def manifest_identity(manifest: dict) -> str:
    return sha256(canonical({k: v for k, v in manifest.items() if k != "manifest_sha256"})).hexdigest()


def git(*args: str) -> str:
    return subprocess.run(["git", "-c", "safe.directory=*", "-c", "core.autocrlf=true", "-C", str(ROOT), *args],
                          capture_output=True, text=True, check=True).stdout.strip()


def git_gate(receipt: dict, paths: list[str], remote_ref: str) -> dict:
    """Registration must precede access: committed code unchanged since the bound commit, registration files committed and pushed."""
    bound = receipt["bindings"]["implementation_commit"]
    code = ["strategies/iracs/src", "strategies/iracs/tools"]
    if git("status", "--porcelain", "--", *code, *paths):
        raise SystemExit("STOP: implementation or registration files differ from the committed state")
    if git("diff", "--name-only", bound, "HEAD", "--", *code):
        raise SystemExit("STOP: implementation changed after the receipt-bound commit")
    for p in paths:
        git("ls-files", "--error-unmatch", p)
    head = git("rev-parse", "HEAD")
    subprocess.run(["git", "-c", "safe.directory=*", "-C", str(ROOT), "merge-base", "--is-ancestor", head, remote_ref], check=True)
    return {"head": head, "implementation_commit": bound, "pushed_to": remote_ref}


def run(real_base: str, manifest_path: str, receipt_path: str, expected_path: str, entered_path: str, stage: str, out: str,
        *, gate_paths: list[str] | None = None, remote_ref: str = "origin/strategy/iracs", enforce_git_gate: bool = True) -> dict:
    manifest = json.loads(Path(manifest_path).read_bytes())
    receipt = json.loads(Path(receipt_path).read_bytes())
    expected = json.loads(Path(expected_path).read_bytes())
    entered_doc = json.loads(Path(entered_path).read_bytes())
    grants = validate_g1_receipt(receipt, expected)
    if (manifest_identity(manifest) != manifest["manifest_sha256"] or receipt["bindings"]["artifact_manifest_sha256"] != manifest["manifest_sha256"]
            or set(manifest["inventory"]) != {"values"} or manifest.get("tier") != "HISTORICAL"):
        raise SystemExit("STOP: the receipt does not bind this manifest, or the manifest lists more than the value records")
    if sha256(canonical(entered_doc["keys"])).hexdigest() != receipt["bindings"]["entered_keys_sha256"]:
        raise SystemExit("STOP: the entered-key list differs from the receipt binding")
    if receipt["access"]["artifact_scope"]["files"] != len(manifest["inventory"]["values"]):
        raise SystemExit("STOP: the artifact scope file count differs from the manifest")
    gate = git_gate(receipt, gate_paths or [], remote_ref) if enforce_git_gate else {"enforced": False}
    base, staged_root, outdir = Path(real_base), Path(stage), Path(out)
    outdir.mkdir(parents=True, exist_ok=True)
    root_rel = manifest["roots"]["values"]
    granted, staged_bytes, by_day = [], 0, {}
    for rel, meta in sorted(manifest["inventory"]["values"].items(), key=lambda kv: kv[1]["day"]):
        data = (base / root_rel / rel).read_bytes()
        if len(data) != meta["bytes"] or sha256(data).hexdigest() != meta["sha256"]:
            raise SystemExit(f"STOP: artifact identity mismatch for the value records of {meta['day']}")
        dst = staged_root / root_rel / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(data)
        granted.append(str(dst))
        staged_bytes += len(data)
        by_day[meta["day"]] = dst
    sandbox.restrict(granted, str(outdir))  # confinement starts here; the launcher reads nothing further
    entered = frozenset(tuple(k) for k in entered_doc["keys"])
    files = {day: path.read_bytes() for day, path in by_day.items()}
    report = inspect_outcome_structure(files, manifest["calendar"], entered, receipt["bindings"]["support_contract"])
    loaded = [m for m in FORBIDDEN_MODULES if m in sys.modules]
    result = {"schema": "IRACS-IR011-S4-G1-OUTCOME-STRUCTURAL-RESULT-0.1", "manifest_sha256": manifest["manifest_sha256"],
              "receipt_identity_sha256": receipt["receipt_identity_sha256"], "grants": sorted(grants),
              "staged": {"files": len(granted), "bytes": staged_bytes}, "git_gate": gate, "inspection": report,
              "forbidden_modules_loaded": loaded, "other_files_staged": 0}
    if loaded:
        raise SystemExit(f"STOP: a forbidden module is loaded: {loaded}")
    (outdir / "outcome-structural-result.json").write_bytes(json.dumps(result, sort_keys=True, indent=1).encode() + b"\n")
    return {"findings": report["findings"], "files": len(granted), "forbidden_modules_loaded": loaded,
            "outcome_values_emitted": report["outcome_values_emitted"]}


if __name__ == "__main__":
    real_base, manifest, receipt, expected, entered, stage, out = sys.argv[1:8]
    print(json.dumps(run(real_base, manifest, receipt, expected, entered, stage, out,
                         gate_paths=[str(Path(p).resolve().relative_to(ROOT)).replace("\\", "/") for p in (manifest, receipt, expected, entered)])))
