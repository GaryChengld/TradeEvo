"""M011 Phase 2 exploration scoring: E020 (X1, the strike-touch stop) against v3 in the four pricing cells.

Design: strategies/odte-spx-credit-spread/research/M011-v3-improvement-priorities.md, sections 6.1, 6.3 and 6.4, with
the extra reporting the user asked for in A025 section 7. Everything is exploratory.

Order: every check runs first (run manifests and configs, v3 equal to A024, E020 entries equal to v3, the touch timing
recomputed from the raw candles, unchanged exits where X1 does not act, no file after 2026-11-24). Nothing is written
when a check fails. Outputs are create-only.

    python scripts/m011-exploration.py --run v3:1-1=PATH ... --run E020:1.0-0.6=PATH \
        --results-dir DIR --raw-dir DIR --commit SHORT --out strategies/.../experiments/E020/result-SHORT
"""
import argparse
import copy
import hashlib
import importlib.util
import json
import math
import statistics
import sys
from pathlib import Path

import numpy as np


def _load(name, filename):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(filename))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


m11 = _load("m011_v3_diagnosis", "m011-v3-diagnosis.py")
e15 = _load("e015_cross_divergence", "e015-cross-divergence.py")
d10 = m11.d10
cmp = e15.cmp

REPO = m11.REPO
LAST_OPEN = m11.LAST_OPEN
CELLS = m11.CELLS
PERIODS = m11.PERIODS
PERIOD_NAMES = m11.PERIOD_NAMES
LABELS = ("v3", "E020")
STOP = "STOP_LOSS"
EXIT_BY = 15 * 60 + 45
BAR = 5
LATE_OK = ("DATA_INSUFFICIENT", "INVALID_PRICE")
PARITY_FIELDS = ("exitTime", "exitReason", "exitFill", "netPnl", "holdMinutes")
BOOT_B = 20000
BOOT_BLOCK = 5
BOOT_SEED = 20261203
CHANGES = ("stop same time", "stop delayed", "stop earlier", "stop cancelled", "new stop", "other change",
           "unchanged")
CLASSES = ("T", "L", "M", "N", "U", "not stopped (v3)")
BASE = "1-1"
WITHHELD = "WITHHELD (manual review)"

_S = "strategies/odte-spx-credit-spread/"
_TAGS = {"0.6-0.6": "a0.6-b0.6", "0.6-1.0": "a0.6-b1.0", "1.0-0.6": "a1.0-b0.6"}
CONFIG_FILES = {("v3", "1-1"): _S + "odte-spx-credit-spread.json",
                ("E020", "1-1"): _S + "experiments/E020/odte-spx-credit-spread-v20.json"}
