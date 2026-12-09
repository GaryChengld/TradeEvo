"""IR005 support, similarity and deterministic unique-date selection."""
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


class MatchingHistory:
    """Reuse validated pools and scales across clocks and the nine fixed settings."""
    def __init__(self, history, dates, day, contract):
        self.dates = tuple(dates)
        records = tuple(sorted(history, key=lambda r: (r.features.day, r.features.minute)))
        keys = [(r.features.day, r.features.minute) for r in records]
        self.valid = (tuple(sorted(set(dates))) == self.dates and all(d < day for d in self.dates)
                      and len(set(keys)) == len(keys)
                      and all(d in self.dates and m in CLOCKS for d, m in keys)
                      and all(r.features.version == contract and type(r.primary_complete) is bool for r in records))
        self.records = records
        self.pools = {}
        self.scales = {}

    def _pool(self, requirement):
        if requirement not in self.pools:
            rows = [r for r in self.records if r.features.ready(requirement)]
            self.pools[requirement] = {
                m: tuple(r for r in rows if abs(m - r.features.minute) <= 15) for m in CLOCKS}
        return self.pools[requirement]

    def _scale(self, requirement, name):
        key = requirement, name
        if key not in self.scales:
            values = sorted(r.features.representation[name] for r in self.records
                            if r.features.ready(requirement))
            center = values[(len(values) - 1) // 2]
            scale = plain_sum(abs(value - center) for value in values) / len(values)
            self.scales[key] = center, scale, values[0], values[-1]
        return self.scales[key]

    def evaluate(self, current, model, pool, settings, *, compact=False):
        settings = tuple(settings)
        if pool not in ("SHARED", "OWN") or current.minute not in CLOCKS or any(
                p not in PROFILES or limit not in LIMITS for p, limit in settings):
            raise ValueError("invalid matching contract")
        groups = MODELS[model]
        result = {"state": "UNKNOWN", "reason": None, "feature_dates": 0, "supported_dates": 0,
                  "comparable_dates": 0, "released_dates": len(self.dates), "selected": [], "scales": {},
                  "model": model, "pool": pool}

        def output(profile, limit, **updates):
            return {**result, "profile": profile, "limit": str(limit), **updates}

        def unavailable(reason, state="UNKNOWN"):
            return [output(p, limit, reason=reason, state=state) for p, limit in settings]

        if not self.valid:
            return unavailable("INTEGRITY", "ERROR")
        if not current.eligible:
            return unavailable("EARLY_CLOSE", "INELIGIBLE")
        if not current.source_present:
            return unavailable("SOURCE_MISSING")
        if current.anchor is None:
            return unavailable("NO_ANCHOR")
        if not current.ready(model):
            return unavailable("FEATURE_UNAVAILABLE")

        required = "R2" if pool == "SHARED" else model
        nearby = self._pool(required)[current.minute]
        complete = [r.features for r in nearby if r.primary_complete]
        result["feature_dates"] = len({r.features.day for r in nearby})
        result["supported_dates"] = len({r.day for r in complete})
        active = [(p, limit) for p, limit in settings if result["supported_dates"] >= PROFILES[p][0]]
        if not active:
            return unavailable("INSUFFICIENT_SUPPORTED_DATES")

        scales = {}
        diagnostics = {}
        problem = None
        for name in (n for group in groups for n in group):
            center, scale, lo, hi = self._scale(required, name)
            value = current.representation[name]
            if not isfinite(scale):
                problem = ("ERROR", "INTEGRITY")
                break
            scales[name] = scale
            diagnostics[name] = {"center": repr(center), "scale": repr(scale), "min": repr(lo),
                                 "max": repr(hi), "outside": not lo <= value <= hi}
            if not scale and value != center:
                problem = ("UNKNOWN", "OUTSIDE_CONSTANT_SUPPORT")
                break
        by_limit = {limit: {} for _, limit in active}
        if not problem:
            for row in complete:
                gap = abs(current.minute - row.minute)
                uncapped = {}
                group_values = []
                for group in groups:
                    distances = []
                    for name in group:
                        scale = scales[name]
                        distance = abs(current.representation[name] - row.representation[name]) / scale if scale else 0.0
                        if not isfinite(distance):
                            problem = ("ERROR", "INTEGRITY")
                            break
                        if not compact:
                            uncapped[name] = distance
                        distances.append(min(distance, 3))
                    if problem:
                        break
                    group_values.append(plain_sum(distances) / len(group))
                if problem:
                    break
                market_sum = plain_sum(group_values)
                market = market_sum / len(groups) if groups else None
                distance = (gap / 15 + market_sum) / (len(groups) + 1)
                key = (distance, gap, row.minute)
                for limit, by_day in by_limit.items():
                    if market is not None and market > limit:
                        continue
                    if row.day not in by_day or key < by_day[row.day][0]:
                        by_day[row.day] = (key, row, market, uncapped, group_values)
        rankings = {limit: sorted(by_day.values(), key=lambda item: (
            item[0][0], item[0][1], -int(item[1].day.replace("-", "")), item[1].minute))
            for limit, by_day in by_limit.items()}

        def choices(ranking):
            for rank, (key, row, market, uncapped, capped) in enumerate(ranking, 1):
                if compact:
                    # Array order is the rank. Identities and both distances are retained.
                    yield [row.day, row.minute, row.digest, repr(key[0]), None if market is None else repr(market),
                           row.opening_complete, row.history_complete]
                else:
                    yield {"day": row.day, "minute": row.minute, "inputDigest": row.digest,
                           "supportVersion": SUPPORT_VERSION, "rank": rank, "distance": repr(key[0]),
                           "market": None if market is None else repr(market),
                           "uncapped": {n: repr(v) for n, v in uncapped.items()},
                           "capped_groups": [repr(v) for v in capped],
                           "opening_complete": row.opening_complete, "history_complete": row.history_complete}

        answers = []
        for profile, limit in settings:
            minimum, k, comparable_min = PROFILES[profile]
            if result["supported_dates"] < minimum:
                answers.append(output(profile, limit, reason="INSUFFICIENT_SUPPORTED_DATES"))
            elif problem:
                answers.append(output(profile, limit, state=problem[0], reason=problem[1], scales=diagnostics))
            else:
                ranking = rankings[limit]
                if len(ranking) < comparable_min:
                    answers.append(output(profile, limit, comparable_dates=len(ranking), scales=diagnostics,
                                          reason="INSUFFICIENT_COMPARABLE_DATES"))
                else:
                    selected = list(choices(ranking if model == "REF-ALL" else ranking[:k]))
                    answers.append(output(profile, limit, state="SUPPORTED", comparable_dates=len(ranking),
                                          selected=selected, scales=diagnostics))
        return answers


def matching(current, history, model, pool, profile="B", limit=1.0, *, released_dates):
    return MatchingHistory(history, released_dates, current.day, current.version).evaluate(
        current, model, pool, [(profile, limit)])[0]
