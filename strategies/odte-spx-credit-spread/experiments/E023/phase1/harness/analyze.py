"""Outcome-free summaries of the E023 entry-only coverage outputs. Definitions: coverage-definitions.md.

Usage: python -B analyze.py <phase1-coverage directory> <create-only summary json>
"""
import hashlib
import json
import math
import sys
from collections import Counter
from pathlib import Path

DEV_END = "2026-08-31"
TARGET, LOW, HIGH = 1.10, 1.00, 1.20
VERSIONS = {"v26": ("10:00", "15:00"), "v27": ("10:00", "12:00"), "v28": ("10:00", "12:00")}
GROUPS = ["combined", "development", "reference", "CALL", "PUT", "LOW", "MEDIUM", "HIGH"]
WALL_RULE = {"call": "call-short-above-wall", "put": "put-short-below-wall"}
SIDE_NAME = {"call": "CALL", "put": "PUT"}


def percentile(ordered, q):
    position = (len(ordered) - 1) * q
    low = math.floor(position)
    high = math.ceil(position)
    return ordered[low] + (ordered[high] - ordered[low]) * (position - low)


def stats(values):
    ordered = sorted(values)
    if not ordered:
        return {"n": 0}
    return {"n": len(ordered), "mean": sum(ordered) / len(ordered), "median": percentile(ordered, 0.5),
            "p10": percentile(ordered, 0.10), "p25": percentile(ordered, 0.25), "p75": percentile(ordered, 0.75),
            "p90": percentile(ordered, 0.90), "min": ordered[0], "max": ordered[-1]}


def identity(e):
    return (e["side"], e["time"][:5], e["shortStrike"], e["longStrike"])


def classify(old, new):
    if old is None or new is None:
        return "NO_TRADE_BOTH" if old is new else ("REMOVED" if new is None else "NEW")
    if identity(old) == identity(new):
        return "UNCHANGED"
    if old["side"] != new["side"]:
        return "OPPOSITE_SIDE"
    return "SAME_SIDE_STRIKE_ONLY" if old["time"][:5] == new["time"][:5] else "SAME_SIDE_TIME_CHANGED"


def reach(old, new, days):
    classes = {d: classify(old.get(d), new.get(d)) for d in days}
    changed = [d for d, c in classes.items() if c not in ("UNCHANGED", "NO_TRADE_BOTH")]
    out = {"days": len(days), "combined": len(changed), "development": sum(d <= DEV_END for d in changed),
           "reference": sum(d > DEV_END for d in changed),
           "classes": {p: dict(sorted(Counter(c for d, c in classes.items() if keep(d)).items()))
                       for p, keep in (("combined", lambda d: True), ("development", lambda d: d <= DEV_END),
                                       ("reference", lambda d: d > DEV_END))},
           "oppositeSideAtSameTime": sum(1 for d, c in classes.items()
                                         if c == "OPPOSITE_SIDE" and old[d]["time"][:5] == new[d]["time"][:5])}
    ok = out["combined"] >= 10 and out["development"] >= 3 and out["reference"] >= 3
    out["verdictE6"] = "REACH ADEQUATE" if ok else "INSUFFICIENT REACH"
    return out


def g2(entries, start, end):
    if not entries:
        return {"verdict": "NOT ASSESSED", "entries": 0}

    def on_grid(x):
        return x % 5 == 0

    checks = {
        "adjustedCreditInBand": lambda e: LOW <= e["adjustedCredit"] <= HIGH,
        "width10": lambda e: abs(e["longStrike"] - e["shortStrike"]) == 10
        and (e["longStrike"] > e["shortStrike"]) == (e["side"] == "CALL"),
        "strictlyOtm": lambda e: e["shortStrike"] > e["spxAtEntry"] if e["side"] == "CALL" else e["shortStrike"] < e["spxAtEntry"],
        "strikeGrid5": lambda e: on_grid(e["shortStrike"]) and on_grid(e["longStrike"]),
        "insideEntryWindow": lambda e: start <= e["time"][:5] <= end,
    }
    out = {name: {"compliant": sum(map(bool, map(f, entries))), "of": len(entries)} for name, f in checks.items()}
    per_day = Counter(e["date"] for e in entries)
    out["atMostOnePerDay"] = {"compliant": sum(v == 1 for v in per_day.values()), "of": len(per_day)}
    out["verdict"] = "PASS" if all(v["compliant"] == v["of"] for v in out.values() if isinstance(v, dict)) else "FAIL"
    out["entries"] = len(entries)
    return out


