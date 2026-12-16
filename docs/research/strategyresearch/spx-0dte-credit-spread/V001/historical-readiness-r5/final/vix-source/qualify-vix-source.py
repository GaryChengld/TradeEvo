"""Read the pinned VIX archive for source-only evidence. Values are never written to Git."""
import argparse
from collections import Counter
import json
import math
from pathlib import Path
import runpy

HERE = Path(__file__).resolve().parent
PREVIOUS = runpy.run_path(str(HERE.parent / "qualify-supplemental-sources.py"))
digest = PREVIOUS["digest"]
minutes = PREVIOUS["minutes"]
diagnostics = PREVIOUS["diagnostics"]


def finite(value):
    return type(value) in (int, float) and math.isfinite(value)


def classify(row):
    vix = row.get("vix")
    if vix is None:
        return "MISSING_VIX", None
    if not finite(vix):
        return "OTHER_INVALID_VALUE", "NON_NUMERIC_OR_NONFINITE"
    if not 1 <= vix <= 150:
        if -5000 <= vix <= 5000 and (
            float(vix).is_integer() or (finite(row.get("add")) and vix == row["add"])
        ):
            return "SUSPECTED_ADD_SHIFT", "OUTSIDE_PRODUCER_VIX_ENVELOPE_WITH_ADD_COMPATIBLE_SHAPE"
        return "OTHER_INVALID_VALUE", "OUTSIDE_PRODUCER_VIX_ENVELOPE_WITHOUT_ADD_SIGNATURE"
    if finite(row.get("add")) and vix == row["add"]:
        return "VALID_VIX", "AMBIGUOUS_IN_RANGE_VIX_EQUALS_ADD"
    return "VALID_VIX", None


def coverage_delta(before, after):
    result = {}
    for delay in (30, 90):
        key = f"diagnostic{delay}s"
        result[key] = {
            "rulerLost": before[key]["ruler"] and not after[key]["ruler"],
            "decisionWindowsLost": sorted(set(after[key]["missingDecisions"]) - before[key]["missingDecisions"].keys()),
            "adapterWindowsLost": sorted(set(after[key]["missingAdapter"]) - before[key]["missingAdapter"].keys()),
        }
    return result


def prior_candidates(rows, slot, labelled):
    if slot is None:
        return []
    return [idx for idx in labelled.get(slot - 5, []) if classify(rows[idx])[0] == "VALID_VIX"]


