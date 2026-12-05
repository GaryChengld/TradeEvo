"""Pin the specification, opened source metadata and committed market receipt."""

import json

from morning.audit import SHARED_RESEARCH, SOURCE, opened_file, source_manifest
from pattern_discovery.pricing_clock import market_grid
from phase1.pricing import git
from post_open.source import MR002, RUN_ID, read_bytes
from run_morning import REPO
from run_mr009 import MANIFEST_HASHES, checked_json, digest
from underlying_risk.source import file_blob, fingerprints, git_blob

STUDY = "MR010-market-context-signals"
REFERENCE = "fd26cb4f233b055d9448fc088a20d340933c1ac7"
PREREG = "6973940033ce253c4859df7c0ecab7a475164692"
RELATIVE = "market-research/strategies/odte-spx-credit-spread/studies/" + STUDY
SPEC = RELATIVE + "/specification.md"
RECONCILIATION = RELATIVE + "/mr009-reconciliation.md"
RECEIPT = RELATIVE + "/market-freeze.json"
OUTPUT = SHARED_RESEARCH / STUDY
MARKET_CODE = ("run_mr010_market.py", "context_signals/__init__.py", "context_signals/source.py",
               "context_signals/market.py", "market_context/features.py", "feature_analysis/features.py",
               "pattern_discovery/market.py", "formation_diagnosis/structure.py", "underlying_risk/market.py",
               "signal_experiments/engine.py", "signal_experiments/metrics.py", "feature_analysis/association.py",
               "morning/audit.py", "run_mr009.py")


def frozen():
    if (git(REPO, "symbolic-ref", "--short", "HEAD") != "track-b/initialize-market-research"
            or git(REPO, "merge-base", PREREG, "HEAD") != PREREG):
        raise ValueError("MR010 requires its preregistered branch")
    result = {}
    for path in (SPEC, RECONCILIATION):
        blob = git_blob(PREREG, path)
        if blob != file_blob(path):
            raise ValueError(f"frozen document differs: {path}")
        result[path] = digest(blob)
    return result


def market_inputs():
    _, dates, sha = source_manifest(SOURCE)
    if sha != MANIFEST_HASHES["mr001"]:
        raise ValueError("MR001 generated manifest fingerprint changed")
    audit = checked_json(MR002 / "timestamp-audit.json", MANIFEST_HASHES["mr002"])
    if (audit["status"] != "passed" or audit["source_manifest_sha256"] != sha or len(dates) != 148
            or dates[0] != "2026-04-01" or dates[-1] != "2026-11-24" or sorted(audit["source_files"]) != dates):
        raise ValueError("unexpected opened date set")
    return dates, audit["source_files"]


def profile(day, attestation):
    data = checked_json(opened_file(SOURCE, "daily", day, ".json"), attestation["daily_sha256"])
    if data["data"]["date"] != day or data["run_id"] != SOURCE.name:
        raise ValueError(f"market profile lineage differs on {day}")
    return market_grid(data["observations"]), data["data"]


def frozen_market():
    registered = frozen()
    commit = git(REPO, "log", "-1", "--format=%H", "--", RECEIPT)
    if not commit or git(REPO, "merge-base", PREREG, commit) != PREREG:
        raise ValueError("commit market-only MR010 receipt before accessing replay")
    raw_receipt = git_blob(commit, RECEIPT)
    if raw_receipt != file_blob(RECEIPT):
        raise ValueError("MR010 market receipt changed")
    receipt = json.loads(raw_receipt)
    if receipt["stage"] != "market_only" or not RUN_ID.fullmatch(receipt["run_id"]):
        raise ValueError("invalid MR010 market receipt")
    root = OUTPUT / "runs" / receipt["run_id"]
    manifest = checked_json(root / "manifest.json", receipt["manifest_sha256"])
    if (manifest["stage"] != "market_only" or manifest["status"] != "completed"
            or manifest["preregistration"] != PREREG or manifest["specification_sha256"] != registered
            or manifest["run_id"] != root.name or len(manifest["dates"]) != 148):
        raise ValueError("committed market manifest differs")
    for path, expected in manifest["source_sha256"].items():
        if digest(git_blob(commit, path)) != expected or digest(file_blob(path)) != expected:
            raise ValueError(f"market source differs from committed freeze: {path}")
    for name, expected in manifest["outputs_sha256"].items():
        if digest(read_bytes(root / name)) != expected:
            raise ValueError(f"frozen market artifact changed: {name}")
    return root, manifest, commit
