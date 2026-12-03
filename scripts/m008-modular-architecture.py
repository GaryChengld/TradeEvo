#!/usr/bin/env python3
"""M008 / E018: the four-module entry (market state, direction, risk, timing) against v3, with five ablation arms.

--preview (outcome-free, before any run; spec section 3.1):
  - replays E018 (A0) and the arms A1-A5 from the D015 v3 trace over 2026-04-01..11-24;
  - the trace gives the v3 validity checks (`quality`, data error) and the candidates; the module facts come from
    the raw candles, with exact labels;
  - reports fact coverage, module activations, entries by hour and period, identity classes against v3, and the
    dates each module decides;
  - hard stops (exit code 3): a seal breach, the C6 line (5 n18 < 4 n3 or 5 n18 > 6 n3), a failed v3 self-replay;
  - review flags (exit code 0): a no-op among A1, A4 and A5, or a module fact at 10:00 on fewer than 90 % of valid
    days;
  - writes PREFIX.json and PREFIX.md (create-only) with SHA-256 fingerprints of every input, and prints the JSON's
    SHA-256 for the user's approval.

No exit, P&L or horizon field is read.

--check-commit (before the 28 runs): a clean tree, the approved preview SHA-256, and every fingerprinted file at
  HEAD, D015 and every candle file equal to the preview's fingerprints. Exit code 0 or 3.

Full mode (after the runs; 28 --run LABEL:CELL=PATH with LABEL v3 or A0..A5, CELL 1-1, 0.6-0.6, 0.6-1.0, 1.0-0.6).
  Stages, each only if the previous one passed (no P&L field is read before stage 4 passes):
  1. runs and binding: the approved preview, one clean engine commit, configs equal to the fingerprinted files,
     span, data hashes equal to D015's, the seal, and the engine, build, configs and scripts at that commit, D015 and
     the candle files equal to the preview's fingerprints;
  2. v3 (1,1) step parity with D015 (the four momentum facts against the candles);
  3. module facts (1e-9), module outputs and rule results equal Python at every step of A0-A5 (1,1);
  4. entry identities: each (1,1) equals the preview, each cell its (1,1);
  5. v3 trades equal D015's with P&L; unchanged days equal v3 in every cell;
  6. scoring: d per period, metrics in four cells, decomposition, A020 criteria and verdict, go / no-go, ablation,
     entry hours, the +8 / +12 line and the A022 dependence diagnostics.
  Writes PREFIX.json and PREFIX.md (create-only).

Design: strategies/odte-spx-credit-spread/research/M008-strategy-architecture.md; plan
docs/superpowers/plans/2026-12-03-m008-e018-modular-architecture.md.
Exit codes: 0 = done (flags allowed), 3 = a hard stop or a failed check, 2 = usage or IO error.
"""
import argparse
import hashlib
import importlib.util
import json
import math
import statistics
import subprocess
import sys
import types
from collections import Counter
from decimal import Decimal
from pathlib import Path


def _load(name, filename):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(filename))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


e17v = _load("e017_validation", "e017-validation.py")
e17, e15, d10, d12 = e17v.e17, e17v.e15, e17v.d10, e17v.d12
m7 = _load("m007_block_bootstrap_check", "m007-block-bootstrap-check.py")   # dependence_anchor, unchanged since 161bb08
m6 = m7.m6

REPO = Path(__file__).resolve().parent.parent
SCRIPTS = Path(__file__).resolve().parent
SPAN = e17v.SPAN
PERIODS = e17v.PERIODS
in_period = e17v.in_period
ARMS = ("A0", "A1", "A2", "A3", "A4", "A5")
ENTRY_START = "10:00:00"
ENTRY_END = {arm: "15:00:00" if arm == "A5" else "12:00:00" for arm in ARMS}
FACT_NAMES = ("rangeEm", "move30Em", "callImpulseTowardEm", "putImpulseTowardEm")
STATE_LIMIT = Decimal("2.5")
RISK_LIMIT = Decimal("1.0")
SLIPPAGE = 0.05
STEP = 300
COVERAGE_MIN = Decimal("0.9")
QUALITY_KEYS = ("spx", "vix", "add", "walls")
CLASSES = ("same", "earlier, same side", "later, same side", "same step, changed strikes", "other side", "added",
           "removed")
DECIDES = {"state (A1)": "A1", "direction (A2)": "A2", "direction (A3)": "A3", "risk (A4)": "A4",
           "timing (A5)": "A5"}
NO_OP_ARMS = ("A1", "A4", "A5")

_S = "strategies/odte-spx-credit-spread/"
_E018 = _S + "experiments/E018/"
CELL_NAMES = ("1-1", "0.6-0.6", "0.6-1.0", "1.0-0.6")
CELL_TUPLES = {"1-1": (1.0, 1.0), "0.6-0.6": (0.6, 0.6), "0.6-1.0": (0.6, 1.0), "1.0-0.6": (1.0, 0.6)}
_CELL_TAGS = {"0.6-0.6": "a0.6-b0.6", "0.6-1.0": "a0.6-b1.0", "1.0-0.6": "a1.0-b0.6"}


def _config_path(label, cell):
    if label == "v3":
        return _S + ("odte-spx-credit-spread.json" if cell == "1-1" else f"experiments/E004/{_CELL_TAGS[cell]}.json")
    stem = "v18" if label == "A0" else f"v18-{label}"
    if cell == "1-1":
        return _E018 + ("odte-spx-credit-spread-v18.json" if label == "A0" else f"{stem}.json")
    return _E018 + f"{stem}-{_CELL_TAGS[cell]}.json"


CONFIG_FILES = {(label, cell): _config_path(label, cell) for label in ("v3",) + ARMS for cell in CELL_NAMES}
CONFIG_PATHS = sorted(set(CONFIG_FILES.values()))
STRATEGY_CLASS = {"v3": "com.tradeevo.strategies.odtespx.OdteSpxCreditSpreadStrategy",
                  **{a: "com.tradeevo.strategies.odtespx.ModularOdteStrategy" for a in ARMS}}
RULE_NAMES = {"STATE_BLOCK": "state-stressed", "DIRECTION_PUT": "direction-put", "DIRECTION_CALL": "direction-call",
              "RISK_BLOCK_PUT": "risk-put-impulse", "RISK_BLOCK_CALL": "risk-call-impulse"}
MODULE_KEYS = ("moduleState", "moduleSide", "moduleRisk")
MOMENTUM = e17.FACTS
TOL = 1e-9
MIN_CHANGED = 5
MIN_V3_TRADES = 20
BAR, TARGET = 8.0, 12.0
check = e15.cmp_check
ENGINE_DIRS = ("tradeevo-core/src/main", "tradeevo-app/src/main", ".mvn")
BUILD_FILES = ("pom.xml", "tradeevo-core/pom.xml", "tradeevo-app/pom.xml", "mvnw", "mvnw.cmd")

CANDLE_SHA = {}      # date -> SHA-256 of the raw file bytes, for every candle file read
READ_DATES = []      # every date whose candle file was opened
FRACTIONAL = Counter()  # date -> candles skipped for a fractional-second label


def sha256_bytes(raw):
    return hashlib.sha256(raw).hexdigest()


def sha256(path):
    return sha256_bytes(Path(path).read_bytes())


# ---------------------------------------------------------------- candles and the four facts

