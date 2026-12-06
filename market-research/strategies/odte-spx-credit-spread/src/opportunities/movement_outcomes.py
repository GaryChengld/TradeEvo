"""MR023 exact archived outcomes, opportunity diagnostics and daily atlas."""
from collections import Counter, defaultdict
from html import escape
import json

from context_signals.source import market_inputs
from displacement_market import dist
from displacement_source import keyed
from location_admission import (MARKET_REL, MARKET_ROOT, PC_REL, REL as MR021_REL, ROOT as MR021_ROOT,
                                SIDES, frozen as mr021_frozen, run_manifest, sources)
from location_analysis import linked, opportunity_tape
from location_metrics import diff, share
from momentum_market import REL as MR022_REL, ROOT as MR022_ROOT, guard as mr022_guard
from momentum_outcomes import enrich, frame_for, group_stats
from movement_geometry import FEATURES, aligned_paths, bin_id, evaluate_window, geometry_delta
from movement_market import guard, inferred, group_field, publish, receipt
from pattern_discovery.stats import BlockSummary, chronology
from practical_source import market_profile, rows
from run_mr013_market import artifact
from unconstrained_source import verified
from underlying_risk.source import fingerprints

SCENARIOS=("baseline","conservative")


def contrast(pairs,joint,scenario,blocks):
    x,y=[],[]
    joined=[]
    for r in pairs:
        d,s=r["day"],r["side"]
        a,b=(joint[d,r[k],s] for k in ("exposure","reference"))
        f,g=(frame_for(a,scenario),frame_for(b,scenario))
        if f and g and f["resolved"] and g["resolved"]:
            x.append(a)
            y.append(b)
            joined.append({"day":d,"pnl":f["pnl"]-g["pnl"],
                           "stop":int(f["exit_reason"]=="stop_loss")-int(g["exit_reason"]=="stop_loss"),
                           "favorable":int(f["status"]=="favorable")-int(g["status"]=="favorable")})
    return {"market_pairs":len(pairs),"joint_feasible":sum(all(joint[r["day"],r[k],r["side"]]["lifecycle"] for k in
            ("exposure","reference")) for r in pairs),"resolved_pairs":len(joined),"dates":len({r["day"] for r in joined}),
            "exposure":group_stats(x,scenario,blocks),"reference":group_stats(y,scenario,blocks),
            "difference":{k:inferred(blocks,group_field(joined,lambda r:r[k])) for k in ("pnl","stop","favorable")}}


def correspondence(pairs,movement,joint,rt,blocks):
    by_group=defaultdict(list)
    for r in pairs:
        pop=r["population"]
        by_group[r["side"],pop,"all"].append(r)
        by_group[r["side"],pop,r["order"]].append(r)
        if pop=="selected" and r["own"]:
            for k in ("entry","expansion"):
                if abs(r["own"][k])>=2:
                    # Orient the descriptive same-pair table lower-risk minus higher-risk.
                    view=r if r["own"][k]<0 else r|{"exposure":r["reference"],"reference":r["exposure"]}
                    by_group[r["side"],"2point_lower_"+k,"all"].append(view)
    for r in movement:
        by_group[r["side"],r["family"],str(r["rank"])].append(r)
    matched=[{"side":s,"population":p,"group":g,"scenarios":{tag:contrast(r,joint,tag,blocks) for tag in SCENARIOS}}
             for (s,p,g),r in sorted(by_group.items())]
    raw=defaultdict(list)
    for (d,t,s),r in joint.items():
        f=r["feature"]
        if not f["inside"]:
            continue
        risk=rt[d,t,s]["paths"]["15"]
        raw[s,"quarter", "all"].append(r)
        for key,value in (("completed",bin_id(f["session_excursion"])),("episode",f["stage"]),
                          ("episode_expansion",bin_id(f["episode_expansion"])),
                          ("expansion15",str(risk["break"]) if risk else "unknown"),
                          ("entry15",str(risk["entry"]>10) if risk else "unknown")):
            raw[s,key,str(value)].append(r)
    desc=[{"side":s,"population":p,"group":g,"scenarios":{tag:group_stats(r,tag,blocks) for tag in SCENARIOS}}
          for (s,p,g),r in sorted(raw.items())]
    return matched,desc,raw


