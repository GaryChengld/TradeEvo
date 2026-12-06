"""Additional descriptive tables from the verified MR020 market and joined tapes."""

from collections import defaultdict, Counter
from statistics import correlation, StatisticsError, mean
import json
import sys

from practical_source import rows
from risk_discovery_join import guard, ratio
from risk_discovery_market import authenticate, write_run
from underlying_risk.source import fingerprints


def assoc(pairs):
    if len(pairs)<3:return None
    try:return correlation(*zip(*pairs))
    except StatisticsError:return None


def analyze(early,market,late,joined):
    f={(x["day"],x["entry"]):x for x in rows(early,market,"causal.jsonl.gz")}
    risk={(x["day"],x["entry"],x["side"]):x for x in rows(early,market,"risk.jsonl.gz")}
    groups=defaultdict(list)
    for r in rows(late,joined,"position-linkage.jsonl.gz"):
        g=f[r["day"],r["entry"]]
        h=risk[r["day"],r["entry"],r["side"]]["paths"]["15"]
        if h and r["buffer"] is not None:
            x=(r["buffer"],h["adverse"],r["position"]["distance"],g["ranges"]["30"],r["day"],g["segment"])
            groups[r["side"]].append(x)
    out=[]
    for side,g in groups.items():
        by=defaultdict(list)
        for a in g:
            by[a[4],a[5],int(a[2]//10),int(a[3]//10)].append(a)
        centered=[]
        days=set()
        for group in by.values():
            if len(group)<2:continue
            mx,my=(mean(a[i] for a in group) for i in (0,1))
            centered.extend((a[0]-mx,a[1]-my) for a in group)
            days.add(group[0][4])
        out.append({"side":side,"marks":len(g),"dates":len({r[4] for r in g}),
                    "buffer_adverse_pearson":assoc([(r[0],r[1]) for r in g]),
                    "distance_adverse_pearson":assoc([(r[2],r[1]) for r in g]),
                    "range_adverse_pearson":assoc([(r[3],r[1]) for r in g]),
                    "centered_after_fixed_date_clock_distance_range_bands":assoc(centered),
                    "centered_marks":len(centered),"centered_dates":len(days)})
    cells=rows(late,joined,"same-time.jsonl.gz")
    disagreement=[]
    for side in ("absolute","relative"):
        supported=[r for r in cells if r["horizons"]["15"] and r["horizons"]["15"][side+"_lower"]!="tie"
                   and all(x is not None for x in r["net"]["baseline"])]
        discord=[r for r in supported if (r["net"]["baseline"][0]-r["net"]["baseline"][1])*r["horizons"]["15"][side]>0]
        disagreement.append({"measure":side,"assessed":len(supported),"discordant":len(discord),
                             "dates":len({r["day"] for r in discord})})
    or_groups=defaultdict(list)
    for x in f.values():
        if not x["opening"]:continue
        event=x["or_events"]
        tags={"state":x["or_state"],"transition":x["or_transition"],"age":None if x["or_age_seconds"] is None
              else "established_15m" if x["or_age_seconds"]>=900 else "under_15m",
              "archived_events":str(event) if event else None}
        for side in ("PUT","CALL"):
            h=risk[x["day"],x["entry"],side]["paths"]["15"]
            for k,v in tags.items():
                if h and v not in (None,""):or_groups[side,k,str(v)].append((x["day"],h["adverse"]))
    orm=[]
    for (side,kind,value),a in or_groups.items():
        by=defaultdict(list)
        for d,v in a:by[d].append(v)
        orm.append({"side":side,"kind":kind,"value":value,"marks":len(a),"dates":len(by),
                    "equal_date_adverse15":mean(mean(v) for v in by.values())})
    return {"buffer-continuous.json":out,"discordance.json":disagreement,"OR-supported.json":orm}


def run(joined_id,reproduction_id):
    from risk_discovery_market import ROOT
    from post_open.source import RUN_ID, read_bytes
    from run_mr013_market import digest
    if not all(RUN_ID.fullmatch(x) for x in (joined_id,reproduction_id)):
        raise ValueError("invalid joined run")
    early,m,freeze=guard()
    raw=read_bytes(ROOT/joined_id/"manifest.json")
    meta=json.loads(raw)
    late,j=authenticate({"stage":"joined","run_id":joined_id,"manifest_sha256":digest(raw),
                         "outputs_sha256":meta["outputs_sha256"]},"joined")
    other=read_bytes(ROOT/reproduction_id/"manifest.json")
    r=json.loads(other)
    _,r=authenticate({"stage":"joined","run_id":reproduction_id,"manifest_sha256":digest(other),
                      "outputs_sha256":r["outputs_sha256"]},"joined")
    if j["outputs_sha256"]!=r["outputs_sha256"] or j["freeze"]!=freeze or r["freeze"]!=freeze:
        raise ValueError("joined inputs did not reproduce")
    return write_run("diagnostics",{"dates":m["dates"],"freeze":freeze,"joined_hashes":j["outputs_sha256"],
                                    "code":fingerprints(("risk_discovery_diagnostics.py",))},
                     analyze(early,m,late,j),{})


if __name__=="__main__":run(*sys.argv[1:])
