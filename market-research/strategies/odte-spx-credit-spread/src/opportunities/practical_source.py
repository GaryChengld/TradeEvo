"""MR019 source authentication, stage receipts and deterministic artifacts."""

from datetime import datetime, timezone
from pathlib import Path
import json
from uuid import uuid4

from chronological_source import (BRANCH, entry_guard, market_features, verify_manifest)
from context_signals.source import market_inputs, profile
from displacement_source import keyed
from morning.audit import SHARED_RESEARCH
from pattern_discovery.sources import decode_gzip
from phase1.pricing import git
from phase1.reporting import write_json
from post_open.source import RUN_ID, read_bytes
from run_morning import REPO
from run_mr013_market import artifact, digest, tape
from underlying_risk.source import file_blob, fingerprints, git_blob

REFERENCE="6f425213220b129459945c636366a78eac6cf561"
PREREG="19acdc3f9f3a55b0871523312e4731c2f24b07c5"
STUDY="MR019-practical-credit-construction"
STRATEGY="market-research/strategies/odte-spx-credit-spread"
REL=STRATEGY+"/studies/"+STUDY
SPEC=REL+"/specification.md"
CONFIG=REL+"/pcv1.json"
PHASE=STRATEGY+"/config/phase-01.json"
RECEIPT=REL+"/selection-freeze.json"
ROOT=SHARED_RESEARCH/STUDY/"runs"
MR017=STRATEGY+"/studies/MR017-put-displacement-chronological"
SELECTION_CODE=("practical_source.py","practical_selection.py","chronological_source.py","context_signals/source.py",
                "phase1/pricing.py","phase1/scan.py","pattern_discovery/pricing_clock.py","realistic_exit/policy.py")


def committed_seed():
    if (git(REPO,"symbolic-ref","--short","HEAD")!=BRANCH or
            git(REPO,"merge-base",PREREG,"HEAD")!=PREREG):
        raise ValueError("use the preregistered Track B branch")
    values={}
    for path in (SPEC,CONFIG,PHASE):
        raw=git_blob(PREREG,path)
        if raw!=file_blob(path):
            raise ValueError(f"frozen input changed: {path}")
        values[path]=raw
    return json.loads(values[CONFIG]),json.loads(values[PHASE]),{p:digest(v) for p,v in values.items()}


def rows(root,manifest,name):
    return decode_gzip(artifact(root,manifest,name))


def entry_inputs():
    dates,audit=market_inputs()
    er,em,commit=entry_guard()
    fr,fm,feature_commit=market_features()
    if dates!=em["dates"] or dates!=fm["dates"]:
        raise ValueError("causal schedules differ")
    features=keyed(rows(fr,fm,"causal-features.jsonl.gz"))
    entries=keyed(rows(er,em,"book-admissions.jsonl.gz"),("day","book","spread","pricing"))
    if len(features)!=3552 or len(entries)!=2664:
        raise ValueError("original entry universe differs")
    source={"market_profiles":{d:audit[d]["daily_sha256"] for d in dates},
            "mr016_feature_commit":feature_commit,"mr016_feature_hash":fm["outputs_sha256"]["causal-features.jsonl.gz"],
            "mr017_entry_commit":commit,"mr017_entry_manifest":digest(read_bytes(er/"manifest.json")),
            "mr017_entries_hash":em["outputs_sha256"]["book-admissions.jsonl.gz"]}
    return dates,audit,features,entries,source,er,em


def market_profile(day,audit):
    return profile(day,audit[day])


def calculator_identity(calc):
    return {"git_version":calc.revision,"source_sha256":calc.fingerprints,
            "jars_sha256":calc.dependency_fingerprints,"java_version":calc.java_version,
            "bridge_sha256":digest(file_blob(STRATEGY+"/src/opportunities/phase1/PricingBridge.java"))}


def new_run():
    name=datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")+"-"+uuid4().hex[:10]
    root=ROOT/name
    if root.resolve()!=root or root.parent!=ROOT:
        raise ValueError("unexpected external run folder")
    root.mkdir(parents=True,exist_ok=False)
    return root


def publish(root,stage,meta,tables,streams,render=None,*,written=()):
    stamp=dict(meta,stage=stage,status="started",run_id=root.name,preregistration=PREREG,
               software_revision=git(REPO,"rev-parse","HEAD"))
    try:
        for name,value in tables.items():
            write_json(root/name,value)
        for name,value in streams.items():
            tape(root/name,value)
        assets=render(root) if render else []
        stamp.update(status="completed",outputs_sha256={
            n:digest(read_bytes(root/n)) for n in (*tables,*streams,*written,*assets)})
    except BaseException as error:
        stamp.update(status="failed",error=str(error))
        raise
    finally:
        write_json(root/"manifest.json",stamp)
    print(root.name,flush=True)
    return root


def verified(receipt,stage):
    if receipt["stage"]!=stage or not RUN_ID.fullmatch(receipt["run_id"]):
        raise ValueError("invalid MR019 receipt")
    root=ROOT/receipt["run_id"]
    raw=read_bytes(root/"manifest.json")
    manifest=json.loads(raw)
    if (digest(raw)!=receipt["manifest_sha256"] or manifest["stage"]!=stage or
            manifest["run_id"]!=root.name or manifest["outputs_sha256"]!=receipt["outputs_sha256"] or
            manifest["status"]!="completed" or manifest["preregistration"]!=PREREG):
        raise ValueError("MR019 manifest does not authenticate")
    for name in manifest["outputs_sha256"]:
        artifact(root,manifest,name)
    return root,manifest


def stage_guard():
    commit=git(REPO,"log","-1","--format=%H","--",RECEIPT)
    if not commit or git(REPO,"merge-base",PREREG,commit)!=PREREG:
        raise ValueError("commit the MR019 selection freeze before revaluation")
    blob=git_blob(commit,RECEIPT)
    if blob!=file_blob(RECEIPT):
        raise ValueError("working selection receipt differs")
    payload=json.loads(blob)
    root,manifest=verified(payload,"selection")
    copy,duplicate=verified(payload["reproduction"],"selection")
    if (root==copy or manifest["outputs_sha256"]!=duplicate["outputs_sha256"] or
            manifest["source"]!=duplicate["source"] or "future_outcomes_accessed" not in manifest or
            manifest["future_outcomes_accessed"] or duplicate["future_outcomes_accessed"] or
            manifest["frozen_inputs_sha256"]!=committed_seed()[2] or
            manifest["source_sha256"]!=fingerprints(SELECTION_CODE)):
        raise ValueError("selection did not reproduce the frozen inputs")
    for path,sha in manifest["source_sha256"].items():
        if sha!=digest(git_blob(commit,path)):
            raise ValueError("selection software differs from committed freeze")
    return root,manifest,commit


def archived_books():
    prior=json.loads(git_blob(REFERENCE,MR017+"/payoff-receipt.json"))
    root,m=verify_manifest(prior,"archived_payoffs")
    outcome=json.loads(artifact(root,m,"verdict.json"))
    if outcome["verdict"]!="Not Practically Supported":
        raise ValueError("MR017 verdict changed")
    return keyed(rows(root,m,"daily-books.jsonl.gz"),("day","book","spread","pricing")),prior
