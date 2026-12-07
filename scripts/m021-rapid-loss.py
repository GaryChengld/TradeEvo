#!/usr/bin/env python
"""M021 Rapid Loss Development & Stop Overshoot: diagnostic on v3 and v25 from the frozen E022 run records.

Design: strategies/odte-spx-credit-spread/research/M021-rapid-loss-development-stop-overshoot.md (revision 1, frozen).
No backtest, no engine, no sealed data. Order: verify provenance -> parse -> analyze. Outputs are create-only.

  python -B m021-rapid-loss.py verify   --e022 DIR --repo DIR --out FILE
  python -B m021-rapid-loss.py coverage --e022 DIR --repo DIR --out FILE
  python -B m021-rapid-loss.py analyze  --e022 DIR --repo DIR --out FILE --summary FILE
"""

import argparse
import hashlib
import json
import re
import statistics
import sys
from fractions import Fraction as F
from pathlib import Path

CELLS = ("a1.0-b1.0", "a0.6-b0.6", "a0.6-b1.0", "a1.0-b0.6")
BASE = CELLS[0]
SEAL = "2026-11-24"
DEV_END = "2026-08-31"
BINDINGS_SHA = "9e4bb7e2a7838bede19f66ac78bbcb69696a6512a6fa8510c6cd3a062e3c48b3"
STORAGE_SHA = "6fb9d14a77bce59358bc5b0a54e2545ffd8100f208864114e0bb62efd3b05f59"
SCORE_SHA = "44fc33f78cc22b35d7b4d35c9ac2ba84b8bd49a8778db93dbdc1d0f6981b242f"
DESCRIPTIVE_SHA = "9bf46e89271dfb56f0cc2426433e6e3ae493e4181ec71d50728cb25a56cf367d"
DESIGN_SHA = "84bc2f86b3c5e7c249d9cca897a144f65a9bb90b4d8923fd628b8b2c36cb24d3"
RAW_OVERALL = "90076494fa782c314d26a226cb68443f344929e21af3e08f13fa78422fefdbb2"
DAYS_SHA = "02bd591a7ac825f448851164d2a578c1589d64ff1ddf7738a8b5bdcbddf59c57"
BINDING_COUNT_V3 = 57
TOL = F(1, 1_000_000)

BANDS = [("10:00-11:00", 600, 660), ("11:00-12:00", 660, 720), ("12:00-13:00", 720, 780), ("13:00-14:00", 780, 840),
         ("14:00-15:00", 840, 901)]
DIST = [("[0,0.5)", F(0), F(1, 2)), ("[0.5,1.0)", F(1, 2), F(1)), ("[1.0,1.5)", F(1), F(3, 2)), ("[1.5,inf)", F(3, 2), None)]
STRENGTH = [("S<=0", None, 0), ("(0,150]", 0, 150), ("(150,300]", 150, 300), ("(300,500]", 300, 500),
            ("(500,1000]", 500, 1000), (">1000", 1000, None)]
FORBIDDEN_COVERAGE_WORDS = ("pnl", "profit", "loss", "overshoot", "netpnl", "fill", "drawdown")


class Stop(Exception):
    """A STOP condition of the execution protocol."""


def sha(b):
    return hashlib.sha256(b).hexdigest()


def ex(x):
    """Exact decimal value of a JSON number (its shortest decimal text)."""
    if isinstance(x, bool) or x is None:
        raise Stop(f"not a number: {x!r}")
    return F(repr(x)) if isinstance(x, float) else F(x)


def minutes(hms):
    h, m, *_ = (int(p) for p in hms.split(":"))
    return h * 60 + m


def fl(x):
    return None if x is None else float(x)


def create_only(path, obj):
    with open(path, "x", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(obj, indent=1, sort_keys=True) + "\n")


# ---------------------------------------------------------------------------------------------------------------
# provenance
# ---------------------------------------------------------------------------------------------------------------

def read_verified(path, expected, what):
    b = Path(path).read_bytes()
    if sha(b) != expected:
        raise Stop(f"{what}: SHA-256 differs from the bound value")
    return b


