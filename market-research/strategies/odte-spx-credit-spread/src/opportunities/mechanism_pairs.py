"""Exact-position and frozen-clock book comparisons for the MR018 diagnosis."""

from collections import Counter, defaultdict
from itertools import product
from math import fsum
from statistics import mean

from chronological_source import BOOKS, SCENARIOS, SPREADS
from displacement_market import dist
from mechanism_accounting import asymmetry, exact
from mechanism_paths import change
from pattern_discovery.stats import chronology


def counts(r):
    v=r["net"]
    return "unresolved" if v is None else "win" if v>0 else "loss" if v<0 else "zero"


def paired_geometry(alternate,reference,kind):
    ar=alternate["entry"] is not None
    rr=reference["entry"] is not None
    if not ar or not rr:
        raise ValueError("exact-entry pair requires two actual admissions")
    if (alternate["day"],alternate["entry"],alternate["spot"],alternate["policy"])!=(
            reference["day"],reference["entry"],reference["spot"],reference["policy"]):
        raise ValueError("same-entry paired population differs")
    if kind=="price" and (alternate["spread"]!=reference["spread"] or alternate["candidate_id"]!=reference["candidate_id"]):
        raise ValueError("pricing pairs must share the exact candidate ID")
    if kind=="spread" and alternate["pricing"]!=reference["pricing"]:
        raise ValueError("spread comparison crosses pricing scenarios")
    if kind=="spread" and alternate["spread"]=="d20w10":
        exact(reference["short"]-alternate["short"],10,"fixed-width strike-distance pair")
        exact(alternate["width_dollars"],reference["width_dollars"],"fixed-width strike-distance width")
    if kind=="spread" and alternate["spread"]=="d10w5":
        exact(alternate["short"],reference["short"],"fixed-short width pair")
    a,r=alternate,reference
    arisk,rrisk=a["market"],r["market"]
    out={"day":a["day"],"entry":a["entry"],"same_entry_spot":a["spot"],"kind":kind,
         "book":a["book"],"reference_spread":r["spread"],"alternate_spread":a["spread"],
         "reference_pricing":r["pricing"],"alternate_pricing":a["pricing"],
         "reference_id":r["candidate_id"],"alternate_id":a["candidate_id"],
         "reference_reason":r["exit_reason"] or "unresolved","alternate_reason":a["exit_reason"] or "unresolved",
         "reference_state":counts(r),"alternate_state":counts(a),"reference_net":r["net"],"alternate_net":a["net"],
         "known_contribution":(a["net"] or 0)-(r["net"] or 0),"paired_net":change(a["net"],r["net"]),
         "both_resolved":a["resolved"] and r["resolved"],
         "same_exit":a["exit_at"]==r["exit_at"] if a["resolved"] and r["resolved"] else None,
         "floor":a["floor"]-r["ceiling"],"ceiling":a["ceiling"]-r["floor"]}
    metrics=("credit_dollars","actual_short_distance","actual_long_distance","credit_over_width","credit_over_risk",
             "max_contractual_loss","width_dollars","credit_points_per_short_distance","target_reference","stop_reference",
             "stop_overshoot","stop_overshoot_credit","stop_overshoot_width","hold_minutes","exit_at",
             "adjusted_debit_dollars","fee","gross","net_over_credit","net_over_risk","mae")
    out["reference_values"]={k:r.get(k) for k in metrics}
    out["alternate_values"]={k:a.get(k) for k in metrics}
    out["deltas"]={k:change(a.get(k),r.get(k)) for k in metrics}
    out["treated_stop_difference"]=(int(a["exit_reason"]=="stop_loss")-int(r["exit_reason"]=="stop_loss")) if out["both_resolved"] else None
    if out["both_resolved"]:
        exact(out["deltas"]["credit_dollars"]-out["deltas"]["adjusted_debit_dollars"]-out["deltas"]["fee"],
              out["paired_net"],"paired credit/debit/fee arithmetic")
    for name,h in (("fixed_30","30"),("deadline","deadline"),("actual_holding",None)):
        x,y=(arisk["paths"].get(h),rrisk["paths"].get(h)) if h else (arisk["holding"],rrisk["holding"])
        out[name]={"reference":market_geometry(y),"alternate":market_geometry(x),
                   "adverse_bp_difference":change(x["adverse_bp"],y["adverse_bp"]) if x and y else None,
                   "short_touch_difference":change(int(x["short_touch_at"] is not None),
                                                   int(y["short_touch_at"] is not None)) if x and y else None,
                   "short_penetration_difference":change(int(x["short_cross_at"] is not None),
                                                         int(y["short_cross_at"] is not None)) if x and y else None,
                   "long_touch_difference":change(int(x["long_touch_at"] is not None),
                                                  int(y["long_touch_at"] is not None)) if x and y else None}
    return out


