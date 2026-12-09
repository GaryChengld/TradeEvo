"""IR005 outcome-blind support diagnostics and selected path identities."""
from dataclasses import dataclass
from math import isfinite

from .calendar import CLOCKS
from .features import MODELS
from .support import VERSION as SUPPORT_VERSION

PROFILES = {"A": (40, 40, 40), "B": (60, 30, 30), "C": (80, 40, 40)}
LIMITS = (0.75, 1.0, 1.25)


@dataclass(frozen=True)
class Candidate:
    features: object
    primary_complete: bool


def plain_sum(values):
    result = 0.0
    for value in values:
        result += value
    return result


def matching(current, history, model, pool, profile="B", limit=1.0, *, released_dates):
    if pool not in ("SHARED", "OWN") or limit not in LIMITS or current.minute not in CLOCKS:
        raise ValueError("invalid matching contract")
    groups = MODELS[model]
    minimum, k, comparable_min = PROFILES[profile]
    required = "R2" if pool == "SHARED" else model
    days = tuple(released_dates)
    records = tuple(sorted(history, key=lambda r: (r.features.day, r.features.minute)))
    keys = [(r.features.day, r.features.minute) for r in records]
    result = {"state": "UNKNOWN", "reason": None, "feature_dates": 0, "supported_dates": 0,
              "comparable_dates": 0, "released_dates": len(days), "selected": [], "scales": {},
              "model": model, "pool": pool, "profile": profile, "limit": str(limit)}

    def unavailable(reason, state="UNKNOWN"):
        result.update(reason=reason, state=state)
        return result

    if (tuple(sorted(set(days))) != days or any(day >= current.day for day in days)
            or len(set(keys)) != len(keys)
            or any(day not in days or minute not in CLOCKS for day, minute in keys)
            or any(r.features.version != current.version or type(r.primary_complete) is not bool for r in records)):
        return unavailable("INTEGRITY", "ERROR")

    if not current.eligible:
        return unavailable("EARLY_CLOSE", "INELIGIBLE")
    if not current.source_present:
        return unavailable("SOURCE_MISSING")
    if current.anchor is None:
        return unavailable("NO_ANCHOR")
    if not current.ready(model):
        return unavailable("FEATURE_UNAVAILABLE")

    eligible = [r for r in records if r.features.ready(required)]
    nearby = [r for r in eligible if abs(current.minute - r.features.minute) <= 15]
    complete = [r.features for r in nearby if r.primary_complete]
    result["feature_dates"] = len({r.features.day for r in nearby})
    result["supported_dates"] = len({r.day for r in complete})
    if result["supported_dates"] < minimum:
        return unavailable("INSUFFICIENT_SUPPORTED_DATES")

    scales = {}
    for group in groups:
        for name in group:
            values = sorted(r.features.representation[name] for r in eligible)
            center = values[(len(values) - 1) // 2]
            scale = plain_sum(abs(v - center) for v in values) / len(values)
            if not isfinite(scale):
                return unavailable("INTEGRITY", "ERROR")
            scales[name] = scale
            result["scales"][name] = {"center": repr(center), "scale": repr(scale),
                                      "min": repr(values[0]), "max": repr(values[-1]),
                                      "outside": not values[0] <= current.representation[name] <= values[-1]}
            if not scale and current.representation[name] != center:
                return unavailable("OUTSIDE_CONSTANT_SUPPORT")

    by_day = {}
    for row in complete:
        gap = abs(current.minute - row.minute)
        time = gap / 15
        uncapped = {}
        group_values = []
        for group in groups:
            distances = []
            for name in group:
                scale = scales[name]
                distance = abs(current.representation[name] - row.representation[name]) / scale if scale else 0.0
                if not isfinite(distance):
                    return unavailable("INTEGRITY", "ERROR")
                uncapped[name] = distance
                distances.append(min(distance, 3))
            group_values.append(plain_sum(distances) / len(group))
        market_sum = plain_sum(group_values)
        market = market_sum / len(groups) if groups else None
        if market is not None and market > limit:
            continue
        distance = (time + market_sum) / (len(groups) + 1)
        key = (distance, gap, row.minute)
        if row.day not in by_day or key < by_day[row.day][0]:
            by_day[row.day] = (key, row, market, uncapped, group_values)
    result["comparable_dates"] = len(by_day)
    if len(by_day) < comparable_min:
        return unavailable("INSUFFICIENT_COMPARABLE_DATES")

    ranked = sorted(by_day.values(), key=lambda item: (
        item[0][0], item[0][1], -int(item[1].day.replace("-", "")), item[1].minute))
    selected = ranked if model == "REF-ALL" else ranked[:k]
    result.update(state="SUPPORTED", selected=[
        {"day": row.day, "minute": row.minute, "inputDigest": row.digest, "supportVersion": SUPPORT_VERSION,
         "rank": rank, "distance": repr(key[0]), "market": None if market is None else repr(market),
         "uncapped": {n: repr(v) for n, v in uncapped.items()}, "capped_groups": [repr(v) for v in capped],
         "opening_complete": row.opening_complete, "history_complete": row.history_complete}
        for rank, (key, row, market, uncapped, capped) in enumerate(selected, 1)])
    return result
