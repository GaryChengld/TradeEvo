#!/usr/bin/env python3
"""M003 / E015: the cross-market non-confirmation veto against version 3 (development dates only).

Two modes.

--preview: entry-time only. Replays the D015 baseline's development trace with the E015 veto (a side loses 10
points when VIX and ADD both moved against it over 15 minutes) and prints counts; writes the day-by-day entry
identities (v3 and expected E015) to --identities-out for the formal check. No P&L is read.

Full mode: the 8 development runs (v3 and E015 in the cells (1,1), (0.6,0.6), (0.6,1.0), (1.0,0.6)). Stages, each
only if the previous passed:
  1. run checks (dates exactly 2026-04-01..08-31, clean commit, hashes, configs), and the entry identities: the
     (1,1) runs against the preview, trade by trade, then every other cell against its own (1,1) run, plus the
     traced veto steps. Only identity fields are read.
  2. scoring: control reproduction of the D015 baseline (P&L included), the three-way decomposition (v3,
     v3 - vetoed, E015) in every cell, criteria 1-7 and the verdict.

Design: strategies/odte-spx-credit-spread/research/M003-dynamic-behaviour.md (revision 1).
Exit code: 0 = all checks pass (whatever the verdict), 1 = a check failed, 2 = usage or IO error.
"""
import argparse
import importlib.util
import json
import math
import sys
from collections import Counter
from pathlib import Path


def _load(name, filename):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(filename))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


cmp = _load("compare_entry_candidate", "compare-entry-candidate.py")

ROOT = Path(__file__).resolve().parent.parent / "strategies" / "odte-spx-credit-spread"
V3_CONFIG = ROOT / "odte-spx-credit-spread.json"
E015_CONFIG = ROOT / "experiments" / "E015" / "odte-spx-credit-spread-v15.json"
DEV = ("2026-04-01", "2026-08-31")
CELLS = [(1.0, 1.0), (0.6, 0.6), (0.6, 1.0), (1.0, 0.6)]
WINDOW = ("10:00:00", "15:00:00")
VETO_RULES = {"PUT": "put-cross-divergence", "CALL": "call-cross-divergence"}
IDENTITY_KEYS = ("date", "entryTime", "side", "shortStrike", "longStrike")
FREE_SETTINGS = ("trace", "priceScenario")
NEAR_EM = 0.5
UNCHANGED_FIELDS = ("entryFill", "exitTime", "exitReason", "netPnl")
MIN_CHANGED = 5
# The spec's trace expectation (user's replay, 2026-12-02); a difference stops the work before any P&L is read.
EXPECTED = {"trades": 69, "changed": 7, "same side": 5, "other side": 2, "added": 0, "earlier": 0, "tie breaks": 0,
            "delay": (5, 20)}


def _num(v):
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) else None


def veto(side, facts):
    """The E015 rule: True when VIX and ADD both moved against the side over 15 minutes (strict; missing = no)."""
    vix, add = _num((facts or {}).get("vixChange15mPct")), _num((facts or {}).get("addChange15m"))
    if vix is None or add is None:
        return False
    return (vix > 0 and add < 0) if side == "PUT" else (vix < 0 and add > 0)


def _dev(date):
    return isinstance(date, str) and DEV[0] <= date <= DEV[1]


# ---------------------------------------------------------------- preview: replay of the v3 trace

def replay_day(rows, threshold, slippage, use_veto, window=WINDOW):
    """The first entry of one day under v3's entry checks, with the vetoed side's score lowered by 10."""
    for r in sorted(rows, key=lambda x: x["time"]):
        reason = r.get("reason") or ""
        if not window[0] <= r["time"] <= window[1] or reason.startswith(("DATA_ERROR", "GATE_FAILED")):
            continue
        if any(((r.get("quality") or {}).get(k) or {}).get("status") != "VALID" for k in ("spx", "vix", "add", "walls")):
            continue
        call0, put0 = r["callScore"], r["putScore"]
        call = call0 - (10 if use_veto and veto("CALL", r.get("facts")) else 0)
        put = put0 - (10 if use_veto and veto("PUT", r.get("facts")) else 0)
        cp, pp = call >= threshold, put >= threshold
        if not (cp or pp) or (cp and pp and call == put):
            continue
        side = "CALL" if cp and (not pp or call > put) else "PUT"
        c = ((r.get("candidates") or {}).get(side.lower())) or {}
        if _num(c.get("price")) is None or c["price"] - slippage <= 0:
            continue
        return {"time": r["time"], "side": side, "shortStrike": c["shortStrike"], "longStrike": c["longStrike"],
                "tieBreak": call0 == put0 and call0 >= threshold}
    return None


