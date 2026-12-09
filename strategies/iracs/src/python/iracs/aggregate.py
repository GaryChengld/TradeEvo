"""Streaming support-only summaries over the full scheduled calendar."""
from collections import Counter, defaultdict
from dataclasses import dataclass, field

from .calendar import CLOCKS
from .census_contract import FAMILIES


def increment(histogram, key):
    histogram[str(key)] += 1


@dataclass
class Coverage:
    scheduled_dates: set = field(default_factory=set)
    supported_dates: set = field(default_factory=set)
    clocks: int = 0
    supported: int = 0
    reasons: Counter = field(default_factory=Counter)
    counts: dict = field(default_factory=lambda: defaultdict(Counter))
    distance: Counter = field(default_factory=Counter)
    market: Counter = field(default_factory=Counter)
    selected_opening: Counter = field(default_factory=Counter)
    first_supported: list | None = None
    realized: Counter = field(default_factory=Counter)
    realized_dates: set = field(default_factory=set)

    def push(self, row, decision, realized):
        day = row["day"]
        self.scheduled_dates.add(day)
        self.clocks += 1
        if realized is not None:
            self.realized["COMPLETE" if realized["joint_primary"] else "NOT_COMPLETE"] += 1
            if realized["joint_primary"]:
                self.realized_dates.add(day)
        if decision["state"] == "SUPPORTED":
            self.supported += 1
            self.supported_dates.add(day)
            if self.first_supported is None:
                self.first_supported = [day, row["minute"]]
        else:
            self.reasons[decision["state"] + ":" + decision["reason"]] += 1
        if "selected" in decision:
            for key in ("feature_dates", "supported_dates", "comparable_dates"):
                increment(self.counts[key], decision[key])
            increment(self.counts["selected_neighbors"], len(decision["selected"]))
            for _, _, _, distance, market, opening, _ in decision["selected"]:
                increment(self.distance, int(float(distance) * 10))
                if market is not None:
                    increment(self.market, int(float(market) * 10))
                self.selected_opening["complete" if opening else "incomplete"] += 1

    def export(self):
        return {"scheduled_dates": len(self.scheduled_dates), "scheduled_clocks": self.clocks,
                "matching_supported_dates": len(self.supported_dates), "matching_supported_clocks": self.supported,
                "first_supported": self.first_supported, "reason_counts": dict(self.reasons),
                "count_distributions": {key: dict(values) for key, values in self.counts.items()},
                "selected_total_distance_bins": dict(self.distance), "selected_market_distance_bins": dict(self.market),
                "selected_opening_cohort": dict(self.selected_opening), "realized_joint_support": dict(self.realized),
                "realized_joint_supported_dates": len(self.realized_dates)}


def period(day, ordinal, count):
    if day.startswith("2026-"):
        month = int(day[5:7])
        return "APR_JUN" if month <= 6 else "JUL_SEP" if month <= 9 else "OCT_NOV"
    return f"SYNTHETIC_BLOCK_{min(2, ordinal * 3 // count) + 1}"


class Census:
    """Published after RELEASE. Realized support is descriptive only."""
    def __init__(self, dates):
        self.dates = tuple(dates)
        self.processed = []
        self.cells = defaultdict(Coverage)

    def add(self, day, availability, support):
        ordinal = len(self.processed)
        if ordinal >= len(self.dates) or self.dates[ordinal] != day:
            raise ValueError("aggregation dates must follow the scheduled spine")
        for rows in (availability, support):
            if [row["minute"] for row in rows] != list(CLOCKS) or any(row["day"] != day for row in rows):
                raise ValueError("aggregation input violates the scheduled spine")
        self.processed.append(day)
        chronological = period(day, ordinal, len(self.dates))
        for row, realized in zip(availability, support):
            strata = (("ALL", "ALL"), (chronological, "ALL"),
                      ("ALL", "OPENING_COMPLETE" if row["opening_complete"] else "OPENING_INCOMPLETE"))
            groups = defaultdict(dict)
            for d in row["availability"]:
                version = (d["pool"], d["profile"], d["limit"])
                groups[version][d["model"]] = d
                for p, opening in strata:
                    self.cells[("MODEL", d["model"], *version, p, opening)].push(row, d, realized)
            for version, decisions in groups.items():
                for family, models in FAMILIES.items():
                    failed = [model for model in models if decisions[model]["state"] != "SUPPORTED"]
                    d = {"state": "SUPPORTED", "reason": None} if not failed else {
                        "state": "ERROR" if any(decisions[m]["state"] == "ERROR" for m in failed) else "UNKNOWN",
                        "reason": "COMMON_SUPPORT_MISSING"}
                    for p, opening in strata:
                        self.cells[("FAMILY", family, *version, p, opening)].push(row, d, realized)

    def report(self):
        if tuple(self.processed) != self.dates:
            raise ValueError("scheduled population is incomplete")
        return {"schema": "IRACS-SUPPORT-CENSUS-0.1", "scheduled_dates": len(self.dates),
                "scheduled_clocks": len(self.dates) * len(CLOCKS),
                "distance_bin_width": "0.1", "shared_candidate_requirement": "R2 for every family",
                "cells": [{"unit": unit, "name": name, "pool": pool, "profile": profile, "limit": limit,
                           "period": p, "opening": opening, **value.export()}
                          for (unit, name, pool, profile, limit, p, opening), value in sorted(self.cells.items())]}
