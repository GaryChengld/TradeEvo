"""Revalue frozen MR019 geometry with the original calculator and Policy D."""

from collections import defaultdict
from math import isclose
from tempfile import TemporaryDirectory
from pathlib import Path

from chronological_source import SCENARIOS, market_outcomes
from chronological_payoff import archives
from context_signals.source import frozen_market
from displacement_market import HORIZONS
from displacement_source import keyed
from mechanism_paths import available
from pattern_discovery.pricing_clock import delayed_marks, path_for, qualify
from phase1.data import BAR, clock
from phase1.pricing import Calculator
from practical_selection import CONSTRUCTED, pricing_settings
from practical_source import (REPO, archived_books, calculator_identity, entry_inputs, market_profile, rows)
from realistic_exit.policy import Policy, path_result, prepare

POLICY=Policy("D","credit70-stop100-deadline1500",.70,1.0,None,"15:00",True)


def equal(x,y):
    return isclose(x,y,rel_tol=0,abs_tol=1e-10) if isinstance(x,float) and isinstance(y,(int,float)) else x==y


def order(p):
    return {"short_strike":p["short"],"long_strike":p["long"],"direction":p["side"],"width":p["width"]}


def valuations(grid,marks,positions,calc,opened,close, *, interval_available=None):
    requests=set()
    earliest={}
    for p in positions:
        t=p["nominal"]
        if t not in marks or (p["entry"],p["spot"])!=(marks[t].at,marks[t].spot):
            raise ValueError("frozen position no longer has its exact entry mark")
        geom=(p["side"],p["short"],p["long"],p["width"])
        earliest[geom]=min(earliest.get(geom,t),t)
    for (side,short,long,_),t in sorted(earliest.items()):
        for stamp,mark in marks.items():
            if stamp<t:
                continue
            previous=marks.get(stamp-BAR)
            for strike in (short,long):
                requests.add(mark.request(strike,side,1.0))
                if stamp>t and previous and (interval_available is None or interval_available(stamp)):
                    for k in ("high","low"):
                        requests.add(mark.request(strike,side,1.0,grid[stamp]["candle"][k],previous.vix))
    prices=calc.price(sorted(requests),opened,close)
    return {p["position_id"]:path_for(order(p),grid,marks,prices,p["nominal"], interval_available=interval_available) for p in positions}


def raw_outcome(path,width,settings,phase,close):
    credit,marks=prepare(path,settings,width,phase["quality"]["maximum_observation_gap_minutes"]*60,
                         phase["contract_multiplier"])
    return path_result(path,credit,marks,POLICY,width,settings,phase,close)


