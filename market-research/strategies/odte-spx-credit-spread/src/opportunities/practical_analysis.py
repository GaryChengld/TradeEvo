"""Equal-date opportunity, risk and fixed-admission comparisons for PCV1."""

from collections import Counter, defaultdict
from itertools import product
from math import fsum
from statistics import mean

from chronological_source import BOOKS, SCENARIOS
from displacement_market import HORIZONS, dist
from pattern_discovery.stats import BlockSummary, chronology, share
from practical_selection import CONSTRUCTED, NO_BAND, label_segment, vix_band


def contiguous(records,flag,minute_key="nominal"):
    group=[]
    for r in sorted(records,key=lambda r:r[minute_key]):
        if group and (r[minute_key]-group[-1][minute_key]!=300 or flag(r)!=flag(group[-1])):
            yield group
            group=[]
        group.append(r)
    if group:
        yield group


def count_by_date(items,func):
    per_day=defaultdict(list)
    for row in items:
        x=func(row)
        if x is not None:
            per_day[row["day"]].append(x)
    return {"dates":len(per_day),"weighted":mean(x for v in per_day.values() for x in v) if per_day else None,
            "equal_date":mean(mean(v) for v in per_day.values()) if per_day else None,
            "supported":sum(map(len,per_day.values()))}


def status(r,scenario="baseline"):
    if r["position"] is None:
        return r["status"]
    return r["result"]["pricing"][scenario]["status"]


def attach(records,computed,context,dates):
    daily=defaultdict(list)
    rows=[]
    for f in records:
        p=f["position"]
        result=computed[p["position_id"]] if p else None
        row=f|{"result":result,"context":context[f["day"],f["entry"]]}
        daily[row["day"],row["side"],row["width"]].append(row)
        rows.append(row)
    windows=[]
    zones=[]
    for (day,side,width),items in daily.items():
        for idx,g in enumerate(contiguous([r for r in items if r["result"] and r["result"]["class"]=="robust"],
                                          lambda _:True),1):
            zone=f"MR019/PCV1/{day}/{side}/w{width}/robust/{idx:02d}"
            stable=len(g)>1
            for row in g:
                row["result"].update({"zone_id":zone,"class":"stable_robust" if stable else "isolated_robust"})
            zones.append({"zone_id":zone,"day":day,"side":side,"width":width,"stable":stable,"marks":len(g),
                          "start":g[0]["entry"],"end":g[-1]["entry"],
                          "positions":[r["position"]["position_id"] for r in g]})
        for idx,g in enumerate(contiguous(items,status),1):
            win=f"MR019/PCV1/{day}/{side}/w{width}/window/{idx:02d}"
            for row in g:
                row["window_id"]=win
            windows.append({"window_id":win,"day":day,"side":side,"width":width,"status":status(g[0]),
                            "marks":len(g),"start":g[0]["entry"],"end":g[-1]["entry"],
                            "duration":(g[-1]["nominal"]-g[0]["nominal"])/60,
                            "positions":[r["position"]["position_id"] if r["position"] else None for r in g],
                            "zone_ids":sorted({r["result"]["zone_id"] for r in g if r["result"] and r["result"].get("zone_id")})})
    if len(daily)!=len(dates)*4 or sum(w["marks"] for w in windows)!=len(rows):
        raise ValueError("opportunity grid partition differs")
    return rows,windows,zones


def payoff(frames):
    resolved=[x for x in frames if x["pnl"] is not None]
    vals=[x["pnl"] for x in resolved]
    wins=[v for v in vals if v>0]
    losses=[v for v in vals if v<0]
    num=len(vals)
    pos,neg=fsum(wins),-fsum(losses)
    win=mean(wins) if wins else None
    loss=mean(losses) if losses else None
    stops=[x for x in resolved if x["exit_reason"]=="stop_loss"]
    return {"positions":len(frames),"resolved":num,"unresolved":len(frames)-num,
            "assessment":dict(Counter(x["assessment_status"] for x in frames)),
            "known_net":fsum(vals),"expectancy":mean(vals) if vals else None,
            "wins":len(wins),"losses":len(losses),"zeros":num-len(wins)-len(losses),
            "mean_win":win,"mean_loss":loss,"win_rate":share(len(wins),num),
            "break_even_win_rate":-loss/(win-loss) if win and loss else None,"profit_factor":pos/neg if neg else None,
            "exit_counts":dict(Counter(x["exit_reason"] for x in resolved)),
            "payoff":dist(vals),"holding":dist([x["hold"] for x in resolved]),
            "credit":dist([x["credit"] for x in frames]),"return_on_risk":dist([x["net_risk_ratio"] for x in resolved]),
            "return_on_credit":dist([x["net_credit_ratio"] for x in resolved]),
            "contractual_risk":dist([x["max_risk"] for x in frames]),
            "planned_stop":dist([x["planned_stop"] for x in stops]),"actual_net_stop":dist([x["pnl"] for x in stops]),
            "actual_gross_stop":dist([-x["gross"] for x in stops]),
            "overshoot":dist([x["stop_overshoot"] for x in stops]),
            "overshoot_credit_ratio":dist([x["stop_overshoot_ratio"] for x in stops]),
            "overshoot_width_ratio":dist([x["stop_overshoot_width_ratio"] for x in stops]),
            "stop_overshoot_total":fsum(x["stop_overshoot"] for x in stops)}


