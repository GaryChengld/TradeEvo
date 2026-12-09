"""MR042 retrospective tables built only from an already frozen causal payload."""

from collections import Counter, defaultdict
from dataclasses import dataclass
from statistics import mean

import numpy as np

from displacement_market import dist
from feature_analysis.association import circular_weights
from multi_horizon_matches import adverse
from multi_horizon_paths import PRIMARY, STAGES
from pattern_discovery.stats import FAVORABLE, chronology, share
from pattern_priority_archive import POPULATIONS, SCENARIOS, key, unique
from practical_selection import label_segment
from stabilization_anatomy_causal import GROUPS, POLARITIES


@dataclass(frozen=True)
class Joined:
    anchor: object
    position_id: str | None
    classification: str
    construction: str
    populations: dict
    pricing: dict
    risk: dict
    joint_group: str | None
    unresolved_reasons: tuple
    risk_support: str

    @property
    def mark(self):
        return self.anchor.mark


def attach(causal, causal_sha256, archive, economic_cells):
    if causal.freeze() != causal_sha256:
        raise ValueError("causal payload differs from the frozen receipt")
    cells = unique(economic_cells, key)
    marks = {r.mark for r in causal.schedule}
    if not all(marks <= source.keys() for source in (cells, archive.labels, archive.construction, archive.risk)):
        raise ValueError("a frozen mark is missing from the verified archive")
    positions = [cells[m]["position_id"] for m in sorted(marks) if cells[m]["position_id"] is not None]
    if len(positions) != len(set(positions)):
        raise ValueError("duplicate economic position identity")
    result = []
    for anchor in causal.anchors:
        m = anchor.mark
        cell, r = cells[m], archive.risk[m]
        p = cell["position_id"]
        prices = archive.prices.get(m, {})
        labels = {name: archive.labels[m][name] for name in POPULATIONS}
        cls = cell["classification"]
        status = r["label"]
        slr = status["slr"]
        favorable = cls in FAVORABLE if cls in (*FAVORABLE, "unfavorable") else None
        if key(r) != m or labels["slr"] is not slr or labels["favorable"] is not favorable:
            raise ValueError("original outcome and membership disagree")
        if (p is None and (prices or favorable is not None)) or (p is not None and set(prices) != set(SCENARIOS)):
            raise ValueError("original position or scenario identity differs")
        if any(pay["candidate_id"] != p + "/" + scenario or pay["scenario"] != scenario
               or pay["resolved"] != (pay["pnl"] is not None) for scenario, pay in prices.items()):
            raise ValueError("original scenario identity or resolution differs")
        if p is not None and prices["baseline"]["resolved"] != (favorable is not None):
            raise ValueError("original favorable support differs")
        reasons = []
        if p is None:
            reasons.append("no_position")
        elif favorable is None:
            reasons.append("unresolved_baseline" if not prices["baseline"]["resolved"] else "pcv2_unknown")
        if slr is None:
            reasons.append("slr_unknown")
        complete = all(r["paths"][h] is not None for h in PRIMARY)
        if status["complete"] is not complete or (slr is True and not complete) or (complete and slr is None):
            raise ValueError("inherited risk support disagrees")
        risk_support = "four_horizon_complete" if complete else "partial_known_failure" if slr is False else "unknown_risk"
        group = None if reasons else {(True, True): "A", (True, False): "B",
                                      (False, True): "C", (False, False): "D"}[favorable, slr]
        result.append(Joined(anchor, p, cls, archive.construction[m], labels, prices, r, group,
                             tuple(reasons), risk_support))
    return tuple(result)


def estimate(values, dates, weights=None):
    values = tuple((m, v) for m, v in values if v is not None)
    by_date = defaultdict(list)
    for m, value in values:
        by_date[m.day].append(value)
    daily = {d: mean(rows) for d, rows in by_date.items()}
    out = {"n": len(values), "dates": len(daily), "pooled": mean(v for _, v in values) if values else None,
           "equal_date": mean(daily.values()) if daily else None}
    if weights is not None:
        known = weights @ np.array([d in daily for d in dates])
        undefined = int(np.count_nonzero(known == 0))
        interval = None
        if not undefined:
            draws = (weights @ np.array([daily.get(d, 0) for d in dates])) / known
            interval = tuple(map(float, np.quantile(draws, [.025, .975])))
        out.update({"undefined_draws": undefined, "draws": len(known), "nominal_95_interval": interval})
    return out


