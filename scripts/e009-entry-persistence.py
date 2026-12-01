#!/usr/bin/env python3
"""Check the E009 entry-persistence runs and build the tables, criteria 1-6 and a verdict per candidate.

Usage: python scripts/e009-entry-persistence.py --control V3.json --candidate V5.json --candidate V6.json
           --cell FILE [--cell FILE ...]
Exit code: 0 = all checks pass (whatever the verdicts), 1 = a check failed, 2 = usage or IO error.

--control and --candidate are the identity-pricing runs (no priceScenario, trace on). Each --cell is a
pricing-cell run (a = b in {0.6, 0.8, 1.2}); its strategy and priceScenario are read from the file. The twelve
runs are version 3 (control), 9a (version 5) and 9b (version 6), each at identity and in three cells. The rules
(day classification, matched trades, criteria 1-6, missing data, reference downgrade) are fixed in
strategies/odte-spx-credit-spread/experiments/E009-entry-persistence.md. No verdict is printed unless every
check passes. Shared helpers come from scripts/compare-entry-candidate.py (E005).
"""
import argparse
import importlib.util
import json
import math
import sys
from collections import Counter
from pathlib import Path

_spec = importlib.util.spec_from_file_location("compare_entry_candidate",
                                               Path(__file__).with_name("compare-entry-candidate.py"))
cmp = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cmp)

PERIODS = cmp.PERIODS
CELLS = cmp.CELL_VALUES
SCENARIOS = [None] + [(a, a) for a in CELLS]
LABELS = ["control", "9a", "9b"]
EXPECTED_VERSIONS = {"control": 3, "9a": 5, "9b": 6}
CONFIRMATION_KEYS = ("entryConfirmationSteps", "entryConfirmationPreWindow")
FREE_SETTINGS = CONFIRMATION_KEYS + ("trace", "priceScenario")
MIN_KEPT = (3, 4)  # criterion 4: at least 75 % of the control trades, by cross-multiplication
MIN_REMOVED = 5  # criterion 6 is not testable with fewer removed trades
HORIZON_KEYS = [("30", "30 min"), ("60", "60 min"), ("120", "120 min"), ("close", "close distance")]
ENTRY_DIRECTION = {"BEAR_CALL": "CALL", "BULL_PUT": "PUT"}


# ---------------------------------------------------------------- helpers

def trades_of(run):
    return run["details"]["trades"]


def days_of(run):
    return run["details"].get("days") or []


def settings_of(run):
    return run["strategy"]["settings"]


def label_of(run):
    s = settings_of(run)
    steps, pre = s.get("entryConfirmationSteps"), s.get("entryConfirmationPreWindow")
    if steps is None and pre is None:
        return "control"
    if steps == 2 and pre is True:
        return "9a"
    if steps == 2 and pre is False:
        return "9b"
    return f"other(steps={steps}, preWindow={pre})"


def trade_key(t):
    return (t["date"], t["entryTime"], t["side"], t["shortStrike"], t["longStrike"])


def shift(time, minutes):
    h, m, s = (int(x) for x in time.split(":"))
    total = h * 60 + m + minutes
    return f"{total // 60:02d}:{total % 60:02d}:{s:02d}"


def minutes_between(first, second):
    a, b = (sum(int(x) * f for x, f in zip(t.split(":"), (60, 1, 0))) for t in (first, second))
    return b - a


def side_of(direction):
    return ENTRY_DIRECTION.get(direction, direction)


def label_text(scenario):
    return "identity" if scenario is None else f"a=b={scenario[0]}"


def date_in(date, period):
    return period[0] <= date <= period[1]


# ---------------------------------------------------------------- confirmation trace check

