"""MR043 retrospective evaluation of the authenticated causal freeze."""

from argparse import ArgumentParser
from collections import Counter, defaultdict
from datetime import datetime, timezone
import json
from statistics import mean
from uuid import uuid4

import numpy as np

from displacement_market import dist
from feature_analysis.association import circular_weights
from multi_horizon_matches import adverse
from multi_horizon_paths import PRIMARY
from pattern_discovery.sources import decode_gzip
from pattern_discovery.stats import chronology
from pattern_priority_archive import POPULATIONS, key, unique
from pattern_priority_attribution import verify_file
from pattern_priority_causal import Episode, Mark
from pattern_priority_report import canonical_bytes
from pullback_development_causal import Causal, Event, Setup, SPEC_SHA256, REPRESENTATIVE_RULE, support
from pullback_development_historical import BASE, ROOT, STRATEGY, STUDY, implementation
from pullback_development_outcomes import PERIODS, absolute, evaluate
from run_mr013_market import digest, tape
from stabilization_anatomy_attribution import source_archive

FREEZE_SHA = "e74512bf49ade9470800ca1f517bcc70d3ebae70bd442205d8da84d3bede07b8"
RUNS = ("20261208T180959Z-a1257b04f7", "20261208T181023Z-8037c65b8f")


def load_frozen(replica):
    spec = (STRATEGY/"studies"/STUDY/"specification.md").read_bytes()
    raw = (STRATEGY/"studies"/STUDY/"causal-freeze.json").read_bytes()
    if digest(spec) != SPEC_SHA256 or digest(raw) != FREEZE_SHA:
        raise ValueError("approved specification or causal freeze differs")
    receipt = json.loads(raw)
    hashes = receipt["outputs_sha256"]
    if (receipt["base"] != BASE or receipt["status"] != "verified" or not receipt["causal_support"]["passes"]
            or receipt["specification_sha256"] != SPEC_SHA256 or receipt["outcome_files_opened"]
            or receipt["external_root"] != str(ROOT) or len(hashes) != 9
            or receipt["implementation_sha256"] != implementation()
            or tuple(r["run_id"] for r in receipt["runs"]) != RUNS):
        raise ValueError("MR043 approved scope or implementation differs")
    copies = []
    for run in receipt["runs"]:
        root = ROOT/run["run_id"]
        m = json.loads(verify_file(root, "manifest.json", run["manifest_sha256"]))
        if (m["run_id"] != run["run_id"] or m["status"] != "completed"
                or m["stage"] != "historical_causal_only" or m["outcome_files_opened"]
                or m["outputs_sha256"] != hashes or m["implementation_sha256"] != receipt["implementation_sha256"]
                or m["causal_payload_sha256"] != receipt["causal_payload_sha256"]
                or m["specification_sha256"] != SPEC_SHA256 or m["support"] != receipt["causal_support"]):
            raise ValueError("frozen manifest differs")
        copies.append({n: verify_file(root,n,h) for n,h in hashes.items()})
    if copies[0] != copies[1]:
        raise ValueError("frozen causal replications disagree")
    files = copies[replica]
    cal = json.loads(files["causal-calendar.json"])
    expected_rule = canonical_bytes({"rule":REPRESENTATIVE_RULE,"frozen_before_outcomes":True})
    if files["representative-rule.json"] != expected_rule:
        raise ValueError("frozen selection rule differs")
    setups = []
    for r in decode_gzip(files["setup-lifecycle.jsonl.gz"]):
        e = r["episode"]
        ep = Episode(e["family"], tuple(Mark(**m) for m in e["members"]), e["left_censored"], e["right_censored"])
        setups.append(Setup(ep,r["polarity"],r["origin_type"],r["rejection_level"],r["invalidation_level"],
                            tuple(Event(**x) for x in r["events"]),tuple(r["level_clocks"])))
    reps = tuple((Mark(**r["confirmation"]), (r["setup_id"][0], Mark(**r["setup_id"][1])))
                 for r in decode_gzip(files["representatives.jsonl.gz"]))
    supported = tuple(Mark(**r) for r in decode_gzip(files["supported-marks.jsonl.gz"]))
    inventory = tuple((Mark(**r["mark"]),r["setups"]) for r in decode_gzip(files["confirmation-inventory.jsonl.gz"]))
    causal = Causal(tuple(cal["dates"]),tuple(setups),reps,supported,tuple(cal["tag_counts"]),inventory)
    if (causal.freeze() != receipt["causal_payload_sha256"] or len(causal.setups) != 329 or len(causal.dates) != 148
            or support(m for m,_ in reps) != receipt["causal_support"]):
        raise ValueError("reconstructed causal payload differs")
    return causal,receipt


