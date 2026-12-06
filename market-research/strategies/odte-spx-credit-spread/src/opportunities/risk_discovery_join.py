"""Guarded MR020 opportunity and risk correspondence using archived PCV2 outcomes."""

from collections import Counter, defaultdict
from itertools import product
from statistics import mean
import json

from displacement_market import dist
from displacement_source import keyed
from morning.replay import liquidation_time
from pattern_discovery.stats import BlockSummary, chronology
from phase1.pricing import git
from practical_analysis import count_by_date, payoff
from practical_selection import label_segment, pricing_settings, vix_band
from practical_source import committed_seed, market_profile, rows
from practical_valuation import equal
from realistic_exit.policy import adjust_debit
from risk_discovery_market import (BASE, HORIZONS, MARKET_CODE, PREREG, REL, REPO, SIDES, SIGN,
                                   authenticate, estimate, exposure, feature, match, path, write_run)
from run_mr013_market import artifact, digest
from unconstrained_source import REL as PC, verified as verify_parent, selection_guard, prior_payoff
from underlying_risk.source import file_blob, fingerprints, git_blob
from context_signals.source import market_inputs


def guard():
    n=REL+"/market-freeze.json"
    commit=git(REPO,"log","-1","--format=%H","--",n)
    if not commit or git(REPO,"merge-base",PREREG,commit)!=PREREG or git_blob(commit,n)!=file_blob(n):
        raise ValueError("commit the MR020 market freeze first")
    rec=json.loads(file_blob(n))
    root,m=authenticate(rec,"market")
    other,b=authenticate(rec["reproduction"],"market")
    findings=REL+"/market-findings.md"
    if root==other or m["outputs_sha256"]!=b["outputs_sha256"] or not m["market_only"] or not b["market_only"] or (
            m["code"]!=fingerprints(MARKET_CODE) or digest(file_blob(findings))!=rec["findings_sha256"] or
            git_blob(commit,findings)!=file_blob(findings) or
            any(digest(git_blob(commit,p))!=h for p,h in m["code"].items())):
        raise ValueError("market freeze mismatch")
    return root,m,commit


def ratio(a,b):
    return a/b if a is not None and b is not None and b>0 else None


def consume(h,p):
    if not h:return None
    d=p["distance"]
    s=SIGN[p["side"]]
    first={str(k):next((t for t,a,_ in h["steps"] if a/d>=k),None) for k in (.25,.5,.75,1)}
    return {"peak":h["adverse"]/d,"current":h["terminal"]/d,"clearance":d-h["adverse"],
            "long_cross":h["adverse"]>d+10,"touch":h["adverse"]>=d,"cross":h["adverse"]>d,"first":first,
            "first_touch":first["1"],"side_sign":s}


def risk_state(a,b):
    if a is None or b is None:return "D5"
    return "D4" if a and b else "D2" if a else "D1" if b else "D3"


def opp_state(a,b):
    if a is None or b is None:return "O05"
    return "O01" if a and b else "O02" if a else "O03" if b else "O04"


def grade(record,scenario,kind):
    c=record["pricing"][scenario]
    if kind=="robust":
        if not all(x["resolved"] for x in record["pricing"].values()):return None
        return record["class"] in ("stable_robust","isolated_robust","robust")
    if not c["resolved"]:return None
    return c["pnl"]>0 if kind=="profitable" else c["status"]=="favorable"


