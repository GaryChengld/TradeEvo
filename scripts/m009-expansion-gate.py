#!/usr/bin/env python3
"""M009 / E019: v3 plus the volatility-expansion gate, with the arms A1 (range only) and A2 (VIX change only).

--count (D2; outcome-free, before any run):
  - takes the D015 v3 trace rows whose decision is OPEN (the denominator, 111) and nothing else; no trade, exit,
    P&L or later-step field is read;
  - computes at each entry rangeEm from the raw candles (M008's ModularFacts, through m008's facts4_detail) and
    takes vixChange from the row's facts;
  - the gate truth per label (Kleene AND for E019); an entry is removed when its label's rule is TRUE;
  - "either fact missing" is a coverage flag, separate from the rule result: All(FALSE, UNKNOWN) is FALSE, so such
    an entry is kept, but it still counts against the limit of 11;
  - stops (exit code 3): a denominator other than 111, E019 removing fewer than 6 or more than 22 entries combined,
    more than 11 entries with either fact missing, a seal breach;
  - writes PREFIX.json and PREFIX.md (create-only) with SHA-256 fingerprints of every input (engine, build files,
    config/pricing-models.json, the 16 configs, the loaded scripts, D015 and the candle files read), and prints
    the JSON's SHA-256.

--check-commit (before the 16 runs, Task 6): a clean tree, the approved count SHA-256 (on the committed blob,
  git show <commit>:<count>, because autocrlf rewrites checkouts), and every fingerprinted file at HEAD, D015 and
  every candle file equal to the count's fingerprints. Exit code 0 or 3.

Full mode (after the runs; 16 --run LABEL:CELL=PATH with LABEL v3, E019, A1 or A2 and CELL 1-1, 0.6-0.6, 0.6-1.0,
  1.0-0.6; --commit the approved E019 implementation commit). Stages, each only if the previous one passed (no P&L
  field is read before stage 5):
  1. binding: the approved count without stops; the 16 runs from that one clean commit, COMPLETED, the span, the
     class, the price scenario, the strategy equal to its config; dataHash, dataFiles, closed and missing dates and
     pricingHash equal to D015's; the repo files at the commit and in the scoring tree, D015 and the candles equal
     to the count's fingerprints; the seal;
  2. v3 (1,1) step parity with D015;
  3. each gated label's (1,1) trace: rangeEm (1e-9) and the gate rule equal Python on every step; v3's steps up to
     the gated step, the gated step v3's OPEN turned into NO_TRADE / EXPANSION_GATE, then no OPEN;
  4. identities: v3 is D015's, each label keeps exactly v3's trades less the count's removals, each cell its (1,1);
  5. day by day in all four cells: E - v3 is exactly 0 on a kept day (the kept trade is v3's) and exactly minus
     v3's day P&L on a removed day; an unresolved trade makes a day unverifiable and stops the scoring;
  6. scoring: d per period, the removed trades with their net in each cell, C1-C8 (A020) and the D3 screen.
  Writes PREFIX.json and PREFIX.md (create-only).

Design: strategies/odte-spx-credit-spread/research/M009-market-behaviour-thesis.md; plan
docs/superpowers/plans/2026-12-03-m009-e019-expansion-gate.md.
Exit codes: 0 = done, 3 = a stop or a failed check, 2 = usage or IO error.
"""

import argparse
import importlib.util
import json
import math
import sys
import types
from decimal import Decimal
from pathlib import Path


def _load(name, filename):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(filename))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


m8 = _load("m008_modular_architecture", "m008-modular-architecture.py")
e17, e15, d10 = m8.e17, m8.e15, m8.d10

REPO = m8.REPO
SCRIPTS = Path(__file__).resolve().parent
SPAN = m8.SPAN
PERIODS = m8.PERIODS
in_period = m8.in_period

LABELS = ("v3", "E019", "A1", "A2")
GATED = ("E019", "A1", "A2")
KAPPA = Decimal("1.6")
ZERO = Decimal(0)
GATE_RULE = "expansion-gate"
GATE_ACTION = "EXPANSION_BLOCK"
DENOMINATOR = 111
BAND = (6, 22)
MISSING_MAX = 11
PRICING_FILE = "config/pricing-models.json"

_S = "strategies/odte-spx-credit-spread/"
_E019 = _S + "experiments/E019/"
CELL_NAMES = m8.CELL_NAMES
CELL_TUPLES = m8.CELL_TUPLES
_CELL_TAGS = m8._CELL_TAGS


def _config_path(label, cell):
    if label == "v3":
        return _S + ("odte-spx-credit-spread.json" if cell == "1-1" else f"experiments/E004/{_CELL_TAGS[cell]}.json")
    stem = "v19" if label == "E019" else f"v19-{label}"
    if cell == "1-1":
        return _E019 + ("odte-spx-credit-spread-v19.json" if label == "E019" else f"{stem}.json")
    return _E019 + f"{stem}-{_CELL_TAGS[cell]}.json"


