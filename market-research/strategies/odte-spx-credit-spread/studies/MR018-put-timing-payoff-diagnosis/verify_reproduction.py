"""Verify MR018 reproduction, parent ledger equality and every atlas asset."""

from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
from xml.etree import ElementTree
import json
import math
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"src"/"opportunities"))
from chronological_source import verify_manifest
from morning.audit import SHARED_RESEARCH
from displacement_source import keyed
from mechanism_source import MR017, PREREG, REF, REL, ROOT, registered
from pattern_discovery.sources import decode_gzip
from post_open.source import RUN_ID, read_bytes
from run_mr013_market import artifact, digest
from underlying_risk.source import file_blob, git_blob


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links=[]

    def handle_starttag(self,tag,attrs):
        self.links.extend(v for k,v in attrs if k in ("href","src"))


def manifest(root):
    return json.loads(read_bytes(root/"manifest.json"))


def verify():
    receipt=json.loads(file_blob(REL+"/diagnosis-receipt.json"))
    runs=(receipt["run_id"],receipt["reproduction_run_id"])
    assert len(set(runs))==2 and all(RUN_ID.fullmatch(r) for r in runs)
    paths=[ROOT/r for r in runs]
    m,reproduced=map(manifest,paths)
    assert digest(read_bytes(paths[0]/"manifest.json"))==receipt["manifest_sha256"]
    assert all(r["status"]=="completed" and r["stage"]=="diagnosis" and r["preregistration"]==PREREG
               and r["specification_sha256"]==registered() for r in (m,reproduced))
    assert m["outputs_sha256"]==reproduced["outputs_sha256"]==receipt["outputs_sha256"]
    assert m["source"]==reproduced["source"] and len(m["dates"])==148
    for name in m["outputs_sha256"]:
        for root,meta in zip(paths,(m,reproduced),strict=True):
            artifact(root,meta,name)
    for filename,sha in m["source_sha256"].items():
        assert digest(file_blob(filename))==sha
    for filename,sha in receipt["documents_sha256"].items():
        assert digest(file_blob(filename))==sha
    assert (m["mark_count"],m["candidate_count"],m["windows"],m["robust_zones"],m["book_day_count"],
            m["original_E01_admissions_per_book"],m["new_admissions"],m["repriced"])==(3552,21312,4251,567,2664,124,0,0)
    frozen,p=verify_manifest(json.loads(git_blob(REF,MR017+"/payoff-receipt.json")),"archived_payoffs")

    def load_tape(root,meta,name):
        return decode_gzip(artifact(root,meta,name))

    key=("day","book","spread","pricing")
    before=keyed(load_tape(frozen,p,"daily-books.jsonl.gz"),key)
    after=keyed(load_tape(paths[0],m,"trade-accounting-paths.jsonl.gz"),key)
    assert before.keys()==after.keys() and len(after)==2664
    n=0
    validated=0
    for key,row in before.items():
        result=after[key]
        assert row["daily_pnl"]==result["known_daily_pnl"] and row["resolved"]==result["resolved"]
        assert row["policy"]==result["policy"] and row["unresolved_reason"]==result["unresolved_reason"]
        entry=row["admission"]
        if not entry:
            assert result["entry"] is None and result["net"] is None
            continue
        n+=1
        for src,target in (("entry","entry"),("short","short"),("long","long"),("spot","spot"),("candidate_id","candidate_id")):
            assert entry[src]==result[target]
        if row["resolved"]:
            event=row["outcome"]
            assert event["exit_second"]==result["exit_at"] and event["reason"]==result["exit_reason"]
            assert event["gross_pnl_dollars"]==result["gross"] and event["net_pnl_dollars"]==result["net"]
            if result["raw_credit_points"] is not None and result["raw_debit_points"] is not None:
                validated+=1
        else:
            assert result["net"] is None
    assert n==1986
    ep=load_tape(paths[0],m,"displacement-episodes.jsonl.gz")
    assert len(ep)==264 and sum(r["marks"] for r in ep)==837 and len({e["day"] for e in ep})==131
    assert sum(e["left_censored"] for e in ep)==38
    ms=load_tape(paths[0],m,"misplaced.jsonl.gz")
    legacy=m["source"]["prior_archive"]
    old_root=SHARED_RESEARCH/"MR015-daily-opportunity-structure-discovery"/"runs"/legacy["mr015_run"]
    old_json=read_bytes(old_root/"manifest.json")
    assert digest(old_json)==legacy["mr015_manifest_sha256"]
    old_meta=json.loads(old_json)
    old_windows=load_tape(old_root,old_meta,"windows.jsonl.gz")
    old_zones=load_tape(old_root,old_meta,"original-policy-d-zones.jsonl.gz")
    assert len(old_windows)==4251 and len(old_zones)==567
    assert len(ms)==34 and all(r["earlier"]<r["later"] for r in ms)
    for r in ms:
        first=min((w for w in old_windows if (w["day"],w["side"],w["spread"],w["status"])==
                   (r["day"],"PUT","d10w10","favorable") and w["start"]>r["earlier"]),key=lambda w:w["start"])
        assert first["window_id"]==r["window"] and first["members"][0]==r["later_candidate"]
        assert first["start"]==r["later"]
    misses=load_tape(paths[0],m,"missed-opportunity-detail.jsonl.gz")
    assert Counter(r["primary_reason"] for r in misses)==Counter(M01=12,M02=115,M03=41,M05=39)
    skip=load_tape(paths[0],m,"skipped-date-detail.jsonl.gz")
    assert len(skip)==19 and math.isclose(sum(r["reference_pnl"] for r in skip),2892.4582588836,abs_tol=1e-8)
    assets=[paths[0]/n for n in m["outputs_sha256"] if n.startswith("atlas/")]
    assert sum(a.suffix==".svg" for a in assets)==148
    for p in assets:
        if p.suffix==".svg":
            ElementTree.parse(p)
        else:
            links=Links()
            links.feed(p.read_text(encoding="utf-8"))
            assert all((p.parent/n).is_file() for n in links.links),p
    print(f"Verified {len(after)} book-days, {n} frozen admissions, {validated} resolved raw mark pairs, "
          f"{len(ep)} episodes, {len(ms)} misplaced entries, {len(misses)} missed windows, "
          f"{len(m['outputs_sha256'])} deterministic outputs and {len(assets)} atlas assets.")


if __name__=="__main__":
    verify()
