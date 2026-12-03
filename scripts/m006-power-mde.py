"""M006: statistical power, minimum detectable effect and the acceptance gate (read-only simulation).

Spec: strategies/odte-spx-credit-spread/research/M006-power-and-mde.md (revision 2).
Plan: docs/superpowers/plans/2026-12-03-m006-power-mde.md.

Stages (each runs only when the previous one passes):
  1. inputs: load, fingerprint, seal (no date after 2026-11-24 anywhere in an input);
  2. reconciliation: unresolved trades stop; four cells per run; v3 equals D015; changed-day library as published;
  3. historical scoring: each experiment by its own rules (A017, A018, A019, A020);
  4. simulation self-test;
  5. the grid (official run only; the script and its local modules must be tracked by HEAD and unchanged).

No backtest is run and no raw candle data is read.
"""
import argparse
import datetime
import hashlib
import importlib.util
import json
import math
import re
import subprocess
import sys
import zlib
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np


def _load(name, filename):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(filename))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


e15 = _load("e015_cross_divergence", "e015-cross-divergence.py")
val = _load("e017_validation", "e017-validation.py")
cmp = e15.cmp

SCRIPTS = Path(__file__).resolve().parent
REPO = SCRIPTS.parent
RESULTS_DIR = Path("C:/Workspaces/sharedData/ODTE-SPX/backtest-results")
SEAL = "2026-11-24"
SPAN = ("2026-04-01", "2026-11-24")
PERIODS = {"development": ("2026-04-01", "2026-08-31"), "reference": ("2026-09-01", "2026-11-24")}
CELLS = [tuple(c) for c in val.CELLS]
NEAR_EM = e15.NEAR_EM
IDENTITY_KEYS = e15.IDENTITY_KEYS

RUNS = {
    ("E015", "v3"): ["20261203-030819-d036cd28", "20261203-030848-78f935db", "20261203-030914-f1f8891d",
                     "20261203-030935-b3670d04"],
    ("E015", "cand"): ["20261203-030953-50237f07", "20261203-031011-55cad4f8", "20261203-031027-b7c2cbd9",
                       "20261203-031038-ac324e57"],
    ("E016", "v3"): ["20261203-044107-9f628490", "20261203-044115-f3d68098", "20261203-044121-2d1d1e52",
                     "20261203-044130-16334e8e"],
    ("E016", "cand"): ["20261203-044140-3a79ac4f", "20261203-044150-1267eca4", "20261203-044156-892d9829",
                       "20261203-044202-508cf6dc"],
    ("E017", "v3"): ["20261203-065711-97f6a2e8", "20261203-065726-1372778f", "20261203-065734-db1eafa5",
                     "20261203-065741-054d6b01"],
    ("E017", "cand"): ["20261203-065749-c0dc6cde", "20261203-065759-ffd9c7a2", "20261203-065807-625ab44a",
                       "20261203-065815-7f59458a"],
}
SOURCES_EXP = ("E015", "E016", "E017")
D015 = "20261202-184054-98cce0f1"

HOLIDAYS = ("2026-04-03", "2026-05-25", "2026-06-19", "2026-07-03", "2026-09-07")
EXCHANGE_DAYS = 165
USABLE_DAYS = 146

N_GRID = (50, 100, 150, 250, 500, 1000)
P_GRID = (0.10, 0.25, 0.50)
DELTAS = (-6, -3, 0, 1, 2, 3, 5, 8, 12, 20)
MECHS = ("A", "B", "C", "D")
SCHEMES = ("daily", "weekly")
SOURCES = ("S-all", "S-dev", "S-ref", "S-switch")
SUB_N = (50, 250)
SUB_P = 0.25
POWER = 0.8
Z = 1.645 + 0.842
REPS = 2000
SELF_REPS = 300
CELL_BUDGET = 400_000          # replicates x days simulated per chunk
MIN_CHANGED = 5
MIN_V3_TRADES = 20

CRITERIA = ("net", "cells", "pf", "dd", "exp", "freq", "days", "near")
CRIT_LABEL = {"net": "C1 net P&L", "cells": "C2 not below v3 in 3 of 4 cells", "pf": "C3 profit factor",
              "dd": "C4 max drawdown", "exp": "C5 expectancy", "freq": "C6 trade frequency",
              "days": "C7 changed days better > worse", "near": "C8 near-strike at 60 min"}
INSUFFICIENT, REJECT_ROW2, REJECT_ROW3, PASS, INCONCLUSIVE = range(5)
VERDICTS = ("INSUFFICIENT", "REJECT_ROW2", "REJECT_ROW3", "PASS", "INCONCLUSIVE")

EXPECTED_LIBRARY = {("E015", "development"): (7, -234.64), ("E016", "development"): (18, -731.04),
                    ("E017", "development"): (27, 315.46), ("E017", "reference"): (13, -284.32)}

# case: (source, period, rules, (v3 net, cand net), passing criteria, verdict)
HISTORICAL = {
    "E015 (A017)": ("E015", "development", "E015", (-475.14, -709.78), {"freq"}, "REJECTED (row 2)"),
    "E016 (A018)": ("E016", "development", "development", (-475.14, -1206.18), {"freq"}, "REJECTED (row 2)"),
    "E017 development (A019)": ("E017", "development", "development", (-475.14, -159.68), set(CRITERIA),
                                "PENDING_VALIDATION"),
    "E017 reference (A020)": ("E017", "reference", "reference", (761.32, 477.00), {"freq"},
                              "NOT VALIDATED (row 2)"),
}


# ---------------------------------------------------------------- inputs (stage 1)

def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_runs(results_dir, runs=None, d015=None):
    """Load every run, keyed by (source, arm, cell); the cell comes from the manifest."""
    runs = RUNS if runs is None else runs
    out, shas = {}, {}
    todo = [(src, arm, rid) for (src, arm), ids in runs.items() for rid in ids]
    if d015:
        todo.append(("D015", "v3", d015))
    for src, arm, rid in todo:
        path = Path(results_dir) / f"{rid}.json"
        if not path.exists():
            raise ValueError(f"missing run file {path}")
        run = json.loads(path.read_text(encoding="utf-8"))
        if run.get("status") != "COMPLETED":
            raise ValueError(f"run {rid}: status {run.get('status')}")
        key = (src, arm, tuple(val._scenario(run)))
        if key in out and out[key]["runId"] != run["runId"]:
            raise ValueError(f"duplicate cell {key[2]} for {src} {arm}: {out[key]['runId']} and {rid}")
        out[key] = run
        shas[rid] = sha256(path)
    return out, shas


def seal_problems(run):
    rid = run.get("runId")
    det = run.get("details", {})
    man = run.get("manifest", {})
    fields = {"startDate": [run.get("startDate")], "endDate": [run.get("endDate")],
              "dataDates": run.get("dataDates", []),
              "missingDates": man.get("missingDates") if isinstance(man.get("missingDates"), list) else [],
              "closedDates": man.get("closedDates") if isinstance(man.get("closedDates"), list) else [],
              "trades": [t.get("date") for t in det.get("trades", [])],
              "trace": [r.get("date") for r in det.get("trace", [])],
              "days": [d.get("date") for d in det.get("days", [])],
              "dataErrors": [e.get("date") for e in det.get("dataErrors", [])]}
    out = []
    for name, dates in fields.items():
        late = sorted({d for d in dates if d and d > SEAL})
        if late:
            out.append(f"{rid}: {name} has dates after {SEAL}: {late[:5]}")
    # every other date anywhere in the file (warnings, vixRejections, dataFiles, ...), except the run's own timestamps
    seen = set()
    for path, text in _strings(run):
        if path.split(".")[0] in RUN_TIMESTAMPS:
            continue
        for d in DATE_RE.findall(text):
            if d > SEAL and (path.split("[")[0], d) not in seen:
                seen.add((path.split("[")[0], d))
                out.append(f"{rid}: {path} has date {d} after {SEAL}")
    return out


DATE_RE = re.compile(r"(?<!\d)(20\d\d-\d\d-\d\d)(?!\d)")
RUN_TIMESTAMPS = ("startedAt", "finishedAt")


