"""MR022 causal feature calculation, retrospective matching and price-only freeze."""
from collections import Counter, defaultdict, deque
from datetime import datetime, timezone
from statistics import mean
from uuid import uuid4
import json

from chronological_source import entry_guard as mr017_guard, market_features
from context_signals.source import market_inputs
from displacement_features import exact, history_for, raw_volume, trend
from displacement_market import HORIZONS, dist, flags, weakness
from displacement_source import keyed
from location_admission import (REPO, SIDES, frozen as mr021_guard, run_manifest, signal,
                                sources as mr021_sources, validate_census)
from location_metrics import correct_family, estimate, path_summary, share
from morning.audit import SHARED_RESEARCH
from pattern_discovery.stats import BlockSummary, chronology
from phase1.pricing import git
from phase1.reporting import write_json
from post_open.source import read_bytes
from practical_source import market_profile, rows
from risk_discovery_market import SIGN, completed_range
from run_mr013_market import artifact, digest, tape
from underlying_risk.source import file_blob, fingerprints, git_blob

PREREG = "abe8ae768a8a4da8041baa711a50df9b98f1c4da"
BASE = "6e7950c9e821cc7fb16baa58f724e1d907483be7"
STUDY = "MR022-conditional-momentum-exhaustion"
REL = "market-research/strategies/odte-spx-credit-spread/studies/" + STUDY
ROOT = SHARED_RESEARCH / STUDY / "runs"
FREEZE = REL + "/market-freeze.json"
HYPOTHESES = ("H01","H02","H03","H04","H05","H06")
BASIC = {"range15":5., "range30":5., "location":.10}


def registration():
    if git(REPO,"symbolic-ref","--short","HEAD")!="track-b/initialize-market-research" or (
        git(REPO,"merge-base",PREREG,"HEAD")!=PREREG):
        raise ValueError("MR022 branch or registration differs")
    output={}
    for name in ("specification.md","configuration.json"):
        p=REL+"/"+name
        b=git_blob(PREREG,p)
        if file_blob(p)!=b:
            raise ValueError("registered MR022 document changed")
        output[p]=digest(b)
    return output


def parent_receipt(path):
    b=git_blob(BASE,path)
    if file_blob(path)!=b:
        raise ValueError(f"parent receipt differs: {path}")
    return json.loads(b)


