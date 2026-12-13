"""IR014-A H5 limited screening runner: possible spot-excursion crossings of the stop and target levels inside five-minute bars while the
original RUN-001 positions are open. EXPLORATORY - NOT CONFIRMED, MODEL-PRICED. A fixed-VIX spot-excursion screening, not an option-price bound.

Order of work: (1) the output directory is created first; (2) the sealed decisions, calendar, geometry and RUN-001's manifest are checked
against their registered identities; (3) the day files of the registered calendar (never after 2026-11-24) are read for candle
open/high/low/close and the VIX time series only; (4) RUN-001 is REBUILT from the sealed entries with the existing code and must match
its published trades row for row, or the run stops; (5) the held spreads are priced at each bar's high and low with the bar-close VIX;
(6) counts are aggregated. No original exit or P&L is replaced. A failure leaves FAILED.json and is not retried.
"""
import argparse
import json
import platform
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "strategies/iracs/src/python"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from iracs import economic as E  # noqa: E402
from iracs import economic_run as R  # noqa: E402
from iracs import excursion as X  # noqa: E402
import ir014a_economic as EC  # noqa: E402
import ir014a_h2_conflict_wait as H2  # noqa: E402

REGISTERED = EC.REGISTERED
sha = H2.sha


def control_against_run001(entries, results, run001, clock_text):
    """The rebuilt RUN-001 must equal the published zero-delay rows: same trades, status, reason, trigger, gaps and net bounds."""
    keys = {(e.variant, e.day, name) for e in entries for name in X.SCENARIOS}
    mismatches = []
    if keys != set(run001):
        mismatches.append({"reason": "TRADE_SET", "only_here": len(keys - set(run001)), "only_published": len(set(run001) - keys)})
    for key in sorted(keys & set(run001)):
        got, row = results[key], run001[key]
        have = (got.status, got.reason, E.money(got.net_low), E.money(got.net_high), got.gaps_before_exit,
                None if got.trigger_minute is None else clock_text(got.trigger_minute))
        want = (row["status"], row["reason"], row["net_low"], row["net_high"], row["gaps_before_exit"], row["trigger"])
        if have != want:
            mismatches.append({"row": list(key), "rebuilt": list(have), "published": list(want)})
    return {"trades_checked": len(keys & set(run001)), "mismatches": mismatches}


def screen_run(entries, geometry, bars, reasons, price, run001, clock_text):
    """Everything after loading, from already-read inputs. ``entries`` is the dict ``economic_run.build_entries`` returns."""
    market = X.market_from_bars(bars)
    flat = [item for item in entries.values() if isinstance(item, E.Entry)]
    reprice = R.require_clean_reprice(R.entry_reprice_check(entries, geometry, market, price))
    values = price(R.mark_requests(entries, market))
    results = {}
    for entry in flat:
        marks = R.marks_for(entry, market, values)
        for scenario in E.SCENARIOS:
            results[(entry.variant, entry.day, scenario.name)] = E.simulate(entry, marks, scenario, 0)
    control = control_against_run001(flat, results, run001, clock_text)
    if control["mismatches"]:
        raise ValueError(f"the rebuilt RUN-001 differs from the published rows on {len(control['mismatches'])} items; first: {control['mismatches'][0]}")
    extreme_values = price(X.extreme_requests(flat, bars))
    records = []
    for entry in flat:
        for scenario in E.SCENARIOS:
            result = results[(entry.variant, entry.day, scenario.name)]
            if result.status not in ("RESOLVED", "UNRESOLVED"):
                raise ValueError(f"unexpected status {result.status} for {entry.variant} {entry.day}")
            records.append(X.trade_record(entry, scenario.name, result, X.screen(entry, scenario, result, bars, reasons, extreme_values)))
    variants = [v for v in R.VARIANTS if any(r["variant"] == v for r in records)]
    return X.aggregate(records, variants), records, {"entry_reprice_check": reprice, "rebuilt_run001": control,
                                                       "extreme_leg_requests": len(X.extreme_requests(flat, bars))}


