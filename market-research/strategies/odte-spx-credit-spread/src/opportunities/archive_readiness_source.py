"""Authorized MR035 archives and deterministic outputs."""
from datetime import datetime, timezone
import json
from uuid import uuid4

from early_loss_source import PARENTS, PREFIX
from location_admission import REPO, run_manifest
from morning.audit import SHARED_RESEARCH
from phase1.pricing import git
from phase1.reporting import write_json
from post_entry_source import pinned
from run_mr013_market import artifact, digest, tape
from underlying_risk.source import fingerprints, git_blob

BASE = "c13923d4c36a3b2a168fb5915ddbd3b000048511"
PREREG = "fc0c5c320a93b073b8b70dbfdacce0dc74555a02"
STUDY = "MR035-valuation-archive-readiness"
REL = PREFIX + STUDY
ROOT = SHARED_RESEARCH / STUDY / "runs"
MR027 = "MR027-fixed-geometry-valuation-reconstruction"
MR032 = "MR032-dual-direction-location"
MR034 = "MR034-early-loss-control"


def registration():
    if (git(REPO, "symbolic-ref", "--short", "HEAD") != "track-b/initialize-market-research"
            or git(REPO, "merge-base", PREREG, "HEAD") != PREREG):
        raise ValueError("use registered MR035 Track B branch")
    name = REL + "/specification.md"
    return {name: digest(pinned(PREREG, name))}


def parent(study, name):
    rec = json.loads(pinned(BASE, PREFIX + study + "/" + name))
    root = SHARED_RESEARCH / study / "runs"
    primary = rec["primary"] | {"stage": rec["stage"]} if "primary" in rec else rec
    a, am = run_manifest(root, primary, rec["stage"])
    if "reproduction" in rec:
        b, bm = run_manifest(root, rec["reproduction"] | {"stage": rec["stage"]}, rec["stage"])
        if b == a or am["outputs_sha256"] != bm["outputs_sha256"]:
            raise ValueError(f"parent reproduction differs for {study}")
    return a, am


def source_reports():
    return {s: digest(pinned(BASE, PREFIX + s + "/report.md")) for s in (*PARENTS, MR034)}


def save(stage, dates, code, meta, tables, streams):
    root = ROOT / (datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid4().hex[:10])
    if root.resolve() != root:
        raise ValueError("unexpected output location")
    root.mkdir(parents=True, exist_ok=False)
    for n, obj in tables.items():
        write_json(root/n, obj)
    for n, obj in streams.items():
        tape(root/n, obj)
    write_json(root/"manifest.json", meta | {"stage": stage, "status": "completed", "run_id": root.name,
               "dates": dates, "prereg": PREREG, "registration": registration(), "code": fingerprints(code),
               "outputs_sha256": {n: digest((root/n).read_bytes()) for n in (*tables, *streams)}})
    print(root.name, flush=True)


def verify_receipt(stage, name):
    path = REL + "/" + name
    rev = git(REPO, "log", "-1", "--format=%H", "--", path)
    if not rev or git(REPO, "merge-base", PREREG, rev) != PREREG:
        raise ValueError("commit reproduced receipt before verification")
    rec = json.loads(pinned(rev, path))
    a, am = run_manifest(ROOT, rec, stage)
    b, bm = run_manifest(ROOT, rec["reproduction"], stage)
    if a == b or am["outputs_sha256"] != bm["outputs_sha256"]:
        raise ValueError("runs did not reproduce")
    for root, m in ((a, am), (b, bm)):
        if m["registration"] != registration() or any(digest(git_blob(rev, p)) != h for p,h in m["code"].items()):
            raise ValueError("run provenance differs")
        for n in m["outputs_sha256"]:
            artifact(root, m, n)
    return a, am, rev
