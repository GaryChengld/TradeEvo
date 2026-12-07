"""Verify reproduced MR035 historical and synthetic archive artifacts."""
from collections import Counter
import json
from pathlib import Path
import platform
import sys

platform.machine = lambda: "AMD64"
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src" / "opportunities"))

from archive_readiness_source import REPO, verify_receipt
from practical_source import rows
from run_mr013_market import artifact, digest
from underlying_risk.source import git_blob
from valuation_archive_fixtures import demonstration


def check(flag, error):
    if not flag:
        raise ValueError(error)


def run():
    a, m, rev = verify_receipt("historical","historical-capability-freeze.json")
    b, n, published = verify_receipt("synthetic","synthetic-reproduction.json")
    check(n["historical_commit"]==rev and n["synthetic_only"] and not n["pricer_used"],"lineage differs")
    check(len(n["schema_hashes"])==4 and all(digest(git_blob(published,p))==v
          and digest((REPO/p).read_bytes().replace(b"\r\n",b"\n"))==v for p,v in n["schema_hashes"].items()),
          "synthetic schema identity differs")
    check(len(m["dates"])==148 and m["dates"]==n["dates"],"calendar differs")
    check(not m["historical_prices_generated"] and not m["strategy_replay"],"historical scope differs")
    src=json.loads(artifact(a,m,"source-reconciliation.json"))
    matrix=json.loads(artifact(a,m,"capability-matrix.json"))
    check(src["raw_MR027_complete"]==1588 and src["selected"]==5195 and src["D01"]==143,"original counts differ")
    check(matrix["PCV2/baseline/deadline/all"]["raw_prefix"]==1588,"raw support differs")
    data=rows(a,m,"missingness-ledger.jsonl.gz")
    counts=Counter((r["scenario"],r["primary"]["raw"]) for r in data)
    summary=json.loads(artifact(a,m,"root-cause-summary.json"))
    for s in ("baseline","conservative"):
        check(counts[s,"RAW_VIX_MISSING"]==summary["PCV2/raw/RAW_VIX_MISSING"][s],"VIX attribution differs")
        check(counts[s,"UNKNOWN"]==summary["PCV2/raw/UNKNOWN"][s],"unknown evidence differs")
    check(len(data)==src["missing_scenario_slots"],"gap census differs")
    _,_,_,parity=demonstration()
    check(parity==json.loads(artifact(b,n,"fixture-parity.json")),"fixture checks differ")
    print("MR035 verified reproduced historical support, unknown classifications, independent synthetic readers and Policy D fixture parity.")


if __name__=="__main__":
    run()
