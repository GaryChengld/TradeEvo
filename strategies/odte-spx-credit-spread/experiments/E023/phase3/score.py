"""E023 formal evaluation: frozen G3 / G4, comparisons and descriptive diagnostics. Frozen before any candidate economics.

Usage: python -B score.py <parity-result.json> <create-only score-result.json>
"""
import hashlib
import json
import math
import statistics
import sys
from collections import Counter
from fractions import Fraction
from pathlib import Path

import numpy as np

CELLS = ["a1.0-b1.0", "a0.6-b0.6", "a0.6-b1.0", "a1.0-b0.6"]
BASE = CELLS[0]
ARMS = {"O": "v3", "A": "v25", "B": "v26", "C": "v27", "D": "v28"}
BASIS = {"O": "MARK", "A": "MARK", "B": "MARK", "C": "MARK", "D": "ADJUSTED_DEBIT"}
COMPARISONS = [("B", "A"), ("C", "B"), ("D", "C"), ("C", "A"), ("D", "A"), ("B", "O"), ("C", "O"), ("D", "O")]
SLIPPAGE, STOP_MULTIPLE, USD_TOL, DEV_END = 0.05, 2.0, 1e-6, "2026-08-31"
BOOT_B, BOOT_BLOCK, BOOT_SEED = 20000, 5, 20261203
RESULTS = Path("C:/Workspaces/sharedData/ODTE-SPX/backtest-results/E023")


# ---------------------------------------------------------------- definitions

def series(trades, days):
    """Daily net P&L: a valid no-trade day is 0; an unresolved position is None, never 0."""
    out = {d: 0.0 for d in days}
    for t in trades:
        if t["date"] in out:
            out[t["date"]] = None if t["netPnl"] is None or out[t["date"]] is None else out[t["date"]] + t["netPnl"]
    return out


def drawdown(values):
    if any(v is None for v in values):
        return None
    total = peak = worst = 0.0
    for v in values:
        total += v
        peak = max(peak, total)
        worst = max(worst, peak - total)
    return worst


def decompose(t, basis):
    """A stopped trade's net loss: the planned loss at the trigger, the overshoot beyond it, slippage and commission."""
    c, fill = t["entryFill"], t["exitFill"]
    if basis == "MARK":  # trigger on the mark: the exit slippage is outside the trigger
        overshoot = max(0.0, (fill - SLIPPAGE) - STOP_MULTIPLE * c) * 100
        slippage = SLIPPAGE * 100
    else:  # trigger on the adjusted debit, which already contains the exit slippage
        overshoot = max(0.0, fill - STOP_MULTIPLE * c) * 100
        slippage = 0.0
    commission = (fill - c) * -100 - t["netPnl"]
    return {"planned": c * (STOP_MULTIPLE - 1) * 100, "overshoot": overshoot, "slippage": slippage,
            "commission": commission, "netLoss": -t["netPnl"]}


def mean(xs):
    return math.fsum(xs) / len(xs) if xs else None


def median(xs):
    return statistics.median(xs) if xs else None


