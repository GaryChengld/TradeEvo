"""E023 PCV2 Level 2: matched-input selection comparison (production Java selector vs Track B's own functions).

Matched sample = identical injected spot, VIX, second of day, pricing parameters, entry slippage, strike grid and search
boundary. Usage: python -B level2.py <level1 scratch directory> <E023 clean clone> <harness build directory>
"""
import gzip
import hashlib
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
SHARED = Path("C:/Workspaces/sharedData/ODTE-SPX")
RESULTS = SHARED / "backtest-results" / "E023"
OUT = RESULTS / "phase2-pcv2"
JDK = "C:/Program Files/Java/jdk-25.0.4.1/bin"
JDK17_NOTE = "Track B side priced with the PCV runs' JDK (JAVA_HOME); Track A side with JDK 25.0.4.1 and the frozen JAR"
COSTS = ("0.025", "0.05")
MAPPING = {"constructed": "FEASIBLE", "NO_ELIGIBLE_PRACTICAL_SPREAD": "SUPPORTED_NO_FEASIBLE_SPREAD",
           "unavailable_market_input": "MISSING_MARKET_DATA", "invalid_calculated_quote": "INVALID_PRICING",
           "search_bound_or_invalid_tail": "INCOMPLETE_SEARCH"}


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def jsonl(path):
    with gzip.open(path, "rt", encoding="utf-8") as f:
        return [json.loads(line) for line in f]


def stop(m):
    sys.exit("STOP: " + m)


def track_b(scratch, inputs, cost):
    """PCV2 selection by Track B's own functions at the given entry slippage, from the same market inputs."""
    sys.path.insert(0, str(scratch / "opportunities"))
    from phase1.data import clock
    from phase1.pricing import Calculator
    from phase1.reporting import json_text
    from phase1.scan import Mark
    from practical_selection import construction, enumeration, geometry, pricing_settings
    from unconstrained_selection import select
    import level1

    cfg1 = json.loads(level1.blob(level1.PCV1_PREREG, level1.PCV1 + "/pcv1.json"))
    phase = json.loads(level1.blob(level1.PCV1_PREREG, level1.STRATEGY + "/config/phase-01.json"))
    cfg2 = json.loads(level1.blob(level1.PCV2_PREREG, level1.PCV2 + "/pcv2.json"))
    settings = pricing_settings(phase)
    settings["baseline"] = dict(settings["baseline"], slippage_points=float(cost))
    calc = Calculator(level1.REPO, scratch / ("classes-" + cost))
    by_day = {}
    for r in inputs:
        by_day.setdefault(r["day"], []).append(r)
    out = {}
    for day, items in by_day.items():
        marks = {r["entry"]: Mark(r["entry"], r["spot"], r["vix"], r["nominal"]) for r in items if r["available"]}
        requested = set()
        for mark in marks.values():
            for side in cfg1["sides"]:
                permitted, near = enumeration(mark.spot, side, cfg1)
                for short in permitted + near:
                    order = geometry(short, side, 10)
                    if min(order["short_strike"], order["long_strike"]) > 0:
                        requested.update(mark.request(order[k], side, 1.0) for k in ("short_strike", "long_strike"))
        close = clock(phase["early_closes"].get(day, phase["session_close"]))
        prices = calc.price(sorted(requested), clock(phase["session_open"]), close)
        for r in items:
            mark = marks.get(r["entry"])
            record, detail = construction(day, r["entry"], r["nominal"], r["spot"], mark, r["side"], 10, prices, cfg1,
                                          settings, "level2", "level2")
            clean = lambda v: None if v is None else json.loads(json_text(v))
            try:
                result, _ = select(clean(record), clean(detail), cfg2, cfg1, settings, "level2", "level2")
            except ValueError as err:
                stop(f"Track B selection check failed at cost {cost}, {day} {r['entry']} {r['side']}: {err}")
            out[day, r["entry"], r["side"]] = result
    return out


def java(clone, work, inputs_csv, out):
    classes = work.parent / "level2-classes"
    cp = f"{work}/jar/BOOT-INF/classes;{work}/jar/BOOT-INF/lib/*"
    if not classes.exists():
        classes.mkdir()
        subprocess.run([f"{JDK}/javac", "-encoding", "UTF-8", "-d", str(classes), "-cp", cp,
                        str(HERE / "E023Matched.java")], check=True)
    subprocess.run([f"{JDK}/java", "-cp", f"{classes};{cp}", "com.tradeevo.strategies.odtespx.E023Matched",
                    "--pricing", f"{clone}/config/pricing-models.json",
                    "--config", f"{clone}/strategies/odte-spx-credit-spread/experiments/E023/v26-a1.0-b1.0.json",
                    "--data-dir", SHARED.as_posix(),
                    "--expected", (RESULTS / "phase1-coverage" / "expected-input.json").as_posix(),
                    "--inputs", inputs_csv.as_posix(), "--out", out.as_posix()], check=True, cwd=clone)


