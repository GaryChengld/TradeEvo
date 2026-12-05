"""M017: Late-session Risk Management (exploratory; opened data only).

Design: strategies/odte-spx-credit-spread/research/M017-late-session-risk-management.md (revision 1, with the
Implementation Review confirmations M17-D2). Parity uses M016's committed probe after its checks; coverage follows
only a passed parity; scoring needs its own approval.

  replay       v3's exits on each cell's own marks, reusing M016's reconstruction (base trace + SpreadPriceProbe +
               PriceScenario.mark) and its replay (design 2, 6);
  groups       CLOSED_BEFORE_1500, ENTRY_1500, V3_EXIT_AT_1500, HELD_PAST_1500 (design 3);
  candidate A  15:00 Existing-position Mandatory Exit, delayed to the first valid HOLD step before 15:45 without a
               valid 15:00 mark (design 4.2);
  candidate B  Remaining-EM Near-strike Exit: D3 = signed short-strike distance / EMrem <= K = 1.0 at a valid
               HOLD step from 15:00 to 15:40 (design 4.3, 4.4);
  diagnostics  state at 15:00, continuation value (EXACT_1500 and DELAYED_VALID_STEP apart), pre-defined groups, remaining profit
               potential, realized late-session risk proxy on the original holding path (design 5);
  parity       P1 / P2 (M016's checks), the expiration, as-of, held-strike and EMrem checks and the logic
               consistency; M016's probe reused after its checks (design 6);
  measures     paired daily differences, metrics, populations, classification, dynamic value (design 7, 8).

Subcommands:
  parity    --runs-dir DIR --raw-dir RAW --prefix OUT
            (--java JAVA --jar JAR --workdir DIR | --m016-parity P.json --probe-requests Q.json --probe-results R.json)
  coverage  --runs-dir DIR --raw-dir RAW --parity PARITY.json --probe-results PROBE.json --prefix OUT
  score     --runs-dir DIR --raw-dir RAW --coverage COVERAGE.json --probe-results PROBE.json --prefix OUT
"""

import argparse
import hashlib
import importlib.util
import json
import math
import subprocess
import sys
import types
from collections import Counter, defaultdict
from pathlib import Path


def _load(name, filename):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(filename))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


m16 = _load("m016_conditional_early_exit", "m016-conditional-early-exit.py")
m15 = m16.m15
m12 = m16.m12
m11 = m16.m11
m11x = m16.m11x

LAST_OPEN = m16.LAST_OPEN
PERIOD_NAMES = m16.PERIOD_NAMES
CELLS = m16.CELLS
BASE = m16.BASE
RUNS = m16.RUNS
CELL_SCENARIOS = m16.CELL_SCENARIOS
CELL_CONFIGS = m16.CELL_CONFIGS
PRICING_CONFIG = m16.PRICING_CONFIG
BAR = m16.BAR
EXIT_BY = m16.EXIT_BY
EM_DENOM = m16.EM_DENOM

SCRIPTS_DIR = Path(__file__).resolve().parent
REPO = SCRIPTS_DIR.parent
DESIGN = REPO / "strategies" / "odte-spx-credit-spread" / "research" / "M017-late-session-risk-management.md"

A_TIME = 15 * 60                 # candidate A's scheduled exit and the first B check
B_FIRST, B_LAST = 15 * 60, 15 * 60 + 40
ENTRY_END = 15 * 60              # v3's entryEnd
K = 1.0                          # M17-Q3: the only formal threshold
BREAKEVEN_USD = 10.0             # design 5.3: one round trip of slippage (2 x 0.05 x 100); descriptive only
VARIANTS = ("A", "B")
CLOSED_BEFORE, ENTRY_1500 = "CLOSED_BEFORE_1500", "ENTRY_1500"
V3_EXIT_AT, HELD_PAST = "V3_EXIT_AT_1500", "HELD_PAST_1500"
HELD_GROUPS = (V3_EXIT_AT, HELD_PAST)
GROUPS = (CLOSED_BEFORE, ENTRY_1500, V3_EXIT_AT, HELD_PAST)
SPX_INVALID, VIX_INVALID, EM_INVALID = "SPX_INVALID", "VIX_INVALID", "EM_INVALID"
V3_EXIT_FIRST, NO_VALID_STEP = "V3_EXIT_FIRST", "NO_VALID_STEP_BEFORE_1545"
# M17-D2: candidate A's valuation status on a HELD_PAST_1500 trade (also the continuation value's kind)
EXACT, DELAYED, NO_VALID_EXIT = "EXACT_1500", "DELAYED_VALID_STEP", "NO_VALID_EXIT"

# Design 6 / 12: the inputs fixed before any real data is read. The runs, configs and pricing configuration are
# M016's pins (A025's table; commit blobs); the M016 probe values are those of M016's committed parity record.
PINNED = {
    "runs": dict(m16.PINNED["runs"]),
    "configs": dict(m16.PINNED["configs"]),
    "pricingConfig": m16.PINNED["pricingConfig"],
    "m016Probe": {"parityRecord": "b8db7c107aca95647011bff4c85ce5a9da87ac1fa8b102b8835b5b058f520e0e",
                  "requests": "97b1e5f4322266356f19b30e7e96720dc0a4cb97f9b7f18271a9a82b48a17bab",
                  "results": "05c34ffcf249f20ba40711d6674ef16f4799dc99db901f5f1073904bf301d40a",
                  "jar": "45e6d830beb785552f51a7fcde774c42ac396919aeab4ef58704afbdac065751",
                  "rawOverall": "9b105566e58a9a96bd34a46b34db2f4e4c25a90bfd0ee39b36db96ec895e4fbe"},
}


def require(condition, what):
    if not condition:
        raise ValueError(what)


def hhmm(minute):
    return None if minute is None else m16.hhmm(minute)


def step(text):
    return m16.step(text)


def expiration_minute(pricing_cfg):
    """The engine's expiration time of day (pricing config `time.expiration`); the replay and settlement assume 16:00."""
    minute = step(pricing_cfg["time"]["expiration"])
    require(minute == m16.CLOSE, f"the pricing configuration's expiration {pricing_cfg['time']['expiration']} is "
                                 f"not 16:00: stops")
    return minute


EXPIRATION = expiration_minute(json.loads((REPO / PRICING_CONFIG).read_text(encoding="utf-8")))


# ---------------------------------------------------------------- distance (design 4.4)

def valid_number(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) and x > 0


def remaining_minutes(t):
    return EXPIRATION - t


def em_remaining(spx, vix, t):
    """SPX_T x VIX_T / 100 x sqrt(remaining minutes / (252 x 390)); None without a valid SPX, VIX or time left."""
    rem = remaining_minutes(t)
    if not (valid_number(spx) and valid_number(vix)) or rem <= 0:
        return None
    em = spx * vix / 100 * math.sqrt(rem / EM_DENOM)
    return em if valid_number(em) else None


def distance_state(trade, spx, vix, t):
    """D1 (signed: positive OTM, 0 ATM, negative ITM), D2, remaining minutes, EMrem, D3 and the first invalid input."""
    em0 = trade.get("entryEmPts")
    d1 = m16.raw_distance(trade["side"], trade["shortStrike"], spx) if valid_number(spx) else None
    out = {"spx": spx, "vix": vix, "rawDistance": d1,
           "distanceEntryEm": None if d1 is None or not valid_number(em0) else d1 / em0,
           "remainingMinutes": remaining_minutes(t), "emRemaining": None, "d3": None, "invalid": None}
    if d1 is None:
        out["invalid"] = SPX_INVALID
    elif not valid_number(vix):
        out["invalid"] = VIX_INVALID
    else:
        em = em_remaining(spx, vix, t)
        if not valid_number(em):
            out["invalid"] = EM_INVALID
        else:
            out.update(emRemaining=em, d3=d1 / em)
    return out


def near(d3):
    return d3 is not None and d3 <= K


def distance_group(d1, d3):
    if d1 is not None and d1 <= 0:
        return "ITM_OR_ATM"
    if d1 is None or d3 is None:
        return "UNKNOWN"
    return "NEAR" if d3 <= K else "FAR"


def pnl_group(pnl):
    if pnl is None:
        return None
    return "PROFIT" if pnl > BREAKEVEN_USD else "LOSS" if pnl < -BREAKEVEN_USD else "BREAKEVEN"