def trace_problems(run):
    """Entries of a traced candidate identity run that are not CONFIRMED after an eligible previous step."""
    step = settings_of(run).get("stepMinutes", 5)
    by_time = {}
    for e in run["details"].get("trace") or []:
        by_time.setdefault((e.get("date"), e.get("time")), []).append(e)
    problems = []
    for t in trades_of(run):
        entry = next((e for e in by_time.get((t["date"], t["entryTime"]), []) if e.get("decision") == "OPEN"), None)
        conf = entry.get("confirmation") if entry else None
        if conf is None or conf.get("confirmationStatus") != "CONFIRMED":
            problems.append(f"{t['date']} {t['entryTime']}: not CONFIRMED in the trace")
            continue
        previous = [e for e in by_time.get((t["date"], shift(t["entryTime"], -step)), [])
                    if e.get("decision") == "NO_TRADE" and e.get("confirmation") is not None]
        ok = any((e["confirmation"].get("confirmationCount") or 0) >= 1
                 and side_of(e["confirmation"].get("pendingEntryDirection")) == t["side"]
                 and e.get("reason") in ("AWAITING_CONFIRMATION", "PRE_WINDOW_CONFIRMATION")
                 for e in previous)
        if not ok:
            problems.append(f"{t['date']} {t['entryTime']}: no eligible previous step on the same side "
                            f"{step} minutes earlier")
    return problems


def confirmation_outcomes(run):
    counts = Counter()
    for e in run["details"].get("trace") or []:
        c = e.get("confirmation")
        if c is not None:
            counts[(c.get("confirmationStatus"), c.get("confirmationResetReason") or "")] += 1
    return counts


# ---------------------------------------------------------------- period statistics and criteria

def opened_dates(run, period):
    return {d["date"] for d in days_of(run) if d.get("opened") and date_in(d["date"], period)}


def valid_dates(run, period):
    return {d["date"] for d in days_of(run) if date_in(d["date"], period)}


