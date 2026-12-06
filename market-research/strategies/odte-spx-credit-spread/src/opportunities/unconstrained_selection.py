"""Outcome-blind selection over the exact union of authenticated PCV1 strike audits."""

from collections import Counter, defaultdict
from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR
import gzip
import io
import json

from displacement_market import dist
from displacement_source import keyed
from phase1.scan import Mark
from practical_selection import (CONSTRUCTED, NO_BAND, UNAVAILABLE, choose, distance, enumeration, geometry,
                                 label_segment, nearest, position, pricing_settings, vix_band)
from practical_source import committed_seed, rows
from run_mr013_market import artifact, digest
from unconstrained_source import CONFIG, SELECT_CODE, parent_selection, publish, registration
from underlying_risk.source import fingerprints


def otm_grid(spot,side,cfg):
    step=cfg["strike_grid"]
    scaled=Decimal(str(spot))/step
    put=side=="PUT"
    start=(int(scaled.to_integral_value(rounding=ROUND_CEILING))-1 if put else
           int(scaled.to_integral_value(rounding=ROUND_FLOOR))+1)*step
    anchor=nearest(spot,side,cfg["legacy_outer_anchor_distance"],step)
    stop=anchor+(-1 if put else 1)*cfg["outer_offset_points"]
    direction=-step if put else step
    candidates=[short for short in range(start,stop+direction,direction) if short>0]
    return candidates,anchor


def select(old,audit,cfg,legacy,settings,config_hash,version):
    copied={k:old[k] for k in ("day","entry","nominal","spot","side","width","vix","pricing_supported")}
    prior=old["position"]
    result=copied|{"pcv1_status":old["status"],"pcv1":prior,"position":None,"status":old["status"],
                   "transition":"G05","n_in_band":0}
    if not old["pricing_supported"]:
        if old["status"]!=UNAVAILABLE or audit is not None or prior:
            raise ValueError("unavailable original cell has an inconsistent strike audit")
        return result,None
    if not audit:
        raise ValueError("pricing-supported cell lacks original audit")
    side,spot,width=old["side"],old["spot"],old["width"]
    expected,anchor=otm_grid(spot,side,cfg)
    permitted=audit["permitted"]
    inside=audit["distance_diagnostic"]
    prices=inside+permitted
    original_grid,original_inner=enumeration(spot,side,legacy)
    if ([x["short_strike"] for x in permitted]!=original_grid or
            [x["short_strike"] for x in reversed(inside)]!=list(reversed(original_inner))):
        raise ValueError("original audit grid differs")
    prices=sorted(prices,key=lambda x:distance(spot,x["short_strike"],side))
    if ([q["short_strike"] for q in prices]!=expected or
            any(q["long_strike"]!=geometry(q["short_strike"],side,width)["long_strike"] for q in prices)):
        raise ValueError("PCV2 grid is not the exact original engineering superset")
    pick_1,_,n1=choose(permitted,spot,side,cfg)
    pick_2,near,n2=choose(prices,spot,side,cfg)
    pairs=("short_strike","long_strike","baseline_credit","raw_credit")
    if (bool(prior)!=bool(pick_1) or old["n_in_band"]!=n1 or prior and
         (prior["short"],prior["long"],prior["baseline_credit"],prior["raw_credit"])!=tuple(pick_1[k] for k in pairs)):
        raise ValueError("PCV1 selection does not reproduce")
    if prior and pick_2 is None:
        raise ValueError("G06 previously feasible cell lost")
    result.update(nearest_otm=expected[0],pcv1_nearest=anchor,outer=expected[-1],n_evaluated=len(prices),
                  n_in_band=n2,n_valid=sum(q["executable"] for q in prices),closest_out_of_band=near,
                  transition="G04")
    if pick_2:
        mark=Mark(old["entry"],spot,old["vix"],old["nominal"])
        selected=position(old["day"],mark,pick_2,cfg,settings,config_hash,version,"PCV2")
        causal={**selected,"schema":"PCV2/1","target_credit":cfg["target_credit"],
                "credit_band":cfg["credit_band"],"credit_deviation":abs(selected["baseline_credit"]-cfg["target_credit"])}
        payload={k:v for k,v in causal.items() if k not in ("position_id",)}
        causal["position_id"]="MR019-S01/PCV2/"+digest(json.dumps(payload,sort_keys=True,separators=(",",":")).encode())
        same=prior and (causal["short"],causal["long"])==(prior["short"],prior["long"])
        if prior and causal["credit_deviation"]>prior["credit_deviation"]+1e-12:
            raise ValueError("G06 PCV2 worsened target proximity")
        if not same and not causal["distance"]<30:
            raise ValueError("G06 new strike was not inside the added grid")
        if same and any(causal[k]!=prior[k] for k in ("raw_credit","baseline_credit","conservative_credit",
                                                     "conservative_eligible","vix","spot","distance")):
            raise ValueError("G06 same strike scenario inputs differ")
        tag="G01" if same else "G02" if prior else "G03"
        result.update(status=CONSTRUCTED,transition=tag,position=causal)
    elif old["status"]!=NO_BAND:
        raise ValueError("G06 unexplained outer boundary or unsupported quote")
    return result,{"day":old["day"],"entry":old["entry"],"side":side,"width":width,"quotes":prices}


