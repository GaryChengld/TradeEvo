"""M016: Conditional Early Exit & Loss Progression (exploratory; opened data only).

Design: strategies/odte-spx-credit-spread/research/M016-conditional-early-exit.md (revision 1). The implementation
phase builds and tests everything below on synthetic data only; no run file, raw file or probe output is read until
the parity phase is approved separately.

  rescoring    held-side score at each held step with v3's rules and points: trace rule results for the market
               items, wall items re-evaluated for the held short strike; three-valued (Score_min / Score_max);
               entry identity check (design 5.1, 5.2);
  loss         v3's exit logic replayed exactly (design 4), the cell's own mark, estimated net P&L from the entry
               fill (5.3), persistent worsening (5.4);
  path         raw / entry-EM / remaining-EM distance, move toward the strike, path confirmation (5.5);
  companion    BROKEN-TOWARD from M015's replay, as of T (5.6);
  signals      A / B / C with the shared loss precondition and the counterfactual first exit (6);
  parity       P1 (probe against the base trace) and P2 (replay against every cell's trades) (7.3);
  measures     paired daily differences, tail, winners, benefit / cost, classification, joint value (8, 9).

Subcommands (none is run in the implementation phase):
  parity    --runs-dir DIR --raw-dir RAW --java JAVA --jar JAR --workdir DIR --prefix OUT
  coverage  --runs-dir DIR --raw-dir RAW --parity PARITY.json --probe-results PROBE.json --prefix OUT
  score     --runs-dir DIR --raw-dir RAW --coverage COVERAGE.json --probe-results PROBE.json --prefix OUT
"""

import argparse
import importlib.util
import json
import math
import platform
import statistics
import subprocess
import sys
import types
from collections import Counter
from pathlib import Path

import numpy as np


def _load(name, filename):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(filename))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


m15 = _load("m015_or_boundary", "m015-or-boundary.py")
m11x = _load("m011_exploration", "m011-exploration.py")
m12 = m15.m12
m11 = m15.m11

LAST_OPEN = "2026-11-24"
PERIODS = m11.PERIODS
PERIOD_NAMES = ("development", "reference", "combined")
CELLS = m11.CELLS                          # ("1-1", "0.6-0.6", "0.6-1.0", "1.0-0.6")
BASE = "1-1"
RUNS = m11.RUNS
CELL_SCENARIOS = m11.CELL_SCENARIOS        # cell -> None or (a, b)
CELL_CONFIGS = {c: m11x.CONFIG_FILES[("v3", c)] for c in CELLS}
PRICING_CONFIG = "config/pricing-models.json"

BAR = 5
EXIT_BY = 15 * 60 + 45
CLOSE = 16 * 60
EM_DENOM = 252 * 390
SIGNALS = ("A", "B", "C")
TRUE, FALSE, UNKNOWN = "TRUE", "FALSE", "UNKNOWN"
INVALIDATED, HOLDS = "INVALIDATED", "HOLDS"
DATA_INSUFFICIENT, INVALID_PRICE = "DATA_INSUFFICIENT", "INVALID_PRICE"
WALL_RULES = {"call-short-above-wall": ("CALL", "callShortAboveWall", "callWall"),
              "put-short-below-wall": ("PUT", "putShortBelowWall", "putWall")}
SIDE_ACTIONS = {"CALL": ("SCORE_CALL", "SCORE_BOTH"), "PUT": ("SCORE_PUT", "SCORE_BOTH")}
TOL_PRICE = 1e-9
TOL_PNL = 1e-6
EXPECTED_TRADES, EXPECTED_STOPS = 111, 34
PROBE_MAX_GAP = 0
BT_STATES = m15.BEYOND_STATES              # BREAK_PENDING, HELD
NO_TRACE_STEP, RULE_NOT_IN_TRACE = "NO_TRACE_STEP", "RULE_NOT_IN_TRACE"
WALLS_NOT_VALID, RULE_UNKNOWN_IN_TRACE = "WALLS_NOT_VALID", "RULE_UNKNOWN_IN_TRACE"
TOWARD, AWAY, UNCHANGED = "TOWARD", "AWAY", "UNCHANGED"
# Design 12a: the inputs fixed before any real data is read (runs: A025's table; configs and pricing: commit blobs).
PINNED = {
    "runs": {"1-1": "55c1a97a4464a612076a897fdfd58d132f2cf7ca4fadd2115aaa4da7515a3b60",
             "0.6-0.6": "e8da665d9fd8610f838971e25f3a4f974123783d10d4eb1b6d97ce3f0ce4b131",
             "0.6-1.0": "6c394e385560a21c078b3e2f6f3c300d2709c0b0e9e36c5b5a430e1c7600965a",
             "1.0-0.6": "a06591edb34b7e68c2cfe8e9a461ade189de9603c944df33639ec5f1a5970916"},
    "configs": {"1-1": "7051c9138fa8a87f53f978f3d652955119a27beb86c06ea6c5792362a40e6913",
                "0.6-0.6": "3acfa61f636d8350021bdc6883af2576de03c9198c39f7a04681647878631dc9",
                "0.6-1.0": "18827cdba4abddd13d4a2ae5613ff53def09d227279130c37f7551b26dc379f9",
                "1.0-0.6": "e3696ee9ed3590ad731968d268dcca401c594476b8967a8e93e8b8335b386518"},
    "pricingConfig": "932458277ec0ab178bdc57680235cbc46d5dcce2e34372d643bf443cfe3815ce",
}


def require(condition, what):
    if not condition:
        raise ValueError(what)


def hhmm(minute):
    return f"{minute // 60:02d}:{minute % 60:02d}"


def step(text):
    return m12.step_of(text)


def period_of(date):
    return m11.period_of(date)


# ---------------------------------------------------------------- settings and score items (from the config)

def exit_settings(cfg, scenario=None):
    """The exit and cost settings the engine uses, read from the committed config (design 4)."""
    s = cfg["settings"]
    require(step(s["exitBy"]) == EXIT_BY, f"exitBy {s['exitBy']} is not 15:45")
    return {"exitBy": EXIT_BY, "stopLossMultiple": float(s["stopLossMultiple"]),
            "takeProfitFraction": float(s["takeProfitFraction"]), "slippage": float(s["slippage"]),
            "commission": float(s["commission"]), "width": float(s["width"]),
            "threshold": int(s.get("scoreThreshold", 5)), "scenario": scenario}


def side_items(cfg, side):
    """The held side's score items in config order: {name, points, wall (fact name) or None}. v3 has no GATE or
    CLOSE rule; a config with one is refused (it would not be v3)."""
    points = cfg["settings"]["points"]
    out = []
    for r in cfg["rules"]:
        action = r.get("action")
        require(action in ("SCORE_CALL", "SCORE_PUT", "SCORE_BOTH"), f"rule {r.get('name')}: action {action}")
        require(r.get("onUnknown") in (None, "NO_MATCH"), f"rule {r.get('name')}: onUnknown {r.get('onUnknown')}")
        if action not in SIDE_ACTIONS[side]:
            continue
        wall = None
        if r["name"] in WALL_RULES:
            wside, field, wall = WALL_RULES[r["name"]]
            require(wside == side and r.get("rule") == "In" and r["params"].get("field") == field
                    and r["params"].get("values") == [True], f"rule {r['name']} is not v3's wall rule")
        out.append({"name": r["name"], "points": int(points.get(r["name"], 0)), "wall": wall})
    return out


# ---------------------------------------------------------------- held-side rescoring (design 5.1, 5.2)

def wall_truth(side, short, facts, wall):
    """v3's wall comparison for the held short strike; UNKNOWN without the engine's wall fact (walls not VALID)."""
    w = facts.get(wall) if isinstance(facts, dict) else None
    if w is None:
        return UNKNOWN
    hit = short >= w if side == "CALL" else short <= w
    return TRUE if hit else FALSE


def held_truths_detail(row, side, short, items):
    """({item: TRUE | FALSE | UNKNOWN}, {item: source of each UNKNOWN}) at one trace step for the held side and
    strike. A rule missing from the trace is UNKNOWN (RULE_NOT_IN_TRACE), never FALSE; a rule the engine evaluated
    as UNKNOWN keeps the step's non-VALID inputs as its source; a wall without the engine's wall fact is
    WALLS_NOT_VALID."""
    out, why = {}, {}
    rules = row.get("ruleResults") or {}
    quality = row.get("quality") or {}
    bad = sorted(k for k, v in quality.items() if isinstance(v, dict) and v.get("status") not in (None, "VALID"))
    for it in items:
        if it["wall"]:
            v = wall_truth(side, short, row.get("facts") or {}, it["wall"])
            if v == UNKNOWN:
                why[it["name"]] = WALLS_NOT_VALID
        else:
            v = rules.get(it["name"])
            if v is None:
                v, why[it["name"]] = UNKNOWN, RULE_NOT_IN_TRACE
            else:
                require(v in (TRUE, FALSE, UNKNOWN), f"{row.get('date')} {row.get('time')}: rule {it['name']} is {v!r}")
                if v == UNKNOWN:
                    why[it["name"]] = RULE_UNKNOWN_IN_TRACE + (f" ({','.join(bad)} not VALID)" if bad else "")
        out[it["name"]] = v
    return out, why


def held_truths(row, side, short, items):
    """{item: TRUE | FALSE | UNKNOWN} at one trace step for the held side and strike."""
    return held_truths_detail(row, side, short, items)[0]


def score_bounds(truths, items):
    lo = sum(it["points"] for it in items if truths[it["name"]] == TRUE)
    hi = lo + sum(it["points"] for it in items if truths[it["name"]] == UNKNOWN)
    return lo, hi