def period_stats(control, candidate, period):
    c_by = {t["date"]: t for t in trades_of(control) if date_in(t["date"], period)}
    k_by = {t["date"]: t for t in trades_of(candidate) if date_in(t["date"], period)}
    valid = valid_dates(control, period)
    c_open, k_open = opened_dates(control, period), opened_dates(candidate, period)
    classes = {"matched": len(c_open & k_open), "removed": len(c_open - k_open), "added": len(k_open - c_open),
               "none": len(valid - c_open - k_open)}
    c, k = list(c_by.values()), list(k_by.values())
    pairs_list = [(c_by[d], k_by[d]) for d in sorted(c_by) if d in k_by]
    removed = [t for d, t in c_by.items() if d not in k_by]
    kept = [t for t, _ in pairs_list]
    delays = [minutes_between(a["entryTime"], b["entryTime"]) for a, b in pairs_list]
    sides = Counter("same" if b["side"] == a["side"] else "other" for a, b in pairs_list)
    init_diffs = [cmp.initial_em(b) - cmp.initial_em(a) for a, b in pairs_list]
    pairs = {h: cmp.pair_stats(pairs_list, lambda t, f=f: t.get(f), lambda t, f=f: cmp.points(t, f))
             for h, f in cmp.HORIZONS}
    pairs["close"] = cmp.pair_stats(
        pairs_list, lambda t: t.get("closeDistanceEm"),
        lambda t: cmp.points(t, "closeDistanceEm") if t.get("closeDistanceEm") is not None else None)
    pairs["itm"] = cmp.itm_pair_stats(pairs_list)
    cov = {h: {"control": (len(cmp.observed(c, f)), len(c)), "candidate": (len(cmp.observed(k, f)), len(k))}
           for h, f in cmp.HORIZONS}
    near = {"control": cmp.near_counts(c), "candidate": cmp.near_counts(k)}
    itm = {"control": cmp.itm_counts(c), "candidate": cmp.itm_counts(k)}
    init = {"control": cmp.med([cmp.initial_em(t) for t in c]), "candidate": cmp.med([cmp.initial_em(t) for t in k])}

    def group(trades):
        obs = cmp.observed(trades, "distanceAt60mEm")
        return {"n": len(trades), "near": cmp.near_counts(trades), "itm": cmp.itm_counts(trades),
                "med60": cmp.med([t["distanceAt60mEm"] for t in obs])}

    removed_kept = {"removed": group(removed), "kept": group(kept), "validDays": len(valid)}

    enough = lambda cv: cv[1] > 0 and cv[0] * cmp.MIN_COVERAGE[1] >= cmp.MIN_COVERAGE[0] * cv[1]
    p60 = pairs["60"]
    insufficient = (not enough(cov["60"]["control"]) or not enough(cov["60"]["candidate"])
                    or p60["n"] < cmp.MIN_PAIRS)
    n0, n1 = near["control"], near["candidate"]
    crit1 = cmp.compare_fractions(*n1, *n0) if n0[1] and n1[1] else None
    i0, i1 = itm["control"], itm["candidate"]
    crit3 = cmp.compare_fractions(*i1, *i0) if i0[1] and i1[1] else None
    rn, kn = removed_kept["removed"]["near"], removed_kept["kept"]["near"]
    testable6 = len(removed) >= MIN_REMOVED and rn[1] > 0 and kn[1] > 0
    crit6 = cmp.compare_fractions(*rn, *kn) if testable6 else None
    fmt = cmp.fmt
    criteria = {
        1: {"pass": crit1 == -1, "wrong": crit1 == 1, "detail": f"near-strike {n1[0]}/{n1[1]} vs {n0[0]}/{n0[1]}"},
        2: {"pass": p60["better"] > p60["worse"] and (p60["median_em"] or 0) > 0 and (p60["median_pts"] or 0) > 0,
            "wrong": p60["worse"] > p60["better"],
            "detail": f"better {p60['better']}, worse {p60['worse']}, tie {p60['tie']}, median EM "
                      f"{fmt(p60['median_em'])}, median points {fmt(p60['median_pts'], 1)}"},
        3: {"pass": crit3 is not None and crit3 <= 0, "wrong": False,
            "detail": f"in the money at close {i1[0]}/{i1[1]} vs {i0[0]}/{i0[1]}"},
        4: {"pass": len(c) > 0 and len(k) * MIN_KEPT[1] >= MIN_KEPT[0] * len(c), "wrong": False,
            "detail": f"{len(k)} of {len(c)} control trades"},
        5: {"pass": init["control"] is not None and init["candidate"] is not None
            and abs(init["candidate"] - init["control"]) <= cmp.INITIAL_EM_TOLERANCE + 1e-9, "wrong": False,
            "detail": f"median initial distance {fmt(init['candidate'])} vs {fmt(init['control'])} EM"},
        6: {"pass": crit6 is None or crit6 >= 0, "wrong": False,
            "detail": (f"removed trades' version 3 near-strike {rn[0]}/{rn[1]} vs kept {kn[0]}/{kn[1]}"
                       if testable6 else f"not testable: {len(removed)} removed trades with "
                       f"{rn[1]} observed (need {MIN_REMOVED}); does not block")},
    }
    return {"control": c, "candidate": k, "classes": classes, "matchedPairs": pairs_list, "delays": delays,
            "sides": sides, "initDiffs": init_diffs, "pairs": pairs, "coverage": cov, "near": near, "itm": itm,
            "init": init, "criteria": criteria, "insufficient": insufficient, "removedKept": removed_kept,
            "validDays": len(valid)}


def verdict_for(dev, ref):
    crit = dev["criteria"]
    if dev["insufficient"]:
        return "INCONCLUSIVE", None
    if all(crit[n]["pass"] for n in crit):
        downgrade = None
        rn0, rn1 = ref["near"]["control"], ref["near"]["candidate"]
        if rn0[1] and rn1[1] and cmp.compare_fractions(*rn1, *rn0) > 0:
            downgrade = "reference near-strike rate is higher than version 3's"
        elif ref["pairs"]["60"]["worse"] > ref["pairs"]["60"]["better"]:
            downgrade = "reference 60-minute EM distance is worse on more pairs than better"
        return ("INCONCLUSIVE", downgrade) if downgrade else ("PENDING_VALIDATION", None)
    if crit[1]["wrong"] or crit[2]["wrong"]:
        return "REJECTED", None
    return "INCONCLUSIVE", None


# ---------------------------------------------------------------- checks

