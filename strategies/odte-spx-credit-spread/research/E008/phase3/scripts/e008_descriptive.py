"""E008 Phase 3 descriptive analysis (authorized; not a classification input). Uses the frozen metric functions of
scripts/e008-score.py at 044701f; reads seed records one at a time. Usage: python -B e008_descriptive.py OUT_JSON"""
import gzip
import importlib.util
import json
import math
import statistics
import sys
from fractions import Fraction as F
from pathlib import Path

CLONE = Path("C:/Users/Gary/AppData/Local/Temp/claude/d95134acef11d317/3725793c-cf47-4af4-bcaf-ed79a19697e2/"
             "scratchpad/e008-clone")
E = Path("C:/Workspaces/sharedData/ODTE-SPX/backtest-results/E008")
sys.path.insert(0, str(CLONE / "scripts"))
spec = importlib.util.spec_from_file_location("sc", CLONE / "scripts/e008-score.py")
sc = importlib.util.module_from_spec(spec)
sys.modules["sc"] = sc
spec.loader.exec_module(sc)

CELLS = ["a1.0-b1.0", "a0.6-b0.6", "a0.6-b1.0", "a1.0-b0.6"]
P3 = ["development", "reference", "combined"]
KEYS = ["total", "meanDaily", "perTrade", "profitFactor", "winRate", "avgWin", "avgLoss", "maxDrawdown",
        "maxTradeLoss", "worst5", "worst10", "trades", "sides.CALL", "sides.PUT", "stops.count", "stops.perTrade",
        "stops.first5", "stops.first10", "stops.overshootGross", "stops.overshootPerStop", "stops.overshootPerDay",
        "path.entry.initialDistancePts.mean", "path.fixed30.distanceAt30mEm.mean",
        "path.fixed60.distanceAt60mEm.mean", "path.fixed60.nearStrike60.true",
        "path.horizon.horizonBreached.true", "path.holding.breached.true"]
manifest = json.loads((E / "phase2/manifest.json").read_bytes())
periods = manifest["periods"]
DAYS = {"development": periods["development"], "reference": periods["reference"],
        "combined": sorted(periods["development"] + periods["reference"])}
cov = json.loads((E / "phase2/coverage-full.json").read_bytes())
btr = {t["date"]: t for t in cov["binding"]["trades"]}


def load(cell, sid):
    return json.loads(gzip.decompress((E / f"phase3/batch/{cell}/{sid}.json.gz").read_bytes()))


def num(x):
    if x is None:
        return None
    return float(x) if isinstance(x, (F, int, float)) else None


def pick(m):
    flat = sc.flatten(m)
    out = {k: num(flat.get(k)) for k in KEYS}
    for side in ("CALL", "PUT"):
        out.setdefault(f"sides.{side}", 0.0)
        if out[f"sides.{side}"] is None:
            out[f"sides.{side}"] = 0.0
    return out


def metrics(trades, settings, days=DAYS):
    return {p: pick(sc.period_metrics([t for t in trades if t["date"] in set(days[p])], days[p], settings))
            for p in P3}


def dist(vals, v3):
    v = [x for x in vals if x is not None]
    if not v:
        return {"n": 0}
    q = lambda p: float(sc.q7([F(repr(x)) for x in v], F(p, 100)))   # noqa: E731
    p25, p75 = q(25), q(75)
    out = {"n": len(v), "mean": math.fsum(v) / len(v), "sd": statistics.stdev(v) if len(v) > 1 else 0.0,
           "min": min(v), "p5": q(5), "p25": p25, "median": q(50), "p75": p75, "p95": q(95), "max": max(v),
           "iqr": p75 - p25, "distinctValues": len(set(v)), "seedsSharingAValue": len(v) - len(set(v))}
    if v3 is not None:
        below = sum(1 for x in v if x < v3 - 1e-9)
        equal = sum(1 for x in v if abs(x - v3) <= 1e-9)
        out.update({"v3": v3, "below": below, "equal": equal, "above": len(v) - below - equal,
                    "v3Rank": (below + equal / 2) / len(v)})
    return out


res = {"format": "e008-descriptive/1", "note": "descriptive; not a classification input; frozen metric functions",
       "cells": {}}
for cell in CELLS:
    settings = json.loads((CLONE / f"strategies/odte-spx-credit-spread/experiments/E008/research-{cell}.json")
                          .read_bytes())["settings"]
    A, B = load(cell, "A")["trades"], load(cell, "B")["trades"]
    out = {"A": metrics(A, settings), "B": metrics(B, settings)}
    for arm in ("C", "D"):
        per = {}
        for e in manifest["arms"][arm]:
            per[e["seedId"]] = metrics(load(cell, e["seedId"])["trades"], settings)
        out[arm] = {p: {k: dist([per[s][p][k] for s in per], out["A"][p][k]) for k in KEYS} for p in P3}
        bands = {}
        for p in P3:
            lo, hi = sc.frequency_band(out["A"][p]["trades"])
            ids = [s for s in per if lo <= per[s][p]["trades"] <= hi]
            bands[p] = {"band": [lo, hi], "seeds": len(ids),
                        "metrics": {k: dist([per[s][p][k] for s in ids], out["A"][p][k])
                                    for k in ("total", "perTrade", "maxDrawdown", "stops.overshootGross",
                                              "stops.first5", "stops.first10", "maxTradeLoss")}}
        out[arm + "frequencyBand"] = bands
        del per
    # ADD binding groups of the original v3 trades (observational)
    g = {"G1 binding": lambda t: btr[t["date"]]["decisionBinding"],
         "G2 ADD TRUE, not binding": lambda t: btr[t["date"]]["triggered"] and not btr[t["date"]]["decisionBinding"],
         "G3 own-side ADD not TRUE": lambda t: not btr[t["date"]]["triggered"]}
    groups = {}
    for name, f in g.items():
        ts = [t for t in A if f(t)]
        groups[name] = {"all": metrics(ts, settings)}
        for side in ("CALL", "PUT"):
            groups[name][side] = metrics([t for t in ts if t["side"] == side], settings)
    assert sum(groups[n]["all"]["combined"]["trades"] for n in groups) == len(A)
    out["groups"] = groups
    # filter / reselection detail
    bd = {t["date"]: t for t in B}
    ad = {t["date"]: t for t in A}
    cat = {d: btr[d]["armB"] for d in btr}
    resel = [bd[d] for d in bd if d in ad and cat.get(d) != "UNCHANGED"]
    out["reselection"] = {
        "removedDays": {"days": sum(1 for d in cat if cat[d] == "REMOVED"),
                        "v3Net": math.fsum(ad[d]["netPnl"] for d in cat if cat[d] == "REMOVED")},
        "reselectedTrades": {"n": len(resel), "bNet": math.fsum(t["netPnl"] for t in resel),
                             "v3NetSameDays": math.fsum(ad[t["date"]]["netPnl"] for t in resel)},
        "byCategory": {c: {"days": sum(1 for d in cat if cat[d] == c),
                           "v3Net": math.fsum(ad[d]["netPnl"] for d in cat if cat[d] == c),
                           "bNet": math.fsum(bd[d]["netPnl"] for d in cat if cat[d] == c and d in bd)}
                       for c in sorted(set(cat.values()))},
        "bTradesOnNonV3Days": sum(1 for d in bd if d not in ad)}
    res["cells"][cell] = out
    print("done", cell, flush=True)

with open(sys.argv[1], "x", encoding="utf-8", newline="\n") as fh:
    fh.write(json.dumps(res, indent=1, sort_keys=True) + "\n")
print("written")
