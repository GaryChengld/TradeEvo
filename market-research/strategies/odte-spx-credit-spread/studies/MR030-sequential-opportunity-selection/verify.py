"""Validate MR030 receipts and independently replay recorded support and decisions."""
from collections import Counter, defaultdict
from fractions import Fraction
import gzip
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
DEFAULT=Path("C:/Workspaces/sharedData/ODTE-SPX/market-research")/HERE.name/"runs"
STATES=("S0","S1","S2","S3","S4","S5")


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def tape(root,name):
    with gzip.open(root/name,"rt",encoding="utf-8") as stream:
        return [json.loads(x) for x in stream]


def pair(root,receipt,stage):
    received=json.loads((HERE/receipt).read_bytes())
    manifests=[]
    for rec in (received,received["reproduction"]):
        run=root/rec["run_id"]
        f=run/"manifest.json"
        m=json.loads(f.read_bytes())
        assert digest(f)==rec["manifest_sha256"]
        assert m["stage"]==rec["stage"]==stage and m["status"]=="completed"
        assert len(m["dates"])==148 and m["dates"]==sorted(set(m["dates"]))
        assert m["evaluation_dates"]==m["dates"][20:]
        assert m["outputs_sha256"]==rec["outputs_sha256"]
        for name,h in m["outputs_sha256"].items():
            assert digest(run/name)==h,name
        manifests.append((run,m))
    (a,am),(b,bm)=manifests
    assert a!=b
    for k in ("registration","dates","evaluation_dates","code","outputs_sha256"):
        assert am[k]==bm[k]
    return a,am


def check_admissions(root):
    path,m=pair(root,"admission-freeze.json","admission")
    assert m["option_outcomes_accessed"] is False and m["current_day_evaluation_accessed"] is False
    d=tape(path,"decisions.jsonl.gz")
    admitted=tape(path,"admissions.jsonl.gz")
    table=tape(path,"historical-state-estimation.jsonl.gz")
    history=tape(path,"released-daily-rates.jsonl.gz")
    assert len(d)==3552 and len(admitted)==148 and len(table)==148*6
    g=defaultdict(list)
    for row in d:
        g[row["day"]].append(row)
    start={(r["day"],r["state"]):r for r in table}
    releases=defaultdict(list)
    for r in history:
        releases[r["released_for"]].append(r)
    assert sum(r["eligible"] for r in d)==796
    saved=defaultdict(list)
    for i,(day,admission) in enumerate(zip(m["dates"],admitted,strict=True)):
        cutoff=m["dates"][i-1] if i else None
        for r in releases[day]:
            assert r["day"]==cutoff and cutoff<day
            saved[r["state"]].append((r["slr"],r["observations"]))
        exact={}
        for state in STATES:
            counts=saved[state]
            n=sum(k for _,k in counts)
            obs=len(counts)
            p=sum((Fraction(y,k) for y,k in counts),Fraction())/obs if n>=20 and obs>=10 else None
            exact[state]=(n,obs,p)
            r=start[day,state]
            assert (r["cutoff"],r["observations"],r["dates"],r["probability"])==(
                cutoff,n,obs,float(p) if p is not None else None)
        group=g[day]
        assert len(group)==24 and len({r["entry"] for r in group})==24
        assert [r["entry"] for r in group]==sorted(r["entry"] for r in group)
        expected=None
        for r in group:
            assert r["training_cutoff"]==cutoff and 36000<=r["entry"]<43200
            assert not {"slr","label","payoff","pnl"} & r.keys()
            n,obs,p=exact.get(r["state"],(0,0,None))
            assert (r["state_observations"],r["state_dates"],r["probability"])==(
                n,obs,float(p) if p is not None else None)
            reason=("WARMUP" if i<20 else "DAILY_CAP_CONSUMED" if expected else
                    "ORIGINAL_ELIGIBILITY_FAILURE" if not r["eligible"] else "INSUFFICIENT_STATE_SUPPORT" if p is None else
                    "ADMITTED" if p>=Fraction(1,2) else "LOW_ESTIMATED_SLR_PROBABILITY")
            assert r["reason"]==reason and r["cap_before"] is bool(expected)
            if reason=="ADMITTED":
                expected=(r["entry"],r["candidate_position_id"])
                assert r["admitted_id"]==expected[1]
            else:
                assert r["admitted_id"] is None
            assert r["cap_after"] is bool(expected)
        assert admission["day"]==day
        if expected is None:
            assert admission["admission"] is None
        else:
            assert (admission["admission"]["entry"],admission["admission"]["position_id"])==expected
    print(len(m["outputs_sha256"]),"admission outputs reproduced")
    return m,admitted


def check(root):
    am,admitted=check_admissions(root)
    if not (HERE/"analysis-receipt.json").exists():
        return
    a,m=pair(root,"analysis-receipt.json","evaluation")
    assert m["frozen_admission_hashes"]==am["outputs_sha256"]
    market=tape(a,"market-admission-ledger.jsonl.gz")
    econ=tape(a,"economic-admission-ledger.jsonl.gz")
    assert Counter(r["book"] for r in market)==dict.fromkeys(("E03","E02","A","B"),128)
    assert len(econ)==1024 and {r["day"] for r in econ}==set(m["evaluation_dates"])
    scheduled={r["day"]:r["admission"] for r in admitted}
    for r in market:
        if r["book"]=="E03":
            assert r["id"]==(scheduled[r["day"]]["position_id"] if scheduled[r["day"]] else None)
        if r["status"]=="known_no_admission":
            assert r["capture"]==0 and not r["complete"]
    for r in econ:
        if r["outcome"] and r["outcome"]["assessment_status"]!="entry_ineligible" and not r["outcome"]["resolved"]:
            assert r["pnl"] is None
    results=json.loads((a/"market-results.json").read_bytes())
    by_book=defaultdict(list)
    for r in market:
        by_book[r["book"]].append(r)
    for book, group in by_book.items():
        row=results["books"][book]
        assert [r["day"] for r in group]==m["evaluation_dates"]
        assert row["admissions"]==sum(r["id"] is not None for r in group)
        hits=sum(r["complete"] and r["capture"]==1 for r in group)
        support=sum(r["complete"] for r in group)
        assert row["supported_slr"]==hits and row["supported"]==support
        assert row["precision"]==(hits/support if support else None)
        assert row["capture"]==hits/128
    captures=tape(a,"paired-capture-days.jsonl.gz")
    for ref in ("E02","A","B"):
        group=[r for r in captures if r["reference"]==ref]
        assert [r["day"] for r in group]==m["evaluation_dates"]
        got=[sum(r[k] for r in group)/128 for k in ("lower","upper")]
        assert got==results["comparisons"][ref]["capture"]["bounds"]
    atlas={x for x in m["outputs_sha256"] if x.startswith("atlas/")}
    assert atlas=={"atlas/index.html"} | {f"atlas/{d}.html" for d in m["dates"]}
    print(len(m["outputs_sha256"]),"evaluation and atlas outputs reproduced")


if __name__=="__main__":
    check(Path(sys.argv[1]) if len(sys.argv)>1 else DEFAULT)
