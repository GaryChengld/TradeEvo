"""D014 strike selection, stage A (read only).

With version 3's entries held fixed, compares the version 3 short strike S with W, the wall-conditioned one-step
shift (inside the wall: 5 points farther; beyond or at it: 5 points closer; version 3's own wall comparison), and with
a mechanical null that shuffles the same +5/-5 moves within each period and side. Design:
strategies/odte-spx-credit-spread/diagnostics/D014-strike-selection.md (revision 1, stage A approved 2026-12-02).

--preview prints entry-time values only (groups, quotes, credit, the null's credit); no breach, distance, near-60,
close or M is computed. No raw file after d10.LAST_DATA_DATE is read; reference-period outcomes are computed only
past the reference gate.
"""

import argparse
import importlib.util
import json
import math
import contextlib
import random
import statistics
import sys
from fractions import Fraction
from pathlib import Path
from statistics import NormalDist


def _load(name, filename):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(filename))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


d005 = _load("d005_market_regime", "d005-market-regime.py")
d10 = d005.d10
d12 = d10.d12

TOLERANCE = 1e-9
REF_MIN_GROUP = 6      # reference gate: trades per combined group
DEV_MIN_GROUP = 12     # development step 1
MIN_EVENTS = 10        # development step 1: M(S)
DRAWS = 2000
SEED = 20261202
_N = NormalDist().cdf


# ---------------------------------------------------------------- pricer port (engine ZeroDteOptionPricer)

def pricing_of(run):
    """(time, params): manifest.assumptions.pricing.time and .params of the run, Black-Scholes only."""
    pricing = run["manifest"]["assumptions"]["pricing"]
    if pricing.get("model") != "black-scholes":
        raise ValueError(f"pricing model {pricing.get('model')!r}: only black-scholes is ported")
    return pricing["time"], pricing["params"]


def _clock(text):
    seconds = d12._seconds(text)
    if seconds is None:
        raise ValueError(f"not a time: {text!r}")
    return seconds


def minutes_left(time, time_text):
    """ZeroDteTime.minutesLeft: minutes from max(t, open) to expiration, seconds as fractions, 0 at or after it.
    Fractions of a second in the time text are dropped (d12._seconds); version 3 entry times are whole steps."""
    start = max(_clock(time_text), _clock(time["open"]))
    seconds = _clock(time["expiration"]) - start
    return seconds / 60 if seconds > 0 else 0.0


def _years(time, time_text):
    return minutes_left(time, time_text) / (time["tradingDaysPerYear"] * time["sessionMinutes"])


def _sigma(time, params, spx, k, vix, time_text, years):
    if params["vixRef"] == 0:
        mult = params["ivMultiplier"]
    else:
        mult = min(max(params["ivMultiplier"] * vix / params["vixRef"], params["multiplierMin"]),
                   params["multiplierMax"])
    pct = 1 + params["skew"] * abs(k / spx - 1) * 100
    tt = 1 + params["timeSlope"] * minutes_left(time, time_text) / time["sessionMinutes"]
    if years <= 0:
        zs = 1.0
    else:
        z = math.log(k / spx) / (vix / 100 * math.sqrt(years))
        zs = 1 - params["putSkew"] * z if z < 0 else 1 + params["callSkew"] * z
    return vix / 100 * mult * pct * tt * zs


def _intrinsic(call, spot, strike):
    return max(spot - strike, 0.0) if call else max(strike - spot, 0.0)


def _step(call_itm, put_itm, call):
    return (1 if call_itm else 0) if call else (-1 if put_itm else 0)


def option(time, params, spx, k, vix, time_text, call):
    """(price, delta) of one option, as BlackScholes.price and BlackScholes.delta with the pricer's sigma."""
    years = _years(time, time_text)
    r, q = params["rate"], params["dividend"]
    if years <= 0:
        return _intrinsic(call, spx, k), _step(spx > k, spx < k, call)
    sig = _sigma(time, params, spx, k, vix, time_text, years)
    carry = math.exp(-q * years)
    forward, discounted = spx * carry, k * math.exp(-r * years)
    lower = _intrinsic(call, forward, discounted)
    upper = forward if call else discounted
    if sig == 0:
        return lower, carry * _step(forward > discounted, forward < discounted, call)
    vol_time = sig * math.sqrt(years)
    d1 = (math.log(spx / k) + (r - q + sig * sig / 2) * years) / vol_time
    d2 = d1 - vol_time
    price = forward * _N(d1) - discounted * _N(d2) if call else discounted * _N(-d2) - forward * _N(-d1)
    delta = carry * (_N(d1) if call else _N(d1) - 1)
    return min(max(price, lower), upper), delta


def spread(time, params, spx, vix, time_text, call, short, width):
    """BlackScholesSpreadPricer: short minus long, clamped to [0, width]; the long leg is short +/- width."""
    long = short + width if call else short - width
    value = option(time, params, spx, short, vix, time_text, call)[0] - option(time, params, spx, long, vix,
                                                                                  time_text, call)[0]
    return min(max(value, 0.0), abs(long - short))


def _off(a, b):
    return not (isinstance(a, (int, float)) and isinstance(b, (int, float)) and abs(a - b) <= TOLERANCE)