def _strings(obj, path=""):
    """Every string value and key in a JSON object, with its path."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            p = f"{path}.{k}" if path else str(k)
            yield p, str(k)
            yield from _strings(v, p)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from _strings(v, f"{path}[{i}]")
    elif isinstance(obj, str):
        yield path, obj


def exchange_days(start, end, holidays):
    a, b = datetime.date.fromisoformat(start), datetime.date.fromisoformat(end)
    hol = {datetime.date.fromisoformat(h) for h in holidays}
    return sum(1 for i in range((b - a).days + 1)
               if (a + datetime.timedelta(i)).weekday() < 5 and a + datetime.timedelta(i) not in hol)


# ---------------------------------------------------------------- day records

class Codes:
    """Shared identity codes: 0 is no trade; equal identities get equal codes."""

    def __init__(self):
        self.map = {}

    def code(self, trade):
        if trade is None:
            return 0
        key = tuple(trade[k] for k in IDENTITY_KEYS)
        return self.map.setdefault(key, len(self.map) + 1)


@dataclass
class Days:
    dates: list
    pnl: np.ndarray      # float64[n, 4], CELLS order
    trade: np.ndarray    # bool[n]
    ident: np.ndarray    # int64[n]
    near: np.ndarray     # int8[n]: 1 near, 0 not near (or no trade), -1 missing observation
    entry: list
    side: list

    def take(self, idx):
        idx = np.asarray(idx, dtype=np.int64)
        return Days([self.dates[i] for i in idx], self.pnl[idx], self.trade[idx], self.ident[idx], self.near[idx],
                    [self.entry[i] for i in idx], [self.side[i] for i in idx])

    @staticmethod
    def concat(parts):
        return Days(sum((p.dates for p in parts), []), np.concatenate([p.pnl for p in parts]).reshape(-1, 4),
                    np.concatenate([p.trade for p in parts]), np.concatenate([p.ident for p in parts]),
                    np.concatenate([p.near for p in parts]), sum((p.entry for p in parts), []),
                    sum((p.side for p in parts), []))

    def period_mask(self, period):
        lo, hi = PERIODS[period]
        return np.array([lo <= d <= hi for d in self.dates], dtype=bool)


def _one_per_date(run):
    out = {}
    for t in run["details"]["trades"]:
        if t["date"] in out:
            raise ValueError(f"run {run['runId']}: two trades on {t['date']}")
        out[t["date"]] = t
    return out


def day_records(cells, codes):
    """Day records over the base run's trace dates; every cell run must have the same days and identities."""
    base = cells[CELLS[0]]
    if "trace" not in base["details"]:
        raise ValueError(f"run {base['runId']}: base cell has no trace")
    dates = sorted({r["date"] for r in base["details"]["trace"]})
    n = len(dates)
    pos = {d: i for i, d in enumerate(dates)}
    base_trades = _one_per_date(base)
    d = Days(dates, np.zeros((n, 4)), np.zeros(n, bool), np.zeros(n, np.int64), np.zeros(n, np.int8),
             [None] * n, [None] * n)
    for date, t in base_trades.items():
        if date not in pos:
            raise ValueError(f"run {base['runId']}: trade on {date} outside the traced days")
        i = pos[date]
        d.trade[i] = True
        d.ident[i] = codes.code(t)
        dist = t.get("distanceAt60mEm")
        d.near[i] = -1 if dist is None else (1 if dist <= NEAR_EM else 0)
        d.entry[i] = t["entryTime"]
        d.side[i] = t["side"]
    for k, cell in enumerate(CELLS):
        run = cells.get(cell)
        if run is None:
            continue
        if k:
            days = sorted(x["date"] for x in run["details"].get("days", []))
            if days != dates:
                raise ValueError(f"run {run['runId']} cell {cell}: days differ from the base run's trace dates")
        trades = _one_per_date(run)
        if {k_: codes.code(t) for k_, t in trades.items()} != {k_: codes.code(t) for k_, t in base_trades.items()}:
            raise ValueError(f"run {run['runId']} cell {cell}: entry identities differ from the base run")
        for date, t in trades.items():
            d.pnl[pos[date], k] = t["netPnl"] if t["netPnl"] is not None else np.nan
    return d


def all_days(runs, codes=None):
    codes = codes or Codes()
    days = {}
    for src in SOURCES_EXP:
        for arm in ("v3", "cand"):
            cells = {c: runs[(src, arm, c)] for c in CELLS if (src, arm, c) in runs}
            if cells:
                days[(src, arm)] = day_records(cells, codes)
    d015 = day_records({CELLS[0]: runs[("D015", "v3", CELLS[0])]}, codes) if ("D015", "v3", CELLS[0]) in runs \
        else None
    return days, d015


# ---------------------------------------------------------------- reconciliation and library (stage 2)

def unresolved_problems(runs):
    out = []
    for (src, arm, cell), run in sorted(runs.items(), key=lambda kv: (kv[0][0], kv[0][1], str(kv[0][2]))):
        for t in run["details"]["trades"]:
            if t.get("netPnl") is None:
                out.append(f"unresolved trade: run {run['runId']} ({src} {arm}), date {t['date']}, cell {cell}")
    return out


def reconcile(days, d015):
    out = []
    pos = {d: i for i, d in enumerate(d015.dates)}
    for (src, arm), v in sorted(days.items()):
        if arm != "v3":
            continue
        missing = [d for d in v.dates if d not in pos]
        if missing:
            out.append(f"{src} v3: dates not in D015: {missing[:5]}")
            continue
        idx = [pos[d] for d in v.dates]
        ref = d015.take(idx)
        bad = [v.dates[i] for i in range(len(v.dates))
               if v.ident[i] != ref.ident[i] or abs(v.pnl[i, 0] - ref.pnl[i, 0]) > 1e-9]
        if bad:
            out.append(f"{src} v3 differs from D015 on {len(bad)} day(s): {bad[:5]}")
    return out


@dataclass
class Library:
    v3: Days
    cand: Days
    source: list
    period: list
    cls: list
    weight: np.ndarray
    diff: np.ndarray
    added: np.ndarray


def _period(date):
    for k, (lo, hi) in PERIODS.items():
        if lo <= date <= hi:
            return k
    raise ValueError(f"date {date} outside the periods")


def _cls(v, c, i):
    if not v.trade[i]:
        return "added"
    if not c.trade[i]:
        return "removed"
    t = "earlier" if c.entry[i] < v.entry[i] else "later" if c.entry[i] > v.entry[i] else "same step"
    return t + (", side switch" if c.side[i] != v.side[i] else "")


def build_library(days):
    vs, cs, src, per, cls = [], [], [], [], []
    for s in SOURCES_EXP:
        if (s, "v3") not in days:
            continue
        v, c = days[(s, "v3")], days[(s, "cand")]
        if v.dates != c.dates:
            raise ValueError(f"{s}: v3 and candidate day lists differ")
        idx = np.flatnonzero(v.ident != c.ident)
        vs.append(v.take(idx))
        cs.append(c.take(idx))
        src += [s] * len(idx)
        per += [_period(v.dates[i]) for i in idx]
        cls += [_cls(v, c, i) for i in idx]
    v3, cand = Days.concat(vs), Days.concat(cs)
    return Library(v3, cand, src, per, cls, np.ones(len(src)), cand.pnl[:, 0] - v3.pnl[:, 0],
                   np.array([c == "added" for c in cls], dtype=bool))


def library_problems(lib, expected=None):
    expected = EXPECTED_LIBRARY if expected is None else expected
    out = []
    for (s, p), (n, total) in expected.items():
        mask = np.array([a == s and b == p for a, b in zip(lib.source, lib.period)], dtype=bool)
        got_n, got_sum = int(mask.sum()), float(lib.diff[mask].sum())
        # The published sums are differences of two nets each rounded to cents (E015: -709.78 - (-475.14) =
        # -234.64, unrounded -234.634), so they can be off by up to one cent.
        if got_n != n or abs(got_sum - total) > 0.01 + 1e-9:
            out.append(f"{s} {p}: {got_n} changed days summing to {got_sum:.2f}, expected {n} and {total:.2f}")
    return out


def library_summary(lib):
    by = {}
    for s, p in zip(lib.source, lib.period):
        by[f"{s} {p}"] = by.get(f"{s} {p}", 0) + 1
    w = {}
    for d, x in zip(lib.v3.dates, lib.weight):
        w[d] = w.get(d, 0.0) + float(x)
    cls = {}
    for c in lib.cls:
        cls[c] = cls.get(c, 0) + 1
    return {"pairs": len(lib.cls), "bySourcePeriod": by, "distinctDates": len(w),
            "repeatedDates": {d: x for d, x in sorted(w.items()) if x > 1}, "classes": cls,
            "sums": {f"{s} {p}": round(float(lib.diff[[a == s and b == p for a, b in zip(lib.source, lib.period)]]
                                             .sum()), 2) for (s, p) in EXPECTED_LIBRARY}}


# ---------------------------------------------------------------- scorer (stage 3)

@dataclass
class Batch:
    pnl: np.ndarray     # float64[R, N, 4]
    trade: np.ndarray   # bool[R, N]
    ident: np.ndarray   # int64[R, N]
    near: np.ndarray    # int8[R, N]