def _ident(e):
    return None if e is None else [e["time"], e["side"], e["shortStrike"], e["longStrike"]]


class DuplicateDateError(ValueError):
    """Two trades on one date: the date-keyed identities would hide one of them."""


def identities(trades):
    """{date: [entryTime, side, shortStrike, longStrike]} from identity fields only; a repeated date is refused."""
    out = {}
    for t in trades:
        if t["date"] in out:
            raise DuplicateDateError(f"duplicate entry date {t['date']}")
        out[t["date"]] = [t["entryTime"], t["side"], t["shortStrike"], t["longStrike"]]
    return out


def _ids(trades, label, problems):
    try:
        return identities(trades)
    except DuplicateDateError as e:
        problems.append(f"{label}: {e}")
        return {}


def compare_identities(expected, actual, label):
    problems = []
    for d in sorted(set(expected) | set(actual)):
        if expected.get(d) != actual.get(d):
            problems.append(f"{label} {d}: expected {expected.get(d)}, got {actual.get(d)}")
    return problems


def classify_day(v, e):
    if v == e:
        return "unchanged"
    if v is None:
        return "added"
    if e is None:
        return "vetoed, no trade"
    if e[0] < v[0]:
        return "earlier"
    if e[0] == v[0]:
        return "other side, same step" if e[1] != v[1] else "changed strikes, same step"
    return "later, same side" if e[1] == v[1] else "later, other side"


def preview(base):
    s = base["strategy"]["settings"]
    threshold, slippage = s["scoreThreshold"], s["slippage"]
    rows = {}
    for r in base["details"]["trace"]:
        if _dev(r.get("date")):
            rows.setdefault(r["date"], []).append(r)
    trades = [t for t in base["details"]["trades"] if _dev(t.get("date"))]
    v3_ids = identities(trades)
    dates = sorted(rows)
    ids = {"v3": {}, "e015": {}, "devDates": dates}
    problems, classes, ties = [], Counter(), []
    for d in dates:
        v = _ident(replay_day(rows[d], threshold, slippage, use_veto=False))
        e_entry = replay_day(rows[d], threshold, slippage, use_veto=True)
        e = _ident(e_entry)
        if v != v3_ids.get(d):
            problems.append(f"{d}: replay {v} != v3 trade {v3_ids.get(d)}")
        ids["v3"][d], ids["e015"][d] = v3_ids.get(d), e
        classes[classify_day(v3_ids.get(d), e)] += 1
        if e_entry and e_entry["tieBreak"]:
            ties.append([d, e_entry["time"], e_entry["side"]])
    by_step = {(r["date"], r["time"]): r for d in dates for r in rows[d]}
    vetoed = [t for t in trades if veto(t["side"], (by_step.get((t["date"], t["entryTime"])) or {}).get("facts"))]
    at10 = [by_step[(d, "10:00:00")] for d in dates if (d, "10:00:00") in by_step]
    counts = {"development days": len(dates), "v3 trades": len(trades),
              "E015 trades": sum(1 for d in dates if ids["e015"][d]),
              "vetoed v3 entry steps": len(vetoed), "of them at 10:00": sum(t["entryTime"] == "10:00:00" for t in vetoed),
              **{k: classes.get(k, 0) for k in ("unchanged", "later, same side", "later, other side",
                                                 "other side, same step", "changed strikes, same step",
                                                 "vetoed, no trade", "added", "earlier")},
              "tie breaks": len(ties),
              "10:00 steps where the veto fires (either side)": sum(1 for r in at10 if veto("PUT", r.get("facts"))
                                                                    or veto("CALL", r.get("facts"))),
              "10:00 steps with both facts": sum(1 for r in at10 if _num(r["facts"].get("vixChange15mPct")) is not None
                                                 and _num(r["facts"].get("addChange15m")) is not None),
              "10:00 steps": len(at10)}
    delays = []
    for d in dates:
        v, e = ids["v3"][d], ids["e015"][d]
        if v and e and v != e:
            delays.append(_minutes(e[0]) - _minutes(v[0]))
    counts["delay minutes (changed days with both)"] = sorted(delays)
    ids["tieBreaks"] = ties
    checks = [cmp_check("replay without the veto reproduces every v3 development trade", problems,
                        f"{len(trades)} trades on {len(dates)} days")]
    return {"ok": not problems, "checks": checks, "counts": counts, "identities": ids}