def opportunity(raw,joint,windows,rt,dates):
    catalog={s:[r for r in joint.values() if r["side"]==s and r["opportunity"] and r["opportunity"]["favorable"]] for s in SIDES}
    def summary(seq):
        favors=[r for r in seq if r["opportunity"] and r["opportunity"]["favorable"]]
        return {"marks":len(favors),"dates":len({r["day"] for r in favors}),"windows":len({r["opportunity"]["window_id"] for r in favors}),
                "stable_windows":len({r["opportunity"]["zone_id"] for r in favors if r["opportunity"]["stable"]})}
    bases={s:{"full":summary(catalog[s]),"conditional":summary([r for r in catalog[s] if r["feature"]["inside"]])} for s in SIDES}
    for s,want in (("PUT",(1617,433,86,361)),("CALL",(1184,515,48,429))):
        a,b=bases[s]["full"],bases[s]["conditional"]
        if (a["marks"],a["windows"],a["stable_windows"],b["marks"])!=want:
            raise ValueError("archived opportunity population differs")
    output=[]
    for (s,p,k),g in sorted(raw.items()):
        ok=[r for r in g if r["lifecycle"] and frame_for(r,"baseline")["resolved"]]
        value=summary(g)
        output.append({"side":s,"population":p,"group":k,"marks":len(g),"feasible":sum(bool(r["lifecycle"]) for r in g),
                       "assessed":len(ok),"dates":len({r["day"] for r in g}),"favorable":value,
                       "precision":share(value["marks"],len(ok)),
                       "full_recall":share(value["marks"],bases[s]["full"]["marks"]),
                       "conditional_recall":share(value["marks"],bases[s]["conditional"]["marks"])})
    events=defaultdict(list)
    for r in joint.values():
        if r["feature"]["inside"]:
            events[r["day"],r["side"],r["feature"]["episode"]].append(r)
    favorable=[]
    for side in SIDES:
        for r in catalog[side]:
            d,t=r["day"],r["entry"]
            f=r["feature"]
            earlier=[a for a in events[d,side,f["episode"]] if a["entry"]<t] if f["episode"] else []
            previous=earlier[-1] if earlier and earlier[-1]["entry"]==t-300 else None
            event=(str(previous["feature"]["new"])+"→"+str(f["new"])) if previous and None not in (
                previous["feature"]["new"],f["new"]) else None
            favorable.append({"day":d,"entry":t,"side":side,"feature":f,"risk15":rt[d,t,side]["paths"]["15"],
                             "opportunity":r["opportunity"],"recent_event_order":event})
    onsets=[]
    for w in windows:
        if w["status"]!="favorable":
            continue
        d,t,s=w["day"],w["start"],w["side"]
        now=joint[d,t,s]
        if not now["feature"]["inside"]:
            continue
        previous=joint.get((d,t-300,s))
        prev=frame_for(previous,"baseline") if previous else None
        status=("no_preceding_morning_cell" if previous is None else "infeasible_or_unavailable" if prev is None
                else "prior_unresolved" if not prev["resolved"] else "prior_favorable" if previous["opportunity"]["favorable"] else "observed")
        trajectory={}
        for off in (-15,-10,-5,0):
            src=joint.get((d,t+off*60,s))
            trajectory[str(off)]={k:src["feature"][k] for k in (*FEATURES,"new","stage","inside")} if src else None
        onsets.append({"day":d,"entry":t,"side":s,"window":w["window_id"],"censor":status,"trajectory":trajectory})
    blocks=BlockSummary(dates)
    onset_summary={}
    for s in SIDES:
        g=[r for r in onsets if r["side"]==s]
        observed=[r for r in g if r["censor"]=="observed" and all(r["trajectory"].values())]
        onset_summary[s]={"starts":len(g),"censor":dict(Counter(r["censor"] for r in g)),"observed_supported_trajectory":len(observed),
            "change_minus15":{k:inferred(blocks,group_field(observed,lambda r:diff(r["trajectory"]["0"].get(k),r["trajectory"]["-15"].get(k))))
                              for k in FEATURES if k!="entry"}}
    return bases,output,favorable,onsets,onset_summary


