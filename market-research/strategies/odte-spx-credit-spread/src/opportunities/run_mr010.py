"""Run frozen MR010 chronological variants after authenticating the market-only freeze."""

from collections import Counter, defaultdict
import csv
import json
from statistics import mean

from context_signals.afternoon import missing_risk
from context_signals.cases import capture_cases, render
from context_signals.market import SCOPES, VARIANTS
from context_signals.replay import book_key, crosscheck_mr007, option_day
from context_signals.reporting import (PRIMARY_SPREAD, comparisons, conditioned, identification, rank_comparisons,
                                       strike_paths, summaries, verdicts)
from context_signals.source import OUTPUT, PREREG, REFERENCE, digest, fingerprints, frozen_market
from morning.audit import opened_file
from pattern_discovery.sources import decode_gzip
from phase1.pricing import Calculator
from phase1.reporting import write_json
from post_open.source import read_bytes
from run_morning import REPO
from run_mr009 import MANIFEST_HASHES, POLICY_RUN, checked_json, parent_data, tape
from run_mr010_market import new_run
from signal_experiments.metrics import Blocks
from summarize_morning import csv_rows
from underlying_risk.source import OUTPUT as MR007, git_blob

SEVEN_ID = "20261205T014844Z-3e4409a56b"
SEVEN_HASH = "05bba48a81c1c64484c786f938c4d2963dad1b2c25329b841853a6f5192d4480"
CONFIG = "market-research/strategies/odte-spx-credit-spread/config/phase-01.json"
CODE = ("run_mr010.py", "context_signals/afternoon.py", "context_signals/cases.py", "context_signals/replay.py",
        "context_signals/reporting.py", "market_context/analysis.py", "pattern_discovery/pricing_clock.py",
        "realistic_exit/book_report.py", "realistic_exit/replay.py", "realistic_exit/valuation.py",
        "realistic_exit/policy.py", "signal_experiments/engine.py", "signal_experiments/metrics.py",
        "phase1/pricing.py", "phase1/PricingBridge.java")


def option_archive(folder, day, attestation):
    data = read_bytes(opened_file(folder, "replay-days", day, ".jsonl.gz"))
    if digest(data) != attestation["sha256"]:
        raise ValueError(f"Policy D archive fingerprint differs for {day}")
    record, = decode_gzip(data)
    for metric in ("candidates", "trade_records"):
        if len(record[metric]) != attestation[metric]:
            raise ValueError(f"Policy D archive row count differs for {day}: {metric}")
    return record


def mr007_reference(parent_hash, days):
    root = MR007 / "runs" / SEVEN_ID
    archive = checked_json(root / "manifest.json", SEVEN_HASH)
    if (archive["status"] != "completed" or archive["stage"] != "option_join" or archive["dates"] != days
            or archive["parent_run"] != POLICY_RUN or archive["parent_manifest_sha256"] != parent_hash):
        raise ValueError("MR007 reference data lineage differs")
    ledger = "chronological-ledger.jsonl.gz"
    raw = read_bytes(root / ledger)
    if digest(raw) != archive["outputs_sha256"][ledger]:
        raise ValueError("MR007 reference ledger fingerprint differs")
    return decode_gzip(raw)


def pricing_assumptions():
    blob = git_blob(REFERENCE, CONFIG)
    cfg = json.loads(blob)
    permitted = {"baseline", "conservative"}
    cases = {r["id"]: r for r in cfg["scenarios"] if r["id"] in permitted}
    if set(cases) != permitted or cfg["contract_multiplier"] != 100:
        raise ValueError("unexpected frozen pricing scenarios")
    return cfg, {**cases, "multiplier": cfg["contract_multiplier"]}, digest(blob)