def _minutes(t):
    h, mm = t.split(":")[:2]
    return int(h) * 60 + int(mm)


def cmp_check(name, problems, ok_detail):
    if not problems:
        return (name, "PASS", ok_detail)
    return (name, "FAIL", f"{len(problems)} problem(s): " + "; ".join(problems[:20]))


# ---------------------------------------------------------------- full mode

def _run(runs, arm, cell):
    return runs[arm][None if cell == CELLS[0] else cell]


def _strip(cfg):
    settings = {k: v for k, v in cfg["settings"].items() if k not in FREE_SETTINGS}
    return {k: cfg.get(k) for k in ("id", "version", "strategyClass", "dataset", "rules")} | {"settings": settings}


def run_checks(runs, v3_config, e015_config):
    problems = []
    first = _run(runs, "v3", CELLS[0])["manifest"]
    for arm, cfg, version in (("v3", v3_config, 3), ("e015", e015_config, 15)):
        for cell in CELLS:
            r = _run(runs, arm, cell)
            where = f"{arm} {cell}"
            if (r.get("startDate"), r.get("endDate")) != DEV:
                problems.append(f"{where}: period {r.get('startDate')}..{r.get('endDate')} is not {DEV[0]}..{DEV[1]}")
            mf = r["manifest"]
            if mf.get("engineDirty") is not False:
                problems.append(f"{where}: dirty engine")
            for k in ("engineCommit", "dataHash"):
                if mf.get(k) != first.get(k):
                    problems.append(f"{where}: {k} differs")
            if mf["assumptions"].get("pricingHash") != first["assumptions"].get("pricingHash"):
                problems.append(f"{where}: pricingHash differs")
            ps = mf["assumptions"].get("priceScenario")
            got = None if ps is None else (ps["entryMultiplier"], ps["markMultiplier"])
            if got != (None if cell == CELLS[0] else cell):
                problems.append(f"{where}: priceScenario {got}")
            if r["strategy"].get("version") != version:
                problems.append(f"{where}: version {r['strategy'].get('version')}")
            if _strip(r["strategy"]) != _strip(cfg):
                problems.append(f"{where}: strategy differs from its config beyond trace and priceScenario")
            if [t for t in r["details"]["trades"] if not _dev(t["date"])]:
                problems.append(f"{where}: trade outside the development period")
            data_dates = r.get("dataDates") or []
            if not data_dates or [d for d in data_dates if not _dev(d)]:
                problems.append(f"{where}: dataDates empty or outside the development period")
            if [x for x in r["details"].get("trace") or [] if not _dev(x.get("date"))]:
                problems.append(f"{where}: trace row outside the development period")
    return problems


def trace_veto_problems(e015_base, threshold):
    problems = []
    for r in e015_base["details"].get("trace") or []:
        if not WINDOW[0] <= r["time"] <= WINDOW[1]:
            continue
        for side, rule in VETO_RULES.items():
            fired = veto(side, r.get("facts"))
            result = (r.get("ruleResults") or {}).get(rule)
            score = r["putScore"] if side == "PUT" else r["callScore"]
            if fired and (result != "TRUE" or score >= threshold):
                problems.append(f"{r['date']} {r['time']} {side}: veto expected, rule {result}, score {score}")
            if result == "TRUE" and not fired:
                problems.append(f"{r['date']} {r['time']} {side}: rule TRUE but the facts do not veto")
    return problems


