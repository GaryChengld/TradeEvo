"""MR017 exact MR015 capture, missed window diagnostics and deterministic case selection."""

from collections import Counter, defaultdict
from itertools import product

from chronological_metrics import rate
from chronological_source import BOOKS, SCENARIOS, SPREADS
from displacement_market import dist
from phase1.data import clock

EARLY=clock("10:15")


def locate(view,windows,profiles):
    """Hindsight timing classification at the fixed candidate identity."""
    a=view["admission"]
    if not a:
        return {"relationship":"no_admission"}
    stamp=a["entry"]
    candidate=view["label"]
    result={"baseline_assessed":candidate["outcomes"]["baseline"]["assessable"],
            "paired_assessed":candidate["outcomes"]["paired"],
            "favorable":candidate["outcomes"]["baseline"]["status"]=="favorable",
            "robust":candidate["outcomes"]["robust"],"stable_robust":candidate["outcomes"]["stable_robust"],
            "archived_window_id":candidate["window_id"],"original_zone":candidate["original_zone"]}
    if not windows:
        p=profiles[view["day"]]["spreads"][view["spread"]]["PUT"]
        return result | {"relationship":"no_observed_favorable" if p["availability"]=="observed_unfavorable"
                         else "insufficient_opportunity_assessment"}
    seen=next((w for w in windows if candidate["candidate_id"] in w["members"]),None)
    previous=[w for w in windows if w["end"]<stamp]
    following=[w for w in windows if w["start"]>stamp]
    if seen:
        return result | {"relationship":"inside", "favorable_window":seen["window_id"],
                         "from_start_seconds":stamp-seen["start"],"until_end_seconds":seen["end"]-stamp,
                         "representative_id":seen["representative"],
                         "representative_actual_seconds":stamp-seen["representative_entry"],
                         "window_span_seconds":seen["span_seconds"],
                         "position_fraction":rate(stamp-seen["start"],seen["span_seconds"]),
                         "later_favorable_window_count":len(following)}
    return result | {"relationship":"before_first" if not previous else "after_final" if not following else "between",
                     "previous_window_seconds":stamp-previous[-1]["end"] if previous else None,
                     "next_window_seconds":following[0]["start"]-stamp if following else None,
                     "later_favorable_window_count":len(following),"daily_cap_prevents_later_window":bool(following)}


def missed(view,window,market,candidates,features):
    day,spread,p=view["day"],view["spread"],view["pricing"]
    a=view["admission"]
    if a and a["candidate_id"] in window["members"]:
        return None
    members=[candidates[i,] for i in window["members"]]
    attempts={r["entry"]:r for r in view["attempts"]}
    signals=[market[day,r["entry"]] for r in members]
    origin=[r for r in signals if r["origin"]]
    unavailable=[r for r in signals if r["qualified"] is None]
    capped=bool(a and any(r["entry"]>a["entry"] for r in signals))
    qualifying_capped=bool(a and any(r["entry"]>a["entry"] for r in origin))
    quote_rejected=any(attempts.get(r["entry"],{}).get("candidate_status") in
                       ("candidate_unavailable","candidate_rejected") for r in origin)
    flags={"M01":bool(unavailable),"M02":any(r["qualified"] is False for r in signals),
           "M03":any(r["qualified"] is True and not r["origin"] for r in signals),
           "M04":quote_rejected,"M05":capped,
           "M06":any(r["entry"]>=clock("12:00") for r in signals),
           "M07":any(r["outcomes"]["baseline"]["assessable"] is False for r in members)}
    reason=("M05" if qualifying_capped else "M04" if quote_rejected else
            "M03" if any(r["qualified"] is True for r in signals) and not origin else
            "M01" if len(unavailable)==len(signals) else "M02" if flags["M02"] else
            "M07" if flags["M07"] else "M06" if flags["M06"] else "M08")
    early=[r for r in unavailable if r["entry"]<EARLY]
    return {"day":day,"spread":spread,"pricing":p,"window_id":window["window_id"],"start":window["start"],
            "end":window["end"],"primary_reason":reason,"flags":flags,"known_members":len(signals)-len(unavailable),
            "candidate_marks":len(signals),"qualifying_marks":sum(r["qualified"] is True for r in signals),
            "early_unknown_marks":len(early),"all_marks_early_unknown":len(early)==len(signals),
            "begins_early_unknown":bool(early and early[0]["entry"]==window["start"]),
            "early_descriptive_15m":[{"entry":r["entry"],"adverse_bp":features[day,r["entry"]]["directions"]["PUT"]["returns"]["15"]["adverse_bp"]}
                                     for r in early]}


