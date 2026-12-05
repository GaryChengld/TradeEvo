"""Verify MR016 committed receipts and deterministic artifacts from the allowed archive."""

from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
import json
import sys
from xml.etree import ElementTree

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"src"/"opportunities"))
from displacement_source import (DICT, FEATURE_RECEIPT, MARKET_FINDINGS, MARKET_RECEIPT, OUTPUT, REL,
                                 frozen, keyed, prereg)
from displacement_features import SIGN
from pattern_discovery.sources import decode_gzip
from post_open.source import RUN_ID, read_bytes
from run_mr013_market import artifact, digest
from underlying_risk.source import file_blob


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.targets=[]

    def handle_starttag(self,tag,attrs):
        self.targets.extend(value for key,value in attrs if key in ("href","src"))


def reproduction(name):
    receipt=json.loads(file_blob(REL+"/"+name))
    pair=(receipt["run_id"],receipt["reproduction_run_id"])
    if len(set(pair))!=2 or not all(RUN_ID.fullmatch(run) for run in pair):
        raise ValueError("run identity is not an independent reproduction")
    roots=[OUTPUT/run for run in pair]
    raw=[read_bytes(root/"manifest.json") for root in roots]
    assert digest(raw[0])==receipt["manifest_sha256"]
    for root,blob in zip(roots,raw,strict=True):
        manifest=json.loads(blob)
        assert manifest["status"]=="completed" and manifest["stage"]==receipt["stage"]
        assert manifest["specification_sha256"]==prereg()
        assert manifest["outputs_sha256"]==receipt["outputs_sha256"]
        for name in manifest["outputs_sha256"]:
            artifact(root,manifest,name)
    return roots[0],json.loads(raw[0])


def check():
    _,_,feature_commit=frozen(FEATURE_RECEIPT,"features",(DICT,))
    _,_,market_commit=frozen(MARKET_RECEIPT,"market_only",(MARKET_FINDINGS,))
    f,fm=reproduction("feature-freeze.json")
    m,mm=reproduction("market-freeze.json")
    o,om=reproduction("option-receipt.json")
    assert mm["feature_freeze"]==feature_commit and om["market_freeze"]==market_commit
    assert fm["option_outcomes_accessed"]==mm["option_outcomes_accessed"]==[]
    assert fm["dates"]==mm["dates"]==om["dates"] and len(fm["dates"])==148
    def tape(root,manifest,name):
        return decode_gzip(artifact(root,manifest,name))
    features=keyed(tape(f,fm,"causal-features.jsonl.gz"))
    history=keyed(tape(f,fm,"rsi-volume-history.jsonl.gz"),("day","nominal"))
    market=keyed(tape(m,mm,"market-risk.jsonl.gz"),("day","entry","side"))
    option=keyed(tape(o,om,"associated-candidates.jsonl.gz"),("day","entry","side","spread"))
    source_vol=json.loads(artifact(f,fm,"volume-audit.json"))
    assert len(features)==3552 and set(Counter(d for d,_ in features).values())=={24}
    assert len(market)==7104 and len(option)==21312
    assert {k[:2] for k in option}==features.keys()=={k[:2] for k in market}
    ids={r["candidate_id"] for r in option.values()}
    assert len(ids)==21312
    for i,item in enumerate(source_vol):
        assert item["day"]==fm["dates"][i]
        assert item["reference_dates"]==fm["dates"][max(0,i-20):i]
    for k,fm_row in features.items():
        t=fm_row["nominal"]
        assert fm_row["entry"]==history[k[0],t]["available_at"]
        assert not {"candidate_id","pnl","future_risk","option_outcomes","window_id"} & set(fm_row)
        if fm_row["spx"]["30"]:
            for s,sign in SIGN.items():
                a=fm_row["directions"][s]["returns"]["30"]
                assert a["adverse_bp"]==sign*fm_row["spx"]["30"]["bp"]==-a["mr015_favorable_bp"]
        for p in fm_row["momentum"].values():
            for s in SIGN:
                for swing in p[s]["price_swings"]:
                    assert swing["pivot_at"]<swing["confirmed_at"]<=fm_row["entry"]
        for s in SIGN:
            c=fm_row["directions"][s]["climax"]["response"]
            if c:
                assert c["climax_at"]<c["confirmation_at"]==fm_row["entry"]
            for name,p in market[*k,s]["paths"].items():
                assert p["end_at"]>fm_row["entry"]
                if name=="deadline":
                    assert p["end_at"]<54000
    for key,row in option.items():
        assert row["spot"]==features[key[:2]]["spot"]
        for scenario in ("baseline","conservative"):
            if not row["outcomes"][scenario]["valid_exit"]:
                assert row["outcomes"][scenario]["pnl"] is None
    for a in tape(o,om,"confirmation-diagnostics.jsonl.gz"):
        assert (a["market_status"]=="observed")==bool(a["peer_id"])
        if a["peer_id"]:
            assert a["origin"]<a["peer"]<43200 and a["peer_id"] in ids
        if a["status"]=="unresolved":
            assert a["pnl_delta"] is None
    atlas=[o/name for name in om["outputs_sha256"] if name.startswith("atlas/")]
    assert sum(p.suffix==".svg" for p in atlas)==148
    for path in atlas:
        if path.suffix==".svg":
            ElementTree.parse(path)
        if path.suffix==".html":
            parser=Links()
            parser.feed(path.read_text(encoding="utf-8"))
            assert all((path.parent/t).is_file() for t in parser.targets)
    print(f"Verified {len(features)} features, {len(market)} directional market paths, {len(ids)} archived candidates, "
          f"{sum(len(r['outputs_sha256']) for r in (fm,mm,om))} deterministic artifacts and {len(atlas)} atlas assets.")


if __name__=="__main__":
    check()
