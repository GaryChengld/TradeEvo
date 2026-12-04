"""M011 Phase 1: where v3 most needs improvement, from existing records (read only).

Inputs: the four A024 v3 runs (commit 6974ee9) and D015, the raw candles and `positions` of 2026-04-01..11-24, and
the read-only `price-spreads` CLI. Nothing after 2026-11-24 is read: candle files go through d010's guarded reader,
`positions` through load_positions, and the CLI gets `--to 2026-11-24`.

Parts (design: strategies/odte-spx-credit-spread/research/M011-v3-improvement-priorities.md, revision 2):
  A  attribution by fixed groups, sign flags, concentration and leave-days-out stability;
  B  stop paths (contract close, settlement proxy, classes T/L/M/N/U), the fixed-list reconciliation and the X1 gate;
     model-fill differences against `positions`; the cost stress test;
  C  three independent verdicts (pricing, execution, strategy) and the X2 choice.

Checks run first; on any problem nothing is written. Outputs are create-only (PREFIX.json and PREFIX.md).
"""

import argparse
import hashlib
import importlib.util
import json
import re
import statistics
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path


def _load(name, filename):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(filename))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


d10 = _load("d010_realized_volatility", "d010-realized-volatility.py")

REPO = Path(__file__).resolve().parent.parent
LAST_OPEN = "2026-11-24"
SPAN = ("2026-04-01", LAST_OPEN)
PERIODS = {"development": ("2026-04-01", "2026-08-31"), "reference": ("2026-09-01", LAST_OPEN)}
PERIOD_NAMES = ("development", "reference", "combined")
CELLS = ("1-1", "0.6-0.6", "0.6-1.0", "1.0-0.6")
CELL_SCENARIOS = {"1-1": None, "0.6-0.6": (0.6, 0.6), "0.6-1.0": (0.6, 1.0), "1.0-0.6": (1.0, 0.6)}
RUNS = {"1-1": "20261204-011356-60461730", "0.6-0.6": "20261204-011406-c748fa3a",
        "0.6-1.0": "20261204-011415-c2146c24", "1.0-0.6": "20261204-011423-543ac7b8"}
D015 = "20261202-184054-98cce0f1"
COMMIT = "6974ee9"
V3_CONFIG = REPO / "strategies/odte-spx-credit-spread/odte-spx-credit-spread.json"

# Contract close (revision 2): SPXW PM-settled options stop trading at 16:00 ET on expiration day, 13:00 ET on a
# scheduled half day, and settle on the closing prices of the index components.
#   Cboe, S&P 500 Index Options Product Specifications,
#   https://www.cboe.com/tradable-products/sp-500/spx-options/spx-specifications/ (checked 2026-12-03)
# Scheduled early closes, NYSE 2026 calendar (13:00 ET); none falls in 2026-04-01..11-24.
#   NYSE, Holidays & Trading Hours, https://www.nyse.com/trade/hours-calendars (checked 2026-12-03)
CONTRACT_CLOSE = 16 * 60
EARLY_CLOSES = {"2026-11-27": "13:00", "2026-12-24": "13:00"}
SOURCES = {"contractClose": "https://www.cboe.com/tradable-products/sp-500/spx-options/spx-specifications/",
           "earlyCloses": "https://www.nyse.com/trade/hours-calendars", "checked": "2026-12-03"}

SLIPPAGE = 0.05                      # per fill (v3 settings.slippage)
MODEL_ROUND_TRIP = 0.10              # two fills
COST_GRID = (0.05, 0.10, 0.15, 0.20, 0.25, 0.30)
MAX_GAP = 10
RATIO_BAND = (0.80, 1.25)
MIN_MATCHED = 10
X1_SHARE = 0.5
X1_CELLS = 3
X2_MIN_TRADES = 10
SETTLED = "SETTLED_AT_CLOSE"
STOP = "STOP_LOSS"

TIME_BUCKETS = ("10:00", "10:05-10:55", "11:00-11:55", "12:00+")
FIXED_DIMS = ("exit", "time", "side", "score")
X2_ORDER = [("time", b) for b in TIME_BUCKETS] + [("side", "CALL"), ("side", "PUT"), ("score", "5"), ("score", "6+")]

PROBE_REASONS = {"NO_VALID_STEP_WITHIN_GAP": "no valid step within 10 minutes"}
UNMATCHED_REASONS = ("not a vertical", "time missing", "exit price missing", "held to expiry",
                     "no valid step within 10 minutes", "pricing refused")
EXPIRY_KEYS = ("expiration", "expiry", "expirationDate", "expirationTime")


# ---------------------------------------------------------------- small helpers

