#!/usr/bin/env python
"""E022 Phase 3 pre-registered descriptive analysis (design 21.7, user 2026-12-07). Runs only after the formal scoring:
it reads the hash-verified run records of the r3 execution and the formal score, and writes descriptive tables. It
decides nothing: the label, the criteria and every threshold are those of the formal score.

  python -B scripts/e022-phase3-descriptive.py --clone CLONE --r3 DIR --score FILE --out FILE
"""

import argparse
import hashlib
import importlib.util
import json
import sys
from fractions import Fraction as F
from pathlib import Path


def load_module(clone):
    spec = importlib.util.spec_from_file_location("e022_clone", Path(clone) / "scripts" / "e022-add-threshold.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def flt(o):
    if isinstance(o, F):
        return float(o)
    if isinstance(o, dict):
        return {k: flt(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [flt(v) for v in o]
    return o


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--clone", required=True)
    ap.add_argument("--r3", required=True)
    ap.add_argument("--score", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args(argv)
    e = load_module(args.clone)
    sc, drv = e.sc, e.drv
    r3 = Path(args.r3)
    bindings = json.loads((r3 / "bindings.json").read_bytes())
    cov = json.loads((r3 / "coverage.json").read_bytes())
    score = json.loads(Path(args.score).read_bytes())
    storage = {f["path"]: f["sha256"] for f in json.loads((r3.parent / "phase2-r3-storage.json").read_bytes())["files"]}
    days, periods = cov["validDays"], cov["periods"]
    CELLS, BASE, ARMS = e.CELLS, e.BASE, ("A", "B", "C", "D", "E")
    trades = {"A": {}, "B": {}, "C": {}, "D": {}, "E": {}}
    for cell in CELLS:
        trades["A"][cell] = json.loads(e.verified_bytes(bindings["v3Runs"][cell], "v3 " + cell))["details"]["trades"]
        trades["B"][cell] = json.loads(e.verified_bytes(bindings["v22Runs"][cell], "v22 " + cell))["details"]["trades"]
        for arm in "CDE":
            f = next((r3 / "cand" / f"run-{arm}-{cell}").glob("*.json"))
            rel = f.relative_to(r3).as_posix()
            b = f.read_bytes()
            if storage.get(rel) != drv.sha256_bytes(b):
                raise SystemExit(f"STOP: {rel} differs from the r3 storage manifest")
            trades[arm][cell] = json.loads(b)["details"]["trades"]
    settings = {c: bindings and json.loads(Path(bindings["refConfigs"][c]["path"]).read_bytes())["settings"] for c in CELLS}
    pd = {"combined": days, "development": periods["development"], "reference": periods["reference"]}
    out = {"format": "e022-phase3-descriptive/1", "scoreSha256": drv.sha256_bytes(Path(args.score).read_bytes()),
           "formalLabel": score["label"], "failed": score["failed"], "insufficientReach": score["insufficientReach"],
           "note": "descriptive only; the formal classification is the score record's. Small groups are described, "
                   "never generalized; no threshold is selected from any table here."}

    def sub(ts, ds, cell):
        s = set(ds)
        return [t for t in ts if t["date"] in s]

    def pm(ts, ds, cell):
        return sc.period_metrics(sub(ts, ds, cell), list(ds), settings[cell])

    def keep(m):
        stops = m["stops"]
        hz = m["path"]["horizon"]
        return {"trades": m["trades"], "total": m["total"], "perTrade": m["perTrade"], "winRate": m["winRate"],
                "profitFactor": m["profitFactor"], "avgWin": m["avgWin"], "avgLoss": m["avgLoss"],
                "meanDaily": m["meanDaily"], "maxDrawdown": m["maxDrawdown"], "maxTradeLoss": m["maxTradeLoss"],
                "worst5": m["worst5"], "worst10": m["worst10"], "stopCount": stops["count"],
                "stopPerTrade": stops["perTrade"], "first5": stops["first5"], "first10": stops["first10"],
                "overshootGross": stops["overshootGross"], "overshootPerStop": stops["overshootPerStop"],
                "overshootPerDay": stops["overshootPerDay"], "holdMean": m["holdMean"], "holdMedian": m["holdMedian"],
                "sides": m["sides"], "initialDistancePtsMean": m["path"]["entry"]["initialDistancePts"]["mean"],
                "fixed30EmMean": m["path"]["fixed30"]["distanceAt30mEm"]["mean"],
                "fixed60EmMean": m["path"]["fixed60"]["distanceAt60mEm"]["mean"],
                "horizonBreachedTrue": hz["horizonBreached"]["true"], "horizonMaePtsMean": hz["horizonMaePts"]["mean"],
                "nearStrike60True": m["path"]["fixed60"]["nearStrike60"]["true"],
                "holdingBreachedTrue": m["path"]["holding"]["breached"]["true"],
                "maxMoveTowardShortPtsMean": m["path"]["holding"]["maxMoveTowardShortPts"]["mean"]}

    # 7. comparison tables: five arms, three periods, four pricing scenarios
    table = {}
    for cell in CELLS:
        table[cell] = {}
        for arm in ARMS:
            ms = sc.run_metrics(trades[arm][cell], periods, settings[cell])
            table[cell][arm] = {p: keep(ms[p]) for p in ("combined", "development", "reference")}
            table[cell][arm]["overshootPerTrade"] = {
                p: (float(e.overshoot_exact(sub(trades[arm][cell], pd[p], cell), settings[cell]) /
                          max(1, len(sub(trades[arm][cell], pd[p], cell))))) for p in pd}
    out["comparison"] = {"denominators": "per-trade metrics: trades of the period; per-day metrics: valid days of the "
                                         "period (146 / 95 / 51), no trade = 0; first5/first10 = stop losses within 5 / "
                                         "10 minutes of entry; horizon fields: fixed 30/60-minute window from entry; "
                                         "holding fields: the actual holding window (pricing dependent)",
                         "cells": flt(table)}

    # 14. paired daily differences, concentration, bootstrap, leave-one-out (descriptive, all four arms vs v3)
    daily, conc = {}, {}
    for arm in ("B", "C", "D", "E"):
        r, values, d_t = e.criteria(trades["A"], trades[arm], periods, settings)
        daily[arm] = {"base": {d: float(d_t[i]) for i, d in enumerate(days) if d_t[i] != 0},
                      "cellSumD": {c: float(sum((sc.daily(trades[arm][c], days)[i] - sc.daily(trades["A"][c], days)[i]
                                                 for i in range(len(days))), F(0))) for c in CELLS}}
        order = sorted(range(len(days)), key=lambda i: (-d_t[i], days[i]))
        tot = sum(d_t, F(0))
        conc[arm] = {"sumD": float(tot),
                     "bySignedDay": {"largestPositive": [days[order[0]], float(d_t[order[0]])],
                                     "top3": float(sum((d_t[i] for i in order[:3]), F(0))),
                                     "top5": float(sum((d_t[i] for i in order[:5]), F(0)))},
                     "leaveOut": flt(e.leave_out(d_t, days, trades["A"][BASE])),
                     "bootstrap": flt(e.bootstrap(d_t, days, periods)),
                     "periodSums": {p: float(sum((d_t[i] for i, d in enumerate(days) if d in set(pd[p])), F(0)))
                                    for p in pd},
                     "changedDays": sum(1 for x in d_t if x != 0)}
    out["pairedDaily"] = {"base": daily, "concentration": conc,
                          "note": "base cell; only days with a non-zero paired difference are listed; "
                                  "R8a is the only formal concentration gate"}

    # 8. ADD strength analysis of the v3 trades (the 57 decision-binding trades and the others)
    verdict, group_of = cov["binding"]["verdicts"], cov["tradeStrengthGroup"]
    gnames = ["S<=0", "(0,150]", "(150,300]", "(300,500]", "(500,1000]", ">1000"]

    def side_strength(t):
        a = t["entryFacts"].get("add")
        return None if a is None else (-a if t["side"] == "CALL" else a)

    strength = {}
    for cell in CELLS:
        a_t = trades["A"][cell]
        sets = {"decisionBinding": [t for t in a_t if verdict.get(t["date"]) is True],
                "notBinding": [t for t in a_t if verdict.get(t["date"]) is False], "allV3": a_t}
        res = {}
        for name, ts in sets.items():
            res[name] = {}
            for g in gnames:
                gt = [t for t in ts if group_of.get(t["date"]) == g]
                if gt:
                    m = sc.period_metrics(gt, sorted(t["date"] for t in gt), settings[cell])
                    res[name][g] = {**keep(m), "overshootPerTrade": float(e.overshoot_exact(gt, settings[cell]) / len(gt)),
                                    "byPeriod": {p: {"trades": sum(1 for t in gt if t["date"] in set(periods[p])),
                                                     "net": float(sum((e.exact(t["netPnl"]) for t in gt
                                                                       if t["date"] in set(periods[p])), F(0)))}
                                                 for p in ("development", "reference")},
                                    "S": sorted(side_strength(t) for t in gt if side_strength(t) is not None)}
                else:
                    res[name][g] = {"trades": 0}
        strength[cell] = res
    out["strengthAnalysis"] = {"groups": gnames, "cells": flt(strength),
                               "note": "groups of 3 or fewer trades are descriptions only; ADD is not claimed to "
                                       "work better when stronger; no threshold is chosen from these groups"}

    # 9. arm C: the twelve changed days (base cell paired; other cells summarized)
    lv = cov["contamination"]["levels"]
    flagsets = {"L1": set(lv["L1_daysWithContaminatedRecord"]), "L2": set(lv["L2_daysWithValidEvaluationUsingIt"]),
                "L3": set(lv["L3_daysDecisionChangedAndIdentityDiffers"]["C"])}
    changed = [d for d in days if cov["entries"]["A"][d] != cov["entries"]["C"][d]]
    per = lambda d: "development" if d in set(periods["development"]) else "reference"

    def one(ts, d):
        return next((t for t in ts if t["date"] == d), None)

    def mins(t):
        h, m_, *_ = (int(x) for x in t["entryTime"].split(":"))
        return h * 60 + m_

    rows = []
    for d in changed:
        row = {"date": d, "period": per(d), "contamination": [k for k, v in flagsets.items() if d in v]}
        for cell in CELLS:
            a, c = one(trades["A"][cell], d), one(trades["C"][cell], d)
            r = {"v3": None, "candidate": None}
            for nm, t in (("v3", a), ("candidate", c)):
                if t:
                    r[nm] = {"entryTime": t["entryTime"][:5], "side": t["side"], "shortStrike": t["shortStrike"],
                             "longStrike": t["longStrike"], "entryCredit": t["entryFill"], "exitReason": t["exitReason"],
                             "holdMinutes": t["holdMinutes"], "netPnl": t["netPnl"],
                             "add": t["entryFacts"].get("add"), "directionalS": side_strength(t),
                             "overshoot": float(e.overshoot_exact([t], settings[cell])),
                             "distanceAt30mEm": t.get("distanceAt30mEm"), "distanceAt60mEm": t.get("distanceAt60mEm"),
                             "horizonMaePts": t.get("horizonMaePts"), "horizonBreached": t.get("horizonBreached"),
                             "nearShortBarCount": t.get("nearShortBarCount")}
            r["delayMinutes"] = (mins(c) - mins(a)) if a and c else None
            r["pairedDiff"] = float((e.exact(c["netPnl"]) if c else F(0)) - (e.exact(a["netPnl"]) if a else F(0)))
            row[cell] = r
        row["sameSide"] = row[BASE]["v3"]["side"] == row[BASE]["candidate"]["side"]
        rows.append(row)

    def summ(rs, cell=BASE):
        o = [r[cell]["v3"] for r in rs]
        c = [r[cell]["candidate"] for r in rs]
        rap = lambda ts, n: sum(1 for t in ts if t["exitReason"] == "STOP_LOSS" and t["holdMinutes"] <= n)
        return {"days": len(rs), "v3Net": sum(t["netPnl"] for t in o), "candidateNet": sum(t["netPnl"] for t in c),
                "pairedDiff": sum(r[cell]["pairedDiff"] for r in rs),
                "v3Stops": sum(1 for t in o if t["exitReason"] == "STOP_LOSS"),
                "candidateStops": sum(1 for t in c if t["exitReason"] == "STOP_LOSS"),
                "v3Rapid5": rap(o, 5), "candidateRapid5": rap(c, 5), "v3Rapid10": rap(o, 10), "candidateRapid10": rap(c, 10),
                "v3Overshoot": sum(t["overshoot"] for t in o), "candidateOvershoot": sum(t["overshoot"] for t in c),
                "meanDelayMinutes": sum(r[cell]["delayMinutes"] for r in rs) / len(rs) if rs else None}

    groups = {"all12": rows, "sameSideLater": [r for r in rows if r["sameSide"]],
              "oppositeSide": [r for r in rows if not r["sameSide"]],
              "development": [r for r in rows if r["period"] == "development"],
              "reference": [r for r in rows if r["period"] == "reference"]}
    p8c = score["P8"][f"C:{BASE}"]
    out["armCChangedDays"] = {
        "days": rows, "summaryBase": {k: summ(v) for k, v in groups.items() if v},
        "summaryByCell": {c: {k: summ(v, c) for k, v in groups.items() if v} for c in CELLS},
        "decompositionBase": flt({"filterEffect": e.F(eval(p8c['filterEffect'])) if isinstance(p8c['filterEffect'], str) else p8c['filterEffect'],
                                  "reselectionEffect": p8c["reselectionEffect"], "totalDifference": p8c["totalDifference"],
                                  "categories": p8c["categories"]}),
        "note": "twelve observational cases; no stable causal relationship is inferred"}

    # 10. filter / reselection decomposition for C, D, E in every cell, with the daily identity checked
    dec = {}
    for arm in "CDE":
        dec[arm] = {}
        for cell in CELLS:
            lost = {d: bool(v) for d, v in cov["lostAtEntryStep"][arm].items()}
            a_by = sc.by_day(trades["A"][cell], days)
            x_by = sc.by_day(trades[arm][cell], days)
            fd = {d: (e.exact(a_by[d]["netPnl"]) if d in a_by and not lost.get(d) else F(0)) for d in days}
            ident = all((e.exact(x_by[d]["netPnl"]) if d in x_by else F(0)) - (e.exact(a_by[d]["netPnl"]) if d in a_by else F(0))
                        == (fd[d] - (e.exact(a_by[d]["netPnl"]) if d in a_by else F(0))) +
                        ((e.exact(x_by[d]["netPnl"]) if d in x_by else F(0)) - fd[d]) for d in days)
            lost_net = sum((e.exact(a_by[d]["netPnl"]) for d in days if d in a_by and lost.get(d)), F(0))
            repl_net = sum((e.exact(x_by[d]["netPnl"]) for d in days if d in x_by and lost.get(d) and d in a_by), F(0))
            dec[arm][cell] = {"identityXminusA": ident, "lostOriginalTrades": sum(1 for d in days if d in a_by and lost.get(d)),
                              "lostOriginalNet": float(lost_net), "replacementTradesOnThoseDays": sum(
                                  1 for d in days if d in x_by and lost.get(d) and d in a_by),
                              "replacementNet": float(repl_net), "filterEffect": float(-lost_net),
                              "reselectionEffect": float(sum((e.exact(x_by[d]["netPnl"]) if d in x_by else F(0)) - fd[d]
                                                             for d in days)),
                              "totalDifference": float(sum(((e.exact(x_by[d]["netPnl"]) if d in x_by else F(0)) -
                                                            (e.exact(a_by[d]["netPnl"]) if d in a_by else F(0))
                                                            for d in days), F(0))),
                              "scoreP8": flt(score["P8"][f"{arm}:{cell}"]["totalDifference"])}
    out["filterReselection"] = {"definition": "A = v3; F = v3 without the trades whose entry step lost its ADD point "
                                              "(daily net 0 on those days); X = candidate. Filter = F - A, "
                                              "Reselection = X - F, Total = X - A, checked per day.",
                                "cells": dec}

    # 11. contamination day 2026-06-30 for B, C, D, E
    cd = "2026-06-30"
    cont = {}
    for arm in ("B", "C", "D", "E"):
        cont[arm] = {}
        for cell in CELLS:
            a_by, x_by = sc.by_day(trades["A"][cell], days), sc.by_day(trades[arm][cell], days)
            av = e.exact(a_by[cd]["netPnl"]) if cd in a_by else F(0)
            xv = e.exact(x_by[cd]["netPnl"]) if cd in x_by else F(0)
            tot = sum(((e.exact(x_by[d]["netPnl"]) if d in x_by else F(0)) - (e.exact(a_by[d]["netPnl"]) if d in a_by else F(0))
                       for d in days), F(0))
            cont[arm][cell] = {"v3Net": float(av), "candidateNet": float(xv), "pairedDiff": float(xv - av),
                               "combinedDiff": float(tot), "combinedDiffWithout": float(tot - (xv - av)),
                               "shareOfCombinedDiff": float((xv - av) / tot) if tot != 0 else None,
                               "caveatWouldApply": bool(tot > e.EPS and (xv - av) * 2 > tot)}
    out["contamination"] = {"day": cd, "cells": cont,
                            "note": "descriptive sensitivity only: no day is excluded and the classification is unchanged"}

    # 12. reference evidence of arm C
    out["referenceEvidence"] = {"arm": "C", "changedReferenceDays": [r["date"] for r in rows if r["period"] == "reference"],
                                "referenceSumD": conc["C"]["periodSums"]["reference"],
                                "perDay": {r["date"]: {c: r[c]["pairedDiff"] for c in CELLS} for r in rows
                                           if r["period"] == "reference"},
                                "note": "supported by the days that actually changed only; INSUFFICIENT REACH stands"}

    # 13 / 15. threshold sensitivity and relation to E008 (base cell, combined / development / reference)
    sens = {}
    for p in ("combined", "development", "reference"):
        sens[p] = {name: {k: table[BASE][arm][p][k] for k in ("trades", "total", "perTrade", "winRate", "maxDrawdown",
                                                               "stopCount", "first5", "first10", "overshootGross",
                                                               "horizonBreachedTrue", "horizonMaePtsMean", "worst10")}
                   for name, arm in (("v3 (no threshold)", "A"), ("+-150", "C"), ("+-300", "D"), ("+-500", "E"),
                                      ("ADD removed (v22)", "B"))}
    out["thresholdSensitivity"] = {"baseCell": BASE, "periods": flt(sens),
                                   "changedDays": {a: cov["reach"]["changedDays"][a] for a in "BCDE"},
                                   "finalTradeCount": {a: sum(1 for d in days if cov["entries"][a][d] is not None)
                                                       for a in ARMS},
                                   "note": "descriptive; no best threshold is selected; D and E are not promoted"}
    with open(args.out, "x", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(flt(out), indent=1, sort_keys=True, default=str) + "\n")
    print(json.dumps({"path": args.out, "sha256": hashlib.sha256(Path(args.out).read_bytes()).hexdigest()}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