def pricer_parity(run):
    """(problems, candidates checked): every trace candidate whose price or short delta differs from the port (at the
    row's facts.spx and facts.vix). A row with candidates but without a valid spx or vix is a problem, not a skip."""
    time, params = pricing_of(run)
    problems, checked = [], 0
    for row in run["details"]["trace"]:
        facts = row.get("facts") or {}
        spx, vix = facts.get("spx"), facts.get("vix")
        present = [(side, c) for side, c in (row.get("candidates") or {}).items() if c]
        if not present:
            continue
        if not d10._positive(spx) or not d10._positive(vix):
            problems.append(f"{row['date']} {row['time']}: {len(present)} candidates without a valid facts.spx/vix")
            continue
        for side, c in present:
            checked += 1
            call = side == "call"
            width = abs(c["longStrike"] - c["shortStrike"])
            price = spread(time, params, spx, vix, row["time"], call, c["shortStrike"], width)
            delta = option(time, params, spx, c["shortStrike"], vix, row["time"], call)[1]
            bad = [name for name, a, b in (("price", c["price"], price), ("shortDelta", c["shortDelta"], delta))
                   if _off(a, b)]
            if bad:
                problems.append(f"{row['date']} {row['time']} {side}: {', '.join(bad)} differ from the port")
    return problems, checked


def pricer_parity_problems(run):
    return pricer_parity(run)[0]


def _is_call(side):
    return side in ("CALL", "BEAR_CALL")


def s_parity_problems(run, time, params, slippage):
    """Per trade: exactly one OPEN trace row at its date and entry time with the trade's side (row.side, CALL or PUT;
    candidate.direction is BEAR_CALL or BULL_PUT); the trade's strikes, entryPrice and shortDelta equal that row's
    candidate; entryFill = entryPrice - slippage; the candidate's price and delta equal the port's. One message per
    trade at most. Reads entry fields only."""
    opens = {}
    for row in run["details"]["trace"]:
        if row.get("decision") == "OPEN":
            opens.setdefault((row["date"], row["time"], row.get("side")), []).append(row)
    problems = []
    for t in run["details"]["trades"]:
        call = _is_call(t["side"])
        where = f"{t['date']} {t['entryTime']} {t['side']}"
        rows = opens.get((t["date"], t["entryTime"], "CALL" if call else "PUT"), [])
        if len(rows) != 1:
            problems.append(f"{where}: {len(rows)} matching OPEN rows")
            continue
        row, c = rows[0], rows[0]["candidate"]
        bad = [f for f in ("shortStrike", "longStrike") if t.get(f) != c.get(f)]
        if _off(t.get("entryPrice"), c.get("price")):
            bad.append("entryPrice")
        if _off(t.get("entryFill"), (t.get("entryPrice") or 0) - slippage):
            bad.append("entryFill")
        if _off(t.get("shortDelta"), c.get("shortDelta")):
            bad.append("shortDelta")
        facts = row.get("facts") or {}
        spx, vix = facts.get("spx"), facts.get("vix")
        if not (d10._positive(spx) and d10._positive(vix)):
            bad.append("entry step facts.spx/vix missing")
        elif not bad:
            width = abs(c["longStrike"] - c["shortStrike"])
            if _off(c["price"], spread(time, params, spx, vix, row["time"], call, c["shortStrike"], width)):
                bad.append("port price")
            if _off(c["shortDelta"], option(time, params, spx, c["shortStrike"], vix, row["time"], call)[1]):
                bad.append("port delta")
        # entry_rows prices S at the trade's spxAtEntry and vixAtEntry: that basis must give entryPrice too
        a_spx, a_vix = t.get("spxAtEntry"), t.get("vixAtEntry")
        if not (d10._positive(a_spx) and d10._positive(a_vix)):
            bad.append("spxAtEntry/vixAtEntry missing")
        elif not bad and _off(t["entryPrice"], spread(time, params, a_spx, a_vix, t["entryTime"], call,
                                                      t["shortStrike"], abs(t["longStrike"] - t["shortStrike"]))):
            bad.append("entryPrice at spxAtEntry/vixAtEntry")
        if bad:
            problems.append(f"{where}: {', '.join(bad)} differ")
    return problems


# ---------------------------------------------------------------- groups, W and the binding preview (entry-time)

SHIFT = 5.0
GROUPS = ("inside", "beyond")
CELLS = (("dev", "CALL"), ("dev", "PUT"), ("ref", "CALL"), ("ref", "PUT"))


def _wall(t):
    facts = t.get("entryFacts") if isinstance(t.get("entryFacts"), dict) else {}
    return d005._finite(facts.get("callWall" if _is_call(t["side"]) else "putWall"))


def _beyond(call, short, wall):
    """Version 3's wall comparison (Evaluator): callShortAboveWall S >= wall, putShortBelowWall S <= wall."""
    return short >= wall if call else short <= wall


def group(t):
    """inside or beyond by version 3's wall comparison of S (a tie is beyond); None without a usable wall."""
    wall = _wall(t)
    if wall is None:
        return None
    return "beyond" if _beyond(_is_call(t["side"]), t["shortStrike"], wall) else "inside"


