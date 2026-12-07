"""Runs the E023 entry-only harness: `verify` (v3 and v25 base against the archived records), `freeze`, `coverage`.

`coverage` refuses to start unless the verification passed and every frozen file still has its frozen SHA-256.
Outputs are create-only under sharedData/.../E023/phase1-coverage/.

Usage: python -B run.py verify|freeze|coverage <clone> <work directory made by build.sh>
"""
import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
PHASE1 = HERE.parent
REPO = HERE.parents[5]
SHARED = Path("C:/Workspaces/sharedData/ODTE-SPX")
RESULTS = SHARED / "backtest-results" / "E023"
OUT = RESULTS / "phase1-coverage"
JAVA = "C:/Program Files/Java/jdk-25.0.4.1/bin/java.exe"
SDIR = "strategies/odte-spx-credit-spread"
CELLS = ["a1.0-b1.0", "a0.6-b0.6", "a0.6-b1.0", "a1.0-b0.6"]
CLOSE_RULES_FIELD = "CLOSE"
CANDIDATES = ["v26", "v27", "v28"]


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def stop(msg):
    sys.exit("STOP: " + msg)


def write(path, doc):
    with open(path, "xb") as f:
        f.write((json.dumps(doc, indent=1) + "\n").encode("utf-8"))


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f, parse_float=str)


def config(clone, version, cell):
    base = Path(clone) / SDIR
    if version == "v3":
        return base / ("odte-spx-credit-spread.json" if cell == "a1.0-b1.0" else f"experiments/E004/{cell}.json")
    folder = "E022" if version == "v25" else "E023"
    return base / "experiments" / folder / f"{version}-{cell}.json"


def provenance():
    return json.loads((RESULTS / "phase1-r2" / "execution-provenance.json").read_text(encoding="utf-8"))


def expected_file():
    path = OUT / "expected-input.json"
    expected = provenance()["input"]["perFileCanonicalJsonSha256Expected"]
    if not path.exists():
        write(path, expected)
    elif json.loads(path.read_text(encoding="utf-8")) != expected:
        stop("expected-input.json changed")
    return path


def harness(clone, work, mode, version, reference, out):
    cp = ";".join([f"{work}/classes", f"{work}/jar/BOOT-INF/classes", f"{work}/jar/BOOT-INF/lib/*"])
    cells = ",".join(f"{c}={config(clone, version, c).as_posix()}" for c in CELLS)
    cmd = [JAVA, "-cp", cp, "com.tradeevo.strategies.odtespx.E023Coverage", "--mode", mode, "--pricing",
           f"{clone}/config/pricing-models.json", "--data-dir", SHARED.as_posix(), "--expected", expected_file().as_posix(),
           "--config", config(clone, version, "a1.0-b1.0").as_posix(), "--cells", cells, "--out", out.as_posix()]
    if reference:
        cmd += ["--reference", config(clone, reference, "a1.0-b1.0").as_posix()]
    started = time.perf_counter()
    p = subprocess.run(cmd, capture_output=True, cwd=clone)
    seconds = round(time.perf_counter() - started, 1)
    log = out.with_suffix(".log")
    with open(log, "xb") as f:
        f.write((" ".join(cmd) + "\n").encode() + p.stdout + p.stderr)
    print(version, mode, "exit", p.returncode, seconds, "s", p.stdout.decode(errors="replace").strip())
    if p.returncode != 0:
        stop("harness " + version + ": " + p.stderr.decode(errors="replace")[-1500:])
    return seconds


def hhmm(v):
    return v[:5]