def read_market(folder):
    days = decode_gzip(read_bytes(folder / "market-days.jsonl.gz"))
    with (folder / "market-risk.csv").open(encoding="utf-8", newline="") as stream:
        primary = [{"variant": row["variant"], "scope": row["scope"], "horizon": row["horizon"],
                    "metric": row["metric"], "exposed": json.loads(row["exposed"]),
                    "signal_timestamps": int(row["signal_timestamps"])}
                   for row in csv.DictReader(stream) if row["scope"] == "primary" and row["horizon"] == "30"
                   and row["metric"] == "adverse_bp"]
    return days, primary


def price_sensitivity(rows, trades):
    by_book = defaultdict(dict)
    for r in rows:
        if r["scope"] == "primary" and r["position"] == "all":
            by_book[r["variant"], r["spread"], r["cap"]][r["pricing"]] = r
    picked = defaultdict(set)
    for row in trades:
        picked[book_key(row)].add(row["candidate_id"])
    changes = ("win_rate", "expectancy", "profit_factor", "trades", "stop_frequency", "maximum_drawdown", "assessed_pnl")
    for (name, spread, cap), scenarios in by_book.items():
        a, b = scenarios["baseline"], scenarios["conservative"]
        base, stress = (picked[name, spread, case, cap] for case in ("baseline", "conservative"))
        yield {"variant": name, "spread": spread, "cap": cap, "shared_admissions": len(base & stress),
               "baseline_only_admissions": len(base - stress), "conservative_only_admissions": len(stress - base),
               **{f"conservative_minus_baseline_{key}": b[key] - a[key] if a[key] is not None and b[key] is not None else None
                  for key in changes},
               "median_hold_change_min": (b["hold_minutes"]["median"] - a["hold_minutes"]["median"]
                                          if a["hold_minutes"]["n"] and b["hold_minutes"]["n"] else None)}


def market_environments(cells, trades):
    points = {(r["day"], r["entry"]): r for r in cells}
    by_group = defaultdict(list)
    for row in trades:
        if row["spread"] != PRIMARY_SPREAD or row["pricing"] != "baseline" or row["cap"] != 1:
            continue
        point = points[row["day"], row["entry"]]
        levels = {"opening_range": "complete" if point["or_complete"] else "partial",
                  "vix_level": ("missing" if point["vix"] is None else "lt15" if point["vix"] < 15
                                else "15_to_lt25" if point["vix"] < 25 else "ge25"),
                  "add_level": ("missing" if point["add"] is None else "positive" if point["add"] > 0
                                else "negative" if point["add"] < 0 else "zero")}
        for field, value in levels.items():
            by_group[row["variant"], field, value].append(row)
    for (name, field, value), rows in sorted(by_group.items()):
        assessed = [r["outcome"]["net_pnl_dollars"] for r in rows if r["resolved"]]
        yield {"variant": name, "environment": field, "category": value, "positions": len(rows),
               "assessed": len(assessed), "pnl": sum(assessed), "expectancy": mean(assessed) if assessed else None}


