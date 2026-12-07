"""E022 driver: ADD confirmation threshold and neutral zone (design revision 1, section 21 of
strategies/odte-spx-credit-spread/experiments/E022-add-confirmation-threshold.md).

  configs   --out-dir DIR [--ref CELL=FILE ...]
            the twelve candidate configs (arms C, D, E x four cells) from the v3 reference configs; create-only
  coverage  --bindings FILE --bindings-sha256 S --out FILE
            Phase 2A, outcome-free: verify every bound SHA-256, then parse, project and replay; mechanism checks,
            transitions, reach, ADD strength, monthly diagnostic, contaminated points, scenario fill
  parity    --bindings FILE --bindings-sha256 S --coverage FILE --rerun CELL=RUN ... --cand ARM:CELL=RUN ...
            [--engine-commit C] --out FILE
            Phase 2B, equality only: G0, P1-P7 (P8 runs at scoring)
  score     --bindings FILE --bindings-sha256 S --coverage FILE --parity FILE --cand ARM:CELL=RUN ... --out FILE
            Phase 3: P8, R1-R8a for arm C, D and E descriptively, the classification and the descriptive tables
  storage   --root DIR --out FILE | --verify FILE --root DIR      (E008's storage manifest)

The bindings file names every real input with its SHA-256 (design 21.9). Every output is create-only (UTF-8, LF, final
newline). No input dated after 2026-11-24 is opened. Exit 0 = done, 2 = invalid input or an existing output,
3 = STOP (written to the output where one is written), 4 = an unexpected error.

E008 and M011 modules are imported unchanged; nothing here modifies them.
"""

import argparse
import copy
import importlib.util
import json
import math
import re
import subprocess
import sys
import types
from collections import Counter
from fractions import Fraction as F
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent


