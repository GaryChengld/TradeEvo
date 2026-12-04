"""Verify the MR001 research output boundary and its two source clocks."""

from collections import Counter
from datetime import date
from hashlib import sha256
from pathlib import Path
import gzip
import json
import re

from phase1.data import BAR, SEALED_AFTER, clock, label

SOURCE_RUN = "20261204T165424Z-0838c836e1"
SHARED_RESEARCH = Path(r"C:\Workspaces\sharedData\ODTE-SPX\market-research")
SOURCE = SHARED_RESEARCH / "phase-01-opportunity-discovery" / "runs" / SOURCE_RUN
OUTPUT = SHARED_RESEARCH / "morning-opportunity-analysis"
DAY_FILE = re.compile(r"\d{4}-\d{2}-\d{2}\Z")


def opened_file(root, kind, day, extension):
    if not DAY_FILE.fullmatch(day) or date.fromisoformat(day) > SEALED_AFTER:
        raise ValueError(f"outside opened MR001 date scope: {day}")
    path = root / kind / f"{day}{extension}"
    if path.resolve() != path or not path.is_file():
        raise ValueError(f"expected a regular generated MR001 file: {path}")
    return path


def source_manifest(root):
    root = root.resolve(strict=True)
    if root != SOURCE:
        raise ValueError(f"source must be the approved generated MR001 run: {SOURCE}")
    source = root / "manifest.json"
    if source.resolve() != source or not source.is_file():
        raise ValueError("unexpected input manifest path")
    raw = source.read_bytes()
    manifest = json.loads(raw)
    if (manifest["run_id"] != SOURCE_RUN or not manifest["source_files_clean"]
            or manifest["status"] not in ("completed", "completed_with_exclusions")):
        raise ValueError("unexpected MR001 run provenance")
    days = sorted(manifest["archive_hashes_verified_unchanged"])
    if not days or any(not DAY_FILE.fullmatch(day) or date.fromisoformat(day) > SEALED_AFTER for day in days):
        raise ValueError("source run has unapproved session dates")
    if set(days) != set(manifest["selection"]):
        raise ValueError("source session selection and input hashes disagree")
    return manifest, days, sha256(raw).hexdigest()


def candidate_key(row):
    return (row["entry_second"], row["direction"], row["spread_id"])


def inputs(root, day):
    profile_path = opened_file(root, "daily", day, ".json")
    candidate_path = opened_file(root, "candidates", day, ".jsonl.gz")
    profile_blob = profile_path.read_bytes()
    candidate_blob = candidate_path.read_bytes()
    from io import BytesIO
    with gzip.GzipFile(fileobj=BytesIO(candidate_blob)) as rows:
        candidates = [json.loads(line) for line in rows]
    return (json.loads(profile_blob), candidates,
            {"daily_sha256": sha256(profile_blob).hexdigest(),
             "candidates_sha256": sha256(candidate_blob).hexdigest()})


def verify_day(day, profile, candidates, manifest):
    config = manifest["config"]
    delay = config["indicator_capture_delay_seconds"]
    close = clock(profile["data"]["session_close_et"])

    def require(check, description):
        if not check:
            raise ValueError(f"{day}: {description}")

    require(profile["run_id"] == manifest["run_id"], "profile provenance")
    require(profile["data"]["archive_sha256"] == manifest["archive_hashes_verified_unchanged"][day],
            "profile input hash")
    require(profile["pricing_git_commit"] == manifest["calculator"]["source_git_commit"], "pricing provenance")
    scheduled_slots = profile["daily"]["scheduled_entry_timestamps"]
    require(len(candidates) == scheduled_slots * 2 * len(config["spreads"]), "candidate count")
    require(len({candidate_key(row) for row in candidates}) == len(candidates), "duplicate candidate identities")
    observations = {clock(stamp): row for stamp, row in profile["observations"].items()}
    open_time = clock(config["session_open"])
    require(list(observations) == list(range(open_time + BAR, close + 1, BAR)), "completion clock grid")
    opening_end = open_time + config["opening_range_minutes"] * 60
    availability = {}
    for stamp, row in observations.items():
        mark = stamp + delay if stamp != close else stamp
        require(row["at"] == mark and row["at_et"] == label(mark), "mark capture offset")
        candle = row["candle"]
        if candle:
            require(clock(candle["bar_label"]) + BAR == stamp, "bar completion timestamp")
        if row["vix"] is not None:
            require(stamp < close and row["vix_status"] == "accepted" and row["vix"] == row["vix_raw"]
                    and row["indicator_label_et"] == label(stamp) and row["indicator_available_et"] == label(mark),
                    "VIX availability or source label")
        if row["opening_range_observed"] is not None:
            require(stamp >= opening_end and row["opening_range_observed"]["available_at_et"] == label(opening_end),
                    "premature opening range")
        if candle and (row["vix"] is not None or stamp == close):
            availability[mark] = (label(mark), candle["spx"])
    first = next((row["candle"]["bar_label"] for row in observations.values() if row["candle"]), None)
    require(first == profile["data"]["first_candle_label_et"], "first observed candle mismatch")

    paths = priced_marks = events = 0
    for row in candidates:
        stamp = clock(row["entry_label_et"])
        mark = row["entry_second"]
        require(row["date"] == day and row["run_id"] == manifest["run_id"], "candidate provenance")
        require(stamp in observations and mark == observations[stamp]["at"] and row["entry_et"] == label(mark),
                "entry capture mismatch")
        if "path" not in row:
            continue
        expected = [mark_label for at, (mark_label, _) in availability.items() if at >= mark]
        require(mark in availability and availability[mark][1] == row["entry_spx"], "entry SPX or VIX mismatch")
        require([point[0] for point in row["path"]] == expected, "path contains shifted or unavailable marks")
        require(row["path"][0][1] == row["model_entry_credit_points"], "path entry credit mismatch")
        paths += 1
        priced_marks += len(expected)
        for scenario in row["scenarios"].values():
            for result in [scenario["oracle"], *scenario["fixed"].values()]:
                if result is not None:
                    at = result["exit_second"]
                    require(at in availability and mark < at and result["exit_et"] == label(at), "exit timestamp")
                    events += 1
    return {"profiles": 1, "candidates": len(candidates), "entry_paths": paths,
            "path_mark_references": priced_marks, "exit_event_references": events,
            "missing_open_0935_fallback": int(first == "09:35"), "archived_completion_rows": len(observations)}


def audit(root, manifest, days, manifest_digest):
    counts = Counter()
    fingerprints = {}
    for day in days:
        profile, rows, fingerprints[day] = inputs(root, day)
        counts.update(verify_day(day, profile, rows, manifest))
    return {"status": "passed", "source_run": manifest["run_id"], "source_manifest_sha256": manifest_digest,
            "source_pipeline_commit": manifest["source_git_commit"], "through": max(days),
            "source_files": fingerprints, "checks": dict(counts),
            "limits": ["The archived indicator clock uses the documented nominal label plus approximately ten seconds.",
                       "The archive lacks independently observed per-slot capture seconds and option execution quotes.",
                       "The audit used generated MR001 artifacts only."]}
