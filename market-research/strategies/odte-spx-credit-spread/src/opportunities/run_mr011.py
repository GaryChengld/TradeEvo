"""Run MR011 diagnostics on authenticated MR010 artifacts with no pricing or orders."""

from collections import Counter, defaultdict
import csv
import gzip
import io
import json
from math import isclose

from context_signals.source import OUTPUT as MR010, market_inputs
from day_selection.cases import choose, equity_chart, render
from day_selection.context import characteristics, day_records, episode_quality
from day_selection.frequency import METRICS, concentration, references
from day_selection.ledger import (BOOKS, afternoon_rows, archive_index, decompose, partitions, timing_rows,
                                  timing_stats, trade_analysis)
from day_selection.risk import market_tables
from morning.audit import SHARED_RESEARCH, SOURCE, opened_file
from pattern_discovery.sources import decode_gzip
from phase1.pricing import git
from phase1.reporting import write_json
from post_open.source import read_bytes
from run_morning import REPO
from run_mr009 import checked_json, digest, tape
from run_mr010_market import new_run
from signal_experiments.metrics import Blocks
from summarize_morning import csv_rows
from underlying_risk.source import file_blob, fingerprints, git_blob

STUDY = "MR011-day-selection-entry-timing"
OUTPUT = SHARED_RESEARCH / STUDY
REFERENCE = "37f2a19a5398d6fcf03d6284311233bde61948b6"
PREREG = "51d3e1d603cf906ebae07e1270e5424e9b97a941"
SPEC = "market-research/strategies/odte-spx-credit-spread/studies/" + STUDY + "/specification.md"
MARKET = ("20261205T044913Z-d82a2eec7b", "bc16bd2dce7964887f5ad19bcc3ba2b2db15519b5358734747cf1575def81fda")
TRADE = ("20261205T045558Z-7e21838d24", "9f5f78d19fc772875a33008f872909f42a183f3ae9384cd1efd00dde8a7e6be0")
CODE = ("run_mr011.py", "day_selection/__init__.py", "day_selection/ledger.py", "day_selection/frequency.py",
        "day_selection/context.py", "day_selection/risk.py", "day_selection/cases.py", "context_signals/market.py",
        "context_signals/reporting.py", "context_signals/afternoon.py", "context_signals/cases.py",
        "signal_experiments/metrics.py", "feature_analysis/features.py", "market_context/features.py",
        "pattern_discovery/stats.py", "realistic_exit/book_report.py", "feature_analysis/association.py")


def registration():
    if (git(REPO, "symbolic-ref", "--short", "HEAD") != "track-b/initialize-market-research"
            or git(REPO, "merge-base", PREREG, "HEAD") != PREREG
            or git(REPO, "rev-parse", PREREG + "^") != REFERENCE):
        raise ValueError("expected the preregistered branch and exact reference")
    committed = git_blob(PREREG, SPEC)
    if committed != file_blob(SPEC):
        raise ValueError("MR011 specification changed after preregistration")
    return digest(committed)


def archive(root, m, field, name):
    raw = read_bytes(root / name)
    if digest(raw) != m[field][name]:
        raise ValueError(f"authenticated MR010 artifact differs: {name}")
    return raw


def table(root, m, name):
    raw = archive(root, m, "artifact_files", name)
    return list(csv.DictReader(io.StringIO(raw.decode("utf-8"))))


def inputs():
    dates, attest = market_inputs()
    m_root, t_root = (MR010 / "runs" / r[0] for r in (MARKET, TRADE))
    market = checked_json(m_root / "manifest.json", MARKET[1])
    trades = checked_json(t_root / "manifest.json", TRADE[1])
    if (market["status"] != "completed" or trades["status"] != "completed" or market["stage"] != "market_only"
            or trades["stage"] != "chronological" or dates != market["dates"] or dates != trades["dates"]
            or trades["market_manifest_sha256"] != MARKET[1] or trades["market_run"] != MARKET[0]
            or market["study"] != "MR010" or trades["study"] != "MR010"):
        raise ValueError("approved MR010 ancestry or date coverage changed")
    selected = {name: decode_gzip(archive(t_root, trades, "artifact_files", name + ".jsonl.gz"))
                for name in ("trades", "daily-books", "attempts-and-robust-audit", "cells")}
    days = decode_gzip(archive(m_root, market, "outputs_sha256", "market-days.jsonl.gz"))
    if dates != [r["day"] for r in days] or len(selected["cells"]) != trades["cell_rows"]:
        raise ValueError("MR010 artifact coverage mismatch")
    coverage = {"performance": table(t_root, trades, "performance.csv"),
                "identification": table(t_root, trades, "opportunity-identification.csv"),
                "capture": table(t_root, trades, "opportunity-capture.csv"),
                "rank": table(t_root, trades, "first-second-trades.csv")}
    return dates, attest, days, selected, coverage, market["parent_sha256"]