def risk_summary(rows,scenario):
    out={}
    selected=[r for r in rows if r["position"]]
    frames={r["position"]["position_id"]:r["result"]["pricing"][scenario] for r in selected}
    for h in (*HORIZONS,"holding"):
        def path(r):
            return r["result"]["risk"].get(h) if h!="holding" else frames[r["position"]["position_id"]]["holding_market"]
        rs=[r for r in selected if path(r) and (h!="holding" or frames[r["position"]["position_id"]]["resolved"])]
        paths=[path(r) for r in rs]
        keys=("adverse_points","adverse_bp","favorable_points","terminal_adverse_points","range_points","duration",
              "short_clearance_points","consumption","max_consumption")
        out[h]={"supported":len(paths),"dates":len({r["day"] for r in rs}),
                **{k:dist([p[k] for p in paths]) for k in keys},
                "short_touch":count_by_date(rs,lambda r:int(path(r)["short_touch_at"] is not None)),
                "short_penetration":count_by_date(rs,lambda r:int(path(r)["short_cross_at"] is not None)),
                "long_penetration":count_by_date(rs,lambda r:int(path(r)["long_cross_at"] is not None)),
                "adverse_bp_average":count_by_date(rs,lambda r:path(r)["adverse_bp"]),
                "strict_exceedance":{k:{**count_by_date(rs,lambda r:int(path(r)["strict_exceedance"][k] is not None)),
                                         "time_from_entry_minutes":dist([(p["strict_exceedance"][k]-p["entry"])/60
                                           for p in paths if p["strict_exceedance"][k] is not None])}
                                     for k in next(iter(paths),{"strict_exceedance":{}})["strict_exceedance"]}}
    return out


def direction_summary(rows,scenario):
    def sc(r):
        return r["result"]["pricing"][scenario]
    records=[r for r in rows if r["result"] and sc(r)["resolved"]]
    support=[r for r in records if sc(r)["holding_market"]]
    outcome=Counter()
    triggers=Counter()
    move_bands=defaultdict(list)
    def comparison_data(key,events,pred):
        if not events:
            return {key:{"dates":0,"equal_date":None,"weighted":None,"supported":0}}
        return {key:count_by_date(events,lambda r:int(pred(sc(r))))}
    for r in records:
        f=sc(r)
        triggers[(f["exit_reason"],f["exit_strike_order"])]+=1
        h=f["holding_market"]
        if h:
            pnl=f["pnl"]
            outcome[(f["terminal_class"],"win" if pnl>0 else "loss" if pnl<0 else "zero")]+=1
            move_bands[str(max(x for x in (0,5,10,20,30,40) if x<=h["adverse_points"]))].append(r)
    adverse=[r for r in support if sc(r)["terminal_class"]=="adverse"]
    favorable=[r for r in support if sc(r)["terminal_class"]=="favorable"]
    stops=[r for r in support if sc(r)["exit_reason"]=="stop_loss"]
    return {"resolved":len(records),"market_supported":len(support),
            "terminal_payoff":{a+"|"+b:n for (a,b),n in sorted(outcome.items())},
            "exit_strike_order":{a+"|"+b:n for (a,b),n in sorted(triggers.items())},
            **comparison_data("positive_given_adverse_terminal",adverse,lambda f:f["pnl"]>0),
            **comparison_data("negative_given_favorable_terminal",favorable,lambda f:f["pnl"]<0),
            **comparison_data("stop_before_touch",stops,lambda f:f["exit_strike_order"]=="no_touch"),
            **comparison_data("positive_after_temporary_adverse",support,lambda f:f["pnl"]>0 and
                              f["holding_market"]["adverse_points"]>=10),
            "adverse_excursion_bands":{k:count_by_date(g,lambda r:int(sc(r)["pnl"]>0)) for k,g in move_bands.items()},
            "stop_buffer_consumption":dist([sc(r)["holding_market"]["max_consumption"] for r in stops])}


