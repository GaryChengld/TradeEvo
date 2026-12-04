"""Collect daily coverage, first times, cohort statistics, and representative selections."""

from array import array
from collections import Counter, defaultdict

from phase1.data import BAR, clock, label
from phase1.reporting import adjacent

from .metrics import Cell, Risk, assessed, fraction, hold_bucket, stats
from .zones import cohort, ends, has_two, member, mode, representatives, zones

PRIMARY = clock("12:00")
EXTENDED = clock("12:30")
LATE = clock("14:00")
SIDES = ("PUT", "CALL")
MODES = ("oracle", "fixed")
DIMENSIONS = ("any", "put", "call", "first_multi_entry")


def first_times(entries, zone_records):
    result = {key: min((r["entry"] for r in entries if side is None or r["side"] == side), default=None)
              for key, side in (("any", None), ("put", "PUT"), ("call", "CALL"))}
    result["first_multi_entry"] = min((r["first_second"] for r in zone_records if r["stable"]), default=None)
    return result


def morning_coverage(entries, robust, slots, cutoff):
    early = [entry for entry in entries if entry["entry"] < cutoff]
    stress_early = [entry for entry in robust if entry["entry"] < cutoff]
    scheduled = [state for stamp, state in slots.items() if stamp < cutoff]
    after = any(entry["entry"] >= cutoff for entry in entries)
    complete = bool(scheduled) and all(state[0] for state in scheduled)
    paired_complete = bool(scheduled) and all(state[1] for state in scheduled)
    return {
        "favorable_morning": bool(early), "robust_morning": bool(stress_early),
        "two_distinct_baseline": has_two(early), "two_distinct_robust": has_two(stress_early, robust=True),
        "afternoon_only_observed": after and not early,
        "afternoon_only_with_complete_morning_coverage": after and not early and complete,
        "no_favorable_observed": not entries,
        "no_favorable_with_complete_coverage": not entries and bool(slots) and all(state[0] for state in slots.values()),
        "insufficient_for_morning_absence": not early and not complete,
        "insufficient_for_robust_morning_absence": not stress_early and not paired_complete,
        "scheduled_morning_slots": len(scheduled), "assessable_morning_slots": sum(state[0] for state in scheduled),
        "paired_morning_slots": sum(state[1] for state in scheduled),
    }


def summarize_selections(days, selections):
    by_day = defaultdict(list)
    for row in selections:
        by_day[row["date"]].append(row)
    counts = Counter(len(by_day[day]) for day in days)
    selected_days = [by_day[day] for day in days if by_day[day]]
    return {
        "days_with_zero": counts[0], "days_with_one": counts[1], "days_with_two": counts[2],
        "first_entry_seconds": stats(min(r["entry_second"] for r in rows) for rows in selected_days),
        "last_exit_seconds": stats(max(r["latest_scenario_exit_second"] for r in rows) for rows in selected_days),
        **{f"trade_{field}": stats(r[field] for r in selections) for field in ("baseline_pnl_dollars",
                   "conservative_pnl_dollars", "baseline_mae_dollars", "conservative_mae_dollars", "holding_minutes")},
        **{f"daily_{field}_when_selected": stats(sum(r[field] for r in rows) for rows in selected_days)
           for field in ("baseline_pnl_dollars", "conservative_pnl_dollars")},
        "daily_baseline_pnl_including_zero_days": stats(sum(r["baseline_pnl_dollars"] for r in by_day[day]) for day in days),
        "worst_trade_mae_on_selected_day_dollars": stats(
            max(r["baseline_mae_dollars"] for r in rows) for rows in selected_days),
    }


