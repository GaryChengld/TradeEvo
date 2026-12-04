"""Validate approved generated MR003 and MR004 artifacts before analysis."""

import gzip
from hashlib import sha256
from io import BytesIO
import json

from feature_analysis.inputs import inputs
from morning.audit import SOURCE, opened_file
from phase1.reporting import json_text
from post_open.source import RUN_ID, read_bytes, read_json
from run_mr004_clock import MR003, OUTPUT


def decode_gzip(raw):
    with gzip.GzipFile(fileobj=BytesIO(raw)) as stream:
        return list(map(json.loads, stream))


def dataset(path):
    raw = read_bytes(path)
    return decode_gzip(raw), sha256(raw).hexdigest()


def jsonlines(path, rows):
    with gzip.open(path, "xt", encoding="utf-8", compresslevel=3) as out:
        for row in rows:
            out.write(json_text(row) + "\n")


def clock_input(ident):
    if not RUN_ID.fullmatch(ident):
        raise ValueError("expected a generated MR004 clock run ID")
    root = OUTPUT / "runs" / ident
    path = root / "clock-manifest.json"
    blob = read_bytes(path)
    clock_run = json.loads(blob)
    morning, audit, _, _, _, _, parent_hashes = inputs()
    if (clock_run["study"] != "MR004" or clock_run["status"] != "completed"
            or clock_run["run_id"] != ident or clock_run["parents_sha256"] != parent_hashes
            or clock_run["days"] != sorted(set(clock_run["days"]))
            or not set(clock_run["days"]).issubset(morning["days"])
            or set(clock_run["days"]) != set(clock_run["daily"])):
        raise ValueError("expected a completed MR004 run over approved opened dates")
    return root, clock_run, audit, sha256(blob).hexdigest()


def clock_cells(root, manifest):
    for day in manifest["days"]:
        path = opened_file(root, "pricing-clock", day, ".jsonl.gz")
        records, digest = dataset(path)
        expected = manifest["daily"][day]
        if digest != expected["sha256"] or len(records) != expected["rows"] or any(r["date"] != day for r in records):
            raise ValueError(f"pricing output changed: {day}")
        yield from records


def opened_profiles(audit, dates):
    for day in dates:
        raw = read_bytes(opened_file(SOURCE, "daily", day, ".json"))
        if sha256(raw).hexdigest() != audit["source_files"][day]["daily_sha256"]:
            raise ValueError(f"generated MR001 profile changed: {day}")
        yield day, json.loads(raw)


def mr003_data():
    manifest = read_json(MR003 / "manifest.json")
    if (manifest["run_id"] != MR003.name or manifest["study"] != "MR003" or manifest["status"] != "completed"):
        raise ValueError("unexpected MR003 artifact")
    names = ("causal-feature-snapshots", "complete-candidate-policy-universe", "deduplicated-directional-timestamps",
             "matched-main", "matched-strict-negative")
    files = {name: dataset(MR003 / "datasets" / (name + ".jsonl.gz")) for name in names}
    return ({name: rows for name, (rows, _) in files.items()},
            {name: digest for name, (_, digest) in files.items()})
