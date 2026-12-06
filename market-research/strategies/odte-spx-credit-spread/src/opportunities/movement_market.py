"""MR023 registered Stage A with separate risk and causal feature artifacts."""
from collections import Counter, defaultdict
from datetime import datetime, timezone
from math import erfc, sqrt
from statistics import mean
from uuid import uuid4
import json

import numpy as np

from context_signals.source import market_inputs
from displacement_market import HORIZONS, dist
from displacement_source import keyed
from location_admission import (REPO, SIDES, frozen as original_admissions, run_manifest,
                                sources as inherited_sources)
from location_metrics import share
from momentum_market import guard as mr022_guard, match
from morning.audit import SHARED_RESEARCH
from movement_geometry import (FEATURES, LEVELS, bin_id, causal_day, evaluate_window, new_pairs,
                               paired_geometry)
from pattern_discovery.stats import BlockSummary, chronology
from phase1.pricing import git
from phase1.reporting import write_json
from post_open.source import read_bytes
from practical_source import market_profile, rows
from run_mr013_market import artifact, digest, tape
from underlying_risk.source import file_blob, fingerprints, git_blob

BASE="a12ba4aa2c1f715f9289d2bd34a19a878fafec2d"
PREREG="1b56dd38070b9b86b396c36292781d4a569ad004"
STUDY="MR023-price-movement-development"
REL="market-research/strategies/odte-spx-credit-spread/studies/"+STUDY
ROOT=SHARED_RESEARCH/STUDY/"runs"
FREEZE=REL+"/market-freeze.json"
CODE=("movement_geometry.py","movement_market.py")
ENDPOINTS=("entry","expansion","retracement","rapid","wide","entry_bp","signed_entry","signed_expansion")


def registration():
    if git(REPO,"symbolic-ref","--short","HEAD")!="track-b/initialize-market-research" or (
        git(REPO,"merge-base",PREREG,"HEAD")!=PREREG):
        raise ValueError("use the registered MR023 branch")
    pin={}
    for name in ("specification.md","configuration.json"):
        path=REL+"/"+name
        b=git_blob(PREREG,path)
        if b!=file_blob(path):
            raise ValueError("MR023 registration changed")
        pin[path]=digest(b)
    return pin


def receipt(path):
    raw=git_blob(BASE,path)
    if file_blob(path)!=raw:
        raise ValueError(f"predecessor receipt differs at {path}")
    return json.loads(raw)


