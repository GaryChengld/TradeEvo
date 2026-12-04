"""Resolve only the approved generated input and supplemental output locations."""

from hashlib import sha256
import gzip
import json
import re

from morning.audit import OUTPUT as MORNING, SHARED_RESEARCH, SOURCE, opened_file, source_manifest
from phase1.data import clock

MR002_ID = "20261204T174926Z-c13838f08a"
MR002 = MORNING / "runs" / MR002_ID
MR002_ANALYSIS = MR002 / "analysis" / "20261204T175743Z-d9af05a5a6"
OUTPUT = SHARED_RESEARCH / "MR002-S01-post-opening-range"
OPEN, START, PRIMARY, EXTENDED, DEADLINE = map(clock, ("09:30", "10:00", "12:00", "12:30", "13:00"))
CUTOFFS = ("10:15", "10:30", "10:45", "11:00", "11:30", "12:00", "12:30")
SEGMENTS = ("10:00", *CUTOFFS)
RUN_ID = re.compile(r"\d{8}T\d{6}Z-[0-9a-f]{10}\Z")


def read_bytes(path):
    if path.resolve() != path or not path.is_file():
        raise ValueError(f"unexpected generated file: {path}")
    return path.read_bytes()


def read_json(path):
    return json.loads(read_bytes(path))


def interval(stamp, start, stop):
    return start <= stamp < stop


def parent():
    mr001, days, digest = source_manifest(SOURCE)
    run_bytes = read_bytes(MR002 / "manifest.json")
    audit_bytes = read_bytes(MR002 / "timestamp-audit.json")
    summary_bytes = read_bytes(MR002_ANALYSIS / "summary" / "overview.json")
    run, audit, summary = map(json.loads, (run_bytes, audit_bytes, summary_bytes))
    if (run["run_id"] != MR002_ID or run["status"] != "replay_complete" or run["days"] != days
            or run["source_run"] != mr001["run_id"] or run["mr001_config"] != mr001["config"]
            or run["settings"]["scenarios"]["B"] != {"entry_before": "12:00", "exit_by": "13:00"}
            or audit["status"] != "passed" or audit["source_manifest_sha256"] != digest
            or set(audit["source_files"]) != set(days) or summary["run_id"] != MR002_ID
            or summary["opened_analyzable_days"] != len(days) - len(run["source_unassessable_days"])):
        raise ValueError("MR001/MR002 input identities or coverage disagree")
    return run, audit, summary, {
        "mr001_manifest": digest, "mr002_manifest": sha256(run_bytes).hexdigest(),
        "mr002_timestamp_audit": sha256(audit_bytes).hexdigest(),
        "mr002_overview": sha256(summary_bytes).hexdigest()}


def original_rows(day):
    path = opened_file(MR002, "replays", day, ".jsonl.gz")
    blob = read_bytes(path)
    from io import BytesIO
    with gzip.GzipFile(fileobj=BytesIO(blob)) as stream:
        rows = []
        for line in stream:
            row = json.loads(line)
            if row["date"] != day:
                raise ValueError(f"MR002 candidate date mismatch: {day}")
            if interval(row["entry_second"], OPEN, PRIMARY):
                original = row["cases"]["B"]
                rows.append({**identity(row), "events": {policy: value for policy, value in original.items()
                                                        if policy != "oracle"}})
    return rows, sha256(blob).hexdigest()


def identity(row):
    return {key: row.get(key) for key in ("date", "entry_et", "entry_second", "direction", "spread_id", "width",
                                          "short_strike", "long_strike", "entry_spx", "candidate_ref")}
