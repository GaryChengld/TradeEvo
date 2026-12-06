"""Authenticate MR021 admissions, completed runs and archived identities."""
import json
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"src"/"opportunities"))
from location_admission import PC_REL, REL, ROOT, committed, frozen, run_manifest
from practical_source import rows
from run_mr013_market import artifact
from unconstrained_source import verified
from underlying_risk.source import file_blob


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.targets = []

    def handle_starttag(self, tag, attrs):
        self.targets.extend(v for k,v in attrs if k=="href")


def verify():
    a,am,freeze = frozen()
    receipt=json.loads(file_blob(REL+"/analysis-receipt.json"))
    r,m=run_manifest(ROOT,receipt,"analysis")
    other,n=run_manifest(ROOT,receipt["reproduction"],"analysis")
    assert r!=other and m["outputs_sha256"]==n["outputs_sha256"]
    assert m["admission_commit"]==n["admission_commit"]==freeze
    assert m["admission_hashes"]==n["admission_hashes"]==am["outputs_sha256"]
    for root,manifest in ((r,m),(other,n)):
        for name in manifest["outputs_sha256"]:
            artifact(root,manifest,name)
    assert len([name for name in m["outputs_sha256"] if name.startswith("atlas/")])==149
    parser=Links()
    parser.feed((r/"atlas/index.html").read_text(encoding="utf-8"))
    assert set(parser.targets)=={f"{day}.html" for day in am["dates"]}
    assert all((r/"atlas"/target).is_file() for target in parser.targets)
    schedule=rows(a,am,"schedule.jsonl.gz")
    decisions=rows(a,am,"decisions.jsonl.gz")
    assert len(schedule)==888 and len(decisions)==21312
    assert not any(set(row)&{"outcome","pnl","risk","exit"} for row in decisions)
    books=rows(r,m,"books.jsonl.gz")
    admissions={(row["book"],row["day"]):row["admission"] for row in schedule}
    assert len(books)==1776 and len({(b["book"],b["day"],b["scenario"]) for b in books})==1776
    assert all(b["admission"]==admissions[b["book"],b["day"]] for b in books)
    assert all(b["pnl"] is None for b in books if b["state"]=="warmup")
    p,pm=verified(committed(PC_REL+"/revaluation-receipt.json"),"revaluation")
    source={x["position"]["position_id"]:x for x in rows(p,pm,"positions.jsonl.gz")}
    assert len(source)==5195
    for b in books:
        if not b["position"]:
            continue
        original=source[b["position"]["position_id"]]
        assert original["position"]==b["position"] and original["pricing"][b["scenario"]]==b["outcome"]
        if not b["outcome"]["resolved"] and b["state"]!="entry_ineligible":
            assert b["pnl"] is None
    pairs=rows(r,m,"paired-days.jsonl.gz")
    assert all((q["delta"],q["low"],q["high"])==(0.,0.,0.) for q in pairs if q["same"])
    w=rows(r,m,"opportunities.jsonl.gz")
    assert Counter(q["book"] for q in w)=={"P-A":433,"P-B":433,"P-E01":433,
                                             "C-A":515,"C-B":515,"C-E02":515}
    assert len({(q["book"],q["window"]) for q in w})==len(w)
    assert all(q["captured"]==(q["reason"] is None) for q in w)
    original=json.loads((ROOT/"20261206T180442Z-00158d8267"/"results.json").read_bytes())
    final=json.loads(artifact(r,m,"results.json"))
    assert all(original[key]==final[key] for key in ("books","comparisons","gates","opportunities","early","source","scenarios"))
    print(f'MR021 verified {len(am["outputs_sha256"])} admission hashes and {len(m["outputs_sha256"])} analysis hashes, '
          f'{len(books)} scenario records, {len(w)} book/window records and 148 daily pages')


if __name__=="__main__":
    verify()
