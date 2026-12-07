"""Verify MR026 support and analysis receipts and exact record identities."""
from collections import Counter
import gzip
from hashlib import sha256
import json
from math import isclose
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
DEFAULT = Path("C:/Workspaces/sharedData/ODTE-SPX/market-research/MR026-pricing-stop-sensitivity/runs")


def check(x,m):
    if not x:
        raise ValueError(m)


def records(root,file):
    with gzip.open(root/(file+".jsonl.gz"),"rt",encoding="utf-8") as f:
        for row in f:
            yield json.loads(row)


def verify_run(root,stage,entry):
    d = root/entry["run_id"]
    raw = (d/"manifest.json").read_bytes()
    m = json.loads(raw)
    expected = entry["outputs_sha256"]
    check(sha256(raw).hexdigest()==entry["manifest_sha256"],"manifest hash differs")
    check((m["stage"],m["status"],m["run_id"],m["outputs_sha256"])==(stage,"completed",d.name,expected),
          "run identity differs")
    observed = {p.relative_to(d).as_posix() for p in d.rglob("*") if p.is_file()}
    check(observed==set(expected)|{"manifest.json"},"physical archive inventory differs")
    for path,h in expected.items():
        check(sha256((d/path).read_bytes()).hexdigest()==h,f"artifact hash differs: {path}")
    return d,m


def pair(root,filename,tag):
    a = json.loads((HERE/filename).read_bytes())
    b = a["reproduction"]
    check(a["run_id"]!=b["run_id"] and a["stage"]==b["stage"]==tag and a["outputs_sha256"]==b["outputs_sha256"],
          "independent reproduction receipt differs")
    first = verify_run(root,tag,a)
    verify_run(root,tag,b)
    return first


def verify(root):
    a,am = pair(root,"support-freeze.json","support")
    b,bm = pair(root,"analysis-receipt.json","analysis")
    dates = am["dates"]
    check(len(dates)==148 and dates==sorted(set(dates)) and dates==bm["dates"],"opened calendar differs")
    check(not am["component_outcomes_calculated"] and am["outputs_sha256"]==bm["support_hashes"],
          "support freeze precedes recombination")
    pos = {r["id"]:r for r in records(a,"positions")}
    check(Counter(r["side"] for r in pos.values())==Counter(PUT=2827,CALL=2368),"selected census differs")
    count = Counter(r["original"][s]["status"] for r in pos.values() for s in ("baseline","conservative"))
    check(count["stop_loss"]==4577 and sum(count.values())==10390,"original scenario census differs")
    windows = {r["id"]:r for r in records(a,"support-windows")}
    check(windows.keys()==pos.keys(),"support-window identity differs")
    exact = list(records(a,"exact-common-marks"))
    check(Counter(r["side"] for r in exact)==Counter(PUT=29677,CALL=18429),"MR025 common marks differ")
    idx = {(r["id"],r["at"]):r for r in exact}
    check(len(idx)==48106,"duplicate simultaneous mark")
    for id_,r in windows.items():
        clock = r["clock"]
        check(clock==list(range(r["entry"]+300,r["entry"]+300*(len(clock)+1),300)) and
              all(idx[id_,t]["primary"] and t<=r["bound"] for t in clock),"unsupported primary clock")
    life = {(r["id"],r["scenario"]):r for r in records(b,"synthetic-lifecycles")}
    check(len(life)==20780 and {i for i,_ in life}==set(pos),"synthetic lifecycle identity census differs")
    scenario_map = {"S00":("baseline","baseline"),"S01":("conservative","baseline"),
                    "S02":("baseline","conservative"),"S03":("conservative","conservative")}
    for (i,s),r in life.items():
        c,d = scenario_map[s]
        check((r["credit_source"],r["debit_source"])==(c,d) and r["credit"]==pos[i]["position"][c+"_credit"],
              "component mapping differs")
        t = r["event"]
        if t is None:
            check(r["net"] is None and r["gross"] is None,"censored/unsupported result has economic values")
        else:
            check(t in windows[i]["clock"] and r["fee"]==2.,"unsupported exit or unstandardized fees")
            check(isclose(r["net"],100*(r["credit"]-r["debit"])-2,abs_tol=1e-8),"modeled accounting differs")
            if r["status"]=="stop_loss":
                check(r["debit"]>2*r["credit"] and isclose(r["overshoot"],
                      100*(r["debit"]-2*r["credit"]),abs_tol=1e-8),"strict stop or overshoot differs")
            if s in ("S00","S03"):
                check(r["original_parity"]["observable"] and pos[i]["original"][d]["end"]==t,"archived parity differs")
    for row in records(b,"same-mark-components"):
        check((row["id"],row["at"]) in idx and isclose(row["margin_interaction"],0,abs_tol=1e-9),
              "same-mark mechanical arithmetic differs")
    summary = json.loads((b/"results.json").read_bytes())
    check(summary["original_mr024"]["identities"]==123,"frozen MR024 cohort differs")
    index = (b/"atlas/index.html").read_text(encoding="utf-8")
    check(all(f'href="{d}.html"' in index for d in dates),"atlas date link missing")
    print("MR026 verified: 5,195 positions, 48,106 exact common marks, 20,780 scenario rows, and 148 atlas dates")


if __name__=="__main__":
    verify(Path(sys.argv[1]) if len(sys.argv)>1 else DEFAULT)
