"""Continuous marked risk and common-horizon adverse-excursion associations."""

from collections import defaultdict

from feature_analysis.association import quantiles
from .comparisons import RISK_FEATURES, RISK_METRICS, assessed_event, paired
from .stats import ANALYSIS_SCOPES, ROBUST, correlation, scope


def risk_metrics(row, forward, delay):
    event = assessed_event(row, clock=delay)
    if event is None:
        return {}
    result = {**{k: event[k] for k in ("mae_dollars", "net_pnl_dollars", "return_on_risk")},
              "stop_loss": int(event["reason"] == "stop_loss"),
              "robust": int(row["clocks"][delay]["class"] in ROBUST) if paired(row, delay) else None}
    for h in (15, 30, 60):
        stamp = str(h)
        if stamp in forward:
            result[f"underlying_adverse_{h}m_bp"] = forward[stamp][row["side"].lower() + "_adverse_bp"]
        if delay == "0" and stamp in row["horizons"]:
            result[f"modeled_mae_{h}m_dollars"] = row["horizons"][stamp]["marked_mae_dollars"]
    return result


def analyze_risk(rows, features, future, blocks):
    results = []
    for delay in ("0", "15"):
        for interval in ANALYSIS_SCOPES:
            for side in ("PUT", "CALL"):
                sub = [r for r in rows if r["side"] == side and scope(r, interval)]
                bins = defaultdict(list)
                for row in sub:
                    outcome = risk_metrics(row, future[row["feature_id"]], delay)
                    if outcome:
                        key = row["date"], row["spread"], row["policy"], row["entry_second"] < 39600
                        item = features[row["feature_id"]], outcome
                        bins["all_assessable", key].append(item)
                        category = row["clocks"][delay]["class"]
                        if category in ROBUST:
                            bins[category, key].append(item)
                for population in ("all_assessable", *ROBUST):
                    relevant = {block: items for (group, block), items in bins.items() if group == population}
                    for measure in RISK_FEATURES:
                        for outcome in RISK_METRICS:
                            if delay != "0" and outcome.startswith("modeled_"):
                                continue
                            validated = defaultdict(list)
                            raw_x, raw_y = [], []
                            for (day, _, _, _), items in relevant.items():
                                pairs = [(f[measure], o[outcome]) for f, o in items
                                         if f.get(measure) is not None and o.get(outcome) is not None]
                                if not pairs:
                                    continue
                                x, y = zip(*pairs)
                                raw_x.extend(x)
                                raw_y.extend(y)
                                estimate = correlation(x, y)
                                if estimate is not None:
                                    validated[day].append(estimate)
                            results.append({"delay": delay, "scope": interval, "side": side, "population": population,
                                            "feature": measure, "outcome": outcome, "paired_cells": len(raw_x),
                                            "assessable_cells": sum(map(len, relevant.values())),
                                            "feature_distribution": quantiles(raw_x), "outcome_distribution": quantiles(raw_y),
                                            "pooled_spearman": correlation(raw_x, raw_y), **blocks.evaluate(validated)})
    return results
