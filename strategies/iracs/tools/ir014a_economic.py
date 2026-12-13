"""IR014-A exploratory economic backtest runner. EXPLORATORY - NOT CONFIRMED, MODEL-PRICED.

Reads the sealed S3-C decisions, the sealed Package C geometry and the day files of the registered 148 dates, prices the
held spreads through the existing Java pricer, and writes results into a NEW output directory (never overwrites).

Order of work: (1) the output directory is created first, so an unavailable name fails before any calculation; (2) the inputs
are checked against their registered identities; (3) the pricer is checked against the sealed geometry's own premiums;
(4) the run. A failure after (1) leaves FAILED.json in the directory and is not retried.
Tests use synthetic inputs; the real run is described in research/IR014A-economic-backtest.
"""
import argparse
import hashlib
import json
import os
import platform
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
PRICER_SOURCE = "tradeevo-app/src/main/java/com/tradeevo/pricing/ZeroDteOptionPricer.java"
ADAPTER_SOURCE = "tradeevo-app/src/main/java/com/tradeevo/strategies/iracs/EconomicMarkCli.java"
CLASS_FILES = {"ZeroDteOptionPricer": "com/tradeevo/pricing/ZeroDteOptionPricer.class",
               "EconomicMarkCli": "com/tradeevo/strategies/iracs/EconomicMarkCli.class"}
DEFAULT_CALENDAR = ROOT / "strategies/iracs/config/authorized-calendar.json"
REGISTERED = {
    "authorized_calendar_sha256": "f3744cefd4e64643c9729ce58dd0df54da84062cc8e4fbbe4306436a3f830e75",
    "geometry_seal": "131c1144a291db32d1c2b33915f39694c683d94fcd3cca52c74478ae2d7c2ab9",
    "pricing_sha256": PRICING_SHA256,
    "decision_counts": R.EXPECTED_COUNTS,
}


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


def implementation_commit():
    """(commit, tracked files with uncommitted changes) of this repository."""
    commit = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], check=True, capture_output=True, text=True).stdout.strip()
    status = subprocess.run(["git", "-C", str(ROOT), "status", "--porcelain", "--untracked-files=no"], check=True,
                            capture_output=True, text=True).stdout.splitlines()
    return commit, [line[3:] for line in status]


def pricer_identity(classpath, java):
    """Hashes of the pricer and adapter sources and compiled classes, and the Java version used."""
    classes = {}
    for entry in classpath.split(os.pathsep):
        for name, rel in CLASS_FILES.items():
            path = Path(entry) / rel
            if name not in classes and path.is_file():
                classes[name] = sha(path.read_bytes())
    version = subprocess.run([java, "-version"], check=True, capture_output=True, text=True).stderr.strip().splitlines()[0]
    return {"pricer_source_sha256": sha((ROOT / PRICER_SOURCE).read_bytes()), "adapter_source_sha256": sha((ROOT / ADAPTER_SOURCE).read_bytes()),
            "class_sha256": classes, "java_version": version}


def raw_files(raw_dir, calendar):
    """sha256 of each registered date's day file. Only these files are read; a missing one is an error."""
    hashes = {}
    for day in calendar:
        path = Path(raw_dir) / f"{day}.json"
        if not path.is_file():
            raise ValueError(f"raw day file for {day} is missing")
        hashes[day] = sha(path.read_bytes())
    return {"files": len(hashes), "sha256": sha("\n".join(f"{d}:{h}" for d, h in hashes.items()).encode())}


def main(argv=None, registered=None):
    registered = registered or REGISTERED
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--decision-seal", required=True)
    ap.add_argument("--expected-decision-seal-sha256", required=True)
    ap.add_argument("--geometry-root", required=True, help="PKC-C-S2-001 geometry/PRIMARY")
    ap.add_argument("--raw-dir", required=True)
    ap.add_argument("--pricing-file", required=True)
    ap.add_argument("--java-classpath", required=True)
    ap.add_argument("--java", default="java")
    ap.add_argument("--authorized-calendar", default=str(DEFAULT_CALENDAR))
    ap.add_argument("--allow-dirty-tree", action="store_true", help="tests only; the real run needs a clean, pushed commit")
    ap.add_argument("--output-dir", required=True, help="must not exist; created first by this run")
    args = ap.parse_args(argv)

    out = Path(args.output_dir)
    out.mkdir(parents=True, exist_ok=False)                      # availability is settled before any calculation
    try:
        return execute(args, out, registered)
    except BaseException as exc:
        with open(out / "FAILED.json", "xb") as handle:
            handle.write(json.dumps({"label": R.LABEL, "error_type": type(exc).__name__, "error": str(exc)}, indent=1).encode())
        raise


