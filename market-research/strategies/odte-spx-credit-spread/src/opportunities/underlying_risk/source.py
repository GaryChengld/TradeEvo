"""Resolve and attest the two stages of MR007."""

from hashlib import sha256
import json
from pathlib import Path
import subprocess

from morning.audit import SHARED_RESEARCH, SOURCE, source_manifest
from phase1.pricing import git
from post_open.source import MR002, read_bytes
from run_morning import REPO

REFERENCE = "0bf586c65a338c54aea98f2848987075fc819a28"
PREREGISTRATION = "0ffc263fbc8c9a71a39026c6f0b0e7e2e92b0936"
STRATEGY = "market-research/strategies/odte-spx-credit-spread"
STUDY = STRATEGY + "/studies/MR007-underlying-market-behavior"
SPEC = STUDY + "/specification.md"
RECEIPT = STUDY + "/market-freeze.json"
OUTPUT = SHARED_RESEARCH / "MR007-underlying-market-behavior"
OPTION_RUN = "20261205T011816Z-99d81cf6b6"


def digest(blob):
    return sha256(blob).hexdigest()


def git_blob(revision, path):
    return subprocess.check_output(["git", "-C", str(REPO), "show", f"{revision}:{path}"])


def file_blob(path):
    return (REPO / path).read_bytes().replace(b"\r\n", b"\n")


def frozen():
    if (git(REPO, "symbolic-ref", "--short", "HEAD") != "track-b/initialize-market-research"
            or git(REPO, "merge-base", PREREGISTRATION, "HEAD") != PREREGISTRATION):
        raise ValueError("run requires the preregistered Track B branch")
    spec = git_blob(PREREGISTRATION, SPEC)
    if spec != file_blob(SPEC):
        raise ValueError("MR007 specification changed after preregistration")
    return digest(spec)


def market_inputs():
    _, dates, manifest_hash = source_manifest(SOURCE)
    raw = read_bytes(MR002 / "timestamp-audit.json")
    audit = json.loads(raw)
    if (audit["status"] != "passed" or audit["source_manifest_sha256"] != manifest_hash
            or len(dates) != 148 or set(dates) != set(audit["source_files"])):
        raise ValueError("market input scope differs from the approved date audit")
    return dates, audit, {"mr001_manifest": manifest_hash, "timestamp_audit": digest(raw)}


def fingerprints(files):
    source = (Path(__file__).resolve().parent.parent)
    return {path.relative_to(REPO).as_posix(): digest(path.read_bytes().replace(b"\r\n", b"\n"))
            for name in files for path in [source / name]}


def market_freeze():
    spec_hash = frozen()
    commit = git(REPO, "log", "-1", "--format=%H", "--", RECEIPT)
    if not commit:
        raise ValueError("commit the market-only freeze before opening option artifacts")
    receipt_blob = git_blob(commit, RECEIPT)
    if receipt_blob != file_blob(RECEIPT):
        raise ValueError("market freeze receipt changed")
    receipt = json.loads(receipt_blob)
    from post_open.source import RUN_ID
    if not RUN_ID.fullmatch(receipt["run_id"]):
        raise ValueError("invalid frozen market run")
    root = OUTPUT / "runs" / receipt["run_id"]
    raw = read_bytes(root / "manifest.json")
    manifest = json.loads(raw)
    if (digest(raw) != receipt["manifest_sha256"] or manifest["specification_sha256"] != spec_hash
            or manifest["status"] != "completed" or manifest["stage"] != "market_only"
            or manifest["run_id"] != receipt["run_id"] or len(manifest["dates"]) != 148):
        raise ValueError("market-only manifest does not match the committed receipt")
    if any(digest(git_blob(commit, name)) != expected for name, expected in manifest["source_sha256"].items()):
        raise ValueError("the market freeze commit does not preserve its source")
    for file, expected in manifest["outputs_sha256"].items():
        if digest(read_bytes(root / file)) != expected:
            raise ValueError(f"frozen market output changed: {file}")
    return root, manifest, commit
