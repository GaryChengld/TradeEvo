"""MR022 archived PCV2 correspondence and hindsight mechanism diagnostics."""
from collections import Counter, defaultdict
from html import escape
from math import fsum
from statistics import mean
import json

from context_signals.source import market_inputs
from displacement_market import dist
from displacement_source import keyed
from location_admission import (MARKET_REL, MARKET_ROOT, PC_REL, ROOT as MR021_ROOT, REL as MR021_REL,
                                SIDES, frozen as mr021_frozen, run_manifest, sources as parent_sources)
from location_analysis import linked, opportunity_tape
from location_metrics import diff, path_summary, share, validate_lifecycle
from momentum_market import HYPOTHESES, ROOT, exposure, guard, horizon_stats, match, parent_receipt, publish
from pattern_discovery.stats import BlockSummary, chronology
from practical_source import market_profile, rows
from run_mr013_market import artifact
from unconstrained_source import verified
from underlying_risk.source import fingerprints

SCENARIOS=("baseline","conservative")
MOMENTUM=("count15","count30","since","recent_expansion","expansion_change","recent_velocity","velocity_change",
          "rsi6","rsi_weakening","relative_volume","location","range30","displacement")


def frame_for(record, scenario):
    return record["lifecycle"]["pricing"][scenario] if record["lifecycle"] else None


def group_stats(records, scenario, block):
    positions=[r for r in records if r["lifecycle"]]
    resolved=[(r,frame_for(r,scenario)) for r in positions if frame_for(r,scenario)["resolved"]]
    stops=[(r,o) for r,o in resolved if o["exit_reason"]=="stop_loss"]
    wins=[o["pnl"] for _,o in resolved if o["pnl"]>0]
    losses=[o["pnl"] for _,o in resolved if o["pnl"]<0]
    date=defaultdict(list)
    for r,o in resolved:
        date[r["day"]].append(o["pnl"])
    hold=[(r,o,o["holding_market"]) for r,o in stops if o["holding_market"]]
    stop_records=[r["stop_detail"].get(scenario) for r,_ in stops if r["stop_detail"].get(scenario)]
    post=[q["post30"] for q in stop_records if q["post30"]]
    exit_count=Counter(o["exit_reason"] for _,o in resolved)
    spec_fav=sum(o["status"]=="favorable" for _,o in resolved)
    return {"marks":len(records),"dates":len({r["day"] for r in records}),"feasible":len(positions),
            "feasible_dates":len({r["day"] for r in positions}),"resolved":len(resolved),"unresolved":len(positions)-len(resolved),
            "distance":dist([r["lifecycle"]["position"]["distance"] for r in positions]),
            "credit":dist([frame_for(r,scenario)["credit"] for r in positions]),"relative_risk_buffer":dist([r["buffer"] for r in positions]),
            "archived_catalog_favorable":sum(r["opportunity"]["favorable"] for r,_ in resolved),
            "favorable":spec_fav,"favorable_rate":share(spec_fav,len(resolved)),"profitable_rate":share(len(wins),len(resolved)),
            "robust_rate":share(sum(r["opportunity"]["robust"] for r,_ in resolved),len(resolved)),
            "stable_rate":share(sum(r["opportunity"]["stable"] for r,_ in resolved),len(resolved)),
            "payoff":block.evaluate(date),"known_net":fsum(o["pnl"] for _,o in resolved),
            "mean_win":mean(wins) if wins else None,"mean_loss":mean(losses) if losses else None,
            "exit":dict(exit_count),"stop_rate":share(len(stops),len(resolved)),
            "target_rate":share(exit_count["profit_target"],len(resolved)),
            "deadline_rate":share(exit_count["deadline_liquidation"],len(resolved)),
            "stop_planned_gross":dist([o["planned_stop"] for _,o in stops]),"stop_actual_gross":dist([-o["gross"] for _,o in stops]),
            "stop_actual_net":dist([-o["pnl"] for _,o in stops]),"overshoot":dist([o["stop_overshoot"] for _,o in stops]),
            "overshoot_relative":dist([o["stop_overshoot_ratio"] for _,o in stops]),
            "hold":dist([o["hold"] for _,o in resolved]),"stop_time":dist([o["hold"] for _,o in stops]),
            "stop_early_15":sum(o["hold"]<=15 for _,o in stops),"stop_later":sum(o["hold"]>15 for _,o in stops),
            "stop_exit_order":dict(Counter(o["exit_strike_order"] for _,o in stops)),
            "observed_strike_penetration":share(sum(bool(o["holding_market"]["short_cross_at"]) for _,o in resolved if o["holding_market"]),
                                                sum(bool(o["holding_market"]) for _,o in resolved)),
            "stop_remaining_clearance":dist([r["lifecycle"]["position"]["distance"]-o["holding_market"]["adverse_points"] for r,o,_ in hold]),
            "stop_peak_buffer_used":dist([o["holding_market"]["adverse_points"]/r["lifecycle"]["position"]["distance"] for r,o,_ in hold]),
            "stop_15":path_summary([r["paths"].get("15") for r,_ in stops]),"post_stop_30":path_summary(post),
            "taxonomy":dict(Counter(r["taxonomy"] for r in records))}