def verify_inputs(e022, repo):
    """Every input is verified by full SHA-256 BEFORE it is parsed. Returns the verified bytes and a record."""
    e022, repo = Path(e022), Path(repo)
    rec = {"files": {}, "steps": []}
    bb = read_verified(e022 / "phase2-r3/bindings.json", BINDINGS_SHA, "bindings")
    sb = read_verified(e022 / "phase2-r3-storage.json", STORAGE_SHA, "r3 storage manifest")
    score = read_verified(e022 / "phase3/score.json", SCORE_SHA, "E022 score")
    desc = read_verified(e022 / "phase3/descriptive.json", DESCRIPTIVE_SHA, "E022 descriptive")
    rec["steps"].append("bindings, r3 storage manifest, score, descriptive: SHA-256 match")
    bindings, storage = json.loads(bb), json.loads(sb)
    entries = {e["path"]: e for e in (storage.get("files") or storage.get("entries") or [])}
    runs = {}
    for cell in CELLS:
        r = bindings["v3Runs"][cell]
        runs[("v3", cell)] = read_verified(r["path"], r["sha256"], f"v3 run {cell}")
        found = [e for p, e in entries.items() if p.startswith(f"cand/run-E-{cell}/") and p.endswith(".json")]
        if len(found) != 1:
            raise Stop(f"v25 run {cell}: {len(found)} manifest entries")
        runs[("v25", cell)] = read_verified(e022 / "phase2-r3" / found[0]["path"], found[0]["sha256"], f"v25 run {cell}")
        rec["files"][f"v3:{cell}"] = bindings["v3Runs"][cell]["sha256"]
        rec["files"][f"v25:{cell}"] = found[0]["sha256"]
    rec["steps"].append("8 run records: SHA-256 match (v3 from bindings, v25 from the r3 storage manifest)")
    cfg = {}
    for cell in CELLS:
        c = bindings["candConfigs"][f"E:{cell}"]
        rel = repo / "strategies/odte-spx-credit-spread/experiments/E022" / f"v25-{cell}.json"
        cfg[("v25", cell)] = read_verified(rel, c["sha256"], f"v25 config {cell}")
        base = "odte-spx-credit-spread.json" if cell == BASE else f"experiments/E004/{cell}.json"
        cfg[("v3", cell)] = read_verified(repo / "strategies/odte-spx-credit-spread" / base,
                                          bindings["refConfigs"][cell]["sha256"], f"v3 config {cell}")
    rec["steps"].append("8 configurations: SHA-256 match against the E022 bindings")
    # raw data: names in the frozen range only; later files are never opened
    rd = bindings["rawData"]
    if rd["last"] > SEAL:
        raise Stop("bound raw range ends after the seal")
    names = sorted(p.name for p in Path(rd["dir"]).iterdir()
                   if re.fullmatch(r"\d{4}-\d{2}-\d{2}\.json", p.name) and f"{rd['first']}.json" <= p.name <= f"{rd['last']}.json")
    if len(names) != rd["files"]:
        raise Stop(f"raw files in range {len(names)} != {rd['files']}")
    overall = sha("".join(f"{n[:-5]}:{sha((Path(rd['dir']) / n).read_bytes())}\n" for n in names).encode())
    if overall != RAW_OVERALL or overall != rd["overall"]:
        raise Stop("raw-data overall hash differs")
    rec["steps"].append(f"raw data: {len(names)} files 2026-04-01..{SEAL}, overall hash match (verified, not parsed)")
    mf = bindings["e008Manifest"]
    mb = read_verified(mf["path"], mf["sha256"], "E008 manifest")
    per = json.loads(mb)["periods"]
    days = sorted(per["development"] + per["reference"])
    if (len(days), len(per["development"]), len(per["reference"])) != (146, 95, 51) or sha("\n".join(days).encode()) != DAYS_SHA:
        raise Stop("valid-day list differs from the frozen one")
    if days[-1] > SEAL or max(per["development"]) > DEV_END or min(per["reference"]) <= DEV_END:
        raise Stop("valid-day periods differ")
    rec["steps"].append("valid days: 146 (development 95, reference 51), list hash match")
    return {"bindings": bindings, "runs": runs, "cfg": cfg, "score": json.loads(score), "desc": json.loads(desc),
            "periods": per, "days": days}, rec


def code_identity(repo):
    repo = Path(repo)
    out = {}
    for rel in ("scripts/m021-rapid-loss.py", "scripts/test_m021_rapid_loss.py",
                "strategies/odte-spx-credit-spread/research/M021-rapid-loss-development-stop-overshoot.md"):
        p = repo / rel
        out[rel] = sha(p.read_bytes()) if p.exists() else None
    if out["strategies/odte-spx-credit-spread/research/M021-rapid-loss-development-stop-overshoot.md"] != DESIGN_SHA:
        raise Stop("the M021 design differs from the frozen revision 1")
    return out