def load_ohlc(raw_dir, date):
    """{label seconds: (label, o, h, l, c)} for one day; the span guard refuses any date outside 04-01..11-24.

    A candle is kept only when o, h, l, c and vwap are finite numbers (DayData.parse) and its label has no
    fractional seconds (the E017 loaders). Records the file's SHA-256."""
    if not in_period(date, SPAN):
        raise d10.ReadGuardError(f"{date} is outside {SPAN[0]}..{SPAN[1]}: the data after the span stays sealed")
    raw = Path(raw_dir, f"{date}.json").read_bytes()
    READ_DATES.append(date)
    CANDLE_SHA[date] = sha256_bytes(raw)
    content = json.loads(raw.decode("utf-8"))
    md = content.get("market_data") if isinstance(content, dict) else None
    candles = ((md or {}).get("spx") or {}).get("candles_5m")
    out = {}
    for c in candles if isinstance(candles, list) else []:
        if not isinstance(c, dict):
            continue
        if "." in str(c.get("t")):
            FRACTIONAL[date] += 1
            continue
        s = d12._candle_time(c.get("t"))
        vals = [d12._num(c, k) for k in ("o", "h", "l", "c", "vwap")]
        if s is None or None in vals:
            continue
        out[s] = (c.get("t"), vals[0], vals[1], vals[2], vals[3])
    return out


def valid_bar(bar):
    """ModularFacts.validBar: DiagnosticFacts.validBar plus a finite open > 0."""
    _, o, h, l, c = bar
    return d12.valid_bar((bar[0], h, l, c)) and math.isfinite(o) and o > 0


def _em_ok(em):
    return isinstance(em, (int, float)) and not isinstance(em, bool) and math.isfinite(em) and em > 0


def _em(em, minutes):
    return em * math.sqrt(minutes / 390.0)


def facts4_detail(index, t, em):
    """(facts, why): ModularFacts.compute at T (seconds of the day), and for each absent fact the reason
    ('invalid emDay', 'off grid', 'not yet available', 'missing bar' or 'not finite')."""
    def none(reason):
        return {}, {n: reason for n in FACT_NAMES}

    if not _em_ok(em):
        return none("invalid emDay")
    if t % STEP != 0:
        return none("off grid")
    valid = {s: b for s, b in index.items() if valid_bar(b)}
    if not valid:
        return none("missing bar")
    f = min(valid)
    last = t - STEP
    if last < f:
        return none("not yet available")
    b5 = valid.get(last)
    if b5 is None:
        return none("missing bar")
    elapsed = (t - f) / 60
    raw, why = {}, {}
    grid = [valid.get(x) for x in range(f, last + 1, STEP)]
    if any(b is None for b in grid):
        why["rangeEm"] = "missing bar"
    else:
        raw["rangeEm"] = (max(b[2] for b in grid) - min(b[3] for b in grid)) / _em(em, elapsed)
    l35 = t - 35 * 60
    if l35 >= f:
        b35 = valid.get(l35)
        if b35 is None:
            why["move30Em"] = "missing bar"
        else:
            raw["move30Em"] = (b5[4] - b35[4]) / _em(em, 30)
    else:
        raw["move30Em"] = (b5[4] - valid[f][1]) / _em(em, elapsed)
    l15 = t - 15 * 60
    if l15 < f:
        why["callImpulseTowardEm"] = why["putImpulseTowardEm"] = "not yet available"
    elif valid.get(l15) is None:
        why["callImpulseTowardEm"] = why["putImpulseTowardEm"] = "missing bar"
    else:
        imp = (b5[4] - valid[l15][4]) / _em(em, 10)
        raw["callImpulseTowardEm"], raw["putImpulseTowardEm"] = imp, -imp
    out = {}
    for n in FACT_NAMES:
        if n in raw:
            if math.isfinite(raw[n]):
                out[n] = raw[n]
            else:
                why[n] = "not finite"
    return out, why


def facts4(index, t, em):
    return facts4_detail(index, t, em)[0]


# ---------------------------------------------------------------- modules

def _decimal(v):
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    if isinstance(v, float) and not math.isfinite(v):
        return None
    return Decimal(repr(v)) if isinstance(v, float) else Decimal(v)


def truth(facts, field, op, limit):
    """A Compare rule's three-valued result: UNKNOWN when the field is missing or not a finite number."""
    v = _decimal((facts or {}).get(field))
    if v is None:
        return "UNKNOWN"
    ok = {">=": v >= limit, ">": v > limit, "<": v < limit}[op]
    return "TRUE" if ok else "FALSE"


def rule_results(facts, arm):
    """{action: Truth} of the arm's rules (a removed rule is absent)."""
    out = {}
    if arm != "A1":
        out["STATE_BLOCK"] = truth(facts, "rangeEm", ">=", STATE_LIMIT)
    field, put_op, call_op = {"A2": ("spxVsVwapPct", ">", "<"), "A3": ("move30Em", "<", ">")}.get(
        arm, ("move30Em", ">", "<"))
    out["DIRECTION_PUT"] = truth(facts, field, put_op, Decimal(0))
    out["DIRECTION_CALL"] = truth(facts, field, call_op, Decimal(0))
    if arm != "A4":
        out["RISK_BLOCK_PUT"] = truth(facts, "putImpulseTowardEm", ">=", RISK_LIMIT)
        out["RISK_BLOCK_CALL"] = truth(facts, "callImpulseTowardEm", ">=", RISK_LIMIT)
    return out


def expected_rule_results(facts, arm):
    """{rule name: Truth} as the trace's ruleResults for the arm's E018 rules."""
    return {RULE_NAMES[a]: t for a, t in rule_results(facts, arm).items()}


def modules(facts, arm):
    """(state, side, risk) as ModularEntryPolicy: NORMAL / STRESSED / UNKNOWN, PUT / CALL / NONE, LOW / HIGH /
    UNKNOWN (None without a side). A block rule TRUE or UNKNOWN blocks; a removed block rule never blocks."""
    rr = rule_results(facts, arm)
    state = {"TRUE": "STRESSED", "UNKNOWN": "UNKNOWN", "FALSE": "NORMAL"}[rr.get("STATE_BLOCK", "FALSE")]
    put, call = rr["DIRECTION_PUT"], rr["DIRECTION_CALL"]
    side = "NONE"
    if "UNKNOWN" not in (put, call) and (put == "TRUE") != (call == "TRUE"):
        side = "PUT" if put == "TRUE" else "CALL"
    risk = None
    if side != "NONE":
        risk = {"TRUE": "HIGH", "UNKNOWN": "UNKNOWN", "FALSE": "LOW"}[rr.get(f"RISK_BLOCK_{side}", "FALSE")]
    return state, side, risk


def block_reason(state, side, risk):
    """The no-trade reason of ModularEntryPolicy.choose, or None when it chooses a side."""
    if state != "NORMAL":
        return "STATE_STRESSED" if state == "STRESSED" else "STATE_UNKNOWN"
    if side == "NONE":
        return "NO_DIRECTION"
    if risk != "LOW":
        return "RISK_HIGH" if risk == "HIGH" else "RISK_UNKNOWN"
    return None


# ---------------------------------------------------------------- replay (entry identities only)

def _quality_ok(r):
    return all(((r.get("quality") or {}).get(k) or {}).get("status") == "VALID" for k in QUALITY_KEYS)


def _data_error_day(rows):
    return any((r.get("reason") or "").startswith("DATA_ERROR") for r in rows)


def step_facts_for(row, step_facts):
    """The module facts of a trace step plus the trace's spxVsVwapPct (arm A2)."""
    f = dict(step_facts.get((row["date"], row["time"])) or {})
    vw = (row.get("facts") or {}).get("spxVsVwapPct")
    if vw is not None:
        f["spxVsVwapPct"] = vw
    return f