def analyse(control, candidates, cells, expect_dev_days=None, expect_ref_days=None):
    runs = [control] + list(candidates) + list(cells)
    labelled = [(label_of(r), cmp.scenario_of(r), r) for r in runs]
    index = {}
    for label, scenario, r in labelled:
        index.setdefault((label, scenario), []).append(r)
    checks = []

    def add(name, ok, detail=""):
        checks.append((name, bool(ok), detail))

    def same(name, values):
        distinct = {json.dumps(v, sort_keys=True) for v in values}
        present = all(v is not None for v in values)
        ok = present and len(distinct) == 1
        add(name, ok, "" if ok else "value missing" if not present else f"{len(distinct)} different values")

    manifest = lambda r: r.get("manifest", {})
    same("same engine commit in all runs", [manifest(r).get("engineCommit") for r in runs])
    add("all runs from a clean tree", all(manifest(r).get("engineDirty") is False for r in runs))
    same("same data hash in all runs", [manifest(r).get("dataHash") for r in runs])
    same("same pricing hash in all runs", [manifest(r).get("assumptions", {}).get("pricingHash") for r in runs])

    # the run matrix
    expected = Counter({(label, s): 1 for label in LABELS for s in SCENARIOS})
    found = Counter((label, s) for label, s, _ in labelled)
    identity_ok = all(cmp.scenario_of(r) is None for r in [control] + list(candidates))
    missing = sorted(str(k) for k in expected if found[k] == 0)
    extra = sorted(str(k) for k in found if found[k] > 1 or k not in expected)
    add("run matrix: version 3, 9a and 9b, each at identity pricing and in the three cells, exactly once",
        identity_ok and found == expected,
        f"{len(runs)} runs" + (f"; missing {missing}" if missing else "") + (f"; unexpected {extra}" if extra else "")
        + ("" if identity_ok else "; an identity file has a priceScenario"))

    # configuration
    def comparable(run):
        strategy = json.loads(json.dumps(run["strategy"]))
        strategy.pop("version", None)
        for key in FREE_SETTINGS:
            strategy["settings"].pop(key, None)
        return strategy

    reference = comparable(control)
    add("strategy configs equal except version, entryConfirmationSteps, entryConfirmationPreWindow, trace, "
        "priceScenario", all(comparable(r) == reference for r in runs))
    wrong_settings = [f"{label} v{r['strategy'].get('version')}" for label, _, r in labelled
                      if label not in EXPECTED_VERSIONS or r["strategy"].get("version") != EXPECTED_VERSIONS[label]]
    add("control without confirmation settings (version 3), 9a = (2, true) (version 5), 9b = (2, false) (version 6)",
        not wrong_settings, "; ".join(sorted(set(wrong_settings))))

    # valid dates
    date_sets = [[d.get("date") for d in days_of(r)] for r in runs]
    base = set(date_sets[0])
    add("same valid dates in all runs (from the day summaries)",
        bool(base) and all(len(ds) == len(set(ds)) and set(ds) == base for ds in date_sets),
        "" if base else "no day summaries")
    full = (PERIODS[0][2][0], PERIODS[1][2][1])
    bad_span = [f"{label} {label_text(s)}: {r.get('startDate')}..{r.get('endDate')}" for label, s, r in labelled
                if (r.get("startDate"), r.get("endDate")) != full]
    counts = {"development": len(valid_dates(control, PERIODS[0][2])),
              "reference": len(valid_dates(control, PERIODS[1][2]))}
    wanted = {"development": expect_dev_days, "reference": expect_ref_days}
    bad_counts = [f"{n} valid days {counts[n]} != {e}" for n, e in wanted.items() if e is not None and counts[n] != e]
    add(f"every run covers the full backtest period {full[0]}..{full[1]}"
        + (f" and the control has {expect_dev_days} development and {expect_ref_days} reference valid days"
           if expect_dev_days is not None and expect_ref_days is not None else ""),
        not bad_span and not bad_counts, "; ".join(bad_span[:4] + bad_counts))
    in_any = all(date_in(d, PERIODS[0][2]) or date_in(d, PERIODS[1][2]) for d in base)
    add("every valid day is in the development or reference period", in_any)
    mismatch = [label_text(s) + " " + label for label, s, r in labelled
                if {d["date"] for d in days_of(r) if d.get("opened")} != {t["date"] for t in trades_of(r)}]
    add("day summaries agree with the trades in every run", not mismatch, "; ".join(mismatch[:6]))
    no_pnl = [(label, t.get("date")) for label, _, r in labelled for t in trades_of(r) if t.get("netPnl") is None]
    add("every trade has netPnl", not no_pnl, "; ".join(f"{a} {b}" for a, b in no_pnl[:10]))
    add("at most one trade per date in every run",
        all(len({t["date"] for t in trades_of(r)}) == len(trades_of(r)) for r in runs))

    # control against candidate, per pricing scenario
    def run_of(label, scenario):
        found_runs = index.get((label, scenario))
        return found_runs[0] if found_runs else None

    added, earlier = [], []
    for s in SCENARIOS:
        c = run_of("control", s)
        for label in ("9a", "9b"):
            k = run_of(label, s)
            if c is None or k is None:
                continue
            c_by = {t["date"]: t for t in trades_of(c)}
            for t in trades_of(k):
                ct = c_by.get(t["date"])
                if ct is None:
                    added.append(f"{label} {label_text(s)} {t['date']}")
                elif t["entryTime"] < ct["entryTime"]:
                    earlier.append(f"{label} {label_text(s)} {t['date']}")
    add("candidate has no trade on a version 3 no-trade date (same pricing cell)", not added, "; ".join(added[:6]))
    add("candidate entry not earlier than version 3's on matched dates (same pricing cell)", not earlier,
        "; ".join(earlier[:6]))
    start = f"{control['strategy']['settings'].get('entryStart', '10:00')}:00"
    at_start = [f"{label_text(s)} {t['date']}" for label, s, r in labelled if label == "9b"
                for t in trades_of(r) if t["entryTime"] == start]
    add(f"9b has no {start[:5]} entry", not at_start, "; ".join(at_start[:6]))

    # traced candidate identity runs
    trace_bad = []
    for label in ("9a", "9b"):
        r = run_of(label, None)
        if r is None:
            continue
        if not r["details"].get("trace"):
            trace_bad.append(f"{label}: no trace")
        trace_bad += [f"{label} {p}" for p in trace_problems(r)]
    add("confirmation trace (9a and 9b identity runs): every entry step is CONFIRMED and its previous step is "
        "eligible on the same side, 5 minutes earlier", not trace_bad, "; ".join(trace_bad[:6]))

    # pricing runs against their identity runs
    drift = []
    for label in LABELS:
        identity = run_of(label, None)
        for s in SCENARIOS[1:]:
            r = run_of(label, s)
            if identity is None or r is None:
                continue
            if sorted(map(trade_key, trades_of(identity))) != sorted(map(trade_key, trades_of(r))):
                drift.append(f"{label} {label_text(s)}")
    add("every pricing run matches its identity run on entry date, time, side and strikes", not drift,
        "; ".join(drift))

    # 9a / 9b consistency
    inconsistent = []
    for s in SCENARIOS:
        a, b = run_of("9a", s), run_of("9b", s)
        if a is None or b is None:
            continue
        a_by = {t["date"]: t for t in trades_of(a)}
        b_by = {t["date"]: t for t in trades_of(b)}
        for d in sorted({t["date"] for t in trades_of(a)} | {t["date"] for t in trades_of(b)}):
            ta, tb = a_by.get(d), b_by.get(d)
            if ta is not None and ta["entryTime"] == start:
                continue
            if (ta is None) != (tb is None) or (ta is not None and trade_key(ta) != trade_key(tb)):
                inconsistent.append(f"{label_text(s)} {d}")
    add("9a / 9b consistency: on days 9a does not open at entryStart, same trade or both flat, per cell",
        not inconsistent, "; ".join(inconsistent[:6]))

    # statistics and verdicts
    ok_all = all(ok for _, ok, _ in checks)
    ctrl_identity = run_of("control", None)
    result = {}
    for cand in candidates:
        label = label_of(cand)
        entry = {"run": cand, "dev": None, "ref": None, "verdict": None, "downgrade": None,
                 "outcomes": confirmation_outcomes(cand)}
        if ctrl_identity is not None and cmp.scenario_of(cand) is None:
            entry["dev"] = period_stats(ctrl_identity, cand, PERIODS[0][2])
            entry["ref"] = period_stats(ctrl_identity, cand, PERIODS[1][2])
            if ok_all:
                entry["verdict"], entry["downgrade"] = verdict_for(entry["dev"], entry["ref"])
        result[label] = entry
    return {"checks": checks, "ok": ok_all, "candidates": result, "control": control, "runs": index,
            "hasNetPnl": not no_pnl}


