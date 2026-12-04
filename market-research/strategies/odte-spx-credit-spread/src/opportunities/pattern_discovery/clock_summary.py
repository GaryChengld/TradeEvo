"""Summarize H04 labels, opportunity zones, and price-action stability."""

from collections import Counter, defaultdict

import numpy as np

from feature_analysis.association import quantiles
from phase1.data import label
from .pricing_clock import DELAYS
from .stats import ANALYSIS_SCOPES, ROBUST, BlockSummary, clock_classes, counts, scope, share

CLOCKS = tuple(map(str, DELAYS))
ASSOCIATIONS = ("return_5m_bp", "return_10m_bp", "return_15m_bp", "return_30m_bp", "close_minus_vwap_bp")


def compare_parent(rows, parent_cells):
    parent = {r["candidate_id"]: r for r in parent_cells}
    days = {r["date"] for r in rows}
    if len(rows) != sum(r["date"] in days for r in parent_cells) or len(rows) != len({r["candidate_id"] for r in rows}):
        raise ValueError("replay and frozen candidate counts differ")
    for row in rows:
        frozen = parent[row["candidate_id"]]
        mapped = row["clocks"]["0"]["class"]
        if mapped.startswith("baseline_only"):
            mapped = "baseline_only"
        if ((row["date"], row["side"], row["feature_id"], mapped)
                != (frozen["date"], frozen["side"], frozen["feature_id"], frozen["population"])):
            raise ValueError(f"frozen parent label mismatch for {row['candidate_id']}")


def distribution_diff(rows, delay):
    differences = defaultdict(list)
    for row in rows:
        scenario = row["clocks"][delay]
        parent = row["clocks"]["0"]
        left = scenario["baseline"]["credit_points"]
        right = parent["baseline"]["credit_points"]
        if left is not None and right is not None:
            differences["entry_credit_points"].append(left - right)
        for case in ("baseline", "conservative"):
            a, b = scenario[case], parent[case]
            if a["status"] != "unassessable" and b["status"] != "unassessable":
                for field in ("net_pnl_dollars", "mae_dollars"):
                    differences[f"{case}_{field}"].append(a["event"][field] - b["event"][field])
    return {k: quantiles(v) for k, v in differences.items()}


def coverage(rows, zones, delay, dates):
    robust = [r for r in rows if r["clocks"][delay]["class"] in ROBUST]
    first = {}
    per_day = []
    grouped = defaultdict(list)
    for row in robust:
        grouped[row["date"]].append(row)
    for side in ("PUT", "CALL", "either"):
        starts = {}
        for r in robust:
            if side == "either" or r["side"] == side:
                starts[r["date"]] = min(starts.get(r["date"], r["entry_second"]), r["entry_second"])
        q = quantiles(list(starts.values()))
        first[side] = {k: label(int(v)) if k != "n" else v for k, v in q.items()}
    stable_by_day = Counter(z["date"] for z in zones if z["stable"])
    for date in dates:
        group = grouped[date]
        per_day.append({"date": date, "delay": delay, "robust_cells": len(group),
                        "stable_zones": stable_by_day[date],
                        "first_robust": label(min(r["entry_second"] for r in group)) if group else None})
    return {"robust_days": len(grouped) - sum(not r for r in grouped.values()),
            "stable_days": len(stable_by_day), "stable_zones": sum(stable_by_day.values()),
            "first_opportunity": first}, per_day


def zone_retention(zones, delay):
    original = [z for z in zones if z["clock"] == "0" and z["stable"]]
    new = [z for z in zones if z["clock"] == delay and z["stable"]]
    supported = {key for z in new for key in z["candidate_ids"]}
    return {"original_zones": len(original), "new_zones": len(new),
            "retained_zones": sum(any(key in supported for key in z["candidate_ids"]) for z in original),
            "retained_constituents": sum(key in supported for z in original for key in z["candidate_ids"]),
            "original_constituents": sum(len(z["candidate_ids"]) for z in original)}


def primary_clock_summary(rows, zones, dates, analyzable, mark_checks):
    results = {}
    per_day = []
    for target in ANALYSIS_SCOPES:
        cells = [r for r in rows if scope(r, target)]
        groups = [z for z in zones if z["scope"] == ("extended" if target == "extension" else "primary")
                  and (z["end"] >= 43200 if target == "extension" else z["start"] < 39600 if target == "core" else True)]
        old_robust = [r for r in cells if r["clocks"]["0"]["class"] in ROBUST]
        results[target] = {}
        for delay in CLOCKS:
            paired = [r for r in old_robust if all(r["clocks"][delay][k]["status"] != "unassessable"
                                                 for k in ("baseline", "conservative"))]
            retained = [r for r in old_robust if r["clocks"][delay]["class"] in ROBUST]
            coverage_rows, day_rows = coverage(cells, [z for z in groups if z["clock"] == delay], delay, dates)
            by_date = [r for r in day_rows if r["date"] in analyzable]
            per_day.extend({**r, "scope": target} for r in day_rows)
            mark_summary = Counter()
            for day in dates:
                mark_summary.update(mark_checks[day]["valuation_marks"][delay])
            transitions = Counter((r["clocks"]["0"]["class"], r["clocks"][delay]["class"]) for r in cells)
            observed = sum(r["robust_cells"] > 0 for r in by_date)
            results[target][delay] = {**counts(cells, delay), **coverage_rows,
                "eligible_dates": len(dates), "parent_analyzable_dates": len(analyzable),
                "robust_parent_analyzable_day_rate": share(observed, len(analyzable)),
                "rows_priced_and_assessed_by_delay": dict(mark_summary), "original_robust": len(old_robust),
                "original_robust_still_paired_assessable": len(paired),
                "retained_robust": len(retained), "robust_retention": share(len(retained), len(old_robust)),
                "robust_conditional_retention": share(len(retained), len(paired)),
                "zone_retention": zone_retention(groups, delay), "paired_changes": distribution_diff(cells, delay),
                "transitions": [{"before": a, "after": b, "cells": count} for (a, b), count in sorted(transitions.items())]}
    return results, per_day


def clock_associations(rows, features, blocks):
    results = []
    for target in ANALYSIS_SCOPES:
        cells = [r for r in rows if scope(r, target)]
        for delay in CLOCKS:
            classes = clock_classes(cells, delay)
            for side in ("PUT", "CALL"):
                for population in ("all_robust", *ROBUST):
                    pos = ROBUST if population == "all_robust" else (population,)
                    for feature in ASSOCIATIONS:
                        groups = defaultdict(lambda: [[], []])
                        raw = [[], []]
                        for (key, direction), tag in classes.items():
                            x = features[key]["snapshots"]["0"][feature]
                            if direction != side or (tag not in pos and tag != "unfavorable") or x is None:
                                continue
                            index = 0 if tag in pos else 1
                            groups[key.split("/")[0]][index].append(x)
                            raw[index].append(x)
                        effect = {d: [np.mean(a) - np.mean(b)] for d, (a, b) in groups.items() if a and b}
                        results.append({"scope": target, "delay": delay, "side": side, "population": population,
                                        "feature": feature, "positive": quantiles(raw[0]), "negative": quantiles(raw[1]),
                                        "pooled_difference": float(np.mean(raw[0]) - np.mean(raw[1]))
                                        if raw[0] and raw[1] else None, **blocks.evaluate(effect)})
    return results
