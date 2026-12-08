"""E023 pre-closing integrity audit. Reads stored records only: no backtest, no pricer call, no change to any record.

It does not import score.py or parity.py: identity, numbers and exit-fill pricing are recomputed here.
Usage: python -B audit.py <E023 clean clone> <create-only audit-result.json>
"""
import hashlib
import json
import math
import subprocess
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
E023 = HERE.parent
EXPERIMENTS = E023.parent
REPO = E023.parents[3]
SHARED = Path("C:/Workspaces/sharedData/ODTE-SPX")
RESULTS = SHARED / "backtest-results" / "E023"
CELLS = {"a1.0-b1.0": (1.0, 1.0), "a0.6-b0.6": (0.6, 0.6), "a0.6-b1.0": (0.6, 1.0), "a1.0-b0.6": (1.0, 0.6)}
BASE = "a1.0-b1.0"
CAND = {"B": "v26", "C": "v27", "D": "v28"}
ARMS = {"O": "v3", "A": "v25", **CAND}
BASIS = {"O": "MARK", "A": "MARK", "B": "MARK", "C": "MARK", "D": "ADJUSTED_DEBIT"}
PAIRS = [("B", "A"), ("C", "B"), ("D", "C"), ("C", "A"), ("D", "A"), ("B", "O"), ("C", "O"), ("D", "O")]
DESIGN_SHA = "6489a458ca808fc30889e4723120b4e3a732831b97523f410568ef075272d657"
CONFIG_MANIFEST_SHA = "ec93dd8164fdb2a66a15e5ea67ae22599088c1416fe40b0332436df65de43c79"
JAR_SHA = "aeec37ff52bc53b9f2e2e51ed5182aabe78da792893700ecf454a2a3b2941f0e"
IMPL = "4255d8bb6f699188714311dca1c232cd66f3cf54"
SLIP = 0.05


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def load(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def ident(t):
    return (t["entryTime"][:5], t["side"], t["shortStrike"], t["longStrike"])


def overshoot(t, basis):
    value = t["exitFill"] - 2 * t["entryFill"] - (SLIP if basis == "MARK" else 0.0)
    return max(0.0, value) * 100


def drawdown(values):
    total = peak = worst = 0.0
    for v in values:
        total += v
        peak = max(peak, total)
        worst = max(worst, peak - total)
    return worst


def numbers(trades, days, basis):
    chosen = [t for t in trades if t["date"] in set(days)]
    by_day = {t["date"]: t["netPnl"] for t in chosen}
    net = [t["netPnl"] for t in chosen]
    wins = [x for x in net if x > 0]
    losses = [x for x in net if x < 0]
    stops = [t for t in chosen if t["exitReason"] == "STOP_LOSS"]
    over = math.fsum(overshoot(t, basis) for t in stops)
    n = len(chosen)
    mean = lambda xs: math.fsum(xs) / len(xs) if xs else None
    return {
        "trades": n, "netTotal": math.fsum(net), "winRate": len(wins) / n if n else None, "avgWin": mean(wins),
        "avgLoss": mean(losses), "profitFactor": math.fsum(wins) / -math.fsum(losses) if losses else None,
        "maxDrawdown": drawdown([by_day.get(d, 0.0) for d in days]), "stops": len(stops),
        "stopRate": len(stops) / n if n else None,
        "rapid5": sum(t["holdMinutes"] <= 5 for t in stops), "rapid10": sum(t["holdMinutes"] <= 10 for t in stops),
        "overshootTotal": over, "overshootPerStop": over / len(stops) if stops else None,
        "overshootPerValidDay": over / len(days), "overshootPerTrade": over / n if n else None,
        "worstLoss": max([-x for x in losses], default=0.0),
        "worst10Loss": math.fsum(sorted((-x for x in losses), reverse=True)[:10]),
        "lossToCredit": mean([-t["netPnl"] / (100 * t["entryFill"]) for t in chosen if t["netPnl"] < 0]),
        "overshootToCredit": mean([overshoot(t, basis) / (100 * t["entryFill"]) for t in stops]),
    }


def close(a, b):
    if a is None or b is None:
        return a is None and b is None
    return abs(a - b) <= 1e-9


def main():
    clone, target = Path(sys.argv[1]), Path(sys.argv[2])
    index = load(RESULTS / "phase3-backtest/run-index.json")
    provenance = load(RESULTS / "phase1-r2/execution-provenance.json")
    manifest = load(E023 / "phase1/entry-identity-manifest.json")
    score = load(E023 / "phase3/score-result.json")
    expected = load(RESULTS / "phase1-coverage/expected-input.json")
    days = sorted(expected)
    periods = {"combined": days, "development": [d for d in days if d <= "2026-08-31"],
               "reference": [d for d in days if d > "2026-08-31"]}
    records, runs = {}, {}
    for arm, version in ARMS.items():
        for cell in CELLS:
            key = f"{version}:{cell}"
            records[key] = (index["runs"] if version in CAND.values() else provenance["storedRecords"])[key]
            runs[arm, cell] = load(records[key]["path"])
    out = {"format": "e023-pre-closing-audit/1", "backtestsRun": 0, "pricerCalls": 0}
    failures = []

    def check(name, ok):
        if not ok:
            failures.append(name)
        return ok

    # 1. frozen entry execution: identity, no-trade days, cap, scenario credit, unresolved, parameters
    identity = {}
    for arm, version in CAND.items():
        frozen = {e["date"]: e for e in manifest["versions"][version]["entries"]}
        none_days = None
        for cell, (a, b) in CELLS.items():
            run = runs[arm, cell]
            trades = run["details"]["trades"]
            assume = run["manifest"]["assumptions"]
            scenario = assume.get("priceScenario") or {"entryMultiplier": 1.0, "markMultiplier": 1.0}
            traded = {t["date"]: t for t in trades}
            no_trade = [d for d in days if d not in traded]
            opened = {d["date"] for d in run["details"]["days"] if d["opened"]}
            row = {
                "days": len(run["details"]["days"]), "entries": len(trades), "noTradeDays": len(no_trade),
                "atMostOneADay": len(traded) == len(trades), "openedFlagsAgree": opened == set(traded),
                "identityEqualsPhase1": set(traded) == set(frozen) and all(
                    ident(traded[d]) == (frozen[d]["time"][:5], frozen[d]["side"], frozen[d]["shortStrike"],
                                         frozen[d]["longStrike"]) for d in traded),
                "entryCreditIsScenarioFormula": sum(
                    traded[d]["entryFill"] == min(10.0, a * frozen[d]["modelPrice"]) - SLIP for d in traded),
                "unresolved": sum(t["exitReason"] == "UNRESOLVED" or t["netPnl"] is None for t in trades),
                "recordedScenario": scenario, "recordedParametersCorrect":
                    (scenario["entryMultiplier"], scenario["markMultiplier"]) == (a, b)
                    and assume["slippage"] == SLIP and assume["commission"] == 0 and assume["strikeSelection"] == "CREDIT",
                "inputFilesEqualExpected": {f["date"]: f["sha256"] for f in run["manifest"]["dataFiles"]} == expected,
            }
            none_days = none_days or no_trade
            row["noTradeDaysEqualAcrossCells"] = no_trade == none_days
            check(f"{version} {cell} identity", row["days"] == 146 and row["atMostOneADay"] and row["openedFlagsAgree"]
                  and row["identityEqualsPhase1"] and row["entryCreditIsScenarioFormula"] == len(trades)
                  and not row["unresolved"] and row["recordedParametersCorrect"] and row["inputFilesEqualExpected"]
                  and row["noTradeDaysEqualAcrossCells"])
            identity[f"{version}:{cell}"] = row
    out["identity"] = identity

    # lifecycle valuation of non-base exits from stored Base traces (same contract, same step)
    marks = {}
    for arm in CAND:
        by_day = {t["date"]: t for t in runs[arm, BASE]["details"]["trades"]}
        for s in runs[arm, BASE]["details"]["trace"]:
            t = by_day.get(s["date"])
            if t and s["time"] > t["entryTime"] and s["markPrice"] is not None:
                key = (s["date"], s["time"], t["side"], t["shortStrike"], t["longStrike"])
                value = (s["markPrice"], s["facts"]["spx"])
                check("base traces disagree", marks.setdefault(key, value) == value)
    lifecycle = {}
    for arm, version in CAND.items():
        for cell, (a, b) in CELLS.items():
            count = Counter()
            for t in runs[arm, cell]["details"]["trades"]:
                if t["exitReason"] == "SETTLED_AT_CLOSE":
                    count["settlement (not a mark)"] += 1
                    continue
                key = (t["date"], t["exitTime"], t["side"], t["shortStrike"], t["longStrike"])
                if key not in marks:
                    count["exit step not in any Base trace"] += 1
                    continue
                model, spx = marks[key]
                distance = spx - t["shortStrike"] if t["side"] == "CALL" else t["shortStrike"] - spx
                width = abs(t["longStrike"] - t["shortStrike"])
                intrinsic = min(width, max(0.0, distance))
                mark = model if b == 1.0 else max(0.0, min(width, intrinsic + b * (model - intrinsic)))
                count["matches the cell's mark" if abs(mark + SLIP - t["exitFill"]) <= 1e-12 else "MISMATCH"] += 1
            check(f"{version} {cell} exit pricing", not count["MISMATCH"])
            lifecycle[f"{version}:{cell}"] = dict(count)
        same_b = [{(t["date"], t["exitTime"]): t["exitFill"] for t in runs[arm, c]["details"]["trades"]
                   if t["exitReason"] != "SETTLED_AT_CLOSE"} for c in ("a0.6-b0.6", "a1.0-b0.6")]
        shared = set(same_b[0]) & set(same_b[1])
        check(version + " b=0.6 cells disagree", all(same_b[0][k] == same_b[1][k] for k in shared))
        lifecycle[version + " exits shared by the two b=0.6 cells, equal fill"] = len(shared)
    out["exitPricing"] = lifecycle

    # 3-4. independent recomputation of every metric, paired difference and additivity
    metrics, compared, largest = {}, 0, 0.0
    for arm in ARMS:
        for cell in CELLS:
            for period, wanted in periods.items():
                mine = numbers(runs[arm, cell]["details"]["trades"], wanted, BASIS[arm])
                theirs = score["metrics"][f"{arm}:{cell}:{period}"]
                for k, v in mine.items():
                    if k in theirs:
                        compared += 1
                        check(f"metric {arm} {cell} {period} {k}", close(v, theirs[k]))
                        if v is not None and theirs[k] is not None:
                            largest = max(largest, abs(v - theirs[k]))
                metrics[f"{arm}:{cell}:{period}"] = mine

    def daily(arm, cell, wanted):
        by_day = {t["date"]: t["netPnl"] for t in runs[arm, cell]["details"]["trades"]}
        return [by_day.get(d, 0.0) for d in wanted]

    paired = {}
    for x, y in PAIRS:
        for cell in CELLS:
            for period, wanted in periods.items():
                diff = math.fsum(p - q for p, q in zip(daily(x, cell, wanted), daily(y, cell, wanted)))
                paired[f"{x} vs {y}:{cell}:{period}"] = diff
                theirs = score["comparisons"][f"{x} vs {y}"]["scopes"][f"{cell}:{period}"]["pairedDifference"]
                check(f"paired {x}{y} {cell} {period}", close(diff, theirs))
                largest = max(largest, abs(diff - theirs))
    residual = 0.0
    for cell in CELLS:
        for period in periods:
            p = lambda n: paired[f"{n}:{cell}:{period}"]
            residual = max(residual, abs(p("B vs A") + p("C vs B") - p("C vs A")),
                           abs(p("B vs A") + p("C vs B") + p("D vs C") - p("D vs A")),
                           abs(p("C vs A") - p("C vs O") + p("B vs O") - p("B vs A")))
    check("additivity", residual <= 1e-9)
    risk_checks = 0
    for x, y in PAIRS:
        for cell in CELLS:
            for period, wanted in periods.items():
                a, b = metrics[f"{y}:{cell}:{period}"], metrics[f"{x}:{cell}:{period}"]
                stored = score["comparisons"][f"{x} vs {y}"]["scopes"][f"{cell}:{period}"]["risk"]
                for rid, key in (("R1", "maxDrawdown"), ("R2", "overshootPerValidDay"), ("R3", "overshootPerStop"),
                                 ("R4", "worstLoss"), ("R5", "worst10Loss")):
                    mine = "EXCEEDED" if b[key] > 1.10 * a[key] + 1e-6 else "MET"
                    risk_checks += 1
                    check(f"{rid} {x}{y} {cell} {period}", stored[rid]["result"] == mine)
                for rid, key, points in (("R6", "stops", 5), ("R7", "rapid5", 2), ("R8", "rapid10", 2)):
                    over = (b[key] * a["trades"] - a[key] * b["trades"]) * 100 > points * a["trades"] * b["trades"]
                    risk_checks += 1
                    check(f"{rid} {x}{y} {cell} {period}", stored[rid]["result"] == ("EXCEEDED" if over else "MET"))
    out["recomputation"] = {"metricValuesCompared": compared, "pairedDifferencesCompared": len(paired),
                            "riskResultsCompared": risk_checks, "largestAbsoluteDifference": largest,
                            "largestAdditivityResidual": residual}
    out["metrics"] = metrics
    out["pairedDifferences"] = paired

    # 4. exit policy D vs C
    exits = {}
    for cell in CELLS:
        c = {t["date"]: t for t in runs["C", cell]["details"]["trades"]}
        d = {t["date"]: t for t in runs["D", cell]["details"]["trades"]}
        check("C/D entries", set(c) == set(d) and all(ident(c[k]) == ident(d[k]) for k in c))
        moves = {}
        for k in c:
            name = f"{c[k]['exitReason']} -> {d[k]['exitReason']}"
            m = moves.setdefault(name, {"days": 0, "earlier": 0, "same": 0, "later": 0, "difference": 0.0})
            m["days"] += 1
            m["earlier" if d[k]["exitTime"] < c[k]["exitTime"] else
              "later" if d[k]["exitTime"] > c[k]["exitTime"] else "same"] += 1
            m["difference"] += d[k]["netPnl"] - c[k]["netPnl"]
        changed = [k for k in sorted(c) if (c[k]["exitReason"], c[k]["exitTime"]) != (d[k]["exitReason"], d[k]["exitTime"])]
        exits[cell] = {
            "exitReasonsC": dict(Counter(t["exitReason"] for t in c.values())),
            "exitReasonsD": dict(Counter(t["exitReason"] for t in d.values())),
            "transitions": moves, "lifecycleReach": {p: sum(k in set(w) for k in changed) for p, w in periods.items()},
            "markBasisOvershootD": math.fsum(overshoot(t, "MARK") for t in d.values() if t["exitReason"] == "STOP_LOSS")}
    out["exitPolicyCtoD"] = exits

    # 5. mechanism by frozen entry class
    a = {t["date"]: t for t in runs["A", BASE]["details"]["trades"]}
    b = {t["date"]: t for t in runs["B", BASE]["details"]["trades"]}

    def label(d):
        if d not in a:
            return "no trade in both" if d not in b else "new"
        if d not in b:
            return "removed"
        x, y = ident(a[d]), ident(b[d])
        return "direction" if x[1] != y[1] else "entry time" if x[0] != y[0] else \
            "contract only" if x != y else "unchanged"

    classes = {}
    for name in ("contract only", "entry time", "direction", "removed", "no trade in both"):
        wanted = [d for d in days if label(d) == name]
        classes[name] = {"days": len(wanted),
                         "v25": numbers(list(a.values()), wanted, "MARK") if wanted else None,
                         "v26": numbers(list(b.values()), wanted, "MARK") if wanted else None}
    out["entryClasses"] = classes
    check("entry class counts", [classes[n]["days"] for n in classes] == [62, 27, 5, 11, 41])

    # 9. identities and storage
    gate = load(E023 / "phase3/pre-backtest-gate.json")
    output_manifest = load(E023 / "phase3/output-manifest.json")
    phase1_storage = load(E023 / "phase1/storage-manifest.json")

    def git(*args):
        return subprocess.check_output(["git", "-C", str(clone), *args], text=True).strip()

    integrity = {
        "candidateRunsMatch": sum(sha(records[f"{v}:{c}"]["path"]) == records[f"{v}:{c}"]["sha256"] ==
                                  load(E023 / "phase3/parity-result.json")["runs"][f"{v}:{c}"]["sha256"]
                                  for v in CAND.values() for c in CELLS),
        "baselineRecordsMatch": sum(sha(r["path"]) == r["sha256"] for r in provenance["storedRecords"].values()),
        "designSha256": sha(EXPERIMENTS / "E023-final-design.md") == DESIGN_SHA,
        "implementationClone": git("rev-parse", "HEAD") == IMPL and not git("status", "--porcelain"),
        "jarSha256": sha(clone / "tradeevo-app/target/tradeevo.jar") == JAR_SHA,
        "productionSourceUnchangedSinceImplementation": not subprocess.check_output(
            ["git", "-C", str(REPO), "status", "--porcelain", "--", "tradeevo-app", "tradeevo-core"], text=True).strip()
            and not subprocess.check_output(["git", "-C", str(REPO), "diff", IMPL, "--", "tradeevo-app", "tradeevo-core"],
                                            text=True, errors="replace").strip(),
        "configurationManifestSha256": sha(E023 / "configuration-manifest.json") == CONFIG_MANIFEST_SHA,
        "candidateConfigsMatch": sum(sha(E023 / n) == h for n, h in gate["candidateConfigs"].items()),
        "scoringToolsUnchanged": all(sha(E023 / "phase3" / n) == h for n, h in gate["frozenTools"].items()),
        "scorerRecordedInScoreResult": score["scorerSha256"] == gate["frozenTools"]["score.py"],
        "phase1EntryManifest": sha(E023 / "phase1/entry-identity-manifest.json") == gate["entryIdentityManifestSha256"],
        "phase23FilesInManifest": len(output_manifest["external"]) + len(output_manifest["repository"]),
        "phase23FilesChanged":
            [x["path"] for x in output_manifest["external"] if sha(RESULTS / x["path"]) != x["sha256"]]
            + [x["path"] for x in output_manifest["repository"] if sha(E023 / x["path"]) != x["sha256"]],
        "phase1ExternalFilesChanged": [x["path"] for x in phase1_storage["external"]
                                       if sha(Path(phase1_storage["externalRoot"]) / x["path"]) != x["sha256"]],
        "stopHistoryPresent": all((E023 / p).is_file() for p in (
            "phase1/regression-stop-report.md", "phase1/regression-adjudication.json", "phase3/pre-backtest-hold.md",
            "phase3/input-provenance-decision.md")),
        "phase3FinalReviewSha256": sha(E023 / "phase3/E023-final-research-review.md"),
        "outputManifestSha256": sha(E023 / "phase3/output-manifest.json"),
        "backup": "BACKUP NOT AVAILABLE",
    }
    for key, want in (("candidateRunsMatch", 12), ("baselineRecordsMatch", 8), ("candidateConfigsMatch", 12)):
        check(key, integrity[key] == want)
    for key, value in integrity.items():
        if isinstance(value, bool):
            check(key, value)
    check("stored outputs changed", not integrity["phase23FilesChanged"] and not integrity["phase1ExternalFilesChanged"])
    out["integrity"] = integrity
    out["failures"] = failures
    with open(target, "xb") as f:
        f.write((json.dumps(out, indent=1) + "\n").encode("utf-8"))
    print("failures", len(failures), failures[:12])
    print("recomputation", out["recomputation"])
    print("integrity", {k: v for k, v in integrity.items() if k not in ("backup",)})


if __name__ == "__main__":
    main()
