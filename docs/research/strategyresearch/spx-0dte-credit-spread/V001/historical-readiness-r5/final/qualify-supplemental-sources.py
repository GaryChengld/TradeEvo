"""Build OD-H03 source diagnostics and OD-H04 identities. No strategy or settlement values are read."""
import argparse
from collections import Counter
from datetime import date, timedelta
import hashlib
import json
from pathlib import Path
import re

PARENT = Path(__file__).resolve().parent.parent
POPULATION_DIGEST = "090b7d57c6587fe969e43d3a6ffbffb1605ec00d7144f1124976c9aed497047e"
EASTERN = "America/New_York"
HOLIDAYS = {date.fromisoformat(x) for x in (
    "2026-04-03", "2026-05-25", "2026-06-19", "2026-07-03", "2026-09-07", "2026-11-26",
)}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def is_session(day):
    return day.weekday() < 5 and day not in HOLIDAYS


def expiry_rule(day):
    next_session = day + timedelta(days=1)
    while not is_session(next_session):
        next_session += timedelta(days=1)
    if next_session.month != day.month:
        return ("END_OF_MONTH_QUARTER_END" if day.month in {3, 6, 9, 12} else "END_OF_MONTH", [])
    friday = day + timedelta(days=(4 - day.weekday()) % 7)
    if 15 <= friday.day <= 21 and (day == friday or (friday in HOLIDAYS and day == friday - timedelta(days=1))):
        return ("THIRD_FRIDAY_PM", ["THIRD_FRIDAY_HOLIDAY_PREVIOUS_SESSION"] if day != friday else [])
    exceptions = []
    if day.weekday() == 3 and day + timedelta(days=1) in HOLIDAYS:
        exceptions.append("FRIDAY_HOLIDAY_WEEKLY_PREVIOUS_SESSION")
    if day.weekday() == 1 and day - timedelta(days=1) in HOLIDAYS:
        exceptions.append("MONDAY_HOLIDAY_WEEKLY_NEXT_SESSION_COLLISION_SINGLE_SPXW_KEY")
    return ("WEEKLY_PM", exceptions)


def minutes(label):
    label = label.strip().replace("\uFF1A", ":") if isinstance(label, str) else ""
    if not re.fullmatch(r"(?:[01]?\d|2[0-3]):[0-5]\d", label):
        return None
    hour, minute = map(int, label.split(":"))
    return hour * 60 + minute


def diagnostics(rows):
    groups = {}
    counts = Counter(total=len(rows), qualified=0)
    for row in rows:
        slot, value = minutes(row.get("time")), row.get("vix")
        if slot is None:
            counts["malformedLabel"] += 1
        if value is None:
            counts["absentOrNull"] += 1
        elif type(value) not in (int, float) or not 0 < value < float("inf"):
            counts["invalidValue"] += 1
        elif slot is not None:
            groups.setdefault(slot, []).append(value)
    counts["duplicateRows"] = sum(len(g) - 1 for g in groups.values())
    counts["conflictingLabels"] = sum(len(set(g)) > 1 for g in groups.values())
    counts["validValueUnqualifiedClock"] = sum(map(len, groups.values()))
    eligible = [slot * 60 for slot, values in groups.items() if len(set(values)) == 1]

    def has_point(start, end, cutoff, delay):
        return any(start <= point <= end and point + delay <= cutoff for point in eligible)

    def windows(start, stop, delay):
        missing = {}
        for time in range(start, stop + 1, 5):
            nominal = time * 60
            if not has_point(nominal - 600, nominal + 60, nominal + 60, delay):
                reason = ("PROXY_DELAY_AFTER_CUTOFF" if any(nominal - 600 <= x <= nominal + 60
                                                          for x in eligible) else "NO_VALID_LABEL_IN_WINDOW")
                missing[f"{time//60:02}:{time%60:02}"] = reason
        return missing

    out = dict(counts)
    for delay in (30, 90):
        out[f"diagnostic{delay}s"] = dict(
            ruler=has_point(575*60, 595*60, 601*60, delay),
            missingDecisions=windows(600, 720, delay),
            missingAdapter=windows(575, 955, delay),
        )
    return out


def main():
    flags = argparse.ArgumentParser()
    flags.add_argument("archive", type=Path)
    flags.add_argument("output", type=Path)
    args = flags.parse_args()
    population_bytes = (PARENT / "population-and-pm-series.json").read_bytes().replace(b"\r\n", b"\n")
    assert digest(population_bytes) == POPULATION_DIGEST
    population = json.loads(population_bytes)
    mapping, coverage = {}, {}
    for key, session in sorted(population["dates"].items()):
        day = date.fromisoformat(key)
        path = args.archive / f"{day}.json"
        assert is_session(day) == (session["calendar"] == "NORMAL")
        if session["calendar"] == "NORMAL":
            rule, exceptions = expiry_rule(day)
            series = f"SPXW:{day}:PM"
            mapping[key] = dict(seriesId=series, expiration=key, expirationType="PM", rule=rule,
                                exceptions=exceptions, modeledAvailableAt=day.isoformat() + "T09:30:00",
                                zone=EASTERN,
                                status="RULE_BASED_MODELED", listingTime="UNKNOWN", actualStrikes="UNKNOWN")
        if session["archiveSha256"] is None:
            assert not path.exists()
            coverage[key] = {"status": "CLOSED" if key not in mapping else "ABSENT_FILE"}
            continue
        raw = path.read_bytes()
        assert digest(raw) == session["archiveSha256"]
        market = json.loads(raw)["market_data"]
        coverage[key] = dict(status="CLOCK_UNQUALIFIED", historyPresent="other_indexes_history" in market,
                             **diagnostics(market.get("other_indexes_history", [])))
    # Reconcile independently generated identity and rule category only after the full mapping is built.
    for key, row in mapping.items():
        official = population["series"].get(key, {})
        table = "S" if row["rule"] == "THIRD_FRIDAY_PM" else "M" if row["rule"].startswith("END_OF_MONTH") else "W"
        row["retrospectiveReconciliation"] = ("MATCHED" if (row["seriesId"], table)
                                               == (official.get("seriesId"), official.get("table")) else "UNRESOLVED")
    assert len(mapping) == 165 and len(coverage) == 238
    for name, result in (("modeled-pm-eligibility.json", mapping), ("vix-capture-coverage.json", coverage)):
        (args.output / name).write_bytes((json.dumps(result, indent=2, sort_keys=True) + "\n").encode())


if __name__ == "__main__":
    main()
