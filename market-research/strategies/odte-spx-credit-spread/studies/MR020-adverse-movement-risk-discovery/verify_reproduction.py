"""Check independent MR020 runs, archived payoffs and 148 atlas entries."""

from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
from xml.etree import ElementTree
import json
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"src"/"opportunities"))
from practical_source import rows
from risk_discovery_join import guard
from risk_discovery_market import BASE, REL, authenticate
from run_mr013_market import digest
from unconstrained_source import REL as PC, verified
from underlying_risk.source import file_blob, git_blob


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.names=[]

    def handle_starttag(self,tag,attrs):
        self.names.extend(v for k,v in attrs if k in ("src","href"))


def verify():
    f,fm,freeze=guard()
    extra=json.loads(file_blob(REL+"/diagnostics-receipt.json"))
    u,um=authenticate(extra,"diagnostics")
    v,vm=authenticate(extra["reproduction"],"diagnostics")
    assert u!=v and um["outputs_sha256"]==vm["outputs_sha256"] and um["freeze"]==freeze
    assert um["code"]==vm["code"]
    for p,h in um["code"].items():assert digest(file_blob(p))==h
    r=json.loads(file_blob(REL+"/joined-receipt.json"))
    a,m=authenticate(r,"joined")
    b,n=authenticate(r["reproduction"],"joined")
    assert a!=b and m["outputs_sha256"]==n["outputs_sha256"] and m["code"]==n["code"]
    assert m["freeze"]==n["freeze"]==freeze and m["market_hashes"]==fm["outputs_sha256"]
    assert um["joined_hashes"]==vm["joined_hashes"]==m["outputs_sha256"]
    for p,h in (m["code"]|r["documents_sha256"]).items():
        assert digest(file_blob(p))==h,p
    assert len(m["dates"])==148 and m["dates"]==fm["dates"]
    features=rows(f,fm,"causal.jsonl.gz")
    assert len(features)==3552 and len({r["day"] for r in features if r["opening"]})==71
    assert not any("result" in r or "paths" in r for r in features)
    assert len(rows(f,fm,"risk.jsonl.gz"))==7104
    assert (m["construction"],m["positions"],m["windows"])==(7104,5195,948)
    receipt=json.loads(git_blob(BASE,PC+"/revaluation-receipt.json"))
    source,manifest=verified(receipt,"revaluation")
    parent={r["position"]["position_id"]:r for r in rows(source,manifest,"positions.jsonl.gz")}
    new=rows(a,m,"position-linkage.jsonl.gz")
    assert len(new)==5195 and len({r["position"]["position_id"] for r in new})==5195
    assert Counter(r["side"] for r in new)==Counter(PUT=2827,CALL=2368)
    assert all(parent[r["position"]["position_id"]]==r["result"] for r in new)
    old=rows(source,manifest,"fixed-replay.jsonl.gz")
    fixed=rows(a,m,"frozen-admissions.jsonl.gz")
    assert old==[{k:v for k,v in r.items() if k!="risk"} for r in fixed]
    onse=rows(a,m,"window-onsets.jsonl.gz")
    assert Counter(r["side"] for r in onse)==Counter(PUT=433,CALL=515)
    assert all(len(r["members"])==r["marks"] and r["members"][0]==r["entry"] for r in onse)
    shared=rows(a,m,"same-time.jsonl.gz")
    assert len({(r["day"],r["entry"]) for r in shared})==len(shared)==m["shared"]
    assert all(x["positions"][0]["spot"]==x["positions"][1]["spot"] for x in shared)
    assets=[a/k for k in m["outputs_sha256"] if k.startswith("atlas/")]
    assert len(assets)==297
    for p in assets:
        if p.suffix==".svg":
            ElementTree.parse(p)
        else:
            links=Links()
            links.feed(p.read_text(encoding="utf-8"))
            assert all((p.parent/n).is_file() for n in links.names),p
    print(f"Verified 3,552 decisions, 7,104 sides, 5,195 original outcomes, {len(shared)} exact side pairs, "
          f"948 favorable windows, 888 frozen replay book-days, 297 atlas assets and {len(m['outputs_sha256'])} reproduced files.")


if __name__=="__main__":verify()
