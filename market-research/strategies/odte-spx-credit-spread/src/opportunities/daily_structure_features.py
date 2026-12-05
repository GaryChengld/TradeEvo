"""Compute causal MR015 features without importing any option reader."""

from collections import Counter
from statistics import mean, median

from feature_analysis.features import bp, features_at
from formation_diagnosis.structure import swing_levels
from market_context.features import aligned_row, finite, indicator_features, sign
from pattern_discovery.market import entry_features, exact_candles
from phase1.data import BAR

HISTORY = (5, 10, 15, 20, 30, 45)
INPUTS = ("add", "tick", "vix")
SHAPES = ("stabilize_up", "stabilize_down", "consolidation", "narrow_consolidation", "broad_consolidation",
          "consolidation_no_move", "continued_move", "pullback", "reversal", "returned_inside", "outside_established",
          "retest", "repeated_transitions", "move_then_stabilize", "pullback_then_consolidation",
          "outside_then_consolidation", "consolidation_then_expansion", "expansion_then_contraction", "other_mixed")


def stats(values):
    direction = [sign(b - a) for a, b in zip(values, values[1:])]
    nonzero = [x for x in direction if x]
    return {"min": min(values), "max": max(values), "mean": mean(values), "median": median(values),
            "positive_fraction": sum(x > 0 for x in values) / len(values),
            "negative_fraction": sum(x < 0 for x in values) / len(values),
            "rising_fraction": direction.count(1) / len(direction) if direction else None,
            "falling_fraction": direction.count(-1) / len(direction) if direction else None,
            "flips": sum(a != b for a, b in zip(nonzero, nonzero[1:]))}


def price_metrics(grid, t, at, spot, value):
    bars = exact_candles(grid, range(t - value * 60, t + BAR, BAR), at)
    if not bars or spot is None:
        return None
    moves = [c["spx"] for c in bars]
    change = moves[-1] - moves[0]
    total = sum(abs(b - a) for a, b in zip(moves, moves[1:]))
    high = max(c["high"] for c in bars[1:])
    low = min(c["low"] for c in bars[1:])
    times = list(range(0, value + 5, 5))
    midpoint = mean(times)
    slope = sum((x - midpoint) * close for x, close in zip(times, moves)) / sum((x - midpoint) ** 2 for x in times)
    quantities = {"return": change, "absolute_return": abs(change), "range": high-low,
                  "up": max(0, high-moves[0]), "down": max(0, moves[0]-low),
                  "slope_per_minute": slope}
    return {k: {"points": p, "bp": p / spot * 10000} for k, p in quantities.items()} | {
        "efficiency": change / total if total else None, "close_direction_flips": stats(moves)["flips"]}


def indicator_path(grid, t, at, market):
    summary = indicator_features(grid, t, at)
    for field in INPUTS:
        result = summary[field]
        result["sign"] = sign(result["level"])
        for minutes in (5, 15, 30):
            slots = range(t - minutes * 60, t + BAR, BAR)
            vals = [finite(aligned_row(grid, s, grid.get(s, {}).get("at", at)).get(field))
                    if grid.get(s, {}).get("at", at + 1) <= at else None for s in slots]
            complete = all(value is not None for value in vals)
            result[f"change_{minutes}m"] = vals[-1] - vals[0] if complete else None
            result[f"development_{minutes}m"] = stats(vals) if complete else None
            result[f"available_{minutes}m"] = sum(x is not None for x in vals)
            trend = market[str(minutes)]
            price = sign(trend["return"]["bp"]) if trend else None
            change = sign(result[f"change_{minutes}m"])
            result[f"relation_to_spx_{minutes}m"] = price * change if None not in (price, change) else None
    return summary


def classify(pattern, state, trace, expansion):
    p = pattern["pattern"]
    prior, recent = pattern["prior_trend_25m_bp"], pattern["return_5m_bp"]
    stabilized = abs(prior) >= 10 and abs(recent) < 5 if None not in (prior, recent) else None
    tags = []
    if stabilized:
        tags.append("stabilize_up" if prior > 0 else "stabilize_down")
    if p == "consolidation":
        tags.extend(("consolidation", "narrow_consolidation" if pattern["range_15m_bp"] <= 7.5 else "broad_consolidation"))
        if abs(prior) < 10:
            tags.append("consolidation_no_move")
    if p in ("continuation", "pullback", "reversal"):
        tags.append("continued_move" if p == "continuation" else p)
    if state:
        if state["state"] != "inside" and state["state"] and state["age_bin"] in ("15–25m", "30m+"):
            tags.append("outside_established")
        if state["state"] == "inside" and state["transition"]:
            tags.append("returned_inside")
        if any(e.get("retest") for e in state["events"].values()):
            tags.append("retest")
        if state["known_transitions"] >= 3:
            tags.append("repeated_transitions")
    prior_p = trace[-2]["pattern"] if len(trace) >= 2 else None
    if prior_p == "continuation" and stabilized:
        tags.append("move_then_stabilize")
    if prior_p == "pullback" and p == "consolidation":
        tags.append("pullback_then_consolidation")
    if p == "consolidation" and state and state["state"] in ("U", "L") and state["known_origin"]:
        tags.append("outside_then_consolidation")
    if prior_p == "consolidation" and recent is not None and abs(recent) >= 5 and expansion is not None and expansion > 1:
        tags.append("consolidation_then_expansion")
    if len(trace) >= 2 and trace[-2]["adjacent_expansion"] and expansion is not None and expansion < 1:
        tags.append("expansion_then_contraction")
    if not tags and p != "missing_history":
        tags.append("other_mixed")
    return tags, stabilized


