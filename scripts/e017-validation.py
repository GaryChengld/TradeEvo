#!/usr/bin/env python3
"""M005 / E017 validation on the reference period (design: research/M005-E017-validation.md, approved 2026-12-03).

Two modes, both over the frozen span 2026-04-01..11-24 (data after 11-24 stays sealed; the candle guard refuses it):

--preview-reference: stages 1-4, no P&L field is read.
  1. runs: 8 new runs complete, span exact, dataDates and closed/missing dates equal D015's, clean single commit,
     engine/build/configs frozen since 5413f53 (git diff), equal hashes, configs, one trade per date;
  2. development reproduction, layer 1: entry identities of the new runs on development dates equal the 8 scored
     development runs;
  3. traces: v3 (1,1) aligned with D015 on every step (decision, reason, side, candidate, candidates, scores, rule
     results, every fact except the four momentum fields); v17 (1,1) aligned up to 15:45 and its later steps
     consistent with its own open position; the four momentum facts equal the exact-label candle preview on every
     step of each run's own trace;
  4. reference preview: v3 / remove-only / v17 replays over the span; counts per period; the development counts must
     equal E017's expectation. Writes the preview file with SHA-256 fingerprints of every input and stops.

--score: only with the approved preview file and its SHA-256. Before reading any P&L field it checks the preview
  SHA-256, every input fingerprint, regenerates stages 1-4 and runs stage 5 (entry identities, rule results). Then
  stage 6 (P&L reconciliations: development layer 2, control vs D015, unchanged days) and stage 7 (per-period
  metrics, decomposition, reference criteria and verdict, descriptive timing analysis).

Exit code: 0 = all checks pass (whatever the verdict), 1 = a check failed, 2 = usage or IO error.
"""
import argparse
import hashlib
import importlib.util
import json
import math
import statistics
import subprocess
import sys
from pathlib import Path


def _load(name, filename):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(filename))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


e17 = _load("e017_trend_continuation", "e017-trend-continuation.py")
e15, d10, d12 = e17.e15, e17.d10, e17.d12

REPO = Path(__file__).resolve().parent.parent
ROOT = REPO / "strategies" / "odte-spx-credit-spread"
SPAN = ("2026-04-01", "2026-11-24")
PERIODS = {"development": ("2026-04-01", "2026-08-31"), "reference": ("2026-09-01", "2026-11-24"),
           "combined": SPAN}
CELLS = e17.CELLS
FACTS = e17.FACTS
EXIT_BY = "15:45:00"
FREEZE_COMMIT = "5413f53"
_S = "strategies/odte-spx-credit-spread/"
CONFIG_FILES = {("v3", CELLS[0]): _S + "odte-spx-credit-spread.json",
                ("v3", (0.6, 0.6)): _S + "experiments/E004/a0.6-b0.6.json",
                ("v3", (0.6, 1.0)): _S + "experiments/E004/a0.6-b1.0.json",
                ("v3", (1.0, 0.6)): _S + "experiments/E004/a1.0-b0.6.json",
                ("e017", CELLS[0]): _S + "experiments/E017/odte-spx-credit-spread-v17.json",
                ("e017", (0.6, 0.6)): _S + "experiments/E017/v17-a0.6-b0.6.json",
                ("e017", (0.6, 1.0)): _S + "experiments/E017/v17-a0.6-b1.0.json",
                ("e017", (1.0, 0.6)): _S + "experiments/E017/v17-a1.0-b0.6.json"}
FREEZE_PATHS = ("tradeevo-core/src/main", "tradeevo-app/src/main", "pom.xml", "tradeevo-core/pom.xml",
                "tradeevo-app/pom.xml", ".mvn", "mvnw", "mvnw.cmd", *CONFIG_FILES.values())
DEV_PERIOD_RUN = ("2026-04-01", "2026-08-31")
MIN_CHANGED = 5
MIN_V3_TRADES = 20
VERDICT_NAMES = {"REJECTED": "NOT VALIDATED", "PENDING_VALIDATION": "VALIDATED (reference)",
                 "INSUFFICIENT": "INSUFFICIENT", "INCONCLUSIVE": "INCONCLUSIVE"}
CANDLE_SHA = {}
check = e15.cmp_check


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def in_period(date, period):
    return isinstance(date, str) and period[0] <= date <= period[1]


# ---------------------------------------------------------------- candles (span guard, fingerprints)

def load_span(raw_dir, date):
    """E017's exact-label loader, with the guard at the end of the frozen span; records each file's SHA-256."""
    if date > SPAN[1]:
        raise d10.ReadGuardError(f"{date} is after {SPAN[1]}: the data after the span stays sealed")
    path = Path(raw_dir, f"{date}.json")
    raw = path.read_bytes()
    CANDLE_SHA[date] = hashlib.sha256(raw).hexdigest()
    content = json.loads(raw.decode("utf-8"))
    md = content.get("market_data") if isinstance(content, dict) else None
    candles = ((md or {}).get("spx") or {}).get("candles_5m")
    out = {}
    for c in candles if isinstance(candles, list) else []:
        if not isinstance(c, dict) or "." in str(c.get("t")):
            continue
        s = d12._candle_time(c.get("t"))
        vals = [d12._num(c, k) for k in ("o", "h", "l", "c", "vwap")]
        if s is None or None in vals:
            continue
        out[s] = (c.get("t"), vals[1], vals[2], vals[3])
    return out


class Candles:
    def __init__(self, raw_dir):
        self.raw_dir, self.cache = raw_dir, {}

    def facts(self, date, time, em):
        if date not in self.cache:
            self.cache[date] = load_span(self.raw_dir, date)
        return e17.momentum(self.cache[date], e17.sec(time), em)