def _load(name, filename):
    spec = importlib.util.spec_from_file_location(name, HERE / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


drv = _load("e008_driver", "e008-add-information-value.py")
sc = drv.sc
rp = drv.rp
m11x = sc.m11x
Stop = rp.Stop
Invalid = drv.Invalid

STRATEGY_DIR = REPO / "strategies" / "odte-spx-credit-spread"
E022_DIR = STRATEGY_DIR / "experiments" / "E022"
CELLS = sc.CELLS
BASE = sc.BASE
PERIODS = rp.PERIODS
EPS = sc.TOL                                     # 1e-6 USD, every money comparison
SEAL = "2026-11-24"
THRESHOLDS = {"C": 150, "D": 300, "E": 500}
VERSIONS = {"C": 23, "D": 24, "E": 25}
ARMS = ("A", "B", "C", "D", "E")
PRIMARY = "C"
CALL_RULE, PUT_RULE = rp.CALL_RULE, rp.PUT_RULE
OWN = {"CALL": "C", "PUT": "P"}


def _loaded_code_files():
    """This file and every repository module actually loaded under it (walked through the loaded module objects, so
    a transitive import such as m011-exploration -> m011-v3-diagnosis is included)."""
    files, seen, stack = {Path(__file__).name}, set(), [drv]
    while stack:
        m = stack.pop()
        if id(m) in seen:
            continue
        seen.add(id(m))
        f = getattr(m, "__file__", None)
        if f and Path(f).resolve().parent == HERE:
            files.add(Path(f).name)
            stack += [v for v in vars(m).values() if isinstance(v, types.ModuleType)]
    return tuple(sorted(files))


CODE_FILES = _loaded_code_files()
GROUPS = (("S<=0", None, 0), ("(0,150]", 0, 150), ("(150,300]", 150, 300), ("(300,500]", 300, 500),
          ("(500,1000]", 500, 1000), (">1000", 1000, None))
REACH_MIN = {"combined": 10, "development": 3, "reference": 3}
FORMAT = "e022/1"
# keys a Phase 2 record may never carry (design 21.3); matched case-insensitively as substrings of every key
FORBIDDEN_KEYS = ("pnl", "exit", "mark", "drawdown", "overshoot", "profit", "winrate", "wins", "loss", "price",
                  "entryfill", "mae", "mfe", "holdminutes", "breach")
P5_COMPARED = ("facts", "quality", "candidates")
P5_NOT_COMPARED = ("decision", "reason", "side", "candidate", "markPrice", "warnings")


# --- small helpers ---------------------------------------------------------------------------------------------------

def exact(x):
    if isinstance(x, bool) or not isinstance(x, (int, float, F)) or isinstance(x, float) and not math.isfinite(x):
        raise Stop(f"not a finite number: {x!r}")
    return F(repr(x)) if isinstance(x, float) else F(x)


def minutes(t):
    """'HH:MM' or 'HH:MM:SS' -> exact minutes since midnight."""
    parts = [int(p) for p in t.split(":")]
    return F(parts[0] * 60 + parts[1]) + (F(parts[2], 60) if len(parts) > 2 else 0)


def code_binding():
    return {f: drv.sha256_file(HERE / f) for f in CODE_FILES}


def meta():
    return {"code": code_binding(), "provenance": drv.provenance()}


def periods_of(days, dev_end=drv.DEV_END):
    return drv.periods_from_days(days, dev_end)


def where_of(periods):
    return {d: p for p in PERIODS for d in periods[p]}


# --- threshold codes (design 21.1, 21.2) ----------------------------------------------------------------------------

def threshold_code(status, value, t):
    """'-' unless ADD is VALID; 'C' iff ADD < -t, 'P' iff ADD > t, else '0' (the boundary values +-t are neutral)."""
    if status != "VALID":
        return "-"
    x, t = exact(value), F(t)
    return "C" if x < -t else "P" if x > t else "0"


def add_projection(run, days):
    """Date -> per window step {time, status, age, add}: quality.add and, when VALID, facts.add. Nothing else."""
    max_age = ((run.get("strategy") or {}).get("settings") or {}).get("maxAddAgeMinutes")
    if not isinstance(max_age, int):
        raise Stop("maxAddAgeMinutes missing from the run's strategy")
    wanted = set(days)
    by = {}
    for r in (run.get("details") or {}).get("trace") or []:
        if r.get("date") in wanted and rp.HMS[0] <= rp.hms(r["time"]) <= rp.HMS[-1]:
            by.setdefault(r["date"], []).append(r)
    out = {}
    for d in days:
        rows = sorted(by.get(d, []), key=lambda r: rp.hms(r["time"]))
        if tuple(rp.hms(r["time"]) for r in rows) != rp.HMS:
            raise Stop(f"{d}: the trace does not hold exactly the {len(rp.HMS)} window steps")
        steps = []
        for r in rows:
            q = (r.get("quality") or {}).get("add") or {}
            st, age = q.get("status"), q.get("ageMinutes")
            if st not in ("VALID", "STALE", "MISSING", "INVALID"):
                raise Stop(f"{d} {r['time']}: ADD status {st!r}")
            v = None
            if st == "VALID":
                v = (r.get("facts") or {}).get("add")
                exact(v)
                if isinstance(age, bool) or not isinstance(age, int) or not 0 <= age <= max_age:
                    raise Stop(f"{d} {r['time']}: VALID ADD with age {age!r}")
            steps.append({"time": rp.hms(r["time"]), "status": st, "age": age, "add": v})
        out[d] = steps
    return out


def codes(proj, t):
    return {d: "".join(threshold_code(s["status"], s["add"], t) for s in steps) for d, steps in proj.items()}


def arm_codes(view, proj):
    real = rp.real_codes(view)
    if codes(proj, 0) != real:
        raise Stop("the ADD projection at threshold 0 does not reproduce v3's recorded ADD codes")
    out = {"A": real, "B": rp.applied_codes(view, "B", None, real)}
    out.update({arm: codes(proj, t) for arm, t in THRESHOLDS.items()})
    return out


# --- mechanism and transitions (design 21.3) ------------------------------------------------------------------------

def _tied(row, view, code):
    c, p = rp.scores_with(row, view, code)
    thr = view["params"]["threshold"]
    return row["q"] and code != "-" and c >= thr and p >= thr and c == p


def transitions(view, outcomes, real, applied, v3, entries, binding):
    """Per day: how the arm's entry differs from v3's, with the mechanism checks. Raises Stop on anything removing
    ADD points cannot cause: a different OPEN at v3's own step, a lost entry that was not decision-binding or kept its
    point, a new OPEN that is not a broken v3 tie, or a kept entry displaced by a later one. Used for arms B-E."""
    days = {}
    for d in view["validDays"]:
        a, x = v3[d], entries[d]
        rec = {"v3": a, "arm": x, "changed": a != x, "category": rp.COARSE[rp.day_category(a, x)],
               "detail": rp.day_category(a, x)}
        if a is not None:
            i = rp.HMS.index(a[0])
            own = OWN[a[1]]
            at = outcomes[d][i][applied[d][i]]
            if at is not None and at != a:
                raise Stop(f"{d}: the threshold changes the OPEN at v3's own step ({a} -> {at})")
            lost = at is None
            removed = real[d][i] == own and applied[d][i] != own
            if lost and not (binding.get(d) is True and removed and applied[d][i] == "0"):
                raise Stop(f"{d}: v3's entry is lost at its own step but was not decision-binding with its own ADD "
                           "point removed")
            if not lost and x != a and not (x is not None and x[0] < a[0]):
                raise Stop(f"{d}: a kept v3 entry is displaced by a later, same-time or missing entry")
            rec.update({"pointRemovedAtEntryStep": removed, "lostAtEntryStep": lost,
                        "bindingLosingPoint": binding.get(d) is True and removed})
            if x == a:
                rec["transition"] = "pointRemovedEntryKept" if removed else "unchanged"
            elif x is None:
                rec["transition"] = "lostDayNoTrade"
            elif x[0] < a[0]:
                rec["transition"] = "lostReplacedEarlier" if lost else "keptDisplacedByEarlier"
            else:
                rec["transition"] = "lostReplacedLater"
        else:
            rec["transition"] = "addedTradeDay" if x is not None else "noTradeBoth"
        if x is not None and x != a and (a is None or x[0] < a[0]):
            j = rp.HMS.index(x[0])
            row = view["rows"][d][j]
            if outcomes[d][j][real[d][j]] is not None or not _tied(row, view, real[d][j]) \
                    or applied[d][j] == real[d][j]:
                raise Stop(f"{d}: a new OPEN at {x[0]} that does not come from a v3 tie broken by the threshold")
        crit = [rp.HMS[i] for i in range(len(rp.HMS))
                if outcomes[d][i][applied[d][i]] != outcomes[d][i][real[d][i]]]
        rec["criticalSteps"] = crit
        days[d] = rec
    return days


TRANSITION_KEYS = ("unchanged", "pointRemovedEntryKept", "lostDayNoTrade", "lostReplacedEarlier",
                   "lostReplacedLater", "keptDisplacedByEarlier", "addedTradeDay", "noTradeBoth")


def transition_counts(days, where):
    out = {}
    for p in PERIODS + ("combined",):
        sel = [r for d, r in days.items() if p == "combined" or where[d] == p]
        c = Counter(r["transition"] for r in sel)
        cat = Counter(r["category"] for r in sel)
        moved = [r for r in sel if r["v3"] is not None and r["arm"] is not None and r["changed"]]
        out[p] = {**{k: c.get(k, 0) for k in TRANSITION_KEYS},
                  "categories": {rp.COARSE_KEYS[k]: cat.get(k, 0) for k in rp.COARSE_KEYS},
                  "bindingTradesLosingAddPoint": sum(1 for r in sel if r.get("bindingLosingPoint")),
                  "addPointRemovedAtEntryStep": sum(1 for r in sel if r.get("pointRemovedAtEntryStep")),
                  "entryNotOpenAtItsStep": sum(1 for r in sel if r.get("lostAtEntryStep")),
                  "removedTrades": sum(1 for r in sel if r["v3"] is not None and r["arm"] is None),
                  "earlierEntries": sum(1 for r in moved if r["arm"][0] < r["v3"][0]),
                  "laterEntries": sum(1 for r in moved if r["arm"][0] > r["v3"][0]),
                  "sameSideReplacements": sum(1 for r in moved if r["arm"][1] == r["v3"][1]),
                  "sideChanges": sum(1 for r in moved if r["arm"][1] != r["v3"][1]),
                  "addedTradeDays": sum(1 for r in sel if r["v3"] is None and r["arm"] is not None),
                  "changedDays": sum(1 for r in sel if r["changed"]),
                  "criticalSteps": sum(len(r["criticalSteps"]) for r in sel),
                  "criticalDays": sum(1 for r in sel if r["criticalSteps"]),
                  "v3Trades": sum(1 for r in sel if r["v3"] is not None),
                  "armTrades": sum(1 for r in sel if r["arm"] is not None),
                  "armTradesBySide": dict(Counter(r["arm"][1] for r in sel if r["arm"] is not None))}
    return out


TABLE_ARMS = {"C": "+-150", "D": "+-300", "E": "+-500", "B": "ADD removed (v22)"}


def phase2a_table(counts):
    """One row per threshold: entry-step effects first, then whole-day effects (design 21.3, Phase 2A table)."""
    rows = []
    for arm, label in TABLE_ARMS.items():
        c = counts[arm]
        k = c["combined"]
        rows.append({"arm": arm, "threshold": label,
                     "originalBindingTradesLosingAddPoint": k["bindingTradesLosingAddPoint"],
                     "originalOpenInvalidatedAtItsStep": k["entryNotOpenAtItsStep"],
                     "unchangedEntries": k["unchanged"] + k["pointRemovedEntryKept"],
                     "removedTrades": k["removedTrades"], "earlierEntries": k["earlierEntries"],
                     "laterEntries": k["laterEntries"], "sideChanges": k["sideChanges"],
                     "addedTradeDays": k["addedTradeDays"], "finalTradeCount": k["armTrades"],
                     "changedDaysCombined": k["changedDays"],
                     "changedDaysDevelopment": c["development"]["changedDays"],
                     "changedDaysReference": c["reference"]["changedDays"]})
    return rows


# --- reach (design 21.5, 22) ----------------------------------------------------------------------------------------

def reach(changed_by_arm, trades_by_arm=None, n_v3=None):
    """changed_by_arm: arm -> {period: changed days}. INSUFFICIENT REACH is decided on arm C only. Label reachability
    follows from facts fixed before economics: equal entry identities give D_t = 0 (deterministic engine, same
    pricing), so a period without a changed day cannot improve; one changed day makes sum - max = 0 (R8a); a trade
    count outside the band fails R6."""
    c = changed_by_arm[PRIMARY]
    short = [p for p, n in REACH_MIN.items() if c[p] < n]
    out = {"rule": "INSUFFICIENT REACH iff arm C changed days < 10 combined, or < 3 development, or < 3 reference",
           "changedDays": changed_by_arm, "insufficientReach": bool(short), "shortIn": short,
           "decision": "INSUFFICIENT REACH" if short else "REACH ADEQUATE"}
    reach_by_arm = {}
    for arm, ch in changed_by_arm.items():
        if arm not in THRESHOLDS:
            continue
        r = {"R2": "possible" if ch["combined"] > 0 else "cannot pass (no changed day)",
             "R3": "possible" if all(ch[p] > 0 for p in PERIODS)
             else "cannot pass (no changed day in " + ", ".join(p for p in PERIODS if ch[p] == 0) + ")",
             "R8a": "possible" if ch["combined"] >= 2 else "cannot pass (at most one changed day)"}
        if trades_by_arm is not None and n_v3 is not None:
            lo, hi = math.ceil(F(4, 5) * n_v3), math.floor(F(6, 5) * n_v3)
            n = trades_by_arm[arm]
            r["R6"] = (f"passes ({n} in {lo}-{hi}; trade count is fixed by the entries)" if lo <= n <= hi
                       else f"cannot pass ({n} outside {lo}-{hi})")
        r["advantagePossible"] = all(v.startswith(("possible", "passes")) for k, v in r.items())
        reach_by_arm[arm] = r
    out["labelReachability"] = reach_by_arm
    out["note"] = ("reachability is not a result; insufficient reach is a limitation, not an integrity failure; no "
                   "threshold, data range or criterion changes because of it")
    return out


# --- ADD strength (design 6, 21.3) ----------------------------------------------------------------------------------

def group_of(s):
    s = exact(s)
    for name, lo, hi in GROUPS:
        if (lo is None or s > lo) and (hi is None or s <= hi):
            return name
    raise Stop(f"strength {s} in no group")


def strength(side, add):
    return -exact(add) if side == "CALL" else exact(add)


def strength_table(values):
    v = [exact(x) for x in values]
    n = len(v)
    c = Counter(group_of(x) for x in v)
    out = {"n": n, "groups": {g: {"n": c.get(g, 0), "share": float(F(c.get(g, 0), n)) if n else None}
                              for g, _, _ in GROUPS}}
    if v:
        out["stats"] = {"min": float(min(v)), **{f"p{q}": float(rp.quantile7(v, F(q, 100)))
                                                 for q in (10, 25, 50, 75, 90)}, "max": float(max(v))}
    return out


def strength_report(view, proj, v3, binding_trades, where):
    trades = []
    for d in view["validDays"]:
        a = v3[d]
        if a is None:
            continue
        i = rp.HMS.index(a[0])
        s = proj[d][i]
        if s["status"] != "VALID":
            raise Stop(f"{d}: a v3 entry without a VALID ADD")
        trades.append({"date": d, "side": a[1], "i": i, "S": strength(a[1], s["add"])})
    by_date = {t["date"]: t for t in binding_trades}
    if set(by_date) != {t["date"] for t in trades}:
        raise Stop("binding verdicts and v3 trades are on different days")
    pops = {"allTrades": trades,
            "G1_decisionBinding": [t for t in trades if by_date[t["date"]]["decisionBinding"]],
            "G2_triggeredNotBinding": [t for t in trades if by_date[t["date"]]["triggered"]
                                       and not by_date[t["date"]]["decisionBinding"]],
            "G3_ownSideNotTriggered": [t for t in trades if not by_date[t["date"]]["triggered"]]}
    if sum(len(pops[k]) for k in pops if k != "allTrades") != len(trades):
        raise Stop("G1 + G2 + G3 differ from the v3 trades")
    out = {}
    for name, ts in pops.items():
        dims = {p: [t for t in ts if p == "combined" or where[t["date"]] == p] for p in PERIODS + ("combined",)}
        dims.update({side: [t for t in ts if t["side"] == side] for side in ("CALL", "PUT")})
        dims["firstStep"] = [t for t in ts if t["i"] == 0]
        dims.update({f"hour{h}": [t for t in ts if rp.hour_of(t["i"]) == h] for h in rp.HOURS})
        out[name] = {k: strength_table([t["S"] for t in v]) for k, v in dims.items()}
    steps = [s["add"] for d in view["validDays"] for s in proj[d] if s["status"] == "VALID"]
    out["allValidSteps"] = {"ADD": strength_table(steps), "S_CALL": strength_table([-exact(x) for x in steps]),
                            "S_PUT": strength_table(steps)}
    return {"populations": out, "groups": [g for g, _, _ in GROUPS],
            "tradeGroup": {t["date"]: group_of(t["S"]) for t in trades},
            "definition": "S = -ADD for CALL, S = ADD for PUT, at the step used; groups S<=0, (0,150], (150,300], "
                          "(300,500], (500,1000], >1000"}


# --- monthly diagnostic (design 21.3, 22; outcome-free, no criterion) -----------------------------------------------

def monthly(view, proj, outcomes, applied, v3):
    sets = {}
    for d in view["validDays"]:
        m = d[:7]
        entry_i = rp.HMS.index(v3[d][0]) if v3[d] is not None else None
        for i, (row, s) in enumerate(zip(view["rows"][d], proj[d])):
            if s["status"] != "VALID":
                continue
            o = outcomes[d][i]
            decisive = o[applied["A"][d][i]] != o["0"]
            item = {"abs": abs(exact(s["add"])), "codes": {arm: applied[arm][d][i] for arm in applied},
                    "decisive": decisive, "actualEntry": decisive and i == entry_i}
            sets.setdefault(m, {"validAdd": [], "dataGate": [], "entryPossible": []})
            sets[m]["validAdd"].append(item)
            if row["q"]:
                sets[m]["dataGate"].append(item)
                if any(o[k] is not None for k in rp.CODES):
                    sets[m]["entryPossible"].append(item)

    def removed(items):
        return {"n": len(items), "removedShare": {
            arm: float(F(sum(1 for x in items if x["codes"][arm] != x["codes"]["A"]), len(items))) if items else None
            for arm in THRESHOLDS}}

    def describe(items):
        n = len(items)
        if not n:
            return {"n": 0}
        ab = [x["abs"] for x in items]
        out = {"n": n, "absAdd": {"p25": float(rp.quantile7(ab, F(1, 4))), "median": float(rp.quantile7(ab, F(1, 2))),
                                  "p75": float(rp.quantile7(ab, F(3, 4)))},
               "neutralShare": {str(t): float(F(sum(1 for a in ab if a <= t), n)) for t in THRESHOLDS.values()},
               "triggerShare": {arm: {"CALL": float(F(sum(1 for x in items if x["codes"][arm] == "C"), n)),
                                      "PUT": float(F(sum(1 for x in items if x["codes"][arm] == "P"), n))}
                                for arm in ("A",) + tuple(THRESHOLDS)}}
        out["decisiveV3Point"] = removed([x for x in items if x["decisive"]])
        out["actualEntryBinding"] = removed([x for x in items if x["actualEntry"]])
        return out

    return {"months": {m: {k: describe(v) for k, v in s.items()} for m, s in sorted(sets.items())},
            "denominators": {"validAdd": "window steps with a VALID ADD",
                             "dataGate": "valid-ADD steps where SPX, VIX and walls are VALID",
                             "entryPossible": "data-gate steps where some ADD assignment (C, P or 0) opens"},
            "decisiveV3Point": "step-level decision binding: the step's immediate decision under v3's real code "
                               "differs from its decision with code 0 (no ADD point); most such steps are never the "
                               "day's first eligible OPEN",
            "actualEntryBinding": "the decisive step is v3's actual first eligible OPEN of the day (a decision-binding "
                                  "trade); only these change an actual v3 trade at its own step",
            "note": "outcome-free and descriptive; no criterion, no threshold change, no dynamic threshold"}


# --- raw data, ADD source records and contamination (design 21.4, 22) -----------------------------------------------

HISTORY_END = F(16 * 60)


def raw_blobs(raw_dir, first, last, expected_overall):
    """The bytes of every raw file first..last, verified against the overall hash before any is parsed."""
    if last > SEAL:
        raise Invalid(f"raw range ends after {SEAL}")
    names = sorted(p.name for p in Path(raw_dir).iterdir()
                   if p.name.endswith(".json") and f"{first}.json" <= p.name <= f"{last}.json")
    blobs = {n[:-5]: (Path(raw_dir) / n).read_bytes() for n in names}
    overall = drv.sha256_bytes("".join(f"{d}:{drv.sha256_bytes(b)}\n" for d, b in blobs.items()).encode())
    if overall != expected_overall:
        raise Stop(f"raw data overall hash {overall} != {expected_overall}")
    return blobs


def engine_time(v):
    """The engine's history time parsing (DayData.time): text, trimmed, full-width colon, a one-digit hour padded,
    then ISO local time (HH:mm, HH:mm:ss or HH:mm:ss.fff). Exact minutes, or None when the engine rejects it."""
    if not isinstance(v, str):
        return None
    s = v.strip().replace("：", ":")
    if len(s) > 1 and s[1] == ":":
        s = "0" + s
    parts = s.split(":")
    try:
        if len(parts) not in (2, 3) or any(len(p) != 2 for p in parts[:2]):
            return None
        h, m = int(parts[0]), int(parts[1])
        sec = F(0)
        if len(parts) == 3:
            whole, _, frac = parts[2].partition(".")
            if len(whole) != 2 or (frac and not frac.isdigit()) or len(frac) > 9:
                return None
            sec = F(int(whole)) + (F(int(frac), 10 ** len(frac)) if frac else 0)
            if sec >= 60:
                return None
        if not (0 <= h < 24 and 0 <= m < 60):
            return None
    except ValueError:
        return None
    return F(h * 60 + m) + sec / 60


def engine_number(v):
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) else None