# ---------------------------------------------------------------- groups and candidates (design 3, 4)

def group_of(t0, exit_t):
    require(t0 <= ENTRY_END, f"an entry at {hhmm(t0)} is after 15:00: v3 cannot open it; stops")
    if t0 == ENTRY_END:
        return ENTRY_1500
    if exit_t < A_TIME:
        return CLOSED_BEFORE
    return V3_EXIT_AT if exit_t == A_TIME else HELD_PAST


def variant_a(rows, group):
    """Candidate A on one trade: the 15:00 exit, or the first later valid HOLD step before 15:45 (design 4.2).
    status: EXACT_1500, DELAYED_VALID_STEP or NO_VALID_EXIT on a HELD_PAST_1500 trade, otherwise None. missingSteps:
    the steps from 15:00 that A passed over without a valid mark, with their reasons (never filled in)."""
    out = {"scheduled": A_TIME, "executed": False, "exitTime": None, "delay": None, "status": None,
           "missingMarkReason": None, "missingSteps": [], "notExecutedReason": None}
    if group != HELD_PAST:
        out["notExecutedReason"] = group
        return out
    for r in rows:
        if r["t"] < A_TIME:
            continue
        if r["t"] >= EXIT_BY:
            break
        if r["action"] != "HOLD":
            out.update(notExecutedReason=V3_EXIT_FIRST, status=NO_VALID_EXIT)
            return out
        if r["mark"] is None:
            if r["t"] == A_TIME:
                out["missingMarkReason"] = r["reason"]
            out["missingSteps"].append({"t": r["t"], "reason": r["reason"]})
            continue
        out.update(executed=True, exitTime=r["t"], delay=r["t"] - A_TIME,
                   status=DELAYED if r["t"] > A_TIME else EXACT)
        return out
    out.update(notExecutedReason=NO_VALID_STEP, status=NO_VALID_EXIT)
    return out


def b_check(row):
    """One B step: the invalid input (mark first), D3 and whether the condition holds."""
    invalid = f"MARK_{row['reason']}" if row["mark"] is None else row["invalid"]
    d3 = row["d3"] if invalid is None else None
    return {"t": row["t"], "d3": d3, "rawDistance": row["rawDistance"], "remainingMinutes": row["remainingMinutes"],
            "vix": row["vix"], "invalid": invalid, "near": invalid is None and near(d3)}


def variant_b(rows, group):
    """Candidate B on one trade: the first valid HOLD step from 15:00 to 15:40 with D3 <= K (design 4.3)."""
    out = {"executed": False, "trigger": None, "exitTime": None, "checks": []}
    if group != HELD_PAST:
        return out
    for r in rows:
        if r["t"] < B_FIRST:
            continue
        if r["t"] > B_LAST or r["action"] != "HOLD":
            break
        c = b_check(r)
        out["checks"].append(c)
        if c["near"]:
            out.update(executed=True, trigger=r["t"], exitTime=r["t"])
            break
    return out


def early_trade(v3, row, reason, t0):
    return {**v3, "exitTime": row["t"], "exitReason": reason, "exitFill": row["estExitFill"], "netPnl": row["estPnl"],
            "lateMinutes": 0, "holdMinutes": row["t"] - t0}


# ---------------------------------------------------------------- diagnostics (design 5)

def remaining_profit(fill, est_exit_fill, st):
    """M17-D2: (current estimated exit fill - zero-mark estimated exit fill) x 100, both with the exit-fill and cost
    model of the net P&L (the commission terms cancel). Theoretical and descriptive: no future gain is implied and no
    zero-price fill is assumed; it is never a trading condition."""
    return m16.net_pnl(fill, m16.exit_fill(0.0, st), st) - m16.net_pnl(fill, est_exit_fill, st)


def state_1500(trade, row, v3, fill, st, t0):
    mv = row["mark"] is not None
    return {"entryFill": fill, "entryTime": trade["entryTime"], "holdingMinutes": A_TIME - t0, "markValid": mv,
            "missingMarkReason": None if mv else row["reason"], "mark": row["mark"],
            "estExitFill": row["estExitFill"], "estPnl": row["estPnl"],
            "originalExitTime": hhmm(v3["exitTime"]), "originalExitReason": v3["exitReason"],
            "originalNetPnl": v3["netPnl"], "spx": row["spx"], "vix": row["vix"],
            "rawDistance": row["rawDistance"], "distanceEntryEm": row["distanceEntryEm"],
            "remainingMinutes": row["remainingMinutes"], "emRemaining": row["emRemaining"], "d3": row["d3"],
            "remainingProfitPotential": remaining_profit(fill, row["estExitFill"], st) if mv else None,
            "pnlGroup": pnl_group(row["estPnl"]), "distanceGroup": distance_group(row["rawDistance"], row["d3"])}


def continuation(v3, rows, a):
    """Design 5.2 (M17-D2): EXACT_1500 with a valid 15:00 mark; DELAYED_VALID_STEP at A's first valid step, the
    value of holding on from that step (never a 15:00 valuation), with the unvalued minutes before it; otherwise
    NO_VALID_EXIT without a value."""
    by_t = {r["t"]: r for r in rows}
    r900 = by_t[A_TIME]
    if r900["mark"] is not None:
        kind, anchor = EXACT, A_TIME
    elif a["executed"]:
        kind, anchor = DELAYED, a["exitTime"]
    else:
        return {"kind": NO_VALID_EXIT, "anchor": None, "value": None, "unvaluedMinutes": None}
    est = by_t[anchor]["estPnl"]
    return {"kind": kind, "anchor": anchor, "value": None if v3["netPnl"] is None else v3["netPnl"] - est,
            "unvaluedMinutes": anchor - A_TIME}


def late_risk(rows, anchor):
    """Realized late-session risk proxy from the anchor to v3's own exit step (rows end there), in USD and points."""
    if anchor is None:
        return None
    path = [r for r in rows if r["t"] >= anchor]
    a = path[0]
    require(a["t"] == anchor and a["mark"] is not None, "the risk anchor has no valid mark")
    m0, d0 = a["mark"], a["rawDistance"]
    marks = [r["mark"] for r in path if r["mark"] is not None]
    steps = [y["mark"] - x["mark"] for x, y in zip(path, path[1:])
             if x["mark"] is not None and y["mark"] is not None and y["t"] - x["t"] == BAR]
    dists = [r["rawDistance"] for r in path if r["rawDistance"] is not None]
    return {"anchor": anchor, "unvaluedMinutesBeforeAnchor": anchor - A_TIME, "pathEnd": path[-1]["t"],
            "steps": len(path),
            "maxAdverseMarkUsd": max(mk - m0 for mk in marks) * 100,
            "maxFavorableMarkUsd": max(m0 - mk for mk in marks) * 100,
            "maxStepAdverseUsd": None if not steps else max(0.0, max(steps)) * 100,
            "maxAdverseMovePts": None if d0 is None else max(0.0, max(d0 - d for d in dists)),
            "touchedShortStrike": None if not dists else any(d <= 0 for d in dists)}


# ---------------------------------------------------------------- one trade in one cell

def analyze_trade(trade, ctx, scenario, st):
    """ctx: {trace (minute -> row), path (M016's raw path), lastBar}. v3's replay, the groups, both candidates and
    every diagnostic."""
    side, short, long = trade["side"], trade["shortStrike"], trade["longStrike"]
    t0 = step(trade["entryTime"])
    require(t0 <= ENTRY_END, f"{trade['date']}: an entry at {hhmm(t0)} is after 15:00: v3 cannot open it; stops")
    spx0 = ((ctx["trace"].get(t0) or {}).get("facts") or {}).get("spx")
    q = m16.entry_quantities(trade["entryPrice"], spx0, side, short, long, scenario, st)
    fill = q["entryFill"]
    exit_, rows = m16.replay_v3(trade, ctx["path"], fill, scenario, st, ctx.get("lastBar"))
    for r in rows:
        r.update(distance_state(trade, r["spx"], r["vix"], r["t"]))
    v3 = {**trade, "entryFill": fill, **exit_}
    group = group_of(t0, exit_["exitTime"])
    by_t = {r["t"]: r for r in rows}
    a, b = variant_a(rows, group), variant_b(rows, group)
    a["trade"] = early_trade(v3, by_t[a["exitTime"]], "EARLY_A", t0) if a["executed"] else v3
    b["trade"] = early_trade(v3, by_t[b["exitTime"]], "EARLY_B", t0) if b["executed"] else v3
    state = cont = risk = None
    if group in HELD_GROUPS:
        state = state_1500(trade, by_t[A_TIME], v3, fill, st, t0)
        cont = continuation(v3, rows, a)
        risk = late_risk(rows, cont["anchor"])
    return {"trade": v3, "group": group, "rows": rows, "A": a, "B": b, "state1500": state, "continuation": cont,
            "risk": risk, "entry": q}


