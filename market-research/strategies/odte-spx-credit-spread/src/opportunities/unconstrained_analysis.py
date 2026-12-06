"""Opportunity populations, date-weighted comparisons and frozen-entry replay."""

from collections import Counter, defaultdict
from itertools import product
from math import fsum
from statistics import StatisticsError, correlation, mean

from chronological_source import BOOKS, SCENARIOS
from displacement_market import dist
from pattern_discovery.stats import chronology
from practical_analysis import (availability, contiguous, count_by_date, direction_summary, drawdown, key_context,
                                original_frame, pair_row, pairs_summary, payoff, risk_summary, scenario_summary,
                                snapshot, status)
from practical_selection import NO_BAND, label_segment
from practical_valuation import equal


def windows_for(cells):
    daily=defaultdict(list)
    for r in cells:
        daily[r["day"],r["side"]].append(r)
    windows=[]
    zones=[]
    for (day,side),sample in daily.items():
        prefix=f"MR019-S01/PCV2/{day}/{side}/w10"
        for i,g in enumerate(contiguous([r for r in sample if r["result"] and r["result"]["class"]=="robust"],
                                          lambda _:True),1):
            zid=f"{prefix}/robust/{i:02d}"
            for row in g:
                row["result"].update(zone_id=zid,**{"class":"stable_robust" if len(g)>1 else "isolated_robust"})
            zones.append({"zone_id":zid,"day":day,"side":side,"width":10,"start":g[0]["entry"],"end":g[-1]["entry"],
                          "marks":len(g),"stable":len(g)>1,"members":[r["position"]["position_id"] for r in g]})
        for i,g in enumerate(contiguous(sample,status),1):
            wid=f"{prefix}/window/{i:02d}"
            for row in g:
                row["window_id"]=wid
            windows.append({"window_id":wid,"day":day,"side":side,"width":10,"status":status(g[0]),
                            "start":g[0]["entry"],"end":g[-1]["entry"],"marks":len(g),
                            "duration":(g[-1]["nominal"]-g[0]["nominal"])/60,
                            "members":[r["entry"] for r in g]})
    if sum(w["marks"] for w in windows)!=len(cells):
        raise ValueError("PCV2 window coverage differs")
    return windows,zones


def opp_transition(rows,older,windows,old_windows):
    transitions=[]
    inputs={"old":defaultdict(list),"new":defaultdict(list)}
    for key,tape in (("old",old_windows),("new",windows)):
        for r in tape:
            if r["status"]=="favorable":
                inputs[key][r["day"]].append(r)
    forward={}
    backward=defaultdict(list)
    for day,ww in sorted(inputs["new"].items()):
        for a in ww:
            linked=[b["window_id"] for b in inputs["old"].get(day,[]) if a["start"]<=b["end"] and b["start"]<=a["end"]]
            forward[a["window_id"]]=linked
            for bid in linked:
                backward[bid].append(a["window_id"])
    assessed={"favorable","unfavorable"}
    for r in rows:
        old=r["previous_result"]
        new=status(r)
        previous=status(r|{"position":r["pcv1"],"result":old,"status":r["pcv1_status"]})
        if old and older[r["day"],r["entry"],r["side"]]["position_id"]!=old["position"]["position_id"]:
            raise ValueError("PCV1 opportunity ID differs")
        label=(f"{previous}|{new}" if previous in assessed and new in assessed else
               "newly_feasible_"+new if previous==NO_BAND and new in assessed else
               "both_infeasible" if previous==new==NO_BAND else "missing_or_unresolved")
        transitions.append({"day":r["day"],"entry":r["entry"],"side":r["side"],"old":previous,"new":new,"class":label})
    joint=[r for r in transitions if r["old"] in assessed and r["new"] in assessed]
    counts=Counter(r["class"] for r in transitions)
    return {"counts":dict(counts),"equal_date":{k:count_by_date(transitions,lambda r:int(r["class"]==k))
                                               for k in counts},
            "joint_disagreement":count_by_date(joint,lambda r:int(r["new"]!=r["old"])),
            "gained_days":sorted(inputs["new"].keys()-inputs["old"].keys()),
            "lost_days":sorted(inputs["old"].keys()-inputs["new"].keys()),
            "connected_windows":{k:v for k,v in forward.items() if len(v)>1},
            "fragmented_windows":{k:v for k,v in sorted(backward.items()) if len(v)>1},
            "old_favorable_windows":sum(map(len,inputs["old"].values()))},transitions