def later_diagnosis(joint,rt,old,admitted,observed):
    found=[]
    for r in old:
        d,t,s=r["day"],r["entry"],r["side"]
        l=r["later"]
        a,b=joint[d,t,s],joint[d,l,s]
        if not b["opportunity"]["favorable"] or r["window"]!=b["opportunity"]["window_id"] or (
                d,t,s) not in admitted or not a["lifecycle"]:
            raise ValueError("frozen later identity changed")
        af,bf=(q["feature"] for q in (a,b))
        p1,p2=(frame_for(q,"baseline")["pnl"] for q in (a,b))
        if diff(p2,p1)!=r.get("baseline_payoff_delta"):
            raise ValueError("frozen MR021 later payoff identity differs")
        x,y=(rt[d,v,s]["paths"]["15"] for v in (l,t))
        own=geometry_delta(x,y)
        if (own or {}).get('entry')!=r['path15_delta']:
            raise ValueError('inherited later 15-minute risk differs')
        aligned=aligned_paths(t,l,(y or {}).get('timestamps',[]),(x or {}).get('timestamps',[]))
        shared={k:{'timestamps':aligned[k],'delta':geometry_delta(
            evaluate_window(bf,aligned[k],observed[d]),evaluate_window(af,aligned[k],observed[d]))}
            for k in ('intersection','common_later')}
        order="same_flag"
        if None in (af["new"],bf["new"]):
            order="O3"
        elif not af["new"] and bf["new"]:
            order="O2"
        elif af["new"] and not bf["new"]:
            order="O1"
        sign=-1 if s=="PUT" else 1
        found.append({"day":d,"entry":t,"side":s,"later":l,"window":r["window"],"episode":r["episode"],"elapsed":r["minutes"],
                      "position":a["lifecycle"]["position"]["position_id"],"later_position":b["lifecycle"]["position"]["position_id"],
                      "order":order,"own":own,"shared":shared,"cap_only":r["cap_only"],"adverse_spot_delta":sign*(bf["spot"]-af["spot"]),
                      "adverse_extreme_delta":sign*(bf["extreme"]-af["extreme"]),
                      "signed_spot_delta":bf["spot"]-af["spot"],"beyond_original_episode_origin":af["episode"]==bf["episode"],
                      "entry_features_delta":{k:diff(bf[k],af[k]) for k in
                         ("distance","episode_expansion","episode_displacement","episode_age","session_excursion","session_displacement","location","range30")},
                      "strike_delta":b["lifecycle"]["position"]["distance"]-a["lifecycle"]["position"]["distance"],
                      "baseline_payoff_delta":diff(p2,p1),"conservative_payoff_delta":diff(frame_for(b,"conservative")["pnl"],frame_for(a,"conservative")["pnl"])})
    if Counter(x["side"] for x in found)!=Counter(PUT=28,CALL=32) or Counter(
        x["side"] for x in found if x["episode"]=="same")!=Counter(PUT=18,CALL=16):
        raise ValueError("60 later identity/episode scope differs")
    summary={}
    for s in SIDES:
        for label in ("all","same","new","outside"):
            p=[r for r in found if r["side"]==s and (label=="all" or r["episode"]==label)]
            summary[s+"/"+label]={"pairs":len(p),"orders":dict(Counter(x["order"] for x in p)),
                **{k:dist([r[k] for r in p]) for k in ("elapsed","adverse_spot_delta","adverse_extreme_delta","strike_delta","baseline_payoff_delta","conservative_payoff_delta")},
                "risk":{k:dist([r["own"][k] for r in p if r["own"]]) for k in ("entry","expansion","retracement")},
                "shared":{w:{k:dist([r["shared"][w]["delta"][k] for r in p if r["shared"][w]["delta"]])
                             for k in ("entry","expansion","retracement")} for w in ("intersection","common_later")},
                "geometry":{k:dist([r["entry_features_delta"][k] for r in p]) for k in ("distance","episode_expansion","episode_age","session_excursion","session_displacement","location")}}
    return found,summary


