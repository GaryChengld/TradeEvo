"""Review H04 before analyzing MR004 price-action patterns."""

import argparse
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from uuid import uuid4

from phase1.reporting import write_json
from summarize_morning import csv_rows
from pattern_discovery.clock_summary import clock_associations, compare_parent, primary_clock_summary
from pattern_discovery.sources import clock_input, clock_cells, dataset, mr003_data
from pattern_discovery.stats import BlockSummary


def sources():
    files = [Path(__file__), *(Path(__file__).with_name("pattern_discovery") / name
                              for name in ("clock_summary.py", "stats.py", "sources.py"))]
    return {p.name: sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest() for p in files}


def summarize(ident):
    root, clock, _, digest = clock_input(ident)
    zones, zone_hash = dataset(root / "clock-zones.jsonl.gz")
    if zone_hash != clock["zone_sha256"]:
        raise ValueError("pricing zone checksum changed")
    src = sources()
    rows = list(clock_cells(root, clock))
    parent, parent_hashes = mr003_data()
    compare_parent(rows, parent["complete-candidate-policy-universe"])
    features = {r["feature_id"]: r for r in parent["causal-feature-snapshots"]}
    blocks = BlockSummary(clock["days"])
    overview, days = primary_clock_summary(rows, zones, clock["days"], set(clock["opened_analyzable"]), clock["daily"])
    associations = clock_associations(rows, features, blocks)
    base = overview["primary"]["0"]
    affected = {}
    for delay, scenario in overview["primary"].items():
        if delay == "0":
            continue
        rate_change = scenario["robust_parent_analyzable_day_rate"] - base["robust_parent_analyzable_day_rate"]
        assoc = [r for r in associations if r["scope"] == "primary" and r["feature"] == "return_5m_bp"
                 and r["population"] == "all_robust"]
        reversal_sides = []
        for side in ("PUT", "CALL"):
            orig = next(r for r in assoc if r["side"] == side and r["delay"] == "0")
            alt = next(r for r in assoc if r["side"] == side and r["delay"] == delay)
            if orig["sessions"] and alt["sessions"] and (orig["ci_low"] > 0 > alt["ci_high"]
                                                         or orig["ci_high"] < 0 < alt["ci_low"]):
                reversal_sides.append(side)
        affected[delay] = {"robust_loss_over_10_percent": scenario["robust_retention"] < .9,
                           "day_coverage_change_over_5_points": abs(rate_change) >= .05,
                           "opposing_nonzero_block_intervals": reversal_sides,
                           "parent_analyzable_day_coverage_change": rate_change}
    if src != sources() or digest != clock_input(ident)[-1]:
        raise ValueError("pricing summary source or input changed")
    review = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid4().hex[:10]
    out = root / "clock-review" / review
    out.mkdir(parents=True)
    overview_path = out / "overview.json"
    write_json(overview_path, {"clock_run": ident, "review": review, "materiality": affected, "results": overview})
    csv_rows(out, "day-coverage-and-first-opportunities.csv", days)
    csv_rows(out, "price-action-association-by-clock.csv", associations)
    write_json(out / "manifest.json", {"status": "completed", "clock_run": ident, "review": review,
               "clock_sha256": digest, "source_sha256": src, "mr003_sha256": parent_hashes, "verified_cells": len(rows),
               "overview_sha256": sha256(overview_path.read_bytes()).hexdigest()})
    print(f"MR004 H04 review {review} {out}")
    for delay, scenario in overview["primary"].items():
        print(delay, scenario["baseline_assessable"], scenario["paired_assessable"], scenario["robust"],
              scenario["robust_days"], scenario["stable_days"], scenario["robust_retention"],
              scenario["first_opportunity"]["either"].get("median"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("clock_run")
    summarize(parser.parse_args().clock_run)