def metrics(trades, days, basis):
    wanted = set(days)
    trades = [t for t in trades if t["date"] in wanted]
    done = [t for t in trades if t["netPnl"] is not None]
    wins = [t["netPnl"] for t in done if t["netPnl"] > 0]
    losers = [t for t in done if t["netPnl"] < 0]
    stops = [t for t in done if t["exitReason"] == "STOP_LOSS"]
    parts = [decompose(t, basis) for t in stops]
    s = series(trades, days)
    values = [s[d] for d in days]
    complete = [v for v in values if v is not None]
    overshoot = math.fsum(p["overshoot"] for p in parts)
    n = len(trades)
    return {
        "days": len(days), "trades": n, "noTradeDays": len(days) - len({t["date"] for t in trades}),
        "unresolved": n - len(done), "netTotal": math.fsum(complete), "netPerValidDay": mean(complete),
        "expectancy": mean([t["netPnl"] for t in done]), "winRate": len(wins) / len(done) if done else None,
        "avgEntryCredit": mean([t["entryFill"] for t in trades]),
        "medianEntryCredit": median([t["entryFill"] for t in trades]),
        "avgWin": mean(wins), "avgLoss": mean([t["netPnl"] for t in losers]),
        "profitFactor": math.fsum(wins) / -math.fsum(t["netPnl"] for t in losers) if losers else None,
        "maxDrawdown": drawdown(values),
        "worstLoss": max([0.0] + [-t["netPnl"] for t in done]),
        "worst10Loss": math.fsum(sorted((-t["netPnl"] for t in losers), reverse=True)[:10]),
        "stops": len(stops), "stopRate": len(stops) / n if n else None,
        "rapid5": sum(t["holdMinutes"] <= 5 for t in stops), "rapid10": sum(t["holdMinutes"] <= 10 for t in stops),
        "rapid5Rate": sum(t["holdMinutes"] <= 5 for t in stops) / n if n else None,
        "rapid10Rate": sum(t["holdMinutes"] <= 10 for t in stops) / n if n else None,
        "overshootTotal": overshoot, "overshootPerValidDay": overshoot / len(days),
        "overshootPerStop": overshoot / len(stops) if stops else None,
        "stopDecomposition": {k: math.fsum(p[k] for p in parts)
                              for k in ("planned", "overshoot", "slippage", "commission", "netLoss")},
        "lossToCredit": mean([-t["netPnl"] / (100 * t["entryFill"]) for t in losers]),
        "overshootToCredit": mean([p["overshoot"] / (100 * t["entryFill"]) for p, t in zip(parts, stops)]),
        "exits": dict(sorted(Counter(t["exitReason"] for t in trades).items())),
        "avgHoldMinutes": mean([t["holdMinutes"] for t in done]),
        "netAfterTwoDollarsPerTrade": math.fsum(complete) - 2 * len(done),
    }


def limit_check(a, b):
    if a is None or b is None:
        return {"baseline": a, "candidate": b, "result": "NOT COMPUTABLE"}
    return {"baseline": a, "candidate": b, "limit": 1.10 * a,
            "result": "MET" if b <= 1.10 * a + USD_TOL else "EXCEEDED"}


def rate_check(a, b, key, points):
    if not a["trades"] or not b["trades"]:
        return {"result": "N/A"}
    diff = Fraction(b[key], b["trades"]) - Fraction(a[key], a["trades"])
    return {"baseline": f"{a[key]}/{a['trades']}", "candidate": f"{b[key]}/{b['trades']}",
            "differencePoints": float(diff * 100), "result": "MET" if diff <= Fraction(points, 100) else "EXCEEDED"}


def risk(a, b, min_trades=20):
    """R1-R8 of candidate metrics b against baseline metrics a."""
    out = {"R1": limit_check(a["maxDrawdown"], b["maxDrawdown"]),
           "R2": limit_check(a["overshootPerValidDay"], b["overshootPerValidDay"])}
    if not b["stops"]:
        out["R3"] = {"result": "NO STOP EVENTS"}
    elif not a["stops"]:
        out["R3"] = {"candidate": b["overshootPerStop"], "result": "NOT COMPARABLE"}
    else:
        out["R3"] = limit_check(a["overshootPerStop"], b["overshootPerStop"])
    out["R4"] = limit_check(a["worstLoss"], b["worstLoss"])
    out["R5"] = limit_check(a["worst10Loss"], b["worst10Loss"])
    out["R6"] = rate_check(a, b, "stops", 5)
    out["R7"] = rate_check(a, b, "rapid5", 2)
    out["R8"] = rate_check(a, b, "rapid10", 2)
    results = {k: v["result"] for k, v in out.items()}
    if "EXCEEDED" in results.values():
        verdict = "RISK CONCERN"
    elif any(v in ("NOT COMPUTABLE", "N/A") for v in results.values()):
        verdict = "NOT DETERMINABLE"
    else:
        verdict = "RISK ACCEPTABLE"
    if results["R3"] == "NOT COMPARABLE":
        verdict += " (on the remaining metrics, R3 not comparable)"
    out["verdict"] = verdict
    out["exceeded"] = [k for k, v in results.items() if v == "EXCEEDED"]
    out["support"] = {"trades": [a["trades"], b["trades"]], "stops": [a["stops"], b["stops"]]}
    out["lowEventCount"] = min(a["trades"], b["trades"]) < min_trades or min(a["stops"], b["stops"]) < 5
    return out