def audit(causal, args, result):
    construction,cells,positions,_,_,risk,_ = args
    build,cells,paths = (unique(rows,key) for rows in (construction,cells,risk))
    priced = unique(positions,lambda r:r["position"]["position_id"])
    index = {r["mark"]:r for r in result["endpoint_ledger"]}
    setups = {r["identity"]:r for r in result["setups"]}
    pairs = [(setups[s]["onset"],m) for m,s in causal.representatives]
    if ({(r["confirmation"],r["identity"]) for r in setups.values() if r["primary"]} != set(causal.representatives)
            or set(setups) != {s.identity for s in causal.setups}):
        raise ValueError("causal identities or representatives changed")
    for m,row in index.items():
        c = build[m]["position"]
        pid = c["position_id"] if c else None
        if ((row["position_id"],row["classification"],row["risk"]) != (pid,cells[m]["classification"],paths[m])
                or cells[m]["position_id"] != pid or row["pricing"] != (priced[pid]["pricing"] if pid else {})):
            raise ValueError("original endpoint identity or archived values changed")
    supported = [(a,b) for a,b in pairs if all(paths[m]["label"]["complete"] for m in (a,b))]
    primary = result["primary"]
    if primary["support"] != support(b for _,b in supported):
        raise ValueError("common outcome denominator differs")
    daily = defaultdict(list)
    for a,b in supported:
        daily[b.day].append(int(paths[b]["label"]["slr"])-int(paths[a]["label"]["slr"]))
    values = np.array([mean(daily[d]) if d in daily else 0 for d in causal.dates])
    slots = np.array([d in daily for d in causal.dates])
    weights = circular_weights(len(causal.dates))
    valid = weights @ slots
    ci = tuple(map(float,np.quantile((weights @ values)/valid,[.025,.975]))) if all(valid>0) else None
    diff = mean(mean(group) for group in daily.values()) if daily else None
    if (diff,ci) != (primary["difference"]["equal_date"],primary["difference"]["nominal_95_interval"]):
        raise ValueError(("independent date-block result differs", diff, ci, primary["difference"]))
    delta60,delta120 = (float(np.quantile([adverse(paths[b],h) for a,b in supported],.95)
                            - np.quantile([adverse(paths[a],h) for a,b in supported],.95)) for h in ("60","120"))
    heavy = defaultdict(list)
    for a,b in supported:
        heavy[b.day].append(int(adverse(paths[b],"120")>30)-int(adverse(paths[a],"120")>30))
    tailrate = mean(mean(v) for v in heavy.values())
    period_means = [[mean(v) for d,v in daily.items() if chronology(d)==p] for p in PERIODS]
    pos = sum(bool(v) and mean(v)>0 for v in period_means)
    favorable = len({m.day for m,_ in causal.representatives if index[m]["membership"]["favorable"] is True})
    expected = {"outcome_support":len(supported)>=30 and len(daily)>=20,
                "slr_practical":diff>=.10,"interval_above_zero":ci is not None and ci[0]>0,
                "positive_periods":pos>=2,"ten_favorable_dates":favorable>=10,
                "60_p95":delta60<5,"120_p95":delta120<5,"strict_above_30_pp":tailrate<.05}
    if expected != result["progression"]["gates"] or favorable != result["progression"]["favorable_confirmation_dates"]:
        raise ValueError("independent progression adjudication differs")
    return index,supported,{"setups":len(setups),"unique_archive_endpoints":len(index),
                            "supported_representatives":len(supported),"supported_dates":len(daily),
                            "independent_gates":expected,"independent_bootstrap_draws":len(weights)}