def batch_from_days(d):
    return Batch(d.pnl[None].copy(), d.trade[None].copy(), d.ident[None].copy(), d.near[None].copy())


def max_drawdown(day_pnl):
    """Largest fall from the running peak (starting at 0) of the cumulative day P&L, per row."""
    cum = np.cumsum(day_pnl, axis=1)
    peak = np.maximum.accumulate(np.maximum(cum, 0.0), axis=1)
    return (peak - cum).max(axis=1) if day_pnl.shape[1] else np.zeros(day_pnl.shape[0])


def _pf(day_pnl):
    wins = np.where(day_pnl > 0, day_pnl, 0.0).sum(1)
    losses = -np.where(day_pnl < 0, day_pnl, 0.0).sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where(losses > 0, wins / np.where(losses > 0, losses, 1.0), np.inf)


def criteria_for(rules):
    return tuple(c for c in CRITERIA if not (rules == "E015" and c == "exp"))


def verdict_codes(s, rules, drop=frozenset()):
    r = len(s["changed"])
    ins = s["changed"] < MIN_CHANGED
    if rules == "reference":
        ins = ins | (s["n_v3"] < MIN_V3_TRADES)
    row2 = (s["worse"] > s["better"]) if "days" not in drop else np.zeros(r, bool)
    row3 = ~s["crit_net"] if "net" not in drop else np.zeros(r, bool)
    active = [c for c in criteria_for(rules) if c not in drop]
    allp = np.logical_and.reduce([s["crit_" + c] for c in active]) if active else np.ones(r, bool)
    v = np.full(r, INCONCLUSIVE)
    v[allp] = PASS
    v[row3] = REJECT_ROW3
    v[row2] = REJECT_ROW2
    v[ins] = INSUFFICIENT
    return v


def score_batch(v3, cand, rules, drop=frozenset()):
    if rules not in ("E015", "development", "reference"):
        raise ValueError(rules)
    changed_mask = v3.ident != cand.ident
    dv, dc = v3.pnl[:, :, 0], cand.pnl[:, :, 0]
    s = {"changed": changed_mask.sum(1),
         "better": (changed_mask & (dc > dv)).sum(1),
         "worse": (changed_mask & (dc < dv)).sum(1),
         "n_v3": v3.trade.sum(1), "n_cand": cand.trade.sum(1),
         "net_v3": v3.pnl.sum(1), "net_cand": cand.pnl.sum(1)}
    s["diff"] = s["net_cand"][:, 0] - s["net_v3"][:, 0]
    s["crit_net"] = s["net_cand"][:, 0] > s["net_v3"][:, 0]
    s["crit_cells"] = (s["net_cand"] >= s["net_v3"]).sum(1) >= 3
    s["crit_pf"] = _pf(dc) >= _pf(dv)
    s["dd_v3"], s["dd_cand"] = max_drawdown(dv), max_drawdown(dc)
    s["crit_dd"] = s["dd_cand"] <= s["dd_v3"]
    ev = np.divide(s["net_v3"][:, 0], s["n_v3"], out=np.zeros(len(dv)), where=s["n_v3"] > 0)
    ec = np.divide(s["net_cand"][:, 0], s["n_cand"], out=np.zeros(len(dv)), where=s["n_cand"] > 0)
    s["crit_exp"] = ec >= ev
    nv, nc = s["n_v3"], s["n_cand"]
    s["crit_freq"] = (5 * nc >= 4 * nv) if rules == "E015" else ((5 * nc >= 4 * nv) & (5 * nc <= 6 * nv))
    s["crit_days"] = s["better"] > s["worse"]
    kv = (v3.trade & (v3.near == 1)).sum(1)
    obs_v = (v3.trade & (v3.near >= 0)).sum(1)
    kc = (cand.trade & (cand.near == 1)).sum(1)
    obs_c = (cand.trade & (cand.near >= 0)).sum(1)
    missing = (changed_mask & ((v3.trade & (v3.near == -1)) | (cand.trade & (cand.near == -1)))).any(1)
    s["near_k_v3"], s["near_n_v3"], s["near_k_cand"], s["near_n_cand"] = kv, obs_v, kc, obs_c
    s["crit_near"] = (obs_c > 0) & (obs_v > 0) & (kc * obs_v <= kv * obs_c) & ~missing
    if rules == "E015":
        s["crit_exp"] = np.ones(len(dv), bool)
    s["verdict"] = verdict_codes(s, rules, drop)
    return s


def verdict_name(code, rules):
    if code == INSUFFICIENT:
        return "INSUFFICIENT"
    if code == INCONCLUSIVE:
        return "INCONCLUSIVE"
    if code == PASS:
        return "VALIDATED" if rules == "reference" else "PENDING_VALIDATION"
    word = "NOT VALIDATED" if rules == "reference" else "REJECTED"
    return f"{word} (row {2 if code == REJECT_ROW2 else 3})"


def historical(days):
    out = []
    for name, (src, period, rules, nets, passing, verdict) in HISTORICAL.items():
        v, c = days[(src, "v3")], days[(src, "cand")]
        mask = v.period_mask(period)
        s = score_batch(batch_from_days(v.take(np.flatnonzero(mask))), batch_from_days(c.take(np.flatnonzero(mask))),
                        rules)
        got_nets = (round(float(s["net_v3"][0, 0]), 2), round(float(s["net_cand"][0, 0]), 2))
        got_pass = {k for k in criteria_for(rules) if bool(s["crit_" + k][0])}
        got_v = verdict_name(int(s["verdict"][0]), rules)
        ok = got_nets == nets and got_pass == passing and got_v == verdict
        out.append((name, ok, f"net v3 {got_nets[0]:.2f} / cand {got_nets[1]:.2f}; changed {int(s['changed'][0])} "
                              f"(better {int(s['better'][0])}, worse {int(s['worse'][0])}); passing "
                              f"{sorted(got_pass)}; verdict {got_v}"
                              + ("" if ok else f"; EXPECTED {nets}, {sorted(passing)}, {verdict}")))
    return out


# ---------------------------------------------------------------- mechanisms (calibration)

@dataclass
class Calib:
    mech: str
    label: str
    probs: np.ndarray
    shift: float
    q: float
    delta: float


def _tilt(d, w, delta):
    if len(d) == 0:
        return None
    base = w / w.sum()
    if abs(float(base @ d) - delta) <= 1e-9:
        return base
    if not (d.min() < delta < d.max()):
        return None
    logw = np.log(w)

    def mean(theta):
        z = theta * d + logw
        z = z - z.max()
        e = np.exp(z)
        pr = e / e.sum()
        return float(pr @ d), pr

    sd = float(d.std()) or 1.0
    lo, hi = -1.0 / sd, 1.0 / sd
    for _ in range(2000):
        if mean(lo)[0] < delta:
            break
        lo *= 2
    for _ in range(2000):
        if mean(hi)[0] > delta:
            break
        hi *= 2
    best = None
    for _ in range(2000):
        mid = (lo + hi) / 2
        m, pr = mean(mid)
        best = (abs(m - delta), pr)
        if best[0] < 1e-9 or hi - lo < 1e-300:
            break
        if m < delta:
            lo = mid
        else:
            hi = mid
    if best[0] > 1e-6:
        raise ValueError(f"tilt did not converge to {delta}")
    return best[1]


def calibrate(lib, mech, delta, subset=None):
    mask = np.ones(len(lib.diff), bool) if subset is None else np.asarray(subset, bool).copy()
    if mech == "D":
        mask &= lib.added
    if not mask.any():
        return None

    def full(pr):
        out = np.zeros(len(lib.diff))
        out[mask] = pr
        return out

    if mech == "A":
        w = lib.weight * mask
        probs = w / w.sum()
        k = float(probs @ lib.cand.trade)
        if k == 0:
            return None
        return Calib("A", "A", probs, (delta - float(probs @ lib.diff)) / k, 0.0, delta)
    if mech in ("B", "D"):
        pr = _tilt(lib.diff[mask], lib.weight[mask], delta)
        return None if pr is None else Calib(mech, mech, full(pr), 0.0, 0.0, delta)
    if mech == "C":
        if delta < 0:
            b = calibrate(lib, "B", delta, subset)
            return None if b is None else replace(b, mech="C", label="B")
        b = calibrate(lib, "B", 0.0, subset)
        if b is None:
            return None
        if delta == 0:
            return Calib("C", "C", b.probs, 0.0, 0.0, 0.0)
        L = float(b.probs @ _drop_gain(lib))
        if L <= 0:
            return None
        q = delta / L
        if q > 1 + 1e-12:
            return None
        return Calib("C", "C", b.probs, 0.0, min(q, 1.0), delta)
    raise ValueError(mech)


