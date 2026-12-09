"""Synthetic role launcher. The support worker never receives an upstream path."""
import os
from pathlib import Path
import subprocess
import sys
from tempfile import mkdtemp

from .access import read_support_projection
from .artifacts import canonical, sha, strict_json
from .release import validate_support
from .support import VERSION


def run_support(source_root, filename, allowed_dates, digest_map, day, quarantine, *, probes=()):
    """Provision inside the trusted OPEN callback, then delegate support calculation.

    Only fresh, private workspaces are accepted operationally. Artifacts remain
    there for verification, including worker denials or failed output attempts.
    """
    if sys.platform != "linux" or os.geteuid() == 0:
        raise RuntimeError("support role requires the non-root reviewed Linux isolation backend")
    validity = read_support_projection(source_root, filename, allowed_dates, digest_map, open_session=day)
    quarantine = Path(quarantine)
    quarantine.mkdir(parents=True, exist_ok=True)
    workspace = Path(mkdtemp(prefix="synthetic-support-", dir=quarantine))
    input_path = workspace / "projection.json"
    output = workspace / "output"
    output.mkdir()
    envelope = {"schema": VERSION, "day": day, "close": validity.session.close,
                "source": validity.session.source_status, "contract": validity.version,
                "slots": [[minute, state] for minute, state in validity.slots.items()]}
    payload = canonical(envelope)
    input_path.write_bytes(payload)
    launcher = ('import sys,runpy; sys.path.insert(0,sys.argv.pop(1)); '
                'runpy.run_module("iracs.worker",run_name="__main__")')
    package_root = Path(__file__).resolve().parents[1]
    command = [sys.executable, "-IB", "-c", launcher, str(package_root), str(input_path.absolute()),
               str(output.absolute()), day, sha(payload), *map(str, probes)]
    run = subprocess.run(command, cwd=workspace, capture_output=True, close_fds=True, timeout=30)
    (workspace / "worker.stdout").write_bytes(run.stdout)
    (workspace / "worker.stderr").write_bytes(run.stderr)
    run.check_returncode()
    rows = [strict_json(line) for line in (output / "support.jsonl").read_bytes().splitlines()]
    validate_support(rows, day, validity.version)
    return workspace, rows
