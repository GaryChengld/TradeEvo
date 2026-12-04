"""Execute the preregistered MR005 chronological experiments on approved artifacts."""

import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
from hashlib import sha256
from itertools import product
import json
from uuid import uuid4
from xml.etree import ElementTree

import numpy as np

from pattern_discovery.sources import jsonlines
from pattern_discovery.stats import ROBUST, share
from phase1.data import BAR, clock
from phase1.pricing import git
from phase1.reporting import write_json
from post_open.source import read_bytes
from run_morning import REPO
from summarize_morning import csv_rows
from signal_experiments.engine import book_inputs, orders, simulate, state
from signal_experiments.identification import daily_variant, get_label, pairs_on_origin, signal_day
from signal_experiments.metrics import Blocks, delay_summary, performance_summary, signal_summary
from signal_experiments.source import OUTPUT, PREREG, fingerprints, frozen, prior, stream


def control_id(side, delay):
    return f"T-{side}-{delay}"


def variants_with_controls(config):
    registered = config["variants"]
    mapping = {name: control_id(side, delay) for name, side, _, delay, _ in registered}
    seen = {(side, delay) for _, side, _, delay, _ in registered}
    controls = [[control_id(side, delay), side, "time", delay, False] for side, delay in sorted(seen)]
    return registered + controls, mapping


def as_references(orders_, ticks, patterns, target, delay):
    unknown = {o.due for o in orders_ if o.status == "persistence_unknown"}
    due = {t + delay * BAR for t in ticks if target == "time" or state(patterns[t], target) is not None}
    return due - unknown


def prior_pricing(config, manifest):
    parent = manifest["pricing_config"]
    if [s["id"] for s in parent["spreads"]] != config["spreads"] or [p["id"] for p in parent["policies"]] != config["policies"]:
        raise ValueError("spread or fixed policy differs from the preregistration")
    if not set(config["clocks"]).issubset(map(str, manifest["delays"])):
        raise ValueError("missing registered pricing clock")
    return {item["id"]: item["round_trip_cost"] for item in parent["scenarios"]}, parent["contract_multiplier"]


def day_variants(date, profile, rows, indexed, feature_data, zones, config, variants, cost, mult):
    start, core, stop, deadline = map(clock, (config["start"], config["core_end"], config["end"], config["deadline"]))
    scopes = (("primary", stop), ("core", core))
    ticks = sorted(feature_data)
    labels = {t: f["pattern"] for t, f in feature_data.items()}
    clock_ticks = [r["at"] for r in profile["observations"].values() if start <= r["at"] < deadline]
    by_book = defaultdict(dict)
    for (t, side, spread, policy), row in indexed.items():
        by_book[side, spread, policy][t] = row
    tests = []
    tape_by_book = {}
    rows_by_cid = {r["candidate_id"]: r for r in rows}
    for (side, spread, policy), index in by_book.items():
        for time, price in product(config["clocks"], config["pricing"]):
            tape_by_book[side, spread, policy, time, price] = book_inputs(index, time, price, start, stop, deadline)
    dailies, trades, attempts, raw_signals, comparisons, trend = [], [], [], [], [], []
    for name, side, target, delay, persistence in variants:
        raw = orders(ticks, labels, target, delay, persistence, episode=False, end=stop)
        episodes = orders(ticks, labels, target, delay, persistence, episode=True, end=stop)
        episode_origins = {o.origin for o in episodes}
        known = as_references(raw, ticks, labels, target, delay)
        for o in raw:
            aligned = None
            if target == "continuation":
                aligned = "aligned" if feature_data[o.origin]["prior_trend_25m_bp"] > 0 else "opposed"
                for time in config["clocks"]:
                    for spread, policy in product(config["spreads"], config["policies"]):
                        row = indexed.get((o.due, side, spread, policy))
                        trend.append({"day": date, "clock": time, "spread": spread, "policy": policy,
                                      "scope": "core" if o.due < core else "primary_remainder",
                                      "alignment": aligned, "origin": o.origin, "episode": o.origin in episode_origins,
                                      "label": get_label(row, time) if row else None})
            raw_signals.append({"day": date, "variant": name, "side": side, "pattern": labels[o.origin],
                                "origin": o.origin, "execution": o.due, "status": o.status,
                                "episode": o.origin in episode_origins, "alignment": aligned})
        if name.startswith("E04"):
            comparisons.extend(pairs_on_origin(date, name, side, raw, episodes, target, indexed, config))
        for time in config["clocks"]:
            for scope, boundary in scopes:
                tests.extend(signal_day(rows, raw, known, zones, date, name, side, time, scope, start, boundary))
        for spread, policy, time, price, cap in product(config["spreads"], config["policies"],
                                                        config["clocks"], config["pricing"], config["caps"]):
            parts = (side, spread, policy, time, price)
            quotes, tape = tape_by_book[parts]
            meta = {"variant": name, "side": side, "spread": spread, "policy": policy,
                    "clock": time, "pricing": price, "cap": cap}
            orders_out, book = simulate(episodes, quotes, tape, clock_ticks, cap, cost[price],
                                        start=start, end=stop, deadline=deadline, multiplier=mult)
            if name == "E03":
                kinds = {r["origin"]: r["alignment"] for r in raw_signals if r["variant"] == name}
                for r in book:
                    r["alignment"] = kinds[r["origin"]]
            for r in book:
                r["retrospective_class"] = get_label(rows_by_cid[r["candidate_id"]], time)
            trades.extend({"day": date, **meta, **r} for r in book)
            attempts.extend({"day": date, **meta, **r} for r in orders_out)
            for scope, boundary in scopes:
                day = daily_variant(date, meta, book, by_book[side, spread, policy].values(), zones, boundary)
                applicable = [a for a in orders_out if scope == "primary" or a["due"] < boundary]
                day["attempt_decisions"] = dict(Counter(a["decision"] for a in applicable))
                day["attempts_with_eligible_entry_mark"] = sum(a["executable_mark"] for a in applicable)
                dailies.append({"scope": scope, **day})
    market = [[r["at"], r["candle"]["spx"]] for r in profile["observations"].values()
              if r["at"] < deadline and r["candle"]]
    return tests, dailies, trades, attempts, raw_signals, comparisons, trend, market


