#!/usr/bin/env python
"""M021 descriptive numerical consistency check (closing). Reads the SAME verified frozen records as m021-rapid-loss.py
(provenance is verified first by that module); it does not rerun the diagnostic, E022 or any backtest. Output is create-only.

  python -B m021-consistency-check.py --e022 DIR --repo DIR --out FILE
"""
import argparse
import importlib.util
import json
import sys
from fractions import Fraction as F
from pathlib import Path

spec = importlib.util.spec_from_file_location("m021", Path(__file__).with_name("m021-rapid-loss.py"))
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

fl = m.fl
ratio = lambda a, b: None if not b else float(F(a) / F(b))


def ver_metrics(r, days, trades=None):
    ts = r["trades"] if trades is None else trades
    mt = m.metrics(ts, days, r)
    n, s = mt["trades"], mt["stops"]
    ov = sum((m.overshoot(t, r) for t in ts if m.is_stop(t)), F(0))
    return {"trades": n, "stops": s, "stopRate": ratio(s, n), "overshoot": fl(ov), "overshootExact": str(ov),
            "overshootPerStop": ratio(ov, s), "overshootPerTrade": ratio(ov, n), "overshootPerValidDay": ratio(ov, len(days)),
            "rapid5": mt["rapid5"], "rapid10": mt["rapid10"], "rapid5OfTrades": ratio(mt["rapid5"], n),
            "rapid5OfStops": ratio(mt["rapid5"], s), "rapid10OfTrades": ratio(mt["rapid10"], n),
            "rapid10OfStops": ratio(mt["rapid10"], s), "rapid6to10Only": mt["rapid10"] - mt["rapid5"], "net": mt["net"]}, ov


def group_rows(trades, keyf, r, days):
    g = {}
    for t in trades:
        k = keyf(t)
        if k is not None:
            g.setdefault(k, []).append(t)
    out = {}
    for k in sorted(g):
        v, _ = ver_metrics(r, days, g[k])
        out[k] = {x: v[x] for x in ("trades", "stops", "stopRate", "overshoot", "overshootPerStop", "overshootPerTrade", "net")}
    return out