def _read(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _write_new(path, text):
    with open(Path(path), "x", encoding="utf-8", newline="\n") as f:
        f.write(text)


def _minute(text):
    return d10._minute(text)


def _sign(x):
    return (x > 0) - (x < 0)


def _median(values):
    return statistics.median(values) if values else None


# ---------------------------------------------------------------- Task 2: inputs, guards, identity

def period_of(date):
    for name, (a, b) in PERIODS.items():
        if a <= date <= b:
            return name
    return None


def in_period(date, period):
    return period == "combined" and period_of(date) is not None or period_of(date) == period


def resolved(trades):
    kept = [t for t in trades if t.get("netPnl") is not None]
    return kept, len(trades) - len(kept)


def _scenario(r):
    ps = (r.get("manifest", {}).get("assumptions") or {}).get("priceScenario")
    return None if ps is None else (ps.get("entryMultiplier"), ps.get("markMultiplier"))


def _entry_key(t):
    return (t.get("date"), t.get("entryTime"), t.get("side"), t.get("shortStrike"), t.get("longStrike"))


def _pnl_key(t):
    return _entry_key(t) + (t.get("entryFill"), t.get("exitTime"), t.get("exitReason"), t.get("netPnl"))


def _seal_problems(where, r):
    det, man = r.get("details", {}), r.get("manifest", {})
    dates = list(r.get("dataDates") or []) + list(man.get("missingDates") or []) + list(man.get("closedDates") or [])
    for key in ("trades", "trace", "days", "dataErrors"):
        dates += [x.get("date") for x in det.get(key) or []]
    late = sorted({d for d in dates if isinstance(d, str) and d > LAST_OPEN})
    return [f"{where}: dates after {LAST_OPEN} ({', '.join(late[:3])})"] if late else []


def run_problems(runs, d015, commit=COMMIT):
    out = []
    if set(runs) != set(CELLS):
        return [f"expected the cells {', '.join(CELLS)}, got {', '.join(sorted(runs))}"]
    bm = d015.get("manifest", {})
    for cell in CELLS:
        r, where = runs[cell], f"run {cell}"
        mf = r.get("manifest", {})
        if r.get("status") != "COMPLETED":
            out.append(f"{where}: status {r.get('status')}")
        if (r.get("startDate"), r.get("endDate")) != SPAN:
            out.append(f"{where}: period {r.get('startDate')}..{r.get('endDate')}")
        if mf.get("engineCommit") != commit:
            out.append(f"{where}: engine commit {mf.get('engineCommit')}, not {commit}")
        if mf.get("engineDirty") is not False:
            out.append(f"{where}: engine not clean")
        if _scenario(r) != CELL_SCENARIOS[cell]:
            out.append(f"{where}: price scenario {_scenario(r)}, expected {CELL_SCENARIOS[cell]}")
        for k in ("dataFiles", "dataHash", "closedDates", "missingDates"):
            if mf.get(k) != bm.get(k):
                out.append(f"{where}: {k} differ from D015's")
        if r.get("dataDates") != d015.get("dataDates"):
            out.append(f"{where}: dataDates differ from D015's")
        if (mf.get("assumptions") or {}).get("pricingHash") != (bm.get("assumptions") or {}).get("pricingHash"):
            out.append(f"{where}: pricingHash differs from D015's")
        out += _seal_problems(where, r)
    out += _seal_problems("D015", d015)
    if [_pnl_key(t) for t in runs["1-1"]["details"]["trades"]] != [_pnl_key(t) for t in d015["details"]["trades"]]:
        out.append("run 1-1: trades differ from D015's")
    return out


def entry_identity_problems(runs):
    base = [_entry_key(t) for t in runs["1-1"]["details"]["trades"]]
    return [f"run {cell}: entries differ from the base cell's" for cell in CELLS[1:]
            if [_entry_key(t) for t in runs[cell]["details"]["trades"]] != base]


# ---------------------------------------------------------------- Task 3: attribution and stability

def time_bucket(entry_time):
    mnt = _minute(entry_time)
    if mnt <= 600:
        return "10:00"
    if mnt < 660:
        return "10:05-10:55"
    if mnt < 720:
        return "11:00-11:55"
    return "12:00+"


def opened_score(t):
    return t["callScore"] if t["side"] == "CALL" else t["putScore"]


def group_keys(t, base_reason):
    return {"exit": base_reason, "time": time_bucket(t["entryTime"]), "side": t["side"],
            "score": "5" if opened_score(t) <= 5 else "6+"}


def group_stats(pnls):
    losses = [p for p in pnls if p < 0]
    return {"n": len(pnls), "net": sum(pnls), "mean": sum(pnls) / len(pnls) if pnls else None,
            "worst": min(losses) if losses else None}


def sign_flag(nets):
    return len({_sign(x) for x in nets}) > 1


def dominant_groups(nets):
    total = sum(abs(v) for v in nets.values())
    if total == 0:
        return []
    out, acc = [], 0.0
    for name, v in sorted(nets.items(), key=lambda kv: (-abs(kv[1]), kv[0])):
        out.append(name)
        acc += abs(v)
        if acc >= total / 2:
            break
    return out


def concentration(pnls):
    net = sum(pnls)
    losses = sorted(p for p in pnls if p < 0)
    gains = sorted((p for p in pnls if p > 0), reverse=True)
    gross_loss, gross_gain = sum(losses), sum(gains)
    ordered = sorted(pnls)
    c = {"worstShare": {str(k): (sum(losses[:k]) / gross_loss if gross_loss else None) for k in (1, 3, 5)},
         "bestShare": {str(k): (sum(gains[:k]) / gross_gain if gross_gain else None) for k in (1, 3, 5)},
         "dropBest1": net - sum(ordered[-1:]), "dropWorst1": net - sum(ordered[:1]),
         "dropBest2": net - sum(ordered[-2:]), "dropWorst2": net - sum(ordered[:2])}
    s = _sign(net)
    c["oneDayDependent"] = bool(pnls) and s != 0 and (_sign(c["dropBest1"]) != s or _sign(c["dropWorst1"]) != s)
    c["twoDayDependent"] = bool(pnls) and s != 0 and (_sign(c["dropBest2"]) != s or _sign(c["dropWorst2"]) != s)
    return c


def _group_table(trades, keyfun):
    groups = {}
    for t in trades:
        groups.setdefault(keyfun(t), []).append(t["netPnl"])
    return {name: {**group_stats(p), "concentration": concentration(p)} for name, p in sorted(groups.items())}


def attribution(runs):
    base, _ = resolved(runs["1-1"]["details"]["trades"])
    base_reason = {_entry_key(t): t["exitReason"] for t in base}
    cells = {}
    unresolved = {}
    for cell in CELLS:
        trades, unresolved[cell] = resolved(runs[cell]["details"]["trades"])
        cells[cell] = {}
        for period in PERIOD_NAMES:
            sub = [t for t in trades if in_period(t["date"], period)]
            pnls = [t["netPnl"] for t in sub]
            entry = {"all": {**group_stats(pnls), "concentration": concentration(pnls)},
                     "exitOwn": _group_table(sub, lambda t: t["exitReason"])}
            for dim in FIXED_DIMS:
                entry[dim] = _group_table(sub, lambda t, dim=dim: group_keys(
                    t, base_reason.get(_entry_key(t), "UNRESOLVED_IN_BASE"))[dim])
            cells[cell][period] = entry
    flags, base_flip, dominant, dominant_flip, small_flip = {}, {}, {}, {}, {}
    for period in PERIOD_NAMES:
        base_flip[period] = sign_flag([cells[c][period]["all"]["net"] for c in CELLS])
        flags[period], dominant[period] = {}, {}
        dominant_flip[period], small_flip[period] = False, False
        for dim in FIXED_DIMS:
            names = sorted({g for c in CELLS for g in cells[c][period][dim]})
            flags[period][dim] = {g: sign_flag([cells[c][period][dim].get(g, {"net": 0.0})["net"] for c in CELLS])
                                  for g in names}
            dominant[period][dim] = dominant_groups({g: v["net"] for g, v in cells["1-1"][period][dim].items()})
            for g in names:
                if flags[period][dim][g]:
                    if g in dominant[period][dim]:
                        dominant_flip[period] = True
                    else:
                        small_flip[period] = True
    return {"cells": cells, "unresolved": unresolved, "signFlags": flags, "baseFlip": base_flip,
            "dominant": dominant, "dominantFlip": dominant_flip, "smallFlip": small_flip}


# ---------------------------------------------------------------- Task 4: contract close and stop paths

def contract_close(date):
    early = EARLY_CLOSES.get(date)
    return _minute(early) if early else CONTRACT_CLOSE


def _touch(c, side, short):
    return c[1] >= short if side == "CALL" else c[2] <= short


def _valid_by_minute(candles):
    out = {}
    for c in candles:
        if d10.valid_bar(c):
            out.setdefault(_minute(c[0]), c)
    return out


def observe(valid, lo, hi, side, short):
    """Touch and completeness over the bar labels lo..hi (minutes, inclusive, 5-minute grid)."""
    if lo > hi:
        return {"touched": False, "complete": True}
    labels = range(lo, hi + 1, 5)
    return {"touched": any(m in valid and _touch(valid[m], side, short) for m in labels),
            "complete": all(m in valid for m in labels)}


def proxy_intrinsic(side, short, long, spx):
    width = abs(long - short)
    value = spx - short if side == "CALL" else short - spx
    return min(width, max(0.0, value))


def stop_class(t, stop_time, candles, date):
    valid = _valid_by_minute(candles)
    close = contract_close(date)
    first, decision = d10.first_label(t["entryTime"]), _minute(stop_time)
    side, short = t["side"], t["shortStrike"]
    before = observe(valid, first, decision - 5, side, short)
    after = observe(valid, decision, close - 5, side, short)
    truncated = not valid or max(valid) + 5 < close
    proxy = None if truncated or (close - 5) not in valid else valid[close - 5][3]
    intrinsic = None if proxy is None else proxy_intrinsic(side, short, t["longStrike"], proxy)
    if before["touched"]:
        cls = "T"
    elif before["complete"] and after["touched"]:
        cls = "L"
    elif before["complete"] and after["complete"] and intrinsic is not None:
        cls = "M" if intrinsic == 0 else "N"
    else:
        cls = "U"
    return {"cls": cls, "before": before, "after": after, "truncated": truncated, "proxySpx": proxy,
            "proxyIntrinsic": intrinsic}


def _class_of(t, stop_time, candles_for):
    candles = candles_for(t["date"])
    if isinstance(candles, Exception):
        return {"cls": "U", "before": None, "after": None, "truncated": None, "proxySpx": None,
                "proxyIntrinsic": None, "note": f"candles unreadable: {type(candles).__name__}"}
    return stop_class(t, stop_time, candles, t["date"])


def _max_loss(t):
    return (abs(t["longStrike"] - t["shortStrike"]) - t["entryFill"]) * 100


def fixed_list(runs, candles_for):
    base, _ = resolved(runs["1-1"]["details"]["trades"])
    by_cell = {cell: {_entry_key(t): t for t in runs[cell]["details"]["trades"]} for cell in CELLS}
    rows = []
    for t in base:
        if t["exitReason"] != STOP:
            continue
        c = _class_of(t, t["exitTime"], candles_for)
        row = {"date": t["date"], "side": t["side"], "entryTime": t["entryTime"], "stopTime": t["exitTime"],
               "class": c, "cells": {}}
        for cell in CELLS:
            ct = by_cell[cell].get(_entry_key(t))
            if ct is None:
                row["cells"][cell] = None
                continue
            hold = None if c["proxyIntrinsic"] is None else (ct["entryFill"] - c["proxyIntrinsic"]) * 100
            row["cells"][cell] = {"exitReason": ct.get("exitReason"), "exitTime": ct.get("exitTime"),
                                  "netPnl": ct.get("netPnl"), "entryFill": ct.get("entryFill"),
                                  "holdToExpiry": hold, "maxLoss": _max_loss(ct)}
        rows.append(row)
    return rows


def x1_gate(runs, candles_for):
    gate = {}
    for cell in CELLS:
        trades, _ = resolved(runs[cell]["details"]["trades"])
        gate[cell] = {}
        for period in ("development", "reference"):
            stops = [t for t in trades if t["exitReason"] == STOP and period_of(t["date"]) == period]
            by_class = {k: {"n": 0, "loss": 0.0} for k in ("T", "L", "M", "N", "U")}
            for t in stops:
                k = _class_of(t, t["exitTime"], candles_for)["cls"]
                by_class[k]["n"] += 1
                by_class[k]["loss"] += max(0.0, -t["netPnl"])
            denom = sum(v["loss"] for v in by_class.values())
            share = by_class["M"]["loss"] / denom if denom > 0 else None
            gate[cell][period] = {"stops": len(stops), "denominator": denom, "byClass": by_class, "mShare": share,
                                  "pass": None if share is None else share >= X1_SHARE,
                                  "status": "UNDECIDABLE" if share is None else
                                  ("PASS" if share >= X1_SHARE else "FAIL")}
    return gate


# ---------------------------------------------------------------- Task 5: cost stress

def fill_units(t):
    return 0.5 if t.get("exitReason") == SETTLED else 1.0


def stressed_net(trades, x):
    return sum(t["netPnl"] for t in trades) - 100 * x * sum(fill_units(t) for t in trades)


def break_even(trades):
    units = sum(fill_units(t) for t in trades)
    return None if units == 0 else sum(t["netPnl"] for t in trades) / (100 * units)


def cost_table(runs):
    out = {}
    for cell in CELLS:
        trades, n_unresolved = resolved(runs[cell]["details"]["trades"])
        out[cell] = {"unresolved": n_unresolved}
        for period in PERIOD_NAMES:
            sub = [t for t in trades if in_period(t["date"], period)]
            out[cell][period] = {"n": len(sub), "settled": sum(1 for t in sub if t.get("exitReason") == SETTLED),
                                 "net": sum(t["netPnl"] for t in sub), "breakEven": break_even(sub),
                                 "grid": {f"{x:.2f}": stressed_net(sub, x) for x in COST_GRID}}
    return out


# ---------------------------------------------------------------- Task 6: positions

_DATE_FILE = re.compile(r"^(\d{4}-\d{2}-\d{2})\.json$")


def position_dates(raw_dir):
    """Dates of the files in the opened span, from directory names only (no file after LAST_OPEN is opened)."""
    out = []
    for p in Path(raw_dir).iterdir():
        mt = _DATE_FILE.match(p.name)
        if mt and SPAN[0] <= mt.group(1) <= LAST_OPEN:
            out.append(mt.group(1))
    return sorted(out)


def load_positions(raw_dir, date):
    if date > LAST_OPEN:
        raise d10.ReadGuardError(f"{date} is after {LAST_OPEN}: its file must not be read")
    content = _read(Path(raw_dir, f"{date}.json"))
    return (content.get("positions") if isinstance(content, dict) else None) or []


def parse_ny_time(text):
    """(date, HH:MM:SS) of a positions time. The files' times are New York time; a trailing Z does not mean UTC."""
    if not isinstance(text, str):
        return None
    mt = re.fullmatch(r"(\d{4}-\d{2}-\d{2})T(\d{2}:\d{2})(?::(\d{2}))?(?:\.\d+)?Z?", text.strip())
    if not mt:
        return None
    return mt.group(1), f"{mt.group(2)}:{mt.group(3) or '00'}"


def _strikes(p):
    try:
        a, b = (float(x) for x in str(p.get("strike", "")).split("/"))
    except ValueError:
        return None
    if a == b or a <= 0 or b <= 0:
        return None
    return (min(a, b), max(a, b)) if p.get("optionType") == "CALL" else (max(a, b), min(a, b))


def inventory_rows(date, positions):
    rows = []
    for i, p in enumerate(positions):
        strikes = _strikes(p) if p.get("optionType") in ("CALL", "PUT") else None
        expiry = next((p[k] for k in EXPIRY_KEYS if p.get(k)), None)
        zero_dte = "unverified" if expiry is None else ("verified" if str(expiry)[:10] == date else "not 0DTE")
        exits = [{"time": parse_ny_time(e.get("exitTime")), "quantity": e.get("exitQuantity"),
                  "price": e.get("exitPrice")} for e in p.get("exits") or []]
        qty = p.get("quantityInitial") or 0
        rows.append({"date": date, "index": i, "id": p.get("id"), "side": p.get("optionType"),
                     "short": strikes[0] if strikes else None, "long": strikes[1] if strikes else None,
                     "vertical": strikes is not None, "entry": parse_ny_time(p.get("entryTime")),
                     "entryPrice": p.get("entryPrice"), "quantity": qty, "exits": exits,
                     "heldToExpiry": max(0, qty - sum(e["quantity"] or 0 for e in exits)),
                     "expiry": expiry, "zeroDte": zero_dte})
    return rows


def inventory(raw_dir):
    rows = []
    for date in position_dates(raw_dir):
        rows += inventory_rows(date, load_positions(raw_dir, date))
    return rows


def _pid(row):
    return f"pos:{row['date']}:{row['index']}"


def probe_requests(rows, base_trades):
    reqs = [{"id": f"v3:{t['date']}", "date": t["date"], "time": t["entryTime"], "side": t["side"],
             "shortStrike": t["shortStrike"], "longStrike": t["longStrike"]} for t in base_trades]
    for row in rows:
        if not row["vertical"] or row["entry"] is None:
            continue
        common = {"side": row["side"], "shortStrike": row["short"], "longStrike": row["long"]}
        reqs.append({"id": _pid(row) + ":entry", "date": row["entry"][0], "time": row["entry"][1], **common})
        for j, e in enumerate(row["exits"]):
            if e["time"] is not None and e["price"] is not None:
                reqs.append({"id": f"{_pid(row)}:exit:{j}", "date": e["time"][0], "time": e["time"][1], **common})
    return reqs


def reproduction_problems(probe, base_trades):
    out = []
    for t in base_trades:
        r = probe.get(f"v3:{t['date']}")
        if r is None or r.get("reason") or r.get("modelPrice") != t["entryPrice"]:
            out.append(f"v3 {t['date']} {t['entryTime']}: model {None if r is None else r.get('modelPrice')} "
                       f"({None if r is None else r.get('reason')}) != entryPrice {t['entryPrice']}")
    return out


def _stats(rows, key):
    vals = [r[key] for r in rows if r.get(key) is not None]
    return {"median": _median(vals), "min": min(vals) if vals else None, "max": max(vals) if vals else None}


def _summary(rows):
    out = {"n": len(rows)}
    for key in ("diffMid", "ratioMid", "diffSim", "adverse", "gapMinutes"):
        out[key] = _stats(rows, key)
    return out


def _summaries(rows, weighted=False):
    months = sorted({r["month"] for r in rows})
    out = {"all": _summary(rows), "grid": _summary([r for r in rows if r["grid"]]),
           "verified": _summary([r for r in rows if r["zeroDte"] == "verified"]),
           "byMonth": {mo: _summary([r for r in rows if r["month"] == mo]) for mo in months}}
    if weighted:
        q = sum(r["quantity"] or 0 for r in rows)
        out["quantityWeighted"] = {k: (sum((r["quantity"] or 0) * r[k] for r in rows) / q if q else None)
                                   for k in ("diffMid", "adverse")}
    return out


def compare(rows, probe):
    unmatched = {"entry": Counter(), "exit": Counter()}
    entry_rows, exit_rows = [], []

    def priced(rid, kind):
        r = probe.get(rid)
        if r is None or r.get("reason") or r.get("modelPrice") is None:
            unmatched[kind][PROBE_REASONS.get(None if r is None else r.get("reason"), "pricing refused")] += 1
            return None
        return r

    for row in rows:
        if not row["vertical"]:
            unmatched["entry"]["not a vertical"] += 1
            unmatched["exit"]["not a vertical"] += len(row["exits"])
            continue
        if row["heldToExpiry"]:
            unmatched["exit"]["held to expiry"] += 1
        base = {"position": _pid(row), "side": row["side"], "zeroDte": row["zeroDte"], "month": row["date"][:7]}
        if row["entry"] is None or row["entryPrice"] is None:
            unmatched["entry"]["time missing" if row["entry"] is None else "pricing refused"] += 1
        else:
            r = priced(_pid(row) + ":entry", "entry")
            if r is not None:
                mid, real = r["modelPrice"], row["entryPrice"]
                sim = mid - SLIPPAGE
                entry_rows.append({**base, "real": real, "mid": mid, "sim": sim, "diffMid": real - mid,
                                   "ratioMid": real / mid if mid > 0 else None, "diffSim": real - sim,
                                   "adverse": sim - real, "gapMinutes": r["gapMinutes"],
                                   "gapSeconds": r.get("gapSeconds"), "step": r["step"],
                                   "grid": r.get("gapSeconds") == 0})
        for j, e in enumerate(row["exits"]):
            if e["time"] is None:
                unmatched["exit"]["time missing"] += 1
                continue
            if e["price"] is None:
                unmatched["exit"]["exit price missing"] += 1
                continue
            r = priced(f"{_pid(row)}:exit:{j}", "exit")
            if r is None:
                continue
            mid, real = r["modelPrice"], e["price"]
            sim = mid + SLIPPAGE
            exit_rows.append({**base, "exit": j, "quantity": e["quantity"], "real": real, "mid": mid, "sim": sim,
                              "diffMid": real - mid, "ratioMid": real / mid if mid > 0 else None,
                              "diffSim": real - sim, "adverse": real - sim, "gapMinutes": r["gapMinutes"],
                              "gapSeconds": r.get("gapSeconds"), "step": r["step"],
                              "grid": r.get("gapSeconds") == 0})
    return {"entry": {"rows": entry_rows, "summary": _summaries(entry_rows)},
            "exit": {"rows": exit_rows, "summary": _summaries(exit_rows, weighted=True)},
            "unmatched": {k: dict(v) for k, v in unmatched.items()}}


# ---------------------------------------------------------------- Task 7: verdicts

def pricing_verdict(base_flip, dominant_flip, small_flip, ratio_median, n_entries):
    ratio_out = (n_entries >= MIN_MATCHED and ratio_median is not None
                 and not RATIO_BAND[0] <= ratio_median <= RATIO_BAND[1])
    if base_flip or dominant_flip or ratio_out:
        return "PRIORITY"
    return "OPEN" if small_flip else "NOT INDICATED"


def execution_verdict(x_star, adverse_median, n_entries):
    combined = x_star.get("combined")
    adverse_pos = adverse_median is not None and adverse_median > 0
    if combined is not None and combined < MODEL_ROUND_TRIP:
        return "PRIORITY"
    if n_entries >= MIN_MATCHED and adverse_pos and combined is not None and adverse_median >= combined / 2:
        return "PRIORITY"
    below = [p for p in ("development", "reference") if x_star.get(p) is not None and x_star[p] < MODEL_ROUND_TRIP]
    if len(below) == 1 or (adverse_pos and 0 < n_entries < MIN_MATCHED):
        return "OPEN"
    return "NOT INDICATED"


def x1_qualifies(gate):
    return sum(1 for c in CELLS if gate[c]["development"]["pass"] is True
               and gate[c]["reference"]["pass"] is True) >= X1_CELLS


def x2_choice(attr):
    cells = attr["cells"]
    qualified = []
    for order, (dim, name) in enumerate(X2_ORDER):
        base = cells["1-1"]["combined"].get(dim, {}).get(name)
        if base is None or base["n"] < X2_MIN_TRADES:
            continue
        ok = True
        for cell in CELLS:
            for period in ("development", "reference"):
                g = cells[cell][period].get(dim, {}).get(name)
                if g is None or not g["net"] < 0 or g["concentration"]["oneDayDependent"]:
                    ok = False
        if ok:
            qualified.append((base["net"], order, (dim, name)))
    return min(qualified)[2] if qualified else None


def verdicts(attr, cost, cmp, gate):
    entries = cmp["entry"]["summary"]["all"]
    base_x = {p: cost["1-1"][p]["breakEven"] for p in PERIOD_NAMES}
    x1 = x1_qualifies(gate)
    x2 = x2_choice(attr)
    return {
        "pricing": pricing_verdict(any(attr["baseFlip"].values()), any(attr["dominantFlip"].values()),
                                   any(attr["smallFlip"].values()), entries["ratioMid"]["median"], entries["n"]),
        "flips": {k: attr[k] for k in ("baseFlip", "dominantFlip", "smallFlip")},
        "execution": execution_verdict(base_x, entries["adverse"]["median"], entries["n"]),
        "strategy": "PRIORITY" if (x1 or x2) else "NOT INDICATED",
        "x1Qualifies": x1, "x2Choice": list(x2) if x2 else None}


MISSING = {
    "pricing": ["leg quotes while a position is held (D016)", "quotes at v3's own strikes and times",
                "fills or quotes after 2026-11-24 (sealed)"],
    "execution": ["executable bid/ask at fill time", "a stated contract expiry for each position",
                  "more real fills (about 21 positions, chosen by the user)"],
    "strategy": ["an independent sample: every Phase 2 result on the opened 146 days is exploratory"]}


# ---------------------------------------------------------------- run, render, main

def run_probe(java, jar, config, raw_dir, requests, workdir, tag):
    req, out = Path(workdir, f"probe-{tag}-requests.json"), Path(workdir, f"probe-{tag}-results.json")
    _write_new(req, json.dumps(requests, indent=1) + "\n")
    data_dir, dataset = Path(raw_dir).parent, Path(raw_dir).name
    if _read(config).get("dataset") != dataset:
        raise ValueError(f"the config's dataset is not {dataset}")
    proc = subprocess.run([java, "-jar", str(jar), "price-spreads", "--config", str(config), "--data-dir",
                           str(data_dir), "--to", LAST_OPEN, "--requests", str(req), "--out", str(out),
                           "--max-gap", str(MAX_GAP)], capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"price-spreads exit {proc.returncode}: {proc.stderr.strip()[:500]}")
    return {r["id"]: r for r in _read(out)}, sha256(req), sha256(out)


def _f(x, digits=2):
    if x is None:
        return "-"
    if isinstance(x, bool):
        return "yes" if x else "no"
    return f"{x:.{digits}f}"


def render(rep):
    v = rep["verdicts"]
    out = ["# M011 Phase 1 result: where v3 most needs improvement", "",
           f"- Inputs: four v3 runs at `{COMMIT}` and D015 `{D015}`; candles and `positions` of "
           f"{SPAN[0]}..{LAST_OPEN} only. Design: M011 revision 2.", "", "## Checks", ""]
    out += [f"- {name}: {'PASS' if not probs else 'FAIL: ' + '; '.join(probs[:5])}" for name, probs in rep["checks"]]
    out += ["", "## Verdicts (independent lines)", "",
            "| Line | Verdict |", "|---|---|",
            f"| Pricing | {v['pricing']} |", f"| Execution and cost | {v['execution']} |",
            f"| Strategy | {v['strategy']} (X1 qualifies: {_f(v['x1Qualifies'])}; X2 group: "
            f"{' '.join(v['x2Choice']) if v['x2Choice'] else 'none'}) |", "",
            "Sign flips across the four cells, by period (pricing uses any period):", "",
            "| Flip | " + " | ".join(PERIOD_NAMES) + " |", "|---|" + "---|" * len(PERIOD_NAMES)]
    for k in ("baseFlip", "dominantFlip", "smallFlip"):
        out.append(f"| {k} | " + " | ".join(_f(v["flips"][k][p]) for p in PERIOD_NAMES) + " |")
    out += ["", "Missing data:", ""]
    out += [f"- {line}: {'; '.join(items)}" for line, items in MISSING.items()]
    a = rep["attribution"]
    out += ["", "## A. Attribution (net P&L, USD per one-lot)", "",
            "| Period | " + " | ".join(CELLS) + " | sign flag |", "|---|" + "---|" * (len(CELLS) + 1)]
    for p in PERIOD_NAMES:
        out.append(f"| {p} | " + " | ".join(_f(a["cells"][c][p]["all"]["net"]) for c in CELLS)
                   + f" | {_f(a['baseFlip'][p])} |")
    for dim in FIXED_DIMS + ("exitOwn",):
        out += ["", f"### {dim} (combined)", "",
                "| Group | " + " | ".join(f"{c} n / net / mean / worst" for c in CELLS) + " | flag | dominant |",
                "|---|" + "---|" * (len(CELLS) + 2)]
        names = sorted({g for c in CELLS for g in a["cells"][c]["combined"][dim]})
        for g in names:
            cells = []
            for c in CELLS:
                s = a["cells"][c]["combined"][dim].get(g)
                cells.append("-" if s is None else f"{s['n']} / {_f(s['net'])} / {_f(s['mean'])} / {_f(s['worst'])}")
            flag = a["signFlags"]["combined"].get(dim, {}).get(g)
            dom = g in a["dominant"]["combined"].get(dim, [])
            out.append(f"| {g} | " + " | ".join(cells) + f" | {_f(flag) if flag is not None else '-'} | "
                       f"{_f(dom) if dim != 'exitOwn' else '-'} |")
    out += ["", "### Concentration and stability (base cell)", "",
            "| Period | Dimension | Group | worst 1/3/5 share | best 1/3/5 share | one-day | two-day |",
            "|---|---|---|---|---|---|---|"]
    for p in PERIOD_NAMES:
        for dim in FIXED_DIMS:
            for g, s in a["cells"]["1-1"][p][dim].items():
                c = s["concentration"]
                out.append(f"| {p} | {dim} | {g} | " + "/".join(_f(c["worstShare"][k]) for k in ("1", "3", "5"))
                           + " | " + "/".join(_f(c["bestShare"][k]) for k in ("1", "3", "5"))
                           + f" | {_f(c['oneDayDependent'])} | {_f(c['twoDayDependent'])} |")
    out += ["", "## B1. Stop paths", "", "### X1 gate (each cell's own stops and stop times)", "",
            "| Cell | Period | stops | loss | T | L | M | N | U | M share | status |",
            "|---|---|---|---|---|---|---|---|---|---|---|"]
    for c in CELLS:
        for p in ("development", "reference"):
            g = rep["x1Gate"][c][p]
            bc = g["byClass"]
            out.append(f"| {c} | {p} | {g['stops']} | {_f(g['denominator'])} | "
                       + " | ".join(f"{bc[k]['n']} / {_f(bc[k]['loss'])}" for k in ("T", "L", "M", "N", "U"))
                       + f" | {_f(g['mShare'], 3)} | {g['status']} |")
    out += ["", "### Fixed list: the base cell's stops in every cell", "",
            "| Date | Side | Entry | Stop | Class | " + " | ".join(f"{c} exit / P&L / hold / max loss" for c in CELLS)
            + " |", "|---|---|---|---|---|" + "---|" * len(CELLS)]
    for r in rep["fixedList"]:
        cells = []
        for c in CELLS:
            x = r["cells"][c]
            cells.append("-" if x is None else f"{x['exitReason']} {x['exitTime']} / {_f(x['netPnl'])} / "
                         f"{_f(x['holdToExpiry'])} / {_f(x['maxLoss'])}")
        out.append(f"| {r['date']} | {r['side']} | {r['entryTime']} | {r['stopTime']} | {r['class']['cls']} | "
                   + " | ".join(cells) + " |")
    out += ["", "## B2. Model-fill differences against `positions`", "",
            f"- Positions: {rep['positions']['count']}; 0DTE status: {rep['positions']['zeroDte']}.",
            f"- Unmatched: entry {rep['compare']['unmatched']['entry']}, exit {rep['compare']['unmatched']['exit']}.",
            "", "| Kind | Subset | n | real - mid (median, range) | real / mid | real - simulated | adverse | gap |",
            "|---|---|---|---|---|---|---|---|"]
    for kind in ("entry", "exit"):
        for subset in ("all", "grid", "verified"):
            s = rep["compare"][kind]["summary"][subset]
            cells = [f"{_f(s[k]['median'], 3)} ({_f(s[k]['min'], 3)}..{_f(s[k]['max'], 3)})"
                     for k in ("diffMid", "ratioMid", "diffSim", "adverse", "gapMinutes")]
            out.append(f"| {kind} | {subset} | {s['n']} | " + " | ".join(cells) + " |")
    out += ["", "## B3. Cost stress (extra round-trip cost per spread, points)", "",
            "| Cell | Period | n | net | break-even x* | " + " | ".join(f"{x:.2f}" for x in COST_GRID) + " |",
            "|---|---|---|---|---|" + "---|" * len(COST_GRID)]
    for c in CELLS:
        for p in PERIOD_NAMES:
            s = rep["cost"][c][p]
            out.append(f"| {c} | {p} | {s['n']} | {_f(s['net'])} | {_f(s['breakEven'], 3)} | "
                       + " | ".join(_f(s["grid"][f"{x:.2f}"]) for x in COST_GRID) + " |")
    return "\n".join(out) + "\n"


def score(runs, d015, raw_dir, java, jar, config, workdir):
    checks = [("runs", run_problems(runs, d015)), ("entry identity", entry_identity_problems(runs))]
    if any(p for _, p in checks):
        return {"ok": False, "checks": checks}
    base, _ = resolved(runs["1-1"]["details"]["trades"])
    # the reproduction check comes before any real position is priced (spec 4.2): two separate probe calls
    v3_probe, v3_req_sha, v3_res_sha = run_probe(java, jar, config, raw_dir, probe_requests([], base), workdir, "v3")
    checks.append(("pricing tool reproduces every base-cell entry price", reproduction_problems(v3_probe, base)))
    if any(p for _, p in checks):
        return {"ok": False, "checks": checks}
    rows = inventory(raw_dir)
    probe, req_sha, res_sha = run_probe(java, jar, config, raw_dir, probe_requests(rows, []), workdir, "positions")
    cache = {}

    def candles_for(date):
        if date not in cache:
            try:
                cache[date] = d10.load_candles(raw_dir, date)
            except (OSError, ValueError) as e:
                cache[date] = e
        return cache[date]

    attr = attribution(runs)
    gate = x1_gate(runs, candles_for)
    fixed = fixed_list(runs, candles_for)
    cost = cost_table(runs)
    cmp = compare(rows, probe)
    late = sorted({d for d in d10.READ_DATES if d > LAST_OPEN})
    checks.append(("candle files read", [f"{d} after {LAST_OPEN}" for d in late]))
    if late:
        return {"ok": False, "checks": checks}
    return {"ok": True, "checks": checks, "attribution": attr, "x1Gate": gate, "fixedList": fixed, "cost": cost,
            "compare": cmp, "verdicts": verdicts(attr, cost, cmp, gate), "missing": MISSING, "sources": SOURCES,
            "positions": {"count": len(rows), "zeroDte": dict(Counter(r["zeroDte"] for r in rows)),
                          "rows": rows},
            "probe": {"v3": {"requestsSha256": v3_req_sha, "resultsSha256": v3_res_sha, "requests": len(v3_probe)},
                      "positions": {"requestsSha256": req_sha, "resultsSha256": res_sha, "requests": len(probe)}}}


def main(argv):
    p = argparse.ArgumentParser(prog="m011-v3-diagnosis.py", description=__doc__.split("\n")[0])
    p.add_argument("--raw-dir", required=True, help="the rawdata directory (dataset files {date}.json)")
    p.add_argument("--results-dir", required=True, help="directory holding the run JSON files")
    p.add_argument("--jar", required=True, help="tradeevo.jar built from the approved commit")
    p.add_argument("--java", required=True, help="the Java 25 executable")
    p.add_argument("--config", default=str(V3_CONFIG))
    p.add_argument("--out", required=True, help="output prefix; PREFIX.json and PREFIX.md are created")
    try:
        a = p.parse_args(argv)
    except SystemExit as err:
        return 0 if err.code == 0 else 2
    json_path, md_path = Path(a.out + ".json"), Path(a.out + ".md")
    for x in (json_path, md_path):
        if x.exists():
            print(f"{x} exists: outputs are create-only", file=sys.stderr)
            return 2
    paths = {cell: Path(a.results_dir, f"{rid}.json") for cell, rid in RUNS.items()}
    paths["D015"] = Path(a.results_dir, f"{D015}.json")
    runs = {cell: _read(paths[cell]) for cell in CELLS}
    d015 = _read(paths["D015"])
    try:
        with tempfile.TemporaryDirectory() as work:
            rep = score(runs, d015, a.raw_dir, a.java, a.jar, a.config, work)
    except d10.ReadGuardError as e:
        print(f"seal: {e}", file=sys.stderr)
        return 3
    if not rep["ok"]:
        for name, probs in rep["checks"]:
            print(f"{name}: {'PASS' if not probs else 'FAIL'}", file=sys.stderr)
            for x in probs[:10]:
                print(f"  - {x}", file=sys.stderr)
        return 3
    rep["inputs"] = {k: {"path": str(v), "sha256": sha256(v)} for k, v in paths.items()}
    rep["inputs"]["config"] = {"path": str(a.config), "sha256": sha256(a.config)}
    _write_new(json_path, json.dumps(rep, indent=1, sort_keys=True, default=str) + "\n")
    _write_new(md_path, render(rep))
    print(f"wrote {json_path} ({sha256(json_path)}) and {md_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
