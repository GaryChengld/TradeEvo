"""IR011-S4 G1 isolation probe (Linux, WSL2, native ext4). No real artifact is read.

Parent (unconfined): builds SYNTHETIC value records files at the exact relative layout of the real G1 manifest, plus decoys for everything that
must stay denied (the per-date value manifest, another evaluation file, a DELAY5 ledger, a forecast file, an unauthorized root), then a probe
manifest, entered-key list and receipt through the production builder. Child (fresh interpreter): runs the PRODUCTION launcher path (stage,
Landlock + seccomp, structural inspection), then attempts the forbidden accesses from inside the same confinement.

Usage (WSL): python3 s4_g1_isolation_probe.py REAL_G1_MANIFEST WORKDIR IMPLEMENTATION_COMMIT   (prints one JSON object)
"""
from __future__ import annotations

import ctypes
import json
import os
import platform
import socket
import subprocess
import sys
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve()
ROOT = HERE.parents[3]
sys.path[:0] = [str(ROOT / "strategies/iracs/src/python"), str(HERE.parent)]
CLOCKS = tuple(f"{m // 60:02d}:{m % 60:02d}" for m in range(600, 720, 5))


def synthetic_rows(day: str, contract: str) -> bytes:
    """Structurally valid invented value rows. The numbers are invented and mean nothing."""
    lines = []
    for index, clock in enumerate(CLOCKS):
        minute = int(clock[:2]) * 60 + int(clock[3:])
        joint = sha256(f"{day}{clock}".encode()).hexdigest()
        for side in ("PCS", "CCS"):
            cells = {}
            for h, state in zip(("15", "30", "60", "120", "UNTIL_1545"), ("COMPLETE", "COMPLETE", "PARTIAL", "NOT_APPLICABLE", "COMPLETE")):
                done = state == "COMPLETE"
                cells[h] = {"state": state, "end": None if state == "NOT_APPLICABLE" else minute + 15, "missing": [],
                            "expected": 0 if state == "NOT_APPLICABLE" else 3, "valid": 0 if state == "NOT_APPLICABLE" else 3,
                            "observedMae": None if state == "NOT_APPLICABLE" else "1.5", "mae": "1.5" if done else None,
                            "bp": "0.5" if done else None, "timeToMae": 5 if done else None}
            lines.append(json.dumps({"schema": "IRACS-VALUES-0.2", "day": day, "minute": minute, "side": side, "joint": joint, "contract": contract,
                                     "source": "0" * 64, "anchor": "100.5", "anchor_status": "OK", "horizons": cells}, sort_keys=True))
    return ("\n".join(lines) + "\n").encode()


def attempt(res: dict, label: str, fn, expect: str) -> None:
    try:
        fn()
        outcome = "ALLOWED"
    except PermissionError:
        outcome = "DENIED:PermissionError"
    except OSError as exc:
        outcome = f"DENIED:OSError:{exc.errno}"
    res[label] = {"outcome": outcome, "expected": expect, "pass": outcome.startswith(expect)}