def load_runs(v):
    """Parse the verified run records; check version, status and the identity of the settings."""
    out = {}
    for (arm, cell), b in v["runs"].items():
        r = json.loads(b)
        want = 3 if arm == "v3" else 25
        if r["status"] != "COMPLETED" or r["strategy"]["version"] != want:
            raise Stop(f"{arm} {cell}: status or version")
        cfg = json.loads(v["cfg"][(arm, cell)])
        strip = lambda d: {k: x for k, x in d.items() if k != "trace"}
        if strip(r["strategy"]["settings"]) != strip(cfg["settings"]):
            raise Stop(f"{arm} {cell}: run settings differ from the bound configuration")
        st = r["strategy"]["settings"]
        if ex(st.get("commission", 0)) != 0:
            raise Stop(f"{arm} {cell}: commission is not 0")
        out[(arm, cell)] = {"trades": r["details"]["trades"], "trace": r["details"].get("trace"), "settings": st,
                            "points": st["points"], "threshold": st["scoreThreshold"],
                            "slip": ex(st["slippage"]), "sl": ex(st["stopLossMultiple"])}
    return out


# ---------------------------------------------------------------------------------------------------------------
# coverage (outcome-free: field presence only)
# ---------------------------------------------------------------------------------------------------------------

TRADE_FIELDS = ("date", "side", "shortStrike", "longStrike", "entryTime", "exitTime", "exitReason", "holdMinutes",
                "entryEmPts", "spxAtEntry", "vixAtEntry", "ruleResults", "callScore", "putScore", "entryFacts")
RESULT_FIELDS = ("entryFill", "exitFill", "entryPrice", "netPnl")   # presence is counted; no value is read


def step_rows(trace_by_date, t):
    rows = [x for x in trace_by_date.get(t["date"], []) if minutes(t["entryTime"]) < minutes(x["time"]) <= minutes(t["exitTime"])]
    return sorted(rows, key=lambda x: minutes(x["time"]))


def index_trace(trace):
    d = {}
    for x in trace or []:
        d.setdefault(x["date"], []).append(x)
    return d


def coverage(runs):
    out = {"format": "m021-coverage/1", "note": "field presence only; no value of any trade result is read or reported",
           "cells": {}}
    for (arm, cell), r in sorted(runs.items()):
        trades, tbd = r["trades"], index_trace(r["trace"])
        c = {"trades": len(trades), "traceAvailable": bool(r["trace"]),
             "missingTradeField": {f: sum(1 for t in trades if f not in t or t[f] is None) for f in TRADE_FIELDS},
             "tradesWithAllResultFields": sum(1 for t in trades if all(t.get(f) is not None for f in RESULT_FIELDS)),
             "missingEntryFact": {f: sum(1 for t in trades if (t.get("entryFacts") or {}).get(f) is None)
                                  for f in ("add", "minutesToClose")}}
        if r["trace"]:
            full = 0
            steps = 0
            for t in trades:
                rows = step_rows(tbd, t)
                ok = (len(rows) * 5 == t["holdMinutes"] and rows and rows[-1]["decision"] == "CLOSE"
                      and all(x.get("markPrice") is not None and (x.get("facts") or {}).get("spx") is not None
                              and (x["facts"].get("vix") is not None) for x in rows))
                steps += len(rows)
                full += 1 if ok else 0
            c["pathStepRows"] = steps
            c["tradesWithCompleteStepPath"] = full
        else:
            c["pathStepRows"] = 0
            c["tradesWithCompleteStepPath"] = 0
            c["unanswerable"] = ["step model values after entry (no trace in this record)",
                                 "step SPX and VIX after entry", "adverse movement and the one-step and path measures"]
        out["cells"][f"{arm}:{cell}"] = c
    bad = [k for k in json.dumps(out).lower().split('"') if any(w in k for w in FORBIDDEN_COVERAGE_WORDS)]
    if bad:
        raise Stop(f"coverage output contains outcome words: {bad[:3]}")
    return out


# ---------------------------------------------------------------------------------------------------------------
# measures
# ---------------------------------------------------------------------------------------------------------------

def is_stop(t):
    return t["exitReason"] == "STOP_LOSS"


def overshoot(t, r):
    if not is_stop(t):
        return F(0)
    return max(F(0), (ex(t["exitFill"]) - r["slip"]) - r["sl"] * ex(t["entryFill"])) * 100