def grouping(windows,profiles,labels):
    favorite=defaultdict(list)
    for w in windows:
        if w["side"]=="PUT" and w["status"]=="favorable":
            row=w|{"representative_entry":labels[w["representative"],]["entry"]}
            favorite[w["day"],w["spread"]].append(row)
    for subset in favorite.values():
        subset.sort(key=lambda r:r["start"])
    return favorite, {r["session_date"]:r for r in profiles}


def capture_metrics(ledger,all_windows,zones,labels):
    trades=[r for r in ledger if r["admission"]]
    resolved=[r for r in trades if r["resolved"]]
    assessed=[r for r in trades if r["capture"]["baseline_assessed"]]
    paired=[r for r in trades if r["capture"]["paired_assessed"]]
    selected=[r for r in assessed if r["capture"]["favorable"]]
    spread=ledger[0]["spread"]
    allowed_dates={r["day"] for r in ledger}
    eligible=[w for (day,s),records in all_windows.items() if s==spread and day in allowed_dates for w in records]
    days={w["day"] for w in eligible}
    stable=[z for z in zones if z["side"]=="PUT" and z["stable"] and z["day"] in allowed_dates
            and any(labels[c,]["spread"]==spread for c in z["candidate_ids"])]
    captured_windows={r["capture"]["favorable_window"] for r in selected}
    stable_hits={r["capture"]["original_zone"] for r in paired if r["capture"]["stable_robust"]}
    if not captured_windows.issubset({w["window_id"] for w in eligible}) or not stable_hits.issubset({z["zone_id"] for z in stable}):
        raise ValueError("captured look-ahead membership differs from inherited population")
    n=len(ledger)
    counts={"scheduled":n,"admissions":len(trades),"assessed_baseline":len(assessed),"resolved":len(resolved),
            "paired_assessed":len(paired),"favorable_captures":len(selected),
            "profitable":sum(r["daily_pnl"]>0 for r in resolved),"robust":sum(r["capture"]["robust"]==1 for r in paired),
            "stable_robust":len(stable_hits),"opportunity_dates":len(days),"opportunity_windows":len(eligible),
            "captured_windows":len(captured_windows),"stable_zones":len(stable),
            "stable_zone_dates":len({z["day"] for z in stable}),"captured_stable_zones":len(stable_hits)}
    return counts | {"favorable_precision":rate(len(selected),len(assessed)),
                      "profitable_precision":rate(counts["profitable"],len(resolved)),
                      "robust_precision":rate(counts["robust"],len(paired)),
                      "stable_robust_precision":rate(len(stable_hits),len(paired)),
                      "capture_per_scheduled_day":rate(len(selected),n),
                      "opportunity_day_capture":rate(len(selected),len(days)),
                      "window_recall":rate(len(captured_windows),len(eligible)),
                      "stable_zone_recall":rate(len(stable_hits),len(stable)),
                      "one_admission_upper_bound_favorable":rate(len(days),len(eligible)),
                      "one_admission_upper_bound_stable":rate(counts["stable_zone_dates"],len(stable)),
                      "timing_classification":dict(Counter(r["capture"]["relationship"] for r in trades)),
                      "inside_from_start_seconds":dist([r["capture"]["from_start_seconds"] for r in selected
                                                        if r["capture"]["relationship"]=="inside"]),
                      "inside_until_end_seconds":dist([r["capture"]["until_end_seconds"] for r in selected
                                                       if r["capture"]["relationship"]=="inside"]),
                      "next_window_seconds":dist([r["capture"].get("next_window_seconds") for r in trades]),
                      "previous_window_seconds":dist([r["capture"].get("previous_window_seconds") for r in trades]),
                      "earlier_non_capture_with_later_window":sum(r["capture"].get("daily_cap_prevents_later_window",False)
                                                                  for r in trades)}