def replay_day(rows, step_facts, arm, entry_end, slippage=SLIPPAGE):
    """The arm's first entry of the day, [time, side, shortStrike, longStrike], or None. Evaluator's order: window,
    data error, data validity (`quality`), modules, then the candidate's price check."""
    if _data_error_day(rows):
        return None
    for r in sorted(rows, key=lambda x: x["time"]):
        if not ENTRY_START <= r["time"] <= entry_end or not _quality_ok(r):
            continue
        if block_reason(*modules(step_facts_for(r, step_facts), arm)) is not None:
            continue
        side = modules(step_facts_for(r, step_facts), arm)[1]
        c = (r.get("candidates") or {}).get(side.lower()) or {}
        price = c.get("price")
        if isinstance(price, bool) or not isinstance(price, (int, float)) or price - slippage <= 0:
            continue
        return [r["time"], side, c["shortStrike"], c["longStrike"]]
    return None


def v3_self_replay(rows, threshold, slippage):
    """v3's entry from the trace scores (E017's replay in v3 mode)."""
    return e17.replay_day(rows, {}, "v3", threshold, slippage)[0]


def classify(v, e):
    if v == e:
        return "same"
    if v is None:
        return "added"
    if e is None:
        return "removed"
    if e[1] != v[1]:
        return "other side"
    if e[0] < v[0]:
        return "earlier, same side"
    if e[0] > v[0]:
        return "later, same side"
    return "same step, changed strikes"


def c6(n18, n3):
    return {"n18": n18, "n3": n3, "low": 5 * n18 < 4 * n3, "high": 5 * n18 > 6 * n3}


def coverage_flags(at10):
    out = []
    for name, c in at10.items():
        if c["days"] and Decimal(c["available"]) < COVERAGE_MIN * c["days"]:
            out.append(f"coverage: {name} available at 10:00 on {c['available']} of {c['days']} valid days (< 90 %)")
    return out


# ---------------------------------------------------------------- fingerprints

def repo_paths():
    """Repo-relative paths of the engine and build files, the 28 configs and the loaded scripts."""
    out = set(BUILD_FILES) | set(CONFIG_PATHS)
    for d in ENGINE_DIRS:
        out |= {p.relative_to(REPO).as_posix() for p in (REPO / d).rglob("*") if p.is_file()}
    out |= {Path(f).relative_to(REPO).as_posix() for f in loaded_scripts()}
    return sorted(out)


def loaded_scripts():
    """This script and every script it loads through _load, transitively (attributes that are modules)."""
    seen, todo = set(), [sys.modules[__name__]] if __name__ in sys.modules else []
    files = {Path(__file__).resolve()}
    todo += [v for v in globals().values() if isinstance(v, types.ModuleType)]
    while todo:
        mod = todo.pop()
        f = getattr(mod, "__file__", None)
        if id(mod) in seen or not f or Path(f).resolve().parent != SCRIPTS:
            continue
        seen.add(id(mod))
        files.add(Path(f).resolve())
        todo += [v for v in vars(mod).values() if isinstance(v, types.ModuleType)]
    return sorted(files)


def file_fingerprints(paths):
    """{"files": {name: SHA-256}, "combined": SHA-256 over the sorted (name, SHA-256) list}. Line endings are
    normalised (CRLF to LF), so a checkout with autocrlf has the same fingerprint."""
    files = {n: sha256_bytes(Path(p).read_bytes().replace(b"\r\n", b"\n")) for n, p in sorted(paths.items())}
    return {"files": files, "combined": sha256_bytes(json.dumps(sorted(files.items())).encode("utf-8"))}


def fingerprints(baseline_path=None):
    repo = file_fingerprints({p: REPO / p for p in repo_paths()})
    out = {"repo": repo, "candles": dict(sorted(CANDLE_SHA.items()))}
    if baseline_path is not None:
        out["baseline"] = {"path": str(baseline_path), "sha256": sha256(baseline_path)}
    out["combined"] = sha256_bytes(json.dumps([repo["combined"], out["candles"],
                                               (out.get("baseline") or {}).get("sha256")]).encode("utf-8"))
    return out


# ---------------------------------------------------------------- preview

def _hour(entry):
    return entry[0][:2]


def _counter():
    return {n: Counter() for n in FACT_NAMES}


def preview(baseline, raw_dir, baseline_path=None):
    stops, flags = [], []
    det = baseline["details"]
    trace, trades = det.get("trace") or [], det.get("trades") or []
    outside = sorted({r.get("date") for r in trace if not in_period(r.get("date"), SPAN)}
                     | {t.get("date") for t in trades if not in_period(t.get("date"), SPAN)}
                     | {d for d in baseline.get("dataDates") or [] if not in_period(d, SPAN)}, key=str)
    if outside:
        stops.append(f"seal: dates outside {SPAN[0]}..{SPAN[1]} in the baseline: {outside[:5]}")
        return {"stops": stops, "flags": flags}
    settings = baseline["strategy"]["settings"]
    rows = {}
    for r in trace:
        rows.setdefault(r["date"], []).append(r)
    dates = sorted(set(baseline.get("dataDates") or []) | set(rows))
    errors = {e.get("date") for e in det.get("dataErrors") or []}
    valid_days = [d for d in dates if d in rows and d not in errors and not _data_error_day(rows[d])]
    step_facts, step_why = {}, {}
    try:
        for d in sorted(rows):
            idx = load_ohlc(raw_dir, d)
            for r in rows[d]:
                f, why = facts4_detail(idx, e17.sec(r["time"]), (r.get("facts") or {}).get("emDay"))
                step_facts[(d, r["time"])], step_why[(d, r["time"])] = f, why
    except d10.ReadGuardError as err:
        stops.append(f"seal: {err}")
        return {"stops": stops, "flags": flags}
    if any(not in_period(d, SPAN) for d in READ_DATES):
        stops.append("seal: a candle file outside the span was read")

    ids = {"v3": e15.identities(trades)}
    self_problems = []
    for d in dates:
        got = v3_self_replay(rows.get(d, []), settings["scoreThreshold"], settings["slippage"])
        if got != ids["v3"].get(d):
            self_problems.append(f"{d}: replay {got}, v3 trade {ids['v3'].get(d)}")
    if self_problems:
        stops.append(f"self-replay: the v3 replay does not reproduce v3's entries ({len(self_problems)} days): "
                     + "; ".join(self_problems[:5]))
    for arm in ARMS:
        ids[arm] = {d: replay_day(rows.get(d, []), step_facts, arm, ENTRY_END[arm], settings["slippage"])
                    for d in dates}
    ids["v3"] = {d: ids["v3"].get(d) for d in dates}

    n18 = sum(1 for d in dates if ids["A0"][d])
    n3 = sum(1 for d in dates if ids["v3"][d])
    c6_line = c6(n18, n3)
    if c6_line["low"] or c6_line["high"]:
        stops.append(f"C6: E018 entries {n18} against v3 {n3} over the combined period, outside 80-120 % "
                     f"(5 n18 = {5 * n18}, 4 n3 = {4 * n3}, 6 n3 = {6 * n3})")

    classes = {arm: {name: {c: 0 for c in CLASSES} for name in PERIODS} for arm in ARMS}
    for arm in ARMS:
        for name, period in PERIODS.items():
            for d in dates:
                if in_period(d, period):
                    classes[arm][name][classify(ids["v3"][d], ids[arm][d])] += 1
    decided = {k: [d for d in dates if ids[arm][d] != ids["A0"][d]] for k, arm in DECIDES.items()}
    for arm in NO_OP_ARMS:
        if all(ids[arm][d] == ids["A0"][d] for d in dates):
            flags.append(f"no-op: {arm} gives exactly E018's entry identities on every day")

    at10 = {n: {"days": len(valid_days), "available": 0, "missing bar": 0, "not yet available": 0,
                "invalid emDay": 0, "off grid": 0, "not finite": 0, "no 10:00 step": 0} for n in FACT_NAMES}
    window = {n: Counter() for n in FACT_NAMES}
    act = {"steps": 0, "states": Counter(), "stressedDays": 0, "sides": Counter(), "highBySide": Counter(),
           "blockedBy": Counter()}
    for d in valid_days:
        keys = {r["time"]: r for r in rows[d]}
        for n in FACT_NAMES:
            k = (d, "10:00:00")
            if k not in step_facts:
                at10[n]["no 10:00 step"] += 1
            elif n in step_facts[k]:
                at10[n]["available"] += 1
            else:
                at10[n][step_why[k][n]] += 1
        stressed = False
        for t, r in sorted(keys.items()):
            if not ENTRY_START <= t <= ENTRY_END["A0"]:
                continue
            f = step_facts[(d, t)]
            for n in FACT_NAMES:
                window[n]["available" if n in f else step_why[(d, t)][n]] += 1
            st, side, risk = modules(step_facts_for(r, step_facts), "A0")
            act["steps"] += 1
            act["states"][st] += 1
            stressed |= st == "STRESSED"
            act["sides"][side] += 1
            if risk == "HIGH":
                act["highBySide"][side] += 1
            act["blockedBy"][block_reason(st, side, risk) or "passes the modules"] += 1
        act["stressedDays"] += stressed
    flags += coverage_flags(at10)

    by_hour = {arm: {name: dict(sorted(Counter(_hour(ids[arm][d]) for d in dates
                                               if ids[arm][d] and in_period(d, p)).items()))
                     for name, p in PERIODS.items()} for arm in ("v3",) + ARMS}
    entries = {arm: {name: sum(1 for d in dates if ids[arm][d] and in_period(d, p)) for name, p in PERIODS.items()}
               for arm in ("v3",) + ARMS}
    if any(not in_period(d, SPAN) for arm in ids for d in ids[arm]):
        stops.append("seal: a date outside the span entered a count")
    return {"stops": stops, "flags": flags, "c6": c6_line, "ids": ids, "dates": dates, "validDays": len(valid_days),
            "entries": entries, "entriesByHour": by_hour, "classes": classes, "decidedBy": decided,
            "coverage": {"at10": at10, "window": {n: dict(c) for n, c in window.items()}},
            "activations": {k: (dict(v) if isinstance(v, Counter) else v) for k, v in act.items()},
            "fractionalLabels": dict(FRACTIONAL), "fingerprints": fingerprints(baseline_path)}


