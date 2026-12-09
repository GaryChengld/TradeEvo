"""Trusted role provisioning on the reviewed non-root Linux backend."""
import os
from pathlib import Path
import subprocess
import sys
from tempfile import mkdtemp

from .access import read_support_projection
from .artifacts import canonical, sha, strict_json
from .release import validate_support
from .runtime import preflight
from .support import VERSION


def _run_role(module, envelope, arguments, quarantine, output_file, probes, *, timeout=180):
    preflight()
    quarantine = Path(quarantine).resolve()
    if quarantine.is_relative_to("/mnt"):
        raise PermissionError("worker inputs require private Linux scratch storage")
    quarantine.mkdir(parents=True, exist_ok=True)
    workspace = Path(mkdtemp(prefix="iracs-role-", dir=quarantine))
    input_path = workspace / "input.json"
    output = workspace / "output"
    output.mkdir()
    payload = canonical(envelope)
    input_path.write_bytes(payload)
    launcher = ('import sys,runpy; sys.path.insert(0,sys.argv.pop(1)); '
                'runpy.run_module(sys.argv.pop(1),run_name="__main__")')
    package_root = Path(__file__).resolve().parents[1]
    command = [sys.executable, "-IB", "-c", launcher, str(package_root), module,
               str(input_path), str(output), *arguments, sha(payload), *map(str, probes)]
    with (workspace / "worker.stdout").open("xb") as stdout, (workspace / "worker.stderr").open("xb") as stderr:
        subprocess.run(command, cwd=workspace, stdout=stdout, stderr=stderr, close_fds=True, timeout=timeout,
                       check=True, env={"LANG": "C.UTF-8", "PATH": os.defpath})
    with (output / output_file).open("rb") as rows:
        return workspace, [strict_json(line) for line in rows]


def run_support(source_root, filename, allowed_dates, digest_map, day, quarantine, *, probes=()):
    validity = read_support_projection(source_root, filename, allowed_dates, digest_map, open_session=day)
    envelope = {"schema": VERSION, "day": day, "close": validity.session.close,
                "source": validity.session.source_status, "contract": validity.version,
                "slots": [[minute, state] for minute, state in validity.slots.items()]}
    workspace, rows = _run_role("iracs.worker", envelope, [day], quarantine, "support.jsonl", probes)
    validate_support(rows, day, validity.version)
    return workspace, rows


def run_matching(envelope, quarantine, *, probes=()):
    _, rows = _run_role("iracs.matching_worker", envelope, [], quarantine, "availability.jsonl", probes)
    return rows