def run():
    market_root, frozen_manifest, freeze = frozen_market()
    source = fingerprints(CODE)
    dates, _, parent, parent_manifest = parent_data()
    observation_days, risk = read_market(market_root)
    if frozen_manifest["dates"] != dates or [x["day"] for x in observation_days] != dates:
        raise ValueError("market and archive dates differ")
    prior_control = mr007_reference(MANIFEST_HASHES["mr006_s01"], dates)
    cfg, pricing, pricing_hash = pricing_assumptions()
    output = new_run(OUTPUT)
    manifest = output / "manifest.json"
    state = {"status": "started", "stage": "chronological", "study": "MR010", "run_id": output.name,
             "reference": REFERENCE, "preregistration": PREREG, "market_freeze_commit": freeze,
             "market_run": market_root.name, "market_manifest_sha256": digest(read_bytes(market_root / "manifest.json")),
             "dates": dates, "source_sha256": source,
             "parent": {"mr006_s01": POLICY_RUN, "mr006_s01_sha256": MANIFEST_HASHES["mr006_s01"],
                        "mr007": SEVEN_ID, "mr007_sha256": SEVEN_HASH},
             "pricing_config_sha256": pricing_hash, "clock": "0",
             "calculator_archive": parent_manifest["calculator"]}
    write_json(manifest, state)
    print(f"MR010 chronological {output.name}", flush=True)
    try:
        cells, trades, audit, zones, control = [], [], [], [], []
        recovered = Counter()
        calculator = None

        def get_calculator():
            nonlocal calculator
            if calculator is None:
                calculator = Calculator(REPO, output / "java-classes")
                if (calculator.fingerprints != parent_manifest["calculator"]["fingerprints"]
                        or calculator.dependency_fingerprints != parent_manifest["calculator"]["dependencies"]):
                    raise ValueError("recovery calculator differs from the frozen pricer or dependencies")
            return calculator

        for index, data in enumerate(observation_days, 1):
            day = data["day"]
            archive = option_archive(parent, day, parent_manifest["dates"][day])
            candidates, ledger, attempts, windows, checks = option_day(data, archive, pricing)
            requests, recovery_paths = missing_risk(data, ledger, cfg, pricing, get_calculator)
            recovered.update(requests=requests, paths=recovery_paths, dates=bool(recovery_paths))
            cells.extend(candidates)
            trades.extend(ledger)
            audit.extend(attempts)
            zones.extend(windows)
            control.extend(checks)
            if index % 25 == 0 or index == len(dates):
                print(f"Replayed {index}/{len(dates)} dates; A/B reconciled on each", flush=True)
        mr007_positions = crosscheck_mr007(trades, prior_control)
        blocks = Blocks(dates)
        print(f"Reproduced {len(control)} archived control book-days and {mr007_positions} MR007 positions", flush=True)
        performance, daily, capture, afternoon = summaries(cells, trades, audit, zones, dates)
        contrasts = comparisons(daily, blocks)
        judgments = list(verdicts(performance, contrasts, risk, trades, blocks))
        tables = {"performance.csv": performance, "paired-performance.csv": contrasts, "opportunity-capture.csv": capture,
                  "afternoon-exposure.csv": afternoon, "opportunity-identification.csv": list(identification(cells, zones)),
                  "same-context-opportunities.csv": list(conditioned(cells, blocks)),
                  "strike-penetration.csv": list(strike_paths(cells, trades)),
                  "first-second-trades.csv": list(rank_comparisons(trades)),
                  "pricing-sensitivity.csv": list(price_sensitivity(performance, trades)),
                  "entry-environments.csv": list(market_environments(cells, trades)),
                  "control-reconciliation.csv": control}
        for name, rows in tables.items():
            csv_rows(output, name, rows)
        for name, rows in (("trades.jsonl.gz", trades), ("attempts-and-robust-audit.jsonl.gz", audit),
                           ("cells.jsonl.gz", cells), ("daily-books.jsonl.gz",
                            ({"variant": k[0], "spread": k[1], "pricing": k[2], "cap": k[3], **row}
                             for k, values in daily.items() for row in values))):
            tape(output / name, rows)
        verdict_file = output / "verdicts.json"
        write_json(verdict_file, judgments)
        case_files = render(output, capture_cases(cells, trades), {r["day"]: r for r in observation_days})
        files = [*(output / name for name in tables), *(output.glob("*.jsonl.gz")), verdict_file, *case_files]
        if source != fingerprints(CODE) or frozen_market()[2] != freeze:
            raise ValueError("code or market freeze changed during MR010 replay")
        state.update(status="completed", book_count=len(daily), trade_rows=len(trades), cell_rows=len(cells),
                     control_book_days=len(control), mr007_control_positions=mr007_positions,
                     risk_recovery=dict(recovered), artifact_files={p.relative_to(output).as_posix(): digest(p.read_bytes())
                                                                   for p in sorted(files)})
    except BaseException as error:
        state.update(status="failed", error=str(error))
        raise
    finally:
        write_json(manifest, state)
    return output


if __name__ == "__main__":
    print(run())