def group_label(r):
    p=r["position"]
    return "unavailable" if not p else "below30" if p["distance"]<30 else "at_least30"


def relative_label(value):
    return "unknown" if value is None else "lt1" if value<1 else "1_to_lt2" if value<2 else "ge2"


def contemporary_metrics(group,scenario):
    selected=[r for r in group if r["position"]]
    market=[r for r in selected if r["result"]["risk"]["30"]]
    values=[(r["vix"],r["position"]["distance"]) for r in selected]
    try:
        vix_distance=correlation(*map(list,zip(*values))) if len(values)>2 else None
    except StatisticsError:
        vix_distance=None
    risk=lambda r:r["result"]["risk"]["30"]["adverse_points"]
    return snapshot(group,scenario)|{"pcv1_feasible":sum(r["pcv1"] is not None for r in group),
                "transitions":dict(Counter(r["transition"] for r in group)),
                "fixed30_adverse_points":count_by_date(market,risk),
                "relative_buffer":dist([r["context"].get("relative_buffer") for r in selected]),
                "expected_move_buffer":dist([r["context"].get("expected_move_buffer") for r in selected]),
                "under30":sum(r["position"]["distance"]<30 for r in selected),
                "above50":sum(r["position"]["distance"]>50 for r in selected),
                "vix_distance_pearson":vix_distance,
                "trailing30":dist([r["context"]["range30"] for r in selected]),
                "expiry_minutes":dist([r["context"]["remaining_expiry_minutes"] for r in selected])}


def subgroup(rows,intervals):
    layers=defaultdict(list)
    for r in rows:
        x=r["context"]
        layers["all","all"].append(r)
        layers["transition",r["transition"]].append(r)
        layers["distance",group_label(r)].append(r)
        if r["position"]:
            layers["relative",relative_label(x.get("relative_buffer"))].append(r)
        for label,value in key_context(r).items():
            if label in ("clock","core","period","month","VIX","OR_complete"):
                layers[label,value].append(r)
    records=[]
    for (level,k),sample in layers.items():
        paired=scenario_summary(sample,intervals) if level in ("all","transition","period","month","distance") else None
        results={}
        for s in SCENARIOS:
            v=contemporary_metrics(sample,s)
            if level in ("all","transition","distance"):
                v["movement"]=direction_summary(sample,s)
                v["risk"]=risk_summary(sample,s)
            results[s]=v
        records.append({"level":level,"group":k,**results,"scenario_pair":paired})
    return records


