"""MR038 paired payoff, downside and positive-payoff accounting."""
from collections import Counter, defaultdict
from math import fsum, isclose

from location_metrics import estimate, summed
from sequential_selection_economics import economic_summary
from unconstrained_analysis import difference_bounds

CATEGORIES = ("A_LOSS_AVOIDED", "B_LOSS_REDUCED", "C_PROFIT_PRESERVED", "D_PROFIT_SACRIFICED",
              "E_PROFIT_TO_LOSS", "F_LOSS_INCREASED", "G_EQUAL", "H_UNRESOLVED", "I_UNCHANGED")


def classify(new, old, changed):
    if not changed:
        return CATEGORIES[8]
    if new is None or old is None:
        return CATEGORIES[7]
    if new == old:
        return CATEGORIES[6]
    if old < 0:
        return CATEGORIES[0] if new >= 0 else CATEGORIES[1] if new > old else CATEGORIES[5]
    return CATEGORIES[4] if new < 0 else CATEGORIES[2] if new > old else CATEGORIES[3]


def positive(value):
    return max(0., value)


def downside(value):
    return positive(-value)


def transformed_bounds(row, transform, decreasing=False):
    a, b = row["low"], row["high"]
    lower, upper = (b, a) if decreasing else (a, b)
    return tuple(transform(x) if x is not None else None for x in (lower, upper))


def paired_day(new, old, changed):
    category = classify(new["pnl"], old["pnl"], changed)
    same = not changed
    if same and (new["pnl"], new["low"], new["high"]) != (old["pnl"], old["low"], old["high"]):
        raise ValueError("unchanged lifecycle has different accounting")
    a, b = new["pnl"], old["pnl"]
    net = (0. if same else a - b) if same or (a is not None and b is not None) else None
    downside_delta = (0. if same else downside(b) - downside(a)) if net is not None else None
    upside_delta = (0. if same else positive(a) - positive(b)) if net is not None else None
    if net is not None and not isclose(net, upside_delta + downside_delta, rel_tol=0, abs_tol=1e-10):
        raise ValueError("upside and downside do not reconcile")
    return {"category":category, "delta":net, "downside":downside_delta, "upside":upside_delta,
            "bounds":difference_bounds(new["low"], new["high"], old["low"], old["high"], same),
            "downside_bounds":difference_bounds(*transformed_bounds(old,downside,True),
                                                 *transformed_bounds(new,downside,True),same),
            "upside_bounds":difference_bounds(*transformed_bounds(new,positive),
                                               *transformed_bounds(old,positive),same),
            "D01_pnl":b, "D04_pnl":a, "changed":changed, "unchanged_unknown":same and a is None}


def totals(group):
    known = [r for r in group if r["delta"] is not None]
    return {"dates":len(group),"identified":len(known),
            "paired_net":fsum(r["delta"] for r in known), "downside":fsum(r["downside"] for r in known),
            "upside":fsum(r["upside"] for r in known)}


def comparison(group, blocks):
    known = [r for r in group if r["delta"] is not None]
    n = len(group)
    keys = {"delta":"bounds", "downside":"downside_bounds", "upside":"upside_bounds"}
    intervals = {name: [summed(r[key][i] for r in group) / n for i in (0, 1)]
                 for name, key in keys.items()}
    strata = defaultdict(list)
    months = sorted({d[:7] for d in blocks.dates})
    for r in group:
        for key in r["strata"]:
            strata[key].append(r)
        for month in months:
            if r["day"][:7] != month:
                strata["leave_month/" + month].append(r)
    return totals(group) | {"per_date_bounds":intervals, "identified_inference":{
            k:estimate(blocks,group,k,1 if k != "upside" else None) for k in keys},
            "unchanged_unknown_cancellations":sum(r["unchanged_unknown"] for r in group),
            "counts":dict(Counter(r["category"] for r in group if r["id"])),
            "decomposition":{c:totals([r for r in group if r["category"] == c and r["id"]])
                             for c in CATEGORIES},
            "identified_downside_avoided":fsum(max(0.,r["downside"]) for r in known),
            "identified_additional_losses":fsum(max(0.,-r["downside"]) for r in known),
            "identified_profit_preserved":fsum(max(0.,r["upside"]) for r in known),
            "identified_profit_sacrificed":fsum(max(0.,-r["upside"]) for r in known),
            "stability":{k:totals(g) for k,g in sorted(strata.items())}}


def book_metrics(group):
    summary = economic_summary(group)
    summary["entry_anchored_slr_captures"] = summary.pop("favorable")
    known = [r["pnl"] for r in group if r["pnl"] is not None]
    n = len(group)
    losses, profits = (fsum(map(f,known)) for f in (downside,positive))
    return summary | {"known_downside":losses, "known_mean_downside":losses/n, "known_upside":profits,
                      "downside_total_bounds":[fsum(transformed_bounds(r,downside,True)[i] for r in group)
                                               for i in (0,1)],
                      "upside_total_bounds":[fsum(transformed_bounds(r,positive)[i] for r in group)
                                             for i in (0,1)],
                      "protection_rate":summary["exit_counts"].get("PROFIT_PROTECTION",0)/summary["resolved"]}