# ---------------------------------------------------------------- logic consistency (design 6)

IDENTITY = ("date", "side", "entryTime", "shortStrike", "longStrike", "entryPrice", "entryFill")


def expected_group(v3):
    """The group from the v3 trade alone (an independent check of group_of)."""
    t0, x = step(v3["entryTime"]), v3["exitTime"]
    if t0 == ENTRY_END:
        return ENTRY_1500
    if t0 < ENTRY_END and x < A_TIME:
        return CLOSED_BEFORE
    if t0 < ENTRY_END and x == A_TIME:
        return V3_EXIT_AT
    if t0 < ENTRY_END and x > A_TIME:
        return HELD_PAST
    return None


def group_count_problems(results, expected_trades):
    """Each trade in exactly one of the four groups; the groups together hold every trade."""
    counts = Counter(r["group"] for r in results)
    out = [f"unknown group {g}" for g in counts if g not in GROUPS]
    held = sum(counts[g] for g in GROUPS)
    if held != expected_trades or len(results) != expected_trades:
        out.append(f"the four groups hold {held} of {expected_trades} trades ({len(results)} results)")
    return out


def consistency_problems(results):
    out = []
    for r in results:
        v3 = r["trade"]
        where = f"{v3['date']} {v3['entryTime']}"
        by_t = {x["t"]: x for x in r["rows"]}
        if r["group"] != expected_group(v3):
            out.append(f"{where}: group {r['group']} vs {expected_group(v3)} from the v3 trade")
        for v in VARIANTS:
            g = r[v]
            if not g["executed"]:
                if g["trade"] != v3:
                    out.append(f"{where} {v}: not executed, but its trade differs from v3")
                continue
            if r["group"] != HELD_PAST:
                out.append(f"{where} {v}: executed on a {r['group']} trade")
                continue
            t = g["exitTime"]
            x = by_t.get(t)
            if not (x is not None and x["action"] == "HOLD" and x["mark"] is not None and A_TIME <= t < EXIT_BY
                    and t < v3["exitTime"]):
                out.append(f"{where} {v}: exit {hhmm(t)} is not a HOLD step strictly before v3's exit and 15:45 with "
                           f"a valid mark")
                continue
            tt = g["trade"]
            if (tt["exitTime"], tt["exitReason"], tt["exitFill"], tt["netPnl"]) != (t, f"EARLY_{v}", x["estExitFill"],
                                                                                     x["estPnl"]):
                out.append(f"{where} {v}: its trade does not match its exit step")
            if any(tt.get(k) != v3.get(k) for k in IDENTITY):
                out.append(f"{where} {v}: the trade identity changed")
            if v == "B" and not (t <= B_LAST and x["invalid"] is None and near(x["d3"])):
                out.append(f"{where} B: trigger {hhmm(t)} does not meet D3 <= {K} at a valid step by 15:40")
        if r["B"]["executed"] and not (r["A"]["executed"] and r["A"]["exitTime"] is not None
                                       and r["A"]["exitTime"] <= r["B"]["exitTime"]):
            out.append(f"{where}: B executed without A, or before A")
        a = r["A"]
        want = None if r["group"] != HELD_PAST else (EXACT if a["executed"] and a["exitTime"] == A_TIME else
                                                     DELAYED if a["executed"] else NO_VALID_EXIT)
        if a["status"] != want:
            out.append(f"{where} A: status {a['status']} vs {want}")
    return out


# ---------------------------------------------------------------- measures and classification (design 7, 8)

def in_period(trades, period):
    return m16.in_period(trades, period)


def results_in(results, period):
    return [r for r in results if m11.in_period(r["trade"]["date"], period)]


def days_in(days, period):
    return m16.days_in(days, period)


def metrics(trades):
    res = [t for t in trades if t.get("netPnl") is not None]
    pnls = [t["netPnl"] for t in res]
    wins = [p for p in pnls if p > 0]
    gross_loss = -math.fsum(p for p in pnls if p < 0)
    out = m16.tail(trades)
    out.update(resolved=len(res), wins=len(wins), winRate=len(wins) / len(res) if res else None,
               profitFactor=math.fsum(wins) / gross_loss if gross_loss > 0 else None,
               expectancy=math.fsum(pnls) / len(res) if res else None)
    return out


def early_exits(results, v):
    hit = [r for r in results if r[v]["executed"]]
    return {"count": len(hit), "byV3Exit": dict(sorted(Counter(r["trade"]["exitReason"] for r in hit).items())),
            "v3Winners": sum(1 for r in hit if r["trade"]["netPnl"] is not None and r["trade"]["netPnl"] > 0),
            "v3LosersOrFlat": sum(1 for r in hit if r["trade"]["netPnl"] is not None and r["trade"]["netPnl"] <= 0),
            "v3Unresolved": sum(1 for r in hit if r["trade"]["netPnl"] is None),
            "minutesBeforeV3": sorted(r["trade"]["exitTime"] - r[v]["exitTime"] for r in hit)}


POPULATIONS = {
    "all": lambda r: True,
    "heldAt1500": lambda r: r["group"] in HELD_GROUPS,
    "aTriggered": lambda r: r["A"]["executed"],
    "bTriggered": lambda r: r["B"]["executed"],
    "aNotB": lambda r: r["A"]["executed"] and not r["B"]["executed"],
    "bAfter1500": lambda r: r["B"]["executed"] and r["B"]["trigger"] > A_TIME,
    "entry1500": lambda r: r["group"] == ENTRY_1500,
}


def populations(results):
    out = {}
    for name, keep in POPULATIONS.items():
        sub = [r for r in results if keep(r)]
        out[name] = {p: {"v3": metrics([r["trade"] for r in results_in(sub, p)]),
                         **{v: metrics([r[v]["trade"] for r in results_in(sub, p)]) for v in VARIANTS}}
                     for p in PERIOD_NAMES}
    return out


def _stats(rs):
    vals = [r["continuation"]["value"] for r in rs if r["continuation"]["value"] is not None]
    return {"count": len(rs), "valued": len(vals), "sum": math.fsum(vals),
            "mean": math.fsum(vals) / len(vals) if vals else None, "worst": min(vals, default=None),
            "best": max(vals, default=None),
            "v3ExitReasons": dict(sorted(Counter(r["trade"]["exitReason"] for r in rs).items()))}


def continuation_groups(results):
    """Design 5.3: the exact sample by the pre-defined P&L and distance groups; the delayed sample apart."""
    out = {}
    for p in PERIOD_NAMES:
        held = [r for r in results_in(results, p) if r["group"] in HELD_GROUPS]
        exact = [r for r in held if r["continuation"]["kind"] == EXACT]
        fam = {}
        for key in ("pnlGroup", "distanceGroup"):
            groups = defaultdict(list)
            for r in exact:
                groups[str(r["state1500"][key])].append(r)
            fam[key] = {g: _stats(rs) for g, rs in sorted(groups.items())}
        delayed = [r for r in held if r["continuation"]["kind"] == DELAYED]
        out[p] = {EXACT: _stats(exact), "byGroup": fam, DELAYED: _stats(delayed),
                  "delayedTrades": [{"date": r["trade"]["date"], "anchor": hhmm(r["continuation"]["anchor"]),
                                     "unvaluedMinutes": r["continuation"]["unvaluedMinutes"],
                                     "value": r["continuation"]["value"]} for r in delayed],
                  NO_VALID_EXIT: sum(1 for r in held if r["continuation"]["kind"] == NO_VALID_EXIT)}
    return out


RISK_KEYS = ("maxAdverseMarkUsd", "maxFavorableMarkUsd", "maxStepAdverseUsd", "maxAdverseMovePts")


