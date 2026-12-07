"""E023 Phase 1 closing verification. Create-only: closing-verification.json, entry-identity-manifest.json.

Reads the frozen coverage outputs and the Phase 1 records only. Usage: python -B closing.py
"""
import datetime
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = Path("C:/Workspaces/sharedData/ODTE-SPX/backtest-results/E023")
COUNTS = {"v26": 94, "v27": 80, "v28": 80}
IDENTITY = ["date", "time", "side", "shortStrike", "longStrike"]
DECISION = ["callScore", "putScore", "ruleResults", "quality", "facts", "belowMinCredit"]


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def canonical(v):
    return hashlib.sha256(json.dumps(v, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def load(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def write(name, doc):
    with open(HERE / name, "xb") as f:
        f.write((json.dumps(doc, indent=1) + "\n").encode("utf-8"))


def stop(m):
    sys.exit("STOP: " + m)


def causes(doc):
    """The 43 days: v25's entry time at which the candidate does not open. Flags are not exclusive."""
    at = {(s["date"], s["time"][:5]): s for s in doc["steps"]}
    cells = Counter()
    rows = []
    for e in doc["referenceEntries"]:
        s = at.get((e["date"], e["time"][:5]))
        if s is None or s["decision"] == "OPEN":
            continue
        side = e["side"].lower()
        mine, ref = s[side], s["ref"][side]
        score = side + "Score"
        flags = {"noContract": mine["status"] != "FEASIBLE",
                 "wallPointsLost": bool(ref.get("wall")) and not mine.get("wall"),
                 "sideScoreLower": s[score] < s["ref"][score]}
        label = "NF1" if flags["noContract"] else "wall" if flags["wallPointsLost"] else "other"
        cells[(label, flags["wallPointsLost"], flags["sideScoreLower"], s["reason"].split(":")[0])] += 1
        rows.append({"date": e["date"], "v25Time": e["time"], "side": side, "primaryLabel": label, **flags,
                     "candidateReason": s["reason"].split(":")[0], "candidateChosenSide": s["chosenSide"],
                     "status": mine["status"] + "/" + mine["reason"]})
    table = [{"primaryLabel": k[0], "wallPointsLost": k[1], "sideScoreLower": k[2], "candidateReason": k[3], "days": n}
             for k, n in sorted(cells.items())]
    return {"days": len(rows), "labels": dict(Counter(r["primaryLabel"] for r in rows)), "cross": table, "rows": rows}


def main():
    stored = load(HERE / "storage-manifest.json")
    for e in stored["external"]:
        if sha(ROOT / e["path"]) != e["sha256"]:
            stop("external output changed " + e["path"])
    for e in stored["repository"]:
        if sha(HERE / e["path"]) != e["sha256"]:
            stop("repository record changed " + e["path"])
    freeze = load(HERE / "harness-freeze.json")
    frozen_at = datetime.datetime.strptime(freeze["frozenAt"], "%Y-%m-%dT%H:%M:%S%z").timestamp()
    outputs = {v: ROOT / "phase1-coverage" / "candidates" / f"{v}.json" for v in COUNTS}
    revised = {n: (HERE / n).stat().st_mtime for n in ["harness/run.py", "harness/coverage-definitions.md"]}
    order = {"frozenAt": freeze["frozenAt"],
             "revisedFilesLastWrittenBeforeFreeze": all(t <= frozen_at + 1 for t in revised.values()),
             "candidateOutputsWrittenAfterFreeze": all(p.stat().st_mtime > frozen_at for p in outputs.values()),
             "basis": "file modification times and the frozen SHA-256 values of the revised files"}
    if not (order["revisedFilesLastWrittenBeforeFreeze"] and order["candidateOutputsWrittenAfterFreeze"]):
        stop("order of freeze and candidate runs " + str(order))

    manifest = {"format": "e023-entry-identity/1", "identityFields": IDENTITY, "decisionFields": DECISION, "versions": {}}
    timing, docs = {}, {}
    for v, path in outputs.items():
        d = docs[v] = load(path)
        if len(d["entries"]) != COUNTS[v]:
            stop(v + " entry count")
        timing[v] = {**d["timing"], "scheduledEvaluations": d["scheduledEvaluations"],
                     "unit": "seconds, summed over all scheduled steps of all 146 days of this one version"}
        manifest["versions"][v] = {"sourceSha256": sha(path), "configSha256": d["configSha256"], "entries": [
            {**{k: e[k] for k in IDENTITY}, "modelPrice": e["entryPrice"], "baseEntryCredit": e["adjustedCredit"],
             "decisionSha256": canonical({k: e[k] for k in DECISION}), "cells": e["cells"]} for e in d["entries"]]}
    strip = lambda v: [{k: e[k] for k in IDENTITY + ["modelPrice", "baseEntryCredit", "decisionSha256"]}
                       for e in manifest["versions"][v]["entries"]]
    if strip("v27") != strip("v28"):
        stop("v27 and v28 entry identity differ")
    split = causes(docs["v26"])
    if split["days"] != 43 or split["labels"].get("other"):
        stop("24/19 split is not complete " + str(split["labels"]))
    write("entry-identity-manifest.json", manifest)
    write("closing-verification.json", {
        "format": "e023-phase1-closing/1", "recordsUnchangedSinceStorageManifest": True,
        "storageManifestSha256": sha(HERE / "storage-manifest.json"),
        "entryIdentityManifestSha256": sha(HERE / "entry-identity-manifest.json"),
        "order": order, "timing": timing,
        "timingNote": "observation only: another session used the machine; not a performance benchmark",
        "postHocExploratorySplit": {"label": "POST-HOC EXPLORATORY ANALYSIS", "notPreRegistered": True,
                                    "v26": split}})
    print(json.dumps({"labels": split["labels"], "cross": split["cross"], "timing": timing, "order": order}, indent=1))


if __name__ == "__main__":
    main()
