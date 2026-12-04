"""Summarize one audited morning replay into a new external analysis directory."""

from collections import Counter, defaultdict
from datetime import datetime, timezone
from hashlib import sha256
import argparse
import gzip
import json
from pathlib import Path
import re
from uuid import uuid4
from xml.etree import ElementTree

from morning.audit import OUTPUT, SOURCE, opened_file
from morning.charts import charts
from morning.metrics import stats
from morning.study import Study
from phase1.data import clock
from phase1.reporting import json_text, write_json, write_rows
from phase1.pricing import git
from run_morning import REPO

RUN_ID = re.compile(r"\d{8}T\d{6}Z-[0-9a-f]{10}\Z")


def replay_rows(run, day):
    path = opened_file(run, "replays", day, ".jsonl.gz")
    with gzip.open(path, "rt", encoding="utf-8") as stream:
        for line in stream:
            row = json.loads(line)
            for name, original in row.pop("case_aliases").items():
                row["cases"][name] = row["cases"][original]
            yield row


def validate(rows, deadline, expected_count):
    if len(rows) != expected_count:
        raise ValueError("replay candidate count disagrees with run manifest")
    for row in rows:
        for case, policies in row["cases"].items():
            for policy, evaluation in policies.items():
                statuses = evaluation["scenario_status"]
                if evaluation["robust"] != (statuses["baseline"] == statuses["conservative"] == "favorable"):
                    raise ValueError("robustness disagreement")
                if evaluation["paired_assessable"] != (statuses["baseline"] != "unassessable"
                                                       and statuses["conservative"] != "unassessable"):
                    raise ValueError("joint coverage disagreement")
                for model in ("baseline", "conservative"):
                    result = evaluation[model]
                    if result and not row["entry_second"] < result["exit_second"] <= deadline[case]:
                        raise ValueError(f"exit violates causal timing: {row['candidate_ref']}/{case}/{policy}")


def csv_rows(directory, name, rows):
    fields = list(dict.fromkeys(key for row in rows for key in row))
    write_rows(directory / name, rows, fields or ["date"])


def pairs(summary):
    aligned = defaultdict(dict)
    for row in summary["matched_risk"]:
        key = (row["direction"], row["spread"], row["policy"], row["holding_bucket_minutes"])
        aligned[key][row["period"]] = row
    differences = defaultdict(list)
    signs = Counter()
    for cohorts in aligned.values():
        if len(cohorts) != 2 or min(row["n"] for row in cohorts.values()) < 20:
            continue
        morning, late = (cohorts[k]["distributions"] for k in ("morning", "after_1400"))
        for field in ("mae_dollars", "mae_over_entry_credit", "return_on_risk",
                      "five_minute_debit_change_dollars", "shock_adverse_10_debit_change_dollars"):
            before = morning.get(field, {}).get("median")
            after = late.get(field, {}).get("median")
            if before is not None and after is not None:
                delta = before - after
                differences[field].append(delta)
                signs[field] += delta < 0
    return {name: {"morning_minus_late_cell_median": stats(values), "matched_cells_with_lower_morning": signs[name]}
            for name, values in differences.items()}


def source_profile(day):
    return json.loads(opened_file(SOURCE, "daily", day, ".json").read_bytes())


def summaries(run_id):
    if not RUN_ID.fullmatch(run_id):
        raise ValueError("invalid replay run ID")
    run = OUTPUT / "runs" / run_id
    if run.resolve() != run or not run.is_dir():
        raise ValueError("unexpected replay output path")
    manifest = json.loads((run / "manifest.json").read_bytes())
    if manifest["run_id"] != run_id or manifest["status"] != "replay_complete":
        raise ValueError("replay run is incomplete")
    study = Study(manifest["settings"], manifest["source_run"])
    timestamp = datetime.now(timezone.utc)
    analysis_id = timestamp.strftime("%Y%m%dT%H%M%SZ") + "-" + uuid4().hex[:10]
    out = run / "analysis" / analysis_id
    out.mkdir(parents=True)
    for area in ("summary", "charts"):
        (out / area).mkdir()
    path = out / "manifest.json"
    code_files = [Path(__file__), *sorted(Path(__file__).with_name("morning").glob("*.py"))]
    state = {
        "run_id": run_id, "analysis_id": analysis_id, "started_at_utc": timestamp.isoformat(), "status": "started",
        "analysis_git_base": git(REPO, "rev-parse", "HEAD"), "analysis_sha256": {
            file.relative_to(REPO).as_posix(): sha256(file.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
            for file in code_files},
    }
    print(f"ANALYSIS {analysis_id} {out}", flush=True)
    write_json(path, state)
    deadlines = {
        case: clock(settings["exit_by"]) if settings["exit_by"] else clock(manifest["mr001_config"]["session_close"])
        for case, settings in manifest["settings"]["scenarios"].items()
    }
    excluded = set(manifest["source_unassessable_days"])
    try:
        zone_path = out / "summary" / "opportunity-zones.jsonl.gz"
        with gzip.open(zone_path, "xt", encoding="utf-8", compresslevel=3, newline="\n") as zones:
            for day in manifest["days"]:
                rows = list(replay_rows(run, day))
                validate(rows, deadlines, manifest["replay_checks"][day]["scheduled_candidates"])
                for zone in study.observe(day, rows, day not in excluded):
                    zones.write(json_text(zone) + "\n")
                if len(study.daily) % 20 == 0 or len(study.daily) == len(manifest["days"]):
                    print(f"{len(study.daily)}/{len(manifest['days'])} analyzed through {day}", flush=True)
        result = study.summarize()
        result["matched_comparison_minimum_20_each"] = pairs(result)
        result["run_id"] = run_id
        result["analysis_id"] = analysis_id
        result["examples"] = [
            {"date": example["date"], "direction": side, "quality": quality, "entry_et": example["row"]["entry_et"],
             "exit_et": example["event"]["baseline"]["exit_et"], "policy": example["policy"],
             "net_pnl_dollars": example["event"]["baseline"]["net_pnl_dollars"],
             "mae_dollars": example["event"]["baseline"]["mae_dollars"]}
            for (side, quality), example in study.examples.items()
        ]
        target = out / "summary"
        write_json(target / "overview.json", result)
        write_json(target / "daily-coverage.json", study.daily)
        for field in ("segment_stats", "time_bins", "cumulative", "first_bins", "matched_risk"):
            csv_rows(target, field.replace("_", "-") + ".csv", result[field])
        for method in ("earliest", "quality"):
            csv_rows(target, f"representative-{method}.csv", study.selections[method])
            entries = study.selections[method]
            for day in manifest["days"]:
                daily = [item for item in entries if item["date"] == day]
                if (len(daily) > 2 or len({item["zone"] for item in daily}) != len(daily)
                        or any(b["entry_second"] < a["latest_scenario_exit_second"] for a, b in zip(daily, daily[1:]))):
                    raise ValueError(f"invalid representative intervals, {method} {day}")
        charts(out / "charts", result, study, source_profile)
        svg_paths = sorted((out / "charts").glob("*.svg"))
        for svg in svg_paths:
            ElementTree.parse(svg)
        state["chart_count"] = len(svg_paths)
        state["audited_profiles"] = len(study.daily)
        state["status"] = "completed"
    except BaseException as error:
        state["status"] = "failed"
        state["error"] = str(error)
        raise
    finally:
        state["finished_at_utc"] = datetime.now(timezone.utc).isoformat()
        write_json(path, state)
    print(f"Completed analysis {analysis_id}. {state['chart_count']} SVGs validated.", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", required=True)
    summaries(parser.parse_args().run)