# ---------------------------------------------------------------- stage 1: runs

def frozen_configs():
    """The eight configs as committed at the freeze commit (not the working tree)."""
    out = {}
    for k, path in CONFIG_FILES.items():
        r = subprocess.run(["git", "show", f"{FREEZE_COMMIT}:{path}"], cwd=REPO, capture_output=True)
        if r.returncode != 0:
            raise ValueError(f"cannot read {path} at {FREEZE_COMMIT}")
        out[k] = json.loads(r.stdout.decode("utf-8"))
    return out


def _scenario(run):
    ps = run["manifest"]["assumptions"].get("priceScenario")
    return CELLS[0] if ps is None else (ps["entryMultiplier"], ps["markMultiplier"])


def git_freeze_problems(commit):
    try:
        r = subprocess.run(["git", "diff", "--quiet", FREEZE_COMMIT, commit, "--", *FREEZE_PATHS], cwd=REPO,
                           capture_output=True)
    except OSError as err:
        return [f"git not available: {err}"]
    return [] if r.returncode == 0 else [f"engine, build or configs differ between {FREEZE_COMMIT} and {commit}"]


def run_problems(runs, baseline, configs, freeze=git_freeze_problems):
    problems = []
    first = runs[("v3", CELLS[0])]["manifest"]
    bm = baseline["manifest"]
    for (arm, cell), r in sorted(runs.items(), key=str):
        where = f"{arm} {cell}"
        if r.get("status") != "COMPLETED":
            problems.append(f"{where}: status {r.get('status')}")
        if (r.get("startDate"), r.get("endDate")) != SPAN:
            problems.append(f"{where}: period {r.get('startDate')}..{r.get('endDate')}")
        if r.get("dataDates") != baseline.get("dataDates"):
            problems.append(f"{where}: dataDates differ from D015's")
        mf = r["manifest"]
        for k in ("closedDates", "missingDates"):
            if mf.get(k) != bm.get(k):
                problems.append(f"{where}: {k} differ from D015's")
        if mf.get("engineDirty") is not False:
            problems.append(f"{where}: engine not clean")
        for k in ("engineCommit", "dataHash"):
            if mf.get(k) != first.get(k):
                problems.append(f"{where}: {k} differs")
        if mf["assumptions"].get("pricingHash") != first["assumptions"].get("pricingHash"):
            problems.append(f"{where}: pricingHash differs")
        if _scenario(r) != cell:
            problems.append(f"{where}: priceScenario {_scenario(r)}")
        cfg = configs[(arm, cell)]
        if r["strategy"].get("version") != cfg.get("version") or e15._strip(r["strategy"]) != e15._strip(cfg):
            problems.append(f"{where}: strategy differs from its frozen config")
        if [t for t in r["details"]["trades"] if not in_period(t["date"], SPAN)]:
            problems.append(f"{where}: trade outside the span")
        if [x for x in r["details"].get("trace") or [] if not in_period(x.get("date"), SPAN)]:
            problems.append(f"{where}: trace row outside the span")
    problems += freeze(first.get("engineCommit"))
    return problems


def dev_run_problems(dev_runs, configs):
    problems = []
    for (arm, cell), r in sorted(dev_runs.items(), key=str):
        where = f"development {arm} {cell}"
        if r.get("status") != "COMPLETED" or (r.get("startDate"), r.get("endDate")) != DEV_PERIOD_RUN:
            problems.append(f"{where}: status or period")
        if r["manifest"].get("engineCommit") != FREEZE_COMMIT or r["manifest"].get("engineDirty") is not False:
            problems.append(f"{where}: not from the clean freeze commit {FREEZE_COMMIT}")
        cfg = configs[(arm, cell)]
        if r["strategy"].get("version") != cfg.get("version") or e15._strip(r["strategy"]) != e15._strip(cfg):
            problems.append(f"{where}: strategy differs from its frozen config")
    return problems


def identity_maps(runs, label, problems):
    return {k: e15._ids(r["details"]["trades"], f"{label} {k}", problems) for k, r in runs.items()}


# ---------------------------------------------------------------- stage 3: traces

def tail_problems(rows, trade_dates, label):
    """v17 steps after 15:45: only on a day with a trade, the 15:45 step and all earlier tail steps HOLD, and nothing
    after a closing step."""
    problems = []
    by_day = {}
    for (d, t), r in rows.items():
        by_day.setdefault(d, []).append((t, r))
    for d, steps in by_day.items():
        tail = sorted((t, r) for t, r in steps if t > EXIT_BY)
        if not tail:
            continue
        if d not in trade_dates:
            problems.append(f"{label} {d}: steps after 15:45 without a trade that day")
            continue
        at_exit = dict(steps).get(EXIT_BY)
        if at_exit is None or at_exit.get("decision") != "HOLD":
            problems.append(f"{label} {d}: steps after 15:45 but the 15:45 step is not HOLD")
        for i, (t, r) in enumerate(tail):
            if i < len(tail) - 1 and r.get("decision") != "HOLD":
                problems.append(f"{label} {d}: a non-HOLD step before the last step after 15:45")
            if i == len(tail) - 1 and r.get("decision") not in ("HOLD", "CLOSE"):
                problems.append(f"{label} {d}: the last step after 15:45 is neither HOLD nor CLOSE")
    return problems


