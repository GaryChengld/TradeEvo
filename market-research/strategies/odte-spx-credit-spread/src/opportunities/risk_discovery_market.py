"""MR020 market-only computation. No payoff readers are called by this entry point."""

from collections import Counter, defaultdict
from datetime import datetime, timezone
import json
from math import fsum
from statistics import mean
from uuid import uuid4

from chronological_source import market_features, market_outcomes
from context_signals.source import frozen_market, market_inputs
from displacement_features import exact
from displacement_market import HORIZONS, dist
from displacement_source import keyed
from morning.audit import SHARED_RESEARCH
from pattern_discovery.stats import BlockSummary, chronology, holm
from phase1.pricing import git
from phase1.reporting import write_json
from practical_selection import label_segment
from practical_source import REPO, market_profile, rows
from practical_valuation import context, equal
from run_mr013_market import artifact, digest, tape
from underlying_risk.source import file_blob, fingerprints, git_blob
from post_open.source import RUN_ID, read_bytes

STUDY="MR020-adverse-movement-risk-discovery"
REL="market-research/strategies/odte-spx-credit-spread/studies/"+STUDY
ROOT=SHARED_RESEARCH/STUDY/"runs"
PREREG="fa53b2a6a5ccc66fb010b97c5d29cd2fb93bb8e7"
BASE="1812e25a0fbc57ecc64c573553754805a75c4522"
MARKET_CODE=("risk_discovery_market.py","practical_valuation.py","displacement_features.py","pattern_discovery/stats.py")
LEVELS=(5,10,15,20,30,40,50,60,80,100)
SIDES=("PUT","CALL")
SIGN={"PUT":-1,"CALL":1}


def pin():
    paths=[REL+"/"+n for n in ("specification.md","pcv2-acceptance.md")]
    if git(REPO,"symbolic-ref","--short","HEAD")!="track-b/initialize-market-research" or git(
            REPO,"merge-base",PREREG,"HEAD")!=PREREG:
        raise ValueError("use the preregistered branch")
    parent=REL.rsplit("/",1)[0]+"/MR019-S01-unconstrained-target-credit/pcv2.json"
    committed={p:git_blob(PREREG,p) for p in paths}|{parent:git_blob(BASE,parent)}
    if any(file_blob(p)!=b for p,b in committed.items()):
        raise ValueError("preregistered material changed")
    return {p:digest(b) for p,b in committed.items()}