def align_summary(items):
    groups = defaultdict(list)
    for row in items:
        for scope in ("primary", row["scope"]):
            groups[row["clock"], row["alignment"], scope].append(row)
    return [{"clock": clock_, "alignment": align, "scope": scope, "cells": len(rows),
             "directional_timestamps": len({(r["day"], r["origin"]) for r in rows}),
             "dates": len({r["day"] for r in rows}),
             "assessable": sum(r["label"] is not None for r in rows),
             "robust": sum(r["label"] in ROBUST for r in rows),
             "robust_rate": share(sum(r["label"] in ROBUST for r in rows), sum(r["label"] is not None for r in rows))}
            for (clock_, align, scope), rows in groups.items()]


def run(days_requested):
    cfg, spec_hashes = frozen()
    root, parent, audit, zones, archive, provenance = prior(cfg)
    start_sources = fingerprints()
    dates = parent["days"] if not days_requested else sorted(set(days_requested))
    if not set(dates).issubset(parent["days"]):
        raise ValueError("requested date is outside the opened scope")
    if OUTPUT.resolve() != OUTPUT:
        raise ValueError("unexpected output location")
    zones_by_date = defaultdict(list)
    for z in zones:
        if z["stable"] and z["scope"] == "primary":
            zones_by_date[z["date"]].append(z)
    now = datetime.now(timezone.utc)
    ident = now.strftime("%Y%m%dT%H%M%SZ") + "-" + uuid4().hex[:10]
    out = OUTPUT / "runs" / ident
    out.mkdir(parents=True)
    m = {"status": "started", "study": "MR005", "run_id": ident, "preregistration_commit": PREREG,
         "execution_git_head": git(REPO, "rev-parse", "HEAD"), "days": dates, "config": cfg,
         "pre_registration_sha256": spec_hashes, "source_sha256": start_sources, "parent_sha256": provenance,
         "created_utc": now.isoformat(), "numpy": np.__version__,
         "calculator": parent["calculator"], "smoke": bool(days_requested)}
    manifest = out / "manifest.json"
    write_json(manifest, m)
    print(f"MR005 {ident} {out}", flush=True)
    try:
        cli_variants, controls = variants_with_controls(cfg)
        costs, mult = prior_pricing(cfg, parent)
        tables = [[], [], [], [], [], [], []]
        markets = {}
        for date, profile, rows, index, patterns in stream(root, parent, audit, archive, cfg, dates):
            result = day_variants(date, profile, rows, index, patterns, zones_by_date[date], cfg, cli_variants, costs, mult)
            for target, data in zip(tables, result[:-1]):
                target.extend(data)
            markets[date] = result[-1]
            if len(markets) % 30 == 0 or len(markets) == len(dates):
                print(f"{len(markets)}/{len(dates)} approved days walked chronologically", flush=True)
        signal, daily, trades, attempts, raw, common, trend = tables
        blocks = Blocks(dates)
        stats = signal_summary(signal, blocks)
        books = performance_summary(daily, trades, controls, blocks, clock(cfg["core_end"]))
        delays = delay_summary(common)
        from signal_experiments.decisions import decide
        verdict = decide(stats, books, signal, cfg, blocks)
        exported = (
            ("signal-identification", stats), ("book-performance", books), ("delayed-common-origins", delays),
            ("continuation-direction", align_summary(trend)),
        )
        for name, records in exported:
            csv_rows(out, name + ".csv", records)
        write_json(out / "decisions.json", verdict)
        for name, records in zip(("signal-days", "book-days", "trade-ledger", "attempt-ledger",
                                  "raw-alerts", "common-origin-cells", "continuation-alignment-cells"), tables):
            jsonlines(out / (name + ".jsonl.gz"), records)
        from signal_experiments.charts import gallery
        chart_path = out / "charts"
        chart_path.mkdir()
        cases = gallery(chart_path, stats, books, daily, trades, raw, markets, cfg)
        write_json(out / "case-studies.json", cases)
        charts = list(chart_path.glob("*.svg"))
        for figure in charts:
            ElementTree.parse(figure)
        if start_sources != fingerprints() or frozen()[1] != spec_hashes or prior(cfg)[-1] != provenance:
            raise ValueError("approved input or code changed during run")
        m.update(status="completed", books=len(books), signal_summary_rows=len(stats), charts=len(charts),
                 trade_records=len(trades), attempts=len(attempts),
                 files_sha256={p.relative_to(out).as_posix(): sha256(read_bytes(p)).hexdigest()
                               for p in out.rglob("*") if p.is_file() and p != manifest})
    except BaseException as e:
        m.update(status="failed", error=str(e))
        raise
    finally:
        m["finished_utc"] = datetime.now(timezone.utc).isoformat()
        write_json(manifest, m)
    print(f"Completed {ident} ({m['books']} book/scope summaries and {m['charts']} charts)", flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--day", action="append")
    run(p.parse_args().day)