def risk_groups(results):
    """Design 5.4 (M17-D2): the realized risk proxy of the exact 15:00 sample and of the delayed sample, apart."""
    out = {}
    for p in PERIOD_NAMES:
        held = [r for r in results_in(results, p) if r["group"] in HELD_GROUPS and r["risk"] is not None]
        out[p] = {}
        for kind in (EXACT, DELAYED):
            rs = [r["risk"] for r in held if r["continuation"]["kind"] == kind]
            g = {"count": len(rs), "touchedShortStrike": sum(1 for k in rs if k["touchedShortStrike"])}
            for key in RISK_KEYS:
                vals = [k[key] for k in rs if k[key] is not None]
                g[key] = {"mean": math.fsum(vals) / len(vals) if vals else None, "max": max(vals, default=None)}
            out[p][kind] = g
    return out


def tail_report(results, k=10):
    rs = sorted((r for r in results if r["continuation"] and r["continuation"]["value"] is not None),
                key=lambda r: r["continuation"]["value"])[:k]
    return [trade_summary(r) for r in rs]


def dynamic_value(ba):
    """Design 8: B - A > 0 in the base cell, combined, and in at least 3 of the 4 cells."""
    def pos(x):
        return x is not None and x > 0
    return "DYNAMIC VALUE" if pos(ba[BASE]) and sum(1 for c in CELLS if pos(ba[c])) >= 3 else "NO DYNAMIC VALUE"


def measures(results_by_cell, days_by_cell):
    out = {"cells": {}, "classification": {}, "dynamicValue": None}
    D = {v: {c: {} for c in CELLS} for v in VARIANTS}
    dd = {v: {} for v in VARIANTS}
    ba = {}
    for c in CELLS:
        res = results_by_cell[c]
        v3 = [r["trade"] for r in res]
        cf = {v: [r[v]["trade"] for r in res] for v in VARIANTS}
        cell = {"v3": {p: metrics(in_period(v3, p)) for p in PERIOD_NAMES}, "variants": {}, "BminusA": {}}
        for v in VARIANTS:
            per = {}
            for p in PERIOD_NAMES:
                pr = m16.paired(cf[v], v3, days_in(days_by_cell[c], p))
                D[v][c][p] = pr["mean"]
                per[p] = {"paired": pr, "metrics": metrics(in_period(cf[v], p)),
                          "benefitCost": m16.benefit_cost(in_period(v3, p), in_period(cf[v], p)),
                          "earlyExits": early_exits(results_in(res, p), v)}
            cell["variants"][v] = {"periods": per}
            if c == BASE:
                dd[v] = {p: (m11x.max_drawdown(in_period(cf[v], p)), m11x.max_drawdown(in_period(v3, p)))
                         for p in ("development", "reference")}
        for p in PERIOD_NAMES:
            cell["BminusA"][p] = m16.paired(cf["B"], cf["A"], days_in(days_by_cell[c], p))
        ba[c] = cell["BminusA"]["combined"]["mean"]
        cell["populations"] = populations(res)
        cell["continuationGroups"] = continuation_groups(res)
        cell["riskGroups"] = risk_groups(res)
        cell["tail"] = tail_report(res)
        out["cells"][c] = cell
    for v in VARIANTS:
        out["classification"][v] = m16.classify(D[v], dd[v])
    out["dynamicValue"] = dynamic_value(ba)
    out["meansByVariant"] = D
    out["BminusACombined"] = ba
    return out


def trade_summary(r):
    t = r["trade"]
    a, b = r["A"], r["B"]
    st = r["state1500"]
    cont = r["continuation"]
    return {"date": t["date"], "side": t["side"], "entryTime": t["entryTime"], "group": r["group"],
            "v3": {"exit": hhmm(t["exitTime"]), "reason": t["exitReason"], "netPnl": t["netPnl"],
                   "holdMinutes": t["holdMinutes"]},
            "state1500": st,
            "continuation": None if cont is None else {**cont, "anchor": hhmm(cont["anchor"])},
            "risk": None if r["risk"] is None else {**r["risk"], "anchor": hhmm(r["risk"]["anchor"]),
                                                    "pathEnd": hhmm(r["risk"]["pathEnd"])},
            "aStatus": {"scheduled": hhmm(a["scheduled"]), "status": a["status"],
                        "notExecutedReason": a["notExecutedReason"], "missingMarkReason": a["missingMarkReason"],
                        "missingSteps": [{**x, "t": hhmm(x["t"])} for x in a["missingSteps"]]},
            "A": None if not a["executed"] else {"exit": hhmm(a["exitTime"]), "delay": a["delay"],
                                                 "status": a["status"], "netPnl": a["trade"]["netPnl"],
                                                 "minutesBeforeV3": t["exitTime"] - a["exitTime"]},
            "B": None if not b["executed"] else {"trigger": hhmm(b["trigger"]), "d3": b["checks"][-1]["d3"],
                                                 "netPnl": b["trade"]["netPnl"],
                                                 "minutesBeforeV3": t["exitTime"] - b["exitTime"]},
            "bChecks": [{**c, "t": hhmm(c["t"])} for c in b["checks"]]}


# ---------------------------------------------------------------- coverage (phase 2, outcome-free)

def share(n, total, held_past):
    """A count with its denominators: all trades of the cell and HELD_PAST_1500 (M17-D2 13)."""
    return {"count": n, "ofAll": None if not total else n / total,
            "ofHeldPast": None if not held_past else n / held_past}


def _by(rs, key):
    return dict(sorted(Counter(key(r) for r in rs).items()))


def _split(rs):
    return {"byPeriod": _by(rs, lambda r: m16.period_of(r["trade"]["date"])),
            "bySide": _by(rs, lambda r: r["trade"]["side"])}