def descriptor_results(rows,blocks):
    out=[]
    side=rows[0]["side"]
    for label in ("PUT_displacement","Call_Consolidation","Call_Consolidation_ADD"):
        if label.startswith("PUT")!=(side=="PUT"):
            continue
        for g in ("all","G01","G02","G03"):
            sample=[r for r in rows if g=="all" or g==r["transition"]]
            for s in SCENARIOS:
                buckets=defaultdict(lambda:[[],[]])
                known=[r for r in sample if r["context"]["descriptors"][label] is not None]
                for r in known:
                    buckets[r["day"],label_segment(r["entry"])][int(not r["context"]["descriptors"][label])].append(r)
                def effect(fn):
                    by=defaultdict(list)
                    stat=0
                    for (d,_),(a,b) in buckets.items():
                        first=[v for r in a if (v:=fn(r)) is not None]
                        second=[v for r in b if (v:=fn(r)) is not None]
                        if first and second:
                            by[d].append(mean(first)-mean(second))
                            stat+=1
                    return blocks.evaluate(by)|{"supported_date_clock_groups":stat}
                def val(r,k):
                    return r["result"]["pricing"][s][k] if r["result"] and r["result"]["pricing"][s]["resolved"] else None
                out.append({"side":side,"descriptor":label,"scope":g,"scenario":s,"unknown":len(sample)-len(known),
                            "exposed":sum(r["context"]["descriptors"][label] for r in known),
                            "feasible":effect(lambda r:int(bool(r["position"]))),
                            "distance":effect(lambda r:r["position"]["distance"] if r["position"] else None),
                            "favorable":effect(lambda r:int(val(r,"status")=="favorable") if val(r,"status") else None),
                            "adverse_30_points":effect(lambda r:r["result"]["risk"]["30"]["adverse_points"]
                                                      if r["result"] and r["result"]["risk"]["30"] else None),
                            "net":effect(lambda r:val(r,"pnl")),
                            "stop":effect(lambda r:int(val(r,"exit_reason")=="stop_loss") if val(r,"exit_reason") else None)})
    return out


def comparison(day,r,reference,alternate,old_out,new_out):
    old_p,new_p=(v["position"] if v else None for v in (old_out,new_out))
    def risk(v):
        return v["risk"].get("30") if v else None
    row=pair_row(day,r["entry"],r["spot"],reference,alternate,
                 old_p["distance"] if old_p else None,new_p["distance"] if new_p else None,risk(old_out),risk(new_out))
    if old_p and new_p:
        row["metrics"]["deviation_change"]=(new_p["credit_deviation"]-old_p["credit_deviation"]
                                            if old_p["credit_deviation"] is not None else None)
        if row["metrics"]["risk_30_bp"] not in (None,0):
            raise ValueError("absolute SPX path differs on same market timestamp")
    else:
        row["metrics"]["deviation_change"]=None
    return row|{"transition":r["transition"]}


def absent(status):
    return {"assessment_status":status,"pnl":None}


def candidate_pairs(rows,blocks):
    tape=[]
    for r in rows:
        previous,new=r["previous_result"],r["result"]
        for s in SCENARIOS:
            a=previous["pricing"][s] if previous else absent(r["pcv1_status"])
            b=new["pricing"][s] if new else absent(r["status"])
            tape.append(comparison(r["day"],r,a,b,previous,new)|{"side":r["side"],"scenario":s})
    out=[]
    for side,s,group in product(("PUT","CALL"),SCENARIOS,("all","G01","G02","G03","joint_feasible")):
        p=[r for r in tape if (r["side"],r["scenario"])==(side,s) and
           (group=="all" or r["transition"]==group or group=="joint_feasible" and r["transition"] in ("G01","G02"))]
        out.append({"side":side,"scenario":s,"group":group,**pairs_summary(p,blocks)})
    return tape,out


def contractual(frame,pnl,scenario):
    if pnl is not None:
        return pnl,pnl
    credit,risk=frame.get("credit"),frame.get("max_risk")
    fee=2 if scenario=="baseline" else 4
    return (-risk-fee,credit*100-fee) if credit is not None and risk is not None and credit>0 else (None,None)


def difference_bounds(new_low,new_high,old_low,old_high,identical):
    if identical:
        return 0.0,0.0
    return (new_low-old_high if new_low is not None and old_high is not None else None,
            new_high-old_low if new_high is not None and old_low is not None else None)


def schedule_payoff(state,frame):
    if state in (NO_BAND,"entry_ineligible","original_no_admission"):
        return 0.0
    return frame["pnl"]


