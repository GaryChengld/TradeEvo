"""Verify both MR017 stage boundaries and complete deterministic reproductions."""

from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
from xml.etree import ElementTree
import json
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"src"/"opportunities"))
from chronological_source import BOOKS, OUT, REL, SCENARIOS, SPREADS, entry_guard, verify_manifest
from displacement_source import keyed
from pattern_discovery.sources import decode_gzip
from post_open.source import RUN_ID, read_bytes
from run_mr013_market import artifact, digest
from underlying_risk.source import file_blob, git_blob


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links=[]

    def handle_starttag(self,tag,attrs):
        self.links.extend(value for key,value in attrs if key in ("href","src"))


def reload(receipt,stage):
    r=json.loads(file_blob(REL+"/"+receipt))
    root,manifest=verify_manifest(r,stage)
    counterpart=r["reproduction_run_id"]
    assert RUN_ID.fullmatch(counterpart) and counterpart!=root.name
    other=OUT/counterpart
    copy=json.loads(read_bytes(other/"manifest.json"))
    assert copy["status"]=="completed" and copy["stage"]==manifest["stage"]
    assert copy["spec_sha256"]==manifest["spec_sha256"] and copy["outputs_sha256"]==manifest["outputs_sha256"]
    for name in manifest["outputs_sha256"]:
        artifact(other,copy,name)
    for name,sha in r["documents_sha256"].items():
        assert digest(file_blob(name))==sha
    return root,manifest


def verify():
    _,_,freeze=entry_guard()
    e,em=reload("admission-freeze.json","causal_admissions")
    o,om=reload("payoff-receipt.json","archived_payoffs")
    assert om["entry_freeze"]==freeze and om["entry_run"]==e.name
    assert om["entry_manifest_sha256"]==digest(read_bytes(e/"manifest.json"))
    assert not em["admission_outcome_fields_loaded"]
    assert em["dates"]==om["dates"] and len(em["dates"])==148
    def tape(root,meta,name):
        return decode_gzip(artifact(root,meta,name))
    signals=keyed(tape(e,em,"market-signals.jsonl.gz"))
    quotes=keyed(tape(e,em,"entry-quotes.jsonl.gz"),("date","entry_second","side","spread"))
    ca=keyed(tape(e,em,"book-admissions.jsonl.gz"),("day","book","spread","pricing"))
    po=keyed(tape(o,om,"daily-books.jsonl.gz"),("day","book","spread","pricing"))
    assert len(signals)==3552 and len(quotes)==21312 and len(ca)==148*len(BOOKS)*len(SPREADS)*len(SCENARIOS)
    assert ca.keys()==po.keys()
    assert om["windows"]==4251 and om["zones"]==567
    assert Counter(s["qualified"] is not None for s in signals.values())[True]==3327
    for key,r in ca.items():
        day,book,spread,price=key
        assert not {"outcome","risk","capture","daily_pnl"} & set(r)
        assert [x["entry"] for x in r["attempts"]]==sorted({x["entry"] for x in r["attempts"]})
        assert len([x for x in r["attempts"] if x["decision"]=="admitted"])<=1
        assert po[key]["admission"]==r["admission"]
        if r["template"] and r["template"]["source_day"]:
            assert r["template"]["source_day"]<day
        if not r["admission"]:
            assert po[key]["daily_pnl"]==0
            continue
        a=r["admission"]
        t=a["entry"]
        s=signals[day,t]
        q=quotes[day,t,"PUT",spread]
        assert s["qualified"] is not None and q["candidate_id"]==a["candidate_id"]
        assert q["clocks"]["0"][price]["credit_points"]==a["entry_credit_points"]
        assert 36000<=t<43200 and not (book=="E01" and not s["origin"])
        assert (po[key]["daily_pnl"] is None)==(not po[key]["resolved"])
    for name,source in om["source_sha256"].items():
        assert digest(file_blob(name))==source
    atlas=[o/n for n in om["outputs_sha256"] if n.startswith("atlas/")]
    assert sum(a.suffix==".svg" for a in atlas)==148
    for file in atlas:
        if file.suffix==".svg":
            ElementTree.parse(file)
        elif file.suffix==".html":
            page=Links()
            page.feed(file.read_text(encoding="utf-8"))
            assert all((file.parent/name).is_file() for name in page.links),file
    print(f"Verified {len(signals)} decision marks, {len(quotes)} candidates, {len(ca)} book-days, "
          f"{len(em['outputs_sha256'])+len(om['outputs_sha256'])} deterministic outputs and {len(atlas)} atlas assets.")


if __name__=="__main__":
    verify()