# ---------------------------------------------------------------- output

def render_period(name, stats, label):
    fmt, frac, table = cmp.fmt, cmp.frac, cmp.table
    out = [f"### {name} period, {label}", ""]
    cl = stats["classes"]
    c, k = stats["control"], stats["candidate"]
    out += table(["Day class", "Days"], [["matched (both trade)", cl["matched"]],
                                         ["removed (version 3 only)", cl["removed"]],
                                         ["added (candidate only, must be 0)", cl["added"]],
                                         ["no trade", cl["none"]]])
    delays = Counter(stats["delays"])
    out += ["", "Confirmation delay of matched trades (minutes): " + (
        ", ".join(f"{d}: {n}" for d, n in sorted(delays.items())) or "none") +
        f"; median {fmt(cmp.med(stats['delays']), 1)}",
        f"Matched trades, same / changed side: {stats['sides']['same']} / {stats['sides']['other']}; "
        f"median initial-distance difference {fmt(cmp.med(stats['initDiffs']))} EM", ""]
    days = stats["validDays"]
    out += table(["", "version 3", label],
                 [["trades", len(c), len(k)], ["days with a trade", len({t['date'] for t in c}),
                                               len({t['date'] for t in k})],
                  ["trades per valid day", fmt(len(c) / days if days else None),
                   fmt(len(k) / days if days else None)],
                  ["near-strike trades per valid day", fmt(stats["near"]["control"][0] / days if days else None),
                   fmt(stats["near"]["candidate"][0] / days if days else None)],
                  ["median initial distance EM", fmt(stats["init"]["control"]), fmt(stats["init"]["candidate"])],
                  ["median initial distance points",
                   fmt(cmp.med([cmp.initial_pts(t) for t in c]), 1), fmt(cmp.med([cmp.initial_pts(t) for t in k]), 1)]])
    hours = sorted({t["entryTime"][:5] for t in c + k})
    out += ["", "Entries by time (version 3 vs candidate): " + ", ".join(
        f"{h}: {sum(t['entryTime'][:5] == h for t in c)} vs {sum(t['entryTime'][:5] == h for t in k)}"
        for h in hours), ""]
    rows = []
    for h, f in cmp.HORIZONS:
        row = [f"{h} min"]
        for trades in (c, k):
            obs = cmp.observed(trades, f)
            row += [f"{len(obs)}/{len(trades)}", fmt(cmp.med([t[f] for t in obs])),
                    fmt(cmp.med([cmp.points(t, f) for t in obs]), 1)]
        rows.append(row)
    out += ["Fixed-horizon distances (signed, observed values only)", ""]
    out += table(["Horizon", "v3 observed", "median EM", "median points", "candidate observed", "median EM",
                  "median points"], rows)
    out += ["", f"Near-strike at 60 minutes (<= {cmp.NEAR_STRIKE_EM} EM): version 3 {frac(*stats['near']['control'])}, "
            f"candidate {frac(*stats['near']['candidate'])}",
            f"In the money at the close: version 3 {frac(*stats['itm']['control'])}, "
            f"candidate {frac(*stats['itm']['candidate'])}", ""]
    out += ["Matched trades, paired differences candidate - version 3 (complete pairs only)", ""]
    rows = []
    for key, text in HORIZON_KEYS:
        p = stats["pairs"][key]
        rows.append([text, p["n"], p["better"], p["worse"], p["tie"], fmt(p["median_em"]), fmt(p["median_pts"], 1)])
    p = stats["pairs"]["itm"]
    rows.append(["close in the money", p["n"], p["better"], p["worse"], p["tie"], "n/a", "n/a"])
    out += table(["Metric", "complete pairs", "better", "worse", "tie", "median EM", "median points"], rows)
    rk = stats["removedKept"]
    out += ["", "Removed against kept trades (version 3 outcomes)", ""]
    rows = []
    for key, text in (("removed", "removed"), ("kept", "kept")):
        g = rk[key]
        rows.append([text, g["n"], frac(*g["near"]), frac(*g["itm"]), fmt(g["med60"]),
                     fmt(g["near"][0] / rk["validDays"] if rk["validDays"] else None)])
    out += table(["Group", "trades", "near-strike at 60 min", "in the money at close", "median 60-min EM",
                  "near-strike trades per valid day"], rows)
    out += ["", "Full horizon (secondary; later entries have shorter horizons)", ""]
    rows = []
    for text, trades in (("version 3", c), (label, k)):
        breached = cmp.observed(trades, "horizonBreached")
        rows.append([text, frac(sum(t["horizonBreached"] is True for t in breached), len(breached)),
                     fmt(cmp.med([t["horizonMaeEm"] for t in cmp.observed(trades, "horizonMaeEm")])),
                     fmt(cmp.med([t["horizonMinDistanceEm"] for t in cmp.observed(trades, "horizonMinDistanceEm")])),
                     fmt(cmp.med([t["nearShortBarCount"] for t in cmp.observed(trades, "nearShortBarCount")]), 1)])
    out += table(["Run", "horizon breached", "median MAE EM", "median min distance EM", "median near-short bars"], rows)
    return out