def far_side(t):
    """The wall is on the far side of spot: a call wall below SPX, a put wall above it. Counted, not a group."""
    wall = _wall(t)
    if wall is None:
        return False
    return wall < t["spxAtEntry"] if _is_call(t["side"]) else wall > t["spxAtEntry"]


def _moved(call, short, shift):
    """The short moved `shift` points away from spot (positive) or toward it (negative)."""
    return short + shift if call else short - shift


def w_shift(row_or_trade):
    g = row_or_trade["group"] if "group" in row_or_trade else group(row_or_trade)
    return 0.0 if g is None else (SHIFT if g == "inside" else -SHIFT)


def w_strike(t):
    return _moved(_is_call(t["side"]), t["shortStrike"], w_shift(t))


def entry_rows(run, time, params):
    """One row per trade, in run order, with entry-time values only: S, W, the two one-step strikes and their model
    credits and short deltas (priced at the trade's spxAtEntry and vixAtEntry)."""
    width = float(run["strategy"]["settings"].get("width", 10))
    rows = []
    for t in run["details"]["trades"]:
        call = _is_call(t["side"])
        spx, vix, tm, s = t["spxAtEntry"], t["vixAtEntry"], t["entryTime"], t["shortStrike"]
        g, wall = group(t), _wall(t)
        out_k, in_k = _moved(call, s, SHIFT), _moved(call, s, -SHIFT)
        credit = {k: spread(time, params, spx, vix, tm, call, k, width) for k in (s, out_k, in_k)}
        w = w_strike(t)
        row = {"date": t["date"], "period": d10.period_of(t["date"]), "side": "CALL" if call else "PUT",
               "time": tm, "spx": spx, "vix": vix, "S": s, "W": w, "out": out_k, "in": in_k, "group": g,
               "far": far_side(t), "tie": wall is not None and s == wall,
               "creditS": credit[s], "creditW": credit[w], "creditOut": credit[out_k], "creditIn": credit[in_k],
               "deltaS": option(time, params, spx, s, vix, tm, call)[1],
               "deltaW": option(time, params, spx, w, vix, tm, call)[1],
               "crosses": g is not None and ("beyond" if _beyond(call, w, wall) else "inside") != g,
               "wInTheMoney": (w <= spx) if call else (w >= spx)}
        rows.append(row)
    return rows


def binding(rows, slippage):
    """Entry-time counts: groups per period and side and combined, far-side walls, ties, the reference threshold,
    credit ratios W/S, wall crossings, W tradability (credit - slippage > 0) and W in the money at entry."""
    groups = {cell: {g: 0 for g in GROUPS} for cell in CELLS}
    combined = {p: {g: 0 for g in GROUPS} for p in ("dev", "ref")}
    far = {cell: 0 for cell in CELLS}
    ties = {cell: 0 for cell in CELLS}
    credit = {cell: [0.0, 0.0] for cell in CELLS}
    crossings = {"dev": 0, "ref": 0}
    no_wall = 0
    nets = []
    for r in rows:
        cell = (r["period"], r["side"])
        if cell not in groups:
            continue
        if r["group"] is None:
            no_wall += 1
        else:
            groups[cell][r["group"]] += 1
            combined[r["period"]][r["group"]] += 1
        far[cell] += r["far"]
        ties[cell] += r["tie"]
        credit[cell][0] += r["creditS"]
        credit[cell][1] += r["creditW"]
        crossings[r["period"]] += r["crosses"]
        nets.append(r["creditW"] - slippage)
    return {"groups": groups, "combined": combined, "far": far, "ties": ties,
            "referenceThresholdMet": all(n >= REF_MIN_GROUP for n in combined["ref"].values()),
            "creditRatio": {cell: (w / s if s else None) for cell, (s, w) in credit.items()},
            "crossings": crossings, "noWall": no_wall, "minNet": min(nets) if nets else None,
            "allTradable": all(n > 0 for n in nets), "wInTheMoney": sum(r["wInTheMoney"] for r in rows)}


def null_assignments(rows, draws, seed):
    """Each draw: one shift per row (+5 farther, -5 closer, 0 without a wall). Within each (period, side) cell the
    rows' W shifts are shuffled, so every draw keeps the cell's numbers of +5 and -5. Fixed order: draws, then the
    cells dev CALL, dev PUT, ref CALL, ref PUT, then rows in run order."""
    rng = random.Random(seed)
    w = [w_shift(r) for r in rows]
    cells = [[i for i, r in enumerate(rows) if (r["period"], r["side"]) == cell and r["group"] is not None]
             for cell in CELLS]
    out = []
    for _ in range(draws):
        draw = list(w)
        for idx in cells:
            labels = [w[i] for i in idx]
            rng.shuffle(labels)
            for i, label in zip(idx, labels):
                draw[i] = label
        out.append(draw)
    return out


def _credit_of(row, shift):
    return row["creditS"] if shift == 0 else row["creditOut"] if shift > 0 else row["creditIn"]


def _rank(values, q):
    """Nearest-rank percentile of the sorted values (q in (0, 1])."""
    v = sorted(values)
    return v[max(0, math.ceil(q * len(v)) - 1)]