def coverage_cell(res):
    """Counts, times and data validity only: no P&L, no continuation value, no P&L group, no classification."""
    n = len(res)
    held = [r for r in res if r["group"] == HELD_PAST]
    h = len(held)

    def sh(k):
        return share(k, n, h)

    rows1500 = [next(x for x in r["rows"] if x["t"] == A_TIME) for r in held]
    checks = [x for r in held for x in r["B"]["checks"]]
    rows_checked = [x for r in held for x in r["rows"] if x["t"] in {c["t"] for c in r["B"]["checks"]}]
    a_hit = [r for r in held if r["A"]["executed"]]
    a_delayed = [r for r in a_hit if r["A"]["status"] == DELAYED]
    a_none = [r for r in held if r["A"]["status"] == NO_VALID_EXIT]
    b_hit = [r for r in held if r["B"]["executed"]]
    b_never = [r for r in held if not r["B"]["executed"]]
    both = [r for r in held if r["A"]["executed"] and r["B"]["executed"]]

    def validity(rs):
        return {"markValid": sh(sum(1 for x in rs if x["mark"] is not None)),
                "spxValid": sh(sum(1 for x in rs if valid_number(x["spx"]))),
                "vixValid": sh(sum(1 for x in rs if valid_number(x["vix"]))),
                "emRemainingValid": sh(sum(1 for x in rs if x["emRemaining"] is not None)),
                "d3Valid": sh(sum(1 for x in rs if x["d3"] is not None)),
                "missingMark": _by([x for x in rs if x["mark"] is None], lambda x: x["reason"]),
                "invalidDistance": _by([x for x in rs if x["invalid"] is not None], lambda x: x["invalid"])}

    steps = validity(rows_checked)
    steps.update(checked=len(checks), valid=sum(1 for c in checks if c["invalid"] is None),
                 skippedInvalid=sum(1 for c in checks if c["invalid"] is not None),
                 skippedBy=_by([c for c in checks if c["invalid"] is not None], lambda c: c["invalid"]))
    for k in ("markValid", "spxValid", "vixValid", "emRemainingValid", "d3Valid"):
        steps[k] = steps[k]["count"]          # step counts: the denominator is `checked`
    return {
        "trades": n,
        "heldPast1500": h,
        "groups": {g: sh(sum(1 for r in res if r["group"] == g)) for g in GROUPS},
        "groupsTotal": sum(1 for r in res if r["group"] in GROUPS),
        "groupsSplit": {g: _split([r for r in res if r["group"] == g]) for g in GROUPS},
        "dataAt1500": {**validity(rows1500),
                       "distanceGroup": _by(rows1500, lambda x: distance_group(x["rawDistance"], x["d3"]))},
        "bSteps": steps,
        "A": {"executed": sh(len(a_hit)),
              EXACT: sh(sum(1 for r in a_hit if r["A"]["status"] == EXACT)),
              DELAYED: sh(len(a_delayed)),
              "delayMinutes": _by(a_delayed, lambda r: r["A"]["delay"]),
              NO_VALID_EXIT: sh(len(a_none)),
              V3_EXIT_FIRST: sh(sum(1 for r in a_none if r["A"]["notExecutedReason"] == V3_EXIT_FIRST)),
              NO_VALID_STEP: sh(sum(1 for r in a_none if r["A"]["notExecutedReason"] == NO_VALID_STEP)),
              "missingMarkAt1500": _by([r for r in held if r["A"]["missingMarkReason"]],
                                       lambda r: r["A"]["missingMarkReason"]),
              **_split(a_hit)},
        "B": {"triggered": sh(len(b_hit)),
              "at1500": sh(sum(1 for r in b_hit if r["B"]["trigger"] == A_TIME)),
              "from1505to1540": sh(sum(1 for r in b_hit if r["B"]["trigger"] > A_TIME)),
              "neverTriggered": sh(len(b_never)),
              "neverTriggeredChecksTo1540": sh(sum(1 for r in b_never if r["B"]["checks"]
                                                   and r["B"]["checks"][-1]["t"] == B_LAST)),
              "neverTriggeredV3ExitFirst": sh(sum(1 for r in b_never if not r["B"]["checks"]
                                                  or r["B"]["checks"][-1]["t"] < B_LAST)),
              "triggerTimes": _by(b_hit, lambda r: hhmm(r["B"]["trigger"])),
              **_split(b_hit)},
        "AB": {"both": sh(len(both)),
               "aNotB": sh(sum(1 for r in held if r["A"]["executed"] and not r["B"]["executed"])),
               "bNotA": sh(sum(1 for r in held if r["B"]["executed"] and not r["A"]["executed"])),
               "neither": sh(sum(1 for r in held if not r["A"]["executed"] and not r["B"]["executed"])),
               "sameStep": sh(sum(1 for r in both if r["B"]["exitTime"] == r["A"]["exitTime"])),
               "bLaterThanA": sh(sum(1 for r in both if r["B"]["exitTime"] > r["A"]["exitTime"])),
               "bMinusAMinutes": _by(both, lambda r: r["B"]["exitTime"] - r["A"]["exitTime"])},
        "heldPastSplit": _split(held),
        "consistency": consistency_problems(res)}


def coverage_counts(results_by_cell):
    out = {c: coverage_cell(res) for c, res in results_by_cell.items()}
    keys = {c: {v: {(r["trade"]["date"], r["trade"]["entryTime"]) for r in res if r[v]["executed"]}
                for v in VARIANTS} for c, res in results_by_cell.items()}
    out["overlap"] = {v: {"allCells": len(set.intersection(*(keys[c][v] for c in keys))),
                          "anyCell": len(set.union(*(keys[c][v] for c in keys)))} for v in VARIANTS}
    return out


# ---------------------------------------------------------------- parity and probe sources (design 6)

def expiration_problems(trade, trace_rows):
    """Every trace step from the entry to 15:45 with facts must have minutesToClose = expiration - T."""
    out = []
    t0 = step(trade["entryTime"])
    for t in range(t0, EXIT_BY + 1, BAR):
        facts = (trace_rows.get(t) or {}).get("facts")
        if facts is None:
            continue
        got = facts.get("minutesToClose")
        if got is None or got != remaining_minutes(t):
            out.append(f"{trade['date']} {hhmm(t)}: minutesToClose {got} vs {remaining_minutes(t)}")
    return out


def asof_problems(trade, trace_rows, probe):
    """Design 6 (M17-D2): the inputs are as of T and the strikes are the held ones.
    - at every trace step from the entry to 15:45: facts and quality exist; the facts' time is T; SPX and VIX are in
      the facts exactly when their quality status is VALID; no input's age is negative (no source after T);
    - VIX where a trace step and a probe result for the same step both have one (M016's P1 compares SPX);
    - the entry step opened the trade's side and strikes."""
    out = []
    t0 = step(trade["entryTime"])
    where = trade["date"]
    for t in range(t0, EXIT_BY + 1, BAR):
        row = trace_rows.get(t)
        if row is None:
            continue
        facts, quality = row.get("facts"), row.get("quality")
        if not isinstance(facts, dict) or not isinstance(quality, dict):
            out.append(f"{where} {hhmm(t)}: trace step without facts or quality")
            continue
        if facts.get("time") is None or step(facts["time"]) != t:
            out.append(f"{where} {hhmm(t)}: facts time {facts.get('time')} is not the step")
        for k in ("spx", "vix"):
            q = quality.get(k) or {}
            if (q.get("status") == "VALID") != (facts.get(k) is not None):
                out.append(f"{where} {hhmm(t)}: {k} status {q.get('status')} vs fact {facts.get(k)}")
            age = q.get("ageMinutes")
            if age is not None and age < 0:
                out.append(f"{where} {hhmm(t)}: {k} age {age} < 0")
        res = probe.get(m16.probe_id(where, t))
        if res and res.get("vix") is not None and res.get("step") is not None and step(res["step"]) == t:
            vix = facts.get("vix")
            if vix is None or abs(vix - res["vix"]) > m16.TOL_PRICE:
                out.append(f"{where} {hhmm(t)}: probe vix {res['vix']} vs trace {vix}")
    row0 = trace_rows.get(t0) or {}
    cand = row0.get("candidate") or {}
    if (row0.get("decision"), row0.get("side"), cand.get("shortStrike"), cand.get("longStrike")) != \
            ("OPEN", trade["side"], trade["shortStrike"], trade["longStrike"]):
        out.append(f"{where} {hhmm(t0)}: the trace entry {row0.get('decision')} {row0.get('side')} "
                   f"{cand.get('shortStrike')}/{cand.get('longStrike')} is not the trade's {trade['side']} "
                   f"{trade['shortStrike']}/{trade['longStrike']}")
    return out


def em_problems(result, trace_rows):
    """Design 6 (M17-D2): on a HELD_PAST_1500 trade, at every step 15:00-15:40 with a trace step, the replay's SPX and
    VIX are the trace's, and EMrem rebuilt from the trace's own SPX, VIX and minutesToClose equals the replay's."""
    out = []
    if result["group"] != HELD_PAST:
        return out
    where = result["trade"]["date"]
    for x in result["rows"]:
        if not B_FIRST <= x["t"] <= B_LAST:
            continue
        facts = (trace_rows.get(x["t"]) or {}).get("facts")
        if facts is None:
            continue
        if (x["spx"], x["vix"]) != (facts.get("spx"), facts.get("vix")):
            out.append(f"{where} {hhmm(x['t'])}: replay spx/vix {x['spx']}/{x['vix']} vs trace "
                       f"{facts.get('spx')}/{facts.get('vix')}")
            continue
        mtc = facts.get("minutesToClose")
        want = None
        if valid_number(facts.get("spx")) and valid_number(facts.get("vix")) and valid_number(mtc):
            want = facts["spx"] * facts["vix"] / 100 * math.sqrt(mtc / EM_DENOM)
        got = x["emRemaining"]
        if (want is None) != (got is None) or (want is not None and abs(want - got) > m16.TOL_PRICE * max(1, want)):
            out.append(f"{where} {hhmm(x['t'])}: EMrem {got} vs {want} from the trace")
    return out


def probe_coverage_problems(needed, requests, results):
    """Every needed request is present, identical, and has exactly one result."""
    out = []
    by_id = {}
    for q in requests:
        if q.get("id") in by_id:
            out.append(f"request {q.get('id')}: duplicated")
        by_id[q.get("id")] = q
    counts = Counter(r.get("id") for r in results)
    for q in needed:
        have = by_id.get(q["id"])
        if have is None:
            out.append(f"request {q['id']}: missing")
        elif have != q:
            out.append(f"request {q['id']}: {have} differs from {q}")
        if counts[q["id"]] != 1:
            out.append(f"result {q['id']}: {counts[q['id']]} results")
    return out


