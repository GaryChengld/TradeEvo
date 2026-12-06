"""MR025 immutable stage and external artifact lineage."""
from datetime import datetime, timezone
import json
from uuid import uuid4

from location_admission import MARKET_REL, REPO, run_manifest
from morning.audit import SHARED_RESEARCH
from phase1.pricing import git
from phase1.reporting import write_json
from post_open.source import read_bytes
from run_mr013_market import artifact, digest, tape
from underlying_risk.source import file_blob, fingerprints, git_blob

BASE = "ee195c4046fc35dade03e92dbbf4da54a9fe548a"
PREREG = "d07304595fbafbd1d71aab0cdb989481957a99cd"
STUDY = "MR025-post-entry-risk-evolution"
REL = MARKET_REL.rsplit("/",1)[0]+"/"+STUDY
ROOT = SHARED_RESEARCH/STUDY/"runs"
FREEZE = REL+"/market-freeze.json"
MARKET_CODE = ("post_entry_source.py","post_entry_market.py")


def pinned(commit, path):
    raw = git_blob(commit,path)
    if raw != file_blob(path):
        raise ValueError(f"committed artifact differs: {path}")
    return raw


def historical(path):
    return json.loads(pinned(BASE,path))


def registration():
    if (git(REPO,"symbolic-ref","--short","HEAD")!="track-b/initialize-market-research"
            or git(REPO,"merge-base",PREREG,"HEAD")!=PREREG):
        raise ValueError("use the preregistered MR025 branch")
    return {p:digest(pinned(PREREG,p)) for p in (REL+"/specification.md",REL+"/configuration.json")}


def save(stage, meta, tables, streams, charts=None):
    pin = registration()
    out = ROOT/(datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")+"-"+uuid4().hex[:10])
    if out.resolve()!=out:
        raise ValueError("unexpected output root")
    out.mkdir(parents=True,exist_ok=False)
    for n,v in tables.items():
        write_json(out/n,v)
    for n,rs in streams.items():
        tape(out/n,rs)
    assets = charts(out) if charts else []
    write_json(out/"manifest.json", meta | {"stage":stage,"status":"completed","run_id":out.name,
               "prereg":PREREG,"registration":pin,"outputs_sha256":{n:digest(read_bytes(out/n)) for n in (*tables,*streams,*assets)}})
    print(out.name,flush=True)


def frozen():
    pin = registration()
    commit = git(REPO,"log","-1","--format=%H","--",FREEZE)
    if not commit or git(REPO,"merge-base",PREREG,commit)!=PREREG:
        raise ValueError("commit the independently reproduced market-only freeze before opening lifecycles")
    rec = json.loads(pinned(commit,FREEZE))
    a,am = run_manifest(ROOT,rec,"market")
    b,bm = run_manifest(ROOT,rec["reproduction"],"market")
    code = fingerprints(MARKET_CODE)
    if a==b or am["outputs_sha256"]!=bm["outputs_sha256"]:
        raise ValueError("Stage A reproduction differs")
    for root,m in ((a,am),(b,bm)):
        if m["option_outcomes_accessed"] or m["code"]!=code or m["registration"]!=pin:
            raise ValueError("market-only scope or code differs")
        for n in m["outputs_sha256"]:
            artifact(root,m,n)
    if any(digest(git_blob(commit,p))!=h for p,h in code.items()):
        raise ValueError("committed market code differs")
    return a,am,commit
