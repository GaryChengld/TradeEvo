"""MR030 registration, committed archive lineage, and admission freeze guard."""
from datetime import datetime, timezone
import json
from uuid import uuid4

from context_signals.source import market_inputs
from location_admission import REPO, run_manifest
from morning.audit import SHARED_RESEARCH
from phase1.pricing import git
from phase1.reporting import write_json
from post_entry_source import pinned
from run_mr013_market import artifact, digest, tape
from underlying_risk.source import fingerprints, git_blob

BASE = "e93ac3cb04591373695f33992bf1bc4d5219dffd"
PREREG = "56b791508e04ecd55d39a531f507dfb848b42568"
STUDY = "MR030-sequential-opportunity-selection"
PREFIX = "market-research/strategies/odte-spx-credit-spread/studies/"
REL = PREFIX + STUDY
ROOT = SHARED_RESEARCH / STUDY / "runs"
ADMISSION_FREEZE = REL + "/admission-freeze.json"
MR021 = "MR021-session-location-chronological"
MR028 = "MR028-multi-horizon-market-risk"
MR029 = "MR029-call-location-slr-opportunity-formation"
ADMISSION_CODE = ("sequential_selection_source.py", "sequential_selection_admission.py")


def registration():
    if (git(REPO,"symbolic-ref","--short","HEAD") != "track-b/initialize-market-research"
            or git(REPO,"merge-base",PREREG,"HEAD") != PREREG):
        raise ValueError("use registered MR030 branch")
    return {REL + "/" + n: digest(pinned(PREREG, REL + "/" + n)) for n in ("specification.md", "configuration.json")}


def open_receipt(study, name):
    r = json.loads(pinned(BASE,PREFIX + study + "/" + name))
    return run_manifest(SHARED_RESEARCH / study / "runs",r,r["stage"])


def market_archives():
    dates, _ = market_inputs()
    out = {}
    for study in (MR028,MR029):
        rec = json.loads(pinned(BASE,PREFIX + study + "/market-freeze.json"))
        root = SHARED_RESEARCH / study / "runs"
        a,am = run_manifest(root,rec,"market")
        b,bm = run_manifest(root,rec["reproduction"],"market")
        if a==b or am["outputs_sha256"]!=bm["outputs_sha256"] or any(
                m["dates"]!=dates or m["option_outcomes_accessed"] for m in (am,bm)):
            raise ValueError(f"unauthenticated inherited market calendar: {study}")
        out[study] = a,am
    a,am = open_receipt(MR021,"admission-freeze.json")
    if am["dates"]!=dates or am["outcomes_accessed"]:
        raise ValueError("MR021 original eligibility input is not outcome-blind")
    return dates, out[MR028], out[MR029], (a,am)


def save(stage, meta, tables, streams, charts=None):
    root = ROOT / (datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")+"-"+uuid4().hex[:10])
    if root.resolve()!=root:
        raise ValueError("unexpected output root")
    root.mkdir(parents=True,exist_ok=False)
    for name,v in tables.items():
        write_json(root/name,v)
    for name,v in streams.items():
        tape(root/name,v)
    visual = charts(root) if charts else []
    write_json(root/"manifest.json",meta | {"stage":stage,"status":"completed","run_id":root.name,
        "prereg":PREREG,"registration":registration(),
        "outputs_sha256":{n:digest((root/n).read_bytes()) for n in (*tables,*streams,*visual)}})
    print(root.name,flush=True)


def freeze():
    pin = registration()
    commit = git(REPO,"log","-1","--format=%H","--",ADMISSION_FREEZE)
    if not commit or git(REPO,"merge-base",PREREG,commit)!=PREREG:
        raise ValueError("commit independently reproduced MR030 admission ledgers before evaluating")
    rec = json.loads(pinned(commit,ADMISSION_FREEZE))
    a,am = run_manifest(ROOT,rec,"admission")
    b,bm = run_manifest(ROOT,rec["reproduction"],"admission")
    code=fingerprints(ADMISSION_CODE)
    if a==b or am["outputs_sha256"]!=bm["outputs_sha256"]:
        raise ValueError("admission reproduction differs")
    for path,m in ((a,am),(b,bm)):
        if m["option_outcomes_accessed"] or m["current_day_evaluation_accessed"] or m["code"]!=code or m["registration"]!=pin:
            raise ValueError("MR030 admission code or scope differs")
        for name in m["outputs_sha256"]:
            artifact(path,m,name)
    if any(digest(git_blob(commit,name))!=h for name,h in code.items()):
        raise ValueError("MR030 admission code changed after committed freeze")
    return a,am,commit