def publish(stage,meta,tables,streams,render=None):
    pin=registration()
    root=ROOT/(datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")+"-"+uuid4().hex[:10])
    if root.resolve()!=root:
        raise ValueError("unexpected external artifact root")
    root.mkdir(parents=True,exist_ok=False)
    for name,v in tables.items():
        write_json(root/name,v)
    for name,v in streams.items():
        tape(root/name,v)
    assets=render(root) if render else []
    write_json(root/"manifest.json",meta|{"registration":pin,"stage":stage,"status":"completed","run_id":root.name,
        "prereg":PREREG,"outputs_sha256":{n:digest(read_bytes(root/n)) for n in (*tables,*streams,*assets)}})
    print(root.name,flush=True)


def guard():
    registration()
    c=git(REPO,"log","-1","--format=%H","--",FREEZE)
    if not c or c==PREREG or git(REPO,"merge-base",PREREG,c)!=PREREG:
        raise ValueError("commit authenticated MR023 market freeze before outcome access")
    raw=git_blob(c,FREEZE)
    if raw!=file_blob(FREEZE):
        raise ValueError("MR023 freeze receipt differs")
    r=json.loads(raw)
    a,am=run_manifest(ROOT,r,"market")
    b,bm=run_manifest(ROOT,r["reproduction"],"market")
    if a==b or am["outputs_sha256"]!=bm["outputs_sha256"]:
        raise ValueError("Stage A did not independently reproduce")
    code=fingerprints(CODE)
    for root,meta in ((a,am),(b,bm)):
        if meta["option_outcomes_accessed"] or meta["code"]!=code or meta["registration"]!=registration():
            raise ValueError("frozen market lineage differs")
        for name in meta["outputs_sha256"]:
            artifact(root,meta,name)
    if any(digest(git_blob(c,p))!=h for p,h in code.items()):
        raise ValueError("frozen stage source differs")
    return a,am,c


def inferred(book,values):
    result=book.evaluate(values)
    result.pop("p_normal_block",None)
    return result


def group_field(group,get):
    out=defaultdict(list)
    for r in group:
        v=get(r)
        if v is not None:
            out[r["day"]].append(v)
    return out


def paired_summary(pairs,block,kind=None,detail=True):
    extract=(lambda r:r["own"]) if kind is None else (lambda r:r["shared"][kind]["delta"])
    supported=[r for r in pairs if extract(r)]
    if kind is None:
        anchors=[(r["own_exposure"],r["own_reference"]) for r in supported]
    else:
        anchors=[(r["shared"][kind]["exposure"],r["shared"][kind]["reference"]) for r in supported]
    refs=Counter((r["day"],r["reference"]) for r in supported)
    present={r["day"] for r in supported}
    p95=[dist([r[i]["entry_bp"] for r in anchors]).get("p95") for i in (0,1)]
    metrics={}
    for k in ENDPOINTS if detail else ("entry","expansion","retracement","rapid","wide"):
        data=group_field(supported,lambda r:extract(r)[k])
        metrics[k]=inferred(block,data)|{"pooled":mean(x for g in data.values() for x in g) if data else None}
    return {"scheduled_pairs":len(pairs),"supported_pairs":len(supported),"dates":len(present),
            "unique_references":len(refs),"reference_reuse":len(supported)-len(refs),"max_reference_uses":max(refs.values(),default=0),
            "unique_marks":len({(r["day"],r[k]) for r in supported for k in ("exposure","reference")}),
            "gap":dist([r["gap_minutes"] for r in supported]),"p95_bp_delta":p95[0]-p95[1] if None not in p95 else None,
            "balance":{k:dist([r["balance"].get(k) for r in supported]) for k in
                       ("range15","range30","location","displacement","episode_age")},
            "spot_delta":dist([r["spot_delta"] for r in supported]),"extreme_delta":dist([r["extreme_delta"] for r in supported]),
            "distance_delta":dist([r["distance_delta"] for r in supported]),"same_episode":sum(r["same_episode"] for r in supported),
            "own_shared_common_support":inferred(block,group_field(supported,lambda r:r["own"]["entry"] if r["own"] else None)),
            "metrics":metrics}


def interaction(o1,o2,blocks,primary=False):
    means=[]
    masks=[]
    groups=[]
    for p in (o1,o2):
        g=group_field(p,lambda x:x["own"]["entry"] if x["own"] else None)
        groups.append(g)
        means.append(np.array([mean(g[d]) if d in g else 0. for d in blocks.dates]))
        masks.append(np.array([d in g for d in blocks.dates]))
    n=[int(m.sum()) for m in masks]
    if not all(n):
        return {"delta":None,"days":n,"ci":None,"common_date":None}
    counts=[blocks.weights@m for m in masks]
    usable=(counts[0]>0)&(counts[1]>0)
    samples=[(blocks.weights@v)[usable]/c[usable] for v,c in zip(means,counts)]
    offsets=samples[0]-samples[1]
    delta=float(means[0][masks[0]].mean()-means[1][masks[1]].mean())
    sd=offsets.std(ddof=1) if len(offsets)>1 else None
    common={d:[mean(groups[0][d])-mean(groups[1][d])] for d in sorted(set(groups[0])&set(groups[1]))}
    return {"delta":delta,"days":n,"ci":np.quantile(offsets,[.025,.975]).tolist() if len(offsets) else None,
            "p_two_sided":erfc(abs(delta)/(sd*sqrt(2))) if primary and sd else None,
            "common_date":inferred(blocks,common),"supported_resamples":int(usable.sum())}


def practical(a,b,x):
    g={"pairs":min(a["supported_pairs"],b["supported_pairs"])>=30,"dates":min(a["dates"],b["dates"])>=20,
       "magnitude":x["delta"] is not None and abs(x["delta"])>=2,
       "interval":x["ci"] is not None and (x["ci"][0]>0 or x["ci"][1]<0)}
    result=("Insufficient support" if not g["pairs"] or not g["dates"] else "Supported exploratory mechanism" if all(g.values())
            else "Promising but inconclusive" if g["magnitude"] or g["interval"] else "Not practically supported")
    return {"gates":g,"classification":result}


def strate(f):
    v=f["vix"]
    return {"period":chronology(f["day"]),"month":f["day"][:7],"core":"core" if f["core"] else "extension",
            "segment":str(f["segment"]),"opening":"complete" if f["opening"] else "incomplete",
            "vix":"unknown" if v is None else "<15" if v<15 else "15–25" if v<25 else ">=25"}


def ordering(tapes,ft,blocks,population):
    rows_out={}
    for label,tape_ in tapes.items():
        for s in SIDES:
            r=[r for r in tape_ if r["side"]==s]
            o1,o2=([x for x in r if x["order"]==k] for k in ("O1","O2"))
            g={"all":paired_summary(r,blocks),"O1":paired_summary(o1,blocks),"O2":paired_summary(o2,blocks)}
            x=interaction(o1,o2,blocks,label=="selected" and s=="PUT")
            g["interaction"]=x|practical(g["O1"],g["O2"],x)
            g["shared"]={tag:{k:paired_summary(q,blocks,tag) for k,q in (("all",r),("O1",o1),("O2",o2))}
                         for tag in ("intersection","common_later","earlier_only")}
            g["earlier_adverse_shock"]=dist([x["shared"]["earlier_only"]["earlier_anchor_entry_risk"] for x in r])
            by=defaultdict(list)
            for t in r:
                f=ft[t["day"],t["exposure"],s]
                strata=strate(f)|{"separation":str(t["gap_minutes"]) if t["gap_minutes"]<=15 else ">15"}
                for k,v in strata.items():
                    by[k+"/"+v].append(t)
            g["strata"]={}
            for k,q in sorted(by.items()):
                aa,bb=([x for x in q if x["order"]==order_] for order_ in ("O1","O2"))
                g["strata"][k]={"O1":paired_summary(aa,blocks,detail=False),"O2":paired_summary(bb,blocks,detail=False),
                                "interaction":interaction(aa,bb,blocks)}
            g["omit_month"]={month:interaction([x for x in o1 if x["day"][:7]!=month],
                                               [x for x in o2 if x["day"][:7]!=month],blocks)
                             for month in sorted({d[:7] for d in blocks.dates})}
            g["unmatched_no_new"]=sum(f["side"]==s and f["new"] is False and f["L1"] for f in population)-len({
                (x["day"],x["exposure"]) for x in r}) if label in ("census","selected") else None
            rows_out[label+"/"+s]=g
    return rows_out


def risk_summary(rows_,block,h):
    g=[r for r in rows_ if r["paths"].get(h)]
    q=[r["paths"][h] for r in g]
    result={k:dist([z[k] for z in q]) for k in ("entry","expansion","retracement","entry_bp")}
    result["equal_date"]={k:inferred(block,group_field(g,lambda r:r["paths"][h][k])) for k in ("entry","expansion","retracement")}
    result["break"]={str(level):share(sum(v["expansion"]>level for v in q),len(q)) for level in LEVELS}
    result["touch"]=share(sum(v["touch"] for v in q),len(q))
    result["rapid"]=share(sum(v["entry"]>10 for v in q),len(q))
    result["break_minutes"]=dist([(r["paths"][h]["first_exceedance"]["0"]-r["entry"])/60 for r in g
                                  if r["paths"][h]["first_exceedance"]["0"] is not None])
    result["supported"]=len(g)
    return result


def sampling(features,rt,schedule,original,blocks):
    adm={(x["day"],x["admission"]["entry"],x["side"]) for x in schedule if x["role"]=="E" and x["admission"]}
    original_marks={(r["day"],r[k],r["side"]) for r in original["main"] for k in ("reference","exposure")}
    database=defaultdict(list)
    for f in features:
        s,d,t=f["side"],f["day"],f["entry"]
        key=(d,t,s)
        y=f|{"paths":rt[key]}
        if f["inside"]:
            flags={"quarter":True,"feasible":bool(f["position_id"]),"first_episode_feasible":f["first_episode_feasible"],
                   "subsequent_episode_feasible":f["subsequent_episode_feasible"],"original_MR021":key in adm,
                   "original_MR022_matched":key in original_marks}
            for tag,include in flags.items():
                if include:
                    database[s+"/"+tag].append(y)
            for k,v in {"episode":f["stage"],"completed":bin_id(f["session_excursion"]),
                        "episode_completed":bin_id(f["episode_expansion"]),**strate(f)}.items():
                database[f"{s}/{k}/{v}"].append(y)
        database[s+"/all_scheduled"].append(y)
    result={}
    for key,q in sorted(database.items()):
        result[key]={"marks":len(q),"dates":len({r["day"] for r in q}),"feasible":sum(bool(r["position_id"]) for r in q),
                     "new_rate":share(sum(r["new"] is True for r in q),sum(r["new"] is not None for r in q)),
                     "movement":{k:dist([r[k] for r in q]) for k in FEATURES},
                     "stages":dict(Counter(r["stage"] or "outside" for r in q)),
                     "paths":{h:risk_summary(q,blocks,h) for h in HORIZONS}}
    return result,adm


def correlation(p):
    if len(p)<3:
        return None
    x,y=np.asarray(p,dtype=float).T
    if x.max()==x.min() or y.max()==y.min():
        return None
    return float(np.corrcoef(x,y)[0,1])


def relationships(rows_,rt,blocks):
    out=[]
    for s in SIDES:
        q=[r for r in rows_ if r["side"]==s]
        for population,r in (("quarter",[x for x in q if x["inside"]]),("all_scheduled",q)):
            for x,y in (("session_excursion","expansion"),("session_displacement","entry"),
                        ("episode_expansion","expansion"),("episode_displacement","entry"),("distance","retracement"),
                        ("displacement","entry"),("episode_age","entry"),("episode_age","expansion"),
                        ("session_excursion","rapid"),("session_excursion","break"),
                        ("session_excursion","session_range"),("session_excursion","episode_age")):
                raw=[]
                dates=defaultdict(list)
                cells=defaultdict(list)
                for f in r:
                    risk=rt[f["day"],f["entry"],s]["15"]
                    b=f.get(y)
                    if y in ("entry","expansion","retracement","rapid","break"):
                        b=(int(risk["entry"]>10) if y=="rapid" else int(risk["break"]) if y=="break" else risk[y]) if risk else None
                    if f[x] is None or b is None:
                        continue
                    v=f[x],b
                    raw.append(v)
                    dates[f["day"]].append(v)
                    cells[f["day"],f["segment"]].append(v)
                d=defaultdict(list)
                for (day,_),group in cells.items():
                    c=correlation(group)
                    if c is not None:
                        d[day].append(c)
                by_date={day:[c] for day,g in dates.items() if (c:=correlation(g)) is not None}
                out.append({"side":s,"population":population,"feature":x,"endpoint":y,"marks":len(raw),
                            "raw_pearson":correlation(raw),"equal_date":inferred(blocks,by_date),
                            "date_compatible_clock":inferred(blocks,d)})
    return out


def movement_matches(features,rt,blocks):
    rec=[]
    summary=[]
    for s in SIDES:
        q=[r for r in features if r["side"]==s and r["L1"]]
        for family in ("session_excursion","episode_expansion","stage"):
            for rank in ((1,2,3) if family!="stage" else (2,3,4)):
                if family=="stage":
                    a=[r for r in q if r[family]=="D"+str(rank)]
                    b=[r for r in q if r[family]=="D1"]
                else:
                    a=[r for r in q if bin_id(r[family])==rank]
                    b=[r for r in q if bin_id(r[family])==rank-1]
                matched=list(match(a,b,same=("opening",)))
                g=[]
                for m in matched:
                    d=m["day"]
                    x,y=(rt[d,m[k],s]["15"] for k in ("exposure","reference"))
                    if x and y:
                        g.append({"day":d,"entry":x["entry"]-y["entry"],
                                  "expansion":x["expansion"]-y["expansion"],"break":int(x["break"])-int(y["break"]),
                                  "rapid":int(x["entry"]>10)-int(y["entry"]>10)})
                rec.extend(m|{"family":family,"rank":rank} for m in matched)
                summary.append({"side":s,"family":family,"rank":rank,"eligible":[len(a),len(b)],"pairs":len(matched),
                    "metrics":{k:inferred(blocks,group_field(g,lambda r:r[k])) for k in ("entry","expansion","rapid","break")},
                    "omit_month":{month:inferred(blocks,group_field([r for r in g if r["day"][:7]!=month],lambda r:r["expansion"]))
                                  for month in sorted({d[:7] for d in blocks.dates})}})
    return summary,rec


def run():
    registration()
    a,am,pfreeze=mr022_guard()
    m,mm,s,sm,_=inherited_sources()
    f,fm,mr21=original_admissions()
    dates,audit=market_inputs()
    if any(x["dates"]!=dates for x in (am,mm,sm,fm)):
        raise ValueError("predecessor authorized date identity differs")
    causal=rows(a,am,"causal-momentum.jsonl.gz")
    market=keyed(rows(m,mm,"causal.jsonl.gz"),("day","entry"))
    original_risk=keyed(rows(a,am,"risk.jsonl.gz"),("day","entry","side"))
    episodes=rows(a,am,"episodes.jsonl.gz")
    schedule=rows(f,fm,"schedule.jsonl.gz")
    constructed=keyed(rows(s,sm,"construction.jsonl.gz"),("day","entry","side"))
    if (len(market),len(constructed),sum(bool(r["position"]) for r in constructed.values()))!=(3552,7104,5195):
        raise ValueError("source construction and decision census differs")
    g_by=defaultdict(list)
    for r in causal:
        if r["scheduled"]:
            g_by[r["day"]].append(r)
    features=[]
    grids={}
    obs={}
    for d in dates:
        grids[d],_=market_profile(d,audit)
        obs[d]={v["at"]:v["candle"] for v in grids[d].values() if v["candle"]}
        features+=causal_day(grids[d],g_by[d],market)
    ft=keyed(features,("day","entry","side"))
    if set(ft)!=set(original_risk) or set(ft)!=set(constructed):
        raise ValueError("causal or future identities differ")
    rt={}
    for key,f in ft.items():
        d,t,side=key
        if f["position_id"]!=(constructed[key]["position"] or {}).get("position_id"):
            raise ValueError("construction binding differs from MR022")
        paths={}
        for h,p in original_risk[key]["paths"].items():
            times=[r[0] for r in p["steps"]] if p else []
            if times and (times!=sorted(set(times)) or min(times)<=t or max(times)!=p["end"]):
                raise ValueError("invalid archived market window identity")
            risk=evaluate_window(f,times,obs[d])
            if p and (not risk or abs(risk["entry"]-p["adverse"])>1e-8):
                raise ValueError(f"MR020 price risk differs {key}/{h}")
            paths[h]=risk
        rt[key]=paths
    old_pairs=[r for r in rows(a,am,"matches.jsonl.gz") if r["hypothesis"]=="H01"]
    original={layer:[r for r in old_pairs if r["layer"]==layer] for layer in ("main","episode")}
    counts=Counter((r["side"],r["layer"]) for r in original["main"]+original["episode"])
    if counts!=Counter({("PUT","main"):88,("PUT","episode"):84,("CALL","main"):181,("CALL","episode"):178}):
        raise ValueError("MR022 frozen H01 census differs")
    census,sel=new_pairs(features,grids)
    tapes={k:[paired_geometry(r,ft,rt,obs) for r in p] for k,p in (
        ("original",original["main"]),("original_episode",original["episode"]),("census",census),("selected",sel))}
    blocks=BlockSummary(dates)
    findings=ordering(tapes,ft,blocks,features)
    predecessor=json.loads(artifact(a,am,"market-findings.json"))
    for s in SIDES:
        for layer,name in (("main","original"),("episode","original_episode")):
            prev=next(x for x in predecessor if (x["side"],x["hypothesis"],x["layer"])==(s,"H01",layer))
            new=findings[name+"/"+s]["all"]["metrics"]["entry"]["mean"]
            if abs(new-prev["horizons"]["15"]["primary"]["mean"])>1e-8:
                raise ValueError("original MR022 equal-date risk effect did not reproduce")
    source={}
    for s,want in (("PUT",(818,769,652,617,222)),("CALL",(1318,1231,861,796,249))):
        q=[r for r in features if r["side"]==s and r["inside"]]
        census_=len(q),sum(r["L1"] for r in q),sum(bool(r["position_id"]) for r in q),sum(bool(r["position_id"] and r["L1"]) for r in q),sum(r["side"]==s for r in episodes)
        if census_!=want:
            raise ValueError("prior conditional Location cohort changed")
        source[s]=dict(zip(("quarter","L1","feasible","common","episodes"),census_))
    population,admissions=sampling(features,rt,schedule,original,blocks)
    if Counter(s for _,_,s in admissions)!=Counter(PUT=87,CALL=109):
        raise ValueError("MR021 candidate admission scope differs")
    cm,pairs=movement_matches(features,rt,blocks)
    audit_={"sessions":len(dates),"marks":len(market),"construction":len(constructed),"selected":5195,
            "opening_complete":len({r["day"] for r in features if r["opening"]}),"conditional":source,
            "reconciled_horizons":sum(v is not None for x in rt.values() for v in x.values())}
    if audit_["opening_complete"]!=71:
        raise ValueError("opening support differs")
    publish("market",{"dates":dates,"option_outcomes_accessed":False,"code":fingerprints(CODE),
        "source":{"mr022_market_commit":pfreeze,"mr022":am["outputs_sha256"],"mr021":mr21,"mr022_upstream":am["parents"],
                  "mr020":mm["outputs_sha256"],"profiles":{d:audit[d]["daily_sha256"] for d in dates}}},
        {"source.json":audit_,"ordering.json":findings,"episode-populations.json":population,
         "movement.json":relationships(features,rt,blocks),"movement-matches.json":cm},
        {"movement-features.jsonl.gz":features,
         "risk.jsonl.gz":[{"day":d,"entry":t,"side":s,"paths":p} for (d,t,s),p in sorted(rt.items())],
         "risk-decomposition-pairs.jsonl.gz":[r|{"population":k} for k,g in tapes.items() for r in g],
         "movement-matches.jsonl.gz":pairs,"mr021-admissions.jsonl.gz":[{"day":d,"entry":t,"side":s} for d,t,s in sorted(admissions)]})


if __name__=="__main__":
    run()