CONFIG_FILES = {(label, cell): _config_path(label, cell) for label in LABELS for cell in CELL_NAMES}
CONFIG_PATHS = sorted(set(CONFIG_FILES.values()))
STRATEGY_CLASS = {"v3": "com.tradeevo.strategies.odtespx.OdteSpxCreditSpreadStrategy",
                  **{lab: "com.tradeevo.strategies.odtespx.ExpansionGateOdteStrategy" for lab in GATED}}


# ---------------------------------------------------------------- the gate

def gate_truth(facts, label):
    """The gate rule's three-valued result for a label: A1 rangeEm >= 1.6, A2 vixChange > 0, E019 both (Kleene)."""
    r = m8.truth(facts, "rangeEm", ">=", KAPPA)
    v = m8.truth(facts, "vixChange", ">", ZERO)
    if label == "A1":
        return r
    if label == "A2":
        return v
    if label != "E019":
        raise ValueError(f"no gate for {label}")
    if "FALSE" in (r, v):
        return "FALSE"
    if "UNKNOWN" in (r, v):
        return "UNKNOWN"
    return "TRUE"


# ---------------------------------------------------------------- count (D2)

def v3_entries(baseline):
    """D015's trace rows whose decision is OPEN, by date and time. Any date outside the span is refused before a
    candle file is opened."""
    trace = baseline["details"]["trace"] or []
    outside = sorted({r.get("date") for r in trace if not in_period(r.get("date"), SPAN)}
                     | {d for d in baseline.get("dataDates") or [] if not in_period(d, SPAN)}, key=str)
    if outside:
        raise d10.ReadGuardError(f"dates outside {SPAN[0]}..{SPAN[1]} in the baseline: {outside[:5]}: "
                                 "the data after the span stays sealed")
    return sorted((r for r in trace if r.get("decision") == "OPEN"), key=lambda r: (r["date"], r["time"]))


def entry_facts(row, index):
    """{"rangeEm", "vixChange"} at a v3 entry: rangeEm from the candles, vixChange from the row; None when absent
    or not a finite number."""
    f = row.get("facts") or {}
    facts, _ = m8.facts4_detail(index, e17.sec(row["time"]), f.get("emDay"))
    vc = f.get("vixChange")
    return {"rangeEm": facts.get("rangeEm"), "vixChange": vc if m8._decimal(vc) is not None else None}


def count_stops(n_entries, n_removed, n_missing):
    out = []
    if n_entries != DENOMINATOR:
        out.append(f"denominator: {n_entries} v3 OPEN steps, D015 has {DENOMINATOR}")
    if not BAND[0] <= n_removed <= BAND[1]:
        out.append(f"band: E019 removes {n_removed} entries combined, outside {BAND[0]}-{BAND[1]}")
    if n_missing > MISSING_MAX:
        out.append(f"coverage: {n_missing} entries with either fact missing, more than {MISSING_MAX}")
    return out


def _by_period(entries, pred):
    return {p: [e for e in entries if pred(e) and in_period(e["date"], period)] for p, period in PERIODS.items()}


def count(baseline, raw_dir, baseline_path=None):
    rows = v3_entries(baseline)
    index, entries = {}, []
    for r in rows:
        d = r["date"]
        if d not in index:
            index[d] = m8.load_ohlc(raw_dir, d)
        f = entry_facts(r, index[d])
        entries.append({"date": d, "time": r["time"], "side": r.get("side"), "rangeEm": f["rangeEm"],
                        "vixChange": f["vixChange"], "missing": f["rangeEm"] is None or f["vixChange"] is None,
                        "rule": {lab: gate_truth(f, lab) for lab in GATED}})
    removed = {lab: _by_period(entries, lambda e, lab=lab: e["rule"][lab] == "TRUE") for lab in GATED}
    missing = _by_period(entries, lambda e: e["missing"])
    stops = count_stops(len(entries), len(removed["E019"]["combined"]), len(missing["combined"]))
    dup = sorted({e["date"] for e in entries if sum(1 for x in entries if x["date"] == e["date"]) > 1})
    if dup:
        stops.append(f"more than one v3 OPEN on {dup[:5]}: removed entries would not be removed days")
    if any(not in_period(d, SPAN) for d in m8.READ_DATES):
        stops.append("seal: a candle file outside the span was read")
    return {"denominator": len(entries), "entries": entries, "removed": removed, "missing": missing,
            "counts": {**{lab: {p: len(v) for p, v in removed[lab].items()} for lab in GATED},
                       "missing": {p: len(v) for p, v in missing.items()}},
            "stops": stops, "fingerprints": fingerprints(sorted(index), baseline_path)}


# ---------------------------------------------------------------- fingerprints

