"""Outcome-conditioned labels, window identities and daily capacity certificates."""

from collections import Counter
from statistics import median

from feature_analysis.association import quantiles
from phase1.data import BAR
from run_mr014_options import join_policy

SIDES = ("PUT", "CALL")
SPREADS = ("d10w10", "d10w5", "d20w10")
BOTH = ("baseline", "conservative")


def archive_day(day, marks, record):
    points = [{"entry": r["entry"], "market": {"spx": r["spot"]}} for r in marks]
    checked = join_policy(day, points, record["candidates"])
    by_entry = {r["entry"]: r["nominal"] for r in marks}
    zone_records = [z for z in record["zones"] if (z["scope"], z["clock"], z["policy_key"]) == ("primary", "0", "D")]
    members = {}
    for zone in zone_records:
        if zone["day"] != day:
            raise ValueError("archived zone date mismatch")
        for candidate in zone["candidate_ids"]:
            if candidate in members:
                raise ValueError("duplicate original robust zone membership")
            members[candidate] = zone
    seen = set()
    for source in record["candidates"]:
        if source["policy_key"] != "D":
            continue
        key = source["entry_second"], source["side"], source["spread"]
        row = checked[key]
        row["nominal"] = by_entry[key[0]]
        row["pricing_clock"] = "0"
        result = row["outcomes"]
        zone = members.get(row["candidate_id"])
        if bool(zone) != bool(result["robust"]) or zone is not None and (
                result["class"] != ("stable_robust" if zone["stable"] else "isolated_robust") or zone["side"] != row["side"]):
            raise ValueError("Policy D robust label differs from inherited zone")
        if zone:
            seen.add(row["candidate_id"])
        row["original_zone"] = zone["zone_id"] if zone else None
        for scenario in BOTH:
            item = result[scenario]
            archived = source["clocks"]["0"][scenario]["event"]
            item.update({k: archived[k] if item["valid_exit"] else None for k in ("mfe_dollars", "return_on_risk")})
    if seen != members.keys():
        raise ValueError("incomplete inherited zone reconciliation")
    return list(checked.values()), zone_records


def status(row):
    return row["outcomes"]["baseline"]["status"]


def qualify(row, tag):
    outcomes = row["outcomes"]
    base = outcomes["baseline"]
    if tag in ("favorable", "unfavorable"):
        return base["status"] == tag
    if tag in ("robust", "stable_robust", "isolated_robust"):
        return bool(outcomes[tag])
    if tag == "baseline_only":
        return base["status"] == "favorable" and not outcomes["robust"]
    if tag == "profitable":
        return base["profitable"] == 1
    if tag == "losing":
        return base["losing"] == 1
    if tag == "stop":
        return base["stop"] == 1
    return not base["assessable"] if tag == "unassessable" else base["assessable"]


def summary_metrics(group):
    by_scenario = {}
    paired = [r for r in group if r["outcomes"]["paired"]]
    for name in BOTH:
        arr = [r["outcomes"][name] for r in group]
        pair_arr = [r["outcomes"][name] for r in paired]
        def numeric(key):
            return [x[key] for x in arr if x[key] is not None]
        dist = {key: quantiles(numeric(key)) for key in ("pnl", "mae", "mfe_dollars", "entry_credit_points",
                                                         "holding_minutes", "return_on_risk")}
        pnl = numeric("pnl")
        if pnl:
            dist["pnl"].update(minimum=min(pnl), maximum=max(pnl))
        by_scenario[name] = {"valid_exits": sum(x["valid_exit"] for x in arr),
                             "assessed": sum(x["assessable"] for x in arr),
                             "favorable": sum(x["favorable"] or 0 for x in arr),
                             "profitable": sum(x["profitable"] or 0 for x in arr),
                             "exit_reasons": dict(Counter(x["reason"] for x in arr if x["valid_exit"])),
                             "paired_favorable": sum(x["favorable"] or 0 for x in pair_arr),
                             "paired_pnl": quantiles([x["pnl"] for x in pair_arr if x["pnl"] is not None]),
                             **dist}
    return {"paired_classified": len(paired), "robust": sum(qualify(r, "robust") for r in paired), **by_scenario}


