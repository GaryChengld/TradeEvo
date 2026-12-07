"""Committed MR034 stage boundaries and deterministic study artifacts."""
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

BASE = "df5fb9b9daa658ffc5dbd18df80eedd935d07cd2"
PREREG = "998523904b1da9ad6ac2d68e1cb90bfc8a8f86e0"
STUDY = "MR034-early-loss-control"
REL = PREFIX + STUDY
ROOT = SHARED_RESEARCH / STUDY / "runs"
MR032 = "MR032-dual-direction-location"
PARENTS = ("MR006-S01-realistic-exit-policy", "MR018-put-timing-payoff-diagnosis",
           "MR025-post-entry-risk-evolution", "MR026-pricing-stop-sensitivity",
           "MR027-fixed-geometry-valuation-reconstruction", "MR028-multi-horizon-market-risk",
           MR032, "MR033-entry-risk-state")


def registration():
    if (git(REPO, "symbolic-ref", "--short", "HEAD") != "track-b/initialize-market-research"
            or git(REPO, "merge-base", PREREG, "HEAD") != PREREG):
        raise ValueError("use registered MR034 Track B branch")
    return {REL + "/" + n: digest(pinned(PREREG, REL + "/" + n))
            for n in ("specification.md", "configuration.json", "novelty-audit.md")}


def parent(study, name, stage):
    path = PREFIX + study + "/" + name
    record = json.loads(pinned(BASE, path))
    return run_manifest(SHARED_RESEARCH / study / "runs", record, stage)


def save(stage, dates, code, meta, tables, streams, render=None):
    root = ROOT / (datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid4().hex[:10])
    if root.resolve() != root:
        raise ValueError("unexpected external path")
    root.mkdir(parents=True, exist_ok=False)
    for n, value in tables.items():
        write_json(root / n, value)
    for n, values in streams.items():
        tape(root / n, values)
    charts = render(root) if render else []
    write_json(root / "manifest.json", meta | {"stage": stage, "status": "completed", "dates": dates,
               "run_id": root.name, "prereg": PREREG, "registration": registration(), "code": fingerprints(code),
               "outputs_sha256": {n: digest((root / n).read_bytes()) for n in (*tables, *streams, *charts)}})
    print(root.name, flush=True)


def freeze(stage, name=None):
    path = REL + "/" + (name or stage + "-freeze.json")
    rev = git(REPO, "log", "-1", "--format=%H", "--", path)
    if not rev or git(REPO, "merge-base", PREREG, rev) != PREREG:
        raise ValueError(f"commit the independently reproduced {stage} freeze before proceeding")
    record = json.loads(pinned(rev, path))
    a, am = run_manifest(ROOT, record, stage)
    b, bm = run_manifest(ROOT, record["reproduction"], stage)
    if a == b or am["outputs_sha256"] != bm["outputs_sha256"]:
        raise ValueError("repeated run hashes differ")
    for path, m in ((a, am), (b, bm)):
        if m["registration"] != registration() or any(digest(git_blob(rev, p)) != h for p, h in m["code"].items()):
            raise ValueError("committed registration or run code differs")
        for n in m["outputs_sha256"]:
            artifact(path, m, n)
    return a, am, rev
