"""Descriptive low-MAE contrasts, delayed indicator context, and contradictory cases."""

from collections import Counter, defaultdict
from itertools import product

import numpy as np
from scipy.stats import rankdata

from phase1.data import clock
from .association import quantiles, scope_for
from .features import LAGS
from .matching import ROBUST

KEY_FIELDS = (
    "or_width_bp", "or_move_bp", "or_position", "up_break_seen", "down_break_seen", "failed_up_seen",
    "failed_down_seen", "outside_run_bars", "inside_run_bars", "return_5m_bp", "return_15m_bp", "range_15m_bp",
    "efficiency_15m", "close_minus_vwap_bp", "vwap_change_15m_bp",
)


def robust_timestamp_mae(candidates):
    groups = defaultdict(list)
    for row in candidates:
        if row["population"] in ROBUST:
            groups[row["feature_id"], row["side"]].append(row["conservative"]["mae_dollars"])
    return {key: float(np.median(items)) for key, items in groups.items()}


def low_mae(candidates, slots, snapshots):
    mae = robust_timestamp_mae(candidates)
    exposures = []
    for side in ("PUT", "CALL"):
        for scope in ("primary", "core", "extension_comparison"):
            relevant = [s for s in slots if s["side"] == side and scope_for(s["scope"], scope)
                        and (s["feature_id"], side) in mae]
            if not relevant:
                continue
            ms = [mae[s["feature_id"], side] for s in relevant]
            lower, upper = [float(x) for x in np.quantile(ms, [.25, .75])]
            exposures.append({"kind": "cutpoints", "side": side, "scope": scope, "denominator": len(ms),
                              "lower_quartile": lower, "upper_quartile": upper, "mae_dollars": quantiles(ms)})
            if lower < upper:
                for group, condition in (("lower_quartile", lambda x: x <= lower),
                                         ("upper_quartile", lambda x: x >= upper)):
                    chosen = [row for row in relevant if condition(mae[row["feature_id"], side])]
                    for feature in KEY_FIELDS:
                        exposures.append({"kind": "entry_feature", "side": side, "scope": scope, "group": group,
                                          "feature": feature, "eligible": len(chosen),
                                          **quantiles([snapshots[x["feature_id"]]["snapshots"]["0"][feature] for x in chosen])})
            sessions = defaultdict(list)
            for row in relevant:
                sessions[row["date"], row["segment"]].append(row)
            for feature in KEY_FIELDS:
                by_day = defaultdict(list)
                for (day, _), items in sessions.items():
                    pairs = [(snapshots[row["feature_id"]]["snapshots"]["0"][feature], mae[row["feature_id"], side])
                             for row in items]
                    observed = [pair for pair in pairs if pair[0] is not None]
                    if len(observed) < 3:
                        continue
                    x, y = np.array(observed).T
                    if np.ptp(x) > 0 and np.ptp(y) > 0:
                        by_day[day].append(float(np.corrcoef(rankdata(x), rankdata(y))[0, 1]))
                stats = quantiles([float(np.mean(values)) for values in by_day.values()])
                exposures.append({"kind": "within_session_segment_spearman", "side": side, "scope": scope,
                                  "feature": feature, **stats})
    samples = []
    for side in ("PUT", "CALL"):
        rows = [r for r in candidates if r["side"] == side and scope_for(r["scope"], "primary")]
        selections = {
            "quality_one": [r for r in rows if "quality_one" in r["selection_flags"]],
            "quality_two": [r for r in rows if "quality_two" in r["selection_flags"]],
            "earliest_two": [r for r in rows if "earliest_two" in r["selection_flags"]],
            "all_robust_cells": [r for r in rows if r["population"] in ROBUST],
            "baseline_only": [r for r in rows if r["population"] == "baseline_only"],
            "losing_any_assessable": [r for r in rows if r["population"] != "unassessable"
                                     and r["baseline"]["net_pnl_dollars"] < 0],
            "baseline_stop_loss": [r for r in rows if r["population"] != "unassessable"
                                   and r["baseline"]["reason"] == "stop_loss"],
        }
        for group, members in selections.items():
            samples.append({"side": side, "group": group, "cells": len(members), "days": len({x["date"] for x in members}),
                            "baseline_mae_dollars": quantiles([x["baseline"]["mae_dollars"] for x in members]),
                            "conservative_mae_dollars": quantiles([x["conservative"]["mae_dollars"] for x in members
                                                                   if x["conservative"] and x["paired_assessable"]]),
                            "features": {feature: quantiles([snapshots[x["feature_id"]]["snapshots"]["0"][feature]
                                                             for x in members]) for feature in KEY_FIELDS}})
    return exposures, samples


