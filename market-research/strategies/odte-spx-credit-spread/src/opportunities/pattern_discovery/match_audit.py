"""Audit who receives a match and evaluate leave-one-feature-out alternatives."""

from collections import Counter, defaultdict
from statistics import mean, median

from feature_analysis.association import quantiles
from feature_analysis.matching import DISTANCE_FIELDS
from .comparisons import assessed_event, key_controls
from .stats import ANALYSIS_SCOPES, ROBUST, clock_classes, scope

MEASURES = ("return_5m_bp", "return_10m_bp", "return_15m_bp", "return_30m_bp", "close_minus_vwap_bp", "range_15m_bp")
METADATA = ("distance", "strike_rounding_excess", "credit_points", "expiry_minutes", "vix", "width")
PRICE_CALIPERS = {"distance": 2.5, "credit_points": .30, "expiry_minutes": 10, "vix": 2.0}


def price_context(row, delay):
    clock = row["clocks"][delay]
    return {"distance": row["distance"], "credit_points": clock["baseline"]["credit_points"],
            "expiry_minutes": row["expiry_minutes"], "vix": clock["vix"], "width": row["width"],
            "strike_rounding_excess": row["distance"] - row["requested_distance"] if row["distance"] is not None else None}


def match(rows, market, field, delay, *, reverse=False, strict=False, control_price=False):
    blocks = defaultdict(list)
    labels = clock_classes(rows, delay)
    for row in rows:
        blocks[key_controls(row)[:3]].append(row)
    result = []
    used_fields = [f for f in DISTANCE_FIELDS if f != field]
    for group in blocks.values():
        positives = defaultdict(list)
        negatives = defaultdict(list)
        for row in group:
            tag = row["clocks"][delay]["class"]
            if tag in ROBUST:
                positives[row["entry_second"]].append(row)
            if tag == "unfavorable" and (not strict or labels[row["feature_id"], row["side"]] == "unfavorable"):
                negatives[row["spread"], row["policy"]].append(row)
        used = set()
        for t, cells in sorted(positives.items(), reverse=reverse):
            if t in used:
                continue
            eligible = []
            for pos in cells:
                pa = price_context(pos, delay)
                ma = market[pos["feature_id"]]
                for neg in negatives[pos["spread"], pos["policy"]]:
                    stop = neg["entry_second"]
                    gap = abs(t - stop)
                    if not 0 < gap <= 600 or stop in used:
                        continue
                    pb = price_context(neg, delay)
                    mb = market[neg["feature_id"]]
                    if control_price and any(pa[k] is None or pb[k] is None or abs(pa[k] - pb[k]) > limit
                                             for k, limit in PRICE_CALIPERS.items()):
                        continue
                    distance = [abs(ma[k] - mb[k]) for k in used_fields if ma[k] is not None and mb[k] is not None]
                    price_dist = sum(abs(pa[k] - pb[k]) / n for k, n in PRICE_CALIPERS.items()) if control_price else 0
                    rank = (gap, price_dist, len(used_fields) - len(distance), mean(distance) if distance else 0,
                            stop, pos["candidate_id"], neg["candidate_id"])
                    eligible.append((rank, pos, neg))
            if eligible:
                _, pos, neg = min(eligible, key=lambda r: r[0])
                used.update((t, neg["entry_second"]))
                result.append((pos, neg))
    return result


def feature_effect(pairs, market, future, feature, blocks, delay):
    per_day = defaultdict(list)
    future_day = defaultdict(list)
    control_diffs = defaultdict(list)
    for pos, neg in pairs:
        day = pos["date"]
        ma, mb = (market[r["feature_id"]][feature] for r in (pos, neg))
        if ma is not None and mb is not None:
            per_day[day].append(ma - mb)
        after_a, after_b = (future[r["feature_id"]].get("30") for r in (pos, neg))
        if after_a and after_b:
            direction = 1 if pos["side"] == "PUT" else -1
            future_day[day].append(direction * (after_a["change_bp"] - after_b["change_bp"]))
        pa, pb = (price_context(r, delay) for r in (pos, neg))
        for field in METADATA:
            if pa[field] is not None and pb[field] is not None:
                control_diffs[field].append(pa[field] - pb[field])
    return {"pairs": len(pairs), "feature_pairs": sum(map(len, per_day.values())),
            "market_effect": blocks.evaluate(per_day), "trade_signed_forward_30m_effect": blocks.evaluate(future_day),
            "pricing_and_spread_effects": {k: quantiles(v) for k, v in control_diffs.items()},
            "clock_gap_seconds": quantiles([abs(a["entry_second"] - b["entry_second"]) for a, b in pairs])}