def key_context(r):
    x=r["context"]
    sign=lambda n:"unknown" if n is None else "negative" if n<0 else "positive" if n>0 else "zero"
    rng=x["range_15_bp"]
    move=x["put_adverse_30_bp"]
    return {"clock":label_segment(r["entry"]),"core":r["entry"]<39600,"period":chronology(r["day"]),"month":r["day"][:7],
            "VIX":vix_band(r["vix"]),"range15":"unknown" if rng is None else "lt10" if rng<10 else
            "10_to_lt20" if rng<20 else "ge20","OR_complete":x["or_complete"],"OR_state":x["or_state"] or "unknown",
            "displacement":"unknown" if move is None else "lt0" if move<0 else "0_to_lt10" if move<10 else
            "10_to_20" if move<=20 else "gt20",**{k:sign(x[k]) for k in
              ("vix_change","vwap_distance","add","add_change","tick","reported_gamma")}}


def snapshot(rows,scenario="baseline"):
    selected=[r for r in rows if r["position"]]
    def frame(r):
        return r["result"]["pricing"][scenario] if r["result"] else None
    assessed=[r for r in selected if frame(r)["resolved"]]
    f=[frame(r) for r in selected]
    return {"scheduled":len(rows),"selected":len(selected),"days":len({r["day"] for r in selected}),
            "feasible":count_by_date(rows,lambda r:int(bool(r["position"]))),
            "distance":dist([r["position"]["distance"] for r in selected]),
            "payoff":payoff(f),
            "favorable":count_by_date(assessed,lambda r:int(status(r,scenario)=="favorable")),
            "profitable":count_by_date(assessed,lambda r:int(frame(r)["pnl"]>0)),
            "payoff_rate":count_by_date(assessed,lambda r:frame(r)["pnl"]),
            "stop":count_by_date(assessed,lambda r:int(frame(r)["exit_reason"]=="stop_loss")),
            "risk30":count_by_date(selected,lambda r:r["result"]["risk"]["30"]["adverse_bp"]
                                    if r["result"]["risk"]["30"] else None),
            "cross30":count_by_date(selected,lambda r:int(r["result"]["risk"]["30"]["short_cross_at"] is not None)
                                     if r["result"]["risk"]["30"] else None)}


def availability(rows,wins,zones,dates):
    g=defaultdict(list)
    for r in rows:
        g[r["day"]].append(r)
    wf=[w for w in wins if w["status"]=="favorable"]
    return {"favorable_marks":sum(w["marks"] for w in wf),"favorable_dates":len({w["day"] for w in wf}),
            "favorable_windows":len(wf),"multi_mark_favorable_windows":sum(w["marks"]>1 for w in wf),
            "window_duration":dist([w["duration"] for w in wf]),
            "first_favorable_minute_after_open":dist([(min(w["start"] for w in wf if w["day"]==d)-34200)/60
                                  for d in sorted({w["day"] for w in wf})]),
            "first_favorable_by_clock":dict(Counter(label_segment(min(w["start"] for w in wf if w["day"]==d))
                                  for d in sorted({w["day"] for w in wf}))),
            "robust_marks":sum(z["marks"] for z in zones),
            "stable_robust_marks":sum(z["marks"] for z in zones if z["stable"]),
            "stable_robust_windows":sum(z["stable"] for z in zones),
            "stable_robust_dates":len({z["day"] for z in zones if z["stable"]}),
            "no_observed_favorable_dates":sum(all(status(r)!="favorable" for r in g[d]) for d in dates),
            "no_feasible_position_dates":sum(all(r["position"] is None for r in g[d]) for d in dates),
            "insufficient_assessment_dates":sum(any(r["position"] for r in g[d]) and
                        all(status(r) not in ("unfavorable","favorable") for r in g[d]) for d in dates)}


