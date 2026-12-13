"""IR011-S4 locked production execution (Final Execution Controls, delta audit 001 A01, A03, A04, A06, A07).

The delta audit found that Python module privacy and a process-local tag cannot be an access boundary: the launcher, the evaluator and the
verifier shared one interpreter, one user and every file that user can open. This module moves the boundary to the operating system, using the
infrastructure already accepted for S3-C and G1 (WSL2 Ubuntu, Landlock ABI 3, seccomp, native ext4):

  trusted parent   authenticates every identity, receipt and the evidence before it reserves a run id or creates any output; then stages exactly
                   the authenticated bytes (code, protocol documents, sealed RUN-006 files, the 148 value files) into a private 0700 work area
                   on ext4, read-only, through descriptor-relative resolution (``s4_fsafe``), re-hashing everything it staged.
  evaluator child  a fresh ``python -I -B`` process running the staged code. After every import it applies Landlock (read-only access to the
                   staged trees, create-only write access to its own ``out`` directory; no remove, rename, link, directory creation or exec) and
                   seccomp (no sockets, ptrace or process memory access). Only then does it read a value file, validate it (UNTIL_1545 integrity
                   inspection happens here and only here), evaluate and write three files.
  verifier child   a separate fresh process with a different policy: read-only access to the staged run files, the sealed inputs and the
                   protocol documents; no write access at all. It prints its report; the parent writes it.
  trusted parent   re-authenticates the staged inputs and every output, cross-checks the run against expectations it derived itself, publishes
                   by rename on the same filesystem and writes the completion seal last through the exclusive write-once publisher.

Landlock rules bind to the inode of each directory or file (``O_PATH`` + ``O_NOFOLLOW``), not to a path string, so replacing a staged path
afterwards does not move the rule. Landlock does not mediate ``stat``: the existence and size of denied paths stay observable, and the trusted
parent itself runs unconfined while it authenticates and copies (the G1 pattern). The operator account keeps OS access to the sealed roots; the
fixed roots, their privacy checks and a dedicated account for the scoring run are an owner operational control (see the handoff).
"""
from __future__ import annotations

import contextlib
import json
import os
import shutil
import signal
import stat
import subprocess
import sys
import time
from hashlib import sha256
from pathlib import Path
from typing import Any, Mapping

from . import s4_fsafe
from .s3_broker import canonical

BOOT = ("import sys; sys.path.insert(0, sys.argv[1]); "
        "from iracs.s4_locked import child_main; child_main(sys.argv[2], sys.argv[3])")
CHILD_ENV = {"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8", "PYTHONDONTWRITEBYTECODE": "1"}
EVALUATOR_OUTPUTS = ("result.json", "verifier-outcomes.json", "verifier-inputs.json")
EVALUATOR_TIMEOUT_S = 6 * 3600
VERIFIER_TIMEOUT_S = 2 * 3600


def _sha(data: bytes) -> str:
    return sha256(data).hexdigest()


# ---------------------------------------------------------------------------------------------------------------- policies (shared by the real roles and the probes)
def policy(role: str, stage: Path, *, staging: Path | None = None, decoy: bool = False) -> dict[str, list[str]]:
    """The OS access of one role. Every right not listed is denied. The same function builds the real policy and the probe's policy."""
    iracs = stage / "repo/strategies/iracs"
    if role == "evaluator":
        reads = [stage / "repo", stage / "run006", stage / "values"] + ([stage / "decoy"] if decoy else [])
        return {"read_dirs": [str(p) for p in reads], "write_dirs": [str(stage / "out")]}
    if role == "verifier":
        if staging is None:
            raise ValueError("the verifier policy needs the staging directory it reads")
        return {"read_dirs": [str(staging), str(stage / "verify-in"), str(iracs / "research/IR011-S1-protocol-preparation")], "write_dirs": []}
    raise ValueError(f"unknown role {role}")