def trace_stage(runs, baseline, candles):
    checks = []
    base_rows = [r for r in baseline["details"]["trace"] if in_period(r.get("date"), SPAN)]
    dup = []
    base = e17._keyed(base_rows, "baseline", dup)
    checks.append(check("baseline trace has no duplicate step", dup, f"{len(base)} steps"))
    v3_rows, p1 = e17.align(runs[("v3", CELLS[0])]["details"].get("trace") or [], list(base), "v3 (1,1) trace")
    checks.append(check("v3 (1,1) trace aligned with D015 on every step", p1, f"{len(base)} steps"))
    if p1 or dup:
        return checks, None, None
    parity = [f"{k} {f}" for k in base for f in e17.PARITY_FIELDS if v3_rows[k].get(f) != base[k].get(f)]
    parity += [f"{k} facts" for k in base
               if {n: v for n, v in (v3_rows[k].get("facts") or {}).items() if n not in FACTS}
               != {n: v for n, v in (base[k].get("facts") or {}).items() if n not in FACTS}]
    checks.append(check("v3 step parity with D015 (every field and every fact except the four momentum fields)",
                        parity, f"{len(base)} steps"))
    e_trace = runs[("e017", CELLS[0])]["details"].get("trace") or []
    e_dup = []
    e_rows = e17._keyed(e_trace, "v17 (1,1) trace", e_dup)
    head = {k for k in base if k[1] <= EXIT_BY}
    e_head = {k for k in e_rows if k[1] <= EXIT_BY}
    p2 = e_dup + ([f"v17 steps up to 15:45 differ from D015: missing {sorted(head - e_head)[:3]}, extra "
                   f"{sorted(e_head - head)[:3]}"] if head != e_head else [])
    e_dates = {t["date"] for t in runs[("e017", CELLS[0])]["details"]["trades"]}
    p2 += tail_problems(e_rows, e_dates, "v17")
    checks.append(check("v17 (1,1) trace aligned with D015 up to 15:45; later steps match its own open position", p2,
                        f"{len(e_head)} steps up to 15:45"))
    for label, rows in (("v3", v3_rows), ("v17", e_rows)):
        own = {k: candles.facts(k[0], k[1], (r.get("facts") or {}).get("emDay")) for k, r in rows.items()}
        checks.append(check(f"fact parity: the four momentum facts on every step of the {label} (1,1) trace equal "
                            "the candle preview", e17.fact_problems(rows, own, label), f"{len(own)} steps"))
    return checks, v3_rows, e_rows


# ---------------------------------------------------------------- stage 4: preview

def zero_shift(v, e):
    return bool(v and e and v != e and v[0] == e[0])


def period_counts(ids, step_facts, rows_by_key, dates):
    pick = {"v3": {d: ids["v3"][d] for d in dates}, "e017": {d: ids["e017"][d] for d in dates},
            "remove": {d: ids["remove"][d] for d in dates}}
    changed = [d for d in dates if pick["v3"][d] != pick["e017"][d]]
    classes = {}
    for d in dates:
        k = e17.classify(pick["v3"][d], pick["e017"][d])
        classes[k] = classes.get(k, 0) + 1
    ro = {}
    for d in dates:
        k = e17.classify(pick["v3"][d], pick["remove"][d])
        ro[k] = ro.get(k, 0) + 1
    act = {"CALL": 0, "PUT": 0, "at10 CALL": 0, "at10 PUT": 0, "vwap": 0}
    sf = {}
    for (d, t), f in step_facts.items():
        if d not in dates:
            continue
        sf[(d, t)] = f
        if not e17.WINDOW[0] <= t <= e17.WINDOW[1]:
            continue
        for side in ("CALL", "PUT"):
            if e17.new_rule(side, e17._facts_map(f)):
                act[side] += 1
                act["at10 " + side] += t == "10:00:00"
                act["vwap"] += (rows_by_key[(d, t)].get("ruleResults") or {}).get(e17.VWAP_RULES[side]) == "TRUE"
    states = e17.state_table(sf)
    shifts = sorted(e17.sec(pick["e017"][d][0]) // 60 - e17.sec(pick["v3"][d][0]) // 60 for d in changed
                    if pick["v3"][d] and pick["e017"][d])
    at10 = [k for k in sf if k[1] == "10:00:00"]
    counts = {"days": len(dates), "v3 trades": sum(1 for d in dates if pick["v3"][d]),
              "E017 trades": sum(1 for d in dates if pick["e017"][d]),
              "remove-only trades": sum(1 for d in dates if pick["remove"][d]),
              **{c: classes.get(c, 0) for c in e17.CLASSES},
              "earlier, same side": sum(1 for d in changed if e17.classify(pick["v3"][d], pick["e017"][d]) == "earlier"
                                        and not e17.switch_note(pick["v3"][d], pick["e017"][d])),
              "earlier, other side": sum(1 for d in changed if e17.classify(pick["v3"][d], pick["e017"][d]) == "earlier"
                                         and e17.switch_note(pick["v3"][d], pick["e017"][d])),
              "zero-shift changed days": sum(1 for d in changed if zero_shift(pick["v3"][d], pick["e017"][d])),
              "activations CALL": act["CALL"], "activations PUT": act["PUT"],
              "activations at 10:00 CALL": act["at10 CALL"], "activations at 10:00 PUT": act["at10 PUT"],
              "activations with the VWAP side": act["vwap"],
              "remove-only changed": sum(v for k, v in ro.items() if k != "unchanged"),
              **{f"remove-only {c}": ro.get(c, 0) for c in e17.CLASSES},
              "differs from remove-only": sum(1 for d in changed if pick["e017"][d] != pick["remove"][d]),
              "10:00 steps with the facts": sum(1 for k in at10 if sf[k]), "10:00 steps": len(at10),
              "entry time shifts (min)": shifts}
    return counts, states, changed