def null_credit(rows, assignments):
    """Per period: total model credit of S and W, and the null's median, 10th and 90th percentiles (nearest rank)."""
    out = {}
    for p in ("dev", "ref"):
        idx = [i for i, r in enumerate(rows) if r["period"] == p]
        totals = [sum(_credit_of(rows[i], draw[i]) for i in idx) for draw in assignments]
        out[p] = {"S": sum(rows[i]["creditS"] for i in idx), "W": sum(rows[i]["creditW"] for i in idx),
                  "median": _rank(totals, 0.5) if totals else None, "p10": _rank(totals, 0.1) if totals else None,
                  "p90": _rank(totals, 0.9) if totals else None}
    return out


# ---------------------------------------------------------------- outcomes, M, the null and the criteria

def unit_for(t, short, candles):
    """The outcomes of one trade at a given short strike, as d005.v3_units builds them: d10._unit (the full horizon
    from spxAtEntry and entryEmPts) and d10.measures from entryFacts.spx and .vix (near60 None without them)."""
    facts = t.get("entryFacts") if isinstance(t.get("entryFacts"), dict) else {}
    spx, vix = facts.get("spx"), facts.get("vix")
    measured = d10._positive(spx) and d10._positive(vix)
    em_pts = t["entryEmPts"] if d10._positive(t.get("entryEmPts")) else math.nan
    u = d10._unit(t["date"], d10.period_of(t["date"]), t["entryTime"][:5], t["side"], t["entryTime"], None, None,
                  vix if measured else 0.0, short, t["spxAtEntry"], em_pts, candles)
    if measured:
        u.update(d10.measures(candles, t["entryTime"], t["side"], short, spx, vix))
    else:
        u["near60"] = None
    return u


SHIFTS = (0, int(SHIFT), -int(SHIFT))


def _strike(row, shift):
    return row["S"] if shift == 0 else row["out"] if shift > 0 else row["in"]


def trade_units(rows, run, raw_dir, indices):
    """{(row index, shift): unit} for the shifts 0, +5, -5. Candles are read through d10._day_candles (the D010
    loader and its read guard). Returns (units, unreadable dates)."""
    trades = run["details"]["trades"]
    units, unreadable, cache = {}, [], {}
    for i in indices:
        t = trades[i]
        candles = d10._day_candles(cache, raw_dir, t["date"])
        if isinstance(candles, Exception):
            unreadable.append(t["date"])
            continue
        for shift in SHIFTS:
            units[(i, shift)] = unit_for(t, _strike(rows[i], shift), candles)
    return units, unreadable


def _breach_observable(u):
    return u.get("complete") is True and u.get("breached") in (True, False)


def sets(units, indices):
    """(breach set, near-60 set, mismatches): the trades whose breach (complete path) and near-60 value are
    observable. Both must be the same for S and both shifts; a difference is a mismatch."""
    breach, near, mismatch = set(), set(), []
    for i in indices:
        us = [units.get((i, s)) for s in SHIFTS]
        if any(u is None for u in us):
            continue
        b = {_breach_observable(u) for u in us}
        n = {u.get("near60") is not None for u in us}
        if len(b) > 1 or len(n) > 1:
            mismatch.append(f"row {i}: observable sets differ across strikes")
            continue
        if b.pop():
            breach.add(i)
        if n.pop():
            near.add(i)
    return breach, near, mismatch


def m_value(units, choice, breach, near):
    """M = breaches over the breach set + near-60 events over the near-60 set; a trade can count twice."""
    return (sum(units[(i, choice[i])]["breached"] is True for i in breach)
            + sum(units[(i, choice[i])]["near60"] is True for i in near))


def p_share(m_w, null_ms):
    """Lower-tail share, ties included: (1 + #{M_null <= M(W)}) / (draws + 1)."""
    return Fraction(1 + sum(x <= m_w for x in null_ms), len(null_ms) + 1)


def classify(d):
    """The ordered development table: the first matching row decides."""
    if min(d["combined"].values()) < DEV_MIN_GROUP:
        return "INSUFFICIENT", f"a combined group has fewer than {DEV_MIN_GROUP} trades {d['combined']}"
    if d["mS"] < MIN_EVENTS:
        return "INSUFFICIENT", f"M(S) {d['mS']} < {MIN_EVENTS}"
    if d["p"] > Fraction(1, 2):
        return "NOT SUPPORTED", f"p {d['p']} > 0.5"
    failed = []
    if not d["p"] <= Fraction(1, 10):
        failed.append(f"B1 p {d['p']} > 0.10")
    if not (d["mW"] <= d["mS"] and d["creditW"] >= 0.95 * d["creditS"]):
        failed.append(f"B2 M(W) {d['mW']} vs M(S) {d['mS']}, credit {d['creditW']:.4f} vs 0.95 x {d['creditS']:.4f}")
    bad_sides = [s for s in ("CALL", "PUT") if d["sideW"][s] > d["sideS"][s]]
    if bad_sides:
        failed.append(f"B3 M(W) > M(S) for {', '.join(bad_sides)}")
    if d["itmW"] > d["itmS"]:
        failed.append(f"B4 ITM at close {d['itmW']} > {d['itmS']}")
    return ("SUPPORTED", "B1-B4 hold") if not failed else ("INCONCLUSIVE", "; ".join(failed))


