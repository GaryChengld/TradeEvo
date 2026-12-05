"""Audit fixed, already-opened MR001 metadata without opening source data."""

import argparse
from collections import Counter
from datetime import datetime, time, timezone
from hashlib import sha256
import json
from pathlib import Path
from uuid import uuid4

SHARED = Path(r"C:\Workspaces\sharedData\ODTE-SPX\market-research")
MR001 = SHARED / "phase-01-opportunity-discovery" / "runs" / "20261204T165424Z-0838c836e1"
MR002 = SHARED / "morning-opportunity-analysis" / "runs" / "20261204T174926Z-c13838f08a"
OUTPUT = SHARED / "MR008-context-data-readiness"
FIRST = "2026-04-01"
LAST = "2026-11-24"
INDICATORS = ("vix", "add", "tick")


def digest(blob):
    return sha256(blob).hexdigest()


def checked_file(path):
    if path.resolve() != path or not path.is_file():
        raise ValueError(f"expected a regular generated file: {path}")
    return path.read_bytes()


def opened_sources():
    manifest = checked_file(MR001 / "manifest.json")
    audit = checked_file(MR002 / "timestamp-audit.json")
    coverage = json.loads(audit)
    source = json.loads(manifest)
    days = sorted(coverage["source_files"])
    if (coverage["status"] != "passed" or coverage["through"] != LAST
            or coverage["source_run"] != MR001.name or coverage["source_manifest_sha256"] != digest(manifest)
            or not source["source_files_clean"] or set(days) != set(source["selection"])
            or len(days) != 148 or days[0] != FIRST or days[-1] != LAST):
        raise ValueError("unexpected authorized sample")
    for day in days:
        if datetime.fromisoformat(day).date().isoformat() != day or not FIRST <= day <= LAST:
            raise ValueError("invalid or unauthorized date")
    return {d: coverage["source_files"][d]["daily_sha256"] for d in days}, {
        "mr001_manifest": digest(manifest), "mr002_timestamp_audit": digest(audit)}


def availability(rows):
    return {f"{key}_present": sum(row[key] is not None for row in rows) for key in INDICATORS}


def repeats(rows, key):
    known = repeats = 0
    for first, second in zip(rows, rows[1:]):
        if first[key] is not None and second[key] is not None:
            known += 1
            repeats += first[key] == second[key]
    return {f"{key}_adjacent_known": known, f"{key}_adjacent_equal": repeats}


def gamma_quality(day, record):
    if not record:
        return "no_gex"
    marker = record.get("timestamp")
    try:
        when = datetime.fromisoformat(marker)
    except (ValueError, TypeError):
        return "invalid_marker"
    if when.utcoffset() is None:
        return "no_offset"
    if when.date().isoformat() != day:
        return "wrong_session_date"
    if when.time() < time(10):
        return "same_date_before_1000"
    if when.time() < time(12):
        return "same_date_1000_to_1200"
    return "same_date_from_1200"