def parity(keys,events,books_by_day,audit,phase,calc,dates):
    """Compare archived clock-0 lifecycle first, before any new future path exists."""
    result=[]
    settings=pricing_settings(phase)
    days=[d for d in dates if books_by_day[d,"E01","d10w10","baseline"]["admission"]][:8]
    for day in days:
        at=books_by_day[day,"E01","d10w10","baseline"]["admission"]["entry"]
        grid,meta=market_profile(day,audit)
        close=clock(meta["session_close_et"])
        marks,_=delayed_marks(grid,0,phase["indicator_capture_delay_seconds"],
                              POLICY.proxy(close,phase["indicator_capture_delay_seconds"]))
        source=[events[day,at,"PUT",s] for s in keys]
        requests=[{**r,"entry":at,"nominal":at//BAR*BAR,"position_id":r["candidate_id"]} for r in source]
        paths=valuations(grid,marks,requests,calc,clock(phase["session_open"]),close)
        for r in requests:
            path=paths[r["position_id"]]
            for scenario in SCENARIOS:
                observed=raw_outcome(path,r["width"],settings[scenario],phase,close)
                expected=r["clocks"]["0"][scenario]
                if (not equal(observed["credit_points"],expected["credit_points"]) or
                        observed["status"]!=expected["status"] or bool(observed["event"])!=bool(expected["event"])):
                    raise ValueError(f"fixed reference parity differs for {r['position_id']}/{scenario}/status")
                for key,given in (observed["event"] or {}).items():
                    val=expected["event"][key]
                    if not equal(val,given):
                        raise ValueError(f"fixed reference parity differs for {r['position_id']}/{scenario}/{key}: "
                                         f"{val} vs {given}")
                result.append({"day":day,"candidate_id":r["position_id"],"scenario":scenario,
                               "status":expected["status"],"entry":r["entry"],
                               "exit":expected["event"]["exit_second"] if expected["event"] else None})
    if len(result)!=32:
        raise ValueError("insufficient fixed reference parity audit")
    return result


def horizon(grid,p,end,levels):
    if end is None or end<=p["entry"] or not available(grid,end):
        return None
    future=[grid.get(t) for t in range(p["nominal"]+BAR,end//BAR*BAR+1,BAR)]
    if not future or any(not row or not row["candle"] for row in future):
        return None
    sign=1 if p["side"]=="CALL" else -1
    spot=p["spot"]
    closes=[r["candle"]["spx"] for r in future]
    bars=[r["candle"] for r in future]
    adverse=[sign*(c["high" if sign==1 else "low"]-spot) for c in bars]
    favorable=[sign*(spot-c["low" if sign==1 else "high"]) for c in bars]
    terminal=sign*(closes[-1]-spot)
    ceiling=max(c["high"] for c in bars)
    floor=min(c["low"] for c in bars)
    a,f=max(0,max(adverse)),max(0,max(favorable))
    first=lambda test:next((r["at"] for r,v in zip(future,adverse,strict=True) if test(v)),None)
    short=p["distance"]
    def strike_event(strike,inclusive):
        key="high" if sign==1 else "low"
        return next((r["at"] for r in future
                     if (sign*(r["candle"][key]-strike)>=0 if inclusive else
                         sign*(r["candle"][key]-strike)>0)),None)
    return {"entry":p["entry"],"end":end,"duration":(end-p["entry"])/60,"bars":len(future),
            "terminal_spot":closes[-1],"terminal_adverse_points":terminal,"terminal_adverse_bp":10000*terminal/spot,
            "range_points":ceiling-floor,"adverse_points":a,"favorable_points":f,
            "adverse_bp":10000*a/spot,"favorable_bp":10000*f/spot,
            "short_clearance_points":short-a,"terminal_clearance_points":short-terminal,
            "short_touch_at":strike_event(p["short"],True),"short_cross_at":strike_event(p["short"],False),
            "long_touch_at":strike_event(p["long"],True),"long_cross_at":strike_event(p["long"],False),
            "consumption":terminal/short,"max_consumption":a/short,
            "strict_exceedance":{str(level):first(lambda v,level=level:v>level) for level in levels}}


def horizons(grid,p,risk,cfg):
    result={}
    for h in HORIZONS:
        r=risk["paths"].get(h)
        v=horizon(grid,p,r["end_at"],cfg["risk_distances"]) if r else None
        if r and (not v or not equal(v["adverse_points"],r["adverse_points"]) or not equal(v["adverse_bp"],r["adverse_bp"])
                  or not equal(v["favorable_points"],r["favorable_points"])):
            raise ValueError("new geometry market path disagrees with original MR016 SPX tape")
        result[h]=v
    return result


def lifecycle(path,p,scenario,settings,phase,close,grid,cfg):
    actual=raw_outcome(path,p["width"],settings,phase,close)
    expected=p[scenario+"_credit"]
    if not equal(path[0][2],p["raw_credit"]) or (actual["credit_points"] is not None and
                                                not equal(actual["credit_points"],expected)):
        raise ValueError("future valuation did not start at the frozen quote")
    event=actual["event"]
    resolved=actual["status"]!="unassessable"
    h=horizon(grid,p,event["exit_second"],cfg["risk_distances"]) if event else None
    touch=h["short_touch_at"] if h else None
    cross=h["short_cross_at"] if h else None
    cutoff=event["exit_second"] if event else None
    order_status=("unsupported" if not h else "no_touch" if touch is None else "same_bar_ambiguous"
                  if touch==cutoff else "prior_penetration" if cross and cross<cutoff else
                  "prior_touch_same_bar_penetration" if cross==cutoff else "prior_touch")
    terminal=h["terminal_adverse_points"] if h else None
    neutral=cfg["terminal_neutral_points"]
    stop=expected*phase["contract_multiplier"]
    gross=event["gross_pnl_dollars"] if resolved else None
    pnl=event["net_pnl_dollars"] if resolved else None
    reason=event["reason"] if event else None
    status=("resolved" if resolved else "entry_ineligible" if actual["credit_points"] is None else
            "missing_exit_mark" if not event else "ambiguous_exit" if event["ambiguous"] else "pricing_gap_unassessable")
    return {"candidate_id":p["position_id"]+"/"+scenario,"scenario":scenario,
            "resolved":resolved,"assessment_status":status,"status":actual["status"],"credit":expected,
            "max_risk":p["width"]*phase["contract_multiplier"]-stop,
            "planned_stop":stop,"planned_target":.70*stop,"pnl":pnl,"gross":gross,
            "net_credit_ratio":pnl/stop if resolved else None,
            "net_risk_ratio":event["return_on_risk"] if resolved else None,
            "explicit_fee":settings["round_trip_cost"],"exit_event":event,
            "exit_reason":reason if resolved else None,"hold":event["hold_minutes"] if resolved else None,
            "stop_overshoot":-gross-stop if resolved and reason=="stop_loss" else None,
            "stop_overshoot_ratio":(-gross-stop)/stop if resolved and reason=="stop_loss" else None,
            "stop_overshoot_width_ratio":(-gross-stop)/(p["width"]*phase["contract_multiplier"])
            if resolved and reason=="stop_loss" else None,
            "target_overshoot":gross-.7*stop if resolved and reason=="profit_target" else None,
            "holding_market":h,"exit_strike_order":order_status,
            "terminal_class":None if terminal is None else "adverse" if terminal>neutral else
                             "favorable" if terminal<-neutral else "neutral"}


def context(f,original):
    c=f["context"]
    inds=c["indicators"]
    d=f["directions"]["PUT"]["returns"]["30"]
    if (f["entry"],f["spot"])!=(original["entry"],original["spot"]):
        raise ValueError("MR010 descriptor identity differs from MR016 causality")
    k=original
    return {"range_15_bp":f["range_15m_bp"],"vix_change":inds["vix"]["change_15m"],"vix_level":inds["vix"]["level"],
            "vwap_distance":c["vwap_distance_bp"],"or_state":c["or_state"],"or_complete":bool(c["opening"]),
            "add":inds["add"]["level"],"add_change":inds["add"]["change_15m"],"tick":inds["tick"]["level"],
            "reported_gamma":c["gamma"]["state"],"put_adverse_30_bp":d["adverse_bp"] if d else None,
            "descriptors":{"PUT_displacement":None if d is None else d["adverse_bp"]>=10,
                           "Call_Consolidation":k["signals"]["B"],"Call_Consolidation_ADD":k["signals"]["E04"]}}


def full(assembly,freeze,cfg,phase,temp):
    dates,audit,features,entries,source,er,entry_meta=entry_inputs()
    if source!=freeze["source"] or dates!=freeze["dates"]:
        raise ValueError("new historical inputs differ from the entry freeze")
    quotes=keyed(rows(er,entry_meta,"entry-quotes.jsonl.gz"),("date","entry_second","side","spread"))
    boxes,book_receipt=archived_books()
    if boxes.keys()!=entries.keys() or any(boxes[k]["admission"]!=a["admission"] for k,a in entries.items()):
        raise ValueError("MR017 outcome and admission identities differ")
    events,labels,old_windows,old_zones,profiles,closes,lineage=archives(features,quotes,dates,entry_meta)
    fr,fm,fcommit=market_outcomes()
    forward=keyed(rows(fr,fm,"market-risk.jsonl.gz"),("day","entry","side"))
    cr,cm,ccommit=frozen_market()
    if cm["dates"]!=dates:
        raise ValueError("MR010 descriptor schedule differs")
    original_context=keyed([r|{"day":day["day"]} for day in rows(cr,cm,"market-days.jsonl.gz")
                            for r in day["points"]],("day","entry"))
    if original_context.keys()!=features.keys():
        raise ValueError("MR010 descriptor keys differ")
    if len(forward)!=7104 or fm["dates"]!=dates:
        raise ValueError("MR016 risk coverage differs")
    calc=Calculator(REPO,Path(temp)/"classes")
    if calculator_identity(calc)!=freeze["calculator"]:
        raise ValueError("pricer version differs from selection freeze")
    checks=parity(("d10w10","d20w10"),events,boxes,audit,phase,calc,dates)
    print("Passed all 32 fixed-reference scenario lifecycle parity checks",flush=True)
    details=defaultdict(list)
    for r in assembly:
        details[r["day"]].append(r)
    price_settings=pricing_settings(phase)
    results={}
    path_records=[]
    contexts={}
    for i,day in enumerate(dates,1):
        grid,_=market_profile(day,audit)
        close=closes[day]
        for at in sorted({r["entry"] for r in details[day]}):
            contexts[day,at]=context(features[day,at],original_context[day,at])
        positions=[r["position"] for r in details[day] if r["position"]]
        marks,_=delayed_marks(grid,0,phase["indicator_capture_delay_seconds"],
                              POLICY.proxy(close,phase["indicator_capture_delay_seconds"]))
        valuation=valuations(grid,marks,positions,calc,clock(phase["session_open"]),close)
        for p in positions:
            lookup=(day,p["entry"],p["side"])
            risk=horizons(grid,p,forward[lookup],cfg)
            path=valuation[p["position_id"]]
            if not path:
                raise ValueError("frozen feasible position lacks its own entry valuation")
            pricing={scenario:lifecycle(path,p,scenario,price_settings[scenario],phase,close,grid,cfg) for scenario in SCENARIOS}
            results[p["position_id"]]={"position":p,"pricing":pricing,"risk":risk,
                "class":qualify(pricing["baseline"]["status"],pricing["conservative"]["status"])}
            path_records.append({"position_id":p["position_id"],"valuation_clock":"0",
                "marks":path})
        if i%30==0:
            print(f"Valued {i} of {len(dates)} sessions",flush=True)
    provenance=source|{"mr017_payoff_manifest":book_receipt["manifest_sha256"],"mr016_market_commit":fcommit,
                       "mr016_risk":fm["outputs_sha256"]["market-risk.jsonl.gz"],"historical":lineage,
                       "mr010_market_commit":ccommit,"mr010_descriptor_hash":cm["outputs_sha256"]["market-days.jsonl.gz"]}
    return results,path_records,contexts,checks,events,labels,old_windows,old_zones,boxes,audit,provenance
