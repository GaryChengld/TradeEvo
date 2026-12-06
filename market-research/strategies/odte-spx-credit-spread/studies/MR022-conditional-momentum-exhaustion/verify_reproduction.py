"""Verify MR022 independent output hashes and exact predecessor identities."""
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
import json
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"src"/"opportunities"))
from location_admission import PC_REL, frozen as mr021_frozen, run_manifest
from momentum_market import REL, ROOT, guard, parent_receipt
from practical_source import rows
from run_mr013_market import artifact
from unconstrained_source import verified
from underlying_risk.source import file_blob, fingerprints


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.targets=[]

    def handle_starttag(self,tag,attrs):
        if tag=="a":
            self.targets.extend(v for k,v in attrs if k=="href")


def verify():
    a,am,commit=guard()
    receipt=json.loads(file_blob(REL+"/analysis-receipt.json"))
    u,m=run_manifest(ROOT,receipt,"complete")
    v,n=run_manifest(ROOT,receipt["reproduction"],"complete")
    assert u!=v and m["outputs_sha256"]==n["outputs_sha256"]
    assert m["market_commit"]==n["market_commit"]==commit
    assert m["market_hashes"]==n["market_hashes"]==am["outputs_sha256"]
    assert m["source"]==n["source"] and m["code"]==n["code"]==fingerprints(("momentum_outcomes.py",))
    for root,manifest in ((u,m),(v,n)):
        for name in manifest["outputs_sha256"]:
            artifact(root,manifest,name)
    ft=rows(a,am,"causal-momentum.jsonl.gz")
    scheduled=[r for r in ft if r["scheduled"]]
    assert len(scheduled)==7104 and len({(r["day"],r["entry"]) for r in scheduled})==3552
    assert not any(set(x)&{"pnl","lifecycle","paths","outcome","favorable"} for x in ft)
    assert Counter(x["side"] for x in scheduled if x["inside"])=={"PUT":818,"CALL":1318}
    source,pm=verified(parent_receipt(PC_REL+"/revaluation-receipt.json"),"revaluation")
    archive={x["position"]["position_id"]:x for x in rows(source,pm,"positions.jsonl.gz")}
    joined=rows(u,m,"pcv2-correspondence.jsonl.gz")
    assert len(joined)==7104
    positions=[r for r in joined if r["lifecycle"]]
    assert len(positions)==5195 and len({r["lifecycle"]["position"]["position_id"] for r in positions})==5195
    assert all(r["lifecycle"]==archive[r["lifecycle"]["position"]["position_id"]] for r in positions)
    frozen,fm,_=mr021_frozen()
    expected={(r["day"],r["side"],r["admission"]["position_id"])
              for r in rows(frozen,fm,"schedule.jsonl.gz") if r["role"]=="E" and r["admission"]}
    admitted=rows(u,m,"admissions.jsonl.gz")
    assert { (r["day"],r["side"],r["lifecycle"]["position"]["position_id"]) for r in admitted }==expected
    later=rows(u,m,"later.jsonl.gz")
    assert Counter(r["side"] for r in later)=={"PUT":28,"CALL":32}
    assert Counter(r["side"] for r in later if r["episode"]=="same")=={"PUT":18,"CALL":16}
    assert len([name for name in m["outputs_sha256"] if name.startswith("atlas/")])==149
    links=Links()
    links.feed((u/"atlas/index.html").read_text(encoding="utf-8"))
    assert set(links.targets)=={f"{day}.html" for day in am["dates"]}
    result=json.loads(artifact(u,m,"results.json"))
    assert result["inventory"]["PUT"]["favorable_windows"]==433 and result["inventory"]["CALL"]["favorable_windows"]==515
    assert len(result["cases"])==20
    print(f"MR022 verified {len(am['outputs_sha256'])} market-only and {len(m['outputs_sha256'])} completed hashes, "
          f"{len(positions)} lifecycle identities, {len(admitted)} admissions, {len(later)} original later marks and 148 daily pages")


if __name__=="__main__":
    verify()
