"""Retrospective decision explanations, calibration, and deterministic cases."""
from collections import Counter, defaultdict
from statistics import mean

from displacement_market import dist
from location_metrics import share
from multi_horizon_matches import slr
from sequential_selection_admission import STATES

FILTER_REASONS = {"INSUFFICIENT_STATE_SUPPORT","LOW_ESTIMATED_SLR_PROBABILITY"}


def calibration(scored):
    supported=[r for r in scored if r["slr"] is not None]
    by_day=defaultdict(list)
    for r in supported:
        by_day[r["day"]].append(r)
    return {"marks":len(scored),"supported":len(supported),"dates":len(by_day),
            "predicted":mean(r["probability"] for r in supported) if supported else None,
            "observed":share(sum(r["slr"] for r in supported),len(supported)),
            "brier_pooled":mean((r["probability"]-r["slr"])**2 for r in supported) if supported else None,
            "brier_equal_date":mean(mean((r["probability"]-r["slr"])**2 for r in g) for g in by_day.values())
            if by_day else None}


def eligible_ledger(decisions,risk,evaluation):
    for r in decisions:
        if r["day"] in evaluation and r["eligible"]:
            x=risk[r["day"],r["entry"]]
            yield r | {"slr":slr(x),"category":x["label"]["category"],
                       "delayed":x["label"]["delayed"],"full_support":x["label"]["complete"]}


