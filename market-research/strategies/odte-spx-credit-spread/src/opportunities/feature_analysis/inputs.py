"""Load and reconcile only the fingerprinted generated research parents."""

from collections import Counter, defaultdict
from datetime import datetime, timedelta
from hashlib import sha256
import gzip
import json

from morning.audit import SHARED_RESEARCH, SOURCE, opened_file
from phase1.data import clock, label
from post_open.source import EXTENDED, OUTPUT as S01_OUTPUT, PRIMARY, START, original_rows, parent, read_bytes, read_json
from summarize_post_open import noon_rows
from .features import CONTEXT_LAGS, LAGS, early_bars, indicator_context, snapshot_stack

S01_REPLAY = S01_OUTPUT / "runs" / "20261204T183722Z-b183796209"
S01_ANALYSIS = S01_REPLAY / "analysis" / "20261204T184143Z-2d048b5628"
OUTPUT = SHARED_RESEARCH / "MR003-post-opening-range-feature-analysis"
RANGES = tuple(map(clock, ("10:00", "10:15", "10:30", "10:45", "11:00", "11:30", "12:00", "12:30")))
POPULATIONS = ("stable_robust", "isolated_robust", "baseline_only", "unfavorable", "unassessable")


def gzip_records(path):
    raw = read_bytes(path)
    return [json.loads(line) for line in gzip.decompress(raw).splitlines()], sha256(raw).hexdigest()


def inputs():
    morning, audit, _, parents = parent()
    replay = read_json(S01_REPLAY / "replay-manifest.json")
    manifest = read_json(S01_ANALYSIS / "analysis-manifest.json")
    if (replay["status"] != "completed" or manifest["status"] != "completed"
            or replay["source_hashes"] != parents or replay["days"] != morning["days"]
            or manifest["run_id"] != replay["run_id"]):
        raise ValueError("MR002-S01 manifest does not match approved generated parents")
    zones, zone_hash = gzip_records(S01_ANALYSIS / "opportunity-zones.jsonl.gz")
    selections, pick_hash = gzip_records(S01_ANALYSIS / "selections.jsonl.gz")
    eligible = {"post_open": {}, "extended": {}}
    for record in zones:
        if record["category"] != "robust" or record["case"] not in eligible:
            continue
        if record["mode"] != "fixed" or record["first_second"] < START or len(record["constituents"]) == 0:
            raise ValueError("unexpected stable label scope")
        index = eligible[record["case"]]
        for ref in record["constituents"]:
            if ref in index:
                raise ValueError(f"duplicated outcome label: {ref}")
            index[ref] = record["stable"]
    flags = defaultdict(set)
    for selection in selections:
        if selection["variant"] != "post_open":
            continue
        name = {("quality", 1): "quality_one", ("quality", 2): "quality_two", ("earliest", 2): "earliest_two"}.get(
            (selection["method"], selection["limit"]))
        if name:
            for row in selection["selected"]:
                key = row["candidate_ref"] + "/" + row["policy"]
                if key not in eligible["post_open"]:
                    raise ValueError(f"selection absent from primary robust labels: {key}")
                flags[key].add(name)
    hashes = {**parents, "mr002_s01_zones": zone_hash, "mr002_s01_selections": pick_hash,
              "mr002_s01_replay": sha256(read_bytes(S01_REPLAY / "replay-manifest.json")).hexdigest(),
              "mr002_s01_analysis": sha256(read_bytes(S01_ANALYSIS / "analysis-manifest.json")).hexdigest()}
    return morning, audit, replay, manifest, eligible, flags, hashes


def segment(at):
    for lower, upper in zip(RANGES, RANGES[1:]):
        if lower <= at < upper:
            return label(lower) + "–" + label(upper)
    raise ValueError(f"outside post-Opening Range schedule: {at}")


def epoch(iso, day):
    try:
        value = datetime.fromisoformat(iso)
        if value.date().isoformat() != day or value.utcoffset() not in (timedelta(hours=-4), timedelta(hours=-5)):
            return None
        return (value.hour * 60 + value.minute) * 60 + value.second
    except (ValueError, TypeError):
        return None


def gamma_context(profile, at, spot):
    g = profile.get("gamma_source") or {}
    fields = g.get("fields") or {}
    clock_second = epoch(g.get("timestamp"), profile["data"]["date"])
    if clock_second is None or clock_second > at:
        return {"state": "unavailable_at_reported_marker", "reported_timestamp": g.get("timestamp")}
    result = {"state": "reported_marker_only", "reported_timestamp": g["timestamp"]}
    for name in ("gamma_flip", "call_wall", "put_wall"):
        level = fields.get(name)
        if spot and isinstance(level, (int, float)) and not isinstance(level, bool) and level > 0:
            result[f"spot_minus_{name}_bp"] = (spot - level) / spot * 10_000
    lo, hi = fields.get("net_gex_min"), fields.get("net_gex_max")
    if all(isinstance(value, (int, float)) and not isinstance(value, bool) for value in (lo, hi)) and lo <= hi:
        result["reported_gamma_sign"] = 1 if lo > 0 else -1 if hi < 0 else 0
    return result