class Study:
    def __init__(self, settings, source_run):
        self.settings = settings
        self.source_run = source_run
        self.segments = {key: tuple(map(clock, pair)) for key, pair in settings["segments"].items()}
        self.cells = defaultdict(Cell)
        self.bins = defaultdict(Cell)
        self.segment_counts = defaultdict(Counter)
        self.risk = defaultdict(Risk)
        self.matched = defaultdict(Risk)
        self.selections = defaultdict(list)
        self.overall_zones = defaultdict(Counter)
        self.case_outcomes = defaultdict(Counter)
        self.qualified = defaultdict(lambda: defaultdict(lambda: array("d")))
        self.daily = []
        self.examples = {}

    def segment(self, time):
        return next(name for name, (start, end) in self.segments.items() if start <= time < end)

    def observe_risk(self, day, row, policy, result):
        stamp = row["entry_second"]
        period = "morning" if stamp < PRIMARY else "after_1400" if stamp >= LATE else None
        if period:
            self.risk[period, "all"].observe(day, row, result)
            if result["status"] == "favorable":
                self.risk[period, "favorable"].observe(day, row, result)
            if result["robust"]:
                self.risk[period, "robust"].observe(day, row, result)
            self.matched[period, row["direction"], row["spread_id"], policy,
                         hold_bucket(result["baseline"]["hold_minutes"])].observe(day, row, result)
        if stamp < PRIMARY:
            grade = ("robust" if result["robust"] else "unfavorable"
                     if result["status"] == "unfavorable" and result["baseline"]["net_pnl_dollars"] < 0 else None)
            key = (row["direction"], grade)
            if grade and key not in self.examples:
                self.examples[key] = {"date": day, "row": row, "policy": policy, "event": result}

    def segment_zones(self, entries, day, case, m, category):
        by_segment = defaultdict(list)
        for item in entries:
            by_segment[self.segment(item["entry"])].append(dict(item))
        for segment, group in by_segment.items():
            grouped = defaultdict(list)
            for item in group:
                grouped[cohort(item)].append(item["entry"])
            side = group[0]["side"]
            for (spread, policy), times in grouped.items():
                self.segment_counts[case, segment, side, spread, policy][f"{category}_windows"] += sum(
                    len(run) > 1 for run in adjacent(sorted(times), BAR, int))
            for zone in zones(group, day, case, m, category, segment):
                for spread, policy in zone["cohort_support"]:
                    self.segment_counts[case, segment, side, spread, policy][f"{category}_zones"] += 1
                yield zone

    def record_representatives(self, day, robust):
        for method in ("earliest", "quality"):
            for item in representatives(robust, method):
                baseline, conservative = item["baseline"], item["conservative"]
                self.selections[method].append({
                    "date": day, "method": method, "zone": item["zone"], "direction": item["side"],
                    "spread": item["spread"], "policy": item["policy"], "entry_et": label(item["entry"]),
                    "entry_second": item["entry"], "baseline_exit_et": baseline["exit_et"],
                    "conservative_exit_et": conservative["exit_et"], "latest_scenario_exit_second": ends(item, True),
                    "baseline_pnl_dollars": baseline["net_pnl_dollars"], "conservative_pnl_dollars": conservative["net_pnl_dollars"],
                    "baseline_mae_dollars": baseline["mae_dollars"], "conservative_mae_dollars": conservative["mae_dollars"],
                    "holding_minutes": baseline["hold_minutes"], "core_support_slots": item["zone_slots"],
                    "candidate_reference": item["ref"],
                })

    def observe(self, day, rows, analyzable):
        favorable = defaultdict(list)
        slots = defaultdict(lambda: defaultdict(lambda: [False, False]))
        for row in rows:
            stamp, side, spread = row["entry_second"], row["direction"], row["spread_id"]
            segment = self.segment(stamp)
            for case, outcomes in row["cases"].items():
                for policy, result in outcomes.items():
                    m = mode(policy)
                    self.cells[case, segment, side, spread, policy].observe(day, result)
                    slot = slots[case, m][stamp]
                    slot[0] |= assessed(result)
                    slot[1] |= result["paired_assessable"]
                    counters = self.case_outcomes[case, m]
                    counters.update({"scheduled": 1, "assessable": assessed(result),
                                     "missing_liquidation": result["missing_liquidation"]})
                    if result["baseline"] is not None:
                        counters[result["baseline"]["reason"]] += 1
                    if result["status"] == "favorable":
                        favorable[case, m, side].append(member(row, policy, result))
                        targets = [("baseline_favorable", result["baseline"])]
                        if result["robust"]:
                            targets += [("robust_baseline", result["baseline"]),
                                        ("robust_conservative", result["conservative"])]
                        for kind, outcome in targets:
                            for field in ("net_pnl_dollars", "mae_dollars", "mfe_dollars", "return_on_risk", "hold_minutes"):
                                self.qualified[case, m, kind][field].append(outcome[field])
                    if case == "E":
                        self.bins[m, side, stamp // 900 * 900].observe(day, result, distribution=False)
                        if m == "fixed" and assessed(result):
                            self.observe_risk(day, row, policy, result)

        daily = {"date": day, "opened_analyzable": analyzable, "cases": {}}
        records = []
        for case in self.settings["scenarios"]:
            daily["cases"][case] = {}
            for m in MODES:
                baseline, robust, base_zones, stress_zones = [], [], [], []
                for side in SIDES:
                    good = favorable[case, m, side]
                    strong = [dict(item) for item in good if item["robust"]]
                    baseline.extend(good)
                    robust.extend(strong)
                    base_zones.extend(zones(good, day, case, m, "baseline"))
                    stress_zones.extend(zones(strong, day, case, m, "robust"))
                    records.extend(self.segment_zones(good, day, case, m, "baseline"))
                    records.extend(self.segment_zones(strong, day, case, m, "robust"))
                records.extend(base_zones)
                records.extend(stress_zones)
                for kind, groups in (("baseline", base_zones), ("robust", stress_zones)):
                    count = self.overall_zones[case, m]
                    count[kind] += len(groups)
                    count[kind + "_stable"] += sum(r["stable"] for r in groups)
                    count[kind + "_primary"] += sum(r["first_second"] < PRIMARY for r in groups)
                    count[kind + "_extended"] += sum(r["first_second"] < EXTENDED for r in groups)
                daily["cases"][case][m] = {
                    "primary_morning": morning_coverage(baseline, robust, slots[case, m], PRIMARY),
                    "extended_morning": morning_coverage(baseline, robust, slots[case, m], EXTENDED),
                    "first_baseline": first_times(baseline, base_zones), "first_robust": first_times(robust, stress_zones),
                    "any_assessable": any(state[0] for state in slots[case, m].values()),
                    "any_paired": any(state[1] for state in slots[case, m].values()),
                    "any_favorable": bool(baseline), "any_robust": bool(robust),
                    "baseline_zones": len(base_zones), "robust_zones": len(stress_zones),
                }
                if case == self.settings["representative_scenario"] and m == "fixed":
                    self.record_representatives(day, robust)
        self.daily.append(daily)
        return records

    def source_days(self):
        return [record for record in self.daily if record["opened_analyzable"]]

    def cases_summary(self, days):
        cases = {case: {} for case in self.settings["scenarios"]}
        for case in cases:
            for name in MODES:
                records = [day["cases"][case][name] for day in days]
                value = {"denominator": len(days), "zones": dict(self.overall_zones[case, name]),
                         **{field: sum(row[field] for row in records) for field in
                            ("any_assessable", "any_paired", "any_favorable", "any_robust")}}
                for period in ("primary_morning", "extended_morning"):
                    parts = [row[period] for row in records]
                    value[period] = {key: sum(row[key] for row in parts) for key in parts[0]} if parts else {}
                value["outcome_counts"] = dict(self.case_outcomes[case, name])
                value["qualified_distributions"] = {
                    kind: {key: stats(series) for key, series in self.qualified[case, name, kind].items()}
                    for kind in ("baseline_favorable", "robust_baseline", "robust_conservative")
                }
                value["first"] = {
                    quality: {key: stats(row[quality][key] for row in records if row[quality][key] is not None)
                              for key in DIMENSIONS} for quality in ("first_baseline", "first_robust")
                }
                cases[case][name] = value
        return cases

    def summarize(self):
        days = self.source_days()
        n = len(days)
        cumulative, first_bins = [], []
        for m in MODES:
            for quality in ("first_baseline", "first_robust"):
                for dimension in DIMENSIONS:
                    values = [day["cases"]["E"][m][quality][dimension] for day in days]
                    prefix = {"mode": m, "quality": quality, "dimension": dimension, "denominator": n}
                    for cutoff in self.settings["cutoffs"]:
                        total = sum(at is not None and at < clock(cutoff) for at in values)
                        cumulative.append({**prefix, "before_et": cutoff, "sessions": total, "coverage": fraction(total, n)})
                    for minutes in (15, 30):
                        grouped = Counter(label(at // (minutes * 60) * (minutes * 60)) if at is not None else "none"
                                          for at in values)
                        for stamp, count in sorted(grouped.items()):
                            first_bins.append({**prefix, "bin_minutes": minutes, "bin_start_et": stamp,
                                               "sessions": count, "coverage": fraction(count, n)})
        return {
            "opened_analyzable_days": n, "opened_profiles": len(self.daily), "source_run": self.source_run,
            "cases": self.cases_summary(days), "cumulative": cumulative, "first_bins": first_bins,
            "segment_stats": [
                {"case": case, "segment": segment, "direction": side, "spread": spread, "policy": policy,
                 **cell.export(), **{f"{kind}_{unit}": self.segment_counts[case, segment, side, spread, policy][f"{kind}_{unit}"]
                                     for kind in ("baseline", "robust") for unit in ("windows", "zones")}}
                for (case, segment, side, spread, policy), cell in sorted(self.cells.items())],
            "time_bins": [
                {"mode": m, "direction": side, "bin_et": label(stamp), "bin_second": stamp, **cell.export()}
                for (m, side, stamp), cell in sorted(self.bins.items())],
            "pooled_risk": {f"{period}/{category}": group.export() for (period, category), group in self.risk.items()},
            "matched_risk": [{"period": key[0], "direction": key[1], "spread": key[2], "policy": key[3],
                              "holding_bucket_minutes": key[4], **group.export()}
                             for key, group in sorted(self.matched.items())],
            "selections": {method: summarize_selections([day["date"] for day in days], self.selections[method])
                           for method in ("earliest", "quality")},
        }