def _drop_gain(lib):
    base = lib.cand.pnl[:, 0]
    return np.where(lib.cand.trade & (base < 0), -base, 0.0)


def calibrate_switch(lib, mech, delta):
    per = np.array(lib.period)
    out = {k: calibrate(lib, mech, delta, per == k) for k in PERIODS}
    return None if any(v is None for v in out.values()) else out


def calibrated_pair_diffs(lib, calib):
    """Each pair's base-cell difference after the mechanism (A's shift; C's expected drop is not per pair)."""
    d = lib.diff.copy()
    if calib.label == "A":
        d = d + calib.shift * lib.cand.trade
    return d


# ---------------------------------------------------------------- simulator (stage 4 and 5)

class Pool:
    def __init__(self, days):
        self.days = days
        weeks = {}
        for i, d in enumerate(days.dates):
            y, w, _ = datetime.date.fromisoformat(d).isocalendar()
            weeks.setdefault((y, w), []).append(i)
        self.weeks = [np.array(v, dtype=np.int64) for _, v in sorted(weeks.items())]
        self.week_len = np.array([len(w) for w in self.weeks], dtype=np.int64)
        self.flat = np.concatenate(self.weeks)
        self.week_start = np.concatenate([[0], np.cumsum(self.week_len)[:-1]])


def base_index(rng, pool, n, reps, scheme):
    if scheme == "daily":
        return rng.integers(len(pool.days.dates), size=(reps, n))
    if scheme != "weekly":
        raise ValueError(scheme)
    m = int(math.ceil(n / pool.week_len.min())) + 1
    W = rng.integers(len(pool.weeks), size=(reps, m))
    cum = np.cumsum(pool.week_len[W], axis=1)
    total = int(cum[:, -1].max()) + 1
    offs = (np.arange(reps, dtype=np.int64) * total)[:, None]
    pos = np.arange(n, dtype=np.int64)[None, :]
    k = np.searchsorted((cum + offs).ravel(), (pos + offs).ravel(), side="right").reshape(reps, n) \
        - (np.arange(reps, dtype=np.int64) * m)[:, None]
    prev = np.where(k > 0, np.take_along_axis(cum, np.maximum(k - 1, 0), 1), 0)
    week = np.take_along_axis(W, k, 1)
    return pool.flat[pool.week_start[week] + (pos - prev)]


@dataclass
class Draws:
    drawn: np.ndarray
    pair: np.ndarray
    u: np.ndarray


def make_draws(rng, reps, n, p, probs):
    drawn = rng.random((reps, n)) < p
    pr = np.asarray(probs, float)
    pair = rng.choice(len(pr), size=(reps, n), p=pr / pr.sum())
    return Draws(drawn, pair, rng.random((reps, n)))


def _assemble(pool, idx, lib, calib, draws):
    d = pool.days
    v = Batch(d.pnl[idx], d.trade[idx], d.ident[idx], d.near[idx])
    c = Batch(v.pnl.copy(), v.trade.copy(), v.ident.copy(), v.near.copy())
    dr, pr = draws.drawn, draws.pair[draws.drawn]
    lv, lc = lib.v3, lib.cand
    v.pnl[dr], v.trade[dr], v.ident[dr], v.near[dr] = lv.pnl[pr], lv.trade[pr], lv.ident[pr], lv.near[pr]
    c.pnl[dr], c.trade[dr], c.ident[dr], c.near[dr] = lc.pnl[pr], lc.trade[pr], lc.ident[pr], lc.near[pr]
    if calib.label == "A" and calib.shift:
        c.pnl[dr] += calib.shift * lc.trade[pr][:, None]
    if calib.label == "C" and calib.q > 0:
        sel = lc.trade[draws.pair] & (lc.pnl[draws.pair, 0] < 0) & (draws.u < calib.q)
        drop = dr & sel
        c.pnl[drop] = 0.0
        c.trade[drop] = False
        c.ident[drop] = 0
        c.near[drop] = 0
    return v, c


def simulate(pool, lib, calib, n, p, reps, scheme, rng, draws=None):
    """One batch: v3 and candidate (reps x n) and the draw flags. pool/calib are dicts for S-switch."""
    if isinstance(calib, dict):
        dev = rng.random(reps) < 0.5
        parts = []
        for period, mask in (("development", dev), ("reference", ~dev)):
            r = int(mask.sum())
            if r:
                parts.append(simulate(pool[period], lib, calib[period], n, p, r, scheme, rng))
        cat = lambda xs: np.concatenate(xs, axis=0)
        return (Batch(*(cat([getattr(x[0], f) for x in parts]) for f in ("pnl", "trade", "ident", "near"))),
                Batch(*(cat([getattr(x[1], f) for x in parts]) for f in ("pnl", "trade", "ident", "near"))),
                cat([x[2] for x in parts]))
    idx = base_index(rng, pool, n, reps, scheme)
    if draws is None:
        draws = make_draws(rng, reps, n, p, calib.probs)
    v, c = _assemble(pool, idx, lib, calib, draws)
    return v, c, draws.drawn


def size_limit(reps):
    """Acceptance limit for the null rejection rate: 0.05 plus 3 Monte Carlo standard errors. The critical value
    is itself estimated from an independent null batch of the same size, so the exceedance has two sources of
    error of about the same variance, 0.05 * 0.95 / reps each."""
    return 0.05 + 3 * math.sqrt(2 * 0.05 * 0.95 / reps)


def self_test(pool, lib, reps=SELF_REPS):
    out = []
    n, p = 250, 0.25
    nulls = {}
    cal0 = calibrate(lib, "B", 0.0)
    if cal0 is None:
        return [("p0", False, "B null not calibratable")]
    v, c, _ = simulate(pool, lib, cal0, n, 0.0, reps, "daily", _rng("self|p0"))
    s = score_batch(v, c, "reference")
    pt0 = grid_point(pool, lib, "B", 0.0, n, 0.0, "daily", "S-all", reps, nulls, {})
    out.append(("p0", bool(np.all(s["verdict"] == INSUFFICIENT) and np.all(s["diff"] == 0) and pt0["size"] == 0),
                f"verdicts {sorted(set(VERDICTS[x] for x in s['verdict']))}, max |diff| {np.abs(s['diff']).max():.2g}, "
                f"rejection {pt0['size']}"))
    for mech in MECHS:
        cal = calibrate(lib, mech, 5.0)
        if cal is None:
            out.append((f"calibration-{mech}", False, "delta 5 per drawn pair unreachable"))
            continue
        v, c, drawn = simulate(pool, lib, cal, n, p, reps, "daily", _rng(f"self|cal|{mech}"))
        d = (c.pnl[:, :, 0] - v.pnl[:, :, 0])[drawn]
        se = d.std(ddof=1) / math.sqrt(len(d))
        out.append((f"calibration-{mech}", abs(d.mean() - 5.0) <= 4 * se,
                    f"mean per drawn pair {d.mean():.3f} (target 5, 4 MCSE {4 * se:.3f}, {len(d)} draws)"))
    added = np.flatnonzero(lib.added & lib.cand.trade & (lib.cand.pnl[:, 0] < 0))
    if len(added):
        probs = np.zeros(len(lib.diff))
        probs[added[0]] = 1.0
        cal = Calib("C", "C", probs, 0.0, 1.0, 0.0)
        v, c, drawn = simulate(pool, lib, cal, 50, 1.0, 20, "daily", _rng("self|cdrop"))
        s = score_batch(v, c, "reference")
        out.append(("c-drop-added", bool(np.all(s["changed"] == 0) and np.all(s["diff"] == 0)),
                    f"one added losing pair (date {lib.v3.dates[added[0]]}) dropped on every day: changed "
                    f"{int(s['changed'].max())}, max |diff| {np.abs(s['diff']).max():.2g}"))
    else:
        out.append(("c-drop-added", False, "no added losing pair in the library"))
    for mech in MECHS:
        cal = calibrate(lib, mech, 2.0)
        if cal is None:
            out.append((f"schemes-equal-diff-{mech}", False, "unreachable"))
            continue
        draws = make_draws(_rng(f"self|draws|{mech}"), reps, n, p, cal.probs)
        sums = {}
        for scheme in SCHEMES:
            v, c, _ = simulate(pool, lib, cal, n, p, reps, scheme, _rng(f"self|base|{mech}|{scheme}"), draws=draws)
            sums[scheme] = score_batch(v, c, "reference")["diff"]
        gap = float(np.abs(sums["daily"] - sums["weekly"]).max())
        out.append((f"schemes-equal-diff-{mech}", gap <= 1e-9, f"max per-sample gap {gap:.2g} over {reps} samples"))
    limit = size_limit(reps)
    for mech in MECHS:
        pt = grid_point(pool, lib, mech, 0.0, n, p, "daily", "S-all", reps, nulls, {})
        if pt["size"] == "not estimable":
            out.append((f"null-size-{mech}", True, "null not calibratable for this mechanism: not estimable"))
            continue
        out.append((f"null-size-{mech}", pt["size"] <= limit, f"rejection {pt['size']:.4f} (limit {limit:.4f})"))
    return out