def session_features(day, grid, inherited, gamma):
    pattern_rows = {}
    for t, raw in sorted(grid.items()):
        if t > max(inherited):
            break
        at = raw["at"]
        features = features_at(grid, t, at)
        price = entry_features(grid, t, features)
        ratio = price["range_contraction_15m"]
        pattern_rows[t] = price | {"adjacent_expansion": ratio is not None and ratio > 1}
    features, paths = [], []
    for t, frozen in sorted(inherited.items()):
        at = frozen["entry"]
        spot = frozen["spot"]
        if grid[t]["at"] != at or pattern_rows[t]["spx"] != spot:
            raise ValueError(f"market timestamp/spot mismatch {day}/{t}")
        metrics = {str(h): price_metrics(grid, t, at, spot, h) for h in HISTORY}
        scale = metrics["30"]["range"]["points"] if metrics["30"] else None
        if scale == 0:
            scale = None
        ordered = []
        for stamp in range(t - 45 * 60, t + BAR, BAR):
            row = grid.get(stamp)
            p = pattern_rows.get(stamp, {})
            known = row is not None and row["at"] <= at
            bar = row["candle"] if known else None
            delta = bar["spx"] - spot if spot and bar else None
            indicator = aligned_row(grid, stamp, row["at"]) if known else {}
            old_state = inherited.get(stamp)
            ordered.append({"nominal": stamp, "available_at": row["at"] if known else None, "offset_minutes": (stamp-t)//60,
                            "candle": bar, "pattern": p.get("pattern") if known else None,
                            "adjacent_expansion": p.get("adjacent_expansion") if known else None,
                            "or_state": old_state["state"] if old_state else None,
                            "transition": old_state["transition"] if old_state else None,
                            "retests": {s: q["retest"] for s, q in old_state["events"].items() if q.get("retest")} if old_state else {},
                            "levels": {k: finite(indicator.get(k)) for k in INPUTS},
                            "points": delta, "bp": delta / spot * 10000 if delta is not None else None,
                            "scale_units": delta / scale if delta is not None and scale else None})
        pattern = pattern_rows[t]
        tags, stabilization = classify(pattern, frozen, ordered, pattern["range_contraction_15m"])
        seen = [row["candle"] for n, row in grid.items() if n <= t and row["at"] <= at and row["candle"]]
        extrema = {"high": max(c["high"] for c in seen), "low": min(c["low"] for c in seen)} if seen else {}
        marked_gamma = dict(frozen["gamma"])
        marked_gamma["distance_points"] = {k: spot - v if spot is not None and v is not None else None
                                           for k, v in marked_gamma["levels"].items()}
        features.append({"day": day, "entry": at, "nominal": t, "spot": spot, "segment": frozen["segment"],
                         "core": frozen["core"], "opening": frozen["opening"], "or_state": frozen["state"],
                         "or_age_seconds": frozen["age_seconds"], "or_episode": frozen["episode"],
                         "or_transition": frozen["transition"], "known_transitions": frozen["known_transitions"],
                         "or_distances": frozen["distances"], "or_events": frozen["events"],
                         "vwap": pattern["vwap"], "vwap_distance_bp": pattern["close_minus_vwap_bp"],
                         "vwap_slope_bp": pattern["vwap_change_15m_bp"], "vwap_crossings_15m": pattern["vwap_crossings_15m"],
                         "swings": swing_levels(grid, t, at)[0], "extrema": extrema,
                         "spot_to_session_extreme_points": {k: spot-v for k,v in extrema.items()} if spot else {},
                         "price": metrics, "scale_points": scale, "pattern": pattern["pattern"], "structures": tags,
                         "stabilization": stabilization, "prior_trend_25m_bp": pattern["prior_trend_25m_bp"],
                         "range_ratio_15m": pattern["range_contraction_15m"],
                         "bars_since_prior_move_endpoint": 1 if stabilization else None,
                         "return_5m_bp": pattern["return_5m_bp"], "range_15m_bp": pattern["range_15m_bp"],
                         "efficiency_15m": pattern["efficiency_15m"],
                         "indicators": indicator_path(grid, t, at, metrics), "gamma": marked_gamma})
        paths.append({"day": day, "entry": at, "scale_points": scale, "observations": ordered})
    return features, paths


def feature_coverage(features):
    return {"marks": len(features), "market_marks": sum(r["spot"] is not None for r in features),
            "full_or_marks": sum(bool(r["opening"]) for r in features),
            "scope_counts": dict(Counter("core" if r["core"] else "late_morning" for r in features)),
            "trailing_support": {str(m): sum(r["price"][str(m)] is not None for r in features) for m in HISTORY},
            "scale_marks": sum(bool(r["scale_points"]) for r in features),
            "indicator_support": {f"{name}_{m}m": sum(r["indicators"][name][f"change_{m}m"] is not None for r in features)
                                  for name in INPUTS for m in (5, 15, 30)}}
