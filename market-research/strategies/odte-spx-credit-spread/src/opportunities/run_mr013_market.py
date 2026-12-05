"""Create the MR013 market-only artifacts from the authenticated opened archive."""

from collections import Counter
from datetime import datetime, timezone
import gzip
from hashlib import sha256
import io
import json
from uuid import uuid4

from context_signals.source import market_inputs
from morning.audit import SHARED_RESEARCH, SOURCE, opened_file
from opening_range import OR_MARKS, session
from opening_range_stats import analyses, choose_cases, context_tables, episode_tables, retest_tables
from pattern_discovery.pricing_clock import market_grid
from phase1.pricing import git
from phase1.reporting import json_text, write_json
from post_open.source import RUN_ID, read_bytes
from run_morning import REPO
from underlying_risk.source import file_blob, fingerprints, git_blob

BRANCH = "track-b/initialize-market-research"
REFERENCE = "8b24ffc0aa382d4f68fbb99a9d55213f581f023e"
PREREGISTRATION = "b9a2b450d71fe5b361d50fbe27bfe00fa8a6e9b7"
STUDY = "MR013-opening-range-breakout"
RELATIVE = f"market-research/strategies/odte-spx-credit-spread/studies/{STUDY}"
SPEC = f"{RELATIVE}/specification.md"
RECEIPT = f"{RELATIVE}/market-freeze.json"
FINDINGS = f"{RELATIVE}/market-findings.md"
OUTPUT = SHARED_RESEARCH / STUDY
SOURCES = ("run_mr013_market.py", "opening_range.py", "opening_range_stats.py", "context_signals/source.py",
           "market_context/features.py", "morning/audit.py", "underlying_risk/market.py", "formation_diagnosis/structure.py",
           "feature_analysis/features.py", "feature_analysis/association.py", "pattern_discovery/stats.py",
           "pattern_discovery/pricing_clock.py", "pattern_discovery/sources.py", "phase1/reporting.py",
           "underlying_risk/source.py", "post_open/source.py")


def digest(raw):
    return sha256(raw).hexdigest()


def registered():
    if (git(REPO, "symbolic-ref", "--short", "HEAD") != BRANCH
            or git(REPO, "merge-base", PREREGISTRATION, "HEAD") != PREREGISTRATION):
        raise ValueError("use the preregistered Track B branch")
    spec = git_blob(PREREGISTRATION, SPEC)
    if file_blob(SPEC) != spec:
        raise ValueError("MR013 specification differs from its preregistration")
    return digest(spec)


def new_run():
    ident = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid4().hex[:10]
    root = OUTPUT / "runs" / ident
    if root.resolve() != root:
        raise ValueError("unexpected MR013 output path")
    root.mkdir(parents=True, exist_ok=False)
    return root


def tape(path, rows):
    with path.open("wb") as output, gzip.GzipFile(fileobj=output, mode="wb", filename="", mtime=0) as compressed:
        with io.TextIOWrapper(compressed, encoding="utf-8", newline="\n") as text:
            for row in rows:
                text.write(json_text(row) + "\n")


def load_market_profile(day, attestation):
    raw = read_bytes(opened_file(SOURCE, "daily", day, ".json"))
    if digest(raw) != attestation["daily_sha256"]:
        raise ValueError(f"MR001 market profile fingerprint differs: {day}")
    parsed = json.loads(raw)
    if parsed["data"]["date"] != day or parsed["run_id"] != SOURCE.name:
        raise ValueError(f"MR001 market profile lineage differs: {day}")
    return market_grid(parsed["observations"]), parsed.get("gamma_source") or {}


def artifact(root, manifest, name):
    raw = read_bytes(root / name)
    if digest(raw) != manifest["outputs_sha256"][name]:
        raise ValueError(f"MR013 artifact fingerprint differs: {name}")
    return raw


def frozen_market():
    spec = registered()
    commit = git(REPO, "log", "-1", "--format=%H", "--", RECEIPT, FINDINGS)
    if not commit or git(REPO, "merge-base", PREREGISTRATION, commit) != PREREGISTRATION or commit == PREREGISTRATION:
        raise ValueError("commit the MR013 market-only findings and receipt before opening option outcomes")
    if any(file_blob(name) != git_blob(commit, name) for name in (RECEIPT, FINDINGS)):
        raise ValueError("market freeze documents differ from Git")
    receipt = json.loads(git_blob(commit, RECEIPT))
    if receipt["stage"] != "market_only" or not RUN_ID.fullmatch(receipt["run_id"]):
        raise ValueError("invalid market freeze receipt")
    root = OUTPUT / "runs" / receipt["run_id"]
    raw = read_bytes(root / "manifest.json")
    manifest = json.loads(raw)
    if (digest(raw) != receipt["manifest_sha256"] or manifest["run_id"] != root.name or manifest["status"] != "completed"
            or manifest["stage"] != "market_only" or manifest["preregistration"] != PREREGISTRATION
            or manifest["specification_sha256"] != spec or manifest["outcome_files_opened"] != []
            or manifest["outputs_sha256"] != receipt["outputs_sha256"]):
        raise ValueError("market run does not match committed freeze")
    for name, expected in manifest["source_sha256"].items():
        if digest(git_blob(commit, name)) != expected or digest(file_blob(name)) != expected:
            raise ValueError(f"frozen source differs: {name}")
    for name in manifest["outputs_sha256"]:
        artifact(root, manifest, name)
    return root, manifest, commit