def history_points(blob):
    """other_indexes_history as the engine keeps it: file order, points before 16:00 with a parsable time; ADD and
    VIX only when finite numbers. Each point keeps its index in the file (its record identity)."""
    j = json.loads(blob)
    out = []
    for idx, p in enumerate(((j.get("market_data") or {}).get("other_indexes_history")) or []):
        t = engine_time(p.get("time")) if isinstance(p, dict) else None
        if t is None or t >= HISTORY_END:
            continue
        out.append({"index": idx, "time": p.get("time"), "t": t, "add": engine_number(p.get("add")),
                    "vix": engine_number(p.get("vix"))})
    return out


def asof_source(points, step_t):
    """MarketView.latestAdd: the last point in file order at or before T with a non-null ADD."""
    for p in reversed(points):
        if p["t"] <= step_t and p["add"] is not None:
            return p
    return None


def contamination_label(p):
    if p["add"] is None or p["add"] == int(p["add"]):
        return None
    return "CONFIRMED CONTAMINATION" if p["vix"] is not None and p["vix"] == p["add"] else "SUSPECTED CONTAMINATION"


def source_tracking(blobs, view, proj, outcomes, applied, entries, v3, max_age):
    """Each window step's ADD source record by the engine's as-of rule on the verified raw bytes, checked against the
    trace (status, value, age). A consistent step is an ENGINE AS-OF SOURCE; an inconsistent one falls back to a value
    and age match and is an INFERRED SOURCE MATCH (with its candidate count). Contamination is reported per point,
    per step that selected it, and on three levels per arm."""
    points_out, inconsistent, steps_total = [], [], 0
    level1, level2, level2_stale = set(), set(), set()
    level3 = {arm: set() for arm in ("B",) + tuple(THRESHOLDS)}
    for d in view["validDays"]:
        if d not in blobs:
            raise Stop(f"{d}: no raw file")
        pts = history_points(blobs[d])
        bad = {p["index"]: p for p in pts if contamination_label(p)}
        if bad:
            level1.add(d)
        uses = {k: [] for k in bad}
        for i, s in enumerate(proj[d]):
            steps_total += 1
            step_t = minutes(s["time"])
            src = asof_source(pts, step_t)
            age = None if src is None else math.floor(step_t - src["t"])
            want = "MISSING" if src is None else "VALID" if age <= max_age else "STALE"
            ok = s["status"] == want and (src is None or s["age"] == age) and \
                (s["status"] != "VALID" or exact(s["add"]) == exact(src["add"]))
            method, cands = "ENGINE AS-OF SOURCE", None
            if not ok:
                method = "INFERRED SOURCE MATCH"
                cands = [p for p in pts if s["status"] in ("VALID", "STALE") and p["add"] is not None
                         and p["t"] <= step_t and math.floor(step_t - p["t"]) == s["age"]
                         and (s["status"] != "VALID" or exact(p["add"]) == exact(s["add"]))]
                inconsistent.append({"date": d, "step": s["time"], "traceStatus": s["status"], "asOfStatus": want,
                                     "candidates": len(cands)})
                src = cands[0] if len(cands) == 1 else None
            if src is None or src["index"] not in bad:
                continue
            row = view["rows"][d][i]
            real = applied["A"][d][i]
            base = rp.scores_with(row, view, real)
            use = {"step": s["time"], "status": s["status"], "ageMinutes": s["age"], "matchMethod": method,
                   "v3": {"code": real, "ruleResults": list(rp.RULE_RESULTS[real])}, "arms": {}}
            if cands is not None:
                use["inferredCandidates"] = len(cands)
            for arm in level3:
                k = applied[arm][d][i]
                sc_ = rp.scores_with(row, view, k)
                changed = outcomes[d][i][k] != outcomes[d][i][real]
                use["arms"][arm] = {"code": k, "ruleResults": list(rp.RULE_RESULTS[k]),
                                    "scoreChange": {"call": sc_[0] - base[0], "put": sc_[1] - base[1]},
                                    "openDecisionChanged": changed,
                                    "dayEntryIdentityDiffers": entries[arm][d] != v3[d]}
                if s["status"] == "VALID" and changed and entries[arm][d] != v3[d]:
                    level3[arm].add(d)
            (level2 if s["status"] == "VALID" else level2_stale).add(d)
            uses[src["index"]].append(use)
        for k, p in sorted(bad.items()):
            same = sum(1 for q in pts if q["add"] is not None and q["index"] != k and q["add"] == p["add"])
            points_out.append({"date": d, "index": k, "time": p["time"], "value": p["add"],
                               "label": contamination_label(p),
                               "evidence": "the same record's vix field holds the identical value"
                               if contamination_label(p).startswith("CONFIRMED")
                               else "a non-integer ADD value (ADD is an integer count); no field match",
                               "otherRecordsWithSameValue": same, "steps": uses[k], "stepsUsing": len(uses[k])})
    return {"points": points_out, "counts": dict(Counter(p["label"] for p in points_out)),
            "levels": {"L1_daysWithContaminatedRecord": sorted(level1),
                       "L2_daysWithValidEvaluationUsingIt": sorted(level2),
                       "L2_daysSelectingItOnlyAsStale": sorted(level2_stale - level2),
                       "L3_daysDecisionChangedAndIdentityDiffers": {a: sorted(v) for a, v in level3.items()}},
            "levelDefinitions": {
                "L1": "a valid day whose raw ADD history holds a contaminated (non-integer) record",
                "L2": "a window step's VALID ADD came from such a record (an entry evaluation used it)",
                "L3": "an L2 step whose OPEN decision changes under the arm, on a day whose final entry identity "
                      "differs from v3's; not a causal proof"},
            "sourceMatching": {"steps": steps_total, "inconsistentWithTrace": len(inconsistent),
                               "inconsistent": inconsistent[:50],
                               "rule": "as-of: the last record in file order at or before T with a finite ADD; age = "
                                       "whole minutes (truncated) since the record; VALID iff age <= maxAddAgeMinutes"},
            "policy": "kept as recorded in every arm: no repair, no exclusion, not treated as missing",
            "limitations": ["non-integer detection does not find every contaminated ADD: a swapped value that happens "
                            "to be an integer cannot be detected",
                            "record identity is the index in the raw file; the source time has the file's precision",
                            "before 2026-04-20 the data age may be understated (wall-clock labels on delayed data); "
                            "no timestamp is rebuilt"]}


# --- scenario fill (design 21.3) ------------------------------------------------------------------------------------

