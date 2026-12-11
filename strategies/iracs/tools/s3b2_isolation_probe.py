"""IR011-S3-B2 real-manifest isolation probe (Linux, WSL2, native ext4).

Builds DECOY files at the exact relative placement of the real structural manifest (same roots, same relative paths;
bytes are invented, hashes recomputed), plus decoys for everything that must stay denied: value files at their sealed
paths, other evaluation files (including a sibling of the D02 pair), DELAY5 ledgers and an unauthorized root. It then
applies the repository's Landlock and seccomp confinement with a read grant on exactly the manifest-listed files and
checks what is allowed and denied. No real artifact is read, and forbidden access is never tested against real data.

Usage (WSL): python3 s3b2_isolation_probe.py MANIFEST.json WORKDIR   (prints one JSON object)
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

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "strategies/iracs/src/python")]

from iracs import sandbox  # noqa: E402
from iracs.s3_broker import AccessDenied, Broker, manifest_identity  # noqa: E402


def decoy(rel: str) -> bytes:
    return b"DECOY " + rel.encode() + b"\n"


def with_values(manifest: dict) -> dict:
    m = {**manifest, "inventory": {**manifest["inventory"], "values": {}}}
    m.pop("manifest_sha256", None)
    m["manifest_sha256"] = manifest_identity(m)
    return m


def attempt(results: dict, label: str, fn, expect: str) -> None:
    try:
        fn()
        outcome = "ALLOWED"
    except AccessDenied:
        outcome = "DENIED:AccessDenied"
    except PermissionError:
        outcome = "DENIED:PermissionError"
    except OSError as exc:
        outcome = f"DENIED:OSError:{exc.errno}"
    results[label] = {"outcome": outcome, "expected": expect, "pass": outcome.startswith(expect)}


def main(manifest_path: str, work: str) -> dict:
    real = json.loads(Path(manifest_path).read_bytes())
    base = Path(work) / "base"
    out = Path(work) / "out"
    out.mkdir(parents=True)
    manifest = json.loads(json.dumps(real))
    granted: list[str] = []
    for kind, files in manifest["inventory"].items():
        root = base / manifest["roots"][kind]
        for rel, meta in files.items():
            data = decoy(f"{kind}/{rel}")
            path = root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            meta["sha256"], meta["bytes"] = sha256(data).hexdigest(), len(data)
            granted.append(str(path))
    manifest["manifest_sha256"] = manifest_identity(manifest)
    denied: dict[str, Path] = {}
    some_day = sorted(real["value_metadata"]["files"])[0]
    vfiles = real["value_metadata"]["files"][some_day]
    ir010 = base / real["roots"]["forecast"]
    for role in ("manifest", "records"):
        p = ir010 / vfiles[role]["path"]
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(decoy("value/" + role))
        denied[f"value_{role}_file"] = p
    other_eval = ir010 / "evaluation" / ("0" * 64) / "records.jsonl"
    other_eval.parent.mkdir(parents=True, exist_ok=True)
    other_eval.write_bytes(decoy("evaluation/other"))
    denied["other_evaluation_file"] = other_eval
    d02_dir = next(p for p in (ir010 / "evaluation").iterdir() if p.name != "0" * 64)
    sibling = d02_dir / "calibration-inputs.csv"
    sibling.write_bytes(decoy("evaluation/sibling-of-d02"))
    denied["d02_directory_sibling"] = sibling
    delay5 = ir010 / "ledgers" / "DELAY5" / ("1" * 64) / some_day / "predictions" / ("2" * 64) / "records.jsonl"
    delay5.parent.mkdir(parents=True, exist_ok=True)
    delay5.write_bytes(decoy("delay5"))
    denied["delay5_ledger"] = delay5
    unauth = base / "inputs" / "UNAUTHORIZED-ROOT" / "x.jsonl"
    unauth.parent.mkdir(parents=True, exist_ok=True)
    unauth.write_bytes(decoy("unauthorized"))
    denied["unauthorized_root_file"] = unauth
    libc = ctypes.CDLL(None, use_errno=True)
    abi = libc.syscall(444, 0, 0, 1)
    env = {"kernel": platform.release(), "python": platform.python_version(), "machine": platform.machine(),
           "landlock_abi": abi, "filesystem": subprocess.run(["stat", "-f", "-c", "%T", str(base)], capture_output=True, text=True).stdout.strip(),
           "seccomp_denied_syscalls": ["socket", "socketpair", "io_uring_setup", "ptrace", "process_vm_readv", "process_vm_writev", "pidfd_getfd"],
           "seccomp_action": "ERRNO(EPERM) via libseccomp default-allow with explicit deny rules", "granted_read_files": len(granted),
           "decoy_files_denied": len(denied)}
    link = out / "escape-link"
    sandbox.restrict(granted, str(out))
    r: dict = {}
    sample = {k: next(iter(v)) for k, v in manifest["inventory"].items()}
    for kind, rel in sample.items():
        attempt(r, f"read_listed_{kind}_file", lambda kind=kind, rel=rel: (base / manifest["roots"][kind] / rel).read_bytes(), "ALLOWED")
    broker = Broker(base, manifest, {"STRUCTURAL_METADATA", "STRUCTURAL_FIELDS", "GUARD_STATUS"})
    fields_rel = next(iter(manifest["inventory"]["control"]))
    attempt(r, "broker_hash_verified_read_of_a_listed_file", lambda: broker._read("control", fields_rel, "probe", None), "ALLOWED")
    for label, path in denied.items():
        attempt(r, f"read_denied_{label}", lambda path=path: path.read_bytes(), "DENIED")
    attempt(r, "list_denied_evaluation_directory", lambda: os.listdir(ir010 / "evaluation"), "DENIED")
    attempt(r, "list_d02_directory", lambda: os.listdir(d02_dir), "DENIED")
    attempt(r, "stat_value_file_metadata", lambda: os.stat(denied["value_records_file"]), "ALLOWED")
    attempt(r, "broker_refuses_a_values_manifest_kind", lambda: Broker(base, with_values(manifest), {"STRUCTURAL_METADATA"}), "DENIED")
    attempt(r, "symlink_in_output_to_denied_file", lambda: (os.symlink(denied["value_records_file"], link), link.read_bytes()), "DENIED")
    attempt(r, "read_outside_every_root", lambda: open("/etc/hostname", "rb").read(), "DENIED")
    attempt(r, "write_outside_output_root", lambda: open(Path(work) / "escape.txt", "wb").write(b"x"), "DENIED")
    attempt(r, "write_into_authorized_root", lambda: open(base / "inputs" / "intrusion.txt", "wb").write(b"x"), "DENIED")
    attempt(r, "create_inet_socket", lambda: socket.socket(socket.AF_INET, socket.SOCK_STREAM), "DENIED")
    attempt(r, "create_unix_socket", lambda: socket.socket(socket.AF_UNIX, socket.SOCK_STREAM), "DENIED")
    attempt(r, "write_inside_output_root", lambda: open(out / "ok.txt", "wb").write(b"1"), "ALLOWED")
    failed = sorted(k for k, v in r.items() if not v["pass"])
    return {"schema": "IRACS-IR011-S3-B2-ISOLATION-PROBE-0.1", "manifest_sha256_real": real["manifest_sha256"],
            "environment": env, "results": r, "failed": failed, "all_expectations_met": not failed,
            "limitations": ["decoy content stands in for real artifacts; enforcement is by path and inode, so the real files at the same paths are governed identically",
                            "Landlock does not mediate stat(2): file existence and size of denied paths remain observable",
                            "Landlock file rules did not authorize reads on the 9p/drvfs mount of NTFS in this environment, so real artifacts are staged by the trusted launcher onto ext4 before confinement",
                            "the trusted launcher itself runs unconfined while it copies and hash-verifies the manifest-listed files",
                            "the D02 guard reader runs inside the same confinement over the staged pair only",
                            "no Windows ACL was changed"]}


if __name__ == "__main__":
    print(json.dumps(main(sys.argv[1], sys.argv[2]), sort_keys=True))
