"""Load only the frozen MR005 spec and fingerprinted opened generated artifacts."""

from hashlib import sha256
import json
from pathlib import Path
import subprocess

from feature_analysis.features import features_at
from morning.audit import SHARED_RESEARCH
from pattern_discovery.market import entry_features
from pattern_discovery.pricing_clock import market_grid
from pattern_discovery.sources import clock_input, clock_cells, dataset, opened_profiles
from phase1.data import BAR, clock
from phase1.pricing import git
from post_open.source import read_bytes, read_json
from run_morning import REPO

PREREG = "8961a61f69b061cfa1ea7580cc11a974669eaa14"
OUTPUT = SHARED_RESEARCH / "MR005-market-pattern-signal-experiments"
TRACK = "market-research/strategies/odte-spx-credit-spread"
SPEC_FILE = TRACK + "/studies/MR005-market-pattern-signals/specification.md"
CONFIG_FILE = TRACK + "/config/mr005.json"
MR004_PATTERN = "20261204T194430Z-43444f7dd8"


def frozen():
    if (git(REPO, "symbolic-ref", "--short", "HEAD") != "track-b/initialize-market-research"
            or git(REPO, "merge-base", PREREG, "HEAD") != PREREG):
        raise ValueError("MR005 requires the preregistered Track B branch")
    blobs = {}
    for filename in (CONFIG_FILE, SPEC_FILE):
        blob = subprocess.check_output(["git", "-C", str(REPO), "show", f"{PREREG}:{filename}"])
        if blob != (REPO / filename).read_bytes().replace(b"\r\n", b"\n"):
            raise ValueError("preregistered experiment documents changed")
        blobs[filename] = blob
    return json.loads(blobs[CONFIG_FILE]), {name: sha256(raw).hexdigest() for name, raw in blobs.items()}


def prior(config):
    root, manifest, audit, digest = clock_input(config["parent_clock_run"])
    zones, zones_hash = dataset(root / "clock-zones.jsonl.gz")
    analysis = root / "pattern-analysis" / MR004_PATTERN
    patterns, data_hash = dataset(analysis / "entry-pattern-features.jsonl.gz")
    if (zones_hash != manifest["zone_sha256"] or len(manifest["days"]) != 148
            or read_json(analysis / "manifest.json")["status"] != "completed"
            or read_json(analysis / "manifest.json")["clock_sha256"] != digest):
        raise ValueError("unexpected MR004 opened artifacts")
    archive = {r["feature_id"]: r["pattern"] for r in patterns}
    return root, manifest, audit, zones, archive, {"clock_manifest": digest, "clock_zones": zones_hash,
                                                   "pattern_features": data_hash}


def stream(root, manifest, audit, archive, config, dates):
    start, stop = map(clock, (config["start"], config["end"]))
    for day, profile in opened_profiles(audit, dates):
        grid = market_grid(profile["observations"])
        one_day = {**manifest, "days": [day]}
        rows = [r for r in clock_cells(root, one_day) if start <= r["entry_second"] < stop]
        index = {(r["entry_second"], r["side"], r["spread"], r["policy"]): r for r in rows}
        if len(index) != len(rows):
            raise ValueError("duplicate eligible archived policy cell")
        patterns = {}
        for t, observation in grid.items():
            at = observation["at"]
            if start <= at < stop:
                snapshot = features_at(grid, t, at)
                detail = entry_features(grid, t, snapshot)
                archived = archive.get(day + "/" + observation["at_et"])
                if detail["pattern"] != archived:
                    raise ValueError(f"MR004 pattern failed to reproduce {day}/{at}")
                patterns[at] = detail
        if {r["entry_second"] for r in rows} != set(patterns):
            raise ValueError("eligible time grid does not reproduce MR004 cells")
        yield day, profile, rows, index, patterns


def fingerprints():
    here = Path(__file__).resolve()
    relevant = (*sorted(here.parent.glob("*.py")), here.parents[1] / "run_mr005.py",
                here.parents[1] / "pattern_discovery/market.py", here.parents[1] / "pattern_discovery/sources.py",
                here.parents[1] / "feature_analysis/features.py", here.parents[1] / "phase1/scan.py")
    return {p.relative_to(REPO).as_posix(): sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest() for p in relevant}
