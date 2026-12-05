"""Timestamp-preserving diagnostic comparisons from existing consolidation setups."""

from collections import defaultdict
from itertools import product

from feature_analysis.features import bp
from feature_analysis.inputs import segment
from pattern_discovery.stats import holm
from .structure import signed
from pattern_discovery.stats import ROBUST, share
from feature_analysis.association import quantiles
from signal_experiments.identification import get_label

WAITS = (0, 5, 10, 15)
TAGS = ("continued", "near_boundary", "up", "down", "failed_extension", "toward_vwap")
FIELDS = ("credit_points", "distance", "net_pnl_dollars", "mae_dollars")


def setup_events(origin, t, contexts):
    anchor, now = (contexts[x]["offsets"]["0"] for x in (origin, t))
    points = [contexts.get(x, {}).get("offsets", {}).get("0") for x in range(origin + 300, t + 1, 300)]
    if not anchor["candle"] or not now["candle"] or any(not x or not x["candle"] for x in points):
        return dict.fromkeys(TAGS)
    initial = anchor["candle"]["spx"]
    ext = [bp(x["candle"]["spx"], initial) for x in points]
    distance = now["near_boundary_bp"]
    a, b = anchor["close_minus_vwap_bp"], now["close_minus_vwap_bp"]
    return {"continued": contexts[t]["pattern"]=="consolidation" if contexts[t]["pattern"]!="missing_history" else None,
            "near_boundary": distance <= 5 if distance is not None else None,
            "up": bool(ext and ext[-1]>=5), "down": bool(ext and ext[-1]<=-5),
            "failed_extension": bool(ext and max(map(abs, ext[:-1]), default=0)>=5 and abs(ext[-1])<5),
            "toward_vwap": abs(a)-abs(b)>=5 if a is not None and b is not None else None}


def snapshot(row, time, price):
    if not row:
        return {}
    val = row["clocks"][time][price]
    event = val["event"] if val["status"]!="unassessable" else None
    return {"credit_points": val["credit_points"], "distance": row["distance"],
            "net_pnl_dollars": event["net_pnl_dollars"] if event else None,
            "mae_dollars": event["mae_dollars"] if event else None}


def observations(date, raw, contexts, forward, cells, config):
    results = []
    for event in raw:
        if event["variant"] not in ("E01", "E02") or not event["episode"]:
            continue
        origin, side = event["origin"], event["side"]
        for wait in WAITS:
            at = origin + wait*60
            available = at in contexts
            tags = setup_events(origin, at, contexts) if available else dict.fromkeys(TAGS)
            for spread, policy, time in product(config["spreads"], config["policies"], config["clocks"]):
                initial = cells[origin, side, spread, policy]
                when = cells.get((at, side, spread, policy))
                before = get_label(initial, time)
                after = get_label(when, time) if when else None
                tested = {p: {"initial": snapshot(initial,time,p), "later": snapshot(when,time,p)}
                          for p in config["pricing"]}
                initial_path = forward[origin].get("30")
                later_path = forward.get(at,{}).get("30")
                results.append({"day": date, "side": side, "spread": spread,
                                "underlying_30m": {"origin":signed(initial_path,side) if initial_path else None,
                                                   "later":signed(later_path,side) if later_path else None},
                                "policy": policy, "clock": time, "origin": origin, "entry": at, "wait": wait,
                                "status": "observed" if available else "cutoff", "families": tags, "initial": before,
                                "later": after, "candidate_id": when["candidate_id"] if when else None,
                                "origin_id": initial["candidate_id"], "metrics": tested,
                                "minutes_remaining": (46510-at)/60 if when else None})
    return results


def summary(records, blocks):
    groups = defaultdict(list)
    for row in records:
        groups[row["side"], row["clock"], row["wait"]].append(row)
    output = []
    for (side, clock, wait), group in groups.items():
        for tag in ("any_observed", *TAGS):
            observed = [r for r in group if r["status"]=="observed" and
                        (tag=="any_observed" or r["families"][tag] is not None)]
            matched = [r for r in observed if tag=="any_observed" or r["families"][tag]]
            robust = [r for r in matched if r["later"] in ROBUST]
            initial = [r for r in group if r["initial"] in ROBUST]
            paired = [r for r in matched if r["initial"] is not None and r["later"] is not None]
            days = defaultdict(lambda: [[], []])
            for r in observed:
                if r["later"] is not None and tag!="any_observed":
                    credit = r["metrics"]["baseline"]["later"]["credit_points"]
                    if credit is not None:
                        control = (r["day"],segment(r["entry"]),r["spread"],r["policy"],sum(credit>x for x in (.30,.60,1.0)))
                        days[control][0 if r["families"][tag] else 1].append(r["later"] in ROBUST)
            by_day = defaultdict(list)
            for (day,*_), (a,b) in days.items():
                if a and b:
                    by_day[day].append(sum(a)/len(a)-sum(b)/len(b))
            difference = blocks.paired({day:sum(v)/len(v) for day,v in by_day.items()})
            deltas = {}
            for price in ("baseline","conservative"):
                for field in FIELDS:
                    keys = ((r["metrics"][price]["later"].get(field),r["metrics"][price]["initial"].get(field))
                            for r in matched)
                    deltas[price+"_"+field] = quantiles([x-y for x,y in keys if x is not None and y is not None])
            retained = sum(r["initial"] in ROBUST and r["later"] in ROBUST for r in matched)
            output.append({"side":side,"clock":clock,"wait":wait,"confirmation":tag,"setup_cells":len(group),
                           "assessable_event":len(observed),"confirmation_cells":len(matched),
                           "confirmation_days":len({r["day"] for r in matched}),"paired":len(paired),
                           "assessable_outcomes":sum(r["later"] is not None for r in matched),
                           "robust":len(robust),"robust_rate":share(len(robust),sum(r["later"] is not None for r in matched)),
                           "origin_robust":len(initial),"original_retained":retained,"retention":share(retained,len(initial)),
                           "missed_original_robust":len(initial)-retained,
                           "remaining_minutes":quantiles([r["minutes_remaining"] for r in matched]),
                           "later_30m_signed_bp":quantiles([r["underlying_30m"]["later"]["signed_return_bp"]
                                for r in matched if r["underlying_30m"]["later"]]),
                           "origin_30m_signed_bp":quantiles([r["underlying_30m"]["origin"]["signed_return_bp"]
                                for r in matched if r["underlying_30m"]["origin"]]),
                           "effect":difference,"change":deltas})
    family = [{"reference":r,**r["effect"]} for r in output if r["clock"]=="0" and r["wait"]>0
              and r["confirmation"]!="any_observed"]
    holm(family)
    for item in family:
        item["reference"]["holm_p"] = item.get("holm_p")
    return output
