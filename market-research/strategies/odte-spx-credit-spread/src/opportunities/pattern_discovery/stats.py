"""Equal-date summaries and uncertainty for fixed exploratory comparisons."""

from collections import Counter, defaultdict

import numpy as np
from scipy.stats import rankdata

from feature_analysis.association import PERIODS, circular_weights, quantiles

ROBUST = ("stable_robust", "isolated_robust")
FAVORABLE = ROBUST + ("baseline_only_failure", "baseline_only_uncertain")
ANALYSIS_SCOPES = ("primary", "core", "extension")


def scope(row, name):
    t = row["entry_second"]
    return (t < 43200 if name == "primary" else t < 39600 if name == "core" else t >= 43200)


def chronology(date):
    return next(name for name, start, end in PERIODS if start <= date <= end)


def share(n, d):
    return n / d if d else None


class BlockSummary:
    def __init__(self, dates):
        self.dates = dates
        self.weights = circular_weights(len(dates))

    def evaluate(self, groups):
        n = len(groups)
        if not n:
            return {"sessions": 0, "mean": None, "ci_low": None, "ci_high": None, "p_normal_block": None,
                    "chronology": {}}
        values = np.array([np.mean(groups[d]) if d in groups else 0 for d in self.dates], dtype=float)
        mask = np.array([d in groups for d in self.dates])
        total = self.weights @ mask
        estimates = (self.weights @ values)[total > 0] / total[total > 0]
        estimate = values[mask].mean()
        lo, hi = np.quantile(estimates, [.025, .975])
        sd = estimates.std(ddof=1) if len(estimates) > 1 else 0
        from math import erfc, sqrt
        p = erfc(abs(estimate) / (sd * sqrt(2))) if sd else None
        periods = defaultdict(list)
        for day, value in zip(self.dates, values):
            if day in groups:
                periods[chronology(day)].append(value)
        return {"sessions": int(mask.sum()), "mean": float(estimate), "ci_low": float(lo), "ci_high": float(hi),
                "p_normal_block": p, "chronology": {
                    k: {"sessions": len(v), "mean": float(np.mean(v))} for k, v in periods.items()}}


def holm(rows, field="p_normal_block"):
    values = sorted((row[field], i) for i, row in enumerate(rows) if row[field] is not None)
    adjusted = 0.0
    for rank, (p, i) in enumerate(values):
        adjusted = max(adjusted, min(1.0, p * (len(values) - rank)))
        rows[i]["holm_p"] = adjusted


def correlation(x, y):
    if len(x) < 3 or max(x) == min(x) or max(y) == min(y):
        return None
    return float(np.corrcoef(rankdata(x), rankdata(y))[0, 1])


def clock_classes(rows, delay):
    tags = defaultdict(set)
    for row in rows:
        tags[row["feature_id"], row["side"]].add(row["clocks"][delay]["class"])
    order = ROBUST + ("baseline_only_failure", "baseline_only_uncertain", "unfavorable", "unassessable")
    return {key: next(c for c in order if c in values) for key, values in tags.items()}


def counts(rows, delay):
    labels = Counter(row["clocks"][delay]["class"] for row in rows)
    baseline = len(rows) - labels["unassessable"]
    paired = sum(all(row["clocks"][delay][k]["status"] != "unassessable" for k in ("baseline", "conservative"))
                 for row in rows)
    favorable = sum(labels[c] for c in FAVORABLE)
    robust = sum(labels[c] for c in ROBUST)
    return {"scheduled": len(rows), "baseline_assessable": baseline, "paired_assessable": paired,
            "unassessable": labels["unassessable"], "baseline_favorable": favorable,
            "robust": robust, "stable_robust": labels["stable_robust"], "isolated_robust": labels["isolated_robust"],
            "baseline_only_failure": labels["baseline_only_failure"],
            "baseline_only_uncertain": labels["baseline_only_uncertain"],
            "baseline_favorable_rate": share(favorable, baseline), "paired_robust_rate": share(robust, paired),
            "paired_stable_rate": share(labels["stable_robust"], paired)}