def load_day(day, records):
    morning, audit, replay, manifest, eligible, flags, _ = records
    archive = opened_file(SOURCE, "daily", day, ".json")
    blob = read_bytes(archive)
    if sha256(blob).hexdigest() != audit["source_files"][day]["daily_sha256"]:
        raise ValueError(f"generated profile changed since MR002: {day}")
    profile = json.loads(blob)
    source_rows, source_digest = original_rows(day)
    if source_digest != manifest["mr002_replay_sha256_by_day"][day]:
        raise ValueError(f"generated MR002 replay changed since S01: {day}")
    noon = noon_rows(S01_REPLAY, day, replay["replay_checks"][day]["sha256"])
    admitted = [row for row in source_rows + noon if START <= row["entry_second"] < EXTENDED]
    obs = {clock(key): row for key, row in profile["observations"].items()}
    opens = early_bars(obs)
    snapshots, contexts, candidates = {}, {}, []
    seen = set()
    for row in admitted:
        nominal = clock(row["entry_et"][:5])
        mark = row["entry_second"]
        if obs[nominal]["at"] != mark or obs[nominal]["at_et"] != row["entry_et"] or row["date"] != day:
            raise ValueError(f"candidate and observed clocks disagree: {day}/{row['entry_et']}")
        key = day + "/" + row["entry_et"]
        if key not in snapshots:
            snapshots[key] = {"feature_id": key, "date": day, "at_et": row["entry_et"], "at_second": mark,
                              "segment": segment(mark), "snapshots": snapshot_stack(obs, nominal, mark)}
            contexts[key] = {
                "feature_id": key,
                "indicator_source_lag_sensitivity": {
                    str(delay): {str(lag): indicator_context(obs, nominal - lag * 60, delay)
                                 for lag in (0, 5, 10, 15, 30)} for delay in CONTEXT_LAGS},
                "gamma_by_lag_minutes": {
                    str(lag): gamma_context(profile, mark - lag * 60, snapshots[key]["snapshots"][str(lag)]["spx"])
                    for lag in LAGS},
            }
        ref = row["candidate_ref"]
        for policy, event in row["events"].items():
            cid = ref + "/" + policy
            if cid in seen:
                raise ValueError(f"duplicate candidate-policy cell: {cid}")
            seen.add(cid)
            variant = "post_open" if mark < PRIMARY else "extended"
            stable = eligible[variant].get(cid)
            if bool(event["robust"]) != (stable is not None):
                raise ValueError(f"robust parent population discrepancy: {cid}")
            category = ("stable_robust" if stable else "isolated_robust") if stable is not None else (
                "baseline_only" if event["status"] == "favorable" else event["status"])
            if category not in POPULATIONS:
                raise ValueError(f"unexpected parent label: {category}")
            baseline, stress = event["baseline"], event["conservative"]
            for result in (baseline, stress):
                if result and not mark < result["exit_second"] < clock("13:00"):
                    raise ValueError(f"parent trade exits outside frozen interval: {cid}")
            candidates.append({"candidate_id": cid, "feature_id": key, "date": day, "entry_second": mark,
                               "segment": segment(mark), "side": row["direction"], "spread": row["spread_id"],
                               "policy": policy, "scope": "core" if mark < clock("11:00") else (
                                   "primary_remainder" if mark < PRIMARY else "extension_comparison"),
                               "population": category, "selection_flags": sorted(flags.get(cid, ())),
                               "paired_assessable": event["paired_assessable"],
                               "baseline": baseline, "conservative": stress})
    counts = Counter(row["population"] for row in candidates if row["entry_second"] < PRIMARY)
    daily = {
        "date": day, "parent_analyzable": day not in morning["source_unassessable_days"],
        "opening_observed_bars": len(opens), "primary_counts": dict(counts),
        "opening_observations": [
            {"nominal_et": label(stamp), **obs.get(stamp, {})}
            for stamp in range(clock("09:35"), START + 1, 300)],
        "original_pre_open_robust": sum(event["robust"] for row in source_rows if row["entry_second"] < START
                                      for event in row["events"].values()),
        "available_plot_marks": [{"at_second": row["at"], "candle": row["candle"]}
                                 for t, row in sorted(obs.items()) if t <= clock("13:00")],
    }
    return snapshots, contexts, candidates, daily