def _preload() -> None:
    """Everything the confined code can need is imported now, because an import after the policy is a file read the policy may refuse."""
    import argparse, base64, binascii, collections, copy, dataclasses, datetime, decimal, fractions, functools, hashlib, hmac, itertools, json as _json  # noqa: E401,F401
    import math, operator, re, secrets, statistics, struct, types, typing  # noqa: E401,F401
    import codecs
    for codec in ("ascii", "utf-8", "latin-1"):
        codecs.lookup(codec)                              # loads encodings.<codec>; str.decode("ascii") alone takes a fast path that does not
    _json.loads(_json.dumps({"a": [1, "b", None]}, sort_keys=True))
    decimal.Decimal("1.5") + decimal.Decimal(1)
    fractions.Fraction(1, 3) + 1
    from . import (s3_broker, s3_receipts, s4_launcher, s4_outcome_adapter, s4_receipts, s4_runner, seqdecision_config,  # noqa: F401
                   seqdecision_engine, seqdecision_evaluation, seqdecision_inputs, seqdecision_policy, seqdecision_protocol,
                   seqdecision_resampler)


# ---------------------------------------------------------------------------------------------------------------- the confined children
def child_main(role: str, order_path: str) -> None:
    """Entry point of every locked child. The child only ever runs the code staged for it; anything else is refused."""
    order = json.loads(Path(order_path).read_bytes())
    stage = Path(order["stage"])
    here = Path(__file__).resolve()
    if here != (stage / "repo/strategies/iracs/src/python/iracs/s4_locked.py").resolve():
        raise SystemExit("STOP: the child is not running the staged code")
    sys.dont_write_bytecode = True
    if role == "evaluator":
        _evaluator(order, stage)
    elif role == "verifier":
        _verifier(order, stage)
    elif role.startswith("probe-"):
        _probe(role, order, stage)
    else:
        raise SystemExit(f"STOP: unknown role {role}")


def child_gate(order: Mapping[str, Any], receipt: Mapping[str, Any], trusted: Mapping[str, Any]):
    """The confined evaluator's receipt gate. It has no repository, so it admits only the implementation commit the trusted parent bound into the
    receipt and put in the work order; the record check inside ``authenticate_receipt`` requires that same commit."""
    from . import s4_launcher as L
    bound = receipt["bindings"]["implementation_commit"]
    return L.authenticate_receipt(order["mode"], receipt, trusted, order["run_id"],
                                  implementation_ok=lambda commit: commit == bound == order["implementation_commit"])


