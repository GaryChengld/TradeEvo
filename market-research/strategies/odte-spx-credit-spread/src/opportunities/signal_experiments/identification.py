"""Compatible opportunity classification and frozen reference comparisons."""

from collections import Counter, defaultdict
from statistics import mean

from feature_analysis.inputs import segment
from pattern_discovery.stats import ROBUST

CATEGORIES = ("tp", "fp", "tn", "fn", "stable_hits", "stable_missed", "signals_assessable",
              "signal_ticks", "ticks", "signal_days", "robust_day", "hit_day", "stable_zones", "zones_hit",
              "baseline_assessed", "baseline_favorable", "raw_origins", "entry_cutoff", "pattern_failed",
              "persistence_unknown")


def get_label(row, clock):
    label = row["clocks"][clock]
    if any(label[p]["status"] == "unassessable" for p in ("baseline", "conservative")):
        return None
    return label["class"]


def confusion(counter, tag, triggered):
    if tag is None:
        return
    robust = tag in ROBUST
    key = ("tp" if triggered else "fn") if robust else ("fp" if triggered else "tn")
    counter[key] += 1
    if tag == "stable_robust":
        counter["stable_hits" if triggered else "stable_missed"] += 1


def signal_day(rows, signals, known, zones, date, variant, side, clock, scope, start, stop):
    usable = [r for r in rows if r["side"] == side and start <= r["entry_second"] < stop]
    orders = [o for o in signals if start <= o.due < stop]
    raw = {o.due for o in orders if o.status == "ready"}
    cells, slots = Counter(), Counter()
    reason_counts = Counter(s.status for s in orders)
    if scope == "primary":
        reason_counts.update(s.status for s in signals if s.status == "entry_cutoff")
    slot_labels = defaultdict(list)
    strata = defaultdict(lambda: [[], []])
    fired_ids = set()
    eligible_ids = {r["candidate_id"] for r in usable}
    for row in usable:
        t = row["entry_second"]
        tag = get_label(row, clock)
        current = row["clocks"][clock]["baseline"]["status"]
        is_signal = t in raw
        confusion(cells, tag, is_signal)
        slot_labels[t].append((tag, current))
        if is_signal:
            fired_ids.add(row["candidate_id"])
            cells["baseline_assessed"] += current != "unassessable"
            cells["baseline_favorable"] += current == "favorable"
        if tag is not None and t in known:
            strata[segment(t), row["spread"], row["policy"]][0 if is_signal else 1].append(tag in ROBUST)
    for t, values in slot_labels.items():
        tags = {tag for tag, _ in values if tag is not None}
        tag = ("stable_robust" if "stable_robust" in tags else
               "isolated_robust" if "isolated_robust" in tags else
               "other" if tags else None)
        is_signal = t in raw
        confusion(slots, tag, is_signal)
        if is_signal:
            slots["baseline_assessed"] += any(s != "unassessable" for _, s in values)
            slots["baseline_favorable"] += any(s == "favorable" for _, s in values)
    focal = [set(zone["candidate_ids"]) for zone in zones if zone["side"] == side and zone["clock"] == clock
             and eligible_ids.intersection(zone["candidate_ids"])]
    overlap = [(mean(a), mean(b), len(a)) for a, b in strata.values() if a and b]
    shared_counts = {"ticks": len(slot_labels), "signal_ticks": len(raw),
                     "signal_days": int(bool(raw)), "stable_zones": len(focal),
                     "zones_hit": sum(bool(ids & fired_ids) for ids in focal),
                     "raw_origins": sum(start <= o.origin < stop for o in signals),
                     **{code: reason_counts[code] for code in ("entry_cutoff", "pattern_failed", "persistence_unknown")}}
    data = []
    for unit, counts in (("cell", cells), ("directional_timestamp", slots)):
        counts.update(shared_counts)
        counts["robust_day"] = int(bool(counts["tp"] + counts["fn"]))
        counts["hit_day"] = int(bool(counts["tp"]))
        data.append({"day": date, "variant": variant, "side": side, "clock": clock, "scope": scope, "unit": unit,
                     **{name: counts[name] for name in CATEGORIES},
                     "conditioned_signal_rate": mean(a for a, _, _ in overlap) if overlap else None,
                     "conditioned_reference_rate": mean(b for _, b, _ in overlap) if overlap else None,
                     "overlap_strata": len(overlap), "overlap_candidate_signals": sum(n for _, _, n in overlap)})
    return data