def thesis_state(lo, hi, threshold):
    if hi < threshold:
        return INVALIDATED
    if lo >= threshold:
        return HOLDS
    return UNKNOWN


def condition_change(entry, now, items):
    """Kept, lost, lost-or-unknown and new items, the UNKNOWN items now, and CLR (UNKNOWN with bounds when an
    entry-TRUE item is UNKNOWN now)."""
    pts = {it["name"]: it["points"] for it in items}
    was = [n for n in pts if entry[n] == TRUE]
    kept = [n for n in was if now[n] == TRUE]
    lost = [n for n in was if now[n] == FALSE]
    lost_unknown = [n for n in was if now[n] == UNKNOWN]
    new = [n for n in pts if entry[n] != TRUE and now[n] == TRUE]
    base = sum(pts[n] for n in was)
    lo = sum(pts[n] for n in lost) / base if base else None
    hi = sum(pts[n] for n in lost + lost_unknown) / base if base else None
    return {"kept": kept, "lost": lost, "lostOrUnknown": lost_unknown, "new": new,
            "unknown": [n for n in pts if now[n] == UNKNOWN],
            "clr": lo if not lost_unknown else None, "clrBounds": [lo, hi]}


def entry_identity(trade, row, items):
    """Problems of the entry identity check: the recomputed held-side score at t0 (UNKNOWN earns nothing, as v3's
    NO_MATCH) equals the trade's score, and every recomputed item equals the trace's result at t0."""
    where = f"{trade['date']} {trade['entryTime']}"
    out = []
    cand = row.get("candidate") or {}
    if row.get("decision") != "OPEN" or cand.get("shortStrike") != trade["shortStrike"] \
            or cand.get("longStrike") != trade["longStrike"]:
        out.append(f"{where}: the trace's entry step is not this trade's OPEN")
        return out
    truths = held_truths(row, trade["side"], trade["shortStrike"], items)
    lo, _ = score_bounds(truths, items)
    score = trade["callScore"] if trade["side"] == "CALL" else trade["putScore"]
    if lo != score:
        out.append(f"{where}: recomputed entry score {lo} != {score}")
    traced = row.get("ruleResults") or {}
    diff = [n for n, v in truths.items() if traced.get(n) != v]
    if diff:
        out.append(f"{where}: items differ from the trace at entry: {diff}")
    return out


# ---------------------------------------------------------------- prices, marks and fills (design 4, 5.3, 7.1)

def intrinsic(side, spx, short, long):
    distance = spx - short if side == "PUT" else short - spx
    return min(max(-distance, 0.0), abs(long - short))


def valid_model_mark(m, width):
    return m is not None and math.isfinite(m) and 0 <= m <= width


def cell_mark(raw, spx, side, short, long, scenario, width):
    """The engine's PriceScenario.mark: the raw mark itself without a scenario or with b = 1, otherwise the time
    value scaled by b around the intrinsic value at the step's spx, clamped to [0, width]."""
    if scenario is None or scenario[1] == 1.0:
        return raw
    i = intrinsic(side, spx, short, long)
    return max(0.0, min(width, i + scenario[1] * (raw - i)))


def scenario_entry_price(model_price, scenario, st):
    """The credit before slippage: the raw entry model price, or min(width, a x raw) in a scenario cell."""
    if scenario is None:
        return model_price
    return min(st["width"], scenario[0] * model_price)


def entry_fill(model_price, scenario, st):
    """The actual entry fill: the scenario entry price less slippage (the base on SL, TP and the net P&L)."""
    return scenario_entry_price(model_price, scenario, st) - st["slippage"]


def entry_quantities(model_price, spx0, side, short, long, scenario, st):
    """Design 5.3 / 5.4: raw entry model price, scenario entry price, actual entry fill and scenario entry mark.
    The scenario entry mark starts from the raw model price and applies PriceScenario.mark once, with the
    intrinsic value at the entry step; it is never derived from the scenario entry price or the fill."""
    return {"rawEntryModelPrice": model_price, "scenarioEntryPrice": scenario_entry_price(model_price, scenario, st),
            "entryFill": entry_fill(model_price, scenario, st),
            "scenarioEntryMark": cell_mark(model_price, spx0, side, short, long, scenario, st["width"])}


def exit_fill(mark, st):
    return max(0.0, mark + st["slippage"])


def net_pnl(fill, xfill, st, fills=4):
    return (fill - xfill) * 100 - fills * st["commission"]


# ---------------------------------------------------------------- the raw mark path (design 7.2)

def probe_id(date, minute):
    return f"{date}|{hhmm(minute)}"


def held_steps(t0):
    return list(range(t0 + BAR, CLOSE + 1, BAR))


def probe_mark(result, minute, width):
    """(raw mark, None) or (None, reason) from one probe result for step `minute`: a result at another step or none
    is DATA_INSUFFICIENT; a refused or out-of-range price is INVALID_PRICE."""
    if not result or result.get("step") is None or step(result["step"]) != minute:
        return None, DATA_INSUFFICIENT
    price = result.get("modelPrice")
    if result.get("reason") or not valid_model_mark(price, width):
        return None, INVALID_PRICE
    return float(price), None


def trace_reason(row):
    reason = row.get("reason") or ""
    if reason.startswith(DATA_INSUFFICIENT):
        return DATA_INSUFFICIENT
    require(reason == INVALID_PRICE, f"{row.get('date')} {row.get('time')}: held without a mark, reason {reason!r}")
    return INVALID_PRICE


def raw_path(trade, trace_rows, probe, base_exit, width):
    """Every held step t0+5 .. 16:00 of one trade: {t, raw, reason, spx, vix, source}. While the base position is
    open (t <= the base cell's exit) the base trace's mark is used; afterwards the probe's. spx and vix come from the
    trace where a trace step exists (through 15:45), otherwise from the probe."""
    t0 = step(trade["entryTime"])
    out = []
    for t in held_steps(t0):
        row = trace_rows.get(t)
        res = probe.get(probe_id(trade["date"], t))
        facts = (row or {}).get("facts") or {}
        spx, vix = facts.get("spx"), facts.get("vix")
        if t <= base_exit:
            require(row is not None and row.get("decision") in ("HOLD", "CLOSE"),
                    f"{trade['date']} {hhmm(t)}: the base trace has no held step")
            raw = row.get("markPrice")
            reason = None if raw is not None else trace_reason(row)
            source = "trace"
        else:
            raw, reason = probe_mark(res, t, width)
            source = "probe"
        if row is None and res:
            spx, vix = res.get("spx"), res.get("vix")
        out.append({"t": t, "raw": raw, "reason": reason, "spx": spx, "vix": vix, "source": source})
    return out


# ---------------------------------------------------------------- v3's exit replay (design 4)

def settle_value(trade, last_bar):
    """(exit time, exit fill, reason) at the close: intrinsic at the day's last candle close, or UNRESOLVED without
    a candle after the entry. last_bar: (label minute, close) or None."""
    if last_bar is None or last_bar[0] <= step(trade["entryTime"]):
        return CLOSE, None, "UNRESOLVED"
    return CLOSE, intrinsic(trade["side"], last_bar[1], trade["shortStrike"], trade["longStrike"]), \
        "SETTLED_AT_CLOSE"


def replay_v3(trade, path, fill, scenario, st, last_bar=None):
    """v3's exits on the cell's own marks. Returns (exit, rows): one row per held step up to and including the exit
    step, each with the raw and cell mark, the estimated exit fill and net P&L, and v3's action (HOLD or the
    reason)."""
    side, short, long = trade["side"], trade["shortStrike"], trade["longStrike"]
    t0 = step(trade["entryTime"])
    rows = []
    for p in path:
        row = {**p, "mark": None, "estExitFill": None, "estPnl": None, "action": "HOLD"}
        rows.append(row)
        if p["raw"] is None:
            continue
        mark = cell_mark(p["raw"], p["spx"], side, short, long, scenario, st["width"])
        xf = exit_fill(mark, st)
        row.update(mark=mark, estExitFill=xf, estPnl=net_pnl(fill, xf, st))
        t = p["t"]
        if t > st["exitBy"]:
            reason = "TIME_LATE"
        elif mark >= fill * st["stopLossMultiple"]:
            reason = "STOP_LOSS"
        elif mark <= fill * st["takeProfitFraction"]:
            reason = "TAKE_PROFIT"
        elif t >= st["exitBy"]:
            reason = "TIME"
        else:
            continue
        row["action"] = reason
        return {"exitTime": t, "exitReason": reason, "exitFill": xf, "netPnl": row["estPnl"],
                "lateMinutes": t - st["exitBy"] if reason == "TIME_LATE" else 0, "holdMinutes": t - t0}, rows
    t, value, reason = settle_value(trade, last_bar)
    pnl = None if value is None else net_pnl(fill, value, st, fills=2)
    return {"exitTime": t, "exitReason": reason, "exitFill": value, "netPnl": pnl, "lateMinutes": 0,
            "holdMinutes": t - t0}, rows


# ---------------------------------------------------------------- loss progression (design 5.4)

def progression(rows, t0, entry_mark):
    """Adds rises, worsening and the previous maximum to each row. The entry step's model mark is the first
    observation; three valid marks at consecutive steps with two strict rises and a new high above every earlier
    valid mark (the current one excluded) make a worsening step. A gap breaks the chain; an equal or lower mark
    resets the count."""
    prev_t, prev_m, prev_rises, prev_rise = t0, entry_mark, 0, None
    prev_max = entry_mark
    for r in rows:
        m = r["mark"]
        if m is None:
            r.update(rises=None, worsening=False, prevMax=prev_max, rise=None, rise2=None)
            prev_t, prev_m, prev_rises, prev_rise = r["t"], None, 0, None
            continue
        consecutive = prev_m is not None and r["t"] - prev_t == BAR
        rise = m - prev_m if consecutive else None
        rises = prev_rises + 1 if consecutive and m > prev_m else 0
        r.update(rises=rises, worsening=rises >= 2 and m > prev_max, prevMax=prev_max, rise=rise,
                 rise2=rise + prev_rise if rises >= 2 else None)
        prev_max = max(prev_max, m)
        prev_t, prev_m, prev_rises, prev_rise = r["t"], m, rises, rise
    return rows


