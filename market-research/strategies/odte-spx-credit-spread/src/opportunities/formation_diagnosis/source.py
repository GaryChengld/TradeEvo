"""Constrain MR006 reads to verified, previously generated research."""

from collections import defaultdict
from hashlib import sha256
from pathlib import Path

from morning.audit import SHARED_RESEARCH
from post_open.source import read_bytes, read_json
from pattern_discovery.sources import decode_gzip
from signal_experiments.source import OUTPUT as SIGNAL_OUTPUT, frozen, prior
from run_morning import REPO

REFERENCE = "576a997b6490f70363c86e8593c7abc2e7709145"
MR005 = SIGNAL_OUTPUT / "runs" / "20261204T225937Z-4c5f8463c2"
OUTPUT = SHARED_RESEARCH / "MR006-opportunity-formation-diagnosis"
DESIGN = "market-research/strategies/odte-spx-credit-spread/studies/MR006-opportunity-formation/design.md"


def previous():
    config, seal = frozen()
    root, parent, profiles, zones, patterns, fingerprints = prior(config)
    manifest = read_json(MR005 / "manifest.json")
    if (manifest["status"] != "completed" or manifest["run_id"] != MR005.name
            or manifest["pre_registration_sha256"] != seal or manifest["days"] != parent["days"]
            or manifest["parent_sha256"] != fingerprints):
        raise ValueError("approved MR005 lineage differs from generated parent files")
    return config, root, parent, profiles, zones, patterns, manifest


def artifact(manifest, name):
    blob = read_bytes(MR005 / name)
    if sha256(blob).hexdigest() != manifest["files_sha256"][name]:
        raise ValueError(f"MR005 artifact changed: {name}")
    return decode_gzip(blob)


def group_dates(records):
    groups = defaultdict(list)
    for row in records:
        groups[row["day"]].append(row)
    return groups


def fingerprints(module, extras):
    paths = [Path(module).resolve(), *(Path(__file__).resolve().parent / name for name in extras), REPO / DESIGN]
    return {p.relative_to(REPO).as_posix(): sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest() for p in paths}
