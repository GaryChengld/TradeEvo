#!/usr/bin/env python
"""E022 closing: numerical consistency check of the descriptive claims against the frozen formal records
(score.json, descriptive.json). It never rewrites a formal output and runs no scoring: it reads the two records,
recomputes the descriptive ratios with exact fractions, and compares every figure quoted in the closing documents.

  python -B consistency-check.py --phase3 DIR --out FILE          (create-only)
"""

import argparse
import hashlib
import json
import sys
from fractions import Fraction as F
from pathlib import Path

BASE = "a1.0-b1.0"
CELLS = ("a1.0-b1.0", "a0.6-b0.6", "a0.6-b1.0", "a1.0-b0.6")


def fr(x):
    return F(x) if isinstance(x, str) else F(repr(x)) if isinstance(x, float) else F(x)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--phase3", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    p3 = Path(a.phase3)
    sb, db = (p3 / "score.json").read_bytes(), (p3 / "descriptive.json").read_bytes()
    s, d = json.loads(sb), json.loads(db)
    tot = lambda arm: {c: fr(d["comparison"]["cells"][c][arm]["combined"]["total"]) for c in CELLS}
    cmp_ = d["comparison"]["cells"]
    out = {"format": "e022-closing-consistency-check/1",
           "inputs": {"score.json": hashlib.sha256(sb).hexdigest(), "descriptive.json": hashlib.sha256(db).hexdigest()}}

    # improvement capture ratios: (arm - v3) / (B - v3), Base combined, exact values
    v3, b = tot("A"), tot("B")
    cap = {}
    for arm in "CDE":
        x = tot(arm)
        cap[arm] = {"improvement": float(x[BASE] - v3[BASE]), "armBImprovement": float(b[BASE] - v3[BASE]),
                    "captureRatio": float((x[BASE] - v3[BASE]) / (b[BASE] - v3[BASE])),
                    "tradesRetained": f"{cmp_[BASE][arm]['combined']['trades']}/{cmp_[BASE]['A']['combined']['trades']}",
                    "retentionRatio": cmp_[BASE][arm]["combined"]["trades"] / cmp_[BASE]["A"]["combined"]["trades"]}
    out["captureRatios"] = {
        "definition": "(arm net - v3 net) / (arm B net - v3 net), Base cell, combined, unrounded values",
        "arms": cap,
        "note": "the figure 'about 78 %' in the Phase 3 review for +-500 had no such definition; it coincides with E008's "
                "trade retention of arm B (87/111 = 78.4 %) and is withdrawn. The correct capture ratios are listed here."}

    # the four pricing scenarios, arm C against v3
    out["armCByPricing"] = {c: {"v3Net": cmp_[c]["A"]["combined"]["total"], "cNet": cmp_[c]["C"]["combined"]["total"],
                                "pairedDifference": float(tot("C")[c] - tot("A")[c]),
                                "v3Drawdown": cmp_[c]["A"]["combined"]["maxDrawdown"],
                                "cDrawdown": cmp_[c]["C"]["combined"]["maxDrawdown"],
                                "developmentDifference": cmp_[c]["C"]["development"]["total"] - cmp_[c]["A"]["development"]["total"],
                                "referenceDifference": cmp_[c]["C"]["reference"]["total"] - cmp_[c]["A"]["reference"]["total"]}
                            for c in CELLS}
    out["armCDrawdownR5"] = {p: {"v3": cmp_[BASE]["A"][p]["maxDrawdown"], "C": cmp_[BASE]["C"][p]["maxDrawdown"]}
                             for p in ("combined", "development", "reference")}

    # claims quoted in the closing documents: (name, expected, actual, tolerance)
    sd = lambda arm: {k: float(fr(v)) for k, v in s["arms"][arm]["values"]["sumD"].items()}
    cc = d["pairedDaily"]["concentration"]["C"]
    st = d["strengthAnalysis"]["cells"][BASE]["decisionBinding"]
    fl = d["filterReselection"]["cells"]["C"][BASE]
    ar = d["armCChangedDays"]["summaryBase"]
    ct = d["contamination"]["cells"]["C"][BASE]
    c0 = lambda arm, p="combined": cmp_[BASE][arm][p]
    claims = [
        ("C base net v3", 286.18, c0("A")["total"]), ("C base net", 371.32, c0("C")["total"]),
        ("C paired difference", 85.15, sd("C")["combined"]), ("C development difference", 91.97, sd("C")["development"]),
        ("C reference difference", -6.82, sd("C")["reference"]),
        ("C trades", 111, c0("C")["trades"]), ("v3 trades", 111, c0("A")["trades"]),
        ("C drawdown v3", 1058.46, c0("A")["maxDrawdown"]), ("C drawdown", 998.42, c0("C")["maxDrawdown"]),
        ("C overshoot v3", 843.04, c0("A")["overshootGross"]), ("C overshoot", 845.31, c0("C")["overshootGross"]),
        ("C first5 v3", 4, c0("A")["first5"]), ("C first5", 4, c0("C")["first5"]),
        ("C first10 v3", 6, c0("A")["first10"]), ("C first10", 6, c0("C")["first10"]),
        ("C bootstrap mean", 0.58, d["pairedDaily"]["concentration"]["C"]["bootstrap"]["combined"]["meanD"]),
        ("C bootstrap low", -2.32, d["pairedDaily"]["concentration"]["C"]["bootstrap"]["combined"]["ci95"][0]),
        ("C bootstrap high", 3.26, d["pairedDaily"]["concentration"]["C"]["bootstrap"]["combined"]["ci95"][1]),
        ("R8a largest day contribution", 134.17, float(fr(s["arms"]["C"]["values"]["maxD"]))),
        ("R8a leave-one-out", -49.02, float(fr(s["arms"]["C"]["values"]["sumD"]["combined"]) - fr(s["arms"]["C"]["values"]["maxD"]))),
        ("D net", 478.74, c0("D")["total"]), ("E net", 635.30, c0("E")["total"]), ("B net", 794.24, c0("B")["total"]),
        ("D drawdown", 869.25, c0("D")["maxDrawdown"]), ("E drawdown", 672.15, c0("E")["maxDrawdown"]),
        ("B drawdown", 322.95, c0("B")["maxDrawdown"]), ("D trades", 109, c0("D")["trades"]),
        ("E trades", 105, c0("E")["trades"]), ("B trades", 87, c0("B")["trades"]),
        ("E reference difference", 97.91, sd("E")["reference"]),
        ("E retention", 94.6, round(100 * 105 / 111, 1)),
        ("strength (0,150] n", 12, st["(0,150]"]["trades"]), ("strength (0,150] net", -196.73, st["(0,150]"]["total"]),
        ("strength (150,300] n", 3, st["(150,300]"]["trades"]), ("strength (150,300] net", 5.25, st["(150,300]"]["total"]),
        ("strength (300,500] n", 12, st["(300,500]"]["trades"]), ("strength (300,500] net", -178.93, st["(300,500]"]["total"]),
        ("strength (500,1000] n", 17, st["(500,1000]"]["trades"]), ("strength (500,1000] net", -426.25, st["(500,1000]"]["total"]),
        ("strength >1000 n", 13, st[">1000"]["trades"]), ("strength >1000 net", 265.62, st[">1000"]["total"]),
        ("strength <=1000 n (post-hoc aggregation)", 44, sum(st[g]["trades"] for g in ("(0,150]", "(150,300]", "(300,500]", "(500,1000]"))),
        ("strength <=1000 net (post-hoc aggregation)", -796.66, sum(st[g]["total"] for g in ("(0,150]", "(150,300]", "(300,500]", "(500,1000]"))),
        ("original 12 trades net", -196.73, fl["lostOriginalNet"]), ("replacement net", -111.58, fl["replacementNet"]),
        ("filter effect", 196.73, fl["filterEffect"]), ("reselection effect", -111.58, fl["reselectionEffect"]),
        ("total effect", 85.15, fl["totalDifference"]),
        ("same-side v3 net", 17.64, ar["sameSideLater"]["v3Net"]), ("same-side candidate net", -113.60, ar["sameSideLater"]["candidateNet"]),
        ("same-side difference", -131.25, ar["sameSideLater"]["pairedDiff"]),
        ("opposite-side v3 net", -214.37, ar["oppositeSide"]["v3Net"]), ("opposite-side candidate net", 2.02, ar["oppositeSide"]["candidateNet"]),
        ("opposite-side difference", 216.39, ar["oppositeSide"]["pairedDiff"]),
        ("2026-06-30 v3", -61.47, ct["v3Net"]), ("2026-06-30 candidate", -83.15, ct["candidateNet"]),
        ("2026-06-30 difference", -21.68, ct["pairedDiff"]),
    ]
    rows = [{"claim": n, "expected": e, "actual": float(x), "pass": abs(float(x) - e) <= 0.0051 + 1e-9}
            for n, e, x in claims]
    out["claims"] = rows
    out["claimsChecked"] = len(rows)
    out["mismatches"] = [r for r in rows if not r["pass"]]
    out["note"] = "claims are rounded to 2 decimals (0.1 for the retention percentage); a mismatch above 0.005 is reported"
    with open(a.out, "x", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(out, indent=1, sort_keys=True) + "\n")
    print(json.dumps({"claimsChecked": len(rows), "mismatches": [r["claim"] for r in out["mismatches"]],
                      "capture": {k: round(v["captureRatio"], 4) for k, v in cap.items()}}))
    return 0 if not out["mismatches"] else 3


if __name__ == "__main__":
    sys.exit(main())