def loaded_scripts():
    """This script and every script it loads through _load, transitively."""
    files = {Path(__file__).resolve()}
    seen, todo = set(), [v for v in globals().values() if isinstance(v, types.ModuleType)]
    while todo:
        mod = todo.pop()
        f = getattr(mod, "__file__", None)
        if id(mod) in seen or not f or Path(f).resolve().parent != SCRIPTS:
            continue
        seen.add(id(mod))
        files.add(Path(f).resolve())
        todo += [v for v in vars(mod).values() if isinstance(v, types.ModuleType)]
    return sorted(files)


def repo_paths():
    """Repo-relative paths of the engine and build files, the pricing models, the 16 configs and the scripts."""
    out = set(m8.BUILD_FILES) | set(CONFIG_PATHS) | {PRICING_FILE}
    for d in m8.ENGINE_DIRS:
        out |= {p.relative_to(REPO).as_posix() for p in (REPO / d).rglob("*") if p.is_file()}
    out |= {Path(f).relative_to(REPO).as_posix() for f in loaded_scripts()}
    return sorted(out)


def fingerprints(dates, baseline_path=None):
    repo = m8.file_fingerprints({p: REPO / p for p in repo_paths()})
    out = {"repo": repo, "candles": {d: m8.CANDLE_SHA[d] for d in dates}}
    if baseline_path is not None:
        out["baseline"] = {"path": str(baseline_path), "sha256": m8.sha256(baseline_path)}
    out["combined"] = m8.sha256_bytes(json.dumps([repo["combined"], out["candles"],
                                                  (out.get("baseline") or {}).get("sha256")]).encode("utf-8"))
    return out


# ---------------------------------------------------------------- check-commit and stage 1

def binding_problems(doc, commit, reader, baseline_path, raw_dir):
    """Every fingerprinted repo file at the commit, D015 and every candle file equal the count's fingerprints."""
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
        elif m8._norm_sha(data) != sha:
            out.append(f"{path} at {commit} differs from the count")
    if m8.sha256(baseline_path) != (fp.get("baseline") or {}).get("sha256"):
        out.append("the D015 baseline differs from the count")
    for date, sha in sorted(fp["candles"].items()):
        if not in_period(date, SPAN):
            out.append(f"seal: the count lists a candle file dated {date}")
            continue
        if m8.sha256(Path(raw_dir, f"{date}.json")) != sha:
            out.append(f"candle file {date} differs from the count")
    return out


def check_commit(count_path, approved_sha, baseline_path, raw_dir, reader=m8.git_show, status=m8.git_status):
    """Before the 16 runs: a clean tree, the approved count, and HEAD, D015 and the candles as fingerprinted.
    count_path is the committed blob (git show <commit>:<count>), not a checkout (autocrlf, A023)."""
    out = []
    if status().strip():
        out.append("the working tree is not clean")
    actual = m8.sha256(count_path)
    if actual != approved_sha:
        return out + [f"count file SHA-256 {actual} is not the approved {approved_sha}"]
    doc = m8._read(count_path)
    if doc.get("stops"):
        out.append("the count has stops")
    return out + binding_problems(doc, "HEAD", reader, baseline_path, raw_dir)


def _pricing_hash(manifest):
    return (manifest.get("assumptions") or {}).get("pricingHash")


def run_problems(runs, baseline, doc, commit):
    want = {(label, cell) for label in LABELS for cell in CELL_NAMES}
    if set(runs) != want:
        return [f"expected the 16 runs, missing {sorted(want - set(runs))[:5]}, extra {sorted(set(runs) - want)[:5]}"]
    out = []
    bm = baseline["manifest"]
    commits = {r["manifest"].get("engineCommit") for r in runs.values()}
    if commits != {commit}:
        out.append(f"the runs name engine commit(s) {sorted(map(str, commits))}, not the approved {commit}")
    if _pricing_hash(bm) is None:
        out.append("D015 has no pricingHash")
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
        if tuple(m8.e17v._scenario(r)) != CELL_TUPLES[cell]:
            out.append(f"{where}: price scenario {m8.e17v._scenario(r)}")
        path = CONFIG_FILES[(label, cell)]
        raw = (REPO / path).read_bytes()
        if m8._norm_sha(raw) != files.get(path):
            out.append(f"{where}: {path} differs from the count")
        if e15.json_norm(r.get("strategy")) != json.loads(raw.decode("utf-8")):
            out.append(f"{where}: the run's strategy differs from {path}")
        if r.get("dataDates") != baseline.get("dataDates"):
            out.append(f"{where}: dataDates differ from D015's")
        for k in ("dataFiles", "dataHash", "closedDates", "missingDates"):
            if mf.get(k) != bm.get(k):
                out.append(f"{where}: {k} differ from D015's")
        if _pricing_hash(mf) != _pricing_hash(bm):
            out.append(f"{where}: pricingHash {_pricing_hash(mf)} differs from D015's {_pricing_hash(bm)}")
        if [t for t in r["details"]["trades"] if not in_period(t.get("date"), SPAN)]:
            out.append(f"{where}: a trade outside the span")
        if [x for x in r["details"].get("trace") or [] if not in_period(x.get("date"), SPAN)]:
            out.append(f"{where}: a trace step outside the span")
        out += m8.m6.seal_problems(r)
        if cell == "1-1" and not r["details"].get("trace"):
            out.append(f"{where}: no trace")
    return out