def reference_preview(baseline, candles):
    s = baseline["strategy"]["settings"]
    thr, slip = s["scoreThreshold"], s["slippage"]
    rows = {}
    for r in baseline["details"]["trace"]:
        if in_period(r.get("date"), SPAN):
            rows.setdefault(r["date"], []).append(r)
    rows_by_key = {(r["date"], r["time"]): r for rs in rows.values() for r in rs}
    trades = [t for t in baseline["details"]["trades"] if in_period(t.get("date"), SPAN)]
    v3_ids = e15.identities(trades)
    dates = sorted(rows)
    step_facts = {k: candles.facts(k[0], k[1], (r.get("facts") or {}).get("emDay")) for k, r in rows_by_key.items()}
    ids = {"v3": {}, "remove": {}, "e017": {}, "dates": dates, "tieBreaks": []}
    problems = []
    for d in dates:
        v, _ = e17.replay_day(rows[d], step_facts, "v3", thr, slip)
        ro, _ = e17.replay_day(rows[d], step_facts, "remove", thr, slip)
        e, tie = e17.replay_day(rows[d], step_facts, "e017", thr, slip)
        if v != v3_ids.get(d):
            problems.append(f"{d}: replay {v} != v3 trade {v3_ids.get(d)}")
        ids["v3"][d], ids["remove"][d], ids["e017"][d] = v3_ids.get(d), ro, e
        if tie and e is not None and e != v3_ids.get(d):
            ids["tieBreaks"].append([d, e[0], e[1]])
    out = {"identities": ids, "counts": {}, "states": {}, "changed": {}, "problems": problems}
    for name, period in PERIODS.items():
        ds = [d for d in dates if in_period(d, period)]
        c, st, ch = period_counts(ids, step_facts, rows_by_key, ds)
        c["tie breaks"] = sum(1 for x in ids["tieBreaks"] if in_period(x[0], period))
        out["counts"][name], out["states"][name], out["changed"][name] = c, st, ch
    return out


def preview_stage(pv, dev_expected):
    checks = [check("replay in v3 mode reproduces every v3 trade of D015 over the span", pv["problems"],
                    f"{pv['counts']['combined']['v3 trades']} trades")]
    for name in PERIODS:
        c = pv["counts"][name]
        checks.append(check(f"{name}: momentum groups' scoring counts sum to the activations",
                            e17.state_sum_problems(pv["states"][name], c["activations CALL"] + c["activations PUT"]),
                            "sum equal"))
    checks.append(check("development preview equals E017's development expectation",
                        e17.expectation_problems(pv["counts"]["development"], dev_expected),
                        "unchanged"))
    return checks


# ---------------------------------------------------------------- stages 1-4 together

def stages_1_to_4(runs, dev_runs, baseline, raw_dir, configs, freeze=git_freeze_problems, dev_expected=None):
    dev_expected = e17.EXPECTED if dev_expected is None else dev_expected
    report = {"checks": [], "ok": False}
    checks = report["checks"]
    checks.append(check("runs: complete, span, data dates and closed/missing dates as D015, clean commit, frozen "
                        "engine/build/configs, hashes, configs", run_problems(runs, baseline, configs, freeze), "8 runs"))
    checks.append(check("scored development runs: complete, development period, freeze commit, frozen configs",
                        dev_run_problems(dev_runs, configs), "8 runs"))
    dup = []
    ids_new = identity_maps(runs, "new", dup)
    ids_dev = identity_maps(dev_runs, "dev", dup)
    checks.append(check("at most one trade per date in every run", dup, "16 runs"))
    if any(c[1] != "PASS" for c in checks):
        return report, None
    repro = []
    for k in runs:
        new_dev = {d: v for d, v in ids_new[k].items() if in_period(d, PERIODS["development"])}
        repro += e15.compare_identities(ids_dev[k], new_dev, f"{k} development")
    checks.append(check("development reproduction, layer 1: entry identities equal the scored development runs",
                        repro, "8 runs"))
    if repro:
        return report, None
    candles = Candles(raw_dir)
    tchecks, v3_rows, e_rows = trace_stage(runs, baseline, candles)
    checks.extend(tchecks)
    if any(c[1] != "PASS" for c in checks):
        return report, None
    pv = reference_preview(baseline, candles)
    checks.extend(preview_stage(pv, dev_expected))
    report["ok"] = all(c[1] == "PASS" for c in checks)
    report["context"] = {"idsNew": ids_new, "eRows": e_rows}
    return report, pv


def fingerprints(paths):
    paths = {k: v for k, v in paths.items() if k != "devRunObjs"}
    return {"baseline": {"path": str(paths["baseline"]), "sha256": sha256(paths["baseline"])},
            "runs": {f"{k[0]} {k[1]}": {"path": str(p), "sha256": sha256(p)} for k, p in sorted(paths["runs"].items(), key=str)},
            "devRuns": {f"{k[0]} {k[1]}": {"path": str(p), "sha256": sha256(p)}
                        for k, p in sorted(paths["devRuns"].items(), key=str)},
            "candles": dict(sorted(CANDLE_SHA.items()))}


def preview_document(report, pv, paths, runs):
    return {"design": "research/M005-E017-validation.md", "checks": [list(c) for c in report["checks"]],
            "runIds": {f"{k[0]} {k[1]}": r.get("runId") for k, r in sorted(runs.items(), key=str)},
            "devRunIds": {f"{k[0]} {k[1]}": r.get("runId") for k, r in sorted(paths.get("devRunObjs", {}).items(), key=str)},
            "inputs": fingerprints(paths), "identities": pv["identities"], "counts": pv["counts"],
            "states": {k: [list(x) for x in v] for k, v in pv["states"].items()}, "changed": pv["changed"]}


# ---------------------------------------------------------------- score: approval binding, stage 5, P&L