def daily_variant(date, book, trades, eligible, zones, stop):
    matched = [r for r in trades if r["entry"] < stop]
    valid = [r for r in matched if r["resolved"]]
    pnl = sum(r["outcome"]["net_pnl_dollars"] for r in valid)
    unresolved = [r for r in matched if not r["resolved"]]
    reviewed = {r["candidate_id"]: r for r in eligible if r["entry_second"] < stop}
    ids = {r["candidate_id"] for r in matched}
    robust_ids = {cid for cid, r in reviewed.items()
                  if get_label(r, book["clock"]) in ROBUST}
    stable_ids = {cid for cid in robust_ids if get_label(reviewed[cid], book["clock"]) == "stable_robust"}
    support = {cid for cid, r in reviewed.items() if get_label(r, book["clock"]) is not None}
    stable_zones = [set(z["candidate_ids"]) for z in zones if z["side"] == book["side"]
                    and z["clock"] == book["clock"] and stable_ids.intersection(z["candidate_ids"])]
    return {"day": date, **book, "trades": len(matched), "assessed_trades": len(valid), "unresolved": len(unresolved),
            "assessed_pnl": pnl, "day_pnl": pnl if not unresolved else None,
            "pnl_floor": pnl + sum(r["bound_low"] for r in unresolved),
            "pnl_ceiling": pnl + sum(r["bound_high"] for r in unresolved),
            "label_assessable_trades": len(ids & support), "robust_hits": len(ids & robust_ids),
            "stable_hits": len(ids & stable_ids), "eligible_robust": len(robust_ids),
            "eligible_stable": len(stable_ids), "stable_zones": len(stable_zones),
            "zones_hit": sum(bool(ids.intersection(z)) for z in stable_zones)}


def pairs_on_origin(date, variant, side, raw, episode, pattern_label, index, config):
    episode_origins = {o.origin for o in episode}
    rows = []
    for order in raw:
        for spread in config["spreads"]:
            for policy in config["policies"]:
                initial = index.get((order.origin, side, spread, policy))
                later = index.get((order.due, side, spread, policy)) if order.status == "ready" else None
                for clock in config["clocks"]:
                    a = get_label(initial, clock) if initial else None
                    b = get_label(later, clock) if later else None
                    item = {"day": date, "variant": variant, "origin": order.origin, "execution": order.due,
                            "episode_origin": order.origin in episode_origins, "status": order.status,
                            "spread": spread, "policy": policy, "clock": clock, "origin_label": a, "execution_label": b,
                            "origin_pattern": pattern_label,
                            "origin_short_strike": initial["short"] if initial else None,
                            "execution_short_strike": later["short"] if later else None}
                    for p in config["pricing"]:
                        vals = [x["clocks"][clock][p] if x else None for x in (initial, later)]
                        valid = all(v and v["status"] != "unassessable" for v in vals)
                        field = p + "_pnl_change"
                        item[field] = (vals[1]["event"]["net_pnl_dollars"] - vals[0]["event"]["net_pnl_dollars"]
                                       if valid else None)
                        item[p + "_credit_change"] = (vals[1]["credit_points"] - vals[0]["credit_points"]
                            if all(v and v["credit_points"] is not None for v in vals) else None)
                        item[p + "_mae_change"] = (vals[1]["event"]["mae_dollars"] - vals[0]["event"]["mae_dollars"]
                                                   if valid else None)
                    rows.append(item)
    return rows