def missed_report(rows):
    result=[]
    for spread,p in product(SPREADS,SCENARIOS):
        subset=[r for r in rows if r["spread"]==spread and r["pricing"]==p]
        dates=defaultdict(list)
        for r in subset:
            dates[r["day"]].append(r)
        # The caller removes only successfully captured dates for these per-date totals.
        missed_dates={day:min([r for r in rs if r["date_not_captured"]],key=lambda r:r["start"],default=None)
                      for day,rs in dates.items()}
        result.append({"spread":spread,"pricing":p,"missed_windows":len(subset),
                       "primary_reason_windows":dict(Counter(r["primary_reason"] for r in subset)),
                       "overlapping_flags_by_window":dict(Counter(k for r in subset for k,v in r["flags"].items() if v)),
                       "missed_opportunity_dates":sum(r is not None for r in missed_dates.values()),
                       "primary_reason_dates":dict(Counter(r["primary_reason"] for r in missed_dates.values() if r)),
                       "early_unknown_favorable_marks_in_missed_windows":sum(r["early_unknown_marks"] for r in subset),
                       "early_entirely_blocked_windows":sum(r["all_marks_early_unknown"] for r in subset),
                       "early_start_unknown_windows":sum(r["begins_early_unknown"] for r in subset),
                       "per_date_first_window":{d:r["window_id"] for d,r in missed_dates.items() if r}})
    return result


def select_cases(e,a,missed_primary,signals):
    pair={x["day"]:(x,y) for x,y in zip(e,a,strict=True)}
    c={}
    def first(name,predicate):
        c[name]=next((d for d,(ex,ref) in pair.items() if predicate(ex,ref)),None)
    def best(name,scorer,where=lambda x,y:True):
        choices=[(v,d) for d,(x,y) in pair.items() if where(x,y) and (v:=scorer(x,y)) is not None]
        c[name]=min(choices,key=lambda x:(-x[0],x[1]))[1] if choices else None
    def delta(x,y,sign):
        return sign*(x["daily_pnl"]-y["daily_pnl"]) if x["daily_pnl"] is not None and y["daily_pnl"] is not None else None
    first("favorable_capture",lambda x,y:x["capture"].get("favorable",False))
    first("stable_robust_capture",lambda x,y:x["capture"].get("stable_robust")==1)
    best("strong_downward_continuation",lambda x,y:x["risk"].get("30",{}).get("terminal_adverse_bp"))
    first("stop_loss",lambda x,y:bool(x["outcome"] and x["outcome"]["reason"]=="stop_loss"))
    first("profitable_unfavorable",lambda x,y:x["resolved"] and x["daily_pnl"]>0 and
          x["capture"]["baseline_assessed"] and not x["capture"]["favorable"])
    first("premature_entry",lambda x,y:x["capture"].get("daily_cap_prevents_later_window",False))
    c["early_history_block"]=min((r["day"] for r in missed_primary if r["early_unknown_marks"]),default=None)
    c["favorable_date_without_displacement"]=min((r["day"] for r in missed_primary
                                                 if not any(m["qualified"] is True for m in signals[r["day"]])),default=None)
    first("reference_loss_avoided",lambda x,y:not x["admission"] and y["resolved"] and y["daily_pnl"]<0)
    first("winning_reference_missed",lambda x,y:not x["admission"] and y["resolved"] and y["daily_pnl"]>0)
    best("shared_timing_improves",lambda x,y:(v if (v:=delta(x,y,1)) is not None and v>0 else None),
         lambda x,y:x["admission"] and y["admission"])
    best("shared_timing_worsens",lambda x,y:(v if (v:=delta(x,y,-1)) is not None and v>0 else None),
         lambda x,y:x["admission"] and y["admission"])
    first("unresolved_example",lambda x,y:bool(x["admission"] and not x["resolved"]))
    best("largest_final_period_contributor",lambda x,y:(v if (v:=delta(x,y,1)) is not None and v>0 else None),
         lambda x,y:x["day"][5:7] in ("10","11"))
    best("contradictory_early_period",lambda x,y:(v if (v:=delta(x,y,-1)) is not None and v>0 else None),
         lambda x,y:x["day"][5:7] in ("04","05","06"))
    return c