# ---------------------------------------------------------------- stages 3-5

REASON_GATE = "EXPANSION_GATE"
GATED_FIELDS = ("decision", "reason", "side", "candidate", "warnings")


def strip_added(value):
    """A deep copy without the two entries E019 adds: the fact rangeEm and the gate rule's result."""
    if isinstance(value, dict):
        return {k: strip_added(v) for k, v in value.items() if k not in ("rangeEm", GATE_RULE)}
    if isinstance(value, list):
        return [strip_added(v) for v in value]
    return value


def _diff_fields(a, b, skip=()):
    a, b = strip_added(a), strip_added(b)
    return sorted(f for f in set(a) | set(b) if f not in skip and a.get(f) != b.get(f))


def _by_day(trace):
    out = {}
    for r in trace:
        out.setdefault(r["date"], []).append(r)
    return {d: sorted(rows, key=lambda r: r["time"]) for d, rows in out.items()}


def gate_parity_problems(run, label, v3_run, raw_dir, cache):
    """Stage 3 on one gated label's (1,1) trace against v3's (1,1) trace (spec section 4, the remove-only rule)."""
    out, dup = [], []
    trace = run["details"].get("trace") or []
    m8.e17._keyed(trace, f"{label} (1,1) trace", dup)
    out += dup
    for r in trace:
        k = (r["date"], r["time"])
        if r["date"] not in cache:
            cache[r["date"]] = m8.load_ohlc(raw_dir, r["date"])
        facts = r.get("facts") or {}
        py = m8.facts4_detail(cache[r["date"]], e17.sec(r["time"]), facts.get("emDay"))[0].get("rangeEm")
        java = facts.get("rangeEm")
        if (java is None) != (py is None) or (py is not None and abs(java - py) > m8.TOL):
            out.append(f"{label} {k}: rangeEm Java {java}, Python {py}")
        got = (r.get("ruleResults") or {}).get(GATE_RULE)
        want = gate_truth(facts, label)
        if got != want:
            out.append(f"{label} {k}: gate rule {got}, expected {want}")
        if r.get("decision") == "OPEN" and got == "TRUE":
            out.append(f"{label} {k}: an OPEN with the gate TRUE")
    mine, base = _by_day(trace), _by_day(v3_run["details"].get("trace") or [])
    for d in sorted(set(mine) | set(base)):
        e_rows, v_rows = mine.get(d, []), base.get(d, [])
        gated = [r for r in e_rows if r.get("reason") == REASON_GATE]
        if len(gated) > 1:
            out.append(f"{label} {d}: {len(gated)} gated steps")
            continue
        cut = gated[0]["time"] if gated else None
        e_before = [r for r in e_rows if cut is None or r["time"] < cut]
        v_before = [r for r in v_rows if cut is None or r["time"] < cut]
        if [r["time"] for r in e_before] != [r["time"] for r in v_before]:
            out.append(f"{label} {d}: the steps before the gate differ from v3's")
            continue
        for a, b in zip(e_before, v_before):
            diff = _diff_fields(a, b)
            if diff:
                out.append(f"{label} {d} {a['time']}: differs from v3 in {diff[:5]}")
        if cut is None:
            continue
        g = gated[0]
        v = next((r for r in v_rows if r["time"] == cut), None)
        if v is None or v.get("decision") != "OPEN":
            out.append(f"{label} {d} {cut}: the gated step is not a v3 OPEN")
        else:
            diff = _diff_fields(g, v, GATED_FIELDS)
            if diff:
                out.append(f"{label} {d} {cut}: the gated step differs from v3's OPEN in {diff[:5]}")
        if (g.get("decision"), g.get("side"), g.get("candidate"), g.get("warnings")) != ("NO_TRADE", None, None, []):
            out.append(f"{label} {d} {cut}: the gated step is not a bare NO_TRADE")
        if any(r.get("decision") == "OPEN" for r in e_rows if r["time"] > cut):
            out.append(f"{label} {d}: an OPEN after the gated step")
    return out


def removed_days(doc, label):
    return {e["date"] for e in doc["removed"][label]["combined"]}