def schedule_compare(records,blocks):
    known=[r for r in records if r["new_daily"] is not None and r["reference_daily"] is not None]
    delta=lambda r:(r["new_daily"] or 0)-(r["reference_daily"] or 0)
    parts=defaultdict(list)
    for v in records:
        parts[v["category"]].append(v)
    combined=fsum(map(delta,records))
    def sums(rs):
        return {"days":len(rs),"known_new":fsum(r["new_daily"] for r in rs if r["new_daily"] is not None),
                "known_reference":fsum(r["reference_daily"] for r in rs if r["reference_daily"] is not None),
                "known_difference":fsum(map(delta,rs))}
    decomposition={k:sums(v) for k,v in parts.items()}
    if not equal(combined,fsum(v["known_difference"] for v in decomposition.values())):
        raise ValueError("schedule decomposition does not reconcile")
    bound=all(None not in (r["floor"],r["ceiling"]) for r in records)
    return {"known_difference":combined,"known_daily_contribution":combined/len(records),
            "bounded_difference":[fsum(r[k] for r in records) for k in ("floor","ceiling")] if bound else None,
            "partitions":decomposition,"complete_days":len(known),
            "complete_case_daily":blocks.evaluate({r["day"]:[delta(r)] for r in known}),
            "period":{p:sums([r for r in records if chronology(r["day"])==p])
                      for p in dict.fromkeys(chronology(r["day"]) for r in records)},
            "month":{m:sums([r for r in records if r["day"].startswith(m)])
                     for m in sorted({r["day"][:7] for r in records})},
            "leave_one_month_out":{m:combined-fsum(delta(r) for r in records if r["day"].startswith(m))
                                   for m in sorted({r["day"][:7] for r in records})},
            "leave_one_date_out":{r["day"]:combined-delta(r) for r in records}}


