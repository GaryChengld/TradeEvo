"""Replay MR006 friction components over approved generated days."""

import argparse
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone
from hashlib import sha256
from uuid import uuid4

from pattern_discovery.sources import jsonlines
from phase1.pricing import Calculator, git
from phase1.reporting import write_json
from run_morning import REPO
from signal_experiments.source import stream
from formation_diagnosis.friction import diagnose_day
from formation_diagnosis.source import MR005, OUTPUT, REFERENCE, artifact, fingerprints, group_dates, previous

SOURCES = ("source.py", "friction.py")


def worker(job):
    date, profile, rows, features, cfg, pricing, calculator, archived, path = job
    book_index = defaultdict(list)
    for row in archived:
        if not row["variant"].startswith("T-"):
            key = tuple(row[k] for k in ("variant", "spread", "policy", "clock", "cap", "pricing"))
            book_index[key].append(row)
    books, trades, fixed, curves, requests = diagnose_day(date, profile, rows, features, cfg, pricing, calculator,
                                                         book_index)
    records = {"books": books, "trades": trades, "fixed": fixed, "curves": curves}
    target = path / (date + ".jsonl.gz")
    jsonlines(target, [records])
    return date, {"sha256": sha256(target.read_bytes()).hexdigest(), "requests": requests,
                  "portfolio_days": len(books), "trades": len(trades), "fixed": len(fixed)}


def run(chosen, workers):
    cfg, root, parent, audit, _, archive, mr005 = previous()
    if git(REPO, "merge-base", REFERENCE, "HEAD") != REFERENCE or OUTPUT.resolve() != OUTPUT:
        raise ValueError("expected the Track B reference and the approved output path")
    dates = sorted(set(chosen)) if chosen else parent["days"]
    if not set(dates).issubset(parent["days"]):
        raise ValueError("requested outside opened archive")
    archived = group_dates(artifact(mr005, "trade-ledger.jsonl.gz"))
    now = datetime.now(timezone.utc)
    ident = now.strftime("%Y%m%dT%H%M%SZ") + "-" + uuid4().hex[:10]
    out = OUTPUT / "runs" / ident
    data = out / "friction-days"
    data.mkdir(parents=True)
    source = fingerprints(__file__, SOURCES)
    state = {"stage": "friction", "status": "started", "run_id": ident, "dates": dates,
             "reference": REFERENCE, "mr005": MR005.name, "parent_manifest_hash": sha256(
                 (MR005 / "manifest.json").read_bytes()).hexdigest(), "source_sha256": source,
             "created_utc": now.isoformat()}
    path = out / "friction-manifest.json"
    write_json(path, state)
    print(f"MR006 friction {ident} {out}", flush=True)
    try:
        calc = Calculator(REPO, out / "java-classes")
        if calc.fingerprints != parent["calculator"]["fingerprints"]:
            raise ValueError("production pricer no longer matches the approved finish")
        state["calculator"] = {"revision": calc.revision, "fingerprints": calc.fingerprints,
                               "java": calc.java_version, "dependencies": calc.dependency_fingerprints}
        jobs = ((date, profile, rows, feats, cfg, parent["pricing_config"], calc, archived[date], data)
                for date, profile, rows, _, feats in stream(root, parent, audit, archive, cfg, dates))
        stored = {}
        with ProcessPoolExecutor(max_workers=workers) as executor:
            for day, record in executor.map(worker, jobs):
                stored[day] = record
                if len(stored) % 20 == 0 or len(stored) == len(dates):
                    print(f"{len(stored)}/{len(dates)} opened dates repriced and reconciled", flush=True)
        if source != fingerprints(__file__, SOURCES):
            raise ValueError("friction execution source changed during the run")
        state.update(status="completed", files=stored)
    except BaseException as exc:
        state.update(status="failed", error=str(exc))
        raise
    finally:
        write_json(path, state)
    print(f"Completed MR006 friction {ident}", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--day", action="append")
    parser.add_argument("--workers", type=int, default=5, choices=range(1, 9))
    args = parser.parse_args()
    run(args.day, args.workers)