def identity_problems(runs, baseline, doc):
    """Stage 4, identity fields only: v3 (1,1) is D015's; each gated label keeps exactly v3's other trades; each
    cell has its (1,1) identities."""
    out, got = [], {}
    for key, r in sorted(runs.items()):
        try:
            got[key] = e15.identities(r["details"]["trades"])
        except e15.DuplicateDateError as err:
            out.append(f"{key[0]} {key[1]}: {err}")
    try:
        base = e15.identities([t for t in baseline["details"]["trades"] if in_period(t["date"], SPAN)])
    except e15.DuplicateDateError as err:
        out.append(f"D015: {err}")
    if out:
        return out
    v3 = got[("v3", "1-1")]
    out += e15.compare_identities(base, v3, "v3 (1,1) against D015")
    for label in GATED:
        gone = removed_days(doc, label)
        if gone - set(v3):
            out.append(f"{label}: the count removes days without a v3 trade: {sorted(gone - set(v3))[:5]}")
        want = {d: v for d, v in v3.items() if d not in gone}
        out += e15.compare_identities(want, got[(label, "1-1")], f"{label} (1,1) against v3 less the count")
    for label in LABELS:
        for cell in CELL_NAMES[1:]:
            out += e15.compare_identities(got[(label, "1-1")], got[(label, cell)], f"{label} {cell}")
    return out


def reconciliation_problems(runs, baseline, doc):
    """Stage 5, in all four cells and day by day: E - v3 is exactly 0 on a kept day (and the kept trade is v3's)
    and exactly minus v3's day P&L on a removed day. An unresolved trade makes the day unverifiable: a problem."""
    out = []
    base = sorted((m8.e17v.pnl_key(t) for t in baseline["details"]["trades"] if in_period(t["date"], SPAN)), key=str)
    v3 = sorted((m8.e17v.pnl_key(t) for t in runs[("v3", "1-1")]["details"]["trades"]), key=str)
    if base != v3:
        out.append("v3 (1,1) trades differ from D015's, P&L included")
    for cell in CELL_NAMES:
        v = runs[("v3", cell)]
        vt = {t["date"]: t for t in v["details"]["trades"]}
        for label in GATED:
            e = runs[(label, cell)]
            et = {t["date"]: t for t in e["details"]["trades"]}
            gone = removed_days(doc, label)
            for d in m8.valid_days(v, e):
                where = f"{label} {cell} {d}"
                pv, pe = e15.day_pnl(v["details"]["trades"], d), e15.day_pnl(e["details"]["trades"], d)
                if pv is None or pe is None:
                    out.append(f"{where}: an unresolved trade, the day's difference cannot be verified")
                    continue
                diff = pe - pv
                if d in gone:
                    if d in et or diff != -pv:
                        out.append(f"{where}: removed day, E - v3 = {diff!r}, expected {-pv!r}")
                elif diff != 0:
                    out.append(f"{where}: kept day, E - v3 = {diff!r}, expected 0")
                elif (d in vt) != (d in et) or (d in vt and _diff_fields(vt[d], et[d])):
                    out.append(f"{where}: the kept trade differs from v3's in "
                               f"{_diff_fields(vt.get(d) or {}, et.get(d) or {})[:5]}")
    return out


# ---------------------------------------------------------------- scoring (stage 6)

SCREEN_PERIODS = ("development", "reference")


def screen(removed, c6, c8):
    """D3 screen, base cell. removed: {period: (number of v3 trades E019 removes, their net)}. A period with no
    removal gives no screen evidence, and its net <= 0 is not counted as support."""
    per = {}
    for p in SCREEN_PERIODS:
        n, net = removed[p]
        per[p] = {"removed": n, "net": net, "evidence": n > 0, "ok": n > 0 and net is not None and net <= 0}
    return {"pass": all(v["ok"] for v in per.values()) and c6 is True and c8 is True, "periods": per,
            "c6": c6, "c8": c8}


def _criteria(v_cells, e_cells, changed):
    """m008's C1-C8 (A020) for E019 against v3, with its labels renamed."""
    cr = m8.criteria(v_cells, e_cells, changed)
    for c in cr["metrics"].values():
        c["E019"] = c.pop("E018")
    for v in cr["criteria"].values():
        v["detail"] = v["detail"].replace("E018", "E019")
    return cr


def _removed_trades(v_cells, days):
    rows = []
    for d in days:
        t = next(x for x in v_cells["1-1"] if x["date"] == d)
        net = {c: next((x["netPnl"] for x in v_cells[c] if x["date"] == d), None) for c in CELL_NAMES}
        rows.append({"date": d, "entryTime": t["entryTime"], "side": t["side"], "shortStrike": t["shortStrike"],
                     "longStrike": t["longStrike"], "net": net})
    return rows


