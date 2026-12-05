"""Reconcile exact opportunity labels to MR005 alerts, blocks and modeled exits."""

from collections import Counter, defaultdict
from itertools import product

from pattern_discovery.stats import ROBUST, share
from phase1.data import BAR
from .structure import signed, underlying

ORDER = ("entered", "rearm", "position_open", "daily_cap", "entry_unassessable", "persistence_failed",
         "persistence_unknown", "execution_delayed", "unknown_history", "pattern_absent")
BLOCKS = {"entered": "entered", "active_position": "position_open", "daily_cap": "daily_cap",
          "entry_mark_unavailable": "entry_unassessable"}
FIELDS = ("variant", "spread", "policy", "clock", "pricing", "cap")
POP = {"stable_robust": "missed_stable", "isolated_robust": "missed_isolated",
       "baseline_only_failure": "baseline_only", "baseline_only_uncertain": "baseline_only",
       "unfavorable": "assessable_unfavorable", "unassessable": "unassessable"}


def book_key(row):
    return tuple(row[k] for k in FIELDS)


def disposition(t, details, marks, origins, executed, delay, attempt):
    hit = executed.get(t)
    if hit is not None:
        if attempt != "entered":
            raise ValueError("trade and attempt disagree")
        return "entered"
    mark = marks.get(t)
    if mark is not None and mark["status"] == "ready":
        if attempt not in BLOCKS and (attempt is not None or mark["episode"]):
            raise ValueError(f"ready rearmed signal missing its attempt: {attempt}")
        return BLOCKS.get(attempt, "rearm")
    if mark is not None and mark["status"] in ("pattern_failed", "persistence_unknown"):
        return "persistence_failed" if mark["status"] == "pattern_failed" else "persistence_unknown"
    if delay and t in origins:
        return "execution_delayed"
    lookback = details.get(t - delay * BAR)
    return "unknown_history" if lookback == "missing_history" else "pattern_absent"


def capture(date, rows, alerts, attempts, trades, histories, zones, cfg):
    registered = {n for n, *_ in cfg["variants"]}
    raw, origins, booked, actual, other, other_robust = (defaultdict(dict) for _ in range(6))
    for r in alerts:
        if r["variant"] in registered:
            raw[r["variant"]][r["execution"]] = r
            origins[r["variant"]][r["origin"]] = r
    for a in attempts:
        if a["variant"] in registered:
            booked[book_key(a)][a["due"]] = a["decision"]
    for t in trades:
        if t["variant"] in registered:
            k = book_key(t)
            actual[k][t["entry"]] = t
            other[(k[0], *k[3:])].setdefault(t["entry"], set()).add((k[1], k[2]))
            if t["retrospective_class"] in ROBUST:
                other_robust[(k[0], *k[3:])].setdefault(t["entry"], set()).add((k[1], k[2]))
    zone_mapping = defaultdict(dict)
    for zone in zones:
        if zone["stable"] and zone["scope"] == "primary" and zone["clock"] in cfg["clocks"]:
            for cid in zone["candidate_ids"]:
                zone_mapping[zone["clock"]][cid] = (zone["side"], zone["start"], zone["end"])
    counts, ts, audit = [], defaultdict(list), []
    histories = {t: f["pattern"] for t, f in histories.items()}
    lookup = defaultdict(list)
    for r in rows:
        lookup[r["side"], r["spread"], r["policy"]].append(r)
    for var, side, _, delay, _ in cfg["variants"]:
        for spread, policy, clock, price, cap in product(cfg["spreads"], cfg["policies"], cfg["clocks"], cfg["pricing"], cfg["caps"]):
            key = var, spread, policy, clock, price, cap
            base = {"day": date, "variant": var, "side": side, "spread": spread,
                    "policy": policy, "clock": clock, "pricing": price, "cap": cap}
            focal = [r for r in lookup[side, spread, policy] if r["clocks"][clock]["class"] in ROBUST]
            for r in focal:
                t = r["entry_second"]
                mark = raw[var].get(t)
                item = {**base, "candidate_id": r["candidate_id"], "entry": t,
                        "class": r["clocks"][clock]["class"], "ready_raw": bool(mark and mark["status"] == "ready"),
                        "reason": disposition(t, histories, raw[var], origins[var], actual[key], delay, booked[key].get(t)),
                        "entry_other_configuration": bool(other[(var, clock, price, cap)].get(t, set()) - {(spread, policy)}),
                        "robust_entry_other_configuration": bool(other_robust[(var, clock, price, cap)].get(t, set()) - {(spread, policy)}),
                        "pattern_at_same_timestamp": t in origins[var], "zone": zone_mapping[clock].get(r["candidate_id"])}
                audit.append(item)
                ts[var, side, clock, price, cap, t].append(item)
    for (var, side, time, price, cap, t), members in ts.items():
        options = {m["reason"] for m in members}
        reason = next(v for v in ORDER if v in options)
        counts.append({"day": date, "variant": var, "side": side, "clock": time, "pricing": price,
                       "cap": cap, "entry": t, "reason": reason, "ready_raw": any(m["ready_raw"] for m in members),
                       "stable": any(m["class"] == "stable_robust" for m in members), "robust_cells": len(members)})
    return audit, counts