def select_cases(joint,pairs,later,admitted,rt,ordering):
    out=[]
    def add(name,records,metric=lambda r:0):
        ordered=sorted(records,key=lambda r:(metric(r),r["day"],r.get("entry",r.get("exposure",0)),r["side"],r.get("reference",0)))
        q=ordered[0] if ordered else None
        out.append({"category":name,"support":len(ordered),"identity":{
            k:q[k] for k in ("day","side","entry","exposure","reference","later") if k in q} if q else None})
    q=[r for r in pairs if r["population"]=="selected" and r["side"]=="PUT" and r["own"]]
    for label,name in (("O1","New low then no-new-low"),("O2","No-new-low then new low")):
        add(name,[r for r in q if r["order"]==label])
    add("Different entry risk, similar expansion",[r for r in q if abs(r["own"]["entry"])>=2 and abs(r["own"]["expansion"])<=1],
        lambda r:-abs(r["own"]["entry"]))
    add("Similar entry risk, different expansion",[r for r in q if abs(r["own"]["entry"])<=1 and abs(r["own"]["expansion"])>=2],
        lambda r:-abs(r["own"]["expansion"]))
    add("Shared path changes risk difference",[r for r in q if r["shared"]["intersection"]["delta"]],
        lambda r:-abs(r["own"]["entry"]-r["shared"]["intersection"]["delta"]["entry"]))
    shocks=[r for r in q if (r["shared"]["earlier_only"]["earlier_anchor_entry_risk"] or 0)>10]
    add("Earlier-only adverse shock",shocks,lambda r:-r["shared"]["earlier_only"]["earlier_anchor_entry_risk"])
    p=[r for r in joint.values() if r["feature"]["inside"] and r["side"]=="PUT" and rt[r["day"],r["entry"],r["side"]]["paths"]["15"]]
    exp=lambda r:rt[r["day"],r["entry"],r["side"]]["paths"]["15"]["expansion"]
    for label,f in (("Large completed movement, limited remaining expansion",lambda r:r["feature"]["session_excursion"]>=40 and exp(r)<=5),
                    ("Large completed movement, substantial remaining expansion",lambda r:r["feature"]["session_excursion"]>=40 and exp(r)>10),
                    ("Small completed movement, substantial remaining expansion",lambda r:r["feature"]["session_excursion"]<10 and exp(r)>10)):
        add(label,[r for r in p if f(r)])
    add("Early frozen MR021 admission",[r for r in admitted if r["feature"]["stage"] in ("D1","D2")])
    add("Later favorable after additional episode expansion",[r for r in later if r["episode"]=="same" and r["entry_features_delta"]["episode_expansion"]>0])
    add("Later favorable without additional episode expansion",[r for r in later if r["episode"]=="same" and r["entry_features_delta"]["episode_expansion"]<=0])
    add("New-extreme favorable position",[r for r in p if r["feature"]["new"] and r["opportunity"] and r["opportunity"]["favorable"]])
    add("No-new-extreme unfavorable position",[r for r in p if r["feature"]["new"] is False and frame_for(r,"baseline") and
        frame_for(r,"baseline")["resolved"] and not r["opportunity"]["favorable"]])
    pay=[]
    for r in q:
        a,b=(frame_for(joint[r["day"],r[k],r["side"]],"baseline") for k in ("exposure","reference"))
        if a and b and a["resolved"] and b["resolved"]:
            delta=a["pnl"]-b["pnl"]
            x=r["own"]["expansion"]
            if abs(x)>=2 and x*delta>0:
                pay.append(r|{"loss_gap":abs(delta)})
    add("Lower expansion with worse modeled payoff",pay,lambda r:-r["loss_gap"])
    add("Incomplete opening history",[r for r in p if not r["feature"]["opening"]])
    add("Empty exact shared intersection",[r for r in q if r["gap_minutes"]==15 and not r["shared"]["intersection"]["timestamps"]])
    contradiction=[]
    for r in q:
        of=ordering["selected/PUT"][r["order"]]["metrics"]["entry"]
        period=of["chronology"].get(chronology(r["day"]),{}).get("mean")
        if period is not None and period*of["mean"]<0 and r["own"]["entry"]*of["mean"]<0:
            contradiction.append(r)
    add("Chronological counterexample",contradiction)
    return out


