"""Linux-only fixtures for the locked-execution tests: an invented stage for policy probes and a decoy-launch subprocess helper.

Everything is invented. Nothing reads or names a historical outcome file.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
IR = HERE.parent
SRC = IR / "src/python"
sys.path[:0] = [str(SRC), str(HERE)]

from iracs import s4_launcher as L  # noqa: E402
from iracs import s4_locked  # noqa: E402
from iracs import s4_trust  # noqa: E402

DEFAULT_DIR = Path(os.environ.get("IRACS_LOCKED_TEST_DIR", str(Path.home() / "s4fc" / "tests")))


def locked_tests_available() -> bool:
    if sys.platform != "linux":
        return False
    try:
        DEFAULT_DIR.mkdir(parents=True, exist_ok=True)
        return s4_trust.filesystem_type(DEFAULT_DIR) == "ext4"
    except OSError:
        return False


def fresh_dir(name: str) -> Path:
    base = DEFAULT_DIR / name
    remove_tree(base)
    base.mkdir(parents=True, mode=0o700)
    return base


def remove_tree(path: Path) -> None:
    if path.exists():
        for dirpath, _dirs, _files in os.walk(path):
            os.chmod(dirpath, 0o700)
        shutil.rmtree(path, ignore_errors=True)


def build_stage(base: Path) -> dict:
    """An invented stage with the exact layout the real staging produces, plus decoys outside it that must stay unreadable."""
    stage = base / "stage"
    iracs = stage / "repo/strategies/iracs"
    shutil.copytree(IR / "src/python/iracs", iracs / "src/python/iracs", ignore=shutil.ignore_patterns("__pycache__"))
    (iracs / "tests").mkdir(parents=True)
    for name in ("verify_ir011_synthetic_result.py", "reference_jdmb.py"):
        shutil.copy2(IR / "tests" / name, iracs / "tests" / name)
    shutil.copytree(IR / "research/IR011-S1-protocol-preparation", iracs / "research/IR011-S1-protocol-preparation")
    for rel, data in (("run006/inventory.sha256", b"invented\n"), ("values/day-1/records.jsonl", b"INVENTED-VALUE-ROW\n"),
                      ("verify-in/registry.json", b"{}\n"), ("verify-in/decision-seal.json", b"{}\n")):
        path = stage / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    (stage / "out").mkdir(mode=0o700)
    (stage / "out/keep.txt").write_bytes(b"parent-created\n")
    (stage / "orders").mkdir(mode=0o700)
    staging = base / "runs/.staging-S4-RUN-900"
    staging.mkdir(parents=True, mode=0o700)
    (staging / "result.json").write_bytes(b"{\"invented\":true}\n")
    outside = base / "outside"
    for rel in ("source-values/secret.jsonl", "other-run/data.json", "sibling/notes.txt"):
        path = outside / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"DECOY-MUST-STAY-UNREADABLE\n")
    s4_locked._lock_tree(stage / "repo")
    s4_locked._lock_tree(stage / "run006")
    s4_locked._lock_tree(stage / "values")
    s4_locked._lock_tree(stage / "verify-in")
    return {"stage": stage, "staging": staging, "outside": outside, "iracs": iracs}


def probe_spec(role: str, parts: dict) -> dict:
    stage, staging, outside, iracs = parts["stage"], parts["staging"], parts["outside"], parts["iracs"]
    common_denied = {"source_value_root": outside / "source-values/secret.jsonl", "other_run": outside / "other-run/data.json",
                     "sibling": outside / "sibling/notes.txt", "orders_work_order": stage / "orders/probe-evaluator.json"}
    if role == "evaluator":
        spec = {
            "allowed_reads": {"staged_code": iracs / "src/python/iracs/s4_launcher.py", "staged_run006": stage / "run006/inventory.sha256",
                              "staged_value": stage / "values/day-1/records.jsonl", "protocol_doc": iracs / "research/IR011-S1-protocol-preparation/protocol.md"},
            "denied_reads": {**common_denied, "verify_in": stage / "verify-in/registry.json", "staging_result": staging / "result.json"},
            "denied_lists": {"stage_root": stage, "outside": outside, "runs_root": staging.parent},
            "allowed_creates": {"out_file": stage / "out/probe.txt"},
            "denied_creates": {"staged_code": iracs / "src/python/iracs/injected.py", "staged_values": stage / "values/day-1/injected.jsonl",
                               "staged_run006": stage / "run006/injected", "stage_root": stage / "escape.txt",
                               "runs_root": staging.parent / "escape.txt", "outside": outside / "escape.txt"},
            "denied_overwrites": {"staged_code": iracs / "src/python/iracs/s4_launcher.py", "staged_value": stage / "values/day-1/records.jsonl",
                                  "staged_run006": stage / "run006/inventory.sha256"},
            "denied_mutations": {"parent_created_output": stage / "out/keep.txt"},
            "denied_links": {"staged_code_into_output": [iracs / "src/python/iracs/s4_launcher.py", stage / "out/linked-code"],
                             "staged_value_into_output": [stage / "values/day-1/records.jsonl", stage / "out/linked-value"],
                             "staged_code_beside_itself": [iracs / "src/python/iracs/s4_launcher.py", iracs / "src/python/iracs/alias.py"]},
            # inside its own create-only directory a second name for its own file is within the granted right; the parent's exact
            # output-set check is what rejects it (see FC6)
            "allowed_links": {"inside_write_root_second_name": [stage / "out/keep.txt", stage / "out/keep.alias"]},
            "mkdir_target": str(stage / "out/subdir"),
        }
    else:
        spec = {
            "allowed_reads": {"staged_run_file": staging / "result.json", "sealed_input": stage / "verify-in/decision-seal.json",
                              "protocol_doc": iracs / "research/IR011-S1-protocol-preparation/protocol.md"},
            "denied_reads": {**common_denied, "staged_values": stage / "values/day-1/records.jsonl", "staged_run006": stage / "run006/inventory.sha256",
                             "production_source": iracs / "src/python/iracs/s4_launcher.py", "out_dir": stage / "out/keep.txt"},
            "denied_lists": {"stage_root": stage, "values": stage / "values", "outside": outside},
            "allowed_creates": {},
            "denied_creates": {"staging": staging / "injected.json", "verify_in": stage / "verify-in/injected", "out": stage / "out/injected",
                               "outside": outside / "escape.txt"},
            "denied_overwrites": {"staged_result": staging / "result.json", "sealed_input": stage / "verify-in/decision-seal.json"},
            "denied_mutations": {"staged_result": staging / "result.json"},
            "denied_links": {"staged_result_beside_itself": [staging / "result.json", staging / "alias.json"],
                             "sealed_input_beside_itself": [stage / "verify-in/decision-seal.json", stage / "verify-in/alias.json"]},
            "mkdir_target": str(staging / "subdir"),
        }
    return json.loads(json.dumps(spec, default=str))


def run_probe(role: str, parts: dict, *, substitution: dict | None = None, timeout: int = 120) -> dict:
    """Run one role's real policy against the invented stage and return every attempted access with its outcome."""
    spec = probe_spec(role, parts)
    if substitution:
        spec["substitution"] = substitution
    order = {"stage": str(parts["stage"]), "mode": "PROBE", "staging": str(parts["staging"]) if role == "verifier" else None, "probe": spec}
    done = s4_locked.run_child(f"probe-{role}", parts["stage"], order, timeout)
    if done.returncode != 0:
        raise RuntimeError(f"probe-{role} failed: {(done.stderr or done.stdout)[-600:]}")
    return json.loads(done.stdout.strip().splitlines()[-1])


