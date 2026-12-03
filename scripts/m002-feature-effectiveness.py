"""M002 independent feature effectiveness (read only; development dates only).

At fixed times (10:30, 11:00, 12:00, 13:00) and horizons (60 minutes, to 15:45), measures each indicator's rank
association with the SPX direction (R) and the two-sided adverse move (X), in the EM and percent scales, with
partial correlations over simple benchmarks, and classifies each feature by the frozen order. Signal at T (the
engine's trace facts, TICK by the same as-of rule); outcomes from T + 5 (the close of the bar labelled T).
Design: strategies/odte-spx-credit-spread/research/M002-feature-effectiveness.md (revision 2).

Only a development-only copy reaches the outcome functions; both candle loaders and the TICK point reader refuse dates
after 2026-08-31. --preview reads entry conditions, candle validity and feature values only.

Limitation: point and candle labels are floored to the minute; the engine keeps seconds when comparing with T, so a
label such as 10:30:30 would count as 10:30 here. The development data has HH:MM labels only.
"""

import argparse
import importlib.util
import json
import math
import random
import statistics
import sys
from pathlib import Path


def _load(name, filename):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(filename))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


m001 = _load("m001_strategy_edge", "m001-strategy-edge.py")
d10 = m001.d10
d12 = d10.d12
DEV_LAST = m001.DEV_LAST

TIMES = ("10:30", "11:00", "12:00", "13:00")
HORIZONS = (60, "exitBy")
EXIT_BY_MIN = 15 * 60 + 45
MIN_DAYS = 60
MIN_CELLS = 6
DRAWS = 2000
SEED = 20261202
DISCARD_LIMIT = 0.05
COLLINEAR = 0.95
TICK_MAX_AGE = 10

DIRECTION = ("vwap_dev", "spx_chg30_em", "spx_from_open", "spx_range_pos", "vix_from_open_neg", "vix_chg15_neg",
             "vix_chg30_neg", "add", "add_chg15", "add_chg30", "tick", "tick_mean30", "wall_skew")
RISK = ("abs_spx_chg30_em", "trend_eff", "opening_range_em", "abs_vwap_dev", "vix", "abs_vix_chg30", "abs_add",
        "abs_tick_mean30", "nearest_wall")
BENCHMARK = "vwap_dev"
CONTROLS = {"direction": ("vwap_dev", "vwap_dev"), "risk": ("rvi", "rv")}  # (EM-scale control, raw-scale control)


# ---------------------------------------------------------------- times, windows, raw points

def _min(text):
    s = d12._seconds(text)
    if s is None:
        raise ValueError(f"not a time: {text!r}")
    return s // 60


def window(t, horizon):
    """(start label, window bar labels, end bar label, H in minutes). The window runs from t + 5 to its end."""
    end = t + 5 + 60 if horizon == 60 else EXIT_BY_MIN
    labels = list(range(t + 5, end, 5))
    return t, labels, end - 5, end - (t + 5)