def cell_settings(configs):
    out = {}
    for cell, cfg in configs.items():
        s = cfg["settings"]
        out[cell] = ((s.get("priceScenario") or {}).get("entryMultiplier"), s["slippage"], s["width"])
    return out


def scenario_fill(run, entries_by_arm, cells, reachable):
    by_key = rp._trace_candidates(run)
    out, stop = {}, False
    for cell, (mult, slip, width) in sorted(cells.items()):
        per_arm = {}
        for arm, ents in sorted(entries_by_arm.items()):
            sel = [(d,) + tuple(e) for d, e in ents.items() if e is not None]
            bad = rp._invalid(by_key, sel, mult, slip, width)
            per_arm[arm] = {"selected": len(sel), "invalid": len(bad), "invalidIdentities": [list(b) for b in bad]}
            stop = stop or bool(bad)
        bad_r = rp._invalid(by_key, reachable, mult, slip, width)
        out[cell] = {"entryMultiplier": mult, "slippage": slip, "width": width, "selected": per_arm,
                     "reachable": {"identities": len(reachable), "invalid": len(bad_r),
                                   "note": "potential risk only; not a gate"}}
    return {"cells": out, "stop": stop,
            "decision": "SELECTED INVALID FILL: STOP BEFORE ANY ENGINE RUN" if stop else "NO SELECTED INVALID FILL",
            "rule": "fill = min(width, a x modelPrice) - slippage (no scenario: modelPrice - slippage); valid iff > 0"}


def reachable_entries(view, outcomes):
    return sorted({(d,) + e for d in view["validDays"] for o in outcomes[d] for k in rp.CODES
                   for e in (o[k],) if e is not None})


# --- projection isolation (design 21.3) -----------------------------------------------------------------------------

def forbidden_keys(obj, path="$"):
    bad = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if any(f in str(k).lower() for f in FORBIDDEN_KEYS):
                bad.append(f"{path}.{k}")
            bad += forbidden_keys(v, f"{path}.{k}")
    elif isinstance(obj, (list, tuple)):
        for i, v in enumerate(obj):
            bad += forbidden_keys(v, f"{path}[{i}]")
    return bad


# --- bindings (design 21.9) -----------------------------------------------------------------------------------------

def read_bindings(path, expected_sha):
    b = Path(path).read_bytes()
    if drv.sha256_bytes(b) != expected_sha:
        raise Stop(f"bindings file hash {drv.sha256_bytes(b)} != {expected_sha}")
    return json.loads(b)


def verified_bytes(entry, what):
    """Read a bound file once and check its SHA-256 before anything parses it."""
    if not entry or "path" not in entry or "sha256" not in entry:
        raise Invalid(f"{what}: no path and sha256 in the bindings")
    b = Path(entry["path"]).read_bytes()
    got = drv.sha256_bytes(b)
    if got != entry["sha256"]:
        raise Stop(f"{what}: SHA-256 {got} != bound {entry['sha256']}")
    return b


def parse(b):
    return json.loads(b.decode("utf-8"))


def e008_binding_verdicts(b):
    """The only part of E008's coverage record E022 uses: date -> decisionBinding of each v3 trade (frozen and
    outcome-free). Nothing else of the record is kept."""
    trades = ((parse(b).get("binding") or {}).get("trades")) or []
    out = {}
    for t in trades:
        if not isinstance(t.get("date"), str) or not isinstance(t.get("decisionBinding"), bool):
            raise Stop("E008 coverage: a binding entry without a date and a boolean verdict")
        out[t["date"]] = t["decisionBinding"]
    return out


def e008_raw_overall(b):
    """The only part of E008's provenance record E022 uses: the raw-data overall hash."""
    return ((parse(b).get("rawData") or {}).get("overall"))


REAL_REQUIRED = ("design", "e008Coverage", "e008Manifest", "e008Provenance", "code", "validDays",
                 "implementationCommit", "jar")


def load_bound(bindings, purpose):
    """Every bound input is hash-verified before anything is parsed; then only what the purpose needs is parsed.
    coverage: the base v3 run (for its whitelisted projection), the reference configs, E008's binding verdicts and
    raw-data hash, the raw ADD history. parity / score: also the runs and configs."""
    if purpose not in ("coverage", "parity", "score"):
        raise Invalid(f"purpose {purpose}")
    synthetic = bindings.get("synthetic") is True
    if not synthetic:
        miss = [k for k in REAL_REQUIRED if k not in bindings]
        if miss:
            raise Invalid(f"real bindings lack {miss}")
    if "code" in bindings and bindings["code"] != code_binding():
        raise Stop("G0: the loaded Python modules differ from the bound code SHA-256")
    raw = {}
    for key in ("v3Runs", "v22Runs", "refConfigs", "v22Configs"):
        raw[key] = {cell: verified_bytes((bindings.get(key) or {}).get(cell), f"{key}.{cell}") for cell in CELLS}
    raw["candConfigs"] = {f"{arm}:{cell}": verified_bytes((bindings.get("candConfigs") or {}).get(f"{arm}:{cell}"),
                                                          f"candConfigs.{arm}:{cell}")
                          for arm in THRESHOLDS for cell in CELLS}
    for key in ("design", "e008Coverage", "e008Manifest", "e008Provenance", "jar"):
        raw[key] = verified_bytes(bindings[key], key) if bindings.get(key) else None
    rd = bindings.get("rawData") or {}
    blobs = raw_blobs(rd["dir"], rd["first"], rd["last"], rd["overall"])
    if "files" in rd and rd["files"] != len(blobs):
        raise Stop(f"raw data: {len(blobs)} files, bound {rd['files']}")
    # --- parse (after every hash above) ---
    out = {"blobs": blobs, "refConfigs": {c: parse(b) for c, b in raw["refConfigs"].items()},
           "candConfigs": {k: parse(b) for k, b in raw["candConfigs"].items()},
           "v3Runs": {BASE: parse(raw["v3Runs"][BASE])},
           "e008Verdicts": e008_binding_verdicts(raw["e008Coverage"]) if raw["e008Coverage"] else None}
    if raw["e008Provenance"] is not None and e008_raw_overall(raw["e008Provenance"]) != rd["overall"]:
        raise Stop("the raw-data overall hash differs from E008's provenance record")
    if purpose != "coverage":
        out["v3Runs"] = {c: parse(b) for c, b in raw["v3Runs"].items()}
        out["v22Runs"] = {c: parse(b) for c, b in raw["v22Runs"].items()}
        out["v22Configs"] = {c: parse(b) for c, b in raw["v22Configs"].items()}
    return out


def check_valid_days(days, periods, spec):
    """The frozen valid-day list: count, period sizes, first, last and the SHA-256 of the newline-joined dates."""
    if not spec:
        return
    got = {"count": len(days), "development": len(periods["development"]), "reference": len(periods["reference"]),
           "first": days[0] if days else None, "last": days[-1] if days else None,
           "sha256": drv.sha256_bytes("\n".join(days).encode())}
    diff = {k: (got.get(k), v) for k, v in spec.items() if got.get(k) != v}
    if diff:
        raise Stop(f"valid days differ from the bound list: {diff}")


# --- real bindings (design 21.9, 22.7): built once, in the clean clone, before any parse of a run --------------------

E008_RUN_KEYS = {"a1.0-b1.0": "1-1", "a0.6-b0.6": "0.6-0.6", "a0.6-b1.0": "0.6-1.0", "a1.0-b0.6": "1.0-0.6"}
FROZEN_DAYS = {"count": 146, "development": 95, "reference": 51}
RAW_FIRST, RAW_FILES = "2026-04-01", 148
DESIGN = STRATEGY_DIR / "experiments" / "E022-add-confirmation-threshold.md"


# --- E008's storage manifest (design 22.11): manifest-relative path -> storage root -> physical path -------------------

E008_STORAGE_SHA = "e178cb2c6915e0cf75d4b556d73c700b7d0f2b8c3f86b1f143f650fe9d3d1f8c"   # A033 and e008_phase3.sh
STORAGE_FORMAT = "e008-storage/1"
STORAGE_ROOT = "phase2"    # directory of E008's results the paths of storage-phase2.json are relative to


def load_storage_manifest(path, expected_sha):
    """E008's storage-phase2.json: SHA-256 of the whole file first, then the format, then one entry per path. A
    duplicate path is a STOP; the file is never modified."""
    b = Path(path).read_bytes()
    if drv.sha256_bytes(b) != expected_sha:
        raise Stop("E008 storage manifest: SHA-256 differs from the bound value")
    m = parse(b)
    if m.get("format") != STORAGE_FORMAT:
        raise Stop(f"E008 storage manifest: unexpected format {m.get('format')!r}")
    out = {}
    for f in m.get("files") or []:
        rel, sha = f.get("path"), f.get("sha256")
        if not isinstance(rel, str) or not isinstance(sha, str) or len(sha) != 64:
            raise Stop("E008 storage manifest: an entry without a path and a full SHA-256")
        if rel in out:
            raise Stop(f"E008 storage manifest: duplicate entry {rel}")
        out[rel] = sha
    return out


def resolve_stored(entries, root, rel, what):
    """The physical file of a manifest-relative path: exactly root / rel, exactly one manifest entry, inside the
    storage root, and its physical SHA-256 equal to the entry. No search, no prefix stripping, no skipping."""
    parts = rel.split("/")
    if rel.startswith("/") or "\\" in rel or ".." in parts or ":" in rel or "" in parts:
        raise Stop(f"{what}: manifest path {rel!r} is not a plain relative path")
    if rel not in entries:
        raise Stop(f"{what}: E008's storage manifest has no entry for {rel!r}")
    base = Path(root).resolve()
    phys = (base / rel).resolve()
    if base not in phys.parents:
        raise Stop(f"{what}: {rel!r} resolves outside the storage root")
    if not phys.is_file():
        raise Stop(f"{what}: manifest path {rel!r} has no file under the storage root")
    if drv.sha256_file(phys) != entries[rel]:
        raise Stop(f"{what}: SHA-256 differs from E008's storage record")
    return phys


def _entry(path):
    p = Path(path)
    return {"path": p.as_posix(), "bytes": p.stat().st_size, "sha256": drv.sha256_file(p)}


