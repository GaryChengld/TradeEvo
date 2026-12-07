"""MR029 pinned sources, causal preparation, and output-stage guards."""
from datetime import datetime, timezone
import json
from uuid import uuid4

from context_signals.source import market_inputs
from location_admission import REPO, run_manifest
from morning.audit import SHARED_RESEARCH
from multi_horizon_source import STUDY as MR028
from phase1.pricing import git
from phase1.reporting import write_json
from post_entry_source import pinned
from run_mr013_market import artifact, digest, tape
from underlying_risk.source import file_blob, fingerprints, git_blob

BASE = "959dd26c61c408dc1391e212cc5d5e4c536babb2"
PREREG = "438b1e0248a70c23afc72d7bafa424d4a839f370"
STUDY = "MR029-call-location-slr-opportunity-formation"
PREFIX = "market-research/strategies/odte-spx-credit-spread/studies/"
REL = PREFIX + STUDY
ROOT = SHARED_RESEARCH / STUDY / "runs"
FREEZE = REL + "/market-freeze.json"
CODE = ("location_formation_source.py", "location_formation_market.py", "location_formation_episodes.py")


def pin():
    if (git(REPO, "symbolic-ref", "--short", "HEAD") != "track-b/initialize-market-research"
            or git(REPO, "merge-base", PREREG, "HEAD") != PREREG):
        raise ValueError("use registered MR029 branch")
    return {REL + "/" + n: digest(pinned(PREREG, REL + "/" + n)) for n in (
        "specification.md", "confirmation-candidate.json", "confirmation-protocol.md")}


def from_receipt(study, name):
    received = json.loads(pinned(BASE, PREFIX + study + "/" + name))
    return run_manifest(SHARED_RESEARCH / study / "runs", received, received["stage"])


def market_archive():
    registered = json.loads(pinned(BASE, PREFIX + MR028 + "/market-freeze.json"))
    dates, _ = market_inputs()
    a, am = run_manifest(SHARED_RESEARCH / MR028 / "runs", registered, "market")
    b, bm = run_manifest(SHARED_RESEARCH / MR028 / "runs", registered["reproduction"], "market")
    if a == b or am["outputs_sha256"] != bm["outputs_sha256"] or any(
            m["option_outcomes_accessed"] or m["dates"] != dates for m in (am, bm)):
        raise ValueError("MR028 reproduced market source differs")
    lineage = {}
    for study, name in (("MR020-adverse-movement-risk-discovery", "market-freeze.json"),
                        ("MR021-session-location-chronological", "admission-freeze.json"),
                        ("MR023-price-movement-development", "market-freeze.json")):
        rec = pinned(BASE, PREFIX + study + "/" + name)
        _, m = from_receipt(study, name)
        if m["dates"] != dates:
            raise ValueError(f"parent scope differs: {study}")
        lineage[study[:5]] = digest(rec)
    return a, am, dates, lineage


def allocate():
    root = ROOT / (datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid4().hex[:10])
    if root.resolve() != root:
        raise ValueError("unexpected output root")
    root.mkdir(parents=True, exist_ok=False)
    return root


def save(root, stage, meta, tables, streams, prepared=None, chart=None):
    for n, v in tables.items():
        write_json(root / n, v)
    for n, v in streams.items():
        tape(root / n, v)
    files = chart(root) if chart else []
    prepared = prepared or {}
    hashes = {n: digest((root / n).read_bytes()) for n in (*prepared, *tables, *streams, *files)}
    if any(hashes[n] != h for n, h in prepared.items()):
        raise ValueError("causal preparations changed after opening future tapes")
    write_json(root / "manifest.json", meta | {"stage": stage, "status": "completed",
               "run_id": root.name, "prereg": PREREG, "registration": pin(), "outputs_sha256": hashes})
    print(root.name, flush=True)


def stage_a_freeze():
    spec = pin()
    rev = git(REPO, "log", "-1", "--format=%H", "--", FREEZE)
    if not rev or git(REPO, "merge-base", PREREG, rev) != PREREG:
        raise ValueError("commit independently reproduced market-only MR029 sources before archived admissions")
    rec = json.loads(pinned(rev, FREEZE))
    a, am = run_manifest(ROOT, rec, "market")
    b, bm = run_manifest(ROOT, rec["reproduction"], "market")
    code = fingerprints(CODE)
    if a == b or am["outputs_sha256"] != bm["outputs_sha256"]:
        raise ValueError("market-only reproducibility differs")
    for path, m in ((a, am), (b, bm)):
        if m["option_outcomes_accessed"] or m["code"] != code or m["registration"] != spec:
            raise ValueError("market-only authorization or registration differs")
        if any(m["outputs_sha256"][n] != v for n, v in m["prepared"].items()):
            raise ValueError("pre-outcome causal freeze differs")
        for name in m["outputs_sha256"]:
            artifact(path, m, name)
    if any(digest(git_blob(rev, n)) != h or digest(file_blob(n)) != h for n,h in code.items()):
        raise ValueError("committed source differs from reproduced market freeze")
    return a, am, rev