def approval_problems(preview_path, approved_sha, paths):
    problems = []
    actual = sha256(preview_path)
    if actual != approved_sha:
        problems.append(f"preview file SHA-256 {actual} is not the approved {approved_sha}")
        return problems, None
    doc = json.loads(Path(preview_path).read_text(encoding="utf-8"))
    rec = doc["inputs"]
    if sha256(paths["baseline"]) != rec["baseline"]["sha256"]:
        problems.append("D015 baseline changed since the preview")
    for group in ("runs", "devRuns"):
        for k, p in paths[group].items():
            r = rec[group].get(f"{k[0]} {k[1]}")
            if r is None or sha256(p) != r["sha256"]:
                problems.append(f"{group} {k} changed since the preview")
    return problems, doc


def stage5(runs, pv, ids_new, e_rows):
    checks = []
    ids = pv["identities"]
    want_v3 = {d: v for d, v in ids["v3"].items() if v}
    want_e = {d: v for d, v in ids["e017"].items() if v}
    checks.append(check("v3 (1,1) entries equal the preview over the span",
                        e15.compare_identities(want_v3, ids_new[("v3", CELLS[0])], "v3"), f"{len(want_v3)} trades"))
    checks.append(check("v17 (1,1) entries equal the preview over the span",
                        e15.compare_identities(want_e, ids_new[("e017", CELLS[0])], "v17"), f"{len(want_e)} trades"))
    cp = []
    for arm in ("v3", "e017"):
        for c in CELLS[1:]:
            cp += e15.compare_identities(ids_new[(arm, CELLS[0])], ids_new[(arm, c)], f"{arm} {c}")
    checks.append(check("every other cell's entries equal its own (1,1) run", cp, "6 cell runs"))
    rp = []
    for k, r in e_rows.items():
        rr = r.get("ruleResults") or {}
        for side, name in e17.NEW_RULES.items():
            want = e17.expected_rule_result(side, r.get("facts"))
            if rr.get(name) != want:
                rp.append(f"{k} {name}: {rr.get(name)} vs {want}")
        rp += [f"{k}: old rule {n} present" for n in e17.OLD_RULES.values() if n in rr]
    checks.append(check("v17 rule results agree with the facts; old rules absent", rp, f"{len(e_rows)} steps"))
    return checks


def pnl_key(t):
    return (t["date"], t["entryTime"], t["side"], t["shortStrike"], t["longStrike"], t.get("entryFill"),
            t.get("exitTime"), t.get("exitReason"), t.get("netPnl"))


def stage6(runs, dev_runs, baseline, pv):
    checks = []
    p = []
    for k in runs:
        new = sorted((pnl_key(t) for t in runs[k]["details"]["trades"] if in_period(t["date"], PERIODS["development"])),
                     key=str)
        old = sorted((pnl_key(t) for t in dev_runs[k]["details"]["trades"]), key=str)
        if new != old:
            p.append(f"{k}: development trades differ from the scored development run")
    checks.append(check("development reproduction, layer 2: trades with P&L equal the scored development runs", p,
                        "8 runs"))
    base = sorted((pnl_key(t)[:5] + (t.get("netPnl"),) for t in baseline["details"]["trades"] if in_period(t["date"], SPAN)), key=str)
    v3 = sorted((pnl_key(t)[:5] + (t.get("netPnl"),) for t in runs[("v3", CELLS[0])]["details"]["trades"]), key=str)
    checks.append(check("control reproduces D015's trades with P&L over the span", [] if base == v3 else
                        ["v3 (1,1) trades differ from D015's"], f"{len(v3)} trades"))
    changed = set(pv["changed"]["combined"])
    up = []
    for c in CELLS:
        vt = {t["date"]: t for t in runs[("v3", c)]["details"]["trades"]}
        et = {t["date"]: t for t in runs[("e017", c)]["details"]["trades"]}
        for d in pv["identities"]["dates"]:
            if d in changed or (d not in vt and d not in et):
                continue
            a, b = vt.get(d), et.get(d)
            diff = [f for f in e17.UNCHANGED_FIELDS if a is None or b is None or a.get(f) != b.get(f)]
            if diff:
                up.append(f"{c} {d}: {', '.join(diff)}")
    checks.append(check("unchanged days equal in entry fill, exit time, exit reason and net P&L, every cell", up,
                        f"{len(pv['identities']['dates']) - len(changed)} days x 4 cells"))
    return checks


# ---------------------------------------------------------------- stage 7: periods, verdict, timing

def period_runs(runs, period):
    out = {"v3": {}, "e017": {}}
    for (arm, cell), r in runs.items():
        details = dict(r["details"], trades=[t for t in r["details"]["trades"] if in_period(t["date"], period)],
                       trace=[x for x in r["details"].get("trace") or [] if in_period(x.get("date"), period)])
        out[arm][None if cell == CELLS[0] else cell] = dict(r, details=details)
    return out


def period_ids(ids, period):
    return {"v3": {d: v for d, v in ids["v3"].items() if in_period(d, period)},
            "remove": {d: v for d, v in ids["remove"].items() if in_period(d, period)},
            "e017": {d: v for d, v in ids["e017"].items() if in_period(d, period)},
            "devDates": [d for d in ids["dates"] if in_period(d, period)]}


def distance_em(t):
    """Initial short-strike distance signed by side over the trade's own entryEmPts; None if not computable."""
    try:
        pts = t["shortStrike"] - t["spxAtEntry"] if t["side"] == "CALL" else t["spxAtEntry"] - t["shortStrike"]
        em = t["entryEmPts"]
        return pts / em if isinstance(em, (int, float)) and em > 0 and math.isfinite(pts / em) else None
    except (KeyError, TypeError, ZeroDivisionError):
        return None