# ---------------------------------------------------------------- price path (design 5.5)

def raw_distance(side, short, spx):
    if spx is None:
        return None
    return short - spx if side == "CALL" else spx - short


def em_remaining(spx, vix, t):
    if spx is None or vix is None:
        return None
    return spx * vix / 100 * math.sqrt(max(1, CLOSE - t) / EM_DENOM)


def path_row(trade, spx, vix, t, spx0):
    side, short, em0 = trade["side"], trade["shortStrike"], trade["entryEmPts"]
    d = raw_distance(side, short, spx)
    emr = em_remaining(spx, vix, t)
    move = None if spx is None or spx0 is None else (spx - spx0 if side == "CALL" else spx0 - spx)
    return {"rawDistance": d, "distanceEntryEm": None if d is None else d / em0,
            "distanceRemainingEm": None if d is None or not emr else d / emr,
            "moveTowardPts": move, "moveTowardEntryEm": None if move is None else move / em0}


def path_direction(dist, t):
    """dist: {minute: raw distance or None} including t0. The SPX move relative to the short strike over the same
    10 minutes as the mark's two rises: TOWARD (raw distance strictly smaller than at T - 10), AWAY (larger),
    UNCHANGED (equal) or UNKNOWN (either missing). No size threshold."""
    a, b = dist.get(t), dist.get(t - 2 * BAR)
    if a is None or b is None:
        return UNKNOWN
    return TOWARD if a < b else AWAY if a > b else UNCHANGED


def path_confirmation(dist, t):
    """True when SPX moved toward the short strike over the last 10 minutes, None when unknown."""
    d = path_direction(dist, t)
    return None if d == UNKNOWN else d == TOWARD


def path_strict(dist, t, t0):
    """Descriptive: two consecutive decreases of the raw distance and a new minimum since entry."""
    a, b, c = dist.get(t), dist.get(t - BAR), dist.get(t - 2 * BAR)
    if a is None or b is None or c is None:
        return None
    earlier = [v for k, v in dist.items() if t0 <= k < t and v is not None]
    return a < b < c and a < min(earlier)


def change10(series, t):
    """series[T] - series[T - 10], or None when either is missing (co-observed, never a cause)."""
    a, b = series.get(t), series.get(t - 2 * BAR)
    return None if a is None or b is None else a - b


# ---------------------------------------------------------------- BROKEN-TOWARD (design 5.6)

def broken_toward(records, side):
    """{step: True | False | None} of the threatened side's state as of each step (M015's records, unchanged);
    None without a record or without the current bar."""
    key = "HIGH" if side == "CALL" else "LOW"
    out = {}
    for r in records or []:
        out[r["step"]] = (r[key]["state"] in BT_STATES) if r["valid"] else None
    return out


# ---------------------------------------------------------------- one trade in one cell (design 5, 6)

def first(rows, key):
    return next((r["t"] for r in rows if r.get(key)), None)


def analyze_trade(trade, ctx, scenario, st):
    """ctx: {trace (minute -> row), path (raw path), items, lastBar, bt (minute -> True/False/None)}. Returns the v3
    replay, the per-step rows with every diagnostic, the signals' first triggers and their counterfactual trades."""
    side, short = trade["side"], trade["shortStrike"]
    t0 = step(trade["entryTime"])
    trace = ctx["trace"]
    entry_row = trace[t0]
    spx0 = (entry_row.get("facts") or {}).get("spx")
    q = entry_quantities(trade["entryPrice"], spx0, side, short, trade["longStrike"], scenario, st)
    fill, entry_mark = q["entryFill"], q["scenarioEntryMark"]
    exit_, rows = replay_v3(trade, ctx["path"], fill, scenario, st, ctx.get("lastBar"))
    progression(rows, t0, entry_mark)
    items = ctx["items"]
    entry_truths = held_truths(entry_row, side, short, items)
    dist = {t0: raw_distance(side, short, spx0)}
    vix = {t0: (entry_row.get("facts") or {}).get("vix")}
    spx = {t0: spx0}
    emd = {}
    for r in rows:
        dist[r["t"]] = raw_distance(side, short, r["spx"])
        vix[r["t"]] = r["vix"]
        spx[r["t"]] = r["spx"]
    for r in rows:
        t = r["t"]
        tr = trace.get(t)
        if tr is not None:
            now, why = held_truths_detail(tr, side, short, items)
            lo, hi = score_bounds(now, items)
            r.update(scoreMin=lo, scoreMax=hi, thesis=thesis_state(lo, hi, st["threshold"]),
                     conditions=condition_change(entry_truths, now, items), unknownSources=why,
                     traceFacts={k: (tr.get("facts") or {}).get(k) is not None for k in ("vix", "add", "callWall")})
        else:
            r.update(scoreMin=None, scoreMax=None, thesis=None, conditions=None, unknownSources={"*": NO_TRACE_STEP},
                     traceFacts=None)
        r.update(path_row(trade, r["spx"], r["vix"], t, spx0))
        emd[t] = r["distanceRemainingEm"]
        r["pathDirection"] = path_direction(dist, t)
        r["pathConfirmed"] = path_confirmation(dist, t)
        r["pathStrict"] = path_strict(dist, t, t0)
        r["spxChange10"] = change10(spx, t)
        r["vixChange10"] = change10(vix, t)
        r["rawDistanceChange10"] = change10(dist, t)
        r["remainingEmDistanceChange10"] = change10(emd, t)
        r["emDistanceShrank"] = None if r["remainingEmDistanceChange10"] is None else r["remainingEmDistanceChange10"] < 0
        r["brokenToward"] = ctx.get("bt", {}).get(t)
        before_exit_by = t < st["exitBy"] and r["estPnl"] is not None
        raw_loss = before_exit_by and r["estPnl"] < 0
        r["rawA"] = raw_loss and r["thesis"] == INVALIDATED
        r["rawB"] = raw_loss and r["worsening"]
        r["rawC"] = r["rawA"] and r["worsening"]
        hold = r["action"] == "HOLD"
        r["loss"] = raw_loss and hold
        r["A"], r["B"], r["C"] = r["rawA"] and hold, r["rawB"] and hold, r["rawC"] and hold
        r["thesisUnknownBlocked"] = r["loss"] and r["thesis"] == UNKNOWN
    v3 = {**trade, "entryFill": fill, **exit_}
    signals = {}
    for sig in SIGNALS:
        hit = next((r for r in rows if r[sig]), None)
        if hit is None:
            signals[sig] = {"trigger": None, "trade": v3}
            continue
        cf = {**v3, "exitTime": hit["t"], "exitReason": f"EARLY_{sig}", "exitFill": hit["estExitFill"],
              "netPnl": hit["estPnl"], "lateMinutes": 0, "holdMinutes": hit["t"] - t0}
        signals[sig] = {"trigger": hit["t"], "trade": cf, "minutesEarlier": exit_["exitTime"] - hit["t"],
                        "estPnl": hit["estPnl"], "pathConfirmed": hit["pathConfirmed"],
                        "pathStrict": hit["pathStrict"], "emDistanceShrank": hit["emDistanceShrank"],
                        "worsening": hit["worsening"], "rise2": hit["rise2"],
                        "pathDirection": hit["pathDirection"], "spx": hit["spx"], "vix": hit["vix"],
                        "spxChange10": hit["spxChange10"], "vixChange10": hit["vixChange10"],
                        "rawDistance": hit["rawDistance"], "rawDistanceChange10": hit["rawDistanceChange10"],
                        "distanceRemainingEm": hit["distanceRemainingEm"],
                        "remainingEmDistanceChange10": hit["remainingEmDistanceChange10"],
                        "rise2OfEntryFill": None if hit["rise2"] is None else hit["rise2"] / fill,
                        "thesis": hit["thesis"], "scoreMin": hit["scoreMin"], "scoreMax": hit["scoreMax"],
                        "conditions": hit["conditions"], "brokenToward": hit["brokenToward"]}
    held = [r for r in rows if r["action"] == "HOLD"]
    diag = {"firstThesisInvalidated": next((r["t"] for r in held if r["thesis"] == INVALIDATED), None),
            "firstWorseningLoss": first(held, "B"), "firstC": first(held, "C"),
            "firstBrokenToward": next((r["t"] for r in held if r["brokenToward"]), None)}
    diag["persistence"] = persistence(held, diag)
    exit_row = rows[-1] if rows and rows[-1]["action"] != "HOLD" else None
    avail = {}
    for sig in SIGNALS:
        first_raw = next((r["t"] for r in rows if r["raw" + sig]), None)
        avail[sig] = {"firstCondition": first_raw, "trigger": signals[sig]["trigger"],
                      "sameStepAsV3Exit": signals[sig]["trigger"] is None and exit_row is not None
                      and first_raw == exit_row["t"]}
    return {"trade": v3, "rows": rows, "signals": signals, "diagnostics": diag, "availability": avail,
            "entry": {"score": trade["callScore"] if side == "CALL" else trade["putScore"],
                      "truths": entry_truths, **q, "stopLevel": fill * st["stopLossMultiple"]}}