def reuse_problems(files, rec, inputs, pricing_hash, pins):
    """M016's parity record against the files M017 was given, M017's inputs, the run pricing hash and the pins."""
    out = []
    for k in ("requests", "results"):
        got = ((rec.get("probe") or {}).get(k) or {}).get("sha256")
        if got != files[k]:
            out.append(f"M016 record's probe {k} sha256 {got} is not the file's {files[k]}")
    if (rec.get("jar") or {}).get("sha256") != pins["jar"]:
        out.append(f"M016 record's JAR {(rec.get('jar') or {}).get('sha256')} is not the pinned {pins['jar']}")
    if rec.get("inputs") != inputs:
        out.append("M016 record's runs, configs or pricing configuration differ from M017's inputs")
    if rec.get("pricingHash") != pricing_hash:
        out.append(f"M016 record's pricingHash {rec.get('pricingHash')} is not the runs' {pricing_hash}")
    if (rec.get("rawData") or {}).get("overall") != pins["rawOverall"]:
        out.append(f"M016 record's raw data {(rec.get('rawData') or {}).get('overall')} is not the pinned "
                   f"{pins['rawOverall']}")
    return out


def reused_probe(files, pins):
    """M016's committed probe: the file hashes are checked against the pins before any content is read."""
    shas = {"parityRecord": m12.sha256(files["parity"]), "requests": m12.sha256(files["requests"]),
            "results": m12.sha256(files["results"])}
    bad = [f"M016 {k} sha256 {v} is not the pinned {pins[k]}" for k, v in shas.items() if v != pins[k]]
    if bad:
        raise ValueError("M016 probe reuse refused: " + "; ".join(bad))
    rec = m12._read_json(files["parity"]).get("provenanceRecord") or {}

    def run(needed):
        requests, results = m12._read_json(files["requests"]), m12._read_json(files["results"])
        problems = probe_coverage_problems(needed, requests, results)
        if problems:
            raise ValueError("M016 probe reuse refused: probe coverage: " + "; ".join(problems[:10]))
        return results, {"source": "M016",
                         "parityRecord": {"path": str(files["parity"]), "sha256": shas["parityRecord"]},
                         "requests": {"path": str(files["requests"]), "sha256": shas["requests"]},
                         "results": {"path": str(files["results"]), "sha256": shas["results"]},
                         "jar": rec.get("jar"), "rawOverall": (rec.get("rawData") or {}).get("overall")}
    return rec, shas, run


def java_probe(java, jar, config, raw_dir, workdir):
    """A fresh price-spreads run with --max-gap 0 and --to 2026-11-24; requests and results are create-only."""
    def run(requests):
        req, out = Path(workdir, "m017-probe-requests.json"), Path(workdir, "m017-probe-results.json")
        m11._write_new(req, json.dumps(requests, indent=1) + "\n")
        data_dir, dataset = Path(raw_dir).parent, Path(raw_dir).name
        require(m12._read_json(config).get("dataset") == dataset, f"the config's dataset is not {dataset}")
        proc = subprocess.run([java, "-jar", str(jar), "price-spreads", "--config", str(config), "--data-dir",
                               str(data_dir), "--to", LAST_OPEN, "--requests", str(req), "--out", str(out),
                               "--max-gap", str(m16.PROBE_MAX_GAP)], capture_output=True, text=True)
        if proc.returncode != 0:
            raise RuntimeError(f"price-spreads exit {proc.returncode}: {proc.stderr.strip()[:500]}")
        return m12._read_json(out), {"source": "fresh", "requests": {"path": str(req), "sha256": m12.sha256(req)},
                                     "results": {"path": str(out), "sha256": m12.sha256(out)}}
    return run


def parity(p, results):
    probe = {r["id"]: r for r in p["probe"]}
    width = float(p["cfg"]["settings"]["width"])
    base_trades = p["runs"][BASE]["details"]["trades"]
    p1 = [x for t in base_trades for x in m16.p1_problems(t, p["trace"].get(t["date"], {}), probe,
                                                           m16.base_exit_minute(t), width)]
    p1s = {c: [x for r, a in zip(results[c], p["runs"][c]["details"]["trades"])
               for x in m16.p1_scenario_problems(a, r, m16.exit_settings(p["cfg"], CELL_SCENARIOS[c]))]
           for c in CELLS}
    p2 = {c: [x for r, a in zip(results[c], p["runs"][c]["details"]["trades"])
              for x in m16.p2_problems(a, r["trade"])] for c in CELLS}
    exp = [x for t in base_trades for x in expiration_problems(t, p["trace"].get(t["date"], {}))]
    asof = [x for t in base_trades for x in asof_problems(t, p["trace"].get(t["date"], {}), probe)]
    em = [x for r in results[BASE] for x in em_problems(r, p["trace"].get(r["trade"]["date"], {}))]
    logic = [f"{c}: {x}" for c in CELLS for x in group_count_problems(results[c], m16.EXPECTED_TRADES)
             + consistency_problems(results[c])]
    return {"P1": p1, "P1scenario": p1s, "P2": p2, "expiration": exp, "asOf": asof, "emRemaining": em,
            "logic": logic, "ok": not (p1 or any(p1s.values()) or any(p2.values()) or exp or asof or em or logic)}


# ---------------------------------------------------------------- inputs and provenance (design 12)

def _rel(path):
    return Path(path).resolve().relative_to(REPO).as_posix()


def code_binding():
    """Design document and every project script the run loads (this script and every helper reachable through
    module references), repo-relative and sorted, with full SHA-256."""
    roots = [v for v in globals().values() if isinstance(v, types.ModuleType)]
    files = m15.project_script_files(roots) | {Path(__file__).resolve()}
    return {"design": {"path": _rel(DESIGN), "sha256": m12.sha256(DESIGN) if DESIGN.exists() else None},
            "scripts": [{"path": _rel(f), "sha256": m12.sha256(f)} for f in sorted(files, key=_rel)]}


def require_same_code(start_binding):
    if code_binding() != start_binding:
        raise ValueError("the design or a script changed, or another script was loaded, during the run: stops")


def start(require_clean):
    prov = m12.provenance()
    m12.check_provenance(prov, require_clean)
    return prov, code_binding()


def inputs_record(runs_dir):
    return m16.inputs_record(runs_dir, CELL_CONFIGS)


def check_pins(runs_dir):
    problems = m16.pin_problems(inputs_record(runs_dir), PINNED)
    if problems:
        raise ValueError("inputs differ from the pinned manifest: " + "; ".join(problems))


def raw_binding(dates):
    files = {d: m15.RAW_HASHES[d] for d in sorted(dates)}
    overall = hashlib.sha256("".join(f"{d}:{h}\n" for d, h in files.items()).encode()).hexdigest()
    return {"files": files, "overall": overall}


def load_days(raw_dir, dates):
    """Per date: the day's last valid candle (label minute, close) for settlement, read with M015's guard."""
    out = {}
    for d in sorted(dates):
        day = m15.load_day(raw_dir, d)
        bars = day.get("bars") or {}
        last = max(bars) if bars else None
        out[d] = {"lastBar": None if last is None else (last, float(bars[last].c))}
    m15.check_read_dates()
    return out


def prepare(runs_dir, raw_dir, prov, code, probe_results):
    """After the provenance check: the pinned inputs, then the runs, configs, pricing configuration and raw days."""
    check_pins(runs_dir)
    expiration_minute(m12._read_json(REPO / PRICING_CONFIG))
    runs = {c: m12._read_json(m16.run_file(runs_dir, c)) for c in CELLS}
    problems = m16.check_runs(runs)
    cfgs = {c: m12._read_json(REPO / CELL_CONFIGS[c]) for c in CELLS}
    problems += m16.config_problems(cfgs[BASE], cfgs)
    if problems:
        raise ValueError("run checks failed: " + "; ".join(problems[:10]))
    base_trades = runs[BASE]["details"]["trades"]
    dates = {t["date"] for t in base_trades}
    days = load_days(raw_dir, dates)
    return {"prov": prov, "code": code, "runs": runs, "cfg": cfgs[BASE], "trace": m16.trace_by_date(runs[BASE]),
            "days": days, "rawBinding": raw_binding(dates), "probe": probe_results}