# ---------------------------------------------------------------- grid statistics (stage 5)

def _rng(key):
    return np.random.default_rng(zlib.crc32(key.encode("utf-8")))


def _key(*parts):
    return "|".join(str(p) for p in parts)


def _calib(lib, mech, delta, source, cache):
    k = (mech, round(delta, 12), source)
    if k not in cache:
        if source == "S-switch":
            cache[k] = calibrate_switch(lib, mech, delta)
        elif source == "S-all":
            cache[k] = calibrate(lib, mech, delta)
        else:
            per = "development" if source == "S-dev" else "reference"
            cache[k] = calibrate(lib, mech, delta, np.array(lib.period) == per)
    return cache[k]


def run_batch(pool, lib, calib, n, p, reps, scheme, key, rules="reference"):
    rng = _rng(key)
    chunk = max(1, min(reps, CELL_BUDGET // max(n, 1)))
    parts = []
    done = 0
    while done < reps:
        r = min(chunk, reps - done)
        v, c, drawn = simulate(pool, lib, calib, n, p, r, scheme, rng)
        s = score_batch(v, c, rules)
        keep = {k: s[k] for k in ("changed", "better", "worse", "n_v3", "n_cand", "diff", "verdict")
                + tuple("crit_" + c_ for c_ in CRITERIA)}
        keep["drawn"] = drawn.sum(1)
        parts.append(keep)
        done += r
    return {k: np.concatenate([x[k] for x in parts]) for k in parts[0]}


def _mcse(x, r):
    return math.sqrt(max(x * (1 - x), 0.0) / r) if r else None


def grid_point(pool, lib, mech, delta, n, p, scheme, source, reps, nulls, calibs, rules="reference"):
    """One grid point. pool is a Pool, or a dict of period Pools for S-switch."""
    if mech == "C" and delta < 0:
        # C cannot produce a negative effect: these rows are mechanism B's own results, labelled B (spec 6)
        return dict(grid_point(pool, lib, "B", delta, n, p, scheme, source, reps, nulls, calibs, rules),
                    mech="C", label="B")
    dpair = 0.0 if p == 0 else delta / p
    eff = _calib(lib, mech, dpair, source, calibs)
    label = (eff["development"].label if isinstance(eff, dict) else eff.label) if eff is not None else \
        ("B" if mech == "C" and delta < 0 else mech)
    nk = (mech, n, p, scheme, source)
    if nk not in nulls:
        c0 = _calib(lib, mech, 0.0, source, calibs)
        if c0 is None:
            nulls[nk] = None
        else:
            crit_b = run_batch(pool, lib, c0, n, p, reps, scheme, _key(source, scheme, mech, n, p, "crit"), rules)
            size_b = run_batch(pool, lib, c0, n, p, reps, scheme, _key(source, scheme, mech, n, p, "size"), rules)
            crit = float(np.quantile(crit_b["diff"], 0.95))
            nulls[nk] = {"crit": crit, "size": float(np.mean(size_b["diff"] > crit))}
    null = nulls[nk]
    pt = {"source": source, "scheme": scheme, "mech": mech, "label": label, "n": n, "p": p, "delta": delta,
          "deltaPerPair": dpair, "reachable": eff is not None, "nullOk": null is not None, "reps": reps,
          "crit": null["crit"] if null else "not estimable", "size": null["size"] if null else "not estimable",
          "power": "not estimable" if null is None else None, "shares": None, "fail": None, "sole": None,
          "loo": None, "changedRate": None, "drawnRate": None, "mcse": {}}
    if eff is None:
        pt["power"] = None if null else "not estimable"
        return pt
    s = run_batch(pool, lib, eff, n, p, reps, scheme, _key(source, scheme, mech, n, p, delta, "effect"), rules)
    if null:
        pt["power"] = float(np.mean(s["diff"] > null["crit"]))
        pt["mcse"]["power"] = _mcse(pt["power"], reps)
    pt["shares"] = {VERDICTS[k]: float(np.mean(s["verdict"] == k)) for k in range(5)}
    pt["mcse"]["shares"] = {k: _mcse(v, reps) for k, v in pt["shares"].items()}
    crits = criteria_for(rules)
    allc = {c: s["crit_" + c] for c in crits}
    pt["fail"] = {c: float(np.mean(~allc[c])) for c in crits}
    pt["sole"] = {c: float(np.mean(~allc[c] & np.logical_and.reduce([allc[o] for o in crits if o != c])))
                  for c in crits}
    if delta > 0 and n in SUB_N and p == SUB_P:
        pt["loo"] = {c: float(np.mean(verdict_codes(s, rules, frozenset({c})) == PASS)) for c in crits}
        pt["mcse"]["loo"] = {c: _mcse(v, reps) for c, v in pt["loo"].items()}
    pt["mcse"]["fail"] = {c: _mcse(v, reps) for c, v in pt["fail"].items()}
    pt["mcse"]["sole"] = {c: _mcse(v, reps) for c, v in pt["sole"].items()}
    pt["changedRate"] = float(s["changed"].mean() / n) if n else 0.0
    pt["drawnRate"] = float(s["drawn"].mean() / n) if n else 0.0
    pt["mcse"]["changedRate"] = float(s["changed"].std(ddof=1) / math.sqrt(reps) / n) if n and reps > 1 else None
    pt["mcse"]["drawnRate"] = float(s["drawn"].std(ddof=1) / math.sqrt(reps) / n) if n and reps > 1 else None
    if null is not None:
        pt["mcse"]["size"] = _mcse(pt["size"], reps)
    return pt


def normal_mde(lib, calib0, n, p):
    d0 = calibrated_pair_diffs(lib, calib0)
    return Z * math.sqrt(p * float(calib0.probs @ d0 ** 2)) / math.sqrt(n)


def first_reaching(points):
    """points: [(x, reachable, value)] in grid order; the first x whose value reaches POWER."""
    unreach = [x for x, r, _ in points if not r]
    reach = [(x, v) for x, r, v in points if r and isinstance(v, (int, float))]
    for x, v in reach:
        if v >= POWER:
            return {"state": "reached", "at": x, "value": v, "unreachable": unreach}
    if reach:
        x, v = max(reach, key=lambda t: t[1])
        return {"state": "below", "max": v, "at": x, "unreachable": unreach}
    if any(r for _, r, _ in points):
        return {"state": "not estimable", "unreachable": unreach}
    return {"state": "unreachable", "unreachable": unreach}


def stat_mde(points):
    """points: dicts with delta, reachable, power, over the Δ grid in order."""
    pts = sorted(points, key=lambda q: q["delta"])
    num = lambda q: q["reachable"] and isinstance(q["power"], (int, float))
    pos = [q for q in pts if q["delta"] > 0]
    for q in pos:
        if num(q) and q["power"] >= POWER:
            i = pts.index(q)
            prev = pts[i - 1] if i > 0 else None
            if prev is not None and num(prev) and prev["power"] < POWER and q["power"] > prev["power"]:
                at = prev["delta"] + (POWER - prev["power"]) / (q["power"] - prev["power"]) * (q["delta"] - prev["delta"])
                return {"state": "reached", "at": at, "interpolated": True}
            return {"state": "reached", "at": q["delta"], "interpolated": False}
    reach = [q for q in pos if num(q)]
    if reach:
        best = max(reach, key=lambda q: q["power"])
        return {"state": "below", "max": best["power"], "at": best["delta"]}
    if any(q["reachable"] for q in pos):
        return {"state": "not estimable"}
    return {"state": "unreachable"}


def v3_reference(pools, reps=REPS):
    out = {"stats": {}, "daysToPositive": {}}
    for name, pool in pools.items():
        d = pool.days
        st = {}
        for k, cell in enumerate(CELLS):
            day = d.pnl[:, k]
            tr = day[d.trade]
            q = lambda x: [round(float(v), 2) for v in np.quantile(x, [0.05, 0.25, 0.5, 0.75, 0.95])] if len(x) else None
            st[str(cell)] = {"days": len(day), "trades": int(len(tr)),
                             "perDay": {"mean": float(day.mean()), "sd": float(day.std(ddof=1)), "q": q(day)},
                             "perTrade": {"mean": float(tr.mean()), "sd": float(tr.std(ddof=1)), "q": q(tr)}}
        out["stats"][name] = st
        base = d.pnl[:, 0]
        mean = float(base.mean())
        for scheme in SCHEMES:
            if mean <= 0:
                out["daysToPositive"][f"{name} {scheme}"] = {"state": "mean <= 0, not applicable", "mean": mean}
                continue
            pts = []
            for n in N_GRID:
                null_idx = base_index(_rng(_key("v3ref", name, scheme, n, "null")), pool, n, reps, scheme)
                eff_idx = base_index(_rng(_key("v3ref", name, scheme, n, "effect")), pool, n, reps, scheme)
                crit = float(np.quantile((base - mean)[null_idx].mean(1), 0.95))
                pts.append((n, True, float(np.mean(base[eff_idx].mean(1) > crit))))
            out["daysToPositive"][f"{name} {scheme}"] = dict(first_reaching(pts), mean=mean,
                                                            power={str(n): v for n, _, v in pts})
    return out


def run_grid(pools, lib, reps=REPS, progress=None):
    """Main grid on S-all; the sensitivity sub-grid on S-dev, S-ref and S-switch."""
    nulls, calibs, points = {}, {}, []
    jobs = [("S-all", n, p) for n in N_GRID for p in P_GRID]
    jobs += [(src, n, SUB_P) for src in SOURCES[1:] for n in SUB_N]
    for source, n, p in jobs:
        pool = pools[source]
        for scheme in SCHEMES:
            for mech in MECHS:
                for delta in DELTAS:
                    points.append(grid_point(pool, lib, mech, float(delta), n, p, scheme, source, reps, nulls,
                                             calibs))
        if progress:
            progress(f"{source} n={n} p={p}")
    return points


def summaries(points, lib, pools, calibs_cache=None):
    out = {"statMde": [], "gateMde": [], "requiredN": [], "normalMde": []}
    cache = calibs_cache if calibs_cache is not None else {}
    groups = {}
    for q in points:
        groups.setdefault((q["source"], q["scheme"], q["mech"], q["n"], q["p"]), []).append(q)
    for (source, scheme, mech, n, p), pts in sorted(groups.items()):
        sm = stat_mde(pts)
        gm = first_reaching([(q["delta"], q["reachable"], q["shares"]["PASS"] if q["shares"] else None)
                             for q in sorted(pts, key=lambda x: x["delta"]) if q["delta"] > 0])
        out["statMde"].append(dict(source=source, scheme=scheme, mech=mech, n=n, p=p, **sm))
        out["gateMde"].append(dict(source=source, scheme=scheme, mech=mech, n=n, p=p, **gm))
        if scheme == "daily" and source != "S-switch":
            c0 = _calib(lib, mech, 0.0, source, cache)
            out["normalMde"].append(dict(source=source, mech=mech, n=n, p=p,
                                         value=normal_mde(lib, c0, n, p) if c0 is not None else "not estimable"))
    byn = {}
    for q in points:
        if q["delta"] > 0:
            byn.setdefault((q["source"], q["scheme"], q["mech"], q["p"], q["delta"]), []).append(q)
    for (source, scheme, mech, p, delta), pts in sorted(byn.items()):
        pts = sorted(pts, key=lambda x: x["n"])
        st = first_reaching([(q["n"], q["reachable"], q["power"] if isinstance(q["power"], float) else None)
                             for q in pts])
        gt = first_reaching([(q["n"], q["reachable"], q["shares"]["PASS"] if q["shares"] else None) for q in pts])
        out["requiredN"].append(dict(source=source, scheme=scheme, mech=mech, p=p, delta=delta, stat=st, gate=gt))
    return out


# ---------------------------------------------------------------- traceability

def local_modules(start=None, seen=None):
    """The entry script and every local script it loads with _load(...), recursively."""
    start = Path(start or __file__).resolve()
    seen = seen if seen is not None else []
    if start in seen:
        return seen
    seen.append(start)
    text = start.read_text(encoding="utf-8")
    for name in re.findall(r'_load\(\s*"[^"]+"\s*,\s*"([^"]+\.py)"\s*\)', text):
        p = start.with_name(name)
        if p.exists():
            local_modules(p, seen)
    return seen


def trace_problems():
    out = []
    files = [str(p.relative_to(REPO)).replace("\\", "/") for p in local_modules()]
    for f in files:
        r = subprocess.run(["git", "ls-files", "--error-unmatch", f], cwd=REPO, capture_output=True)
        if r.returncode != 0:
            out.append(f"{f} is not tracked by git")
    r = subprocess.run(["git", "diff", "--quiet", "HEAD", "--", *files], cwd=REPO, capture_output=True)
    if r.returncode != 0:
        out.append("the script or a local module it loads differs from HEAD")
    return out


def head_commit():
    r = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=REPO, capture_output=True, text=True)
    return r.stdout.strip()


# ---------------------------------------------------------------- render

_fmt = e15._fmt


def _table(headers, rows):
    return "\n".join(e15._table(headers, rows))


def _p(x, digits=3):
    if x is None:
        return "—"
    if isinstance(x, str):
        return x
    return f"{x:.{digits}f}"


def _state(d, unit=""):
    s = d["state"]
    un = d.get("unreachable") or []
    note = f"; unreachable at {', '.join(f'{x:g}' for x in un)}" if un else ""
    if s == "reached":
        at = d["at"]
        return (f"{at:.2f}{unit} (interp.)" if d.get("interpolated") else f"{at:g}{unit}") + note
    if s == "below":
        return f"below 80 % (max {d['max']:.2f} at {d['at']:g}{note})"
    return s


def render_stages(rep):
    out = []
    for st in rep["stages"]:
        out.append(f"## Stage {st['stage']}: {st['name']} — {'PASS' if st['ok'] else 'FAIL'}\n")
        out.append(_table(["Check", "Result", "Detail"], [[n, "PASS" if ok else "FAIL", d] for n, ok, d in st["checks"]]))
        out.append("")
    return "\n".join(out)


def render(rep):
    out = [f"# M006 — power, MDE and the acceptance gate ({rep['mode']})", "",
           "Produced by `scripts/m006-power-mde.py`; unedited. Spec: "
           "`strategies/odte-spx-credit-spread/research/M006-power-and-mde.md` (revision 2).", "",
           f"- Commit: `{rep.get('commit')}`; replicates per batch: {rep.get('reps')}",
           f"- Seal: no input date after {SEAL}. No backtest was run and no raw candle data was read.", ""]
    out.append("## Inputs (SHA-256)\n")
    out.append(_table(["Run", "SHA-256"], [[k, v] for k, v in sorted(rep.get("inputs", {}).items())]))
    out.append("")
    out.append(render_stages(rep))
    if "library" in rep:
        lib = rep["library"]
        out.append("## Changed-day library (experiment × date pairs)\n")
        out.append(_table(["Source and period", "Pairs", "Base-cell sum"],
                          [[k, v, _fmt(lib["sums"].get(k))] for k, v in lib["bySourcePeriod"].items()]))
        out.append(f"\n- Pairs: {lib['pairs']}; distinct dates: {lib['distinctDates']}.")
        out.append(f"- Dates in more than one pair (weight): {lib['repeatedDates'] or 'none'}.")
        out.append(f"- Classes: {lib['classes']}.")
        out.append(f"- Calendar: {USABLE_DAYS} usable days of {EXCHANGE_DAYS} exchange trading days "
                   f"(ratio {USABLE_DAYS / EXCHANGE_DAYS:.3f}, historical); N days with records ≈ "
                   f"N · {EXCHANGE_DAYS}/{USABLE_DAYS} exchange days.\n")
    if "grid" not in rep:
        return "\n".join(out) + "\n"
    pts = rep["grid"]
    out.append("## Δ anchors (descriptive, base cell per validation day)\n")
    out.append(_table(["Anchor", "Per day"], [["v3 mean, combined", "1.96"], ["v3 mean, development", "−5.00"],
                                              ["v3 mean, reference", "14.93"], ["E017 − v3, development", "+3.32"],
                                              ["E017 − v3, reference", "−5.57"]]))
    out.append("")
    idx = {(q["source"], q["scheme"], q["mech"], q["n"], q["p"], q["delta"]): q for q in pts}

    def cell(q, f):
        if q is None:
            return "—"
        if not q["reachable"]:
            return "unreach."
        return f(q)

    out.append("## Main grid (S-all): P(VALIDATED), daily / weekly\n")
    reps = rep.get("reps") or REPS
    out.append(f"Each cell: daily / weekly. MCSE ≤ {0.5 / math.sqrt(reps):.3f} at {reps} replicates. \"unreach.\": "
               "the mechanism cannot produce that Δ. Δ is per validation day; per 100 validation days it is "
               + ", ".join(f"{100 * d:g}" for d in DELTAS) + ".\n")
    for mech in MECHS:
        out.append(f"### Mechanism {mech}\n")
        rows = []
        for n in N_GRID:
            for p in P_GRID:
                rows.append([n, p] + [" / ".join(cell(idx.get(("S-all", s, mech, n, p, float(d))),
                                                      lambda q: _p(q["shares"]["PASS"], 2)) for s in SCHEMES)
                                      for d in DELTAS])
        out.append(_table(["N", "p"] + [f"Δ {d:g}" + (" (B)" if mech == "C" and d < 0 else "") for d in DELTAS], rows))
        out.append("")
    out.append("## Main grid (S-all): statistical power, daily / weekly\n")
    out.append("Power given the simulated distribution; \"n.e.\": the mechanism's null cannot be calibrated.\n")
    for mech in MECHS:
        out.append(f"### Mechanism {mech}\n")
        rows = []
        for n in N_GRID:
            for p in P_GRID:
                rows.append([n, p] + [" / ".join(cell(idx.get(("S-all", s, mech, n, p, float(d))),
                                                      lambda q: "n.e." if isinstance(q["power"], str) else
                                                      _p(q["power"], 2)) for s in SCHEMES) for d in DELTAS])
        out.append(_table(["N", "p"] + [f"Δ {d:g}" for d in DELTAS], rows))
        out.append("")
    out.append("## Null size (actual rejection rate of the independent null batch), daily / weekly\n")
    rows = []
    for mech in MECHS:
        for n in N_GRID:
            rows.append([mech, n] + [" / ".join(cell(idx.get(("S-all", s, mech, n, p, 0.0)),
                                                     lambda q: _p(q["size"], 3) if not isinstance(q["size"], str)
                                                     else "n.e.") for s in SCHEMES) for p in P_GRID])
    out.append(_table(["Mech", "N"] + [f"p {p}" for p in P_GRID], rows))
    out.append("")
    out.append("## False acceptance: P(VALIDATED) at Δ ≤ 0, daily / weekly\n")
    rows = []
    for mech in MECHS:
        for n in N_GRID:
            for p in P_GRID:
                rows.append([mech, n, p] + [" / ".join(cell(idx.get(("S-all", s, mech, n, p, float(d))),
                                                            lambda q: _p(q["shares"]["PASS"], 3)) for s in SCHEMES)
                                            for d in DELTAS if d <= 0])
    out.append(_table(["Mech", "N", "p"] + [f"Δ {d:g}" for d in DELTAS if d <= 0], rows))
    out.append("\nAt Δ < 0, mechanism C shows mechanism B's results (labelled B).\n")
    out.append("## False rejection at Δ > 0 (daily): P(NOT VALIDATED) / P(not VALIDATED)\n")
    out.append("P(not VALIDATED) also counts INCONCLUSIVE and INSUFFICIENT.\n")
    rows = []
    for mech in MECHS:
        for n in N_GRID:
            for p in P_GRID:
                def fr(q):
                    sh = q["shares"]
                    return f"{sh['REJECT_ROW2'] + sh['REJECT_ROW3']:.2f} / {1 - sh['PASS']:.2f}"
                rows.append([mech, n, p] + [cell(idx.get(("S-all", "daily", mech, n, p, float(d))), fr)
                                            for d in DELTAS if d > 0])
    out.append(_table(["Mech", "N", "p"] + [f"Δ {d:g}" for d in DELTAS if d > 0], rows))
    out.append("")
    out.append("## Verdict split at p = 0.25 (daily, S-all)\n")
    rows = []
    for mech in MECHS:
        for n in N_GRID:
            for d in DELTAS:
                q = idx.get(("S-all", "daily", mech, n, 0.25, float(d)))
                if q and q["reachable"]:
                    rows.append([mech, n, d, q["label"]] + [_p(q["shares"][v], 3) for v in VERDICTS]
                                + [_p(q["changedRate"], 3)])
    out.append(_table(["Mech", "N", "Δ", "Label"] + list(VERDICTS) + ["changed rate"], rows))
    out.append("")
    out.append("## Which criteria reject improved candidates (S-all, p = 0.25)\n")
    out.append("Each cell: fail rate / only failing criterion / P(VALIDATED) with it removed (C1 and C7 removal "
               "also remove their early rejection rows; INSUFFICIENT kept).\n")
    for mech in MECHS:
        for n in SUB_N:
            for scheme in SCHEMES:
                qs = [idx.get(("S-all", scheme, mech, n, 0.25, float(d))) for d in DELTAS if d > 0]
                ok = [q for q in qs if q and q["reachable"] and q["loo"]]
                cost = {c: (sum(q["loo"][c] - q["shares"]["PASS"] for q in ok) / len(ok) if ok else None)
                        for c in CRITERIA}
                order = sorted(CRITERIA, key=lambda c: -(cost[c] if cost[c] is not None else -1))
                rows = []
                for rank, c in enumerate(order, 1):
                    rows.append([rank, CRIT_LABEL[c], _p(cost[c], 3)]
                                + [cell(q, lambda q: f"{q['fail'][c]:.2f} / {q['sole'][c]:.2f} / {q['loo'][c]:.2f}")
                                   for q in qs])
                rows.append(["", "P(VALIDATED), all criteria", ""] + [cell(q, lambda q: _p(q["shares"]["PASS"], 2))
                                                                      for q in qs])
                rows.append(["", "decided by row 2 (C7 early rejection)", ""]
                            + [cell(q, lambda q: _p(q["shares"]["REJECT_ROW2"], 2)) for q in qs])
                rows.append(["", "decided by row 3 (C1 early rejection)", ""]
                            + [cell(q, lambda q: _p(q["shares"]["REJECT_ROW3"], 2)) for q in qs])
                out.append(f"### Mechanism {mech}, N = {n}, {scheme}\n")
                out.append("Rank: by the mean gain in P(VALIDATED) from removing the criterion, over the reachable "
                           "Δ > 0.\n")
                out.append(_table(["Rank", "Criterion", "Mean gain if removed"] + [f"Δ {d:g}" for d in DELTAS if d > 0],
                                  rows))
                out.append("")
    sm = rep["summaries"]
    out.append("## MDE (S-all)\n")
    out.append("Statistical MDE: power given the simulated distribution (one-sided 5 %, 80 %); interpolation only "
               "between adjacent reachable grid points. Gate MDE: first grid Δ with P(VALIDATED) ≥ 80 %.\n")
    key = lambda d: (d["source"], d["mech"], d["n"], d["p"])
    st = {(d["source"], d["scheme"], d["mech"], d["n"], d["p"]): d for d in sm["statMde"]}
    gm = {(d["source"], d["scheme"], d["mech"], d["n"], d["p"]): d for d in sm["gateMde"]}
    nm = {key(d): d["value"] for d in sm["normalMde"]}
    rows = []
    for mech in MECHS:
        for p in P_GRID:
            for n in N_GRID:
                k = ("S-all", mech, n, p)
                sd = st[("S-all", "daily", mech, n, p)]
                per100 = f"{100 * sd['at']:.0f}" if sd["state"] == "reached" else "—"
                rows.append([mech, p, n] + [_state(st[("S-all", s, mech, n, p)]) for s in SCHEMES] + [per100]
                            + [_p(nm.get(k), 2)] + [_state(gm[("S-all", s, mech, n, p)]) for s in SCHEMES])
    out.append(_table(["Mech", "p", "N", "Stat MDE daily", "Stat MDE weekly", "Stat MDE daily per 100 days",
                       "Normal approx.", "Gate MDE daily", "Gate MDE weekly"], rows))
    out.append("")
    out.append("## Required N (first grid N reaching 80 %), S-all\n")
    out.append(f"Days with records; exchange days ≈ N · {EXCHANGE_DAYS}/{USABLE_DAYS}; about 21 exchange days a "
               "month. Mechanisms are side by side and are not merged into one number.\n")
    rows = []
    for d in sm["requiredN"]:
        if d["source"] != "S-all":
            continue
        conv = lambda s: (f"{s['at']} days ≈ {round(s['at'] * EXCHANGE_DAYS / USABLE_DAYS)} exchange days "
                          f"({s['at'] * EXCHANGE_DAYS / USABLE_DAYS / 21:.1f} mo)" if s["state"] == "reached"
                          else _state(s))
        rows.append([d["mech"], d["p"], d["delta"], d["scheme"], conv(d["stat"]), conv(d["gate"])])
    out.append(_table(["Mech", "p", "Δ", "Scheme", "Statistical test", "Gate"], rows))
    out.append("")
    out.append("## Sensitivity scenarios (p = 0.25): P(VALIDATED) daily / weekly\n")
    rows = []
    for source in SOURCES:
        for mech in MECHS:
            for n in SUB_N:
                rows.append([source, mech, n] + [" / ".join(cell(idx.get((source, s, mech, n, 0.25, float(d))),
                                                                 lambda q: _p(q["shares"]["PASS"], 2))
                                                            for s in SCHEMES) for d in DELTAS])
    out.append(_table(["Source", "Mech", "N"] + [f"Δ {d:g}" for d in DELTAS], rows))
    out.append("\nS-ref has only 13 pairs; S-switch is a scenario, not an estimate of regime frequency.\n")
    out.append("## Sensitivity scenarios (p = 0.25): statistical power and gate MDE\n")
    rows = []
    for source in SOURCES:
        for mech in MECHS:
            for n in SUB_N:
                rows.append([source, mech, n] + [_state(st[(source, s, mech, n, 0.25)]) for s in SCHEMES]
                            + [_state(gm[(source, s, mech, n, 0.25)]) for s in SCHEMES])
    out.append(_table(["Source", "Mech", "N", "Stat MDE daily", "Stat MDE weekly", "Gate MDE daily",
                       "Gate MDE weekly"], rows))
    out.append("")
    v3 = rep["v3Reference"]
    out.append("## v3 for reference (descriptive)\n")
    rows = []
    for name, st_ in v3["stats"].items():
        for cellk, x in st_.items():
            rows.append([name, cellk, x["days"], x["trades"], _p(x["perDay"]["mean"], 2), _p(x["perDay"]["sd"], 2),
                         x["perDay"]["q"], _p(x["perTrade"]["mean"], 2), _p(x["perTrade"]["sd"], 2),
                         x["perTrade"]["q"]])
    out.append(_table(["Period", "Cell", "Days", "Trades", "Day mean", "Day sd", "Day quantiles 5/25/50/75/95",
                       "Trade mean", "Trade sd", "Trade quantiles 5/25/50/75/95"], rows))
    out.append("\nDays needed to show v3's base-cell mean daily P&L above 0 (matched null by resampling the de-meaned "
               "pool under the same scheme; one-sided 5 %, 80 %):\n")
    out.append(_table(["Period and scheme", "Result"], [[k, _state(v) if "state" in v and v["state"] in
                                                         ("reached", "below") else v["state"]]
                                                        for k, v in v3["daysToPositive"].items()]))
    return "\n".join(out) + "\n"


# ---------------------------------------------------------------- CLI

def _stage(rep, k, name, checks):
    ok = all(c[1] for c in checks)
    rep["stages"].append({"stage": k, "name": name, "ok": ok, "checks": checks})
    return ok


def _json_default(x):
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (np.floating,)):
        return float(x)
    if isinstance(x, np.ndarray):
        return x.tolist()
    if isinstance(x, (set, frozenset, tuple)):
        return list(x)
    return str(x)