def read_points(raw_dir, date):
    """The day's TICK points [{"min", "tick"}] from other_indexes_history; refuses dates after DEV_LAST."""
    if date > DEV_LAST:
        raise d10.ReadGuardError(f"{date} is after {DEV_LAST}: M002 reads development dates only")
    d10.READ_DATES.append(date)
    with open(Path(raw_dir, f"{date}.json"), encoding="utf-8") as f:
        content = json.load(f)
    out = []
    for p in ((content.get("market_data") or {}).get("other_indexes_history") or []):
        if not isinstance(p, dict):
            continue
        t, v = d12._seconds(str(p.get("time", ""))), p.get("tick")
        if t is not None and isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v):
            out.append({"min": t // 60, "tick": float(v)})
    return out


def index_candles(candles):
    """{minute: the first valid bar with that label}, so the per-label lookups are constant time."""
    out = {}
    for c in candles:
        m_ = d10._minute(c[0])
        if m_ not in out and d10.valid_bar(c):
            out[m_] = c
    return out


def _bar(candles, minute):
    """The valid bar labelled `minute`; candles is a list of bars or an index from index_candles."""
    if isinstance(candles, dict):
        return candles.get(minute)
    return next((c for c in candles if d10._minute(c[0]) == minute and d10.valid_bar(c)), None)


# ---------------------------------------------------------------- base sample, features, observability

def _status(row, item):
    return ((row.get("quality") or {}).get(item) or {}).get("status")


def base_ok(row, candles, t):
    """(ok, reason): SPX and VIX VALID; the T - 5 bar valid with its close equal to facts.spx; the T bar valid."""
    if _status(row, "spx") != "VALID" or _status(row, "vix") != "VALID":
        return False, "spx or vix not VALID"
    prev = _bar(candles, t - 5)
    spx = (row.get("facts") or {}).get("spx")
    if prev is None or not isinstance(spx, (int, float)) or abs(prev[3] - spx) > 1e-9:
        return False, "engine SPX is not the T - 5 bar's close"
    if _bar(candles, t) is None:
        return False, "T bar missing or invalid"
    return True, None


def _num(v):
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) else None


def features(row, points, t):
    """All direction and risk features at T (signed: + = bullish), with the controls and the gamma regime."""
    f = row.get("facts") or {}
    g = {k: _num(f.get(k)) for k in ("spxChange30mEm", "changeFromOpenPct", "rallyFromLowEm", "dropFromHighEm",
                                     "trendEfficiency30m", "openingRangeEm", "spxVsVwapPct", "vixChange",
                                     "vixChange15mPct", "vixChange30mPct", "vix", "add", "addChange15m",
                                     "addChange30mStrict", "distCallWallPts", "distPutWallPts", "emDay",
                                     "realizedVsImplied30m", "realizedVol30m")}
    add_ok = _status(row, "add") == "VALID"
    walls_ok = _status(row, "walls") == "VALID"

    def neg(x):
        return None if x is None else -x

    def absv(x):
        return None if x is None else abs(x)

    ticks = [p for p in points if p["min"] <= t]
    latest = None
    for p in ticks:                                     # the last point of the latest minute, as the engine
        if latest is None or p["min"] >= latest["min"]:
            latest = p
    tick = latest["tick"] if latest and t - latest["min"] <= TICK_MAX_AGE else None
    grid = {p["min"]: p["tick"] for p in ticks if t - 30 <= p["min"] <= t and (t - p["min"]) % 5 == 0}
    tick_mean = statistics.fmean(grid.values()) if len(grid) >= 5 else None
    em = g["emDay"]
    dc, dp = g["distCallWallPts"], g["distPutWallPts"]
    walls = walls_ok and dc is not None and dp is not None and em is not None and em > 0
    out = {
        "vwap_dev": g["spxVsVwapPct"],
        "spx_chg30_em": g["spxChange30mEm"],
        "spx_from_open": g["changeFromOpenPct"],
        "spx_range_pos": None if g["rallyFromLowEm"] is None or g["dropFromHighEm"] is None
        else g["rallyFromLowEm"] - g["dropFromHighEm"],
        "vix_from_open_neg": neg(g["vixChange"]),
        "vix_chg15_neg": neg(g["vixChange15mPct"]),
        "vix_chg30_neg": neg(g["vixChange30mPct"]),
        "add": g["add"] if add_ok else None,
        "add_chg15": g["addChange15m"] if add_ok else None,
        "add_chg30": g["addChange30mStrict"] if add_ok else None,
        "tick": tick,
        "tick_mean30": tick_mean,
        "wall_skew": (abs(dc) - abs(dp)) / em if walls else None,
        "abs_spx_chg30_em": absv(g["spxChange30mEm"]),
        "trend_eff": g["trendEfficiency30m"],
        "opening_range_em": g["openingRangeEm"],
        "abs_vwap_dev": absv(g["spxVsVwapPct"]),
        "vix": g["vix"],
        "abs_vix_chg30": absv(g["vixChange30mPct"]),
        "abs_add": absv(g["add"]) if add_ok else None,
        "abs_tick_mean30": absv(tick_mean),
        "nearest_wall": min(abs(dc), abs(dp)) / em if walls else None,
        "rvi": g["realizedVsImplied30m"],
        "rv": g["realizedVol30m"],
        "gamma": (f.get("gammaRegime") if walls_ok else None),
    }
    return out


def observable_r(candles, t, horizon):
    _, _, end_label, _ = window(t, horizon)
    return _bar(candles, t) is not None and _bar(candles, end_label) is not None


def observable_x(candles, t, horizon):
    _, labels, _, _ = window(t, horizon)
    return _bar(candles, t) is not None and all(_bar(candles, x) is not None for x in labels)


# ---------------------------------------------------------------- outcomes

def outcomes(row, candles, t, horizon):
    """R and X in both scales; each None when not observable. Start = close of the bar labelled T (at T + 5)."""
    f = row["facts"]
    spx, vix = f["spx"], f["vix"]
    _, labels, end_label, h = window(t, horizon)
    em = spx * vix / 100 * math.sqrt(h / (252 * 390))
    start = _bar(candles, t)
    out = {"R_em": None, "R_pct": None, "X_em": None, "X_pct": None}
    if start is None:
        return out
    s0 = start[3]
    end = _bar(candles, end_label)
    if end is not None:
        move = end[3] - s0
        out["R_em"], out["R_pct"] = move / em, move / spx * 100
    ws = [_bar(candles, x) for x in labels]
    if all(w is not None for w in ws):
        exc = max(max(w[1] for w in ws) - s0, s0 - min(w[2] for w in ws))
        out["X_em"], out["X_pct"] = exc / em, exc / spx * 100
    return out


# ---------------------------------------------------------------- rank statistics

def ranks(values):
    order = sorted(range(len(values)), key=lambda i: values[i])
    r = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and values[order[j + 1]] == values[order[i]]:
            j += 1
        avg = (i + j) / 2 + 1
        for k in range(i, j + 1):
            r[order[k]] = avg
        i = j + 1
    return r


def _pearson(x, y):
    if len(x) < 3:
        return None
    mx, my = statistics.fmean(x), statistics.fmean(y)
    sxx = sum((a - mx) ** 2 for a in x)
    syy = sum((b - my) ** 2 for b in y)
    if sxx <= 1e-12 or syy <= 1e-12:
        return None
    return sum((a - mx) * (b - my) for a, b in zip(x, y)) / math.sqrt(sxx * syy)


def spearman(x, y):
    return _pearson(ranks(list(x)), ranks(list(y)))


def _residuals(v, z):
    mz, mv = statistics.fmean(z), statistics.fmean(v)
    szz = sum((c - mz) ** 2 for c in z)
    if szz <= 1e-12:
        return None
    beta = sum((c - mz) * (a - mv) for a, c in zip(v, z)) / szz
    return [a - mv - beta * (c - mz) for a, c in zip(v, z)]


def _collinear(x, z):
    """True when rank(x) regressed on rank(z) leaves (numerically) no residual: the partial is undefined."""
    e = _residuals(ranks(list(x)), ranks(list(z)))
    return e is None or sum(v * v for v in e) <= 1e-9 * len(e)


def partial_spearman(x, y, z):
    """Pearson correlation of the residuals of rank(x) and rank(y), each regressed on rank(z); None if undefined."""
    rx, ry, rz = ranks(list(x)), ranks(list(y)), ranks(list(z))
    ex, ey = _residuals(rx, rz), _residuals(ry, rz)
    if ex is None or ey is None:
        return None
    return _pearson(ex, ey)


def draw_days(days, draws, rng):
    return [[rng.choice(days) for _ in days] for _ in range(draws)]


def resample_cell(cell, draw):
    """cell: {day: tuple of values}; the drawn days in the cell, duplicates kept; returns columns."""
    rows = [cell[d] for d in draw if d in cell]
    return tuple(list(col) for col in zip(*rows)) if rows else ()


def _required(cols):
    """Every correlation a cell needs, EM rho first: (x, y_em) -> rho EM; (x, y_em, y_pct) -> both raw rhos (the
    benchmark); (x, y_em, y_pct, z_em, z_pct) -> both raw rhos and both partials. None in the list = undefined."""
    out = [spearman(cols[0], cols[1])]
    if len(cols) >= 3:
        out.append(spearman(cols[0], cols[2]))
    if len(cols) == 5:
        out += [partial_spearman(cols[0], cols[1], cols[3]), partial_spearman(cols[0], cols[2], cols[4])]
    return out


def bootstrap_rho(cells, draws, rng):
    """cells: {cell: {day: values}} (see _required). Resamples whole days from the union, keeps the cells fixed; a
    resample in which any required correlation of any cell is undefined is discarded. The interval is over the mean
    EM rho. Returns {"values", "discarded"}."""
    days = sorted({d for c in cells.values() for d in c})
    values, discarded = [], 0
    for draw in draw_days(days, draws, rng):
        rhos = []
        for c in cells.values():
            cols = resample_cell(c, draw)
            req = _required(cols) if cols else [None]
            if any(r is None for r in req):
                break
            rhos.append(req[0])
        if len(rhos) != len(cells):
            discarded += 1
            continue
        values.append(statistics.fmean(rhos))
    return {"values": values, "discarded": discarded}


def _rank_pct(values, q):
    v = sorted(values)
    return v[max(0, math.ceil(q * len(v)) - 1)] if v else None


def _sign(x):
    return 0 if x is None or x == 0 else (1 if x > 0 else -1)


def classify(s):
    """The frozen order. s holds question, benchmark, locked, undefined, discarded, draws, rho_em, lo, hi,
    same_sign, partial_em, rho_pct, partial_pct."""
    if s["locked"] < MIN_CELLS or s["undefined"] > 0 or s["discarded"] > DISCARD_LIMIT * s["draws"]:
        return "INSUFFICIENT", (f"locked cells {s['locked']}, undefined {s['undefined']}, discarded resamples "
                                f"{s['discarded']} of {s['draws']}")
    sg = _sign(s["rho_em"])
    strength = (abs(s["rho_em"]) >= 0.10 and (s["lo"] > 0 or s["hi"] < 0) and s["same_sign"] >= MIN_CELLS
                and (s["benchmark"] or (_sign(s["partial_em"]) == sg and abs(s["partial_em"]) >= 0.05)))
    p_rho = _sign(s["rho_pct"]) == sg and abs(s["rho_pct"]) >= 0.05
    p_partial = s["benchmark"] or (_sign(s["partial_pct"]) == sg and abs(s["partial_pct"]) >= 0.05)
    expected = s["question"] == "risk" or sg > 0
    if strength and p_rho and p_partial and expected:
        return "CANDIDATE", "S, P and E hold"
    if strength and p_rho and p_partial and not expected:
        return "REVERSED", "S and P hold with the sign opposite to the expected one"
    if strength:
        failed = [name for name, ok in (("raw-scale rho", p_rho), ("raw-scale partial", p_partial)) if not ok]
        return "SCALE-RELATED", "EM strength holds; failed: " + ", ".join(failed)
    if s["same_sign"] >= MIN_CELLS:
        return "WEAK", f"same sign in {s['same_sign']} locked cells, below the strength"
    return "NONE", f"same sign in {s['same_sign']} locked cells"


# ---------------------------------------------------------------- day records and cell locking (no outcomes)

def _t_text(t):
    return f"{t}:00"


def build_records(dev, raw_dir):
    """{(date, T): record} with the base status, the features and the observability per horizon (validity only)."""
    rows = {}
    for r in dev["details"]["trace"]:
        rows.setdefault(r["date"], {})[r["time"]] = r
    cache, records = {}, {}
    for date in sorted(rows):
        candles = d10._day_candles(cache, raw_dir, date)
        if isinstance(candles, Exception):
            for t in TIMES:
                records[(date, t)] = {"row": None, "base": False, "reason": "raw candles not readable"}
            continue
        points = read_points(raw_dir, date)
        candles = index_candles(candles)
        for t in TIMES:
            row = rows[date].get(_t_text(t))
            tm = _min(t)
            if row is None:
                records[(date, t)] = {"row": None, "base": False, "reason": "no trace row at T"}
                continue
            ok, reason = base_ok(row, candles, tm)
            records[(date, t)] = {"row": row, "candles": candles, "base": ok, "reason": reason,
                                  "feats": features(row, points, tm),
                                  "obsR": {h: observable_r(candles, tm, h) for h in HORIZONS},
                                  "obsX": {h: observable_x(candles, tm, h) for h in HORIZONS}}
    return records


def _controls(q, feat):
    return () if feat == BENCHMARK else CONTROLS[q]


def lock_cells(records):
    """{(question, feature, T, horizon): {"dates", "locked", "reason"}}, from feature, control and validity values
    only. The same function serves the preview and the scoring."""
    out = {}
    for q, feats in (("direction", DIRECTION), ("risk", RISK)):
        obs_key = "obsR" if q == "direction" else "obsX"
        for feat in feats:
            ctrls = _controls(q, feat)
            for t in TIMES:
                for h in HORIZONS:
                    dates = [d for (d, tt), rec in sorted(records.items()) if tt == t and rec["base"]
                             and rec["feats"][feat] is not None and rec[obs_key][h]
                             and all(rec["feats"][c] is not None for c in set(ctrls))]
                    reason = None
                    if len(dates) < MIN_DAYS:
                        reason = f"{len(dates)} common dates < {MIN_DAYS}"
                    else:
                        x = [records[(d, t)]["feats"][feat] for d in dates]
                        if len(set(x)) < 2:
                            reason = "feature constant"
                        for c in set(ctrls):
                            z = [records[(d, t)]["feats"][c] for d in dates]
                            if reason is None and (len(set(z)) < 2 or _collinear(x, z)):
                                reason = f"control {c} constant or collinear"
                            elif reason is None and q == "direction":
                                rz = spearman(x, z)
                                if rz is None or abs(rz) >= COLLINEAR:
                                    reason = f"|rho| with {c} >= {COLLINEAR}"
                    out[(q, feat, t, h)] = {"dates": dates, "locked": reason is None, "reason": reason}
    return out


# ---------------------------------------------------------------- scoring

def _score_feature(q, feat, cells, records, rng, draws):
    out_key = ("R_em", "R_pct") if q == "direction" else ("X_em", "X_pct")
    ctrl_em, ctrl_pct = _controls(q, feat) or (None, None)
    per_cell, boot_cells, mismatch, undefined, used = {}, {}, [], [], {}
    hit, terc = {}, {}
    for key, cell in cells.items():
        _, _, t, h = key
        vals = {}
        for d in cell["dates"]:
            rec = records[(d, t)]
            o = outcomes(rec["row"], rec["candles"], _min(t), h)
            if o[out_key[0]] is None or o[out_key[1]] is None:
                mismatch.append(f"{q} {feat} {t} {h} {d}: predicted observable, outcome missing")
                continue
            f = rec["feats"]
            vals[d] = (f[feat], o[out_key[0]], o[out_key[1]], f[ctrl_em] if ctrl_em else None,
                       f[ctrl_pct] if ctrl_pct else None)
        x = [v[0] for v in vals.values()]
        y_em = [v[1] for v in vals.values()]
        y_pct = [v[2] for v in vals.values()]
        r_em, r_pct = spearman(x, y_em), spearman(x, y_pct)
        p_em = partial_spearman(x, y_em, [v[3] for v in vals.values()]) if ctrl_em else None
        p_pct = partial_spearman(x, y_pct, [v[4] for v in vals.values()]) if ctrl_pct else None
        if r_em is None or r_pct is None or (ctrl_em and (p_em is None or p_pct is None)):
            undefined.append(f"{t} {h}")
        per_cell[(t, h)] = {"n": len(vals), "rho_em": r_em, "rho_pct": r_pct, "partial_em": p_em,
                            "partial_pct": p_pct}
        boot_cells[(t, h)] = {d: (v if ctrl_em else v[:3]) for d, v in vals.items()}
        used[(q, feat, t, h)] = sorted(vals)
        if q == "direction":
            pairs = [(_sign(v[0]), _sign(v[1])) for v in vals.values() if _sign(v[0]) and _sign(v[1])]
            hit[(t, h)] = sum(a == b for a, b in pairs) / len(pairs) if pairs else None
        else:
            order = sorted(vals.values(), key=lambda v: v[0])
            k = len(order) // 3
            if k:
                terc[(t, h)] = (statistics.median(v[1] for v in order[:k]),
                                statistics.median(v[1] for v in order[-k:]),
                                statistics.median(v[2] for v in order[:k]), statistics.median(v[2] for v in order[-k:]))

    def mean(name):
        xs = [c[name] for c in per_cell.values() if c[name] is not None]
        return statistics.fmean(xs) if xs else None
    rho_em = mean("rho_em")
    boot = bootstrap_rho(boot_cells, draws, rng) if boot_cells and not undefined else {"values": [], "discarded": 0}
    lo, hi = _rank_pct(boot["values"], 0.05), _rank_pct(boot["values"], 0.95)
    sg = _sign(rho_em)
    same = sum(1 for c in per_cell.values() if c["rho_em"] is not None and _sign(c["rho_em"]) == sg and sg)
    s = {"question": q, "benchmark": feat == BENCHMARK, "locked": len(cells), "undefined": len(undefined),
         "discarded": boot["discarded"], "draws": draws, "rho_em": rho_em,
         "lo": lo, "hi": hi, "same_sign": same,
         "partial_em": mean("partial_em"), "rho_pct": mean("rho_pct"), "partial_pct": mean("partial_pct")}
    result, detail = classify(s)
    return {"feature": feat, "stats": s, "class": result, "detail": detail, "cells": per_cell,
            "undefinedCells": undefined, "hit": hit, "terciles": terc, "usedDates": used}, mismatch


def _gamma(records):
    out = {}
    for t in TIMES:
        for h in HORIZONS:
            groups = {"positive": [], "other": []}
            for (d, tt), rec in records.items():
                if tt != t or not rec["base"] or not rec["obsX"][h] or rec["feats"]["gamma"] is None:
                    continue
                o = outcomes(rec["row"], rec["candles"], _min(t), h)
                if o["X_em"] is not None:
                    groups["positive" if rec["feats"]["gamma"] == "positive" else "other"].append(o["X_em"])
            out[(t, h)] = {g: (len(v), statistics.median(v) if v else None) for g, v in groups.items()}
    return out


def redundancy(records):
    """Feature pairs of one question with |Spearman| >= 0.7 in at least 3 of 4 times (entry-time values only)."""
    pairs = []
    for q, feats in (("direction", DIRECTION), ("risk", RISK)):
        for i, a in enumerate(feats):
            for b in feats[i + 1:]:
                hits = 0
                for t in TIMES:
                    xs = [(rec["feats"][a], rec["feats"][b]) for (d, tt), rec in records.items()
                          if tt == t and rec["base"] and rec["feats"][a] is not None and rec["feats"][b] is not None]
                    r = spearman([x for x, _ in xs], [y for _, y in xs]) if len(xs) >= 3 else None
                    hits += r is not None and abs(r) >= 0.7
                if hits >= 3:
                    pairs.append((q, a, b, hits))
    return pairs


# ---------------------------------------------------------------- analyse, render, CLI

def analyse(run, raw_dir, path="", preview=False, draws=DRAWS):
    del d10.READ_DATES[:]
    try:
        with m001.guarded_loaders():
            return _analyse(run, raw_dir, path, preview, draws)
    except d10.ReadGuardError as e:
        return {"inputs": [], "rawDir": str(raw_dir), "preview": preview, "ok": False,
                "checks": [("development read guard", "FAIL", str(e))]}


def _analyse(run, raw_dir, path, preview, draws):
    check = d12._check
    dev = m001.dev_run(run)
    report = {"inputs": [("control", d12.run_name(run), path, len(dev["details"]["trace"]))],
              "rawDir": str(raw_dir), "preview": preview, "checks": []}
    records = build_records(dev, raw_dir)
    locks = lock_cells(records)
    report["base"] = {t: _tally_reasons(rec for (d, tt), rec in records.items() if tt == t) for t in TIMES}
    report["tick"] = {t: (sum(1 for (d, tt), r in records.items() if tt == t and r["base"]
                              and r["feats"]["tick"] is not None),
                          sum(1 for (d, tt), r in records.items() if tt == t and r["base"]
                              and r["feats"]["tick_mean30"] is not None)) for t in TIMES}
    report["locks"] = {f"{q}|{f}|{t}|{h}": (len(v["dates"]), v["locked"], v["reason"])
                       for (q, f, t, h), v in locks.items()}
    report["redundancy"] = redundancy(records)
    checks = report["checks"]
    if not preview:
        results, mismatch, scored = {"direction": [], "risk": []}, [], {}
        for q, feats in (("direction", DIRECTION), ("risk", RISK)):
            for feat in feats:
                cells = {k: v for k, v in locks.items() if k[0] == q and k[1] == feat and v["locked"]}
                res, mm = _score_feature(q, feat, cells, records, random.Random(SEED), draws)
                scored.update(res["usedDates"])
                results[q].append(res)
                mismatch += mm
        again = {k: v for k, v in lock_cells(records).items() if v["locked"]}
        diff = []
        for k in sorted(set(again) | set(scored), key=str):
            a, b = set(again[k]["dates"]) if k in again else set(), set(scored.get(k, ()))
            if a != b:
                diff.append(f"{' '.join(map(str, k))}: locked only {sorted(a - b)}, scored only {sorted(b - a)}")
        checks.append(check("locked cells identical in the preview and the scoring", diff,
                            f"{len(scored)} locked cells; the dates each scoring cell used equal the dates "
                            "re-locked from entry-time values"))
        report["results"] = results
        report["gamma"] = _gamma(records)
        checks.append(check("observability predicate agrees with the outcome functions", mismatch,
                            "every locked day had its outcome"))
    read = sorted(set(d10.READ_DATES))
    checks.append(check("raw files read", [x for x in read if x > DEV_LAST],
                        f"{len(read)} dates read, none after {DEV_LAST}"))
    report["ok"] = all(c[1] == "PASS" for c in checks)
    if not report["ok"]:
        report.pop("results", None)
    return report


def _tally_reasons(recs):
    out = {}
    for rec in recs:
        key = "base sample" if rec["base"] else rec["reason"]
        out[key] = out.get(key, 0) + 1
    return out


_table = d10._table


def _f(x, digits=3):
    return "-" if x is None else f"{x:.{digits}f}" if isinstance(x, float) else str(x)


def render(report):
    out = ["# M002 independent feature effectiveness", "", "## Inputs", ""]
    out += _table(["Run", "Run ID", "File", "Dev trace rows"], [list(r) for r in report["inputs"]])
    out += [f"Raw files: {report['rawDir']}; mode: {'preview' if report['preview'] else 'full'}; development dates "
            f"only (..{DEV_LAST}); signal at T, outcomes from T + 5", "", "## Checks", ""]
    out += _table(["Check", "Result", "Detail"], [list(c) for c in report["checks"]])
    out += [f"Checks: {'PASS' if report['ok'] else 'FAIL'}", ""]
    if not report["ok"]:
        out.append("A check failed: no tables are produced.")
        return "\n".join(out) + "\n"
    out += ["## Base sample per time (SPX and VIX VALID, SPX = the T - 5 bar's close, T bar valid)", ""]
    out += _table(["Time", "Days by status"], [[t, report["base"][t]] for t in TIMES])
    out += _table(["Time", "base days with tick", "base days with tickMean30"],
                  [[t, *report["tick"][t]] for t in TIMES])
    out += ["## Locked cells (common dates; locked = at least 60 and defined from feature and control values)", ""]
    rows = []
    for q, feats in (("direction", DIRECTION), ("risk", RISK)):
        for feat in feats:
            cells = [report["locks"][f"{q}|{feat}|{t}|{h}"] for t in TIMES for h in HORIZONS]
            rows.append([q, feat, sum(1 for c in cells if c[1]),
                         " ".join(f"{c[0]}{'' if c[1] else '*'}" for c in cells),
                         "; ".join(sorted({c[2] for c in cells if c[2] and not c[2].endswith(f"< {MIN_DAYS}")}))
                         or "-"])
    out += _table(["Question", "Feature", "locked cells", "common dates per cell (* = not locked)",
                   "other lock reasons"], rows)
    out.append("Cells in order: " + ", ".join(f"{t}/{h}" for t in TIMES for h in HORIZONS) + ".")
    out.append("")
    out += ["## Redundancy (|rho| >= 0.7 in at least 3 of 4 times; entry-time values)", ""]
    out += (_table(["Question", "Feature A", "Feature B", "times"], [list(p) for p in report["redundancy"]])
            if report["redundancy"] else ["None.", ""])
    if "results" not in report:
        out.append("Preview: no outcome is computed.")
        return "\n".join(out) + "\n"
    for q in ("direction", "risk"):
        title = ("## Direction (R = signed move from T + 5, EM and percent scales; partial over the continuous VWAP "
                 "deviation)" if q == "direction" else
                 "## Adverse move (X = two-sided max excursion from T + 5; partial over realized/implied (EM) and "
                 "realized vol (percent))")
        out += [title, ""]
        out += _table(["Feature", "cells", "rho EM [90% CI]", "same sign", "partial EM", "rho %", "partial %",
                       "discarded", "undefined cells", "Result", "Detail"],
                      [[r["feature"] + (" (benchmark)" if r["stats"]["benchmark"] else ""), r["stats"]["locked"],
                        f"{_f(r['stats']['rho_em'])} [{_f(r['stats']['lo'])}, {_f(r['stats']['hi'])}]",
                        r["stats"]["same_sign"], _f(r["stats"]["partial_em"]), _f(r["stats"]["rho_pct"]),
                        _f(r["stats"]["partial_pct"]), r["stats"]["discarded"],
                        ", ".join(r["undefinedCells"]) or "-", r["class"], r["detail"]]
                       for r in report["results"][q]])
        out += [f"Per-cell rho (EM), cells in order {', '.join(f'{t}/{h}' for t in TIMES for h in HORIZONS)}:", ""]
        out += _table(["Feature", "rho per locked cell (n)"],
                      [[r["feature"], " ".join(f"{t}/{h}:{_f(c['rho_em'], 2)}({c['n']})"
                                               for (t, h), c in r["cells"].items())] for r in report["results"][q]])
        if q == "direction":
            out += ["Hit rate per locked cell: share of days where sign(feature) = sign(R) (zeros left out):", ""]
            out += _table(["Feature", "hit rate per locked cell"],
                          [[r["feature"], " ".join(f"{t}/{h}:{_f(v, 2)}" for (t, h), v in r["hit"].items()) or "-"]
                           for r in report["results"][q]])
        else:
            out += ["Terciles per locked cell: median X in the bottom and top feature terciles "
                    "(EM bottom/top; percent bottom/top):", ""]
            out += _table(["Feature", "per locked cell"],
                          [[r["feature"], " ".join(f"{t}/{h}:{_f(v[0], 2)}/{_f(v[1], 2)};{_f(v[2], 3)}/{_f(v[3], 3)}"
                                                   for (t, h), v in r["terciles"].items()) or "-"]
                           for r in report["results"][q]])
    out += ["## Ranking (CANDIDATE, then WEAK; by |rho EM| within each)", ""]
    ranked = [[q, r["feature"], r["class"], _f(r["stats"]["rho_em"])]
              for q in ("direction", "risk")
              for cls in ("CANDIDATE", "WEAK")
              for r in sorted((x for x in report["results"][q] if x["class"] == cls),
                              key=lambda x: -abs(x["stats"]["rho_em"] or 0))]
    out += _table(["Question", "Feature", "Result", "rho EM"], ranked) if ranked else ["None.", ""]
    out += ["## Gamma regime (descriptive): median X (EM) by regime", ""]
    out += _table(["Cell", "positive (n, median)", "other (n, median)"],
                  [[f"{t}/{h}", f"{v['positive'][0]}, {_f(v['positive'][1])}", f"{v['other'][0]}, {_f(v['other'][1])}"]
                   for (t, h), v in report["gamma"].items()])
    return "\n".join(out) + "\n"


def main(argv):
    parser = argparse.ArgumentParser(prog="m002-feature-effectiveness.py", description=__doc__.split("\n")[0])
    parser.add_argument("--control", required=True)
    parser.add_argument("--raw-dir", required=True)
    parser.add_argument("--preview", action="store_true",
                        help="entry conditions, candle validity and feature values only")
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
    except (OSError, ValueError, KeyError, TypeError) as e:
        print(f"error: {type(e).__name__}: {e}", file=sys.stderr)
        return 2
    print(text)
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