def pnl_rows(report, label, period):
    rows = []
    for a in cmp.PNL_VALUES:
        scenario = None if a == 1.0 else (a, a)
        for text in ("control", label):
            runs = report["runs"].get((text, scenario))
            name = "version 3" if text == "control" else text
            if not runs:
                rows.append([f"a=b={a}", name, "missing", "", "", "", "", ""])
                continue
            t = [x for x in trades_of(runs[0]) if date_in(x["date"], period)]
            net = math.fsum(x["netPnl"] for x in t)
            pf = cmp.profit_factor(t)
            rows.append([f"a=b={a}", name, len(t), f"{net:+.2f}", f"{net / len(t):+.2f}" if t else "n/a",
                         "n/a" if pf is None else f"{pf:.2f}", f"{cmp.max_drawdown(t):.1f}",
                         sum(x["exitReason"] == "STOP_LOSS" for x in t)])
    return rows


def render(report):
    table = cmp.table
    ok_all = report["ok"]
    out = ["# E009 entry persistence", "",
           "Prerequisite: compare the control with the archived version 3 run using "
           "scripts/compare-diagnostic-runs.py", "", "## Checks", "",
           *table(["Check", "Result", "Detail"], [[n, "PASS" if ok else "FAIL", d] for n, ok, d in report["checks"]]),
           "", f"Checks: {'PASS' if ok_all else 'FAIL'}", ""]
    for label, entry in report["candidates"].items():
        out += [f"# Candidate {label}", ""]
        if entry["dev"] is None:
            out += ["Tables skipped: the control or candidate identity run is missing.", ""]
            continue
        counts = entry["outcomes"]
        if counts:
            out += ["Confirmation outcomes (all entry-side trace steps of the identity run)", "",
                    *table(["Status", "Reset reason", "Steps"],
                           [[s, r or "", n] for (s, r), n in sorted(counts.items(), key=lambda x: str(x[0]))]), ""]
        for key, name, period in PERIODS:
            out += render_period(name, entry[key], label) + [""]
            if report["hasNetPnl"]:
                out += [f"Simulated P&L, {name} period (secondary, never a criterion)", "",
                        *table(["Pricing", "Version", "Trades", "Net", "Expectancy", "Profit factor",
                                "Max drawdown", "Stops"], pnl_rows(report, label, period)), ""]
        out += ["## Criteria", ""]
        for key, name, _ in PERIODS:
            crit = entry[key]["criteria"]
            if key == "ref":
                name += " (informational — the reference period can only downgrade (see verdict))"
            out += [f"### {name} period, {label}", "", *table(
                ["Criterion", "Result", "Detail"],
                [[n, "PASS" if crit[n]["pass"] else "WRONG DIRECTION" if crit[n]["wrong"] else "FAIL",
                  crit[n]["detail"]] for n in sorted(crit)]), ""]
            if key == "ref":
                ref = entry["ref"]
                n0, n1 = ref["near"]["control"], ref["near"]["candidate"]
                near_down = bool(n0[1] and n1[1] and cmp.compare_fractions(*n1, *n0) > 0)
                p = ref["pairs"]["60"]
                out += [f"Downgrade condition 1, reference near-strike rate higher than version 3's "
                        f"({n1[0]}/{n1[1]} vs {n0[0]}/{n0[1]}): downgrade: {'yes' if near_down else 'no'}",
                        f"Downgrade condition 2, reference 60-minute EM pairs worse more often than better "
                        f"({p['worse']} worse, {p['better']} better): "
                        f"downgrade: {'yes' if p['worse'] > p['better'] else 'no'}", ""]
    out += ["## Verdicts", ""]
    if not ok_all:
        out += ["Verdict withheld: a check failed, so no verdict is valid."]
        return "\n".join(out) + "\n"
    for label, entry in report["candidates"].items():
        dev = entry["dev"]
        if dev["insufficient"]:
            p60 = dev["pairs"]["60"]
            out.append(f"{label}: development data insufficient: 60-minute coverage "
                       f"{cmp.frac(*dev['coverage']['60']['control'])} version 3, "
                       f"{cmp.frac(*dev['coverage']['60']['candidate'])} candidate, {p60['n']} complete pairs "
                       f"(need 90 % and {cmp.MIN_PAIRS}).")
        if entry["downgrade"]:
            out.append(f"{label}: downgraded from PENDING_VALIDATION: {entry['downgrade']}.")
        ref_pts = entry["ref"]["pairs"]["60"]["median_pts"]
        if ref_pts is not None and ref_pts < 0:
            out.append(f"{label}: reported, not a downgrade: the reference median paired 60-minute difference "
                       f"in points is negative.")
        out.append(f"Verdict {label}: {entry['verdict']}")
    if len(report["candidates"]) == 2 and all(e["verdict"] == "PENDING_VALIDATION"
                                              for e in report["candidates"].values()):
        out.append("Both candidates reach PENDING_VALIDATION: neither is preferred on this data.")
    return "\n".join(out) + "\n"


