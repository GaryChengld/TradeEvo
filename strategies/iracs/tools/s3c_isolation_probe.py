"""IR011-S3-C isolation evidence for the per-date confined-worker architecture (Linux, WSL2 native ext4).

Part A (real layout, decoy bytes): the real census manifest's relative layout is rebuilt with invented bytes. The REAL
coordinator stages and authenticates files up to a mid-calendar decision date, a fresh worker applies Landlock and
seccomp with exactly that date's grant list, and forbidden accesses are attempted against decoys: the current- and every
later-date value file, later-date causal files, evaluation, DELAY5 and an unauthorized root, plus broker-level denials
(unselected path, stale context, denied kinds), network, and unauthorized writes. No real artifact is read.
Part B (invented real-format fixture): the production worker runs under the same confinement for several consecutive dates
and its sealed decisions must equal the unconfined single-process decisions.

Usage (WSL): python3 s3c_isolation_probe.py CENSUS_MANIFEST WORKDIR IMPLEMENTATION_COMMIT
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

REPO = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(REPO / "strategies/iracs/src/python"), str(REPO / "strategies/iracs/tests")]

from iracs.s3_broker import AccessDenied, Broker, IntegrityError, SelectionToken, manifest_identity  # noqa: E402
from iracs.s3_coordinator import Stager, run_days  # noqa: E402
from iracs.s3_worker import CENSUS_GRANTS, run_worker  # noqa: E402

HERE = Path(__file__).resolve()
MID = 74


def attempt(res: dict, label: str, fn, expect: str) -> None:
    try:
        fn()
        outcome = "ALLOWED"
    except AccessDenied:
        outcome = "DENIED:AccessDenied"
    except IntegrityError:
        outcome = "DENIED:IntegrityError"
    except PermissionError:
        outcome = "DENIED:PermissionError"
    except OSError as exc:
        outcome = f"DENIED:OSError:{exc.errno}"
    res[label] = {"outcome": outcome, "expected": expect, "pass": outcome.startswith(expect)}


def probe_task_factory(spec: dict):
    def task(broker, day, calendar, binding, capability):
        r: dict = {}
        stage = Path(spec["stage"])
        some_granted = {k: Path(v) for k, v in spec["granted_samples"].items()}
        for label, path in some_granted.items():
            attempt(r, f"read_granted_{label}", lambda path=path: path.read_bytes(), "ALLOWED")
        for label, path in spec["denied"].items():
            attempt(r, f"read_denied_{label}", lambda path=path: Path(path).read_bytes(), "DENIED")
        attempt(r, "list_denied_evaluation_directory", lambda: os.listdir(spec["evaluation_dir"]), "DENIED")
        # broker-level controls (the OS grants earlier released value files; the broker restricts them to the sealed selection)
        ctx = broker.begin_decision(day)
        vals = broker.capability("values")
        attempt(r, "broker_current_date_value", lambda: vals._one(ctx, day, "10:00", "PCS"), "DENIED")
        attempt(r, "broker_future_date_value", lambda: vals._one(ctx, calendar[calendar.index(day) + 1], "10:00", "PCS"), "DENIED")
        attempt(r, "broker_unselected_path_value", lambda: vals.read_selected_paths(ctx, SelectionToken("f" * 16, day, ctx.serial, "REF", "10:00", "PCS", "SHARED", "B", "1.0", "0" * 64, "0" * 64), "PCS", [(calendar[0], "10:00", "0" * 64)]), "DENIED")
        other = broker.begin_decision(calendar[calendar.index(day) + 1])  # makes ctx stale
        attempt(r, "broker_stale_context", lambda: broker._check_context(ctx), "DENIED")
        attempt(r, "broker_denied_kind_evaluation", lambda: broker._read("evaluation", "x", "probe", None), "DENIED")
        attempt(r, "broker_denied_kind_delay5", lambda: broker._read("delay5", "x", "probe", None), "DENIED")
        attempt(r, "broker_ungranted_capability", lambda: Broker(spec["stage"], spec["manifest"], {"STRUCTURAL_FIELDS"}).capability("values"), "DENIED")
        attempt(r, "read_outside_every_root", lambda: open("/etc/hostname", "rb").read(), "DENIED")
        attempt(r, "write_outside_output_root", lambda: open(Path(spec["work"]) / "escape.txt", "wb").write(b"x"), "DENIED")
        attempt(r, "write_into_stage_root", lambda: open(stage / "intrusion.txt", "wb").write(b"x"), "DENIED")
        attempt(r, "overwrite_granted_file", lambda: open(some_granted["value"], "ab").write(b"x"), "DENIED")
        attempt(r, "symlink_to_denied_file", lambda: (os.symlink(spec["denied"]["current_date_value"], Path(spec["out"]) / "lnk"),
                                                      (Path(spec["out"]) / "lnk").read_bytes()), "DENIED")
        attempt(r, "create_inet_socket", lambda: socket.socket(socket.AF_INET, socket.SOCK_STREAM), "DENIED")
        attempt(r, "create_unix_socket", lambda: socket.socket(socket.AF_UNIX, socket.SOCK_STREAM), "DENIED")
        attempt(r, "write_inside_output_root", lambda: open(Path(spec["out"]) / "ok.txt", "wb").write(b"1"), "ALLOWED")
        return {"day": day, "results": r}
    return task


def worker_mode(spec_path: str) -> None:
    spec = json.loads(Path(spec_path).read_bytes())
    from iracs import sandbox
    manifest = spec["manifest"]
    mpath = Path(spec["work"]) / "decoy-manifest.json"
    mpath.write_text(json.dumps(manifest))
    run_worker(str(mpath), spec["stage"], spec["grants"], spec["out"], spec["day"], {}, sandbox.restrict, task=probe_task_factory(spec))


def decoy(rel: str) -> bytes:
    return b"DECOY " + rel.encode() + b"\n"


def part_a(real_manifest_path: str, work: Path) -> dict:
    real = json.loads(Path(real_manifest_path).read_bytes())
    manifest = json.loads(json.dumps(real))
    base = work / "a-base"
    for kind, files in manifest["inventory"].items():
        for rel, meta in files.items():
            data = decoy(f"{kind}/{rel}")
            path = base / manifest["roots"][kind] / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            meta["sha256"], meta["bytes"] = sha256(data).hexdigest(), len(data)
    manifest["manifest_sha256"] = manifest_identity(manifest)
    cal = manifest["calendar"]
    stage = work / "a-stage"
    stager = Stager(base, stage, manifest)
    day = cal[MID]
    captured: dict = {}

    def launch(d, grants, outdir):
        captured.update(grants=list(grants), out=str(outdir), day=d)
        return {"day": d}

    run_days(manifest, stager, work / "a-out", launch, calendar=cal[:MID + 1])
    # decoys for everything that must stay denied, at their would-be staged paths
    denied: dict[str, str] = {}

    def put(label, kind, d):
        rel = stager.entries(kind, d)[0]
        p = stage / manifest["roots"][kind] / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(decoy(f"{label}/{rel}"))
        denied[label] = str(p)
    put("current_date_value", "values", day)
    put("next_date_value", "values", cal[MID + 1])
    put("last_date_value", "values", cal[-1])
    put("next_date_forecast", "forecast", cal[MID + 1])
    put("next_date_support", "support", cal[MID + 1])
    put("next_date_geometry", "geometry", cal[MID + 1])
    ir010 = stage / manifest["roots"]["forecast"]
    for label, rel in (("evaluation_file", "evaluation/" + "0" * 64 + "/records.jsonl"),
                       ("d02_directory_sibling", "evaluation/" + "3" * 64 + "/calibration-inputs.csv"),
                       ("delay5_ledger", "ledgers/DELAY5/" + "1" * 64 + f"/{day}/predictions/" + "2" * 64 + "/records.jsonl")):
        p = ir010 / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(decoy(label))
        denied[label] = str(p)
    unauth = stage / "inputs" / "UNAUTHORIZED-ROOT" / "x.jsonl"
    unauth.parent.mkdir(parents=True, exist_ok=True)
    unauth.write_bytes(decoy("unauthorized"))
    denied["unauthorized_root_file"] = str(unauth)
    grants = captured["grants"]
    samples = {"forecast": next(g for g in grants if "predictions" in g), "value": next(g for g in grants if "/values/" in g),
               "support": next(g for g in grants if "/features/" in g)}
    out = Path(captured["out"])
    spec = {"manifest": manifest, "stage": str(stage), "grants": grants, "out": str(out), "day": day, "work": str(work),
            "granted_samples": samples, "denied": denied, "evaluation_dir": str(ir010 / "evaluation")}
    spec_path = work / "a-spec.json"
    spec_path.write_text(json.dumps(spec))
    proc = subprocess.run([sys.executable, str(HERE), "--worker", str(spec_path)], capture_output=True, text=True)
    result = json.loads((out / f"day-{day}.json").read_bytes()) if (out / f"day-{day}.json").exists() else {"results": {}}
    vals = [g for g in grants if "/values/" in g]
    return {"decision_date": day, "decision_index": MID, "worker_exit": proc.returncode, "worker_stderr": proc.stderr[-400:],
            "grant_counts": {"files": len(grants), "value_files": len(vals), "support_files": sum("/features/" in g for g in grants)},
            "no_current_or_future_value_in_grants": all(not ("/values/" in g and any(f"/{d}/" in g for d in cal[MID:])) for g in grants),
            "staged_value_dates": sorted({e["day"] for e in stager.log if e["kind"] == "values"})[-1],
            "staged_files": len(stager.log), "results": result["results"]}


def part_b(work: Path) -> dict:
    import s3b1_fixtures as fx
    from s3c_real_fixture import RealFixture
    from iracs.s3_runner import exact_quantile_capability
    from iracs.s3_census import process_day
    fix = RealFixture(work / "b-real")
    manifest = fix.manifest
    mpath = work / "b-manifest.json"
    mpath.write_text(json.dumps(manifest))

    def launch(day, grants, outdir):
        gpath = Path(outdir) / "grants.json"  # the launcher writes it BEFORE the worker confines itself
        gpath.write_text(json.dumps(grants))
        proc = subprocess.run([sys.executable, str(REPO / "strategies/iracs/tools/s3c_worker.py"), str(mpath), str(work / "b-stage"),
                               str(gpath), str(outdir), day, json.dumps(fx.SETTING)], capture_output=True, text=True)
        if proc.returncode:
            raise SystemExit(f"worker failed for {day}: {proc.stderr[-800:]}")
        return json.loads((Path(outdir) / f"day-{day}.json").read_bytes())

    stager = Stager(fix.root, work / "b-stage", manifest)
    days, log = run_days(manifest, stager, work / "b-out", launch, calendar=manifest["calendar"][:7])
    capability = exact_quantile_capability(manifest)
    same = []
    for body in days:
        local = process_day(Broker(fix.root, manifest, CENSUS_GRANTS), body["day"], tuple(manifest["calendar"]), fx.SETTING, capability)
        same.append(local["decisions"] == body["decisions"])
    return {"dates": len(days), "confined_decisions_equal_unconfined": all(same), "per_date": same,
            "value_files_staged_total": sum(1 for e in log if e["kind"] == "values")}


def main(manifest_path: str, workdir: str, commit: str) -> dict:
    work = Path(workdir)
    work.mkdir(parents=True, exist_ok=True)
    libc = ctypes.CDLL(None, use_errno=True)
    a = part_a(manifest_path, work)
    b = part_b(work)
    failed = sorted(k for k, v in a["results"].items() if not v["pass"])
    real = json.loads(Path(manifest_path).read_bytes())
    env = {"kernel": platform.release(), "python": platform.python_version(), "machine": platform.machine(),
           "landlock_abi": libc.syscall(444, 0, 0, 1), "filesystem": subprocess.run(["stat", "-f", "-c", "%T", str(work)], capture_output=True, text=True).stdout.strip(),
           "seccomp_denied_syscalls": ["socket", "socketpair", "io_uring_setup", "ptrace", "process_vm_readv", "process_vm_writev", "pidfd_getfd"]}
    ok = (not failed) and a["worker_exit"] == 0 and b["confined_decisions_equal_unconfined"] and a["results"] != {}
    return {"schema": "IRACS-IR011-S3-C-ISOLATION-PROBE-0.1", "implementation_commit": commit, "manifest_sha256_real": real["manifest_sha256"],
            "environment": env, "part_a_real_layout_decoys": a, "part_b_confined_pipeline": b, "failed": failed,
            "all_expectations_met": bool(ok),
            "guarantees": ["a fresh Landlock and seccomp worker per decision date; restrictions cannot be relaxed",
                           "the worker can read only that date's granted files: current-date forecast and geometry, support up to the date, and value files of strictly earlier released dates",
                           "current-date and later-date value files and later-date causal files are not granted and are not even staged by the coordinator",
                           "evaluation, DELAY5, unauthorized roots, network and unauthorized writes are denied by the OS"],
            "limitations": ["the OS grants all earlier released value files to a worker; confinement to the sealed selected paths is enforced by the broker, so only chronology is OS-enforced",
                            "Landlock does not mediate stat(2): existence and size of denied paths stay observable",
                            "real artifacts are staged to native ext4 by the unconfined trusted coordinator because Landlock does not grant reads on the 9p mount",
                            "decoy content stands in for real artifacts; enforcement is by path and inode",
                            "no Windows ACL was changed"]}


if __name__ == "__main__":
    if sys.argv[1] == "--worker":
        worker_mode(sys.argv[2])
    else:
        print(json.dumps(main(*sys.argv[1:4]), sort_keys=True))