def reference_check(r):
    ok = r["mW"] <= r["mS"] and r["p"] <= Fraction(1, 2)
    return ("PASS" if ok else "FAIL"), f"M(W) {r['mW']} vs M(S) {r['mS']}, p {r['p']}"


def _median(values):
    values = [v for v in values if v is not None]
    return statistics.median(values) if values else None


def describe(rows, units, indices, choice, breach, near, delta_key):
    """Descriptive values of one strike choice: initial distance (points, entry EM), minimum distance on complete
    paths, short |delta|, near-strike bars on complete paths, the close's observable and excluded counts, and per side
    the trades and the breach and near-60 set sizes."""
    present = [i for i in indices if (i, choice[i]) in units]
    u = {i: units[(i, choice[i])] for i in present}

    def em(i):
        x = u[i]
        if d10._positive(x.get("emPts")) and x.get("initialPts") is not None:
            return x["initialPts"] / x["emPts"]
        return None
    close_obs = sum(u[i].get("itmClose") is not None for i in present)
    return {
        "initialPtsMedian": _median(u[i].get("initialPts") for i in present),
        "initialEmMedian": _median(em(i) for i in present),
        "minDistPtsMedian": _median(u[i].get("minDistPts") for i in present if i in breach),
        "minDistEmMedian": _median(u[i].get("minDistEm") for i in present if i in breach),
        "absDeltaMedian": _median(abs(rows[i][delta_key]) for i in indices),
        "nearBars": sum(u[i].get("nearBars") or 0 for i in present if i in breach),
        "closeObservable": close_obs, "closeExcluded": len(indices) - close_obs,
        "sides": {s: {"trades": sum(rows[i]["side"] == s for i in indices),
                      "breachSet": sum(rows[i]["side"] == s for i in breach),
                      "nearSet": sum(rows[i]["side"] == s for i in near)} for s in ("CALL", "PUT")},
    }


def _summary(rows, units, indices, assignments, period, combined):
    """M of S, W and the null over one period, with the side split, credit totals and ITM-at-close counts."""
    breach, near, mismatch = sets(units, indices)
    s_choice = {i: 0 for i in indices}
    w_choice = {i: int(w_shift(rows[i])) for i in indices}
    m_s, m_w = m_value(units, s_choice, breach, near), m_value(units, w_choice, breach, near)
    null_ms = [m_value(units, {i: int(draw[i]) for i in indices}, breach, near) for draw in assignments]

    def side(choice, s):
        idx = {i for i in indices if rows[i]["side"] == s}
        return m_value(units, choice, breach & idx, near & idx)

    def itm(choice):
        return sum(units[(i, choice[i])].get("itmClose") is True for i in indices if (i, choice[i]) in units)

    ordered = sorted(null_ms)
    return {"period": period, "combined": combined, "trades": len(indices), "breachSet": len(breach),
            "nearSet": len(near), "mismatch": mismatch, "mS": m_s, "mW": m_w, "p": p_share(m_w, null_ms),
            "nullMedian": _rank(ordered, 0.5) if ordered else None,
            "nullP10": _rank(ordered, 0.1) if ordered else None,
            "creditS": sum(rows[i]["creditS"] for i in indices), "creditW": sum(rows[i]["creditW"] for i in indices),
            "sideS": {s: side(s_choice, s) for s in ("CALL", "PUT")},
            "sideW": {s: side(w_choice, s) for s in ("CALL", "PUT")},
            "itmS": itm(s_choice), "itmW": itm(w_choice),
            "breachS": sum(units[(i, 0)]["breached"] is True for i in breach),
            "breachW": sum(units[(i, w_choice[i])]["breached"] is True for i in breach),
            "nearS": sum(units[(i, 0)]["near60"] is True for i in near),
            "nearW": sum(units[(i, w_choice[i])]["near60"] is True for i in near),
            "describeS": describe(rows, units, indices, s_choice, breach, near, "deltaS"),
            "describeW": describe(rows, units, indices, w_choice, breach, near, "deltaW")}


def _period_run(run, rows, period):
    details = dict(run["details"])
    details["trades"] = [t for t, r in zip(run["details"]["trades"], rows) if r["period"] == period]
    details["trace"] = [x for x in run["details"].get("trace") or []
                        if isinstance(x.get("date"), str) and d10.period_of(x["date"]) == period]
    return dict(run, details=details)


