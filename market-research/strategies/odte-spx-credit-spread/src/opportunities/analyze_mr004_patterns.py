"""Analyze MR004 patterns only after a completed H04 clock review."""

import argparse
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from uuid import uuid4
from xml.etree import ElementTree

import numpy as np
import scipy

from feature_analysis.inputs import segment
from phase1.reporting import write_json
from post_open.source import RUN_ID, read_bytes, read_json
from summarize_morning import csv_rows
from pattern_discovery.charts import cases, case_chart
from pattern_discovery.clock_summary import compare_parent
from pattern_discovery.comparisons import forward_statistics, or_contexts, pattern_statistics, return_profiles
from pattern_discovery.market import build_market
from pattern_discovery.match_audit import match_audit
from pattern_discovery.risk import analyze_risk
from pattern_discovery.sources import clock_cells, clock_input, jsonlines, mr003_data, opened_profiles
from pattern_discovery.stats import BlockSummary


def fingerprints():
    here = Path(__file__).resolve()
    paths = (here, *sorted(here.with_name("pattern_discovery").glob("*.py")))
    return {p.name: sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest() for p in paths}


def analyze(clock_id, review_id):
    root, manifest, audit, clock_sha = clock_input(clock_id)
    if not RUN_ID.fullmatch(review_id):
        raise ValueError("expected a generated H04 review ID")
    review = root / "clock-review" / review_id
    h04 = read_json(review / "manifest.json")
    h04_digest = sha256(read_bytes(review / "overview.json")).hexdigest()
    if ((h04["status"], h04["clock_run"], h04["review"], h04["clock_sha256"], h04["overview_sha256"])
            != ("completed", clock_id, review_id, clock_sha, h04_digest)):
        raise ValueError("complete H04 review required")
    src = fingerprints()
    rows = list(clock_cells(root, manifest))
    prior, parent_hashes = mr003_data()
    if h04["mr003_sha256"] != parent_hashes or len(rows) != h04["verified_cells"]:
        raise ValueError("H04 reviewed different parent inputs or row coverage")
    compare_parent(rows, prior["complete-candidate-policy-universe"])
    del prior["complete-candidate-policy-universe"]
    features = {r["feature_id"]: r for r in prior["causal-feature-snapshots"]}
    ctx, future, charts = build_market(opened_profiles(audit, manifest["days"]), features)
    if ctx.keys() != future.keys() or set(ctx) != {r["feature_id"] for r in rows}:
        raise ValueError("entry features do not match the frozen clock sample")
    for row in rows:
        row["segment"] = segment(row["entry_second"])
    blocks = BlockSummary(manifest["days"])
    ident = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid4().hex[:10]
    out = root / "pattern-analysis" / ident
    out.mkdir(parents=True)
    state = {"status": "started", "clock_id": clock_id, "review_id": review_id, "analysis_id": ident,
             "review_sha256": h04_digest, "clock_sha256": clock_sha, "mr003_sha256": parent_hashes,
             "source_sha256": src, "numpy": np.__version__, "scipy": scipy.__version__}
    write_json(out / "manifest.json", state)
    print(f"MR004 pattern analysis {ident} {out}", flush=True)
    try:
        print("Full-population patterns, market context, and forward SPX", flush=True)
        patterns = pattern_statistics(rows, ctx, blocks)
        or_margin, or_strata = or_contexts(rows, ctx, blocks)
        for file, lines in (("pattern-statistics", patterns), ("entry-return-populations", return_profiles(rows, ctx)),
                            ("opening-range-context", or_margin), ("opening-range-conditional", or_strata),
                            ("forward-horizons", forward_statistics(rows, ctx, future))):
            csv_rows(out, file + ".csv", lines)
        print("Continuous marked risk and common-horizon adverse excursion", flush=True)
        csv_rows(out, "risk-associations.csv", analyze_risk(rows, ctx, future, blocks))
        print("MR003 matching and pricing control audit", flush=True)
        cohorts, effects, refs = match_audit(rows, ctx, future, prior, blocks)
        csv_rows(out, "matching-cohort-coverage.csv", cohorts)
        csv_rows(out, "matching-sensitivities.csv", effects)
        jsonlines(out / "alternative-matches.jsonl.gz", refs)
        jsonlines(out / "entry-pattern-features.jsonl.gz", ({"feature_id": fid, **f} for fid, f in ctx.items()))
        jsonlines(out / "observed-spx-forward-paths.jsonl.gz", ({"feature_id": fid, **f} for fid, f in future.items()))
        gallery = out / "charts"
        gallery.mkdir()
        selected = cases(rows, ctx, future, charts)
        for case in selected:
            filename = f"{case['pattern']}-{case['side'].lower()}-{case['cohort']}-{case['date']}.svg"
            case_chart(gallery / filename, case, charts[case["date"]])
            ElementTree.parse(gallery / filename)
        write_json(out / "case-studies.json", selected)
        if src != fingerprints() or clock_sha != clock_input(clock_id)[-1]:
            raise ValueError("input or analysis source changed during run")
        state.update(status="completed", cells=len(rows), timestamps=len(ctx), dates=len(manifest["days"]),
                     pattern_rows=len(patterns), match_rows=len(effects), charts=len(selected))
    except BaseException as error:
        state.update(status="failed", error=str(error))
        raise
    finally:
        write_json(out / "manifest.json", state)
    print(f"Completed {ident}: {len(rows)} cells and {len(selected)} charts", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("clock_run")
    parser.add_argument("clock_review")
    args = parser.parse_args()
    analyze(args.clock_run, args.clock_review)