def main():
    scratch, clone, work = (Path(a).resolve() for a in sys.argv[1:4])
    sys.path.insert(0, str(HERE))
    inputs = jsonl(OUT / "level1-inputs.jsonl.gz")
    archived = {(r["day"], r["entry"], r["side"]): r for r in jsonl(OUT / "level1-rows.jsonl.gz")}
    inputs_csv = OUT / "level2-inputs.csv"
    with open(inputs_csv, "x", encoding="utf-8", newline="\n") as f:
        for r in inputs:
            usable = r["available"]
            f.write(",".join([r["day"], str(r["entry"]), str(r["nominal"]), r["side"],
                              repr(float(r["spot"])) if usable else "", repr(float(r["vix"])) if usable else ""]) + "\n")
    java(clone, work, inputs_csv, OUT / "level2-java.csv")
    java(clone, work, inputs_csv, OUT / "level2-java-repeat.csv")
    deterministic = sha(OUT / "level2-java.csv") == sha(OUT / "level2-java-repeat.csv")
    mine = {}
    seen = {}
    for line in (OUT / "level2-java.csv").read_text(encoding="utf-8").splitlines():
        f = line.split(",")
        mine[f[0], int(f[1]), f[2], f[3], f[4]] = {
            "status": f[5], "reason": f[6], "short": float(f[7]) if f[7] else None,
            "long": float(f[8]) if f[8] else None, "adjusted": float(f[10]) if f[10] else None,
            "universe": int(f[11]), "unresolved": int(f[12])}
        seen[f[0], int(f[1])] = (float(f[14]) if f[14] else None, float(f[15]) if f[15] else None)

    report = {"format": "e023-pcv2-level2/1", "decisions": len(inputs), "javaRepeatIdentical": deterministic,
              "jdk": JDK17_NOTE, "costs": {}}
    failed = not deterministic
    for cost in COSTS:
        other = track_b(scratch, inputs, cost)
        cross, mismatches, worst, selected = Counter(), [], 0.0, 0
        for key, b in other.items():
            a = mine[key + (cost, "trackB")]
            cross[b["status"] + " -> " + a["status"] + "/" + a["reason"]] += 1
            position = b["position"]
            if MAPPING[b["status"]] != a["status"]:
                mismatches.append(list(key) + ["status", b["status"], a["status"] + "/" + a["reason"]])
            if position:
                selected += 1
                if a["short"] is None or (position["short"], position["long"]) != (a["short"], a["long"]):
                    mismatches.append(list(key) + ["strikes", position["short"], a["short"]])
                else:
                    worst = max(worst, abs(position["baseline_credit"] - a["adjusted"]))
            elif a["short"] is not None:
                mismatches.append(list(key) + ["strikes", None, a["short"]])
        entry = {"trackBSelected": selected, "statusCross": dict(sorted(cross.items())),
                 "maxAbsAdjustedCreditDifference": worst, "mismatchCount": len(mismatches),
                 "mismatches": mismatches[:50]}
        if cost == "0.025":
            entry["trackBFunctionsEqualArchivedRows"] = sum(
                (other[k]["status"], (other[k]["position"] or {}).get("short"),
                 (other[k]["position"] or {}).get("baseline_credit")) ==
                (archived[k]["status"], (archived[k]["position"] or {}).get("short"),
                 (archived[k]["position"] or {}).get("baseline_credit")) for k in archived)
            failed |= entry["trackBFunctionsEqualArchivedRows"] != len(archived)
        strikes_differ = any(m[3] == "strikes" for m in mismatches)
        failed |= strikes_differ or worst > 1e-12
        report["costs"][cost] = entry

    inputs_by_key = {(r["day"], r["entry"]): r for r in inputs if r["available"]}
    same_spot = same_vix = same_both = 0
    for key, r in inputs_by_key.items():
        spot, vix = seen[key]
        same_spot += spot == r["spot"]
        same_vix += vix == r["vix"]
        same_both += spot == r["spot"] and vix == r["vix"]
    changed = Counter()
    for r in inputs:
        key = (r["day"], r["entry"], r["side"])
        for cost in COSTS:
            a, b = mine[key + (cost, "trackB")], mine[key + (cost, "label")]
            changed[cost] += (a["status"], a["short"]) != (b["status"], b["short"])
    report["clock"] = {
        "treatment": "Matched sample uses Track B's second (label + 10 s) on both sides. A Track A step at the same label "
                     "is NOT the same causal identity (10 s less time value) and is not counted as matched.",
        "availableMarks": len(inputs_by_key), "trackAViewAtLabelSameSpot": same_spot, "sameVix": same_vix,
        "sameSpotAndVix": same_both,
        "selectionsChangedByUsingTheLabelSecondInsteadOfPlus10s": dict(changed), "ofDecisions": len(inputs)}
    report["completeSearch"] = {"decisionsWithUnresolvedStrikes": sum(v["unresolved"] > 0 for v in mine.values())}
    report["outputs"] = {n: sha(OUT / n) for n in ("level2-inputs.csv", "level2-java.csv", "level2-java-repeat.csv")}
    report["verdict"] = "STOP" if failed else "PASS"
    report["q9"] = "UNVERIFIED: injected inputs show selector agreement, not equivalence of the two Tracks' full runs"
    with open(HERE / "level2-result.json", "xb") as f:
        f.write((json.dumps(report, indent=1) + "\n").encode("utf-8"))
    print(json.dumps({"verdict": report["verdict"], "costs": {c: {k: v for k, v in e.items() if k != "mismatches"}
                      for c, e in report["costs"].items()}, "clock": report["clock"]}, indent=1))
    for c, e in report["costs"].items():
        print(c, e["mismatches"][:8])


if __name__ == "__main__":
    main()