def stage_a(rows, run, raw_dir, bind, draws=DRAWS, seed=SEED):
    """Development first; the reference outcomes (and the reference parity of S) only past the gate: development
    SUPPORTED and both combined reference groups >= REF_MIN_GROUP."""
    assignments = null_assignments(rows, draws, seed)
    dev_idx = [i for i, r in enumerate(rows) if r["period"] == "dev" and r["group"] is not None]
    units, unreadable = trade_units(rows, run, raw_dir, dev_idx)
    dev = _summary(rows, units, dev_idx, assignments, "dev", bind["combined"]["dev"])
    dev["unreadable"] = unreadable
    dev["classification"] = classify(dev) if not dev["mismatch"] else ("CHECK FAILED", "observable sets differ")
    out = {"dev": dev, "reference": {"status": None, "result": None, "summary": None}}
    if dev["classification"][0] != "SUPPORTED":
        out["reference"]["status"] = f"not run: development is {dev['classification'][0]}"
        out["outcome"] = f"NOTHING ADVANCES (development {dev['classification'][0]})"
        return out
    if not bind["referenceThresholdMet"]:
        out["reference"]["status"] = (f"not run: development only (threshold: combined reference groups "
                                      f"{bind['combined']['ref']}, each must be >= {REF_MIN_GROUP})")
        out["outcome"] = "NOTHING ADVANCES (development only: reference threshold not met)"
        return out
    ref_run = _period_run(run, rows, "ref")
    problems = d10.parity_problems(ref_run, raw_dir) + d12.parity_problems(ref_run, raw_dir)
    if problems:
        # a failed check, not a research outcome: analyse() fails the run and hides the tables
        out["reference"].update(status="run", parityProblems=problems)
        out["outcome"] = "CHECK FAILED (S reference parity)"
        return out
    ref_idx = [i for i, r in enumerate(rows) if r["period"] == "ref" and r["group"] is not None]
    ref_units, ref_unreadable = trade_units(rows, run, raw_dir, ref_idx)
    ref = _summary(rows, ref_units, ref_idx, assignments, "ref", bind["combined"]["ref"])
    ref["unreadable"] = ref_unreadable
    result = reference_check(ref) if not ref["mismatch"] else ("FAIL", "observable sets differ")
    out["reference"].update(status="run", result=result, summary=ref)
    out["outcome"] = ("ADVANCE W to the E014 design" if result[0] == "PASS"
                      else f"NOTHING ADVANCES (reference check {result[0]}: {result[1]})")
    return out


# ---------------------------------------------------------------- analyse, checks, render, CLI

# The design's entry-time values (D014 revision 1, "Design-stage findings"; counts dev CALL, dev PUT, ref CALL,
# ref PUT). A difference fails the check.
EXPECTED = {
    "candidates": 19878, "trades": 111, "noWall": 0, "allTradable": True, "wInTheMoney": 0,
    "groups": {("dev", "CALL"): {"inside": 14, "beyond": 20}, ("dev", "PUT"): {"inside": 19, "beyond": 16},
               ("ref", "CALL"): {"inside": 6, "beyond": 9}, ("ref", "PUT"): {"inside": 1, "beyond": 26}},
    "far": {("dev", "CALL"): 5, ("dev", "PUT"): 4, ("ref", "CALL"): 5, ("ref", "PUT"): 10},
    "ties": {("dev", "CALL"): 3, ("dev", "PUT"): 1, ("ref", "CALL"): 0, ("ref", "PUT"): 1},
    "creditRatio": {("dev", "CALL"): 1.07, ("dev", "PUT"): 0.99, ("ref", "CALL"): 1.08, ("ref", "PUT"): 1.18},
    "crossings": {"dev": 5, "ref": 1},
}


def expected_values(bind, trades, candidates):
    """The entry-time values compared with EXPECTED (credit ratios rounded to 2 decimals); candidates is the number
    of trace candidates the pricer parity actually checked."""
    return {"candidates": candidates, "trades": trades, "noWall": bind["noWall"], "allTradable": bind["allTradable"],
            "wInTheMoney": bind["wInTheMoney"], "groups": bind["groups"], "far": bind["far"], "ties": bind["ties"],
            "creditRatio": {c: (None if v is None else round(v, 2)) for c, v in bind["creditRatio"].items()},
            "crossings": bind["crossings"]}


_D12_LOAD_CANDLES = d12.load_candles


@contextlib.contextmanager
def _guarded_d12_loader():
    """d12.parity_problems reads candles through d12.load_candles, which has no read guard of its own. During
    analyse() it is wrapped: a date after d10.LAST_DATA_DATE raises d10.ReadGuardError, and every read is recorded in
    d10.READ_DATES."""
    inner = d12.load_candles

    def guarded(raw_dir, date):
        if date > d10.LAST_DATA_DATE:
            raise d10.ReadGuardError(f"{date} is after {d10.LAST_DATA_DATE}: its candle file must not be read")
        d10.READ_DATES.append(date)
        return inner(raw_dir, date)
    d12.load_candles = guarded
    try:
        yield
    finally:
        d12.load_candles = inner


def analyse(run, raw_dir, path="", preview=False, expected=None, draws=DRAWS):
    with _guarded_d12_loader():
        return _analyse(run, raw_dir, path, preview, expected, draws)


