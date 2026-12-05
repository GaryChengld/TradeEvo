"""Run the frozen MR009 market context analysis on authorized generated archives."""

from collections import Counter, defaultdict
from datetime import datetime, timezone
import gzip
from hashlib import sha256
import io
import json
from pathlib import Path
import platform
from uuid import uuid4

import numpy
import scipy

from feature_analysis.association import BLOCK, N_RESAMPLES, SEED, quantiles
from market_context.analysis import (CASES, HORIZONS, POLICY, Contrasts, coverage, gamma_paths, headline,
                                     link_options, market_outcomes, market_tables, option_tables, spread_tables)
from market_context.features import CORE, END, START, point
from morning.audit import SHARED_RESEARCH, SOURCE, opened_file, source_manifest
from pattern_discovery.pricing_clock import market_grid
from pattern_discovery.sources import decode_gzip
from phase1.data import BAR
from phase1.pricing import git
from phase1.reporting import json_text, write_json
from post_open.source import MR002, read_bytes
from realistic_exit.book_report import payoff
from realistic_exit.source import OUTPUT as POLICY_ROOT
from summarize_morning import csv_rows
from underlying_risk.books import BOOK, ordered
from underlying_risk.source import git_blob, file_blob, fingerprints
from run_morning import REPO

STUDY = "MR009-market-context"
REFERENCE = "7c3c59a82c5a151b0d0302e5a52afe75596db837"
PREREG = "8302701f94ac3e27202decd6e47efd9dfff8c26c"
SPEC = f"market-research/strategies/odte-spx-credit-spread/studies/{STUDY}/specification.md"
OUTPUT = SHARED_RESEARCH / STUDY
POLICY_RUN = "20261205T011816Z-99d81cf6b6"
MANIFEST_HASHES = {"mr001": "6491eb354e241985b325a95670c94a7c597dd47ace8b393f2c72d521bb668a6a",
                   "mr002": "ddbf9035e3d48aef0f5ac42c8a21dae6509f8fa4ba06a003eb8cbaa91b3925b9",
                   "mr006_s01": "514e3445f22141fb48e20cccd2410c1dae444eef07286ff2fea9ae9d67eec481"}
CODE = ("run_mr009.py", "market_context/__init__.py", "market_context/features.py", "market_context/analysis.py",
        "feature_analysis/association.py", "feature_analysis/features.py", "feature_analysis/inputs.py",
        "formation_diagnosis/structure.py", "pattern_discovery/stats.py", "pattern_discovery/market.py",
        "pattern_discovery/pricing_clock.py", "phase1/data.py", "phase1/reporting.py", "morning/audit.py",
        "realistic_exit/book_report.py", "underlying_risk/books.py")


def digest(blob):
    return sha256(blob).hexdigest()


def frozen():
    if (git(REPO, "symbolic-ref", "--short", "HEAD") != "track-b/initialize-market-research"
            or git(REPO, "merge-base", PREREG, "HEAD") != PREREG):
        raise ValueError("MR009 requires its preregistered branch")
    registered = git_blob(PREREG, SPEC)
    if registered != file_blob(SPEC):
        raise ValueError("the MR009 specification differs from its frozen commit")
    return digest(registered)


def checked_json(path, expected):
    raw = read_bytes(path)
    if digest(raw) != expected:
        raise ValueError(f"parent artifact fingerprint differs: {path}")
    return json.loads(raw)


def parent_data():
    _, dates, source_hash = source_manifest(SOURCE)
    if source_hash != MANIFEST_HASHES["mr001"]:
        raise ValueError("MR001 source manifest changed")
    audit = checked_json(MR002 / "timestamp-audit.json", MANIFEST_HASHES["mr002"])
    if (audit["status"] != "passed" or audit["source_manifest_sha256"] != source_hash
            or sorted(audit["source_files"]) != dates or len(dates) != 148
            or dates[0] != "2026-04-01" or dates[-1] != "2026-11-24"):
        raise ValueError("approved date set differs from the timing audit")
    policy_folder = POLICY_ROOT / "runs" / POLICY_RUN
    policy = checked_json(policy_folder / "replay-manifest.json", MANIFEST_HASHES["mr006_s01"])
    if (policy["status"] != "completed" or policy["study"] != "MR006-S01" or policy["run_id"] != POLICY_RUN
            or policy["opened_dates"] != dates or sorted(policy["dates"]) != dates):
        raise ValueError("Policy D source manifest differs from the approved opened archive")
    return dates, audit["source_files"], policy_folder, policy


