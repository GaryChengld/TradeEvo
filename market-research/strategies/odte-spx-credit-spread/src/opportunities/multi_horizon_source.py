"""MR028 committed study stages and authenticated sources."""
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

BASE = "324d26942cef4076f4765c8bee410ad5e1a2e092"
PREREG = "e2861a42cf866db8569e9a838b5732bf3ae52759"
STUDY = "MR028-multi-horizon-market-risk"
PREFIX = "market-research/strategies/odte-spx-credit-spread/studies/"
REL = PREFIX + STUDY
ROOT = SHARED_RESEARCH / STUDY / "runs"
FREEZE = REL + "/market-freeze.json"
MARKET_CODE = ("multi_horizon_source.py", "multi_horizon_market.py", "multi_horizon_paths.py",
               "multi_horizon_matches.py")
PARENTS = (
    ("MR020-adverse-movement-risk-discovery", "market-freeze.json", "market"),
    ("MR021-session-location-chronological", "admission-freeze.json", "admission"),
    ("MR023-price-movement-development", "market-freeze.json", "market"),
    ("MR024-call-displacement-chronological", "admission-freeze.json", "admission"),
    ("MR025-post-entry-risk-evolution", "market-freeze.json", "market"),
    ("MR027-fixed-geometry-valuation-reconstruction", "support-freeze.json", "support"),
)


def registration():
    if (git(REPO, "symbolic-ref", "--short", "HEAD") != "track-b/initialize-market-research"
            or git(REPO, "merge-base", PREREG, "HEAD") != PREREG):
        raise ValueError("use the registered branch")
    return {p: digest(pinned(PREREG, p)) for p in (REL + "/configuration.json", REL + "/specification.md")}


def receipt(study, name):
    return json.loads(pinned(BASE, PREFIX + study + "/" + name))


def parents(dates):
    result = {}
    for study, name, _ in PARENTS:
        rec = receipt(study, name)
        if study.startswith("MR027"):
            if rec["decision"] != "STOP":
                raise ValueError("MR027 gate differs")
            rec = rec["primary"]
        stage = rec["stage"] if "stage" in rec else "support"
        root, manifest = run_manifest(SHARED_RESEARCH / study / "runs", rec | {"stage": stage}, stage)
        if manifest["dates"] != dates:
            raise ValueError(f"calendar differs in {study}")
        result[study[:5]] = {"run": root.name, "manifest": rec["manifest_sha256"]}
    for name in ("feature-freeze.json", "market-freeze.json"):
        blob = pinned(BASE, PREFIX + "MR016-directional-displacement-exhaustion/" + name)
        result["MR016/" + name] = digest(blob)
    for path in ("MR004-price-action-pattern-discovery/design.md",
                 "MR010-market-context-signals/specification.md"):
        result[path] = digest(pinned(BASE, PREFIX + path))
    return result


def save(stage, meta, tables, streams, chart=None):
    root = ROOT / (datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid4().hex[:10])
    if root.resolve() != root:
        raise ValueError("unexpected external output path")
    root.mkdir(parents=True, exist_ok=False)
    for name, table in tables.items():
        write_json(root / name, table)
    for name, stream in streams.items():
        tape(root / name, stream)
    visual = chart(root) if chart else []
    write_json(root / "manifest.json", meta | {"run_id": root.name, "stage": stage, "status": "completed",
               "prereg": PREREG, "registration": registration(),
               "outputs_sha256": {name: digest((root / name).read_bytes()) for name in (*tables, *streams, *visual)}})
    print(root.name, flush=True)


def freeze():
    pin = registration()
    commit = git(REPO, "log", "-1", "--format=%H", "--", FREEZE)
    if not commit or git(REPO, "merge-base", PREREG, commit) != PREREG:
        raise ValueError("commit both reproduced market-only runs before joining any economics")
    rec = json.loads(pinned(commit, FREEZE))
    a, am = run_manifest(ROOT, rec, "market")
    b, bm = run_manifest(ROOT, rec["reproduction"], "market")
    code = fingerprints(MARKET_CODE)
    if a == b or am["outputs_sha256"] != bm["outputs_sha256"]:
        raise ValueError("independent market stage did not reproduce")
    for path, manifest in ((a, am), (b, bm)):
        if manifest["option_outcomes_accessed"] or manifest["code"] != code or manifest["registration"] != pin:
            raise ValueError("market-only scope or code differs")
        for name in manifest["outputs_sha256"]:
            artifact(path, manifest, name)
    if any(digest(git_blob(commit, path)) != expected for path, expected in code.items()):
        raise ValueError("market code differs from committed freeze")
    return a, am, commit