def score(runs, doc):
    tr = {k: r["details"]["trades"] for k, r in runs.items()}
    days_all = m8.valid_days(runs[("v3", "1-1")], runs[("E019", "1-1")])
    periods = {}
    for name, period in PERIODS.items():
        vd = [d for d in days_all if in_period(d, period)]
        v_cells = {c: m8._in(tr[("v3", c)], period) for c in CELL_NAMES}
        rep = {"validDays": len(vd),
               "d": {lab: m8.stats(m8.daily_d(v_cells["1-1"], m8._in(tr[(lab, "1-1")], period), vd))
                     for lab in GATED},
               "metrics": {c: {lab: e15.metrics(m8._in(tr[(lab, c)], period)) for lab in LABELS}
                           for c in CELL_NAMES},
               "removed": {}}
        for lab in GATED:
            days = sorted(d for d in removed_days(doc, lab) if in_period(d, period))
            trades = _removed_trades(v_cells, days)
            rep["removed"][lab] = {"days": days, "trades": trades,
                                   "net": {c: math.fsum(t["net"][c] for t in trades) for c in CELL_NAMES}}
        cr = _criteria(v_cells, {c: m8._in(tr[("E019", c)], period) for c in CELL_NAMES},
                       rep["removed"]["E019"]["days"])
        rep["criteria"], rep["verdict"] = cr["criteria"], cr["verdict"]
        rep["better"], rep["worse"] = cr["better"], cr["worse"]
        periods[name] = rep
    crit = periods["combined"]["criteria"]
    sc = screen({p: (len(periods[p]["removed"]["E019"]["days"]), periods[p]["removed"]["E019"]["net"]["1-1"])
                 for p in SCREEN_PERIODS}, crit[6]["pass"], crit[8]["pass"])
    return {"periods": periods, "screen": sc}


def full_mode(runs, baseline, raw_dir, count_path, approved_sha, baseline_path, commit, reader=m8.git_show,
              local=m8.working_tree):
    """Stages 1-6 (plan Task 4). No P&L field is read before stage 5; any problem stops before the next stage."""
    rep = {"checks": [], "ok": False, "commit": commit}

    def add(name, problems, detail):
        rep["checks"].append(m8.check(name, problems, detail))
        return not problems

    actual = m8.sha256(count_path)
    if not add("stage 1: the count file is the approved one",
               [] if actual == approved_sha else [f"count SHA-256 {actual} is not the approved {approved_sha}"],
               "SHA-256 matches"):
        return rep
    doc = m8._read(count_path)
    if not add("stage 1: the approved count has no stop", [f"stop: {s}" for s in doc.get("stops") or []], "none"):
        return rep
    if not add(f"stage 1: the 16 runs (engine commit {commit}, clean, configs, span, data and pricing hashes, seal)",
               run_problems(runs, baseline, doc, commit), "16 runs"):
        return rep
    if not add(f"stage 1: engine, build, pricing models, configs and scripts at {commit}, D015 and the candle files "
               "equal the count's fingerprints", binding_problems(doc, commit, reader, baseline_path, raw_dir),
               f"{len(doc['fingerprints']['repo']['files'])} files, {len(doc['fingerprints']['candles'])} candle files"):
        return rep
    local_problems = [p for p in binding_problems(doc, "the working tree", local, baseline_path, raw_dir)
                      if " at the working tree " in p or " missing at the working tree" in p or "file list" in p]
    if not add("stage 1: the working tree that scores (scripts, configs, engine) equals the count's fingerprints",
               local_problems, "the scoring code is the counted code"):
        return rep
    if not add("stage 2: v3 (1,1) step parity with D015 (every field and fact; the momentum facts against the "
               "candles)", m8.v3_parity_problems(runs[("v3", "1-1")], baseline, raw_dir),
               f"{len(baseline['details']['trace'])} steps"):
        return rep
    cache, p3 = {}, []
    for lab in GATED:
        p3 += gate_parity_problems(runs[(lab, "1-1")], lab, runs[("v3", "1-1")], raw_dir, cache)
    if not add("stage 3: rangeEm (1e-9) and the gate rule equal Python on every step; v3's trace up to the gated "
               "step, then no OPEN", p3, "3 traces"):
        return rep
    if not add("stage 4: identities: v3 is D015's, each label keeps exactly v3's other trades, each cell its (1,1)",
               identity_problems(runs, baseline, doc), "16 runs"):
        return rep
    if not add("stage 5: v3 trades equal D015's with P&L; E - v3 is 0 on kept days and minus v3's P&L on removed "
               "days, day by day in all four cells", reconciliation_problems(runs, baseline, doc),
               "3 labels x 4 cells"):
        return rep
    rep.update(score(runs, doc))
    rep["ok"] = True
    return rep


# ---------------------------------------------------------------- render and CLI

_table = e15._table
_fmt = e15._fmt


def _num(v):
    """The exact value (repr): a value next to the 1.6 boundary must not be shown rounded onto it."""
    return "missing" if v is None else repr(v)


