"""Read-only verification of the MR024 admission and completed artifact pairs."""
from collections import Counter
import gzip
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
DEFAULT = Path("C:/Workspaces/sharedData/ODTE-SPX/market-research/MR024-call-displacement-chronological/runs")


def check(condition, why):
    if not condition:
        raise ValueError(why)


def binding(base, receipt):
    root = base/receipt["run_id"]
    raw = (root/"manifest.json").read_bytes()
    check(sha256(raw).hexdigest()==receipt["manifest_sha256"],"manifest hash differs")
    m = json.loads(raw)
    output = receipt["outputs_sha256"]
    check((m["stage"],m["status"],m["run_id"],m["outputs_sha256"]) ==
          (receipt["stage"],"completed",receipt["run_id"],output),"manifest identity differs")
    check({p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}==
          set(output)|{"manifest.json"},"artifact inventory differs")
    for path, expected in output.items():
        check(sha256((root/path).read_bytes()).hexdigest()==expected,f"{path} hash differs")
    return root,m


def read(root, name):
    with gzip.open(root/(name+".jsonl.gz"),"rt",encoding="utf-8") as f:
        return [json.loads(line) for line in f]


def stage(base, filename, tag, size):
    receipt = json.loads((HERE/filename).read_bytes())
    duplicate = receipt["reproduction"]
    check(receipt["stage"]==duplicate["stage"]==tag and receipt["run_id"]!=duplicate["run_id"],
          "independent stage binding differs")
    check(receipt["outputs_sha256"]==duplicate["outputs_sha256"] and len(receipt["outputs_sha256"])==size,
          "reproduction hashes or count differ")
    primary = binding(base,receipt)
    binding(base,duplicate)
    return primary


def verify(base):
    a,am = stage(base,"admission-freeze.json","admission",6)
    b,bm = stage(base,"analysis-receipt.json","analysis",158)
    dates = am["dates"]
    check(len(dates)==148 and dates==sorted(set(dates)) and dates==bm["dates"],"calendar differs")
    check(not am["future_fields_accessed"] and bm["admission_hashes"]==am["outputs_sha256"],
          "outcome-blind boundary differs")
    causal = read(a,"causal")
    check(len(causal)==3552 and Counter(x["day"] for x in causal)==dict.fromkeys(dates,24),"causal census differs")
    check(sum(x["displacement"] is None for x in causal)==225,"displacement knownness differs")
    check(all((x["exact_close_available_at"] is None)==(x["displacement"] is None) and
              (x["exact_close_available_at"] is None or len(x["exact_close_available_at"])==7 and
               max(x["exact_close_available_at"])<=x["entry"]) for x in causal),"causal close identities differ")
    schedule = read(a,"schedule")
    frozen = {(x["book"],x["day"]):x for x in schedule}
    check(len(schedule)==len(frozen)==444 and {b for b,d in frozen}=={"E01","A","B"},"logical census differs")
    check(Counter(x["book"] for x in schedule if x["admission"])==Counter(E01=123,A=144,B=75),"admissions differ")
    decisions = read(a,"decisions")
    check(len(decisions)==10656 and all(x["side"]=="CALL" for x in decisions),"decision census differs")
    templates = read(a,"templates")
    for i,r in enumerate(templates):
        check(r["day"]==dates[i] and all(q==frozen["E01",q["day"]]["admission"] and
              q["day"] in dates[max(0,i-20):i] for q in r["donors"]),"template donor scope differs")
        check((i<20 and not r["donor"]) or (i>=20 and r["donor"] in r["donors"] and len(r["donors"])>=5),
              "template donor threshold differs")
    books = read(b,"books")
    by_key = {(x["book"],x["day"],x["scenario"]):x for x in books}
    check(len(books)==len(by_key)==888,"scenario census differs")
    for k,f in frozen.items():
        r,s = [by_key[(*k,tag)] for tag in ("baseline","conservative")]
        check(r["admission"]==s["admission"]==f["admission"] and r["position"]==s["position"] and
              r["status"]==s["status"]==f["status"],"scenario admission changed")
        if r["position"]:
            check(r["position"]["side"]=="CALL" and r["position"]["width"]==10 and
                  r["position"]["position_id"]==f["admission"]["position_id"],"PCV2 geometry differs")
    pairs = read(b,"paired-days")
    check(Counter(x["control"] for x in pairs)==Counter(A=296,B=256),"paired date masks differ")
    check(all(x["delta"]==x["low"]==x["high"]==0 for x in pairs if x["same"]),"exact cancellation differs")
    missed = read(b,"missed-window-audit")
    check(len({(x["book"],x["window"]) for x in missed})==len(missed)==1545,"window census differs")
    check(Counter(x["book"] for x in missed if x["captured"])==Counter(E01=61,A=71,B=32),
          "captured window census differs")
    later = read(b,"later-opportunities")
    check(len(later)==40 and len({x["day"] for x in later})==40 and all(x["entry"]<x["later"] for x in later),
          "later identity census differs")
    case_index = (b/"atlas/index.html").read_text(encoding="utf-8")
    check(all(f'href="{d}.html"' in case_index for d in dates),"atlas date link missing")
    print("MR024 verified: two admission and two completed runs, 444 logical and 888 scenario book-days, 515 windows")


if __name__ == "__main__":
    verify(Path(sys.argv[1]) if len(sys.argv)>1 else DEFAULT)
