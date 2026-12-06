"""MR026 immutable preregistration, archive support freeze and run manifests."""
from datetime import datetime, timezone
import json
from uuid import uuid4

from location_admission import REPO, run_manifest
from morning.audit import SHARED_RESEARCH
from phase1.pricing import git
from phase1.reporting import write_json
from post_entry_source import REL as MR025_REL, ROOT as MR025_ROOT, pinned
from post_open.source import read_bytes
from run_mr013_market import artifact, digest, tape
from underlying_risk.source import fingerprints, git_blob

BASE = "c1fdf285a8288671946ff96ca58dd7cb22bf9d89"
PREREG = "b7c80d24acf1b8816dbfaa24d357793bb7fa0e6a"
STUDY = "MR026-pricing-stop-sensitivity"
REL = MR025_REL.rsplit("/",1)[0]+"/"+STUDY
ROOT = SHARED_RESEARCH/STUDY/"runs"
FREEZE = REL+"/support-freeze.json"
SUPPORT_CODE = ("pricing_sensitivity_source.py","pricing_sensitivity_support.py")


def historical(relative):
    return json.loads(pinned(BASE,relative))


def registration():
    if (git(REPO,"symbolic-ref","--short","HEAD") != "track-b/initialize-market-research"
            or git(REPO,"merge-base",PREREG,"HEAD") != PREREG):
        raise ValueError("use the registered MR026 branch")
    return {p:digest(pinned(PREREG,p)) for p in (REL+"/specification.md",REL+"/configuration.json")}


def archive25():
    a,am = run_manifest(MR025_ROOT,historical(MR025_REL+"/market-freeze.json"),"market")
    b,bm = run_manifest(MR025_ROOT,historical(MR025_REL+"/analysis-receipt.json"),"analysis")
    if am["option_outcomes_accessed"] or bm["market_hashes"]!=am["outputs_sha256"] or am["dates"]!=bm["dates"]:
        raise ValueError("MR025 market/analysis lineage differs")
    return a,am,b,bm


def save(stage,meta,tables,streams,render=None):
    pin = registration()
    root = ROOT/(datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")+"-"+uuid4().hex[:10])
    if root.resolve()!=root:
        raise ValueError("unexpected MR026 external run root")
    root.mkdir(parents=True,exist_ok=False)
    for n,r in tables.items():
        write_json(root/n,r)
    for n,rs in streams.items():
        tape(root/n,rs)
    pages = render(root) if render else []
    write_json(root/"manifest.json",meta | {"stage":stage,"status":"completed","run_id":root.name,
               "prereg":PREREG,"registration":pin,"outputs_sha256":{n:digest(read_bytes(root/n)) for n in (*tables,*streams,*pages)}})
    print(root.name,flush=True)


def frozen():
    pin = registration()
    commit = git(REPO,"log","-1","--format=%H","--",FREEZE)
    if not commit or git(REPO,"merge-base",PREREG,commit)!=PREREG:
        raise ValueError("commit the independently reproduced MR026 support freeze before component outcomes")
    rec = json.loads(pinned(commit,FREEZE))
    a,am = run_manifest(ROOT,rec,"support")
    b,bm = run_manifest(ROOT,rec["reproduction"],"support")
    code = fingerprints(SUPPORT_CODE)
    if a==b or am["outputs_sha256"]!=bm["outputs_sha256"]:
        raise ValueError("support stage reproduction differs")
    for root,m in ((a,am),(b,bm)):
        if m["component_outcomes_calculated"] or m["code"]!=code or m["registration"]!=pin:
            raise ValueError("support freeze scope or code differs")
        for n in m["outputs_sha256"]:
            artifact(root,m,n)
    if any(digest(git_blob(commit,p))!=h for p,h in code.items()):
        raise ValueError("committed MR026 support code differs")
    return a,am,commit