def atlas(root, dates, joint, risk, pairs, grids, windows, admitted, later, cases):
    folder=root/"atlas"
    folder.mkdir()

    def doc(title, body):
        return ('<!doctype html><html lang="en"><meta charset="utf-8"><title>'+escape(title)+'</title>'
                '<style>body{font:15px system-ui;color:#203137;margin:2em}main{max-width:1350px;margin:auto}'
                'table{border-collapse:collapse;width:100%;font-size:13px}td,th{padding:.35em;border-bottom:1px solid #cbd8d6;'
                'text-align:right}nav a{display:inline-block;margin:.4em}svg{background:#f1f6f5;width:100%}</style>'
                '<main>'+body+'</main></html>')

    def fmt(v):
        return escape("—" if v is None else f"{v:.2f}" if isinstance(v,float) else str(v))

    def table(headers, data):
        return "<table><tr>"+"".join("<th>"+fmt(h)+"</th>" for h in headers)+"</tr>"+"".join(
            "<tr>"+"".join("<td>"+fmt(x)+"</td>" for x in line)+"</tr>" for line in data)+"</table>"

    def clock(t):
        return f"{t//3600:02d}:{t%3600//60:02d}" if t is not None else "—"

    def chart(day, features):
        candles=sorted((r for r in grids[day].values() if r["candle"] and 34200<=r["at"]<43200),key=lambda r:r["at"])
        limits=[r["candle"][k] for r in candles for k in ("low","high","vwap") if r["candle"][k] is not None]
        if not limits:
            return ""
        lo,hi=min(limits),max(limits)
        xx=lambda t:20+(t-34200)*940/9000
        yy=lambda v:255-235*(v-lo)/(hi-lo or 1)
        lines=[]
        for r in candles:
            bar=r["candle"]
            t=xx(r["at"])
            o,c,h,l=(yy(bar[k]) for k in ("open","spx","high","low"))
            color="#087961" if c<=o else "#a83e55"
            lines.append(f'<line x1="{t:.2f}" x2="{t:.2f}" y1="{h:.2f}" y2="{l:.2f}" stroke="{color}"/>')
            lines.append(f'<rect x="{t-4:.2f}" y="{min(o,c):.2f}" width="8" height="{max(1,abs(c-o)):.2f}" fill="{color}"/>')
        def poly(values,color):
            pts=" ".join(f"{xx(t):.2f},{yy(v):.2f}" for t,v in values if v is not None)
            return f'<polyline points="{pts}" stroke="{color}" fill="none" stroke-width="2"/>'
        lines.append(poly([(r["at"],r["candle"]["vwap"]) for r in candles],"#59696e"))
        for pos,color in ((0,"#614b83"),(.25,"#16888c"),(.75,"#bd7016"),(1,"#614b83")):
            lines.append(poly([(r["entry"],r["low"]+pos*(r["high"]-r["low"])) for r in features
                               if r["low"] is not None and r["high"] is not None],color))
        return '<svg viewBox="0 0 980 270" role="img" aria-label="SPX candles, VWAP and observable quarter boundaries">'+"".join(lines)+"</svg>"

    links=" ".join(f'<a href="{d}.html">{d}</a>' for d in dates)
    listed=[]
    for case in cases:
        q=case["identity"]
        label=fmt(case["category"])
        if q:
            times=", ".join(clock(q[k]) for k in ("entry","exposure","reference","later") if k in q)
            label+=f' <a href="{q["day"]}.html">{q["day"]} {times} {q["side"]}</a>'
        else:
            label+=" — no supported case"
        listed.append("<li>"+label+"</li>")
    (folder/"index.html").write_text(doc("MR023 daily atlas","<h1>MR023 daily atlas</h1><nav>"+links+
        "</nav><h2>Representative cases</h2><ol>"+"".join(listed)+"</ol>"),encoding="utf-8")
    daily=defaultdict(list)
    for r in joint.values():
        daily[r["day"]].append(r)
    for d in dates:
        records=daily[d]
        features=[r["feature"] for r in records]
        body=f'<a href="index.html">All dates and cases</a><h1>{d}</h1><h2>Decision-time SPX observations</h2>'
        body+=chart(d,[f for f in features if f["side"]=="PUT"])
        body+="<p>Gray VWAP. Purple running extrema. Teal lower quarter and amber upper quarter.</p>"
        body+=table(("Time","Side","Location","Episode","New extreme","Completed adverse excursion","Signed session displacement",
                     "Episode expansion","Age","Stage","Distance from extreme","Position identity"),
            [(clock(x["entry"]),x["side"],x["location"],x["episode"],x["new"],x["session_excursion"],x["session_displacement"],
              x["episode_expansion"],x["episode_age"],x["stage"],x["distance"],x["position_id"]) for x in features])
        body+="<h2>Retrospective pairs and future observation windows</h2>"
        body+=table(("Source","Side","No-new","New","Order","No-new fixed window","New fixed window","Shared intersection","Later-start window",
                     "Entry risk difference","Expansion difference","Retracement difference"),
            [(r["population"],r["side"],clock(r["exposure"]),clock(r["reference"]),r["order"],
              ", ".join(map(clock,(risk[d,r["exposure"],r["side"]]["paths"]["15"] or {}).get("timestamps",[]))),
              ", ".join(map(clock,(risk[d,r["reference"],r["side"]]["paths"]["15"] or {}).get("timestamps",[]))),
              ", ".join(map(clock,r["shared"]["intersection"]["timestamps"])),
              ", ".join(map(clock,r["shared"]["common_later"]["timestamps"])),
              *((r["own"] or {}).get(k) for k in ("entry","expansion","retracement"))) for r in pairs if r["day"]==d
              and r["population"] in ("original","selected")])
        body+="<h2>Future observed 15-minute SPX outcomes</h2>"
        body+=table(("Time","Side","Entry risk","Expansion risk","Retracement","Extreme break"),
            [(clock(r["entry"]),r["side"],*(p.get(k) for k in ("entry","expansion","retracement","break"))) for r in records
             for p in [(risk[d,r["entry"],r["side"]]["paths"]["15"] or {})]])
        body+="<h2>Archived PCV2 outcomes and hindsight opportunity labels</h2>"
        body+=table(("Time","Side","Frozen MR021 admission","Short strike","Baseline payoff","Conservative payoff","Favorable window","Stable zone"),
            [(clock(r["entry"]),r["side"],(d,r["entry"],r["side"]) in admitted,r["lifecycle"]["position"]["short"],
              frame_for(r,"baseline")["pnl"],frame_for(r,"conservative")["pnl"],r["opportunity"]["window_id"],
              r["opportunity"]["zone_id"]) for r in records if r["lifecycle"]])
        body+=table(("Side","Window identity","Start","End","Marks"),[(w["side"],w["window_id"],clock(w["start"]),clock(w["end"]),
                     w["marks"]) for w in windows if w["day"]==d and w["status"]=="favorable"])
        body+="<h2>Original MR021 later favorable observations</h2>"
        body+=table(("Side","Frozen entry","Later mark","Episode","Entry risk difference","Expansion difference","Retracement difference"),
            [(r["side"],clock(r["entry"]),clock(r["later"]),r["episode"],*((r["own"] or {}).get(k) for k in
                ("entry","expansion","retracement"))) for r in later if r["day"]==d])
        (folder/f"{d}.html").write_text(doc(f"MR023 {d}",body),encoding="utf-8")
    return ["atlas/index.html",*(f"atlas/{d}.html" for d in dates)]


