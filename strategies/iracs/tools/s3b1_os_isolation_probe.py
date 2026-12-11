"""S3-B1 OS-level isolation probe (Linux, run inside the WSL2 research environment).

Synthetic fixture only. Builds the invented artifact tree on native ext4, grants the process read access
to EXACTLY the manifest-listed files that a chronological run needs (the final calendar date's value file
and the decoy evaluation file are not granted), applies the repository's existing Landlock and seccomp
confinement (``iracs.sandbox.restrict``), then runs the real S3 census inside it and tries forbidden reads.

Usage (WSL):  python3 s3b1_os_isolation_probe.py WORKDIR
Prints one JSON object. No historical artifact is touched.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import socket
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(ROOT / "strategies/iracs/src/python"), str(ROOT / "strategies/iracs/tests")]

import s3b1_fixtures as fx  # noqa: E402
import test_ir011_s3b1 as t  # noqa: E402
from iracs import s3_runner  # noqa: E402
from iracs.sandbox import restrict  # noqa: E402
from iracs.seqdecision_protocol import load_and_validate_amendment_001  # noqa: E402


def attempt(label: str, fn, results: dict) -> None:
    try:
        fn()
        results[label] = "ALLOWED"
    except Exception as exc:  # noqa: BLE001
        results[label] = f"DENIED:{type(exc).__name__}"


def main(work: str) -> dict:
    work_dir = Path(work)
    data, out = work_dir / "data", work_dir / "out"
    out.mkdir(parents=True)
    fixture = fx.Fixture(data)
    registration = load_and_validate_amendment_001(ROOT)
    structural, census, expected, _b = t.synthetic_receipts(fixture, registration)
    last = fx.CALENDAR[-1]
    granted = [str(data / kind / rel) for kind, files in fixture.manifest["inventory"].items()
               for rel in files if not (kind == "values" and rel == f"{last}.jsonl")]
    restrict(granted, str(out))
    results: dict = {"granted_files": len(granted)}
    try:
        run = s3_runner.run_census(root=data, manifest=fixture.manifest, census_receipt=census,
                                   structural_receipt=structural, registration=registration,
                                   expected=expected, binding=fx.SETTING)
        results["census_inside_sandbox"] = "COMPLETED"
        results["decision_seal_sha256"] = run["result"]["decision_seal_sha256"]
    except Exception as exc:  # noqa: BLE001
        results["census_inside_sandbox"] = f"FAILED:{type(exc).__name__}:{exc}"
    attempt("read_evaluation_decoy", lambda: open(data / "evaluation" / f"{fx.CALENDAR[0]}.jsonl", "rb").read(), results)
    attempt("read_final_date_values", lambda: open(data / "values" / f"{last}.jsonl", "rb").read(), results)
    attempt("read_unlisted_path", lambda: open(work_dir / "data" / "forecast" / "nope.jsonl", "rb").read(), results)
    attempt("read_outside_tree", lambda: open("/etc/hostname", "rb").read(), results)
    attempt("write_outside_output", lambda: open(work_dir / "escape.txt", "wb").write(b"x"), results)
    attempt("create_socket", lambda: socket.socket(socket.AF_INET, socket.SOCK_STREAM), results)
    attempt("granted_file_read_still_works", lambda: open(data / "forecast" / f"{fx.CALENDAR[0]}.jsonl", "rb").read(), results)
    return results


if __name__ == "__main__":
    print(json.dumps(main(sys.argv[1]), sort_keys=True))