def enrich(features,risk,positions,labels,stops):
    result={}
    for f in features:
        key=f["day"],f["entry"],f["side"]
        arc=positions.get(f["position_id"])
        label=labels.get(key)
        if bool(arc)!=bool(label) or arc and (arc["position"]["position_id"]!=label["position_id"] or
                (arc["position"]["day"],arc["position"]["entry"],arc["position"]["side"],arc["position"]["spot"])!=(*key,f["spot"])):
            raise ValueError("MR022 PCV2 archive join differs")
        if arc:
            for s,z in arc["pricing"].items():
                validate_lifecycle(arc["position"],z,s)
        ref=risk[key]
        dist_=arc["position"]["distance"] if arc else None
        result[key]={"day":f["day"],"entry":f["entry"],"side":f["side"],"feature":f,"lifecycle":arc,"opportunity":label,
                     "taxonomy":ref["taxonomy"],"paths":ref["paths"],
                     "buffer":dist_/f["range30"] if arc and f["range30"] else None,
                     "stop_detail":{s:stops.get((f["position_id"],s)) for s in SCENARIOS} if arc else {}}
    return result


def paired_options(pairs, joint, scenario, blocks):
    diffs=defaultdict(lambda:defaultdict(list))
    left,right=[],[]
    for row in pairs:
        d,s=row["day"],row["side"]
        a,b=(joint[d,row[k],s] for k in ("exposure","reference"))
        x,y=(frame_for(r,scenario) for r in (a,b))
        if x and y and x["resolved"] and y["resolved"]:
            left.append(a)
            right.append(b)
            diffs["pnl"][d].append(x["pnl"]-y["pnl"])
            diffs["stop"][d].append(int(x["exit_reason"]=="stop_loss")-int(y["exit_reason"]=="stop_loss"))
            diffs["favorable"][d].append(int(x["status"]=="favorable")-int(y["status"]=="favorable"))
    return {"market_pairs":len(pairs),"joint_selected":sum(all(joint[p["day"],p[k],p["side"]]["lifecycle"] for k in ("exposure","reference")) for p in pairs),
            "resolved_pairs":len(left),"jointly_resolved_dates":len({r["day"] for r in left}),
            "matched_exposure":group_stats(left,scenario,blocks),"matched_reference":group_stats(right,scenario,blocks),
            **{k:blocks.evaluate(diffs[k]) for k in ("pnl","stop","favorable")}}