def run():
    a,m,freeze=guard()
    dates=m["dates"]
    m22,mm22,_=mr022_guard()
    _,_,s,sm,_=sources()
    f21,fm21,_=mr021_frozen()
    x21,xm21=run_manifest(MR021_ROOT,receipt(MR021_REL+"/analysis-receipt.json"),"analysis")
    x22,xm22=run_manifest(MR022_ROOT,receipt(MR022_REL+"/analysis-receipt.json"),"complete")
    p,pm=verified(receipt(PC_REL+"/revaluation-receipt.json"),"revaluation")
    stop,stop_m=run_manifest(MARKET_ROOT,receipt(MARKET_REL+"/joined-receipt.json"),"joined")
    if any(r["dates"]!=dates for r in (sm,fm21,pm,mm22)):
        raise ValueError("MR023 common authorized calendar differs")
    cells=keyed(rows(s,sm,"construction.jsonl.gz"),("day","entry","side"))
    windows=rows(p,pm,"opportunity-windows.jsonl.gz")
    zones=rows(p,pm,"robust-zones.jsonl.gz")
    positions,labels=linked(rows(p,pm,"positions.jsonl.gz"),cells,windows,zones)
    opportunity_tape(rows(p,pm,"opportunity-cells.jsonl.gz"),labels)
    stops={(r["id"],r["scenario"]):r for r in rows(stop,stop_m,"stop-buffer.jsonl.gz")}
    causal=rows(a,m,"movement-features.jsonl.gz")
    rt=keyed(rows(a,m,"risk.jsonl.gz"),("day","entry","side"))
    r22=keyed(rows(m22,mm22,"risk.jsonl.gz"),("day","entry","side"))
    joint=enrich([r for r in causal if r["scheduled"]],r22,positions,labels,stops)
    if len(joint)!=7104 or Counter(r["side"] for r in joint.values() if r["lifecycle"])!=Counter(PUT=2827,CALL=2368):
        raise ValueError("MR023 PCV2 correspondence did not preserve selections")
    frozen={(r["day"],r["side"]):r["admission"] for r in rows(f21,fm21,"schedule.jsonl.gz") if r["role"]=="E" and r["admission"]}
    books={(r["day"],r["side"],r["scenario"]):r for r in rows(x21,xm21,"books.jsonl.gz") if r["role"]=="E" and r["position"]}
    admitted={}
    for (d,side),identity in frozen.items():
        item=joint[d,identity["entry"],side]
        if identity["position_id"]!=item["lifecycle"]["position"]["position_id"]:
            raise ValueError("MR021 admission ID differs")
        for scenario in SCENARIOS:
            book=books[d,side,scenario]
            if item["lifecycle"]["position"]!=book["position"] or frame_for(item,scenario)!=book["outcome"]:
                raise ValueError("original MR021 admission lifecycle differs")
        admitted[d,identity["entry"],side]=item
    if Counter(s for d,t,s in admitted)!=Counter(PUT=87,CALL=109):
        raise ValueError("MR021 admission census differs")
    old=rows(x22,xm22,"later.jsonl.gz")
    old21=rows(x21,xm21,"later-opportunities.jsonl.gz")
    counterpart={(r["day"],r["side"]):r for r in old21}
    for r in old:
        o=counterpart[r["day"],r["side"]]
        if (r["entry"],r["later"],r["window"],r["cap_only"])!=(o["entry"],o["later"],o["window"],o["cap_only"]):
            raise ValueError("original MR021 later opportunity identity differs")
    pairs=rows(a,m,"risk-decomposition-pairs.jsonl.gz")
    movement=rows(a,m,"movement-matches.jsonl.gz")
    matched,description,raw=correspondence(pairs,movement,joint,rt,BlockSummary(dates))
    bases,coverage,favorable,onsets,onset_summary=opportunity(raw,joint,windows,rt,dates)
    ordering=json.loads(artifact(a,m,"ordering.json"))
    observed,audit=market_inputs()
    if observed!=dates:
        raise ValueError("unauthorized atlas calendar")
    grids={d:market_profile(d,audit)[0] for d in dates}
    bar_maps={d:{r["at"]:r["candle"] for r in grids[d].values() if r["candle"]} for d in dates}
    later,later_summary=later_diagnosis(joint,rt,old,admitted,bar_maps)
    cases=select_cases(joint,pairs,later,list(admitted.values()),rt,ordering)
    original_marks={(r["day"],r[k],r["side"]) for r in pairs if r["population"]=="original"
                    for k in ("exposure","reference")}
    cohorts=defaultdict(list)
    for k,r in joint.items():
        f=r["feature"]
        if not f["inside"]:
            continue
        for name,include in (("quarter",True),("feasible",bool(r["lifecycle"])),("original_MR021",k in admitted),
                             ("original_MR022_matched",k in original_marks),("first_episode_feasible",f["first_episode_feasible"]),
                             ("subsequent_episode_feasible",f["subsequent_episode_feasible"])):
            if include:
                cohorts[r["side"],name].append(r)
    strike={s+"/"+name:dist([r["lifecycle"]["position"]["distance"] for r in cohort if r["lifecycle"]])
            for (s,name),cohort in sorted(cohorts.items())}
    summary={"strike_distance_by_cohort":strike,"opportunity":bases,"later":later_summary,"onset":onset_summary,
             "source_counts":{"sessions":len(dates),"construction":len(cells),"positions":len(positions),
                              "admissions":len(admitted),"later":len(later),"favorable_windows":sum(w["status"]=="favorable" for w in windows)},
             "market_classifications":{s:ordering["selected/"+s]["interaction"]["classification"] for s in SIDES}}
    meta={"market_commit":freeze,"market_hashes":m["outputs_sha256"],"dates":dates,
          "code":fingerprints(("movement_outcomes.py",)),
          "source":{"selection":sm["outputs_sha256"]["construction.jsonl.gz"],"valuation":pm["outputs_sha256"],
                    "mr021_books":xm21["outputs_sha256"]["books.jsonl.gz"],"mr021_later":xm21["outputs_sha256"]["later-opportunities.jsonl.gz"],
                    "mr022_later":xm22["outputs_sha256"]["later.jsonl.gz"],"mr020_stops":stop_m["outputs_sha256"]["stop-buffer.jsonl.gz"]}}
    publish("complete",meta,{"results.json":summary,"cases.json":cases,"matched-correspondence.json":matched,
                            "descriptive-correspondence.json":description,"coverage.json":coverage},
            {"pcv2-correspondence.jsonl.gz":[{k:v for k,v in r.items() if k not in ("feature","paths","stop_detail")} for r in joint.values()],
             "favorable-members.jsonl.gz":favorable,"opportunity-onsets.jsonl.gz":onsets,"later-opportunities.jsonl.gz":later,
             "mr021-admissions.jsonl.gz":[{k:r[k] for k in ("day","entry","side","lifecycle","opportunity")} for r in admitted.values()]},
             lambda root:atlas(root,dates,joint,rt,pairs,grids,windows,admitted,later,cases))


if __name__=="__main__":
    run()
