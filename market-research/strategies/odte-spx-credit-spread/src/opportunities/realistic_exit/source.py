"""Verify the committed specification and inherited, opened research artifacts."""

from hashlib import sha256
import json
from pathlib import Path
import subprocess

from formation_diagnosis.source import MR005, previous
from morning.audit import SHARED_RESEARCH
from phase1.pricing import git
from post_open.source import read_bytes
from run_morning import REPO

PREREG = "ee1658be4937a0b27f1b09f2f7bab586a905056e"
ROOT = "market-research/strategies/odte-spx-credit-spread"
SPEC = ROOT + "/studies/MR006-S01-realistic-exit-policy/specification.md"
CONFIG = ROOT + "/config/mr006-s01.json"
OUTPUT = SHARED_RESEARCH / "MR006-S01-realistic-exit-policy"


def frozen():
    if (git(REPO, "symbolic-ref", "--short", "HEAD") != "track-b/initialize-market-research"
            or git(REPO, "merge-base", PREREG, "HEAD") != PREREG):
        raise ValueError("MR006-S01 requires its preregistered Track B branch")
    data = {}
    for name in (SPEC, CONFIG):
        stored = subprocess.check_output(["git", "-C", str(REPO), "show", f"{PREREG}:{name}"])
        if stored != (REPO / name).read_bytes().replace(b"\r\n", b"\n"):
            raise ValueError(f"the preregistration has changed: {name}")
        data[name] = stored
    return json.loads(data[CONFIG]), {k: sha256(v).hexdigest() for k, v in data.items()}


def hashes(entry, names):
    src = Path(__file__).resolve().parent
    files = (Path(entry).resolve(), *(src/name for name in names))
    return {p.relative_to(REPO).as_posix(): sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest() for p in files}


def parent_input():
    inherited, root, parent, audit, zones, patterns, mr005 = previous()
    return inherited, root, parent, audit, zones, patterns, mr005, sha256(read_bytes(MR005/"manifest.json")).hexdigest()
