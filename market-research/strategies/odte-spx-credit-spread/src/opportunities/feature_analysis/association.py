"""Track B descriptive statistics with timestamp deduplication and session-block uncertainty."""

from collections import Counter, defaultdict

import numpy as np

from .features import LAGS, RANKED
from .matching import ROBUST
from .inputs import POPULATIONS

SEED = 20261204
N_RESAMPLES = 2000
BLOCK = 5
FEATURES = tuple((str(lag), feature) for lag in LAGS for feature in RANKED)
PERIODS = (("Apr–Jun", "2026-04-01", "2026-06-30"), ("Jul–Sep", "2026-07-01", "2026-09-30"),
           ("Oct–Nov", "2026-10-01", "2026-11-24"))


def quantiles(values):
    data = np.asarray(values, dtype=float)
    data = data[np.isfinite(data)]
    if not len(data):
        return {"n": 0}
    low, q1, med, q3, high = np.quantile(data, [.05, .25, .5, .75, .95])
    return {"n": int(len(data)), "p05": float(low), "p25": float(q1), "median": float(med),
            "p75": float(q3), "p95": float(high)}


def scope_for(tag, scope):
    return scope == tag or (scope == "primary" and tag in ("core", "primary_remainder"))


def population_counts(candidates, slots):
    rows = []
    for unit, source in (("candidate_policy", candidates), ("directional_timestamp", slots)):
        for scope in ("primary", "core", "extension_comparison"):
            for side in ("PUT", "CALL"):
                included = [r for r in source if r["side"] == side and scope_for(r["scope"], scope)]
                for population in POPULATIONS:
                    group = [r for r in included if r["population"] == population]
                    rows.append({"unit": unit, "scope": scope, "side": side, "population": population,
                                 "count": len(group), "days": len({r["date"] for r in group})})
    return rows


def features_matrix(snapshots):
    index = {key: i for i, key in enumerate(snapshots)}
    matrix = np.array([[row["snapshots"][lag][name] for lag, name in FEATURES]
                       for row in snapshots.values()], dtype=float)
    return index, matrix


def exposure_rows(data, index, matrix, *, unit, scopes):
    groups = defaultdict(list)
    for row in data:
        cats = [row["population"]] + row.get("selection_flags", [])
        if row.get("baseline") and row["population"] != "unassessable":
            if row["baseline"]["net_pnl_dollars"] < 0:
                cats.append("losing")
            if row["baseline"]["reason"] == "stop_loss":
                cats.append("stop_loss")
        for scope in scopes:
            if scope_for(row["scope"], scope) or row["segment"] == scope:
                for name in cats:
                    groups[scope, row["side"], name].append(row)
    result = []
    for (scope, side, name), group in sorted(groups.items()):
        subset = matrix[[index[r["feature_id"]] for r in group]]
        dates = np.array([r["date"] for r in group])
        for j, (lag, feature) in enumerate(FEATURES):
            valid = np.isfinite(subset[:, j])
            result.append({"unit": unit, "scope": scope, "side": side, "population": name, "lag_minutes": lag,
                           "feature": feature, **quantiles(subset[valid, j]), "eligible": len(group),
                           "missing": int(len(group) - np.count_nonzero(valid)),
                           "observed_days": int(len(np.unique(dates[valid]))), "eligible_days": len(np.unique(dates))})
    return result


def reference_rates(candidates):
    groups = defaultdict(Counter)
    days = defaultdict(set)
    for row in candidates:
        if not scope_for(row["scope"], "primary"):
            continue
        key = row["side"], row["segment"], row["spread"], row["policy"]
        groups[key][row["population"]] += 1
        days[key].add(row["date"])
    return [{"side": side, "segment": group, "spread": spread, "policy": policy,
             "days": len(days[side, group, spread, policy]), **{p: count[p] for p in POPULATIONS},
             "robust_share_of_baseline_assessable": (count["stable_robust"] + count["isolated_robust"]) /
             (sum(count.values()) - count["unassessable"]) if sum(count.values()) > count["unassessable"] else None}
            for (side, group, spread, policy), count in sorted(groups.items())]


