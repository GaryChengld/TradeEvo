"""Summarize opening structure and exposure using only a completed MR003 run."""

import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import csv
import gzip
from hashlib import sha256
import json
from pathlib import Path
import re
from uuid import uuid4

import numpy as np
from scipy.stats import rankdata

from feature_analysis.association import BLOCK, N_RESAMPLES, SEED, circular_weights, quantiles, scope_for
from feature_analysis.inputs import OUTPUT, read_json
from feature_analysis.matching import ROBUST
from phase1.reporting import write_json
from summarize_morning import csv_rows

SCOPES = ("core", "primary", "extension_comparison")
SIDES = ("PUT", "CALL")
OPENING = {
    "complete": ("or_width_bp", "or_move_bp", "or_close_position", "or_close_vwap_bp"),
    "partial": ("partial_or_width_bp", "partial_or_move_bp"),
}
ENTRY = ("return_5m_bp", "return_10m_bp", "bar_close_position", "close_minus_vwap_bp",
         "or_position", "inside_15m_range_fraction", "efficiency_15m")


def rows(path):
    with gzip.open(path, "rt", encoding="utf-8") as source:
        return [json.loads(line) for line in source]


def opening_status(day):
    count = day["opening_observed_bars"]
    return "complete" if count == 6 else "partial" if count else "absent"


def session_rows(days, slots, snapshots):
    by_date = defaultdict(list)
    for row in slots:
        by_date[row["date"], row["side"]].append(row)
    opening = defaultdict(dict)
    for row in snapshots.values():
        fields = row["snapshots"]["0"]
        for feature in OPENING["complete"] + OPENING["partial"]:
            if fields[feature] is not None:
                opening[row["date"]].setdefault(feature, fields[feature])
    result = []
    for day in days:
        date = day["date"]
        for side in SIDES:
            for scope in SCOPES:
                selected = [r for r in by_date[date, side] if scope_for(r["scope"], scope)]
                count = Counter(r["population"] for r in selected)
                assessable = len(selected) - count["unassessable"]
                robust = count["stable_robust"] + count["isolated_robust"]
                result.append({"date": date, "parent_analyzable": day["parent_analyzable"], "side": side,
                               "scope": scope, "opening_status": opening_status(day),
                               "opening_observed_bars": day["opening_observed_bars"], "scheduled": len(selected),
                               "assessable": assessable, "unassessable": count["unassessable"],
                               "robust": robust, "stable": count["stable_robust"],
                               "robust_share": robust / assessable if assessable else None,
                               "stable_share": count["stable_robust"] / assessable if assessable else None,
                               **{f: opening[date].get(f) for group in OPENING.values() for f in group}})
    return result


def rank_effect(x, y, weights):
    observed = np.isfinite(x) & np.isfinite(y)
    n = int(observed.sum())
    if n < 3 or len(set(x[observed])) < 2 or len(set(y[observed])) < 2:
        return {"sessions": n, "spearman_rho": None, "block_ci95_low": None, "block_ci95_high": None}
    a, b = np.zeros(len(x)), np.zeros(len(y))
    a[observed], b[observed] = rankdata(x[observed]), rankdata(y[observed])
    total = weights @ observed
    sx, sy = weights @ a, weights @ b
    numerator = total * (weights @ (a * b)) - sx * sy
    xx, yy = total * (weights @ (a * a)) - sx * sx, total * (weights @ (b * b)) - sy * sy
    denominator = np.sqrt(np.maximum(0, xx) * np.maximum(0, yy))
    estimates = numerator[denominator > 0] / denominator[denominator > 0]
    lo, hi = np.quantile(estimates, [.025, .975])
    return {"sessions": n, "spearman_rho": float(np.corrcoef(a[observed], b[observed])[0, 1]),
            "block_ci95_low": float(lo), "block_ci95_high": float(hi)}


def opening_effects(sessions, dates):
    weights = circular_weights(len(dates))
    result = []
    for side in SIDES:
        for scope in SCOPES:
            grid = {r["date"]: r for r in sessions if r["side"] == side and r["scope"] == scope}
            for status, features in OPENING.items():
                subset = [grid[d] if grid[d]["opening_status"] == status else {} for d in dates]
                for outcome in ("robust_share", "stable_share"):
                    y = np.array([row.get(outcome) for row in subset], dtype=float)
                    for feature in features:
                        x = np.array([row.get(feature) for row in subset], dtype=float)
                        result.append({"side": side, "scope": scope, "opening_status": status, "feature": feature,
                                       "outcome": outcome, "eligible_sessions": sum(bool(row) for row in subset),
                                       "feature_distribution": quantiles(x), **rank_effect(x, y, weights)})
    return result