def publish(stage, meta, tables, streams, render=None):
    pin=registration()
    run=ROOT/(datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")+"-"+uuid4().hex[:10])
    if run.resolve()!=run:
        raise ValueError("invalid output root")
    run.mkdir(parents=True,exist_ok=False)
    for name,value in tables.items():
        write_json(run/name,value)
    for name,values in streams.items():
        tape(run/name,values)
    assets=render(run) if render else []
    write_json(run/"manifest.json",meta|{"stage":stage,"status":"completed","run_id":run.name,
        "prereg":PREREG,"registration":pin,"outputs_sha256":{n:digest(read_bytes(run/n)) for n in (*tables,*streams,*assets)}})
    print(run.name,flush=True)


def guard():
    registration()
    commit=git(REPO,"log","-1","--format=%H","--",FREEZE)
    if not commit or commit==PREREG or git(REPO,"merge-base",PREREG,commit)!=PREREG:
        raise ValueError("commit the reproduced MR022 market-only findings before outcome access")
    b=git_blob(commit,FREEZE)
    if b!=file_blob(FREEZE):
        raise ValueError("MR022 freeze receipt changed")
    r=json.loads(b)
    a,am=run_manifest(ROOT,r,"market")
    z,zm=run_manifest(ROOT,r["reproduction"],"market")
    if a==z or am["outputs_sha256"]!=zm["outputs_sha256"]:
        raise ValueError("MR022 market reproduction differs")
    for root,m in ((a,am),(z,zm)):
        if m["registration"]!=registration() or m["option_outcomes_accessed"] or m["code"]!=fingerprints(("momentum_market.py",)):
            raise ValueError("invalid market isolation or code binding")
        for name,h in m["code"].items():
            if digest(git_blob(commit,name))!=h:
                raise ValueError("archived market source differs")
        for name in m["outputs_sha256"]:
            artifact(root,m,name)
    return a,am,commit


def running(grid, side):
    extreme=last=None
    values={}
    edge,sign=("low",-1) if side=="PUT" else ("high",1)
    for t,r in sorted(grid.items()):
        if not r["candle"]:
            continue
        v=r["candle"][edge]
        new=sign*(v-extreme)>0 if extreme is not None else None
        if new:
            last=t
        if new or extreme is None:
            extreme=v
        values[t]={"extreme":extreme,"new":new,"last":last,"at":r["at"]}
    return values


def expansion(recent,prior):
    if recent is None or prior is None:
        return "E6"
    if min(recent,prior)<0:
        raise ValueError("nonmonotonic running adverse extreme")
    if prior==0:
        return "E4" if recent>0 else "E5"
    if recent==0:
        return "E3"
    return "E2" if recent<prior else "E1"


def velocity(recent,prior):
    if recent is None or prior is None:
        return "V5"
    if prior<=0:
        return "V4"
    return "V3" if recent<=0 else "V2" if recent<prior else "V1"


def momentum_state(e,v,recent):
    if e=="E6" or v=="V5":
        return "M6"
    if recent<0:
        return "M4"
    if e in ("E1","E4") and v=="V1":
        return "M1"
    if (e=="E2" or v=="V2") and (e,v) not in (("E2","V1"),("E1","V2")):
        return "M2"
    if e in ("E3","E5") and recent==0:
        return "M3"
    return "M5"


def bar_features(grid, run, t, at, side):
    sign=SIGN[side]
    now=run.get(t)
    w15,w30=(exact(grid,t,i,at) for i in (15,30))
    def freq(minutes, support):
        if not support:
            return None
        events=[run[k]["new"] for k in range(t-minutes*60+300,t+300,300)]
        return sum(events) if all(x is not None for x in events) else None
    a=sign*(now["extreme"]-run[t-900]["extreme"]) if w15 else None
    b=sign*(run[t-900]["extreme"]-run[t-1800]["extreme"]) if w30 else None
    if (a is not None and a<0) or (b is not None and b<0):
        raise ValueError("negative observed boundary expansion")
    recent,prior=None,None
    if w15:
        close=[r["candle"]["spx"] for r in w15]
        recent=sign*(close[3]-close[2])/5
        prior=sign*(close[2]-close[0])/10
    e,v=expansion(a,b),velocity(recent,prior)
    return {"new":now["new"] if now else None,"since":(t-now["last"])/60 if now and now["last"] is not None else None,
            "extreme_history":"observed" if now and now["last"] is not None else "left_censored" if now else "unknown",
            "count15":freq(15,w15),"count30":freq(30,w30),"recent_expansion":a,"prior_expansion":b,
            "expansion_change":a-b if None not in (a,b) else None,"ratio":a/b if a is not None and b else None,
            "expansion":e,"recent_velocity":recent,"prior_velocity":prior,
            "velocity_change":recent-prior if recent is not None else None,"velocity":v,"state":momentum_state(e,v,recent)}


def features_for(day, grid, previous, market, old, admissions, cells, extreme_archive):
    history=history_for(grid,previous,day)
    run={s:running(grid,s) for s in SIDES}
    for t,x in sorted(grid.items()):
        if not 35100<=t<43200 or t not in history:
            continue
        at=x["at"]
        f=market.get((day,at))
        if at>=36000 and f is None:
            continue
        q=old.get((day,at))
        h=history[t]
        vol=trend(t,history)
        if q:
            if (q["participation"]["relative"],q["participation"]["trends"],q["participation"]["rsi"])!=(h["relative"],vol,h["rsi"]):
                raise ValueError(f"MR016 RSI/relative-volume parity failed {day}/{at}")
        if not x["candle"] and not f:
            continue
        anchor=x["candle"]
        spot=anchor["spx"] if anchor else None
        hi,lo=(run[s].get(t,{}).get("extreme") for s in ("CALL","PUT"))
        loc=(spot-lo)/(hi-lo) if None not in (spot,hi,lo) and hi>lo else None
        if f and (loc!=f["location"] or hi!=f["session_high"] or lo!=f["session_low"]):
            raise ValueError(f"MR020 location or extrema differ {day}/{at}")
        for side in SIDES:
            key=(day,at,side)
            state=bar_features(grid,run[side],t,at,side)
            mark=admissions.get(key)
            inside=signal(loc,side)
            if f and (inside!=mark["qualifies"] or (state["new"] is not None and
                       state["new"]!=extreme_archive[key]["latest_bar_new_extreme"])):
                raise ValueError(f"MR021 quarter or strict extreme differs {key}")
            w=exact(grid,t,30,at)
            disp=SIGN[side]*(spot-w[0]["candle"]["spx"])/spot*10000 if w else None
            old_disp=q["directions"][side]["displacement_30"] if q else disp
            if disp!=old_disp:
                raise ValueError("MR016 displacement parity failed")
            prior_rsi=history.get(t-900,{}).get("rsi",{}).get("6")
            change=h["rsi"]["6"]-prior_rsi if None not in (h["rsi"]["6"],prior_rsi) and exact(grid,t,15,at) else None
            weak=-SIGN[side]*change if change is not None else None
            if q and weak!=weakness(q,side):
                raise ValueError(f"MR016 directional RSI parity failed {key}")
            pos=cells[key]["position"] if key in cells else None
            ep=mark["episode"] if mark else None
            episode_start=int(ep.rsplit("/",1)[1]) if ep else None
            r15,r30=(f["ranges"]["15"],f["ranges"]["30"]) if f else (
                completed_range(grid,t,15,at),completed_range(grid,t,30,at))
            yield {"schema":"MR022/momentum/1","day":day,"entry":at,"nominal":t,"side":side,"scheduled":bool(f),
                   "segment":f["segment"] if f else None,"core":bool(f and f["core"]),"spot":spot,"high":hi,"low":lo,
                   "location":loc,"inside":inside,"range15":r15,"range30":r30,"L1":inside is True and None not in (r15,r30),
                   "position_id":pos["position_id"] if pos else None,"construction":cells[key]["transition"] if key in cells else None,
                   "episode":ep,"episode_age":(at-episode_start)/60 if ep else None,
                   "episode_left_censored":mark["left_censored"] if mark else None,
                   "opening":bool(f and f["opening"]),"vix":f.get("vix_level") if f else None,
                   "context":{k:f.get(k) for k in ("indicators","gamma","vwap_distance","or_state")} if f else {},
                   "displacement":old_disp,"legacy_deceleration":flags(q,side)["deceleration"] if q else None,
                   "rsi6":h["rsi"]["6"],"rsi14":h["rsi"]["14"],"rsi_weakening":weak,
                   "volume_raw":h["raw"],"relative_volume":h["relative"],"volume_reference":h["reference_valid"],
                   "volume_status":h["status"],"volume_trend":vol["relative"],"volume_raw_trend":vol["raw"],"volume_weakening":vol["decline"],
                   **state}


def exposure(f,name):
    if not f["inside"]:
        return None
    if name=="H01":
        return not f["new"] if f["new"] is not None else None
    if name=="H02":
        n=f["since"]
        return n>=10 if n is not None and (n==0 or n>=10) else None
    if name in ("H03","H03-stopped"):
        target="E2" if name=="H03" else "E3"
        return f["expansion"]==target if f["expansion"] in (target,"E1") else None
    if name=="H04":
        return f["velocity"]=="V2" if f["velocity"] in ("V1","V2") else None
    if f["displacement"] is None or f["displacement"]<10 or f["new"] is None or f["velocity"]=="V5":
        return None
    v=f["rsi_weakening"]
    return (v>0 if v is not None else None) if name=="H05" else f["volume_weakening"]


def limits(name, sensitivity):
    cal=BASIC.copy()
    same=[]
    clock=None
    if sensitivity=="strict":
        cal={"range15":2.5,"range30":2.5,"location":.05}
        clock=600
    if sensitivity=="displacement" or name in ("H05","H06"):
        cal["displacement"]=10.
    if sensitivity=="episode":
        same.append("episode")
    if name.startswith("H03"):
        cal["prior_expansion"]=5.
    if name=="H04":
        cal["prior_velocity"]=.5
    if name in ("H05","H06"):
        same+=["new","velocity"]
        cal["recent_velocity"]=.5
    return cal,same,clock


def match(treated, control, cal=None, same=(), clock=None):
    cal=BASIC if cal is None else cal
    bins=defaultdict(list)
    for b in control:
        bins[b["day"],b["side"],b["segment"]].append(b)
    for a in sorted(treated,key=lambda r:(r["day"],r["entry"],r["side"])):
        candidates=[]
        for b in bins[a["day"],a["side"],a["segment"]]:
            dt=abs(a["entry"]-b["entry"])
            if (clock is not None and dt>clock) or any(a[k] is None or a[k]!=b[k] for k in same):
                continue
            diffs={k:a[k]-b[k] for k in cal if a[k] is not None and b[k] is not None}
            if len(diffs)!=len(cal) or any(abs(v)>cal[k]+1e-12 for k,v in diffs.items()):
                continue
            cost=sum(abs(v)/cal[k] for k,v in diffs.items())
            candidates.append((cost,dt,b["entry"],b))
        if candidates:
            cost,dt,_,b=min(candidates,key=lambda c:c[:3])
            yield {"day":a["day"],"side":a["side"],"exposure":a["entry"],"reference":b["entry"],"cost":cost,"clock_delta":dt,
                   "balance":{k:a[k]-b[k] if None not in (a[k],b[k]) else None
                              for k in ("location","range15","range30","displacement","episode_age","recent_velocity","prior_expansion")}}


def gates_for(n, main, rapid, tail, wide, p):
    return {"pairs":n>=30,"dates":main["sessions"]>=20,
            "magnitude":main["mean"] is not None and main["mean"]<=-2,
            "interval":main["ci_high"] is not None and main["ci_high"]<0,"p":p is not None and p<.05,
            "rapid":rapid is not None and rapid<=-.05,
            "periods":sum(r["mean"]<0 for r in main["chronology"].values())>=2,
            "tail":tail is not None and wide is not None and tail<5 and wide<.10}


def classify(g, main):
    if not g["pairs"] or not g["dates"]:
        return "Insufficient support"
    if all(g.values()):
        return "Supported exploratory association"
    if (main["ci_low"] is not None and main["ci_low"]>0) or not g["tail"]:
        return "Contradictory or adverse"
    if g["magnitude"] or g["interval"]:
        return "Promising but inconclusive"
    return "Not practically supported"


def horizon_stats(pairs,risk,h,blocks):
    g=[(d["day"],risk[d["day"],d["exposure"],d["side"]]["paths"].get(h),
                  risk[d["day"],d["reference"],d["side"]]["paths"].get(h)) for d in pairs]
    g=[(d,a,b) for d,a,b in g if a and b]
    obs=[{"day":d,"adverse":a["adverse"]-b["adverse"],"rapid":int(a["adverse"]>10)-int(b["adverse"]>10),
          "wide":int(a["adverse"]>20)-int(b["adverse"]>20)} for d,a,b in g]
    def group_est(k,orientation=None):
        grouped=defaultdict(list)
        for r in obs:
            grouped[r["day"]].append(r[k])
        p=blocks.evaluate(grouped)
        nominal=p["p_normal_block"]
        p["directional_p"]=None if orientation is None or nominal is None else (
            nominal/2 if p["mean"]*orientation>=0 else 1-nominal/2)
        return p
    left,right=(path_summary([r[i] for r in g]) for i in (1,2))
    p95=left["adverse_bp"]["p95"]-right["adverse_bp"]["p95"] if g else None
    return {"pairs":len(g),"primary":group_est("adverse",-1),"rapid":group_est("rapid"),"wide":group_est("wide"),
            "both":(left,right),"p95_delta_bp":p95,"pooled_difference":mean(r["adverse"] for r in obs) if obs else None}


def tail_interval(pairs,risk,blocks):
    import numpy as np
    g=[(p["day"],risk[p["day"],p["exposure"],p["side"]]["paths"]["15"],
                 risk[p["day"],p["reference"],p["side"]]["paths"]["15"]) for p in pairs]
    g=[(d,a["adverse_bp"],b["adverse_bp"]) for d,a,b in g if a and b]
    if not g:
        return None
    indices={d:i for i,d in enumerate(blocks.dates)}
    i,x,y=zip(*[(indices[d],a,b) for d,a,b in g])
    samples=[]
    for w in blocks.weights.astype(int)[:,list(i)]:
        if w.sum():
            samples.append(np.quantile(np.repeat(x,w),.95)-np.quantile(np.repeat(y,w),.95))
    return np.quantile(samples,[.025,.975]).tolist()


def compare(ft,risk,dates):
    blocks=BlockSummary(dates)
    summary,ledger=[],[]
    for side in SIDES:
        population=[f for f in ft.values() if f["side"]==side and f["L1"] and f["scheduled"]]
        for name in (*HYPOTHESES,"H03-stopped"):
            yes,no=([r for r in population if exposure(r,name) is x] for x in (True,False))
            layers=("main","displacement","episode","strict") if name=="H01" else ("main",)
            for layer in layers:
                linked=list(match(yes,no,*limits(name,layer)))
                ledger.extend(r|{"hypothesis":name,"layer":layer} for r in linked)
                horizons={h:horizon_stats(linked,risk,h,blocks) for h in HORIZONS}
                main=horizons["15"]
                if layer=="main":
                    main["p95_ci"]=tail_interval(linked,risk,blocks)
                refs=Counter((r["day"],r["reference"]) for r in linked)
                groups=defaultdict(list)
                for r in linked:
                    f=ft[r["day"],r["exposure"],side]
                    v=f["vix"]
                    for kind,label in (("opening","complete" if f["opening"] else "incomplete"),
                                       ("month",f["day"][:7]),("clock",str(f["segment"])),("core","core" if f["core"] else "extension"),
                                       ("vix","unknown" if v is None else "<15" if v<15 else "15–25" if v<25 else ">=25"),
                                       ("episode_start","left_censored" if f["episode_left_censored"] else "fresh")):
                        groups[kind+"/"+label].append(r)
                common=[r for r in linked if all(risk[r["day"],r[k],side]["paths"].get(h) for k in ("exposure","reference") for h in HORIZONS)]
                raw=None
                if name=="H01" and layer=="main":
                    x,y=defaultdict(list),defaultdict(list)
                    for seq,target in ((yes,x),(no,y)):
                        for f in seq:
                            p=risk[f["day"],f["entry"],side]["paths"]["15"]
                            if p:
                                target[f["day"]].append(p["adverse"])
                    raw=blocks.evaluate({d:[mean(x[d])-mean(y[d])] for d in x.keys()&y.keys()})
                    raw["pooled"]=mean(v for g in x.values() for v in g)-mean(v for g in y.values() for v in g)
                    raw["arms"]=[sum(map(len,x.values())),sum(map(len,y.values()))]
                summary.append({"side":side,"hypothesis":name,"layer":layer,"eligible_yes":len(yes),"eligible_no":len(no),
                   "feature_unknown_or_outside_contrast":len(population)-len(yes)-len(no),"pairs":len(linked),"unmatched":len(yes)-len(linked),
                   "unmatched_references":len(no)-len(refs),"unique_references":len(refs),"reuse":len(linked)-len(refs),
                   "maximum_reuse":max(refs.values(),default=0),"exposure_episodes":len({ft[r["day"],r["exposure"],side]["episode"] for r in linked}),
                   "reference_episodes":len({ft[r["day"],r["reference"],side]["episode"] for r in linked}),
                   "balance":{k:dist([r["balance"][k] for r in linked]) for k in ("range15","range30","location","displacement","episode_age","recent_velocity","prior_expansion")},
                   "clock_gap":dist([r["clock_delta"] for r in linked]),"horizons":horizons,
                   "common_horizons":{h:horizon_stats(common,risk,h,blocks) for h in HORIZONS},
                   "strata":{k:horizon_stats(v,risk,"15",blocks) for k,v in sorted(groups.items())},
                   "leave_month":{month:horizon_stats([r for r in linked if not r["day"].startswith(month)],risk,"15",blocks)["primary"]
                                 for month in sorted({d[:7] for d in dates})},"raw":raw})
    secondary=[r["horizons"]["15"]["primary"] for r in summary if r["layer"]=="main" and r["hypothesis"]!="H03-stopped"
               and (r["side"],r["hypothesis"])!=("PUT","H01")]
    if len(secondary)!=11:
        raise ValueError("registered Holm family size differs")
    correct_family(secondary)
    for r in summary:
        q=r["horizons"]["15"]
        p=q["primary"]
        selected=p["directional_p"] if (r["side"],r["hypothesis"],r["layer"])==("PUT","H01","main") else p.get("holm_p")
        if r["layer"]=="main" and r["hypothesis"]!="H03-stopped":
            g=gates_for(q["pairs"],p,q["rapid"]["mean"],q["p95_delta_bp"],q["wide"]["mean"],selected)
            r.update(gates=g,classification=classify(g,p))
    return summary,ledger


def transitions(tape_):
    recent={}
    previous={}
    out=[]
    for r in tape_:
        if not r["episode"]:
            continue
        ep=r["episode"]
        p=previous.get(ep)
        new=r["state"]
        if p and r["nominal"]==p["nominal"]+300 and p["state"]!="M6" and new!="M6":
            age=(p["entry"]-recent[ep])/60
            out.append({"day":r["day"],"side":r["side"],"entry":r["entry"],"episode":ep,"age":r["episode_age"],
                        "location":r["location"],"range":r["high"]-r["low"],"previous_state":p["state"],"state":new,
                        "previous_state_duration":age,"since":r["since"],"event":p["state"]+"→"+new})
            if p["state"]!=new:
                recent[ep]=r["entry"]
        else:
            recent[ep]=r["entry"]
        previous[ep]=r
    return out


def bins_summary(conditional,risk,dates):
    blocks=BlockSummary(dates)
    result={}
    for k,g in sorted(conditional.items()):
        values=defaultdict(list)
        q=[]
        for r in g:
            p=risk[r["day"],r["entry"],r["side"]]["paths"]["15"]
            if p:
                q.append(p)
                values[r["day"]].append(p["adverse"])
        result[k]={"marks":len(g),"dates":len({r["day"] for r in g}),"risk15":path_summary(q),
                   "equal_date":blocks.evaluate(values),"clock":dist([r["entry"] for r in g]),
                   "range30":dist([r.get("range30") for r in g]),"location":dist([r.get("location") for r in g]),
                   "displacement":dist([r.get("displacement") for r in g])}
    return result


def run():
    registration()
    m,mm,s,sm,selection=mr021_sources()
    a,am,admission=mr021_guard()
    old_run,old_m,mr016=market_features()
    _,mr017,mr017_commit=mr017_guard()
    dates,audit=market_inputs()
    if any(q["dates"]!=dates for q in (mm,sm,am,old_m,mr017)):
        raise ValueError("parent dates mismatch")
    features=rows(m,mm,"causal.jsonl.gz")
    cell=keyed(rows(s,sm,"construction.jsonl.gz"),("day","entry","side"))
    market,selected=validate_census(dates,features,cell)
    risk=keyed(rows(m,mm,"risk.jsonl.gz"),("day","entry","side"))
    if set(risk)!=set(cell):
        raise ValueError("market risk tape identities mismatch")
    old=keyed(rows(old_run,old_m,"causal-features.jsonl.gz"),("day","entry"))
    if set(old)!=set(market):
        raise ValueError("MR016/MR020 causal identities mismatch")
    admission_marks=keyed([r for r in rows(a,am,"decisions.jsonl.gz") if r["role"]=="E"],("day","entry","side"))
    episodes=rows(a,am,"episodes.jsonl.gz")
    original=keyed([r for r in rows(a,am,"schedule.jsonl.gz") if r["role"]=="E" and r["admission"]],("day","side"))
    # MR021 pre-payoff decisions contain episode identities; verify strict extreme flags directly from its market definition.
    from location_diagnostics import extrema
    calendar=deque(maxlen=20)
    tape_=[]
    for d in dates:
        grid,_=market_profile(d,audit)
        fday=[r for (day,_),r in market.items() if day==d]
        prior=extrema(grid,fday,SIDES)
        tape_.extend(features_for(d,grid,calendar,market,old,admission_marks,cell,prior))
        calendar.append({k:raw_volume(v) for k,v in grid.items()})
    ft=keyed(tape_,("day","entry","side"))
    scheduled=[r for r in tape_ if r["scheduled"]]
    if len(scheduled)!=7104 or {(r["day"],r["entry"],r["side"]) for r in scheduled}!=set(cell):
        raise ValueError("causal census mismatch")
    census={}
    bins=defaultdict(list)
    for side,expected in (("PUT",(818,652,617,222,87)),("CALL",(1318,861,796,249,109))):
        g=[r for r in scheduled if r["side"]==side and r["inside"]]
        ep=[r for r in episodes if r["side"]==side]
        actual=(len(g),sum(bool(r["position_id"]) for r in g),sum(bool(r["position_id"] and r["L1"]) for r in g),
                len(ep),sum(s==side for _,s in original))
        if actual!=expected:
            raise ValueError(f"MR021 conditional identity counts differ: {actual}")
        census[side]=dict(zip(("L0","L2","L3","episodes","L4"),actual))|{"L1":sum(r["L1"] for r in g),
             "history_loss":sum(not r["L1"] for r in g),"members_per_episode":dict(Counter(r["origin"] for r in ep)),
             "known":{key:sum(r[key] is not None for r in g) for key in
                      ("new","since","count15","count30","ratio","rsi_weakening","rsi6","relative_volume","volume_weakening")},
             "opening":{key:{"marks":len(v),"known":{k:sum(r[k] is not None for r in v) for k in
                       ("new","since","count15","count30","rsi6","relative_volume")}} for key,v in
                       (("complete",[r for r in g if r["opening"]]),("incomplete",[r for r in g if not r["opening"]]))}}
        for f in g:
            for key in ("count15","count30","since","expansion","velocity","state"):
                v=f[key]
                label=("3+" if v>=3 else str(v)) if key.startswith("count") and v is not None else (
                    "20+" if v>=20 else "10–15" if v>=10 else str(int(v))) if key=="since" and v is not None else str(v)
                bins[f"{side}/{key}/{label}"].append(f)
    comparisons,ledger=compare(ft,risk,dates)
    evolution=transitions(tape_)
    trans=defaultdict(list)
    for r in evolution:
        f=ft[r["day"],r["entry"],r["side"]]
        trans[f'{r["side"]}/{r["event"]}'].append(f)
    trans_summary=bins_summary(trans,risk,dates)
    for k in trans_summary:
        trans_summary[k]["risk30"]=path_summary([risk[r["day"],r["entry"],r["side"]]["paths"]["30"] for r in trans[k]])
    meta={"dates":dates,"option_outcomes_accessed":False,"code":fingerprints(("momentum_market.py",)),
          "parents":{"MR016":mr016,"MR017":mr017_commit,"MR019-S01":selection,"MR021":admission,
          "MR020":mm["outputs_sha256"],"MR016_features":old_m["outputs_sha256"],"MR021_admission":am["outputs_sha256"],
          "profiles":{d:audit[d]["daily_sha256"] for d in dates}}}
    info={"dates":148,"decisions":3552,"construction":7104,"selected":selected,"complete":71,"incomplete":77,"conditional":census}
    publish("market",meta,{"source-support.json":info,"market-findings.json":comparisons,"mechanism-bins.json":bins_summary(bins,risk,dates),
                           "transition-risk.json":trans_summary},
            {"causal-momentum.jsonl.gz":tape_,"risk.jsonl.gz":risk.values(),"matches.jsonl.gz":ledger,
             "episode-transitions.jsonl.gz":evolution,"episodes.jsonl.gz":episodes})


if __name__=="__main__":
    run()
