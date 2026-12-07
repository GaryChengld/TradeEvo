"""Artifact scope and committed stage guards for MR033."""
from datetime import datetime, timezone
import json
from uuid import uuid4

from dual_location_source import PREFIX
from location_admission import REPO, run_manifest
from morning.audit import SHARED_RESEARCH
from phase1.pricing import git
from phase1.reporting import write_json
from post_entry_source import pinned
from run_mr013_market import artifact, digest, tape
from underlying_risk.source import fingerprints, git_blob

BASE = "b29b92771a84a5aa9695773b3a1cff88b7356928"
PREREG = "e4f2667f163cf7f7935347e3ad12a20436a0ae9a"
STUDY = "MR033-entry-risk-state"
REL = PREFIX + STUDY
ROOT = SHARED_RESEARCH / STUDY / "runs"
MR032 = "MR032-dual-direction-location"
ADMISSION_CODE = ("entry_risk_source.py", "entry_risk_admission.py")
PARENTS = ("MR020-adverse-movement-risk-discovery", "MR021-session-location-chronological",
           "MR023-price-movement-development", "MR025-post-entry-risk-evolution",
           "MR028-multi-horizon-market-risk", "MR029-call-location-slr-opportunity-formation",
           "MR030-sequential-opportunity-selection", "MR031-market-condition-complementarity", MR032)


def registration():
    if (git(REPO, "symbolic-ref", "--short", "HEAD") != "track-b/initialize-market-research"
            or git(REPO, "merge-base", PREREG, "HEAD") != PREREG):
        raise ValueError("wrong MR033 branch or registration")
    return {REL + "/" + n: digest(pinned(PREREG, REL + "/" + n))
            for n in ("specification.md", "configuration.json", "novelty-audit.md")}


def parent(study, filename, stage):
    p = PREFIX + study + "/" + filename
    revision = git(REPO, "log", "-1", "--format=%H", BASE, "--", p)
    rec = json.loads(pinned(BASE, p))
    root, m = run_manifest(SHARED_RESEARCH / study / "runs", rec, stage)
    if "reproduction" in rec:
        other, reproduction = run_manifest(SHARED_RESEARCH / study / "runs", rec["reproduction"], stage)
        if root == other or m["outputs_sha256"] != reproduction["outputs_sha256"]:
            raise ValueError(f"{study} archive reproduction differs")
    return root, m, revision


def save(stage, dates, code, meta, tables, streams, render=None):
    root = ROOT / (datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid4().hex[:10])
    if root.resolve() != root:
        raise ValueError("unexpected external output path")
    root.mkdir(parents=True, exist_ok=False)
    for n, value in tables.items():
        write_json(root / n, value)
    for n, value in streams.items():
        tape(root / n, value)
    charts = render(root) if render else []
    write_json(root / "manifest.json", meta | {"stage": stage, "status": "completed", "dates": dates,
               "prereg": PREREG, "run_id": root.name, "registration": registration(), "code": fingerprints(code),
               "outputs_sha256": {n: digest((root / n).read_bytes()) for n in (*tables, *streams, *charts)}})
    print(root.name, flush=True)


def frozen(stage="admission", name="admission-freeze.json"):
    path = REL + "/" + name
    revision = git(REPO, "log", "-1", "--format=%H", "--", path)
    if not revision or git(REPO, "merge-base", PREREG, revision) != PREREG:
        raise ValueError("commit reproduced admissions before opening outcomes")
    record = json.loads(pinned(revision, path))
    a, am = run_manifest(ROOT, record, stage)
    b, bm = run_manifest(ROOT, record["reproduction"], stage)
    if a == b or am["outputs_sha256"] != bm["outputs_sha256"]:
        raise ValueError("MR033 reproduction differs")
    for root, m in ((a, am), (b, bm)):
        if m["registration"] != registration() or any(
                digest(git_blob(revision, n)) != h for n, h in m["code"].items()):
            raise ValueError("MR033 freeze provenance differs")
        if stage == "admission" and (m["option_outcomes_accessed"] or m["future_risk_accessed"]
                                     or m["code"] != fingerprints(ADMISSION_CODE)):
            raise ValueError("MR033 admission freeze accessed outcomes or changed")
        for n in m["outputs_sha256"]:
            artifact(root, m, n)
    return a, am, revision