def cohort(rs):
    def val(r,s,k):
        c=r["result"]["pricing"][s]
        return k(c) if c["resolved"] else None
    return {"positions":len(rs),"dates":len({r["day"] for r in rs}),
            "distance":dist([r["position"]["distance"] for r in rs]),"buffer":dist([r["buffer"] for r in rs]),
            "adverse15":count_by_date(rs,lambda r:r["risk"]["15"]["adverse"] if r["risk"]["15"] else None),
            "cross15":count_by_date(rs,lambda r:int(r["consumption"]["15"]["cross"]) if r["consumption"]["15"] else None),
            "half15":count_by_date(rs,lambda r:int(r["consumption"]["15"]["peak"]>=.5) if r["consumption"]["15"] else None),
            **{s:payoff([r["result"]["pricing"][s] for r in rs])|{
                "equal_date_net":count_by_date(rs,lambda r:val(r,s,lambda x:x["pnl"])),
                "favorable":count_by_date(rs,lambda r:val(r,s,lambda x:int(x["status"]=="favorable"))),
                "profitable":count_by_date(rs,lambda r:val(r,s,lambda x:int(x["pnl"]>0))),
                "stop":count_by_date(rs,lambda r:val(r,s,lambda x:int(x["exit_reason"]=="stop_loss")))}
               for s in ("baseline","conservative")}}


def direction_pairs(by):
    out=[]
    for (d,t),bundle in sorted(by.items()):
        if set(bundle)!=set(SIDES):continue
        p,c=(bundle[s] for s in SIDES)
        if p["position"]["spot"]!=c["position"]["spot"]:raise ValueError("paired spots differ")
        h={}
        for n in ("15","30"):
            ap,bp=p["risk"][n],c["risk"][n]
            if not ap or not bp:
                h[n]=None
                continue
            rel1,rel2=p["consumption"][n]["peak"],c["consumption"][n]["peak"]
            a,b=ap["adverse"]-bp["adverse"],rel1-rel2
            side=lambda v,cut:"tie" if abs(v)<=cut else "PUT" if v<0 else "CALL"
            h[n]={"absolute":a,"relative":b,"absolute_lower":side(a,2),"relative_lower":side(b,.10),
                  "pair_adverse":[ap["adverse"],bp["adverse"]],"pair_peak":[rel1,rel2],
                  "touch":[p["consumption"][n]["touch"],c["consumption"][n]["touch"]],
                  "cross":[p["consumption"][n]["cross"],c["consumption"][n]["cross"]],
                  "first10":[ap["first"]["10"],bp["first"]["10"]],"relative_state":risk_state(rel1>=.5,rel2>=.5),
                  "absolute_state":risk_state(ap["adverse"]>10,bp["adverse"]>10)}
        out.append({"day":d,"entry":t,"segment":p["segment"],"horizons":h,"positions":[p["position"],c["position"]],
                    "context":p["feature"],"risk_state":h["15"]["relative_state"] if h["15"] else "D5",
                    "price_state":h["15"]["absolute_state"] if h["15"] else "D5",
                    "matrices":{s:{k:opp_state(grade(p["result"],s,k),grade(c["result"],s,k))
                        for k in ("favorable","profitable","robust")} for s in ("baseline","conservative")},
                    "net":{s:[r["result"]["pricing"][s]["pnl"] for r in (p,c)] for s in ("baseline","conservative")}})
    return out


