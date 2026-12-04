"""Command-line entry point for Track B's MR001 discovery study."""

import argparse
from datetime import date, datetime, timezone
from hashlib import sha256
from pathlib import Path
import json
import os
import platform
import subprocess
import sys
import time
from uuid import uuid4

from phase1.charts import daily_chart
from phase1.data import SEALED_AFTER, calendar_gaps, clock, label, market_session, session_bytes, session_paths
from phase1.pricing import Calculator, git
from phase1.reporting import Summary, periods, select_representatives, window_records, write_candidates, write_json
from phase1.scan import scan, validate_config

STRATEGY = Path(__file__).resolve().parents[2]
REPOSITORY = STRATEGY.parents[2]
STUDY_CONFIG = STRATEGY / "config" / "phase-01.json"
SHARED = Path(r"C:\Workspaces\sharedData\ODTE-SPX")
APPROVED_RAW = SHARED / "rawdata"
APPROVED_OUTPUT_PARENT = SHARED / "market-research"
PHASE_OUTPUT = APPROVED_OUTPUT_PARENT / "phase-01-opportunity-discovery"


def cli():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=os.environ.get("TRADEEVO_RAW_DATA_DIR", APPROVED_RAW))
    parser.add_argument("--output", type=Path, default=os.environ.get("TRADEEVO_RESEARCH_OUTPUT_DIR", PHASE_OUTPUT))
    parser.add_argument("--config", type=Path, default=STUDY_CONFIG)
    parser.add_argument("--day", type=date.fromisoformat)
    parser.add_argument("--start", type=date.fromisoformat)
    parser.add_argument("--end", type=date.fromisoformat)
    parser.add_argument("--sample", action="store_true", help="scan a data-quality and movement-stratified sample")
    parser.add_argument("--inventory-only", action="store_true")
    parser.add_argument("--chart-date", action="append", default=[], type=date.fromisoformat)
    parser.add_argument("--all-charts", action="store_true")
    args = parser.parse_args()
    if (args.day and (args.start or args.end or args.sample)
        or args.start is not None and args.end is not None and args.start > args.end):
        parser.error("use --day or an ordered --start / --end range")
    if any(value and value > SEALED_AFTER for value in (args.day, args.start, args.end, *args.chart_date)):
        parser.error(f"requested session exceeds the approved date limit {SEALED_AFTER}")
    return args


def validated_paths(args):
    raw, output = args.raw.resolve(), args.output.resolve()
    # A session-level root setting denotes the shared root rather than a research run folder.
    if output == SHARED.resolve():
        output = PHASE_OUTPUT.resolve()
    if raw != APPROVED_RAW.resolve() or raw != APPROVED_RAW or not raw.is_dir():
        raise ValueError("raw input must resolve to the explicitly authorized rawdata directory")
    parent = APPROVED_OUTPUT_PARENT.resolve()
    if parent != APPROVED_OUTPUT_PARENT or output == parent or not output.is_relative_to(parent):
        raise ValueError("output must be inside the approved external market-research directory")
    return raw, output