def verify_version(clone, work, version, report):
    out = OUT / "verify" / f"{version}.json"
    seconds = harness(clone, work, "verify", version, None, out)
    mine = load(out)
    prov = provenance()
    stored = {}
    for cell in CELLS:
        rec = prov["storedRecords"][f"{version}:{cell}"]
        if sha(rec["path"]) != rec["sha256"]:
            stop("stored record identity")
        stored[cell] = load(rec["path"])
    base = stored["a1.0-b1.0"]
    cfg = load(config(clone, version, "a1.0-b1.0"))
    close_rules = {r["name"] for r in cfg["rules"] if r.get("action") == CLOSE_RULES_FIELD}
    bad = []
    trades = base["details"]["trades"]
    if [e["date"] for e in mine["entries"]] != [t["date"] for t in trades]:
        stop(version + ": entry dates")
    fields = {"side": "side", "shortStrike": "shortStrike", "longStrike": "longStrike", "entryPrice": "entryPrice",
              "adjustedCredit": "entryFill", "callScore": "callScore", "putScore": "putScore", "ruleResults": "ruleResults",
              "shortDelta": "shortDelta", "spxAtEntry": "spxAtEntry", "vixAtEntry": "vixAtEntry", "quality": "entryQuality",
              "belowMinCredit": "belowMinCredit", "expectedMove": "entryEmPts", "facts": "entryFacts"}
    for e, t in zip(mine["entries"], trades):
        if hhmm(e["time"]) != hhmm(t["entryTime"]):
            bad.append((e["date"], "entryTime"))
        bad += [(e["date"], k) for k, s in fields.items() if e[k] != t[s]]
    valuations = {}
    for cell in CELLS:
        other = stored[cell]["details"]["trades"]
        same_identity = [(t["date"], t["entryTime"], t["side"], t["shortStrike"], t["longStrike"]) for t in other] == [
            (t["date"], t["entryTime"], t["side"], t["shortStrike"], t["longStrike"]) for t in trades]
        fills = sum(e["cells"][cell]["entryFill"] == t["entryFill"] for e, t in zip(mine["entries"], other))
        valuations[cell] = {"identityEqualToBase": same_identity, "entryFillsReproduced": fills, "of": len(other)}
        if not same_identity or fills != len(other):
            bad.append((cell, "cell valuation"))
    no_trade = sorted(d["date"] for d in base["details"]["days"] if d["date"] not in {t["date"] for t in trades})
    if mine["noEntryDates"] != no_trade:
        bad.append(("*", "no-trade days"))
    window = {(r["date"], hhmm(r["time"])): r for r in base["details"]["trace"]}
    full = later = 0
    for row in mine["steps"]:
        s = window[(row["date"], hhmm(row["time"]))]
        row = dict(row)
        reachable = row.pop("reachable")
        row.pop("admitted")
        if reachable:
            full += 1
            if row != s:
                bad.append((row["date"], row["time"], "reachable step"))
        else:
            later += 1
            kept = {k: v for k, v in s["ruleResults"].items() if k not in close_rules}
            if any(row[k] != s[k] for k in ("callScore", "putScore", "facts", "quality", "candidates")) or row["ruleResults"] != kept:
                bad.append((row["date"], row["time"], "later step"))
    per_day = {}
    for row in mine["steps"]:
        per_day[row["date"]] = per_day.get(row["date"], 0) + row["admitted"]
    if max(per_day.values()) > 1 or sum(per_day.values()) != len(trades):
        bad.append(("*", "daily entry limit"))
    report[version] = {
        "outputSha256": sha(out), "seconds": seconds, "entries": len(mine["entries"]), "storedTrades": len(trades),
        "noTradeDays": len(no_trade), "entryFieldsCompared": ["entryTime", *fields.values()],
        "reachableStepsFullRecordIdentical": full, "laterStepsStateIndependentFieldsIdentical": later,
        "cells": valuations, "mismatches": [list(map(str, m)) for m in bad[:50]], "mismatchCount": len(bad),
        "result": "PASS" if not bad else "FAIL",
    }
    print(version, report[version]["result"], "entries", len(trades), "reachable", full, "later", later, "mismatches", len(bad))


def verify(clone, work):
    (OUT / "verify").mkdir(parents=True)
    report = {}
    for version in ["v3", "v25"]:
        verify_version(clone, work, version, report)
    verdict = "PASS" if all(v["result"] == "PASS" for v in report.values()) else "STOP"
    write(PHASE1 / "harness-verification.json", {"format": "e023-harness-verification/1", "verdict": verdict,
                                                 "harnessSha256": sha(HERE / "E023Coverage.java"), "versions": report})
    if verdict != "PASS":
        stop("harness does not reproduce the historical entry behaviour")