# ---------------------------------------------------------------- approval binding (check-commit, stage 1)

def git_show(commit, path):
    r = subprocess.run(["git", "show", f"{commit}:{path}"], cwd=REPO, capture_output=True)
    return r.stdout if r.returncode == 0 else None


def git_status():
    return subprocess.run(["git", "status", "--porcelain"], cwd=REPO, capture_output=True, text=True,
                          check=True).stdout


def _norm_sha(data):
    return sha256_bytes(data.replace(b"\r\n", b"\n"))


def binding_problems(doc, commit, reader, baseline_path, raw_dir):
    """Every fingerprinted repo file at the commit, D015 and every candle file equal the preview's fingerprints."""
    fp = doc["fingerprints"]
    want = fp["repo"]["files"]
    out = []
    now = repo_paths()
    if sorted(want) != now:
        out.append(f"the fingerprinted file list changed: added {sorted(set(now) - set(want))[:5]}, "
                   f"removed {sorted(set(want) - set(now))[:5]}")
    for path, sha in sorted(want.items()):
        data = reader(commit, path)
        if data is None:
            out.append(f"{path} is missing at {commit}")
        elif _norm_sha(data) != sha:
            out.append(f"{path} at {commit} differs from the preview")
    if sha256(baseline_path) != (fp.get("baseline") or {}).get("sha256"):
        out.append("the D015 baseline differs from the preview")
    for date, sha in sorted(fp["candles"].items()):
        if not in_period(date, SPAN):
            out.append(f"seal: the preview lists a candle file dated {date}")
            continue
        if sha256(Path(raw_dir, f"{date}.json")) != sha:
            out.append(f"candle file {date} differs from the preview")
    return out


def check_commit(preview_path, approved_sha, baseline_path, raw_dir, reader=git_show, status=git_status):
    """Before the 28 runs: a clean tree, the approved preview, and HEAD, D015 and the candles as fingerprinted."""
    out = []
    if status().strip():
        out.append("the working tree is not clean")
    actual = sha256(preview_path)
    if actual != approved_sha:
        return out + [f"preview file SHA-256 {actual} is not the approved {approved_sha}"]
    doc = _read(preview_path)
    if doc.get("stops"):
        out.append("the preview has hard stops")
    return out + binding_problems(doc, "HEAD", reader, baseline_path, raw_dir)


def run_problems(runs, baseline, doc):
    want = {(label, cell) for label in ("v3",) + ARMS for cell in CELL_NAMES}
    if set(runs) != want:
        return [f"expected the 28 runs, missing {sorted(want - set(runs))[:5]}, extra {sorted(set(runs) - want)[:5]}"]
    out = []
    bm = baseline["manifest"]
    commits = {r["manifest"].get("engineCommit") for r in runs.values()}
    if len(commits) != 1:
        out.append(f"the runs name {len(commits)} engine commits: {sorted(map(str, commits))}")
    files = doc["fingerprints"]["repo"]["files"]
    for (label, cell), r in sorted(runs.items()):
        where = f"{label} {cell}"
        mf = r["manifest"]
        if r.get("status") != "COMPLETED":
            out.append(f"{where}: status {r.get('status')}")
        if (r.get("startDate"), r.get("endDate")) != SPAN:
            out.append(f"{where}: period {r.get('startDate')}..{r.get('endDate')}")
        if mf.get("engineDirty") is not False:
            out.append(f"{where}: engine not clean")
        if mf.get("strategyClass") != STRATEGY_CLASS[label]:
            out.append(f"{where}: strategy class {mf.get('strategyClass')}")
        if tuple(e17v._scenario(r)) != CELL_TUPLES[cell]:
            out.append(f"{where}: price scenario {e17v._scenario(r)}")
        path = CONFIG_FILES[(label, cell)]
        raw = (REPO / path).read_bytes()
        if _norm_sha(raw) != files.get(path):
            out.append(f"{where}: {path} differs from the preview")
        if e15.json_norm(r.get("strategy")) != json.loads(raw.decode("utf-8")):
            out.append(f"{where}: the run's strategy differs from {path}")
        if r.get("dataDates") != baseline.get("dataDates"):
            out.append(f"{where}: dataDates differ from D015's")
        for k in ("dataFiles", "dataHash", "closedDates", "missingDates"):
            if mf.get(k) != bm.get(k):
                out.append(f"{where}: {k} differ from D015's")
        if [t for t in r["details"]["trades"] if not in_period(t.get("date"), SPAN)]:
            out.append(f"{where}: a trade outside the span")
        if [x for x in r["details"].get("trace") or [] if not in_period(x.get("date"), SPAN)]:
            out.append(f"{where}: a trace step outside the span")
        out += m6.seal_problems(r)
        if cell == "1-1" and not r["details"].get("trace"):
            out.append(f"{where}: no trace")
    return out


# ---------------------------------------------------------------- stages 2-5