for _c, _t in _TAGS.items():
    CONFIG_FILES[("v3", _c)] = _S + f"experiments/E004/{_t}.json"
    CONFIG_FILES[("E020", _c)] = _S + f"experiments/E020/v20-{_t}.json"


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _read(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _minute(text):
    return None if text is None else m11._minute(text)


def _hhmm(minute):
    return f"{minute // 60:02d}:{minute % 60:02d}"


def _key(t):
    return m11._entry_key(t)


def _where(t):
    return f"{t['date']} {t['entryTime']} {t['side']}"


# ---------------------------------------------------------------- checks

def run_problems(runs, d015, a024, configs, commit):
    """Section 6.3 checks. runs: {(label, cell): run}; a024: {cell: A024's v3 run}; configs: {(label, cell): JSON}."""
    expected = {(lab, c) for lab in LABELS for c in CELLS}
    if set(runs) != expected:
        return [f"expected the runs {sorted(expected)}, got {sorted(runs)}"]
    out = []
    bm = d015.get("manifest", {})
    for (lab, cell) in sorted(runs):
        r, where = runs[(lab, cell)], f"{lab} {cell}"
        mf = r.get("manifest", {})
        a = mf.get("assumptions") or {}
        if r.get("status") != "COMPLETED":
            out.append(f"{where}: status {r.get('status')}")
        if (r.get("startDate"), r.get("endDate")) != m11.SPAN:
            out.append(f"{where}: period {r.get('startDate')}..{r.get('endDate')}")
        if mf.get("engineCommit") != commit:
            out.append(f"{where}: engine commit {mf.get('engineCommit')}, not {commit}")
        if mf.get("engineDirty") is not False:
            out.append(f"{where}: engine not clean")
        if m11._scenario(r) != m11.CELL_SCENARIOS[cell]:
            out.append(f"{where}: price scenario {m11._scenario(r)}, expected {m11.CELL_SCENARIOS[cell]}")
        for k in ("dataFiles", "dataHash", "closedDates", "missingDates"):
            if mf.get(k) != bm.get(k):
                out.append(f"{where}: {k} differ from D015's")
        if r.get("dataDates") != d015.get("dataDates"):
            out.append(f"{where}: dataDates differ from D015's")
        if a.get("pricingHash") != (bm.get("assumptions") or {}).get("pricingHash"):
            out.append(f"{where}: pricingHash differs from D015's")
        if r.get("strategy") != configs[(lab, cell)]:
            out.append(f"{where}: strategy config differs from {CONFIG_FILES[(lab, cell)]}")
        want = "STRIKE_TOUCH" if lab == "E020" else None
        if a.get("stopTrigger") != want:
            out.append(f"{where}: stopTrigger {a.get('stopTrigger')}, expected {want}")
        out += m11._seal_problems(where, r)
    out += m11._seal_problems("D015", d015)
    for cell in CELLS:
        v = runs[("v3", cell)]["details"]["trades"]
        if [m11._pnl_key(t) for t in v] != [m11._pnl_key(t) for t in a024[cell]["details"]["trades"]]:
            out.append(f"v3 {cell}: trades differ from A024's")
        ek = [_key(t) + (t.get("entryPrice"), t.get("entryFill")) for t in v]
        xk = [_key(t) + (t.get("entryPrice"), t.get("entryFill")) for t in runs[("E020", cell)]["details"]["trades"]]
        if xk != ek:
            out.append(f"E020 {cell}: entries differ from v3's (date, time, side, strikes, price, fill)")
    return out


def _seconds(text):
    return d10.d12._seconds(text)


def first_touch(t, candles):
    """Label, in minutes (seconds kept as a fraction), of the first valid bar labelled at or after the entry time that
    reached the short strike, or None. Labels are compared to the second, as the engine compares LocalTime."""
    entry = _seconds(t["entryTime"])
    hits = [_seconds(c[0]) for c in candles
            if d10.valid_bar(c) and _seconds(c[0]) >= entry and m11._touch(c, t["side"], t["shortStrike"])]
    return min(hits) / 60 if hits else None


def touch_visible(t, candles):
    """The first evaluation step (minute of the day, on the 5-minute grid) at which the touching bar is visible: the
    engine sees a bar labelled L at T only when L <= T - 5 min. None without a touch."""
    touch = first_touch(t, candles)
    if touch is None:
        return None
    seconds = round(touch * 60) + BAR * 60
    return -(-seconds // (BAR * 60)) * BAR


def load_bars(raw_dir, date):
    """The day's candles as (label "HH:MM:SS", high, low, close), labels to the second, the bars the engine keeps.
    Guarded like d10.load_candles: no file after 2026-11-24 is opened."""
    if date > LAST_OPEN:
        raise d10.ReadGuardError(f"{date} is after {LAST_OPEN}: its candle file must not be read")
    d10.READ_DATES.append(date)
    content = _read(Path(raw_dir, f"{date}.json"))
    md = content.get("market_data") if isinstance(content, dict) else None
    spx = md.get("spx") if isinstance(md, dict) else None
    raw = spx.get("candles_5m") if isinstance(spx, dict) else None
    out = []
    for c in raw if isinstance(raw, list) else []:
        if not isinstance(c, dict):
            continue
        sec = d10.d12._candle_time(c.get("t"))
        vals = [d10.d12._num(c, k) for k in ("o", "h", "l", "c", "vwap")]
        if sec is None or None in vals:
            continue
        out.append((f"{sec // 3600:02d}:{sec // 60 % 60:02d}:{sec % 60:02d}", vals[1], vals[2], vals[3]))
    return out


def _late(t, visible, exit_m, trace, problems):
    """An exit later than the touch's first visible step: every traced step in between must be a HOLD for missing data
    or an invalid price (the stop waits for the first valid mark; after exitBy the time exit comes first)."""
    steps = list(range(visible, exit_m, BAR))
    row = {"date": t["date"], "entryTime": t["entryTime"], "side": t["side"], "visibleAt": _hhmm(visible),
           "exitTime": t["exitTime"], "exitReason": t["exitReason"]}
    if trace is None:
        row["status"] = "UNVERIFIED (no trace)"
        return row
    rows = {_minute(r["time"]): r for r in trace if r.get("date") == t["date"]}
    seen = [rows[s] for s in steps if s in rows]
    if not seen:
        row["status"] = "UNVERIFIED (no trace rows)"
        return row
    ok = all(r.get("decision") == "HOLD" and str(r.get("reason") or "").startswith(LATE_OK) for r in seen)
    row["status"] = "verified" if ok else "contradicted"
    if not ok:
        problems.append(f"{_where(t)}: touch visible at {_hhmm(visible)} but the trace does not hold for missing "
                        f"data or price before the {t['exitReason']} exit at {t['exitTime']}")
    return row


def touch_audit(trades, candles_for, trace=None):
    """Recomputes each E020 trade's first touch from the raw candles. A stop before its touch bar completed is
    look-ahead; a stop without a touch, or a touch visible before a non-stop exit (other than a time exit after
    exitBy), contradicts the rule. Later stops are listed and, where a trace exists, must hold for missing data."""
    problems, late = [], []
    for t in trades:
        candles = candles_for(t["date"])
        if candles is None or isinstance(candles, Exception):
            problems.append(f"{_where(t)}: candles unreadable")
            continue
        visible, exit_m = touch_visible(t, candles), _minute(t.get("exitTime"))
        if t["exitReason"] == STOP:
            if visible is None:
                problems.append(f"{_where(t)}: stop without a touch")
            elif exit_m < visible:
                problems.append(f"{_where(t)}: stop at {t['exitTime']} before the touch was visible at "
                                f"{_hhmm(visible)} (look-ahead)")
            elif exit_m > visible:
                late.append(_late(t, visible, exit_m, trace, problems))
        elif visible is not None and exit_m is not None and visible <= exit_m:
            if visible > EXIT_BY and t["exitReason"] in ("TIME", "TIME_LATE"):
                continue
            if t["exitReason"] in ("TIME_LATE", m11.SETTLED, "UNRESOLVED"):
                late.append(_late(t, visible, exit_m, trace, problems))
                continue
            problems.append(f"{_where(t)}: touch visible at {_hhmm(visible)} before the {t['exitReason']} exit at "
                            f"{t['exitTime']}")
    return {"problems": problems, "late": late}


def parity_problems(v_trades, x_trades, candles_for):
    """Where X1 cannot act (v3 did not stop, and no touch was visible by v3's exit), E020's exit must equal v3's."""
    xs = {_key(t): t for t in x_trades}
    out = []
    for v in v_trades:
        if v["exitReason"] == STOP:
            xt = xs.get(_key(v))
            if xt is not None and stop_change(v, xt) == "stop same time" and (
                    xt.get("exitFill") != v.get("exitFill") or xt.get("netPnl") != v.get("netPnl")):
                out.append(f"{_where(v)}: stopped at the same time as v3 but at a different fill (the exit must be the "
                           f"same mark plus slippage)")
            continue
        candles = candles_for(v["date"])
        if candles is None or isinstance(candles, Exception):
            out.append(f"{_where(v)}: candles unreadable")
            continue
        visible, vex = touch_visible(v, candles), _minute(v.get("exitTime"))
        if visible is not None and (vex is None or visible <= vex):
            continue
        xt = xs.get(_key(v))
        if xt is None:
            out.append(f"{_where(v)}: missing in E020")
        elif any(xt.get(k) != v.get(k) for k in PARITY_FIELDS):
            out.append(f"{_where(v)}: X1 cannot act here, but the exit differs from v3's")
    return out


def cross_cell_problems(x_by_cell):
    """The touch and the validity of the mark do not depend on the price scenario, so the same entry stopped by X1 in
    two cells is stopped at the same time in both (a cell may leave earlier, e.g. by take-profit)."""
    out, stops = [], {}
    for cell in CELLS:
        for t in x_by_cell[cell]:
            if t["exitReason"] == STOP:
                stops.setdefault(_key(t), {})[cell] = t["exitTime"]
    for k, by in stops.items():
        if len(set(by.values())) > 1:
            out.append(f"{k[0]} {k[1]} {k[2]}: X1 stop times differ across cells ({by})")
    return out


def _late_id(r):
    return r["date"], r["entryTime"], r["side"]


def verify_by_base(late):
    """A late exit in a cell without a trace is verified by the base cell's trace when the base cell has the same
    entry leaving at the same time for the same reason, verified there: the touch and the validity of the mark do not
    depend on the price scenario. Everything else stays as it was (an UNVERIFIED row stays UNVERIFIED)."""
    base = {_late_id(r) + (r["exitTime"], r["exitReason"]) for r in late[BASE] if r["status"] == "verified"}
    out = {}
    for c in CELLS:
        rows = []
        for r in late[c]:
            r = dict(r)
            if c != BASE and r["status"].startswith("UNVERIFIED") and \
                    _late_id(r) + (r["exitTime"], r["exitReason"]) in base:
                r["status"] = "verified (base-cell trace)"
            rows.append(r)
        out[c] = rows
    return out


def neutralize(runs, unverified):
    """The runs with every UNVERIFIED E020 trade replaced by v3's trade on the same entry (X1 assumed not to act)."""
    out = dict(runs)
    for c, ids in unverified.items():
        if not ids:
            continue
        v = {_late_id(t): t for t in runs[("v3", c)]["details"]["trades"]}
        xr = runs[("E020", c)]
        trades = [copy.deepcopy(v[_late_id(t)]) if _late_id(t) in ids else t for t in xr["details"]["trades"]]
        out[("E020", c)] = dict(xr, details=dict(xr["details"], trades=trades))
    return out


# ---------------------------------------------------------------- evaluation

def stop_change(v, e):
    vs, es = v["exitReason"] == STOP, e["exitReason"] == STOP
    if vs and es:
        a, b = _minute(v["exitTime"]), _minute(e["exitTime"])
        return "stop same time" if a == b else ("stop delayed" if b > a else "stop earlier")
    if vs:
        return "stop cancelled"
    if es:
        return "new stop"
    return "unchanged" if all(v.get(k) == e.get(k) for k in PARITY_FIELDS) else "other change"


def _errors(run):
    return {x.get("date") for x in run.get("details", {}).get("dataErrors") or []}


def common_days(a, b):
    """The valid dates common to both runs: in both dataDates, without a data error in either."""
    return sorted((set(a.get("dataDates") or []) & set(b.get("dataDates") or [])) - _errors(a) - _errors(b))


def day_pnl(trades, date):
    day = [t for t in trades if t["date"] == date]
    if any(t.get("netPnl") is None for t in day):
        return None
    return math.fsum(t["netPnl"] for t in day)


def paired_daily(variant, v3, days):
    out = []
    for d in days:
        a, b = day_pnl(variant, d), day_pnl(v3, d)
        out.append(None if a is None or b is None else a - b)
    return out


def block_bootstrap_ci(xs, b=BOOT_B, block=BOOT_BLOCK, seed=BOOT_SEED):
    """Basic 95 % interval for the mean from the 5-day circular block bootstrap (M007's scheme); None without data."""
    if not xs or any(v is None for v in xs):
        return None
    d = np.asarray(xs, float)
    n = len(d)
    nb = -(-n // block)
    starts = np.random.default_rng(seed).integers(0, n, size=(b, nb))
    idx = ((starts[:, :, None] + np.arange(block)) % n).reshape(b, nb * block)[:, :n]
    means = d[idx].mean(axis=1)
    lo_q, hi_q = np.quantile(means, [0.025, 0.975])
    m = float(d.mean())
    return (2 * m - float(hi_q), 2 * m - float(lo_q))


def _resolved(trades):
    return [t for t in trades if t.get("netPnl") is not None]


def max_drawdown(trades):
    return cmp.max_drawdown(_resolved(trades))


def worst_k_sum(trades, k):
    return math.fsum(sorted(t["netPnl"] for t in _resolved(trades))[:k])


def metrics(trades):
    m = e15.metrics(trades)
    res = _resolved(trades)
    holds = [t["holdMinutes"] for t in trades if t.get("holdMinutes") is not None]
    m.update({"worstTrade": min((t["netPnl"] for t in res), default=None), "worst5": worst_k_sum(trades, 5),
              "stops": sum(1 for t in trades if t["exitReason"] == STOP),
              "meanHoldMinutes": math.fsum(holds) / len(holds) if holds else None,
              "exposureMinutes": math.fsum(holds)})
    return m


def c6(n_x, n_v):
    return {"trades": n_x, "v3": n_v, "pass": 4 * n_v <= 5 * n_x <= 6 * n_v}


def c8(x_trades, v_trades, changed_dates):
    kx, nx, mx = e15._near(x_trades)
    kv, nv, mv = e15._near(v_trades)
    missing = sorted({t["date"] for t in x_trades + v_trades
                      if t["date"] in changed_dates and t.get("distanceAt60mEm") is None})
    ok = nx > 0 and nv > 0 and cmp.compare_fractions(kx, nx, kv, nv) <= 0 and not missing
    return {"E020": [kx, nx, mx], "v3": [kv, nv, mv], "missingOnChanged": missing, "pass": ok}


def tail_offset(v_trades, x_trades):
    """Per-trade E020 - v3 differences on the same entries: are many small gains offset by a few large losses?"""
    xs = {_key(t): t for t in x_trades}
    diffs = []
    for v in v_trades:
        e = xs.get(_key(v))
        if e is not None and v.get("netPnl") is not None and e.get("netPnl") is not None:
            diffs.append(e["netPnl"] - v["netPnl"])
    up, down = [d for d in diffs if d > 0], [d for d in diffs if d < 0]
    total = math.fsum(diffs)
    v_worst = min((t["netPnl"] for t in _resolved(v_trades)), default=None)
    top3 = math.fsum(sorted(up, reverse=True)[:3])
    return {"pairs": len(diffs), "improved": len(up), "improvedSum": math.fsum(up), "worsened": len(down),
            "worsenedSum": math.fsum(down), "total": total, "worst3": math.fsum(sorted(diffs)[:3]),
            "top3Improvements": top3, "totalWithoutTop3": total - top3,
            "fewLargeOffsetMany": len(up) > len(down) and total <= 0,
            "beyondV3Worst": 0 if v_worst is None else sum(1 for t in _resolved(x_trades) if t["netPnl"] < v_worst)}


def _cls(v, classes):
    return classes.get(_key(v), "not stopped (v3)") if v["exitReason"] == STOP else "not stopped (v3)"


def _sub(a, b):
    return None if a is None or b is None else a - b


def trade_rows(v_trades, x_trades, classes):
    """One row per v3 trade with its E020 counterpart (same entry): class, exit change, nets, difference, hold change."""
    xs = {_key(t): t for t in x_trades}
    rows = []
    for v in v_trades:
        e = xs[_key(v)]
        rows.append({"date": v["date"], "entryTime": v["entryTime"], "side": v["side"], "shortStrike": v["shortStrike"],
                     "class": _cls(v, classes), "change": stop_change(v, e),
                     "v3Reason": v["exitReason"], "v3Exit": v.get("exitTime"), "v3Net": v.get("netPnl"),
                     "E020Reason": e["exitReason"], "E020Exit": e.get("exitTime"), "E020Net": e.get("netPnl"),
                     "diff": _sub(e.get("netPnl"), v.get("netPnl")),
                     "holdDelta": _sub(e.get("holdMinutes"), v.get("holdMinutes"))})
    return rows


def row_summary(rows):
    """{class: {change: {n, diff}}} over the trade rows (diff sums the resolved pairs)."""
    out = {}
    for r in rows:
        g = out.setdefault(r["class"], {}).setdefault(r["change"], {"n": 0, "diff": 0.0})
        g["n"] += 1
        if r["diff"] is not None:
            g["diff"] = math.fsum([g["diff"], r["diff"]])
    return out


def winners_summary(v_trades, x_trades):
    """v3's winning trades (net > 0): how many E020 changed, how many became losses, and the net change."""
    xs = {_key(t): t for t in x_trades}
    pairs = [(v, xs[_key(v)]) for v in _resolved(v_trades) if v["netPnl"] > 0]
    res = [(v, e) for v, e in pairs if e.get("netPnl") is not None]
    return {"n": len(pairs), "changed": sum(1 for v, e in pairs if stop_change(v, e) != "unchanged"),
            "turnedToLoss": sum(1 for v, e in res if e["netPnl"] < 0),
            "v3": math.fsum(v["netPnl"] for v, _ in res), "E020": math.fsum(e["netPnl"] for _, e in res),
            "diff": math.fsum(e["netPnl"] - v["netPnl"] for v, e in res)}


def worst_trades(v_trades, x_trades, k=5):
    """E020's k worst trades with v3's result on the same entry, and v3's k worst with E020's."""
    vs, xs = {_key(t): t for t in v_trades}, {_key(t): t for t in x_trades}

    def rows(own, other, me, them):
        out = []
        for t in sorted(_resolved(own), key=lambda t: t["netPnl"])[:k]:
            o = other.get(_key(t), {})
            out.append({"date": t["date"], "entryTime": t["entryTime"], "side": t["side"], me: t["netPnl"],
                        them: o.get("netPnl"), me + "Reason": t["exitReason"], them + "Reason": o.get("exitReason")})
        return out

    return {"E020": rows(x_trades, vs, "E020", "v3"), "v3": rows(v_trades, xs, "v3", "E020")}


def hold_risk(v_trades, x_trades):
    """Trades E020 held longer (or shorter) than v3: extra minutes and what the longer hold did to the result."""
    rows = [r for r in trade_rows(v_trades, x_trades, {}) if r["holdDelta"] is not None and r["diff"] is not None]

    def group(rs):
        return {"n": len(rs), "extraMinutes": math.fsum(r["holdDelta"] for r in rs),
                "diff": math.fsum(r["diff"] for r in rs), "improved": sum(1 for r in rs if r["diff"] > 0),
                "worsened": sum(1 for r in rs if r["diff"] < 0), "worstDiff": min((r["diff"] for r in rs), default=None)}

    return {"longer": group([r for r in rows if r["holdDelta"] > 0]),
            "shorter": group([r for r in rows if r["holdDelta"] < 0])}


def class_table(v_trades, x_trades, classes):
    """Per v3 stop class (T, L, M, N, U, or not stopped by v3): counts, nets and how the exit changed."""
    xs = {_key(t): t for t in x_trades}
    out = {k: {"n": 0, "v3": 0.0, "E020": 0.0, "changes": {c: 0 for c in CHANGES}, "unresolved": 0} for k in CLASSES}
    for v in v_trades:
        k = classes.get(_key(v), "not stopped (v3)") if v["exitReason"] == STOP else "not stopped (v3)"
        e = xs[_key(v)]
        g = out[k]
        g["n"] += 1
        g["changes"][stop_change(v, e)] += 1
        if v.get("netPnl") is None or e.get("netPnl") is None:
            g["unresolved"] += 1
            continue
        g["v3"] += v["netPnl"]
        g["E020"] += e["netPnl"]
    for g in out.values():
        g["diff"] = g["E020"] - g["v3"]
    return out


def classify(means, dd):
    """Section 6.4. means: {cell: {period: mean paired daily difference or None}}; dd: {period: {v3, E020}} for the
    base cell's max drawdown."""
    adv = all(means[c][p] is not None and means[c][p] > 0 for c in CELLS for p in ("development", "reference"))
    dd_ok = all(dd[p]["E020"] <= dd[p]["v3"] for p in ("development", "reference"))
    if adv and dd_ok:
        return "ADVANTAGE"
    base = means["1-1"]["combined"]
    return "MIXED" if base is not None and base > 0 else "NO ADVANTAGE"


def _in(trades, period):
    return [t for t in trades if m11.in_period(t["date"], period)]


def _mean_diff(diffs):
    return statistics.fmean(diffs) if diffs and None not in diffs else None


def class_inputs(runs):
    """Section 6.4's inputs: the mean paired daily difference per cell and period, and the base cell's drawdowns."""
    means = {}
    for c in CELLS:
        vr, xr = runs[("v3", c)], runs[("E020", c)]
        days = common_days(vr, xr)
        means[c] = {p: _mean_diff(paired_daily(xr["details"]["trades"], vr["details"]["trades"],
                                               [d for d in days if m11.in_period(d, p)])) for p in PERIOD_NAMES}
    dd = {p: {lab: max_drawdown(_in(runs[(lab, BASE)]["details"]["trades"], p)) for lab in LABELS}
          for p in ("development", "reference")}
    return means, dd


def evaluate(runs, candles_for):
    out = {"cells": {}}
    for cell in CELLS:
        vr, xr = runs[("v3", cell)], runs[("E020", cell)]
        v, e = vr["details"]["trades"], xr["details"]["trades"]
        classes = {_key(t): m11._class_of(t, t["exitTime"], candles_for)["cls"] for t in _resolved(v)
                   if t["exitReason"] == STOP}
        days = common_days(vr, xr)
        cell_out = {}
        for p in PERIOD_NAMES:
            dp = [d for d in days if m11.in_period(d, p)]
            vp, ep = _in(v, p), _in(e, p)
            diffs = paired_daily(e, v, dp)
            ok = diffs and None not in diffs
            xs = {_key(t): t for t in ep}
            changed = sorted({t["date"] for t in vp if stop_change(t, xs[_key(t)]) != "unchanged"})
            cell_out[p] = {"days": len(dp), "meanDiff": _mean_diff(diffs),
                           "winners": winners_summary(vp, ep), "worst5": worst_trades(vp, ep, 5),
                           "holdRisk": hold_risk(vp, ep), "rowSummary": row_summary(trade_rows(vp, ep, classes)),
                           "ci95": block_bootstrap_ci(diffs) if ok else None,
                           "unresolvedDays": sum(1 for d in diffs if d is None),
                           "v3": metrics(vp), "E020": metrics(ep), "changedTrades": sum(
                               1 for t in vp if stop_change(t, xs[_key(t)]) != "unchanged"),
                           "changes": {c: sum(1 for t in vp if stop_change(t, xs[_key(t)]) == c) for c in CHANGES},
                           "c6": c6(len(ep), len(vp)), "c8": c8(ep, vp, set(changed)),
                           "tail": tail_offset(vp, ep), "classes": class_table(vp, ep, classes)}
        cell_out["rows"] = trade_rows(v, e, classes)
        out["cells"][cell] = cell_out
    means, dd = class_inputs(runs)
    out["classification"] = classify(means, dd)
    out["consistency"] = {c: {p: None if means[c][p] is None else m11._sign(means[c][p]) for p in PERIOD_NAMES}
                          for c in CELLS}
    return out


# ---------------------------------------------------------------- scoring

def score(runs, d015, a024, configs, raw_dir, commit):
    checks = [("runs and configs", run_problems(runs, d015, a024, configs, commit))]
    if any(p for _, p in checks):
        return {"ok": False, "checks": checks}
    cache = {}

    def candles_for(date):
        if date not in cache:
            try:
                cache[date] = d10.load_candles(raw_dir, date)
            except (OSError, ValueError, d10.ReadGuardError) as exc:
                cache[date] = exc
        return cache[date]

    bars_cache = {}

    def bars_for(date):
        if date not in bars_cache:
            try:
                bars_cache[date] = load_bars(raw_dir, date)
            except (OSError, ValueError, d10.ReadGuardError) as exc:
                bars_cache[date] = exc
        return bars_cache[date]

    audit, parity = {}, []
    for cell in CELLS:
        xr = runs[("E020", cell)]
        trace = xr["details"].get("trace") or None
        audit[cell] = touch_audit(xr["details"]["trades"], bars_for, trace)
        parity += [f"{cell}: {p}" for p in parity_problems(runs[("v3", cell)]["details"]["trades"],
                                                            xr["details"]["trades"], bars_for)]
    checks.append(("touch timing recomputed from the candles (no look-ahead)",
                   [f"{c}: {p}" for c in CELLS for p in audit[c]["problems"]]))
    checks.append(("unchanged exits where X1 cannot act; same fill when the stop time is the same", parity))
    checks.append(("X1 stop times agree across the cells",
                   cross_cell_problems({c: runs[("E020", c)]["details"]["trades"] for c in CELLS})))
    if any(p for _, p in checks):
        return {"ok": False, "checks": checks, "late": {c: audit[c]["late"] for c in CELLS}}
    late_rows = verify_by_base({c: audit[c]["late"] for c in CELLS})
    unverified = {c: {_late_id(r) for r in late_rows[c] if r["status"].startswith("UNVERIFIED")} for c in CELLS}
    n_unverified = sum(len(ids) for ids in unverified.values())
    ev = evaluate(runs, candles_for)
    ev["computedClassification"] = ev["classification"]
    ev["classificationWithoutUnverified"] = None
    if n_unverified:
        alt = classify(*class_inputs(neutralize(runs, unverified)))
        ev["classificationWithoutUnverified"] = alt
        if alt != ev["classification"]:
            ev["classification"] = WITHHELD
    late = sorted({d for d in d10.READ_DATES if d > LAST_OPEN})
    checks.append(("candle files read", [f"read after {LAST_OPEN}: {', '.join(late)}"] if late else []))
    if late:
        return {"ok": False, "checks": checks}
    return {"ok": True, "checks": checks, "late": late_rows, "unverified": n_unverified, "evaluation": ev}


# ---------------------------------------------------------------- rendering

def _f(v, nd=2):
    if v is None:
        return "-"
    if isinstance(v, bool):
        return "yes" if v else "no"
    if isinstance(v, (int,)) and not isinstance(v, bool):
        return str(v)
    return f"{v:.{nd}f}"


def render(rep):
    out = ["# E020 (M011 X1, strike-touch stop) against v3: exploration result", "",
           f"- Commit `{rep.get('commit')}`; runs from 2026-04-01..2026-11-24 only. Design: M011 revision 2, sections "
           "6.1, 6.3 and 6.4; extra reporting from A025 section 7. Exploratory: no forward validation.", "",
           "## Checks", ""]
    for name, probs in rep["checks"]:
        out.append(f"- {name}: {'PASS' if not probs else 'FAIL'}")
        out += [f"  - {p}" for p in probs[:20]]
    if not rep["ok"]:
        return "\n".join(out) + "\n"
    n_late = sum(len(rows) for rows in rep["late"].values())
    out.append(f"- late exits after a visible touch (stop, TIME_LATE, SETTLED_AT_CLOSE, UNRESOLVED): "
               f"{n_late - rep['unverified']} verified, {rep['unverified']} UNVERIFIED (not counted as passed)")
    ev = rep["evaluation"]
    out += ["", f"## Classification: **{ev['classification']}**", ""]
    if ev["classificationWithoutUnverified"] is not None:
        out += [f"- Computed from the runs: {ev['computedClassification']}. With every UNVERIFIED E020 trade replaced "
                f"by v3's trade (X1 assumed not to act on it): {ev['classificationWithoutUnverified']}. "
                + ("The classification depends on unverified trades: it is withheld for manual review."
                   if ev["classification"] == WITHHELD else "The classification does not depend on them."), ""]
    out += [
            "ADVANTAGE needs a mean paired daily difference > 0 in both periods in all four cells and a base-cell max "
            "drawdown not larger than v3's in either period; MIXED needs the base cell's combined difference > 0.", "",
            "Sign of the mean paired daily difference (E020 - v3):", "",
            "| Cell | " + " | ".join(PERIOD_NAMES) + " |", "|---|" + "---|" * len(PERIOD_NAMES)]
    sign = {1: "+", -1: "-", 0: "0", None: "-"}
    for c in CELLS:
        out.append(f"| {c} | " + " | ".join(sign[ev["consistency"][c][p]] for p in PERIOD_NAMES) + " |")
    out += ["", "## Per cell and period", "",
            "| Cell | Period | days | net v3 | net E020 | mean diff/day | 95 % CI | max DD v3 / E020 | worst v3 / E020 | "
            "worst-5 v3 / E020 | stops v3 / E020 | changed | C6 | C8 |",
            "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for c in CELLS:
        for p in PERIOD_NAMES:
            r = ev["cells"][c][p]
            v, e = r["v3"], r["E020"]
            ci = "-" if r["ci95"] is None else f"{r['ci95'][0]:.2f}..{r['ci95'][1]:.2f}"
            out.append(f"| {c} | {p} | {r['days']} | {_f(v['netPnl'])} | {_f(e['netPnl'])} | {_f(r['meanDiff'])} | "
                       f"{ci} | {_f(v['maxDrawdown'])} / {_f(e['maxDrawdown'])} | {_f(v['worstTrade'])} / "
                       f"{_f(e['worstTrade'])} | {_f(v['worst5'])} / {_f(e['worst5'])} | {v['stops']} / {e['stops']} | "
                       f"{r['changedTrades']} | {_f(r['c6']['pass'])} | {_f(r['c8']['pass'])} |")
    out += ["", "## Risk and holding time", "",
            "| Cell | Period | mean loss v3 / E020 | win rate v3 / E020 | profit factor v3 / E020 | losing streak v3 / "
            "E020 | mean hold min v3 / E020 | exposure min v3 / E020 |", "|---|---|---|---|---|---|---|---|"]
    for c in CELLS:
        for p in PERIOD_NAMES:
            v, e = ev["cells"][c][p]["v3"], ev["cells"][c][p]["E020"]
            out.append(f"| {c} | {p} | {_f(v['avgLoss'])} / {_f(e['avgLoss'])} | {_f(v['winRate'], 3)} / "
                       f"{_f(e['winRate'], 3)} | {_f(v['profitFactor'], 3)} / {_f(e['profitFactor'], 3)} | "
                       f"{v['maxLosingStreak']} / {e['maxLosingStreak']} | {_f(v['meanHoldMinutes'], 1)} / "
                       f"{_f(e['meanHoldMinutes'], 1)} | {_f(v['exposureMinutes'], 0)} / {_f(e['exposureMinutes'], 0)} |")
    out += ["", "## How the exits changed (count of v3 trades)", "",
            "| Cell | Period | " + " | ".join(CHANGES) + " |", "|---|---|" + "---|" * len(CHANGES)]
    for c in CELLS:
        for p in PERIOD_NAMES:
            ch = ev["cells"][c][p]["changes"]
            out.append(f"| {c} | {p} | " + " | ".join(str(ch[k]) for k in CHANGES) + " |")
    out += ["", "## By v3 stop class (each cell's own v3 stops; P&L in USD per one-lot)", "",
            "| Cell | Period | Class | n | net v3 | net E020 | diff | cancelled | delayed | same | earlier |",
            "|---|---|---|---|---|---|---|---|---|---|---|"]
    for c in CELLS:
        for p in PERIOD_NAMES:
            for k in CLASSES:
                g = ev["cells"][c][p]["classes"][k]
                if not g["n"]:
                    continue
                ch = g["changes"]
                out.append(f"| {c} | {p} | {k} | {g['n']} | {_f(g['v3'])} | {_f(g['E020'])} | {_f(g['diff'])} | "
                           f"{ch['stop cancelled']} | {ch['stop delayed']} | {ch['stop same time']} | "
                           f"{ch['stop earlier']} |")
    out += ["", "## Tail: are many small gains offset by a few large losses? (per-trade E020 - v3)", "",
            "| Cell | Period | improved n / sum | worsened n / sum | total | worst 3 diffs | E020 losses beyond v3's worst | "
            "few large offset many |", "|---|---|---|---|---|---|---|---|"]
    for c in CELLS:
        for p in PERIOD_NAMES:
            t = ev["cells"][c][p]["tail"]
            out.append(f"| {c} | {p} | {t['improved']} / {_f(t['improvedSum'])} | {t['worsened']} / "
                       f"{_f(t['worsenedSum'])} | {_f(t['total'])} | {_f(t['worst3'])} | {t['beyondV3Worst']} | "
                       f"{_f(t['fewLargeOffsetMany'])} |")
    out += ["", "\"Few large offset many\" (descriptive): more trades improved than worsened, yet the total difference "
            "is <= 0.", ""]
    out += _diagnostics(ev)
    out += ["", "## Exits later than the touch's first visible step", ""]
    any_late = False
    for c in CELLS:
        for row in rep["late"][c]:
            any_late = True
            out.append(f"- {c} {row['date']} {row['entryTime']} {row['side']}: touch visible {row['visibleAt']}, "
                       f"exit {row['exitReason']} {row['exitTime']} ({row['status']})")
    if not any_late:
        out.append("- none")
    return "\n".join(out) + "\n"


def _diagnostics(ev):
    """The user's extra diagnostics (2026-12-04). Descriptive only."""
    out = ["## M and L trades (each cell's own v3 stops; diff > 0 = smaller loss)", "",
           "| Cell | Period | M n | M v3 | M E020 | M diff | L n | L v3 | L E020 | L diff |", "|---|---|---|---|---|---|---|---|---|---|"]
    for c in CELLS:
        for p in PERIOD_NAMES:
            m, l = ev["cells"][c][p]["classes"]["M"], ev["cells"][c][p]["classes"]["L"]
            out.append(f"| {c} | {p} | {m['n']} | {_f(m['v3'])} | {_f(m['E020'])} | {_f(m['diff'])} | {l['n']} | "
                       f"{_f(l['v3'])} | {_f(l['E020'])} | {_f(l['diff'])} |")
    out += ["", "## v3's winning trades", "",
            "| Cell | Period | v3 winners | changed | became losses | net v3 | net E020 | diff |", "|---|---|---|---|---|---|---|---|"]
    for c in CELLS:
        for p in PERIOD_NAMES:
            w = ev["cells"][c][p]["winners"]
            out.append(f"| {c} | {p} | {w['n']} | {w['changed']} | {w['turnedToLoss']} | {_f(w['v3'])} | {_f(w['E020'])} | "
                       f"{_f(w['diff'])} |")
    out += ["", "## Holding time and risk (trades E020 held longer or shorter than v3)", "",
            "| Cell | Period | longer n | extra min | diff | improved / worsened | worst diff | shorter n | min | diff |",
            "|---|---|---|---|---|---|---|---|---|---|"]
    for c in CELLS:
        for p in PERIOD_NAMES:
            lo, sh = ev["cells"][c][p]["holdRisk"]["longer"], ev["cells"][c][p]["holdRisk"]["shorter"]
            out.append(f"| {c} | {p} | {lo['n']} | {_f(lo['extraMinutes'], 0)} | {_f(lo['diff'])} | {lo['improved']} / "
                       f"{lo['worsened']} | {_f(lo['worstDiff'])} | {sh['n']} | {_f(sh['extraMinutes'], 0)} | {_f(sh['diff'])} |")
    out += ["", "## Dependence on the largest gains", "",
            "| Cell | Period | total diff | top 3 gains | total without top 3 |", "|---|---|---|---|---|"]
    for c in CELLS:
        for p in PERIOD_NAMES:
            t = ev["cells"][c][p]["tail"]
            out.append(f"| {c} | {p} | {_f(t['total'])} | {_f(t['top3Improvements'])} | {_f(t['totalWithoutTop3'])} |")
    out += ["", "## Worst 5 trades (combined period)", ""]
    for c in CELLS:
        w = ev["cells"][c]["combined"]["worst5"]
        out += [f"Cell {c}, E020's worst five (v3 on the same entry):", ""]
        out += [f"- {r['date']} {r['entryTime']} {r['side']}: E020 {_f(r['E020'])} {r['E020Reason']}; v3 {_f(r['v3'])} "
                f"{r['v3Reason']}" for r in w["E020"]]
        out += ["", f"Cell {c}, v3's worst five (E020 on the same entry):", ""]
        out += [f"- {r['date']} {r['entryTime']} {r['side']}: v3 {_f(r['v3'])} {r['v3Reason']}; E020 {_f(r['E020'])} "
                f"{r['E020Reason']}" for r in w["v3"]]
        out.append("")
    out += ["## Every trade: class x exit change (combined period; n / diff)", "",
            "| Cell | Class | " + " | ".join(CHANGES) + " |", "|---|---|" + "---|" * len(CHANGES)]
    for c in CELLS:
        s = ev["cells"][c]["combined"]["rowSummary"]
        for k in CLASSES:
            if k in s:
                out.append(f"| {c} | {k} | " + " | ".join(
                    f"{s[k][ch]['n']} / {_f(s[k][ch]['diff'])}" if ch in s[k] else "-" for ch in CHANGES) + " |")
    out += ["", f"## Every trade, base cell {BASE} ({len(ev['cells'][BASE]['rows'])} trades; all cells in the JSON)", "",
            "| Date | Entry | Side | Class | Change | v3 exit | v3 net | E020 exit | E020 net | diff | hold +min |",
            "|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in ev["cells"][BASE]["rows"]:
        out.append(f"| {r['date']} | {r['entryTime']} | {r['side']} | {r['class']} | {r['change']} | {r['v3Reason']} "
                   f"{r['v3Exit']} | {_f(r['v3Net'])} | {r['E020Reason']} {r['E020Exit']} | {_f(r['E020Net'])} | "
                   f"{_f(r['diff'])} | {_f(r['holdDelta'], 0)} |")
    return out


# ---------------------------------------------------------------- CLI

def _parse_runs(items):
    runs = {}
    for item in items:
        label_cell, _, path = item.partition("=")
        label, _, cell = label_cell.partition(":")
        if label not in LABELS or cell not in CELLS or not path:
            raise SystemExit(f"bad --run {item!r}: expected LABEL:CELL=PATH with LABEL in {LABELS}")
        runs[(label, cell)] = path
    return runs


def main(argv):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--run", action="append", required=True, help="LABEL:CELL=PATH, 8 times")
    p.add_argument("--results-dir", required=True, help="directory holding D015 and the four A024 v3 runs")
    p.add_argument("--raw-dir", required=True)
    p.add_argument("--commit", required=True, help="the registered commit, as the manifests name it")
    p.add_argument("--out", required=True, help="output prefix; PREFIX.json and PREFIX.md are created, never replaced")
    a = p.parse_args(argv)
    out_json, out_md = Path(a.out + ".json"), Path(a.out + ".md")
    for f in (out_json, out_md):
        if f.exists():
            raise SystemExit(f"{f} exists; outputs are create-only")
    paths = _parse_runs(a.run)
    runs = {k: _read(v) for k, v in paths.items()}
    d015_path = Path(a.results_dir, f"{m11.D015}.json")
    a024_paths = {c: Path(a.results_dir, f"{rid}.json") for c, rid in m11.RUNS.items()}
    configs = {k: _read(REPO / v) for k, v in CONFIG_FILES.items()}
    rep = score(runs, _read(d015_path), {c: _read(pth) for c, pth in a024_paths.items()}, configs, a.raw_dir,
                a.commit)
    rep["commit"] = a.commit
    rep["inputs"] = {"runs": {f"{k[0]}:{k[1]}": {"path": str(v), "sha256": sha256(v)} for k, v in sorted(paths.items())},
                     "D015": {"path": str(d015_path), "sha256": sha256(d015_path)},
                     "A024": {c: {"path": str(pth), "sha256": sha256(pth)} for c, pth in a024_paths.items()},
                     "configs": {f"{k[0]}:{k[1]}": {"path": v, "sha256": sha256(REPO / v)}
                                 for k, v in sorted(CONFIG_FILES.items())}}
    if not rep["ok"]:
        print(render(rep))
        print("checks failed: nothing written", file=sys.stderr)
        return 1
    text = json.dumps(rep, indent=1, default=str)
    m11._write_new(out_json, text + "\n")
    m11._write_new(out_md, render(rep))
    print(f"wrote {out_json} ({sha256(out_json)}) and {out_md}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