def _analyse(run, raw_dir, path, preview, expected, draws):
    """The whole report. When a check fails, "ok" is False and only the inputs and checks are kept. In preview only
    entry-time values are computed (no candle is read)."""
    expected = EXPECTED if expected is None else expected
    del d10.READ_DATES[:]
    check = d12._check
    report = {"inputs": [("control", d12.run_name(run), path, len(run["details"]["trades"]),
                          len(run["details"].get("trace") or []))],
              "rawDir": str(raw_dir), "preview": preview, "checks": []}
    checks = report["checks"]
    dates = d10._run_dates(run)
    late = [x for x in dates if x > d10.LAST_DATA_DATE]
    checks.append(check("data range", [f"{x}: after {d10.LAST_DATA_DATE}" for x in late],
                        f"last trade and trace date {dates[-1] if dates else '-'} <= {d10.LAST_DATA_DATE}"))
    time, params = pricing_of(run)
    slippage = run["strategy"]["settings"]["slippage"]
    pricer_problems, checked = pricer_parity(run)
    checks.append(check("pricer parity (trace candidates)", pricer_problems,
                        f"{checked} candidates checked; price and short delta equal the port"))
    checks.append(check(f"S parity ({len(run['details']['trades'])} trades)",
                        s_parity_problems(run, time, params, slippage),
                        "strikes, entryPrice, entryFill and shortDelta match the entry step and the port"))
    rows = entry_rows(run, time, params) if not late else []
    bind = binding(rows, slippage)
    got = expected_values(bind, len(rows), checked)
    checks.append(check("entry-time values", [f"{k}: {got[k]} != expected {v}" for k, v in expected.items()
                                              if got.get(k) != v], "as in the design"))
    if not preview and all(c[1] == "PASS" for c in checks):
        dev_run = _period_run(run, rows, "dev")
        n_dev = len(dev_run["details"]["trades"])
        checks.append(check("S development horizon parity", d10.parity_problems(dev_run, raw_dir),
                            f"{n_dev} development trades"))
        checks.append(check("S development measures parity", d12.parity_problems(dev_run, raw_dir),
                            f"{n_dev} development trades"))
    report["ok"] = all(c[1] == "PASS" for c in checks)
    if report["ok"]:
        report.update(binding=bind, nullCredit=null_credit(rows, null_assignments(rows, draws, SEED)), draws=draws)
        if not preview:
            stage = stage_a(rows, run, raw_dir, bind, draws=draws, seed=SEED)
            mismatch = stage["dev"]["mismatch"] + ((stage["reference"]["summary"] or {}).get("mismatch") or [])
            checks.append(check("observable sets are strike-independent", mismatch, "S, W and both shifts agree"))
            ref_parity = stage["reference"].get("parityProblems")
            if ref_parity is not None:
                checks.append(check("S reference horizon and measures parity", ref_parity, ""))
            report["ok"] = not mismatch and not ref_parity
            report["stageA"] = stage if report["ok"] else None
            report["draws"] = draws
    read = sorted(set(d10.READ_DATES))
    checks.append(check("raw files read", [x for x in read if x > d10.LAST_DATA_DATE],
                        f"{len(read)} dates read, none after {d10.LAST_DATA_DATE}"))
    report["ok"] = report["ok"] and checks[-1][1] == "PASS"
    if not report["ok"]:
        for key in ("binding", "nullCredit", "stageA"):
            report.pop(key, None)
    return report


_table = d10._table
CELL_NAMES = {("dev", "CALL"): "dev CALL", ("dev", "PUT"): "dev PUT", ("ref", "CALL"): "ref CALL",
              ("ref", "PUT"): "ref PUT"}


def _fmt(x, digits=4):
    return "-" if x is None else f"{x:.{digits}f}" if isinstance(x, float) else str(x)


def _summary_lines(s):
    out = _table(["", "S", "W", "null median", "null 10th pct"],
                 [["M (breaches + near-60 events)", s["mS"], s["mW"], _fmt(s["nullMedian"]), _fmt(s["nullP10"])],
                  ["breaches (breach set)", s["breachS"], s["breachW"], "", ""],
                  ["near-60 events (near-60 set)", s["nearS"], s["nearW"], "", ""],
                  ["M, CALL", s["sideS"]["CALL"], s["sideW"]["CALL"], "", ""],
                  ["M, PUT", s["sideS"]["PUT"], s["sideW"]["PUT"], "", ""],
                  ["ITM at close", s["itmS"], s["itmW"], "", ""],
                  ["total model credit", _fmt(s["creditS"]), _fmt(s["creditW"]), "", ""]])
    ds, dw = s["describeS"], s["describeW"]
    out += ["Descriptive (not criteria):", ""]
    out += _table(["", "S", "W"],
                  [["initial distance, points (median)", _fmt(ds["initialPtsMedian"], 2),
                    _fmt(dw["initialPtsMedian"], 2)],
                   ["initial distance, entry EM (median)", _fmt(ds["initialEmMedian"], 3),
                    _fmt(dw["initialEmMedian"], 3)],
                   ["minimum distance, points (median, complete paths)", _fmt(ds["minDistPtsMedian"], 2),
                    _fmt(dw["minDistPtsMedian"], 2)],
                   ["minimum distance, EM (median, complete paths)", _fmt(ds["minDistEmMedian"], 3),
                    _fmt(dw["minDistEmMedian"], 3)],
                   ["short |delta| (median)", _fmt(ds["absDeltaMedian"], 4), _fmt(dw["absDeltaMedian"], 4)],
                   ["near-strike bars (<= 0.25 EM, complete paths)", ds["nearBars"], dw["nearBars"]],
                   ["close observable / excluded", f"{ds['closeObservable']} / {ds['closeExcluded']}",
                    f"{dw['closeObservable']} / {dw['closeExcluded']}"]]
                  + [[f"{side} trades / breach set / near-60 set",
                      " / ".join(str(ds["sides"][side][k]) for k in ("trades", "breachSet", "nearSet")),
                      " / ".join(str(dw["sides"][side][k]) for k in ("trades", "breachSet", "nearSet"))]
                     for side in ("CALL", "PUT")])
    out += [f"Trades {s['trades']} (combined groups {s['combined']}); breach set {s['breachSet']}, near-60 set "
            f"{s['nearSet']}; unreadable raw days {len(s.get('unreadable') or [])}. Tail share p = {s['p']} "
            f"({float(s['p']):.4f}), ties included.", ""]
    return out


