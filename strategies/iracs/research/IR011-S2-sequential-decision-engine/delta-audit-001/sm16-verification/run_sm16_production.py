"""Run the production run_synthetic path on the SM-16 fixture and write its artifacts.

Usage: python -I -B -X utf8 run_sm16_production.py OUTDIR

The production implementation is NOT modified. For bounded cost, the name ``evaluate_comparison``
inside the production engine module is wrapped for this process only: calls for registered primary
comparison PCMP5 (both the block-5 primary run and the block-10 sensitivity run) are delegated,
unchanged, to the real function; every other comparison receives an inert placeholder so that the
other 100-odd bootstraps are not run. ``run_synthetic`` itself, including the code that computes the
BLOCK_SENSITIVE flag, is the unmodified production function. The wrapper records the verdict that
the real function returned *before* the engine added the flag.
"""

from __future__ import annotations

from pathlib import Path
import sys
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import sm16_fixture as fx  # noqa: E402
import ir011_repair002b_fixtures as base  # noqa: E402
import iracs.seqdecision_engine as engine  # noqa: E402
from iracs.seqdecision_config import load_engine_config  # noqa: E402
from iracs.seqdecision_protocol import canonical_json_bytes, load_and_validate_registration  # noqa: E402

ROOT = fx.ROOT
PLACEHOLDER_STATUS = "NOT_RUN_SM16_BOUNDED"


def run(outdir: Path) -> dict:
    registration = load_and_validate_registration(ROOT)
    config = load_engine_config(ROOT)
    receipt = engine.make_synthetic_receipt(registration, fx.CALENDAR)
    days, outcomes = fx.build_days(), fx.build_outcomes()
    real = engine.evaluate_comparison
    log: list[dict] = []

    def bounded(comparison, rows, calendar, core_hash, guards, **kwargs):
        if comparison.id != "PCMP5":
            return {"comparison_id": comparison.id, "status": PLACEHOLDER_STATUS, "verdict": None}
        result = real(comparison, rows, calendar, core_hash, guards, **kwargs)
        log.append({"comparison_id": comparison.id, "population_id": kwargs["population_id"],
                    "block_length": kwargs["block_length"], "stream_id": result["stream_id"],
                    "verdict_returned_by_evaluate_comparison": result["verdict"],
                    "reason_returned": result["reason"], "draw_count": result["draw_count"],
                    "index_sequence_sha256": result["index_sequence_sha256"]})
        return result

    engine.evaluate_comparison = bounded
    try:
        started = time.time()
        result = engine.run_synthetic(days, outcomes, config, registration, receipt, base.registered_guard_statuses())
        seconds = round(time.time() - started, 2)
    finally:
        engine.evaluate_comparison = real
    outdir.mkdir(parents=True, exist_ok=True)
    (outdir / "sm16-result.json").write_bytes(canonical_json_bytes(result))
    (outdir / "sm16-receipt.json").write_bytes(canonical_json_bytes(receipt))
    (outdir / "verifier-inputs.json").write_bytes(canonical_json_bytes(base.export_inputs(days)))
    (outdir / "verifier-outcomes.json").write_bytes(canonical_json_bytes(base.export_outcomes(outcomes)))
    summary = {"production_run_seconds": seconds, "evaluate_comparison_calls_delegated": log,
               "placeholder_status": PLACEHOLDER_STATUS}
    (outdir / "sm16-production-log.json").write_bytes(canonical_json_bytes(summary))
    return summary


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    print(run(Path(sys.argv[1])))
