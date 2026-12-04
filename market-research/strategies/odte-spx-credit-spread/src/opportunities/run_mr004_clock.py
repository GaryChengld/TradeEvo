"""Reprice opened-scope generated candidates for MR004 before pattern analysis."""

import argparse
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone
import gzip
from hashlib import sha256
from pathlib import Path
import sys
from uuid import uuid4

from feature_analysis.inputs import S01_REPLAY, inputs
from morning.audit import SHARED_RESEARCH, SOURCE, inputs as archived_day
from phase1.pricing import Calculator, git
from phase1.reporting import json_text, write_json
from post_open.source import original_rows, read_bytes
from replay_post_open import sources as replay_sources
from run_morning import REPO
from summarize_post_open import noon_rows
from pattern_discovery.pricing_clock import DELAYS, replay

REFERENCE = "c3f1316df999f86dd5863c475b149fadbd97beb9"
OUTPUT = SHARED_RESEARCH / "MR004-price-action-pattern-discovery"
MR003 = SHARED_RESEARCH / "MR003-post-opening-range-feature-analysis" / "runs" / "20261204T191501Z-067182e9df"


def fingerprints():
    paths = ("run_mr004_clock.py", "pattern_discovery/pricing_clock.py", "feature_analysis/inputs.py",
             "morning/zones.py", "post_open/source.py")
    base = Path(__file__).resolve().parent
    return {**replay_sources(), **{(base / name).relative_to(REPO).as_posix():
            sha256((base / name).read_bytes().replace(b"\r\n", b"\n")).hexdigest() for name in paths}}


def worker(args):
    day, source_checks, noon_check, original_check, calc, cfg, destination = args
    profile, _, checks = archived_day(SOURCE, day)
    if checks != source_checks:
        raise ValueError(f"generated MR001 input provenance changed for {day}")
    primary, digest = original_rows(day)
    if digest != original_check:
        raise ValueError(f"generated MR002 replay changed for {day}")
    noon = noon_rows(S01_REPLAY, day, noon_check["sha256"])
    rows, zones, details = replay(profile, primary + noon, calc, cfg)
    target = destination / f"{day}.jsonl.gz"
    with gzip.open(target, "xt", compresslevel=3, encoding="utf-8", newline="\n") as f:
        for row in rows:
            f.write(json_text(row) + "\n")
    return day, {**details, "rows": len(rows), "sha256": sha256(read_bytes(target)).hexdigest(), "zones": zones}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--day", action="append", help="Limit to a date from the approved opened list")
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    if args.workers not in range(1, 9) or OUTPUT.resolve() != OUTPUT:
        raise ValueError("invalid output path or worker count")
    if (git(REPO, "symbolic-ref", "--short", "HEAD") != "track-b/initialize-market-research"
            or git(REPO, "merge-base", REFERENCE, "HEAD") != REFERENCE):
        raise ValueError("wrong research branch or base")
    morning, audit, s01_replay, s01_analysis, _, _, hashes = inputs()
    dates = morning["days"] if args.day is None else sorted(set(args.day))
    if not dates or not set(dates).issubset(morning["days"]):
        raise ValueError("requested date is outside opened scope")
    now = datetime.now(timezone.utc)
    ident = now.strftime("%Y%m%dT%H%M%SZ") + "-" + uuid4().hex[:10]
    out = OUTPUT / "runs" / ident
    daily = out / "pricing-clock"
    daily.mkdir(parents=True)
    print(f"MR004 clock {ident} {out}", flush=True)
    src = fingerprints()
    manifest = {"study": "MR004", "run_id": ident, "status": "started", "days": dates, "delays": list(DELAYS),
                "opened_analyzable": [d for d in dates if d not in morning["source_unassessable_days"]],
                "pricing_config": morning["mr001_config"], "python": sys.version, "git_base": REFERENCE,
                "source_sha256": src, "parents_sha256": hashes, "started": now.isoformat()}
    path = out / "clock-manifest.json"
    write_json(path, manifest)
    try:
        calculator = Calculator(REPO, out / "java-classes")
        if calculator.fingerprints != morning["calculator"]["fingerprints"]:
            raise ValueError("production pricing differs from MR002 snapshot")
        manifest["calculator"] = {"fingerprints": calculator.fingerprints, "revision": calculator.revision,
                                  "java": calculator.java_version, "dependencies": calculator.dependency_fingerprints}
        jobs = [(day, audit["source_files"][day], s01_replay["replay_checks"][day],
                 s01_analysis["mr002_replay_sha256_by_day"][day], calculator, morning["mr001_config"], daily)
                for day in dates]
        results = {}
        with gzip.open(out / "clock-zones.jsonl.gz", "xt", compresslevel=3, encoding="utf-8") as zone_file:
            with ProcessPoolExecutor(max_workers=args.workers) as pool:
                for day, result in pool.map(worker, jobs):
                    for zone in result.pop("zones"):
                        zone_file.write(json_text(zone) + "\n")
                    results[day] = result
                    if len(results) % 20 == 0 or len(results) == len(dates):
                        print(f"Clock replay {len(results)}/{len(dates)} through {day}", flush=True)
        if src != fingerprints() or hashes != inputs()[-1]:
            raise ValueError("source or input provenance changed during pricing replay")
        manifest.update(status="completed", daily=results,
                        zone_sha256=sha256(read_bytes(out / "clock-zones.jsonl.gz")).hexdigest())
    except BaseException as error:
        manifest.update(status="failed", error=str(error))
        raise
    finally:
        manifest["finished"] = datetime.now(timezone.utc).isoformat()
        write_json(path, manifest)
    print(f"Validated frozen parent outcomes and completed {ident}", flush=True)


if __name__ == "__main__":
    main()