def execute(args, out, registered):
    commit, dirty = implementation_commit()
    if dirty and not args.allow_dirty_tree:
        raise SystemExit(f"the working tree has uncommitted changes: {dirty[:3]}")

    seal_bytes = Path(args.decision_seal).read_bytes()
    if sha(seal_bytes) != args.expected_decision_seal_sha256:
        raise SystemExit("decision seal sha256 differs from the expected value")
    calendar_bytes = Path(args.authorized_calendar).read_bytes()
    if sha(calendar_bytes) != registered["authorized_calendar_sha256"]:
        raise SystemExit("the authorized calendar file differs from the registered one")
    calendar, decisions = R.load_decisions(args.decision_seal)
    R.verify_calendar(calendar, json.loads(calendar_bytes)["dates"])
    counts = R.verify_decisions(calendar, decisions, registered["decision_counts"])
    geometry, geometry_evidence = R.load_verified_geometry(args.geometry_root, calendar, registered["geometry_seal"])
    raw_evidence = raw_files(args.raw_dir, calendar)
    market = {day: R.market_day(args.raw_dir, day) for day in calendar}

    price = java_pricer(args.java_classpath, args.pricing_file, registered["pricing_sha256"], args.java)
    entries = R.build_entries(calendar, decisions, geometry)
    reprice = R.require_clean_reprice(R.entry_reprice_check(entries, geometry, market, price))
    results, trades, daily = R.run(calendar, decisions, geometry, market, price)

    files = {"results.json": json.dumps(results, indent=1, sort_keys=True).encode(),
             "trades.jsonl": "".join(json.dumps(t, sort_keys=True) + "\n" for t in trades).encode(),
             "daily.jsonl": "".join(json.dumps(d, sort_keys=True) + "\n" for d in daily).encode(),
             "report.md": R.render_report(results).encode()}
    for name, data in files.items():
        with open(out / name, "xb") as handle:
            handle.write(data)
    manifest = {
        "label": R.LABEL,
        "implementation": {"commit": commit, "uncommitted_tracked_files": dirty, "python": platform.python_version()},
        "inputs": {"decision_seal_sha256": sha(seal_bytes), "authorized_calendar_sha256": sha(calendar_bytes),
                   "calendar": {"dates": len(calendar), "first": calendar[0], "last": calendar[-1]},
                   "decision_counts_enter_supported": counts, "geometry": geometry_evidence, "raw_day_files": raw_evidence,
                   "pricing_sha256": registered["pricing_sha256"]},
        "pricer": {**pricer_identity(args.java_classpath, args.java),
                   "entry_reprice_check": {"rows_checked": reprice["rows_checked"], "legs_checked": reprice["legs_checked"],
                                           "mismatches": len(reprice["mismatches"])}},
        "run": {"variants": list(R.VARIANTS), "benchmark": R.BENCHMARK, "scenarios": ["BASELINE", "CONSERVATIVE"],
                "fills": [name for _, name in R.FILLS], "bootstrap": {"blocks": list(R.BLOCKS), "draws": R.DRAWS, "seed": R.SEED}},
        "outputs": {name: sha(data) for name, data in files.items()}}
    manifest_bytes = json.dumps(manifest, indent=1, sort_keys=True).encode()
    with open(out / "manifest.json", "xb") as handle:
        handle.write(manifest_bytes)
    print(json.dumps({"manifest_sha256": sha(manifest_bytes), "outputs": manifest["outputs"]}, indent=1, sort_keys=True))
    return manifest


if __name__ == "__main__":
    main()