def v3_parity_problems(run, baseline, raw_dir):
    """v3 (1,1) against D015 on every step: every field, every fact except the four momentum facts, which are
    checked against the candles instead; no module fact."""
    dup = []
    base = e17._keyed([r for r in baseline["details"]["trace"] if in_period(r.get("date"), SPAN)], "D015", dup)
    rows, out = e17.align(run["details"].get("trace") or [], list(base), "v3 (1,1) trace")
    out += dup
    if out:
        return out
    for k in sorted(base):
        a, b = rows[k], base[k]
        for f in sorted((set(a) | set(b)) - {"facts"}):
            if a.get(f) != b.get(f):
                out.append(f"{k} {f}")
        fa = {n: v for n, v in (a.get("facts") or {}).items() if n not in MOMENTUM}
        fb = {n: v for n, v in (b.get("facts") or {}).items() if n not in MOMENTUM}
        if fa != fb:
            out.append(f"{k} facts: {sorted(n for n in set(fa) | set(fb) if fa.get(n) != fb.get(n))[:5]}")
        if any(n in (a.get("facts") or {}) for n in FACT_NAMES + MODULE_KEYS):
            out.append(f"{k}: a module fact in the v3 trace")
    candles = e17v.Candles(raw_dir)
    own = {k: candles.facts(k[0], k[1], (r.get("facts") or {}).get("emDay")) for k, r in rows.items()}
    return out + e17.fact_problems(rows, own, "v3 (1,1)")


def module_parity_problems(run, arm, baseline, raw_dir, cache):
    out = []
    dup = []
    rows = e17._keyed(run["details"].get("trace") or [], f"{arm} (1,1) trace", dup)
    out += dup
    base = {(r["date"], r["time"]) for r in baseline["details"]["trace"] if in_period(r.get("date"), SPAN)}
    missing = sorted(base - set(rows))
    if missing:
        out.append(f"{arm}: {len(missing)} D015 step(s) missing, first {missing[:3]}")
    for k, r in sorted(rows.items()):
        if k[0] not in cache:
            cache[k[0]] = load_ohlc(raw_dir, k[0])
        facts = r.get("facts") or {}
        py, _ = facts4_detail(cache[k[0]], e17.sec(k[1]), facts.get("emDay"))
        java = {n: facts[n] for n in FACT_NAMES if facts.get(n) is not None}
        if set(java) != set(py):
            out.append(f"{arm} {k}: facts present Java {sorted(java)}, Python {sorted(py)}")
        elif any(abs(java[n] - py[n]) > TOL for n in py):
            out.append(f"{arm} {k}: fact values Java {java}, Python {py}")
        both = dict(py)
        if facts.get("spxVsVwapPct") is not None:
            both["spxVsVwapPct"] = facts["spxVsVwapPct"]
        want = modules(both, arm)
        got = tuple(facts.get(n) for n in MODULE_KEYS)
        if got != want:
            out.append(f"{arm} {k}: modules Java {got}, Python {want}")
        rr = {n: v for n, v in (r.get("ruleResults") or {}).items() if n in RULE_NAMES.values()}
        if rr != expected_rule_results(both, arm):
            out.append(f"{arm} {k}: rule results {rr}")
        if r.get("callScore") != 0 or r.get("putScore") != 0:
            out.append(f"{arm} {k}: scores {r.get('callScore')}/{r.get('putScore')}")
    return out


def identity_problems(runs, doc):
    out, got = [], {}
    for label in ("v3",) + ARMS:
        for cell in CELL_NAMES:
            try:
                got[(label, cell)] = e15.identities(runs[(label, cell)]["details"]["trades"])
            except e15.DuplicateDateError as err:
                out.append(f"{label} {cell}: {err}")
    if out:
        return out
    for label in ("v3",) + ARMS:
        want = {d: v for d, v in doc["ids"][label].items() if v}
        out += e15.compare_identities(want, got[(label, "1-1")], f"{label} (1,1) against the preview")
        for cell in CELL_NAMES[1:]:
            out += e15.compare_identities(got[(label, "1-1")], got[(label, cell)], f"{label} {cell}")
    return out


def reconciliation_problems(runs, baseline, doc):
    out = []
    base = sorted((e17v.pnl_key(t) for t in baseline["details"]["trades"] if in_period(t["date"], SPAN)), key=str)
    v3 = sorted((e17v.pnl_key(t) for t in runs[("v3", "1-1")]["details"]["trades"]), key=str)
    if base != v3:
        out.append("v3 (1,1) trades differ from D015's, P&L included")
    ids = doc["ids"]
    for cell in CELL_NAMES:
        vt = {t["date"]: t for t in runs[("v3", cell)]["details"]["trades"]}
        for arm in ARMS:
            at = {t["date"]: t for t in runs[(arm, cell)]["details"]["trades"]}
            for d in doc["dates"]:
                if ids[arm][d] is None or ids[arm][d] != ids["v3"][d]:
                    continue
                a, b = vt.get(d), at.get(d)
                diff = [f for f in e15.UNCHANGED_FIELDS if a is None or b is None or a.get(f) != b.get(f)]
                if diff:
                    out.append(f"{arm} {cell} {d}: {', '.join(diff)}")
    return out


# ---------------------------------------------------------------- scoring (stage 6)

def _errors(run):
    return {e.get("date") for e in run["details"].get("dataErrors") or []}


def valid_days(a, b):
    """Dates in both runs' dataDates without a data error in either."""
    return sorted((set(a.get("dataDates") or []) & set(b.get("dataDates") or [])) - _errors(a) - _errors(b))


def daily_d(v, e, days):
    """E - V per valid day, base cell; a day without a trade is 0; None when a trade is unresolved."""
    out = []
    for d in days:
        pv, pe = e15.day_pnl(v, d), e15.day_pnl(e, d)
        out.append(None if pv is None or pe is None else pe - pv)
    return out


def stats(xs):
    n = len(xs)
    unres = sum(1 for x in xs if x is None)
    if unres or not n:
        return {"n": n, "unresolved": unres, "mean": None, "median": None, "sd": None}
    return {"n": n, "unresolved": 0, "mean": math.fsum(xs) / n, "median": statistics.median(xs),
            "sd": statistics.stdev(xs) if n > 1 else None}


def decompose(v, e, changed):
    """Removed (v3 only), added (arm only) and replacement (both, different) days; each value is arm - v3."""
    out = {}
    for name in ("removed", "added", "replacement"):
        ds = []
        for d in changed:
            has_v, has_e = any(t["date"] == d for t in v), any(t["date"] == d for t in e)
            if (name, has_v, has_e) in (("removed", True, False), ("added", False, True), ("replacement", True, True)):
                ds.append(d)
        vals = [None if e15.day_pnl(v, d) is None or e15.day_pnl(e, d) is None else e15.day_pnl(e, d) - e15.day_pnl(v, d)
                for d in ds]
        out[name] = {"days": len(ds), "sum": None if None in vals else math.fsum(vals)}
    return out


def by_hour(trades):
    out = {}
    for t in trades:
        h = t["entryTime"][:2]
        n, net = out.get(h, (0, 0.0))
        out[h] = (n + 1, None if net is None or t.get("netPnl") is None else net + t["netPnl"])
    return dict(sorted(out.items()))