def compare_labels(rows,original,dates):
    results=[]
    for old_name in ("d10w10","d20w10","d10w5"):
        pairs=[]
        for r in rows:
            old=original[r["day"],r["entry"],r["side"],old_name]
            if old["spot"]!=r["spot"]:
                raise ValueError("old and new spot identities differ")
            prev=old["outcomes"]["baseline"]["status"]
            new=status(r)
            pair="|".join((prev,new)) if prev in ("favorable","unfavorable") and new in ("favorable","unfavorable") else (
                "new_infeasible" if new==NO_BAND else "missing_or_unresolved")
            pairs.append({"day":r["day"],"entry":r["entry"],"old":prev,"new":new,"category":pair})
        support=[r for r in pairs if "|" in r["category"]]
        results.append({"original":old_name,"categories":dict(Counter(r["category"] for r in pairs)),
                        "old_favorable_dates":len({r["day"] for r in pairs if r["old"]=="favorable"}),
                        "jointly_assessed":len(support),"joint_dates":len({r["day"] for r in support}),
                        "disagreement":count_by_date(support,lambda r:int(r["old"]!=r["new"]))})
    return results


def descriptors(rows,blocks):
    out={}
    for k in ("PUT_displacement","Call_Consolidation","Call_Consolidation_ADD"):
        if (k.startswith("PUT"))!=(rows[0]["side"]=="PUT"):
            continue
        reference=defaultdict(lambda:{True:[],False:[]})
        unknown=0
        classified={True:[],False:[]}
        for r in rows:
            flag=r["context"]["descriptors"][k]
            if flag is None:
                unknown+=1
                continue
            reference[r["day"],label_segment(r["entry"])][flag].append(r)
            classified[flag].append(r)
        def paired(get):
            dates=defaultdict(list)
            for (day,_),g in reference.items():
                groups=[[v for r in g[q] if (v:=get(r)) is not None] for q in (True,False)]
                if all(groups):
                    dates[day].append(mean(groups[0])-mean(groups[1]))
            return blocks.evaluate(dates)
        def metric(r,fn):
            return fn(r["result"]) if r["result"] else None
        out[k]={"unknown":unknown,"exposed":snapshot(classified[True]),"reference":snapshot(classified[False]),
                "paired_feasibility":paired(lambda r:int(bool(r["position"]))),
                "paired_distance":paired(lambda r:r["position"]["distance"] if r["position"] else None),
                "paired_favorable":paired(lambda r:int(status(r)=="favorable") if status(r) in
                                            ("favorable","unfavorable") else None),
                "paired_profitable":paired(lambda r:metric(r,lambda x:int(x["pricing"]["baseline"]["pnl"]>0)
                                           if x["pricing"]["baseline"]["resolved"] else None)),
                "paired_risk30":paired(lambda r:metric(r,lambda x:x["risk"]["30"]["adverse_points"] if x["risk"]["30"] else None)),
                "paired_stop":paired(lambda r:metric(r,lambda x:int(x["pricing"]["baseline"]["exit_reason"]=="stop_loss")
                                            if x["pricing"]["baseline"]["resolved"] else None)),
                "paired_pnl":paired(lambda r:metric(r,lambda x:x["pricing"]["baseline"]["pnl"]))}
    return out


def scenario_summary(rows,blocks):
    pair=[]
    for r in rows:
        if not r["result"]:
            continue
        a,b=(r["result"]["pricing"][s] for s in SCENARIOS)
        pair.append(pair_row(r["day"],r["entry"],r["position"]["spot"],a,b,r["position"]["distance"],
                             r["position"]["distance"],r["result"]["risk"].get("30"),r["result"]["risk"].get("30")))
    return pairs_summary(pair,blocks)


def change(a,b):
    return a-b if a is not None and b is not None else None


def pair_row(day,entry,spot,ref,new,ref_dist,new_dist,ref_risk,new_risk):
    d={k:change(new.get(k),ref.get(k)) for k in ("pnl","credit","max_risk","planned_target","planned_stop","hold",
                                                 "stop_overshoot","stop_overshoot_ratio","net_credit_ratio","net_risk_ratio")}
    d.update(distance=change(new_dist,ref_dist),
             risk_30_bp=change(new_risk["adverse_bp"] if new_risk else None,ref_risk["adverse_bp"] if ref_risk else None))
    def cross(r):
        if r is None:
            return None
        return int(r["short_strike_penetrated"] if "short_strike_penetrated" in r else r["short_cross_at"] is not None)
    d["short_cross_30"]=change(cross(new_risk),cross(ref_risk))
    d["stop_rate"]=int(new["exit_reason"]=="stop_loss")-int(ref["exit_reason"]=="stop_loss") if d["pnl"] is not None else None
    a,b=(r.get("exit_event") or {} for r in (ref,new))
    d["exit_seconds"]=change(b.get("exit_second"),a.get("exit_second")) if d["pnl"] is not None else None
    return {"day":day,"entry":entry,"spot":spot,"new_id":new.get("candidate_id"),"reference_id":ref.get("candidate_id"),
            "reference_status":ref["assessment_status"],"new_status":new["assessment_status"],
            "reference_exit":ref.get("exit_reason"),"new_exit":new.get("exit_reason"),
            "reference_pnl":ref.get("pnl"),"new_pnl":new.get("pnl"),"metrics":d}


