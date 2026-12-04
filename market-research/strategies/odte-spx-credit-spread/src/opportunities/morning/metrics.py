"""Counting and quantiles for scheduled, assessable, and jointly assessable candidates."""

from array import array
from collections import Counter, defaultdict
from math import floor


def stats(values):
    values = sorted(values)
    if not values:
        return {"n": 0}

    def q(fraction):
        rank = fraction * (len(values) - 1)
        low = floor(rank)
        return values[low] + (values[min(low + 1, len(values) - 1)] - values[low]) * (rank - low)

    return {"n": len(values), "min": values[0], **{name: q(fraction) for name, fraction in (
        ("p01", .01), ("p05", .05), ("p25", .25), ("median", .5), ("p75", .75), ("p95", .95), ("p99", .99)
    )}, "max": values[-1]}


def fraction(n, d):
    return n / d if d else None


def assessed(event):
    return event["status"] != "unassessable"


class Cell:
    def __init__(self):
        self.counts = Counter()
        self.days = defaultdict(set)
        self.values = defaultdict(lambda: array("d"))

    def observe(self, day, result, distribution=True):
        self.counts["scheduled"] += 1
        self.days["scheduled"].add(day)
        for scenario, status in result["scenario_status"].items():
            self.counts[f"{scenario}_{status}"] += 1
        self.counts["missing_liquidation"] += result["missing_liquidation"]
        self.counts["paired_assessable"] += result["paired_assessable"]
        if result["robust"]:
            self.counts["robust"] += 1
            self.days["robust"].add(day)
        if not assessed(result):
            return
        self.counts["assessable"] += 1
        self.days["assessable"].add(day)
        if result["status"] == "favorable":
            self.counts["favorable"] += 1
            self.days["favorable"].add(day)
        event = result["baseline"]
        hold = result["holding_metrics"]
        self.counts["targets"] += hold["profit_target_reached"]
        self.counts["stops"] += event["reason"] == "stop_loss"
        self.counts["short_breach_observed"] += hold["marked_short_strike_breach"] is not None
        self.counts["short_breaches"] += hold["marked_short_strike_breach"] is True
        if distribution:
            for key in ("net_pnl_dollars", "return_on_risk", "mae_dollars", "mfe_dollars", "hold_minutes"):
                self.values[key].append(event[key])

    def export(self):
        n = self.counts
        return {
            **{k: n[k] for k in ("scheduled", "assessable", "favorable", "paired_assessable", "robust",
                                "missing_liquidation", "targets", "stops", "short_breach_observed", "short_breaches")},
            **{f"{status}_days": len(self.days[status]) for status in ("scheduled", "assessable", "favorable", "robust")},
            "assessable_rate": fraction(n["assessable"], n["scheduled"]),
            "favorable_rate_given_assessable": fraction(n["favorable"], n["assessable"]),
            "robust_rate_given_paired": fraction(n["robust"], n["paired_assessable"]),
            "target_rate": fraction(n["targets"], n["assessable"]), "stop_rate": fraction(n["stops"], n["assessable"]),
            "short_breach_rate": fraction(n["short_breaches"], n["short_breach_observed"]),
            "scenario_counts": {key: count for key, count in n.items() if key.endswith(
                ("_favorable", "_unfavorable", "_unassessable"))},
            "distributions": {key: stats(values) for key, values in self.values.items()},
        }


class Risk:
    def __init__(self):
        self.count = Counter()
        self.days = set()
        self.values = defaultdict(lambda: array("d"))

    def observe(self, day, row, result):
        event, hold = result["baseline"], result["holding_metrics"]
        self.days.add(day)
        self.count.update({"n": 1, "breach_checked": hold["marked_short_strike_breach"] is not None,
                           "breach": hold["marked_short_strike_breach"] is True, "stop": event["reason"] == "stop_loss",
                           "negative_pnl": event["net_pnl_dollars"] < 0, "robust": result["robust"],
                           "favorable": result["status"] == "favorable"})
        self.values["five_minute_debit_change_dollars"].extend(hold["five_minute_debit_changes_dollars"])
        shock = row["shock"] or {}
        double_cost = hold["net_pnl_dollars_double_cost_at_same_exit"]
        for key, value in {
            **{key: event[key] for key in ("mae_dollars", "mfe_dollars", "net_pnl_dollars", "return_on_risk", "hold_minutes")},
            **{key: hold[key] for key in ("mae_over_entry_credit", "minimum_signed_short_strike_distance",
                                          "stop_overshoot_dollars")},
            "minutes_to_expiration": row["seconds_to_expiration"] / 60,
            "entry_short_distance_points": row["distance_to_short_points"],
            "net_pnl_change_double_cost_same_exit_dollars": double_cost - event["net_pnl_dollars"]
            if double_cost is not None else None,
            "short_position_gamma_dollars_per_spx_point_squared": shock.get(
                "short_position_gamma_dollars_per_spx_point_squared"),
            **{f"shock_adverse_{n}_debit_change_dollars": value
               for n, value in shock.get("adverse_debit_change_dollars", {}).items()},
        }.items():
            if value is not None:
                self.values[key].append(value)

    def export(self):
        n = self.count
        return {"n": n["n"], "days": len(self.days), "stops": n["stop"],
                "loss_rate": fraction(n["negative_pnl"], n["n"]),
                "observed_short_breach_rate": fraction(n["breach"], n["breach_checked"]),
                "robust_rate_given_favorable": fraction(n["robust"], n["favorable"]),
                "distributions": {key: stats(values) for key, values in self.values.items()}}


def hold_bucket(minutes):
    return next((f"<{limit}" for limit in (15, 30, 60, 90, 120) if minutes < limit), "120+")