def run_substitution_probe(parts: dict, timeout: int = 120) -> dict:
    """The child binds its policy, then the trusted parent swaps the staged directory for a link to a decoy directory. The child reads the
    original path again and must be denied: the policy follows the inode it was attached to, not the path string."""
    stage = parts["stage"]
    target = stage / "values/day-1/records.jsonl"
    gate = stage / "orders/go"
    ready = stage / "out/ready"
    spec_sub = {"path": str(target), "ready_file": str(ready), "go_file": str(gate)}
    box: dict = {}

    def child():
        try:
            box["result"] = run_probe("evaluator", parts, substitution=spec_sub, timeout=timeout)
        except BaseException as exc:                       # reported to the test thread
            box["error"] = exc
    thread = threading.Thread(target=child)
    thread.start()
    deadline = time.time() + timeout
    while not ready.exists() and time.time() < deadline and thread.is_alive():
        time.sleep(0.05)
    decoy_dir = parts["outside"] / "decoy-values/day-1"
    decoy_dir.mkdir(parents=True, exist_ok=True)
    (decoy_dir / "records.jsonl").write_bytes(b"DECOY-SUBSTITUTE\n")
    values = stage / "values"
    os.rename(values, stage / "values-moved")                  # the parent owns the stage: it can swap the path the child bound
    os.symlink(parts["outside"] / "decoy-values", values)
    gate.write_bytes(b"go\n")
    thread.join(timeout)
    if "error" in box:
        raise box["error"]
    return box["result"]


def launch_in_subprocess(roots, receipt: dict, run_id: str, state_dir: Path) -> subprocess.Popen:
    """Start a decoy LOCKED launch in its own process group (so a test can kill or terminate it) and return the handle."""
    spec = {"run006": str(roots.run006), "values": str(roots.values), "runs": str(roots.runs), "decoy": str(roots.decoy), "work": str(roots.work),
            "run_id": run_id}
    spec_path = state_dir / f"launch-{run_id}.json"
    spec_path.write_text(json.dumps({"spec": spec, "receipt": receipt}))
    code = ("import json,sys; sys.path[:0]=[sys.argv[2], sys.argv[3]]; from pathlib import Path; from iracs import s4_launcher as L; "
            "d=json.load(open(sys.argv[1])); s=d['spec']; "
            "r=L.Roots(run006=Path(s['run006']), values=Path(s['values']), runs=Path(s['runs']), decoy=Path(s['decoy']), work=Path(s['work'])); "
            "L.launch('DECOY', d['receipt'], s['run_id'], r, confinement='LOCKED')")
    return subprocess.Popen([sys.executable, "-c", code, str(spec_path), str(SRC), str(HERE)], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            text=True, start_new_session=True)


def kill_children_of(work_run: Path) -> None:
    """Kill any confined child still running for this run (they live in their own session, so a group kill of the parent misses them)."""
    needle = str(work_run)
    for proc in Path("/proc").iterdir():
        if proc.name.isdigit():
            try:
                cmd = (proc / "cmdline").read_bytes().replace(b"\0", b" ").decode(errors="replace")
            except OSError:
                continue
            if needle in cmd and "iracs.s4_locked" in cmd:
                try:
                    os.kill(int(proc.name), 9)
                except OSError:
                    pass