def build_bindings(e008_dir, e008_provenance_sha, raw_dir, jar, repo=None, prov=None):
    """Real bindings from E008's frozen records. Only hashes, paths, the raw-data hash, E008's pinned run list, its
    config hashes, its storage hashes and its manifest periods are read; no run is parsed. Every cross-check that
    fails is a STOP."""
    repo = Path(repo or REPO)
    prov = prov or drv.provenance()
    if not prov["clean"] or prov["autocrlf"] != "false" or not prov["commit"]:
        raise Stop(f"bindings: not a clean core.autocrlf=false checkout ({prov})")
    e8 = Path(e008_dir)
    pb = (e8 / "phase3" / "provenance.json").read_bytes()
    if drv.sha256_bytes(pb) != e008_provenance_sha:
        raise Stop("E008 provenance record: SHA-256 differs from the bound value")
    p8 = parse(pb)
    rd = p8["rawData"]
    if (rd["first"], rd["last"], rd["files"]) != (RAW_FIRST, SEAL, RAW_FILES):
        raise Stop(f"E008 raw range {rd['first']}..{rd['last']} ({rd['files']} files)")
    blobs = raw_blobs(raw_dir, rd["first"], rd["last"], rd["overall"])
    if len(blobs) != RAW_FILES:
        raise Stop(f"raw data: {len(blobs)} files, expected {RAW_FILES}")
    storage = load_storage_manifest(e8 / "storage-phase2.json", E008_STORAGE_SHA)
    root = e8 / STORAGE_ROOT
    v3, v22 = {}, {}
    for cell in CELLS:
        r = p8["runs"][E008_RUN_KEYS[cell]]
        v3[cell] = _entry(r["path"])
        if v3[cell]["sha256"] != r["sha256"]:
            raise Stop(f"pinned v3 run {cell}: SHA-256 differs from E008's provenance")
        runs = sorted((root / "p3" / f"run-{cell}").glob("*.json"))
        if len(runs) != 1:
            raise Stop(f"v22 run {cell}: {len(runs)} files")
        v22[cell] = _entry(resolve_stored(storage, root, f"p3/run-{cell}/{runs[0].name}", f"v22 run {cell}"))
    cov = _entry(resolve_stored(storage, root, "coverage-full.json", "E008 coverage-full"))
    man = _entry(e8 / "phase2" / "manifest.json")
    if man["sha256"] != (e8 / "phase2" / "manifest.sha256").read_text(encoding="utf-8").strip():
        raise Stop("E008 manifest: SHA-256 differs from its .sha256 file")
    periods = parse(Path(man["path"]).read_bytes())["periods"]
    days = sorted(periods["development"] + periods["reference"])
    spec = {"count": len(days), "development": len(periods["development"]),
            "reference": len(periods["reference"]), "first": days[0], "last": days[-1],
            "sha256": drv.sha256_bytes("\n".join(days).encode())}
    if {k: spec[k] for k in FROZEN_DAYS} != FROZEN_DAYS or spec["last"] > SEAL \
            or max(periods["development"]) > drv.DEV_END or min(periods["reference"]) <= drv.DEV_END:
        raise Stop(f"E008's frozen valid days are not 146 / 95 / 51 split at {drv.DEV_END}: {spec}")
    strat = repo / "strategies" / "odte-spx-credit-spread"
    ref = {c: _entry(strat / "odte-spx-credit-spread.json" if c == BASE else strat / "experiments" / "E004" / f"{c}.json")
           for c in CELLS}
    v22c = {}
    for c in CELLS:
        name = "odte-spx-credit-spread-v22.json" if c == BASE else f"v22-{c}.json"
        v22c[c] = _entry(strat / "experiments" / "E008" / name)
        if v22c[c]["sha256"] != p8["files"][f"E008/{name}"]["sha256"]:
            raise Stop(f"v22 config {c}: SHA-256 differs from E008's provenance")
    cand = {f"{a}:{c}": _entry(strat / "experiments" / "E022" / f"v{VERSIONS[a]}-{c}.json")
            for a in THRESHOLDS for c in CELLS}
    return {"format": FORMAT + "-bindings", "synthetic": False, "devEnd": drv.DEV_END,
            "implementationCommit": prov["commit"], "checkout": prov,
            "design": _entry(repo / DESIGN.relative_to(REPO)), "code": code_binding(), "jar": _entry(jar),
            "rawData": {"dir": Path(raw_dir).as_posix(), "first": rd["first"], "last": rd["last"],
                        "overall": rd["overall"], "files": len(blobs)},
            "validDays": spec, "v3Runs": v3, "v22Runs": v22, "refConfigs": ref, "v22Configs": v22c,
            "candConfigs": cand, "e008Coverage": cov, "e008Manifest": man,
            "e008Provenance": {**_entry(e8 / "phase3" / "provenance.json")},
            "note": "every value is a full SHA-256; real inputs only; the synthetic exemptions never apply"}


# --- coverage (Phase 2A) --------------------------------------------------------------------------------------------

def coverage_record(run, blobs, ref_configs, e008_verdicts=None, dev_end=drv.DEV_END, valid_days_spec=None):
    if run.get("strategy") != ref_configs[BASE]:
        raise Stop("the pinned base run's strategy differs from the base reference config")
    view = rp.outcome_free_view(run)
    days = view["validDays"]
    if days and days[-1] > SEAL:
        raise Stop(f"a valid day after {SEAL}")
    periods = periods_of(days, dev_end)
    check_valid_days(days, periods, valid_days_spec)
    where = where_of(periods)
    proj = add_projection(run, days)
    applied = arm_codes(view, proj)
    outcomes = rp.step_outcomes(view)
    v3 = rp.check_v3(view, outcomes, applied["A"])
    binding = rp.binding_count(view, periods)
    verdict = {t["date"]: t["decisionBinding"] for t in binding["trades"]}
    if e008_verdicts is not None and e008_verdicts != verdict:
        raise Stop("E008's binding verdicts are not reproduced")
    entries = {arm: rp.replay(view, applied[arm], outcomes) for arm in ARMS}
    if entries["A"] != v3:
        raise Stop("arm A replay differs from v3")
    trans = {arm: transitions(view, outcomes, applied["A"], applied[arm], v3, entries[arm], verdict)
             for arm in ("B",) + tuple(THRESHOLDS)}
    counts = {arm: transition_counts(t, where) for arm, t in trans.items()}
    changed = {arm: {p: c[p]["changedDays"] for p in PERIODS + ("combined",)} for arm, c in counts.items()}
    n_trades = {arm: c["combined"]["armTrades"] for arm, c in counts.items()}
    max_age = run["strategy"]["settings"]["maxAddAgeMinutes"]
    contam = source_tracking(blobs, view, proj, outcomes, applied, entries, v3, max_age)
    fill = scenario_fill(run, entries, cell_settings(ref_configs), reachable_entries(view, outcomes))
    strength = strength_report(view, proj, v3, binding["trades"], where)
    rec = {"format": FORMAT + "-coverage", "validDays": days, "periods": periods, "devEnd": dev_end,
           "entries": {arm: {d: list(e) if e else None for d, e in entries[arm].items()} for arm in ARMS},
           "lostAtEntryStep": {arm: {d: r["lostAtEntryStep"] for d, r in t.items() if r["v3"] is not None}
                               for arm, t in trans.items()},
           "transitions": {arm: {d: r["transition"] for d, r in t.items()} for arm, t in trans.items()},
           "transitionCounts": counts, "phase2aTable": phase2a_table(counts),
           "reach": reach(changed, n_trades, sum(1 for e in v3.values() if e is not None)),
           "binding": {"verdicts": verdict, "counts": binding["counts"]["combined"]["all"],
                       "e008Reproduced": e008_verdicts is not None},
           "strength": strength,
           "tradeStrengthGroup": strength.pop("tradeGroup"),
           "monthly": monthly(view, proj, outcomes, applied, v3),
           "contamination": contam, "scenarioFill": fill,
           "thresholds": THRESHOLDS, "versions": VERSIONS}
    bad = forbidden_keys(rec)
    if bad:
        raise Stop(f"the coverage record would expose outcome fields: {bad[:5]}")
    return rec


# --- configs and P7 -------------------------------------------------------------------------------------------------

def description(arm):
    t = THRESHOLDS[arm]
    return (f"EXPERIMENTAL CONFIGURATION (E022 arm {arm}, ADD confirmation threshold +-{t}; not an approved strategy, "
            f"NOT ADOPTED): v3 with call-add-weak scoring only when ADD < -{t} and put-add-strong only when ADD > {t} "
            f"(strict; |ADD| <= {t} scores no ADD point); weights, threshold 5, the valid-ADD entry gate and "
            "everything else unchanged")


def candidate_config(ref, arm):
    cfg = copy.deepcopy(ref)
    t = THRESHOLDS[arm]
    cfg["version"] = VERSIONS[arm]
    cfg["description"] = description(arm)
    found = set()
    for r in cfg["rules"]:
        if r.get("name") in (CALL_RULE, PUT_RULE):
            want_op = "<" if r["name"] == CALL_RULE else ">"
            if r["params"].get("field") != "add" or r["params"].get("operator") != want_op \
                    or r["params"].get("value") != 0:
                raise Invalid(f"reference rule {r['name']} is not v3's Compare add {want_op} 0")
            r["params"]["value"] = -t if r["name"] == CALL_RULE else t
            found.add(r["name"])
    if found != {CALL_RULE, PUT_RULE}:
        raise Invalid("reference config lacks the ADD rules")
    return cfg


def _flat(o, p=""):
    if isinstance(o, dict):
        out = {p + "/": "{}"} if not o else {}
        for k, v in o.items():
            out.update(_flat(v, f"{p}/{k}"))
        return out
    if isinstance(o, list):
        out = {p + "/": "[]"} if not o else {}
        for i, v in enumerate(o):
            out.update(_flat(v, f"{p}/{i}"))
        return out
    return {p: (type(o).__name__, o)}