def finite_means(values):
    count = np.isfinite(values).sum(axis=0)
    return np.divide(np.nansum(values, axis=0), count, out=np.full(count.shape, np.nan), where=count > 0)


def circular_weights(n):
    rng = np.random.default_rng(SEED)
    starts = rng.integers(n, size=(N_RESAMPLES, (n + BLOCK - 1) // BLOCK, 1))
    samples = ((starts + np.arange(BLOCK)) % n).reshape(N_RESAMPLES, -1)[:, :n]
    weights = np.zeros((N_RESAMPLES, n))
    np.add.at(weights, (np.arange(N_RESAMPLES)[:, None], samples), 1)
    return weights


def by_session(difference, pairs, dates):
    grouped = defaultdict(list)
    for i, row in enumerate(pairs):
        grouped[row["date"]].append(i)
    by_day = np.full((len(dates), len(FEATURES)), np.nan)
    for j, date in enumerate(dates):
        if date in grouped:
            by_day[j] = finite_means(difference[grouped[date]])
    return by_day


def associations(pairs, dates, index, matrix, settings):
    weights = circular_weights(len(dates))
    results = []
    for method, requested, subtype in settings:
        eligible = pairs[method]
        for side in ("PUT", "CALL"):
            selected = [p for p in eligible if p["side"] == side
                        and (scope_for(p["scope"], requested) or p["segment"] == requested)
                        and (subtype == "all_robust" or p["positive_population"] == subtype)]
            if not selected:
                continue
            positive = matrix[[index[row["positive_feature_id"]] for row in selected]]
            negative = matrix[[index[row["negative_feature_id"]] for row in selected]]
            diff = positive - negative
            per_day = by_session(diff, selected, dates)
            finite = np.isfinite(per_day)
            denom = weights @ finite
            bootstrap = np.divide(weights @ np.nan_to_num(per_day), denom,
                                  out=np.full(denom.shape, np.nan), where=denom > 0)
            day_effect = finite_means(per_day)
            for j, (lag, feature) in enumerate(FEATURES):
                paired = np.isfinite(diff[:, j])
                day_count = int(finite[:, j].sum())
                if not paired.any():
                    continue
                both = np.concatenate((positive[paired, j], negative[paired, j]))
                scale = both.std(ddof=1)
                effect = float(day_effect[j])
                ci = np.quantile(bootstrap[np.isfinite(bootstrap[:, j]), j], [.025, .975])
                chronology = {}
                for name, lo, hi in PERIODS:
                    chunk = per_day[np.array([lo <= day <= hi for day in dates]), j]
                    valid = np.isfinite(chunk)
                    chronology[name] = {"sessions": int(valid.sum()),
                                        "mean_difference": float(chunk[valid].mean()) if valid.any() else None}
                result = {"method": method, "scope": requested, "subtype": subtype, "side": side, "feature": feature,
                          "lag_minutes": lag, "pairs": int(paired.sum()), "eligible_pairs": len(selected),
                          "sessions": day_count, "positive": quantiles(positive[paired, j]),
                          "negative": quantiles(negative[paired, j]), "session_weighted_difference": effect,
                          "block_ci95_low": float(ci[0]), "block_ci95_high": float(ci[1]),
                          "standardized_difference": effect / scale if scale else None,
                          "matched_win_fraction": float(np.mean(np.sign(diff[paired, j]) * .5 + .5)),
                          "chronological_subperiods": chronology}
                results.append(result)
    return results


def rankings(rows):
    picked = [dict(r) for r in rows if r["method"] == "main" and r["scope"] in ("core", "primary")
              and r["subtype"] == "all_robust" and r["standardized_difference"] is not None and r["sessions"] >= 20]
    picked.sort(key=lambda r: (r["scope"], r["side"], -abs(r["standardized_difference"]), r["feature"], r["lag_minutes"]))
    count = Counter()
    for row in picked:
        key = row["scope"], row["side"]
        count[key] += 1
        row["rank"] = count[key]
    return picked
