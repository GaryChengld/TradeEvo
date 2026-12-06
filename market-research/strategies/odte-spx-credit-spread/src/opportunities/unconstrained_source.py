"""MR019-S01 stage guards and immutable run receipts."""

from datetime import datetime, timezone
import json
from uuid import uuid4

from morning.audit import SHARED_RESEARCH
from phase1.pricing import git
from phase1.reporting import write_json
from post_open.source import RUN_ID, read_bytes
from practical_source import REPO, REL as PARENT, stage_guard as parent_selection, verified as parent_artifact
from run_mr013_market import artifact, digest, tape
from underlying_risk.source import file_blob, fingerprints, git_blob

BASE="d09d20514058dc6f1067459aee1724d9319d4da1"
PREREG="29818ccc783a70adc26ddfc257af67dfc2200503"
STUDY="MR019-S01-unconstrained-target-credit"
REL=PARENT.rsplit("/",1)[0]+"/"+STUDY
ROOT=SHARED_RESEARCH/STUDY/"runs"
RECEIPT=REL+"/selection-freeze.json"
CONFIG=REL+"/pcv2.json"
SELECT_CODE=("unconstrained_source.py","unconstrained_selection.py","practical_selection.py","practical_source.py",
             "phase1/pricing.py","run_mr013_market.py")


def registration():
    if git(REPO,"symbolic-ref","--short","HEAD")!="track-b/initialize-market-research" or (
            git(REPO,"merge-base",PREREG,"HEAD")!=PREREG):
        raise ValueError("MR019-S01 requires the preregistered Track B branch")
    blobs={n:git_blob(PREREG,n) for n in (CONFIG,REL+"/specification.md")}
    if any(file_blob(n)!=b for n,b in blobs.items()):
        raise ValueError("preregistered material differs")
    return json.loads(blobs[CONFIG]),{n:digest(b) for n,b in blobs.items()}


def prior_payoff():
    receipt=json.loads(git_blob(BASE,PARENT+"/revaluation-receipt.json"))
    root,m=parent_artifact(receipt,"revaluation")
    if m["original_book_records"]!=2664 or m["selected_PCv1"]!=5062:
        raise ValueError("MR019 payoff universe differs")
    return root,m,receipt


def verified(receipt,stage):
    if receipt["stage"]!=stage or not RUN_ID.fullmatch(receipt["run_id"]):
        raise ValueError("invalid MR019-S01 run identity")
    root=ROOT/receipt["run_id"]
    raw=read_bytes(root/"manifest.json")
    m=json.loads(raw)
    if (m["status"],m["stage"],m["run_id"],m["preregistration"],digest(raw),m["outputs_sha256"])!=(
            "completed",stage,root.name,PREREG,receipt["manifest_sha256"],receipt["outputs_sha256"]):
        raise ValueError("MR019-S01 run manifest differs")
    if m["registration"]!=registration()[1]:
        raise ValueError("MR019-S01 registered source differs")
    for n in m["outputs_sha256"]:
        artifact(root,m,n)
    return root,m


def selection_guard():
    commit=git(REPO,"log","-1","--format=%H","--",RECEIPT)
    if not commit or git(REPO,"merge-base",PREREG,commit)!=PREREG:
        raise ValueError("commit the S01 selection freeze before processing payoffs")
    blob=git_blob(commit,RECEIPT)
    if blob!=file_blob(RECEIPT):
        raise ValueError("working receipt differs")
    rec=json.loads(blob)
    a,m=verified(rec,"selection")
    b,n=verified(rec["reproduction"],"selection")
    if (a==b or m["outputs_sha256"]!=n["outputs_sha256"] or m["pcv1_lineage"]!=n["pcv1_lineage"]
            or m["outcomes_loaded"] or n["outcomes_loaded"] or m["source_sha256"]!=fingerprints(SELECT_CODE)):
        raise ValueError("selection freeze cannot be authenticated")
    for path,sha in m["source_sha256"].items():
        if digest(git_blob(commit,path))!=sha:
            raise ValueError(f"stage A source differs at {path}")
    return a,m,commit


def publish(stage,metadata,tables,streams,render=None):
    name=datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")+"-"+uuid4().hex[:10]
    root=ROOT/name
    if root.resolve()!=root:
        raise ValueError("unexpected external run path")
    root.mkdir(parents=True,exist_ok=False)
    m=dict(metadata,run_id=name,stage=stage,status="started",preregistration=PREREG,
           registration=registration()[1],software_revision=git(REPO,"rev-parse","HEAD"))
    try:
        for n,v in tables.items():
            write_json(root/n,v)
        for n,v in streams.items():
            tape(root/n,v)
        names=render(root) if render else []
        m.update(status="completed",outputs_sha256={n:digest(read_bytes(root/n)) for n in (*tables,*streams,*names)})
    except BaseException as err:
        m.update(status="failed",error=str(err))
        raise
    finally:
        write_json(root/"manifest.json",m)
    print(root.name,flush=True)
    return root