def market_geometry(p):
    if not p:
        return None
    return {**{k:p[k] for k in ("duration_minutes","short_clearance_points","long_clearance_points","adverse_bp",
                                "favorable_bp","short_penetration_depth","range_points")},
            "short_touched":p["short_touch_at"] is not None,"short_crossed":p["short_cross_at"] is not None,
            "long_touched":p["long_touch_at"] is not None,"long_crossed":p["long_cross_at"] is not None}


def paired_effect(values,blocks):
    dates=defaultdict(list)
    for d,x in values:
        if x is not None:
            dates[d].append(x)
    result=blocks.evaluate(dates)
    by_day={d:mean(v) for d,v in dates.items()}
    return result | {"valid_pairs":sum(map(len,dates.values())),"fraction_dates_positive":
                     sum(v>0 for v in by_day.values())/len(by_day) if by_day else None,
                     "fraction_dates_negative":sum(v<0 for v in by_day.values())/len(by_day) if by_day else None,
                     "distribution":dist([v for a in dates.values() for v in a])}


def transitions(rows,state):
    grouped=defaultdict(list)
    for r in rows:
        key=f"{r['reference_'+state]} -> {r['alternate_'+state]}"
        grouped[key].append(r)
    out={}
    for key,v in grouped.items():
        out[key]={"pairs":len(v),"resolved_pairs":sum(r["both_resolved"] for r in v),
                  "reference_known":fsum(r["reference_net"] for r in v if r["reference_net"] is not None),
                  "alternate_known":fsum(r["alternate_net"] for r in v if r["alternate_net"] is not None),
                  "known_difference":fsum(r["known_contribution"] for r in v),
                  "paired_delta":dist([r["paired_net"] for r in v]),
                  "credit_delta":dist([r["deltas"]["credit_dollars"] for r in v]),
                  "stop_reference_delta":dist([r["deltas"]["stop_reference"] for r in v]),
                  "stop_overshoot_delta":dist([r["deltas"]["stop_overshoot"] for r in v]),
                  "holding_delta":dist([r["deltas"]["hold_minutes"] for r in v]),
                  "fixed_adverse_bp":dist([r["fixed_30"]["reference"]["adverse_bp"] for r in v if r["fixed_30"]["reference"]]),
                  "fixed_short_penetration_delta":dist([r["fixed_30"]["short_penetration_difference"] for r in v]),
                  "holding_short_penetration_delta":dist([r["actual_holding"]["short_penetration_difference"] for r in v])}
    exact(fsum(r["known_contribution"] for r in rows),fsum(s["known_difference"] for s in out.values()),"transition known net")
    return out


