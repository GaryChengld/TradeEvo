"""Run every test module that the S4 unit-resolution input and the traceability matrix reference, and record the outcome.

Outcome-free: the modules use invented synthetic fixtures only. Usage: python ir011_s4_run_referenced_tests.py MATRIX_JSON OUTPUT_TXT
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

IR = Path(__file__).resolve().parents[1]


def main(matrix_path: str, out_path: str) -> int:
    matrix = json.loads(Path(matrix_path).read_bytes())
    modules = sorted({t.split("::")[0][:-3] for u in matrix["units"] for t in u["test_refs"]})
    lines = [f"modules referenced by the traceability matrix: {len(modules)}"]
    failed = 0
    for module in modules:
        started = time.time()
        proc = subprocess.run([sys.executable, "-m", "unittest", module], cwd=IR / "tests", capture_output=True, text=True,
                              env={**os.environ, "PYTHONPATH": str(IR / "src/python") + os.pathsep + str(IR.parents[1]) + os.pathsep + os.environ.get("PYTHONPATH", "")})
        tail = [line for line in proc.stderr.strip().splitlines() if line][-3:]
        status = "PASS" if proc.returncode == 0 else "FAIL"
        failed += proc.returncode != 0
        lines.append(f"{status} {module} ({time.time() - started:.1f}s) :: " + " | ".join(tail))
    lines.append(f"result: {'ALL_PASS' if not failed else str(failed) + ' MODULE(S) FAILED'}")
    Path(out_path).write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    return failed


if __name__ == "__main__":
    raise SystemExit(main(*sys.argv[1:3]))