def day_pnl(trades, date):
    day = [t for t in trades if t["date"] == date]
    if any(t.get("netPnl") is None for t in day):
        return None
    return math.fsum(t["netPnl"] for t in day)


def metrics(trades):
    resolved = [t for t in trades if t.get("netPnl") is not None]
    wins = [t["netPnl"] for t in resolved if t["netPnl"] > 0]
    losses = [t["netPnl"] for t in resolved if t["netPnl"] < 0]
    streak = best = 0
    for t in sorted(resolved, key=lambda x: (x["date"], x["entryTime"])):
        streak = streak + 1 if t["netPnl"] < 0 else 0
        best = max(best, streak)
    net = math.fsum(t["netPnl"] for t in resolved)
    return {"trades": len(trades), "unresolved": len(trades) - len(resolved), "netPnl": net,
            "winRate": len(wins) / len(resolved) if resolved else None,
            "avgWin": math.fsum(wins) / len(wins) if wins else None,
            "avgLoss": math.fsum(losses) / len(losses) if losses else None,
            "expectancy": net / len(resolved) if resolved else None,
            "profitFactor": cmp.profit_factor(resolved), "maxDrawdown": cmp.max_drawdown(resolved),
            "maxLosingStreak": best, "exits": dict(Counter(t.get("exitReason") for t in trades)),
            "bySide": {s: (sum(1 for t in trades if t["side"] == s),
                           math.fsum(t["netPnl"] for t in resolved if t["side"] == s)) for s in ("CALL", "PUT")}}


def _near(trades):
    obs = [t for t in trades if t.get("distanceAt60mEm") is not None]
    return sum(1 for t in obs if t["distanceAt60mEm"] <= NEAR_EM), len(obs), len(trades) - len(obs)


def _itm(trades):
    obs = [t for t in trades if t.get("closeOtm") is not None]
    return sum(1 for t in obs if t["closeOtm"] is False), len(obs), len(trades) - len(obs)


def json_norm(x):
    return json.loads(json.dumps(x))


def _pf(x):
    return math.inf if x is None else x


def expectation_problems(counts, expected):
    c = counts
    got = {"trades": c["E015 trades"], "changed": c["later, same side"] + c["later, other side"]
           + c["other side, same step"] + c["changed strikes, same step"] + c["vetoed, no trade"] + c["added"]
           + c["earlier"], "same side": c["later, same side"], "other side": c["later, other side"],
           "added": c["added"], "earlier": c["earlier"], "tie breaks": c["tie breaks"]}
    problems = [f"{k}: expected {expected[k]}, got {got[k]}" for k in got if got[k] != expected[k]]
    if c["v3 trades"] != expected["trades"]:
        problems.append(f"v3 trades: expected {expected['trades']}, got {c['v3 trades']}")
    other = c["other side, same step"] + c["changed strikes, same step"] + c["vetoed, no trade"]
    if other:
        problems.append(f"{other} changed day(s) not delayed")
    delays = c["delay minutes (changed days with both)"]
    lo, hi = expected["delay"]
    if delays and (min(delays) < lo or max(delays) > hi):
        problems.append(f"delays {delays} outside {lo}-{hi} minutes")
    return problems