def persistence(held, diag):
    """For each first appearance: still on at the last held step before v3's exit, and the first step it ended."""
    out = {}
    tests = {"firstThesisInvalidated": (lambda r: r["thesis"] == INVALIDATED, lambda r: r["thesis"] == HOLDS),
             "firstBrokenToward": (lambda r: r["brokenToward"] is True, lambda r: r["brokenToward"] is False)}
    for key, (on, off) in tests.items():
        start = diag.get(key)
        if start is None:
            out[key] = None
            continue
        after = [r for r in held if r["t"] >= start]
        ended = next((r["t"] for r in after if off(r)), None)
        out[key] = {"onAtLastHeldStep": on(after[-1]) if after else None, "endedAt": ended}
    start = diag.get("firstWorseningLoss")
    if start is None:
        out["firstWorseningLoss"] = None
    else:
        after = [r for r in held if r["t"] >= start]
        ended = None
        falls = 0
        for r in after:
            falls = falls + 1 if r.get("rise") is not None and r["rise"] < 0 else 0
            if falls >= 2:
                ended = r["t"]
                break
        out["firstWorseningLoss"] = {"onAtLastHeldStep": bool(after[-1].get("worsening")) if after else None,
                                     "endedAt": ended}
    return out


# ---------------------------------------------------------------- logic consistency (design 6.3)

def consistency_problems(results):
    """C is the intersection of A and B on every step; a trade with a C trigger has A and B triggers no later than
    it; every trigger is an eligible HOLD step before 15:45 and before v3's exit with an estimated loss."""
    out = []
    for r in results:
        where = f"{r['trade']['date']} {r['trade']['entryTime']}"
        for x in r["rows"]:
            if x["C"] != (x["A"] and x["B"]) or x["rawC"] != (x["rawA"] and x["rawB"]):
                out.append(f"{where} {hhmm(x['t'])}: C is not A and B")
        sig = {s: r["signals"][s]["trigger"] for s in SIGNALS}
        if sig["C"] is not None and (sig["A"] is None or sig["B"] is None or sig["C"] < sig["A"]
                                     or sig["C"] < sig["B"]):
            out.append(f"{where}: C's first trigger {sig} is earlier than A's or B's, or without them")
        for s in SIGNALS:
            g = r["signals"][s]
            if g["trigger"] is not None and not (g["trigger"] < min(EXIT_BY, r["trade"]["exitTime"])
                                                 and g["estPnl"] < 0):
                out.append(f"{where}: {s} trigger {hhmm(g['trigger'])} is not an earlier loss exit")
    return out


def stop_timing(results):
    """Design 8.4 / review 4: v3 stops 5 and 10 minutes after entry; stops with no worsening loss before them,
    with the first worsening loss at the stop step, and with a C trigger strictly before the stop."""
    stops = [r for r in results if r["trade"]["exitReason"] == "STOP_LOSS"]
    out = {"stops": len(stops), "at5": 0, "at10": 0, "noWorseningBeforeOrAtStop": 0, "firstWorseningAtStop": 0,
           "worseningBeforeStop": 0, "cStrictlyBeforeStop": 0}
    for r in stops:
        t0, ts = step(r["trade"]["entryTime"]), r["trade"]["exitTime"]
        out["at5"] += ts - t0 == BAR
        out["at10"] += ts - t0 == 2 * BAR
        first_b = next((x["t"] for x in r["rows"] if x["rawB"]), None)
        if first_b is None or first_b > ts:
            out["noWorseningBeforeOrAtStop"] += 1
        elif first_b == ts:
            out["firstWorseningAtStop"] += 1
        else:
            out["worseningBeforeStop"] += 1
        out["cStrictlyBeforeStop"] += r["signals"]["C"]["trigger"] is not None
    return out


# ---------------------------------------------------------------- parity (design 7.3)

def p1_problems(trade, trace_rows, probe, base_exit, width):
    """Probe against the base trace: every base-held step (mark and reason), the entry price, and spx wherever a
    trace step and a probe result both exist."""
    out = []
    t0 = step(trade["entryTime"])
    where = trade["date"]
    raw0, why0 = probe_mark(probe.get(probe_id(where, t0)), t0, width)
    if raw0 is None or abs(raw0 - trade["entryPrice"]) > TOL_PRICE:
        out.append(f"{where} {hhmm(t0)}: probe entry price {raw0} ({why0}) vs {trade['entryPrice']}")
    cand = (trace_rows.get(t0) or {}).get("candidate") or {}
    if cand.get("price") is None or abs(cand["price"] - trade["entryPrice"]) > TOL_PRICE:
        out.append(f"{where} {hhmm(t0)}: trace entry candidate price {cand.get('price')} vs {trade['entryPrice']}")
    for t in held_steps(t0):
        row = trace_rows.get(t)
        res = probe.get(probe_id(where, t))
        if row is not None and res and res.get("spx") is not None and step(res["step"]) == t:
            spx = (row.get("facts") or {}).get("spx")
            if spx is None or abs(spx - res["spx"]) > TOL_PRICE:
                out.append(f"{where} {hhmm(t)}: probe spx {res['spx']} vs trace {spx}")
        if t > base_exit:
            continue
        raw, why = probe_mark(res, t, width)
        mark = row.get("markPrice") if row else None
        if mark is None:
            expected = trace_reason(row) if row else DATA_INSUFFICIENT
            if raw is not None or why != expected:
                out.append(f"{where} {hhmm(t)}: probe {raw} ({why}) vs trace held without a mark ({expected})")
        elif raw is None or abs(raw - mark) > TOL_PRICE:
            out.append(f"{where} {hhmm(t)}: probe {raw} ({why}) vs trace mark {mark}")
    return out


MARK_EXITS = ("STOP_LOSS", "TAKE_PROFIT", "TIME", "TIME_LATE")


def p1_scenario_problems(actual, result, st):
    """P1 per cell: the cell's mark at its actual exit step, rebuilt from the raw price (trace or probe) by
    PriceScenario.mark, equals the engine's exit fill less slippage; the entry fill rebuilt from the raw entry
    price equals the engine's."""
    where = f"{actual['date']} {actual['entryTime']}"
    out = []
    if abs(result["entry"]["entryFill"] - actual["entryFill"]) > TOL_PRICE:
        out.append(f"{where}: rebuilt entry fill {result['entry']['entryFill']} vs {actual['entryFill']}")
    if actual["exitReason"] in MARK_EXITS:
        want = actual["exitFill"] - st["slippage"]
        row = next((x for x in result["rows"] if x["t"] == step(actual["exitTime"])), None)
        got = None if row is None else row["mark"]
        if got is None or abs(got - want) > TOL_PRICE:
            out.append(f"{where} {actual['exitTime']}: rebuilt exit mark {got} vs engine {want}")
    return out


def p2_problems(actual, replayed):
    """Replay against the cell's actual trade: entry time and fill, exit time, reason, late minutes, exit fill and
    net P&L within the fixed tolerances."""
    where = f"{actual['date']} {actual['entryTime']}"
    out = []

    def close(a, b, tol):
        return (a is None and b is None) or (a is not None and b is not None and abs(a - b) <= tol)

    for k in ("date", "side", "entryTime", "shortStrike", "longStrike", "entryPrice"):
        if replayed.get(k) != actual.get(k):
            out.append(f"{where}: {k} {replayed.get(k)} vs {actual.get(k)}")
    if not close(replayed["entryFill"], actual["entryFill"], TOL_PRICE):
        out.append(f"{where}: entry fill {replayed['entryFill']} vs {actual['entryFill']}")
    if replayed["exitTime"] != step(actual["exitTime"]) or replayed["exitReason"] != actual["exitReason"]:
        out.append(f"{where}: exit {hhmm(replayed['exitTime'])} {replayed['exitReason']} vs "
                   f"{actual['exitTime']} {actual['exitReason']}")
    if replayed["lateMinutes"] != actual.get("lateMinutes", 0):
        out.append(f"{where}: late minutes {replayed['lateMinutes']} vs {actual.get('lateMinutes')}")
    if not close(replayed["exitFill"], actual.get("exitFill"), TOL_PRICE):
        out.append(f"{where}: exit fill {replayed['exitFill']} vs {actual.get('exitFill')}")
    if not close(replayed["netPnl"], actual.get("netPnl"), TOL_PNL):
        out.append(f"{where}: net P&L {replayed['netPnl']} vs {actual.get('netPnl')}")
    return out


# ---------------------------------------------------------------- measures (design 8)

def in_period(trades, period):
    return [t for t in trades if m11.in_period(t["date"], period)]


def tail(trades):
    res = [t for t in trades if t.get("netPnl") is not None]
    losses = [t["netPnl"] for t in res if t["netPnl"] < 0]
    pnls = sorted(t["netPnl"] for t in res)
    holds = [t["holdMinutes"] for t in trades if t.get("holdMinutes") is not None]
    return {"trades": len(trades), "netPnl": math.fsum(pnls), "maxLoss": min(losses) if losses else None,
            "avgLoss": math.fsum(losses) / len(losses) if losses else None, "losses": len(losses),
            "lossesOverOneCredit": sum(1 for t in res if t["netPnl"] < -t["entryFill"] * 100),
            "worst5": math.fsum(pnls[:5]), "worst10": math.fsum(pnls[:10]),
            "maxDrawdown": m11x.max_drawdown(res),
            "meanHoldMinutes": math.fsum(holds) / len(holds) if holds else None}


def paired(a, b, days):
    """Mean paired daily difference a - b over the days (no trade = 0) and its descriptive interval."""
    diffs = m11x.paired_daily(a, b, days)
    mean = statistics.fmean(diffs) if diffs and None not in diffs else None
    return {"days": len(days), "mean": mean, "ci": m11x.block_bootstrap_ci(diffs) if mean is not None else None}


def days_in(days, period):
    return [d for d in days if m11.in_period(d, period)]