def parent(real_manifest_path: str, work: str, commit: str) -> dict:
    import s4_g1_build as build
    from iracs.seqdecision_protocol import AMENDMENT_001_RELATIVE_DIR, load_and_validate_amendment_001
    real = json.loads(Path(real_manifest_path).read_bytes())
    work_dir = Path(work)
    base = work_dir / "base"
    manifest = json.loads(json.dumps(real))
    root_rel = manifest["roots"]["values"]
    dirs = []
    for rel, meta in manifest["inventory"]["values"].items():
        data = synthetic_rows(meta["day"], manifest["support_contract"])
        path = base / root_rel / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        meta["sha256"], meta["bytes"] = sha256(data).hexdigest(), len(data)
        dirs.append(path.parent)
    manifest["manifest_sha256"] = sha256(build.canonical({k: v for k, v in manifest.items() if k != "manifest_sha256"})).hexdigest()
    denied = {}
    d0 = dirs[0]
    for label, rel, body in (("value_manifest_file", d0 / "manifest.json", b"DECOY value manifest"),
                             ("other_evaluation_file", base / root_rel / "evaluation" / ("0" * 64) / "records.jsonl", b"DECOY evaluation"),
                             ("delay5_ledger", base / root_rel / "ledgers" / "DELAY5" / ("1" * 64) / "records.jsonl", b"DECOY delay5"),
                             ("forecast_file", base / root_rel / "ledgers" / "PRIMARY" / ("2" * 64) / "predictions.jsonl", b"DECOY forecast"),
                             ("unauthorized_root_file", base / "inputs" / "UNAUTHORIZED-ROOT" / "x.jsonl", b"DECOY unauthorized")):
        rel.parent.mkdir(parents=True, exist_ok=True)
        rel.write_bytes(body)
        denied[label] = str(rel)
    first_day = manifest["calendar"][0]
    keys = [[first_day, "10:00", "PCS"], [first_day, "10:05", "CCS"]]
    amend = load_and_validate_amendment_001(ROOT)
    reg_hash = (ROOT / AMENDMENT_001_RELATIVE_DIR / "registration_record.sha256").read_text().strip()
    env = {"name": "WSL2 probe", "os_isolation_tested": True}
    receipt, expected = build.make_receipt(manifest, keys, commit, env, "a" * 64, amend, reg_hash, manifest["calendar"])
    expected = {**expected, "decision_seal_sha256": receipt["bindings"]["decision_seal_sha256"]}
    files = {"manifest.json": manifest, "entered.json": {"count": len(keys), "keys": keys}, "receipt.json": receipt, "expected.json": expected}
    (work_dir / "in").mkdir(parents=True, exist_ok=True)
    for name, obj in files.items():
        (work_dir / "in" / name).write_bytes(json.dumps(obj, sort_keys=True).encode() + b"\n")
    libc = ctypes.CDLL(None, use_errno=True)
    env_info = {"kernel": platform.release(), "python": platform.python_version(), "machine": platform.machine(),
                "landlock_abi": libc.syscall(444, 0, 0, 1),
                "filesystem": subprocess.run(["stat", "-f", "-c", "%T", str(base)], capture_output=True, text=True).stdout.strip()}
    cp = subprocess.run([sys.executable, str(HERE), "child", str(base), str(work_dir), json.dumps(denied), root_rel],
                        capture_output=True, text=True, env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
    if cp.returncode:
        raise SystemExit("STOP: probe child failed: " + cp.stderr[-800:])
    res = json.loads(cp.stdout.strip().splitlines()[-1])
    failed = sorted(k for k, v in res["results"].items() if not v["pass"])
    return {"schema": "IRACS-IR011-S4-G1-ISOLATION-PROBE-0.1", "implementation_commit": commit, "environment": env_info,
            "manifest_sha256_real": real["manifest_sha256"], "launcher_result": res["launcher"], "results": res["results"], "failed": failed,
            "all_expectations_met": not failed and res["launcher"]["findings"] == [], "decoy_files_denied": len(denied),
            "limitations": ["synthetic invented rows stand in for the real value records; enforcement is by path and inode, so the real files at the same paths are governed identically",
                            "Landlock does not mediate stat(2): existence and size of denied paths stay observable",
                            "the trusted launcher itself runs unconfined while it copies and hash-verifies the manifest-listed files",
                            "the git gate is exercised by unit tests, not here (the probe workdir is not a repository)"]}


def child(base: str, work: str, denied_json: str, root_rel: str) -> None:
    import s4_g1_structural_run as launcher
    work_dir, denied = Path(work), json.loads(denied_json)
    out = work_dir / "out"
    launched = launcher.run(base, str(work_dir / "in/manifest.json"), str(work_dir / "in/receipt.json"), str(work_dir / "in/expected.json"),
                            str(work_dir / "in/entered.json"), str(work_dir / "stage"), str(out), enforce_git_gate=False)
    res: dict = {}
    result = json.loads((out / "outcome-structural-result.json").read_bytes())
    res["forbidden_modules_loaded_is_empty"] = {"outcome": "OK" if result["forbidden_modules_loaded"] == [] else "LOADED", "expected": "OK",
                                                "pass": result["forbidden_modules_loaded"] == []}
    res["report_has_no_value_fields"] = {"outcome": "OK" if result["inspection"]["outcome_values_emitted"] is False else "BAD", "expected": "OK",
                                         "pass": result["inspection"]["outcome_values_emitted"] is False}
    staged = next(Path(work, "stage").rglob("records.jsonl"))
    attempt(res, "read_listed_staged_value_file", lambda: staged.read_bytes(), "ALLOWED")
    for label, path in denied.items():
        attempt(res, f"read_denied_{label}", lambda path=path: Path(path).read_bytes(), "DENIED")
    attempt(res, "list_staged_directory_of_value_manifest", lambda: os.listdir(staged.parent), "DENIED")
    attempt(res, "read_outside_every_root", lambda: open("/etc/hostname", "rb").read(), "DENIED")
    attempt(res, "write_outside_output_root", lambda: open(work_dir / "escape.txt", "wb").write(b"x"), "DENIED")
    attempt(res, "write_into_staged_root", lambda: open(staged.parent / "intrusion.txt", "wb").write(b"x"), "DENIED")
    attempt(res, "create_inet_socket", lambda: socket.socket(socket.AF_INET, socket.SOCK_STREAM), "DENIED")
    attempt(res, "create_unix_socket", lambda: socket.socket(socket.AF_UNIX, socket.SOCK_STREAM), "DENIED")
    attempt(res, "write_inside_output_root", lambda: open(out / "ok.txt", "wb").write(b"1"), "ALLOWED")
    print(json.dumps({"results": res, "launcher": launched}, sort_keys=True))


if __name__ == "__main__":
    if sys.argv[1] == "child":
        child(*sys.argv[2:6])
    else:
        print(json.dumps(parent(*sys.argv[1:4]), sort_keys=True))
