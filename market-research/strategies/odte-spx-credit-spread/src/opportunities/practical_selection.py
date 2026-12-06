"""Outcome-blind PCV1 construction on authenticated completed observations."""

from collections import Counter, defaultdict
from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR
from itertools import product
from math import isfinite
import json
from tempfile import TemporaryDirectory
from pathlib import Path
import gzip
import io

from chronological_source import BOOKS
from pattern_discovery.pricing_clock import delayed_marks, value
from phase1.data import clock
from phase1.pricing import Calculator, bounded
from phase1.reporting import json_text
from displacement_market import dist as distribution
from practical_source import (REPO, SELECTION_CODE, calculator_identity, committed_seed, entry_inputs,
                              market_profile, new_run, publish)
from run_mr013_market import digest
from signal_experiments.engine import is_executable
from underlying_risk.source import fingerprints

SEGMENTS=(36000,36900,37800,38700,39600,41400,43200)
CONSTRUCTED="constructed"
NO_BAND="NO_ELIGIBLE_PRACTICAL_SPREAD"
UNAVAILABLE="unavailable_market_input"


def label_segment(at):
    return next((s for s,t in zip(SEGMENTS,SEGMENTS[1:]) if s<=at<t),None)


def distance(spot,short,side):
    reference=Decimal(str(spot))
    value_= Decimal(short)-reference
    return value_ if side=="CALL" else -value_


def nearest(spot,side,min_distance,step):
    spot=Decimal(str(spot))
    if side=="PUT":
        return int(((spot-min_distance)/step).to_integral_value(rounding=ROUND_FLOOR))*step
    return int(((spot+min_distance)/step).to_integral_value(rounding=ROUND_CEILING))*step


def geometry(short,side,width):
    return {"short_strike":short,"long_strike":short+(width if side=="CALL" else -width),
            "direction":side,"width":width}


def enumeration(spot,side,cfg):
    step=cfg["strike_grid"]
    start=nearest(spot,side,cfg["minimum_distance"],step)
    sign=1 if side=="CALL" else -1
    inside=[start+sign*i for i in range(0,cfg["outward_search_points"]+1,step)]
    inside=[s for s in inside if s>0]
    before=[]
    s=start-sign*step
    while 0<distance(spot,s,side)<cfg["minimum_distance"] and s>0:
        before.append(s)
        s-=sign*step
    return inside,before


def adjusted(raw,scenario,width):
    return bounded(raw*scenario["entry_factor"]-scenario["slippage_points"],width)


def executable(mark,order,credit):
    return is_executable({"vix":mark.vix,"spot":mark.spot,"short":order["short_strike"],"long":order["long_strike"],
                          "width":order["width"],"clocks":{"0":{"vix":mark.vix,"baseline":{"credit_points":credit}}}},
                         "0","baseline")


def choose(quotes,spot,side,cfg):
    target=Decimal(str(cfg["target_credit"]))
    low,high=cfg["credit_band"]
    valid=[q for q in quotes if q["executable"]]
    off=[q for q in valid if not low<=q["baseline_credit"]<=high]
    inside=[q for q in valid if low<=q["baseline_credit"]<=high]
    def closest(group):
        if not group:
            return None
        delta=lambda q:abs(Decimal(str(q["baseline_credit"]))-target)
        best=min(map(delta,group))
        tied=[q for q in group if delta(q)-best<=Decimal("1e-12")]
        return min(tied,key=lambda q:(-distance(spot,q["short_strike"],side),q["short_strike"],q["long_strike"]))
    return closest(inside),closest(off),len(inside)


def grid_audit(prices,mark,side,width,strikes,settings):
    records=[]
    for short in strikes:
        order=geometry(short,side,width)
        raw=(value(mark,order,prices) if min(order["short_strike"],order["long_strike"])>0 else None)
        if raw is None or not isfinite(raw):
            records.append({**order,"raw_credit":None,"baseline_credit":None,"executable":False})
            continue
        credit=adjusted(raw,settings["baseline"],width)
        records.append({**order,"raw_credit":raw,"baseline_credit":credit,"executable":executable(mark,order,credit)})
    return records