def decompose(t, r):
    """-netPnl = T + O + S (+ commission 0); returns the residual (exact) for a stop trade."""
    T = (r["sl"] - 1) * ex(t["entryFill"]) * 100
    O = overshoot(t, r)
    S = r["slip"] * 100
    return {"threshold": T, "overshoot": O, "slippage": S, "residual": (-ex(t["netPnl"])) - (T + O + S)}


def mean(xs):
    xs = list(xs)
    return float(sum(xs, F(0)) / len(xs)) if xs else None


def median(xs):
    xs = [float(x) for x in xs]
    return statistics.median(xs) if xs else None


def metrics(trades, days, r):
    n, ds = len(trades), len(days)
    stops = [t for t in trades if is_stop(t)]
    pnls = sorted(ex(t["netPnl"]) for t in trades)
    ov = sum((overshoot(t, r) for t in stops), F(0))
    r5 = sum(1 for t in stops if t["holdMinutes"] <= 5)
    r10 = sum(1 for t in stops if t["holdMinutes"] <= 10)
    ratio = lambda a, b: float(F(a) / b) if b else None
    return {"days": ds, "trades": n, "net": fl(sum(pnls, F(0))), "stops": len(stops), "stopRateOfTrades": ratio(len(stops), n),
            "rapid5": r5, "rapid10": r10, "rapid5OfTrades": ratio(r5, n), "rapid5OfStops": ratio(r5, len(stops)),
            "rapid10OfTrades": ratio(r10, n), "rapid10OfStops": ratio(r10, len(stops)), "rapid10PerDay": ratio(r10, ds),
            "overshootTotal": fl(ov), "overshootPerStop": ratio(ov, len(stops)) if stops else None,
            "overshootPerTrade": ratio(ov, n) if n else None, "overshootPerDay": ratio(ov, ds),
            "worst1": fl(pnls[0]) if pnls else None, "worst5": fl(sum(pnls[:5], F(0))), "worst10": fl(sum(pnls[:10], F(0))),
            "stopLossTotal": fl(sum((ex(t["netPnl"]) for t in stops), F(0)))}


def split_periods(trades, per):
    d, rf = set(per["development"]), set(per["reference"])
    return {"combined": trades, "development": [t for t in trades if t["date"] in d],
            "reference": [t for t in trades if t["date"] in rf]}


def periods_days(per, days):
    return {"combined": days, "development": per["development"], "reference": per["reference"]}


def band(v, spec):
    for name, lo, hi in spec:
        if (lo is None or v > lo) and (hi is None or v <= hi):
            return name
    return None


def time_band(t):
    m = minutes(t["entryTime"])
    for name, lo, hi in BANDS:
        if lo <= m < hi:
            return name
    return None


def dist_ratio(t):
    em = ex(t["entryEmPts"])
    return abs(ex(t["shortStrike"]) - ex(t["spxAtEntry"])) / em if em > 0 else None


def dist_band(t):
    q = dist_ratio(t)
    if q is None:
        return None
    for name, lo, hi in DIST:
        if q >= lo and (hi is None or q < hi):
            return name
    return None


def strength(t):
    a = (t.get("entryFacts") or {}).get("add")
    if a is None:
        return None
    return -ex(a) if t["side"] == "CALL" else ex(a)


def strength_group(t):
    s = strength(t)
    return None if s is None else band(s, STRENGTH)


def binding(t, r):
    """Decision-binding under the trade's own version: the side's ADD rule is TRUE and the score without its point is below the threshold."""
    rule, score = ("call-add-weak", t["callScore"]) if t["side"] == "CALL" else ("put-add-strong", t["putScore"])
    return t["ruleResults"].get(rule) == "TRUE" and score - ex(r["points"][rule]) < ex(r["threshold"])


def combo(t):
    pre = t["side"].lower() + "-"
    return "+".join(sorted(k for k, v in t["ruleResults"].items() if v == "TRUE" and (k.startswith(pre) or k == "positive-gamma")))


def group_table(trades, keyf, r, days):
    groups = {}
    missing = 0
    for t in trades:
        k = keyf(t)
        if k is None:
            missing += 1
            continue
        groups.setdefault(str(k), []).append(t)
    out = {"denominator": len(trades), "missing": missing, "groups": {}}
    for k in sorted(groups):
        m = metrics(groups[k], days, r)
        out["groups"][k] = {kk: m[kk] for kk in ("trades", "net", "stops", "rapid5", "rapid10", "overshootTotal", "stopLossTotal")}
    return out


def month_key(t):
    return t["date"][:7]


# ---------------------------------------------------------------------------------------------------------------
# identity comparison and daily events
# ---------------------------------------------------------------------------------------------------------------