def inputs(day, profile_attestation, option_folder, option_attestation):
    profile = checked_json(opened_file(SOURCE, "daily", day, ".json"), profile_attestation["daily_sha256"])
    if profile["data"]["date"] != day or profile["run_id"] != SOURCE.name:
        raise ValueError(f"generated profile lineage differs for {day}")
    raw = read_bytes(opened_file(option_folder, "replay-days", day, ".jsonl.gz"))
    if digest(raw) != option_attestation["sha256"]:
        raise ValueError(f"Policy D replay fingerprint differs for {day}")
    archive, = decode_gzip(raw)
    if any(len(archive[key]) != option_attestation[key] for key in ("candidates", "trade_records")):
        raise ValueError(f"Policy D replay row counts differ for {day}")
    return profile, archive


def from_profile(day, profile):
    grid = market_grid(profile["observations"])
    gamma = profile.get("gamma_source") or {}
    selected = [(nominal, row) for nominal, row in sorted(grid.items()) if START <= row["at"] < END]
    if [t for t, _ in selected] != list(range(START, END, BAR)):
        raise ValueError(f"unexpected primary decision schedule for {day}")
    points = [point(grid, nominal, row, gamma, day) for nominal, row in selected]
    paths = {(day, r["entry"]): market_outcomes(grid, r) for r in points}
    return points, paths


def book_key(row):
    return tuple(row[k] for k in BOOK)


def books_for_day(day, archive, options, points):
    meta = {book_key(row) for row in archive["book_days"]
            if row["policy_key"] == "D" and row["clock"] == "0" and row["scope"] == "primary"}
    source = (r for r in archive["trade_records"] if r["policy_key"] == "D" and r["clock"] == "0")
    for item, number in ordered(source):
        row = options[item["entry"], item["side"], item["spread"]]
        if (item["day"] != day or row["candidate_id"] != item["candidate_id"] or book_key(item) not in meta
                or any(item[key] != row[key] for key in ("short", "long"))
                or (item["resolved"] and item["outcome"]["exit_second"] > item["risk"]["liquidation_proxy"])):
            raise ValueError("archived chronological trade lineage differs from Policy D cells")
        yield {**{k: item[k] for k in ("day", "entry", "candidate_id", *BOOK, "resolved", "outcome")},
               "position": number, "context": points[day, item["entry"]]["flags"][item["side"]]}


def collapse_books(trades, dates, all_books):
    by_book = defaultdict(list)
    for row in trades:
        by_book[book_key(row)].append(row)
    for key in sorted(all_books):
        rows = by_book[key]
        for unit in ("all", "first", "second") if key[-1] == 2 else ("all", "first"):
            sample = rows if unit == "all" else [r for r in rows if r["position"] == (1 if unit == "first" else 2)]
            assessed = [r for r in sample if r["resolved"]]
            payouts = [r["outcome"]["net_pnl_dollars"] for r in assessed]
            active = {r["day"] for r in sample}
            unresolved = {r["day"] for r in sample if not r["resolved"]}
            observed = defaultdict(float)
            for record, payout in zip(assessed, payouts, strict=True):
                observed[record["day"]] += payout
            yield {**dict(zip(BOOK, key, strict=True)), "position": unit, "scheduled_days": len(dates),
                   "active_days": len(active), "zero_trade_days": len(dates) - len(active), "trades": len(sample),
                   "unresolved": len(sample) - len(payouts), "unresolved_days": len(unresolved),
                   "day_pnl": quantiles([observed[d] for d in dates if d not in unresolved]),
                   "exit_reasons": dict(Counter(r["outcome"]["reason"] for r in assessed)), **payoff(payouts),
                   "context_status": {name: dict(Counter(r["context"][name] for r in sample))
                                      for name in ("add_agreement", "tick_persistent", "vix_contraction",
                                                   "gamma_flip", "combined", "combined_gamma")}}


def population_summary(rows):
    return {side: {**dict(Counter(r["outcomes"]["class"] for r in rows if r["side"] == side)),
                   **{case: {"assessed": sum(r["outcomes"][case]["assessable"] for r in rows if r["side"] == side),
                             **{metric: sum(r["outcomes"][case][metric] == 1 for r in rows if r["side"] == side)
                                for metric in ("favorable", "losing", "stop")},
                             "valid_exits": sum(r["outcomes"][case]["valid_exit"] for r in rows if r["side"] == side)}
                      for case in CASES},
                   "paired": sum(r["outcomes"]["paired"] for r in rows if r["side"] == side)}
            for side in ("PUT", "CALL")}


def tape(path, rows):
    with path.open("wb") as stream, gzip.GzipFile(fileobj=stream, filename="", mode="wb", mtime=0) as zipped:
        with io.TextIOWrapper(zipped, encoding="utf-8", newline="\n") as out:
            for row in rows:
                out.write(json_text(row) + "\n")