def pair_row(a, b, ra, rb):
    ex = m.ex
    row = {}
    for tag, t, r in (("v3", a, ra), ("v25", b, rb)):
        if t is None:
            row[tag] = None
            continue
        em = ex(t["entryEmPts"])
        row[tag] = {"entryTime": t["entryTime"], "side": t["side"], "shortStrike": t["shortStrike"], "ruleCombination": m.combo(t),
                    "shortDistancePts": fl(abs(ex(t["shortStrike"]) - ex(t["spxAtEntry"]))), "distanceOverEM": fl(m.dist_ratio(t)),
                    "exitReason": t["exitReason"], "holdMinutes": t["holdMinutes"], "netPnl": fl(ex(t["netPnl"])),
                    "overshoot": fl(m.overshoot(t, r)), "addStrength": fl(m.strength(t))}
    if a and b:
        row["entryDelayMinutes"] = m.minutes(b["entryTime"]) - m.minutes(a["entryTime"])
    row["pairedNetDifference"] = fl((m.ex(b["netPnl"]) if b else 0) - (m.ex(a["netPnl"]) if a else 0))
    row["pairedOvershootDifference"] = fl((m.overshoot(b, rb) if b else 0) - (m.overshoot(a, ra) if a else 0))
    return row


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--e022", required=True)
    ap.add_argument("--repo", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    try:
        v, rec = m.verify_inputs(args.e022, args.repo)
        ident = m.code_identity(args.repo)
        runs = m.load_runs(v)
    except m.Stop as e:
        print(f"STOP: {e}", file=sys.stderr)
        return 3
    days, per = v["days"], v["periods"]
    out = {"format": "m021-consistency-check/2", "note": "descriptive recomputation from the frozen records; no rerun of the diagnostic",
           "provenanceSteps": rec["steps"], "codeSha256": ident, "periods": {"all": len(days), "development": len(per["development"]),
                                                                              "reference": len(per["reference"])}}
    r3, r25 = runs[("v3", m.BASE)], runs[("v25", m.BASE)]
    # A. base combined table and the count/severity split of the overshoot change
    t3, o3 = ver_metrics(r3, days)
    t25, o25 = ver_metrics(r25, days)
    n3, n25 = t3["stops"], t25["stops"]
    ps3, ps25 = o3 / n3, o25 / n25
    out["baseCombined"] = {"v3": t3, "v25": t25,
        "overshootChange": {"absolute": fl(o25 - o3), "relative": ratio(o25 - o3, o3),
                            "perStopRelative": ratio(ps25 - ps3, ps3), "perTradeRelative": ratio(o25 / t25["trades"] - o3 / t3["trades"], o3 / t3["trades"]),
                            "fewerStopsEffect": fl((n25 - n3) * ps3), "perStopSeverityEffect": fl(n25 * (ps25 - ps3)),
                            "identity": "total change = (stops25 - stops3) x perStop3 + stops25 x (perStop25 - perStop3)"}}
    # B. rapid-stop windows and overlap
    d3, d25 = m.by_day(r3["trades"], days), m.by_day(r25["trades"], days)
    r10 = lambda t: bool(t and m.is_stop(t) and t["holdMinutes"] <= 10)
    r5 = lambda t: bool(t and m.is_stop(t) and t["holdMinutes"] <= 5)
    days_r10_both = [d for d in days if r10(d3.get(d)) and r10(d25.get(d))]
    out["rapidWindows"] = {"rapid5SubsetOfRapid10": all(r10(t) for t in r3["trades"] if r5(t)) and all(r10(t) for t in r25["trades"] if r5(t)),
        "v3": {"in5": t3["rapid5"], "in6to10": t3["rapid6to10Only"], "in10": t3["rapid10"]},
        "v25": {"in5": t25["rapid5"], "in6to10": t25["rapid6to10Only"], "in10": t25["rapid10"]},
        "commonRapid10Days": [{"date": d, "v3Hold": d3[d]["holdMinutes"], "v25Hold": d25[d]["holdMinutes"],
                               "identity": m.classify_day(d3[d], d25[d]), "within5InBoth": r5(d3[d]) and r5(d25[d])} for d in days_r10_both],
        "v3OnlyRapid10Days": [d for d in days if r10(d3.get(d)) and not r10(d25.get(d))],
        "v25OnlyRapid10Days": [d for d in days if r10(d25.get(d)) and not r10(d3.get(d))]}
    # C. stop-event reconciliation and the meaning of -408.86
    cls = {d: m.classify_day(d3.get(d), d25.get(d)) for d in days}
    stop3 = {d for d in days if d3.get(d) and m.is_stop(d3[d])}
    stop25 = {d for d in days if d25.get(d) and m.is_stop(d25[d])}
    common, removed, new = stop3 & stop25, stop3 - stop25, stop25 - stop3
    loss = lambda t: max(F(0), -m.ex(t["netPnl"])) if t else F(0)
    dl = {d: loss(d25.get(d)) - loss(d3.get(d)) for d in days}
    nonstop_losers = sum(1 for r in (r3, r25) for t in r["trades"] if m.ex(t["netPnl"]) < 0 and not m.is_stop(t))
    stoploss_diff = sum((-m.ex(t["netPnl"]) for t in r25["trades"] if m.is_stop(t)), F(0)) - sum((-m.ex(t["netPnl"]) for t in r3["trades"] if m.is_stop(t)), F(0))
    out["stopEventReconciliation"] = {"common": len(common), "removed": len(removed), "new": len(new),
        "v3Stops": len(stop3), "v25Stops": len(stop25), "identity1": f"{len(common)}+{len(removed)}={len(common) + len(removed)}",
        "identity2": f"{len(common)}+{len(new)}={len(common) + len(new)}", "reconciles": len(common) + len(removed) == len(stop3) and len(common) + len(new) == len(stop25),
        "removedByIdentityClass": {c: sum(1 for d in removed if cls[d] == c) for c in sorted({cls[d] for d in removed})},
        "newByIdentityClass": {c: sum(1 for d in new if cls[d] == c) for c in sorted({cls[d] for d in new})},
        "removedAreNoTradeDays": sum(1 for d in removed if cls[d] == "NO_TRADE_AFTER_REMOVAL"),
        "removedAreReplacementDays": sum(1 for d in removed if cls[d] != "NO_TRADE_AFTER_REMOVAL"),
        "observedLossDelta": {"definition": "sum over all 146 valid days of (v25 observed loss - v3 observed loss); observed loss of a day = max(0, -netPnl) of that day's trade, 0 on a no-trade day; negative = v25 lower",
                              "value": fl(sum(dl.values(), F(0))), "denominatorDays": len(days),
                              "daysWithNonzeroDelta": sum(1 for x in dl.values() if x != 0),
                              "equalsDifferenceOfStopLossTotals": None,
                              "stopLossTotalDelta_v25_minus_v3": fl(stoploss_diff), "nonStopLosingTrades": nonstop_losers,
                              "bySplit": {"removedStopDays": fl(sum((dl[d] for d in removed), F(0))), "commonStopDays": fl(sum((dl[d] for d in common), F(0))),
                                          "newStopDays": fl(sum((dl[d] for d in new), F(0))),
                                          "otherDays": fl(sum((dl[d] for d in days if d not in stop3 | stop25), F(0)))}}}
    out["stopEventReconciliation"]["observedLossDelta"]["equalsDifferenceOfStopLossTotals"] = (sum(dl.values(), F(0)) == stoploss_diff) if nonstop_losers == 0 else None
    # D. the four new stop days
    newdays = []
    for d in sorted(new):
        newdays.append({"date": d, "identity": cls[d], **pair_row(d3.get(d), d25.get(d), r3, r25)})
    out["newStopDays"] = {"days": newdays, "allSameSideReplacement": all(cls[d] == "SAME_SIDE_REPLACEMENT" for d in new),
        "v25NewTradesOwnNet": fl(sum((m.ex(d25[d]["netPnl"]) for d in new), F(0))), "v3OriginalTradesNetSameDays": fl(sum((m.ex(d3[d]["netPnl"]) for d in new if d3.get(d)), F(0))),
        "dailyPairedNetDifference": fl(sum((m.ex(d25[d]["netPnl"]) - (m.ex(d3[d]["netPnl"]) if d3.get(d) else 0) for d in new), F(0))),
        "v25NewTradesGrossOvershoot": fl(sum((m.overshoot(d25[d], r25) for d in new), F(0))),
        "v3OvershootSameDays": fl(sum((m.overshoot(d3[d], r3) for d in new if d3.get(d)), F(0))),
        "dailyPairedOvershootIncrement": fl(sum((m.overshoot(d25[d], r25) - (m.overshoot(d3[d], r3) if d3.get(d) else 0) for d in new), F(0))),
        "note": "the new stop trades' own net is not the paired difference: the original v3 trades on those days were take-profits"}
    worse = [d for d in days if d3.get(d) and d25.get(d) and d in common and cls[d] != "COMMON_IDENTITY" and m.overshoot(d25[d], r25) > m.overshoot(d3[d], r3)]
    out["commonButWorse"] = [{"date": d, "identity": cls[d], **pair_row(d3[d], d25[d], r3, r25)} for d in worse]
    # identical identity consistency, all cells
    cons = {}
    for cell in m.CELLS:
        a3, a25 = m.by_day(runs[("v3", cell)]["trades"], days), m.by_day(runs[("v25", cell)]["trades"], days)
        same = [d for d in days if a3.get(d) and a25.get(d) and m.key(a3[d]) == m.key(a25[d])]
        cons[cell] = {"commonIdentityDays": len(same), "allFieldsEqual": all(all(a3[d][f] == a25[d][f] for f in m.IDENT_FIELDS) for d in same)}
    out["identicalIdentityConsistency"] = {"fields": list(m.IDENT_FIELDS), "cells": cons}
    # E. entry reselection (every day whose identity differs, both versions, base cell)
    rows = [{"date": d, "identity": cls[d], **pair_row(d3.get(d), d25.get(d), r3, r25)} for d in days if cls[d] not in ("NO_TRADE_BOTH", "COMMON_IDENTITY")]
    agg = {}
    for x in rows:
        g = agg.setdefault(x["identity"], {"days": 0, "v3Net": F(0), "v25Net": F(0), "v3Stops": 0, "v25Stops": 0, "v3Over": F(0), "v25Over": F(0)})
        g["days"] += 1
        g["v3Net"] += F(repr(x["v3"]["netPnl"])) if x["v3"] else 0
        g["v25Net"] += F(repr(x["v25"]["netPnl"])) if x["v25"] else 0
        g["v3Stops"] += 1 if x["v3"] and x["v3"]["exitReason"] == "STOP_LOSS" else 0
        g["v25Stops"] += 1 if x["v25"] and x["v25"]["exitReason"] == "STOP_LOSS" else 0
        g["v3Over"] += F(repr(x["v3"]["overshoot"])) if x["v3"] else 0
        g["v25Over"] += F(repr(x["v25"]["overshoot"])) if x["v25"] else 0
    out["entryReselection"] = {"status": "ENTRY RESELECTION RISK (observational; no wait time, cooldown or threshold searched)",
        "rows": rows, "byIdentityClass": {k: {kk: (fl(vv) if isinstance(vv, F) else vv) for kk, vv in g.items()} for k, g in sorted(agg.items())}}
    # F. ADD strength groups per version (own entry-time S)
    out["addStrengthGroups"] = {"definition": "S = -ADD (CALL) or +ADD (PUT) at entry; each version grouped by its own trades", "base": {
        "v3": group_rows(r3["trades"], m.strength_group, r3, days), "v25": group_rows(r25["trades"], m.strength_group, r25, days)}}
    # G. months
    out["months"] = {"v3": group_rows(r3["trades"], m.month_key, r3, days), "v25": group_rows(r25["trades"], m.month_key, r25, days),
                     "juneShareOfOvershoot": {"v3": ratio(sum((m.overshoot(t, r3) for t in r3["trades"] if t["date"].startswith("2026-06")), F(0)), o3),
                                             "v25": ratio(sum((m.overshoot(t, r25) for t in r25["trades"] if t["date"].startswith("2026-06")), F(0)), o25)}}
    # H. loss decomposition, shares with denominators, all cells
    dec = {}
    for cell in m.CELLS:
        for arm in ("v3", "v25"):
            r = runs[(arm, cell)]
            for p, ts in m.split_periods(r["trades"], per).items():
                st = [t for t in ts if m.is_stop(t)]
                ds = [m.decompose(t, r) for t in st]
                tot = sum((-m.ex(t["netPnl"]) for t in st), F(0))
                parts = {k: sum((x[k] for x in ds), F(0)) for k in ("threshold", "overshoot", "slippage")}
                dec.setdefault(cell, {}).setdefault(arm, {})[p] = {"stopTrades": len(st), "observedLossTotal": fl(tot),
                    **{k: fl(x) for k, x in parts.items()}, "shares": {k: ratio(x, tot) for k, x in parts.items()},
                    "commission": 0, "maxAbsResidual": fl(max((abs(x["residual"]) for x in ds), default=F(0)))}
    out["lossDecomposition"] = {"note": "shares are of the observed model-based loss summed over the stop trades of that version/period/cell; threshold loss is not a guaranteed fill price",
                                "cells": dec}
    # I. pricing cells: overshoot per version
    pr = {}
    for cell in m.CELLS:
        a, _ = ver_metrics(runs[("v3", cell)], days)
        b, _ = ver_metrics(runs[("v25", cell)], days)
        pr[cell] = {"v3": {k: a[k] for k in ("trades", "stops", "overshoot", "overshootPerStop", "rapid10", "net")},
                    "v25": {k: b[k] for k in ("trades", "stops", "overshoot", "overshootPerStop", "rapid10", "net")},
                    "overshootDelta": b["overshoot"] - a["overshoot"]}
    out["pricingCells"] = pr
    # J. short strike distance concentration (base, per version)
    out["distanceBands"] = {"v3": {k: x["trades"] for k, x in group_rows(r3["trades"], m.dist_band, r3, days).items()},
                            "v25": {k: x["trades"] for k, x in group_rows(r25["trades"], m.dist_band, r25, days).items()},
                            "tradesInLargestBand": {"v3": f"{max(m_['trades'] for m_ in group_rows(r3['trades'], m.dist_band, r3, days).values())} of {len(r3['trades'])}",
                                                    "v25": f"{max(m_['trades'] for m_ in group_rows(r25['trades'], m.dist_band, r25, days).values())} of {len(r25['trades'])}"}}
    m.create_only(args.out, out)
    print("consistency check written")
    return 0


if __name__ == "__main__":
    sys.exit(main())
