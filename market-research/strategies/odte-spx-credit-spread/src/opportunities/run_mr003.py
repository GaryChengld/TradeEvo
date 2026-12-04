"""Build and analyze MR003 from the frozen opened-sample parent outputs."""

from collections import Counter, defaultdict
from datetime import datetime, timezone
from hashlib import sha256
import gzip
import json
from pathlib import Path
import sys
from uuid import uuid4
from xml.etree import ElementTree

import numpy as np
import scipy

from feature_analysis.association import (
    BLOCK, N_RESAMPLES, SEED, associations, exposure_rows, features_matrix, population_counts, rankings,
    reference_rates, scope_for,
)
from feature_analysis.cases import case_studies, contextual, day_records, low_mae
from feature_analysis.features import feature_dictionary
from feature_analysis.inputs import OUTPUT, S01_ANALYSIS, inputs, load_day, read_json
from feature_analysis.matching import ROBUST, dedup, match_paths
from phase1.data import clock
from phase1.pricing import git
from phase1.reporting import json_text, write_json
from run_morning import REPO
from summarize_morning import csv_rows

REFERENCE = "59224873d46028a42f9ee1a4f56402b5e4013e4f"
COLLECTOR_REVISION = "ff86295fa13c0049af3e475b6a4a9f4cf887d190"


def fingerprints():
    current = Path(__file__).resolve()
    paths = [current, *sorted(current.with_name("feature_analysis").glob("*.py"))]
    prior = ["post_open/source.py", "summarize_post_open.py", "morning/audit.py", "phase1/data.py"]
    paths += [current.parent / name for name in prior]
    return {p.relative_to(REPO).as_posix(): sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest() for p in paths}


def zipped(path, records):
    with gzip.open(path, "xt", encoding="utf-8", newline="\n", compresslevel=3) as file:
        for record in records:
            file.write(json_text(record) + "\n")


def validate_population(candidates, days):
    primary = [r for r in candidates if scope_for(r["scope"], "primary")]
    extension = [r for r in candidates if r["scope"] == "extension_comparison"]
    counts = Counter(r["population"] for r in primary)
    eligible = {r["date"] for r in primary if r["population"] in ROBUST}
    stable = {r["date"] for r in primary if r["population"] == "stable_robust"}
    expected = read_json(S01_ANALYSIS / "overview.json")["cases"]["post_open"]["candidate_counts"]
    if (len(primary) != expected["scheduled"] or counts["unassessable"] != expected["scheduled"] - expected["assessable"]
            or counts["baseline_only"] + counts["stable_robust"] + counts["isolated_robust"] != expected["favorable"]
            or counts["stable_robust"] + counts["isolated_robust"] != expected["robust"]
            or len(days) != 148 or len(eligible) != 142 or len(stable) != 122 or len(extension) != 10656):
        raise ValueError("MR003 population does not reproduce the frozen S01 reference")
    return dict(counts)


def two_sides(slots):
    groups = defaultdict(set)
    for row in slots:
        if row["population"] in ROBUST:
            groups[row["feature_id"]].add(row["side"])
    both = sorted(key for key, sides in groups.items() if len(sides) == 2)
    return {
        "timestamps": len(both), "dates": len({key.split("/")[0] for key in both}),
        "core_timestamps": sum(key.split("/")[1] < "11:00" for key in both),
        "primary_timestamps": sum(key.split("/")[1] < "12:00" for key in both),
        "examples": both[:12], "all_feature_ids": both,
    }