def load_run(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def main(argv):
    parser = argparse.ArgumentParser(prog="e009-entry-persistence.py", description=__doc__.split("\n")[0])
    parser.add_argument("--control", required=True)
    parser.add_argument("--candidate", action="append", required=True)
    parser.add_argument("--cell", action="append", default=[])
    parser.add_argument("--expect-dev-days", type=int, default=95)
    parser.add_argument("--expect-ref-days", type=int, default=51)
    try:
        args = parser.parse_args(argv)
    except SystemExit:
        return 2
    try:
        control = load_run(args.control)
        candidates = [load_run(p) for p in args.candidate]
        cells = [load_run(p) for p in args.cell]
        for path, run in [(args.control, control)] + list(zip(args.candidate, candidates)):
            if cmp.scenario_of(run) is not None:
                raise ValueError(f"{path} is an identity run but has a priceScenario")
        for path, run in zip(args.cell, cells):
            if cmp.scenario_of(run) is None:
                raise ValueError(f"{path} is a cell but has no manifest.assumptions.priceScenario")
        report = analyse(control, candidates, cells, args.expect_dev_days, args.expect_ref_days)
    except (OSError, ValueError, KeyError, TypeError) as e:
        print(f"error: {type(e).__name__}: {e}", file=sys.stderr)
        return 2
    print(render(report))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