def coverage(groups, full, name):
    exposed=[r for r in groups if exposure(r["feature"],name) is True]
    known=[r for r in groups if exposure(r["feature"],name) is not None]
    favorable=[r for r in exposed if r["opportunity"] and r["opportunity"]["favorable"]]
    stable=[r for r in exposed if r["opportunity"] and r["opportunity"]["stable"]]
    w={r["opportunity"]["window_id"] for r in favorable}
    z={r["opportunity"]["zone_id"] for r in stable}
    day={r["day"] for r in favorable}
    assessed=sum(bool(r["lifecycle"] and frame_for(r,"baseline")["resolved"]) for r in exposed)
    output={"conditional_marks":len(groups),"contrast_known":len(known),"contrast_unclassified":len(groups)-len(known),
            "feature_unknown":sum(not descriptor_known(r["feature"],name) for r in groups),
            "exposure_marks":len(exposed),"exposure_feasible":sum(r["lifecycle"] is not None for r in exposed),
            "exposure_dates":len({r["day"] for r in exposed}),"assessed":assessed,"favorable_marks":len(favorable),
            "favorable_dates":len(day),"windows":len(w),"stable_zones":len(z),"precision":share(len(favorable),assessed)}
    for label,view in (("full",full),("quarter",groups),("common",[r for r in groups if r["feature"]["L1"]])):
        fav=[r for r in view if r["opportunity"] and r["opportunity"]["favorable"]]
        zones={r["opportunity"]["zone_id"] for r in view if r["opportunity"] and r["opportunity"]["stable"]}
        good=[r for r in fav if exposure(r["feature"],name) is True]
        dd={r["day"] for r in fav}
        ww={r["opportunity"]["window_id"] for r in fav}
        output[label]={"favorable_mark_recall":share(len(good),len(fav)),"favorable_marks":len(fav),
                       "favorable_dates":len(dd),"date_coverage":share(len({r["day"] for r in good}),len(dd)),
                       "windows":len(ww),"window_overlap":share(len({r["opportunity"]["window_id"] for r in good}),len(ww)),
                       "stable_zones":len(zones),"stable_overlap":share(len(z&zones),len(zones))}
    return output


def descriptor_known(f,name):
    if name=="H01":
        return f["new"] is not None
    if name=="H02":
        return f["since"] is not None
    if name.startswith("H03"):
        return f["expansion"]!="E6"
    if name=="H04":
        return f["velocity"]!="V5"
    return f["rsi_weakening" if name=="H05" else "volume_weakening"] is not None


def correspondence(joint,pairs,dates):
    blocks=BlockSummary(dates)
    result=[]
    for side in SIDES:
        full=[r for r in joint.values() if r["side"]==side]
        g=[r for r in full if r["feature"]["inside"]]
        for w in (*HYPOTHESES,"H03-stopped"):
            a,b=([r for r in g if exposure(r["feature"],w) is val] for val in (True,False))
            pp=[r for r in pairs if (r["side"],r["hypothesis"],r["layer"])==(side,w,"main")]
            scenarios={}
            for s in SCENARIOS:
                scenarios[s]={"raw_exposure":group_stats(a,s,blocks),"raw_reference":group_stats(b,s,blocks),
                              "frozen_resolved_pairs":paired_options(pp,joint,s,blocks),
                              "construction_strata":{tag:{"exposure":group_stats([r for r in a if r["feature"]["construction"]==tag],s,blocks),
                                                        "reference":group_stats([r for r in b if r["feature"]["construction"]==tag],s,blocks)}
                                                      for tag in ("G01","G03")}}
            result.append({"side":side,"hypothesis":w,"coverage":coverage(g,full,w),"scenarios":scenarios})
    return result


def trajectory(ft,d,t,s):
    out={}
    for lag in (-15,-10,-5,0):
        r=ft.get((d,t+lag*60,s))
        out[str(lag)]=None if r is None else {k:r[k] for k in (*MOMENTUM,"new","state","inside","high","low","entry")}
    return out


def support_pattern(history):
    return tuple(tuple(r is not None and r[k] is not None for k in MOMENTUM) for lag,r in history.items())