def cohort_summary(rows, market, groups, method, name, side):
    units = defaultdict(list)
    for r in rows:
        units[r["feature_id"]].append(r)
    metric_list = defaultdict(list)
    configs = Counter()
    ranges = Counter()
    for group in units.values():
        features = market[group[0]["feature_id"]]
        for field in MEASURES:
            if features[field] is not None:
                metric_list[field].append(features[field])
        configs.update((r["spread"] + "/" + r["policy"]) for r in group)
        ranges[features["opening_quality"]] += 1
    for group in groups:
        price_rows = [price_context(r, "0") for r in group]
        for field in METADATA:
            observed = [r[field] for r in price_rows if r[field] is not None]
            if observed:
                metric_list[field].append(median(observed))
        metric_list["entry_minute"].append(group[0]["entry_second"] / 60)
    return {"cohort": method, "label": name, "side": side, "cells": len(rows), "timestamps": len(units),
            "sessions": len({r["date"] for r in rows}), "assessable_cells": sum(assessed_event(r) is not None for r in rows),
            "configuration_support": dict(configs), "opening_coverage": dict(ranges),
            **{field: quantiles(metric_list[field]) for field in (*MEASURES, *METADATA, "entry_minute")}}


def slot_groups(rows):
    values = defaultdict(list)
    for row in rows:
        values[row["feature_id"]].append(row)
    return list(values.values())


def match_audit(rows, market, future, prior, blocks):
    lookup = {r["candidate_id"]: r for r in rows}
    within = [r for r in rows if scope(r, "primary")]
    archived = {}
    for method in ("main", "strict-negative"):
        archived[method] = [(lookup[r["positive_id"]], lookup[r["negative_id"]]) for r in prior["matched-" + method]
                            if r["positive_id"] in lookup and r["negative_id"] in lookup]
    cohorts, effects, match_refs = [], [], []
    for side in ("PUT", "CALL"):
        current = [r for r in within if r["side"] == side]
        labels = clock_classes(current, "0")
        matched_positive = {a["feature_id"] for a, _ in archived["main"] if a["side"] == side}
        for target_class, labels_to_use in (("robust", ROBUST), ("unfavorable", ("unfavorable",))):
            cells = [r for r in current if r["clocks"]["0"]["class"] in labels_to_use]
            cohorts.append(cohort_summary(cells, market, [[r] for r in cells], "full_candidate", target_class, side))
            slots = [r for r in cells if labels[r["feature_id"], side] in labels_to_use]
            cohorts.append(cohort_summary(slots, market, slot_groups(slots), "deduplicated_timestamp", target_class, side))
            if target_class == "robust":
                unmatched = [r for r in slots if r["feature_id"] not in matched_positive]
                cohorts.append(cohort_summary(unmatched, market, slot_groups(unmatched), "unmatched_timestamp", target_class, side))
        for method, pairs in archived.items():
            chosen = [(a, b) for a, b in pairs if a["side"] == side and scope(a, "primary")]
            for klass, j in (("robust", 0), ("unfavorable", 1)):
                cells = [p[j] for p in chosen]
                cohorts.append(cohort_summary(cells, market, [[r] for r in cells], "MR003_" + method, klass, side))

    alternatives = (("omit", False, False, False, "0"), ("reverse_omit", True, False, False, "0"),
                    ("strict_omit", False, True, False, "0"), ("price_control_omit", False, True, True, "0"),
                    ("omit_vix_delay15", False, False, False, "15"),
                    ("price_control_vix_delay15", False, True, True, "15"))
    for feature in MEASURES:
        options = {("MR003_" + method, "0"): pairs for method, pairs in archived.items()}
        for method, reverse, strict, pricing, delay in alternatives:
            options[method, delay] = match(rows, market, feature, delay, reverse=reverse,
                                          strict=strict, control_price=pricing)
        for (method, delay), pairs in options.items():
            if not method.startswith("MR003_"):
                match_refs.extend({"feature": feature, "method": method, "delay": delay,
                                   "positive_id": a["candidate_id"], "negative_id": b["candidate_id"]} for a, b in pairs)
            for target in ANALYSIS_SCOPES:
                for side in ("PUT", "CALL"):
                    selected = [(a, b) for a, b in pairs if scope(a, target) and a["side"] == side]
                    effects.append({"feature": feature, "method": method, "delay": delay, "scope": target, "side": side,
                                    **feature_effect(selected, market, future, feature, blocks, delay)})
    return cohorts, effects, match_refs