def _evaluator(order: Mapping[str, Any], stage: Path) -> None:
    _preload()
    from . import s4_launcher as L
    from . import sandbox
    from .s4_launcher import canonical as canon
    sandbox.restrict_policy(**policy("evaluator", stage, decoy=order["mode"] == "DECOY"))
    L.mark_confined()
    mode, run_id, receipt = order["mode"], order["run_id"], order["receipt"]
    trusted = dict(order["trusted"])
    if order["mode"] == "DECOY":
        trusted["_decoy_root"] = str(stage / "decoy")
    roots = L.Roots(run006=stage / "run006", values=stage / "values", runs=stage / "out",
                    decoy=stage / "decoy" if mode == "DECOY" else None)
    ctx = child_gate(order, receipt, trusted)
    steps = L._outcome_free_steps(mode, roots, trusted)                 # the full outcome-free chain again, inside the confinement
    decisions = steps["decisions"]
    gate_cells, diag_cells = L.load_values(ctx, steps["entries"], roots.values, trusted["value_contract"], decisions["calendar"])
    result = L.evaluate_run(ctx, receipt, steps, gate_cells, diag_cells, trusted)
    outputs = {"result.json": canon(result), "verifier-outcomes.json": canon(L.export_outcomes(gate_cells, diag_cells)),
               "verifier-inputs.json": canon(L.export_inputs(decisions["data"]))}
    out = stage / "out"
    written = {}
    for name, data in outputs.items():
        fd = os.open(out / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        try:
            os.write(fd, data)
            os.fsync(fd)
        finally:
            os.close(fd)
        written[name] = _sha(data)
    print(json.dumps({"status": "DONE", "written": written, "value_files_read": L.value_reads(),
                      "decisions_equal_sealed": True, "dates": len(decisions["calendar"])}, sort_keys=True))


def _verifier(order: Mapping[str, Any], stage: Path) -> None:
    import argparse, hashlib, importlib.util  # noqa: E401,F401
    from fractions import Fraction  # noqa: F401
    from . import sandbox
    verifier_path = stage / "repo/strategies/iracs/tests/verify_ir011_synthetic_result.py"
    if _sha(verifier_path.read_bytes()) != order["verifier_sha256"]:
        raise SystemExit("STOP: the staged verifier is not the pinned verifier")
    sys.path.insert(0, str(verifier_path.parent))
    spec = importlib.util.spec_from_file_location("s4_pinned_verifier", verifier_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)                      # imports reference_jdmb and the standard library now, not under the policy
    staging = Path(order["staging"])
    sandbox.restrict_policy(**policy("verifier", stage, staging=staging))
    sys.argv = ["verify", "--profile", order["profile"], str(staging / "result.json"), "--outcomes", str(staging / "verifier-outcomes.json"),
                "--inputs", str(staging / "verifier-inputs.json"), "--receipt", str(staging / "receipt.json"),
                "--registry", str(stage / "verify-in/registry.json"), "--projection", str(stage / "verify-in/guard-projection.json"),
                "--sealed-decisions", str(stage / "verify-in/decision-seal.json")]
    module.main()


def _attempt(results: dict, label: str, action, expect: str) -> None:
    try:
        action()
        outcome = "ALLOWED"
    except PermissionError:
        outcome = "DENIED:PermissionError"
    except OSError as exc:
        outcome = f"DENIED:OSError:{exc.errno}"
    results[label] = {"outcome": outcome, "expected": expect, "pass": outcome.startswith(expect)}


def _probe(role: str, order: Mapping[str, Any], stage: Path) -> None:
    """Attempt allowed and forbidden accesses from inside the real policy of ``role`` (probe-evaluator, probe-verifier). Invented data only."""
    import socket
    from . import sandbox
    _preload()
    spec = order["probe"]
    results: dict[str, Any] = {}
    kind = role.split("-", 1)[1]
    if kind == "verifier":
        import importlib.util
        verifier_path = stage / "repo/strategies/iracs/tests/verify_ir011_synthetic_result.py"
        sys.path.insert(0, str(verifier_path.parent))
        module_spec = importlib.util.spec_from_file_location("s4_pinned_verifier", verifier_path)
        module = importlib.util.module_from_spec(module_spec)
        module_spec.loader.exec_module(module)
    staging = Path(order["staging"]) if order.get("staging") else None
    sandbox.restrict_policy(**policy(kind, stage, staging=staging, decoy=order["mode"] == "DECOY"))
    for label, path in spec["allowed_reads"].items():
        _attempt(results, f"read_{label}", lambda path=path: Path(path).read_bytes(), "ALLOWED")
    for label, path in spec["denied_reads"].items():
        _attempt(results, f"read_denied_{label}", lambda path=path: Path(path).read_bytes(), "DENIED")
    for label, path in spec["denied_lists"].items():
        _attempt(results, f"list_denied_{label}", lambda path=path: os.listdir(path), "DENIED")
    for label, path in spec["allowed_creates"].items():
        _attempt(results, f"create_{label}", lambda path=path: Path(path).write_bytes(b"1"), "ALLOWED")
    for label, path in spec["denied_creates"].items():
        _attempt(results, f"create_denied_{label}", lambda path=path: open(path, "xb").write(b"x"), "DENIED")
    for label, path in spec["denied_overwrites"].items():
        _attempt(results, f"overwrite_denied_{label}", lambda path=path: open(path, "r+b").write(b"x"), "DENIED")
    for label, path in spec.get("denied_mutations", {}).items():
        _attempt(results, f"unlink_denied_{label}", lambda path=path: os.unlink(path), "DENIED")
        _attempt(results, f"rename_denied_{label}", lambda path=path: os.rename(path, str(path) + ".moved"), "DENIED")
        _attempt(results, f"symlink_denied_{label}", lambda path=path: os.symlink(path, str(path) + ".sym"), "DENIED")
    for label, (source, target) in spec.get("denied_links", {}).items():
        _attempt(results, f"hardlink_denied_{label}", lambda source=source, target=target: os.link(source, target), "DENIED")
    for label, (source, target) in spec.get("allowed_links", {}).items():
        _attempt(results, f"hardlink_{label}", lambda source=source, target=target: os.link(source, target), "ALLOWED")
    _attempt(results, "mkdir_denied_in_write_root", lambda: os.mkdir(spec["mkdir_target"]), "DENIED")
    _attempt(results, "read_outside_every_root", lambda: open("/etc/hostname", "rb").read(), "DENIED")
    _attempt(results, "exec_another_program", lambda: subprocess.run(["/bin/true"], check=True), "DENIED")
    _attempt(results, "create_inet_socket", lambda: socket.socket(socket.AF_INET, socket.SOCK_STREAM), "DENIED")
    _attempt(results, "create_udp_socket", lambda: socket.socket(socket.AF_INET, socket.SOCK_DGRAM), "DENIED")
    _attempt(results, "create_unix_socket", lambda: socket.socket(socket.AF_UNIX, socket.SOCK_STREAM), "DENIED")
    _attempt(results, "create_socketpair", lambda: socket.socketpair(), "DENIED")
    if spec.get("substitution"):
        sub = spec["substitution"]
        Path(sub["ready_file"]).write_bytes(b"ready\n")          # an allowed create in the write root
        deadline = time.time() + 60
        while not os.path.exists(sub["go_file"]) and time.time() < deadline:      # stat is not mediated; the parent swaps the staged path now
            time.sleep(0.05)
        _attempt(results, "read_after_path_substitution", lambda: Path(sub["path"]).read_bytes(), "DENIED")
    print(json.dumps({"results": results, "role": kind}, sort_keys=True))


# ---------------------------------------------------------------------------------------------------------------- staging
def _write_private(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o400)
    try:
        os.write(fd, data)
        os.fsync(fd)
    finally:
        os.close(fd)


def _lock_tree(root: Path) -> None:
    """Read-only on disk (defence in depth; the enforcement is Landlock)."""
    for dirpath, dirnames, filenames in os.walk(root, topdown=False):
        for name in filenames:
            os.chmod(Path(dirpath) / name, 0o400)
        os.chmod(dirpath, 0o500)


def _unlock_and_remove(root: Path) -> None:
    for dirpath, dirnames, filenames in os.walk(root):
        os.chmod(dirpath, 0o700)
    shutil.rmtree(root, ignore_errors=True)


def _tree_digest(*roots: Path) -> str:
    rows = []
    for root in roots:
        for path in sorted(p for p in root.rglob("*") if p.is_file()):
            rows.append([str(path.relative_to(root.parent)), _sha(path.read_bytes())])
    return _sha(canonical(rows))


def stage_inputs(ctx, trusted: Mapping[str, Any], steps: Mapping[str, Any], roots, run_work: Path) -> dict[str, Any]:
    """Create the private work area. Each byte comes from a source that was already authenticated by hash, and is re-checked as it is copied."""
    from . import s4_launcher as L
    ir = L.IR
    staged: list[list[str]] = []

    def put(dest: Path, data: bytes, expected: str | None = None) -> None:
        if expected is not None and _sha(data) != expected:
            raise L.IntegrityFailure("stage", f"{dest.name} changed between authentication and staging")
        _write_private(dest, data)
        staged.append([str(dest.relative_to(run_work)), _sha(data)])

    package = {row["path"]: row["sha256"] for row in trusted["_package_files"]}
    for rel, expected in package.items():
        data = (ir / rel).read_bytes()
        if _sha(data.replace(b"\r\n", b"\n")) != expected:
            raise L.IntegrityFailure("stage", f"execution package file changed after identification: {rel}")
        put(run_work / "repo/strategies/iracs" / rel, data)
    decoy = ctx.mode == "DECOY"
    for key, rel in trusted["_files"].items():
        source = L._locate_trusted(trusted, key)
        if not source.is_file():
            continue                                                       # ABSENT evidence (the owner record) stays absent in the stage
        data = L.staged_source_bytes(trusted, key, source)               # the evidence files: the authenticated snapshot, not a second read
        expected = trusted["_file_sha256"].get(key)
        if key == "guard_projection":
            data = L.sealed_form(data, trusted["guard_projection_sha256"])
            if data is None:
                raise L.IntegrityFailure("stage", "guard projection does not have its pinned identity")
        if decoy and (Path(roots.decoy) / rel).is_file():
            put(run_work / "decoy" / rel, data, expected)
        elif not (run_work / "repo/strategies/iracs" / rel).exists():
            put(run_work / "repo/strategies/iracs" / rel, data, expected)
    for rel, data in steps["decisions"]["captured"].items():              # the bytes the parent authenticated, not a second read
        put(run_work / "run006" / rel, data)
    verify_in = run_work / "verify-in"
    put(verify_in / "registry.json", L._locate_trusted(trusted, "registry").read_bytes(), trusted["_file_sha256"]["registry"])
    put(verify_in / "guard-projection.json", L.sealed_form(L._locate_trusted(trusted, "guard_projection").read_bytes(),
                                                          trusted["guard_projection_sha256"]) or b"", trusted["guard_projection_sha256"])
    put(verify_in / "decision-seal.json", steps["decisions"]["captured"]["decision-seal.json"], trusted["census_decision_seal_sha256"])
    for entry in steps["entries"]:                                         # values: one resolved descriptor each, length and hash checked before staging
        L._VALUE_READS[0] += 1
        data = L._read_authenticated(Path(roots.values), entry["path"], entry["sha256"], entry["length_bytes"])
        put(run_work / "values" / entry["path"], data, entry["sha256"])
    os.mkdir(run_work / "out", 0o700)
    os.mkdir(run_work / "orders", 0o700)
    for tree in ("repo", "run006", "values", "verify-in", "decoy"):
        if (run_work / tree).is_dir():
            _lock_tree(run_work / tree)
    return {"staged_inputs_sha256": _sha(canonical(sorted(staged))), "staged_files": len(staged)}


# ---------------------------------------------------------------------------------------------------------------- running children
def _limits(parent_pid: int) -> None:
    """In the child, before exec: its own session (so the whole subtree can be signalled), no core file, and a kernel instruction to kill it
    the moment its parent dies (PR_SET_PDEATHSIG). If the parent is already gone the child stops at once."""
    import ctypes
    import resource
    os.setsid()
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    ctypes.CDLL(None, use_errno=True).prctl(1, int(signal.SIGKILL), 0, 0, 0)          # PR_SET_PDEATHSIG
    if os.getppid() != parent_pid:
        os._exit(1)


_CHILDREN: list[subprocess.Popen] = []      # every child this process started and has not yet reaped (the supervisor's table)


def _stat_fields(pid: str) -> tuple[str, int, int] | None:
    """(state, process group, session) of a process from /proc, or None when it is gone or unreadable."""
    try:
        raw = (Path("/proc") / pid / "stat").read_bytes().decode("ascii", "replace")
    except OSError:
        return None
    rest = raw[raw.rindex(")") + 2:].split()
    return rest[0], int(rest[2]), int(rest[3])


def scan_children(needle: str) -> list[dict[str, Any]]:
    """Every live process whose command line names this run's private work area, plus every live process in a session such a process started.
    A zombie is not alive. Returns pid, process group, session and state."""
    found: dict[int, dict[str, Any]] = {}
    sessions: set[int] = set()
    for proc in Path("/proc").iterdir():
        if not proc.name.isdigit() or int(proc.name) == os.getpid():
            continue
        try:
            cmd = (proc / "cmdline").read_bytes().replace(b"\0", b" ").decode("utf-8", "replace")
        except OSError:
            continue
        fields = _stat_fields(proc.name)
        if needle in cmd and fields and fields[0] not in ("Z", "X"):
            found[int(proc.name)] = {"pid": int(proc.name), "pgrp": fields[1], "session": fields[2], "state": fields[0]}
            sessions.add(fields[2])
    for proc in Path("/proc").iterdir():
        if proc.name.isdigit() and int(proc.name) not in found and int(proc.name) != os.getpid():
            fields = _stat_fields(proc.name)
            if fields and fields[2] in sessions and fields[0] not in ("Z", "X"):
                found[int(proc.name)] = {"pid": int(proc.name), "pgrp": fields[1], "session": fields[2], "state": fields[0]}
    return sorted(found.values(), key=lambda row: row["pid"])


def stop_and_prove_children(work_run: Path, *, timeout: float = 20.0) -> list[dict[str, Any]]:
    """Stop every process that belongs to this run (evaluator, verifier and anything they forked) and prove that none is left. Returns what was
    found and killed. Raises, leaving the protected work untouched, if a process survives the kill."""
    from .s4_launcher import LaunchError
    if sys.platform != "linux":
        return []
    needle = str(work_run) + "/"
    killed = scan_children(needle)
    deadline = time.time() + timeout
    while True:
        for row in scan_children(needle):
            with contextlib.suppress(ProcessLookupError, PermissionError):
                os.kill(row["pid"], signal.SIGKILL)
        for child in list(_CHILDREN):
            if child.poll() is not None:
                _CHILDREN.remove(child)
        if not scan_children(needle):
            return [{"pid": row["pid"], "session": row["session"], "found_state": row["state"], "result": "KILLED_AND_GONE"} for row in killed]
        if time.time() > deadline:
            raise LaunchError("recover", f"{len(scan_children(needle))} process(es) of the run are still alive after SIGKILL; protected work is untouched")
        time.sleep(0.05)


def run_child(role: str, run_work: Path, order: Mapping[str, Any], timeout: int, *, stdin: str | None = None) -> subprocess.CompletedProcess:
    order_path = run_work / "orders" / f"{role}.json"
    _write_private(order_path, canonical(dict(order)))
    boot_root = run_work / "repo/strategies/iracs/src/python"
    parent = os.getpid()
    process = subprocess.Popen([sys.executable, "-I", "-B", "-c", BOOT, str(boot_root), role, str(order_path)], cwd=str(run_work / "orders"),
                               env=CHILD_ENV, stdin=subprocess.PIPE if stdin is not None else subprocess.DEVNULL, stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE, text=True, close_fds=True, preexec_fn=lambda: _limits(parent))
    _CHILDREN.append(process)                                                    # supervised from the moment it exists
    try:
        out, err = process.communicate(input=stdin, timeout=timeout)
    except BaseException:
        with contextlib.suppress(ProcessLookupError, PermissionError):
            os.killpg(process.pid, signal.SIGKILL)
        process.wait()
        raise
    finally:
        if process in _CHILDREN and process.poll() is not None:
            _CHILDREN.remove(process)
    return subprocess.CompletedProcess(process.args, process.returncode, out, err)


# ---------------------------------------------------------------------------------------------------------------- the locked launch
def work_order(run_work: Path, ctx, receipt: Mapping[str, Any], trusted: Mapping[str, Any]) -> dict[str, Any]:
    """The evaluator's work order. The implementation commit is the receipt's, exactly as the owner's record bound it."""
    return {"stage": str(run_work), "mode": ctx.mode, "run_id": ctx.run_id, "receipt": dict(receipt),
            "trusted": _json_safe({k: v for k, v in trusted.items() if k != "_evidence_bytes"}),
            "implementation_commit": receipt["bindings"]["implementation_commit"]}


def run_locked(ctx, receipt: Mapping[str, Any], trusted: Mapping[str, Any], steps: Mapping[str, Any], roots) -> dict[str, Any]:
    """Steps 7-9 of the launch, under OS confinement. The run id is already reserved; every identity has been authenticated."""
    from . import s4_launcher as L
    previous = {sig: signal.signal(sig, _raise_interrupt) for sig in (signal.SIGTERM, signal.SIGINT)}
    run_work = Path(roots.work) / ctx.run_id
    work_root = Path(roots.work)
    work_root.mkdir(parents=True, exist_ok=True, mode=0o700)
    try:
        os.mkdir(run_work, 0o700)
        info = stage_inputs(ctx, trusted, steps, roots, run_work)
        before = _tree_digest(*(run_work / t for t in ("repo", "run006", "values", "verify-in") if (run_work / t).is_dir()))
        order = work_order(run_work, ctx, receipt, trusted)
        done = run_child("evaluator", run_work, order, EVALUATOR_TIMEOUT_S)
        if done.returncode != 0:
            detail = L.keep_diagnostics(Path(roots.runs), ctx.run_id, "evaluator", done.returncode, done.stdout or "", done.stderr or "")
            raise L.LaunchError("evaluator", f"the confined evaluator failed (exit {done.returncode}); child output withheld in the protected "
                                             f"diagnostics ({detail['bytes']} bytes, sha256 {detail['sha256']})")
        out_dir = run_work / "out"
        if sorted(p.name for p in out_dir.iterdir()) != sorted(EVALUATOR_OUTPUTS):
            raise L.LaunchError("evaluator", "the evaluator did not produce exactly its three output files")
        outputs = {name: L._read_authenticated(out_dir, name) for name in EVALUATOR_OUTPUTS}
        files = {**outputs, "receipt.json": canonical(dict(receipt))}
        staging, digests = L.stage_outputs(ctx, roots, trusted, receipt, files, "LOCKED")
        v_order = {"stage": str(run_work), "staging": str(staging), "verifier_sha256": trusted["verifier_sha256"],
                   "profile": L.VERIFIER_PROFILE[ctx.mode], "mode": ctx.mode}
        try:
            vdone = run_child("verifier", run_work, v_order, VERIFIER_TIMEOUT_S)
            verification = L.parse_verifier_output(vdone.returncode, vdone.stdout, vdone.stderr)
        except Exception as exc:                                                     # a verifier crash or timeout keeps its evidence
            detail = L.child_output_digest(repr(exc))
            verification = {"exit_code": None, "report": {"status": "FAIL", "error": f"verifier did not run to completion ({type(exc).__name__}); "
                                                                                  f"detail withheld ({detail['bytes']} bytes, sha256 {detail['sha256']})"},
                            "_diagnostic": {"stdout": "", "stderr": repr(exc)}}
        after = _tree_digest(*(run_work / t for t in ("repo", "run006", "values", "verify-in") if (run_work / t).is_dir()))
        if before != after:
            raise L.IntegrityFailure("stage", "a staged input changed while the children ran")
        verification["staged_inputs_sha256"] = info["staged_inputs_sha256"]
        return L.finalize_publication(ctx, roots, trusted, receipt, staging, digests, verification, "LOCKED")
    finally:
        for sig, handler in previous.items():
            signal.signal(sig, handler)
        if run_work.exists():
            stop_and_prove_children(run_work)               # both roles are proved stopped before any protected work is removed
            _unlock_and_remove(run_work)                                             # the staged value copies never outlive the run


def _raise_interrupt(signum, frame):
    raise KeyboardInterrupt(f"interrupted by signal {signum}")


def _json_safe(value: Any) -> Any:
    return json.loads(json.dumps(value, sort_keys=True, default=str))
