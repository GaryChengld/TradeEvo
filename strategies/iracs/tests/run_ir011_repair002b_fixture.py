"""Run one Repair 002-B synthetic fixture end to end and write its artifacts.

Usage: python -I -B -X utf8 run_ir011_repair002b_fixture.py {main|small} OUTDIR

Writes the canonical synthetic result, the S2 receipt and the outcome-free
verifier inputs and outcomes exports. Every input is invented; no research
artifact is read.
"""

from __future__ import annotations

from pathlib import Path
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(ROOT / "strategies/iracs/src/python"), str(HERE), str(ROOT)]

import ir011_repair002b_fixtures as fixtures  # noqa: E402
from iracs.seqdecision_config import load_engine_config  # noqa: E402
from iracs.seqdecision_engine import make_synthetic_receipt, run_synthetic  # noqa: E402
from iracs.seqdecision_protocol import canonical_json_bytes, load_and_validate_registration  # noqa: E402


def build(which: str):
    calendar = fixtures.MAIN_CALENDAR if which == "main" else fixtures.SMALL_CALENDAR
    days = fixtures.build_days(which, calendar, r0_exact_quantiles=(which == "main"))
    return calendar, days, fixtures.build_outcomes(which, days)


def run(which: str, outdir: Path) -> dict:
    calendar, days, outcomes = build(which)
    registration = load_and_validate_registration(ROOT)
    config = load_engine_config(ROOT)
    receipt = make_synthetic_receipt(registration, calendar)
    started = time.time()
    result = run_synthetic(days, outcomes, config, registration, receipt,
                           fixtures.registered_guard_statuses())
    elapsed = round(time.time() - started, 3)
    outdir.mkdir(parents=True, exist_ok=True)
    (outdir / "synthetic-result.json").write_bytes(canonical_json_bytes(result))
    (outdir / "synthetic-s2-receipt.json").write_bytes(canonical_json_bytes(receipt))
    (outdir / "verifier-inputs.json").write_bytes(canonical_json_bytes(fixtures.export_inputs(days)))
    (outdir / "verifier-outcomes.json").write_bytes(canonical_json_bytes(fixtures.export_outcomes(outcomes)))
    return {"fixture": which, "run_seconds": elapsed}


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in {"main", "small"}:
        raise SystemExit(__doc__)
    print(run(sys.argv[1], Path(sys.argv[2])))
