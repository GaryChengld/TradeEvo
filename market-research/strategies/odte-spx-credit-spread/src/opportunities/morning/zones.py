"""Consolidate overlapping cohorts and keep representative holding intervals disjoint."""

from collections import defaultdict

from phase1.data import BAR, label
from phase1.reporting import adjacent

from .metrics import stats


def mode(policy):
    return "oracle" if policy == "oracle" else "fixed"


def member(row, policy, result):
    return {"entry": row["entry_second"], "side": row["direction"], "spread": row["spread_id"],
            "policy": policy, "ref": row["candidate_ref"], "robust": result["robust"], "baseline": result["baseline"],
            "conservative": result["conservative"], "credit": result["baseline_entry_credit_points"]}


def cohort(item):
    return item["spread"], item["policy"]


def compatible_groups(entries):
    by_time = defaultdict(list)
    for entry in entries:
        by_time[entry["entry"]].append(entry)
    group, previous, prior_support = [], None, set()
    for stamp, rows in sorted(by_time.items()):
        support = {cohort(row) for row in rows}
        if group and (stamp - previous != BAR or not prior_support & support):
            yield group
            group = []
        group.extend(rows)
        previous, prior_support = stamp, support
    if group:
        yield group


def zones(entries, day, case, study_mode, category, segment="all"):
    for index, group in enumerate(compatible_groups(entries), 1):
        times = sorted({entry["entry"] for entry in group})
        robust_times = sorted({entry["entry"] for entry in group if entry["robust"]})
        core = [[label(run[0]), label(run[-1])] for run in adjacent(robust_times, BAR, int)]
        zone_id = f"{day}/{case}/{study_mode}/{group[0]['side']}/{category}/{segment}/{index}"
        support = sorted({cohort(entry) for entry in group})
        for entry in group:
            entry["zone"] = zone_id
            entry["zone_slots"] = len(times)
        yield {
            "zone_id": zone_id, "date": day, "case": case, "mode": study_mode, "side": group[0]["side"],
            "segment": segment, "category": category, "start_et": label(times[0]), "end_et": label(times[-1]),
            "first_second": times[0], "earliest_qualifying_entry_et": label(times[0]), "entry_slots": len(times),
            "stable": len(times) > 1, "robust_core_periods_et": core, "cohort_support": support,
            "spread_configurations": sorted({spread for spread, _ in support}),
            "exit_policies": sorted({policy for _, policy in support}),
            "baseline_pnl_dollars": stats(entry["baseline"]["net_pnl_dollars"] for entry in group),
            "baseline_mae_dollars": stats(entry["baseline"]["mae_dollars"] for entry in group),
            "conservative_pnl_dollars": stats(entry["conservative"]["net_pnl_dollars"] for entry in group
                if entry["conservative"] and entry["conservative"]["assessable"] and not entry["conservative"]["ambiguous"]),
            "constituents": [entry["ref"] + "/" + entry["policy"] for entry in group],
        }


def ends(item, robust=False):
    baseline = item["baseline"]["exit_second"]
    return max(baseline, item["conservative"]["exit_second"]) if robust else baseline


def has_two(entries, robust=False):
    def finishes(item):
        return ends(item, robust)
    first = min(entries, key=finishes, default=None)
    if first is None:
        return False
    other = [entry for entry in entries if entry["zone"] != first["zone"]]
    if any(entry["entry"] >= finishes(first) for entry in other):
        return True
    alternative = min(other, key=finishes, default=None)
    return bool(alternative and any(entry["zone"] == first["zone"] and entry["entry"] >= finishes(alternative)
                                   for entry in entries))


def representatives(entries, method, *, limit=2):
    def earliest(entry):
        return entry["entry"], ends(entry, True), -entry["zone_slots"], entry["ref"], entry["policy"]

    def quality(entry):
        baseline, conservative = entry["baseline"], entry["conservative"]
        return (max(baseline["mae_dollars"], conservative["mae_dollars"]) / entry["credit"],
                -min(baseline["return_on_risk"], conservative["return_on_risk"]),
                -entry["zone_slots"], ends(entry, True), *earliest(entry))

    chosen = []
    for item in sorted(entries, key=earliest if method == "earliest" else quality):
        if all(item["zone"] != other["zone"] and (ends(item, True) <= other["entry"]
               or item["entry"] >= ends(other, True)) for other in chosen):
            chosen.append(item)
        if len(chosen) == limit:
            break
    return sorted(chosen, key=lambda item: item["entry"])