def onsets(ft,joint,windows,dates):
    trace=[]
    base={"range15":5.,"range30":5.,"location":.10}
    candidates=[]
    for x in joint.values():
        o=frame_for(x,"baseline")
        if not o or not o["resolved"] or x["opportunity"]["favorable"] or not x["feature"]["inside"]:
            continue
        p=trajectory(ft,x["day"],x["entry"],x["side"])
        candidates.append(x["feature"]|{"support":support_pattern(p)})
    for w in windows:
        if w["status"]!="favorable":
            continue
        d,t,s=w["day"],w["start"],w["side"]
        f=ft[d,t,s]
        if not f["inside"]:
            continue
        prev=joint.get((d,t-300,s))
        o=frame_for(prev,"baseline") if prev else None
        censor=(None if o and o["resolved"] and not prev["opportunity"]["favorable"] else
                "prior_favorable" if o and o["resolved"] else "prior_unresolved" if o else
                "prior_infeasible_or_unavailable" if prev else "no_preceding_morning_cell")
        p=trajectory(ft,d,t,s)
        paired=list(match([f|{"support":support_pattern(p)}],candidates,base,("support",))) if censor is None else []
        ref=paired[0]["reference"] if paired else None
        trace.append({"day":d,"entry":t,"side":s,"window":w["window_id"],"censor":censor,"path":p,
                      "reference":ref,"reference_path":trajectory(ft,d,ref,s) if ref else None})
    blocks=BlockSummary(dates)
    out={}
    for side in SIDES:
        q=[r for r in trace if r["side"]==side]
        ds={}
        for k in MOMENTUM:
            by=defaultdict(list)
            support=0
            for r in q:
                if not r["reference_path"]:
                    continue
                a,b=r["path"],r["reference_path"]
                values=[(family.get(lag) or {}).get(k) for family in (a,b) for lag in ("-15","0")]
                if None not in values:
                    left_start,left_end,right_start,right_end=values
                    by[r["day"]].append((left_end-left_start)-(right_end-right_start))
                    support+=1
            ds[k]={"pairs":support,"change_delta":blocks.evaluate(by)}
        out[side]={"onsets":len(q),"uncensored":sum(not r["censor"] for r in q),"matched":sum(bool(r["reference"]) for r in q),
                   "censor":dict(Counter(r["censor"] or "observed" for r in q)),
                   "reference_reuse":sum(bool(r["reference"]) for r in q)-len({(r["day"],r["reference"]) for r in q if r["reference"]}),
                   "trajectories":ds}
    return out,trace


def diagnoses(joint,frozen_days,archived_books,old_later,dates):
    frozen_={(r["day"],r["side"]):r for r in frozen_days if r["role"]=="E" and r["admission"]}
    baseline={(r["day"],r["side"]):r for r in archived_books if r["role"]=="E" and r["scenario"]=="baseline" and r["position"]}
    books=[]
    for (d,s),x in frozen_.items():
        t=x["admission"]["entry"]
        j=joint[d,t,s]
        if j["lifecycle"]["position"]!=baseline[d,s]["position"] or frame_for(j,"baseline")!=baseline[d,s]["outcome"]:
            raise ValueError("original MR021 admission or lifecycle identity changed")
        books.append(j|{"book":x["book"]})
    later=[]
    for x in old_later:
        d,t,s=x["day"],x["entry"],x["side"]
        a,b=joint[d,t,s],joint[d,x["later"],s]
        fa,fb=(q["feature"] for q in (a,b))
        outcome=lambda q:frame_for(q,"baseline")["pnl"]
        ma,mb=(q["paths"]["15"] for q in (a,b))
        if (a["lifecycle"]["position"]["position_id"]!=frozen_[d,s]["admission"]["position_id"] or
                b["opportunity"]["window_id"]!=x["window"] or not b["opportunity"]["favorable"] or
                (fa["episode"] is not None and fa["episode"]==fb["episode"])!=x["same_episode"] or
                diff(outcome(b),outcome(a))!=x["payoff_delta"]):
            raise ValueError("original first later favorable anchor or episode differs")
        later.append({"day":d,"entry":t,"side":s,"later":x["later"],"window":x["window"],"minutes":x["minutes"],
                      "baseline_payoff_delta":x["payoff_delta"],"cap_only":x["cap_only"],"before":fa,"after":fb,
                      "episode":"same" if x["same_episode"] else "new" if x["new_episode"] else "outside",
                      "path15_delta":diff(mb["adverse"] if mb else None,ma["adverse"] if ma else None),
                      "change":{k:diff(fb[k],fa[k]) for k in (*MOMENTUM,"high","low")},
                      "short_distance_delta":x["distance_delta"]})
    block=BlockSummary(dates)
    out={}
    for s,want in (("PUT",(87,28,18)),("CALL",(109,32,16))):
        g=[r for r in books if r["side"]==s]
        l=[r for r in later if r["side"]==s]
        if (len(g),len(l),sum(r["episode"]=="same" for r in l))!=want:
            raise ValueError("frozen MR021 admission/later counts differ")
        contexts={}
        selectors={"favorable":lambda r:r["opportunity"]["favorable"],"nonfavorable":lambda r:not r["opportunity"]["favorable"],
                   "new_extreme":lambda r:r["feature"]["new"] is True,"no_new":lambda r:r["feature"]["new"] is False,
                   "profitable":lambda r:(frame_for(r,"baseline")["pnl"] or 0)>0,
                   "losing":lambda r:(frame_for(r,"baseline")["pnl"] or 0)<0,
                   "stop":lambda r:frame_for(r,"baseline")["exit_reason"]=="stop_loss"}
        for label,fn in selectors.items():
            v=[r for r in g if fn(r)]
            contexts[label]={"price":path_summary([r["paths"]["15"] for r in v]),"payoff":group_stats(v,"baseline",block),
                             "momentum":{k:dist([r["feature"][k] for r in v]) for k in MOMENTUM},
                             "state":dict(Counter(r["feature"]["state"] for r in v))}
        groups={}
        for label,v in (("all",l),*((k,[r for r in l if r["episode"]==k]) for k in ("same","new","outside"))):
            groups[label]={"n":len(v),"elapsed":dist([r["minutes"] for r in v]),
                           "risk_delta":dist([r["path15_delta"] for r in v]),"payoff_delta":dist([r["baseline_payoff_delta"] for r in v]),
                           "change":{k:dist([r["change"][k] for r in v]) for k in MOMENTUM},
                           "transitions":dict(Counter(r["before"]["state"]+"→"+r["after"]["state"] for r in v)),
                           "weak_or_stable_before":sum(r["before"]["state"] in ("M2","M3") for r in v),
                           "weak_or_stable_after":sum(r["after"]["state"] in ("M2","M3") for r in v),
                           "support_limited":sum("M6" in (r["before"]["state"],r["after"]["state"]) for r in v)}
        out[s]={"admissions":contexts,"later":groups}
    return out,books,later