def window_records(cells):
    first = cells[0]
    prefix = f"MR015/{first['day']}/{first['side']}/{first['spread']}"
    groups = []
    for row in sorted(cells, key=lambda r: r["nominal"]):
        if not groups or row["nominal"] != groups[-1][-1]["nominal"] + BAR or status(row) != status(groups[-1][-1]):
            groups.append([])
        groups[-1].append(row)
    for number, members in enumerate(groups, 1):
        window = f"{prefix}/{number:02}"
        for row in members:
            row["window_id"] = window
        flags = [row["outcomes"]["class"] for row in members]
        label = status(members[0])
        yield {"window_id": window, "day": first["day"], "side": first["side"], "spread": first["spread"],
               "status": label, "marks": len(members), "multi_mark": len(members) >= 2,
               "start": members[0]["entry"], "end": members[-1]["entry"], "span_seconds": members[-1]["entry"]-members[0]["entry"],
               "nominal_span_seconds": members[-1]["nominal"]-members[0]["nominal"],
               "representative": members[(len(members)-1)//2]["candidate_id"],
               "members": [r["candidate_id"] for r in members],
               "original_zone_ids": sorted({r["original_zone"] for r in members if r["original_zone"]}),
               "favorable_subtype": ("contains_stable" if "stable_robust" in flags else "contains_isolated"
                                     if "isolated_robust" in flags else "baseline_only") if label == "favorable" else None,
               "short_strikes": sorted({r["short"] for r in members if r["short"] is not None}),
               "long_strikes": sorted({r["long"] for r in members if r["long"] is not None}),
               "pricing": summary_metrics(members)}


def representatives(cells, windows):
    cohorts = {k: [r for r in cells if qualify(r, k)] for k in ("favorable", "unfavorable", "stable_robust", "losing")}
    def early(name):
        return min(cohorts[name], key=lambda a: a["entry"], default=None)
    def pnl(r):
        return r["outcomes"]["baseline"]["pnl"]
    def mae(r):
        return r["outcomes"]["baseline"]["mae"]
    valid_unfavorable = [r for r in cohorts["unfavorable"] if pnl(r) is not None]
    mid_pnl = median(pnl(r) for r in valid_unfavorable) if valid_unfavorable else None
    favorable_windows = [r for r in windows if r["status"] == "favorable"]
    longest = min(favorable_windows, key=lambda w: (-w["marks"], w["start"]), default=None)
    picks = {"R01": early("favorable"),
             "R02": min((r for r in cohorts["favorable"] if pnl(r) is not None),
                        key=lambda r: (-pnl(r), mae(r) if mae(r) is not None else float("inf"), r["entry"]), default=None),
             "R03": next((r for r in cells if longest and longest["representative"] == r["candidate_id"]), None),
             "R04": early("stable_robust"),
             "R05": min(cohorts["losing"], key=lambda r: (pnl(r), -(mae(r) or 0), r["entry"]), default=None),
             "R06": min(valid_unfavorable, key=lambda r: (abs(pnl(r)-mid_pnl), r["entry"]), default=None)}
    return {k: r["candidate_id"] if r else None for k, r in picks.items()}


def interval(row, population):
    cases = ("baseline",) if population == "favorable" else BOTH
    frames = [row["outcomes"][c] for c in cases]
    if any(not a["valid_exit"] or a["exit_second"] is None for a in frames):
        return None
    return row["entry"], max(a["exit_second"] for a in frames), (
        row["window_id"] if population == "favorable" else row["original_zone"]), row["candidate_id"]


def capacity(rows, population):
    qualifiers = [r for r in rows if qualify(r, population)]
    accepted = [i for r in qualifiers if (i := interval(r, population)) is not None]
    accepted.sort(key=lambda a: (a[1], a[0], a[3]))
    accepted_pairs = []
    blocked = set()
    checked = set()
    for i, a in enumerate(accepted):
        for b in accepted[i+1:]:
            if a[2] == b[2]:
                continue
            pair = tuple(sorted((a[2], b[2])))
            checked.add(pair)
            if a[1] <= b[0]:
                accepted_pairs.append((a, b))
            else:
                blocked.add(pair)
    possible_windows = {tuple(sorted((a[2], b[2]))) for a, b in accepted_pairs}
    witness = min(accepted_pairs, key=lambda p: (p[0][1], p[1][0], p[0][3], p[1][3]), default=None)
    return {"population": population, "qualifying_marks": len(qualifiers), "valid_intervals": len(accepted),
            "unresolved_qualifying": len(qualifiers)-len(accepted), "one": bool(accepted), "two": witness is not None,
            "witness": [a[3] for a in witness] if witness else None,
            "distinct_opportunity_pairs": len(checked), "at_least_one_overlapping_interval_pair": len(blocked),
            "holding_overlap_blocks_all_pairs": len(checked - possible_windows)}


def profile(day, cells, feature_rows):
    results, all_windows, all_reps = {}, [], []
    for spread in SPREADS:
        selected = [r for r in cells if r["spread"] == spread]
        item = {}
        for s in SIDES:
            sample = [r for r in selected if r["side"] == s]
            windows = list(window_records(sample))
            ranks = representatives(sample, windows)
            all_windows.extend(windows)
            all_reps.extend({"day": day, "side": s, "spread": spread, "ranking": k, "candidate_id": v}
                            for k, v in ranks.items())
            counts = {k: sum(qualify(r, k) for r in sample) for k in
                      ("assessed", "profitable", "favorable", "robust", "stable_robust", "isolated_robust",
                       "baseline_only", "unfavorable", "losing", "stop", "unassessable")}
            counts["valid_exits"] = sum(r["outcomes"]["baseline"]["valid_exit"] for r in sample)
            availability = ("observed_favorable" if counts["favorable"] else
                            "observed_unfavorable" if counts["unassessable"] == 0 else
                            "missing_market" if all(r["spot"] is None for r in feature_rows) else "insufficient_assessment")
            item[s] = {"counts": counts, "scheduled": len(sample), "availability": availability,
                       "first": {k: min((r["entry"] for r in sample if qualify(r, k)), default=None)
                                 for k in ("favorable", "robust", "stable_robust")},
                       "windows": [w["window_id"] for w in windows], "representatives": ranks,
                       "window_counts": dict(Counter(w["status"] for w in windows)),
                       "capacity": {k: capacity(sample, k) for k in ("favorable", "robust", "stable_robust")}}
        item["capacity"] = {k: capacity(selected, k) for k in ("favorable", "robust", "stable_robust")}
        results[spread] = item
    context = {"opening_status": "complete" if any(r["opening"] for r in feature_rows) else "incomplete",
               "market_marks": sum(r["spot"] is not None for r in feature_rows),
               "indicator_level_marks": {k: sum(r["indicators"][k]["level"] is not None for r in feature_rows)
                                         for k in ("add", "tick", "vix")}}
    return {"schema_version": "1.0.0", "session_date": day, "scheduled_marks": len(feature_rows),
            "candidate_cells": len(cells), "coverage": context, "spreads": results}, all_windows, all_reps


def adjacent(windows, candidates, by_id):
    lookup = {(r["day"], r["side"], r["spread"], r["nominal"]): r for r in candidates}
    for w in windows:
        if w["status"] != "favorable" or not w["multi_mark"]:
            continue
        root = by_id[w["representative"]]
        base = root["outcomes"]["baseline"]["pnl"]
        for offset in (-10, -5, 5, 10):
            peer = lookup.get((root["day"], root["side"], root["spread"], root["nominal"]+offset*60))
            state = ("missing_mark" if not peer else "unassessable" if not qualify(peer, "assessed") else
                     "inside" if peer["window_id"] == w["window_id"] else "outside")
            price = peer["outcomes"]["baseline"]["pnl"] if peer else None
            yield {"day": w["day"], "side": w["side"], "spread": w["spread"], "window_id": w["window_id"],
                   "representative": root["candidate_id"], "offset_minutes": offset, "peer": peer["candidate_id"] if peer else None,
                   "state": state, "favorable": qualify(peer, "favorable") if state in ("inside","outside") else None,
                   "pnl_difference": price-base if price is not None and base is not None else None}
