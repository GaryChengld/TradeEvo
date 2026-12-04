"""Analyze filtered Scenario B and its targeted noon extension from generated datasets."""

import argparse
from collections import defaultdict
from datetime import datetime, timezone
import gzip
from hashlib import sha256
import json
from pathlib import Path
from uuid import uuid4
from xml.etree import ElementTree

from morning.audit import opened_file
from morning.metrics import Cell
from phase1.data import clock, label
from phase1.pricing import git
from phase1.reporting import json_text, write_json
from post_open.analysis import METHODS, VARIANTS, cells_from, restrict, selection, state_for, validate_selection
from post_open.source import CUTOFFS, EXTENDED, OPEN, OUTPUT, PRIMARY, RUN_ID, SEGMENTS, START, original_rows, parent
from post_open.summary import candidate_stats, case_summary, changes, coverage, first_summary, selection_time_bins
from run_morning import REPO
from summarize_morning import csv_rows


BOUNDS = {"original": (OPEN, PRIMARY), "post_open": (START, PRIMARY), "extended": (START, EXTENDED)}


def segment_id(lower, upper):
    return f"{label(lower)}–{label(upper)}"


def noon_rows(run, day, digest):
    path = opened_file(run, "noon", day, ".jsonl.gz")
    blob = path.read_bytes()
    if sha256(blob).hexdigest() != digest:
        raise ValueError(f"noon replay hash failure: {day}")
    rows = [json.loads(line) for line in gzip.decompress(blob).splitlines()]
    if any(row["date"] != day or not PRIMARY <= row["entry_second"] < EXTENDED for row in rows):
        raise ValueError(f"noon replay scope failure: {day}")
    return rows


def check_original(original, expected):
    fixed = expected["cases"]["B"]["fixed"]
    if ([original[k] for k in ("baseline", "robust", "robust_zones", "stable_robust_zones", "two_robust")]
            != [fixed["any_favorable"], fixed["any_robust"], fixed["zones"]["robust"],
                fixed["zones"]["robust_stable"], fixed["primary_morning"]["two_distinct_robust"]]):
        raise ValueError("unfiltered original Scenario B does not reproduce the parent counts")
    for method in METHODS:
        prior = expected["selections"][method]
        current = original["selections"][f"{method}_2"]
        if any(current[f"{key}_days"] != prior[f"days_with_{key}"] for key in ("zero", "one", "two")):
            raise ValueError(f"original Scenario B {method} representatives do not match MR002")


def code_hashes():
    paths = [Path(__file__).resolve(), *sorted(Path(__file__).resolve().with_name("post_open").glob("*.py")),
             Path(__file__).resolve().with_name("morning") / "zones.py",
             Path(__file__).resolve().with_name("morning") / "metrics.py",
             Path(__file__).resolve().with_name("morning") / "charts.py"]
    return {path.relative_to(REPO).as_posix(): sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
            for path in paths}