def audit(archive, private_evidence):
    population_path = HERE.parent.parent / "population-and-pm-series.json"
    data = population_path.read_bytes().replace(b"\r\n", b"\n")
    if digest(data) != PREVIOUS["POPULATION_DIGEST"]:
        raise ValueError("Population digest mismatch")
    population = json.loads(data)
    prior_data = (HERE.parent / "vix-capture-coverage.json").read_bytes().replace(b"\r\n", b"\n")
    if digest(prior_data) != "ecc55c1d7e3b980095bac4b87c51bf48b0fe72199df75562c9c8b40031c1905f":
        raise ValueError("Prior source diagnostic digest mismatch")
    prior = json.loads(prior_data)
    aggregate = Counter()
    totals = {}
    case_dates = {}
    date_status = {}
    cadence = Counter()
    for day, session in sorted(population["dates"].items()):
        expected = session["archiveSha256"]
        payload = archive / f"{day}.json"
        if expected is None:
            if payload.exists():
                raise ValueError(f"Archive presence differs: {day}")
            date_status[day] = "ABSENT_FILE" if session["calendar"] == "NORMAL" else "CALENDAR_CLOSED"
            continue
        data = payload.read_bytes()
        if digest(data) != expected:
            raise ValueError(f"Archive digest mismatch: {day}")
        rows = json.loads(data)["market_data"].get("other_indexes_history", [])
        date_status[day] = "UNQUALIFIED_CAPTURE_CLOCK" if rows else "NO_INDEX_HISTORY"
        before = diagnostics(rows)
        if any(before[k] != prior[day][k] for k in ("diagnostic30s", "diagnostic90s", "total")):
            raise ValueError(f"Previous source diagnostic changed: {day}")
        by_label = {}
        for ordinal, row in enumerate(rows):
            slot = minutes(row.get("time"))
            if slot is not None:
                by_label.setdefault(slot, []).append(ordinal)
        rth = sorted(slot for slot in by_label if 570 <= slot < 960)
        cadence.update(b - a for a, b in zip(rth, rth[1:]))
        masked = []
        cases = []
        for ordinal, row in enumerate(rows):
            category, reason = classify(row)
            aggregate[category] += 1
            masked.append(row if category == "VALID_VIX" else {**row, "vix": None})
            if category in ("SUSPECTED_ADD_SHIFT", "OTHER_INVALID_VALUE") or reason:
                slot = minutes(row.get("time"))
                preceding = prior_candidates(rows, slot, by_label)
                cases.append({
                    "sourceOrdinal": ordinal, "archivedLabel": row.get("time"), "originalVix": row.get("vix"),
                    "correspondingAdd": row.get("add"), "correspondingTick": row.get("tick"),
                    "classification": category, "reason": reason, "sourceSha256": expected,
                    "qualifiedClock": False, "modeledAvailability": None, "appliedDisposition": "NO_ARCHIVE_CHANGE",
                    "candidatePriorRows": [
                        {"sourceOrdinal": idx, "originalLabel": rows[idx].get("time"), "labelGapMinutes": 5}
                        for idx in preceding
                    ],
                })
                if category == "SUSPECTED_ADD_SHIFT":
                    aggregate["SUSPECT_PREVIOUSLY_VALUE_VALID"] += row["vix"] > 0
                    aggregate["SUSPECT_PREVIOUSLY_INVALID"] += row["vix"] <= 0
                    aggregate["SUSPECT_PRIOR_EXACT_5M"] += bool(preceding)
                    aggregate["SUSPECT_PRIOR_5M_AT_ADAPTER_NOMINAL"] += bool(
                        preceding and slot is not None and 575 <= slot <= 955 and slot % 5 == 0
                    )
                    aggregate["SUSPECT_PRIOR_5M_AT_DECISION_NOMINAL"] += bool(
                        preceding and slot is not None and 600 <= slot <= 720 and slot % 5 == 0
                    )
                    evidence = "MISSING_ADD" if row.get("add") is None else "SAME_ROW_ADD_EQUALS_VIX" if (
                        row["add"] == row["vix"]
                    ) else "SAME_ROW_ADD_DIFFERS"
                    aggregate[evidence] += 1
                    aggregate["SUSPECT_MATCHES_NEIGHBOR_ADD_5M"] += any(
                        rows[idx].get("add") == row["vix"]
                        for near in (slot - 5, slot + 5) for idx in by_label.get(near, [])
                    ) if slot is not None else 0
                    case_dates.setdefault(day, Counter())["suspected"] += 1
                elif reason == "AMBIGUOUS_IN_RANGE_VIX_EQUALS_ADD":
                    aggregate["AMBIGUOUS_IN_RANGE"] += 1
                    case_dates.setdefault(day, Counter())["ambiguous"] += 1
        after = diagnostics(masked)
        if cases:
            private_evidence[day] = {"cases": cases, "candidateWindowLosses": coverage_delta(before, after)}
        for variant, result in (("prior", before), ("mask_suspects", after)):
            for delay in (30, 90):
                key = f"diagnostic{delay}s"
                target = totals.setdefault(f"{variant}_{delay}s", Counter())
                current = result[key]
                target["covered_rulers"] += current["ruler"]
                for field in ("missingDecisions", "missingAdapter"):
                    missing = current[field]
                    target[field] += len(missing)
                    target[f"files_with_all_{field.removeprefix('missing')}"] += not missing
                    for reason, count in Counter(missing.values()).items():
                        target[f"{field}_{reason}"] += count
    result = {
        "classification": dict(aggregate),
        "dateCounts": case_dates,
        "dateStatus": date_status,
        "rthObservedLabelGaps": dict(cadence),
        "candidateWindowDiagnostics": totals,
        "qualifiedClockRows": 0,
        "confirmedAddShiftRows": 0,
        "newClockConventionApplied": False,
    }
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("archive", type=Path)
    parser.add_argument("controlled_output", type=Path, help="Use a directory outside the Git worktree")
    args = parser.parse_args()
    workspace = HERE.parents[7]
    if args.controlled_output.resolve().is_relative_to(workspace):
        raise SystemExit("Keep restricted row evidence outside the Git worktree")
    args.controlled_output.mkdir(parents=True, exist_ok=True)
    evidence = {}
    summary = audit(args.archive, evidence)
    for name, item in (("vix-add-shift-source-summary.json", summary), ("restricted-vix-quality-evidence.json", evidence)):
        (args.controlled_output / name).write_bytes((json.dumps(item, indent=2, sort_keys=True) + "\n").encode())
    print(json.dumps(summary, indent=2, sort_keys=True))
