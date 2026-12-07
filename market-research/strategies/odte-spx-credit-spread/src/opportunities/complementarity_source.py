"""MR031 archive scopes, registration and independently reproduced freezes."""
from datetime import datetime, timezone
import json
from uuid import uuid4

from location_admission import REPO, run_manifest
from morning.audit import SHARED_RESEARCH
from phase1.pricing import git
from phase1.reporting import write_json
from post_entry_source import pinned
from run_mr013_market import artifact, digest, tape
from sequential_selection_source import MR028, MR029, market_archives
from underlying_risk.source import fingerprints, git_blob

BASE = "6a6151e8eecc7092a4dba87ddbb71c6434a54af2"
PREREG = "1f19189d8525115f98285bf04655ca2ebba27848"
STUDY = "MR031-market-condition-complementarity"
PREFIX = "market-research/strategies/odte-spx-credit-spread/studies/"
REL = PREFIX + STUDY
ROOT = SHARED_RESEARCH / STUDY / "runs"
CAUSAL_CODE = ("complementarity_source.py", "complementarity_causal.py")
MARKET_CODE = CAUSAL_CODE + ("complementarity_market.py", "complementarity_coverage.py")


def registration():
    if (git(REPO, "symbolic-ref", "--short", "HEAD") != "track-b/initialize-market-research"
            or git(REPO, "merge-base", PREREG, "HEAD") != PREREG):
        raise ValueError("use the registered MR031 branch")
    return {REL + "/" + n: digest(pinned(PREREG, REL + "/" + n))
            for n in ("specification.md", "configuration.json")}


def parent(study, name, dates=None):
    receipt = json.loads(pinned(BASE, PREFIX + study + "/" + name))
    root, manifest = run_manifest(SHARED_RESEARCH / study / "runs", receipt, receipt["stage"])
    if dates is not None and dates != manifest["dates"]:
        raise ValueError(f"archive calendar differs: {study}")
    return root, manifest, receipt["manifest_sha256"]


def inputs():
    dates, (root, manifest), (_, mr29), (_, mr21) = market_archives()
    mr30_study = "MR030-sequential-opportunity-selection"
    _, mr30, sha = parent(mr30_study, "admission-freeze.json", dates)
    return dates, root, manifest, {
        MR028: manifest["outputs_sha256"]["causal.jsonl.gz"],
        MR029: mr29["outputs_sha256"],
        "MR021": mr21["outputs_sha256"],
        "MR030_admission_receipt": sha,
        "MR030_registered": mr30["registration"],
        "parent_reports": {s: digest(pinned(BASE, PREFIX + s + "/report.md")) for s in (MR028, MR029, mr30_study)},
    }


def save(stage, dates, code, tables, streams, *, metadata=None, render=None):
    spec = registration()
    root = ROOT / (datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid4().hex[:10])
    if root.resolve() != root:
        raise ValueError("unexpected external path")
    root.mkdir(parents=True, exist_ok=False)
    for name, value in tables.items():
        write_json(root / name, value)
    for name, value in streams.items():
        tape(root / name, value)
    charts = render(root) if render else []
    write_json(root / "manifest.json", {
        "stage": stage, "status": "completed", "run_id": root.name, "dates": dates,
        "prereg": PREREG, "registration": spec, "code": fingerprints(code),
        **(metadata or {}),
        "outputs_sha256": {n: digest((root / n).read_bytes()) for n in (*tables, *streams, *charts)},
    })
    print(root.name, flush=True)


def freeze(stage, code):
    path = REL + f"/{stage}-freeze.json"
    commit = git(REPO, "log", "-1", "--format=%H", "--", path)
    if not commit or git(REPO, "merge-base", PREREG, commit) != PREREG:
        raise ValueError(f"commit the independently reproduced {stage} freeze before proceeding")
    receipt = json.loads(pinned(commit, path))
    a, am = run_manifest(ROOT, receipt, stage)
    b, bm = run_manifest(ROOT, receipt["reproduction"], stage)
    spec, versions = registration(), fingerprints(code)
    if a == b or am["outputs_sha256"] != bm["outputs_sha256"]:
        raise ValueError("independent runs differ")
    for root, manifest in ((a, am), (b, bm)):
        if (manifest["registration"] != spec or manifest["code"] != versions
                or manifest["option_outcomes_accessed"] or manifest["future_risk_accessed"] != (stage == "market")):
            raise ValueError("freeze scope or code differs")
        for name in manifest["outputs_sha256"]:
            artifact(root, manifest, name)
    if any(digest(git_blob(commit, name)) != expected for name, expected in versions.items()):
        raise ValueError("freeze code differs from its commit")
    return a, am, commit