def _write(rep, out_md, out_json, create_only=False):
    """Write the report. The official result is create-only: an existing file is never overwritten."""
    mode = "x" if create_only else "w"
    Path(out_md).parent.mkdir(parents=True, exist_ok=True)
    text, data = render(rep), json.dumps(rep, default=_json_default, indent=1)
    with open(out_md, mode, encoding="utf-8", newline="\n") as f:
        f.write(text)
    with open(out_json, mode, encoding="utf-8", newline="\n") as f:
        f.write(data)


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--results-dir", default=str(RESULTS_DIR))
    ap.add_argument("--out-md", required=True)
    ap.add_argument("--out-json", required=True)
    ap.add_argument("--replicates", type=int, default=REPS)
    ap.add_argument("--self-test-only", action="store_true")
    a = ap.parse_args(argv)
    mode = "self-test" if a.self_test_only else "official run"
    if not a.self_test_only:
        probs = trace_problems()
        if probs:
            print("refused: " + "; ".join(probs))
            return 2
    commit = head_commit()
    if not a.self_test_only:
        bad = [f for f in (a.out_md, a.out_json) if Path(f).exists()]
        if bad:
            print("refused: output exists (results are never overwritten): " + ", ".join(bad))
            return 2
        if not all(commit and commit in Path(f).name for f in (a.out_md, a.out_json)):
            print(f"refused: official output names must contain the commit {commit}")
            return 2
    rep = {"mode": mode, "commit": commit, "reps": a.replicates if not a.self_test_only else SELF_REPS,
           "python": sys.version.split()[0], "numpy": np.__version__, "stages": [], "inputs": {}}

    def stop(k):
        if a.self_test_only:
            _write(rep, a.out_md, a.out_json)
            print(f"stopped at stage {k}; see {a.out_md}")
        else:
            print(render_stages(rep))
            print(f"stopped at stage {k}; nothing written")
        return 1

    # stage 1
    try:
        runs, shas = load_runs(Path(a.results_dir), RUNS, D015)
        rep["inputs"] = shas
        checks = [(f"seal {r['runId']}", False, p) for r in runs.values() for p in seal_problems(r)]
        if not checks:
            checks = [("files", True, f"{len(runs)} runs loaded, all COMPLETED, SHA-256 recorded"),
                      ("seal", True, f"no date after {SEAL} anywhere in any run (every field and string; "
                                      "only the run's own startedAt/finishedAt timestamps are excluded)")]
    except (ValueError, KeyError, OSError) as err:
        checks = [("inputs", False, str(err))]
    if not _stage(rep, 1, "inputs and seal", checks):
        return stop(1)
    # stage 2
    checks = []
    unres = unresolved_problems(runs)
    checks.append(("unresolved trades", not unres, "; ".join(unres) or "none in any run or cell"))
    days = d015 = lib = None
    if not unres:
        try:
            days, d015 = all_days(runs)
            checks.append(("cells", True, "every cell run has the base run's traced days and entry identities"))
            pr = reconcile(days, d015)
            checks.append(("v3 equals D015", not pr, "; ".join(pr) or
                           "identity and base-cell net P&L equal on every source span"))
            pool_n = len(days[("E017", "v3")].dates)
            checks.append(("day pool", pool_n == USABLE_DAYS, f"{pool_n} traced days (expected {USABLE_DAYS})"))
            lib = build_library(days)
            lp = library_problems(lib)
            rep["library"] = library_summary(lib)
            got = {(s, p): (sum(1 for a, b in zip(lib.source, lib.period) if (a, b) == (s, p)),
                            float(lib.diff[[(a, b) == (s, p) for a, b in zip(lib.source, lib.period)]].sum()))
                   for (s, p) in EXPECTED_LIBRARY}
            checks.append(("library", not lp, "; ".join(lp) or "; ".join(
                f"{s} {p}: {got[(s, p)][0]} pairs, {got[(s, p)][1]:+.3f} (published {n}, {t:+.2f})"
                for (s, p), (n, t) in EXPECTED_LIBRARY.items())))
        except (ValueError, KeyError, IndexError, TypeError) as err:
            checks.append(("records", False, f"{type(err).__name__}: {err}"))
    if not _stage(rep, 2, "reconciliation and library", checks):
        return stop(2)
    # stage 3
    try:
        hist = historical(days)
    except (ValueError, KeyError, IndexError, TypeError) as err:
        hist = [("historical scoring", False, f"{type(err).__name__}: {err}")]
    if not _stage(rep, 3, "historical scoring", hist):
        return stop(3)
    # stage 4
    full = days[("E017", "v3")]
    pools = {"S-all": Pool(full)}
    for src, per in (("S-dev", "development"), ("S-ref", "reference")):
        pools[src] = Pool(full.take(np.flatnonzero(full.period_mask(per))))
    pools["S-switch"] = {"development": pools["S-dev"], "reference": pools["S-ref"]}
    if not _stage(rep, 4, "simulation self-test", self_test(pools["S-all"], lib, SELF_REPS)):
        return stop(4)
    if a.self_test_only:
        _write(rep, a.out_md, a.out_json)
        print(f"self-test passed; see {a.out_md}")
        return 0
    # stage 5
    calibs = {}
    rep["grid"] = run_grid(pools, lib, a.replicates, progress=lambda s: print(s, flush=True))
    rep["summaries"] = summaries(rep["grid"], lib, pools, calibs)
    rep["v3Reference"] = v3_reference({"all": pools["S-all"], "development": pools["S-dev"],
                                       "reference": pools["S-ref"]}, a.replicates)
    _write(rep, a.out_md, a.out_json, create_only=True)
    print(f"done; see {a.out_md}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