def pair_summary(pairs,alternate,reference,blocks):
    n=len(alternate)
    known=fsum((a["known_daily_pnl"] or 0)-(b["known_daily_pnl"] or 0) for a,b in zip(alternate,reference,strict=True))
    support={r["day"]:r["paired_net"] for r in pairs if r["paired_net"] is not None}
    total=fsum(support.values())
    lo=fsum(a["floor"]-r["ceiling"] for a,r in zip(alternate,reference,strict=True))
    hi=fsum(a["ceiling"]-r["floor"] for a,r in zip(alternate,reference,strict=True))
    qty=len(support)
    d={p:{"known":fsum(r["known_contribution"] for r in pairs if chronology(r["day"])==p),
          "effect":paired_effect([(r["day"],r["paired_net"]) for r in pairs if chronology(r["day"])==p],blocks)}
       for p in dict.fromkeys(chronology(r["day"]) for r in pairs)}
    e={}
    for m in dict.fromkeys(r["day"][:7] for r in pairs):
        sub=[r for r in pairs if r["day"].startswith(m)]
        e[m]={"known":fsum(r["known_contribution"] for r in sub),"pairs":len(sub),
              "effect":dist([r["paired_net"] for r in sub])}
    life={}
    for state,value in (("same_exit",True),("changed_exit",False),("unresolved_pair",None)):
        sub=[r for r in pairs if r["same_exit"] is value]
        life[state]={"pairs":len(sub),"reference_known":fsum(r["reference_net"] or 0 for r in sub),
                     "alternate_known":fsum(r["alternate_net"] or 0 for r in sub),
                     "known_delta":fsum(r["known_contribution"] for r in sub),
                     "complete_delta":dist([r["paired_net"] for r in sub]),
                     **{k:dist([r["deltas"][k] for r in sub]) for k in
                        ("credit_dollars","adjusted_debit_dollars","fee","hold_minutes","stop_overshoot")}}
    return {"scheduled":n,"exact_admitted_pairs":len(pairs),"resolved_pairs":qty,"known_schedule_difference":known,
            "full_schedule_difference_bounds":[lo,hi],"bounds_per_scheduled":[lo/n,hi/n],
            "resolved_pair_delta":paired_effect(list(support.items()),blocks),
            "stop_frequency_difference":paired_effect([(r["day"],r["treated_stop_difference"]) for r in pairs],blocks),
            "net_over_risk_difference":paired_effect([(r["day"],r["deltas"]["net_over_risk"]) for r in pairs],blocks),
            "net_over_credit_difference":paired_effect([(r["day"],r["deltas"]["net_over_credit"]) for r in pairs],blocks),
            "both_stop_overshoot_difference":paired_effect([(r["day"],r["deltas"]["stop_overshoot"]) for r in pairs],blocks),
            "fixed_30_adverse_difference":paired_effect([(r["day"],r["fixed_30"]["adverse_bp_difference"]) for r in pairs],blocks),
            "fixed_30_strike_penetration_difference":paired_effect([(r["day"],r["fixed_30"]["short_penetration_difference"])
                                                                     for r in pairs],blocks),
            "holding_strike_penetration_difference":paired_effect([(r["day"],r["actual_holding"]["short_penetration_difference"])
                                                                    for r in pairs],blocks),
            "geometry_and_payoff_deltas": {k:dist([r["deltas"][k] for r in pairs]) for k in pairs[0]["deltas"]} if pairs else {},
            "leave_one_date_out":{d:(total-v)/(qty-1) for d,v in support.items()} if qty>1 else {},
            "leave_one_month_out":{m:mean(vals) if vals else None for m in e
                                   for vals in [[v for d,v in support.items() if not d.startswith(m)]]},
            "largest_positive_pairs":sorted(((v,k) for k,v in support.items() if v>0),reverse=True)[:5],
            "largest_negative_pairs":sorted((v,k) for k,v in support.items() if v<0)[:5],
            "periods":d,"months":e,"payoff_asymmetry":asymmetry(
                [a for a,r in zip(alternate,reference,strict=True) if a["day"] in support],
                [r for a,r in zip(alternate,reference,strict=True) if r["day"] in support]),
            "exit_lifecycle":life,"reason_transitions":transitions(pairs,"reason"),"payoff_transitions":transitions(pairs,"state")}


def pair_suite(groups,blocks):
    details=[]
    tables={}
    show={}
    for kind,book,spread,pricing in [
        *(("spread","E01",s,p) for s,p in product(("d10w5","d20w10"),SCENARIOS)),
        *(("price",b,s,"conservative") for b,s in product(BOOKS,SPREADS))
    ]:
        reference=groups[book,"d10w10" if kind=="spread" else spread,pricing if kind=="spread" else "baseline"]
        alternate=groups[book,spread,pricing]
        name="|".join((kind,book,spread,pricing))
        rows=[]
        for a,r in zip(alternate,reference,strict=True):
            if a["day"]!=r["day"]:
                raise ValueError("paired book date alignment differs")
            if a["entry"] is not None and r["entry"]==a["entry"]:
                rows.append(paired_geometry(a,r,kind))
        if book=="E01" and len(rows)!=124:
            raise ValueError("E01 pair did not retain exactly 124 original admissions")
        details.extend(rows)
        tables[name]=pair_summary(rows,alternate,reference,blocks)
        show[name]=rows
    return details,tables,show