def analyze(run_path, state):
    source = inputs()
    morning, _, _, _, _, _, signatures = source
    days = []
    candidates = []
    snapshots, contexts = {}, {}
    for day in morning["days"]:
        now, context, rows, summary = load_day(day, source)
        days.append(summary)
        candidates.extend(rows)
        snapshots.update(now)
        contexts.update(context)
        if len(days) % 25 == 0 or len(days) == len(morning["days"]):
            print(f"{len(days)}/{len(morning['days'])} approved dates assembled", flush=True)
    counts = validate_population(candidates, days)
    slots = dedup(candidates)
    matrix_keys, matrix = features_matrix(snapshots)
    main, main_coverage = match_paths(candidates, snapshots, slots)
    strict, strict_coverage = match_paths(candidates, snapshots, slots, strict_negative=True)
    dates = [d["date"] for d in days if d["parent_analyzable"]]
    time_segments = sorted({row["segment"] for row in candidates})
    settings = (
        [("main", scope, "all_robust") for scope in ("primary", "core", "extension_comparison", *time_segments)]
        + [("strict", scope, "all_robust") for scope in ("primary", "core")]
        + [("main", "primary", tag) for tag in ("stable_robust", "isolated_robust")]
    )
    print(f"Matched {len(main)} directional timestamps, including {len(strict)} in strict-negative sensitivity", flush=True)
    matched = associations({"main": main, "strict": strict}, dates, matrix_keys, matrix, settings)
    ranked = rankings(matched)
    lows, outcome_groups = low_mae(candidates, slots, snapshots)
    context = contextual(main, contexts)
    counts_rows = population_counts(candidates, slots)
    summaries = read_json(S01_ANALYSIS / "daily.json")
    eligible_two = {d["date"] for d in summaries if d["variants"]["post_open"]["two_robust"]}
    days = day_records(candidates, snapshots, days)
    selected_cases = case_studies(days, snapshots, eligible_two)
    simultaneous = two_sides(slots)
    print("Writing candidate, causal feature, archived-context and statistical tables", flush=True)
    dataset = run_path / "datasets"
    summary = run_path / "summary"
    chart_dir = run_path / "charts"
    for path in (dataset, summary, chart_dir):
        path.mkdir()
    write_json(summary / "feature-dictionary.json", feature_dictionary())
    for name, rows in (
        ("causal-feature-snapshots", snapshots.values()), ("context-only-indicators-gamma", contexts.values()),
        ("complete-candidate-policy-universe", candidates),
        ("positive-cells", (r for r in candidates if r["population"] in ROBUST or r["population"] == "baseline_only")),
        ("negative-assessable-cells", (r for r in candidates if r["population"] == "unfavorable")),
        ("unassessable-cells", (r for r in candidates if r["population"] == "unassessable")),
        ("deduplicated-directional-timestamps", slots), ("matched-main", main), ("matched-strict-negative", strict),
        ("daily-opening-and-case-context", days),
    ):
        zipped(dataset / (name + ".jsonl.gz"), rows)
    for name, rows in (
        ("population-counts", counts_rows), ("time-configuration-reference", reference_rates(candidates)),
        ("matched-feature-effects", matched), ("feature-association-rankings", ranked), ("continuous-low-mae", lows),
        ("indicator-gamma-delayed-sensitivity", context),
    ):
        csv_rows(summary, name + ".csv", rows)
    for unit, data in (("candidate", candidates), ("directional-timestamp", slots)):
        scopes = ("primary", "core", "extension_comparison", *time_segments) if unit == "directional-timestamp" else (
            "primary", "core", "extension_comparison")
        csv_rows(summary, unit + "-feature-distributions.csv", exposure_rows(
            data, matrix_keys, matrix, unit=unit, scopes=scopes))
    write_json(summary / "case-studies.json", selected_cases)
    write_json(summary / "mae-groups.json", outcome_groups)
    write_json(summary / "simultaneous-directions.json", simultaneous)
    write_json(summary / "overview.json", {
        "days_opened": len(days), "days_analyzable": len(dates), "complete_or_days": sum(
            d["opening_observed_bars"] == 6 for d in days),
        "primary_population_counts": counts, "sample_counts": counts_rows, "feature_rows": len(snapshots),
        "main_coverage": main_coverage, "strict_coverage": strict_coverage, "bootstrap": state["bootstrap"],
        "matched_timing": {scope: {side: {"pairs": len(rows), "days": len({r["date"] for r in rows}),
            "median_clock_gap_seconds": float(np.median([r["seconds_gap"] for r in rows])) if rows else None,
            "negative_timestamp_also_robust": sum(r["negative_slot_population"] in ROBUST for r in rows)}
            for side in ("PUT", "CALL") for rows in [[r for r in main if r["side"] == side
                                                      and scope_for(r["scope"], scope)]]}
            for scope in ("primary", "core", "extension_comparison")},
        "case_categories": {name: group.get("date") if group else None for name, group in selected_cases.items()
                            if name != "similar_opening_contradictory_pair"},
        "top_core_associations": {side: [r for r in ranked if r["scope"] == "core" and r["side"] == side][:10]
                                  for side in ("PUT", "CALL")},
    })
    from feature_analysis.charts import charts
    charts(chart_dir, snapshots, ranked, selected_cases, outcome_groups, context)
    svgs = sorted(chart_dir.glob("*.svg"))
    for chart in svgs:
        ElementTree.parse(chart)
    if signatures != inputs()[-1] or state["source_sha256"] != fingerprints():
        raise ValueError("parent manifest or analysis source changed during execution")
    return {"parent_sha256": signatures, "chart_count": len(svgs), "days_analyzed": len(dates)}


def main():
    if OUTPUT.resolve() != OUTPUT:
        raise ValueError("unexpected MR003 output location")
    if git(REPO, "symbolic-ref", "--short", "HEAD") != "track-b/initialize-market-research":
        raise ValueError("unexpected branch")
    if git(REPO, "merge-base", REFERENCE, "HEAD") != REFERENCE:
        raise ValueError("MR003 branch lacks its frozen reference")
    now = datetime.now(timezone.utc)
    identifier = now.strftime("%Y%m%dT%H%M%SZ") + "-" + uuid4().hex[:10]
    out = OUTPUT / "runs" / identifier
    out.mkdir(parents=True)
    state = {"run_id": identifier, "study": "MR003", "status": "started", "started_utc": now.isoformat(),
             "source_git_base": git(REPO, "rev-parse", "HEAD"), "frozen_reference": REFERENCE,
             "collector_revision": COLLECTOR_REVISION, "source_sha256": fingerprints(),
             "versions": {"python": sys.version, "numpy": np.__version__, "scipy": scipy.__version__},
             "bootstrap": {"seed": SEED, "resamples": N_RESAMPLES, "circular_consecutive_sessions": BLOCK}}
    manifest = out / "manifest.json"
    write_json(manifest, state)
    print(f"MR003 {identifier} {out}", flush=True)
    try:
        state.update(analyze(out, state))
        state["status"] = "completed"
    except BaseException as error:
        state["status"] = "failed"
        state["error"] = str(error)
        raise
    finally:
        state["finished_utc"] = datetime.now(timezone.utc).isoformat()
        write_json(manifest, state)
    print(f"Completed {identifier}. {state['chart_count']} charts validated.", flush=True)


if __name__ == "__main__":
    main()
