"""Verify MR029 stage receipts and reproduce core checks from immutable ledgers."""
from collections import Counter
import gzip
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
DEFAULT = Path("C:/Workspaces/sharedData/ODTE-SPX/market-research") / HERE.name / "runs"


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def reading(path, name):
    return json.loads((path/name).read_bytes())


def tape(path, name):
    with gzip.open(path/name, "rt", encoding="utf-8") as stream:
        return [json.loads(x) for x in stream]


def stage_pair(root, name, stage):
    receipt = reading(HERE, name)
    manifests = []
    for rec in (receipt,receipt["reproduction"]):
        run = root / rec["run_id"]
        actual = reading(run,"manifest.json")
        assert digest(run/"manifest.json")==rec["manifest_sha256"]
        assert actual["stage"]==rec["stage"]==stage and actual["status"]=="completed"
        assert len(sorted(set(actual["dates"])))==148 and actual["dates"]==sorted(actual["dates"])
        assert actual["outputs_sha256"]==rec["outputs_sha256"]
        for n,h in actual["outputs_sha256"].items():
            assert digest(run/n)==h,n
        manifests.append((run,actual))
    (a,am),(b,bm)=manifests
    assert a!=b
    for k in ("outputs_sha256","registration","dates","code"):
        assert am[k]==bm[k],k
    return a,am


def verify(root):
    a,market=stage_pair(root,"market-freeze.json","market")
    assert market["option_outcomes_accessed"] is False
    assert set(market["prepared"])=={"causal-episodes.jsonl.gz","pre-outcome-pairs.jsonl.gz"}
    assert all(market["outputs_sha256"][n]==h for n,h in market["prepared"].items())
    causal=tape(a,"causal-episodes.jsonl.gz")
    pre=tape(a,"pre-outcome-pairs.jsonl.gz")
    index={(r["day"],r["entry"]):r for r in causal}
    assert len(index)==3552 and len(pre)==188
    assert Counter(d for d,_ in index)=={d:24 for d in market["dates"]}
    assert all(36000<=t<43200 for _,t in index)
    assert all(not ({"label","slr","pnl","position_id","duration_minutes"} & r.keys()) for r in causal)
    assert sum(r["qualifies"] is True for r in causal)==1318
    for p in pre:
        assert p["later"]-p["origin"]==900
        if p["status"]=="paired":
            members=[index[p["day"],p["origin"]+i*300] for i in range(4)]
            assert len({r["episode"] for r in members})==1 and all(r["qualifies"] for r in members)
            assert all(abs(x)<=5 for x in p["range_gaps"].values())
            assert members[0]["state"]=="fresh_origin" and all(members[i]["support"] for i in (0,3))
    ep=tape(a,"episode-formation.jsonl.gz")
    windows=tape(a,"slr-window-correspondence.jsonl.gz")
    assert len(ep)==249 and sum(r["left_censored"] for r in ep)==61
    assert len(windows)==470 and sum(w["stable"] for w in windows)==192
    print(len(market["outputs_sha256"]), "market-only outputs reproduced")
    if not (HERE/"analysis-receipt.json").exists():
        return
    b,joined=stage_pair(root,"analysis-receipt.json","correspondence")
    assert joined["market_hashes"]==market["outputs_sha256"]
    admit=tape(b,"admission-diagnosis.jsonl.gz")
    opp=tape(b,"later-feasibility.jsonl.gz")
    first=tape(b,"later-first-per-layer.jsonl.gz")
    w=tape(b,"missed-windows.jsonl.gz")
    assert len(admit)==109 and len({r["id"] for r in admit})==109
    assert all(r["first_common_eligible"] for r in admit)
    assert sum(r["label"]["slr"] is True for r in admit)==39
    assert len(first)==70 and sum(r["later_window_start"] is not None for r in first)==63
    assert all(r["entry"]>r["original_entry"] and (not r["layers"]["cap_only"] or r["layers"]["common"]) for r in opp)
    assert {(r["day"],r["start"],r["end"]) for r in w}=={(r["day"],r["start"],r["end"]) for r in windows}
    assert sum(r["captured"] for r in w)==39
    assert Counter(r["reason"] for r in w)=={"captured":39,"location_never_qualified":229,
            "insufficient_history":18,"pcv2_infeasible":48,"cap_consumed":136}
    assert sum(r["layers"]["cap_only"] for r in opp)==223
    assert sum(r["first"]["cap_only"] is not None for r in first)==55
    pos = {(r["day"],r["entry"]):r for r in opp}
    assert sum(pos[r["day"],r["later_window_start"]]["layers"]["common"]
               for r in first if r["later_window_start"] is not None)==40
    assert {x for x in joined["outputs_sha256"] if x.startswith("atlas/")}==(
        {"atlas/index.html"} | {f"atlas/{d}.html" for d in market["dates"]})
    print(len(joined["outputs_sha256"]), "joined output and atlas hashes reproduced")


if __name__=="__main__":
    verify(Path(sys.argv[1]) if len(sys.argv)>1 else DEFAULT)
