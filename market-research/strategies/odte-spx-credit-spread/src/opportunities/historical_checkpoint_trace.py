"""Verify MR034 capability-only reruns and trace newly supported checkpoint prefixes."""
from argparse import ArgumentParser
from collections import Counter
from datetime import datetime, timezone
import json
from uuid import uuid4

from historical_archive_inputs import REL, REPO, ROOT, source_bundle
from historical_archive_run import hashed_rows, write
from phase1.pricing import git
from post_entry_source import pinned
from practical_source import rows
from run_mr013_market import digest, tape


def load_trial(name):
    path = ROOT / name
    if path.resolve().parent != ROOT:
        raise ValueError("unexpected checkpoint run")
    meta = json.loads((path/"manifest.json").read_bytes())
    if meta["status"] != "completed" or meta["d03_executed"]:
        raise ValueError("expected archived capability accounting only")
    for k,v in meta["outputs_sha256"].items():
        if digest((path/k).read_bytes()) != v:
            raise ValueError("checkpoint artifact hash differs")
    return path,meta


def run(first, second):
    file = REL + "/stage-b-freeze.json"
    freeze = git(REPO,"log","-1","--format=%H","--",file)
    if not freeze:
        raise ValueError("checkpoint trace requires the committed full parity gate")
    receipt = json.loads(pinned(freeze,file))
    if (receipt["decision"] != "PASS" or set(receipt["gates"]) != {f"G{i:02d}" for i in range(1,9)}
            or set(receipt["gates"].values()) != {"PASS"}):
        raise ValueError("checkpoint trace requires complete full parity")
    a,am = load_trial(first)
    b,bm = load_trial(second)
    if a == b or am != bm or am["archiveFreeze"] != freeze or am["archive"] != receipt["primary"]["run_id"]:
        raise ValueError("checkpoint capability did not reproduce")
    _, _, inputs, _, _, _ = source_bundle()
    prev = {(r["id"],r["scenario"]):r for r in rows(*inputs["MR034"],"causal-lifecycle-observations.jsonl.gz")}
    evidence = []
    sources = {}
    current = list(hashed_rows(a,am,"checkpoint-support.jsonl.gz"))
    newly = {(r["id"],r["scenario"]) for r in current if r["supported"] and not r["original_supported"]}
    for r in hashed_rows(*inputs["MR035"],"missingness-ledger.jsonl.gz"):
        if (r["id"],r["scenario"]) in newly:
            sources[r["id"],r["scenario"],r["at"]] = r["primary"]["adjusted"]
    counts = Counter()
    for r in current:
        ident = r["id"],r["scenario"]
        if ident not in newly:
            continue
        prefix = {o["at"]:o["debit"] for o in prev[ident]["observations"]}
        recovered = []
        for ref in r["new_source_clocks"]:
            at = ref["at"]
            if at not in prefix:
                raise ValueError("original MR034 known-open prefix clock differs")
            if prefix[at] is None:
                recovered.append(ref | {"originalAdjustmentMissingness":sources.get((*ident,at)) or "UNKNOWN"})
        evidence.append({"id":r["id"],"scenario":r["scenario"],"day":r["day"],
                         "checkpoint":r["checkpoint"],"newlySupported":True,
                         "intervalPrefixSupported":r["required_interval_prefix"],
                         "recoveredObservations":recovered})
        counts[r["scenario"],"newlySupported"] += 1
        counts[r["scenario"],"recoveredObservations"] += len(recovered)
    support = json.loads((a/"checkpoint-capability.json").read_bytes())
    for s, group in support["scenarios"].items():
        subgroup = [r for r in current if r["scenario"]==s]
        group["newlySupported"] = counts[s,"newlySupported"]
        group["recoveredPrefixObservations"] = counts[s,"recoveredObservations"]
        group["sixIntervalsSupported"] = sum(r["required_interval_prefix"] for r in subgroup)
        group["unchangedOriginalPresent"] = sum(r["original_checkpoint_present"] for r in subgroup)
        group["unchangedOriginalUsable"] = sum(r["original_supported"] for r in subgroup)
    run = ROOT / (datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")+"-"+uuid4().hex[:10])
    run.mkdir(exist_ok=False)
    write(run/"checkpoint-capability.json",support)
    tape(run/"recovered-prefix-lineage.jsonl.gz",evidence)
    write(run/"manifest.json",{"stage":"checkpoint-capability","runs":[first,second],"parentFull":am,
                              "d03_executed":False,"outputs_sha256":{
                                  name:digest((run/name).read_bytes()) for name in (
                                      "checkpoint-capability.json","recovered-prefix-lineage.jsonl.gz")}})
    print(run, json.dumps(support), flush=True)


if __name__=="__main__":
    parser=ArgumentParser(description=__doc__)
    parser.add_argument("first")
    parser.add_argument("second")
    args=parser.parse_args()
    run(args.first,args.second)