def contextual(pairs, contexts):
    tracked = ("vix", "add", "tick", "vix_change_15m", "add_change_15m", "tick_change_15m",
               "vix_or_change", "add_or_change", "tick_or_change", "vix_since_or", "add_since_or", "tick_since_or")
    gamma = ("reported_gamma_sign", "spot_minus_gamma_flip_bp", "spot_minus_put_wall_bp", "spot_minus_call_wall_bp")
    out = []
    for scope in ("primary", "core", "extension_comparison"):
        for side in ("PUT", "CALL"):
            group = [r for r in pairs if r["side"] == side and scope_for(r["scope"], scope)]
            for assumption, keys in (("10", tracked), ("15", tracked), ("reported_gamma_marker", gamma)):
                for lag in LAGS:
                    for name in keys:
                        paired = []
                        for row in group:
                            contexts_a = contexts[row["positive_feature_id"]]
                            contexts_b = contexts[row["negative_feature_id"]]
                            if assumption == "reported_gamma_marker":
                                x, y = (ctx["gamma_by_lag_minutes"][str(lag)].get(name) for ctx in (contexts_a, contexts_b))
                            else:
                                x, y = (ctx["indicator_source_lag_sensitivity"][assumption][str(lag)].get(name)
                                        for ctx in (contexts_a, contexts_b))
                            if x is not None and y is not None:
                                paired.append((row["date"], x, y))
                        day_differences = defaultdict(list)
                        for day, x, y in paired:
                            day_differences[day].append(x - y)
                        out.append({"scope": scope, "side": side, "timing_assumption": assumption, "lag_minutes": lag,
                                    "feature": name, "eligible_pairs": len(group), "pairs": len(paired),
                                    "days": len(day_differences), "positive": quantiles([x for _, x, _ in paired]),
                                    "negative": quantiles([y for _, _, y in paired]),
                                    "session_differences": quantiles([float(np.mean(d)) for d in day_differences.values()])})
    return out


def day_records(candidates, snapshots, days):
    grouped = defaultdict(list)
    for row in candidates:
        if scope_for(row["scope"], "primary"):
            grouped[row["date"]].append(row)
    for day in days:
        rows = grouped[day["date"]]
        day["stable_today"] = any(r["population"] == "stable_robust" for r in rows)
        day["robust_today"] = any(r["population"] in ROBUST for r in rows)
        first = next((r for r in rows if r["population"] == "stable_robust"),
                     next((r for r in rows if r["population"] in ROBUST), None))
        positive_quality = next((r for r in rows if "quality_one" in r["selection_flags"]), None)
        negative = min((r for r in rows if r["population"] == "unfavorable"),
                       key=lambda r: r["baseline"]["net_pnl_dollars"], default=None)
        day["illustrations"] = {name: ({
            "feature_id": r["feature_id"], "side": r["side"], "policy": r["policy"], "spread": r["spread"],
            "population": r["population"], "entry_et": snapshots[r["feature_id"]]["at_et"],
            "baseline": r["baseline"], "conservative": r["conservative"],
            "features": {k: snapshots[r["feature_id"]]["snapshots"]["0"][k] for k in KEY_FIELDS},
        } if r else None) for name, r in (("first_robust_or_stable", first), ("quality_one", positive_quality),
                                          ("worst_assessable_negative", negative))}
    return days


def case_studies(days, snapshots, two_days):
    by_date = {day["date"]: day for day in days}
    stable = [d for d in days if d["stable_today"]]
    isolated = [d for d in days if d["robust_today"] and not d["stable_today"]]
    no_data = [d for d in days if not d["parent_analyzable"]]
    low = min((d for d in stable if d["illustrations"]["quality_one"]
               and d["illustrations"]["quality_one"]["population"] == "stable_robust"),
              key=lambda d: (d["illustrations"]["quality_one"]["conservative"]["mae_dollars"], d["date"]),
              default=None)
    examples = {"october_12": by_date["2026-10-12"], "robust_without_stable": isolated[0] if isolated else None,
                "stable_low_mae": low, "two_morning_opportunities": by_date[min(two_days)] if two_days else None,
                "insufficient_data": no_data[0] if no_data else None}
    similarity = ("or_width_bp", "or_move_bp", "or_close_position", "close_minus_vwap_bp", "return_15m_bp")
    available = {}
    for date, record in by_date.items():
        init = snapshots.get(f"{date}/10:00:10", {}).get("snapshots", {}).get("0", {})
        if all(init.get(feature) is not None for feature in similarity):
            available[date] = np.array([init[feature] for feature in similarity])
    scale = np.std(list(available.values()), axis=0) if available else np.ones(len(similarity))
    scale[scale == 0] = 1
    twins = min((
        (float(np.linalg.norm((a - b) / scale)), pa, pb)
        for (pa, a), (pb, b) in product(available.items(), repeat=2) if by_date[pa]["stable_today"]
        and by_date[pb]["parent_analyzable"] and not by_date[pb]["stable_today"]
    ), default=None)
    examples["similar_opening_contradictory_pair"] = (
        {"distance": twins[0], "matching_fields": similarity, "positive": by_date[twins[1]],
         "contradictory": by_date[twins[2]]} if twins else None)
    return examples