def frozen_files(clone, work):
    files = {f"harness/{n}": sha(HERE / n) for n in ["E023Coverage.java", "E023CoverageTest.java", "build.sh", "run.py",
                                                      "analyze.py", "test_analyze.py", "coverage-definitions.md",
                                                      "mutate.py", "mutation-results.json", "smoke.py"]}
    files["harness-verification.json"] = sha(PHASE1 / "harness-verification.json")
    files["expected-input.json"] = sha(OUT / "expected-input.json")
    files["configuration-manifest.json"] = sha(Path(clone) / SDIR / "experiments/E023/configuration-manifest.json")
    files["pricing-models.json"] = sha(Path(clone) / "config/pricing-models.json")
    files["tradeevo.jar"] = sha(Path(clone) / "tradeevo-app/target/tradeevo.jar")
    for p in sorted(Path(work, "classes").rglob("*.class")):
        files["classes/" + p.relative_to(Path(work, "classes")).as_posix()] = sha(p)
    for v in ["v25", *CANDIDATES]:
        for c in CELLS:
            files[f"config/{v}-{c}"] = sha(config(clone, v, c))
    return files


def static_cells(clone):
    """The four cells differ only in priceScenario, trace (whether the step trace is written to the result) and metadata."""
    out = {}
    for v in CANDIDATES:
        base = load(config(clone, v, "a1.0-b1.0"))
        for c in CELLS[1:]:
            other = load(config(clone, v, c))
            diff = sorted(k for k in set(base["settings"]) | set(other["settings"])
                          if base["settings"].get(k) != other["settings"].get(k))
            same = base["rules"] == other["rules"] and base["strategyClass"] == other["strategyClass"] \
                and base["dataset"] == other["dataset"] and set(diff) <= {"priceScenario", "trace"} and "priceScenario" in diff
            out[f"{v}-{c}"] = {"differingSettings": diff, "onlyPriceScenarioAndTraceOutput": same}
            if not same:
                stop("pricing cell differs in more than priceScenario and trace: " + v + c)
    return out


def freeze(clone, work):
    if load(PHASE1 / "harness-verification.json")["verdict"] != "PASS":
        stop("verification")
    tests = subprocess.run([sys.executable, "-B", "-m", "unittest", "test_analyze"], cwd=HERE, capture_output=True, text=True)
    java = subprocess.run([JAVA, "-cp", ";".join([f"{work}/classes", f"{work}/jar/BOOT-INF/classes", f"{work}/jar/BOOT-INF/lib/*",
                                                   f"{clone}/tradeevo-app/target/test-classes"]),
                           "com.tradeevo.strategies.odtespx.E023CoverageTest"], capture_output=True, text=True, cwd=clone)
    if tests.returncode or java.returncode:
        stop("tests")
    write(PHASE1 / "harness-freeze.json", {
        "format": "e023-harness-freeze/1", "frozenAt": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "build": "bash harness/build.sh <clone of 4255d8b> <work>",
        "command": "python -B harness/run.py coverage <clone> <work>  (per version v26, v27, v28: E023Coverage --mode coverage "
                   "--reference v25 base --config <version> base --cells <four cells>)",
        "javaTests": java.stdout.strip().splitlines()[-1], "pythonTests": tests.stderr.strip().splitlines()[-3:],
        "pricingCellIdentity": static_cells(clone), "files": frozen_files(clone, work)})
    print("frozen", sha(PHASE1 / "harness-freeze.json"))


def coverage(clone, work):
    frozen = load(PHASE1 / "harness-freeze.json")["files"]
    current = frozen_files(clone, work)
    changed = sorted(k for k in set(frozen) | set(current) if frozen.get(k) != current.get(k))
    if changed:
        stop("frozen files changed: " + ", ".join(changed))
    (OUT / "candidates").mkdir()
    for version in CANDIDATES:
        harness(clone, work, "coverage", version, "v25", OUT / "candidates" / f"{version}.json")


if __name__ == "__main__":
    mode, clone_dir, work_dir = sys.argv[1], Path(sys.argv[2]).as_posix(), Path(sys.argv[3]).as_posix()
    {"verify": verify, "freeze": freeze, "coverage": coverage}[mode](clone_dir, work_dir)