def code_state():
    names = [Path(__file__), STUDY_CONFIG] + sorted(Path(__file__).with_name("phase1").glob("*"))
    files = [name for name in names if name.is_file() and name.suffix in (".json", ".py", ".java")]
    version = git(REPOSITORY, "rev-parse", "HEAD")
    relative_names = [file.relative_to(REPOSITORY).as_posix() for file in files]
    changes = git(REPOSITORY, "status", "--porcelain", "--untracked-files=all", "--", *relative_names)
    return {"source_git_commit": version, "source_files_clean": not changes,
            "source_sha256": {name: sha256(file.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
                              for name, file in zip(relative_names, files, strict=True)}}


def sample_dates(sessions):
    samples = []
    for day, (observations, inventory, _) in sessions.items():
        spots = [value["candle"]["spx"] for value in observations.values() if value["candle"]]
        opens = [value["vix"] for value in observations.values() if value["vix"] is not None]
        if len(spots) >= 2 and opens:
            samples.append((day, spots[-1] / spots[0] - 1, opens[0],
                            len(inventory["missing_candle_labels"]) + len(inventory["vix_unavailable_marks"])))
    if not samples:
        return {}
    keys = {
        "upward": lambda row: -row[1], "downward": lambda row: row[1], "sideways": lambda row: abs(row[1]),
        "high_vix": lambda row: -row[2], "low_vix": lambda row: row[2], "incomplete": lambda row: -row[3],
    }
    selected = {}
    for category, key in keys.items():
        choice = min((row for row in samples if row[0] not in selected), key=key, default=None)
        if choice:
            selected[choice[0]] = category
    return selected


def run(args, raw, output, config):
    start = args.day or args.start
    end = args.day or args.end
    paths, sealed = session_paths(raw, start, end)
    if not paths:
        raise ValueError("no approved archive files match the requested scope")
    total_opened_paths, _ = session_paths(raw)
    holidays = set(config["exchange_holidays"])
    gaps = calendar_gaps(paths, start or date.fromisoformat(min(paths)), end or date.fromisoformat(max(paths)), holidays)
    timestamp = datetime.now(timezone.utc)
    run_id = timestamp.strftime("%Y%m%dT%H%M%SZ") + "-" + uuid4().hex[:10]
    run_dir = output / "runs" / run_id
    run_dir.mkdir(parents=True, exist_ok=False)
    manifest_path = run_dir / "manifest.json"
    log_path = run_dir / "run.log"
    print(f"RUN {run_id} {run_dir}", flush=True)
    state = code_state()
    manifest = {
        "run_id": run_id, "study": config["study"], "status": "started", "started_at_utc": timestamp.isoformat(),
        "research_mode": "retrospective exploratory, model-estimated options",
        "execution": {"arguments": sys.argv[1:], "python": platform.python_version(),
                      "raw_root": str(raw), "output_root": str(output)},
        "config": config, "scope": {"selected_range_first": min(paths), "selected_range_last": max(paths),
                                    "opened_archive_days": len(total_opened_paths),
                                    "available_archive_files": len(total_opened_paths) + len(sealed),
                                    "sealed_files_not_opened": sealed, "archive_calendar_gaps": gaps},
        **state,
    }

    def log(message):
        print(message, flush=True)
        with log_path.open("a", encoding="utf-8") as output_log:
            output_log.write(message + "\n")

    write_json(manifest_path, manifest)
    failed = {}
    hashes = {}
    try:
        sessions = {}
        for day, path in paths.items():
            try:
                if day in holidays or date.fromisoformat(day).weekday() >= 5:
                    raise ValueError("dated file is outside the configured regular session calendar")
                blob = session_bytes(raw, path)
                hashes[day] = sha256(blob).hexdigest()
                sessions[day] = market_session(blob, day, config)
            except (OSError, ValueError, TypeError) as error:
                failed[day] = str(error)

        write_json(run_dir / "inventory.json", {
            "run_id": run_id, **manifest["scope"], "failed": failed,
            "sessions": {day: value[1] for day, value in sessions.items()},
        })
        log(f"Inventory {len(sessions)} parsed sessions, {len(failed)} input failures, {len(sealed)} sealed names")
        if args.inventory_only:
            manifest["result"] = "inventory_only"
        else:
            for name in ("daily", "candidates", "summary", "charts"):
                (run_dir / name).mkdir()
            calculator = Calculator(REPOSITORY, run_dir / "java-classes")
            manifest["calculator"] = {
                "source_git_commit": calculator.revision, "source_sha256": calculator.fingerprints,
                "parameters": calculator.parameters, "time_basis": calculator.time,
                "dependency_sha256": calculator.dependency_fingerprints,
                "java_version": calculator.java_version, "model": "black-scholes",
            }
            selected = sample_dates(sessions) if args.sample else dict.fromkeys(sessions, "batch")
            chart_days = set(day.isoformat() for day in args.chart_date)
            chart_days.update(sample_dates({day: sessions[day] for day in selected}))
            manifest["selection"] = selected
            write_json(manifest_path, manifest)

            summary = Summary(config)
            for day, category in selected.items():
                observations, inventory, gamma = sessions[day]
                try:
                    rows, scans = scan(day, observations, inventory, config, calculator)
                    if not any(row["assessment"] == "valued" for row in rows):
                        failed[day] = "no candidate with valid nonzero entry credit and a subsequent observable valuation"
                    windows, isolated = window_records(rows, config)
                    representatives = select_representatives(windows)
                    period_records = periods(rows, config)
                    write_candidates(run_dir / "candidates" / f"{day}.jsonl.gz", rows, run_id)
                    if day not in failed:
                        counts, daily = summary.observe(day, rows, windows, isolated, representatives, scans, inventory)
                    else:
                        counts, daily = {}, {"date": day, "status": "unassessable", "failure": failed[day], **scans}
                    profile = {
                        "run_id": run_id, "research_id": config["study"], "sample_category": category,
                        "data": inventory, "daily": daily, "mode_counts": counts, "windows": windows,
                        "isolated_favorable_entries": isolated, "representative_opportunities": representatives,
                        "unfavorable_or_unassessable_periods": period_records, "gamma_source": gamma,
                        "observations": {label(stamp): value for stamp, value in observations.items()},
                        "candidate_path": f"../candidates/{day}.jsonl.gz", "pricing_git_commit": calculator.revision,
                        "configuration_reference": "../manifest.json",
                    }
                    write_json(run_dir / "daily" / f"{day}.json", profile)
                    if args.all_charts or day in chart_days:
                        daily_chart(run_dir / "charts" / f"{day}.svg", profile, rows, config)
                    if len(summary.daily) % 10 == 0 or args.sample or day in failed:
                        log(f"{day}: {len(rows)} scheduled candidates, {len(windows)} windows, "
                            f"{len(summary.daily)} analyzed so far" + (f", excluded: {failed[day]}" if day in failed else ""))
                except (OSError, ValueError, subprocess.SubprocessError) as error:
                    failed[day] = str(error)
                    log(f"{day}: failed: {error}")
            for day in failed.keys() - selected.keys() if args.sample else failed.keys():
                profile = run_dir / "daily" / f"{day}.json"
                if not profile.exists():
                    write_json(profile, {"run_id": run_id, "date": day, "status": "excluded", "failure": failed[day]})
            manifest["summary"] = summary.finish(run_dir / "summary", run_id, {
                **manifest["scope"], "sessions_selected": len(selected),
                "excluded_sessions": failed, "selection_mode": "sample" if args.sample else "batch",
            })
        verification = {}
        for day, fingerprint in hashes.items():
            if sha256(session_bytes(raw, paths[day])).hexdigest() != fingerprint:
                raise ValueError(f"archive was changed during processing: {day}")
            verification[day] = fingerprint
        manifest["archive_hashes_verified_unchanged"] = verification
        if code_state() != state:
            raise ValueError("source files or revision changed during processing")
        manifest["status"] = "completed_with_exclusions" if failed else "completed"
        log(f"{manifest['status']}: {len(manifest.get('archive_hashes_verified_unchanged', {}))} input hashes verified")
    except BaseException as error:
        manifest["status"] = "failed"
        manifest["error"] = str(error)
        raise
    finally:
        manifest["excluded_sessions"] = failed
        manifest["finished_at_utc"] = datetime.now(timezone.utc).isoformat()
        write_json(manifest_path, manifest)
    return manifest


def main():
    began = time.monotonic()
    args = cli()
    config = json.loads(args.config.read_bytes())
    validate_config(config)
    raw, output = validated_paths(args)
    manifest = run(args, raw, output, config)
    print(f"{manifest['run_id']} in {time.monotonic() - began:.1f}s")


if __name__ == "__main__":
    main()