IDENT_FIELDS = ("entryFill", "exitFill", "exitTime", "exitReason", "netPnl")


def key(t):
    return (t["date"], t["side"], ex(t["shortStrike"]), ex(t["longStrike"]), t["entryTime"])


def classify_day(a, b):
    if a is None and b is None:
        return "NO_TRADE_BOTH"
    if b is None:
        return "NO_TRADE_AFTER_REMOVAL"
    if a is None:
        return "NEW_AFTER_NO_TRADE"
    if key(a) == key(b):
        return "COMMON_IDENTITY"
    if a["side"] != b["side"]:
        return "OPPOSITE_SIDE_REPLACEMENT"
    if (ex(a["shortStrike"]), ex(a["longStrike"])) == (ex(b["shortStrike"]), ex(b["longStrike"])):
        return "ENTRY_TIME_CHANGE"
    return "SAME_SIDE_REPLACEMENT"


def by_day(trades, days):
    d = {}
    for t in trades:
        if t["date"] in d:
            raise Stop(f"more than one trade on {t['date']}")
        d[t["date"]] = t
    stray = set(d) - set(days)
    if stray:
        raise Stop(f"trades outside the valid days: {sorted(stray)[:3]}")
    return d


def presence(a, b):
    return "COMMON" if a and b else "ALLEVIATED" if a else "NEW" if b else "NONE"


def magnitude(a, b):
    if a == 0 and b == 0:
        return "NONE"
    if b == 0:
        return "ALLEVIATED"
    if a == 0:
        return "NEW"
    return "COMMON_REDUCED" if b < a else "COMMON_INCREASED" if b > a else "COMMON_EQUAL"


def daily_comparison(a_tr, b_tr, ra, rb, days, per):
    da, db = by_day(a_tr, days), by_day(b_tr, days)
    rows = []
    for d in days:
        a, b = da.get(d), db.get(d)
        cls = classify_day(a, b)
        if cls == "COMMON_IDENTITY":
            for f in IDENT_FIELDS:
                if a[f] != b[f]:
                    raise Stop(f"COMMON identity on {d} differs in {f}: {a[f]} != {b[f]}")
        ev = lambda t, r: {"stop": bool(t and is_stop(t)), "r5": bool(t and is_stop(t) and t["holdMinutes"] <= 5),
                           "r10": bool(t and is_stop(t) and t["holdMinutes"] <= 10), "over": overshoot(t, r) if t else F(0),
                           "loss": max(F(0), -ex(t["netPnl"])) if t else F(0), "net": ex(t["netPnl"]) if t else F(0)}
        ea, eb = ev(a, ra), ev(b, rb)
        rows.append({"date": d, "identity": cls, "stop": presence(ea["stop"], eb["stop"]), "r5": presence(ea["r5"], eb["r5"]),
                     "r10": presence(ea["r10"], eb["r10"]), "overshoot": magnitude(ea["over"], eb["over"]),
                     "loss": magnitude(ea["loss"], eb["loss"]), "dOver": eb["over"] - ea["over"], "dLoss": eb["loss"] - ea["loss"],
                     "dNet": eb["net"] - ea["net"], "a": a, "b": b})
    out = {"identityCounts": {}, "presence": {}, "magnitude": {}, "paired": {}, "cross": {}}
    pds = periods_days(per, days)
    for p, ds in pds.items():
        sel = [r for r in rows if r["date"] in set(ds)]
        out["identityCounts"][p] = _count(sel, "identity")
        out["presence"][p] = {k: _count(sel, k) for k in ("stop", "r5", "r10")}
        out["magnitude"][p] = {k: _count(sel, k) for k in ("overshoot", "loss")}
        out["paired"][p] = {"days": len(sel), "sumDeltaOvershoot": fl(sum((r["dOver"] for r in sel), F(0))),
                            "sumDeltaObservedLoss": fl(sum((r["dLoss"] for r in sel), F(0))),
                            "sumDeltaNet": fl(sum((r["dNet"] for r in sel), F(0))),
                            "meanDeltaOvershootPerDay": mean(r["dOver"] for r in sel),
                            "meanDeltaNetPerDay": mean(r["dNet"] for r in sel)}
        out["cross"][p] = {"identityByStopPresence": _cross(sel, "identity", "stop"),
                           "identityByOvershootMagnitude": _cross(sel, "identity", "overshoot"),
                           "identityByRapid10Presence": _cross(sel, "identity", "r10")}
    return out, rows


