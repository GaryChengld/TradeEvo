"""SUPPLEMENTARY, added AFTER the frozen summary was seen (not part of the frozen definitions).

A side without a FEASIBLE spread has no wall fact, loses the wall points and is displayed as BELOW_THRESHOLD, not
INVALID_PRICE. This splits lost eligibility by the actual selection status of v25's chosen side. Reads the coverage
outputs only. Usage: python -B supplement.py <phase1-coverage directory> <create-only json>
"""
import json
import sys
from collections import Counter
from pathlib import Path


def cause(step):
    """For a step where v25 would open and the candidate would not."""
    side = step["ref"]["chosenSide"]
    mine = step[side]
    if mine["status"] != "FEASIBLE":
        return "construction: " + mine["status"] + "/" + mine["reason"]
    if step["ref"][side].get("wall") and not mine.get("wall"):
        return "wall points lost: feasible spread, short strike inside the wall"
    return "other: " + step["reason"]


def main():
    root, out = Path(sys.argv[1]), Path(sys.argv[2])
    doc = {"format": "e023-coverage-supplement/1", "addedAfterResults": True, "versions": {}}
    for v in ["v26", "v27", "v28"]:
        d = json.loads((root / "candidates" / f"{v}.json").read_text(encoding="utf-8"))
        at = {(s["date"], s["time"][:5]): s for s in d["steps"]}
        mine = {e["date"]: e for e in d["entries"]}
        lost = [s for s in d["steps"] if s["reachable"] and s["ref"]["decision"] == "OPEN" and s["decision"] != "OPEN"]
        days = Counter()
        for e in d["referenceEntries"]:
            s = at.get((e["date"], e["time"][:5]))
            if s is None or s["decision"] == "OPEN":
                continue
            kept = mine.get(e["date"])
            kind = "REMOVED" if kept is None else ("OPPOSITE_SIDE" if kept["side"] != e["side"] else "SAME_SIDE_TIME_CHANGED")
            days[kind + " | " + cause(s)] += 1
        doc["versions"][v] = {"reachableStepsV25WouldOpenCandidateNot": dict(sorted(Counter(map(cause, lost)).items())),
                              "changedDaysByCauseAtV25EntryTime": dict(sorted(days.items()))}
    with open(out, "xb") as f:
        f.write((json.dumps(doc, indent=1) + "\n").encode("utf-8"))
    print(json.dumps(doc["versions"], indent=1))


if __name__ == "__main__":
    main()