def day_metadata(day, profile):
    inv = profile["data"]
    rows = list(profile["observations"].values())
    slots = rows[:-1]
    morning = [r for r in rows if 36000 <= r["at"] < 43200]
    core = [r for r in morning if r["at"] < 39600]
    if (day != inv["date"] or profile["run_id"] != MR001.name or len(rows) != inv["expected_candles"]
            or len(morning) != 24 or len(core) != 12):
        raise ValueError(f"unexpected source coverage for {day}")
    present = [r["candle"] for r in rows if r["candle"] is not None]
    gamma = profile.get("gamma_source") or {}
    counts = Counter(expected_spx=len(rows), spx_present=len(present), expected_indicators=len(slots),
                     vix_raw_present=sum(r["vix_raw"] is not None for r in slots),
                     vwap_present=sum(r["vwap"] is not None for r in present),
                     volume_present=sum(r["spy_volume"] is not None for r in present),
                     zero_spy_volume=sum(r["spy_volume"] == 0 for r in present),
                     complete_opening_range=int(inv["complete_opening_range"]),
                     spx_first_0935=int(inv["first_candle_label_et"] == "09:35"),
                     separate_close_print=int(inv["separate_close_print"]),
                     gamma_gex_sessions=int(bool(gamma)),
                     gamma_primary_marker_eligible_sessions=int(any(r["gamma_summary_timestamp_eligible"] for r in morning)),
                     gamma_core_marker_eligible_sessions=int(any(r["gamma_summary_timestamp_eligible"] for r in core)),
                     gamma_primary_marker_eligible_slots=sum(r["gamma_summary_timestamp_eligible"] for r in morning),
                     gamma_core_marker_eligible_slots=sum(r["gamma_summary_timestamp_eligible"] for r in core))
    counts.update(availability(slots))
    for field in INDICATORS:
        counts.update(repeats(slots, field))
    for name, part in (("primary", morning), ("core", core)):
        counts[f"{name}_expected"] = len(part)
        counts[f"{name}_spx_present"] = sum(r["candle"] is not None for r in part)
        counts.update({f"{name}_{k}": v for k, v in availability(part).items()})
    if counts["spx_present"] != inv["valid_candles"] or any(
            counts[f"{k}_present"] != inv["field_coverage"][k] for k in (*INDICATORS, "vwap")):
        raise ValueError(f"coverage does not reconcile for {day}")
    return {"date": day, "coverage": dict(counts),
            "vix_status": dict(Counter(r["vix_status"] for r in slots)),
            "gamma_marker": gamma_quality(day, gamma),
            "gamma_field_keys": sorted(gamma.get("fields", {})),
            "candle_field_keys": sorted(inv["candle_fields"]),
            "snapshot_counts": inv["indicator_snapshots"],
            "duplicate_candle_labels": len(inv["duplicate_candle_labels"]),
            "duplicate_indicator_labels": len(inv["duplicate_indicator_labels"]),
            "invalid_ohlc": len(inv["invalid_candle_values"])}


def audit():
    signatures, sources = opened_sources()
    daily = []
    across = Counter()
    for d, expected in signatures.items():
        blob = checked_file(MR001 / "daily" / f"{d}.json")
        if digest(blob) != expected:
            raise ValueError(f"generated profile differs from the frozen source for {d}")
        row = day_metadata(d, json.loads(blob))
        daily.append(row)
        across.update(row["coverage"])
    return {"sources_sha256": sources, "opened_dates": len(daily), "totals": dict(across),
            "gamma_marker_classes": dict(Counter(row["gamma_marker"] for row in daily)),
            "gamma_field_days": dict(Counter(key for row in daily for key in row["gamma_field_keys"])),
            "gamma_schema_counts": [[list(keys), count] for keys, count in
                                    Counter(tuple(r["gamma_field_keys"]) for r in daily).most_common()],
            "candle_schema_counts": [[list(keys), count] for keys, count in
                                     Counter(tuple(r["candle_field_keys"]) for r in daily).most_common()],
            "coverage_epochs": epochs(daily),
            "sessions_without_indicators": {k: sum(r["coverage"][f"{k}_present"] == 0 for r in daily)
                                           for k in INDICATORS},
            "daily": daily}


def epochs(daily):
    cohorts = (("before_2026-04-20", "", "2026-04-20"),
               ("2026-04-20_to_2026-09-13", "2026-04-20", "2026-09-14"),
               ("from_2026-09-14", "2026-09-14", "9999"))
    report = {}
    for name, start, stop in cohorts:
        rows = [x for x in daily if start <= x["date"] < stop]
        counts = Counter()
        status = Counter()
        for row in rows:
            counts.update(row["coverage"])
            status.update(row["vix_status"])
        report[name] = {"days": len(rows), **dict(counts), "vix_status": dict(status)}
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Write a uniquely named external audit")
    args = parser.parse_args()
    report = audit()
    payload = json.dumps(report, sort_keys=True, indent=2).encode("utf-8") + b"\n"
    if args.write:
        if OUTPUT.resolve() != OUTPUT:
            raise ValueError("unexpected generated output root")
        run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid4().hex[:10]
        root = OUTPUT / "runs" / run_id
        root.mkdir(parents=True)
        (root / "metadata-audit.json").write_bytes(payload)
        print(root)
    print(json.dumps({**{k: v for k, v in report.items() if k != "daily"}, "sha256": digest(payload)}))


if __name__ == "__main__":
    main()