def _entry_rows(entries):
    return [[e["date"], e["time"], e["side"], _num(e["rangeEm"]), _num(e["vixChange"])] + [e["rule"][lab]
                                                                                        for lab in GATED]
            for e in entries]


def render_count(doc, sha=None):
    head = ["Date", "Time", "Side", "rangeEm", "vixChange"] + [f"{lab} rule" for lab in GATED]
    out = ["# E019 count (M009, D2): the v3 entries the gate removes; no P&L read", ""]
    if sha:
        out += [f"Count JSON SHA-256: `{sha}`", ""]
    out += ["## Stops", ""] + ([f"- {s}" for s in doc["stops"]] or ["None."]) + [""]
    out += [f"Denominator: {doc['denominator']} v3 OPEN steps (D015: {DENOMINATOR}). E019 must remove "
            f"{BAND[0]}-{BAND[1]} entries combined; at most {MISSING_MAX} entries may have either fact missing. "
            "Development and reference have no band; A1 and A2 are descriptive.", ""]
    out += ["## Counts", ""]
    c = doc["counts"]
    out += _table(["", *PERIODS], [[f"{lab} removes", *(c[lab][p] for p in PERIODS)] for lab in GATED]
                  + [["either fact missing", *(c["missing"][p] for p in PERIODS)]])
    for lab in GATED:
        out += [f"## Entries {lab} removes (combined)" + ("" if lab == "E019" else ", descriptive"), ""]
        out += _table(head, _entry_rows(doc["removed"][lab]["combined"])) if doc["removed"][lab]["combined"] \
            else ["None.", ""]
    out += ["## Entries with either fact missing (combined)", "",
            "Kept unless the rule is TRUE; the rule result is shown separately (All(FALSE, UNKNOWN) is FALSE).", ""]
    out += _table(head, _entry_rows(doc["missing"]["combined"])) if doc["missing"]["combined"] else ["None.", ""]
    fp = doc["fingerprints"]
    out += ["## Fingerprints", "",
            f"- repo files: {len(fp['repo']['files'])} (combined `{fp['repo']['combined']}`), including "
            f"`{PRICING_FILE}`",
            f"- candle files: {len(fp['candles'])}",
            f"- baseline: {(fp.get('baseline') or {}).get('path')} `{(fp.get('baseline') or {}).get('sha256')}`",
            f"- combined: `{fp['combined']}`", ""]
    return "\n".join(out) + "\n"


def render_result(rep):
    out = ["# E019 (M009) against v3: checks, screen and exploration on 2026-04-01..11-24", "", "## Checks", ""]
    out += _table(["Check", "Result", "Detail"], [list(c) for c in rep["checks"]])
    out += [f"Engine commit: {rep.get('commit', '-')}", f"Checks: {'PASS' if rep['ok'] else 'FAIL'}", ""]
    if not rep["ok"]:
        out.append("A check failed: no P&L is read or shown.")
        return "\n".join(out) + "\n"
    sc = rep["screen"]
    out += ["## Screen (D3, base cell)", "",
            f"Screen: **{'PASS' if sc['pass'] else 'FAIL'}** (removed v3 trades net <= 0 in each period, with "
            f"evidence; C6 {e17._pass(sc['c6'])} and C8 {e17._pass(sc['c8'])} combined). The freeze decision (D4) "
            "is the user's.", ""]
    out += _table(["Period", "Removed v3 trades", "Their net (1,1)", "Net <= 0", "Evidence"],
                  [[p, v["removed"], _fmt(v["net"]), "yes" if v["ok"] else "no",
                    "yes" if v["evidence"] else "no screen evidence"] for p, v in sc["periods"].items()])
    for name, p in rep["periods"].items():
        out += [f"# Period: {name} ({PERIODS[name][0]}..{PERIODS[name][1]}), {p['validDays']} valid days", ""]
        out += ["## Daily difference d = label - v3 (base cell)", ""]
        out += _table(["Label", "Days", "Unresolved", "Mean", "Median", "SD", "Removed days"],
                      [[lab, s["n"], s["unresolved"], _fmt(s["mean"]), _fmt(s["median"]), _fmt(s["sd"]),
                        len(p["removed"][lab]["days"])] for lab, s in p["d"].items()])
        for lab in GATED:
            r = p["removed"][lab]
            out += [f"## v3 trades {lab} removes" + ("" if lab == "E019" else " (descriptive)"), ""]
            out += _table(["Date", "Entry", "Side", "Strikes"] + [f"Net {c}" for c in CELL_NAMES],
                          [[t["date"], t["entryTime"], t["side"], f"{t['shortStrike']}/{t['longStrike']}"]
                           + [_fmt(t["net"][c]) for c in CELL_NAMES] for t in r["trades"]]
                          + [["Total", "", "", ""] + [_fmt(r["net"][c]) for c in CELL_NAMES]])
        for c in CELL_NAMES:
            out += [f"## {name}, cell {c}" + (" (base)" if c == "1-1" else ""), ""]
            out += _table(["Run", "Trades", "Unresolved", "Net P&L", "Profit factor", "Win rate", "Expectancy",
                           "Max drawdown", "Max losing streak"],
                          [[k, x["trades"], x["unresolved"], _fmt(x["netPnl"]), _fmt(x["profitFactor"], 3),
                            _fmt(x["winRate"], 3), _fmt(x["expectancy"]), _fmt(x["maxDrawdown"]), x["maxLosingStreak"]]
                           for k, x in p["metrics"][c].items()])
        out += [f"## Criteria, E019 against v3 ({'C6 and C8 enter the screen' if name == 'combined' else 'descriptive'})",
                ""]
        out += _table(["#", "Pass", "Detail"], [[k, e17._pass(c["pass"]), c["detail"]] for k, c in p["criteria"].items()])
        out += [f"A020 verdict ({name}, descriptive): {p['verdict']}", ""]
    return "\n".join(out) + "\n"


