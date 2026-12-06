"""E008 scoring: daily economics, random-control distributions, ranks, the frozen classification, practical
magnitude, risk, the Arm B reading and decomposition, and the parity checks on engine outputs.

Design: strategies/odte-spx-credit-spread/experiments/E008-add-information-value.md (revision 1, sections 7 to 9).

Money is exact: every netPnl is read as the Fraction of its shortest decimal form, so sums, ranks, medians and
percentiles of totals and drawdowns do not depend on summation order. Comparisons that decide the label are made on
the totals scale with the tolerance TOL = 1e-6 USD:
  x strictly above y  <=>  x - y > TOL            x strictly below y  <=>  y - x > TOL
  x <= y              <=>  not strictly above      x >= y              <=>  not strictly below
  tie (rank)          <=>  |x - y| <= TOL
Mean daily P&L orders exactly like the total, because every arm and seed is measured over the same valid days.
Percentiles are type 7 (linear interpolation). Ranks are exact Fractions, so R >= 0.95 is tested without rounding.
"""

import importlib.util
import math
import statistics
from collections import Counter
from fractions import Fraction as F
from pathlib import Path

HERE = Path(__file__).resolve().parent


def _load(name, filename):
    spec = importlib.util.spec_from_file_location(name, HERE / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


rp = _load("e008_replay", "e008-replay.py")
m11x = _load("m011_exploration", "m011-exploration.py")

CELLS = ("a1.0-b1.0", "a0.6-b0.6", "a0.6-b1.0", "a1.0-b0.6")
BASE = CELLS[0]
PERIODS3 = ("development", "reference", "combined")
TOL = F(1, 10 ** 6)
FILLS_ROUND_TRIP = 4
SEED_FIELDS = ("callScore", "putScore", "ruleResults")   # seed-specific decision metadata of a trade record
REFERENCE_USD_PER_DAY = 8
POSITIVE = "POSITIVE INFORMATION VALUE"
NEGATIVE = "POTENTIALLY NEGATIVE INFORMATION VALUE"
MIXED = "MIXED / INCONCLUSIVE"
NONE_SHOWN = "NO DEMONSTRATED INFORMATION VALUE"
Stop = rp.Stop


# --- exact money ---------------------------------------------------------------------------------------------------

def money(x):
    if isinstance(x, bool) or not isinstance(x, (int, float, F)) or isinstance(x, float) and not math.isfinite(x):
        raise Stop(f"not a finite amount: {x!r}")
    return F(repr(x)) if isinstance(x, float) else F(x)


def identity(t):
    return (rp.hms(t["entryTime"]), t["side"], t["shortStrike"], t["longStrike"])


def by_day(trades, days):
    out = {}
    for t in trades:
        if t["date"] in out:
            raise Stop(f"two trades on {t['date']}")
        out[t["date"]] = t
    if not set(out) <= set(days):
        raise Stop("a trade lies outside the valid days")
    return out


def daily(trades, days):
    """Exact net P&L per valid day in day order; no trade is 0."""
    by = by_day(trades, days)
    return [money(by[d]["netPnl"]) if d in by else F(0) for d in days]


def max_drawdown(series):
    peak = cum = worst = F(0)
    for x in series:
        cum += x
        peak = max(peak, cum)
        worst = max(worst, peak - cum)
    return worst


def above(x, y, tol=TOL):
    return x - y > tol


def below(x, y, tol=TOL):
    return y - x > tol


def rank(a, values, tol=TOL):
    """R = (L + T/2) / N with ties within the tolerance; also the exceedance share and the tail proportion."""
    n = len(values)
    lo = sum(1 for v in values if below(v, a, tol))
    ties = sum(1 for v in values if abs(v - a) <= tol)
    exceed = sum(1 for v in values if not below(v, a, tol))
    r = (lo + F(ties, 2)) / n
    return {"rank": r, "below": lo, "ties": ties, "n": n, "exceedance": F(exceed, n),
            "tailProportion": F(1 + exceed, n + 1), "mcSe": math.sqrt(float(r * (1 - r)) / n)}


def q7(values, q):
    return rp.quantile7(values, F(q))


def frequency_band(n):
    return math.ceil(rp.BAND[0] * n), math.floor(rp.BAND[1] * n)


# --- per-run measures (design 7.1, 7.2) ----------------------------------------------------------------------------

def _num(values):
    v = [x for x in values if x is not None]
    return {"n": len(v), "missing": len(values) - len(v), "mean": math.fsum(v) / len(v) if v else None,
            "median": statistics.median(v) if v else None}


def _tri(values):
    return {"true": sum(1 for x in values if x is True), "false": sum(1 for x in values if x is False),
            "unknown": sum(1 for x in values if x is None)}


def path_risk(trades, n_days):
    """Pricing-independent windows (entry, fixed 30/60 min, fixed to 15:45) and the actual holding period, which
    depends on the exit time and so on pricing. UNKNOWN is counted, never read as no risk."""
    def dist_pts(t):
        if t.get("spxAtEntry") is None:
            return None
        return t["shortStrike"] - t["spxAtEntry"] if t["side"] == "CALL" else t["spxAtEntry"] - t["shortStrike"]

    pts = [dist_pts(t) for t in trades]
    em = [p / t["entryEmPts"] if p is not None and t.get("entryEmPts") else None for p, t in zip(pts, trades)]
    d60 = [t.get("distanceAt60mEm") for t in trades]
    near_bar = [None if t.get("nearShortBarCount") is None else t["nearShortBarCount"] > 0 for t in trades]
    move_pts = [t["maxMoveTowardShortEm"] * t["entryEmPts"]
                if t.get("maxMoveTowardShortEm") is not None and t.get("entryEmPts") is not None else None
                for t in trades]
    out = {"entry": {"initialDistancePts": _num(pts), "initialDistanceEm": _num(em)},
           "fixed30": {"distanceAt30mEm": _num([t.get("distanceAt30mEm") for t in trades])},
           "fixed60": {"distanceAt60mEm": _num(d60),
                       "nearStrike60": _tri([None if x is None else x <= 0.5 for x in d60])},
           "horizon": {"horizonMaePts": _num([t.get("horizonMaePts") for t in trades]),
                       "horizonBreached": _tri([t.get("horizonBreached") for t in trades]),
                       "nearShortBar": _tri(near_bar)},
           "holding": {"maxMoveTowardShortPts": _num(move_pts),
                       "maxMoveTowardShortEm": _num([t.get("maxMoveTowardShortEm") for t in trades]),
                       "breached": _tri([t.get("breached") for t in trades])},
           "pricingDependent": ["holding"]}
    out["perDay"] = {"horizonBreachedTrue": out["horizon"]["horizonBreached"]["true"] / n_days if n_days else None,
                     "nearStrike60True": out["fixed60"]["nearStrike60"]["true"] / n_days if n_days else None,
                     "breachedTrue": out["holding"]["breached"]["true"] / n_days if n_days else None}
    return out


def stops(trades, n_days, settings):
    """Stops and overshoot (descriptive). Exit mark = exit fill - slippage; the stop level is stopLossMultiple x the
    trade's own entry fill. Theoretical loss at the threshold = (level + slippage - fill) x 100 + round-trip
    commission; observed = -netPnl; overshoot = max(0, exit mark - level) x 100."""
    slip, sl = settings["slippage"], settings["stopLossMultiple"]
    comm = FILLS_ROUND_TRIP * settings.get("commission", 0)
    st = [t for t in trades if t["exitReason"] == "STOP_LOSS"]
    over = [max(0.0, (t["exitFill"] - slip) - sl * t["entryFill"]) * 100 for t in st]
    theo = [(sl * t["entryFill"] + slip - t["entryFill"]) * 100 + comm for t in st]
    return {"count": len(st), "perTrade": len(st) / len(trades) if trades else None,
            "perDay": len(st) / n_days if n_days else None,
            "first5": sum(1 for t in st if t["holdMinutes"] <= 5),
            "first10": sum(1 for t in st if t["holdMinutes"] <= 10),
            "overshootGross": math.fsum(over), "overshootPerStop": math.fsum(over) / len(st) if st else None,
            "overshootPerDay": math.fsum(over) / n_days if n_days else None,
            "overshootMax": max(over) if over else None,
            "theoreticalLossAtThreshold": math.fsum(theo), "observedLoss": -math.fsum(t["netPnl"] for t in st)}


def period_metrics(trades, days, settings):
    series = daily(trades, days)
    total = sum(series, F(0))
    n = len(days)
    pnls = sorted(t["netPnl"] for t in trades)
    wins, losses = [p for p in pnls if p > 0], [p for p in pnls if p < 0]
    holds = [t["holdMinutes"] for t in trades if t.get("holdMinutes") is not None]
    return {"days": n, "total": total, "meanDaily": float(total / n) if n else None,
            "maxDrawdown": max_drawdown(series), "worstDay": min(series) if series else None,
            "trades": len(trades), "tradesPerDay": len(trades) / n if n else None,
            "perTrade": float(total / len(trades)) if trades else None,
            "profitFactor": math.fsum(wins) / -math.fsum(losses) if losses else None,
            "winRate": len(wins) / len(trades) if trades else None,
            "avgWin": math.fsum(wins) / len(wins) if wins else None,
            "avgLoss": math.fsum(losses) / len(losses) if losses else None,
            "maxTradeLoss": pnls[0] if pnls else None, "worst5": math.fsum(pnls[:5]), "worst10": math.fsum(pnls[:10]),
            "holdMean": math.fsum(holds) / len(holds) if holds else None,
            "holdMedian": statistics.median(holds) if holds else None,
            "sides": dict(Counter(t["side"] for t in trades)), "exitReasons": dict(Counter(t["exitReason"]
                                                                                         for t in trades)),
            "stops": stops(trades, n, settings), "path": path_risk(trades, n)}


def run_metrics(trades, periods, settings):
    """Design 7.1 and 7.2 per period; the combined drawdown is recomputed over all valid days in order."""
    all_days = sorted(periods["development"] + periods["reference"])
    by_day(trades, all_days)
    out = {}
    for p in PERIODS3:
        days = all_days if p == "combined" else periods[p]
        out[p] = period_metrics([t for t in trades if t["date"] in set(days)], days, settings)
    return out


def flatten(m, prefix=""):
    """Numeric leaves of a metrics dict as 'a.b.c' -> value (counts dictionaries included)."""
    out = {}
    for k, v in m.items():
        key = f"{prefix}{k}"
        if isinstance(v, dict):
            out.update(flatten(v, key + "."))
        elif isinstance(v, (int, float, F)) and not isinstance(v, bool):
            out[key] = v
    return out


def distribution(values, a=None):
    v = [x for x in values if x is not None]
    if not v:
        return {"n": 0}
    fv = [float(x) for x in v]
    out = {"n": len(v), "mean": math.fsum(fv) / len(v), "sd": statistics.stdev(fv) if len(v) > 1 else 0.0,
           **{f"p{q}": float(q7(v, F(q, 100))) for q in (5, 25, 50, 75, 95)}}
    if a is not None:
        r = rank(F(repr(a)) if isinstance(a, float) else F(a), [F(repr(x)) if isinstance(x, float) else F(x)
                                                               for x in v])
        out.update({"v3": float(a), "v3Rank": float(r["rank"]), "v3Ties": r["ties"]})
    return out


# --- classification (design 9, E8-Q5 as approved) ------------------------------------------------------------------

def classify(st, stops=(), complete=True, insufficient_reach=None, cells=CELLS, base=BASE, tol=TOL):
    """st[cell]["A"][period] = {"total", "dd"}; st[cell][arm][period] = {"totals": [...], "dds": [...]} for C, D."""
    if stops:
        return {"class": "STOP", "reasons": list(stops)}
    if not complete:
        return {"class": "STOP", "reasons": ["incomplete run: a partial set of seeds gives no classification"]}
    b = st[base]
    gt = lambda x, y: above(x, y, tol)   # noqa: E731
    lt = lambda x, y: below(x, y, tol)   # noqa: E731
    r_d = {p: rank(b["A"][p]["total"], b["D"][p]["totals"], tol)["rank"] for p in PERIODS3}
    r_c = {p: rank(b["A"][p]["total"], b["C"][p]["totals"], tol)["rank"] for p in PERIODS3}
    med = {c: {p: q7(st[c]["D"][p]["totals"], F(1, 2)) for p in PERIODS3} for c in cells}
    dd = {p: b["A"][p]["dd"] for p in PERIODS3}
    dd_p5, dd_p95 = q7(b["D"]["combined"]["dds"], F(5, 100)), q7(b["D"]["combined"]["dds"], F(95, 100))
    dd_med = {p: q7(b["D"][p]["dds"], F(1, 2)) for p in PERIODS3}
    cells_above = [c for c in cells if gt(st[c]["A"]["combined"]["total"], med[c]["combined"])]
    cells_below = [c for c in cells if lt(st[c]["A"]["combined"]["total"], med[c]["combined"])]
    hi, lo, half = F(95, 100), F(5, 100), F(1, 2)
    checks = {
        "P1": r_d["combined"] >= hi,
        "P2": gt(b["A"]["development"]["total"], med[base]["development"])
        and gt(b["A"]["reference"]["total"], med[base]["reference"]),
        "P3": len(cells_above) >= 3 and base in cells_above,
        "P4": not gt(dd["combined"], dd_p95),
        "P5": r_c["combined"] > half,
        "N1": r_d["combined"] <= lo,
        "N2": lt(b["A"]["development"]["total"], med[base]["development"])
        and lt(b["A"]["reference"]["total"], med[base]["reference"]),
        "N3": len(cells_below) >= 3 and base in cells_below,
        "N4": not lt(dd["combined"], dd_p5),
        "N5": r_c["combined"] < half,
        "R1": F(1, 4) <= r_d["combined"] <= F(3, 4),
        "R2": gt(dd["combined"], dd_p95),
        "R3": gt(dd["development"], dd_med["development"]) and gt(dd["reference"], dd_med["reference"]),
    }
    positive = all(checks[k] for k in ("P1", "P2", "P3", "P4", "P5"))
    neg_econ = all(checks[k] for k in ("N1", "N2", "N3", "N4", "N5"))
    neg_risk = all(checks[k] for k in ("R1", "R2", "R3"))
    tail = lambda r: "high" if r >= hi else "low" if r <= lo else None   # noqa: E731
    triggers = []
    if r_d["combined"] >= hi and not positive or r_d["combined"] <= lo and not neg_econ:
        triggers.append("M1")
    if {tail(r_d["development"]), tail(r_d["reference"])} == {"high", "low"}:
        triggers.append("M2")
    if {tail(r_d["combined"]), tail(r_c["combined"])} == {"high", "low"}:
        triggers.append("M3")
    if checks["R1"] and (lt(dd["combined"], dd_p5) or gt(dd["combined"], dd_p95)) and not neg_risk:
        triggers.append("M4")
    subtype = None
    if positive:
        cls = POSITIVE
    elif neg_econ or neg_risk:
        cls = NEGATIVE
        subtype = "NEGATIVE ECONOMIC EVIDENCE" if neg_econ else "NEGATIVE RISK EVIDENCE"
    elif triggers:
        cls = MIXED
    else:
        cls = NONE_SHOWN
    return {"class": cls, "subtype": subtype, "checks": checks, "mixedTriggers": triggers if cls == MIXED else [],
            "facts": {"rankD": {p: str(r) for p, r in r_d.items()}, "rankC": {p: str(r) for p, r in r_c.items()},
                      "medianD": {c: {p: str(v) for p, v in med[c].items()} for c in cells},
                      "drawdown": {p: str(v) for p, v in dd.items()}, "drawdownD": {
                          "p5": str(dd_p5), "p95": str(dd_p95), "median": {p: str(v) for p, v in dd_med.items()}},
                      "cellsAboveMedian": cells_above, "cellsBelowMedian": cells_below},
            "insufficientReach": insufficient_reach,
            "notes": ["exploratory: a POSITIVE label is not proven predictive power and not A021/A022 evidence",
                      "P4 only excludes a severe drawdown; it is not a proven risk advantage",
                      "NO DEMONSTRATED INFORMATION VALUE is not proof of zero effect or of equivalence",
                      "R is descriptive: a position in a conditional randomization distribution on the same sessions"]}


def practical(st, n_days, cells=CELLS):
    """Practical magnitude: v3 minus the random mean and median, per day and cumulative (descriptive)."""
    out = {"note": f"{REFERENCE_USD_PER_DAY} USD/day is for reference only, not a threshold"}
    for c in cells:
        out[c] = {}
        for p in PERIODS3:
            a = st[c]["A"][p]["total"]
            out[c][p] = {}
            for arm in ("C", "D"):
                t = st[c][arm][p]["totals"]
                mean, med = sum(t, F(0)) / len(t), q7(t, F(1, 2))
                out[c][p][arm] = {"cumulativeVsMean": a - mean, "cumulativeVsMedian": a - med,
                                  "perDayVsMean": (a - mean) / n_days[p], "perDayVsMedian": (a - med) / n_days[p]}
    return out


# --- Arm B (design 7.4, 9.4) ---------------------------------------------------------------------------------------

def arm_b_reading(a_by_cell, b_by_cell, periods, cells=CELLS):
    all_days = sorted(periods["development"] + periods["reference"])
    out = {}
    for c in cells:
        out[c] = {}
        for p in PERIODS3:
            days = all_days if p == "combined" else periods[p]
            diffs = [y - x for x, y in zip(daily([t for t in a_by_cell[c] if t["date"] in days], days),
                                           daily([t for t in b_by_cell[c] if t["date"] in days], days))]
            total = sum(diffs, F(0))
            out[c][p] = {"sum": total, "meanDaily": float(total / len(days)),
                         "ci95": m11x.block_bootstrap_ci([float(x) for x in diffs])}
    sign = lambda x: 1 if above(x, 0) else -1 if below(x, 0) else 0   # noqa: E731
    for want, name in ((1, "REMOVAL BETTER"), (-1, "REMOVAL WORSE")):
        if all(sign(out[BASE][p]["sum"]) == want for p in PERIODS3) \
                and sum(sign(out[c]["combined"]["sum"]) == want for c in cells) >= 3:
            return {"reading": name, "cells": out}
    return {"reading": "NOT DISTINGUISHED", "cells": out,
            "note": "descriptive; the interval is not a criterion and no reading changes v3"}


def decomposition(a_trades, b_trades, binding, periods):
    """Arm B against A per day: categories with their net contribution, and the filter / reselection split.
    Filter effect = minus the net of every decision-binding v3 trade (removed by ADD's absence). Reselection effect =
    every other difference: Arm B's own entries on those days, and the whole difference on all other days (an earlier
    OPEN before a non-binding v3 entry is reselection). The parts sum exactly to the total difference."""
    days = sorted(periods["development"] + periods["reference"])
    a, b = by_day(a_trades, days), by_day(b_trades, days)
    cats = {k: {"days": 0, "net": F(0)} for k in rp.COARSE_KEYS}
    filt = resel = F(0)
    dep = {"trades": 0, "net": F(0)}
    indep = {"trades": 0, "net": F(0)}
    keys = ("unchanged", "identityDisappeared", "dayBecameNoTrade", "replacedByEarlierOpen", "replacedByLaterOpen",
            "replacedAtSameTime")
    transitions = {k: dict.fromkeys(keys, 0) for k in ("binding", "notBinding")}
    for d in days:
        ta, tb = a.get(d), b.get(d)
        na = money(ta["netPnl"]) if ta else F(0)
        nb = money(tb["netPnl"]) if tb else F(0)
        ia, ib = (identity(ta) if ta else None), (identity(tb) if tb else None)
        cat = rp.COARSE[rp.day_category(ia, ib)]
        cats[cat]["days"] += 1
        cats[cat]["net"] += nb - na
        f_day = na
        if ta is not None:
            if d not in binding:
                raise Stop(f"{d}: no binding verdict for the v3 trade")
            tr = transitions["binding" if binding[d] else "notBinding"]
            if ia == ib:
                tr["unchanged"] += 1
            else:
                tr["identityDisappeared"] += 1
                tr["dayBecameNoTrade" if ib is None else "replacedByEarlierOpen" if ib[0] < ia[0]
                   else "replacedByLaterOpen" if ib[0] > ia[0] else "replacedAtSameTime"] += 1
            if binding[d]:
                if cat == "UNCHANGED":
                    raise Stop(f"{d}: a decision-binding trade is unchanged under Arm B")
                f_day = F(0)                    # filter-only F: the binding v3 trade is removed, nothing replaces it
                dep["trades"] += 1
                dep["net"] += na
            else:
                # a non-binding OPEN is unaffected at its own step; only an earlier OPEN (reselection) can displace it.
                # The whole day becoming NO_TRADE, or a later / same-time replacement, is a mechanism error.
                if ib is None or ib[0] >= ia[0] and ia != ib:
                    raise Stop(f"{d}: a non-binding trade is {'removed' if ib is None else 'replaced by a later or '
                               'same-time entry'} under Arm B")
                indep["trades"] += 1
                indep["net"] += na
        filt += f_day - na                       # F - A
        resel += nb - f_day                      # B - F
        if (f_day - na) + (nb - f_day) != nb - na:
            raise Stop(f"{d}: the daily decomposition does not hold")
    total = sum(daily(b_trades, days), F(0)) - sum(daily(a_trades, days), F(0))
    if filt + resel != total:
        raise Stop("decomposition does not sum to the total difference")
    return {"categories": cats, "filterEffect": filt, "reselectionEffect": resel, "totalDifference": total,
            "v3TradeTransitions": transitions,
            "definitions": {"A": "v3", "F": "filter-only: v3 without its decision-binding trades",
                            "B": "Arm B (ADD weight 0)", "filterEffect": "F - A", "reselectionEffect": "B - F"},
            "filterOnly": {"addDependent": dep, "addIndependent": indep, "v3MinusDependent": indep["net"]}}


# --- parity on engine outputs (design 8.2) -------------------------------------------------------------------------

def trade_cache(runs):
    """runs: seedId -> trades of one cell. The deduplicated outcome table keyed by (date, identity); a recurring
    key must carry an identical record apart from the seed-specific fields, which are kept per seed."""
    records, ids, meta = {}, {}, {}
    for sid in sorted(runs):
        ids[sid], meta[sid] = {}, {}
        for t in runs[sid]:
            key = (t["date"],) + identity(t)
            econ = {k: v for k, v in t.items() if k not in SEED_FIELDS}
            if key in records and records[key] != econ:
                diff = sorted(k for k in set(econ) | set(records[key]) if econ.get(k) != records[key].get(k))
                raise Stop(f"P6: {key} recurs with different {', '.join(diff)} (seed {sid})")
            records.setdefault(key, econ)
            ids[sid][t["date"]] = identity(t)
            meta[sid][t["date"]] = {k: t.get(k) for k in SEED_FIELDS}
    return {"records": records, "identities": ids, "seedMeta": meta}


def check_cells(ids_by_cell):
    """P5: every seed's entry identities are equal across the cells."""
    cells = sorted(ids_by_cell)
    first = ids_by_cell[cells[0]]
    for c in cells[1:]:
        if set(ids_by_cell[c]) != set(first):
            raise Stop(f"P5: cell {c} has a different seed set")
        for sid in first:
            if ids_by_cell[c][sid] != first[sid]:
                d = next(d for d in sorted(set(first[sid]) | set(ids_by_cell[c][sid]))
                         if first[sid].get(d) != ids_by_cell[c][sid].get(d))
                raise Stop(f"P5: seed {sid} differs on {d} between {cells[0]} and {c}")


def check_replay(engine, replay):
    """The engine's entry identities per seed and day against the frozen Python replay."""
    for sid in sorted(set(engine) | set(replay)):
        e, r = engine.get(sid), replay.get(sid)
        if e is None or r is None:
            raise Stop(f"replay parity: seed {sid} is missing on one side")
        days = sorted(set(e) | set(r))
        bad = [d for d in days if e.get(d) != r.get(d)]
        if bad:
            raise Stop(f"replay parity: seed {sid} differs on {bad[0]}: engine {e.get(bad[0])}, replay {r.get(bad[0])}")


def missing_seeds(runs_by_arm, expected):
    out = []
    for arm, ids in expected.items():
        got = set(runs_by_arm.get(arm, {}))
        out += [f"{arm}:{sid}" for sid in ids if sid not in got]
        out += [f"{arm}:unexpected {sid}" for sid in sorted(got - set(ids))]
    return out


# --- assembly -----------------------------------------------------------------------------------------------------

def score(inputs):
    """inputs: periods, settings {cell: settings}, runs {cell: {"A": trades, "B": trades, "C": {sid: trades},
    "D": {sid: trades}}}, expectedSeeds {"C": [...], "D": [...]}, binding {date: bool}, stops [...],
    insufficientReach (from the Coverage Review) or None."""
    periods = inputs["periods"]
    all_days = sorted(periods["development"] + periods["reference"])
    n_days = {"development": len(periods["development"]), "reference": len(periods["reference"]),
              "combined": len(all_days)}
    stops_ = list(inputs.get("stops") or [])
    missing = [f"{c} {m}" for c in CELLS for m in missing_seeds(
        {k: v for k, v in inputs["runs"][c].items() if k in ("C", "D")}, inputs["expectedSeeds"])]
    complete = not missing
    if stops_ or not complete:
        return {"format": "e008-score/1",
                "classification": classify(None, stops_, complete) if stops_ or not complete else None,
                "missingSeeds": missing}
    try:
        return _score_complete(inputs, periods, n_days)
    except Stop as e:
        return {"format": "e008-score/1",
                "classification": classify(None, [f"required metric not available: {e}"], True)}


def _score_complete(inputs, periods, n_days):
    st, dists, metrics_a, per_seed = {}, {}, {}, {}
    for c in CELLS:
        runs, settings = inputs["runs"][c], inputs["settings"][c]
        ma = run_metrics(runs["A"], periods, settings)
        metrics_a[c] = ma
        st[c] = {"A": {p: {"total": ma[p]["total"], "dd": ma[p]["maxDrawdown"]} for p in PERIODS3}}
        dists[c] = {}
        flat_a = {p: flatten(ma[p]) for p in PERIODS3}
        for arm in ("C", "D"):
            ms = [run_metrics(runs[arm][sid], periods, settings) for sid in inputs["expectedSeeds"][arm]]
            per_seed.setdefault(c, {})[arm] = {
                sid: {p: {"total": m[p]["total"], "maxDrawdown": m[p]["maxDrawdown"], "trades": m[p]["trades"]}
                      for p in PERIODS3} for sid, m in zip(inputs["expectedSeeds"][arm], ms)}
            st[c][arm] = {p: {"totals": [m[p]["total"] for m in ms], "dds": [m[p]["maxDrawdown"] for m in ms]}
                          for p in PERIODS3}
            dists[c][arm] = {}
            for p in PERIODS3:
                flats = [flatten(m[p]) for m in ms]
                keys = sorted(set().union(*flats) | set(flat_a[p]))
                dists[c][arm][p] = {k: distribution([f.get(k) for f in flats], flat_a[p].get(k)) for k in keys}
            n3 = ma["combined"]["trades"]
            lo, hi = frequency_band(n3)
            band = [m for m in ms if lo <= m["combined"]["trades"] <= hi]
            dists[c][arm]["frequencyBand"] = {
                "band": [lo, hi], "v3Trades": n3, "seeds": len(band), "share": len(band) / len(ms),
                "total": distribution([m["combined"]["total"] for m in band], ma["combined"]["total"]) if band
                else {"n": 0}, "note": "descriptive; reported next to, never instead of, all seeds",
                "byPeriod": {}}
            for p in ("development", "reference"):
                plo, phi = frequency_band(ma[p]["trades"])
                pb = [m for m in ms if plo <= m[p]["trades"] <= phi]
                dists[c][arm]["frequencyBand"]["byPeriod"][p] = {
                    "band": [plo, phi], "v3Trades": ma[p]["trades"], "seeds": len(pb), "share": len(pb) / len(ms)}
    ranks = {c: {arm: {p: {k: (str(v) if isinstance(v, F) else v)
                           for k, v in rank(st[c]["A"][p]["total"], st[c][arm][p]["totals"]).items()}
                       for p in PERIODS3} for arm in ("C", "D")} for c in CELLS}
    arm_b = arm_b_reading({c: inputs["runs"][c]["A"] for c in CELLS}, {c: inputs["runs"][c]["B"] for c in CELLS},
                          periods)
    decomp = {c: decomposition(inputs["runs"][c]["A"], inputs["runs"][c]["B"], inputs["binding"], periods)
              for c in CELLS}
    return {"format": "e008-score/1",
            "classification": classify(st, (), True, inputs.get("insufficientReach")),
            "ranks": ranks, "practical": practical(st, n_days), "distributions": dists, "v3": metrics_a,
            "armB": arm_b, "decomposition": decomp, "perSeed": per_seed,
            "notes": ["the Monte Carlo standard error reflects only the seed sampling",
                      "rank, practical magnitude and formal forward validation are distinct questions"]}


CORE_KEYS = ("total", "meanDaily", "maxDrawdown", "worstDay", "trades", "perTrade", "winRate", "profitFactor",
             "maxTradeLoss", "worst5", "worst10", "holdMean", "sides.CALL", "sides.PUT", "stops.count", "stops.first5",
             "stops.first10", "stops.overshootGross", "stops.overshootPerDay", "path.horizon.horizonBreached.true",
             "path.horizon.horizonBreached.unknown", "path.fixed60.nearStrike60.true",
             "path.fixed60.nearStrike60.unknown", "path.holding.breached.true")


def score_summary(rec):
    """The repository-sized score record: no per-seed table, distributions of the core measures only."""
    out = {k: v for k, v in rec.items() if k not in ("perSeed", "distributions")}
    if "distributions" in rec:
        out["distributions"] = {
            c: {arm: {p: ({k: v for k, v in d.items() if k in CORE_KEYS} if p in PERIODS3 else d)
                      for p, d in by_p.items()} for arm, by_p in by_arm.items()}
            for c, by_arm in rec["distributions"].items()}
    out["format"] = "e008-score-summary/1"
    return out