def describe(rows,cfg):
    groups=defaultdict(list)
    for r in rows:
        for key in (("all","all"),("clock",label_segment(r["entry"])),("core",r["entry"]<cfg["core_end"]),
                    ("VIX",vix_band(r["vix"])),("transition",r["transition"])):
            groups[r["side"],*key].append(r)
    result=[]
    for (side,kind,name),items in groups.items():
        selected=[r["position"] for r in items if r["position"]]
        valid=sum(r["pricing_supported"] for r in items)
        counts=Counter(r["transition"] for r in items)
        dd=sorted(p["distance"] for p in selected)
        q=len(dd)/10-.1
        p10=(dd[int(q)]+(dd[min(int(q)+1,len(dd)-1)]-dd[int(q)])*(q-int(q))) if dd else None
        result.append({"side":side,"group":kind,"value":name,"scheduled":len(items),"pricing_supported":valid,
                       "feasible":len(selected),"pcv1_feasible":sum(r["pcv1"] is not None for r in items),
                       "feasible_dates":len({p["day"] for p in selected}),
                       "transitions":dict(counts),"feasible_scheduled":len(selected)/len(items),
                       "feasible_supported":len(selected)/valid if valid else None,
                       "distance":dist(dd)|{"p10":p10},
                       "distance_bands":dict(Counter(str(max(b for b in cfg["distance_bands"] if b<=d)) for d in dd)),
                       "under30":sum(d<30 for d in dd),"above50":sum(d>50 for d in dd),
                       "credit":dist([p["baseline_credit"] for p in selected]),
                       "deviation":dist([p["credit_deviation"] for p in selected])})
    return result


def run():
    cfg,config=registration()
    legacy,phase,_=committed_seed()
    parent,m,freeze=parent_selection()
    if cfg["width"]!=10 or cfg["minimum_distance"] is not None or cfg["target_credit"]!=legacy["target_credit"] or (
            cfg["credit_band"],cfg["strike_grid"],cfg["policy"],cfg["pricing_clock"])!=(
                legacy["credit_band"],legacy["strike_grid"],legacy["policy"],legacy["pricing_clock"]):
        raise ValueError("non-distance construction setting drifted")
    old=[x for x in rows(parent,m,"construction.jsonl.gz") if x["width"]==10]
    archives={}
    raw=artifact(parent,m,"strike-enumerations.jsonl.gz")
    with gzip.GzipFile(fileobj=io.BytesIO(raw)) as f:
        for line in f:
            r=json.loads(line)
            if r["width"]==10:
                key=(r["day"],r["entry"],r["side"])
                if key in archives:
                    raise ValueError("duplicate audited decision quotes")
                archives[key]=r
    entries,details=[],[]
    for r in old:
        key=(r["day"],r["entry"],r["side"])
        choice,grid=select(r,archives.pop(key,None),cfg,legacy,pricing_settings(phase),config[CONFIG],
                           m["calculator"]["git_version"])
        entries.append(choice)
        if grid:
            details.append(grid)
    actual=Counter((r["side"],r["transition"]) for r in entries)
    expected={"PUT":368,"CALL":396}
    if (archives or len(m["dates"])!=148 or len(keyed(entries,("day","entry","side")))!=7104 or
            any(actual[s,"G03"]!=n or actual[s,"G05"]!=272 for s,n in expected.items())):
        raise ValueError("PCV2 coverage differs from original audit; investigate before outcome stage")
    source={"selection_freeze":freeze,"selection_run":parent.name,"output_hashes":m["outputs_sha256"],
            "original_input_hashes":m["source"],"calculator":m["calculator"]}
    report=describe(entries,cfg)
    print({r["side"]:r["transitions"] for r in report if r["group"]=="all"},flush=True)
    return publish("selection",{"dates":m["dates"],"attempts":len(entries),"outcomes_loaded":False,
                        "pcv1_lineage":source,"source_sha256":fingerprints(SELECT_CODE)},
                   {"feasibility.json":report},{"construction.jsonl.gz":entries,"expanded-strike-grid.jsonl.gz":details})


if __name__=="__main__":
    run()