def _count(rows, k):
    c = {}
    for r in rows:
        c[r[k]] = c.get(r[k], 0) + 1
    return dict(sorted(c.items()))


def _cross(rows, k1, k2):
    c = {}
    for r in rows:
        c.setdefault(r[k1], {})
        c[r[k1]][r[k2]] = c[r[k1]].get(r[k2], 0) + 1
    return {a: dict(sorted(b.items())) for a, b in sorted(c.items())}


# ---------------------------------------------------------------------------------------------------------------
# path (base cell only)
# ---------------------------------------------------------------------------------------------------------------

def path_of(t, tbd, r):
    """Path measures of one trade, or (None, reason) when the recorded steps do not support them."""
    rows = step_rows(tbd, t)
    if not rows:
        return None, "NO_STEPS"
    if len(rows) * 5 != t["holdMinutes"] or rows[-1]["decision"] != "CLOSE":
        return None, "STEPS_INCOMPLETE"
    try:
        marks = [ex(x["markPrice"]) for x in rows]
        spx = [ex(x["facts"]["spx"]) for x in rows]
        vix = [ex(x["facts"]["vix"]) for x in rows]
    except (KeyError, Stop, TypeError):
        return None, "FIELD_MISSING"
    if abs((marks[-1] + r["slip"]) - ex(t["exitFill"])) > F(1, 10**9):
        return None, "EXIT_MARK_MISMATCH"
    entry_mark, fill, s0, v0 = ex(t["entryPrice"]), ex(t["entryFill"]), ex(t["spxAtEntry"]), ex(t["vixAtEntry"])
    sign = 1 if t["side"] == "CALL" else -1
    adv = [sign * (s - s0) for s in spx]
    prev = marks[-2] if len(marks) > 1 else entry_mark
    rise = marks[-1] - entry_mark
    return {"oneStep": is_stop(t) and len(rows) == 1, "steps": len(rows),
            "stepsInLossBeforeExit": sum(1 for m in marks[:-1] if m > entry_mark),
            "finalStepShare": (marks[-1] - prev) / rise if rise > 0 else None,
            "spxAdverseAtExit": adv[-1], "spxAdverseMax": max(adv), "vixMoveAtExit": vix[-1] - v0,
            "vixMoveMax": max(v - v0 for v in vix), "maxUnrealizedLoss": min((fill - m) * 100 for m in marks)}, None


def outcome_group(t):
    if is_stop(t):
        return "RAPID_STOP" if t["holdMinutes"] <= 10 else "OTHER_STOP"
    return "TAKE_PROFIT" if t["exitReason"] == "TAKE_PROFIT" else "OTHER_EXIT"


def contrast(trades, tbd, r):
    groups = {}
    missing = {}
    for t in trades:
        g = outcome_group(t)
        p, why = path_of(t, tbd, r)
        row = {"hold": t["holdMinutes"], "minToClose": None if (t.get("entryFacts") or {}).get("minutesToClose") is None else ex(t["entryFacts"]["minutesToClose"]),
               "spx": ex(t["spxAtEntry"]), "vix": ex(t["vixAtEntry"]), "emPts": ex(t["entryEmPts"]), "dist": dist_ratio(t),
               "S": strength(t), "path": p}
        groups.setdefault(g, []).append(row)
        if p is None:
            missing.setdefault(g, {}).setdefault(why, 0)
            missing[g][why] += 1
    out = {}
    for g, rows in sorted(groups.items()):
        ps = [x["path"] for x in rows if x["path"]]
        f = lambda k: [x[k] for x in rows if x[k] is not None]
        pf = lambda k: [p[k] for p in ps if p[k] is not None]
        out[g] = {"trades": len(rows), "withPath": len(ps), "missingPath": missing.get(g, {}),
                  "entry": {k: {"n": len(f(k)), "mean": mean(f(k)), "median": median(f(k))}
                            for k in ("minToClose", "spx", "vix", "emPts", "dist", "S")},
                  "path": {k: {"n": len(pf(k)), "mean": mean(pf(k)), "median": median(pf(k))}
                           for k in ("spxAdverseAtExit", "spxAdverseMax", "vixMoveAtExit", "vixMoveMax", "maxUnrealizedLoss",
                                     "stepsInLossBeforeExit", "finalStepShare")},
                  "oneStepStops": sum(1 for p in ps if p["oneStep"])}
    return out


# ---------------------------------------------------------------------------------------------------------------
# analysis
# ---------------------------------------------------------------------------------------------------------------