def bootstrap(xs):
    """The inherited 5-day circular block bootstrap, basic 95 % interval of the mean (descriptive only)."""
    if not xs or any(v is None for v in xs):
        return None
    d = np.asarray(xs, float)
    n = len(d)
    blocks = -(-n // BOOT_BLOCK)
    starts = np.random.default_rng(BOOT_SEED).integers(0, n, size=(BOOT_B, blocks))
    idx = ((starts[:, :, None] + np.arange(BOOT_BLOCK)) % n).reshape(BOOT_B, blocks * BOOT_BLOCK)[:, :n]
    low, high = np.quantile(d[idx].mean(axis=1), [0.025, 0.975])
    m = float(d.mean())
    return [2 * m - float(high), 2 * m - float(low)]


def differences(pair, days):
    a, b = pair
    return {d: None if a[d] is None or b[d] is None else b[d] - a[d] for d in days}


def total(diff, days):
    return math.fsum(diff[d] for d in days if diff[d] is not None)


def economic(cells, days, periods, n_a, n_b, reach):
    """E1-E7 of candidate against comparator. cells: cell -> (comparator series, candidate series)."""
    diffs = {c: differences(cells[c], days) for c in CELLS}
    unresolved = {c: [d for d in days if diffs[c][d] is None] for c in CELLS}
    base = diffs[BASE]
    combined = total(base, days)
    per = {p: total(base, ds) for p, ds in periods.items()}
    by_cell = {c: total(diffs[c], days) for c in CELLS}
    positive = [c for c in CELLS if not unresolved[c] and by_cell[c] > USD_TOL]
    best = max((d for d in days if base[d] is not None), key=lambda d: base[d])
    trimmed = combined - max(0.0, base[best])
    low, high = math.ceil(Fraction(4, 5) * n_a), math.floor(Fraction(6, 5) * n_a)
    out = {
        "E1": {"combined": combined, "met": combined > USD_TOL},
        "E2": {"combined": combined, "threshold": 2 * len(days), "met": combined >= 2 * len(days) - USD_TOL},
        "E3": {**per, "met": all(v > USD_TOL for v in per.values())},
        "E4": {"byCell": by_cell, "positiveCells": positive, "met": BASE in positive and len(positive) >= 3},
        "E5": {"comparatorTrades": n_a, "candidateTrades": n_b, "range": [low, high], "met": low <= n_b <= high},
        "E6": {**reach, "met": reach["combined"] >= 10 and reach["development"] >= 3 and reach["reference"] >= 3},
        "E7": {"removedDay": best, "removedContribution": max(0.0, base[best]), "remaining": trimmed,
               "met": trimmed > USD_TOL},
        "unresolvedDays": unresolved,
        "bootstrapMeanDailyDifference95": {p: bootstrap([base[d] for d in ds])
                                           for p, ds in [("combined", days), *periods.items()]},
    }
    if unresolved[BASE]:
        out["label"] = "INDETERMINATE"
    elif not out["E6"]["met"]:
        out["label"] = "INSUFFICIENT REACH"
    elif not out["E1"]["met"]:
        out["label"] = "NO HISTORICAL ECONOMIC ADVANTAGE"
    elif all(out[k]["met"] for k in ("E1", "E2", "E3", "E4", "E5", "E7")):
        out["label"] = "HISTORICAL ECONOMIC ADVANTAGE"
    else:
        out["label"] = "MIXED ECONOMIC EVIDENCE"
    return out


def identity(t):
    return None if t is None else (t["side"], t["shortStrike"], t["longStrike"], t["entryTime"])


def classify(a, b):
    if a is None:
        return "NO_TRADE_BOTH" if b is None else "NEW"
    if b is None:
        return "REMOVED"
    if identity(a) == identity(b):
        return "UNCHANGED"
    if a["side"] != b["side"]:
        return "OPPOSITE_SIDE"
    return "SAME_SIDE_TIME_CHANGED" if a["entryTime"] != b["entryTime"] else "SAME_SIDE_STRIKE_ONLY"


# ---------------------------------------------------------------- the formal run

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load(path, expected):
    if sha(path) != expected:
        sys.exit("STOP: record identity " + str(path))
    return json.loads(Path(path).read_text(encoding="utf-8"))


def by_day(trades):
    out = {t["date"]: t for t in trades}
    if len(out) != len(trades):
        sys.exit("STOP: more than one trade on a day")
    return out


def brief(trades):
    done = [t for t in trades if t["netPnl"] is not None]
    stops = [t for t in done if t["exitReason"] == "STOP_LOSS"]
    return {"trades": len(trades), "net": math.fsum(t["netPnl"] for t in done),
            "meanNet": mean([t["netPnl"] for t in done]), "wins": sum(t["netPnl"] > 0 for t in done),
            "stops": len(stops), "rapid5": sum(t["holdMinutes"] <= 5 for t in stops),
            "rapid10": sum(t["holdMinutes"] <= 10 for t in stops), "avgCredit": mean([t["entryFill"] for t in trades])}


def with_overshoot(trades, basis):
    out = brief(trades)
    out["overshoot"] = math.fsum(decompose(t, basis)["overshoot"] for t in trades if t["exitReason"] == "STOP_LOSS")
    return out


def reselection(a_days, b_days, days, periods, basis_a, basis_b):
    groups = {}
    for d in days:
        groups.setdefault(classify(a_days.get(d), b_days.get(d)), []).append(d)
    out = {}
    for name, ds in sorted(groups.items()):
        a = [a_days[d] for d in ds if d in a_days]
        b = [b_days[d] for d in ds if d in b_days]
        out[name] = {"days": len(ds), "old": with_overshoot(a, basis_a), "new": with_overshoot(b, basis_b),
                     "pairedDifference": brief(b)["net"] - brief(a)["net"],
                     "pairedDifferenceByPeriod": {p: brief([b_days[d] for d in ds if d in b_days and d in pd])["net"]
                                                  - brief([a_days[d] for d in ds if d in a_days and d in pd])["net"]
                                                  for p, pd in periods.items()}}
    return out


def geometry(t):
    distance = abs(t["shortStrike"] - t["spxAtEntry"])
    return {"absShortDelta": abs(t["shortDelta"]), "distanceEm": distance / t["entryEmPts"], "distancePts": distance}


def risk_geometry(trades):
    out = {}
    for name, group in (("stopped", [t for t in trades if t["exitReason"] == "STOP_LOSS"]),
                        ("notStopped", [t for t in trades if t["exitReason"] != "STOP_LOSS"])):
        g = [geometry(t) for t in group]
        out[name] = {"trades": len(group), **{"median" + k[0].upper() + k[1:]: median([x[k] for x in g])
                                              for k in ("absShortDelta", "distanceEm", "distancePts")}}
    out["all"] = {"breachRate": mean([1.0 if t["breached"] else 0.0 for t in trades]),
                  "meanMaxMoveTowardShortEm": mean([t["maxMoveTowardShortEm"] for t in trades]),
                  "meanMaeToCredit": mean([t["mae"] / (100 * t["entryFill"]) for t in trades]),
                  "meanHorizonMaeEm": mean([t["horizonMaeEm"] for t in trades if t.get("horizonMaeEm") is not None]),
                  "horizonBreachRate": mean([1.0 if t["horizonBreached"] else 0.0 for t in trades
                                             if t.get("horizonBreached") is not None])}
    return out


def vix_group(v):
    return "LOW" if v < 15 else "MEDIUM" if v < 25 else "HIGH"


def main():
    parity_path, out_path = Path(sys.argv[1]), Path(sys.argv[2])
    parity = json.loads(parity_path.read_text(encoding="utf-8"))
    if parity["verdict"] != "PASS":
        sys.exit("STOP: parity did not pass")
    stored = json.loads((RESULTS / "phase1-r2" / "execution-provenance.json").read_text(encoding="utf-8"))["storedRecords"]
    records = {}
    for arm, version in ARMS.items():
        for cell in CELLS:
            entry = stored[f"{version}:{cell}"] if arm in "OA" else parity["runs"][f"{version}:{cell}"]
            records[arm, cell] = load(entry["path"], entry["sha256"])["details"]
    days = [d["date"] for d in records["A", BASE]["days"]]
    if len(days) != 146 or days != sorted(days) or any([d["date"] for d in r["days"]] != days for r in records.values()):
        sys.exit("STOP: valid-day lists differ")
    periods = {"development": [d for d in days if d <= DEV_END], "reference": [d for d in days if d > DEV_END]}
    if [len(v) for v in periods.values()] != [95, 51]:
        sys.exit("STOP: periods")
    trades = {k: r["trades"] for k, r in records.items()}
    per_day = {k: by_day(v) for k, v in trades.items()}
    scopes = [("combined", days), *periods.items()]

    result = {"format": "e023-score/1", "paritySha256": sha(parity_path), "scorerSha256": sha(__file__),
              "days": len(days), "arms": ARMS, "overshootBasis": BASIS,
              "metrics": {f"{arm}:{cell}:{name}": metrics(trades[arm, cell], ds, BASIS[arm])
                          for arm in ARMS for cell in CELLS for name, ds in scopes},
              "comparisons": {}}
    for x, y in COMPARISONS:
        reach = {name: sum(identity(per_day[x, BASE].get(d)) != identity(per_day[y, BASE].get(d)) for d in ds)
                 for name, ds in scopes}
        lifecycle = {}
        for name, ds in scopes:
            def event(arm, d):
                t = per_day[arm, BASE].get(d)
                return None if t is None else identity(t) + (t["exitReason"], t["exitTime"])
            lifecycle[name] = sum(event(x, d) != event(y, d) for d in ds)
        cells = {c: (series(trades[y, c], days), series(trades[x, c], days)) for c in CELLS}
        evaluation = economic(cells, days, periods, len(trades[y, BASE]), len(trades[x, BASE]), reach)
        by_scope = {}
        for c in CELLS:
            diff = differences(cells[c], days)
            for name, ds in scopes:
                a = result["metrics"][f"{y}:{c}:{name}"]
                b = result["metrics"][f"{x}:{c}:{name}"]
                by_scope[f"{c}:{name}"] = {"pairedDifference": total(diff, ds), "perDay": total(diff, ds) / len(ds),
                                           "risk": risk(a, b, 20 if name == "combined" else 10)}
        result["comparisons"][f"{x} vs {y}"] = {
            "role": "primary" if (x, y) == ("B", "A") else "secondary",
            "g4": evaluation, "entryReach": reach, "lifecycleReach": lifecycle, "scopes": by_scope}

    result["reselection"] = {
        "B vs A": reselection(per_day["A", BASE], per_day["B", BASE], days, periods, "MARK", "MARK")}
    dropped = [d for d in days if d in per_day["B", BASE] and d not in per_day["C", BASE]]
    result["afternoonDaysRemovedByC"] = {
        "days": len(dropped), "dates": dropped,
        "combined": with_overshoot([per_day["B", BASE][d] for d in dropped], "MARK"),
        **{p: with_overshoot([per_day["B", BASE][d] for d in dropped if d in ds], "MARK") for p, ds in periods.items()}}
    exits = {}
    for d, c in per_day["C", BASE].items():
        e = per_day["D", BASE][d]
        key = c["exitReason"] + " -> " + e["exitReason"]
        row = exits.setdefault(key, {"days": 0, "C": 0.0, "D": 0.0, "earlier": 0, "same": 0, "later": 0})
        row["days"] += 1
        row["C"] += c["netPnl"] or 0.0
        row["D"] += e["netPnl"] or 0.0
        row["earlier" if e["exitTime"] < c["exitTime"] else "same" if e["exitTime"] == c["exitTime"] else "later"] += 1
    result["exitPolicyTransitionsCtoD"] = dict(sorted(exits.items()))
    result["riskGeometry"] = {arm: risk_geometry(trades[arm, BASE]) for arm in ARMS}
    result["byVix"] = {arm: {g: with_overshoot([t for t in trades[arm, BASE] if vix_group(t["vixAtEntry"]) == g],
                                               BASIS[arm]) for g in ("LOW", "MEDIUM", "HIGH")} for arm in ARMS}
    result["bySide"] = {arm: {s: with_overshoot([t for t in trades[arm, BASE] if t["side"] == s], BASIS[arm])
                              for s in ("CALL", "PUT")} for arm in ARMS}
    with open(out_path, "xb") as f:
        f.write((json.dumps(result, indent=1) + "\n").encode("utf-8"))
    print("scored", out_path.name)


if __name__ == "__main__":
    main()