def _ranks(values):
    order = sorted(range(len(values)), key=lambda i: values[i])
    r = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and values[order[j + 1]] == values[order[i]]:
            j += 1
        for k in range(i, j + 1):
            r[order[k]] = (i + j) / 2 + 1
        i = j + 1
    return r


def spearman(x, y):
    """Spearman rank correlation with average ranks; None (undefined) below 3 pairs or with a constant input."""
    if len(x) < 3:
        return None
    rx, ry = _ranks(list(x)), _ranks(list(y))
    mx, my = statistics.fmean(rx), statistics.fmean(ry)
    sxx = sum((a - mx) ** 2 for a in rx)
    syy = sum((b - my) ** 2 for b in ry)
    if sxx == 0 or syy == 0:
        return None
    return sum((a - mx) * (b - my) for a, b in zip(rx, ry)) / math.sqrt(sxx * syy)


def shift_group(v, e):
    if v is None:
        return "added"
    if e is None:
        return "removed"
    m = e17.sec(e[0]) // 60 - e17.sec(v[0]) // 60
    if m == 0:
        return "zero shift"
    if m < -60:
        return "earlier by more than 60 min"
    if m < 0:
        return "earlier by up to 60 min"
    return "later"


def timing_analysis(runs_p, ids_p, e_trace):
    v = {t["date"]: t for t in runs_p["v3"][None]["details"]["trades"]}
    e = {t["date"]: t for t in runs_p["e017"][None]["details"]["trades"]}
    steps = {(r["date"], r["time"]): r for r in e_trace}
    rows, pairs = [], []
    for d in ids_p["devDates"]:
        iv, ie = ids_p["v3"][d], ids_p["e017"][d]
        if iv == ie:
            continue
        pv_, pe = e15.day_pnl(list(v.values()), d), e15.day_pnl(list(e.values()), d)
        diff = None if pv_ is None or pe is None else pe - pv_
        score = None
        if ie:
            rr = (steps.get((d, ie[0])) or {}).get("ruleResults") or {}
            score = rr.get(e17.NEW_RULES[ie[1]]) == "TRUE"           # FALSE or UNKNOWN: no points
        dv = distance_em(v[d]) if d in v else None
        de = distance_em(e[d]) if d in e else None
        dd = None if dv is None or de is None else de - dv
        rows.append({"date": d, "shift": shift_group(iv, ie),
                     "late": "no v3 entry" if not iv else ("at or after 12:00" if iv[0] >= "12:00:00" else "before 12:00"),
                     "scored": score, "distV3": dv, "distV17": de, "distDiff": dd, "pnlDiff": diff})
        if dd is not None and diff is not None:
            pairs.append((dd, diff))
    rho = spearman([a for a, _ in pairs], [b for _, b in pairs])

    def group(key):
        out = {}
        for r in rows:
            g = out.setdefault(r[key], [0, 0.0, 0])
            g[0] += 1
            if r["pnlDiff"] is not None:
                g[1] += r["pnlDiff"]
                g[2] += 1
        return {k: {"days": n, "sum": s, "resolved": m} for k, (n, s, m) in out.items()}
    dist = {}
    for r in rows:
        if r["distDiff"] is not None:
            dist.setdefault(r["shift"], []).append(r["distDiff"])
    dist = {k: {"n": len(v), "median": statistics.median(v)} for k, v in dist.items()}
    return {"rows": rows, "byShift": group("shift"), "byLate": group("late"), "byScore": group("scored"),
            "distanceByShift": dist, "spearman": rho, "spearmanN": len(pairs)}


def score_periods(runs, ids, pv):
    out = {}
    for name, period in PERIODS.items():
        rp = period_runs(runs, period)
        ip = period_ids(ids, period)
        changed = pv["changed"][name]
        rep = {"checks": []}
        e17._score(rep, rp, ip, pv, changed, MIN_CHANGED)
        rep["timing"] = timing_analysis(rp, ip, rp["e017"][None]["details"].get("trace") or [])
        rep["tradingDays"] = len(ip["devDates"])
        if name == "reference":
            rep["validation"] = reference_verdict(rep["verdict"], rep["arms"][CELLS[0]]["v3"]["trades"])
        out[name] = rep
    return out


def reference_verdict(verdict, v3_trades):
    """E017's verdict (changed-day minimum already applied) mapped for the reference, with the 20-trade minimum."""
    return VERDICT_NAMES["INSUFFICIENT" if v3_trades < MIN_V3_TRADES else verdict]


def win_loss(x):
    return None if x["avgWin"] is None or not x["avgLoss"] else x["avgWin"] / abs(x["avgLoss"])


# ---------------------------------------------------------------- render

_fmt, _table = e15._fmt, e15._table


def render_preview(doc, preview_sha=None):
    out = ["# E017 validation: reference preview (entry identities only; no P&L read)", "", "## Checks", ""]
    out += _table(["Check", "Result", "Detail"], doc["checks"])
    out += ["## Runs", ""] + _table(["Run", "ID"], [[k, v] for k, v in doc["runIds"].items()])
    for name in PERIODS:
        out += [f"## Counts: {name}", ""]
        out += _table(["Count", "Value"], [[k, v] for k, v in doc["counts"][name].items()])
        out += _table(["Trend", "Group", "Steps", "Scoring steps"], doc["states"][name])
    ids = doc["identities"]
    out += ["## Reference: changed days (entry identities v3, remove-only, v17)", ""]
    rows = [[d, e17.classify(ids["v3"][d], ids["e017"][d]), e17.switch_note(ids["v3"][d], ids["e017"][d]) or "-",
             ids["v3"][d], ids["remove"][d], ids["e017"][d]] for d in doc["changed"]["reference"]]
    out += _table(["Date", "Class", "Side", "v3", "remove-only", "v17"], rows) if rows else ["None.", ""]
    out += [f"Tie breaks: {ids['tieBreaks'] or 'none'}", "",
            "## Input fingerprints", "", f"D015: {doc['inputs']['baseline']['sha256']}"]
    out += [f"{k}: {v['sha256']}" for k, v in doc["inputs"]["runs"].items()]
    out += [f"dev {k}: {v['sha256']}" for k, v in doc["inputs"]["devRuns"].items()]
    out += [f"candle files: {len(doc['inputs']['candles'])}, last {max(doc['inputs']['candles']) if doc['inputs']['candles'] else '-'}", ""]
    if preview_sha:
        out.append(f"Preview file SHA-256: {preview_sha}")
    return "\n".join(out) + "\n"


