"""Rebuild interval opportunities from admitted fixed-policy cells only."""

from collections import defaultdict
from math import floor

from morning.metrics import assessed, stats
from morning.zones import cohort, compatible_groups, ends, has_two, member, representatives, zones
from phase1.data import BAR, label
from .source import DEADLINE, interval

FIELDS = ("net_pnl_dollars", "mae_dollars", "return_on_risk", "hold_minutes")
METHODS = ("earliest", "quality")
VARIANTS = ("original", "post_open", "extended")


def timed_stats(values):
    values = sorted(value for value in values if value is not None)
    dist = stats(values)
    if values:
        rank = .9 * (len(values) - 1)
        low = floor(rank)
        dist["p90"] = values[low] + (rank - low) * (values[min(low + 1, len(values) - 1)] - values[low])
    return dist


def cells_from(rows, start, stop):
    seen = set()
    cells = []
    for row in rows:
        if not interval(row["entry_second"], start, stop):
            continue
        for policy, event in row["events"].items():
            reference = (row["entry_second"], row["direction"], row["spread_id"], policy)
            if reference in seen:
                raise ValueError(f"duplicate candidate policy: {row['date']} {reference}")
            seen.add(reference)
            status = event["scenario_status"]
            if (event["status"] != status["baseline"]
                    or event["robust"] != (status["baseline"] == status["conservative"] == "favorable")
                    or event["paired_assessable"] != (status["baseline"] != "unassessable"
                                                       and status["conservative"] != "unassessable")):
                raise ValueError(f"policy status mismatch: {row['candidate_ref']}")
            for name in ("baseline", "conservative"):
                result = event[name]
                if result is not None and not row["entry_second"] < result["exit_second"] <= DEADLINE:
                    raise ValueError(f"exit outside approved interval: {row['candidate_ref']}/{policy}/{name}")
            cells.append((row, policy, event))
    return cells


def restrict(cells, start, stop):
    return [item for item in cells if interval(item[0]["entry_second"], start, stop)]


def by_side(entries):
    grouped = defaultdict(list)
    for entry in entries:
        grouped[entry["side"]].append(entry)
    return grouped.values()


def chosen_entry(item):
    return {"entry_second": item["entry"], "entry_et": label(item["entry"]), "candidate_ref": item["ref"],
            "side": item["side"], "spread": item["spread"], "policy": item["policy"],
            "zone_id": item["zone"], "zone_slots": item["zone_slots"],
            "baseline": item["baseline"], "conservative": item["conservative"]}


def assemble(entries, date, variant, category, detail):
    consolidated = []
    cohorts = []
    for group in by_side(entries):
        records = list(zones(group, date, variant, "fixed", category))
        consolidated.extend(records)
        if not detail:
            continue
        indexed = defaultdict(list)
        configured = defaultdict(list)
        for item in group:
            indexed[item["zone"]].append(item)
            configured[cohort(item)].append(dict(item))
        enrich(records, indexed)
        for (spread, policy), events in configured.items():
            windows = list(zones(events, date, variant, "fixed", category, f"{spread}/{policy}"))
            indexed = defaultdict(list)
            for item in events:
                indexed[item["zone"]].append(item)
            enrich(windows, indexed)
            cohorts.extend(windows)
    return consolidated, cohorts


def enrich(records, indexed):
    for record in records:
        group = indexed[record["zone_id"]]
        record["duration_minutes"] = (max(item["entry"] for item in group) - record["first_second"]) / 60
        if record["category"] == "robust":
            record["representative_earliest"] = chosen_entry(representatives(group, "earliest", limit=1)[0])
            record["representative_quality"] = chosen_entry(representatives(group, "quality", limit=1)[0])
        else:
            representative = min(group, key=lambda item: (item["entry"], ends(item), item["ref"], item["policy"]))
            record["representative_earliest"] = chosen_entry(representative)


def state_for(date, variant, cells, *, detail=False):
    good = [member(row, policy, result) for row, policy, result in cells if result["status"] == "favorable"]
    robust = [dict(item) for item in good if item["robust"]]
    baseline_zones, baseline_windows = assemble(good, date, variant, "baseline", detail)
    robust_zones, robust_windows = assemble(robust, date, variant, "robust", detail)
    slots = defaultdict(lambda: [False, False])
    paired_cohorts = defaultdict(set)
    earliest_finish = None
    paired_times = []
    for row, policy, event in cells:
        at = row["entry_second"]
        flag = slots[at]
        flag[0] |= assessed(event)
        flag[1] |= event["paired_assessable"]
        if event["paired_assessable"]:
            paired_cohorts[row["direction"], row["spread_id"], policy].add(at)
            finish = max(event["baseline"]["exit_second"], event["conservative"]["exit_second"])
            earliest_finish = finish if earliest_finish is None else min(finish, earliest_finish)
            paired_times.append(at)
    stable = [record for record in robust_zones if record["stable"]]
    full_baseline = bool(slots) and all(state[0] for state in slots.values())
    full_paired = bool(slots) and all(state[1] for state in slots.values())
    first = {
        f"{name}_{side.lower()}": min((item["entry"] for item in entries if item["side"] == side), default=None)
        for name, entries in (("baseline", good), ("robust", robust)) for side in ("PUT", "CALL")
    }
    first["robust_any"] = min((item["entry"] for item in robust), default=None)
    first["stable_robust"] = min((zone["first_second"] for zone in stable), default=None)
    result = {
        "eligible": bool(slots), "assessable": any(state[0] for state in slots.values()),
        "paired_assessable": any(state[1] for state in slots.values()),
        "stable_assessable": any(at + BAR in times for times in paired_cohorts.values() for at in times),
        "two_assessable": earliest_finish is not None and max(paired_times) >= earliest_finish,
        "baseline": bool(good), "robust": bool(robust), "stable_robust": bool(stable),
        "two_robust": has_two(robust, robust=True), "without_baseline_observed": not good,
        "without_robust_observed": not robust,
        "without_baseline_with_complete_coverage": not good and full_baseline,
        "without_robust_with_complete_coverage": not robust and full_paired,
        "insufficient_baseline_absence": not good and not full_baseline,
        "insufficient_robust_absence": not robust and not full_paired,
        "incomplete_baseline": not full_baseline, "incomplete_paired": not full_paired,
        "scheduled_slots": len(slots), "assessable_slots": sum(state[0] for state in slots.values()),
        "paired_slots": sum(state[1] for state in slots.values()),
        "baseline_zones": len(baseline_zones), "robust_zones": len(robust_zones),
        "stable_robust_zones": len(stable), "isolated_robust_zones": len(robust_zones) - len(stable),
        "first": first,
    }
    return result, robust, baseline_zones + robust_zones, baseline_windows + robust_windows


def selection(date, variant, entries, method, limit):
    selected = [chosen_entry(item) for item in representatives(entries, method, limit=limit)]
    return {"date": date, "variant": variant, "method": method, "limit": limit, "selected": selected}


def validate_selection(record, start, stop):
    entries = record["selected"]
    if (len(entries) > record["limit"] or len({item["zone_id"] for item in entries}) != len(entries)
            or any(not start <= item["entry_second"] < stop for item in entries)
            or any(item["entry_second"] < max(prior["baseline"]["exit_second"], prior["conservative"]["exit_second"])
                   for prior, item in zip(entries, entries[1:]))
            or any(not item[case]["assessable"] or item[case]["ambiguous"]
                   or item[case]["exit_second"] > DEADLINE for case in ("baseline", "conservative") for item in entries)):
        raise ValueError(f"invalid representative selection: {record['date']} {record['variant']}")
