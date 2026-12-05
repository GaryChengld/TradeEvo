"""Run MR007 Stage 2 after authenticating the committed market-only freeze."""

from datetime import datetime, timezone
from uuid import uuid4
import json

from morning.audit import opened_file
from pattern_discovery.sources import decode_gzip, jsonlines
from pattern_discovery.stats import BlockSummary
from phase1.reporting import write_json
from post_open.source import read_bytes
from realistic_exit.source import OUTPUT as PARENT
from signal_experiments.source import frozen as signal_specification
from summarize_morning import csv_rows
from underlying_risk.books import afternoon_statistics, augment, book_statistics
from underlying_risk.labels import POLICIES, association, join_day, market_contrasts, turnover
from underlying_risk.source import OPTION_RUN, OUTPUT, PREREGISTRATION, REFERENCE, digest, fingerprints, market_freeze

FILES = ("run_mr007_options.py", "underlying_risk/books.py", "underlying_risk/labels.py",
         "underlying_risk/market.py", "underlying_risk/source.py")


def inputs(market, manifest):
    parent = PARENT / "runs" / OPTION_RUN
    raw = read_bytes(parent / "replay-manifest.json")
    policy = json.loads(raw)
    if (policy["status"] != "completed" or policy["study"] != "MR006-S01" or policy["run_id"] != OPTION_RUN
            or policy["opened_dates"] != manifest["dates"] or set(policy["dates"]) != set(manifest["dates"])):
        raise ValueError("approved option run differs from frozen date scope")
    observed = decode_gzip(read_bytes(market / "market-days.jsonl.gz"))
    if [r["day"] for r in observed] != manifest["dates"]:
        raise ValueError("market rows differ from the frozen date scope")
    return parent, policy, observed, digest(raw)


def run():
    market, manifest, freeze = market_freeze()
    config, _ = signal_specification()
    parent, policy, archive, parent_hash = inputs(market, manifest)
    now = datetime.now(timezone.utc)
    run_id = now.strftime("%Y%m%dT%H%M%SZ") + "-" + uuid4().hex[:10]
    output = OUTPUT / "runs" / run_id
    if OUTPUT.resolve() != OUTPUT:
        raise ValueError("unexpected MR007 output root")
    output.mkdir(parents=True)
    source = fingerprints(FILES)
    run_state = {"status": "started", "stage": "option_join", "run_id": run_id, "reference": REFERENCE,
                 "preregistration": PREREGISTRATION, "market_freeze": freeze, "market_run": market.name,
                 "market_manifest_sha256": digest(read_bytes(market / "manifest.json")),
                 "parent_run": OPTION_RUN, "parent_manifest_sha256": parent_hash,
                 "source_sha256": source, "dates": manifest["dates"]}
    write_json(output / "manifest.json", run_state)
    print(f"MR007 option join {run_id}", flush=True)
    try:
        cells, trades = [], []
        for data in archive:
            day = data["day"]
            option_raw = read_bytes(opened_file(parent, "replay-days", day, ".jsonl.gz"))
            expected = policy["dates"][day]
            if digest(option_raw) != expected["sha256"]:
                raise ValueError(f"frozen option artifact differs for {day}")
            record, = decode_gzip(option_raw)
            if (len(record["candidates"]) != expected["candidates"]
                    or len(record["trade_records"]) != expected["trade_records"]):
                raise ValueError(f"frozen row counts differ for {day}")
            market_rows = {r["entry"]: r for r in data["rows"]}
            cells.extend(join_day(day, record["candidates"], market_rows))
            trades.extend(augment(data, (r for r in record["trade_records"] if r["policy_key"] in POLICIES),
                                 market_rows))
        print(f"verified {len(cells)} spread cells and {len(trades)} chronological entries", flush=True)
        blocks = BlockSummary(manifest["dates"])
        reports = {"label-turnover.csv": list(turnover(cells)),
                   "market-contrasts-by-label.csv": list(market_contrasts(cells, blocks)),
                   "option-association.csv": list(association(cells, config, blocks)),
                   "chronological-books.csv": list(book_statistics(trades, manifest["dates"])),
                   "afternoon-survivors.csv": list(afternoon_statistics(trades))}
        for file, rows in reports.items():
            csv_rows(output, file, rows)
        jsonlines(output / "joined-cells.jsonl.gz", ({k: v for k, v in r.items() if k != "market"} for r in cells))
        jsonlines(output / "chronological-ledger.jsonl.gz", trades)
        if fingerprints(FILES) != source or market_freeze()[2] != freeze:
            raise ValueError("source or market freeze changed during label analysis")
        run_state.update(status="completed", cells=len(cells), trades=len(trades),
                         table_rows={k: len(v) for k, v in reports.items()},
                         outputs_sha256={file: digest((output / file).read_bytes()) for file in
                                         (*reports, "joined-cells.jsonl.gz", "chronological-ledger.jsonl.gz")})
    except BaseException as error:
        run_state.update(status="failed", error=str(error))
        raise
    finally:
        write_json(output / "manifest.json", run_state)
    return output


if __name__ == "__main__":
    print(run())