def analyse(runs, preview_ids, baseline, v3_config, e015_config, min_changed=MIN_CHANGED, expected=EXPECTED):
    report = {"ok": False, "checks": []}
    checks = report["checks"]
    checks.append(cmp_check("runs: development period, clean commit, hashes, configs",
                            run_checks(runs, v3_config, e015_config), "8 runs"))
    traces = [f"{arm} (1,1) run has no trace" for arm in ("v3", "e015")
              if not _run(runs, arm, CELLS[0])["details"].get("trace")]
    checks.append(cmp_check("both (1,1) runs carry a trace", traces, "v3 and E015 traced"))
    pv = preview(baseline)
    file_problems = [] if pv["ok"] else ["the preview replay does not reproduce the baseline's v3 trades"]
    for k in ("v3", "e015", "devDates", "tieBreaks"):
        if json_norm(pv["identities"].get(k)) != json_norm(preview_ids.get(k)):
            file_problems.append(f"identities file '{k}' differs from the preview regenerated from --baseline")
    checks.append(cmp_check("identities file equals the preview regenerated from the baseline", file_problems,
                            "identical"))
    checks.append(cmp_check("preview matches the spec's trace expectation",
                            expectation_problems(pv["counts"], expected),
                            f"{pv['counts']['E015 trades']} trades; changed days delayed "
                            f"{pv['counts']['delay minutes (changed days with both)']} minutes; no tie break"))
    report["tieBreaks"] = pv["identities"]["tieBreaks"]
    report["previewCounts"] = pv["counts"]
    if any(c[1] != "PASS" for c in checks):
        return report
    preview_ids = pv["identities"]
    # stage 1: entry identities only
    dup = []
    idv = _ids(_run(runs, "v3", CELLS[0])["details"]["trades"], "v3 (1,1)", dup)
    ide = _ids(_run(runs, "e015", CELLS[0])["details"]["trades"], "e015 (1,1)", dup)
    cell_ids = {(arm, cell): _ids(_run(runs, arm, cell)["details"]["trades"], f"{arm} {cell}", dup)
                for arm in ("v3", "e015") for cell in CELLS[1:]}
    checks.append(cmp_check("at most one trade per date in every run", dup, "8 runs"))
    if dup:
        return report
    checks.append(cmp_check("v3 (1,1) entries equal the preview, trade by trade",
                            compare_identities(preview_ids["v3"], idv, "v3"), f"{len(idv)} trades"))
    checks.append(cmp_check("E015 (1,1) entries equal the preview, trade by trade",
                            compare_identities(preview_ids["e015"], ide, "E015"), f"{len(ide)} trades"))
    cell_problems = []
    for arm, base_ids in (("v3", idv), ("e015", ide)):
        for cell in CELLS[1:]:
            cell_problems += compare_identities(base_ids, cell_ids[(arm, cell)], f"{arm} {cell}")
    checks.append(cmp_check("every other cell's entries equal its own (1,1) run", cell_problems, "6 cell runs"))
    threshold = e015_config["settings"]["scoreThreshold"]
    checks.append(cmp_check("traced E015 veto steps: rule TRUE and the side below the threshold",
                            trace_veto_problems(_run(runs, "e015", CELLS[0]), threshold), "every veto step"))
    dates = preview_ids["devDates"]
    changed = [d for d in dates if preview_ids["v3"].get(d) != preview_ids["e015"].get(d)]
    v3_base = _run(runs, "v3", CELLS[0])
    trace = {(r["date"], r["time"]): r for r in v3_base["details"]["trace"]}
    vetoed = {t["date"] for t in v3_base["details"]["trades"]
              if veto(t["side"], (trace.get((t["date"], t["entryTime"])) or {}).get("facts"))}
    if not report["tieBreaks"]:
        checks.append(cmp_check("vetoed v3 entries are exactly the changed days (no tie break)",
                                [] if vetoed == set(changed) else
                                [f"vetoed {sorted(vetoed)} vs changed {sorted(changed)}"], f"{len(vetoed)} days"))
    report["entriesAt10"] = {"v3": sum(1 for v in idv.values() if v[0] == "10:00:00"),
                             "E015": sum(1 for v in ide.values() if v[0] == "10:00:00")}
    report["identity"] = {"changed": [(d, preview_ids["v3"].get(d), preview_ids["e015"].get(d),
                                       classify_day(preview_ids["v3"].get(d), preview_ids["e015"].get(d)))
                                      for d in changed]}
    if any(c[1] != "PASS" for c in checks):
        return report
    # stage 2: P&L
    base_trades = [t for t in baseline["details"]["trades"] if _dev(t["date"])]
    v3_trades = _run(runs, "v3", CELLS[0])["details"]["trades"]
    repro = []
    key = lambda t: (t["date"], t["entryTime"], t["side"], t["shortStrike"], t["longStrike"], t.get("netPnl"))
    if sorted(map(key, base_trades), key=str) != sorted(map(key, v3_trades), key=str):
        repro.append("the v3 (1,1) run's trades differ from the D015 baseline's development trades")
    checks.append(cmp_check("control reproduces the D015 baseline's development trades (with P&L)", repro,
                            f"{len(v3_trades)} trades"))
    if repro:
        return report
    unchanged_problems = []
    for cell in CELLS:
        vt = {t["date"]: t for t in _run(runs, "v3", cell)["details"]["trades"]}
        et = {t["date"]: t for t in _run(runs, "e015", cell)["details"]["trades"]}
        for d in dates:
            if d in changed or (d not in vt and d not in et):
                continue
            a, b = vt.get(d), et.get(d)
            diff = [k for k in UNCHANGED_FIELDS if a is None or b is None or a.get(k) != b.get(k)]
            if diff:
                unchanged_problems.append(f"{cell} {d}: {', '.join(diff)}")
    checks.append(cmp_check("unchanged days: v3 and E015 equal in entry fill, exit time, exit reason and net P&L, "
                            "in every cell", unchanged_problems, f"{len(dates) - len(changed)} unchanged days x 4 cells"))
    if unchanged_problems:
        return report
    report["vetoedDates"] = sorted(vetoed)
    arms = {}
    for cell in CELLS:
        v = _run(runs, "v3", cell)["details"]["trades"]
        e = _run(runs, "e015", cell)["details"]["trades"]
        arms[cell] = {"v3": metrics(v), "v3 - vetoed": metrics([t for t in v if t["date"] not in vetoed]),
                      "E015": metrics(e)}
    report["arms"] = arms
    vb, eb = v3_trades, _run(runs, "e015", CELLS[0])["details"]["trades"]
    rows, better, worse, unresolved = [], 0, 0, []
    for d in changed:
        pv, pe = day_pnl(vb, d), day_pnl(eb, d)
        tv = next((t for t in vb if t["date"] == d), None)
        te = next((t for t in eb if t["date"] == d), None)
        rows.append({"date": d, "v3": preview_ids["v3"].get(d), "e015": preview_ids["e015"].get(d),
                     "class": classify_day(preview_ids["v3"].get(d), preview_ids["e015"].get(d)),
                     "v3Exit": tv and tv.get("exitReason"), "e015Exit": te and te.get("exitReason"),
                     "v3Pnl": pv, "e015Pnl": pe})
        if pv is None or pe is None:
            unresolved.append(d)
        elif pe > pv:
            better += 1
        elif pe < pv:
            worse += 1
    report["changed"] = rows
    a0 = arms[CELLS[0]]
    kv, nv, mv = _near(vb)
    ke, ne, me = _near(eb)
    missing_changed = [t["date"] for t in vb + eb if t["date"] in changed and t.get("distanceAt60mEm") is None]
    report["guards"] = {"near60": {"v3": (kv, nv, mv), "E015": (ke, ne, me)},
                        "itm": {"v3": _itm(vb), "E015": _itm(eb)}}
    crit = {
        1: (a0["E015"]["netPnl"] > a0["v3"]["netPnl"],
            f"net P&L E015 {a0['E015']['netPnl']:.2f} vs v3 {a0['v3']['netPnl']:.2f}"),
        2: (sum(arms[c]["E015"]["netPnl"] >= arms[c]["v3"]["netPnl"] for c in CELLS) >= 3,
            f"E015 not below v3 in {sum(arms[c]['E015']['netPnl'] >= arms[c]['v3']['netPnl'] for c in CELLS)} of 4 cells"),
        3: (_pf(a0["E015"]["profitFactor"]) >= _pf(a0["v3"]["profitFactor"]),
            f"profit factor E015 {_fmt(a0['E015']['profitFactor'])} vs v3 {_fmt(a0['v3']['profitFactor'])}"),
        4: (a0["E015"]["maxDrawdown"] <= a0["v3"]["maxDrawdown"],
            f"max drawdown E015 {a0['E015']['maxDrawdown']:.2f} vs v3 {a0['v3']['maxDrawdown']:.2f}"),
        5: (5 * a0["E015"]["trades"] >= 4 * a0["v3"]["trades"],
            f"trades E015 {a0['E015']['trades']} vs v3 {a0['v3']['trades']} (floor 80 %)"),
        6: (better > worse and not unresolved,
            f"changed days {len(changed)}: better {better}, worse {worse}, ties {len(changed) - better - worse - len(unresolved)}"
            + (f"; unresolved {unresolved}" if unresolved else "")),
        7: (ne > 0 and nv > 0 and cmp.compare_fractions(ke, ne, kv, nv) <= 0 and not missing_changed,
            f"near at 60 min: E015 {ke}/{ne} (missing {me}) vs v3 {kv}/{nv} (missing {mv})"
            + (f"; missing on changed days {sorted(set(missing_changed))}" if missing_changed else "")),
    }
    report["criteria"] = {k: {"pass": bool(p), "detail": dt} for k, (p, dt) in crit.items()}
    if len(changed) < min_changed:
        verdict = "INSUFFICIENT"
    elif not crit[1][0] or worse > better:
        verdict = "REJECTED"
    elif all(p for p, _ in crit.values()):
        verdict = "PENDING_VALIDATION"
    else:
        verdict = "INCONCLUSIVE"
    report["verdict"] = verdict
    report["ok"] = True
    return report