def pairs_summary(pair, blocks):
    transitions={}
    supported=[r for r in pair if r["metrics"]["pnl"] is not None]
    for r in pair:
        k=(r["reference_exit"] or r["reference_status"])+" -> "+(r["new_exit"] or r["new_status"])
        g=transitions.setdefault(k,{"pairs":0,"jointly_resolved":0,"baseline_or_original_known":0,"alternate_known":0,"resolved_delta":0})
        g["pairs"]+=1
        g["baseline_or_original_known"]+=r["reference_pnl"] or 0
        g["alternate_known"]+=r["new_pnl"] or 0
        if r["metrics"]["pnl"] is not None:
            g["jointly_resolved"]+=1
            g["resolved_delta"]+=r["metrics"]["pnl"]
    estimates={}
    for k in pair[0]["metrics"] if pair else ():
        groups=defaultdict(list)
        for r in supported:
            if (v:=r["metrics"][k]) is not None:
                groups[r["day"]].append(v)
        estimates[k]=blocks.evaluate(groups)|{"pooled":dist([v for vs in groups.values() for v in vs])}
    return {"pairs":len(pair),"resolved_pairs":len(supported),"support_dates":len({r["day"] for r in supported}),
            "estimates":estimates,"exit_transitions":transitions}


def original_frame(r):
    a=r["admission"]
    e=r["outcome"]
    status="original_no_admission" if not a else "resolved" if r["resolved"] else r["unresolved_reason"]
    st=a["entry_credit_points"]*100 if a else None
    return {"assessment_status":status,"pnl":r["daily_pnl"] if r["resolved"] else None,
            "exit_reason":e["reason"] if e else None,"exit_event":e,
            "candidate_id":a["candidate_id"] if a else None,"credit":a["entry_credit_points"] if a else None,
            "max_risk":a["width"]*100-st if a else None,
            "planned_stop":st,"planned_target":.70*st if a else None,"hold":e["hold_minutes"] if e else None,
            "stop_overshoot":-e["gross_pnl_dollars"]-st if e and e["reason"]=="stop_loss" else None,
            "stop_overshoot_ratio":(-e["gross_pnl_dollars"]-st)/st if e and e["reason"]=="stop_loss" else None,
            "net_credit_ratio":e["return_on_credit"] if e else None,"net_risk_ratio":e["return_on_risk"] if e else None}


def drawdown(rows):
    peak=value=0
    max_drop=0
    unknown=0
    for r in rows:
        if r["daily_pnl"] is None:
            unknown+=1
            continue
        value+=r["daily_pnl"]
        peak=max(peak,value)
        max_drop=max(max_drop,peak-value)
    return {"known_only_drawdown":max_drop,"unknown_days":unknown,"known_pnl":value}