def run():
    registration = frozen()
    source = fingerprints(CODE)
    dates, profiles, parent, archive = parent_data()
    if OUTPUT.resolve() != OUTPUT:
        raise ValueError("unexpected output root")
    now = datetime.now(timezone.utc)
    run_id = f"{now:%Y%m%dT%H%M%SZ}-{uuid4().hex[:10]}"
    output = OUTPUT / "runs" / run_id
    if output.resolve() != output:
        raise ValueError("unexpected output destination")
    output.mkdir(parents=True, exist_ok=False)
    state = {"status": "started", "study": STUDY, "run_id": run_id, "reference": REFERENCE,
             "preregistration": PREREG, "specification_sha256": registration, "source_sha256": source,
             "dates": dates, "parent_runs": {"mr001": SOURCE.name, "mr002": MR002.name, "mr006_s01": POLICY_RUN},
             "parent_sha256": MANIFEST_HASHES, "archived_calculator": archive["calculator"],
             "python": platform.python_version(), "numpy": numpy.__version__, "scipy": scipy.__version__,
             "resampling": {"seed": SEED, "block_sessions": BLOCK, "resamples": N_RESAMPLES},
             "time_model": "archived_label_available_at_decision_unverified_receipt", "policy": POLICY}
    manifest = output / "manifest.json"
    write_json(manifest, state)
    print(f"MR009 {run_id}", flush=True)
    try:
        point_map, all_paths, all_cells, trades = {}, {}, [], []
        all_books = set()
        for n, day in enumerate(dates, 1):
            profile, daily = inputs(day, profiles[day], parent, archive["dates"][day])
            points, paths = from_profile(day, profile)
            point_map.update({(day, r["entry"]): r for r in points})
            all_paths.update(paths)
            cells = link_options(day, points, daily["candidates"])
            all_cells.extend(cells.values())
            trades.extend(books_for_day(day, daily, cells, point_map))
            all_books.update(book_key(r) for r in daily["book_days"]
                             if r["policy_key"] == "D" and r["clock"] == "0" and r["scope"] == "primary")
            if n % 25 == 0 or n == len(dates):
                print(f"Verified {n}/{len(dates)} opened sessions", flush=True)
        points = list(point_map.values())
        contrasts = Contrasts(dates)
        market = list(market_tables(points, all_paths, contrasts))
        print(f"Computed {len(market)} observed SPX comparison rows", flush=True)
        options = list(option_tables(point_map, all_cells, contrasts))
        print(f"Computed {len(options)} modeled option comparison rows", flush=True)
        reports = {"market-comparisons.csv": market, "option-comparisons.csv": options,
                   "headline-family.csv": headline(market, options),
                   "spread-comparisons.csv": list(spread_tables(point_map, all_cells, contrasts)),
                   "feature-and-population-coverage.csv": list(coverage(points, all_cells)),
                   "gamma-level-paths.csv": list(gamma_paths(points, all_paths)),
                   "archived-books.csv": list(collapse_books(trades, dates, all_books))}
        for filename, rows in reports.items():
            csv_rows(output, filename, rows)
        tape(output / "entry-features.jsonl.gz", points)
        tape(output / "observed-spx-paths.jsonl.gz",
             ({"day": d, "entry": t, "paths": info} for (d, t), info in all_paths.items()))
        tape(output / "policy-d-cells.jsonl.gz", all_cells)
        tape(output / "archived-positions-with-context.jsonl.gz", trades)
        summary = {"sessions": len(dates), "timestamps": len(points), "core_timestamps": sum(r["entry"] < CORE for r in points),
                   "market_path_counts": {h: sum(h in row for row in all_paths.values()) for h in HORIZONS},
                   "opening_range_counts": dict(Counter("incomplete" if r["market"]["or_region"] == "incomplete" else "complete" for r in points)),
                   "cells": len(all_cells), "policy_d": population_summary(all_cells),
                   "books": len(all_books), "positions": len(trades), "table_rows": {k: len(v) for k, v in reports.items()}}
        write_json(output / "summary.json", summary)
        if fingerprints(CODE) != source or frozen() != registration:
            raise ValueError("the code or preregistration changed during execution")
        state.update(status="completed", counts=summary,
                     outputs_sha256={p.name: digest(p.read_bytes()) for p in sorted(output.iterdir()) if p != manifest})
    except BaseException as error:
        state.update(status="failed", error=str(error))
        raise
    finally:
        write_json(manifest, state)
    return output


if __name__ == "__main__":
    print(run())