def run():
    spec = registered()
    dates, attestations = market_inputs()
    root = new_run()
    manifest = {"study": "MR013", "stage": "market_only", "status": "started", "run_id": root.name,
                "source_base": REFERENCE, "dates": dates, "preregistration": PREREGISTRATION,
                "specification_sha256": spec, "source_sha256": fingerprints(SOURCES),
                "input_profile_sha256": {day: attestations[day]["daily_sha256"] for day in dates},
                "outcome_files_opened": []}
    file = root / "manifest.json"
    write_json(file, manifest)
    print(f"MR013 market-only run {root.name}", flush=True)
    try:
        rows, paths, episodes, coverage, observations = [], {}, [], [], []
        for ix, day in enumerate(dates, 1):
            grid, gamma = load_market_profile(day, attestations[day])
            observed = session(day, grid, gamma)
            rows.extend(observed["features"])
            episodes.extend(observed["episodes"])
            paths.update({(r["day"], r["entry"]): r["paths"] for r in observed["paths"]})
            coverage.append({k: observed[k] for k in ("day", "opening", "missing_opening", "scheduled_deadline_nominal",
                                                      "observed_deadline_nominal")} |
                            {"assessed": dict(Counter(h for r in observed["paths"] for h in r["paths"])),
                             "observed_entries": sum(r["market"]["spx"] is not None for r in observed["features"])})
            observations.append({"day": day, "bars": [{"nominal": t, "at": row["at"], "candle": row["candle"],
                                                       "context": {k: row.get(k) for k in ("add", "tick", "vix")},
                                                       "indicator_available_et": row.get("indicator_available_et")}
                                                      for t, row in sorted(grid.items())]})
            if ix % 50 == 0 or ix == len(dates):
                print(f"Authenticated {ix}/{len(dates)} opened market profiles", flush=True)
        complete = [r for r in rows if r["opening_complete"]]
        comparisons, matches, primary = analyses(complete, paths, dates)
        market_counts = {"scheduled_dates": len(dates), "scheduled_marks": len(rows),
                         "complete_dates": sum(r["opening"] is not None for r in coverage),
                         "incomplete_dates": sum(r["opening"] is None for r in coverage),
                         "complete_marks": len(complete), "complete_core_marks": sum(r["core"] for r in complete),
                         "complete_path_coverage": dict(Counter(h for r in complete for h in paths[r["day"], r["entry"]])),
                         "missing_by_opening_nominal": {str(t): sum(t in r["missing_opening"] for r in coverage) for t in OR_MARKS},
                         "opening_first_available": dict(Counter(str(r["opening"]["available_at"]) for r in coverage if r["opening"])),
                         "event_population": {side: dict(Counter(name for r in complete
                                                                  for name, value in r["events"].get(side, {}).items()
                                                                  if value is True)) for side in ("U", "L")}}
        tables = {"market-summary.json": market_counts, "opening-coverage.json": coverage,
                  "market-primary.json": primary, "market-comparisons.json": comparisons,
                  "episode-summary.json": list(episode_tables(episodes, paths, complete)),
                  "breakout-context.json": list(context_tables(complete, paths)),
                  "retest-subtypes.json": list(retest_tables(complete, paths)), "case-selection.json": choose_cases(complete, paths)}
        tapes = {"market-features.jsonl.gz": rows, "market-paths.jsonl.gz": (
            {"day": key[0], "entry": key[1], "paths": value} for key, value in paths.items()),
                 "market-observations.jsonl.gz": observations, "event-episodes.jsonl.gz": episodes,
                 "market-matches.jsonl.gz": matches}
        for name, table in tables.items():
            write_json(root / name, table)
        for name, data in tapes.items():
            tape(root / name, data)
        if spec != registered() or manifest["source_sha256"] != fingerprints(SOURCES):
            raise ValueError("MR013 market source changed during execution")
        manifest.update(status="completed", counts=market_counts,
                        outputs_sha256={name: digest(read_bytes(root / name)) for name in (*tables, *tapes)})
    except BaseException as error:
        manifest.update(status="failed", error=str(error))
        raise
    finally:
        write_json(file, manifest)
    return root


if __name__ == "__main__":
    print(run())
