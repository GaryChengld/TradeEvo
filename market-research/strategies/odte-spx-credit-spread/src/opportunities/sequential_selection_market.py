"""Fixed-calendar MR030 market summaries, paired capture, and ratio inference."""
from collections import Counter, defaultdict
from math import erfc, sqrt
from statistics import mean

import numpy as np

from displacement_market import HORIZONS, dist
from location_metrics import estimate, share
from multi_horizon_matches import adverse, diff, tails
from multi_horizon_paths import PRIMARY, STAGES
from pattern_discovery.stats import chronology

REFS = ("E02","A","B")


def result(schedule,risk):
    a=schedule["admission"]
    status=schedule["status"]
    if status in ("warmup","insufficient_donors"):
        return schedule | {"id":None,"entry":None,"risk":None,"capture":None,"complete":False}
    if a is None:
        return schedule | {"id":None,"entry":None,"risk":None,"capture":0,"complete":False}
    r=risk[schedule["day"],a["entry"]]
    v=r["label"]["slr"]
    return schedule | {"id":a["position_id"],"entry":a["entry"],"risk":r,
                       "capture":int(v) if v is not None else None,"complete":r["label"]["complete"]}


def population(day_rows):
    return [r["risk"] for r in day_rows if r["complete"]]


def risk_summary(day_rows):
    n=len(day_rows)
    invited=[r for r in day_rows if r["id"] is not None]
    observed=population(day_rows)
    any_risk=[r["risk"] for r in invited]
    def hits(g):
        return sum(r["label"]["slr"] is True for r in g)
    known_slr=hits(observed)
    delayed=sum(p["label"]["delayed"] is True for p in observed)
    early_safe=sum(p["label"]["early_safe"] is True for p in observed)
    unknown_admitted=sum(r["capture"] is None for r in invited)
    unknown_capture=sum(r["capture"] is None for r in day_rows)
    return {"scheduled":n,"admissions":len(invited),"supported":len(observed),
            "unsupported_scheduled":sum(r["status"] in ("warmup","insufficient_donors") for r in day_rows),
            "known_no_trade":sum(r["status"]=="known_no_admission" for r in day_rows),
            "supported_slr":known_slr,"admitted_full_horizons_missing":len(invited)-len(observed),
            "assessment":share(len(observed),len(invited)),"coverage":share(len(invited),n),
            "precision":share(known_slr,len(observed)),
            "precision_bounds":[share(known_slr,len(invited)),share(known_slr+unknown_admitted,len(invited))],
            "capture":share(known_slr,n),"capture_bounds":[share(known_slr,n),share(known_slr+unknown_capture,n)],
            "capture_unknown":unknown_capture,"early_safe":early_safe,"delayed":delayed,
            "delayed_unconditional":share(delayed,len(observed)),"delayed_conditional":share(delayed,early_safe),
            "horizon_adverse":{h:dist([adverse(r,h) for r in any_risk]) for h in HORIZONS},
            "complete_horizon_adverse":{h:dist([adverse(r,h) for r in observed]) for h in PRIMARY},
            "increments":{f"{a}_{b}":dist([r["label"]["incremental_peaks"][f"{a}_{b}"] for r in observed])
                          for a,b in STAGES},
            "strict_over30_120":share(sum(adverse(r,"120")>30 for r in observed),len(observed)),
            "categories":dict(Counter(r["label"]["category"] for r in any_risk))}


def precision_compare(a,b,blocks,aa,bb):
    """Recompute book-specific ratios on each common date resample."""
    def data(rows):
        return (np.asarray([r["complete"] and r["capture"]==1 for r in rows],dtype=float),
                np.asarray([r["complete"] for r in rows],dtype=float))
    if [r["day"] for r in a]!=blocks.dates or [r["day"] for r in b]!=blocks.dates:
        raise ValueError("precision uses the fixed common 128 trading-date slots")
    ax,an=data(a)
    bx,bn=data(b)
    denom_a,denom_b=(blocks.weights @ v for v in (an,bn))
    mask=(denom_a>0)&(denom_b>0)
    draws=(blocks.weights @ ax)[mask]/denom_a[mask]-(blocks.weights @ bx)[mask]/denom_b[mask]
    point=aa["precision"]-bb["precision"] if aa["precision"] is not None and bb["precision"] is not None else None
    lo,hi = map(float,np.quantile(draws,[.025,.975])) if len(draws) else (None,None)
    sd=float(draws.std(ddof=1)) if len(draws)>1 else 0.
    two=erfc(abs(point)/(sd*sqrt(2.))) if sd and point is not None else None
    direction=(two/2 if point>=0 else 1-two/2) if two is not None else None
    ba,bc=aa["precision_bounds"],bb["precision_bounds"]
    bounds=[ba[0]-bc[1],ba[1]-bc[0]] if None not in (*ba,*bc) else [None,None]
    return {"mean":point,"ci_low":lo,"ci_high":hi,"directional_p":direction,"valid_bootstrap_draws":len(draws),
            "bounds":bounds,"candidate_supported":aa["supported"],"reference_supported":bb["supported"]}


def capture_day(a,b):
    x,y=a["capture"],b["capture"]
    known_x = (x,x) if x is not None else (0,1)
    known_y = (y,y) if y is not None else (0,1)
    same=bool(a["id"] is not None and a["id"]==b["id"])
    if same and x!=y:
        raise ValueError("same position has different market outcomes")
    if a["status"] in ("warmup","insufficient_donors") or b["status"] in ("warmup","insufficient_donors"):
        group="unsupported"
    elif same:
        group="identical"
    elif a["id"]:
        group="different_shared" if b["id"] else "E03_only"
    else:
        group="reference_only" if b["id"] else "neither"
    value=0 if same else x-y if None not in (x,y) else None
    return {"day":a["day"],"structure":group,"candidate_id":a["id"],"reference_id":b["id"],
            "candidate_capture":x,"reference_capture":y,"value":value,
            "lower":0 if same else known_x[0]-known_y[1],
            "upper":0 if same else known_x[1]-known_y[0]}