def p7_config(ref, cand, arm):
    """Field-by-field comparison: only /version, /description and the two ADD rule values may differ, exactly."""
    a, b = _flat(ref), _flat(cand)
    t = THRESHOLDS[arm]
    allowed = {"/version": ("int", VERSIONS[arm]), "/description": None}
    for i, r in enumerate(ref.get("rules") or []):
        if r.get("name") == CALL_RULE:
            allowed[f"/rules/{i}/params/value"] = ("int", -t)
        elif r.get("name") == PUT_RULE:
            allowed[f"/rules/{i}/params/value"] = ("int", t)
    problems = []
    for k in sorted(set(a) | set(b)):
        if k in allowed:
            want = allowed[k]
            if k not in b:
                problems.append(f"{k} missing")
            elif want is not None and b[k] != want:
                problems.append(f"{k} = {b[k][1]!r}, want {want[1]!r}")
            elif want is None and not ("EXPERIMENTAL" in str(b[k][1]) and "NOT ADOPTED" in str(b[k][1])):
                problems.append(f"{k} does not say EXPERIMENTAL and NOT ADOPTED")
        elif a.get(k) != b.get(k):
            problems.append(f"{k}: {a.get(k)!r} != {b.get(k)!r}")
    if len([k for k in allowed if k.startswith("/rules/")]) != 2:
        problems.append("the reference config does not hold exactly the two ADD rules")
    return problems


# --- runs and parity (Phase 2B) -------------------------------------------------------------------------------------

TRADE_FIELDS = ("date", "entryTime", "side", "shortStrike", "longStrike", "netPnl", "exitReason", "exitFill",
                "entryFill", "holdMinutes")


# --- identity of the engine that ran (design 22.12): a short commit is only the engine's way of printing the full one --

FULL_COMMIT = re.compile(r"[0-9a-f]{40}")
SHORT_COMMIT = re.compile(r"[0-9a-f]{7,40}")


def git_resolver(repo=None):
    """short commit -> the one full commit it names in the repository's object database, or None when it is unknown
    or ambiguous. Used on the clean clone of the implementation commit; never a substring search."""
    top = str(Path(repo or REPO))

    def resolve(short):
        try:
            cp = subprocess.run(["git", "-C", top, "rev-parse", "--verify", "--quiet", short + "^{commit}"],
                                capture_output=True, text=True, timeout=60)
        except (OSError, subprocess.SubprocessError):
            return None
        out = cp.stdout.strip()
        return out if cp.returncode == 0 and FULL_COMMIT.fullmatch(out) else None

    return resolve


def commit_identity_problems(manifest_commit, bound_full, resolver=None):
    """The engine manifest's commit against the independently bound full commit. The bound value must be a full
    40-hex SHA; the manifest value must be 7-40 lowercase hex characters, an exact prefix of it, and (when a resolver
    is given) must resolve uniquely to it. Anything else is a problem; there is no substring match, no empty prefix
    and no truncation."""
    if not isinstance(bound_full, str) or not FULL_COMMIT.fullmatch(bound_full):
        return [f"the bound commit {bound_full!r} is not a full 40-character lowercase hex SHA"]
    if not isinstance(manifest_commit, str) or not manifest_commit:
        return ["engineCommit is missing or empty"]
    if not SHORT_COMMIT.fullmatch(manifest_commit):
        return [f"engineCommit {manifest_commit!r} is not 7-40 lowercase hex characters"]
    if not bound_full.startswith(manifest_commit):
        return [f"engineCommit {manifest_commit} is not a prefix of the bound commit {bound_full}"]
    if resolver is not None:
        got = resolver(manifest_commit)
        if got != bound_full:
            return [f"engineCommit {manifest_commit} resolves to {got}, not to the bound commit (unknown or ambiguous)"]
    return []


def execution_identity_problems(bindings, prov):
    """Real bindings only: the checkout that runs must be the bound commit, clean, core.autocrlf=false, and the JAR on
    disk must be the bound JAR."""
    p = []
    bound = bindings.get("implementationCommit")
    if not isinstance(bound, str) or not FULL_COMMIT.fullmatch(bound):
        p.append(f"the bound commit {bound!r} is not a full 40-character lowercase hex SHA")
    elif prov.get("commit") != bound:
        p.append(f"Git HEAD {prov.get('commit')} != the bound implementation commit {bound}")
    if not prov.get("clean") or prov.get("autocrlf") != "false":
        p.append("the checkout is not clean with core.autocrlf=false")
    jar = bindings.get("jar") or {}
    try:
        if drv.sha256_file(Path(jar["path"])) != jar["sha256"]:
            p.append("the JAR on disk differs from the bound JAR SHA-256")
    except (KeyError, OSError):
        p.append("the bound JAR cannot be read")
    return p


def verify_run(run, expected_strategy, pinned, commit=None, run_id=None, require_clean=True, resolver=None):
    """A run usable for E022: COMPLETED, the exact expected config, the pinned run's data identity, a clean engine
    (and the given commit), complete trades with at most one per valid day. Returns the problems."""
    p = []
    if run.get("status") != "COMPLETED":
        p.append(f"status {run.get('status')}")
    if run_id is not None and run.get("runId") != run_id:
        p.append(f"runId {run.get('runId')} != {run_id}")
    if run.get("strategy") != expected_strategy:
        p.append("strategy differs from the expected config")
    m, pm = run.get("manifest") or {}, pinned.get("manifest") or {}
    if m.get("dataHash") != pm.get("dataHash"):
        p.append("manifest.dataHash differs from the pinned run")
    if run.get("dataDates") != pinned.get("dataDates"):
        p.append("dataDates differ from the pinned run")
    if (run.get("details") or {}).get("dataErrors") != (pinned.get("details") or {}).get("dataErrors"):
        p.append("dataErrors differ from the pinned run")
    if require_clean and m.get("engineDirty") is not False:
        p.append("engine dirty")
    if commit is not None:
        p += commit_identity_problems(m.get("engineCommit"), commit, resolver)
    days = set(rp.valid_days(pinned))
    seen = Counter()
    for t in (run.get("details") or {}).get("trades") or []:
        miss = [f for f in TRADE_FIELDS if f not in t]
        if miss:
            p.append(f"{t.get('date')}: trade lacks {miss}")
            continue
        try:
            exact(t["netPnl"])
        except Stop:
            p.append(f"{t['date']}: non-finite netPnl")
        seen[t["date"]] += 1
    if any(n > 1 for n in seen.values()):
        p.append("more than one trade on a day")
    if not set(seen) <= days:
        p.append("a trade on a day that is not valid")
    return p


def engine_entries(run, days):
    by = sc.by_day((run.get("details") or {}).get("trades") or [], days)
    return {d: (sc.identity(by[d]) if d in by else None) for d in days}


def _entries_of(cov, arm):
    return {d: tuple(e) if e else None for d, e in cov["entries"][arm].items()}


def p4_rule_results(run, days, t):
    """Every trace row of the valid days: the two ADD rule results equal the threshold code of that row's ADD."""
    bad, n = [], 0
    wanted = set(days)
    for r in (run.get("details") or {}).get("trace") or []:
        if r.get("date") not in wanted:
            continue
        q = (r.get("quality") or {}).get("add") or {}
        k = threshold_code(q.get("status"), (r.get("facts") or {}).get("add"), t)
        rr = r.get("ruleResults") or {}
        n += 1
        if (rr.get(CALL_RULE), rr.get(PUT_RULE)) != rp.RULE_RESULTS[k]:
            bad.append(f"{r['date']} {r['time']}")
    return {"rows": n, "mismatches": len(bad), "first": bad[:10]}


def p5_trace(v3_run, cand_run, days):
    """Market facts and rule results only: facts, quality, candidates and every non-ADD rule result equal; each
    side's score equals v3's minus the ADD point the threshold removed. Position and decision fields are not compared
    (a different entry legitimately changes them); entries are P3."""
    wanted = set(days)

    def keyed(run):
        out = {}
        for r in (run.get("details") or {}).get("trace") or []:
            if r.get("date") in wanted:
                k = (r["date"], rp.hms(r["time"]))
                if k in out:
                    raise Stop(f"duplicate trace row {k}")
                out[k] = r
        return out

    a, b = keyed(v3_run), keyed(cand_run)
    bad = []
    pts = (v3_run.get("strategy") or {}).get("settings", {}).get("points") or {}
    if set(a) != set(b):
        bad.append(f"row keys differ: {len(set(a) ^ set(b))}")
    for k in sorted(set(a) & set(b)):
        ra, rb = a[k], b[k]
        for f in P5_COMPARED:
            if ra.get(f) != rb.get(f):
                bad.append(f"{k} {f}")
        rra, rrb = dict(ra.get("ruleResults") or {}), dict(rb.get("ruleResults") or {})
        adds = [(rra.pop(n, None), rrb.pop(n, None)) for n in (CALL_RULE, PUT_RULE)]
        if rra != rrb:
            bad.append(f"{k} non-ADD rule results")
        removed = []
        for (x, y), n in zip(adds, (CALL_RULE, PUT_RULE)):
            if y == "TRUE" and x != "TRUE" or (x == "UNKNOWN") != (y == "UNKNOWN"):
                bad.append(f"{k} {n}: {x} -> {y} is not a removal")
            removed.append(pts.get(n, 0) if x == "TRUE" and y != "TRUE" else 0)
        sa, sb = (ra.get("callScore"), ra.get("putScore")), (rb.get("callScore"), rb.get("putScore"))
        want = sa if None in sa else (sa[0] - removed[0], sa[1] - removed[1])
        if sb != want:
            bad.append(f"{k} scores")
    return {"rows": len(set(a) & set(b)), "mismatches": len(bad), "first": bad[:10],
            "compared": list(P5_COMPARED) + ["non-ADD ruleResults", "scores = v3 - removed ADD point"],
            "notCompared": list(P5_NOT_COMPARED)}


