"""Run MR007 Stage 1 on opened SPX profiles without opening option artifacts."""

import argparse
from datetime import datetime, timezone
from uuid import uuid4

from feature_analysis.association import quantiles
from pattern_discovery.pricing_clock import market_grid
from pattern_discovery.sources import jsonlines, opened_profiles
from pattern_discovery.stats import BlockSummary
from phase1.reporting import write_json
from signal_experiments.source import frozen as signal_specification
from summarize_morning import csv_rows
from underlying_risk.market import CORE, HORIZON_KEYS, SIDES, comparisons, directional, market_rows
from underlying_risk.source import OUTPUT, PREREGISTRATION, digest, fingerprints, frozen, market_inputs

SOURCES = ("run_mr007_market.py", "underlying_risk/market.py", "underlying_risk/source.py",
           "formation_diagnosis/structure.py", "pattern_discovery/market.py", "feature_analysis/features.py",
           "pattern_discovery/stats.py", "feature_analysis/association.py", "signal_experiments/engine.py")


def risk_summary(rows):
    for scope, sample in (("primary", rows), ("core", [row for row in rows if row["entry"] < CORE])):
        for side in SIDES:
            for horizon in HORIZON_KEYS:
                paths = [row for row in sample if row["paths"].get(horizon)]
                outcomes = [directional(row["paths"][horizon], side, row["levels"][side]) for row in paths]
                penetrations = [row["boundary_penetrated"] for row in outcomes if row["boundary_penetrated"] is not None]
                yield {"scope": scope, "side": side, "horizon": horizon, "scheduled": len(sample),
                       "assessed": len(outcomes), "sessions": len({row["day"] for row in paths}),
                       "boundary_support": len(penetrations), "boundary_penetrations": sum(penetrations),
                       "duration": quantiles([row["paths"][horizon]["duration_minutes"] for row in paths])
                       if horizon == "deadline" else None,
                       **{key: quantiles([row[key] for row in outcomes]) for key in
                          ("signed_return_bp", "adverse_bp", "favorable_bp")}}


def run(days):
    spec = frozen()
    signal_config, signal_hashes = signal_specification()
    authorized, audit, parents = market_inputs()
    dates = sorted(set(days)) if days else authorized
    if not set(dates).issubset(authorized) or OUTPUT.resolve() != OUTPUT:
        raise ValueError("outside the authorized dates or generated output directory")
    now = datetime.now(timezone.utc)
    run_id = now.strftime("%Y%m%dT%H%M%SZ") + "-" + uuid4().hex[:10]
    root = OUTPUT / "runs" / run_id
    root.mkdir(parents=True)
    files = ("market-days.jsonl.gz", "market-comparisons.csv", "market-coverage.csv", "market-summary.json", "market-risk.csv")
    source = fingerprints(SOURCES)
    manifest = {"status": "started", "stage": "market_only", "run_id": run_id, "dates": dates,
                "preregistration": PREREGISTRATION, "specification_sha256": spec, "parents_sha256": parents,
                "signal_specification_sha256": signal_hashes, "source_sha256": source}
    write_json(root / "manifest.json", manifest)
    print(f"MR007 market-only run {run_id}", flush=True)
    try:
        archive = [market_rows(day, market_grid(profile["observations"]), signal_config)
                   for day, profile in opened_profiles(audit, dates)]
        rows = [row for record in archive for row in record["rows"]]
        estimates = comparisons(rows, signal_config, BlockSummary(dates))
        coverage = [record["coverage"] for record in archive]
        jsonlines(root / files[0], archive)
        csv_rows(root, files[1], estimates)
        csv_rows(root, files[2], coverage)
        summary = {"days": len(dates), "rows": len(rows), "observed_entries": sum(row["spot"] is not None for row in rows),
                   "assessed_by_horizon": {h: sum(day["assessed"][h] for day in coverage) for h in coverage[0]["assessed"]},
                   "assessed_days": {h: sum(day["assessed"][h] > 0 for day in coverage) for h in coverage[0]["assessed"]},
                   "core_30m": sum(row["entry"] < CORE and "30" in row["paths"] for row in rows),
                   "days_with_missing_terminal": sum(bool(day["missing_tail_bars"]) for day in coverage),
                   "primary": [row for row in estimates if "verdict" in row]}
        write_json(root / files[3], summary)
        csv_rows(root, files[4], list(risk_summary(rows)))
        if source != fingerprints(SOURCES) or frozen() != spec or market_inputs()[2] != parents:
            raise ValueError("MR007 market-only sources changed during the run")
        manifest.update(status="completed", outputs_sha256={file: digest((root / file).read_bytes()) for file in files})
    except BaseException as error:
        manifest.update(status="failed", error=str(error))
        raise
    finally:
        write_json(root / "manifest.json", manifest)
    return root


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--day", action="append", help="Repeat for a subset of approved generated days")
    print(run(cli.parse_args().day))
