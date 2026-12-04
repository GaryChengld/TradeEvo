"""Audit MR001 generated inputs and write a new reproducible morning replay run."""

import argparse
from concurrent.futures import ProcessPoolExecutor
from datetime import date, datetime, timezone
import gzip
from hashlib import sha256
import io
import json
from pathlib import Path
import subprocess
import sys
from uuid import uuid4

from morning.audit import OUTPUT, SOURCE, audit, inputs, source_manifest
from morning.replay import daily_replay
from phase1.pricing import Calculator, git
from phase1.reporting import json_text, write_json

STRATEGY = Path(__file__).resolve().parents[2]
REPO = STRATEGY.parents[2]
CONFIG = STRATEGY / "config" / "morning-opportunities.json"


def write_replays(path, rows):
    with path.open("xb") as stream, gzip.GzipFile(fileobj=stream, mode="wb", mtime=0, filename="", compresslevel=3) as zipped:
        with io.TextIOWrapper(zipped, encoding="utf-8", newline="\n") as output:
            for row in rows:
                cases = row["cases"]
                aliases = {}
                for first, second in (("A", "E"), ("C", "D")):
                    if first in cases and second in cases and cases[first] == cases[second]:
                        aliases[first] = second
                        del cases[first]
                row["case_aliases"] = aliases
                output.write(json_text(row) + "\n")


def source_code():
    phase = Path(__file__).parent
    names = [CONFIG, Path(__file__),
             *(phase / "morning" / name for name in ("__init__.py", "audit.py", "replay.py"))] + sorted(
        p for p in (phase / "phase1").iterdir() if p.suffix in (".py", ".java"))
    return {p.relative_to(REPO).as_posix(): sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest() for p in names}


def worker(task):
    day, calculator, settings, price_config, approved_hashes, out = task
    profile, candid, hashes = inputs(SOURCE, day)
    if hashes != approved_hashes:
        raise ValueError(f"generated source changed after timestamp audit: {day}")
    rows, checks = daily_replay(profile, candid, calculator, settings, price_config)
    write_replays(out / "replays" / f"{day}.jsonl.gz", rows)
    return day, len(rows), checks


def options():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", type=date.fromisoformat)
    parser.add_argument("--end", type=date.fromisoformat)
    parser.add_argument("--workers", type=int, default=3)
    result = parser.parse_args()
    if result.workers < 1 or (result.start and result.end and result.start > result.end):
        parser.error("positive worker count and ordered dates required")
    return result


def execute(args):
    if OUTPUT.resolve() != OUTPUT:
        raise ValueError("unexpected external output root")
    source, all_days, manifest_digest = source_manifest(SOURCE)
    days = [day for day in all_days if (args.start is None or date.fromisoformat(day) >= args.start)
            and (args.end is None or date.fromisoformat(day) <= args.end)]
    if not days:
        raise ValueError("no opened days in requested range")
    settings = json.loads(CONFIG.read_bytes())
    now = datetime.now(timezone.utc)
    run_id = now.strftime("%Y%m%dT%H%M%SZ") + "-" + uuid4().hex[:10]
    out = OUTPUT / "runs" / run_id
    out.mkdir(parents=True)
    (out / "replays").mkdir()
    print(f"RUN {run_id} {out}", flush=True)
    manifest_path = out / "manifest.json"
    log_path = out / "run.log"

    def log(value):
        print(value, flush=True)
        with log_path.open("a", encoding="utf-8") as stream:
            stream.write(value + "\n")

    code = source_code()
    manifest = {
        "run_id": run_id, "status": "started", "mode": "descriptive retrospective", "started_utc": now.isoformat(),
        "settings": settings, "mr001_config": source["config"], "source_code_start_commit": git(REPO, "rev-parse", "HEAD"),
        "source_sha256": code, "python": sys.version, "source_run": source["run_id"],
        "source_scope": source["scope"], "days": days,
        "source_unassessable_days": sorted(set(days) & source["excluded_sessions"].keys()),
        "audit_scope": all_days,
    }
    write_json(manifest_path, manifest)
    try:
        timing = audit(SOURCE, source, all_days, manifest_digest)
        write_json(out / "timestamp-audit.json", timing)
        log(f"Timestamp audit passed for {len(all_days)} opened profiles and {timing['checks']['candidates']} candidate records")
        calculator = Calculator(REPO, out / "java-classes")
        if calculator.fingerprints != source["calculator"]["source_sha256"]:
            raise ValueError("production calculator differs from MR001's calculator")
        manifest["calculator"] = {"revision": calculator.revision, "fingerprints": calculator.fingerprints,
                                  "java_version": calculator.java_version,
                                  "dependency_fingerprints": calculator.dependency_fingerprints}
        tasks = [(day, calculator, settings, source["config"], timing["source_files"][day], out) for day in days]
        checks = {}
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            for day, count, result in pool.map(worker, tasks):
                checks[day] = {"scheduled_candidates": count, **result}
                if len(checks) % 10 == 0 or len(checks) == len(tasks):
                    log(f"{len(checks)}/{len(tasks)} days replayed through {day}")
        if source_code() != code:
            raise ValueError("replay source changed during processing")
        manifest["replay_checks"] = checks
        manifest["status"] = "replay_complete"
    except BaseException as error:
        manifest["status"] = "failed"
        manifest["error"] = str(error)
        raise
    finally:
        manifest["finished_utc"] = datetime.now(timezone.utc).isoformat()
        write_json(manifest_path, manifest)
    log(f"Replay finished: {run_id}")
    return run_id


if __name__ == "__main__":
    execute(options())