def diagnose(decisions,active,risk,history):
    e,a=active["E03"],active["E02"]
    dates={r["day"] for r in e}
    observed=list(eligible_ledger(decisions,risk,dates))
    groups=defaultdict(list)
    for r in observed:
        groups[r["day"]].append(r)
    day_rows=[]
    for picked,first in zip(e,a,strict=True):
        d=picked["day"]
        if d!=first["day"]:
            raise ValueError("E03 and E02 dates differ")
        g=groups[d]
        tt=picked["entry"]
        ft=first["entry"]
        if g and (ft is None or ft!=g[0]["entry"]) or not g and ft is not None:
            raise ValueError("archived first-feasible identity differs from original eligible tape")
        if tt is not None and (ft is None or tt<ft):
            raise ValueError("E03 admitted earlier than the archived first eligible mark")
        eligible_slr=[r for r in g if r["slr"] is True]
        rejected=[r for r in g if r["reason"] in FILTER_REASONS]
        rejected_slr=[r for r in rejected if r["slr"] is True]
        actual=next((r for r in g if r["reason"]=="ADMITTED"),None)
        non_slr_before=any(r["slr"] is False for r in rejected)
        day_rows.append({"day":d,"first":ft,"selected":tt,"first_slr":first["capture"] if ft is not None else None,
                         "selected_slr":picked["capture"] if tt is not None else None,
                         "first_age":g[0]["age"] if ft is not None else None,"selected_age":actual["age"] if actual else None,
                         "first_state":g[0]["state"] if ft is not None else None,"selected_state":actual["state"] if actual else None,
                         "first_reason":g[0]["reason"] if ft is not None else "NO_ORIGINAL_ELIGIBLE_MARK",
                         "delay_minutes":(tt-ft)/60 if tt is not None else None,"eligible":len(g),
                         "eligible_slr":len(eligible_slr),"filtered_slr":len(rejected_slr),
                         "had_state_support_rejection":any(r["reason"]=="INSUFFICIENT_STATE_SUPPORT" for r in g),
                         "had_low_probability_rejection":any(r["reason"]=="LOW_ESTIMATED_SLR_PROBABILITY" for r in g),
                         "rejected_first":ft is not None and ft!=tt, "entered_later":tt is not None and tt!=ft,
                         "later_slr_after_any_non_slr_rejection":bool(non_slr_before and actual and actual["slr"] is True),
                         "replaced_first_non_slr_with_slr":tt is not None and tt!=ft and first["capture"]==0 and picked["capture"]==1,
                         "rejected_slr_admitted_non_slr":bool(rejected_slr and actual and actual["slr"] is False),
                         "no_trade_with_slr":tt is None and bool(eligible_slr)})
    reasons=defaultdict(Counter)
    for r in observed:
        reasons[r["reason"]]["marks"]+=1
        reasons[r["reason"]]["slr"]+=r["slr"] is True
        reasons[r["reason"]]["unknown"]+=r["slr"] is None
    eligible_scored=[r for r in observed if r["probability"] is not None]
    rates={}
    for state in STATES:
        g=[r for r in observed if r["state"]==state]
        snapshots=[r for r in history if r["state"]==state and r["day"] in dates]
        assessed=[r for r in snapshots if r["probability"] is not None]
        rates[state]={"eligible":len(g),"reasons":dict(Counter(r["reason"] for r in g)),
                      "first_available_estimate":assessed[0] if assessed else None,
                      "last_estimate":snapshots[-1],"support_dates_with_estimate":len(assessed),
                      "probabilities":dist([r["probability"] for r in snapshots]),
                      "calibration":calibration([r for r in eligible_scored if r["state"]==state])}
    summary={"counts":{k:sum(d[k] for d in day_rows) for k in (
                "rejected_first","entered_later","later_slr_after_any_non_slr_rejection","replaced_first_non_slr_with_slr",
                "rejected_slr_admitted_non_slr","no_trade_with_slr","had_state_support_rejection","had_low_probability_rejection")},
             "days_any_slr_rejection":sum(r["filtered_slr"]>0 for r in day_rows),
             "eligible_reasons":{k:dict(v) for k,v in reasons.items()},
             "calendar_no_trade":dict(Counter(r["first_reason"] for r in day_rows if r["selected"] is None)),
             "no_trade_any_eligible":sum(r["selected"] is None and r["eligible"]>0 for r in day_rows),
             "delay_minutes":dist([r["delay_minutes"] for r in day_rows]),
             "first_eligible_age":dist([r["first_age"] for r in day_rows]),
             "first_age_on_selected_dates":dist([r["first_age"] for r in day_rows if r["selected"] is not None]),
             "selected_age":dist([r["selected_age"] for r in day_rows]),
             "first_states":dict(Counter(r["first_state"] for r in day_rows if r["first"] is not None)),
             "admitted_states":dict(Counter(r["selected_state"] for r in day_rows if r["selected"] is not None)),
             "state":rates,"calibration":calibration(eligible_scored),
             "calibration_pre_cap":calibration([r for r in eligible_scored if not r["cap_before"]])}
    return summary,observed,day_rows


def cases(eligible, daily):
    out={}
    def choose(key,records,at="entry"):
        r=min(records,key=lambda x:(x["day"],x[at],x.get("candidate_position_id") or ""),default=None)
        out[key]={"day":r["day"],"entry":r[at],"position_id":r.get("candidate_position_id")} if r else None
    choose("Later SLR replaces first non-SLR",(r for r in daily if r["replaced_first_non_slr_with_slr"]),"selected")
    choose("Rejected SLR before a non-SLR admission",(r for r in daily if r["rejected_slr_admitted_non_slr"]),"selected")
    choose("No trade despite eligible SLR",(r for r in daily if r["no_trade_with_slr"]),"first")
    choose("Unknown support blocks eligible SLR",(r for r in eligible if r["slr"] is True and r["reason"]=="INSUFFICIENT_STATE_SUPPORT"))
    choose("Low probability rejects eligible SLR",(r for r in eligible if r["slr"] is True and r["reason"]=="LOW_ESTIMATED_SLR_PROBABILITY"))
    choose("Admitted SLR",(r for r in eligible if r["slr"] is True and r["reason"]=="ADMITTED"))
    choose("Admitted non-SLR",(r for r in eligible if r["slr"] is False and r["reason"]=="ADMITTED"))
    return out