def mark_stops(r,grid,marks,settings):
    out=[]
    for s,frame in r["result"]["pricing"].items():
        event=frame["exit_event"]
        if not event or not frame["resolved"]:continue
        if event["reason"] not in ("stop_loss","profit_target"):continue
        at=event["exit_second"]
        p=r["position"]
        found=[q for q in marks if q[0]==at]
        if len(found)!=1:raise ValueError("archived resolved exit mark lacks exact raw source")
        debit=adjust_debit(found[0][2],settings[s],10)
        if not equal(debit,event["debit_points"]):raise ValueError("archived exit debit differs")
        holding=frame["holding_market"]
        end=min(at+1800,liquidation_time(54000,10))
        post=path(grid,at,end,grid[at//300*300]["candle"]["spx"],r["side"]) if (
            grid.get(at//300*300,{}).get("candle") and end>at) else None
        track=[]
        for stamp,_,raw,_,_ in marks:
            if not p["entry"]<stamp<=at:continue
            bar=grid.get(stamp//300*300,{})
            spot=bar["candle"]["spx"] if bar.get("candle") and bar["at"]==stamp else None
            consumption=SIGN[r["side"]]*(spot-p["spot"])/p["distance"] if spot is not None else None
            track.append({"at":stamp,"clearance":p["distance"]*(1-consumption) if consumption is not None else None,
                          "consumption":consumption,"debit_buffer":2*frame["credit"]-adjust_debit(raw,settings[s],10)})
        out.append({"day":r["day"],"entry":r["entry"],"side":r["side"],"id":p["position_id"],"scenario":s,
                    "reason":event["reason"],"exit":at,"minutes":frame["hold"],"stop_reference":2*frame["credit"],
                    "raw_exit_debit":found[0][2],"adjusted_exit_debit":debit,"remaining_debit_buffer":2*frame["credit"]-debit,
                    "holding":holding,"post30":post,"overshoot":frame["stop_overshoot"],"overshoot_credit":frame["stop_overshoot_ratio"],
                    "rapid15":r["risk"]["15"]["adverse"]>10 if r["risk"]["15"] else None,"price_path":r["taxonomy"],
                    "vix":r["feature"]["vix_level"],"marks":track})
    return out


def context_contrasts(features,rt,dates):
    blocks=BlockSummary(dates)
    index={(f["day"],f["entry"]):f for f in features}
    sign=lambda x:(x>0)-(x<0) if x is not None else None
    def indicator(f,k):
        i=f["indicators"]
        if k=="VIX":return sign(i["vix"]["change_15m"])
        if k=="ADD":
            a,b=sign(i["add"]["change_15m"]),sign(f["returns"]["15"])
            return a*b if a and b else None
        if k=="TICK":
            p,n=i["tick"]["positive_fraction"],i["tick"]["negative_fraction"]
            return (1 if p>=.75 else -1 if n>=.75 else 0) if p is not None and n is not None else None
        return f["gamma"]["state"]
    out=[]
    for s,k in product(SIDES,("VIX","ADD","TICK","Gamma")):
        support=[f for f in features if rt[f["day"],f["entry"],s]["paths"]["15"]]
        a=[f for f in support if indicator(f,k)==1]
        b=[f for f in support if indicator(f,k)==-1]
        def same(f,g):
            x,y=f["location"],g["location"]
            u,v=(r["dynamics"][s]["displacement_30"] for r in (f,g))
            return None not in (x,y,u,v) and abs(x-y)<=.25 and abs(u-v)<=10
        groups=defaultdict(lambda:[[],[]])
        for i,ss in enumerate((a,b)):
            for f in ss:groups[f["day"]][i].append(rt[f["day"],f["entry"],s]["paths"]["15"]["adverse"])
        unadjusted=blocks.evaluate({d:[mean(x)-mean(y)] for d,(x,y) in groups.items() if x and y})
        pairs=match(a,b,[lambda x:x["ranges"]["15"],lambda x:x["ranges"]["30"]],same)
        out.append({"side":s,"context":k,"exposed":len(a),"reference":len(b),"raw":unadjusted,
                    "matched":estimate(pairs,rt,s,"15",blocks)})
    return out


def window_analysis(windows,old_cells,ft,selected,grid_by,dates):
    favorable=[w for w in windows if w["status"]=="favorable"]
    out=[]
    for w in favorable:
        d,t,s=w["day"],w["start"],w["side"]
        prev=old_cells.get((d,t-300,s))
        ref=selected.get((d,t-300,s))
        previous=ref["result"]["pricing"]["baseline"]["status"] if ref else prev["status"] if prev else None
        assessed=bool(ref and ref["result"]["pricing"]["baseline"]["resolved"])
        context={str(k):ft.get((d,t+k*60)) for k in (-15,-10,-5,0)}
        for k in (-15,-10,-5):
            when=t+k*60
            if context[str(k)] is None and when<36000:
                grid=grid_by[d]
                g=grid.get(when//300*300)
                if g and g["at"]==when and g["candle"]:
                    seen=[v["candle"] for v in grid.values() if v["candle"] and v["at"]<=when]
                    low=min(v["low"] for v in seen); high=max(v["high"] for v in seen)
                    sp=g["candle"]["spx"]
                    context[str(k)]={"entry":when,"spot":sp,"session_low":low,"session_high":high,
                                     "location":ratio(sp-low,high-low),"vwap_distance":
                                     ratio((sp-g["candle"]["vwap"])*10000,sp) if g["candle"]["vwap"] is not None else None,
                                     "ranges":{"15":None,"30":None},"pre_entry_only":True}
        r=selected[d,t,s]
        out.append({"day":d,"entry":t,"side":s,"window":w["window_id"],"end":w["end"],"members":w["members"],
                    "marks":w["marks"],"duration":w["duration"],"previous":previous,"left_censored":not assessed,
                    "buffer":r["buffer"],"segment":r["segment"],"history":context})
    summary=[]
    blocks=BlockSummary(dates)
    for s in SIDES:
        x=[q for q in out if q["side"]==s]
        a=[ft[q["day"],q["entry"]] for q in x if not q["left_censored"]]
        b=[r["feature"] for r in selected.values() if r["side"]==s and r["result"]["pricing"]["baseline"]["status"]=="unfavorable"]
        pairs=match(a,b,[lambda f:f["ranges"]["15"],lambda f:f["ranges"]["30"]])
        estimates={}
        for n,fn in (("location",lambda f:f["location"]),("adverse30",lambda f:f["dynamics"][s]["displacement_30"]),
                     ("velocity",lambda f:f["dynamics"][s]["recent_velocity"]),("vwap_distance",lambda f:f["vwap_distance"]),
                     ("range_expansion",lambda f:ratio(f["ranges"]["15"],f["prior15"])),
                     ("relative_buffer",None)):
            groups=defaultdict(list)
            for p in pairs:
                d,a0,b0=(p[k] for k in ("day","exposed","reference"))
                va,vb=(fn(ft[d,t]) if fn else selected[d,t,s]["buffer"] for t in (a0,b0))
                if va is not None and vb is not None:groups[d].append(va-vb)
            estimates[n]=blocks.evaluate(groups)
        summary.append({"side":s,"starts":len(x),"censored":sum(q["left_censored"] for q in x),
                        "matched":len(pairs),"references":len(b),"estimates":estimates})
    return out,summary


def run():
    a,m,freeze=guard()
    fs=rows(a,m,"causal.jsonl.gz")
    ft=keyed(fs,("day","entry"))
    rt=keyed(rows(a,m,"risk.jsonl.gz"),("day","entry","side"))
    s,sm,_=selection_guard()
    parent=json.loads(git_blob(BASE,PC+"/revaluation-receipt.json"))
    p,pm=verify_parent(parent,"revaluation")
    if m["dates"]!=pm["dates"] or sm["dates"]!=pm["dates"]:raise ValueError("PCV2 schedule differs")
    selected={}; bundles=defaultdict(dict); stops=[]
    old=keyed(rows(p,pm,"opportunity-cells.jsonl.gz"),("day","entry","side"))
    positions={x["position"]["position_id"]:x for x in rows(p,pm,"positions.jsonl.gz")}
    original_grid=rows(s,sm,"construction.jsonl.gz")
    _,phase,_=committed_seed(); settings=pricing_settings(phase)
    pr,prm,_=prior_payoff()
    old_marks={r["position_id"]:r["marks"] for r in rows(pr,prm,"model-valuation-paths.jsonl.gz")}
    new_marks={r["position_id"]:r["marks"] for r in rows(p,pm,"new-valuation-paths.jsonl.gz")}
    dates,audit=market_inputs()
    grid={d:market_profile(d,audit)[0] for d in dates}
    for e in original_grid:
        d,t,side,q=(e[k] for k in ("day","entry","side","position"))
        f=ft[d,t]
        if not q:continue
        v=positions[q["position_id"]]
        if v["position"]!=q or q["spot"]!=f["spot"] or q["width"]!=10 or old[d,t,side]["position_id"]!=q["position_id"]:
            raise ValueError("PCV2 identity differs")
        if any(x["candidate_id"]!=q["position_id"]+"/"+k or x["credit"]!=q[k+"_credit"] for k,x in v["pricing"].items()):
            raise ValueError("scenario identity differs")
        where=rt[d,t,side]; ps=where["paths"]
        r={"day":d,"entry":t,"side":side,"segment":f["segment"],"position":q,"result":v,
           "transition":e["transition"],"feature":f,"risk":ps,"taxonomy":where["taxonomy"],
           "buffer":ratio(q["distance"],f["ranges"]["30"]),"consumption":{h:consume(x,q) for h,x in ps.items()}}
        selected[d,t,side]=bundles[d,t][side]=r
        marks=old_marks[v["value_source_position"]] if v["value_source_position"] else new_marks[q["position_id"]]
        stops+=mark_stops(r,grid[d],marks,settings)
    windows=rows(p,pm,"opportunity-windows.jsonl.gz")
    zones=rows(p,pm,"robust-zones.jsonl.gz")
    if len(original_grid)!=7104 or len(selected)!=5195 or Counter(s for _,_,s in selected)!=Counter(PUT=2827,CALL=2368) or (
        Counter(w["side"] for w in windows if w["status"]=="favorable")!=Counter(PUT=433,CALL=515)):
        raise ValueError("PCV2 population counts differ")
    shared=direction_pairs(bundles)
    onsets,onset=window_analysis(windows,old,ft,selected,grid,dates)
    shape=defaultdict(list)
    for r in selected.values():
        q=r["position"]; f=r["feature"]; b=r["buffer"]
        for k,v in (("all","all"),("path",r["taxonomy"]),("relative","unknown" if b is None else "lt1" if b<1 else "1to2" if b<2 else "ge2"),
             ("distance","below30" if q["distance"]<30 else "at_least30"),
             ("range", "unknown" if f["ranges"]["30"] is None else str(int(f["ranges"]["30"]//10)*10)),
             ("absolute_distance",str(int(q["distance"]//10)*10)),("construction",r["transition"]),
             ("VIX",vix_band(f["vix_level"])),("OR",f["or_state"] if f["opening"] else "unknown"),
             ("VWAP","unknown" if f["vwap_distance"] is None else str((f["vwap_distance"]>0)-(f["vwap_distance"]<0))),
             ("clock",r["segment"]),("core",f["core"]),("period",chronology(r["day"]))):
            shape[r["side"],k,v].append(r)
    cohorts=[{"side":s,"stratum":k,"value":v,**cohort(g)} for (s,k,v),g in shape.items()]
    daily=[]
    for d in dates:
        ww=[w for w in windows if w["day"]==d and w["status"]=="favorable"]
        zz=[w for w in zones if w["day"]==d and w["stable"]]
        ss=[r for r in shared if r["day"]==d]
        groups={s:[w for w in ww if w["side"]==s] for s in SIDES}
        all_assessed=[r for (day,_,_),r in selected.items() if day==d and r["result"]["pricing"]["baseline"]["resolved"]]
        daily.append({"day":d,"put":bool(groups["PUT"]),"call":bool(groups["CALL"]),"either":bool(ww),
                      "both":all(groups.values()),"simultaneous":any(r["matrices"]["baseline"]["favorable"]=="O01" for r in ss),
                      "multi":any(w["marks"]>1 for w in ww),"stable":bool(zz),"insufficient":not all_assessed,
                      "window_counts":{s:len(v) for s,v in groups.items()},"first":{s:min((q["start"] for q in v),default=None)
                       for s,v in groups.items()},"longest":max((q["duration"] for q in ww),default=None),
                      "earliest_stable":min((z["start"] for z in zz),default=None),
                      "core_windows":sum(w["start"]<39600 for w in ww),
                      "construction_gaps":sum(x["day"]==d and not x["position"] for x in original_grid)})
    primary=json.loads(artifact(a,m,"primary.json"))
    contrasts=[]
    original_pairs=rows(a,m,"pairs.jsonl.gz")
    blocks=BlockSummary(dates)
    for q in primary:
        s,c=q["side"],q["contrast"]
        g={v:[r for r in selected.values() if r["side"]==s and exposure(r["feature"],s,c) is v] for v in (True,False)}
        favorable_marks=[r for r in selected.values() if r["side"]==s and grade(r["result"],"baseline","favorable")]
        recovered=[r for r in g[True] if grade(r["result"],"baseline","favorable")]
        capture={(r["day"],r["entry"]) for r in recovered}
        contrast=q["contrast"]
        comparisons={}
        for scenario in ("baseline","conservative"):
            metrics=defaultdict(lambda:defaultdict(list))
            for item in original_pairs:
                if (item["side"],item["contrast"])!=(s,c):continue
                d,x,y=(item[k] for k in ("day","exposed","reference"))
                xa,ya=selected.get((d,x,s)),selected.get((d,y,s))
                if not xa or not ya:continue
                one,two=(r["result"]["pricing"][scenario] for r in (xa,ya))
                if not one["resolved"] or not two["resolved"]:continue
                vals={"net":one["pnl"]-two["pnl"],
                      "stop":int(one["exit_reason"]=="stop_loss")-int(two["exit_reason"]=="stop_loss"),
                      "favorable":int(one["status"]=="favorable")-int(two["status"]=="favorable"),
                      "profitable":int(one["pnl"]>0)-int(two["pnl"]>0),
                      "distance":xa["position"]["distance"]-ya["position"]["distance"]}
                for k,z in vals.items():metrics[k][d].append(z)
            comparisons[scenario]={k:blocks.evaluate(v)|{"pairs":sum(map(len,v.values()))} for k,v in metrics.items()}
        contrasts.append({"side":s,"contrast":contrast,"exposed":cohort(g[True]),"reference":cohort(g[False]),
                         "matched_market_pass":q["passes"],"matched_options":comparisons,"favorable_marks":len(recovered),
                         "recall":ratio(len(recovered),len(favorable_marks)),"dates":len({d for d,_ in capture}),
                         "windows":sum(w["side"]==s and w["status"]=="favorable" and
                                       any((w["day"],t) in capture for t in w["members"]) for w in windows),
                         "stable":sum(z["side"]==s and z["stable"] and any(z["day"]==d and z["start"]<=t<=z["end"]
                                       for d,t in capture) for z in zones),
                         "schedule_exposed":sum(exposure(x,s,c) is True for x in fs),
                         "schedule_unknown":sum(exposure(x,s,c) is None for x in fs)})
    fixed=rows(p,pm,"fixed-replay.jsonl.gz")
    if len(fixed)!=888:raise ValueError("frozen admission reference coverage differs")
    fixed_diagnostic=[x|{"risk":rt[x["day"],x["entry"],"PUT"]["paths"]["15"] if x["entry"] else None} for x in fixed]
    state={}
    for name,key in (("relative",lambda r:r["risk_state"]),("price",lambda r:r["price_state"]),
                     ("favorable",lambda r:r["matrices"]["baseline"]["favorable"]),
                     ("profitable",lambda r:r["matrices"]["baseline"]["profitable"]),
                     ("robust",lambda r:r["matrices"]["baseline"]["robust"])):
        state[name]={k:count_by_date(shared,lambda r:int(key(r)==k)) for k in sorted({key(r) for r in shared})}
    side_summaries={}
    for h in ("15","30"):
        valid=[r for r in shared if r["horizons"][h]]
        side_summaries[h]={"absolute":dist([r["horizons"][h]["absolute"] for r in valid]),
                           "relative":dist([r["horizons"][h]["relative"] for r in valid]),
                           "lower_side":dict(Counter(r["horizons"][h]["absolute_lower"] for r in valid)),
                           "relative_lower_side":dict(Counter(r["horizons"][h]["relative_lower"] for r in valid)),
                           "agree":count_by_date(valid,lambda r:int(r["horizons"][h]["absolute_lower"]==
                                                                  r["horizons"][h]["relative_lower"]))}
    precursors=[]
    for type_ in ("risk_state","price_state"):
        for key in ("D1","D2","D3","D4","D5"):
            z=[r for r in shared if r[type_]==key]
            fns={"location":lambda f:f["location"],"return15":lambda f:f["returns"]["15"],
                 "return30":lambda f:f["returns"]["30"],"range15":lambda f:f["ranges"]["15"],
                 "range30":lambda f:f["ranges"]["30"],"vwap_distance":lambda f:f["vwap_distance"],
                 "velocity":lambda f:f["dynamics"]["CALL"]["recent_velocity"],
                 "efficiency":lambda f:f["dynamics"]["CALL"]["efficiency"],
                 "range_expansion":lambda f:ratio(f["ranges"]["15"],f["prior15"]),
                 "VIX":lambda f:f["vix_level"],"ADD":lambda f:f["add"],"TICK":lambda f:f["tick"],
                 "Gamma":lambda f:f["gamma"]["state"]}
            precursors.append({"type":type_,"state":key,"marks":len(z),"dates":len({r["day"] for r in z}),
                               "context":{n:count_by_date(z,lambda r:fn(r["context"])) for n,fn in fns.items()},
                               "or":dict(Counter(r["context"]["or_state"] for r in z))})
    end={}
    for s,q in product(SIDES,("baseline","conservative")):
        a0=[r for r in stops if (r["side"],r["scenario"],r["reason"])==(s,q,"stop_loss")]
        end[s+"|"+q]={"stops":len(a0),"hold":dist([r["minutes"] for r in a0]),
                      "clearance":dist([r["holding"]["short_clearance_points"] for r in a0 if r["holding"]]),
                      "peak_consumption":dist([r["holding"]["max_consumption"] for r in a0 if r["holding"]]),
                      "overshoot":dist([r["overshoot"] for r in a0]),
                      "rapid":sum(r["rapid15"] is True for r in a0),"slow":sum(r["rapid15"] is False for r in a0),
                      "post_support":sum(r["post30"] is not None for r in a0)}
    from risk_discovery_atlas import render, cases
    examples=cases(list(selected.values()),list(rt.values()),shared,onsets,contrasts)
    tables={"cohorts.json":cohorts,"correspondence.json":contrasts,"context.json":context_contrasts(fs,rt,dates),
            "onset.json":onset,"direction-summary.json":side_summaries,"state-matrices.json":state,"stops.json":end,
            "daily-summary.json":{k:sum(r[k] for r in daily) for k in ("put","call","either","both","simultaneous","multi","stable","insufficient")},
            "cases.json":examples,"direction-precursors.json":precursors}
    return write_run("joined",{"dates":dates,"freeze":freeze,"market_hashes":m["outputs_sha256"],"parent":parent["manifest_sha256"],
              "construction":len(original_grid),"positions":len(selected),"shared":len(shared),"windows":len(onsets),
              "code":fingerprints(("risk_discovery_join.py","risk_discovery_atlas.py","risk_discovery_market.py"))},
              tables,{"position-linkage.jsonl.gz":({k:v for k,v in r.items() if k not in ("risk","feature")} for r in selected.values()),
                      "same-time.jsonl.gz":shared,"daily.jsonl.gz":daily,"window-onsets.jsonl.gz":onsets,
                      "stop-buffer.jsonl.gz":stops,"frozen-admissions.jsonl.gz":fixed_diagnostic},
              lambda root:render(root,dates,fs,rt,selected,shared,grid,windows,zones,examples))


if __name__=="__main__":run()
