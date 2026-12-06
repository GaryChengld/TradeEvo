"""Verify MR019 freeze, source parity, reproduction and atlas assets."""

from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
from xml.etree import ElementTree
import json
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"src"/"opportunities"))

from practical_source import REL, archived_books, rows, stage_guard, verified
from run_mr013_market import digest
from underlying_risk.source import file_blob


class References(HTMLParser):
    def __init__(self):
        super().__init__()
        self.references=[]

    def handle_starttag(self,tag,attrs):
        self.references.extend(v for k,v in attrs if k in ("src","href"))


def verify():
    f,fm,commit=stage_guard()
    record=json.loads(file_blob(REL+"/revaluation-receipt.json"))
    first,a=verified(record,"revaluation")
    second,b=verified(record["reproduction"],"revaluation")
    assert first!=second and a["freeze_commit"]==b["freeze_commit"]==commit
    assert a["outputs_sha256"]==b["outputs_sha256"]
    assert a["source"]==b["source"]
    assert a["source_sha256"]==b["source_sha256"]
    for name,sha in (a["source_sha256"]|record["documents_sha256"]).items():
        assert digest(file_blob(name))==sha,name
    assert len(a["dates"])==148
    assert (a["scope_cells"],a["original_admissions_E01"],a["original_candidates"],a["original_book_records"],
            a["original_windows"],a["original_zones"],a["reference_parity"])==(14208,124,21312,2664,4251,567,32)
    frozen=rows(f,fm,"construction.jsonl.gz")
    old,receipt=archived_books()
    assert receipt["manifest_sha256"]==a["source"]["mr017_payoff_manifest"]
    assert len({(r["day"],r["entry"]) for r in frozen})==3552
    assert set(Counter(r["day"] for r in frozen).values())=={96}
    selected={r["position"]["position_id"]:r["position"] for r in frozen+rows(f,fm,"r3-construction.jsonl.gz") if r["position"]}
    payoff={r["position"]["position_id"]:r for r in rows(first,a,"revalued-positions.jsonl.gz")}
    marks=rows(first,a,"model-valuation-paths.jsonl.gz")
    assert selected.keys()==payoff.keys()=={m["position_id"] for m in marks}
    assert len(selected)==len(marks)==a["selected_PCv1"]+a["selected_R3"]
    for r in marks:
        ident=r["position_id"]
        assert payoff[ident]["position"]==selected[ident]
        p=selected[ident]
        assert r["marks"][0]==[p["entry"],p["nominal"],p["raw_credit"],None,None]
        assert p["distance"]>=30 and p["short"]%5==0 and abs(p["long"]-p["short"])==p["width"]
        if p["method"]=="PCV1":
            assert 1.00<=p["baseline_credit"]<=1.20
        for name,frame in payoff[ident]["pricing"].items():
            assert frame["candidate_id"]==ident+"/"+name
            assert frame["credit"]==p[name+"_credit"]
            if frame["resolved"]:
                assert frame["pnl"]==frame["exit_event"]["net_pnl_dollars"]
            else:
                assert frame["pnl"] is None
    entries=rows(first,a,"fixed-replay.jsonl.gz")
    assert len(entries)==2664
    for r in entries:
        original=old[r["day"],r["book"],"d10w10",r["scenario"]]["admission"]
        assert r["entry"]==(original["entry"] if original else None)
        if r["position_id"]:
            p=selected[r["position_id"]]
            assert (p["day"],p["entry"],p["spot"])==(r["day"],original["entry"],original["spot"])
    opps=rows(first,a,"practical-opportunity-cells.jsonl.gz")
    windows=rows(first,a,"practical-windows.jsonl.gz")
    assert len(opps)==sum(w["marks"] for w in windows)==len(frozen)
    win_index={w["window_id"]:w for w in windows}
    for r in opps:
        w=win_index[r["window_id"]]
        assert (r["day"],r["side"],r["width"])==(w["day"],w["side"],w["width"])
        assert w["start"]<=r["entry"]<=w["end"]
    assets=[first/n for n in a["outputs_sha256"] if n.startswith("atlas/")]
    assert sum(p.suffix==".svg" for p in assets)==296
    assert sum(p.suffix==".html" for p in assets)==149
    for p in assets:
        if p.suffix==".svg":
            ElementTree.parse(p)
        else:
            links=References()
            links.feed(p.read_text(encoding="utf-8"))
            assert all((p.parent/n).is_file() for n in links.references),p
    print(f"Verified {len(frozen)} attempts, {len(selected)} exact priced positions, {len(entries)} fixed replay "
          f"book-days, {len(windows)} windows, {len(assets)} atlas files and {len(a['outputs_sha256'])} deterministic artifacts.")


if __name__=="__main__":
    verify()
