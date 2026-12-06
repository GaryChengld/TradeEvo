"""M018: 14:00 Entry Cutoff (exploratory; opened data only; Remove-only counterfactual).

Design: strategies/odte-spx-credit-spread/research/M018-entry-cutoff-1400.md (revision 1).

  candidate   v3 with entryEnd = 13:55: every trade entered before 14:00 is kept unchanged, every trade entered at or
              after 14:00 is removed and its day becomes NO_TRADE (design 4). Offline: the engine replays each day on
              its own, one entry per day, and entryEnd only gates an OPEN (design 4.2).
  coverage    outcome-free: the research logic sees only an allowlisted projection of each trade (date, side, entry
              time, strikes) and non-economic run and configuration fields (design 5).
  scoring     per cell and period: v3 and the candidate on all valid days, paired daily differences, the removed
              trades' contribution, credit, cost, time, distance and the trade record's path fields, R1-R7 (design 6,
              7). Needs the approved coverage record, named by its SHA-256.

Subcommands:
  coverage  --runs-dir DIR --prefix OUT
  score     --runs-dir DIR --coverage COVERAGE.json --coverage-sha256 HEX --prefix OUT
"""

import argparse
import copy
import hashlib
import importlib.util
import json
import math
import statistics
import sys
import types
from collections import Counter
from collections.abc import Mapping
from pathlib import Path


def _load(name, filename):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(filename))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


m17 = _load("m017_late_session_risk", "m017-late-session-risk.py")
m16 = m17.m16
m15 = m17.m15
m12 = m17.m12
m11 = m17.m11
m11x = m17.m11x

CELLS = m16.CELLS                        # ("1-1", "0.6-0.6", "0.6-1.0", "1.0-0.6")
BASE = m16.BASE
RUNS = m16.RUNS
CELL_SCENARIOS = m16.CELL_SCENARIOS
CELL_CONFIGS = m16.CELL_CONFIGS
PRICING_CONFIG = m16.PRICING_CONFIG
PERIOD_NAMES = ("development", "reference", "combined")
PERIODS_SPLIT = ("development", "reference")

SCRIPTS_DIR = Path(__file__).resolve().parent
REPO = SCRIPTS_DIR.parent
DESIGN = REPO / "strategies" / "odte-spx-credit-spread" / "research" / "M018-entry-cutoff-1400.md"

# Design 2 and 4: v3's settings the mechanism relies on (checked against every cell's configuration).
V3_STRATEGY_CLASS = "com.tradeevo.strategies.odtespx.OdteSpxCreditSpreadStrategy"
V3_ENTRY_START, V3_ENTRY_END, STEP_MINUTES = 10 * 60, 15 * 60, 5
EXIT_BY = 15 * 60 + 45
FILLS_ROUND_TRIP = 4                     # BacktestReplay.FILLS_ROUND_TRIP
CUTOFF = 14 * 60                         # M18-Q2: entry time >= 14:00:00 is REMOVED
LAST_ENTRY = CUTOFF - STEP_MINUTES       # 13:55, the last entry evaluation
EXPIRATION = m17.EXPIRATION              # 16:00, checked against the pricing configuration by M017's loader
EM_DENOM = m16.EM_DENOM                  # 252 x 390
EXPECTED_TRADES, EXPECTED_DAYS = 111, 146
C6_NUM, C6_DEN = 4, 5                    # M18-Q4: retained / v3 >= 80 %, compared in integers
MIN_CELLS_AGREE = 3                      # M18-Q5
DD_TOL = 1e-9                            # USD; max drawdown comparison (R5)
EM_AGREE_REL = 1e-6                      # entry EM against M017's remaining EM at entry (descriptive check)
NEAR_STRIKE_EM = 0.5                     # A021's C8 distance, used descriptively only
CREDIT_TOL = 1e-9                        # option points; the recorded fill against the engine's credit formula
# M18-Q11 (decided 2026-12-05, before any real data was read): R7 is descriptive only and never enters the
# classification, which uses R2-R6.
R7_ROLE = "descriptive"
FORMAL_CRITERIA = ("R2", "R3", "R4", "R5", "R6")
COST_BASIS = ("uniform assumed round trip: 2 x slippage x 100 + 4 x commission (engine fill counts), USD per spread; "
              "not the fee actually charged on a settled close; descriptive, never deducted from net P&L again")

RETAINED, REMOVED = "RETAINED", "REMOVED"
COMPLETE, STOPPED = "COMPLETE", "STOPPED_AT_COVERAGE"
ADVANTAGE, MIXED, NO_ADVANTAGE = "ADVANTAGE", "MIXED", "NO ADVANTAGE"
UNKNOWN = "UNKNOWN"

PINNED = {"runs": dict(m16.PINNED["runs"]), "configs": dict(m16.PINNED["configs"]),
          "pricingConfig": m16.PINNED["pricingConfig"]}


class InputError(ValueError):
    """An invalid or inconsistent input: a controlled stop with an explicit reason."""


def require(condition, what):
    if not condition:
        raise InputError(what)


def hhmm(minute):
    return f"{minute // 60:02d}:{minute % 60:02d}"