def _parse_runs(items):
    runs, paths = {}, {}
    for item in items:
        key, sep, path = item.partition("=")
        label, sep2, cell = key.partition(":")
        if not sep or not sep2 or label not in LABELS or cell not in CELL_NAMES:
            raise ValueError(f"--run {item!r}: expected LABEL:CELL=PATH with LABEL one of {', '.join(LABELS)} and "
                             f"CELL one of {', '.join(CELL_NAMES)}")
        if (label, cell) in runs:
            raise ValueError(f"--run {label}:{cell} given twice")
        runs[(label, cell)], paths[(label, cell)] = m8._read(path), path
    return runs, paths


def main(argv):
    p = argparse.ArgumentParser(prog="m009-expansion-gate.py", description=__doc__.split("\n")[0])
    p.add_argument("--count", action="store_true")
    p.add_argument("--check-commit", action="store_true")
    p.add_argument("--baseline")
    p.add_argument("--raw-dir")
    p.add_argument("--count-file", help="the committed count blob (git show <commit>:<count>)")
    p.add_argument("--count-sha")
    p.add_argument("--commit", help="the approved E019 implementation commit (full mode)")
    p.add_argument("--run", action="append", default=[], help="LABEL:CELL=PATH, 16 times")
    p.add_argument("--out", help="output prefix; PREFIX.json and PREFIX.md are created")
    try:
        a = p.parse_args(argv)
    except SystemExit as err:
        return 0 if err.code == 0 else 2
    try:
        if not (a.baseline and a.raw_dir):
            raise ValueError("--baseline and --raw-dir are required")
        if a.count and a.check_commit:
            raise ValueError("choose one mode")
        if a.check_commit:
            if not (a.count_file and a.count_sha):
                raise ValueError("--check-commit needs --count-file and --count-sha")
            problems = check_commit(Path(a.count_file), a.count_sha, Path(a.baseline), a.raw_dir)
            print("\n".join(problems) if problems else "check-commit: PASS (clean HEAD equals the approved count)")
            return 3 if problems else 0
        if not a.out:
            raise ValueError("--out is required")
        json_path, md_path = Path(a.out + ".json"), Path(a.out + ".md")
        for x in (json_path, md_path):
            if x.exists():
                raise FileExistsError(f"{x} exists: outputs are create-only")
        if a.count:
            try:
                doc = count(m8._read(a.baseline), a.raw_dir, Path(a.baseline))
            except d10.ReadGuardError as err:
                print(f"seal: {err}", file=sys.stderr)
                return 3
            m8._write_new(json_path, json.dumps(doc, indent=1, sort_keys=True) + "\n")
            sha = m8.sha256(json_path)
            text = render_count(doc, sha)
            m8._write_new(md_path, text)
            print(text)
            print(f"count JSON SHA-256: {sha}")
            return 3 if doc["stops"] else 0
        if not (a.count_file and a.count_sha and a.commit):
            raise ValueError("full mode needs --count-file, --count-sha and --commit")
        runs, paths = _parse_runs(a.run)
        rep = full_mode(runs, m8._read(a.baseline), a.raw_dir, Path(a.count_file), a.count_sha, Path(a.baseline),
                        a.commit)
        rep["inputs"] = {"count": {"path": a.count_file, "sha256": a.count_sha},
                         "runs": {f"{k[0]}:{k[1]}": {"path": str(v), "runId": runs[k].get("runId"),
                                                     "sha256": m8.sha256(v)} for k, v in sorted(paths.items())}}
        m8._write_new(json_path, json.dumps(rep, indent=1, sort_keys=True, default=list) + "\n")
        text = render_result(rep)
        m8._write_new(md_path, text)
        print(text)
        return 0 if rep["ok"] else 3
    except (OSError, ValueError, KeyError, TypeError) as err:
        print(f"error: {type(err).__name__}: {err}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
