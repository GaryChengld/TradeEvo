"""Verify the complete frozen selection, outcome lineage and reproduced PCV2 artifacts."""

from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
from xml.etree import ElementTree
import json
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"src"/"opportunities"))

from practical_source import archived_books, rows
from practical_valuation import equal
from run_mr013_market import digest
from unconstrained_selection import otm_grid
from unconstrained_source import REL, prior_payoff, registration, selection_guard, verified
from unconstrained_valuation import same_geometry
from underlying_risk.source import file_blob


class AssetLinks(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links=[]

    def handle_starttag(self,tag,attrs):
        self.links.extend(v for k,v in attrs if k in ("src","href"))


def verify():
    cfg,_=registration()
    s,sm,freeze=selection_guard()
    receipt=json.loads(file_blob(REL+"/revaluation-receipt.json"))
    a,am=verified(receipt,"revaluation")
    b,bm=verified(receipt["reproduction"],"revaluation")
    assert a!=b and am["outputs_sha256"]==bm["outputs_sha256"]
    assert am["source"]==bm["source"] and am["source_sha256"]==bm["source_sha256"]
    assert am["selection_freeze"]==bm["selection_freeze"]==freeze
    assert am["selection_outputs"]==sm["outputs_sha256"]
    assert len(sm["dates"])==len(am["dates"])==148 and am["OR_complete"]==71 and am["OR_incomplete"]==77
    for p,h in (am["source_sha256"]|receipt["documents_sha256"]).items():
        assert digest(file_blob(p))==h,p
    census=rows(s,sm,"construction.jsonl.gz")
    assert len(census)==7104 and len({(r["day"],r["entry"]) for r in census})==3552
    assert set(Counter(r["day"] for r in census).values())=={48}
    before=Counter((r["side"],r["transition"]) for r in census)
    assert before["PUT","G03"]==368 and before["CALL","G03"]==396 and not any(r["transition"]=="G06" for r in census)
    chosen={r["position"]["position_id"]:r for r in census if r["position"]}
    assert len(chosen)==5195 and sum(r["pcv1"] is not None for r in census)==4431
    p,pm,pr=prior_payoff()
    assert pr["manifest_sha256"]==am["source"]["MR019_payoff"]
    legacy={r["position"]["position_id"]:r for r in rows(p,pm,"revalued-positions.jsonl.gz")}
    evaluated={r["position"]["position_id"]:r for r in rows(a,am,"positions.jsonl.gz")}
    new_paths={r["position_id"]:r for r in rows(a,am,"new-valuation-paths.jsonl.gz")}
    assert chosen.keys()==evaluated.keys() and len(new_paths)==764 and am["reused"]==4431
    for ident,checked in evaluated.items():
        cell=chosen[ident]
        quote=checked["position"]
        grid,_=otm_grid(quote["spot"],quote["side"],cfg)
        assert checked["position"]==cell["position"] and quote["short"] in grid and quote["width"]==10
        assert quote["distance"]>0 and abs(quote["short"]-quote["long"])==10 and 1<=quote["baseline_credit"]<=1.2
        if cell["transition"]=="G01":
            prior=legacy[checked["value_source_position"]]
            assert same_geometry(quote,prior["position"]) and ident not in new_paths
            for name,case in checked["pricing"].items():
                original=prior["pricing"][name]
                assert case["reused_candidate_id"]==original["candidate_id"]
                assert all(case[k]==v for k,v in original.items() if k not in ("candidate_id","holding_market"))
        else:
            assert checked["value_source_position"] is None and ident in new_paths
            assert equal(new_paths[ident]["marks"][0][2],quote["raw_credit"])
        for name,v in checked["pricing"].items():
            assert v["candidate_id"]==ident+"/"+name and v["credit"]==quote[name+"_credit"]
            if not v["resolved"]:
                assert v["pnl"] is None
            if v["stop_overshoot"] is not None:
                assert v["stop_overshoot"]>0 and equal(-v["gross"]-v["planned_stop"],v["stop_overshoot"])
    ledger=rows(a,am,"fixed-replay.jsonl.gz")
    original,ar=archived_books()
    assert len(ledger)==888 and len(original)==am["original_book_days"]==2664
    assert ar["manifest_sha256"]==am["source"]["MR017_payoff"]
    for r in ledger:
        match=original[r["day"],r["book"],"d10w10",r["scenario"]]["admission"]
        assert r["entry"]==(match["entry"] if match else None)
        if r["position_id"]:
            v=evaluated[r["position_id"]]
            assert (v["position"]["spot"],v["position"]["entry"])==(match["spot"],match["entry"])
    assert am["original_admissions"]=={"E01":124,"A":144,"B":63}
    windows=rows(a,am,"opportunity-windows.jsonl.gz")
    assert sum(w["marks"] for w in windows)==7104
    assets=[a/n for n in am["outputs_sha256"] if n.startswith("atlas/")]
    assert sum(x.suffix==".svg" for x in assets)==148 and sum(x.suffix==".html" for x in assets)==149
    for asset in assets:
        if asset.suffix==".svg":
            ElementTree.parse(asset)
        else:
            parser=AssetLinks()
            parser.feed(asset.read_text(encoding="utf-8"))
            assert all((asset.parent/p).is_file() for p in parser.links),asset
    print(f"Verified 7,104 attempts, 5,195 selected positions, 4,431 exact reused outcomes, 764 new paths, "
          f"888 frozen replay book-days, {len(windows)} windows, {len(assets)} atlas assets, "
          f"and {len(am['outputs_sha256'])} deterministic revaluation artifacts.")


if __name__=="__main__":
    verify()