def per_version(trades, r, per, days, tbd):
    out = {}
    pds = periods_days(per, days)
    for p, ts in split_periods(trades, per).items():
        ds = pds[p]
        stops = [t for t in ts if is_stop(t)]
        top = sorted((overshoot(t, r) for t in stops), reverse=True)
        tot = sum(top, F(0))
        dec = [decompose(t, r) for t in stops]
        out[p] = {"metrics": metrics(ts, ds, r),
                  "decomposition": {"stops": len(stops), "thresholdLossTotal": fl(sum((d["threshold"] for d in dec), F(0))),
                                    "overshootTotal": fl(tot), "exitSlippageTotal": fl(sum((d["slippage"] for d in dec), F(0))),
                                    "observedLossTotal": fl(sum((-ex(t["netPnl"]) for t in stops), F(0))),
                                    "maxAbsResidual": fl(max((abs(d["residual"]) for d in dec), default=F(0))),
                                    "top3OvershootShare": float(sum(top[:3], F(0)) / tot) if tot else None},
                  "tables": {"addBinding": group_table(ts, lambda t: "binding" if binding(t, r) else "non-binding", r, ds),
                             "addStrength": group_table(ts, strength_group, r, ds),
                             "ruleCombination": group_table(ts, combo, r, ds),
                             "entryTimeBand": group_table(ts, time_band, r, ds),
                             "distanceOverExpectedMove": group_table(ts, dist_band, r, ds),
                             "month": group_table(ts, month_key, r, ds), "side": group_table(ts, lambda t: t["side"], r, ds),
                             "exitReason": group_table(ts, lambda t: t["exitReason"], r, ds)}}
    return out


def cross_checks(runs, desc, per, days):
    """Our totals against the E022 descriptive record (1e-6). A mismatch is a STOP."""
    problems = []
    cmpc = desc["comparison"]["cells"]
    for cell in CELLS:
        for arm, k in (("v3", "A"), ("v25", "E")):
            r = runs[(arm, cell)]
            m = metrics(r["trades"], days, r)
            ref = cmpc[cell][k]["combined"]
            for ours, theirs in (("trades", "trades"), ("net", "total"), ("stops", "stopCount"), ("rapid5", "first5"),
                                 ("rapid10", "first10"), ("overshootTotal", "overshootGross"), ("worst5", "worst5"),
                                 ("worst10", "worst10")):
                if abs(F(repr(float(m[ours]))) - F(repr(float(ref[theirs])))) > TOL:
                    problems.append(f"{arm} {cell} {ours}: {m[ours]} != {ref[theirs]}")
    return problems