def main(argv=None, registered=None):
    registered = registered or REGISTERED
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--decision-seal", required=True)
    ap.add_argument("--expected-decision-seal-sha256", required=True)
    ap.add_argument("--geometry-root", required=True)
    ap.add_argument("--raw-dir", required=True)
    ap.add_argument("--pricing-file", required=True)
    ap.add_argument("--java-classpath", required=True)
    ap.add_argument("--java", default="java")
    ap.add_argument("--run001-dir", required=True)
    ap.add_argument("--expected-run001-manifest-sha256", required=True)
    ap.add_argument("--authorized-calendar", default=str(EC.DEFAULT_CALENDAR))
    ap.add_argument("--allow-dirty-tree", action="store_true", help="tests only; the real run needs a clean, pushed commit")
    ap.add_argument("--output-dir", required=True, help="must not exist; created first by this run")
    args = ap.parse_args(argv)
    out = Path(args.output_dir)
    out.mkdir(parents=True, exist_ok=False)
    try:
        return execute(args, out, registered)
    except BaseException as exc:
        with open(out / "FAILED.json", "xb") as handle:
            handle.write(json.dumps({"label": X.LABEL, "error_type": type(exc).__name__, "error": str(exc)}, indent=1).encode())
        raise


def execute(args, out, registered):
    from iracs.calendar import clock_text
    commit, dirty = EC.implementation_commit()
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
    run001, run001_sha = H2.load_run001(args.run001_dir, args.expected_run001_manifest_sha256)
    raw_evidence = EC.raw_files(args.raw_dir, calendar)
    bars, reasons = {}, {}
    for day in calendar:
        bars[day], reasons[day] = X.bar_day(args.raw_dir, day)
    view = X.market_from_bars(bars)
    for day in calendar:                                   # the bar view must give exactly the market view the original run used
        if view[day] != R.market_day(args.raw_dir, day):
            raise ValueError(f"{day}: the bar view differs from the original market view")
    entries = R.build_entries(calendar, decisions, geometry)
    price = EC.java_pricer(args.java_classpath, args.pricing_file, registered["pricing_sha256"], args.java)
    aggregate, records, evidence = screen_run(entries, geometry, bars, reasons, price, run001, clock_text)
    files = {"results.json": json.dumps({"label": X.LABEL, "kind": "FIXED-VIX SPOT-EXCURSION SCREENING (not an option-price bound)",
                                          "scenarios": aggregate}, indent=1, sort_keys=True).encode(),
             "observations.jsonl": "".join(json.dumps(X.record_row(r), sort_keys=True) + "\n" for r in records).encode()}
    for name, data in files.items():
        with open(out / name, "xb") as handle:
            handle.write(data)
    manifest = {
        "label": X.LABEL, "kind": "FIXED-VIX SPOT-EXCURSION SCREENING",
        "implementation": {"commit": commit, "uncommitted_tracked_files": dirty, "python": platform.python_version()},
        "inputs": {"decision_seal_sha256": sha(seal_bytes), "authorized_calendar_sha256": sha(calendar_bytes),
                   "calendar": {"dates": len(calendar), "first": calendar[0], "last": calendar[-1]},
                   "decision_counts_enter_supported": counts, "geometry": geometry_evidence, "raw_day_files": raw_evidence,
                   "run001_manifest_sha256": run001_sha, "pricing_sha256": registered["pricing_sha256"]},
        "pricer": {**EC.pricer_identity(args.java_classpath, args.java),
                   "entry_reprice_check": {"rows_checked": evidence["entry_reprice_check"]["rows_checked"],
                                           "legs_checked": evidence["entry_reprice_check"]["legs_checked"],
                                           "mismatches": len(evidence["entry_reprice_check"]["mismatches"])}},
        "controls": {"rebuilt_run001_equals_published": {"trades_checked": evidence["rebuilt_run001"]["trades_checked"],
                                                          "mismatches": len(evidence["rebuilt_run001"]["mismatches"])},
                     "bar_view_equals_original_market_view_dates": len(calendar)},
        "run": {"trade_scenario_records": len(records), "extreme_leg_requests": evidence["extreme_leg_requests"], "fill": "ZERO_DELAY",
                "vix_for_extremes": "bar-close VIX of the same mark; never imputed"},
        "outputs": {name: sha(data) for name, data in files.items()}}
    manifest_bytes = json.dumps(manifest, indent=1, sort_keys=True).encode()
    with open(out / "manifest.json", "xb") as handle:
        handle.write(manifest_bytes)
    print(json.dumps({"manifest_sha256": sha(manifest_bytes), "outputs": manifest["outputs"]}, indent=1, sort_keys=True))
    return manifest


if __name__ == "__main__":
    main()