def summarize_capture(rows, slots):
    results = []
    for unit, items in (("exact_cell", rows), ("directional_timestamp_union", slots)):
        groups = defaultdict(list)
        for r in items:
            metadata = (r["variant"], r["side"], r["clock"], r["pricing"], r["cap"])
            configs = [(None, None)]
            if unit == "exact_cell":
                configs.append((r["spread"], r["policy"]))
            for meta in configs:
                groups[metadata, meta, "primary"].append(r)
                if r["entry"] < 39600:
                    groups[metadata, meta, "core"].append(r)
        for ((exp, side, clock, pricing, cap), (spread, policy), scope), focal in groups.items():
            c = Counter(r["reason"] for r in focal)
            ready = sum(r["ready_raw"] for r in focal)
            operational = c["entered"]
            operational_ready = sum(r["reason"] == "entered" and r["ready_raw"] for r in focal)
            if operational != operational_ready or len(focal) != sum(c.values()):
                raise ValueError("opportunity capture reconciliation failed")
            stages = sum(c[k] for k in ("entered", "rearm", "position_open", "daily_cap", "entry_unassessable"))
            if stages != ready:
                raise ValueError("raw funnel does not reconcile")
            zones = {(r["day"], tuple(r["zone"])) for r in focal if r.get("zone")}
            hit_zones = {(r["day"], tuple(r["zone"])) for r in focal if r.get("zone") and r["reason"] == "entered"}
            results.append({"variant": exp, "side": side, "clock": clock, "pricing": pricing, "cap": cap,
                            "spread": spread, "policy": policy, "scope": scope, "unit": unit,
                            "robust_universe": len(focal), "raw_ready": ready, "operational": operational,
                            "raw_recall": share(ready, len(focal)), "operational_recall": share(operational, len(focal)),
                            "days": len({r["day"] for r in focal}), "hit_days": len({r["day"] for r in focal if r["reason"]=="entered"}),
                            "stable_zones": len(zones), "operational_zones": len(hit_zones), "reasons": dict(c),
                            "overlap_other_configuration": sum(r.get("entry_other_configuration", False) for r in focal),
                            "overlap_other_robust_configuration": sum(r.get("robust_entry_other_configuration", False)
                                                                      for r in focal)})
    return results


def population_rows(rows, ledger):
    actual = {t["candidate_id"]: t for t in ledger if t["variant"] == ("E01" if t["side"]=="CALL" else "E02")
              and t["clock"] == "0" and t["pricing"] == "baseline" and t["cap"] == 1}
    results = []
    for row in rows:
        case = row["clocks"]["0"]["class"]
        trade = actual.get(row["candidate_id"])
        if trade:
            if trade["resolved"]:
                net = trade["outcome"]["net_pnl_dollars"]
                tag = "successful_entry" if net > 0 else "failed_entry" if net < 0 else "tie_entry"
            else:
                tag = "unassessable_entry"
        else:
            tag = POP[case]
        results.append({"candidate_id": row["candidate_id"], "day": row["date"], "entry": row["entry_second"],
                        "side": row["side"], "spread": row["spread"], "policy": row["policy"],
                        "short": row["short"], "distance": row["distance"], "expiry_minutes": row["expiry_minutes"],
                        "population": tag, "original_class": case, "delayed_class": row["clocks"]["15"]["class"],
                        "clock_statuses": row["clocks"]})
    return results


def failure_details(trades, grid, contexts, config):
    rules = {p["id"]: p for p in config["policies"]}
    cases = {p["id"]: p for p in config["scenarios"]}
    trading = []
    for r in trades:
        if r["variant"].startswith("T-"):
            continue
        outcome = r["outcome"]
        f = contexts[r["entry"]]["offsets"]["0"]
        key = r["entry"] // BAR * BAR
        hold = int(outcome["hold_minutes"]) if outcome else 0
        path = underlying(grid, key, hold).get(str(hold)) if hold else None
        movement = signed(path, r["side"], r["short"]) if path else {}
        quantity = 1 if r["side"]=="PUT" else -1
        proximity = abs(r["spot"]-r["short"])
        gross = outcome["net_pnl_dollars"] + cases[r["pricing"]]["round_trip_cost"] if outcome else None
        over = max(0, -gross-r["credit_points"]*100*rules[r["policy"]]["stop_loss"]
                   ) if outcome and outcome["reason"]=="stop_loss" else None
        trading.append({**{k: r[k] for k in ("day", *FIELDS, "side", "entry", "short", "candidate_id", "retrospective_class")},
                        "status": "unresolved" if outcome is None else "profit" if outcome["net_pnl_dollars"] > 0
                        else "loss" if outcome["net_pnl_dollars"] < 0 else "tie", "event": outcome,
                        "credit": r["credit_points"], "short_distance": proximity, "stop_overshoot_dollars": over,
                        "close_path": movement, "bounds": [r["bound_low"], r["bound_high"]] if not outcome else None,
                        "descriptors": {"low_credit": r["credit_points"] < .30, "near_short": proximity < 15,
                            "held_60_or_more": hold >= 60 if outcome else None,
                            "adverse_10bp": movement["adverse_bp"] >= 10 if movement else None,
                            "favorable_under_5bp": movement["favorable_bp"] < 5 if movement else None,
                            "prior_favorable_15m": quantity*f["return_15m_bp"] >= 10 if f["return_15m_bp"] is not None else None,
                            "no_latest_confirmation": quantity*f["return_5m_bp"] <= 0 if f["return_5m_bp"] is not None else None}})
    return trading