def spot_index(cells, dates, days):
    keys = {r["candidate_id"]: r for r in cells}
    marks = {(d["day"], p["entry"]): p for d in days for p in d["points"]}
    grouped = defaultdict(lambda: defaultdict(dict))
    for row in cells:
        at, day = row["entry"], row["day"]
        point = marks[day, at]
        if any(row[k] != v for k, v in point.items()) or at in grouped[day][row["spread"]]:
            raise ValueError("frozen market feature and outcome joins differ")
        grouped[day][row["spread"]][at] = row
    if (set(grouped) != set(dates) or len(cells) != len(keys) or
            Counter(Counter((r["day"], r["entry"]) for r in cells).values()) != {3: len(marks)}):
        raise ValueError("MR010 Call candidate coverage does not reconcile")
    return keys, grouped


def gamma(day, entry):
    profile = checked_json(opened_file(SOURCE, "daily", day, ".json"), entry["daily_sha256"])
    if profile["data"]["date"] != day or profile["run_id"] != SOURCE.name:
        raise ValueError("MR001 generated Gamma marker date differs")
    return profile.get("gamma_source") or {}


def reconcile(perf, old, ranks):
    prior = {(r["variant"], r["spread"], r["pricing"], int(r["cap"]), r["scope"], r["position"]): r
             for r in old if r["variant"] in BOOKS}
    stats = ("trades", "assessed_trades", "assessed_pnl", "maximum_drawdown", "profit_factor",
             "win_rate", "unresolved_trades", "maximum_consecutive_losses")
    for new in perf:
        k = (new["variant"], new["spread"], new["pricing"], new["cap"], new["scope"], str(new["position"]))
        current = prior[k]
        for field in stats:
            x, y = current[field], new[field]
            if (x == "") != (y is None) or x and not isclose(float(x), y, rel_tol=0, abs_tol=1e-8):
                raise ValueError(f"MR010 archived performance mismatch for {k}: {field}")
    seconds = {(r["variant"], r["spread"], r["pricing"]): r for r in perf if r["cap"] == 2 and r["position"] == 2}
    for row in ranks:
        if row["variant"] in BOOKS:
            k = (row["variant"], row["spread"], row["pricing"])
            if (int(row["second_trades"]) != seconds[k]["trades"] or
                    not isclose(float(row["second_pnl"]), seconds[k]["assessed_pnl"], rel_tol=0, abs_tol=1e-9)):
                raise ValueError("second trade reconciliation failed")
    return len(perf), len(seconds)


def quality(archive_tables, perf):
    raw = [r for r in archive_tables["identification"] if r["variant"] in BOOKS]
    capture = [r for r in archive_tables["capture"] if r["variant"] in BOOKS]
    by_book = {(r["variant"], r["spread"], r["pricing"], str(r["cap"]), r["scope"]): r
               for r in perf if r["position"] == "all"}
    signals = {(r["variant"], r["scope"], r["unit"], r["spread"]): r for r in raw}
    deltas = []
    for (book, scope, unit, spread), r in signals.items():
        if book == "E04":
            b = signals["B", scope, unit, spread]
            x, y = int(r["raw_signals"]), int(b["raw_signals"])
            d1, d2 = int(r["signal_days"]), int(b["signal_days"])
            deltas.append({"scope": scope, "unit": unit, "spread": spread, "e04_raw": x, "b_raw": y,
                           "signal_reduction": 1 - x / y if y else None, "e04_dates": d1, "b_dates": d2,
                           "date_reduction": 1 - d1 / d2 if d2 else None})
    for row in capture:
        key = (row["variant"], row["spread"], row["pricing"], row["cap"], row["scope"])
        p = by_book[key]
        if sum(json.loads(row["loss_reasons"]).values()) != int(row["robust_universe"]):
            raise ValueError("archived capture universe is inconsistent")
        row.update(admissions=p["trades"], assessed_daily_pnl=p["average_daily_pnl"],
                   known_pnl_per_scheduled=p["observed_subtotal_per_scheduled_session"])
    return raw, capture, deltas


class DrawWriter:
    def __init__(self, writer):
        self.writer = writer
        self.writer.write("spread,pricing,reference,draw," + ",".join(METRICS) + "\n")

    def write_matrix(self, spread, price, reference, data):
        for index, row in enumerate(data, 1):
            self.writer.write(f"{spread},{price},{reference},{index}," + ",".join(format(x, ".17g") for x in row) + "\n")