def groups_of(date, side, vix_group):
    return ["combined", "development" if date <= DEV_END else "reference", side, vix_group]


METRICS = ["adjustedCredit", "absDeviation", "shortDeltaAbs", "longDeltaAbs", "distance", "expectedMove", "distanceEm"]


def values(record):
    return {"adjustedCredit": record["adjustedCredit"], "absDeviation": abs(record["adjustedCredit"] - TARGET),
            "shortDeltaAbs": abs(record["shortDelta"]), "longDeltaAbs": abs(record["longDelta"]),
            "distance": record["distance"], "expectedMove": record["expectedMove"], "distanceEm": record["distanceEm"]}


def table(rows, metrics):
    """rows: (groups, {metric: value}). Per group: stats of every metric and the share with |short delta| > 0.10."""
    out = {}
    for g in GROUPS:
        mine = [v for groups, v in rows if g in groups]
        out[g] = {m: stats([v[m] for v in mine if m in v]) for m in metrics}
        if "shortDeltaAbs" in metrics:
            out[g]["shortDeltaAbove010"] = {"count": sum(v["shortDeltaAbs"] > 0.10 for v in mine), "of": len(mine)}
    return out


def construction(steps, scope):
    chosen = [s for s in steps if scope == "allScheduled" or s["reachable"]]
    sides = [(s, k) for s in chosen for k in ("call", "put")]
    out = {
        "scheduledEvaluations": len(chosen),
        "availableEvaluations": sum(s["spxAndVixValid"] for s in chosen),
        "directionAttempts": len(sides),
        "executableCandidates": sum(s[k]["status"] == "FEASIBLE" for s, k in sides),
        "admittedTrades": sum(s["admitted"] for s in chosen),
    }
    out["status"] = dict(sorted(Counter(s[k]["status"] for s, k in sides).items()))
    out["reason"] = dict(sorted(Counter(s[k]["reason"] for s, k in sides).items()))
    out["provisionalNotTradable"] = sum(s[k]["provisional"] for s, k in sides)
    out["unresolvedStrikes"] = sum(s[k]["unresolved"] for s, k in sides)
    out["structuralStrikes"] = sum(s[k]["structural"] for s, k in sides)
    by = {}
    for g in GROUPS:
        mine = [(s, k) for s, k in sides if g in groups_of(s["date"], SIDE_NAME[k], s["vixGroup"])]
        by[g] = {"attempts": len(mine), "status": dict(sorted(Counter(s[k]["status"] for s, k in mine).items()))}
    out["byGroup"] = by
    out["noVix"] = sum(s["vixGroup"] is None for s in chosen)
    return out


def admission(steps):
    live = [s for s in steps if s["reachable"]]
    blocked = [s for s in live if s["decision"] == "NO_TRADE" and s["reason"] == "INVALID_PRICE"]
    other = {"call": "put", "put": "call"}
    fallback = [s for s in live if s["chosenSide"] and s[s["chosenSide"]]["status"] != "FEASIBLE"
                and s[other[s["chosenSide"]]]["status"] == "FEASIBLE"]
    return {
        "reachableSteps": len(live),
        "reason": dict(sorted(Counter((s["reason"] or "OPEN").split(":")[0] for s in live).items())),
        "invalidPriceByChosenSideStatus": dict(sorted(Counter(
            s[s["chosenSide"]]["status"] + "/" + s[s["chosenSide"]]["reason"] for s in blocked).items())),
        "chosenSideInfeasibleOtherFeasible": {"steps": len(fallback), "admitted": sum(s["admitted"] for s in fallback)},
        "admittedSideNotTheChosenSide": sum(1 for s in live if s["admitted"] and not s["chosenSide"]),
        "daysWithAChosenSideBlockedByConstruction": len({s["date"] for s in blocked}),
    }


