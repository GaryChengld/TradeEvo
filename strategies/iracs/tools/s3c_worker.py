"""IR011-S3-C confined per-date worker (Linux, WSL2 ext4). One fresh process per decision date; never reused.

Usage: python3 s3c_worker.py MANIFEST STAGE GRANTS_JSON OUT DAY BINDING_JSON
Reads its arguments, imports everything it needs, then applies Landlock (read: the granted files only; write: OUT only)
and seccomp, then derives that one date. Exit status 0 only when the daily result was written.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(REPO / "strategies/iracs/src/python")]
from iracs import sandbox  # noqa: E402
from iracs.s3_worker import run_worker  # noqa: E402


def main(manifest: str, stage: str, grants_json: str, out: str, day: str, binding_json: str) -> int:
    grants = json.loads(Path(grants_json).read_bytes())
    binding = json.loads(binding_json)
    run_worker(manifest, stage, grants, out, day, binding, sandbox.restrict)
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:7]))