def write_run(stage,meta,tables,streams,charts=None):
    root=ROOT/(datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")+"-"+uuid4().hex[:10])
    if root.resolve()!=root:
        raise ValueError("unexpected output path")
    root.mkdir(parents=True,exist_ok=False)
    for n,v in tables.items():
        write_json(root/n,v)
    for n,v in streams.items():
        tape(root/n,v)
    files=charts(root) if charts else []
    write_json(root/"manifest.json",meta|{"run_id":root.name,"stage":stage,"status":"completed","prereg":PREREG,
        "spec":pin(),"outputs_sha256":{n:digest(read_bytes(root/n)) for n in (*tables,*streams,*files)}})
    print(root.name,flush=True)
    return root


def authenticate(receipt,stage):
    n=receipt["run_id"]
    if not RUN_ID.fullmatch(n) or receipt["stage"]!=stage:
        raise ValueError("invalid run ID")
    root=ROOT/n
    raw=read_bytes(root/"manifest.json")
    m=json.loads(raw)
    if (m["run_id"],m["stage"],m["status"],m["prereg"],m["spec"],digest(raw),m["outputs_sha256"])!=(
            n,stage,"completed",PREREG,pin(),receipt["manifest_sha256"],receipt["outputs_sha256"]):
        raise ValueError("manifest authentication failed")
    for name in m["outputs_sha256"]:
        artifact(root,m,name)
    return root,m


def completed_range(grid,t,n,at):
    window=exact(grid,t,n,at)
    if not window:
        return None
    c=[r["candle"] for r in window[1:]]
    return max(r["high"] for r in c)-min(r["low"] for r in c)


def feature(f,prior,grid,seen):
    at,t,spot=(f[k] for k in ("entry","nominal","spot"))
    c=context(f,prior)
    high=max((q["high"] for q in seen),default=None)
    low=min((q["low"] for q in seen),default=None)
    spread=high-low if high is not None else None
    c.update(session_high=high,session_low=low,location=(spot-low)/spread if spot is not None and spread else None,
             from_first_open=spot-seen[0]["open"] if spot is not None and seen else None,
             since_high=high-spot if spot is not None else None,since_low=spot-low if spot is not None else None,
             ranges={str(h):completed_range(grid,t,h,at) for h in (5,15,30,60)},
             prior15=completed_range(grid,t-900,15,at),returns={h:r["points"] if r else None for h,r in f["spx"].items()},
             opening=f["context"]["opening"],or_events=f["context"]["or_events"],
             or_transition=f["context"]["or_transition"],or_age_seconds=f["context"]["or_age_seconds"],
             vwap_slope=f["context"]["vwap_slope_bp"],indicators=f["context"]["indicators"],
             gamma=f["context"]["gamma"],pattern=prior["pattern"],
             dynamics={s:{k:f["directions"][s][k] for k in
                 ("displacement_30","recent_velocity","earlier_velocity","velocity_delta","efficiency","state")} for s in SIDES})
    return c|{k:f[k] for k in ("day","entry","nominal","spot","segment","core")}


def path(grid,entry,end,spot,side):
    if spot is None or end is None or end<=entry:
        return None
    points=[grid.get(t) for t in range(entry//300*300+300,end//300*300+1,300)]
    if not points or any(not r or not r["candle"] for r in points) or points[-1]["at"]!=end:
        return None
    sign=SIGN[side]; candles=[r["candle"] for r in points]
    adverse=[sign*(c["high" if sign==1 else "low"]-spot) for c in candles]
    favorable=[sign*(spot-c["low" if sign==1 else "high"]) for c in candles]
    closes=[spot]+[c["spx"] for c in candles]
    changes=[sign*(b-a) for a,b in zip(closes,closes[1:])]
    travel=fsum(abs(x) for x in changes)
    adv=max(0,max(adverse)); peak=adverse.index(max(adverse))
    streak=run=0
    for delta in changes:
        run=run+1 if delta>0 else 0
        streak=max(streak,run)
    return {"end":end,"duration":(end-entry)/60,"adverse":adv,"adverse_bp":adv/spot*10000,
            "favorable":max(0,max(favorable)),"terminal":sign*(closes[-1]-spot),
            "range":max(c["high"] for c in candles)-min(c["low"] for c in candles),
            "closes_adverse":sum(d>0 for d in changes),"consecutive":streak,
            "efficiency":fsum(changes)/travel if travel else None,
            "peak_at":points[peak]["at"] if adv else None,"recovery":adv-sign*(closes[-1]-spot),
            "first_recovery_at":next((points[i]["at"] for i in range(peak+1,len(points))
                                      if sign*(closes[i+1]-spot)<=2),None) if adv else None,
            "first":{str(k):next((r["at"] for r,v in zip(points,adverse) if v>k),None) for k in LEVELS},
            "steps":[[r["at"],max(0,a),sign*(c["spx"]-spot)] for r,a,c in zip(points,adverse,candles)]}


def taxonomy(a,b):
    if a is None or b is None:return "P08"
    if min(b["adverse"],b["favorable"])>10:return "P06"
    if a["adverse"]>10 and b["terminal"]<=2:return "P02"
    if a["adverse"]>10 and b["adverse"]-a["adverse"]>5:return "P03"
    if b["closes_adverse"]>=4 and b["terminal"]>5:return "P04"
    if a["adverse"]<=10<b["adverse"]:return "P05"
    if max(b["adverse"],b["favorable"])<=5:return "P01"
    return "P07"


def exposure(f,side,contrast):
    if contrast=="C01":
        z=f["dynamics"][side]["displacement_30"]
        return z>=10 if z is not None and z>=0 else None
    if contrast=="C02":
        z=f["location"]
        if z is None:return None
        if z<=.25 and side=="PUT" or z>=.75 and side=="CALL":return True
        return False if .25<z<.75 else None
    if contrast=="C03":
        z=f["returns"]["15"]
        if f["pattern"]=="continuation" and z is not None and SIGN[side]*z>0:return True
        return False if f["pattern"]=="consolidation" else None
    a,b=f["ranges"]["15"],f["prior15"]
    return a>b if a is not None and b else None


def match(exposed,reference,names,extra=None):
    groups=defaultdict(list)
    for r in reference:
        groups[r["day"],r["segment"]].append(r)
    result=[]
    for a in exposed:
        options=[]
        for b in groups[a["day"],a["segment"]]:
            if extra and not extra(a,b):continue
            values=[(fn(a),fn(b)) for fn in names]
            if any((x is None)!=(y is None) or x is not None and abs(x-y)>5 for x,y in values):continue
            gaps=[x-y for x,y in values if x is not None]
            options.append((sum(map(abs,gaps)),abs(a["entry"]-b["entry"]),b["entry"],gaps))
        if options:
            _,_,t,gaps=min(options)
            result.append({"day":a["day"],"exposed":a["entry"],"reference":t,"range_gaps":gaps})
    return result


def estimate(pairs,risks,side,h,blocks):
    records=[(p,risks[p["day"],p["exposed"],side]["paths"][h],risks[p["day"],p["reference"],side]["paths"][h]) for p in pairs]
    records=[(p,a,b) for p,a,b in records if a and b]
    def dif(fn):
        g=defaultdict(list)
        for p,a,b in records:g[p["day"]].append(fn(a)-fn(b))
        return g
    a,b=([r[i] for r in records] for i in (1,2))
    adv=blocks.evaluate(dif(lambda v:v["adverse"]))
    z1,z2=(dist([x["adverse_bp"] for x in items]).get("p95") for items in (a,b))
    grouping=dif(lambda v:v["adverse"])
    leave={k:mean(mean(v) for d,v in grouping.items() if d[:7]!=k) for k in sorted({p[:7] for p in grouping})
           if any(d[:7]!=k for d in grouping)}
    return adv|{"pairs":len(records),"binary":blocks.evaluate(dif(lambda v:int(v["adverse"]>10))),
                "over20":blocks.evaluate(dif(lambda v:int(v["adverse"]>20)))["mean"],
                "bp":blocks.evaluate(dif(lambda v:v["adverse_bp"]))["mean"],
                "p95_increase_bp":z1-z2 if z1 is not None else None,"leave_month":leave}


def primary(f,r,dates):
    blocks=BlockSummary(dates)
    reports=[]; tape_rows=[]
    for s in SIDES:
        for c in ("C01","C02","C03","C04"):
            keys=[lambda x:x["prior15"]] if c=="C04" else [lambda x:x["ranges"]["15"],lambda x:x["ranges"]["30"]]
            support=[x for x in f if r[x["day"],x["entry"],s]["paths"]["15"]]
            a=[x for x in support if exposure(x,s,c) is True]; b=[x for x in support if exposure(x,s,c) is False]
            pairs=match(a,b,keys)
            common=[p for p in pairs if all(r[p["day"],p[k],s]["paths"][h] for h in HORIZONS for k in ("exposed","reference"))]
            estimates={h:estimate(pairs,r,s,h,blocks) for h in HORIZONS}
            report={"side":s,"contrast":c,"exposed":len(a),"reference":len(b),"unmatched":len(a)-len(pairs),
                    "reuse":len(pairs)-len({(p["day"],p["reference"]) for p in pairs}),
                    "range_balance":dist([v for p in pairs for v in p["range_gaps"]]),
                    "horizons":estimates,"common_horizons":{h:estimate(common,r,s,h,blocks) for h in HORIZONS},
                    "core":estimate([p for p in pairs if p["exposed"]<39600],r,s,"15",blocks)}
            if c=="C02":
                index={(x["day"],x["entry"]):x for x in support}
                def d(x):
                    value=x["dynamics"][s]["displacement_30"]
                    return value>=10 if value is not None else None
                mp=match(a,b,keys,lambda x,y:d(x) is not None and d(x)==d(y))
                report["same_displacement"]=estimate(mp,r,s,"15",blocks)
            reports.append(report|estimates["15"])
            tape_rows.extend(p|{"side":s,"contrast":c} for p in pairs)
    holm(reports)
    for x in reports:
        x["passes"]=bool(x["pairs"]>=30 and x["sessions"]>=20 and x["mean"]<=-2 and x["ci_high"]<0
            and x.get("holm_p") is not None and x["holm_p"]<.05 and
            sum(p["mean"]<0 for p in x["chronology"].values())>=2 and
            x["p95_increase_bp"]<5 and x["over20"]<.10)
    return reports,tape_rows


def market():
    dates,audit=market_inputs()
    fp,fm,fc=market_features()
    rp,rm,rc=market_outcomes()
    cp,cm,cc=frozen_market()
    if any(m["dates"]!=dates for m in (fm,rm,cm)):raise ValueError("market cohorts differ")
    f=rows(fp,fm,"causal-features.jsonl.gz")
    prior=keyed([r|{"day":g["day"]} for g in rows(cp,cm,"market-days.jsonl.gz") for r in g["points"]],("day","entry"))
    old=keyed(rows(rp,rm,"market-risk.jsonl.gz"),("day","entry","side"))
    by=defaultdict(list)
    for x in f:by[x["day"]].append(x)
    causal=[]; outcome=[]
    for d in dates:
        grid,info=market_profile(d,audit)
        for q in sorted(by[d],key=lambda x:x["entry"]):
            at,t,spot=q["entry"],q["nominal"],q["spot"]
            seen=[g["candle"] for g in grid.values() if g["at"]<=at and g["candle"]]
            a=feature(q,prior[d,at],grid,seen)
            a["remaining_session_minutes"]=(int(info["session_close_et"][:2])*60+int(info["session_close_et"][3:5]))-at/60
            causal.append(a)
            for s in SIDES:
                u=old[d,at,s]["paths"]
                hs={}
                for h in HORIZONS:
                    v=u.get(h); hs[h]=path(grid,at,v["end_at"],spot,s) if v else None
                    if v and (not hs[h] or not equal(v["adverse_points"],hs[h]["adverse"]) or not equal(v["favorable_points"],hs[h]["favorable"])):
                        raise ValueError("reconstructed SPX path differs from MR016")
                outcome.append({"day":d,"entry":at,"side":s,"paths":hs,"taxonomy":taxonomy(hs["15"],hs["30"])})
    if len(causal)!=3552 or len(outcome)!=7104 or len({r["day"] for r in causal if r["opening"]})!=71:
        raise ValueError("market census differs")
    return dates,audit,causal,outcome,{"profiles":{d:audit[d]["daily_sha256"] for d in dates},
        "MR016_features":fc,"MR016_market":rc,"MR010":cc,"MR016_feature_hashes":fm["outputs_sha256"],
        "MR016_market_hashes":rm["outputs_sha256"],"MR010_hashes":cm["outputs_sha256"]}


def run():
    dates,_,f,o,source=market()
    reports,pairs=primary(f,keyed(o,("day","entry","side")),dates)
    summary=[]
    for s in SIDES:
        for h in HORIZONS:
            v=[(r["day"],r["paths"][h]) for r in o if r["side"]==s and r["paths"][h]]
            g=defaultdict(list)
            for d,x in v:g[d].append(x["adverse"])
            summary.append({"side":s,"horizon":h,"dates":len(g),"adverse":dist([p["adverse"] for _,p in v]),
                "equal_date":mean(mean(x) for x in g.values()) if g else None,
                "exceedance":{str(k):sum(p["first"][str(k)] is not None for _,p in v)/len(v) for k in LEVELS} if v else {}})
    support={str(t):{"marks":len(a),"range30":sum(x["ranges"]["30"] is not None for x in a),
                      "location":sum(x["location"] is not None for x in a),"opening":sum(bool(x["opening"]) for x in a)}
             for t in sorted({x["nominal"] for x in f}) for a in [[x for x in f if x["nominal"]==t]]}
    return write_run("market",{"dates":dates,"market_only":True,"source":source,"code":fingerprints(MARKET_CODE)},
           {"primary.json":reports,"risk-summary.json":summary,"availability.json":support},
           {"causal.jsonl.gz":f,"risk.jsonl.gz":o,"pairs.jsonl.gz":pairs})


if __name__=="__main__":run()