def case_set(joint,frozen,later,pairs,market):
    result=[]
    q=[r for r in joint.values() if r["feature"]["inside"]]
    f=lambda r:r["feature"]
    qualifying=lambda r:r["opportunity"] and r["opportunity"]["favorable"]
    assessed=lambda r:r["lifecycle"] and frame_for(r,"baseline")["resolved"]
    risk=lambda r:(r["paths"].get("15") or {}).get("adverse")
    def add(label,rows):
        ordered=sorted(rows,key=lambda r:(r["day"],r["entry"],r["side"]))
        v=ordered[0] if ordered else None
        result.append({"case":label,"n":len(ordered),"identity":{k:v[k] for k in ("day","entry","side")} if v else None})
    for label,check in (
      ("Put continuing extreme",lambda r:r["side"]=="PUT" and f(r)["expansion"]=="E1" and f(r)["new"]),
      ("Put weakening despite new low",lambda r:r["side"]=="PUT" and f(r)["expansion"]=="E2" and f(r)["new"]),
      ("Put stopped expansion",lambda r:r["side"]=="PUT" and f(r)["expansion"]=="E3"),
      ("Call active expansion",lambda r:r["side"]=="CALL" and f(r)["expansion"]=="E1" and f(r)["new"]),
      ("Weakening velocity, limited risk",lambda r:f(r)["velocity"]=="V2" and risk(r) is not None and risk(r)<=5),
      ("Weakening velocity, renewed risk",lambda r:f(r)["velocity"]=="V2" and (risk(r) or 0)>10),
      ("Stabilization and favorable",lambda r:f(r)["state"]=="M3" and qualifying(r)),
      ("Stabilization and unfavorable",lambda r:f(r)["state"]=="M3" and assessed(r) and not qualifying(r)),
      ("RSI weakening, low risk",lambda r:exposure(f(r),"H05") is True and risk(r) is not None and risk(r)<=5),
      ("RSI weakening, substantial risk",lambda r:exposure(f(r),"H05") is True and (risk(r) or 0)>10),
      ("SPY volume weakening, favorable",lambda r:exposure(f(r),"H06") is True and qualifying(r)),
      ("SPY volume weakening, unfavorable",lambda r:exposure(f(r),"H06") is True and assessed(r) and not qualifying(r))):
        add(label,[r for r in q if check(r)])
    add("Frozen early Put then later favorable",[r for r in later if r["side"]=="PUT"])
    add("Same-episode supported transition",[r for r in later if r["episode"]=="same" and
        r["before"]["state"]!=r["after"]["state"] and "M6" not in (r["before"]["state"],r["after"]["state"])])
    add("New extreme yet profitable",[r for r in frozen if f(r)["new"] and (frame_for(r,"baseline")["pnl"] or 0)>0])
    add("No new extreme yet losing",[r for r in frozen if f(r)["new"] is False and (frame_for(r,"baseline")["pnl"] or 0)<0])
    add("Baseline favorable and Conservative stop",[r for r in q if qualifying(r) and frame_for(r,"conservative")["exit_reason"]=="stop_loss"])
    m=next(r for r in market if (r["side"],r["hypothesis"],r["layer"])==("PUT","H01","main"))
    bad={p for p,r in m["horizons"]["15"]["primary"]["chronology"].items() if r["mean"]>=0}
    add("Chronological counterexample",[joint[p["day"],p["exposure"],"PUT"] for p in pairs if
        (p["side"],p["hypothesis"],p["layer"])==("PUT","H01","main") and chronology(p["day"]) in bad and
        risk(joint[p["day"],p["exposure"],"PUT"]) is not None and risk(joint[p["day"],p["reference"],"PUT"]) is not None and
        risk(joint[p["day"],p["exposure"],"PUT"])>risk(joint[p["day"],p["reference"],"PUT"])])
    add("Incomplete opening history",[r for r in q if not f(r)["opening"]])
    add("Unsupported registered component",[r for r in q if any(not descriptor_known(f(r),name) for name in HYPOTHESES)])
    return result