def render_score(report):
    out = ["# E017 validation on the reference period (v3 vs v17)", "", "## Checks", ""]
    out += _table(["Check", "Result", "Detail"], [list(c) for c in report["checks"]])
    out += [f"Checks: {'PASS' if report['ok'] else 'FAIL'}", ""]
    if not report["ok"]:
        out.append("A check failed: no P&L is read or shown.")
        return "\n".join(out) + "\n"
    out += [f"Reference verdict: **{report['periods']['reference']['validation']}** (development and combined are "
            "descriptive; v3 stays the official baseline)", ""]
    for name, rep in report["periods"].items():
        out += [f"# Period: {name} ({PERIODS[name][0]}..{PERIODS[name][1]})", ""]
        for c in CELLS:
            out += [f"## {name}, cell {c}" + (" (base)" if c == CELLS[0] else ""), ""]
            out += _table(["Arm", "Trades", "Trades per day", "Unresolved", "Net P&L", "Profit factor", "Win rate",
                           "Avg win / |avg loss|", "Expectancy", "Max drawdown", "Max losing streak", "Exits",
                           "By side (trades / net)"],
                          [[arm, x["trades"], _fmt(x["trades"] / rep["tradingDays"], 3) if rep["tradingDays"] else "-",
                            x["unresolved"], _fmt(x["netPnl"]), _fmt(x["profitFactor"], 3), _fmt(x["winRate"], 3),
                            _fmt(win_loss(x), 3), _fmt(x["expectancy"]), _fmt(x["maxDrawdown"]), x["maxLosingStreak"],
                            ", ".join(f"{k} {n}" for k, n in sorted(x["exits"].items(), key=str)),
                            ", ".join(f"{s_} {n} / {_fmt(p_)}" for s_, (n, p_) in x["bySide"].items())]
                           for arm, x in rep["arms"][c].items()])
            out += _table(["Class", "Days", "Removal", "Addition", "Sum"],
                          [[r["class"], r["days"], _fmt(r["removal"]), _fmt(r["addition"]), _fmt(r["sum"])]
                           for r in rep["byClass"][c]])
            out += _table(["Earlier group", "Days", "Removal", "Addition", "Sum"],
                          [[r["group"], r["days"], _fmt(r["removal"]), _fmt(r["addition"]), _fmt(r["sum"])]
                           for r in rep["earlierSplit"][c]])
        a = rep["added"]
        share = a["share"] if isinstance(a["share"], str) else f"{a['share']:.3f}"
        out += [f"## {name}: added trades (base cell)", ""]
        out += (_table(["Date", "Entry", "Side", "Exit", "P&L"], [[x[0], x[1], x[2], x[3], _fmt(x[4])] for x in a["trades"]])
                if a["trades"] else ["None.", ""])
        out += [f"Added trades' contribution {_fmt(a['sum'])} of the total difference {_fmt(a['total'])}: share {share}", ""]
        out += [f"## {name}: unresolved trades (every run and cell)", ""]
        out += (_table(["Arm", "Cell", "Date", "Entry"], [list(x) for x in rep["unresolvedTrades"]])
                if rep["unresolvedTrades"] else ["None.", ""])
        out += [f"## {name}: changed days (base cell; entry identities v3, remove-only, v17)", ""]
        out += (_table(["Date", "Class", "Side", "v3", "remove-only", "v17", "v3 exit", "v17 exit", "v3 P&L", "v17 P&L"],
                       [[r["date"], r["class"], r["side"] or "-", r["v3"], r["remove"], r["e017"], r["v3Exit"],
                         r["e017Exit"], _fmt(r["v3Pnl"]), _fmt(r["e017Pnl"])] for r in rep["changed"]])
                if rep["changed"] else ["None.", ""])
        g = rep["guards"]
        out += [f"Path guards ({name}, base cell): near at 60 min v3 {g['near60']['v3']}, v17 {g['near60']['E017']}; "
                f"in the money at the close v3 {g['itm']['v3']}, v17 {g['itm']['E017']}", ""]
        t = rep["timing"]
        out += [f"## {name}: timing and continuation (descriptive, base cell; differences v17 - v3)", ""]
        for key, title in (("byShift", "Entry-time shift"), ("byLate", "v3 entry at or after 12:00"),
                           ("byScore", "Continuation rule TRUE for the entered side at the v17 entry step")):
            out += _table([title, "Days", "Resolved", "P&L difference"],
                          [[k, v["days"], v["resolved"], _fmt(v["sum"])] for k, v in sorted(t[key].items(), key=str)])
        out += _table(["Shift group", "Days with both distances", "Median distance difference (EM)"],
                      [[k, v["n"], _fmt(v["median"], 3)] for k, v in sorted(t["distanceByShift"].items())])
        rho = "undefined (fewer than 3 comparable days, or a constant input)" if t["spearman"] is None \
            else f"{t['spearman']:.3f}"
        out += [f"Spearman (distance difference, P&L difference): {rho}, n = {t['spearmanN']}", ""]
        out += _table(["Date", "Shift", "v3 entry time", "Scored", "Dist v3 (EM)", "Dist v17 (EM)", "Dist diff",
                       "P&L diff"],
                      [[r["date"], r["shift"], r["late"], r["scored"], _fmt(r["distV3"], 3), _fmt(r["distV17"], 3),
                        _fmt(r["distDiff"], 3), _fmt(r["pnlDiff"])] for r in t["rows"]])
        if name == "reference":
            out += ["## Reference criteria (fixed before the run)", ""]
            out += _table(["#", "Pass", "Detail"], [[k, e17._pass(c["pass"]), c["detail"]]
                                                   for k, c in rep["criteria"].items()])
            out += [f"Minimum v3 trades: {rep['arms'][CELLS[0]]['v3']['trades']} (INSUFFICIENT below {MIN_V3_TRADES})",
                    f"Verdict: **{rep['validation']}**", ""]
    return "\n".join(out) + "\n"


