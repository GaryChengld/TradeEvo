"""Compute and persist MR010 market-only results without reading Policy D artifacts."""

from datetime import datetime, timezone
from uuid import uuid4

from context_signals.market import market_day, market_tables
from context_signals.source import MARKET_CODE, OUTPUT, PREREG, REFERENCE, digest, fingerprints, frozen, market_inputs, profile
from phase1.reporting import write_json
from run_mr009 import MANIFEST_HASHES, tape
from signal_experiments.metrics import Blocks
from summarize_morning import csv_rows


def new_run(root):
    ident = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid4().hex[:10]
    path = root / "runs" / ident
    if path != path.resolve():
        raise ValueError("output must stay under the authorized run root")
    path.mkdir(parents=True, exist_ok=False)
    return path


def run():
    registered = frozen()
    source = fingerprints(MARKET_CODE)
    dates, attest = market_inputs()
    output = new_run(OUTPUT)
    manifest = output / "manifest.json"
    state = {"study": "MR010", "status": "started", "stage": "market_only", "run_id": output.name,
             "reference": REFERENCE, "preregistration": PREREG, "specification_sha256": registered,
             "parent_sha256": {k: MANIFEST_HASHES[k] for k in ("mr001", "mr002")},
             "source_sha256": source, "dates": dates}
    write_json(manifest, state)
    print(f"MR010 market-only {output.name}", flush=True)
    try:
        archive = []
        for index, day in enumerate(dates, 1):
            grid, meta = profile(day, attest[day])
            archive.append(market_day(day, grid, meta))
            if index % 40 == 0 or index == len(dates):
                print(f"Authenticated and processed {index}/{len(dates)} markets", flush=True)
        points = [r for day in archive for r in day["points"]]
        reports = list(market_tables(points, Blocks(dates)))
        tape(output / "market-days.jsonl.gz", archive)
        csv_rows(output, "market-risk.csv", reports)
        if source != fingerprints(MARKET_CODE) or registered != frozen():
            raise ValueError("market-stage code or registration changed during execution")
        state.update(status="completed", slots=len(points), rows=len(reports), outputs_sha256={
            name: digest((output / name).read_bytes()) for name in ("market-days.jsonl.gz", "market-risk.csv")})
    except BaseException as error:
        state.update(status="failed", error=str(error))
        raise
    finally:
        write_json(manifest, state)
    return output


if __name__ == "__main__":
    print(run())