# ---------------------------------------------------------------- render and CLI

def _fmt(x, digits=2):
    if x is None:
        return "-"
    if isinstance(x, float):
        return f"{x:.{digits}f}"
    return str(x)


def _table(headers, rows):
    out = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return out + [""]


def render_preview(rep):
    out = ["# E015 preview (entry-time only, development dates; no P&L)", "", "## Checks", ""]
    out += _table(["Check", "Result", "Detail"], [list(c) for c in rep["checks"]])
    out += ["## Counts", ""]
    out += _table(["Count", "Value"], [[k, v] for k, v in rep["counts"].items()])
    ids = rep["identities"]
    rows = [[d, ids["v3"][d], ids["e015"][d], classify_day(ids["v3"][d], ids["e015"][d])]
            for d in ids["devDates"] if ids["v3"][d] != ids["e015"][d]]
    out += ["## Changed days (entry identities)", ""]
    out += _table(["Date", "v3", "E015", "Class"], rows) if rows else ["None.", ""]
    return "\n".join(out) + "\n"


def render(rep):
    out = ["# E015 cross-market non-confirmation veto vs v3 (development dates only)", "", "## Checks", ""]
    out += _table(["Check", "Result", "Detail"], [list(c) for c in rep["checks"]])
    out.append(f"Checks: {'PASS' if rep['ok'] else 'FAIL'}")
    out.append("")
    if "identity" in rep:
        out += ["## Changed days (entry identity)", ""]
        out += _table(["Date", "v3", "E015", "Class"], [list(r) for r in rep["identity"]["changed"]])
    out += ["## Tie breaks (veto turned a v3 tie into an entry)", ""]
    out += (_table(["Date", "Step", "Side"], rep["tieBreaks"]) if rep.get("tieBreaks") else ["None.", ""])
    if not rep["ok"]:
        out.append("A check failed: no P&L is read or shown.")
        return "\n".join(out) + "\n"
    out.append(f"Vetoed v3 entries (removed in 'v3 - vetoed'): {', '.join(rep['vetoedDates'])}")
    out.append("")
    for cell in CELLS:
        out += [f"## Pricing cell (entry, mark) = {cell}" + (" (base)" if cell == CELLS[0] else ""), ""]
        rows = []
        for arm, x in rep["arms"][cell].items():
            rows.append([arm, x["trades"], x["unresolved"], _fmt(x["netPnl"]), _fmt(x["winRate"], 3),
                         _fmt(x["avgWin"]), _fmt(x["avgLoss"]), _fmt(x["expectancy"]), _fmt(x["profitFactor"], 3),
                         _fmt(x["maxDrawdown"]), x["maxLosingStreak"],
                         ", ".join(f"{k} {v}" for k, v in sorted(x["exits"].items(), key=str)),
                         ", ".join(f"{s} {n} / {_fmt(p)}" for s, (n, p) in x["bySide"].items())])
        out += _table(["Arm", "Trades", "Unresolved", "Net P&L", "Win rate", "Avg win", "Avg loss", "Expectancy",
                       "Profit factor", "Max drawdown", "Max losing streak", "Exits", "By side (trades / net)"], rows)
    out += ["## Changed days (base cell)", ""]
    out += _table(["Date", "Class", "v3 entry", "E015 entry", "v3 exit", "E015 exit", "v3 P&L", "E015 P&L"],
                  [[r["date"], r["class"], r["v3"], r["e015"], r["v3Exit"], r["e015Exit"], _fmt(r["v3Pnl"]),
                    _fmt(r["e015Pnl"])] for r in rep["changed"]])
    out += ["## Path guards (base cell): events / observable / missing", ""]
    g = rep["guards"]
    out += _table(["Guard", "v3", "E015"],
                  [["near the short strike at 60 min (<= 0.5 EM)", *("{}/{} (missing {})".format(*g["near60"][a])
                                                                       for a in ("v3", "E015"))],
                   ["in the money at the close", *("{}/{} (missing {})".format(*g["itm"][a]) for a in ("v3", "E015"))]])
    out += [f"Entries at 10:00: v3 {rep['entriesAt10']['v3']}, E015 {rep['entriesAt10']['E015']}; 10:00 steps "
            f"where the veto fires: {rep['previewCounts']['10:00 steps where the veto fires (either side)']}", ""]
    out += ["## Criteria (development, fixed before the run)", ""]
    out += _table(["#", "Pass", "Detail"], [[k, "yes" if c["pass"] else "no", c["detail"]]
                                           for k, c in rep["criteria"].items()])
    out.append(f"Verdict: **{rep['verdict']}**")
    return "\n".join(out) + "\n"