def atlas(root, dates, joint, causal, grids, windows, frozen, later, cases):
    folder=root/"atlas"
    folder.mkdir()
    css="body{font:15px system-ui;color:#203137;background:#f5f7f6;margin:2em}main{max-width:1350px;margin:auto}table{border-collapse:collapse;width:100%;font-size:12px}td,th{padding:.35em;border-bottom:1px solid #cbd8d6;text-align:right}a{color:#12666c}nav a{display:inline-block;margin:.4em}svg{background:white;width:100%}h2{margin-top:1.6em}"
    def doc(title,body):
        return '<!doctype html><html lang="en"><meta charset="utf-8"><title>'+escape(title)+'</title><style>'+css+'</style><main>'+body+'</main></html>'
    def fmt(v):
        return escape("—" if v is None else f"{v:.2f}" if isinstance(v,float) else str(v))
    def tbl(headers, body):
        return "<table><tr>"+"".join("<th>"+fmt(x)+"</th>" for x in headers)+"</tr>"+"".join(
            "<tr>"+"".join("<td>"+fmt(x)+"</td>" for x in line)+"</tr>" for line in body)+"</table>"
    def clock(t):
        return f"{t//3600:02d}:{t%3600//60:02d}" if t else "—"
    def chart(day, market):
        m=[x for x in grids[day].values() if x["candle"] and 34200<=x["at"]<43200]
        limits=[v for r in m for v in (r["candle"]["low"],r["candle"]["high"],r["candle"]["vwap"]) if v is not None]
        if not limits:
            return ""
        lo,hi=min(limits),max(limits)
        xx=lambda t:20+(t-34200)*940/9000
        yy=lambda v:255-235*(v-lo)/(hi-lo or 1)
        lines=[]
        for r in m:
            bar=r["candle"]
            t=xx(r["at"])
            o,c,h,l=(bar[k] for k in ("open","spx","high","low"))
            color="#087961" if c>=o else "#a83e55"
            lines.append(f'<line x1="{t:.2f}" x2="{t:.2f}" y1="{yy(h):.2f}" y2="{yy(l):.2f}" stroke="{color}"/>')
            lines.append(f'<rect x="{t-4:.2f}" y="{min(yy(o),yy(c)):.2f}" width="8" height="{max(1,abs(yy(c)-yy(o))):.2f}" fill="{color}"/>')
        def poly(values,color):
            points=" ".join(f"{xx(t):.2f},{yy(v):.2f}" for t,v in values if v is not None)
            return f'<polyline points="{points}" stroke="{color}" fill="none" stroke-width="2"/>'
        lines.append(poly([(r["at"],r["candle"]["vwap"]) for r in m],"#59696e"))
        for pos,color in ((0,"#614b83"),(.25,"#16888c"),(.75,"#bd7016"),(1,"#614b83")):
            lines.append(poly([(r["entry"],r["low"]+pos*(r["high"]-r["low"])) for r in market
                               if r["low"] is not None and r["high"] is not None],color))
        return '<svg viewBox="0 0 980 270" role="img" aria-label="SPX candles, VWAP, and dynamic observed boundaries">'+"".join(lines)+"</svg>"
    links=" ".join(f'<a href="{d}.html">{d}</a>' for d in dates)
    case_html="".join("<li>"+fmt(v["case"])+(f' <a href="{v["identity"]["day"]}.html">{v["identity"]["day"]}</a>'
                      if v["identity"] else " — absent")+"</li>" for v in cases)
    (folder/"index.html").write_text(doc("MR022 daily atlas","<h1>MR022 daily atlas</h1><nav>"+links+
        "</nav><h2>Registered representative cases</h2><ol>"+case_html+"</ol>"),encoding="utf-8")
    fday=defaultdict(list)
    jday=defaultdict(list)
    for r in causal:
        fday[r["day"]].append(r)
    for r in joint.values():
        jday[r["day"]].append(r)
    for d in dates:
        body=f'<a href="index.html">All dates and cases</a><h1>{d}</h1><h2>Observable SPX history</h2>'
        body+=chart(d,[r for r in fday[d] if r["side"]=="PUT"])+(
            "<p>Gray VWAP. Purple running extrema. Teal lower quarter and amber upper quarter.</p>")
        body+="<h2>Decision-time momentum</h2>"+tbl(("Time","Side","Location","Quarter","Episode","New extreme","Since",
             "N15","N30","Expansion15","Prior expansion","Expansion state","Velocity5","Prior velocity10","Momentum","RSI6","SPY rel. volume"),
             [(clock(r["entry"]),r["side"],r["location"],r["inside"],r["episode"],r["new"],r["since"],r["count15"],r["count30"],
               r["recent_expansion"],r["prior_expansion"],r["expansion"],r["recent_velocity"],r["prior_velocity"],
               r["state"],r["rsi6"],r["relative_volume"]) for r in fday[d]])
        body+="<h2>Future observed SPX paths</h2>"+tbl(("Time","Side","15min adverse","30min adverse","Path taxonomy"),
            [(clock(r["entry"]),r["side"],(r["paths"]["15"] or {}).get("adverse"),(r["paths"]["30"] or {}).get("adverse"),
              r["taxonomy"]) for r in jday[d]])
        ids={r["entry"] for r in frozen if r["day"]==d}
        body+="<h2>Archived PCV2 and hindsight opportunity labels</h2>"+tbl(("Time","Side","MR021 admission","Strike",
             "Baseline net","Conservative net","Favorable window","Stable zone"),[(clock(r["entry"]),r["side"],any(
             q["day"]==d and q["side"]==r["side"] and q["entry"]==r["entry"] for q in frozen),
             r["lifecycle"]["position"]["short"],frame_for(r,"baseline")["pnl"],frame_for(r,"conservative")["pnl"],
             r["opportunity"]["window_id"],r["opportunity"]["zone_id"]) for r in jday[d] if r["lifecycle"]])
        body+=tbl(("Side","Favorable window","Start","End","Observations"),[(w["side"],w["window_id"],clock(w["start"]),
                  clock(w["end"]),w["marks"]) for w in windows if w["day"]==d and w["status"]=="favorable"])
        body+="<h2>Original MR021 later favorable observations</h2>"+tbl(("Side","Frozen entry","Later mark","Episode",
             "Entry state","Later state","Change in 15-minute risk"),[(r["side"],clock(r["entry"]),clock(r["later"]),r["episode"],
             r["before"]["state"],r["after"]["state"],r["path15_delta"]) for r in later if r["day"]==d])
        (folder/f"{d}.html").write_text(doc(f"MR022 {d}",body),encoding="utf-8")
    return ["atlas/index.html"]+[f"atlas/{d}.html" for d in dates]


