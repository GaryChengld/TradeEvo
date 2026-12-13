"""IR014-A H2 study runner: the economic cost and opportunity value of C1 conflict waiting.
EXPLORATORY - NOT CONFIRMED, MODEL-PRICED.

Order of work: (1) the output directory is created first; (2) the sealed inputs (decision seal, calendar, geometry) and RUN-001's
manifest are checked against their registered identities; (3) the first conflict clock of every C1 policy and date is selected from
the decision traces ALONE and its digest recorded, before any market file is opened; (4) only the selected dates' day files are
read; (5) the pricer is checked against the sealed geometry's premiums for every counterfactual entry; (6) the arms are priced and
simulated with the frozen rules; (7) the C1 arm is compared with RUN-001's own trades. A failure leaves FAILED.json and is not retried.
"""
import argparse
import hashlib
import json
import platform
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "strategies/iracs/src/python"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from iracs import conflict_wait as W  # noqa: E402
from iracs import economic as E  # noqa: E402
from iracs import economic_run as R  # noqa: E402
import ir014a_economic as X  # noqa: E402

REGISTERED = X.REGISTERED
RUN001_NAMES = ("results.json", "trades.jsonl", "daily.jsonl", "report.md")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def subset_raw_files(raw_dir, days):
    """sha256 of the day files this study reads: the selected dates only, never any other."""
    hashes = {}
    for day in days:
        path = Path(raw_dir) / f"{day}.json"
        if not path.is_file():
            raise ValueError(f"raw day file for {day} is missing")
        hashes[day] = sha(path.read_bytes())
    return {"files": len(hashes), "sha256": sha("\n".join(f"{d}:{h}" for d, h in hashes.items()).encode())}


def load_run001(run_dir, expected_manifest_sha):
    """RUN-001 zero-delay trade rows keyed by (variant, day, scenario), after checking the published manifest and every artifact."""
    run = Path(run_dir)
    manifest_bytes = (run / "manifest.json").read_bytes()
    if sha(manifest_bytes) != expected_manifest_sha:
        raise SystemExit("RUN-001 manifest differs from the published one")
    for name, digest in json.loads(manifest_bytes)["outputs"].items():
        if sha((run / name).read_bytes()) != digest:
            raise SystemExit(f"RUN-001 artifact {name} differs from its manifest hash")
    rows = {}
    for line in (run / "trades.jsonl").read_text().splitlines():
        r = json.loads(line)
        if r["fill"] == "ZERO_DELAY":
            rows[(r["variant"], r["day"], r["scenario"])] = r
    return rows, sha(manifest_bytes)


def reproduce_run001(selection, arms, results, run001):
    """The C1 arm must be exactly RUN-001's trade (or no trade): same status, reason and bounds, in both scenarios."""
    checked, mismatches = 0, []
    for s in selection:
        for scenario in E.SCENARIOS:
            got = results[(s["policy"], s["day"], scenario.name)]["C1"]
            row = run001.get((s["policy"], s["day"], scenario.name))
            if s["c1_action"] != "ENTER":
                ok = row is None and got.status == "NO_TRADE"
            else:
                ok = row is not None and (got.status, got.reason, E.money(got.net_low), E.money(got.net_high)) == \
                    (row["status"], row["reason"], row["net_low"], row["net_high"])
            checked += 1
            if not ok:
                mismatches.append([s["policy"], s["day"], scenario.name])
    return {"c1_rows_checked": checked, "mismatches": mismatches}