def entry_contrasts(slots, snapshots, pairs):
    result = []
    for side in SIDES:
        for scope in SCOPES:
            supported = [r for r in slots if r["side"] == side and scope_for(r["scope"], scope)]
            matched = [r for r in pairs if r["side"] == side and scope_for(r["scope"], scope)]
            for feature in ENTRY:
                def value(key):
                    return snapshots[key]["snapshots"]["0"].get(feature)

                positive = [value(r["feature_id"]) for r in supported if r["population"] in ROBUST]
                negative = [value(r["feature_id"]) for r in supported if r["population"] == "unfavorable"]
                p, n = (np.array([x for x in group if x is not None]) for group in (positive, negative))
                pooled = np.concatenate((p, n))
                sd = pooled.std(ddof=1) if len(pooled) > 1 else 0
                diffs = defaultdict(list)
                for row in matched:
                    a, b = value(row["positive_feature_id"]), value(row["negative_feature_id"])
                    if a is not None and b is not None:
                        diffs[row["date"]].append(a - b)
                result.append({"side": side, "scope": scope, "feature": feature, "unadjusted_robust": len(p),
                               "unadjusted_unfavorable": len(n), "unadjusted_difference": (
                                   float(p.mean() - n.mean()) if len(p) and len(n) else None),
                               "unadjusted_smd": float((p.mean() - n.mean()) / sd) if len(p) and len(n) and sd else None,
                               "matched_sessions": len(diffs), "matched_pairs": sum(map(len, diffs.values())),
                               "matched_session_weighted_difference": (
                                   float(np.mean([np.mean(d) for d in diffs.values()])) if diffs else None)})
    return result


def reference_margins(slots, cells):
    counts = defaultdict(Counter)
    days = defaultdict(set)
    for row in slots:
        if scope_for(row["scope"], "primary"):
            key = "time_only", row["side"], row["segment"]
            counts[key][row["population"]] += 1
            if row["population"] != "unassessable":
                days[key].add(row["date"])
    for row in cells:
        if scope_for(row["scope"], "primary"):
            key = "configuration_only", row["side"], row["spread"] + "/" + row["policy"]
            counts[key][row["population"]] += 1
            if row["population"] != "unassessable":
                days[key].add(row["date"])
    return [{"reference": kind, "side": side, "level": level, "scheduled": sum(n.values()),
             "assessable": sum(n.values()) - n["unassessable"], "assessable_sessions": len(days[kind, side, level]),
             "robust": n["stable_robust"] + n["isolated_robust"],
             "robust_share": ((n["stable_robust"] + n["isolated_robust"]) / (sum(n.values()) - n["unassessable"])
                              if sum(n.values()) > n["unassessable"] else None)}
            for (kind, side, level), n in sorted(counts.items())]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("parent_run")
    parent = parser.parse_args().parent_run
    if not re.fullmatch(r"[0-9]{8}T[0-9]{6}Z-[a-f0-9]{10}", parent):
        parser.error("expected a generated MR003 run ID")
    run = OUTPUT / "runs" / parent
    manifest_path = run / "manifest.json"
    manifest = read_json(manifest_path)
    if manifest.get("study") != "MR003" or manifest.get("status") != "completed" or manifest.get("run_id") != parent:
        raise ValueError("parent must be a completed MR003 run")
    data = run / "datasets"
    names = ("daily-opening-and-case-context", "causal-feature-snapshots", "deduplicated-directional-timestamps",
             "matched-main", "complete-candidate-policy-universe")
    paths = [data / (name + ".jsonl.gz") for name in names]
    def digest(path):
        with path.open("rb") as stream:
            return sha256(stream.read()).hexdigest()
    prior = {path.name: digest(path) for path in [manifest_path, *paths]}
    day_list, feature_list, slots, pairs, cells = [rows(path) for path in paths]
    snapshots = {row["feature_id"]: row for row in feature_list}
    dates = sorted(row["date"] for row in day_list if row["parent_analyzable"])
    sessions = session_rows(day_list, slots, snapshots)
    effects = opening_effects(sessions, dates)
    contrasts = entry_contrasts(slots, snapshots, pairs)
    margins = reference_margins(slots, cells)
    if prior != {path.name: digest(path) for path in [manifest_path, *paths]}:
        raise ValueError("MR003 inputs changed during session analysis")
    ident = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid4().hex[:10]
    out = run / "session-analysis" / ident
    out.mkdir(parents=True)
    for name, data_rows in (("session-opportunity-exposure", sessions), ("opening-range-session-associations", effects),
                            ("entry-contrast-before-and-after-matching", contrasts), ("reference-margins", margins)):
        csv_rows(out, name + ".csv", data_rows)
    sources = (Path(__file__), Path(__file__).with_name("feature_analysis") / "association.py")
    write_json(out / "manifest.json", {"session_analysis_id": ident, "parent_run": parent, "status": "completed",
               "parent_artifact_sha256": prior, "source_sha256": {
                   p.name: sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest() for p in sources},
               "bootstrap": {"seed": SEED, "resamples": N_RESAMPLES, "consecutive_sessions": BLOCK,
                             "statistic": "weighted correlation of fixed whole-sample ranks"},
               "analyzable_sessions": len(dates), "session_side_scope_rows": len(sessions)})
    print(out)


if __name__ == "__main__":
    main()