def winners(v3, cf):
    """v3 winners as the denominator (design 8.2)."""
    by_key = {(t["date"], t["entryTime"]): t for t in cf}
    wins = [t for t in v3 if t.get("netPnl") is not None and t["netPnl"] > 0]
    early = [by_key[(t["date"], t["entryTime"])] for t in wins
             if by_key[(t["date"], t["entryTime"])]["exitReason"].startswith("EARLY_")]
    all_early = [t for t in cf if t["exitReason"].startswith("EARLY_")]
    return {"v3Winners": len(wins), "exitedEarly": len(early),
            "rate": len(early) / len(wins) if wins else None,
            "turnedToLoss": sum(1 for t in early if t["netPnl"] < 0),
            "turnedToZero": sum(1 for t in early if t["netPnl"] == 0),
            "stillProfitableReduced": sum(1 for t in early if t["netPnl"] > 0),
            "earlyExits": len(all_early),
            "winnerShareOfEarlyExits": len(early) / len(all_early) if all_early else None}


def benefit_cost(v3, cf):
    by_key = {(t["date"], t["entryTime"]): t for t in cf}
    out = {}
    for group, keep in (("all", lambda p: True), ("v3Winners", lambda p: p > 0), ("v3Losers", lambda p: p <= 0)):
        d = [by_key[(t["date"], t["entryTime"])]["netPnl"] - t["netPnl"] for t in v3
             if t.get("netPnl") is not None and keep(t["netPnl"])
             and by_key[(t["date"], t["entryTime"])].get("netPnl") is not None]
        ben = math.fsum(x for x in d if x > 0)
        cost = math.fsum(-x for x in d if x < 0)
        out[group] = {"benefit": ben, "cost": cost, "net": ben - cost, "improved": sum(1 for x in d if x > 0),
                      "worsened": sum(1 for x in d if x < 0)}
    out["lossReduction"] = out["v3Losers"]["net"]
    out["profitSacrifice"] = -out["v3Winners"]["net"]
    return out


def fast_stops(results):
    """For each v3 stop: priced loss steps before it, the last pre-stop mark against the stop level, one-step (the
    previous valid step had P&L >= 0, or there was none) and fast (a loss before, but no worsening loss)."""
    out = []
    for r in results:
        if r["trade"]["exitReason"] != "STOP_LOSS":
            continue
        before = [x for x in r["rows"] if x["action"] == "HOLD" and x["mark"] is not None]
        level = r["entry"]["stopLevel"]
        last = before[-1] if before else None
        one_step = last is None or last["estPnl"] >= 0
        out.append({"date": r["trade"]["date"], "entryTime": r["trade"]["entryTime"],
                    "stopTime": hhmm(r["trade"]["exitTime"]),
                    "lossStepsBefore": sum(1 for x in before if x["estPnl"] < 0),
                    "lastMarkOfStopLevel": None if last is None else last["mark"] / level,
                    "oneStep": one_step, "fast": not one_step and not any(x["B"] for x in before)})
    return out


def classify(D, dd):
    """Design 9.1. D: {cell: {period: mean or None}}; dd: {period: (signal, v3)} for the base cell."""
    adv = all(D[c][p] is not None and D[c][p] > 0 for c in CELLS for p in ("development", "reference"))
    dd_ok = all(dd[p][0] <= dd[p][1] for p in ("development", "reference"))
    if adv and dd_ok:
        return "ADVANTAGE"
    base = D[BASE]["combined"]
    return "MIXED" if base is not None and base > 0 else "NO ADVANTAGE"


def joint_value(ca, cb, rates):
    """Design 9.2. ca, cb: {cell: mean C - A or C - B over the combined period}; rates: base-cell winner early-exit
    rate per signal."""
    def pos(x):
        return x is not None and x > 0
    base = pos(ca[BASE]) and pos(cb[BASE])
    cells = sum(1 for c in CELLS if pos(ca[c]) and pos(cb[c]))
    r = rates
    rate_ok = all(r[k] is not None for k in SIGNALS) and r["C"] <= r["A"] and r["C"] <= r["B"]
    return "JOINT VALUE" if base and cells >= 3 and rate_ok else "NO JOINT VALUE"


def path_label(results, sig):
    """Design 5.5, base cell, combined period."""
    hits = [r for r in results if r["signals"][sig]["trigger"] is not None]
    if not hits:
        return {"label": "MARK-DEPENDENT", "triggers": 0, "confirmed": 0, "netConfirmed": 0.0}
    conf = [r for r in hits if r["signals"][sig]["pathConfirmed"] is True]
    net = math.fsum(r["signals"][sig]["trade"]["netPnl"] - r["trade"]["netPnl"] for r in conf
                    if r["trade"]["netPnl"] is not None)
    ok = 2 * len(conf) >= len(hits) and net > 0
    return {"label": "PATH-CONSISTENT" if ok else "MARK-DEPENDENT", "triggers": len(hits), "confirmed": len(conf),
            "netConfirmed": net}


def triggers(results, sig):
    by_reason = Counter(r["trade"]["exitReason"] for r in results if r["signals"][sig]["trigger"] is not None)
    held = sum(sum(1 for x in r["rows"] if x["action"] == "HOLD") for r in results)
    n = sum(by_reason.values())
    return {"trades": n, "byV3Exit": dict(sorted(by_reason.items())), "heldSteps": held,
            "perHeldStep": n / held if held else None,
            "minutesAfterEntry": sorted(r["signals"][sig]["trigger"] - step(r["trade"]["entryTime"])
                                        for r in results if r["signals"][sig]["trigger"] is not None)}


def measures(results_by_cell, days_by_cell):
    """Every number of design 8 and 9 from the analysed trades of the four cells."""
    out = {"cells": {}, "classification": {}, "jointValue": None}
    D = {s: {c: {} for c in CELLS} for s in SIGNALS}
    dd = {s: {} for s in SIGNALS}
    joint = {"ca": {}, "cb": {}}
    rates = {}
    for c in CELLS:
        res = results_by_cell[c]
        v3 = [r["trade"] for r in res]
        cf = {s: [r["signals"][s]["trade"] for r in res] for s in SIGNALS}
        cell = {"v3": {p: tail(in_period(v3, p)) for p in PERIOD_NAMES}, "signals": {}}
        for s in SIGNALS:
            per = {}
            for p in PERIOD_NAMES:
                pr = paired(cf[s], v3, days_in(days_by_cell[c], p))
                D[s][c][p] = pr["mean"]
                per[p] = {"paired": pr, "tail": tail(in_period(cf[s], p)),
                          "winners": winners(in_period(v3, p), in_period(cf[s], p)),
                          "benefitCost": benefit_cost(in_period(v3, p), in_period(cf[s], p))}
            cell["signals"][s] = {"periods": per, "triggers": triggers(res, s),
                                  "worst5": sorted((t["netPnl"] for t in cf[s] if t["netPnl"] is not None))[:5],
                                  "worst10": sorted((t["netPnl"] for t in cf[s] if t["netPnl"] is not None))[:10]}
            if c == BASE:
                dd[s] = {p: (m11x.max_drawdown(in_period(cf[s], p)), m11x.max_drawdown(in_period(v3, p)))
                         for p in ("development", "reference")}
                rates[s] = per["combined"]["winners"]["rate"]
                cell["signals"][s]["pathLabel"] = path_label(res, s)
        comb = days_in(days_by_cell[c], "combined")
        joint["ca"][c] = paired(cf["C"], cf["A"], comb)["mean"]
        joint["cb"][c] = paired(cf["C"], cf["B"], comb)["mean"]
        cell["joint"] = {"CminusA": joint["ca"][c], "CminusB": joint["cb"][c]}
        cell["fastStops"] = fast_stops(res)
        out["cells"][c] = cell
    for s in SIGNALS:
        out["classification"][s] = classify(D[s], dd[s])
    out["jointValue"] = joint_value(joint["ca"], joint["cb"], rates)
    out["meansBySignal"] = D
    return out


def worst_trade_report(results, k=10):
    """Design 8.4: v3's worst k trades in a cell with their timelines and each signal's earlier exit."""
    res = sorted((r for r in results if r["trade"]["netPnl"] is not None), key=lambda r: r["trade"]["netPnl"])[:k]
    out = []
    for r in res:
        t = r["trade"]
        row = {"date": t["date"], "side": t["side"], "entryTime": t["entryTime"], "entryScore": r["entry"]["score"],
               "v3Exit": f"{hhmm(t['exitTime'])} {t['exitReason']}", "v3NetPnl": t["netPnl"],
               **{k2: (None if v is None else hhmm(v)) for k2, v in r["diagnostics"].items() if k2 != "persistence"}}
        for s in SIGNALS:
            g = r["signals"][s]
            row[s] = "no earlier exit available" if g["trigger"] is None else {
                "exit": hhmm(g["trigger"]), "minutesEarlier": g["minutesEarlier"], "estPnl": g["estPnl"],
                "lossReduced": g["trade"]["netPnl"] - t["netPnl"]}
        out.append(row)
    return out


# ---------------------------------------------------------------- coverage (phase 2, outcome-free)

def _hist(values, edges):
    """Counts per bucket [edges[i], edges[i+1]); values at or above the last edge go to the last bucket."""
    out = Counter()
    for v in values:
        k = next((f"{a}-{b - 1}" for a, b in zip(edges, edges[1:]) if a <= v < b), f">={edges[-1]}")
        out[k] += 1
    return dict(sorted(out.items(), key=lambda kv: int(kv[0].split("-")[0].lstrip(">="))))


MINUTE_EDGES = (0, 10, 15, 30, 60, 120, 240)