def _read(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def main(argv):
    p = argparse.ArgumentParser(prog="e015-cross-divergence.py", description=__doc__.split("\n")[0])
    p.add_argument("--preview", action="store_true")
    p.add_argument("--control", help="preview: the D015 baseline run")
    p.add_argument("--identities-out", help="preview: where to write the day-by-day entry identities")
    p.add_argument("--baseline", help="full: the D015 baseline run")
    p.add_argument("--identities", help="full: the preview's identities file")
    p.add_argument("--v3", help="full: v3 (1,1) run")
    p.add_argument("--e015", help="full: E015 (1,1) run")
    p.add_argument("--v3-cell", action="append", default=[], help="full: v3 cell run (three)")
    p.add_argument("--e015-cell", action="append", default=[], help="full: E015 cell run (three)")
    try:
        a = p.parse_args(argv)
    except SystemExit as e:
        return 0 if e.code == 0 else 2
    try:
        if a.preview:
            if not a.control or not a.identities_out:
                raise ValueError("--preview needs --control and --identities-out")
            rep = preview(_read(a.control))
            Path(a.identities_out).write_text(json.dumps(rep["identities"], indent=1), encoding="utf-8")
            print(render_preview(rep))
            return 0 if rep["ok"] else 1
        if not all((a.baseline, a.identities, a.v3, a.e015)) or len(a.v3_cell) != 3 or len(a.e015_cell) != 3:
            raise ValueError("full mode needs --baseline, --identities, --v3, --e015 and three of each cell")
        runs = {"v3": {None: _read(a.v3)}, "e015": {None: _read(a.e015)}}
        for arm, files in (("v3", a.v3_cell), ("e015", a.e015_cell)):
            for f in files:
                r = _read(f)
                ps = r["manifest"]["assumptions"].get("priceScenario")
                cell = None if ps is None else (ps["entryMultiplier"], ps["markMultiplier"])
                if cell not in CELLS[1:] or cell in runs[arm]:
                    raise ValueError(f"{f}: unexpected or duplicate price scenario {cell}")
                runs[arm][cell] = r
        rep = analyse(runs, _read(a.identities), _read(a.baseline), v3_config=_read(V3_CONFIG),
                      e015_config=_read(E015_CONFIG))
        print(render(rep))
        return 0 if rep["ok"] else 1
    except (OSError, ValueError, KeyError, TypeError) as e:
        print(f"error: {type(e).__name__}: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