def analyse(p):
    probe = {r["id"]: r for r in p["probe"]}
    base_trades = p["runs"][BASE]["details"]["trades"]
    out = {}
    for c in CELLS:
        st = m16.exit_settings(p["cfg"], CELL_SCENARIOS[c])
        cell_trades = p["runs"][c]["details"]["trades"]
        require(len(cell_trades) == len(base_trades), f"{c}: the trade count differs from the base cell's")
        res = []
        for bt in base_trades:
            trace = p["trace"].get(bt["date"], {})
            path = m16.raw_path(bt, trace, probe, m16.base_exit_minute(bt), st["width"])
            ctx = {"trace": trace, "path": path, "lastBar": p["days"][bt["date"]]["lastBar"]}
            res.append(analyze_trade(bt, ctx, CELL_SCENARIOS[c], st))
        out[c] = res
    return out


def _record(p, runs_dir, extra):
    return {"commit": p["prov"].get("commit"), "clean": p["prov"].get("clean"), "autocrlf": p["prov"].get("autocrlf"),
            "design": p["code"]["design"], "scripts": p["code"]["scripts"], "inputs": inputs_record(runs_dir),
            "pricingHash": (p["runs"][BASE]["manifest"].get("assumptions") or {}).get("pricingHash"),
            "expiration": hhmm(EXPIRATION), "rawData": p["rawBinding"], "environment": m16.environment(), **extra}


def _require_prior(prior_path, code, runs_dir, require_clean, what):
    prior = m12._read_json(prior_path)
    rec = prior.get("provenanceRecord") or {}
    if require_clean and not (prior.get("provenance") or {}).get("ok"):
        raise ValueError(f"the {what} report's provenance was not confirmed")
    if prior.get("code") != code:
        raise ValueError(f"the design or a script differs from the {what} run: stops")
    if rec.get("inputs") != inputs_record(runs_dir):
        raise ValueError(f"the runs or configs differ from the {what} run: stops")
    return prior, rec


def _probe_from(path, rec):
    if m12.sha256(path) != ((rec.get("probe") or {}).get("results") or {}).get("sha256"):
        raise ValueError("the probe results differ from the parity run's: stops")
    return m12._read_json(path)


def _logic(res, what, expected_trades):
    bad = [f"{c}: {x}" for c in CELLS for x in group_count_problems(res[c], expected_trades)]
    bad += [x for c in CELLS for x in consistency_problems(res[c])]
    if bad:
        raise ValueError(f"logic consistency failed: {what} stops: " + "; ".join(bad[:10]))


def run_parity(runs_dir, raw_dir, prefix, *, workdir=None, java=None, jar=None, reuse=None, require_clean=True,
               probe=None):
    """Phase 2a: P1 / P2 and the expiration check. Every provenance check runs before any data is read. `reuse`
    ({parity, requests, results}) takes M016's committed probe after its checks; otherwise a fresh probe runs."""
    prov, code = start(require_clean)
    check_pins(runs_dir)
    pins = PINNED["m016Probe"]
    rec = shas = None
    if reuse is not None:
        rec, shas, runner = reused_probe(reuse, pins)
    else:
        runner = probe or java_probe(java, jar, REPO / CELL_CONFIGS[BASE], raw_dir, workdir)
    base = m12._read_json(m16.run_file(runs_dir, BASE))
    require(base.get("runId") == RUNS[BASE], f"expected the base run {RUNS[BASE]}")
    if rec is not None:
        problems = reuse_problems(shas, rec, inputs_record(runs_dir), (base.get("manifest", {}).get("assumptions")
                                                                       or {}).get("pricingHash"), pins)
        if problems:
            raise ValueError("M016 probe reuse refused: " + "; ".join(problems))
    results, probe_files = runner(m16.probe_requests(base["details"]["trades"]))
    p = prepare(runs_dir, raw_dir, prov, code, results)
    if rec is not None and p["rawBinding"]["overall"] != pins["rawOverall"]:
        raise ValueError(f"M016 probe reuse refused: the raw data source {p['rawBinding']['overall']} differs from "
                         f"M016's {pins['rawOverall']}")
    res = analyse(p)
    par = parity(p, res)
    if rec is not None:
        jar_rec = probe_files["jar"]
    else:
        jar_rec = {"sha256": m12.sha256(jar) if jar and Path(jar).exists() else None}
    out = {"provenance": p["prov"], "code": p["code"],
           "provenanceRecord": _record(p, runs_dir, {"probe": probe_files, "jar": jar_rec}), "parity": par}
    require_same_code(p["code"])
    m12.write_outputs(prefix, out, render_parity)
    return out


def run_coverage(runs_dir, raw_dir, parity_path, probe_path, prefix, require_clean=True):
    """Phase 2b: outcome-free coverage; needs a passed parity report from the same code and inputs."""
    prov, code = start(require_clean)
    prior, rec = _require_prior(parity_path, code, runs_dir, require_clean, "parity")
    if not (prior.get("parity") or {}).get("ok"):
        raise ValueError("parity did not pass: coverage stops")
    p = prepare(runs_dir, raw_dir, prov, code, _probe_from(probe_path, rec))
    res = analyse(p)
    _logic(res, "coverage", m16.EXPECTED_TRADES)
    out = {"provenance": p["prov"], "code": p["code"],
           "provenanceRecord": _record(p, runs_dir, {"probe": rec.get("probe"), "jar": rec.get("jar"),
                                                     "parity": {"sha256": m12.sha256(parity_path)}}),
           "coverage": coverage_counts(res)}
    require_same_code(p["code"])
    m12.write_outputs(prefix, out, render_coverage)
    return out


def run_score(runs_dir, raw_dir, coverage_path, probe_path, prefix, require_clean=True):
    """Phase 3: one scoring; needs the coverage report from the same code and inputs; parity must still hold."""
    prov, code = start(require_clean)
    _, rec = _require_prior(coverage_path, code, runs_dir, require_clean, "coverage")
    p = prepare(runs_dir, raw_dir, prov, code, _probe_from(probe_path, rec))
    res = analyse(p)
    if not parity(p, res)["ok"]:
        raise ValueError("parity no longer holds: scoring stops")
    _logic(res, "scoring", m16.EXPECTED_TRADES)
    days = {c: m16.valid_days(p["runs"][c]) for c in CELLS}
    out = {"provenance": p["prov"], "code": p["code"],
           "provenanceRecord": _record(p, runs_dir, {"probe": rec.get("probe"), "jar": rec.get("jar"),
                                                     "coverage": {"sha256": m12.sha256(coverage_path)}}),
           "measures": measures(res, days),
           "trades": {c: [trade_summary(r) for r in res[c]] for c in CELLS}}
    require_same_code(p["code"])
    m12.write_outputs(prefix, out, render_score)
    return out


# ---------------------------------------------------------------- rendering

def _f(x, digits=2):
    return "-" if x is None else f"{x:.{digits}f}"


def _prov_lines(rep):
    rec = rep["provenanceRecord"]
    return [f"- Commit `{rec['commit']}`; clean {rec['clean']}; core.autocrlf `{rec['autocrlf']}`.",
            f"- Design: `{rec['design']['path']}` sha256 `{rec['design']['sha256']}`.",
            f"- Scripts ({len(rec['scripts'])}):", *[f"  - `{x['path']}` sha256 `{x['sha256']}`" for x in rec["scripts"]],
            f"- Runs: {rec['inputs']['runs']}.", f"- Configs: {rec['inputs']['configs']}.",
            f"- Pricing config: {rec['inputs']['pricingConfig']}; run pricingHash `{rec['pricingHash']}`; expiration "
            f"{rec['expiration']}.",
            f"- Raw data: {len(rec['rawData']['files'])} files, overall `{rec['rawData']['overall']}`.",
            f"- Probe: {rec.get('probe')}; JAR: {rec.get('jar')}; environment: {rec['environment']}.", ""]