def render(report):
    out = ["# D014 strike selection, stage A", "", "## Inputs", ""]
    out += _table(["Run", "Run ID", "File", "Trades", "Trace rows"], [list(r) for r in report["inputs"]])
    out += [f"Raw files: {report['rawDir']}; mode: {'preview (entry-time values only)' if report['preview'] else 'full'}",
            "", "## Checks", ""]
    out += _table(["Check", "Result", "Detail"], [list(c) for c in report["checks"]])
    out += [f"Checks: {'PASS' if report['ok'] else 'FAIL'}", ""]
    if not report["ok"]:
        out += ["A check failed: no tables are produced."]
        return "\n".join(out) + "\n"
    b, nc = report["binding"], report["nullCredit"]
    out += ["## Binding preview (entry-time values only)", "",
            "Groups by version 3's wall comparison (CALL S >= callWall, PUT S <= putWall; a tie is beyond):", ""]
    out += _table(["Cell", "inside", "beyond", "wall on the far side of spot", "ties", "credit W / S"],
                  [[CELL_NAMES[c], b["groups"][c]["inside"], b["groups"][c]["beyond"], b["far"][c], b["ties"][c],
                    _fmt(b["creditRatio"][c], 3)] for c in CELLS])
    out += _table(["Period", "inside (combined)", "beyond (combined)"],
                  [[p, b["combined"][p]["inside"], b["combined"][p]["beyond"]] for p in ("dev", "ref")])
    out += [f"Reference threshold (each combined reference group >= {REF_MIN_GROUP}): "
            f"{'met' if b['referenceThresholdMet'] else 'not met'}.",
            f"Wall crossings (W on the other side of the wall from S): dev {b['crossings']['dev']}, ref "
            f"{b['crossings']['ref']}. Trades without a usable wall: {b['noWall']}.",
            f"W tradable (credit - slippage > 0) on every trade: {'yes' if b['allTradable'] else 'no'}; smallest "
            f"{_fmt(b['minNet'], 3)}. W in the money at entry: {b['wInTheMoney']}.", "",
            f"Total model credit of S, W and the null ({report['draws']:,} shuffles of the same +5/-5 moves per period "
            "and side; nearest-rank percentiles):",
            ""]
    out += _table(["Period", "S", "W", "null 10th pct", "null median", "null 90th pct"],
                  [[p, _fmt(nc[p]["S"]), _fmt(nc[p]["W"]), _fmt(nc[p]["p10"]), _fmt(nc[p]["median"]),
                    _fmt(nc[p]["p90"])] for p in ("dev", "ref")])
    if report["preview"]:
        out += ["Preview: entry-time values only; no outcome is computed."]
        return "\n".join(out) + "\n"
    a = report["stageA"]
    out += ["## Development", ""] + _summary_lines(a["dev"])
    out += _table(["Classification", "Reason"], [list(a["dev"]["classification"])])
    out += ["## Reference", "", f"Status: {a['reference']['status']}", ""]
    if a["reference"]["summary"] is not None:
        out += _summary_lines(a["reference"]["summary"])
    if a["reference"]["result"] is not None:
        out += _table(["Reference check", "Reason"], [list(a["reference"]["result"])])
    out += ["## Outcome", "", a["outcome"]]
    return "\n".join(out) + "\n"


def main(argv):
    parser = argparse.ArgumentParser(prog="d014-strike-selection.py", description=__doc__.split("\n")[0])
    parser.add_argument("--control", required=True)
    parser.add_argument("--raw-dir", required=True)
    parser.add_argument("--preview", action="store_true", help="entry-time values only; no outcome is computed")
    try:
        args = parser.parse_args(argv)
    except SystemExit as e:
        return 0 if e.code == 0 else 2
    try:
        if not Path(args.raw_dir).is_dir():
            raise ValueError(f"--raw-dir is not a directory: {args.raw_dir}")
        with open(args.control, encoding="utf-8") as f:
            run = json.load(f)
        report = analyse(run, args.raw_dir, args.control, preview=args.preview)
        text = render(report)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, d10.ReadGuardError) as e:
        print(f"error: {type(e).__name__}: {e}", file=sys.stderr)
        return 2
    print(text)
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