def fixed_replay(census,diag,results,old,dates,blocks):
    by={ (r["day"],r["entry"],r["side"],r["width"]):r for r in census}
    r3={(r["day"],r["entry"]):r for r in diag}
    raw=[]
    pairs=[]
    reports={}
    for book,config,scenario in product(BOOKS,("R3","P1","P2"),SCENARIOS):
        book_days=[]
        comps={"R1":[],"R2":[],"R3":[]}
        trades=[]
        for day in dates:
            time=old[day,book,"d10w10",scenario]["admission"]
            orig={n:old[day,book,s,scenario] for n,s in (("R1","d10w10"),("R2","d20w10"))}
            if any((x["admission"] is None)!=(time is None) or time and
                   (x["admission"]["entry"],x["admission"]["spot"])!=(time["entry"],time["spot"]) for x in orig.values()):
                raise ValueError("original fixed entries differ by spread")
            row={"book":book,"scenario":scenario,"configuration":config,"day":day,"entry":None,"spot":None,
                 "original_candidate_id":time["candidate_id"] if time else None,
                 "daily_pnl":0.0,"state":"original_no_admission","position_id":None}
            if time:
                at=time["entry"]
                c=r3[day,at] if config=="R3" else by[day,at,"PUT",10 if config=="P1" else 5]
                row.update(entry=at,spot=time["spot"],state=c["status"])
                p=c["position"]
                if p:
                    if (p["entry"],p["spot"],p["side"])!=(at,time["spot"],"PUT"):
                        raise ValueError("fixed admission replay attempted to substitute timestamp or spot")
                    outcome=results[p["position_id"]]["pricing"][scenario]
                    rk=results[p["position_id"]]["risk"]["30"]
                    row.update(state=outcome["assessment_status"],position_id=p["position_id"],
                               daily_pnl=outcome["pnl"] if outcome["assessment_status"]!="entry_ineligible" else 0.0)
                    trades.append(outcome)
                else:
                    outcome={"assessment_status":c["status"],"pnl":None}
                    rk=None
                    row["daily_pnl"]=0.0 if c["status"]==NO_BAND else None
                for n,x in orig.items():
                    z=pair_row(day,at,time["spot"],original_frame(x),outcome,x["strike_distance_points"],
                               p["distance"] if p else None,x["risk"].get("30"),rk)
                    comps[n].append(z)
                if config!="R3":
                    d=r3[day,at]["position"]
                    compare=results[d["position_id"]]["pricing"][scenario] if d else {"assessment_status":NO_BAND,"pnl":None}
                    ref_market=results[d["position_id"]]["risk"]["30"] if d else None
                    comps["R3"].append(pair_row(day,at,time["spot"],compare,outcome,d["distance"] if d else None,
                                                 p["distance"] if p else None,ref_market,rk))
            book_days.append(row)
        name="|".join((book,config,scenario))
        pairs.extend(r|{"group":name,"reference":n} for n,rr in comps.items() for r in rr)
        raw.extend(book_days)
        reports[name]={"schedule":len(dates),"original_admission":sum(r["entry"] is not None for r in book_days),
                       "constructed":sum(r["position_id"] is not None for r in book_days),
                       "day_states":dict(Counter(r["state"] for r in book_days)),"drawdown":drawdown(book_days),
                       "known_contribution_per_schedule":fsum(r["daily_pnl"] for r in book_days if r["daily_pnl"] is not None)/len(dates),
                       "month_known":{month:fsum(r["daily_pnl"] for r in book_days if r["day"][:7]==month and r["daily_pnl"] is not None)
                                      for month in sorted({d[:7] for d in dates})},
                       "period_known":{p:fsum(r["daily_pnl"] for r in book_days if chronology(r["day"])==p and r["daily_pnl"] is not None)
                                      for p in dict.fromkeys(map(chronology,dates))},
                       "returns":payoff(trades),"pairs":{n:pairs_summary(v,blocks) for n,v in comps.items() if v}}
    return raw,pairs,reports


def analyze(rows,windows,zones,labels,dates):
    blocks=BlockSummary(dates)
    old={(r["day"],r["entry"],r["side"],r["spread"]):r for r in labels.values()}
    summary={}
    all_strata=[]
    for s,w in product(("PUT","CALL"),(10,5)):
        rr=[r for r in rows if (r["side"],r["width"])==(s,w)]
        ww=[r for r in windows if (r["side"],r["width"])==(s,w)]
        zz=[r for r in zones if (r["side"],r["width"])==(s,w)]
        record={"availability":availability(rr,ww,zz,dates),"overlap":compare_labels(rr,old,dates),
                "descriptors":descriptors(rr,blocks),"price_pairs":scenario_summary(rr,blocks)}
        for scenario in SCENARIOS:
            record[scenario]=snapshot(rr,scenario)|{"market":risk_summary(rr,scenario),"movement":direction_summary(rr,scenario)}
        summary[f"{s}|{w}"]=record
        by=defaultdict(list)
        for r in rr:
            for name,g in key_context(r).items():
                by[name,g].append(r)
        for (n,g),rs in by.items():
            all_strata.append({"side":s,"width":w,"strata":n,"value":g,"baseline":snapshot(rs),
                               "conservative":snapshot(rs,"conservative"),"paired":scenario_summary(rs,blocks)
                               if n in ("month","period") else None})
    return summary,all_strata
