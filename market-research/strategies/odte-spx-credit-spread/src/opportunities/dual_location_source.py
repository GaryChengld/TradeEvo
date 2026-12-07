"""MR032 committed registration and outcome-blind schedule guard."""
from datetime import datetime, timezone
import json
from uuid import uuid4

from location_admission import REPO, run_manifest
from morning.audit import SHARED_RESEARCH
from phase1.pricing import git
from phase1.reporting import write_json
from post_entry_source import pinned
from run_mr013_market import artifact, digest, tape
from underlying_risk.source import fingerprints, git_blob

BASE = "cce4487a64d4f25904d812a1437d468530d60a5d"
PREREG = "abad41e1d62ddda259cf06580722324d4593b728"
PREFIX = "market-research/strategies/odte-spx-credit-spread/studies/"
STUDY = "MR032-dual-direction-location"
REL = PREFIX + STUDY
ROOT = SHARED_RESEARCH / STUDY / "runs"
ADMISSION_CODE = ("dual_location_source.py", "dual_location_admission.py")


def registration():
    if (git(REPO, "symbolic-ref", "--short", "HEAD") != "track-b/initialize-market-research"
            or git(REPO, "merge-base", PREREG, "HEAD") != PREREG):
        raise ValueError("wrong MR032 registration or branch")
    return {REL + "/" + n: digest(pinned(PREREG, REL + "/" + n))
            for n in ("specification.md", "configuration.json")}


def parent(study, receipt, stage, dates=None):
    committed = json.loads(pinned(BASE, PREFIX + study + "/" + receipt))
    root, manifest = run_manifest(SHARED_RESEARCH / study / "runs", committed, stage)
    if dates is not None and manifest["dates"] != dates:
        raise ValueError(f"unauthorized or different calendar in {study}")
    return root, manifest, committed["manifest_sha256"]


def save(stage, dates, code, metadata, tables, streams, render=None):
    root = ROOT / (datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid4().hex[:10])
    if root.resolve() != root:
        raise ValueError("unexpected external output directory")
    root.mkdir(parents=True, exist_ok=False)
    for n, value in tables.items():
        write_json(root / n, value)
    for n, value in streams.items():
        tape(root / n, value)
    drawings = render(root) if render else []
    write_json(root / "manifest.json", metadata | {"stage": stage, "status": "completed", "run_id": root.name,
               "dates": dates, "prereg": PREREG, "registration": registration(), "code": fingerprints(code),
               "outputs_sha256": {n: digest((root / n).read_bytes()) for n in (*tables, *streams, *drawings)}})
    print(root.name, flush=True)


def frozen(stage="admission", name="admission-freeze.json"):
    path = REL + "/" + name
    commit = git(REPO, "log", "-1", "--format=%H", "--", path)
    if not commit or git(REPO, "merge-base", PREREG, commit) != PREREG:
        raise ValueError(f"commit both reproduced {stage} runs before proceeding")
    rec = json.loads(pinned(commit, path))
    a, am = run_manifest(ROOT, rec, stage)
    b, bm = run_manifest(ROOT, rec["reproduction"], stage)
    if a == b or am["outputs_sha256"] != bm["outputs_sha256"]:
        raise ValueError(f"{stage} reproduction differs")
    for root, m in ((a, am), (b, bm)):
        if m["registration"] != registration():
            raise ValueError("registration differs")
        if stage == "admission" and (m["outcome_access"] or m["code"] != fingerprints(ADMISSION_CODE)):
            raise ValueError("admission provenance or outcome access violation")
        for n in m["outputs_sha256"]:
            artifact(root, m, n)
        if any(digest(git_blob(commit, p)) != h for p, h in m["code"].items()):
            raise ValueError("committed phase source differs")
    return a, am, commit