def summarize(joined, dates, *, intervals=True, weights=None):
    ordered = tuple(sorted(joined, key=lambda r: r.mark))
    if intervals and weights is None:
        weights = circular_weights(len(dates))

    def metric(get, use_intervals=False):
        return estimate(((r.mark, get(r)) for r in ordered), dates, weights if use_intervals else None)

    populations = {}
    for name in POPULATIONS:
        v = Counter(r.populations[name] for r in ordered)
        populations[name] = {"true": v[True], "false": v[False], "unknown": v[None],
                             "cohort_n": len(ordered), "known": metric(lambda r: r.populations[name], True)}

    def joint(rows):
        n = sum(r.joint_group is not None for r in rows)
        return {"cohort": len(rows), "known": n, "cells": {
            g: {"n": sum(r.joint_group == g for r in rows),
                "share": share(sum(r.joint_group == g for r in rows), n)} for g in GROUPS},
                "excluded": [{"mark": r.mark, "reasons": r.unresolved_reasons, "position_id": r.position_id,
                              "classification": r.classification, "slr": r.populations["slr"]}
                             for r in rows if r.joint_group is None]}
    scenarios = {}
    for name in SCENARIOS:
        payoffs = [r.pricing[name] for r in ordered if name in r.pricing]
        resolved = sum(p["resolved"] for p in payoffs)
        scenarios[name] = {"positions": len(payoffs), "resolved": resolved, "unresolved": len(payoffs)-resolved,
                           "no_position": len(ordered)-len(payoffs),
                           "payoff": metric(lambda r: r.pricing.get(name, {}).get("pnl"))}
    adverse_stats = {}
    for h in PRIMARY:
        adverse_stats[h] = {"mean": metric(lambda r: adverse(r.risk, h), True),
                            "distribution": dist(x for r in ordered if (x := adverse(r.risk, h)) is not None)}
    return {"cohort_n": len(ordered), "cohort_dates": len({r.mark.day for r in ordered}),
            "risk_support": dict(Counter(r.risk_support for r in ordered)),
            "construction": dict(Counter(r.construction for r in ordered)),
            "classification": dict(Counter(r.classification for r in ordered)),
            "populations": populations, "joint": joint(ordered),
            "joint_four_horizon": joint([r for r in ordered if r.risk_support == "four_horizon_complete"]),
            "scenarios": scenarios, "adverse": adverse_stats,
            "incremental": {f"{a}_{b}": metric(lambda r: r.risk["label"]["incremental_peaks"][f"{a}_{b}"])
                            for a, b in STAGES},
            "delayed": {field: metric(lambda r: r.risk["label"][field])
                        for field in ("delayed", "delayed_unconditional", "early_safe")},
            "strict_above_30_at_120": metric(lambda r: None if adverse(r.risk, "120") is None
                                             else adverse(r.risk, "120") > 30)}


def descriptive_tables(joined, dates):
    weights = circular_weights(len(dates))
    rows = tuple(joined)
    by_date = defaultdict(list)
    for r in rows:
        by_date[r.mark.day].append(r)
    return {"all": summarize(rows, dates, weights=weights),
            "by_scheduled_date": [{"date": d, "summary": summarize(by_date[d], dates, intervals=False)}
                                  for d in dates],
            "four_horizon_complete": summarize(
                [r for r in rows if r.risk_support == "four_horizon_complete"], dates, weights=weights),
            "by_polarity": {str(p): summarize([r for r in rows if r.anchor.onset.polarity == p], dates, weights=weights)
                            for p in POLARITIES},
            "by_joint_group": {g: summarize([r for r in rows if r.joint_group == g], dates, intervals=False)
                               for g in GROUPS},
            "by_availability": [{"polarity": p, "period": period, "clock": clock, "opening_complete": opening,
                                 "summary": summarize(group, dates, intervals=False)}
                                for (p, period, clock, opening), group in sorted(_strata(rows).items())]}


def _strata(rows):
    groups = defaultdict(list)
    for r in rows:
        o = r.anchor.onset
        groups[o.polarity, chronology(r.mark.day), label_segment(o.nominal), o.opening_complete].append(r)
    return groups