def criteria(v_cells, e_cells, changed):
    """C1-C8 (A020) for E018 against v3; v_cells and e_cells map each cell to its trades."""
    base = "1-1"
    met = {c: {"v3": e15.metrics(v_cells[c]), "E018": e15.metrics(e_cells[c])} for c in CELL_NAMES}
    unres = {c: any(t.get("netPnl") is None for t in v_cells[c] + e_cells[c]) for c in CELL_NAMES}
    v, e = v_cells[base], e_cells[base]
    better = worse = 0
    unresolved = []
    for d in changed:
        pv, pe = e15.day_pnl(v, d), e15.day_pnl(e, d)
        if pv is None or pe is None:
            unresolved.append(d)
        elif pe > pv:
            better += 1
        elif pe < pv:
            worse += 1
    a0, base_unres = met[base], unres[base]

    def ev(f):
        return None if base_unres else bool(f())
    kv, nv, mv = e15._near(v)
    ke, ne, me = e15._near(e)
    missing = sorted({t["date"] for t in v + e if t["date"] in changed and t.get("distanceAt60mEm") is None})
    cells_ok = [c for c in CELL_NAMES if not unres[c] and met[c]["E018"]["netPnl"] >= met[c]["v3"]["netPnl"]]
    n18, n3 = a0["E018"]["trades"], a0["v3"]["trades"]
    crit = {
        1: (ev(lambda: a0["E018"]["netPnl"] > a0["v3"]["netPnl"]),
            f"net P&L E018 {a0['E018']['netPnl']:.2f} vs v3 {a0['v3']['netPnl']:.2f}"
            + (" (unresolved trades in the base cell: not evaluable)" if base_unres else "")),
        2: (len(cells_ok) >= 3, f"E018 not below v3 in {len(cells_ok)} resolved cell(s) of 4"),
        3: (ev(lambda: e15._pf(a0["E018"]["profitFactor"]) >= e15._pf(a0["v3"]["profitFactor"])),
            f"profit factor E018 {e15._fmt(a0['E018']['profitFactor'], 3)} vs v3 {e15._fmt(a0['v3']['profitFactor'], 3)}"),
        4: (ev(lambda: a0["E018"]["maxDrawdown"] <= a0["v3"]["maxDrawdown"]),
            f"max drawdown E018 {a0['E018']['maxDrawdown']:.2f} vs v3 {a0['v3']['maxDrawdown']:.2f}"),
        5: (ev(lambda: (a0["E018"]["expectancy"] or 0) >= (a0["v3"]["expectancy"] or 0)),
            f"expectancy E018 {e15._fmt(a0['E018']['expectancy'])} vs v3 {e15._fmt(a0['v3']['expectancy'])}"),
        6: (5 * n18 >= 4 * n3 and 5 * n18 <= 6 * n3, f"trades E018 {n18} vs v3 {n3} (band 80-120 %)"),
        7: (not unresolved and better > worse,
            f"changed days {len(changed)}: better {better}, worse {worse}, "
            f"ties {len(changed) - better - worse - len(unresolved)}"
            + (f"; unresolved {unresolved}" if unresolved else "")),
        8: (ne > 0 and nv > 0 and e15.cmp.compare_fractions(ke, ne, kv, nv) <= 0 and not missing,
            f"near at 60 min: E018 {ke}/{ne} (missing {me}) vs v3 {kv}/{nv} (missing {mv})"
            + (f"; missing on changed days {missing}" if missing else "")),
    }
    crit = {k: {"pass": p, "detail": dt} for k, (p, dt) in crit.items()}
    return {"criteria": crit, "metrics": met, "better": better, "worse": worse, "unresolvedChanged": unresolved,
            "baseUnresolved": base_unres,
            "verdict": verdict(len(changed), n3, not unresolved, better, worse, base_unres, crit)}


def verdict(n_changed, n_v3, all_resolved, better, worse, base_unres, crit):
    """A020's rules, the first matching row decides."""
    if n_changed < MIN_CHANGED or n_v3 < MIN_V3_TRADES:
        return "INSUFFICIENT"
    if all_resolved and worse > better:
        return "FAIL"
    if not base_unres and crit[1]["pass"] is False:
        return "FAIL"
    if all(c["pass"] is True for c in crit.values()):
        return "PASS"
    return "INCONCLUSIVE"


def go_nogo(means, unresolved, verdict_, own_net, checks_ok):
    c = {1: all(means.get(p) is not None and means[p] > 0 and not unresolved.get(p) for p in ("development", "reference")),
         2: verdict_ == "PASS",
         3: own_net is not None and own_net > 0,
         4: bool(checks_ok)}
    return {"go": all(c.values()), "conditions": c}


def _in(trades, period):
    return [t for t in trades if in_period(t["date"], period)]


def v3_by_modules(v3_trades, a0_trace):
    """v3's base-cell trades grouped by what E018's modules said at v3's entry step (descriptive)."""
    rows = {(r["date"], r["time"]): r.get("facts") or {} for r in a0_trace}
    out = {}
    for t in v3_trades:
        f = rows.get((t["date"], t["entryTime"]), {})
        keys = (f"state {f.get('moduleState')}",
                f"side {'same' if f.get('moduleSide') == t['side'] else f.get('moduleSide')}",
                f"risk {f.get('moduleRisk')}")
        for k in keys:
            n, net = out.get(k, (0, 0.0))
            out[k] = (n + 1, None if net is None or t.get("netPnl") is None else net + t["netPnl"])
    return dict(sorted(out.items()))


def score(runs, doc):
    ids, dates = doc["ids"], doc["dates"]
    tr = {k: r["details"]["trades"] for k, r in runs.items()}
    days_all = valid_days(runs[("v3", "1-1")], runs[("A0", "1-1")])
    periods = {}
    for name, period in PERIODS.items():
        vd = [d for d in days_all if in_period(d, period)]
        changed = {arm: [d for d in dates if in_period(d, period) and ids[arm][d] != ids["v3"][d]] for arm in ARMS}
        rep = {"validDays": len(vd),
               "d": {arm: stats(daily_d(_in(tr[("v3", "1-1")], period), _in(tr[(arm, "1-1")], period), vd))
                     for arm in ARMS},
               "ablation": {arm: stats(daily_d(_in(tr[(arm, "1-1")], period), _in(tr[("A0", "1-1")], period), vd))
                            for arm in ARMS[1:]},
               "metrics": {c: {label: e15.metrics(_in(tr[(label, c)], period)) for label in ("v3",) + ARMS}
                           for c in CELL_NAMES},
               "decomposition": {arm: {c: decompose(_in(tr[("v3", c)], period), _in(tr[(arm, c)], period),
                                                    changed[arm]) for c in CELL_NAMES} for arm in ARMS},
               "byHour": {label: by_hour(_in(tr[(label, "1-1")], period)) for label in ("v3",) + ARMS},
               "changedDays": {arm: len(v) for arm, v in changed.items()}}
        cr = criteria({c: _in(tr[("v3", c)], period) for c in CELL_NAMES},
                      {c: _in(tr[("A0", c)], period) for c in CELL_NAMES}, changed["A0"])
        rep["criteria"], rep["verdict"] = cr["criteria"], cr["verdict"]
        rep["better"], rep["worse"] = cr["better"], cr["worse"]
        own = [t for t in _in(tr[("A0", "1-1")], period) if t["date"] in changed["A0"]]
        rep["ownChangedNet"] = None if any(t.get("netPnl") is None for t in own) else math.fsum(t["netPnl"] for t in own)
        rep["baseUnresolved"] = any(t.get("netPnl") is None for t in _in(tr[("v3", "1-1")] + tr[("A0", "1-1")], period))
        periods[name] = rep
    comb = periods["combined"]
    d_comb = daily_d(tr[("v3", "1-1")], tr[("A0", "1-1")], days_all)
    dep = None
    if None not in d_comb and len(d_comb) >= 2 * m7.BLOCK:
        dep = m7.dependence_anchor(d_comb)
    go = go_nogo({p: periods[p]["d"]["A0"]["mean"] for p in ("development", "reference")},
                 {p: periods[p]["baseUnresolved"] for p in ("development", "reference")}, comb["verdict"],
                 comb["ownChangedNet"], True)
    return {"periods": periods, "verdict": comb["verdict"], "go": go,
            "plus12": {p: {"mean": periods[p]["d"]["A0"]["mean"],
                           "bar8": None if periods[p]["d"]["A0"]["mean"] is None else periods[p]["d"]["A0"]["mean"] >= BAR,
                           "target12": None if periods[p]["d"]["A0"]["mean"] is None
                           else periods[p]["d"]["A0"]["mean"] >= TARGET} for p in PERIODS},
            "dependence": dep,
            "v3ByModules": v3_by_modules(tr[("v3", "1-1")], runs[("A0", "1-1")]["details"].get("trace") or [])}