def supplemental(causal,result,endpoints,supported):
    paired_risk = {}
    for i, anchor in enumerate(("setup","confirmation")):
        marks = [pair[i] for pair in supported]
        paired_risk[anchor] = absolute(marks,endpoints,causal.dates)
    rows = [r for r in result["setups"] if r["primary"]]
    counts = Counter((endpoints[a]["membership"]["slr"],endpoints[b]["membership"]["slr"]) for a,b in supported)
    def group(items):
        return {"marks":len(items),"dates":len({r["onset"].day for r in items}),
                "latency_minutes":dist(r["elapsed_seconds"]/60 for r in items),
                "spx_close_change":dist(r["spx_close_change"] for r in items),
                "setup_favorable":Counter(str(r["opportunities"]["favorable"]["onset"]) for r in items),
                "confirmation_favorable":Counter(str(r["opportunities"]["favorable"]["confirmation"]) for r in items),
                "adverse":{h:dist(adverse(endpoints[r["confirmation"]]["risk"],h) for r in items) for h in PRIMARY}}
    cases = []
    setups = {r.identity:r for r in causal.setups}
    by_id = {r["identity"]:r for r in result["setups"]}
    for category,row in result["representative_cases"].items():
        if row["selected"] is None:
            continue
        identity = row["selected"]
        s,r = setups[identity],by_id[identity]
        cases.append({"category":category,"eligible":row["eligible"],"lifecycle":s,"attribution":r,
                      "setup":endpoints[r["onset"]],
                      "confirmation":endpoints[r["confirmation"]] if r["confirmation"] else None})
    return {"paired_common_risk":paired_risk,
            "paired_slr_transitions":{f"{a}_to_{b}":n for (a,b),n in counts.items()},
            "by_exact_latency_minutes":{str(t/60):group([r for r in rows if r["elapsed_seconds"]==t])
                                        for t in sorted({r["elapsed_seconds"] for r in rows})},
            "by_confirmation_slr":{str(v):group([r for r in rows if endpoints[r["confirmation"]]["membership"]["slr"] is v])
                                   for v in (True,False,None)},
            "by_favorable_timing":{f"{a}_to_{b}":group([r for r in rows
                         if (r["opportunities"]["favorable"]["onset"],r["opportunities"]["favorable"]["confirmation"])==(a,b)])
                         for a in (True,False,None) for b in (True,False,None)},
            "counterexample_records":cases}


def publish(replica=False):
    causal, receipt = load_frozen(replica)
    attached = {}
    def read():
        inputs, parents = source_archive(causal.dates,replica)
        attached.update(args=inputs,parents=parents,hash=digest(canonical_bytes(inputs)))
        return inputs
    result = evaluate(causal,receipt["causal_payload_sha256"],read)
    endpoints, pairs, check = audit(causal,attached["args"],result)
    if (causal.freeze()!=receipt["causal_payload_sha256"]
            or digest(canonical_bytes(attached["args"]))!=attached["hash"]):
        raise ValueError("causal or archive inputs changed")
    supplement = supplemental(causal,result,endpoints,pairs)
    run_id=datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")+"-"+uuid4().hex[:10]
    root=ROOT/run_id
    if root.resolve()!=root:
        raise ValueError("unexpected attribution output location")
    root.mkdir(parents=True,exist_ok=False)
    records = {"evaluation.json":{k:v for k,v in result.items() if k not in ("setups","endpoint_ledger")},
               "timing-and-counterexamples.json":supplement,"independent-audit.json":check,
               "archive-source-reconciliation.json":attached["parents"]}
    tapes = {"setup-opportunity-attribution.jsonl.gz":result["setups"],
             "endpoint-outcomes.jsonl.gz":result["endpoint_ledger"]}
    for name,value in records.items():
        (root/name).write_bytes(canonical_bytes(value))
    for name,rows in tapes.items():
        tape(root/name,(json.loads(canonical_bytes(row)) for row in rows))
    m={"run_id":run_id,"stage":"historical_outcome_evaluation","status":"completed","replica":replica,
       "specification_sha256":SPEC_SHA256,"causal_freeze_sha256":FREEZE_SHA,"causal_payload_sha256":causal.freeze(),
       "runner_sha256":digest((STRATEGY/"src/opportunities/pullback_development_attribution.py").read_bytes()),
       "outputs_sha256":{name:digest((root/name).read_bytes()) for name in sorted((*records,*tapes))}}
    (root/"manifest.json").write_bytes(canonical_bytes(m))
    return root


if __name__=="__main__":
    parser=ArgumentParser(description=__doc__)
    parser.add_argument("--replica",action="store_true")
    print(publish(parser.parse_args().replica))
