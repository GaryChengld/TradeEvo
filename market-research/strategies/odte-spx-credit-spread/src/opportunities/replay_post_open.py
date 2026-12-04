"""Replay only noon-to-12:30 candidates under the existing 13:00 deadline."""

import argparse
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone
import gzip
from hashlib import sha256
import json
from pathlib import Path
import sys
from uuid import uuid4

from morning.audit import inputs, SOURCE
from morning.replay import (capped_paths, liquidation_time, make_marks, policy_outcome, quote_batch, revised_outcomes)
from phase1.data import clock, label
from phase1.pricing import Calculator, git
from phase1.reporting import json_text, write_json
from post_open.source import DEADLINE, EXTENDED, OUTPUT, PRIMARY, identity, interval, parent
from run_morning import REPO


def replay_noon(day, approved, calc, settings, cfg, destination):
    profile, candidates, hashes = inputs(SOURCE, day)
    if hashes != approved:
        raise ValueError(f"generated MR001 input hash changed: {day}")
    rows = [row for row in candidates if interval(row["entry_second"], PRIMARY, EXTENDED)]
    close = clock(profile["data"]["session_close_et"])
    opened = clock(cfg["session_open"])
    forced = clock(profile["daily"]["forced_liquidation_nominal_et"])
    marks = make_marks(profile["observations"], close)
    scheduled = liquidation_time(DEADLINE, cfg["indicator_capture_delay_seconds"])
    rule = {"deadline": DEADLINE, "liquidation": scheduled}
    ivs = sorted({scenario["iv_factor"] for scenario in cfg["scenarios"]})
    prices, last = quote_batch(rows, marks, profile["observations"], settings, cfg, {"noon": rule}, calc,
                               opened, close, include_shocks=False)
    prefixes = 0
    target = destination / "noon" / f"{day}.jsonl.gz"
    with gzip.open(target, "xt", compresslevel=3, encoding="utf-8", newline="\n") as output:
        for row in rows:
            paths = None
            if "path" in row:
                paths = capped_paths(row, marks, profile["observations"], prices, ivs, last)
                prefixes += 1
            scenarios, missing = revised_outcomes(row, paths, rule, cfg, close, forced)
            events = {p["id"]: policy_outcome(row, profile["observations"], cfg, scenarios, p["id"], missing)
                      for p in cfg["policies"]}
            result = identity(row)
            result["candidate_ref"] = f"{profile['candidate_path']}#{row['entry_et']}/{row['direction']}/{row['spread_id']}"
            result["events"] = events
            output.write(json_text(result) + "\n")
    return day, {"scheduled_candidates": len(rows), "reconstructed_prefixes": prefixes,
                 "java_requests": len(prices), "liquidation_et": label(scheduled),
                 "sha256": sha256(target.read_bytes()).hexdigest()}


def worker(args):
    return replay_noon(*args)


def sources():
    p = Path(__file__).resolve().parent
    names = [p / name for name in ("replay_post_open.py", "post_open/source.py", "morning/replay.py",
                                   "morning/audit.py", "phase1/scan.py", "phase1/pricing.py",
                                   "phase1/data.py", "phase1/PricingBridge.java")]
    return {path.relative_to(REPO).as_posix(): sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
            for path in names}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--day")
    parser.add_argument("--workers", type=int, default=3)
    args = parser.parse_args()
    if args.workers < 1 or OUTPUT.resolve() != OUTPUT:
        raise ValueError("invalid worker count or output location")
    run, audit, _, hashes = parent()
    chosen = [day for day in run["days"] if args.day is None or day == args.day]
    if not chosen:
        raise ValueError("no approved days selected")
    now = datetime.now(timezone.utc)
    identifier = now.strftime("%Y%m%dT%H%M%SZ") + "-" + uuid4().hex[:10]
    out = OUTPUT / "runs" / identifier
    (out / "noon").mkdir(parents=True, exist_ok=False)
    print(f"RUN {identifier} {out}", flush=True)
    start_hashes = sources()
    state = {"study": "MR002-S01", "run_id": identifier, "source_hashes": hashes, "days": chosen,
             "unassessable_parent_days": [day for day in run["source_unassessable_days"] if day in chosen],
             "source_code_start_commit": git(REPO, "rev-parse", "HEAD"),
             "source_code_sha256": start_hashes, "status": "started", "python": sys.version}
    manifest = out / "replay-manifest.json"
    write_json(manifest, state)
    try:
        calc = Calculator(REPO, out / "java-classes")
        if calc.fingerprints != run["calculator"]["fingerprints"]:
            raise ValueError("production calculator differs from the MR002 calculator")
        state["calculator"] = {"revision": calc.revision, "dependencies": calc.dependency_fingerprints,
                               "fingerprints": calc.fingerprints, "java_version": calc.java_version}
        jobs = [(day, audit["source_files"][day], calc, run["settings"], run["mr001_config"], out) for day in chosen]
        complete = {}
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            for day, result in pool.map(worker, jobs):
                complete[day] = result
                if len(complete) % 20 == 0 or len(complete) == len(jobs):
                    print(f"{len(complete)}/{len(jobs)} noon-only days replayed through {day}", flush=True)
        if sources() != start_hashes or parent()[3] != hashes:
            raise ValueError("replay source code or parent manifests changed during the run")
        state["replay_checks"] = complete
        state["status"] = "completed"
    except BaseException as error:
        state["status"] = "failed"
        state["error"] = str(error)
        raise
    finally:
        state["finished_utc"] = datetime.now(timezone.utc).isoformat()
        write_json(manifest, state)
    print(f"Finished targeted replay {identifier}", flush=True)


if __name__ == "__main__":
    main()