def identity(day,mark,order,cfg,hashes,version,method):
    payload={"schema":"PCV1/1","day":day,"entry":mark.at,"nominal":mark.stamp,"side":order["direction"],
             "method":method,"width":order["width"],"spot":mark.spot,"short":order["short_strike"],
             "long":order["long_strike"],"distance":float(distance(mark.spot,order["short_strike"],order["direction"])),
             "minimum_distance":cfg["minimum_distance"],"target_credit":cfg["target_credit"] if method=="PCV1" else None,
             "credit_band":cfg["credit_band"] if method=="PCV1" else None,"baseline_credit":order["baseline_credit"],
             "policy":cfg["policy"],"pricing_clock":cfg["pricing_clock"],"pricer_version":version,
             "configuration_hash":hashes}
    identity_hash=digest(json.dumps(payload,sort_keys=True,separators=(",",":")).encode())
    return {**payload,"position_id":"MR019/"+method+"/"+identity_hash,
            "raw_credit":order["raw_credit"],"vix":mark.vix}


def construction(day,at,nominal,spot,mark,side,width,prices,cfg,settings,config_hash,version):
    base={"day":day,"entry":at,"nominal":nominal,"spot":spot,"side":side,"width":width,
          "vix":mark.vix if mark else None,"status":UNAVAILABLE,"position":None,"n_evaluated":0,
          "n_in_band":0,"pricing_supported":False}
    if not mark:
        return base,None
    permitted,near=enumeration(mark.spot,side,cfg)
    audit=grid_audit(prices,mark,side,width,permitted,settings)
    inner=grid_audit(prices,mark,side,width,near,settings)
    pick,off,num=choose(audit,mark.spot,side,cfg)
    _,_,distance_exclusion=choose(inner,mark.spot,side,cfg)
    scored=[q["baseline_credit"] for q in audit if q["baseline_credit"] is not None]
    low,_=cfg["credit_band"]
    declining=all(a>=b-1e-12 for a,b in zip(scored,scored[1:]))
    if not scored:
        why="invalid_calculated_quote"
    elif pick:
        why="selected_complete_grid"
    elif declining and len(scored)==len(audit) and scored[-1]<low:
        why="no_band_in_complete_grid"
    else:
        why="search_bound_or_invalid_tail"
    status=(CONSTRUCTED if pick else NO_BAND if why=="no_band_in_complete_grid" else why)
    base.update(status=status,pricing_supported=bool(scored),n_evaluated=len(audit),n_in_band=num,
                nearest_strike=permitted[0] if permitted else None,farthest_strike=permitted[-1] if permitted else None,
                nearest_credit=audit[0]["baseline_credit"] if audit else None,
                farthest_credit=audit[-1]["baseline_credit"] if audit else None,search_status=why,
                baseline_credits_valid=sum(q["executable"] for q in audit),closest_out_of_band=off,
                within_30_in_band=distance_exclusion,nonincreasing=declining)
    if pick:
        base["position"]=position(day,mark,pick,cfg,settings,config_hash,version,"PCV1")
    return base,{**{k:base[k] for k in ("day","entry","side","width")},"permitted":audit,"distance_diagnostic":inner}


def position(day,mark,quote,cfg,settings,config_hash,version,method):
    p=identity(day,mark,quote,cfg,config_hash,version,method)
    stress=adjusted(quote["raw_credit"],settings["conservative"],quote["width"])
    p.update(conservative_credit=stress,conservative_eligible=executable(mark,quote,stress),
             credit_deviation=abs(quote["baseline_credit"]-cfg["target_credit"]) if method=="PCV1" else None)
    return p


def pricing_settings(phase):
    return {r["id"]:r for r in phase["scenarios"] if r["id"] in ("baseline","conservative")}


def summarize(rows):
    totals=[]
    for label,key in (("all",lambda r:"all"),("clock",lambda r:label_segment(r["entry"])),
                      ("core",lambda r:r["entry"]<39600),
                      ("vix",lambda r:vix_band(r["vix"]))):
        buckets=defaultdict(list)
        for r in rows:
            buckets[r["side"],r["width"],key(r)].append(r)
        for (side,width,group),rs in buckets.items():
            supported=[r["position"] for r in rs if r["position"]]
            status=Counter(r["status"] for r in rs)
            totals.append({"stratum":label,"group":group,"side":side,"width":width,"attempts":len(rs),
                           "supported_pricing":sum(r["pricing_supported"] for r in rs),"statuses":dict(status),
                           "selected":len(supported),"feasible_share":len(supported)/len(rs),
                           "selected_days":len({p["day"] for p in supported}),
                           "core_days":len({p["day"] for p in supported if p["entry"]<39600}),
                           "distance_blocked_with_supported_inner_quote":sum(r["status"]==NO_BAND and
                              r.get("within_30_in_band",0)>0 for r in rs),
                           "distance":distribution([p["distance"] for p in supported]),
                           "distance_bands":dict(Counter(distance_band(p["distance"]) for p in supported)),
                           "credit":distribution([p["baseline_credit"] for p in supported])})
    return totals