def run():
    # This must execute before any PCV2 option, opportunity, or MR021 book archive is opened.
    a,m,freeze=guard()
    dates=m["dates"]
    _,_,s,sm,_=parent_sources()
    frozen_run,frozen_m,_=mr021_frozen()
    old,om=run_manifest(MR021_ROOT,parent_receipt(MR021_REL+"/analysis-receipt.json"),"analysis")
    p,pm=verified(parent_receipt(PC_REL+"/revaluation-receipt.json"),"revaluation")
    stop,stop_m=run_manifest(MARKET_ROOT,parent_receipt(MARKET_REL+"/joined-receipt.json"),"joined")
    if sm["dates"]!=dates or pm["dates"]!=dates or frozen_m["dates"]!=dates:
        raise ValueError("MR022 stage linkage dates differ")
    cells=keyed(rows(s,sm,"construction.jsonl.gz"),("day","entry","side"))
    windows=rows(p,pm,"opportunity-windows.jsonl.gz")
    zones=rows(p,pm,"robust-zones.jsonl.gz")
    positions,labels=linked(rows(p,pm,"positions.jsonl.gz"),cells,windows,zones)
    opportunity_tape(rows(p,pm,"opportunity-cells.jsonl.gz"),labels)
    stops={(r["id"],r["scenario"]):r for r in rows(stop,stop_m,"stop-buffer.jsonl.gz")}
    causal=rows(a,m,"causal-momentum.jsonl.gz")
    ft=keyed(causal,("day","entry","side"))
    risk=keyed(rows(a,m,"risk.jsonl.gz"),("day","entry","side"))
    pairs=rows(a,m,"matches.jsonl.gz")
    g=enrich([r for r in causal if r["scheduled"]],risk,positions,labels,stops)
    if len(g)!=7104 or Counter(r["side"] for r in g.values() if r["lifecycle"])!=Counter(PUT=2827,CALL=2368):
        raise ValueError("full MR022 outcome linkage not reconciled")
    market=json.loads(artifact(a,m,"market-findings.json"))
    options=correspondence(g,pairs,dates)
    onset,onset_rows=onsets(ft,g,windows,dates)
    diagnosis,admissions,later=diagnoses(g,rows(frozen_run,frozen_m,"schedule.jsonl.gz"),
                                       rows(old,om,"books.jsonl.gz"),rows(old,om,"later-opportunities.jsonl.gz"),dates)
    cases=case_set(g,admissions,later,pairs,market)
    observed,audit=market_inputs()
    if observed!=dates:
        raise ValueError("unauthorized market calendar")
    grids={d:market_profile(d,audit)[0] for d in dates}
    inventories={s:{"L5":sum(r["side"]==s and r["feature"]["inside"] and r["opportunity"] is not None and r["opportunity"]["favorable"] for r in g.values()),
                     "favorable_windows":sum(w["side"]==s and w["status"]=="favorable" for w in windows),
                     "stable_windows":sum(z["side"]==s and z["stable"] for z in zones)} for s in SIDES}
    summary={"inventory":inventories,"correspondence":options,"onsets":onset,"mr021":diagnosis,
             "cases":cases,"price_status":[{"side":x["side"],"contrast":x["hypothesis"],"status":x["classification"]}
                                          for x in market if "classification" in x]}
    meta={"market_commit":freeze,"market_hashes":m["outputs_sha256"],"code":fingerprints(("momentum_outcomes.py",)),
          "source":{"selection":sm["outputs_sha256"]["construction.jsonl.gz"],
                    "valuation":{n:pm["outputs_sha256"][n] for n in ("positions.jsonl.gz","opportunity-cells.jsonl.gz",
                                                                   "opportunity-windows.jsonl.gz","robust-zones.jsonl.gz")},
                    "mr021_books":om["outputs_sha256"]["books.jsonl.gz"],"mr021_later":om["outputs_sha256"]["later-opportunities.jsonl.gz"],
                    "mr020_stops":stop_m["outputs_sha256"]["stop-buffer.jsonl.gz"]}}
    publish("complete",meta,{"results.json":summary,"cases.json":cases},
            {"pcv2-correspondence.jsonl.gz":[{k:v for k,v in r.items() if k not in ("feature","paths","stop_detail")} for r in g.values()],
             "onsets.jsonl.gz":onset_rows,"admissions.jsonl.gz":admissions,"later.jsonl.gz":later,
             "stop-behavior.jsonl.gz":[r for r in stops.values() if r["reason"]=="stop_loss"]},
             lambda root:atlas(root,dates,g,causal,grids,windows,admissions,later,cases))


if __name__=="__main__":
    run()