def finite(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


# ---------------------------------------------------------------- outcome-free projection (design 5)

ALLOWED_TRADE_FIELDS = ("date", "side", "entryTime", "shortStrike", "longStrike")


class ForbiddenFieldError(Exception):
    """Coverage logic touched a field outside the allowlist. Deliberately not a KeyError, so that Mapping.get and
    `in` cannot swallow it."""


class OutcomeFreeTrade(Mapping):
    """An allowlisted, read-only view of one trade. Any other key raises ForbiddenFieldError."""

    __slots__ = ("_d",)

    def __init__(self, raw):
        require(isinstance(raw, dict), "a trade record is not an object")
        missing = [k for k in ALLOWED_TRADE_FIELDS if k not in raw]
        require(not missing, f"a trade record lacks {missing}")
        object.__setattr__(self, "_d", {k: raw[k] for k in ALLOWED_TRADE_FIELDS})

    def __setattr__(self, name, value):
        raise AttributeError("OutcomeFreeTrade is read-only")

    def __getitem__(self, key):
        if key not in ALLOWED_TRADE_FIELDS:
            raise ForbiddenFieldError(f"coverage may not access the trade field {key!r}")
        return self._d[key]

    def __contains__(self, key):
        return key in ALLOWED_TRADE_FIELDS

    def __iter__(self):
        return iter(ALLOWED_TRADE_FIELDS)

    def __len__(self):
        return len(ALLOWED_TRADE_FIELDS)


DATED_LISTS = ("trades", "trace", "days", "dataErrors")     # what m11._seal_problems reads (dates only)


def _dates_only(items):
    require(items is None or isinstance(items, list), "a dated list of the run is not a list")
    out = []
    for x in items or []:
        require(isinstance(x, Mapping), "an entry of a dated list of the run is not an object")
        out.append({"date": x.get("date")})
    return out


def run_metadata(run):
    """The outcome-free run metadata projection: exactly the fields m11._seal_problems and m16.valid_days read
    (the run's date lists and the date of every entry of its dated lists), nothing else. The shared helpers are
    called on this projection, never on the raw run."""
    det, man = run.get("details") or {}, run.get("manifest") or {}
    require(isinstance(det, Mapping) and isinstance(man, Mapping), "the run's details or manifest is not an object")
    return {"dataDates": list(run.get("dataDates") or []),
            "manifest": {"missingDates": list(man.get("missingDates") or []),
                         "closedDates": list(man.get("closedDates") or [])},
            "details": {k: _dates_only(det.get(k)) for k in DATED_LISTS}}


def outcome_free_view(cell, run):
    """Everything coverage may use from one run: non-economic run fields, the seal check and valid days computed on
    the metadata projection, and the trade projections. The raw run is not kept."""
    require(isinstance(run, dict), f"{cell}: the run is not an object")
    det, man = run.get("details") or {}, run.get("manifest") or {}
    a = man.get("assumptions") or {}
    sc = a.get("priceScenario")
    trades = det.get("trades")
    require(isinstance(trades, list), f"{cell}: the run has no trade list")
    meta = run_metadata(run)
    return {"runId": run.get("runId"), "status": run.get("status"),
            "scenario": None if sc is None else (sc.get("entryMultiplier"), sc.get("markMultiplier")),
            "pricingHash": a.get("pricingHash"), "sealProblems": m11._seal_problems(cell, meta),
            "validDays": m16.valid_days(meta), "trades": [OutcomeFreeTrade(t) for t in trades]}


# ---------------------------------------------------------------- entry time and groups (design 3, 4)

def entry_minute(text):
    """Minute of the day of a market-time HH:MM[:SS] text on the 5-minute grid inside v3's window; anything else
    stops. No time zone is involved: the text is the engine's market time."""
    require(isinstance(text, str), f"entry time {text!r} is not a text")
    try:
        minute = m12.step_of(text)
    except ValueError as e:
        raise InputError(f"entry time {text!r} is not on the 5-minute evaluation grid") from e
    require(V3_ENTRY_START <= minute <= V3_ENTRY_END and (minute - V3_ENTRY_START) % STEP_MINUTES == 0,
            f"entry time {text!r} is outside v3's entry window 10:00-15:00")
    return minute


def group_of(trade):
    return REMOVED if entry_minute(trade["entryTime"]) >= CUTOFF else RETAINED


def identity_key(trade):
    return tuple(trade[k] for k in ALLOWED_TRADE_FIELDS)


def split(trades):
    """(retained, removed), both in the original order; every trade is in exactly one."""
    retained, removed = [], []
    for t in trades:
        (removed if group_of(t) == REMOVED else retained).append(t)
    require(len(retained) + len(removed) == len(trades), "the groups do not partition the trades")
    return retained, removed


def c6(retained, total):
    """M18-Q4: retained / v3 >= 80 %, in integers. Also the smallest allowed retained count and largest removal."""
    min_retained = -(-C6_NUM * total // C6_DEN)
    return {"retained": retained, "total": total, "minRetained": min_retained,
            "maxRemoved": total - min_retained, "pass": C6_DEN * retained >= C6_NUM * total}


# ---------------------------------------------------------------- mechanism and identity checks (design 4.2, 5)

def config_mechanism_problems(cfgs):
    """Each cell configuration is v3's (beyond priceScenario and trace) with the settings the mechanism needs."""
    out = list(m16.config_problems(cfgs[BASE], cfgs))
    for c, cfg in cfgs.items():
        s = cfg.get("settings") or {}
        if cfg.get("strategyClass") != V3_STRATEGY_CLASS:
            out.append(f"{c}: strategyClass {cfg.get('strategyClass')!r} is not v3's (an open filter could exist)")
        for key, want in (("entryStart", "10:00"), ("entryEnd", "15:00"), ("exitBy", "15:45")):
            if s.get(key) != want:
                out.append(f"{c}: {key} {s.get(key)!r} is not {want}")
        if s.get("maxEntriesPerDay") != 1:
            out.append(f"{c}: maxEntriesPerDay {s.get('maxEntriesPerDay')!r} is not 1")
        if s.get("stepMinutes", STEP_MINUTES) != STEP_MINUTES:
            out.append(f"{c}: stepMinutes {s.get('stepMinutes')!r} is not 5")
        conf = s.get("entryConfirmationSteps")
        if conf is not None and conf > 1:
            out.append(f"{c}: entryConfirmationSteps {conf} carries state across steps")
    if cfgs[BASE].get("version") != 3:
        out.append(f"{BASE}: version {cfgs[BASE].get('version')!r} is not 3")
    return out


def view_problems(views):
    """Design 4.2 / review item 2: run fields, one trade per valid day, the grid, identity across the cells."""
    out = []
    hashes = set()
    for c in CELLS:
        v = views[c]
        if v["runId"] != RUNS[c]:
            out.append(f"{c}: runId {v['runId']} is not {RUNS[c]}")
        if v["status"] != "COMPLETED":
            out.append(f"{c}: status {v['status']}")
        out += v["sealProblems"]
        if v["scenario"] != CELL_SCENARIOS[c]:
            out.append(f"{c}: price scenario {v['scenario']} is not {CELL_SCENARIOS[c]}")
        hashes.add(v["pricingHash"])
        if len(v["trades"]) != EXPECTED_TRADES:
            out.append(f"{c}: {len(v['trades'])} trades, not {EXPECTED_TRADES}")
        if len(v["validDays"]) != EXPECTED_DAYS:
            out.append(f"{c}: {len(v['validDays'])} valid days, not {EXPECTED_DAYS}")
        days = set(v["validDays"])
        per_day = Counter(t["date"] for t in v["trades"])
        out += [f"{c}: {n} trades on {d} (at most one per day)" for d, n in sorted(per_day.items()) if n > 1]
        out += [f"{c}: a trade on {d}, not a valid day" for d in sorted(set(per_day) - days)]
        dates = [t["date"] for t in v["trades"]]
        if dates != sorted(dates):
            out.append(f"{c}: trades are not in date order")
        for t in v["trades"]:
            try:
                entry_minute(t["entryTime"])
            except InputError as e:      # M18 Decision 9: the reason and the trade's identity; nothing is repaired
                out.append(f"{c} {t['date']} {t['side']} {t['entryTime']!r} short {t['shortStrike']} "
                           f"long {t['longStrike']}: {e}")
            if t["side"] not in ("CALL", "PUT"):
                out.append(f"{c} {t['date']}: side {t['side']!r} is not CALL or PUT")
            if not (finite(t["shortStrike"]) and finite(t["longStrike"])):
                out.append(f"{c} {t['date']}: strikes are not numbers")
    if len(hashes) != 1 or None in hashes:
        out.append(f"pricing hashes differ across the runs: {sorted(map(str, hashes))}")
    base_days = views[BASE]["validDays"]
    out += [f"{c}: valid days differ from the base cell's" for c in CELLS[1:] if views[c]["validDays"] != base_days]
    base = [identity_key(t) for t in views[BASE]["trades"]]
    out += [f"{c}: trade identities (date, side, entry time, strikes) differ from the base cell's"
            for c in CELLS[1:] if [identity_key(t) for t in views[c]["trades"]] != base]
    return out


# ---------------------------------------------------------------- coverage (phase 2, outcome-free)

def _count_by(trades, key):
    return dict(sorted(Counter(key(t) for t in trades).items()))


def coverage_cell(view):
    trades = view["trades"]
    days = view["validDays"]
    out = {"trades": len(trades), "validDays": len(days), "periods": {}}
    retained, removed = split(trades)
    for p in PERIOD_NAMES:
        tr = [t for t in trades if m11.in_period(t["date"], p)]
        ret = [t for t in retained if m11.in_period(t["date"], p)]
        rem = [t for t in removed if m11.in_period(t["date"], p)]
        out["periods"][p] = {
            "trades": len(tr), "validDays": sum(1 for d in days if m11.in_period(d, p)),
            "retained": len(ret), "removed": len(rem),
            "removedBySide": _count_by(rem, lambda t: t["side"]),
            "retainedBySide": _count_by(ret, lambda t: t["side"]),
            "entryTimes": _count_by(tr, lambda t: hhmm(entry_minute(t["entryTime"]))),
            "removedEntryTimes": _count_by(rem, lambda t: hhmm(entry_minute(t["entryTime"])))}
    out["c6"] = c6(len(retained), len(trades))
    out["removedIdentities"] = [removed_identity(t) for t in removed]
    return out


def removed_identity(t):
    """Outcome-free identity of a REMOVED trade, as recorded by coverage and compared by scoring (R1)."""
    return {k: t[k] for k in ALLOWED_TRADE_FIELDS}


def coverage_report(views, cfg_problems):
    problems = cfg_problems + view_problems(views)
    cells = {}
    for c in CELLS:
        try:
            cells[c] = coverage_cell(views[c])
        except InputError as e:          # already listed by view_problems; the counts of this cell are withheld
            cells[c] = None
            problems.append(f"{c}: counts withheld: {e}")
    same_removed = len({json.dumps(cells[c]["removedIdentities"]) for c in CELLS if cells[c]}) == 1
    if not same_removed:
        problems.append("the removed set differs across the cells")
    base = cells[BASE]
    reasons = list(problems)
    if base is not None and base["periods"]["combined"]["removed"] == 0:
        reasons.append("NO_REMOVED_TRADE: the base cell has no trade entered at or after 14:00")
    status = COMPLETE if not reasons else STOPPED
    return {"status": status, "stopReasons": reasons, "mechanismAndIdentityProblems": problems, "cells": cells,
            "c6FailByConstruction": None if base is None else not base["c6"]["pass"],
            "cutoff": hhmm(CUTOFF), "lastEntryEvaluation": hhmm(LAST_ENTRY)}


# ---------------------------------------------------------------- scoring measures (phase 3; design 6)

def resolved_problems(cell, trades):
    """Trade-record verification at scoring: a finite net P&L and entry <= exit <= 16:00. The record has one date
    (the replayed day) and a time-of-day exit, no separate exit date, so 'same day' is this check plus the engine's
    per-day replay (design 4.2). No imputation."""
    out = []
    for t in trades:
        where = f"{cell} {t.get('date')} {t.get('side')} {t.get('entryTime')}"
        if not finite(t.get("netPnl")):
            out.append(f"{where}: net P&L {t.get('netPnl')!r} is missing or not finite")
        if "exitDate" in t and t["exitDate"] != t.get("date"):
            out.append(f"{where}: exit date {t['exitDate']} is not the entry date")
        try:
            e = entry_minute(t.get("entryTime")) * 60
        except InputError as err:
            out.append(f"{where}: {err}")
            continue
        x = m12.d12._seconds(str(t.get("exitTime")))
        if x is None or not (e <= x <= EXPIRATION * 60):
            out.append(f"{where}: exit {t.get('exitTime')!r} is not between its entry and 16:00")
    return out


def daily(trades, days):
    """Net P&L per valid day in day order; no trade (or a removed trade) is 0."""
    by = {}
    for t in trades:
        require(t["date"] not in by, f"two trades on {t['date']}")
        by[t["date"]] = t["netPnl"]
    require(set(by) <= set(days), "a trade lies outside the valid days")
    return [by.get(d, 0.0) for d in days]


def max_drawdown(series):
    """Largest peak-to-trough fall of the cumulative daily P&L, from 0, in day order."""
    peak = cum = worst = 0.0
    for x in series:
        cum += x
        peak = max(peak, cum)
        worst = max(worst, peak - cum)
    return worst


def metrics(trades, days):
    pnls = [t["netPnl"] for t in trades]
    wins = [p for p in pnls if p > 0]
    losses = [p for p in pnls if p < 0]
    gp, gl = math.fsum(wins), -math.fsum(losses)
    if gl > 0:
        pf, pf_status = gp / gl, "OK"
    elif gp > 0:
        pf, pf_status = None, "NO_LOSSES"
    else:
        pf, pf_status = None, "NO_WINS_OR_LOSSES"
    asc = sorted(pnls)
    holds = [t["holdMinutes"] for t in trades if finite(t.get("holdMinutes"))]
    n = len(pnls)
    return {"trades": n, "validDays": len(days), "wins": len(wins), "losses": len(losses),
            "flat": n - len(wins) - len(losses), "netPnl": math.fsum(pnls), "grossProfit": gp, "grossLoss": gl,
            "winRate": len(wins) / n if n else None, "expectancy": math.fsum(pnls) / n if n else None,
            "avgWin": gp / len(wins) if wins else None, "avgLoss": -gl / len(losses) if losses else None,
            "maxLoss": min(losses) if losses else None, "profitFactor": pf, "profitFactorStatus": pf_status,
            "worst5": math.fsum(asc[:5]), "worst5Trades": min(5, n), "worst10": math.fsum(asc[:10]),
            "worst10Trades": min(10, n), "maxDrawdown": max_drawdown(daily(trades, days)),
            "meanHoldMinutes": math.fsum(holds) / len(holds) if holds else None,
            "tradesPerValidDay": n / len(days) if days else None}


def paired(candidate, v3, days):
    """Candidate - v3 per valid day (removed day: -net; every other day: 0); mean and descriptive interval."""
    diffs = [a - b for a, b in zip(daily(candidate, days), daily(v3, days))]
    mean = math.fsum(diffs) / len(diffs) if diffs else None
    return {"days": len(days), "mean": mean, "sum": math.fsum(diffs),
            "ci": list(m11x.block_bootstrap_ci(diffs)) if diffs else None}


def removed_contribution(removed):
    pnls = [t["netPnl"] for t in removed]
    return {"count": len(pnls), "winners": sum(1 for p in pnls if p > 0), "losers": sum(1 for p in pnls if p < 0),
            "flat": sum(1 for p in pnls if p == 0), "grossProfit": math.fsum(p for p in pnls if p > 0),
            "grossLoss": -math.fsum(p for p in pnls if p < 0), "net": math.fsum(pnls),
            "lossAvoided": -math.fsum(p for p in pnls if p < 0), "profitGivenUp": math.fsum(p for p in pnls if p > 0)}


def _ratio(num, den):
    return num / den if finite(num) and finite(den) and den > 0 else None


def scenario_gross_credit(entry_price, width, scenario):
    """The engine's entry credit before slippage for a model price (BacktestReplay.entryFill, PriceScenario):
    the model price itself without a scenario, min(width, a x model price) with one. Used only to verify the
    recorded fill; the reported credit is always the recorded fill + slippage, so no multiplier is applied twice."""
    if not finite(entry_price):
        return None
    return entry_price if scenario is None else min(width, scenario[0] * entry_price)


def trade_descriptives(t, settings, scenario=None):
    """Design 6.2 for one trade, from its record only. pts = option points of the spread price; USD per spread
    (x 100). A value that cannot be computed or verified is None (UNKNOWN / NOT AVAILABLE)."""
    slip, width, commission = settings["slippage"], settings["width"], settings["commission"]
    fill = t.get("entryFill") if finite(t.get("entryFill")) else None
    expected = scenario_gross_credit(t.get("entryPrice"), width, scenario)
    verified = fill is not None and expected is not None and abs(fill + slip - expected) <= CREDIT_TOL
    gross = fill + slip if verified else None
    net = fill if verified else None
    # engine (BacktestReplay): slippage per fill on the spread price; commission per contract per leg per fill,
    # four on a closed round trip (2 legs x 2 fills). A uniform assumed burden (COST_BASIS), not the fee charged.
    cost_usd = 2 * slip * 100 + FILLS_ROUND_TRIP * commission
    e = entry_minute(t["entryTime"])
    spx, vix, short = t.get("spxAtEntry"), t.get("vixAtEntry"), t.get("shortStrike")
    dist = None
    if finite(spx) and spx > 0 and finite(short):
        dist = short - spx if t["side"] == "CALL" else spx - short
    em_entry = t.get("entryEmPts") if finite(t.get("entryEmPts")) and t.get("entryEmPts") > 0 else None
    em_rem = m17.em_remaining(spx, vix, e)
    move_em = t.get("maxMoveTowardShortEm") if finite(t.get("maxMoveTowardShortEm")) else None
    move_pts = move_em * em_entry if move_em is not None and em_entry is not None else None
    min_dist = (dist - move_pts) if dist is not None and move_pts is not None else None
    touched = t.get("breached") if isinstance(t.get("breached"), bool) else None
    d60 = t.get("distanceAt60mEm") if finite(t.get("distanceAt60mEm")) else None
    return {
        "date": t["date"], "side": t["side"], "entryTime": t["entryTime"], "netPnl": t["netPnl"],
        "creditVerified": verified,
        "grossCreditPts": gross, "netCreditPts": net,
        "grossCreditUsd": None if gross is None else gross * 100, "netCreditUsd": None if net is None else net * 100,
        "grossCreditToWidth": _ratio(gross, width), "netCreditToWidth": _ratio(net, width),
        "roundTripCostUsd": cost_usd,
        "costToGrossCredit": _ratio(cost_usd, None if gross is None else gross * 100),
        "costToNetCredit": _ratio(cost_usd, None if net is None else net * 100),
        "belowMinCredit": t.get("belowMinCredit") if isinstance(t.get("belowMinCredit"), bool) else None,
        "minutesToExpiration": EXPIRATION - e, "minutesToExitBy": EXIT_BY - e,
        "rawSignedDistancePts": dist,
        "entryEmPts": em_entry, "distanceToEntryEm": _ratio(dist, em_entry) if dist is not None else None,
        "remainingEmPts": em_rem, "distanceToRemainingEm": _ratio(dist, em_rem) if dist is not None else None,
        "emAgree": (None if em_entry is None or em_rem is None
                    else abs(em_entry - em_rem) <= EM_AGREE_REL * em_rem),
        "exitReason": t.get("exitReason"), "holdMinutes": t.get("holdMinutes") if finite(t.get("holdMinutes")) else None,
        "maeUsd": t.get("mae") if finite(t.get("mae")) else None,
        "mfeUsd": t.get("mfe") if finite(t.get("mfe")) else None,
        "touchedShortStrike": touched,
        "maxMoveTowardShortEm": move_em, "maxMoveTowardShortPts": move_pts,
        "recordMinShortStrikeDistancePts": min_dist,
        "recordMinDistanceAgreesWithTouch": (None if min_dist is None or touched is None
                                             else (min_dist <= CREDIT_TOL) == touched),
        "distanceAt60mEm": d60, "nearStrikeAt60m": None if d60 is None else d60 <= NEAR_STRIKE_EM}


# Design 6.2 / 6.3: what each summary block holds. Holding-period risk is measured between entry and the actual
# exit; the fixed-horizon block is a market path that may include time after the exit (Decision 8).
SECTIONS = {
    "creditAndCost": (("grossCreditPts", "netCreditPts", "grossCreditUsd", "netCreditUsd", "grossCreditToWidth",
                       "netCreditToWidth", "roundTripCostUsd", "costToGrossCredit", "costToNetCredit"),
                      ("creditVerified", "belowMinCredit")),
    "timeAndDistanceAtEntry": (("minutesToExpiration", "minutesToExitBy", "rawSignedDistancePts", "entryEmPts",
                                "distanceToEntryEm", "remainingEmPts", "distanceToRemainingEm"), ("emAgree",)),
    "holdingPeriodRisk": (("holdMinutes", "maeUsd", "mfeUsd", "maxMoveTowardShortEm", "maxMoveTowardShortPts",
                           "recordMinShortStrikeDistancePts"),
                          ("touchedShortStrike", "recordMinDistanceAgreesWithTouch")),
    "fixedHorizonMarketPath": (("distanceAt60mEm",), ("nearStrikeAt60m",)),
}


def summarize(records):
    """Per group: valid and UNKNOWN counts with every statistic, so a missing value is never read as no risk."""
    out = {"count": len(records)}
    vals_net = [r["netPnl"] for r in records]
    out["netPnl"] = {"valid": len(vals_net), "sum": math.fsum(vals_net)}
    for section, (numeric, flags) in SECTIONS.items():
        block = {}
        for k in numeric:
            vals = [r[k] for r in records if r[k] is not None]
            block[k] = {"valid": len(vals), "unknown": len(records) - len(vals),
                        "mean": math.fsum(vals) / len(vals) if vals else None,
                        "median": statistics.median(vals) if vals else None,
                        "min": min(vals) if vals else None, "max": max(vals) if vals else None}
        for k in flags:
            vals = [r[k] for r in records if r[k] is not None]
            block[k] = {"true": sum(1 for v in vals if v), "false": sum(1 for v in vals if not v),
                        "unknown": len(records) - len(vals)}
        out[section] = block
    out["exitReasons"] = dict(sorted(Counter(str(r["exitReason"]) for r in records).items()))
    return out


def fisher_two_sided(a, b, c, d):
    """Exact two-sided Fisher p for [[a, b], [c, d]]; None when a margin is empty. Descriptive only: trades are not
    independent (day type, the shared session), the four cells reuse the same days, and nothing is tested in
    advance, so the p is a size of difference indicator, not an inference and never a rule."""
    n, row1, col1 = a + b + c + d, a + b, a + c
    if row1 == 0 or c + d == 0 or col1 == 0 or n - col1 == 0:
        return None
    denom = math.comb(n, row1)

    def p(x):
        return math.comb(col1, x) * math.comb(n - col1, row1 - x) / denom

    p0 = p(a)
    return min(1.0, math.fsum(p(x) for x in range(max(0, row1 + col1 - n), min(row1, col1) + 1)
                              if p(x) <= p0 * (1 + 1e-7)))


def _rate(rs, test):
    known = [r for r in rs if test(r) is not None]
    hits = sum(1 for r in known if test(r))
    return {"hits": hits, "known": len(known), "unknown": len(rs) - len(known), "total": len(rs),
            "rate": hits / len(known) if known else None}


PATH_RATES = {
    "holdingPeriod": (("stop", lambda r: None if r["exitReason"] is None else r["exitReason"] == "STOP_LOSS"),
                      ("touch", lambda r: r["touchedShortStrike"])),
    "fixedHorizonMarketPath": (("nearStrikeAt60m", lambda r: r["nearStrikeAt60m"]),),
}


def path_risk(removed, retained):
    """R7, descriptive only: rates of REMOVED against RETAINED with their actual denominators and UNKNOWN counts."""
    out = {}
    for section, tests in PATH_RATES.items():
        out[section] = {}
        for name, test in tests:
            a, b = _rate(removed, test), _rate(retained, test)
            out[section][name] = {"removed": a, "retained": b, "fisherP": fisher_two_sided(
                a["hits"], a["known"] - a["hits"], b["hits"], b["known"] - b["hits"])}
    return out


def concentration(removed):
    """Descriptive sensitivity of the removed net (design 6.4); never a criterion except R4."""
    if not removed:
        return {"count": 0}
    pnls = [t["netPnl"] for t in removed]
    order = sorted(removed, key=lambda t: (t["netPnl"], t["date"]))
    loss, win = order[0], order[-1]
    abs_sorted = sorted((abs(p) for p in pnls), reverse=True)
    total_abs = math.fsum(abs_sorted)
    return {"count": len(removed), "net": math.fsum(pnls),
            "largestLoss": {"date": loss["date"], "netPnl": loss["netPnl"]},
            "largestWin": {"date": win["date"], "netPnl": win["netPnl"]},
            "netWithoutLargestLoss": math.fsum(pnls) - loss["netPnl"],
            "netWithoutLargestWin": math.fsum(pnls) - win["netPnl"],
            "top1AbsShare": abs_sorted[0] / total_abs if total_abs > 0 else None,
            "top2AbsShare": math.fsum(abs_sorted[:2]) / total_abs if total_abs > 0 else None}


def leave_one_out(removed):
    """R4: the removed net without the removed trade with the largest loss (a tie goes to the earliest date); None
    when there is no losing trade."""
    losers = [t for t in removed if t["netPnl"] < 0]
    if not losers:
        return None
    worst = min(losers, key=lambda t: (t["netPnl"], t["date"]))
    return math.fsum(t["netPnl"] for t in removed if t is not worst)


# ---------------------------------------------------------------- criteria and classification (design 7)

def criteria(cells):
    """R2-R6 (formal) and R7 (descriptive) from the per-cell figures; R1 is the identity gate checked before (a
    failure stops scoring). cells[c]: {"removedNet": {period: sum}, "looCombined": x or None,
    "dd": {period: (cand, v3)}, "retained": n, "total": n, "pathRisk": {...}} (looCombined, dd and pathRisk are
    used for the base cell only)."""
    b = cells[BASE]
    out = {}
    out["R2"] = {p: b["removedNet"][p] < 0 for p in PERIOD_NAMES}
    out["R2"]["pass"] = all(out["R2"][p] for p in PERIOD_NAMES)
    positive = [c for c in CELLS if cells[c]["removedNet"]["combined"] < 0]
    out["R3"] = {"cellsImproved": positive, "pass": len(positive) >= MIN_CELLS_AGREE and BASE in positive}
    loo = b["looCombined"]
    out["R4"] = {"netWithoutLargestLoss": loo, "pass": loo is not None and loo < 0}
    out["R5"] = {p: {"candidate": b["dd"][p][0], "v3": b["dd"][p][1], "pass": b["dd"][p][0] <= b["dd"][p][1] + DD_TOL}
                 for p in PERIOD_NAMES}
    out["R5"]["pass"] = all(out["R5"][p]["pass"] for p in PERIOD_NAMES)
    out["R6"] = dict(c6(b["retained"], b["total"]))
    out["R7"] = {"role": R7_ROLE, "pathRisk": b["pathRisk"]}         # descriptive: no pass, never classified
    return out


def classify(crit, base_combined_removed_net):
    """Design 7 order (R1 and every input check passed before): ADVANTAGE if R2-R6 all pass; else MIXED if the base
    combined REMOVED net is < 0; else NO ADVANTAGE. R7 never enters."""
    if all(crit[k]["pass"] for k in FORMAL_CRITERIA):
        return ADVANTAGE
    return MIXED if base_combined_removed_net < 0 else NO_ADVANTAGE


def score_cell(trades, days, settings, coverage_removed, scenario=None):
    """One cell: R1 identity, then every measure per period."""
    pristine = copy.deepcopy(trades)
    retained, removed = split(trades)
    rec_removed = [removed_identity(t) for t in removed]
    require(rec_removed == coverage_removed, "R1: the removed set differs from the coverage record: scoring stops")
    candidate = [t for t in trades if group_of(t) == RETAINED]
    require(len(trades) == len(retained) + len(removed), "R1: trades != retained + removed")
    desc = {id(t): trade_descriptives(t, settings, scenario) for t in trades}
    out = {"periods": {}, "removedTrades": [desc[id(t)] for t in removed]}
    for p in PERIOD_NAMES:
        pd_ = [d for d in days if m11.in_period(d, p)]
        v3_p = [t for t in trades if m11.in_period(t["date"], p)]
        cand_p = [t for t in candidate if m11.in_period(t["date"], p)]
        rem_p = [t for t in removed if m11.in_period(t["date"], p)]
        ret_p = [t for t in retained if m11.in_period(t["date"], p)]
        out["periods"][p] = {
            "v3": metrics(v3_p, pd_), "candidate": metrics(cand_p, pd_), "paired": paired(cand_p, v3_p, pd_),
            "removed": removed_contribution(rem_p),
            "groups": {RETAINED: summarize([desc[id(t)] for t in ret_p]),
                       REMOVED: summarize([desc[id(t)] for t in rem_p])},
            "pathRisk": path_risk([desc[id(t)] for t in rem_p], [desc[id(t)] for t in ret_p]),
            "concentration": concentration(rem_p)}
    out["looCombined"] = leave_one_out(removed)
    out["frequency"] = {"v3": len(trades), "candidate": len(candidate), **c6(len(candidate), len(trades))}
    # R1, after every measure: no record was changed, and the candidate is exactly v3's retained trades
    require(trades == pristine, "R1: a trade record was changed during scoring: stops")
    require(candidate == [t for t in pristine if group_of(t) == RETAINED],
            "R1: the candidate's trades are not exactly v3's retained trades: stops")
    return out


def measures(runs, days, settings, coverage):
    cells = {c: score_cell(runs[c]["details"]["trades"], days, settings[c],
                           coverage["cells"][c]["removedIdentities"], CELL_SCENARIOS[c]) for c in CELLS}
    crit_in = {c: {"removedNet": {p: cells[c]["periods"][p]["removed"]["net"] for p in PERIOD_NAMES},
                   "looCombined": cells[c]["looCombined"],
                   "dd": {p: (cells[c]["periods"][p]["candidate"]["maxDrawdown"],
                              cells[c]["periods"][p]["v3"]["maxDrawdown"]) for p in PERIOD_NAMES},
                   "retained": cells[c]["frequency"]["candidate"], "total": cells[c]["frequency"]["v3"],
                   "pathRisk": cells[c]["periods"]["combined"]["pathRisk"]} for c in CELLS}
    return cells, crit_in


def flags(cells):
    out = []
    for p in PERIODS_SPLIT:
        if cells[BASE]["periods"][p]["removed"]["count"] == 0:
            out.append(f"NO_REMOVED_TRADE_IN_{p.upper()} (base cell)")
    if not cells[BASE]["frequency"]["pass"]:
        out.append("C6_FAIL_BY_CONSTRUCTION")
    dom = {c: (cells[c]["periods"]["combined"]["concentration"].get("largestLoss") or {}).get("date") for c in CELLS}
    out.append(f"LARGEST_REMOVED_LOSS_DATES {dom}")
    return out


# ---------------------------------------------------------------- provenance and the phases

def _rel(path):
    return Path(path).resolve().relative_to(REPO).as_posix()


def code_binding():
    roots = [v for v in globals().values() if isinstance(v, types.ModuleType)]
    files = m15.project_script_files(roots) | {Path(__file__).resolve()}
    return {"design": {"path": _rel(DESIGN), "sha256": m12.sha256(DESIGN) if DESIGN.exists() else None},
            "scripts": [{"path": _rel(f), "sha256": m12.sha256(f)} for f in sorted(files, key=_rel)]}


def require_same_code(start_binding):
    require(code_binding() == start_binding,
            "the design or a script changed, or another script was loaded, during the run: stops")


def start(require_clean):
    prov = m12.provenance()
    m12.check_provenance(prov, require_clean)
    return prov, code_binding()


def inputs_record(runs_dir):
    return m16.inputs_record(runs_dir, CELL_CONFIGS)


def check_pins(runs_dir):
    problems = m16.pin_problems(inputs_record(runs_dir), PINNED)
    require(not problems, "inputs differ from the pinned manifest: " + "; ".join(problems))


def load_configs():
    return {c: m12._read_json(REPO / CELL_CONFIGS[c]) for c in CELL_CONFIGS}


def days_record(days):
    return {"count": len(days), "first": days[0] if days else None, "last": days[-1] if days else None,
            "sha256": hashlib.sha256("".join(f"{d}\n" for d in days).encode()).hexdigest(),
            "source": "each pinned run's dataDates minus its dataErrors (m016.valid_days)"}


def _record(prov, code, runs_dir, days, extra):
    return {"commit": prov.get("commit"), "clean": prov.get("clean"), "autocrlf": prov.get("autocrlf"),
            "design": code["design"], "scripts": code["scripts"], "inputs": inputs_record(runs_dir),
            "expiration": hhmm(EXPIRATION), "validDays": days_record(days), "environment": m16.environment(),
            **extra}


def run_coverage(runs_dir, prefix, require_clean=True):
    """Phase 2: the provenance and pins first, then only outcome-free views of the runs."""
    prov, code = start(require_clean)
    check_pins(runs_dir)
    cfgs = load_configs()
    views = {c: outcome_free_view(c, m12._read_json(m16.run_file(runs_dir, c))) for c in CELLS}
    cov = coverage_report(views, config_mechanism_problems(cfgs))
    out = {"provenance": prov, "code": code,
           "provenanceRecord": _record(prov, code, runs_dir, views[BASE]["validDays"], {}), "coverage": cov}
    require_same_code(code)
    m12.write_outputs(prefix, out, render_coverage)
    return out


def _require_coverage(path, expected_sha, code, runs_dir, require_clean):
    require(isinstance(expected_sha, str) and len(expected_sha) == 64, "the approved coverage SHA-256 is required")
    require(Path(path).exists(), f"the coverage record {path} does not exist")
    require(m12.sha256(path) == expected_sha, "the coverage record is not the approved one (SHA-256): scoring stops")
    cov = m12._read_json(path)
    rec = cov.get("provenanceRecord") or {}
    if require_clean:
        require((cov.get("provenance") or {}).get("ok") is True, "the coverage record's provenance was not confirmed")
    require(cov.get("code") == code, "the design or a script differs from the coverage run: scoring stops")
    require(rec.get("inputs") == inputs_record(runs_dir), "the runs or configs differ from the coverage run: stops")
    c = cov.get("coverage") or {}
    require(c.get("status") == COMPLETE, f"coverage status {c.get('status')!r}: scoring stops")
    return cov


def run_score(runs_dir, coverage_path, coverage_sha, prefix, require_clean=True):
    """Phase 3: one scoring after the approved coverage (R7 descriptive, M18-Q11)."""
    prov, code = start(require_clean)
    cov = _require_coverage(coverage_path, coverage_sha, code, runs_dir, require_clean)
    check_pins(runs_dir)
    cfgs = load_configs()
    cfg_problems = config_mechanism_problems(cfgs)
    require(not cfg_problems, "configuration checks failed: " + "; ".join(cfg_problems[:10]))
    runs = {c: m12._read_json(m16.run_file(runs_dir, c)) for c in CELLS}
    views = {c: outcome_free_view(c, runs[c]) for c in CELLS}
    problems = view_problems(views) + m16.check_runs(runs)
    problems += [x for c in CELLS for x in resolved_problems(c, runs[c]["details"]["trades"])]
    require(not problems, "input checks failed: scoring stops: " + "; ".join(problems[:10]))
    days = views[BASE]["validDays"]
    require(days_record(days) == cov["provenanceRecord"].get("validDays"),
            "the valid days differ from the coverage record: scoring stops")
    settings = {c: m16.exit_settings(cfgs[c]) for c in CELLS}
    for t in runs[BASE]["details"]["trades"]:            # Decision 5: the base cell's credit definition
        g = scenario_gross_credit(t.get("entryPrice"), settings[BASE]["width"], None)
        require(g is not None and finite(t.get("entryFill"))
                and abs(t["entryFill"] + settings[BASE]["slippage"] - g) <= CREDIT_TOL,
                f"{t['date']}: base cell entry fill + slippage is not the model price: the credit definition fails")
    cells, crit_in = measures(runs, days, settings, cov["coverage"])
    crit = criteria(crit_in)
    label = classify(crit, crit_in[BASE]["removedNet"]["combined"])
    out = {"provenance": prov, "code": code,
           "provenanceRecord": _record(prov, code, runs_dir, days, {"coverage": {"sha256": coverage_sha}}),
           "r7Role": R7_ROLE, "costBasis": COST_BASIS, "cells": cells, "criteria": crit, "classification": label, "flags": flags(cells)}
    require_same_code(code)
    m12.write_outputs(prefix, out, render_score)
    return out


# ---------------------------------------------------------------- rendering

def _f(x, d=2):
    return "-" if x is None else f"{x:.{d}f}"


def _prov_lines(rep):
    rec = rep["provenanceRecord"]
    lines = [f"- Commit `{rec['commit']}`; clean {rec['clean']}; core.autocrlf `{rec['autocrlf']}`.",
             f"- Design `{rec['design']['path']}` sha256 `{rec['design']['sha256']}`.",
             f"- Scripts ({len(rec['scripts'])}):", *[f"  - `{s['path']}` sha256 `{s['sha256']}`" for s in rec["scripts"]],
             f"- Runs: {rec['inputs']['runs']}.", f"- Configs: {rec['inputs']['configs']}.",
             f"- Pricing config: {rec['inputs']['pricingConfig']}; expiration {rec['expiration']}.",
             f"- Valid days: {rec['validDays']}.", f"- Environment: {rec['environment']}."]
    if "coverage" in rec:
        lines.append(f"- Coverage record sha256 `{rec['coverage']['sha256']}`.")
    return lines + [""]


def render_coverage(rep):
    cov = rep["coverage"]
    lines = ["# M018 coverage (outcome-free)", "", *_prov_lines(rep),
             f"**Status: {cov['status']}.** Cutoff {cov['cutoff']} (entries at or after it are removed); last entry "
             f"evaluation {cov['lastEntryEvaluation']}.", ""]
    lines += [f"- Stop reason: {x}" for x in cov["stopReasons"]]
    lines += [f"- C6 fail by construction: {cov['c6FailByConstruction']}", ""]
    for c in CELLS:
        x = cov["cells"][c]
        if x is None:
            lines += [f"## Cell {c}: counts withheld", ""]
            continue
        lines += [f"## Cell {c}", "", "| period | trades | valid days | retained | removed | removed share | removed by "
                  "side |", "|---|---|---|---|---|---|---|"]
        for p in PERIOD_NAMES:
            y = x["periods"][p]
            share = f"{100 * y['removed'] / y['trades']:.1f} %" if y["trades"] else "-"
            lines.append(f"| {p} | {y['trades']} | {y['validDays']} | {y['retained']} | {y['removed']} | {share} | "
                         f"{y['removedBySide']} |")
        lines += ["", f"- Entry times (combined, all trades): {x['periods']['combined']['entryTimes']}",
                  f"- Removed entry times: {x['periods']['combined']['removedEntryTimes']}",
                  f"- C6: {x['c6']}", ""]
    base = cov["cells"][BASE]
    if base is not None:
        lines += [f"## REMOVED trades (base cell; the identities are {'' if cov['status'] == COMPLETE else 'not '}"
                  "verified equal in all four cells)", "", "| date | period | side | entry | short | long |",
                  "|---|---|---|---|---|---|"]
        lines += [f"| {t['date']} | {m11.period_of(t['date'])} | {t['side']} | {t['entryTime']} | {t['shortStrike']} | "
                  f"{t['longStrike']} |" for t in base["removedIdentities"]]
        lines.append("")
    return "\n".join(lines) + "\n"


def render_score(rep):
    lines = ["# M018 scoring", "", *_prov_lines(rep), f"**Classification: {rep['classification']}** (R7 role: "
             f"{rep['r7Role']}).", "", f"Flags: {rep['flags']}", "", "| criterion | pass | detail |", "|---|---|---|"]
    for k in FORMAL_CRITERIA:
        lines.append(f"| {k} | {rep['criteria'][k]['pass']} | {json.dumps(rep['criteria'][k], sort_keys=True)} |")
    lines.append(f"| R7 | descriptive (not classified) | {json.dumps(rep['criteria']['R7'], sort_keys=True)} |")
    lines += ["", "| cell | period | days | v3 net | candidate net | mean paired diff | interval | removed (W/L) | "
              "removed net | v3 PF | cand. PF | v3 max DD | cand. max DD |", "|" + "---|" * 13]
    for c in CELLS:
        for p in PERIOD_NAMES:
            x = rep["cells"][c]["periods"][p]
            ci = x["paired"]["ci"]
            lines.append(f"| {c} | {p} | {x['paired']['days']} | {_f(x['v3']['netPnl'])} | "
                         f"{_f(x['candidate']['netPnl'])} | {_f(x['paired']['mean'])} | "
                         f"{'-' if ci is None else _f(ci[0]) + ' .. ' + _f(ci[1])} | "
                         f"{x['removed']['count']} ({x['removed']['winners']}/{x['removed']['losers']}) | "
                         f"{_f(x['removed']['net'])} | {_f(x['v3']['profitFactor'])} | "
                         f"{_f(x['candidate']['profitFactor'])} | {_f(x['v3']['maxDrawdown'])} | "
                         f"{_f(x['candidate']['maxDrawdown'])} |")
    return "\n".join(lines) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("coverage")
    for k in ("--runs-dir", "--prefix"):
        a.add_argument(k, required=True)
    a = sub.add_parser("score")
    for k in ("--runs-dir", "--coverage", "--coverage-sha256", "--prefix"):
        a.add_argument(k, required=True)
    args = ap.parse_args(argv)
    if args.cmd == "coverage":
        run_coverage(args.runs_dir, args.prefix)
    else:
        run_score(args.runs_dir, args.coverage, args.coverage_sha256, args.prefix)


if __name__ == "__main__":
    main(sys.argv[1:])