def render_parity(rep):
    par = rep["parity"]
    lines = ["# M017 parity (P1 probe vs base trace; P2 replay vs every cell's trades; expiration, as-of, EMrem, "
             "logic consistency)", "",
             *_prov_lines(rep), f"**Result: {'PASSED' if par['ok'] else 'FAILED'}.**", "",
             "A pass shows that the prices that can be checked (the base trace's marks, the entry prices), every "
             "cell's original exits, the expiration, the as-of inputs and the remaining EM are reproduced. The three "
             "other cells have no trace of their own, so their intermediate marks are not independently verified "
             "step by step.", ""]
    for key, label in (("P1", "P1 problems"), ("expiration", "Expiration problems"), ("asOf", "As-of problems"),
                       ("emRemaining", "EMrem problems"), ("logic", "Logic consistency problems")):
        lines += [f"- {label}: {len(par[key])}", *[f"  - {x}" for x in par[key][:50]]]
    for c, xs in par["P1scenario"].items():
        lines += [f"- P1 scenario {c}: {len(xs)} problems", *[f"  - {x}" for x in xs[:50]]]
    for c, xs in par["P2"].items():
        lines += [f"- P2 {c}: {len(xs)} problems", *[f"  - {x}" for x in xs[:50]]]
    return "\n".join(lines) + "\n"


def _pct(x):
    return "-" if x is None else f"{100 * x:.1f}%"


def _share(x, n, h):
    return f"{x['count']} ({x['count']} / {n} = {_pct(x['ofAll'])} of all; {x['count']} / {h} = " \
           f"{_pct(x['ofHeldPast'])} of {HELD_PAST})"


def render_coverage(rep):
    cov = rep["coverage"]
    lines = ["# M017 Phase 2 coverage", "", "Outcome-free: counts, times and data validity only. Every count gives its "
             f"denominator: all trades of the cell, and the cell's {HELD_PAST} trades.", "", *_prov_lines(rep)]
    for c in CELLS:
        x = cov[c]
        n, h = x["trades"], x["heldPast1500"]

        def s(v):
            return _share(v, n, h)

        d, bs, a, b, ab = x["dataAt1500"], x["bSteps"], x["A"], x["B"], x["AB"]
        lines += [f"## Cell {c}", "", f"Trades {n}; the four groups hold {x['groupsTotal']}.", "",
                  "| group | count | by period | by side |", "|---|---|---|---|"]
        for g in GROUPS:
            lines.append(f"| {g} | {s(x['groups'][g])} | {x['groupsSplit'][g]['byPeriod']} | "
                         f"{x['groupsSplit'][g]['bySide']} |")
        lines += ["", f"**Data at 15:00 ({HELD_PAST}, denominator {h}):**",
                  *[f"- {k}: {s(d[k])}" for k in ("markValid", "spxValid", "vixValid", "emRemainingValid",
                                                    "d3Valid")],
                  f"- missing mark by reason: {d['missingMark']}; invalid distance input: {d['invalidDistance']}",
                  f"- distance group at 15:00 (counts): {d['distanceGroup']}", "",
                  f"**B steps (15:00-15:40 while v3 holds; denominator {bs['checked']} checked steps):** valid "
                  f"{bs['valid']}, skipped as invalid {bs['skippedInvalid']} {bs['skippedBy']}; mark valid "
                  f"{bs['markValid']}, SPX valid {bs['spxValid']}, VIX valid {bs['vixValid']}, EMrem valid "
                  f"{bs['emRemainingValid']}, D3 valid {bs['d3Valid']}; missing mark {bs['missingMark']}; invalid "
                  f"distance input {bs['invalidDistance']}.", "",
                  "**Candidate A:**",
                  *[f"- {k}: {s(a[k])}" for k in ("executed", EXACT, DELAYED, NO_VALID_EXIT, V3_EXIT_FIRST,
                                                    NO_VALID_STEP)],
                  f"- delay minutes of {DELAYED}: {a['delayMinutes']}; missing mark at 15:00: "
                  f"{a['missingMarkAt1500']}",
                  f"- executed by period {a['byPeriod']}, by side {a['bySide']}", "",
                  "**Candidate B:**",
                  *[f"- {k}: {s(b[k])}" for k in ("triggered", "at1500", "from1505to1540", "neverTriggered",
                                                    "neverTriggeredChecksTo1540", "neverTriggeredV3ExitFirst")],
                  f"- trigger times: {b['triggerTimes']}",
                  f"- triggered by period {b['byPeriod']}, by side {b['bySide']}", "",
                  "**A and B:**",
                  *[f"- {k}: {s(ab[k])}" for k in ("both", "aNotB", "bNotA", "neither", "sameStep",
                                                    "bLaterThanA")],
                  f"- B - A minutes (both): {ab['bMinusAMinutes']}", "",
                  f"**{HELD_PAST} sample:** by period {x['heldPastSplit']['byPeriod']}, by side "
                  f"{x['heldPastSplit']['bySide']}.", "",
                  f"Logic consistency: {len(x['consistency'])} problems {x['consistency'][:10]}.", ""]
    lines += [f"Executed trades across the four cells (allCells = in every cell, anyCell = in at least one): "
              f"{cov['overlap']}."]
    return "\n".join(lines) + "\n"


def render_score(rep):
    m_ = rep["measures"]
    lines = ["# M017 scoring", "", *_prov_lines(rep), "## Classification", "",
             f"- A (15:00 Existing-position Mandatory Exit) vs v3: {m_['classification']['A']}.",
             f"- B (Remaining-EM Near-strike Exit, K = {K}) vs v3: {m_['classification']['B']}.",
             f"- B vs A (read after both): {m_['dynamicValue']}; combined means {m_['BminusACombined']}.", "",
             "| cell | variant | period | mean paired diff | 95 % interval | net | PF | expectancy | win rate | max DD | "
             "avg loss | max loss | worst 5 | worst 10 | early exits | loss reduction | profit sacrifice |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for c, cell in m_["cells"].items():
        for v, g in cell["variants"].items():
            for p, x in g["periods"].items():
                pr, mt, bc = x["paired"], x["metrics"], x["benefitCost"]
                ci = pr["ci"]
                lines.append(f"| {c} | {v} | {p} | {_f(pr['mean'])} | "
                             f"{'-' if ci is None else f'{ci[0]:.2f}..{ci[1]:.2f}'} | {_f(mt['netPnl'])} | "
                             f"{_f(mt['profitFactor'])} | {_f(mt['expectancy'])} | {_f(mt['winRate'], 3)} | "
                             f"{_f(mt['maxDrawdown'])} | {_f(mt['avgLoss'])} | {_f(mt['maxLoss'])} | "
                             f"{_f(mt['worst5'])} | {_f(mt['worst10'])} | {x['earlyExits']['count']} | "
                             f"{_f(bc['lossReduction'])} | {_f(bc['profitSacrifice'])} |")
    return "\n".join(lines) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("parity")
    for k in ("--runs-dir", "--raw-dir", "--prefix"):
        a.add_argument(k, required=True)
    for k in ("--java", "--jar", "--workdir", "--m016-parity", "--probe-requests", "--probe-results"):
        a.add_argument(k)
    a = sub.add_parser("coverage")
    for k in ("--runs-dir", "--raw-dir", "--parity", "--probe-results", "--prefix"):
        a.add_argument(k, required=True)
    a = sub.add_parser("score")
    for k in ("--runs-dir", "--raw-dir", "--coverage", "--probe-results", "--prefix"):
        a.add_argument(k, required=True)
    args = ap.parse_args(argv)
    if args.cmd == "parity":
        reuse_args = (args.m016_parity, args.probe_requests, args.probe_results)
        fresh_args = (args.java, args.jar, args.workdir)
        if all(reuse_args) and not any(fresh_args):
            run_parity(args.runs_dir, args.raw_dir, args.prefix,
                       reuse={"parity": args.m016_parity, "requests": args.probe_requests,
                              "results": args.probe_results})
        elif all(fresh_args) and not any(reuse_args):
            run_parity(args.runs_dir, args.raw_dir, args.prefix, workdir=args.workdir, java=args.java, jar=args.jar)
        else:
            ap.error("parity needs either --java, --jar and --workdir, or --m016-parity, --probe-requests and "
                     "--probe-results")
    elif args.cmd == "coverage":
        run_coverage(args.runs_dir, args.raw_dir, args.parity, args.probe_results, args.prefix)
    else:
        run_score(args.runs_dir, args.raw_dir, args.coverage, args.probe_results, args.prefix)


if __name__ == "__main__":
    main(sys.argv[1:])