def coverage_counts(results_by_cell):
    """Phase 2 (design 12, review 9): data completeness, signal coverage, early-exit availability, stop timing,
    BROKEN-TOWARD timing and the logic checks. No counterfactual P&L, no estimated P&L value, no economic measure."""
    out = {}
    for c, res in results_by_cell.items():
        held = [x for r in res for x in r["rows"] if x["action"] == "HOLD"]
        pre = [x for x in held if x["t"] < EXIT_BY]
        unknown = Counter()
        for x in pre:
            for item, why in (x.get("unknownSources") or {}).items():
                unknown[f"{item}: {why}"] += 1
        cell = {"trades": len(res),
                "data": {"heldSteps": len(held), "heldStepsBefore1545": len(pre),
                         "validMarks": sum(1 for x in held if x["mark"] is not None),
                         "markSources": dict(Counter(x["source"] for x in held if x["mark"] is not None)),
                         "noMarkReasons": dict(Counter(x["reason"] for x in held if x["mark"] is None)),
                         "traceStepsBefore1545": sum(1 for x in pre if x["thesis"] is not None),
                         "thesis": dict(Counter(str(x["thesis"]) for x in pre)),
                         "unknownSources": dict(sorted(unknown.items())),
                         "traceFactsBefore1545": {k: sum(1 for x in pre if (x.get("traceFacts") or {}).get(k))
                                                  for k in ("vix", "add", "callWall")},
                         "spxAvailable": sum(1 for x in held if x["spx"] is not None),
                         "pathDirection": dict(Counter(x["pathDirection"] for x in pre)),
                         "orStateAvailable": sum(1 for x in held if x["brokenToward"] is not None),
                         "thesisUnknownBlocked": sum(1 for x in held if x["thesisUnknownBlocked"])},
                "signals": {}, "stopTiming": stop_timing(res), "consistency": consistency_problems(res)}
        cell["data"]["invalidatedSteps"] = sum(1 for x in pre if x["thesis"] == INVALIDATED)
        cell["data"]["invalidatedTrades"] = sum(1 for r in res if r["diagnostics"]["firstThesisInvalidated"])
        cell["data"]["worseningSteps"] = sum(1 for x in pre if x["worsening"])
        cell["data"]["worseningTrades"] = sum(1 for r in res if any(x["worsening"] for x in r["rows"]
                                                                    if x["action"] == "HOLD"))
        for s in SIGNALS:
            hit = [r for r in res if r["signals"][s]["trigger"] is not None]
            av = [r["availability"][s] for r in res]
            cell["signals"][s] = {
                "trades": len(hit), "triggerSteps": sum(1 for x in held if x[s]),
                "byV3Exit": dict(sorted(Counter(r["trade"]["exitReason"] for r in hit).items())),
                "byPeriod": dict(Counter(period_of(r["trade"]["date"]) for r in hit)),
                "bySide": dict(Counter(r["trade"]["side"] for r in hit)),
                "minutesAfterEntry": _hist([r["signals"][s]["trigger"] - step(r["trade"]["entryTime"])
                                            for r in hit], MINUTE_EDGES),
                "triggerClockHour": dict(sorted(Counter(r["signals"][s]["trigger"] // 60 for r in hit).items())),
                "earliestTrigger": min((hhmm(r["signals"][s]["trigger"]) for r in hit), default=None),
                "minutesBeforeV3Exit": _hist([r["signals"][s]["minutesEarlier"] for r in hit], MINUTE_EDGES),
                "sameStepAsV3ExitOnly": sum(1 for a in av if a["sameStepAsV3Exit"]),
                "conditionNeverBeforeExit": sum(1 for a in av if a["firstCondition"] is None)}
        bt = [r for r in res if r["diagnostics"]["firstBrokenToward"] is not None]

        def rel(key):
            cnt = Counter()
            for r in bt:
                other = r["diagnostics"][key]
                b = r["diagnostics"]["firstBrokenToward"]
                cnt["no " + key if other is None else "before" if b < other else "same" if b == other else "after"] += 1
            return dict(cnt)
        cell["brokenToward"] = {
            "heldStepsWithState": sum(1 for x in held if x["brokenToward"] is not None),
            "firstStateAvailable": _hist([next((x["t"] for x in r["rows"] if x["brokenToward"] is not None),
                                               step(r["trade"]["entryTime"])) - step(r["trade"]["entryTime"])
                                          for r in res if any(x["brokenToward"] is not None for x in r["rows"])],
                                         MINUTE_EDGES),
            "tradesWithBrokenToward": len(bt), "vsFirstThesisInvalidated": rel("firstThesisInvalidated"),
            "vsFirstWorseningLoss": rel("firstWorseningLoss")}
        out[c] = cell
    keys = {c: {s: {(r["trade"]["date"], r["trade"]["entryTime"]) for r in res if r["signals"][s]["trigger"]}
                for s in SIGNALS} for c, res in results_by_cell.items()}
    out["overlap"] = {s: {"allCells": len(set.intersection(*(keys[c][s] for c in keys))),
                          "anyCell": len(set.union(*(keys[c][s] for c in keys)))} for s in SIGNALS}
    return out


# ---------------------------------------------------------------- inputs and provenance (design 12a)

SCRIPTS_DIR = Path(__file__).resolve().parent
REPO = SCRIPTS_DIR.parent
DESIGN = REPO / "strategies" / "odte-spx-credit-spread" / "research" / "M016-conditional-early-exit.md"


def _rel(path):
    return Path(path).resolve().relative_to(REPO).as_posix()


def code_binding():
    """Design document and every project script the run loads (this script and every helper reachable through
    module references), repo-relative and sorted, with full SHA-256."""
    roots = [v for v in globals().values() if isinstance(v, types.ModuleType)]
    files = m15.project_script_files(roots) | {Path(__file__).resolve()}
    return {"design": {"path": _rel(DESIGN), "sha256": m12.sha256(DESIGN) if DESIGN.exists() else None},
            "scripts": [{"path": _rel(f), "sha256": m12.sha256(f)} for f in sorted(files, key=_rel)]}


def environment():
    return {"python": platform.python_version(), "numpy": np.__version__}


def require_same_code(start):
    if code_binding() != start:
        raise ValueError("the design or a script changed, or another script was loaded, during the run: stops")


def run_file(runs_dir, cell):
    return Path(runs_dir, f"{RUNS[cell]}.json")


def check_runs(runs):
    """The four v3 runs: ids, completed, sealed, scenarios, one pricing hash, identical entries, 111 / 34 in the
    base cell and a trace only there."""
    out = []
    hashes = set()
    for c in CELLS:
        r = runs[c]
        if r.get("runId") != RUNS[c]:
            out.append(f"{c}: runId {r.get('runId')} is not {RUNS[c]}")
        if r.get("status") != "COMPLETED":
            out.append(f"{c}: status {r.get('status')}")
        out += m11._seal_problems(c, r)
        a = (r.get("manifest") or {}).get("assumptions") or {}
        sc = a.get("priceScenario")
        got = None if sc is None else (sc.get("entryMultiplier"), sc.get("markMultiplier"))
        if got != CELL_SCENARIOS[c]:
            out.append(f"{c}: price scenario {got} is not {CELL_SCENARIOS[c]}")
        hashes.add(a.get("pricingHash"))
    if len(hashes) != 1 or None in hashes:
        out.append(f"pricing hashes differ across the runs: {sorted(map(str, hashes))}")
    out += m11.entry_identity_problems(runs)
    base = runs[BASE]["details"]
    if len(base.get("trades") or []) != EXPECTED_TRADES:
        out.append(f"base cell: {len(base.get('trades') or [])} trades, not {EXPECTED_TRADES}")
    elif sum(1 for t in base["trades"] if t["exitReason"] == "STOP_LOSS") != EXPECTED_STOPS:
        out.append(f"base cell: stops differ from {EXPECTED_STOPS}")
    if not base.get("trace"):
        out.append("base cell: no trace")
    return out


def valid_days(run):
    errors = {x.get("date") for x in (run.get("details") or {}).get("dataErrors") or []}
    return sorted(set(run.get("dataDates") or []) - errors)


def trace_by_date(run):
    out = {}
    for row in run["details"]["trace"]:
        out.setdefault(row["date"], {})[step(row["time"])] = row
    return out


def base_exit_minute(trade):
    return step(trade["exitTime"])


def probe_requests(trades):
    """For every trade: the entry step and every step to 16:00, held strikes, no scenario."""
    out = []
    for t in trades:
        t0 = step(t["entryTime"])
        for m in [t0] + held_steps(t0):
            out.append({"id": probe_id(t["date"], m), "date": t["date"], "time": hhmm(m), "side": t["side"],
                        "shortStrike": t["shortStrike"], "longStrike": t["longStrike"]})
    return out


def java_probe(java, jar, config, raw_dir, workdir):
    """price-spreads with --max-gap 0 and --to 2026-11-24; requests and results are written create-only."""
    def run(requests):
        req, out = Path(workdir, "m016-probe-requests.json"), Path(workdir, "m016-probe-results.json")
        m11._write_new(req, json.dumps(requests, indent=1) + "\n")
        data_dir, dataset = Path(raw_dir).parent, Path(raw_dir).name
        require(m12._read_json(config).get("dataset") == dataset, f"the config's dataset is not {dataset}")
        proc = subprocess.run([java, "-jar", str(jar), "price-spreads", "--config", str(config), "--data-dir",
                               str(data_dir), "--to", LAST_OPEN, "--requests", str(req), "--out", str(out),
                               "--max-gap", str(PROBE_MAX_GAP)], capture_output=True, text=True)
        if proc.returncode != 0:
            raise RuntimeError(f"price-spreads exit {proc.returncode}: {proc.stderr.strip()[:500]}")
        return m12._read_json(out), {"requests": {"path": str(req), "sha256": m12.sha256(req)},
                                     "results": {"path": str(out), "sha256": m12.sha256(out)}}
    return run


def load_context(raw_dir, base_trades, trace):
    """Per date: M015's day (guarded), the OR records and the day's last valid candle."""
    out = {}
    for d in sorted({t["date"] for t in base_trades}):
        day = m15.load_day(raw_dir, d)
        records = m15.replay(day) if day.get("status") == "ok" else []
        bars = day.get("bars") or {}
        last = max(bars) if bars else None
        out[d] = {"records": records, "lastBar": None if last is None else (last, float(bars[last].c)),
                  "trace": trace.get(d, {})}
    return out


def inputs_record(runs_dir, cfg_paths):
    files = {c: {"runId": RUNS[c], "sha256": m12.sha256(run_file(runs_dir, c))} for c in CELLS}
    configs = {c: {"path": p, "sha256": m12.sha256(REPO / p)} for c, p in cfg_paths.items()}
    return {"runs": files, "configs": configs,
            "pricingConfig": {"path": PRICING_CONFIG, "sha256": m12.sha256(REPO / PRICING_CONFIG)}}


def config_problems(base, cells):
    """Each cell config equals v3's except for priceScenario and trace (design 7.1)."""
    def strip(c):
        c = json.loads(json.dumps(c))
        for k in ("priceScenario", "trace"):
            c.get("settings", {}).pop(k, None)
        c.pop("version", None)
        return c
    out = [f"{c}: config differs from v3 beyond priceScenario and trace" for c, cfg in cells.items()
           if strip(cfg) != strip(base)]
    for c, cfg in cells.items():
        sc = cfg.get("settings", {}).get("priceScenario")
        got = None if sc is None else (sc.get("entryMultiplier"), sc.get("markMultiplier"))
        if got != CELL_SCENARIOS[c]:
            out.append(f"{c}: config scenario {got} is not {CELL_SCENARIOS[c]}")
    return out


def start(require_clean):
    """Provenance check and code binding, before anything is read."""
    prov = m12.provenance()
    m12.check_provenance(prov, require_clean)
    return prov, code_binding()


def pin_problems(record, pinned=None):
    """The run files, configs and pricing configuration must have the SHA-256 fixed in PINNED."""
    pinned = PINNED if pinned is None else pinned
    out = [f"run {c}: sha256 {v['sha256']} is not the pinned {pinned['runs'][c]}"
           for c, v in record["runs"].items() if v["sha256"] != pinned["runs"][c]]
    out += [f"config {c}: sha256 {v['sha256']} is not the pinned {pinned['configs'][c]}"
            for c, v in record["configs"].items() if v["sha256"] != pinned["configs"][c]]
    if record["pricingConfig"]["sha256"] != pinned["pricingConfig"]:
        out.append(f"pricing config: sha256 {record['pricingConfig']['sha256']} is not the pinned one")
    return out


def check_pins(runs_dir):
    problems = pin_problems(inputs_record(runs_dir, CELL_CONFIGS))
    if problems:
        raise ValueError("inputs differ from the pinned manifest: " + "; ".join(problems))


def prepare(runs_dir, raw_dir, prov, code, probe_results):
    """After the provenance check: the pinned inputs, then the runs, configs, raw days and probe results."""
    check_pins(runs_dir)
    runs = {c: m12._read_json(run_file(runs_dir, c)) for c in CELLS}
    problems = check_runs(runs)
    cfgs = {c: m12._read_json(REPO / CELL_CONFIGS[c]) for c in CELLS}
    problems += config_problems(cfgs[BASE], cfgs)
    if problems:
        raise ValueError("run checks failed: " + "; ".join(problems[:10]))
    cfg = cfgs[BASE]
    items = {s: side_items(cfg, s) for s in ("CALL", "PUT")}
    base_trades = runs[BASE]["details"]["trades"]
    trace = trace_by_date(runs[BASE])
    ctxs = load_context(raw_dir, base_trades, trace)
    m15.check_read_dates()
    return {"prov": prov, "code": code, "runs": runs, "cfg": cfg, "items": items, "trace": trace, "ctx": ctxs,
            "probe": probe_results}


def analyse(p, entry_check=True):
    """Every trade in every cell; the entry identity check first."""
    cfg, items, probe = p["cfg"], p["items"], {r["id"]: r for r in p["probe"]}
    base_trades = p["runs"][BASE]["details"]["trades"]
    problems = []
    if entry_check:
        for t in base_trades:
            problems += entry_identity(t, p["ctx"][t["date"]]["trace"][step(t["entryTime"])], items[t["side"]])
        if problems:
            raise ValueError("entry identity check failed: " + "; ".join(problems[:10]))
    out = {}
    for c in CELLS:
        st = exit_settings(cfg, CELL_SCENARIOS[c])
        res = []
        for bt, t in zip(base_trades, p["runs"][c]["details"]["trades"]):
            day = p["ctx"][t["date"]]
            path = raw_path(bt, day["trace"], probe, base_exit_minute(bt), st["width"])
            ctx = {"trace": day["trace"], "path": path, "items": items[t["side"]], "lastBar": day["lastBar"],
                   "bt": broken_toward(day["records"], t["side"])}
            res.append(analyze_trade(bt, ctx, CELL_SCENARIOS[c], st))
        out[c] = res
    return out


def parity(p, results):
    """P1 for every base trade, P2 for every cell's trade."""
    probe = {r["id"]: r for r in p["probe"]}
    width = float(p["cfg"]["settings"]["width"])
    base_trades = p["runs"][BASE]["details"]["trades"]
    p1 = [x for t in base_trades for x in p1_problems(t, p["ctx"][t["date"]]["trace"], probe,
                                                       base_exit_minute(t), width)]
    p1s = {c: [x for r, a in zip(results[c], p["runs"][c]["details"]["trades"])
               for x in p1_scenario_problems(a, r, exit_settings(p["cfg"], CELL_SCENARIOS[c]))] for c in CELLS}
    p2 = {c: [x for r, a in zip(results[c], p["runs"][c]["details"]["trades"]) for x in p2_problems(a, r["trade"])]
          for c in CELLS}
    return {"P1": p1, "P1scenario": p1s, "P2": p2,
            "ok": not p1 and not any(p1s.values()) and not any(p2.values())}


def _record(p, runs_dir, extra):
    return {"commit": p["prov"].get("commit"), "clean": p["prov"].get("clean"), "autocrlf": p["prov"].get("autocrlf"),
            "design": p["code"]["design"], "scripts": p["code"]["scripts"],
            "inputs": inputs_record(runs_dir, CELL_CONFIGS),
            "pricingHash": (p["runs"][BASE]["manifest"].get("assumptions") or {}).get("pricingHash"),
            "rawData": m15._raw_binding(), "environment": environment(), **extra}


def _require_prior(prior_path, p, runs_dir, require_clean, what):
    prior = m12._read_json(prior_path)
    rec = prior.get("provenanceRecord") or {}
    if require_clean and not (prior.get("provenance") or {}).get("ok"):
        raise ValueError(f"the {what} report's provenance was not confirmed")
    if prior.get("code") != p["code"]:
        raise ValueError(f"the design or a script differs from the {what} run: stops")
    if rec.get("inputs") != inputs_record(runs_dir, CELL_CONFIGS):
        raise ValueError(f"the runs or configs differ from the {what} run: stops")
    return prior, rec


def _probe_from(path, rec):
    sha = m12.sha256(path)
    if sha != ((rec.get("probe") or {}).get("results") or {}).get("sha256"):
        raise ValueError("the probe results differ from the parity run's: stops")
    return m12._read_json(path)


def run_parity(runs_dir, raw_dir, java, jar, workdir, prefix, require_clean=True, probe=None):
    """Phase 2a: P1 and P2. Every provenance check runs before any data is read."""
    prov, code = start(require_clean)
    check_pins(runs_dir)
    base = m12._read_json(run_file(runs_dir, BASE))
    require(base.get("runId") == RUNS[BASE], f"expected the base run {RUNS[BASE]}")
    probe = probe or java_probe(java, jar, REPO / CELL_CONFIGS[BASE], raw_dir, workdir)
    results, probe_files = probe(probe_requests(base["details"]["trades"]))
    p = prepare(runs_dir, raw_dir, prov, code, results)
    res = analyse(p)
    par = parity(p, res)
    jar_sha = m12.sha256(jar) if jar and Path(jar).exists() else None
    out = {"provenance": p["prov"], "code": p["code"],
           "provenanceRecord": _record(p, runs_dir, {"probe": probe_files, "jar": {"sha256": jar_sha}}),
           "parity": par}
    require_same_code(p["code"])
    m12.write_outputs(prefix, out, render_parity)
    return out


def run_coverage(runs_dir, raw_dir, parity_path, probe_path, prefix, require_clean=True):
    """Phase 2b: outcome-free coverage; needs a passed parity report from the same code and inputs."""
    prov, code = start(require_clean)
    prior, rec = _require_prior(parity_path, {"code": code}, runs_dir, require_clean, "parity")
    if not (prior.get("parity") or {}).get("ok"):
        raise ValueError("parity did not pass: coverage stops")
    p = prepare(runs_dir, raw_dir, prov, code, _probe_from(probe_path, rec))
    res = analyse(p)
    bad = [x for c in CELLS for x in consistency_problems(res[c])]
    if bad:
        raise ValueError("logic consistency failed: coverage stops: " + "; ".join(bad[:10]))
    out = {"provenance": p["prov"], "code": p["code"],
           "provenanceRecord": _record(p, runs_dir, {"probe": rec.get("probe"), "jar": rec.get("jar"),
                                                     "parity": {"sha256": m12.sha256(parity_path)}}),
           "coverage": coverage_counts(res)}
    require_same_code(p["code"])
    m12.write_outputs(prefix, out, render_coverage)
    return out


def run_score(runs_dir, raw_dir, coverage_path, probe_path, prefix, require_clean=True):
    """Phase 3: one scoring; needs the coverage report from the same code and inputs."""
    prov, code = start(require_clean)
    _, rec = _require_prior(coverage_path, {"code": code}, runs_dir, require_clean, "coverage")
    p = prepare(runs_dir, raw_dir, prov, code, _probe_from(probe_path, rec))
    res = analyse(p)
    par = parity(p, res)
    if not par["ok"]:
        raise ValueError("parity no longer holds: scoring stops")
    bad = [x for c in CELLS for x in consistency_problems(res[c])]
    if bad:
        raise ValueError("logic consistency failed: " + "; ".join(bad[:10]))
    days = {c: valid_days(p["runs"][c]) for c in CELLS}
    m_ = measures(res, days)
    reduced = [(c, s) for c in CELLS for s in SIGNALS
               if m_["cells"][c]["signals"][s]["periods"]["combined"]["winners"]["stillProfitableReduced"]]
    if reduced:
        raise ValueError(f"an early exit left a v3 winner profitable ({reduced}): the signal and the exit P&L disagree")
    out = {"provenance": p["prov"], "code": p["code"],
           "provenanceRecord": _record(p, runs_dir, {"probe": rec.get("probe"), "jar": rec.get("jar"),
                                                     "coverage": {"sha256": m12.sha256(coverage_path)}}),
           "measures": m_,
           "worstTrades": {c: worst_trade_report(res[c]) for c in CELLS},
           "trades": {c: [trade_summary(r) for r in res[c]] for c in CELLS}}
    require_same_code(p["code"])
    m12.write_outputs(prefix, out, render_score)
    return out


def trade_summary(r):
    t = r["trade"]
    return {"date": t["date"], "side": t["side"], "entryTime": t["entryTime"], "entryScore": r["entry"]["score"],
            "v3": {"exit": hhmm(t["exitTime"]), "reason": t["exitReason"], "netPnl": t["netPnl"]},
            "diagnostics": {k: (v if k == "persistence" or v is None else hhmm(v))
                            for k, v in r["diagnostics"].items()},
            "signals": {s: (None if g["trigger"] is None else
                            {k: (hhmm(v) if k == "trigger" else v) for k, v in g.items() if k != "trade"})
                        for s, g in r["signals"].items()}}


# ---------------------------------------------------------------- rendering

def _f(x, digits=2):
    return "-" if x is None else f"{x:.{digits}f}"


def _prov_lines(rep):
    rec = rep["provenanceRecord"]
    return [f"- Commit `{rec['commit']}`; clean {rec['clean']}; core.autocrlf `{rec['autocrlf']}`.",
            f"- Design: `{rec['design']['path']}` sha256 `{rec['design']['sha256']}`.",
            f"- Scripts ({len(rec['scripts'])}):", *[f"  - `{x['path']}` sha256 `{x['sha256']}`" for x in rec["scripts"]],
            f"- Runs: {rec['inputs']['runs']}.", f"- Configs: {rec['inputs']['configs']}.",
            f"- Pricing config: {rec['inputs']['pricingConfig']}; run pricingHash `{rec['pricingHash']}`.",
            f"- Raw data: {len(rec['rawData']['files'])} files, overall `{rec['rawData']['overall']}`.",
            f"- Probe: {rec.get('probe')}; JAR: {rec.get('jar')}; environment: {rec['environment']}.", ""]


def render_parity(rep):
    par = rep["parity"]
    lines = ["# M016 parity (P1 probe vs base trace; P2 replay vs every cell's trades)", "", *_prov_lines(rep),
             f"**Result: {'PASSED' if par['ok'] else 'FAILED'}.**", "",
             "A pass shows that the prices that can be checked (the base trace's marks, the entry prices) and every "
             "cell's original exits are reproduced. The three other cells have no trace of their own, so their "
             "intermediate marks are not independently verified step by step: a known limit of the reconstruction.",
             "", f"- P1 problems: {len(par['P1'])}",
             *[f"  - {x}" for x in par["P1"][:50]]]
    for c, xs in par.get("P1scenario", {}).items():
        lines += [f"- P1 scenario {c} (entry fill and exit-step mark rebuilt from the raw price): {len(xs)} problems",
                  *[f"  - {x}" for x in xs[:50]]]
    for c, xs in par["P2"].items():
        lines += [f"- P2 {c}: {len(xs)} problems", *[f"  - {x}" for x in xs[:50]]]
    return "\n".join(lines) + "\n"


def render_coverage(rep):
    cov = rep["coverage"]
    lines = ["# M016 Phase 2 coverage", "",
             "No counterfactual P&L, estimated P&L value, loss reduction, profit sacrifice, drawdown, worst-k change, "
             "classification or joint-value reading is computed here.", "", *_prov_lines(rep), "## 1. Data", ""]
    for c in CELLS:
        d = cov[c]["data"]
        lines += [f"### {c}", "", f"- Trades {cov[c]['trades']}; held steps {d['heldSteps']} "
                  f"({d['heldStepsBefore1545']} before 15:45); valid marks {d['validMarks']} {d['markSources']}; "
                  f"no mark {d['noMarkReasons']}.",
                  f"- Trace steps before 15:45: {d['traceStepsBefore1545']}; thesis {d['thesis']}; INVALIDATED steps "
                  f"{d['invalidatedSteps']} on {d['invalidatedTrades']} trades; worsening steps {d['worseningSteps']} on "
                  f"{d['worseningTrades']} trades; loss steps blocked by an UNKNOWN thesis {d['thesisUnknownBlocked']}.",
                  f"- UNKNOWN sources (item: source, steps): {d['unknownSources']}.",
                  f"- Trace facts present before 15:45: {d['traceFactsBefore1545']}; spx available {d['spxAvailable']}; "
                  f"path direction {d['pathDirection']}; OR state available {d['orStateAvailable']}.", ""]
    lines += ["## 2-3. Signals and early-exit availability", "",
              "| cell | signal | trades | trigger steps | by v3 exit | by period | by side | minutes after entry | "
              "clock hour | earliest | minutes before v3 exit | same step as v3 exit only | no condition before exit |",
              "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for c in CELLS:
        for s_, g in cov[c]["signals"].items():
            lines.append(f"| {c} | {s_} | {g['trades']} | {g['triggerSteps']} | {g['byV3Exit']} | {g['byPeriod']} | "
                         f"{g['bySide']} | {g['minutesAfterEntry']} | {g['triggerClockHour']} | {g['earliestTrigger']} | "
                         f"{g['minutesBeforeV3Exit']} | {g['sameStepAsV3ExitOnly']} | {g['conditionNeverBeforeExit']} |")
    lines += ["", f"Overlap of triggered trades across the four cells: {cov['overlap']}.", "",
              "## 3b. v3 stop timing", ""]
    lines += [f"- {c}: {cov[c]['stopTiming']}" for c in CELLS]
    lines += ["", "## 4. BROKEN-TOWARD", ""] + [f"- {c}: {cov[c]['brokenToward']}" for c in CELLS]
    lines += ["", "## Logic consistency", ""] + [f"- {c}: {len(cov[c]['consistency'])} problems "
                                                 f"{cov[c]['consistency'][:10]}" for c in CELLS]
    return "\n".join(lines) + "\n"


def render_score(rep):
    m = rep["measures"]
    lines = ["# M016 scoring", "", *_prov_lines(rep), "## Classification", "",
             f"- A: {m['classification']['A']}; B: {m['classification']['B']}; C: {m['classification']['C']}.",
             f"- Joint value (read after C's classification): {m['jointValue']}.", "",
             "| cell | signal | period | mean paired diff | 95 % interval | net | max loss | avg loss | worst 5 | "
             "worst 10 | max DD | winner early-exit rate | net improvement |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for c, cell in m["cells"].items():
        for s, g in cell["signals"].items():
            for p, v in g["periods"].items():
                pr, tl = v["paired"], v["tail"]
                ci = pr["ci"]
                lines.append(f"| {c} | {s} | {p} | {_f(pr['mean'])} | "
                             f"{'-' if ci is None else f'{ci[0]:.2f}..{ci[1]:.2f}'} | {_f(tl['netPnl'])} | "
                             f"{_f(tl['maxLoss'])} | {_f(tl['avgLoss'])} | {_f(tl['worst5'])} | {_f(tl['worst10'])} | "
                             f"{_f(tl['maxDrawdown'])} | {_f(v['winners']['rate'], 3)} | "
                             f"{_f(v['benefitCost']['all']['net'])} |")
    return "\n".join(lines) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("parity")
    for k in ("--runs-dir", "--raw-dir", "--java", "--jar", "--workdir", "--prefix"):
        a.add_argument(k, required=True)
    a = sub.add_parser("coverage")
    for k in ("--runs-dir", "--raw-dir", "--parity", "--probe-results", "--prefix"):
        a.add_argument(k, required=True)
    a = sub.add_parser("score")
    for k in ("--runs-dir", "--raw-dir", "--coverage", "--probe-results", "--prefix"):
        a.add_argument(k, required=True)
    args = ap.parse_args(argv)
    if args.cmd == "parity":
        run_parity(args.runs_dir, args.raw_dir, args.java, args.jar, args.workdir, args.prefix)
    elif args.cmd == "coverage":
        run_coverage(args.runs_dir, args.raw_dir, args.parity, args.probe_results, args.prefix)
    else:
        run_score(args.runs_dir, args.raw_dir, args.coverage, args.probe_results, args.prefix)


if __name__ == "__main__":
    main(sys.argv[1:])