def matched(steps):
    """Same date, time and side where both v25 and the candidate have a spread."""
    pairs = []
    for s in steps:
        for k in ("call", "put"):
            if s[k]["candidate"] and s["ref"][k]["candidate"]:
                pairs.append((groups_of(s["date"], SIDE_NAME[k], s["vixGroup"]), values(s["ref"][k]), values(s[k])))
    return {
        "pairs": len(pairs),
        "v25": table([(g, o) for g, o, _ in pairs], METRICS),
        "candidate": table([(g, n) for g, _, n in pairs], METRICS),
        "candidateMinusV25": {g: {m: stats([n[m] - o[m] for gs, o, n in pairs if g in gs]) for m in METRICS} for g in GROUPS},
        "shortStrikeCloser": {g: sum(n["distance"] < o["distance"] for gs, o, n in pairs if g in gs) for g in GROUPS},
        "shortStrikeFarther": {g: sum(n["distance"] > o["distance"] for gs, o, n in pairs if g in gs) for g in GROUPS},
        "creditCloserToTarget": {g: sum(n["absDeviation"] < o["absDeviation"] for gs, o, n in pairs if g in gs) for g in GROUPS},
    }


def admitted_table(entries):
    rows = []
    for e in entries:
        v = values(e)
        v["vixAtEntry"] = e["vixAtEntry"]
        v["minutesToClose"] = e["minutesToClose"]
        rows.append((groups_of(e["date"], e["side"], e["vixGroup"]), v))
    return table(rows, METRICS + ["vixAtEntry", "minutesToClose"])


def wall(steps):
    side = Counter()
    for s in steps:
        for k in ("call", "put"):
            old, new = s["ref"][k], s[k]
            side["sideEvaluations"] += 1
            if old["candidate"] and new["candidate"]:
                side["bothHaveCandidate"] += 1
                side["selectedStrikeChanged"] += old["distance"] != new["distance"]
            if not s["wallsValid"]:
                side["wallDataMissing"] += 1
            side["v25WallFactMissing"] += "wall" not in old
            side["candidateWallFactMissing"] += "wall" not in new
            side[f"wallFact {old.get('wall', 'absent')} -> {new.get('wall', 'absent')}"] += 1
            rule = WALL_RULE[k]
            side["wallRuleResultChanged"] += s["ref"]["ruleResults"].get(rule) != s["ruleResults"].get(rule)
            score = k + "Score"
            delta = s[score] - s["ref"][score]
            side["sideScoreUp"] += delta > 0
            side["sideScoreDown"] += delta < 0
    step = {
        "steps": len(steps),
        "eligibilityLost": sum(s["ref"]["decision"] == "OPEN" and s["decision"] != "OPEN" for s in steps),
        "eligibilityGained": sum(s["ref"]["decision"] != "OPEN" and s["decision"] == "OPEN" for s in steps),
        "chosenSideChanged": sum(s["ref"]["chosenSide"] != s["chosenSide"] for s in steps),
        "chosenSideSwitchedToOpposite": sum(bool(s["ref"]["chosenSide"] and s["chosenSide"])
                                            and s["ref"]["chosenSide"] != s["chosenSide"] for s in steps),
    }
    return {"perSide": dict(sorted(side.items())), "perStep": step}