def vix_band(v):
    return "unknown" if v is None else "lt15" if v<15 else "15_to_lt25" if v<25 else "ge25"


def distance_band(distance_):
    return str(max(x for x in (30,40,50,60,80,100) if x<=distance_))


def run():
    cfg,phase,hashes=committed_seed()
    settings=pricing_settings(phase)
    dates,audit,features,entries,source,_,_=entry_inputs()
    e01={r["admission"]["entry"] for r in entries.values() if r["book"]=="E01" and r["admission"]}
    e01_dates={d for d in dates if entries[d,"E01","d10w10","baseline"]["admission"]}
    if len(e01_dates)!=124 or not e01:
        raise ValueError("original E01 schedule differs")
    current=defaultdict(list)
    for (day,at),r in features.items():
        current[day].append((at,r))
    records,r3=[],[]
    run_root=new_run()
    with (TemporaryDirectory(prefix="mr019-java-") as temp,
          (run_root/"strike-enumerations.jsonl.gz").open("wb") as raw,
          gzip.GzipFile(filename="",mtime=0,fileobj=raw,mode="wb") as compressed,
          io.TextIOWrapper(compressed,encoding="utf-8",newline="\n") as detail_out):
        calculator=Calculator(REPO,Path(temp)/"classes")
        version=calculator_identity(calculator)
        for i,day in enumerate(dates,1):
            grid,info=market_profile(day,audit)
            exp=clock(info["session_close_et"])
            times=sorted(current[day])
            if len(times)!=24:
                raise ValueError(f"schedule differs for {day}")
            entry_grid={t//300*300:grid[t//300*300] for t,_ in times}
            marks,_=delayed_marks(entry_grid,0,phase["indicator_capture_delay_seconds"],cfg["entry_window"][1]-1)
            requested=set()
            for at,feature in times:
                nominal=feature["nominal"]
                mark=marks.get(nominal)
                if not mark:
                    continue
                if (at,feature["spot"])!=(mark.at,mark.spot):
                    raise ValueError("availability or entry spot differs from archived causal feature")
                for side in cfg["sides"]:
                    permitted,near=enumeration(mark.spot,side,cfg)
                    for short,width in product(permitted+near,cfg["widths"]):
                        order=geometry(short,side,width)
                        if min(order["short_strike"],order["long_strike"])>0:
                            requested.update(mark.request(order[k],side,1.0) for k in ("short_strike","long_strike"))
            prices=calculator.price(sorted(requested),clock(phase["session_open"]),exp)
            for at,f in times:
                for side,width in product(cfg["sides"],cfg["widths"]):
                    record,detail=construction(day,at,f["nominal"],f["spot"],marks.get(f["nominal"]),
                                               side,width,prices,cfg,settings,hashes[next(k for k in hashes if k.endswith("pcv1.json"))],
                                               version["git_version"])
                    records.append(record)
                    if detail:
                        detail_out.write(json_text(detail)+"\n")
            seen=set()
            for book,scenario in product(BOOKS,settings):
                admission=entries[day,book,"d10w10",scenario]["admission"]
                if not admission or admission["entry"] in seen:
                    continue
                at=admission["entry"]
                seen.add(at)
                mark=marks.get(at//300*300)
                if not mark or (mark.at,mark.spot)!=(at,admission["spot"]):
                    raise ValueError("original admitted entry is missing its causal pricing inputs")
                short=nearest(mark.spot,"PUT",cfg["minimum_distance"],cfg["strike_grid"])
                quote,=grid_audit(prices,mark,"PUT",10,[short],settings)
                r3.append({"day":day,"entry":at,"status":CONSTRUCTED if quote["executable"] else NO_BAND,
                           "position":position(day,mark,quote,cfg,settings,
                              hashes[next(k for k in hashes if k.endswith("pcv1.json"))],
                              version["git_version"],"R3") if quote["executable"] else None})
            if i%30==0:
                print(f"Constructed {i} of {len(dates)} sessions",flush=True)
    if len(records)!=14208:
        raise ValueError("construction census is incomplete")
    meta={"dates":dates,"scope_cells":len(records),"source":source,"frozen_inputs_sha256":hashes,
          "calculator":version,"source_sha256":fingerprints(SELECTION_CODE),"future_outcomes_accessed":False}
    return publish(run_root,"selection",meta,{"feasibility.json":summarize(records)},
                   {"construction.jsonl.gz":records,"r3-construction.jsonl.gz":r3},
                   written=("strike-enumerations.jsonl.gz",))


if __name__=="__main__":
    run()