def compute(run, out, replay, source, expected):
    segments = [tuple(map(clock, pair)) for pair in zip(SEGMENTS, SEGMENTS[1:])]
    quarter_hours = [(at, at + 900) for at in range(START, EXTENDED, 900)]
    half_hours = [(at, at + 1800) for at in range(START, EXTENDED, 1800)]
    comparisons = sorted(set(segments + quarter_hours + half_hours))
    start_times = {label(at): set() for at in map(clock, CUTOFFS)}
    daily, records, zones, windows, selection_rows = [], [], [], [], []
    accum = defaultdict(list)
    segment_days = defaultdict(list)
    model_items = defaultdict(list)
    event_counts = defaultdict(Cell)
    source_hashes = {}
    excluded = set(source["source_unassessable_days"])
    for day in replay["days"]:
        old, source_hashes[day] = original_rows(day)
        checks = replay["replay_checks"][day]
        noon = noon_rows(run, day, checks["sha256"])
        config = source["mr001_config"]
        old_expected = (PRIMARY - OPEN) // 300 - 1
        next_expected = (EXTENDED - PRIMARY) // 300
        if (len(old) != old_expected * len(config["spreads"]) * 2
                or len(noon) != checks["scheduled_candidates"]
                or len(noon) != next_expected * len(config["spreads"]) * 2):
            raise ValueError(f"candidate count mismatch: {day}")
        active = day not in excluded
        full = cells_from(old + noon, OPEN, EXTENDED)
        actual = {"date": day, "parent_analyzable": active, "variants": {}, "cutoffs": {}}
        for variant, (start, stop) in BOUNDS.items():
            subset = restrict(full, start, stop)
            state, eligible, day_zones, day_windows = state_for(day, variant, subset, detail=True)
            actual["variants"][variant] = state
            zones.extend(day_zones)
            windows.extend(day_windows)
            for row, _, event in subset:
                event_counts[variant].observe(day, event)
                if event["robust"] and active:
                    model_items[variant].append(event)
            for method in METHODS:
                for limit in (1, 2):
                    record = selection(day, variant, eligible, method, limit)
                    validate_selection(record, start, stop)
                    records.append(record)
                    for rank, item in enumerate(record["selected"], 1):
                        selection_rows.append({"date": day, "variant": variant, "method": method, "limit": limit,
                                               "rank": rank, **item})
        for t in CUTOFFS:
            subset = restrict(full, START, clock(t))
            actual["cutoffs"][t] = actual["variants"]["post_open"] if t == "12:00" else (
                actual["variants"]["extended"] if t == "12:30" else state_for(day, t, subset)[0])
            if active and actual["cutoffs"][t]["robust"]:
                start_times[t].add(day)
        for a, b in comparisons:
            subset = restrict(full, a, b)
            accum[a, b].extend(subset)
            if active:
                segment_days[a, b].append(state_for(day, segment_id(a, b), subset)[0])
        daily.append(actual)
        if len(daily) % 25 == 0 or len(daily) == len(replay["days"]):
            print(f"{len(daily)}/{len(replay['days'])} dates analyzed through {day}", flush=True)

    active = [day for day in daily if day["parent_analyzable"]]
    active_selections = [item for item in records if item["date"] not in excluded]
    summaries = {name: case_summary(active, name, active_selections, model_items[name], event_counts[name])
                 for name in VARIANTS}
    if len(replay["days"]) == len(source["days"]):
        if len(active) != expected["opened_analyzable_days"]:
            raise ValueError("conditional denominator does not match parent")
        check_original(summaries["original"], expected)
    cumulative = [{"before_et": t, **coverage([day["cutoffs"][t] for day in active])} for t in CUTOFFS]
    if any(row["robust"] != len(start_times[row["before_et"]]) for row in cumulative):
        raise ValueError("first robust dates disagree with cutoff coverage")
    rates = {}
    for a, b in comparisons:
        key = segment_id(a, b)
        daily_states = segment_days[a, b]
        rates[key] = {"segment_et": key, "start_et": label(a), "end_et": label(b),
                      **candidate_stats(accum[a, b]), "coverage": coverage(daily_states),
                      "stable_robust_zones": sum(row["stable_robust_zones"] for row in daily_states)}
    by_cut = [[rates[segment_id(a, b)] for a, b in group] for group in (segments, quarter_hours, half_hours)]
    firsts = []
    for name in VARIANTS:
        _, rows = first_summary([day["variants"][name] for day in active])
        firsts.extend({"variant": name, **row} for row in rows)
    times = []
    for name in VARIANTS:
        for method in METHODS:
            for limit in (1, 2):
                kind = [x for x in active_selections if x["method"] == method and x["limit"] == limit and x["variant"] == name]
                times.extend({"variant": name, "method": method, "limit": limit, **row} for row in selection_time_bins(kind))
    losses = {
        flag: [{"date": day["date"], "after_assessable": day["variants"]["post_open"]["assessable"],
                "after_jointly_assessable": day["variants"]["post_open"]["paired_assessable"],
                "scheduled_slots": day["variants"]["post_open"]["scheduled_slots"],
                "assessable_slots": day["variants"]["post_open"]["assessable_slots"],
                "paired_slots": day["variants"]["post_open"]["paired_slots"],
                "insufficient_coverage_for_absence": day["variants"]["post_open"][coverage_key]}
               for day in active if day["variants"]["original"][flag] and not day["variants"]["post_open"][flag]]
        for flag, coverage_key in (("baseline", "insufficient_baseline_absence"), ("robust", "insufficient_robust_absence"))
    }
    overview = {"opened_days": len(daily), "analyzable_days": len(active), "cases": summaries, "cumulative": cumulative,
                "segments": by_cut[0], "quarter_hours": by_cut[1], "half_hours": by_cut[2],
                "comparison": changes(summaries["original"], summaries["post_open"]), "losses": losses,
                "scheduled_liquidation_et": next(iter(replay["replay_checks"].values()))["liquidation_et"],
                "parent_unassessable_days": sorted(set(replay["days"]) & excluded), "run_id": replay["run_id"],
                "targeted_replay_candidates": sum(x["scheduled_candidates"] for x in replay["replay_checks"].values()),
                "targeted_replay_prefixes": sum(x["reconstructed_prefixes"] for x in replay["replay_checks"].values())}
    write_json(out / "overview.json", overview)
    write_json(out / "daily.json", daily)
    for filename, rows in (("cumulative", cumulative), ("segments", by_cut[0]), ("quarter-hours", by_cut[1]),
                           ("half-hours", by_cut[2]), ("first-opportunity-bins", firsts),
                           ("selection-time-bins", times), ("representative-trades", selection_rows)):
        csv_rows(out, filename + ".csv", rows)
    for name, rows in (("opportunity-zones", zones), ("cohort-windows", windows), ("selections", records)):
        with gzip.open(out / f"{name}.jsonl.gz", "xt", encoding="utf-8", newline="\n", compresslevel=3) as stream:
            for row in rows:
                stream.write(json_text(row) + "\n")
    return overview, firsts, records, zones, source_hashes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", required=True)
    args = parser.parse_args()
    if not RUN_ID.fullmatch(args.run):
        raise ValueError("invalid supplemental run ID")
    run = OUTPUT / "runs" / args.run
    if run.resolve() != run or not run.is_dir():
        raise ValueError("unexpected output path")
    replay = json.loads((run / "replay-manifest.json").read_bytes())
    source, audit, expected, hashes = parent()
    if replay["status"] != "completed" or replay["source_hashes"] != hashes or not set(replay["days"]) <= set(source["days"]):
        raise ValueError("replay provenance mismatch")
    now = datetime.now(timezone.utc)
    identifier = now.strftime("%Y%m%dT%H%M%SZ") + "-" + uuid4().hex[:10]
    out = run / "analysis" / identifier
    (out / "charts").mkdir(parents=True)
    state = {"run_id": args.run, "analysis_id": identifier, "started_utc": now.isoformat(), "status": "started",
             "source_code_base": git(REPO, "rev-parse", "HEAD"), "source_code_sha256": code_hashes()}
    manifest = out / "analysis-manifest.json"
    write_json(manifest, state)
    print(f"ANALYSIS {identifier} {out}", flush=True)
    try:
        overview, firsts, records, zones, sources = compute(run, out, replay, source, expected)
        from post_open.charts import charts
        charts(out / "charts", overview, firsts, records, zones, audit)
        svgs = list((out / "charts").glob("*.svg"))
        for path in svgs:
            ElementTree.parse(path)
        if code_hashes() != state["source_code_sha256"] or parent()[3] != hashes:
            raise ValueError("analysis source or parent manifests changed")
        state.update({"chart_count": len(svgs), "mr002_replay_sha256_by_day": sources, "status": "completed"})
    except BaseException as error:
        state["status"] = "failed"
        state["error"] = str(error)
        raise
    finally:
        state["finished_utc"] = datetime.now(timezone.utc).isoformat()
        write_json(manifest, state)
    print(f"Completed {identifier}. {state['chart_count']} SVGs verified.", flush=True)


if __name__ == "__main__":
    main()