def analyze(runs, desc, per, days):
    problems = cross_checks(runs, desc, per, days)
    if problems:
        raise Stop("cross-check against E022 descriptive.json failed: " + "; ".join(problems[:4]))
    b3 = sum(1 for t in runs[("v3", BASE)]["trades"] if binding(t, runs[("v3", BASE)]))
    if b3 != BINDING_COUNT_V3:
        raise Stop(f"v3 decision-binding trades {b3} != {BINDING_COUNT_V3}")
    for k, r in runs.items():                                  # decomposition identity, every stop trade, every cell
        for t in r["trades"]:
            if is_stop(t) and abs(decompose(t, r)["residual"]) > TOL:
                raise Stop(f"loss decomposition residual on {k} {t['date']}")
    out = {"format": "m021-diagnostic/1", "designSha256": DESIGN_SHA, "periods": {"days": len(days), "development": len(per["development"]),
                                                                              "reference": len(per["reference"])},
           "crossChecks": {"status": "PASS", "against": "E022 descriptive.json", "cells": list(CELLS), "tolerance": "1e-6"},
           "v3BindingTrades": b3, "cells": {}}
    out["v25BindingTrades"] = sum(1 for t in runs[("v25", BASE)]["trades"] if binding(t, runs[("v25", BASE)]))
    for cell in CELLS:
        r3, r25 = runs[("v3", cell)], runs[("v25", cell)]
        c = {"v3": per_version(r3["trades"], r3, per, days, index_trace(r3["trace"])),
             "v25": per_version(r25["trades"], r25, per, days, index_trace(r25["trace"]))}
        cmp_, rows = daily_comparison(r3["trades"], r25["trades"], r3, r25, days, per)
        c["comparison"] = cmp_
        if cell == BASE:
            c["dayRows"] = [{"date": x["date"], "identity": x["identity"], "stop": x["stop"], "r5": x["r5"], "r10": x["r10"],
                             "overshoot": x["overshoot"], "loss": x["loss"], "dOvershoot": fl(x["dOver"]), "dLoss": fl(x["dLoss"]),
                             "dNet": fl(x["dNet"]),
                             "v3": None if not x["a"] else {k: x["a"][k] for k in ("side", "shortStrike", "entryTime", "exitTime", "exitReason", "holdMinutes")},
                             "v25": None if not x["b"] else {k: x["b"][k] for k in ("side", "shortStrike", "entryTime", "exitTime", "exitReason", "holdMinutes")},
                             "v3Binding": bool(x["a"] and binding(x["a"], r3)),
                             "v25Binding": bool(x["b"] and binding(x["b"], r25)),
                             "v3BindingOfV25CommonTrade": bool(x["a"]) and x["identity"] == "COMMON_IDENTITY" and binding(x["a"], r3)}
                            for x in rows if x["identity"] != "NO_TRADE_BOTH"]
            for arm, rr in (("v3", r3), ("v25", r25)):
                tbd = index_trace(rr["trace"])
                c[arm]["pathContrast"] = {p: contrast(ts, tbd, rr) for p, ts in split_periods(rr["trades"], per).items()}
        else:
            c["pathUnanswerable"] = {"reason": "the record has no trace: step model values, step SPX/VIX, adverse movement, "
                                               "one-step and loss-path measures are UNANSWERABLE for this cell",
                                     "tradesAffected": {"v3": len(r3["trades"]), "v25": len(r25["trades"])}}
        out["cells"][cell] = c
    # consistency of conclusions across the four pricing cells (signs of the paired differences, combined)
    cons = {}
    for k in ("sumDeltaOvershoot", "sumDeltaObservedLoss", "sumDeltaNet"):
        cons[k] = {cell: out["cells"][cell]["comparison"]["paired"]["combined"][k] for cell in CELLS}
    cons["stopCountDelta"] = {cell: out["cells"][cell]["v25"]["combined"]["metrics"]["stops"] - out["cells"][cell]["v3"]["combined"]["metrics"]["stops"] for cell in CELLS}
    cons["rapid10Delta"] = {cell: out["cells"][cell]["v25"]["combined"]["metrics"]["rapid10"] - out["cells"][cell]["v3"]["combined"]["metrics"]["rapid10"] for cell in CELLS}
    out["pricingConsistency"] = cons
    return out


def summary(d):
    b = d["cells"][BASE]
    keep = lambda v, p: {k: b[v][p]["metrics"][k] for k in ("trades", "net", "stops", "rapid5", "rapid10", "overshootTotal", "overshootPerStop",
                                                              "worst1", "worst5", "worst10")}
    return {"format": "m021-summary/1", "base": {v: {p: keep(v, p) for p in ("combined", "development", "reference")} for v in ("v3", "v25")},
            "identityCountsBase": b["comparison"]["identityCounts"]["combined"], "presenceBase": b["comparison"]["presence"]["combined"],
            "magnitudeBase": b["comparison"]["magnitude"]["combined"], "pricingConsistency": d["pricingConsistency"],
            "bindingTrades": {"v3": d["v3BindingTrades"], "v25": d["v25BindingTrades"]},
            "note": "descriptive and observational; no rule, threshold or adoption is derived"}


# ---------------------------------------------------------------------------------------------------------------

def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=("verify", "coverage", "analyze"))
    ap.add_argument("--e022", required=True)
    ap.add_argument("--repo", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--summary")
    a = ap.parse_args(argv)
    try:
        v, rec = verify_inputs(a.e022, a.repo)
        ident = code_identity(a.repo)
        if a.cmd == "verify":
            create_only(a.out, {"format": "m021-provenance/1", "status": "PASS", "order": "verify provenance -> parse -> analyze",
                                "steps": rec["steps"], "inputFiles": rec["files"], "bindingsSha256": BINDINGS_SHA,
                                "storageSha256": STORAGE_SHA, "designSha256": DESIGN_SHA, "codeSha256": ident,
                                "codeBinding": "file SHA-256 (no implementation commit is authorized)"})
            print("provenance PASS")
            return 0
        runs = load_runs(v)
        if a.cmd == "coverage":
            create_only(a.out, coverage(runs))
            print("coverage written")
            return 0
        d = analyze(runs, v["desc"], v["periods"], v["days"])
        create_only(a.out, d)
        create_only(a.summary, summary(d))
        print("analysis written")
        return 0
    except Stop as e:
        print(f"STOP: {e}", file=sys.stderr)
        return 3


if __name__ == "__main__":
    sys.exit(main())