def parity_record(bound, cov, reruns, cands, engine_commit=None, require_clean=True, resolver=None):
    """G0 and P1-P7; equality only. reruns: cell -> v3 rerun with the E022 JAR; cands: (arm, cell) -> run."""
    days = cov["validDays"]
    gates, stop = {}, []

    def gate(name, problems, detail=None):
        gates[name] = {"status": "PASS" if not problems else "FAIL", "problems": problems[:20],
                       **({"detail": detail} if detail else {})}
        if problems:
            stop.append(name)

    g0 = []
    for cell in CELLS:
        if bound["v3Runs"][cell].get("strategy") != bound["refConfigs"][cell]:
            g0.append(f"pinned v3 run {cell}: strategy differs from the reference config")
        g0 += [f"v22 {cell}: {x}" for x in verify_run(bound["v22Runs"][cell], bound["v22Configs"][cell],
                                                      bound["v3Runs"][cell], require_clean=require_clean)]
    if rp.valid_days(bound["v3Runs"][BASE]) != days:
        g0.append("the coverage's valid days differ from the pinned base run")
    gate("G0", g0)
    p1 = {}
    for cell in CELLS:
        if cell not in reruns:
            p1[cell] = {"status": "FAIL", "mismatches": "missing"}
            continue
        p1[cell] = drv.compare_runs(bound["v3Runs"][cell], reruns[cell], "full")
    gate("P1", [c for c, r in p1.items() if r["status"] != "PASS"], p1)
    p2 = []
    for cell in CELLS:
        if _entries_of(cov, "A") != engine_entries(bound["v3Runs"][cell], days):
            p2.append(f"replay A != pinned v3 run {cell}")
        if _entries_of(cov, "B") != engine_entries(bound["v22Runs"][cell], days):
            p2.append(f"replay B != v22 run {cell}")
    gate("P2", p2)
    p3, run_problems, p6 = [], [], []
    for arm in THRESHOLDS:
        ents = {}
        for cell in CELLS:
            run = cands.get((arm, cell))
            if run is None:
                p3.append(f"{arm}:{cell} missing")
                continue
            run_problems += [f"{arm}:{cell} {x}" for x in verify_run(
                run, bound["candConfigs"][f"{arm}:{cell}"], bound["v3Runs"][cell], engine_commit,
                require_clean=require_clean, resolver=resolver)]
            ents[cell] = engine_entries(run, days)
            diff = [d for d in days if ents[cell][d] != _entries_of(cov, arm)[d]]
            if diff:
                p3.append(f"{arm}:{cell} engine != replay on {len(diff)} days, first {diff[0]}")
        if len({json.dumps(e, sort_keys=True) for e in ents.values()}) > 1:
            p6.append(f"arm {arm}: entries differ across cells")
    gate("candidateRuns", run_problems)
    gate("P3", p3)
    p4, p5 = {}, {}
    for arm, t in THRESHOLDS.items():
        run = cands.get((arm, BASE))
        if run is None:
            continue
        p4[arm] = p4_rule_results(run, days, t)
        p5[arm] = p5_trace(bound["v3Runs"][BASE], run, days)
    gate("P4", [a for a in THRESHOLDS if a not in p4 or p4[a]["mismatches"] or not p4[a]["rows"]], p4)
    gate("P5", [a for a in THRESHOLDS if a not in p5 or p5[a]["mismatches"] or not p5[a]["rows"]], p5)
    gate("P6", p6)
    p7 = {f"{arm}:{cell}": p7_config(bound["refConfigs"][cell], bound["candConfigs"][f"{arm}:{cell}"], arm)
          for arm in THRESHOLDS for cell in CELLS}
    gate("P7", [f"{k}: {v[0]}" for k, v in p7.items() if v])
    return {"format": FORMAT + "-parity", "gates": gates, "status": "STOP" if stop else "PASS", "failed": stop,
            "engineCleanRequired": require_clean,
            "note": "equality only; no economic field is read or summarized (P8 runs at scoring)"}


# --- scoring (Phase 3, design 21.7) ---------------------------------------------------------------------------------

def series(trades, days):
    """Exact daily net over the given days (a period); trades on other days belong to other periods."""
    s = set(days)
    return sc.daily([t for t in trades if t["date"] in s], days)


def overshoot_exact(trades, settings):
    slip, sl = exact(settings["slippage"]), exact(settings["stopLossMultiple"])
    tot = F(0)
    for t in trades:
        if t["exitReason"] == "STOP_LOSS":
            tot += max(F(0), (exact(t["exitFill"]) - slip) - sl * exact(t["entryFill"])) * 100
    return tot


def worst10(trades):
    pnls = sorted(exact(t["netPnl"]) for t in trades)
    if len(pnls) < 10:
        raise Stop(f"W10 needs at least 10 trades, got {len(pnls)}")
    return sum(pnls[:10], F(0))


def criteria(a_by_cell, x_by_cell, periods, settings_by_cell):
    """R2-R8a for one arm against v3 (R1 is decided by the caller). Exact fractions, eps = 1e-6 USD."""
    days = sorted(periods["development"] + periods["reference"])
    pd = {"development": periods["development"], "reference": periods["reference"], "combined": days}
    for trades in list(a_by_cell.values()) + list(x_by_cell.values()):
        sc.by_day(trades, days)                  # at most one trade per valid day, none outside them
    a, x = a_by_cell[BASE], x_by_cell[BASE]
    d_t = [xv - av for xv, av in zip(series(x, days), series(a, days))]
    tot = {p: sum(series(x, ds), F(0)) - sum(series(a, ds), F(0)) for p, ds in pd.items()}
    cell_tot = {c: sum(series(x_by_cell[c], days), F(0)) - sum(series(a_by_cell[c], days), F(0)) for c in CELLS}
    dd = {p: {"A": sc.max_drawdown(series(a, ds)), "X": sc.max_drawdown(series(x, ds))} for p, ds in pd.items()}
    na, nx = len(a), len(x)
    lo, hi = math.ceil(F(4, 5) * na), math.floor(F(6, 5) * na)
    oa, ox = overshoot_exact(a, settings_by_cell[BASE]), overshoot_exact(x, settings_by_cell[BASE])
    wa, wx = worst10(a), worst10(x)
    mx = max(d_t) if d_t else F(0)
    positive_cells = [c for c in CELLS if cell_tot[c] > EPS]
    r = {"R2": tot["combined"] > EPS,
         "R3": tot["development"] > EPS and tot["reference"] > EPS,
         "R4": len(positive_cells) >= 3 and BASE in positive_cells,
         "R5": all(dd[p]["X"] <= dd[p]["A"] + EPS for p in pd),
         "R6": lo <= nx <= hi,
         "R7a": ox <= F(105, 100) * oa + EPS,
         "R7b": wx >= wa - F(5, 100) * abs(wa) - EPS,
         "R8a": tot["combined"] - mx > EPS}
    values = {"sumD": tot, "cellSumD": cell_tot, "positiveCells": positive_cells, "drawdown": dd,
              "trades": {"A": na, "X": nx, "band": [lo, hi]}, "overshoot": {"A": oa, "X": ox},
              "W10": {"A": wa, "X": wx}, "maxD": mx}
    return r, values, d_t


def classify(r1_ok, r):
    if not r1_ok:
        return "INVALID", ["R1"]
    if not r["R2"]:
        return "NO ADVANTAGE", [k for k, v in r.items() if not v]
    failed = [k for k, v in r.items() if not v]
    return ("ADVANTAGE" if not failed else "MIXED"), failed


def leave_out(d_t, days, v3_trades):
    order = sorted(range(len(days)), key=lambda i: (-d_t[i], days[i]))
    tot = sum(d_t, F(0))
    worst = min(v3_trades, key=lambda t: (exact(t["netPnl"]), t["date"])) if v3_trades else None
    out = {"top3": {"dates": [days[i] for i in order[:3]], "remaining": tot - sum((d_t[i] for i in order[:3]), F(0))},
           "top5": {"dates": [days[i] for i in order[:5]], "remaining": tot - sum((d_t[i] for i in order[:5]), F(0))}}
    if worst is not None:
        k = days.index(worst["date"])
        out["v3WorstTradeDay"] = {"date": worst["date"], "remaining": tot - d_t[k]}
    return out


def bootstrap(d_t, days, periods):
    pos = {d: i for i, d in enumerate(days)}
    out = {}
    for p, ds in (("combined", days), ("development", periods["development"]), ("reference", periods["reference"])):
        xs = [float(d_t[pos[d]]) for d in ds]
        ci = m11x.block_bootstrap_ci(xs)
        out[p] = {"meanD": math.fsum(xs) / len(xs) if xs else None, "ci95": list(ci) if ci else None}
    return {**out, "method": "5-day circular block, basic 95 %, 20,000 resamples, seed 20261203; descriptive only"}


