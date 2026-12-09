"""Verify released support artifacts and count common evaluation populations."""
from collections import defaultdict
from pathlib import Path
import sys

from iracs.artifacts import canonical, read_verified, sha, strict_json
from iracs.calendar import authorized_calendar
from iracs.census_contract import AVAILABILITY, FAMILIES, validate_availability
from iracs.release import Journal, PHASES, validate_support
from iracs.support import VERSION

ROOT = Path(__file__).resolve().parents[1]
ACTIVE = Path("/home/gary/iracs-data")
PRIMARY = "IR009-S01-001"
S01_SEAL = "97f87247b914bbfaabb77034ce369d896d4837a31be77199820c62e0455aed78"


def read_population(journal, settings):
    marks = defaultdict(list)
    expected = {(pool, profile, limit, family) for pool in journal.configuration["pools"]
                for profile, limit in settings for family in (*FAMILIES, "REF_REFALL")}
    families = {**FAMILIES, "REF_REFALL": ("REF", "REF-ALL")}
    previous = None
    for day in journal.dates:
        parent = previous
        receipts = {}
        for phase in PHASES:
            identity, receipt = journal._receipt(day, phase)
            if receipt["parent"] != parent:
                raise ValueError("broken release chain")
            receipts[phase] = identity, receipt["payload"]
            parent = identity
        seal, decide, opened, release = (receipts[p][1] for p in PHASES)
        if (release != {**seal, **opened} or seal["previousRelease"] != previous
                or decide["seal"] != receipts["SEAL"][0]):
            raise ValueError("broken artifact binding")
        previous = parent
        availability = journal._artifact(day, "availability", decide["availability"], AVAILABILITY)
        support = journal._artifact(day, "support", opened["support"], VERSION)
        validate_availability(availability, day, journal.configuration)
        validate_support(support, day, journal.contract)
        for row, flags in zip(availability, support, strict=True):
            decisions = defaultdict(set)
            for d in row["availability"]:
                if d["state"] == "ERROR":
                    raise ValueError("operational matching error")
                if d["state"] == "SUPPORTED":
                    decisions[d["pool"], d["profile"], f'{float(d["limit"]):.2f}'].add(d["model"])
            if flags["joint_primary"]:
                for group, supported in decisions.items():
                    for family, models in families.items():
                        if set(models) <= supported:
                            marks[(*group, family)].append((day, row["minute"], row["opening_complete"]))
    return previous, [summarize(key, marks[key]) for key in sorted(expected)]


def summarize(key, marks):
    by_day = defaultdict(list)
    for mark in marks:
        by_day[mark[0]].append(mark)
    def collect(minimum):
        retained = [row for day in sorted(by_day) if len(by_day[day]) >= minimum for row in by_day[day]]
        periods = {}
        for period, first, last in (("APR_JUN", 4, 6), ("JUL_SEP", 7, 9), ("OCT_NOV", 10, 11)):
            subset = [row for row in retained if first <= int(row[0][5:7]) <= last]
            periods[period] = {**counts(subset), "opening_complete": counts(r for r in subset if r[2]),
                               "opening_incomplete": counts(r for r in subset if not r[2])}
        result = counts(retained)
        return {**result, "periods": periods,
                "floor_met": result["dates"] >= 60 and all(periods[p]["dates"] >= 20
                                                          for p in ("JUL_SEP", "OCT_NOV"))}
    return {**dict(zip(("pool", "profile", "limit", "family"), key)),
            "six_clock": collect(6), "any_clock": collect(1)}


def counts(marks):
    marks = list(marks)
    return {"dates": len({row[0] for row in marks}), "clocks": len(marks)}


def primary():
    run = ACTIVE / "runs" / PRIMARY
    review = ACTIVE / "recovery" / PRIMARY
    sealed = (review / "completion-inventory.json").read_bytes()
    if sha(sealed) != S01_SEAL:
        raise ValueError("unexpected primary completion seal")
    # Verify the allow-listed phase, availability and support artifacts below.
    # The inventory itself authenticates their exact identities. No L1 needed.
    inventory = strict_json(sealed)
    configuration = strict_json((ROOT / "config/ir009-s01-support.json").read_bytes())
    dates = authorized_calendar(ROOT / "config/authorized-calendar.json")
    scope = ROOT / "research/IR008-A-support-foundation/readiness-scope.md"
    journal = Journal(run / "journal", dates, configuration["effective"], configuration["observation_contract"],
                      sha(scope.read_bytes().replace(b"\r\n", b"\n")),
                      source_manifest=configuration["source_manifest_sha256"])
    published = "ebc2e8d779a6149de43320a82c80b84ad2d3195dee2a0efbd602776d184f4127"
    _, rows = read_verified(run / "summary", published, "IRACS-SUPPORT-CENSUS-0.1", key_fields=("run_id",))
    for path, item in inventory["files"].items():
        parts = Path(path).parts
        if parts[0] == "journal" and len(parts) == 6 and parts[3] in (*PHASES, "availability", "support"):
            if sha((run / path).read_bytes()) != item["sha256"]:
                raise ValueError(f"sealed support artifact differs: {path}")
    tip, cells = read_population(journal, [("B", limit) for limit in ("0.75", "1.00", "1.25")])
    if tip != rows[0]["release_tip"]:
        raise ValueError("primary release tip does not match the completed summary")
    return {"run": PRIMARY, "tip": tip, "seal": S01_SEAL, "cells": cells}


if __name__ == "__main__":
    sys.stdout.buffer.write(canonical(primary()))
