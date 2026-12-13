"""IR014-A exploratory economic backtest runner. EXPLORATORY - NOT CONFIRMED, MODEL-PRICED.

Reads the sealed S3-C decisions, the sealed Package C geometry and the day files of the registered 148 dates, prices the
held spreads through the existing Java pricer, and writes results into a NEW output directory (never overwrites).

Do not run this on the real inputs until the owner has approved the execution (task IR014-A). Tests use synthetic inputs.
"""
import argparse
import hashlib
import json
import subprocess
import sys
import tempfile
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "strategies/iracs/src/python"))
from iracs import economic_run as R  # noqa: E402

PRICING_SHA256 = "932458277ec0ab178bdc57680235cbc46d5dcce2e34372d643bf443cfe3815ce"   # the frozen pricing file, LF line endings
MAIN = "com.tradeevo.strategies.iracs.EconomicMarkCli"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def java_pricer(classpath, pricing_file, pricing_sha, java="java"):
    """price_legs callback: a batch through the Java mark adapter. The pricing file is staged with LF line endings and its
    hash is checked against the frozen value before the adapter starts."""
    staged_bytes = Path(pricing_file).read_bytes().replace(b"\r\n", b"\n")
    if sha(staged_bytes) != pricing_sha:
        raise SystemExit("pricing configuration differs from the frozen file")

    def price(requests):
        if not requests:
            return {}
        with tempfile.TemporaryDirectory() as tmp:
            pricing, inp, out = Path(tmp, "pricing-models.json"), Path(tmp, "in.jsonl"), Path(tmp, "out.jsonl")
            pricing.write_bytes(staged_bytes)
            inp.write_text("".join(json.dumps({"schema": "IRACS-ECON-MARK-INPUT-0.1", **{k: r[k] for k in (
                "id", "minute", "type", "strike", "spot", "vix")}}) + "\n" for r in requests), encoding="utf-8")
            subprocess.run([java, "-cp", classpath, MAIN, str(pricing), pricing_sha, str(inp), str(out)], check=True)
            values = {}
            for line in out.read_text(encoding="utf-8").splitlines():
                row = json.loads(line)
                values[row["id"]] = None if row["value"] is None else Decimal(row["value"])
        if len(values) != len(requests):
            raise SystemExit("mark adapter returned a different number of rows than requested")
        return values
    return price


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--decision-seal", required=True)
    ap.add_argument("--expected-decision-seal-sha256", required=True)
    ap.add_argument("--geometry-root", required=True, help="PKC-C-S2-001 geometry/PRIMARY")
    ap.add_argument("--raw-dir", required=True)
    ap.add_argument("--pricing-file", required=True)
    ap.add_argument("--java-classpath", required=True)
    ap.add_argument("--java", default="java")
    ap.add_argument("--output-dir", required=True, help="must not exist; created by this run")
    args = ap.parse_args(argv)

    seal_bytes = Path(args.decision_seal).read_bytes()
    if sha(seal_bytes) != args.expected_decision_seal_sha256:
        raise SystemExit("decision seal sha256 differs from the expected value")
    calendar, decisions = R.load_decisions(args.decision_seal)
    if any(day > R.LAST_ALLOWED_DATE for day in calendar):
        raise SystemExit(f"calendar contains dates after {R.LAST_ALLOWED_DATE}")
    geometry = R.load_geometry(args.geometry_root)
    market = {day: R.market_day(args.raw_dir, day) for day in calendar}
    results, trades = R.run(calendar, decisions, geometry, market,
                            java_pricer(args.java_classpath, args.pricing_file, PRICING_SHA256, args.java))

    out = Path(args.output_dir)
    out.mkdir(parents=True, exist_ok=False)
    files = {"results.json": json.dumps(results, indent=1, sort_keys=True).encode(),
             "trades.jsonl": "".join(json.dumps(t, sort_keys=True) + "\n" for t in trades).encode(),
             "report.md": R.render_report(results).encode()}
    for name, data in files.items():
        with open(out / name, "xb") as handle:
            handle.write(data)
    manifest = {"label": R.LABEL, "decision_seal_sha256": sha(seal_bytes), "pricing_sha256": PRICING_SHA256,
                "calendar_dates": len(calendar), "outputs": {name: sha(data) for name, data in files.items()}}
    with open(out / "manifest.json", "xb") as handle:
        handle.write(json.dumps(manifest, indent=1, sort_keys=True).encode())
    print(json.dumps(manifest, indent=1, sort_keys=True))


if __name__ == "__main__":
    main()
