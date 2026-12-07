"""Causal-eligibility loss and later SLR opportunity accounting."""
from collections import Counter, defaultdict

from dual_location_economics import exit_status
from multi_horizon_matches import slr

SIDES = ("PUT", "CALL")


def reason(mark, outcome, selected):
    if outcome is None or mark["qualifies"] is None:
        return "unknown_support"
    if not outcome:
        return "known_not_slr"
    if mark["qualifies"] is False:
        return "outside_location"
    if not mark["support"]:
        return "causal_history_failure"
    if not mark["position_id"]:
        return "construction_infeasible"
    if selected["id"] and mark["entry"] == selected["entry"] and mark["side"] == selected["side"]:
        return "admitted"
    if selected["id"] and mark["entry"] > selected["entry"]:
        return "cap_consumed"
    raise ValueError("earlier eligible SLR mark contradicts frozen D01")


def diagnose(dates, selected, decisions, risk, economics):
    by_day = defaultdict(list)
    for r in decisions:
        by_day[r["day"]].append(r)
    day_rows, mark_rows = [], []
    for day, a in zip(dates, selected, strict=True):
        t, side = a["entry"], a["side"]
        eligible = {s: [] for s in SIDES}
        later = {s: [] for s in SIDES}
        counts = Counter()
        for r in by_day[day]:
            k = (day, r["entry"], r["side"])
            market = risk[k]
            known = market["label"]["slr"]
            full = slr(market)
            why = reason(r, known, a)
            counts[why] += 1
            row = {"day": day, "entry": k[1], "side": k[2], "label": known, "assessed": market["label"]["complete"],
                   "qualifies": r["qualifies"], "causal_support": r["support"], "position_id": r["position_id"],
                   "reason": why}
            if full is True and r["eligible"] and r["qualifies"] is True:
                eligible[k[2]].append(k[1])
                if t is not None and k[1] > t:
                    later[k[2]].append(k[1])
                    row["exit_order"] = {s: exit_status(economics[day, s], k[1])
                                         for s in ("baseline", "conservative")}
            mark_rows.append(row)
        def first_detail(clocks):
            if not clocks:
                return None
            first = min(clocks)
            return {"entry": first, "minutes": (first - t) / 60,
                    "exit_order": {s: exit_status(economics[day, s], first) for s in ("baseline", "conservative")}}
        opposite = next((s for s in SIDES if s != side), None)
        same = later[side] if side else []
        other = later[opposite] if side else []
        classification = ("both" if same and other else "same_only" if same else "opposite_only" if other else "neither")
        day_rows.append({"day": day, "entry": t, "side": side, "id": a["id"], "capture": a["capture"],
                         "opportunity_date": any(eligible.values()), "eligible_by_side": eligible,
                         "later_class": classification if side else None,
                         "later_same": first_detail(same), "later_opposite": first_detail(other),
                         "later_either": first_detail(same + other),
                         "later_eligible_marks": {"same": same, "opposite": other},
                         "reasons": dict(counts)})
    observed_dates = sum(r["opportunity_date"] for r in day_rows)
    hits = sum(r["capture"] == 1 for r in day_rows)
    non_slr = [r for r in day_rows if r["id"] and r["capture"] == 0]
    missed = dict(Counter(r["later_class"] for r in non_slr))
    availability = {s: {k: dict(Counter(r[k]["exit_order"][s] for r in non_slr if r[k]))
                        for k in ("later_same", "later_opposite", "later_either")}
                    for s in ("baseline", "conservative")}
    no_entry = [r for r in day_rows if not r["id"]]
    return {"opportunity_dates": observed_dates, "captures": hits, "capture_efficiency": hits / observed_dates,
            "non_slr_admissions": len(non_slr), "non_slr_by_later_side": missed, "first_later_exit_order": availability,
            "no_trade_dates": [{k: r[k] for k in ("day", "opportunity_date", "reasons")} for r in no_entry],
            "non_slr_with_later": sum(bool(r["later_either"]) for r in non_slr)}, day_rows, mark_rows
