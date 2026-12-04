"""Compute coverage denominators, conditional candidate rates, and comparison distributions."""

from collections import Counter
from itertools import chain

from morning.metrics import Cell, fraction, stats
from phase1.data import label

from .analysis import FIELDS, METHODS, VARIANTS, timed_stats
from .source import OPEN

FLAGS = (
    "eligible", "assessable", "paired_assessable", "stable_assessable", "two_assessable",
    "baseline", "robust", "stable_robust", "two_robust", "without_baseline_observed",
    "without_robust_observed", "without_baseline_with_complete_coverage", "without_robust_with_complete_coverage",
    "insufficient_baseline_absence", "insufficient_robust_absence", "incomplete_baseline", "incomplete_paired",
)
CONDITIONAL = {"baseline": "assessable", "robust": "paired_assessable", "stable_robust": "stable_assessable",
               "two_robust": "two_assessable"}


def coverage(states):
    counts = {flag: sum(day[flag] for day in states) for flag in FLAGS}
    return {
        "analyzable_days": len(states), **counts,
        **{f"{name}_pct_all_days": fraction(count, len(states)) for name, count in counts.items()},
        **{f"{name}_conditional_pct": fraction(counts[name], counts[denominator])
           for name, denominator in CONDITIONAL.items()},
        "scheduled_slots": sum(day["scheduled_slots"] for day in states),
        "assessable_slots": sum(day["assessable_slots"] for day in states),
        "paired_slots": sum(day["paired_slots"] for day in states),
    }


def first_summary(states):
    rows = []
    summaries = {}
    fields = next(iter(states))["first"] if states else ()
    for name in fields:
        values = [state["first"][name] for state in states]
        summaries[name] = {**timed_stats(values), "days_without_observed": sum(value is None for value in values)}
        for length in (15, 30):
            bins = Counter("none" if at is None else label(at // (length * 60) * length * 60) for at in values)
            rows.extend({"kind": name, "bin_start_et": start, "bin_minutes": length,
                         "days": count, "pct_all_days": fraction(count, len(states))}
                        for start, count in sorted(bins.items()))
    return summaries, rows


def trade_distributions(entries):
    return {scenario: {field: stats(item[scenario][field] for item in entries) for field in FIELDS}
            for scenario in ("baseline", "conservative")}


def selection_summary(records):
    counts = Counter(len(day["selected"]) for day in records)
    entries = list(chain.from_iterable(day["selected"] for day in records))
    selected = [day["selected"] for day in records if day["selected"]]
    safe_exit = lambda trades: max(item[side]["exit_second"] for side in ("baseline", "conservative") for item in trades)
    return {
        "zero_days": counts[0], "one_days": counts[1], "two_days": counts[2], "trades": len(entries),
        "first_entry_seconds": timed_stats(trades[0]["entry_second"] for trades in selected),
        "second_entry_seconds": timed_stats(trades[1]["entry_second"] for trades in selected if len(trades) == 2),
        "last_exit_seconds": timed_stats(safe_exit(trades) for trades in selected),
        "trade_distributions": trade_distributions(entries),
        "daily_distributions": {
            side: {"pnl_all_days": stats(sum(item[side]["net_pnl_dollars"] for item in day["selected"]) for day in records),
                   "pnl_active_days": stats(sum(item[side]["net_pnl_dollars"] for item in trades) for trades in selected),
                   "max_trade_mae_active_days": stats(max(item[side]["mae_dollars"] for item in trades) for trades in selected),
                   "holding_minutes_active_days": stats(sum(item[side]["hold_minutes"] for item in trades) for trades in selected)}
            for side in ("baseline", "conservative")},
    }


def selection_time_bins(records):
    rows = []
    for name, one, two in (
        ("first_entry", lambda xs: xs[0]["entry_second"], False),
        ("second_entry", lambda xs: xs[1]["entry_second"], True),
        ("last_exit", lambda xs: max(item[side]["exit_second"] for item in xs for side in ("baseline", "conservative")), False),
    ):
        values = [one(r["selected"]) if len(r["selected"]) >= (2 if two else 1) else None for r in records]
        bins = Counter("none" if value is None else label(value // 900 * 900) for value in values)
        rows.extend({"kind": name, "bin_start_et": key, "days": n, "pct_all_days": fraction(n, len(records))}
                    for key, n in sorted(bins.items()))
    return rows


def case_summary(active, variant, selection_records, robust_items, events):
    states = [day["variants"][variant] for day in active]
    s = coverage(states)
    s.update({name: sum(day[name] for day in states)
              for name in ("baseline_zones", "robust_zones", "stable_robust_zones", "isolated_robust_zones")})
    s["first"], _ = first_summary(states)
    counts = events.export()
    s["candidate_counts"] = counts
    s["robust_share_of_baseline_favorable"] = fraction(counts["robust"], counts["favorable"])
    s["robust_outcomes"] = trade_distributions(robust_items)
    s["selections"] = {}
    for method in METHODS:
        for limit in (1, 2):
            selected = [case for case in selection_records if case["method"] == method and case["limit"] == limit
                        and case["variant"] == variant]
            s["selections"][f"{method}_{limit}"] = selection_summary(selected)
    return s


def candidate_stats(cells):
    cell = Cell()
    robust = []
    for row, policy, event in cells:
        cell.observe(row["date"], event)
        if event["robust"]:
            robust.append(event)
    return {**cell.export(), "robust_outcomes": trade_distributions(robust)}


def changes(original, post):
    def delta(a, b):
        return {"original": a, "post_open": b, "absolute": b - a if a is not None and b is not None else None,
                "relative_pct": (b - a) / abs(a) if a and b is not None else None}

    result = {name: delta(original[name], post[name]) for name in
              ("robust", "stable_robust", "robust_zones", "stable_robust_zones", "two_robust",
               "robust_pct_all_days", "stable_robust_pct_all_days", "robust_share_of_baseline_favorable")}
    result["first_robust_seconds_after_open"] = delta(original["first"]["robust_any"]["median"] - OPEN,
                                                      post["first"]["robust_any"]["median"] - OPEN)
    for model in ("baseline", "conservative"):
        for metric, percentile in (("net_pnl_dollars", "median"), ("net_pnl_dollars", "p05"),
                                   ("mae_dollars", "median"), ("mae_dollars", "p95"),
                                   ("hold_minutes", "median"), ("return_on_risk", "median")):
            key = f"{model}_{metric}_{percentile}"
            result[key] = delta(original["robust_outcomes"][model][metric][percentile],
                                post["robust_outcomes"][model][metric][percentile])
    for method in METHODS:
        before = original["selections"][f"{method}_2"]
        after = post["selections"][f"{method}_2"]
        for key in ("first_entry_seconds", "last_exit_seconds"):
            result[f"{method}_{key}_after_open"] = delta(before[key]["median"] - OPEN, after[key]["median"] - OPEN)
    return result
