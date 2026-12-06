"""Verify both MR025 run pairs, exact hashes and critical identity censuses."""
from collections import Counter
import gzip
from hashlib import sha256
import json
from math import isclose
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
DEFAULT = Path("C:/Workspaces/sharedData/ODTE-SPX/market-research/MR025-post-entry-risk-evolution/runs")


def check(ok, what):
    if not ok:
        raise ValueError(what)


def records(root, name):
    with gzip.open(root/(name+".jsonl.gz"),"rt",encoding="utf-8") as f:
        for line in f:
            yield json.loads(line)


def verify_run(base, stage, entry):
    run = base/entry["run_id"]
    raw = (run/"manifest.json").read_bytes()
    m = json.loads(raw)
    check(sha256(raw).hexdigest()==entry["manifest_sha256"],"manifest digest differs")
    hashes = entry["outputs_sha256"]
    check((m["stage"],m["run_id"],m["status"],m["outputs_sha256"])==(stage,run.name,"completed",hashes),
          "manifest identity differs")
    check({p.relative_to(run).as_posix() for p in run.rglob("*") if p.is_file()}==
          set(hashes)|{"manifest.json"},"on-disk output inventory differs")
    for path,expected in hashes.items():
        check(sha256((run/path).read_bytes()).hexdigest()==expected,f"{path} digest differs")
    return run,m


def stage_pair(base, tag, filename):
    first = json.loads((HERE/filename).read_bytes())
    second = first["reproduction"]
    check(first["run_id"]!=second["run_id"] and first["outputs_sha256"]==second["outputs_sha256"],
          f"{tag} independent hashes differ")
    result = verify_run(base,tag,first)
    verify_run(base,tag,second)
    return result


def verify(base):
    a,am = stage_pair(base,"market","market-freeze.json")
    b,bm = stage_pair(base,"analysis","analysis-receipt.json")
    dates = am["dates"]
    check(len(dates)==148 and dates==sorted(set(dates)) and dates==bm["dates"],"authorized calendar differs")
    check(not am["option_outcomes_accessed"] and bm["market_hashes"]==am["outputs_sha256"],
          "market-only freeze lineage differs")
    positions = {r["id"]:r for r in records(a,"positions")}
    check(len(positions)==5195 and Counter(r["side"] for r in positions.values())==Counter(PUT=2827,CALL=2368),
          "selected PCV2 side census differs")
    check(all(r["position"]["width"]==10 and r["position"]["distance"]>0 and r["position"]["position_id"]==r["id"]
              and r["day"] in dates and 36000<=r["entry"]<43200 for r in positions.values()),"position details differ")
    for n in ("fixed-risk","dynamic-buffer","causal-landmarks","buffer-states"):
        ids = [r["id"] for r in records(a,n)]
        check(len(ids)==5195 and set(ids)==positions.keys(),f"{n} census differs")
    life = {(r["id"],r["scenario"]):r for r in records(b,"lifecycles")}
    check(len(life)==10390 and set(life)=={(id_,s) for id_ in positions for s in ("baseline","conservative")},
          "lifecycle identities differ")
    for (id_,s),r in life.items():
        check(r["outcome"]["candidate_id"]==id_+"/"+s and r["outcome"]["credit"]==positions[id_]["position"][s+"_credit"],
              "credit or exact archived identity differs")
        check(not r["outcome"]["resolved"] or r["end"]==r["outcome"]["exit_event"]["exit_second"],"archived exit differs")
    stops = {(r["id"],r["scenario"]):r for r in records(b,"stops-and-overshoot")}
    check(stops.keys()=={k for k,r in life.items() if r["status"]=="stop_loss"},"stop census differs")
    for k,r in stops.items():
        check(r["margin"]>0 and isclose(r["margin"]*100,r["overshoot"],abs_tol=1e-8) and
              r["stop"]==life[k]["end"],"strict stop, timing or overshoot differs")
    for r in records(b,"common-mark-margin"):
        check(r["at"]<=min(life[r["id"],s]["end"] for s in ("baseline","conservative")) and
              isclose(r["delta_debit"]+r["threshold_component"],r["delta_margin"],abs_tol=1e-9),"common mark differs")
    n_warn = 0
    for r in records(b,"warning-observations"):
        n_warn+=1
        q = life[r["id"],r["scenario"]]
        if r["open"]:
            check(r["feature_known"] and (q["end"] is None or q["end"]>r["at"]),"warning after original exit")
        else:
            check(all(r[k] is None for k in ("W01","W02","W03","W04","W05","stop15","stop30")),"unknown warning treated as observed")
    check(n_warn==51950,"landmark census differs")
    result = json.loads((b/"results.json").read_bytes())
    check(result["opportunity"]["favorable_windows"]=={"PUT":433,"CALL":515} and
          result["opportunity"]["stable_windows"]=={"PUT":86,"CALL":48},"opportunity windows differ")
    index = (b/"atlas/index.html").read_text(encoding="utf-8")
    check(all(f'href="{d}.html"' in index for d in dates),"atlas date inventory differs")
    print(f"MR025 verified: {len(positions)} positions, {len(life)} scenario lifecycles, {len(stops)} stops, {n_warn} landmark assessments")


if __name__=="__main__":
    verify(Path(sys.argv[1]) if len(sys.argv)>1 else DEFAULT)