def study_run(calendar, decisions, geometry, market, price, selection, run001):
    """Everything after selection, from already-loaded inputs. Returns (results, arms, simulated, evidence)."""
    arms = W.build_arms(selection, decisions, geometry)
    entries = W.arm_entries(arms)
    reprice = R.require_clean_reprice(R.entry_reprice_check(entries, geometry, market, price))
    values = price(R.mark_requests(entries, market))
    simulated = W.simulate_arms(arms, market, values)
    control = reproduce_run001(selection, arms, simulated, run001)
    if control["mismatches"]:
        raise ValueError(f"the C1 arm differs from RUN-001 on {len(control['mismatches'])} rows; first: {control['mismatches'][0]}")
    return W.study(selection, arms, simulated), arms, simulated, {"entry_reprice_check": reprice, "run001_reproduction": control}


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
    ap.add_argument("--authorized-calendar", default=str(X.DEFAULT_CALENDAR))
    ap.add_argument("--allow-dirty-tree", action="store_true", help="tests only; the real run needs a clean, pushed commit")
    ap.add_argument("--output-dir", required=True, help="must not exist; created first by this run")
    args = ap.parse_args(argv)
    out = Path(args.output_dir)
    out.mkdir(parents=True, exist_ok=False)
    try:
        return execute(args, out, registered)
    except BaseException as exc:
        with open(out / "FAILED.json", "xb") as handle:
            handle.write(json.dumps({"label": W.LABEL, "error_type": type(exc).__name__, "error": str(exc)}, indent=1).encode())
        raise


def execute(args, out, registered):
    commit, dirty = X.implementation_commit()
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
    run001, run001_sha = load_run001(args.run001_dir, args.expected_run001_manifest_sha256)

    selection = W.select_conflicts(calendar, decisions)                    # decisions only: no market file has been opened yet
    digest = W.selection_digest(selection)
    days = sorted({s["day"] for s in selection})
    raw_evidence = subset_raw_files(args.raw_dir, days)
    market = {day: R.market_day(args.raw_dir, day) for day in days}
    price = X.java_pricer(args.java_classpath, args.pricing_file, registered["pricing_sha256"], args.java)

    results, arms, simulated, evidence = study_run(calendar, decisions, geometry, market, price, selection, run001)
    detail = W.observation_rows(selection, arms, simulated)
    files = {"results.json": json.dumps(results, indent=1, sort_keys=True).encode(),
             "observations.jsonl": "".join(json.dumps(r, sort_keys=True) + "\n" for r in detail).encode()}
    for name, data in files.items():
        with open(out / name, "xb") as handle:
            handle.write(data)
    per_policy = {p: sum(1 for s in selection if s["policy"] == p) for p in W.POLICIES}
    manifest = {
        "label": W.LABEL,
        "implementation": {"commit": commit, "uncommitted_tracked_files": dirty, "python": platform.python_version()},
        "inputs": {"decision_seal_sha256": sha(seal_bytes), "authorized_calendar_sha256": sha(calendar_bytes),
                   "calendar": {"dates": len(calendar), "first": calendar[0], "last": calendar[-1]},
                   "decision_counts_enter_supported": counts, "geometry": geometry_evidence,
                   "run001_manifest_sha256": run001_sha, "pricing_sha256": registered["pricing_sha256"]},
        "selection": {"digest": digest, "digest_computed_before_any_market_file_was_opened": True, "conflict_dates_per_policy": per_policy,
                      "distinct_dates_read": len(days), "raw_day_files": raw_evidence},
        "pricer": {**X.pricer_identity(args.java_classpath, args.java),
                   "entry_reprice_check": {"rows_checked": evidence["entry_reprice_check"]["rows_checked"],
                                           "legs_checked": evidence["entry_reprice_check"]["legs_checked"],
                                           "mismatches": len(evidence["entry_reprice_check"]["mismatches"])}},
        "controls": {"c1_arm_equals_run001": {"rows_checked": evidence["run001_reproduction"]["c1_rows_checked"],
                                              "mismatches": len(evidence["run001_reproduction"]["mismatches"])}},
        "run": {"policies": list(W.POLICIES), "arms": ["I_PCS", "I_CCS", "C1", "NO_TRADE"], "scenarios": ["BASELINE", "CONSERVATIVE"],
                "fill": "ZERO_DELAY", "bootstrap": {"block": W.BLOCK, "draws": W.DRAWS, "seed": W.SEED}},
        "outputs": {name: sha(data) for name, data in files.items()}}
    manifest_bytes = json.dumps(manifest, indent=1, sort_keys=True).encode()
    with open(out / "manifest.json", "xb") as handle:
        handle.write(manifest_bytes)
    print(json.dumps({"manifest_sha256": sha(manifest_bytes), "outputs": manifest["outputs"]}, indent=1, sort_keys=True))
    return manifest


if __name__ == "__main__":
    main()