def replay(cells,parent_fixed,books,parent_values,dates,blocks):
    by={(r["day"],r["entry"]):r for r in cells if r["side"]=="PUT"}
    tapes=[]
    all_pairs=[]
    summaries={}
    for book,s in product(BOOKS,SCENARIOS):
        ledger=[]
        diagnostic=defaultdict(list)
        for d in dates:
            a=books[d,book,"d10w10",s]["admission"]
            r=by[d,a["entry"]] if a else None
            if a and a["spot"]!=r["spot"]:
                raise ValueError("frozen replay entry spot changed")
            nv=r["result"] if r else None
            state=(nv["pricing"][s]["assessment_status"] if nv else r["status"] if r else "original_no_admission")
            alternate=nv["pricing"][s] if nv else absent(state)
            net=schedule_payoff(state,alternate)
            flo,cei=contractual(alternate,net,s)
            current={"day":d,"book":book,"scenario":s,"entry":a["entry"] if a else None,"state":state,
                     "original_candidate_id":a["candidate_id"] if a else None,
                     "position_id":nv["position"]["position_id"] if nv else None,
                     "daily_pnl":net,"pnl_floor":flo,"pnl_ceiling":cei,"transition":r["transition"] if r else None,
                     "frame":alternate if nv else None}
            for ref in ("R1","R2","R3","P1"):
                if ref in ("R1","R2"):
                    rr=books[d,book,"d10w10" if ref=="R1" else "d20w10",s]
                    t=rr["admission"]
                    if (t["entry"] if t else None)!=current["entry"] or t and a["spot"]!=t["spot"]:
                        raise ValueError("MR017 reference admission differs")
                    old_frame=original_frame(rr)
                    prior_daily=rr["daily_pnl"]
                    old_distance=rr["strike_distance_points"]
                    old_risk=rr["risk"].get("30")
                    ov=None
                else:
                    rr=parent_fixed[d,book,ref,s]
                    if rr["entry"]!=current["entry"]:
                        raise ValueError("MR019 reference admission differs")
                    ov=parent_values[rr["position_id"]] if rr["position_id"] else None
                    old_frame=ov["pricing"][s] if ov else absent(rr["state"])
                    prior_daily=rr["daily_pnl"]
                    old_distance=ov["position"]["distance"] if ov else None
                    old_risk=ov["risk"]["30"] if ov else None
                lo,hi=contractual(old_frame,prior_daily,s)
                if not a:
                    category="neither_admits"
                elif net is None or prior_daily is None:
                    category="unsupported_or_unresolved"
                elif not nv and (not ov if ref in ("R3","P1") else False):
                    category="neither_admits"
                else:
                    category=r["transition"]
                p=pair_row(d,current["entry"],r["spot"] if r else None,old_frame,alternate,old_distance,
                           nv["position"]["distance"] if nv else None,old_risk,nv["risk"]["30"] if nv else None)
                p["metrics"]["deviation_change"]=(nv["position"]["credit_deviation"]-ov["position"]["credit_deviation"]
                                                  if nv and ov and ref=="P1" else None)
                identical_path=(ref=="P1" and nv is not None and ov is not None and r["transition"]=="G01"
                                and alternate.get("reused_candidate_id")==old_frame["candidate_id"])
                lower,upper=difference_bounds(flo,cei,lo,hi,identical_path)
                p.update(book=book,scenario=s,reference=ref,category=category,transition=current["transition"],
                         new_daily=net,reference_daily=prior_daily,floor=lower,ceiling=upper)
                diagnostic[ref].append(p)
            ledger.append(current)
        trades=[r["frame"] for r in ledger if r["frame"]]
        tapes+=ledger
        all_pairs.extend(p for ref in diagnostic.values() for p in ref)
        pn=[r for r in ledger if r["daily_pnl"] is not None]
        groups={}
        for g in ("G01","G02","G03"):
            rows=[r for r in ledger if r["transition"]==g]
            groups[g]=payoff([r["frame"] for r in rows if r["frame"]])|{
                "risk_30_points":dist([by[r["day"],r["entry"]]["result"]["risk"]["30"]["adverse_points"]
                 for r in rows if r["position_id"] and by[r["day"],r["entry"]]["result"]["risk"]["30"]])}
        summaries[book+"|"+s]={"scheduled":len(ledger),"admissions":sum(r["entry"] is not None for r in ledger),
            "constructed":len(trades),"states":dict(Counter(r["state"] for r in ledger)),
            "performance":payoff(trades),"drawdown":drawdown(ledger),"transitions":groups,
            "known_contribution_per_scheduled":fsum(r["daily_pnl"] for r in pn)/len(ledger),
            "schedule_bounds":[fsum(r[edge] for r in ledger) for edge in ("pnl_floor","pnl_ceiling")]
                 if all(r["pnl_floor"] is not None and r["pnl_ceiling"] is not None for r in ledger) else None,
            "distance":dist([by[r["day"],r["entry"]]["position"]["distance"] for r in ledger if r["position_id"]]),
            "comparisons":{k:{"exact":pairs_summary([r for r in v if r["entry"] is not None],blocks),
                              "changed_exact":pairs_summary([r for r in v if r["transition"]=="G02"],blocks),
                              "schedule":schedule_compare(v,blocks)} for k,v in diagnostic.items()}}
    return tapes,all_pairs,summaries


def summarize(cells,older,windows,old_windows,zones,dates,blocks,cfg):
    opportunity={}
    transitions=[]
    strata=[]
    descriptors=[]
    gate={}
    threshold=cfg["minimum_foundation"]
    for side in ("PUT","CALL"):
        r=[r for r in cells if r["side"]==side]
        ww=[w for w in windows if w["side"]==side]
        zz=[w for w in zones if w["side"]==side]
        before=[w for w in old_windows if w["side"]==side]
        turnover,tape=opp_transition(r,older,ww,before)
        transitions+=tape
        opportunity[side]=availability(r,ww,zz,dates)|{"overlap":turnover}
        strata.extend(d|{"side":side} for d in subgroup(r,blocks))
        descriptors+=descriptor_results(r,blocks)
        base=next(x["baseline"] for x in strata if x["side"]==side and x["level"]=="all")
        gate[side]={"construction":base["selected"]/len(r)>=threshold["feasible_mark_share"],
                    "dates":base["days"]>=threshold["session_support"],
                    "assessment":base["payoff"]["resolved"]/base["selected"]>=threshold["resolved_share"]}
    return opportunity,transitions,strata,descriptors,gate