def score_record(cov, parity, trades, settings_by_cell, strength_by_date=None):
    """trades: arm -> cell -> trade list (A from the pinned v3 runs, B from the v22 runs, C-E from the candidates)."""
    days = cov["validDays"]
    periods = cov["periods"]
    r1 = []
    if parity.get("status") != "PASS":
        r1.append("parity did not pass")
    if cov["scenarioFill"]["stop"]:
        r1.append("coverage scenario-fill stop")
    for arm in ARMS:
        for cell in CELLS:
            got = {d: (sc.identity(t) if t else None) for d, t in
                   ((d, sc.by_day(trades[arm][cell], days).get(d)) for d in days)}
            if got != _entries_of(cov, arm):
                r1.append(f"{arm}:{cell} trades differ from the coverage entries")
    p8 = {}
    if not r1:
        for arm in THRESHOLDS:
            for cell in CELLS:
                dec = sc.decomposition(trades["A"][cell], trades[arm][cell], cov["lostAtEntryStep"][arm], periods)
                lost_net = sum((exact(t["netPnl"]) for t in trades["A"][cell]
                                if cov["lostAtEntryStep"][arm].get(t["date"])), F(0))
                if dec["filterEffect"] != -lost_net:
                    raise Stop(f"P8 {arm}:{cell}: F - A != minus the lost trades' net")
                p8[f"{arm}:{cell}"] = {"filterEffect": dec["filterEffect"],
                                       "reselectionEffect": dec["reselectionEffect"],
                                       "totalDifference": dec["totalDifference"],
                                       "v3TradeTransitions": dec["v3TradeTransitions"],
                                       "categories": dec["categories"]}
    if r1:
        return {"format": FORMAT + "-score", "label": "INVALID", "R1": {"pass": False, "problems": r1}}
    arms = {}
    for arm in THRESHOLDS:
        r, values, d_t = criteria(trades["A"], trades[arm], periods, settings_by_cell)
        label, failed = classify(True, r)
        tot = values["sumD"]["combined"]
        lv = cov["contamination"]["levels"]
        level_days = {"L1": lv["L1_daysWithContaminatedRecord"], "L2": lv["L2_daysWithValidEvaluationUsingIt"],
                      "L3": lv["L3_daysDecisionChangedAndIdentityDiffers"][arm]}
        level_sum = {k: sum((d_t[i] for i, d in enumerate(days) if d in set(v)), F(0)) for k, v in level_days.items()}
        flag = tot > EPS and level_sum["L3"] * 2 > tot
        arms[arm] = {"criteria": r, "values": values, "failed": failed,
                     "leaveOut": leave_out(d_t, days, trades["A"][BASE]),
                     "topDays": [[days[i], d_t[i]] for i in sorted(range(len(days)),
                                                                     key=lambda i: (-d_t[i], days[i]))[:5]],
                     "bootstrap": bootstrap(d_t, days, periods),
                     "contamination": {
                         "days": level_days, "signedSumD": level_sum,
                         "shareOfImprovementL3": level_sum["L3"] / tot if tot > EPS else None,
                         "mitigationCaveat": flag,
                         "rule": "caveat iff combined improvement > 1e-6 and the signed L3 sum exceeds half of it; "
                                 "with no improvement only signed sums are reported; descriptive only"},
                     "metrics": {cell: sc.run_metrics(trades[arm][cell], periods, settings_by_cell[cell])
                                 for cell in CELLS}}
        if arm == PRIMARY:
            arms[arm]["label"] = label
        else:
            arms[arm]["criteriaOnly"] = "sensitivity arm: no label; never replaces arm C"
    label = arms[PRIMARY]["label"]
    rec = {"format": FORMAT + "-score", "label": label, "failed": arms[PRIMARY]["failed"],
           "insufficientReach": cov["reach"]["insufficientReach"], "R1": {"pass": True, "problems": []},
           "P8": p8, "arms": arms,
           "v3": {cell: sc.run_metrics(trades["A"][cell], periods, settings_by_cell[cell]) for cell in CELLS},
           "armB": {cell: sc.run_metrics(trades["B"][cell], periods, settings_by_cell[cell]) for cell in CELLS},
           "note": "ADVANTAGE is an exploratory screen only; v23-v25 are EXPERIMENTAL / NOT ADOPTED"}
    if strength_by_date:
        rec["v3ByStrengthGroup"] = {
            cell: {g: {"trades": sum(1 for t in trades["A"][cell] if strength_by_date.get(t["date"]) == g),
                       "net": sum((exact(t["netPnl"]) for t in trades["A"][cell]
                                   if strength_by_date.get(t["date"]) == g), F(0))} for g, _, _ in GROUPS}
            for cell in CELLS}
    if arms[PRIMARY]["contamination"]["mitigationCaveat"]:
        rec["caveat"] = "POTENTIAL DATA-CONTAMINATION MITIGATION EFFECT"
    return rec


# --- CLI ------------------------------------------------------------------------------------------------------------

def _pairs(values):
    return drv._pairs(values)


def _load_run(path):
    return drv.load_json(path)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("configs")
    g.add_argument("--out-dir", required=True)
    g.add_argument("--ref", action="append")
    c = sub.add_parser("coverage")
    for p in (c,):
        p.add_argument("--bindings", required=True)
        p.add_argument("--bindings-sha256", required=True)
        p.add_argument("--out", required=True)
    q = sub.add_parser("parity")
    s = sub.add_parser("score")
    for p in (q, s):
        p.add_argument("--bindings", required=True)
        p.add_argument("--bindings-sha256", required=True)
        p.add_argument("--coverage", required=True)
        p.add_argument("--coverage-sha256", required=True)
        p.add_argument("--cand", action="append", default=[])
        p.add_argument("--out", required=True)
    q.add_argument("--rerun", action="append", default=[])
    q.add_argument("--engine-commit")
    s.add_argument("--parity", required=True)
    s.add_argument("--parity-sha256", required=True)
    b = sub.add_parser("bindings")
    b.add_argument("--e008-dir", required=True)
    b.add_argument("--e008-provenance-sha256", required=True)
    b.add_argument("--raw-dir", required=True)
    b.add_argument("--jar", required=True)
    b.add_argument("--out", required=True)
    t = sub.add_parser("storage")
    t.add_argument("--root", required=True)
    t.add_argument("--out")
    t.add_argument("--verify")
    args = ap.parse_args(argv)
    try:
        if args.cmd == "configs":
            refs = _pairs(args.ref) if args.ref else {
                cell: (STRATEGY_DIR / "odte-spx-credit-spread.json" if cell == BASE
                       else STRATEGY_DIR / "experiments" / "E004" / f"{cell}.json") for cell in CELLS}
            written = []
            for arm in THRESHOLDS:
                for cell in CELLS:
                    ref = json.loads(Path(refs[cell]).read_bytes())
                    cfg = candidate_config(ref, arm)
                    problems = p7_config(ref, cfg, arm)
                    if problems:
                        raise Stop(f"P7 on the generated config {arm}:{cell}: {problems}")
                    out = Path(args.out_dir) / f"v{VERSIONS[arm]}-{cell}.json"
                    written.append(drv.write_new(out, (json.dumps(cfg, indent=2, ensure_ascii=False) + "\n")
                                                 .encode("utf-8")))
            print(json.dumps(written, indent=1))
            return 0
        if args.cmd == "bindings":
            rec = build_bindings(args.e008_dir, args.e008_provenance_sha256, args.raw_dir, args.jar)
            print(json.dumps(drv.write_json(args.out, rec)))
            return 0
        if args.cmd == "storage":
            return drv.main(["storage", "--root", args.root] + (["--verify", args.verify] if args.verify
                                                                 else ["--out", args.out] if args.out else []))
        bindings = read_bindings(args.bindings, args.bindings_sha256)
        dev_end = bindings.get("devEnd", drv.DEV_END)
        if dev_end != drv.DEV_END and bindings.get("synthetic") is not True:
            raise Invalid(f"devEnd {dev_end}: the frozen boundary is {drv.DEV_END} (other values: synthetic only)")
        if bindings.get("synthetic") is not True and not drv.provenance()["clean"]:
            raise Stop("G0: the repository is not a clean checkout (real inputs run only from a clean clone)")
        bound = load_bound(bindings, args.cmd)
        if args.cmd == "coverage" and bindings.get("synthetic") is not True:
            bad = execution_identity_problems(bindings, drv.provenance())
            if bad:
                raise Stop("G0: " + "; ".join(bad))
        if args.cmd == "coverage":
            try:
                rec = coverage_record(bound["v3Runs"][BASE], bound["blobs"], bound["refConfigs"],
                                      bound["e008Verdicts"], dev_end, bindings.get("validDays"))
            except Stop as e:
                drv.write_json(args.out, {"format": FORMAT + "-coverage", "status": "STOP", "reason": str(e),
                                          **meta()})
                raise
            rec["bindingsSha256"] = args.bindings_sha256
            rec["status"] = "STOP" if rec["scenarioFill"]["stop"] else "DONE"
            print(json.dumps(drv.write_json(args.out, {**rec, **meta()})))
            if rec["scenarioFill"]["stop"]:
                raise Stop("scenario fill: a selected entry has an invalid scenario fill; stop before any engine run")
            return 0
        cb = Path(args.coverage).read_bytes()
        if drv.sha256_bytes(cb) != args.coverage_sha256:
            raise Stop("coverage record hash mismatch")
        cov = json.loads(cb)
        if cov.get("status") != "DONE" or cov.get("bindingsSha256") != args.bindings_sha256 \
                or cov.get("devEnd") != dev_end:
            raise Stop("the coverage record is not a completed coverage of these bindings")
        cands = {}
        for k, path in _pairs(args.cand).items():
            arm, cell = k.split(":", 1)
            if arm not in THRESHOLDS or cell not in CELLS:
                raise Invalid(f"--cand {k}")
            cands[(arm, cell)] = _load_run(path)
        if args.cmd == "parity":
            reruns = {cell: _load_run(p) for cell, p in _pairs(args.rerun).items()}
            commit = bindings.get("implementationCommit")
            if args.engine_commit and commit and args.engine_commit != commit:
                raise Invalid(f"--engine-commit {args.engine_commit} != bound implementationCommit {commit}")
            if bindings.get("synthetic") is not True:
                bad = execution_identity_problems(bindings, drv.provenance())
                if bad:
                    raise Stop("G0: " + "; ".join(bad))
            rec = parity_record(bound, cov, reruns, cands, args.engine_commit or commit,
                                require_clean=bindings.get("synthetic") is not True, resolver=git_resolver())
            rec.update({"bindingsSha256": args.bindings_sha256, "coverageSha256": args.coverage_sha256})
            print(json.dumps(drv.write_json(args.out, {**rec, **meta()})))
            if rec["status"] != "PASS":
                raise Stop(f"parity failed: {rec['failed']}")
            return 0
        pb = Path(args.parity).read_bytes()
        if drv.sha256_bytes(pb) != args.parity_sha256:
            raise Stop("parity record hash mismatch")
        parity = json.loads(pb)
        if parity.get("coverageSha256") != args.coverage_sha256:
            raise Stop("the parity record is not for this coverage")
        trades = {"A": {c: bound["v3Runs"][c]["details"]["trades"] for c in CELLS},
                  "B": {c: bound["v22Runs"][c]["details"]["trades"] for c in CELLS}}
        for arm in THRESHOLDS:
            trades[arm] = {}
            for cell in CELLS:
                if (arm, cell) not in cands:
                    raise Invalid(f"--cand {arm}:{cell} missing")
                trades[arm][cell] = cands[(arm, cell)]["details"]["trades"]
        settings = {c: bound["refConfigs"][c]["settings"] for c in CELLS}
        try:
            rec = score_record(cov, parity, trades, settings, cov.get("tradeStrengthGroup"))
        except Stop as e:
            drv.write_json(args.out, {"format": FORMAT + "-score", "status": "STOP", "label": "INVALID",
                                      "reason": str(e), **meta()})
            raise
        rec.update({"bindingsSha256": args.bindings_sha256, "coverageSha256": args.coverage_sha256,
                    "paritySha256": args.parity_sha256})
        print(json.dumps(drv.write_json(args.out, {**rec, **meta()})))
        return 3 if rec["label"] == "INVALID" else 0
    except (Invalid, FileExistsError) as e:
        print(f"invalid: {e}", file=sys.stderr)
        return 2
    except Stop as e:
        print(f"STOP: {e}", file=sys.stderr)
        return 3
    except Exception:                             # never a verdict: an unexpected error is reported as such
        import traceback
        traceback.print_exc()
        return 4


if __name__ == "__main__":
    sys.exit(main())