def removed_causes(old, new, steps):
    """What the candidate decided at v25's entry time on days whose identity changed."""
    at = {(s["date"], s["time"][:5]): s for s in steps}
    out = Counter()
    for date, e in old.items():
        kind = classify(e, new.get(date))
        if kind == "UNCHANGED":
            continue
        s = at.get((date, e["time"][:5]))
        if s is None:
            what = "OUTSIDE_CANDIDATE_WINDOW"
        elif s["decision"] == "OPEN":
            what = "OPEN"
        elif s["reason"] == "INVALID_PRICE":
            what = "INVALID_PRICE/" + s[s["chosenSide"]]["status"] + "/" + s[s["chosenSide"]]["reason"]
        else:
            what = s["reason"].split(":")[0]
        out[kind + " | at v25 entry time: " + what] += 1
    return dict(sorted(out.items()))


def by_date(entries):
    return {e["date"]: e for e in entries}


def main():
    root, out = Path(sys.argv[1]), Path(sys.argv[2])
    verify = json.loads((root / "verify" / "v25.json").read_text(encoding="utf-8"))
    v25 = by_date(verify["entries"])
    days = sorted({s["date"] for s in verify["steps"]})
    docs = {v: json.loads((root / "candidates" / f"{v}.json").read_text(encoding="utf-8")) for v in VERSIONS}
    summary = {"format": "e023-coverage-summary/1", "inputs": {}, "versions": {}, "reselection": {}}
    entries = {v: by_date(d["entries"]) for v, d in docs.items()}
    for v, d in docs.items():
        summary["inputs"][v] = hashlib.sha256((root / "candidates" / f"{v}.json").read_bytes()).hexdigest()
        if [identity(e) for e in d["referenceEntries"]] != [identity(e) for e in verify["entries"]]:
            sys.exit("STOP: reference entries of " + v + " differ from the verified v25 entries")
        steps = d["steps"]
        cells = sorted(d["entries"][0]["cells"]) if d["entries"] else []
        summary["versions"][v] = {
            "checks": d["checks"], "timing": d["timing"],
            "entries": len(d["entries"]), "noEntryDays": len(d["noEntryDates"]),
            "construction": {scope: construction(steps, scope) for scope in ("allScheduled", "reachable")},
            "admission": admission(steps),
            "matchedConstruction": matched(steps),
            "admittedTrades": admitted_table(d["entries"]),
            "gammaWall": {"allScheduled": wall(steps), "reachable": wall([s for s in steps if s["reachable"]])},
            "cells": {c: {"entries": len(d["entries"]),
                          "evaluable": sum(e["cells"][c]["evaluable"] for e in d["entries"]),
                          "entryFill": stats([e["cells"][c]["entryFill"] for e in d["entries"]]),
                          "outsideBaseBand": sum(not LOW <= e["cells"][c]["entryFill"] <= HIGH for e in d["entries"])}
                      for c in cells},
            "preliminaryG2": g2(d["entries"], *VERSIONS[v]),
        }
    summary["versions"]["v25"] = {"entries": len(v25), "admittedTrades": admitted_table(verify["entries"])}
    for old_name, new_name in [("v25", "v26"), ("v26", "v27"), ("v25", "v27"), ("v27", "v28"), ("v25", "v28")]:
        old = v25 if old_name == "v25" else entries[old_name]
        r = reach(old, entries[new_name], days)
        if (old_name, new_name) != ("v25", "v26"):
            r.pop("verdictE6")  # E6 is defined for the primary candidate only
        r["causes"] = removed_causes(old, entries[new_name], docs[new_name]["steps"])
        summary["reselection"][f"{old_name}->{new_name}"] = r
    summary["v27v28"] = {
        "identicalEntries": [identity(e) for e in docs["v27"]["entries"]] == [identity(e) for e in docs["v28"]["entries"]],
        "identicalSteps": docs["v27"]["steps"] == docs["v28"]["steps"],
    }
    with open(out, "xb") as f:
        f.write((json.dumps(summary, indent=1) + "\n").encode("utf-8"))


if __name__ == "__main__":
    main()