def working_tree(commit, path):
    p = REPO / path
    return p.read_bytes() if p.is_file() else None


def full_mode(runs, baseline, raw_dir, preview_path, approved_sha, baseline_path, reader=git_show,
              local=working_tree):
    """Stages 1-6 (plan Task 4). No P&L field is read before stage 4 has passed."""
    rep = {"checks": [], "ok": False}

    def add(name, problems, detail):
        rep["checks"].append(check(name, problems, detail))
        return not problems

    actual = sha256(preview_path)
    if not add("stage 1: the preview file is the approved one",
               [] if actual == approved_sha else [f"preview SHA-256 {actual} is not the approved {approved_sha}"],
               "SHA-256 matches"):
        return rep
    doc = _read(preview_path)
    if not add("stage 1: the approved preview has no hard stop", [f"stop: {s}" for s in doc.get("stops") or []],
               "none"):
        return rep
    if not add("stage 1: the 28 runs (one clean commit, configs, span, data hashes, seal)",
               run_problems(runs, baseline, doc), "28 runs"):
        return rep
    commit = runs[("v3", "1-1")]["manifest"]["engineCommit"]
    rep["commit"] = commit
    if not add(f"stage 1: engine, build, configs and scripts at {commit}, D015 and the candle files equal the "
               "preview's fingerprints", binding_problems(doc, commit, reader, baseline_path, raw_dir),
               f"{len(doc['fingerprints']['repo']['files'])} files, {len(doc['fingerprints']['candles'])} candle files"):
        return rep
    local_problems = [p for p in binding_problems(doc, "the working tree", local, baseline_path, raw_dir)
                      if " at the working tree " in p or " missing at the working tree" in p or "file list" in p]
    if not add("stage 1: the working tree that scores (scripts, configs, engine) equals the preview's fingerprints",
               local_problems, "the scoring code is the approved code"):
        return rep
    if not add("stage 2: v3 (1,1) step parity with D015 (every field and fact; the four momentum facts against "
               "the candles)", v3_parity_problems(runs[("v3", "1-1")], baseline, raw_dir),
               f"{len(baseline['details']['trace'])} steps"):
        return rep
    cache, p3 = {}, []
    for arm in ARMS:
        p3 += module_parity_problems(runs[(arm, "1-1")], arm, baseline, raw_dir, cache)
    if not add("stage 3: module facts (1e-9), outputs and rule results equal Python on every step of A0-A5 (1,1)",
               p3, "6 traces"):
        return rep
    if not add("stage 4: entry identities: each (1,1) equals the approved preview, each cell its (1,1)",
               identity_problems(runs, doc), "28 runs"):
        return rep
    if not add("stage 5: v3 trades equal D015's with P&L; unchanged days equal v3 in every cell",
               reconciliation_problems(runs, baseline, doc), "7 labels x 4 cells"):
        return rep
    rep.update(score(runs, doc))
    rep["ok"] = True
    return rep


# ---------------------------------------------------------------- render and CLI

_fmt, _table = e15._fmt, e15._table


def render_preview(pv, preview_sha=None):
    out = ["# E018 preview (M008): entry identities only, no P&L read", ""]
    out += ["## Hard stops", ""] + ([f"- {s}" for s in pv["stops"]] or ["None."]) + [""]
    out += ["## Review flags", ""] + ([f"- {s}" for s in pv["flags"]] or ["None."]) + [""]
    if "ids" not in pv:
        return "\n".join(out) + "\n"
    c = pv["c6"]
    out += [f"C6 line: n18 = {c['n18']}, n3 = {c['n3']} (band {4 * c['n3'] / 5:.1f}..{6 * c['n3'] / 5:.1f})",
            f"Days with data: {len(pv['dates'])}, valid days: {pv['validDays']}", ""]
    out += ["## Entries by period", ""]
    out += _table(["Arm"] + list(PERIODS), [[a] + [pv["entries"][a][p] for p in PERIODS] for a in pv["entries"]])
    out += ["## Entries by hour (combined)", ""]
    hours = sorted({h for a in pv["entriesByHour"] for h in pv["entriesByHour"][a]["combined"]})
    out += _table(["Arm"] + hours, [[a] + [pv["entriesByHour"][a]["combined"].get(h, 0) for h in hours]
                                    for a in pv["entriesByHour"]])
    for name in PERIODS:
        out += [f"## Identity classes against v3: {name}", ""]
        out += _table(["Arm"] + list(CLASSES), [[a] + [pv["classes"][a][name][k] for k in CLASSES] for a in ARMS])
    out += ["## Dates each module decides (the arm without it differs from E018)", ""]
    out += _table(["Module (arm)", "Days", "Dates"], [[k, len(v), ", ".join(v) or "-"]
                                                      for k, v in pv["decidedBy"].items()])
    out += ["## Fact coverage at 10:00 (valid days)", ""]
    cols = ["available", "missing bar", "not yet available", "invalid emDay", "off grid", "not finite",
            "no 10:00 step"]
    out += _table(["Fact", "Days"] + cols, [[n, c["days"]] + [c[k] for k in cols]
                                            for n, c in pv["coverage"]["at10"].items()])
    out += ["## Fact coverage over the 10:00-12:00 steps (valid days)", ""]
    out += _table(["Fact"] + cols[:-1], [[n] + [c.get(k, 0) for k in cols[:-1]]
                                         for n, c in pv["coverage"]["window"].items()])
    a = pv["activations"]
    out += ["## Module activations, E018, 10:00-12:00 steps of valid days", "",
            f"Steps: {a['steps']}, days with a STRESSED step: {a['stressedDays']}", ""]
    out += _table(["Output", "Steps"], [[f"state {k}", v] for k, v in sorted(a["states"].items())]
                  + [[f"side {k}", v] for k, v in sorted(a["sides"].items())]
                  + [[f"risk HIGH, side {k}", v] for k, v in sorted(a["highBySide"].items())]
                  + [[f"first block: {k}", v] for k, v in sorted(a["blockedBy"].items())])
    out += [f"Candles skipped for a fractional-second label: {sum(pv['fractionalLabels'].values())}", ""]
    fp = pv["fingerprints"]
    out += ["## Input fingerprints", "", f"D015: {(fp.get('baseline') or {}).get('sha256')}",
            f"Candle files: {len(fp['candles'])}, last {max(fp['candles']) if fp['candles'] else '-'}",
            f"Repo files: {len(fp['repo']['files'])}, combined {fp['repo']['combined']}",
            f"All inputs combined: {fp['combined']}", ""]
    if preview_sha:
        out.append(f"Preview JSON SHA-256: {preview_sha}")
    return "\n".join(out) + "\n"


def _write_new(path, text):
    p = Path(path)
    if p.exists():
        raise FileExistsError(f"{p} exists: outputs are create-only")
    with open(p, "x", encoding="utf-8", newline="\n") as f:
        f.write(text)