# ---------------------------------------------------------------- CLI

def _read(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _arm_cell(run):
    v = run["strategy"].get("version")
    arm = {3: "v3", 17: "e017"}.get(v)
    if arm is None:
        raise ValueError(f"run {run.get('runId')}: unexpected version {v}")
    return arm, _scenario(run)


def _collect(files):
    runs, paths = {}, {}
    for f in files:
        r = _read(f)
        k = _arm_cell(r)
        if k in runs:
            raise ValueError(f"{f}: duplicate {k}")
        runs[k], paths[k] = r, Path(f)
    if len(runs) != 8:
        raise ValueError(f"expected 8 runs, got {len(runs)}")
    return runs, paths


def main(argv):
    p = argparse.ArgumentParser(prog="e017-validation.py", description=__doc__.split("\n")[0])
    p.add_argument("--preview-reference", action="store_true")
    p.add_argument("--score", action="store_true")
    p.add_argument("--baseline")
    p.add_argument("--raw-dir")
    p.add_argument("--run", action="append", default=[], help="a new full-span run (8)")
    p.add_argument("--dev-run", action="append", default=[], help="a scored development run (8)")
    p.add_argument("--preview-out")
    p.add_argument("--preview")
    p.add_argument("--approved-sha")
    try:
        a = p.parse_args(argv)
    except SystemExit as err:
        return 0 if err.code == 0 else 2
    try:
        if a.preview_reference == a.score:
            raise ValueError("choose one of --preview-reference or --score")
        if not (a.baseline and a.raw_dir):
            raise ValueError("--baseline and --raw-dir are required")
        runs, run_paths = _collect(a.run)
        dev_runs, dev_paths = _collect(a.dev_run)
        baseline = _read(a.baseline)
        configs = frozen_configs()
        paths = {"baseline": Path(a.baseline), "runs": run_paths, "devRuns": dev_paths, "devRunObjs": dev_runs}
        CANDLE_SHA.clear()
        if a.preview_reference:
            if not a.preview_out:
                raise ValueError("--preview-out is required")
            report, pv = stages_1_to_4(runs, dev_runs, baseline, a.raw_dir, configs)
            doc = {"checks": [list(c) for c in report["checks"]], "runIds": {}, "inputs": fingerprints(paths),
                   "identities": {}, "counts": {}, "states": {}, "changed": {}}
            if pv is not None:
                doc = preview_document(report, pv, paths, runs)
            Path(a.preview_out).write_text(json.dumps(doc, indent=1), encoding="utf-8")
            if not report["ok"]:
                print("\n".join(f"{c[0]}: {c[1]} {c[2]}" for c in report["checks"]))
                return 1
            print(render_preview(doc, sha256(a.preview_out)))
            return 0
        if not (a.preview and a.approved_sha):
            raise ValueError("--score needs --preview and --approved-sha")
        report = {"checks": [], "ok": False}
        problems, doc = approval_problems(a.preview, a.approved_sha, paths)
        report["checks"].append(check("approved preview file and input fingerprints unchanged", problems, "match"))
        if problems:
            print(render_score(report))
            return 1
        r14, pv = stages_1_to_4(runs, dev_runs, baseline, a.raw_dir, configs)
        report["checks"] += r14["checks"]
        cand = {d: s for d, s in CANDLE_SHA.items()}
        same = pv is not None and e15.json_norm(pv["identities"]) == e15.json_norm(doc["identities"]) \
            and e15.json_norm(pv["counts"]) == e15.json_norm(doc["counts"]) and cand == doc["inputs"]["candles"]
        report["checks"].append(check("regenerated preview and candle fingerprints equal the approved preview",
                                      [] if same else ["the regenerated preview or a candle file differs"], "identical"))
        if not r14["ok"] or not same:
            print(render_score(report))
            return 1
        report["checks"] += stage5(runs, pv, r14["context"]["idsNew"], r14["context"]["eRows"])
        if any(c[1] != "PASS" for c in report["checks"]):
            print(render_score(report))
            return 1
        report["checks"] += stage6(runs, dev_runs, baseline, pv)
        if any(c[1] != "PASS" for c in report["checks"]):
            print(render_score(report))
            return 1
        report["periods"] = score_periods(runs, pv["identities"], pv)
        report["ok"] = True
        print(render_score(report))
        return 0
    except d10.ReadGuardError as err:
        print(f"error: {err}", file=sys.stderr)
        return 1
    except (OSError, ValueError, KeyError, TypeError) as err:
        print(f"error: {type(err).__name__}: {err}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