def run():
    spec = registration()
    source = fingerprints(CODE)
    dates, attest, mdays, raw, parent, market_hash = inputs()
    index, trades, attempts = archive_index(raw["daily-books"], raw["trades"], raw["attempts-and-robust-audit"], dates)
    cells, by_day = spot_index(raw["cells"], dates, mdays)
    for group in trades.values():
        for r in group:
            if cells[r["candidate_id"]]["entry"] != r["entry"] or cells[r["candidate_id"]]["short"] != r["short"]:
                raise ValueError("admitted trade and candidate lineage disagrees")
    output = new_run(OUTPUT)
    manifest = output / "manifest.json"
    state = {"study": "MR011", "status": "started", "run_id": output.name, "preregistration": PREREG,
             "specification_sha256": spec, "source_sha256": source, "dates": dates, "reference": REFERENCE,
             "mr010_market": MARKET, "mr010_trade": TRADE, "market_parent_sha256": market_hash,
             "resampling": {"frequency_draws": 20000, "seed": 20261205, "circular_session_block": 5},
             "new_price_calculations": 0, "new_order_simulations": 0}
    write_json(manifest, state)
    print(f"MR011 {output.name}", flush=True)
    try:
        blocks = Blocks(dates)
        partition = list(partitions(dates, index))
        groups, effects = decompose(partition, index, trades, blocks)
        timing = list(timing_rows(partition, trades, attempts, cells))
        episode, formation, stages, episode_members, evolution = [], [], [], {}, []
        for data in mdays:
            day = data["day"]
            es, f, obs, mapping, cs = day_records(data, gamma(day, attest[day]), by_day[day])
            marks = attempts[("B", "d10w10", "baseline", 1, day)]
            if [r["due"] for r in marks] != [x["start"] for x in es]:
                raise ValueError("B episode starts do not reproduce MR010 attempted entries")
            episode.extend(es)
            formation.append(f)
            stages.extend(obs)
            episode_members.update(mapping)
            evolution.extend(cs)
        print(f"Reconciled {len(index)} B/E04 book-days and {len(episode)} raw Consolidation episodes", flush=True)
        perf = list(trade_analysis(trades, dates, episode_members, cells))
        tested, tested_second = reconcile(perf, parent["performance"], parent["rank"])
        dist, early = characteristics(stages, formation, partition, blocks)
        concentrations, curves, stresses = concentration(trades, dates)
        raw_risk, actual_risk, paired_risk = market_tables(cells, trades, timing, dates, blocks)
        qty, capture, reductions = quality(parent, perf)
        freq = output / "frequency-draws.csv.gz"
        with freq.open("wb") as out, gzip.GzipFile(fileobj=out, filename="", mode="wb", mtime=0) as compressed:
            with io.TextIOWrapper(compressed, encoding="utf-8", newline="\n") as stream:
                reference = references(trades, index, dates, blocks, DrawWriter(stream))
        print(f"Generated {sum(r.get('draws', 0) for r in reference)} frozen reference draws", flush=True)
        tables = {"date-decomposition.csv": partition, "decomposition-groups.csv": groups, "decomposition-effects.csv": effects,
                   "timing-effects.csv": list(timing_stats(timing, blocks)), "episode-quality.csv": list(episode_quality(evolution)),
                   "date-characteristics.csv": dist, "early-feature-tests.csv": early, "trade-performance.csv": perf,
                   "profit-concentration.csv": concentrations, "daily-equity.csv": curves, "profit-stresses.csv": stresses,
                   "raw-market-risk.csv": raw_risk, "actual-market-risk.csv": actual_risk, "matched-market-risk.csv": paired_risk,
                   "raw-opportunity-quality.csv": qty, "actual-opportunity-capture.csv": capture, "signal-reduction.csv": reductions,
                   "afternoon-exposure.csv": list(afternoon_rows(trades, dates, partition)), "formation-by-date.csv": formation}
        for name, rows in tables.items():
            csv_rows(output, name, rows)
        for name, payload in (("shared-date-timing", timing), ("episodes", episode), ("episode-cell-evolution", evolution),
                              ("staged-features", stages)):
            tape(output / (name + ".jsonl.gz"), payload)
        write_json(output / "frequency-summary.json", reference)
        figure = output / "cumulative-equity.svg"
        equity_chart(figure, curves)
        cases = list(choose(timing, partition, trades, formation, stages, cells))
        render(output, cases, {r["day"]: r for r in mdays})
        study = next(r for r in effects if (r["spread"], r["pricing"], r["cap"], r["effect"]) ==
                     ("d10w10", "baseline", 1, "day_selection"))
        eligible = (study["known_per_scheduled"] >= 10 and study["ci_low"] > 0 and any(r["passed"] for r in early))
        write_json(output / "diagnostic-verdict.json",
                   {"separate_early_day_suitability_supported": eligible,
                    "passed_early_feature_tests": sum(r["passed"] for r in early), "mr010_verdict_preserved": True})
        if fingerprints(CODE) != source or registration() != spec:
            raise ValueError("MR011 source or design changed during run")
        artifacts = {f.relative_to(output).as_posix(): digest(f.read_bytes()) for f in sorted(output.rglob("*"))
                     if f.is_file() and f != manifest}
        state.update(status="completed", source_slots=sum(len(r["points"]) for r in mdays), cells=len(cells),
                     reconciled_book_days=len(index), reconciled_performance_rows=tested, reconciled_second_trade_rows=tested_second,
                     episodes=len(episode), case_count=sum(r["day"] is not None for r in cases),
                     artifacts=artifacts, table_rows={k: len(v) for k, v in tables.items()})
    except BaseException as error:
        state.update(status="failed", error=str(error))
        raise
    finally:
        write_json(manifest, state)
    return output


if __name__ == "__main__":
    print(run())