def _read(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def render_result(rep):
    out = ["# E018 (M008) against v3: checks and exploration on 2026-04-01..11-24", "", "## Checks", ""]
    out += _table(["Check", "Result", "Detail"], [list(c) for c in rep["checks"]])
    out += [f"Engine commit: {rep.get('commit', '-')}", f"Checks: {'PASS' if rep['ok'] else 'FAIL'}", ""]
    if not rep["ok"]:
        out.append("A check failed: no P&L is read or shown.")
        return "\n".join(out) + "\n"
    g = rep["go"]
    out += [f"Combined verdict (A020 rules): **{rep['verdict']}**",
            f"Go / no-go for forward validation: **{'GO' if g['go'] else 'NO-GO'}** (conditions "
            + ", ".join(f"{k} {'yes' if v else 'no'}" for k, v in g["conditions"].items()) + ")",
            ""] + _table(["Period", "Observed mean d per valid day", "At least +8", "At least +12 (exploratory, not a gate)"],
                         [[k, _fmt(v["mean"]), v["bar8"], v["target12"]] for k, v in rep["plus12"].items()])
    dep = rep["dependence"]
    out += ["Dependence diagnostics (descriptive, A022): "
            + ("not computed (unresolved days or fewer than 10 days)" if dep is None else
               f"lag-1 r1 {_fmt(dep['acf'][0], 3)}, VR5 {_fmt(dep['varianceRatio5'], 3)}, days {dep['days']}"), ""]
    for name, p in rep["periods"].items():
        out += [f"# Period: {name} ({PERIODS[name][0]}..{PERIODS[name][1]}), {p['validDays']} valid days", ""]
        out += ["## Daily difference d = arm - v3 (base cell)", ""]
        out += _table(["Arm", "Days", "Unresolved", "Mean", "Median", "SD", "Changed days"],
                      [[a, s["n"], s["unresolved"], _fmt(s["mean"]), _fmt(s["median"]), _fmt(s["sd"]),
                        p["changedDays"][a]] for a, s in p["d"].items()])
        out += ["## Ablation: A0 - arm (base cell, descriptive)", ""]
        out += _table(["Arm", "Days", "Mean", "Median", "SD"],
                      [[a, s["n"], _fmt(s["mean"]), _fmt(s["median"]), _fmt(s["sd"])] for a, s in p["ablation"].items()])
        for c in CELL_NAMES:
            out += [f"## {name}, cell {c}" + (" (base)" if c == "1-1" else ""), ""]
            out += _table(["Run", "Trades", "Unresolved", "Net P&L", "Profit factor", "Win rate", "Expectancy",
                           "Max drawdown", "Max losing streak", "By side (trades / net)"],
                          [[k, x["trades"], x["unresolved"], _fmt(x["netPnl"]), _fmt(x["profitFactor"], 3),
                            _fmt(x["winRate"], 3), _fmt(x["expectancy"]), _fmt(x["maxDrawdown"]), x["maxLosingStreak"],
                            ", ".join(f"{s_} {n} / {_fmt(v_)}" for s_, (n, v_) in x["bySide"].items())]
                           for k, x in p["metrics"][c].items()])
            out += _table(["Arm", "Removed (days / sum)", "Added (days / sum)", "Replacement (days / sum)"],
                          [[a] + [f"{p['decomposition'][a][c][k]['days']} / {_fmt(p['decomposition'][a][c][k]['sum'])}"
                                  for k in ("removed", "added", "replacement")] for a in ARMS])
        hours = sorted({h for v in p["byHour"].values() for h in v})
        out += ["## Entries by hour (base cell: trades / net)", ""]
        out += _table(["Run"] + hours, [[k] + [f"{v[h][0]} / {_fmt(v[h][1])}" if h in v else "-" for h in hours]
                                         for k, v in p["byHour"].items()])
        out += [f"## Criteria, E018 against v3 ({'binding' if name == 'combined' else 'descriptive'})", ""]
        out += _table(["#", "Pass", "Detail"], [[k, e17._pass(c["pass"]), c["detail"]] for k, c in p["criteria"].items()])
        out += [f"Verdict ({name}): {p['verdict']}; E018's own entries on changed days, net: {_fmt(p['ownChangedNet'])}",
                ""]
    out += ["## v3's base-cell trades by E018's module outputs at v3's entry step (combined, descriptive)", ""]
    out += _table(["Module output", "Trades", "Net"], [[k, n, _fmt(v)] for k, (n, v) in rep["v3ByModules"].items()])
    return "\n".join(out) + "\n"


def _parse_runs(items):
    runs, paths = {}, {}
    for item in items:
        key, sep, path = item.partition("=")
        label, sep2, cell = key.partition(":")
        if not sep or not sep2 or label not in ("v3",) + ARMS or cell not in CELL_NAMES:
            raise ValueError(f"--run {item!r}: expected LABEL:CELL=PATH with LABEL v3 or A0..A5 and CELL one of "
                             + ", ".join(CELL_NAMES))
        if (label, cell) in runs:
            raise ValueError(f"--run {label}:{cell} given twice")
        runs[(label, cell)], paths[(label, cell)] = _read(path), path
    return runs, paths


def main(argv):
    p = argparse.ArgumentParser(prog="m008-modular-architecture.py", description=__doc__.split("\n")[0])
    p.add_argument("--preview", action="store_true")
    p.add_argument("--check-commit", action="store_true")
    p.add_argument("--baseline")
    p.add_argument("--raw-dir")
    p.add_argument("--preview-file")
    p.add_argument("--preview-sha")
    p.add_argument("--run", action="append", default=[], help="LABEL:CELL=PATH, 28 times")
    p.add_argument("--out", help="output prefix; PREFIX.json and PREFIX.md are created")
    try:
        a = p.parse_args(argv)
    except SystemExit as err:
        return 0 if err.code == 0 else 2
    try:
        if not (a.baseline and a.raw_dir):
            raise ValueError("--baseline and --raw-dir are required")
        if a.preview and a.check_commit:
            raise ValueError("choose one mode")
        if a.check_commit:
            if not (a.preview_file and a.preview_sha):
                raise ValueError("--check-commit needs --preview-file and --preview-sha")
            problems = check_commit(Path(a.preview_file), a.preview_sha, Path(a.baseline), a.raw_dir)
            print("\n".join(problems) if problems else "check-commit: PASS (clean HEAD equals the approved preview)")
            return 3 if problems else 0
        if not a.out:
            raise ValueError("--out is required")
        json_path, md_path = Path(a.out + ".json"), Path(a.out + ".md")
        for x in (json_path, md_path):
            if x.exists():
                raise FileExistsError(f"{x} exists: outputs are create-only")
        if a.preview:
            pv = preview(_read(a.baseline), a.raw_dir, Path(a.baseline))
            _write_new(json_path, json.dumps(pv, indent=1, sort_keys=True) + "\n")
            text = render_preview(pv, sha256(json_path))
            _write_new(md_path, text)
            print(text)
            return 3 if pv["stops"] else 0
        if not (a.preview_file and a.preview_sha):
            raise ValueError("full mode needs --preview-file and --preview-sha")
        runs, paths = _parse_runs(a.run)
        rep = full_mode(runs, _read(a.baseline), a.raw_dir, Path(a.preview_file), a.preview_sha, Path(a.baseline))
        rep["inputs"] = {"preview": {"path": a.preview_file, "sha256": a.preview_sha},
                         "runs": {f"{k[0]}:{k[1]}": {"path": str(v), "runId": runs[k].get("runId"), "sha256": sha256(v)}
                                  for k, v in sorted(paths.items())}}
        _write_new(json_path, json.dumps(rep, indent=1, sort_keys=True, default=list) + "\n")
        text = render_result(rep)
        _write_new(md_path, text)
        print(text)
        return 0 if rep["ok"] else 3
    except (OSError, ValueError, KeyError, TypeError) as err:
        print(f"error: {type(err).__name__}: {err}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