def capture_compare(a,b,blocks):
    paired=[capture_day(x,y) for x,y in zip(a,b,strict=True)]
    n=len(paired)
    groups={}
    for kind,count in Counter(r["structure"] for r in paired).items():
        g=[r for r in paired if r["structure"]==kind]
        groups[kind]={"dates":count,"identified":sum(r["value"] is not None for r in g),
                      "candidate_slr":sum(r["candidate_capture"]==1 for r in g),
                      "reference_slr":sum(r["reference_capture"]==1 for r in g),
                      "paired_observed_sum":sum(r["value"] for r in g if r["value"] is not None)}
    info=estimate(blocks,paired,"value") | {"calendar_dates":n,
           "bounds":[sum(r[k] for r in paired)/n for k in ("lower","upper")],
           "unidentified":sum(r["value"] is None for r in paired),"decomposition":groups}
    return info,paired


def strata(group, tape):
    keys=defaultdict(list)
    for r in group:
        d=r["day"]
        keys["period",chronology(d)].append(r)
        keys["month",d[:7]].append(r)
        keys["opening","complete" if tape[d]["opening_complete"] else "incomplete"].append(r)
        if r["entry"] is not None:
            keys["admission_clock_only","core" if r["entry"]<39600 else "extension"].append(r)
    return {"/".join(k):risk_summary(v) for k,v in sorted(keys.items())}


def gates(summary,comparisons,stability):
    e=summary["E03"]
    p=comparisons["E02"]["precision"]
    ref=summary["E02"]
    at_least=lambda v,k:v is not None and v>=k
    under=lambda v,k:v is not None and v<k
    above=lambda v,k:v is not None and v>k
    period_diffs={}
    for name,v in stability["E03"].items():
        if name.startswith("period/"):
            a,b=v["precision"],stability["E02"][name]["precision"]
            period_diffs[name]=a-b if None not in (a,b) else None
    gate={"G01_assessed_50":e["supported"]>=50,"G01_coverage_90pct":at_least(e["assessment"],.90),
          "G02_precision_10pp":at_least(p["mean"],.10),"G02_unknown_bounds":at_least(p["bounds"][0],.10),
          "G03_interval":above(p["ci_low"],0),"G03_directional_p":under(p["directional_p"],.05),
          "G05_positive_periods":sum(above(v,0) for v in period_diffs.values())>=2}
    for k in REFS:
        c=comparisons[k]["capture"]
        gate["G04_"+k+"_nonlower"]=at_least(c["mean"],0)
        gate["G04_"+k+"_interval"]=above(c["ci_low"],-.05)
        gate["G04_"+k+"_unknown_bounds"]=at_least(c["bounds"][0],0)
    def gap(a,b):
        return a-b if None not in (a,b) else None
    delay=gap(e["delayed_unconditional"],ref["delayed_unconditional"])
    tail={h:gap(e["complete_horizon_adverse"][h].get("p95"),ref["complete_horizon_adverse"][h].get("p95")) for h in ("60","120")}
    over=gap(e["strict_over30_120"],ref["strict_over30_120"])
    gate["G06_delayed"]=under(delay,.05)
    gate["G07_p95_60"]=under(tail["60"],5)
    gate["G07_p95_120"]=under(tail["120"],5)
    gate["G07_over30_120"]=under(over,.05)
    status=("INSUFFICIENT SUPPORT" if not (gate["G01_assessed_50"] and gate["G01_coverage_90pct"]) or p["mean"] is None
            else "PASS" if all(gate.values()) else "FAIL")
    return {"status":status,"gates":gate,"precision_periods":period_diffs,
            "delayed_difference":delay,"p95_differences":tail,"strict_over30_120_difference":over}


def market_results(schedules,risk,tape,blocks):
    results={k:[result(r,risk) for r in g] for k,g in schedules.items()}
    historical={k:risk_summary(v) for k,v in results.items() if k!="E03"}
    active={k:[r for r in g if r["day"] in set(blocks.dates)] for k,g in results.items()}
    if any([r["day"] for r in v]!=blocks.dates for v in active.values()):
        raise ValueError("reference calendar differs from frozen common dates")
    summary={k:risk_summary(v) for k,v in active.items()}
    stability={k:strata(v,tape) for k,v in active.items()}
    comparison,ledger={},[]
    for ref in REFS:
        a,b=active["E03"],active[ref]
        cap, daily=capture_compare(a,b,blocks)
        ledger.extend(r|{"reference":ref} for r in daily)
        shared=[(x["risk"],y["risk"]) for x,y in zip(a,b,strict=True) if x["risk"] and y["risk"]]
        comparison[ref]={"capture":cap,"precision":precision_compare(a,b,blocks,summary["E03"],summary[ref]),
                         "paired_adverse":{h:diff(shared,lambda r:adverse(r,h),blocks) for h in PRIMARY},
                         "paired_tails":{h:tails(shared,h,blocks) for h in ("60","120")}}
    return {"books":summary,"stability":stability,"historical_reference_148":historical,
            "comparisons":comparison,"progression":gates(summary,comparison,stability)},active,ledger
