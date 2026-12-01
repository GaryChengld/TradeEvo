#!/usr/bin/env python3
"""Check the E007 VIX-ablation runs and build the filter and replacement views, criteria 1-7 and a verdict.

Usage: python scripts/e007-vix-ablation.py --control V3.json --candidate V9.json --cell FILE [--cell FILE ...]
Exit code: 0 = all checks pass (whatever the verdict), 1 = a check failed, 2 = usage or IO error.

--control and --candidate are the identity-pricing runs (no priceScenario, trace on). Each --cell is a
pricing-cell run (a = b in {0.6, 0.8, 1.2}). The eight runs are version 3 (control) and version 9 (label "vix",
call-vix-rising and put-vix-falling weight 0), each at identity and in three cells. The rules (frozen replay, score
check, blocked / passing filter view, day classification, criteria 1-7, verdict order) are fixed in
strategies/odte-spx-credit-spread/experiments/E007-vix-confirmation-ablation.md. No verdict is printed unless every
check passes. The replay, score check and shared helpers come from scripts/e003-rule-ablation.py (and through it
scripts/compare-entry-candidate.py and scripts/e009-entry-persistence.py).
"""
import argparse
import copy
import importlib.util
import json
import sys
from collections import Counter
from fractions import Fraction
from pathlib import Path


def _load(name, filename):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(filename))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


e3 = _load("e003_rule_ablation", "e003-rule-ablation.py")
cmp, e9 = e3.cmp, e3.e9

trades_of, days_of, settings_of, trade_key = e3.trades_of, e3.days_of, e3.settings_of, e3.trade_key
date_in, valid_dates, label_text = e3.date_in, e3.valid_dates, e3.label_text
points_of, rule_sides, trace_of = e3.points_of, e3.rule_sides, e3.trace_of

PERIODS = e3.PERIODS
SCENARIOS = e3.SCENARIOS
LABELS = ["control", "vix"]
EXPECTED_VERSIONS = {"control": 3, "vix": 9}
ABLATED_VIX = ("call-vix-rising", "put-vix-falling")
WINNING_VIX = {"CALL": "call-vix-rising", "PUT": "put-vix-falling"}  # the VIX rule on the trade's own side
FREE_SETTINGS = e3.FREE_SETTINGS
MIN_BLOCKED = e3.MIN_REMOVED  # blocked trades with a 60-minute distance: criterion 2, verdict steps 2 and 6
MIN_CHANGED_PAIRS = e3.MIN_CHANGED_PAIRS  # criterion 3 binds, and the evidence label has no suffix, from 5 pairs
MIN_TRADES = e3.MIN_TRADES  # criterion 5: at least 50 % of version 3's trades
NEAR_FIELD = e3.NEAR_FIELD
RESULT_TEXT = e3.RESULT_TEXT
FILTER_TEXT = {1: "riskier than the passing ones", -1: "safer than the passing ones",
               0: "tied with the passing ones", None: "not testable"}
covered, group_stats, minutes_between = e3.covered, e3.group_stats, e3.minutes_between


# ---------------------------------------------------------------- labels and the filter view

def label_of(run, control):
    """"control" or "vix" from the points map alone (other differences are caught by the config check)."""
    points, base = points_of(run), points_of(control)
    if points == base:
        return "control"
    expected = dict(base, **{n: 0 for n in ABLATED_VIX})
    return "vix" if expected != base and points == expected else "other"


def entry_row_of(trace_by_key, t):
    return trace_by_key.get((t["date"], t["entryTime"]))


def missing_entry_rows(control):
    """"date time" of every version 3 trade whose entry step has no row in the control trace."""
    by_key = {(r["date"], r["time"]): r for r in trace_of(control)}
    return [f"{t['date']} {t['entryTime']}" for t in trades_of(control) if entry_row_of(by_key, t) is None]


def blocked_trades(control, ablated, period=None):
    """(blocked, passing) version 3 trades, in run order, optionally within a period.

    Blocked: the trade's entry row in the control trace (same date and entry time) is not eligible on the same side
    under the ablated weights (e3.eligible_entry, as in the replay). A trade without an entry row counts as blocked
    (and fails the entry-row check). Passing: otherwise.
    """
    s = settings_of(control)
    points, sides = points_of(control), rule_sides(control["strategy"])
    by_key = {(r["date"], r["time"]): r for r in trace_of(control)}
    blocked, passing = [], []
    for t in trades_of(control):
        if period is not None and not date_in(t["date"], period):
            continue
        r = entry_row_of(by_key, t)
        entry = None if r is None else e3.eligible_entry(r, points, ablated, sides, s["scoreThreshold"],
                                                         s["slippage"])
        (passing if entry is not None and entry[1] == t["side"] else blocked).append(t)
    return blocked, passing


# ---------------------------------------------------------------- checks

def checks(control, candidates, cells, expect_dev_days=None, expect_ref_days=None):
    """All checks of the spec (Checks); returns the check list and the (label, scenario) -> [runs] index."""
    e3.require_replayable(control)
    runs = [control] + list(candidates) + list(cells)
    labelled = [(label_of(r, control), cmp.scenario_of(r), r) for r in runs]
    index = {}
    for label, scenario, r in labelled:
        index.setdefault((label, scenario), []).append(r)
    out = []

    def add(name, ok, detail=""):
        out.append((name, bool(ok), detail))

    def same(name, values):
        distinct = {json.dumps(v, sort_keys=True) for v in values}
        present = all(v is not None for v in values)
        ok = present and len(distinct) == 1
        add(name, ok, "" if ok else "value missing" if not present else f"{len(distinct)} different values")

    def run_of(label, scenario):
        found_runs = index.get((label, scenario))
        return found_runs[0] if found_runs else None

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
    add("run matrix: version 3 and the candidate, each at identity pricing and in the three cells, exactly once",
        identity_ok and found == expected,
        f"{len(runs)} runs" + (f"; missing {missing}" if missing else "") + (f"; unexpected {extra}" if extra else "")
        + ("" if identity_ok else "; an identity file has a priceScenario"))

    # configuration
    base_points = points_of(control)

    def comparable(run, label):
        strategy = copy.deepcopy(run["strategy"])
        strategy.pop("version", None)
        settings = strategy.get("settings", {})
        for key in FREE_SETTINGS:
            settings.pop(key, None)
        for name in (ABLATED_VIX if label == "vix" else ()):
            if name in settings.get("points", {}):
                settings["points"][name] = base_points.get(name)
        return strategy

    reference = comparable(control, "control")
    add("strategy configs equal except version, the two VIX weights, trace and priceScenario",
        all(comparable(r, label) == reference for label, _, r in labelled))
    wrong_versions = [f"{label} v{r['strategy'].get('version')}" for label, _, r in labelled
                      if label not in EXPECTED_VERSIONS or r["strategy"].get("version") != EXPECTED_VERSIONS[label]]
    add("version 3 (control), candidate = version 9 (call-vix-rising and put-vix-falling 0)",
        not wrong_versions, "; ".join(sorted(set(wrong_versions))))

    # valid dates and trades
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
    add("every valid day is in the development or reference period",
        all(date_in(d, PERIODS[0][2]) or date_in(d, PERIODS[1][2]) for d in base))
    mismatch = [f"{label} {label_text(s)}" for label, s, r in labelled
                if {d["date"] for d in days_of(r) if d.get("opened")} != {t["date"] for t in trades_of(r)}]
    add("day summaries agree with the trades in every run", not mismatch, "; ".join(mismatch[:6]))
    no_pnl = [(label, t.get("date")) for label, _, r in labelled for t in trades_of(r) if t.get("netPnl") is None]
    add("every trade has netPnl", not no_pnl, "; ".join(f"{a} {b}" for a, b in no_pnl[:10]))
    add("at most one trade per date in every run",
        all(len({t["date"] for t in trades_of(r)}) == len(trades_of(r)) for r in runs))

    # stored scores, the replay and the filter view
    sides = rule_sides(control["strategy"])
    control_trace = trace_of(control)
    inconsistent = [f"{r['date']} {r['time']}" for r in control_trace
                    if not e3.scores_consistent(r, base_points, sides)]
    add("control trace: stored scores equal the weights applied to the stored rule results",
        control_trace and not inconsistent, "no trace" if not control_trace else "; ".join(inconsistent[:6]))
    diff = e3.entry_differences(control, e3.replay_entries(control, ()))
    add("replay with version 3's weights reproduces every version 3 trade (date, time, side, strikes)",
        control_trace and not diff, "no trace" if not control_trace else "; ".join(diff[:6]))
    no_row = missing_entry_rows(control)
    add("every version 3 trade has its entry row in the control trace (filter view: blocked or passing)",
        not no_row, "; ".join(no_row[:6]))
    cand = run_of("vix", None)
    if cand is not None:
        diff = e3.entry_differences(cand, e3.replay_entries(control, ABLATED_VIX))
        add("candidate entries equal the replay of the control trace on every day (earlier and added entries "
            "included)", control_trace and not diff, "no control trace" if not control_trace else "; ".join(diff[:6]))
        cand_trace = trace_of(cand)
        bad = e3.score_mismatches(control, cand, ABLATED_VIX)
        add("candidate score check: stored scores equal the expected scores at every common timestamp",
            cand_trace and not bad, "no trace" if not cand_trace else "; ".join(bad[:6]))
        missing_rules = [f"{r['date']} {r['time']}" for r in cand_trace
                         if any((r.get("ruleResults") or {}).get(n) not in ("TRUE", "FALSE", "UNKNOWN")
                                for n in ABLATED_VIX)]
        weights = [n for n in ABLATED_VIX if points_of(cand).get(n) != 0]
        add("candidate: both VIX rules are still evaluated (in every trace row's ruleResults) and earn 0",
            cand_trace and not missing_rules and not weights,
            "no trace" if not cand_trace else "; ".join(missing_rules[:6] + [f"{n} weight not 0" for n in weights]))

    # per pricing cell: the winning-side invariant
    not_kept = []
    for s in SCENARIOS:
        c, k = run_of("control", s), run_of("vix", s)
        if c is None or k is None:
            continue
        k_by = {t["date"]: t for t in trades_of(k)}
        for ct in trades_of(c):
            if (ct.get("ruleResults") or {}).get(WINNING_VIX.get(ct["side"])) == "TRUE":
                continue
            kt = k_by.get(ct["date"])
            if kt is None or not (kt["entryTime"] < ct["entryTime"] or trade_key(kt) == trade_key(ct)):
                not_kept.append(f"{label_text(s)} {ct['date']}")
    add("winning side: every version 3 trade without its own side's VIX rule TRUE at its entry step is kept, as the "
        "same trade (time, side, strikes) or after an earlier candidate entry that day (same pricing cell)",
        not not_kept, "; ".join(not_kept[:6]))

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
    return out, index


# ---------------------------------------------------------------- period statistics and criteria

def near_event(t):
    """Near-strike at 60 minutes (an observed distance <= 0.5 EM), as cmp.near_counts counts it."""
    return t.get(NEAR_FIELD) is not None and t[NEAR_FIELD] <= cmp.NEAR_STRIKE_EM


def itm_event(t):
    """In the money at the close, as cmp.itm_counts counts it."""
    return t.get("closeOtm") is False


EVENTS = {"near": near_event, "itm": itm_event}


def filter_check(groups):
    """Criterion 2 in one period: (direction, holds, text); direction +1 blocked riskier, -1 safer, 0 tie, None
    untestable."""
    b, p = groups["blocked"], groups["passing"]
    if b["observed60"] < MIN_BLOCKED:
        return None, False, f"{b['observed60']} blocked trades with a 60-minute distance (need {MIN_BLOCKED})"
    if p["observed60"] == 0:
        return None, False, "no passing trade with a 60-minute distance"
    bn, pn = b["near"], p["near"]
    direction = cmp.compare_fractions(*bn, *pn)
    rates = f"blocked near-strike {bn[0]}/{bn[1]} vs passing {pn[0]}/{pn[1]}"
    medians = f"median 60-minute EM {cmp.fmt(b['med60'])} vs {cmp.fmt(p['med60'])}"
    if direction == 0:
        return 0, False, f"tie: {rates}"
    if direction < 0:
        return -1, False, f"reversal (blocked trades safer): {rates}"
    if not b["med60"] < p["med60"]:
        return 1, False, f"blocked median not lower: {rates}, {medians}"
    return 1, True, f"{rates}, {medians}"


def arm_stats(trades, days):
    """One arm: counts, trades without a 60-minute reading and the near-strike rate per valid day as exact bounds."""
    near, itm = cmp.near_counts(trades), cmp.itm_counts(trades)
    missing = len(trades) - near[1]
    return {"trades": len(trades), "near": near, "itm": itm, "missing60": missing, "validDays": days,
            "lower": Fraction(near[0], days) if days else None,
            "upper": Fraction(near[0] + missing, days) if days else None}


def per_day_against(arm, base):
    """"not higher" if arm's upper bound <= base's lower bound, "higher" if arm's lower bound > base's upper bound,
    else "indeterminate"; None without valid days."""
    if arm["lower"] is None or base["lower"] is None:
        return None
    if arm["upper"] <= base["lower"]:
        return "not higher"
    if arm["lower"] > base["upper"]:
        return "higher"
    return "indeterminate"


def bounds_text(arm):
    if arm["lower"] is None:
        return "n/a"
    n, m, d = arm["near"][0], arm["missing60"], arm["validDays"]
    return f"{n}/{d}..{n + m}/{d} ({float(arm['lower']):.3f}..{float(arm['upper']):.3f})"


def decomposition(c_by, k_by, blocked, passing):
    """Event counts of B (version 3), F (passing version 3 trades) and C (candidate), and C - B = (F - B) + (C - F),
    with C - F built from the spec's parts (candidate events on blocked and added days, plus candidate minus passing
    events on passing days, non-zero only where a passing trade was pre-empted). Raises AssertionError if it does
    not add up exactly."""
    blocked_days = sorted(t["date"] for t in blocked)
    added_days = sorted(set(k_by) - set(c_by))
    out = {}
    for name, event in EVENTS.items():
        count = lambda trades: sum(1 for t in trades if event(t))
        b, f, c = count(c_by.values()), count(passing), count(k_by.values())
        on_blocked = count(k_by[d] for d in blocked_days if d in k_by)
        on_added = count(k_by[d] for d in added_days)
        preempted = sum(int(t["date"] in k_by and event(k_by[t["date"]])) - int(event(t)) for t in passing)
        filter_part = -count(blocked)
        replacement_part = on_blocked + on_added + preempted
        if not (f - b == filter_part and c - f == replacement_part and c - b == filter_part + replacement_part):
            raise AssertionError(f"{name} decomposition does not add up: B {b}, F {f}, C {c}, blocked events "
                                 f"{-filter_part}, C - F parts {on_blocked} + {on_added} + {preempted}")
        out[name] = {"B": b, "F": f, "C": c, "CminusB": c - b, "FminusB": filter_part, "CminusF": replacement_part,
                     "blockedDays": on_blocked, "addedDays": on_added, "preempted": preempted}
    return out


def quality_valid(row):
    quality = row.get("quality") or {}
    return all((quality.get(k) or {}).get("status") == "VALID" for k in e3.QUALITY_KEYS)


def vix_stats(control, period):
    """Descriptive, from the control only: TRUE counts of both VIX rules on the valid entry-window steps (trace rows
    inside the entry window with all four quality statuses VALID) and the version 3 trades with the own side's VIX
    rule TRUE at entry against not TRUE."""
    steps = [r for day, rows in e3.window_rows(control).items() if date_in(day, period) for r in rows
             if quality_valid(r)]
    true = {n: sum((r.get("ruleResults") or {}).get(n) == "TRUE" for r in steps) for n in ABLATED_VIX}
    by_key = {(r["date"], r["time"]): r for r in trace_of(control)}
    own, other = [], []
    for t in trades_of(control):
        if not date_in(t["date"], period):
            continue
        results = t.get("ruleResults") or (entry_row_of(by_key, t) or {}).get("ruleResults") or {}
        (own if results.get(WINNING_VIX.get(t["side"])) == "TRUE" else other).append(t)
    return {"steps": len(steps), "true": true, "ownTrue": group_stats(own), "notOwnTrue": group_stats(other)}


def binding_rows(control, c_by, k_by, classes_by_date, blocked_dates):
    """Rule binding: the version 3 entry step (for an added day, version 3's trace row at the candidate's entry step)
    of every blocked, changed, removed or added day."""
    by_key = {(r["date"], r["time"]): r for r in trace_of(control)}
    rows = []
    for d in sorted(d for d, cls in classes_by_date.items() if cls != "identical" or d in blocked_dates):
        ct, kt = c_by.get(d), k_by.get(d)
        step = entry_row_of(by_key, ct) if ct is not None else by_key.get((d, kt["entryTime"]))
        source = ct if ct is not None and ct.get("ruleResults") is not None else (step or {})
        results = source.get("ruleResults") or {}
        rows.append([d, classes_by_date[d], "" if ct is None else "blocked" if d in blocked_dates else "passing",
                     "none" if ct is None else ct["entryTime"], "" if ct is None else ct["side"],
                     source.get("callScore", "n/a"), source.get("putScore", "n/a")]
                    + [RESULT_TEXT.get(results.get(n), "n/a") for n in ABLATED_VIX]
                    + ["none" if kt is None else f"{kt['entryTime']} {kt['side']}"])
    return rows


def period_stats(control, candidate, period):
    """Day classes, the filter view (blocked against passing), the three arms B / F / C and their decomposition,
    replacement quality (changed pairs), criteria 1-7 and the descriptive VIX statistics for one period."""
    c_by = {t["date"]: t for t in trades_of(control) if date_in(t["date"], period)}
    k_by = {t["date"]: t for t in trades_of(candidate) if date_in(t["date"], period)}
    valid = valid_dates(control, period)
    both = sorted(set(c_by) & set(k_by))
    identical = [d for d in both if trade_key(c_by[d]) == trade_key(k_by[d])]
    changed = [d for d in both if trade_key(c_by[d]) != trade_key(k_by[d])]
    removed, added = sorted(set(c_by) - set(k_by)), sorted(set(k_by) - set(c_by))
    pairs_list = [(c_by[d], k_by[d]) for d in changed]
    shifts = [minutes_between(a["entryTime"], b["entryTime"]) for a, b in pairs_list]
    classes = {"identical": len(identical), "changed": len(changed), "later": sum(s > 0 for s in shifts),
               "earlier": sum(s < 0 for s in shifts), "sameTime": sum(s == 0 for s in shifts),
               "otherSide": sum(a["side"] != b["side"] for a, b in pairs_list),
               "removed": len(removed), "added": len(added), "none": len(valid - set(c_by) - set(k_by))}
    when = {1: "later", -1: "earlier", 0: "same time"}
    classes_by_date = dict({d: "identical" for d in identical}, **{d: "removed" for d in removed},
                           **{d: "added" for d in added},
                           **{d: f"changed ({when[(s > 0) - (s < 0)]})" for d, s in zip(changed, shifts)})

    c, k = [c_by[d] for d in sorted(c_by)], [k_by[d] for d in sorted(k_by)]
    blocked, passing = blocked_trades(control, ABLATED_VIX, period)
    blocked_dates = {t["date"] for t in blocked}
    removed_trades, added_trades = [c_by[d] for d in removed], [k_by[d] for d in added]
    groups = {"blocked": group_stats(blocked), "passing": group_stats(passing),
              "removed": group_stats(removed_trades), "identical": group_stats([c_by[d] for d in identical]),
              "added": group_stats(added_trades)}
    days = len(valid)
    arms = {"B": arm_stats(c, days), "F": arm_stats(passing, days), "C": arm_stats(k, days)}
    per_day = {"F": per_day_against(arms["F"], arms["B"]), "C": per_day_against(arms["C"], arms["B"])}

    pairs = {h: cmp.pair_stats(pairs_list, lambda t, f=f: t.get(f), lambda t, f=f: cmp.points(t, f))
             for h, f in cmp.HORIZONS}
    pairs["close"] = cmp.pair_stats(
        pairs_list, lambda t: t.get("closeDistanceEm"),
        lambda t: cmp.points(t, "closeDistanceEm") if t.get("closeDistanceEm") is not None else None)
    pairs["itm"] = cmp.itm_pair_stats(pairs_list)

    cov = {h: {"control": (len(cmp.observed(c, f)), len(c)), "candidate": (len(cmp.observed(k, f)), len(k))}
           for h, f in cmp.HORIZONS}
    near = {"control": arms["B"]["near"], "candidate": arms["C"]["near"]}
    itm = {"control": arms["B"]["itm"], "candidate": arms["C"]["itm"]}
    init = {"control": cmp.med([cmp.initial_em(t) for t in c]), "candidate": cmp.med([cmp.initial_em(t) for t in k])}

    fmt = cmp.fmt
    n0, n1 = near["control"], near["candidate"]
    crit1 = cmp.compare_fractions(*n1, *n0) if n0[1] and n1[1] else None
    direction, holds2, text2 = filter_check(groups)
    p60 = pairs["60"]
    binds3 = p60["n"] >= MIN_CHANGED_PAIRS
    i0, i1 = itm["control"], itm["candidate"]
    crit4 = cmp.compare_fractions(*i1, *i0) if i0[1] and i1[1] else None
    crit7 = per_day["C"]
    criteria = {
        1: {"pass": crit1 == -1, "wrong": crit1 == 1,
            "detail": f"near-strike {n1[0]}/{n1[1]} vs version 3 {n0[0]}/{n0[1]} (strictly lower needed)"},
        2: {"pass": holds2, "wrong": direction == -1, "detail": text2},
        3: {"pass": not binds3 or p60["worse"] <= p60["better"], "wrong": False,
            "detail": f"{p60['n']} complete 60-minute pairs of changed trades: better {p60['better']}, "
                      f"worse {p60['worse']}, tie {p60['tie']}"
                      + ("" if binds3 else f"; reported only (fewer than {MIN_CHANGED_PAIRS} pairs), does not block")},
        4: {"pass": crit4 is not None and crit4 <= 0, "wrong": False,
            "detail": f"in the money at close {i1[0]}/{i1[1]} vs version 3 {i0[0]}/{i0[1]}"},
        5: {"pass": len(c) > 0 and len(k) * MIN_TRADES[1] >= MIN_TRADES[0] * len(c), "wrong": False,
            "detail": f"{len(k)} of {len(c)} version 3 trades (need 50 %)"},
        6: {"pass": init["control"] is not None and init["candidate"] is not None
            and abs(init["candidate"] - init["control"]) <= cmp.INITIAL_EM_TOLERANCE + 1e-9, "wrong": False,
            "detail": f"median initial distance {fmt(init['candidate'])} vs version 3 {fmt(init['control'])} EM "
                      f"(within {cmp.INITIAL_EM_TOLERANCE})"},
        7: {"pass": crit7 == "not higher", "wrong": False, "indeterminate": crit7 == "indeterminate",
            "detail": f"near-strike trades per valid day: candidate {bounds_text(arms['C'])} vs version 3 "
                      f"{bounds_text(arms['B'])} (lower..upper; a trade without a 60-minute reading counts in the "
                      f"upper bound): {crit7 or 'no valid days'}"},
    }
    return {"control": c, "candidate": k, "classes": classes, "shifts": shifts, "groups": groups,
            "blockedTrades": blocked, "passingTrades": passing, "removedTrades": removed_trades,
            "addedTrades": added_trades, "changedTrades": pairs_list, "changedPairs": pairs, "arms": arms,
            "perDay": per_day, "decomposition": decomposition(c_by, k_by, blocked, passing),
            "binding": binding_rows(control, c_by, k_by, classes_by_date, blocked_dates),
            "near": near, "itm": itm, "init": init, "coverage": cov, "criteria": criteria,
            "filterDirection": direction, "vixStats": vix_stats(control, period), "validDays": days}


def reference_near_higher(ref):
    """Verdict step 5: the candidate's reference near-strike rate is strictly higher than version 3's."""
    n0, n1 = ref["near"]["control"], ref["near"]["candidate"]
    return bool(n0[1] and n1[1] and cmp.compare_fractions(*n1, *n0) > 0)


def verdict_for(dev, ref):
    """(verdict, deciding step as text) by the ordered verdict steps of the spec; the first that applies decides."""
    frac = cmp.frac
    cov = dev["coverage"]["60"]
    if not (covered(cov["control"]) and covered(cov["candidate"])):
        return "INCONCLUSIVE", (f"step 1: 60-minute coverage {frac(*cov['control'])} version 3, "
                                f"{frac(*cov['candidate'])} candidate (need 90 %)")
    observed60 = dev["groups"]["blocked"]["observed60"]
    if observed60 < MIN_BLOCKED:
        return "INCONCLUSIVE", f"step 2: {observed60} blocked trades with a 60-minute distance (need {MIN_BLOCKED})"
    crit = dev["criteria"]
    reasons = []
    if crit[1]["wrong"]:
        n0, n1 = dev["near"]["control"], dev["near"]["candidate"]
        reasons.append(f"candidate near-strike {n1[0]}/{n1[1]} strictly higher than version 3's {n0[0]}/{n0[1]}")
    if dev["filterDirection"] == -1:
        reasons.append(f"blocked trades strictly safer than the passing ones ({crit[2]['detail']})")
    if reasons:
        return "REJECTED", "step 3: " + "; ".join(reasons)
    failing = [n for n in sorted(crit) if not crit[n]["pass"]]
    if failing:
        return "INCONCLUSIVE", "step 4: " + "; ".join(
            f"criterion {n} {'indeterminate' if crit[n].get('indeterminate') else 'not met'} ({crit[n]['detail']})"
            for n in failing)
    if reference_near_higher(ref):
        n0, n1 = ref["near"]["control"], ref["near"]["candidate"]
        return "INCONCLUSIVE", (f"step 5: reference near-strike {n1[0]}/{n1[1]} strictly higher than version 3's "
                                f"{n0[0]}/{n0[1]}")
    if not ref["criteria"][2]["pass"]:
        return "INCONCLUSIVE", f"step 6: criterion 2 does not hold strictly in the reference period: " \
                               f"{ref['criteria'][2]['detail']}"
    return "PENDING_VALIDATION", f"steps 1-6 passed; reference agreement: {ref['criteria'][2]['detail']}"


def evidence_source(dev):
    """(label, detail): "filter", "replacement", "both" or "neither", with " (fewer than 5 pairs)" appended when
    fewer than 5 complete 60-minute pairs of changed trades exist. The filter is adverse when the blocked trades are
    strictly safer than the passing ones; the replacements when changed 60-minute pairs are worse more often than
    better. Replacement exposure (C - F) and added trades are reported in the detail only."""
    filter_adverse = dev["filterDirection"] == -1
    p60 = dev["changedPairs"]["60"]
    replacement_adverse = p60["worse"] > p60["better"]
    label = {(True, True): "both", (True, False): "filter", (False, True): "replacement",
             (False, False): "neither"}[(filter_adverse, replacement_adverse)]
    if p60["n"] < MIN_CHANGED_PAIRS:
        label += f" (fewer than {MIN_CHANGED_PAIRS} pairs)"
    d = dev["decomposition"]
    added = dev["groups"]["added"]
    detail = (f"filter: blocked trades {FILTER_TEXT[dev['filterDirection']]} ({dev['criteria'][2]['detail']}); "
              f"replacement quality: {p60['n']} complete 60-minute pairs of changed trades, better {p60['better']}, "
              f"worse {p60['worse']}, tie {p60['tie']}; replacement exposure C - F (reported, not by itself "
              f"evidence): near-strike {d['near']['CminusF']:+d}, in the money at close {d['itm']['CminusF']:+d}; "
              f"added trades {added['n']} (near-strike {added['near'][0]}/{added['near'][1]})")
    return label, detail


def analyse(control, candidates, cells, expect_dev_days=None, expect_ref_days=None):
    """Checks, period statistics and, only when every check passes, the verdict."""
    check_list, index = checks(control, candidates, cells, expect_dev_days, expect_ref_days)
    ok_all = all(ok for _, ok, _ in check_list)
    ctrl = (index.get(("control", None)) or [None])[0]
    cand = (index.get(("vix", None)) or [None])[0]
    entry = {"run": cand, "dev": None, "ref": None, "verdict": None, "step": None, "evidence": None,
             "evidenceDetail": None}
    if ctrl is not None and cand is not None:
        entry["dev"] = period_stats(ctrl, cand, PERIODS[0][2])
        entry["ref"] = period_stats(ctrl, cand, PERIODS[1][2])
        if ok_all:
            entry["verdict"], entry["step"] = verdict_for(entry["dev"], entry["ref"])
            entry["evidence"], entry["evidenceDetail"] = evidence_source(entry["dev"])
    runs = [control] + list(candidates) + list(cells)
    return {"checks": check_list, "ok": ok_all, "candidate": entry, "control": control, "runs": index,
            "hasNetPnl": all(t.get("netPnl") is not None for r in runs for t in trades_of(r))}


# ---------------------------------------------------------------- output

def render_period(name, stats, label="vix"):
    fmt, frac, table, med = cmp.fmt, cmp.frac, cmp.table, cmp.med
    out = [f"### {name} period, {label}", ""]
    cl = stats["classes"]
    c, k = stats["control"], stats["candidate"]
    out += table(["Day class", "Days"], [["identical", cl["identical"]], ["changed", cl["changed"]],
                                         ["later", cl["later"]], ["earlier", cl["earlier"]],
                                         ["same time (other side or strikes)", cl["sameTime"]],
                                         ["on the other side", cl["otherSide"]],
                                         ["removed (version 3 only)", cl["removed"]],
                                         ["added (candidate only)", cl["added"]], ["no trade", cl["none"]]])
    shifts = Counter(stats["shifts"])
    out += ["", "Entry shift of changed trades (minutes, candidate - version 3): "
            + (", ".join(f"{d}: {n}" for d, n in sorted(shifts.items())) or "none")
            + f"; median {fmt(med(stats['shifts']), 1)}", ""]

    # filter view
    g = stats["groups"]
    out += ["Filter view: blocked against passing version 3 trades (version 3 outcomes)", ""]
    rows = [[text, g[key]["n"], g[key]["observed60"], frac(*g[key]["near"]), frac(*g[key]["itm"]),
             fmt(g[key]["med60"])]
            for key, text in (("blocked", "blocked"), ("passing", "passing"),
                              ("removed", "removed (version 3 outcomes)"), ("identical", "identical"),
                              ("added", "added (candidate outcomes)"))]
    out += table(["Group", "trades", "with a 60-min distance", "near-strike at 60 min", "in the money at close",
                  "median 60-min EM"], rows)
    out += ["", f"Filter direction: blocked trades {FILTER_TEXT[stats['filterDirection']]} "
                f"({stats['criteria'][2]['detail']})", ""]

    # three arms
    arms = stats["arms"]
    out += ["Three arms: B = version 3, F = filter-only (passing version 3 trades), C = candidate", ""]
    out += table(["Arm", "trades", "with a 60-min distance", "without a 60-min reading", "near-strike at 60 min",
                  "in the money at close", "valid days", "near-strike per valid day (lower..upper)"],
                 [[text, a["trades"], a["near"][1], a["missing60"], frac(*a["near"]), frac(*a["itm"]),
                   a["validDays"], bounds_text(a)]
                  for text, a in (("B version 3", arms["B"]), ("F filter-only", arms["F"]),
                                  ("C candidate", arms["C"]))])
    out += ["", f"Filter-only per valid day against version 3: {stats['perDay']['F'] or 'n/a'} (filter-only "
                f"{bounds_text(arms['F'])} vs version 3 {bounds_text(arms['B'])}; same bounds rule as criterion 7)",
            f"Candidate per valid day against version 3: {stats['criteria'][7]['detail']} (criterion 7)", ""]
    out += ["Three-arm decomposition (event counts): C - B = (F - B) + (C - F)", ""]
    rows = [[text, d["B"], d["F"], d["C"], f"{d['CminusB']:+d}", f"{d['FminusB']:+d}", f"{d['CminusF']:+d}",
             f"{d['blockedDays']:+d}", f"{d['addedDays']:+d}", f"{d['preempted']:+d}"]
            for text, d in (("near-strike at 60 min", stats["decomposition"]["near"]),
                            ("in the money at close", stats["decomposition"]["itm"]))]
    out += table(["Event", "B", "F", "C", "C - B", "F - B", "C - F", "C - F: candidate on blocked days",
                  "C - F: added days", "C - F: pre-empted passing trades"], rows)

    # replacement quality and exposure
    out += ["", f"Changed trades, same / other side: {cl['changed'] - cl['otherSide']} / {cl['otherSide']}", "",
            "Replacement quality: changed trades, paired differences candidate - version 3 (complete pairs only)", ""]
    rows = []
    for key, text in e9.HORIZON_KEYS:
        p = stats["changedPairs"][key]
        rows.append([text, p["n"], p["better"], p["worse"], p["tie"], fmt(p["median_em"]), fmt(p["median_pts"], 1)])
    p = stats["changedPairs"]["itm"]
    rows.append(["close in the money", p["n"], p["better"], p["worse"], p["tie"], "n/a", "n/a"])
    out += table(["Metric", "complete pairs", "better", "worse", "tie", "median EM", "median points"], rows)
    dn, di = stats["decomposition"]["near"], stats["decomposition"]["itm"]
    out += ["", f"Replacement exposure (C - F, reported, not by itself evidence of a worse entry): near-strike "
                f"{dn['CminusF']:+d}, in the money at close {di['CminusF']:+d}", ""]

    # added trades
    out += ["Added trades (candidate only, own outcomes)", ""]
    if stats["addedTrades"]:
        out += table(["Date", "entry", "side", "30-min EM", "60-min EM", "close EM", "in the money at close"],
                     [[t["date"], t["entryTime"], t["side"], fmt(t.get("distanceAt30mEm")), fmt(t.get(NEAR_FIELD)),
                       fmt(t.get("closeDistanceEm")),
                       "n/a" if t.get("closeOtm") is None else "no" if t["closeOtm"] else "yes"]
                      for t in stats["addedTrades"]])
    else:
        out += ["none"]

    # rule binding
    out += ["", "Rule binding (version 3 entry step of every blocked, changed, removed or added day; for an added "
                "day, version 3's step at the candidate's entry time)", ""]
    out += table(["Date", "Class", "Filter", "v3 entry", "v3 side", "call score", "put score"]
                 + [f"{n} TRUE" for n in ABLATED_VIX] + ["candidate entry"], stats["binding"])

    # direction and strikes
    sides = lambda trades: f"{sum(t['side'] == 'CALL' for t in trades)} / {sum(t['side'] == 'PUT' for t in trades)}"
    delta = lambda trades: fmt(med([abs(t["shortDelta"]) for t in trades if t.get("shortDelta") is not None]), 4)
    out += ["", "Direction and strikes", ""]
    out += table(["", "version 3", label],
                 [["call / put trades", sides(c), sides(k)],
                  ["side changes on changed days", "", f"{cl['otherSide']} of {cl['changed']}"],
                  ["median initial distance EM", fmt(stats["init"]["control"]), fmt(stats["init"]["candidate"])],
                  ["median initial distance points", fmt(med([cmp.initial_pts(t) for t in c]), 1),
                   fmt(med([cmp.initial_pts(t) for t in k]), 1)],
                  ["median short delta", delta(c), delta(k)]])

    # frequency
    days = stats["validDays"]
    per_day = lambda x: fmt(x / days if days else None)
    n0, n1 = stats["near"]["control"], stats["near"]["candidate"]
    out += ["", "Frequency", ""]
    out += table(["", "version 3", "filter-only", label],
                 [["trades", len(c), arms["F"]["trades"], len(k)],
                  ["days with a trade", len({t['date'] for t in c}), arms["F"]["trades"], len({t['date'] for t in k})],
                  ["trades per valid day", per_day(len(c)), per_day(arms["F"]["trades"]), per_day(len(k))],
                  ["near-strike trades per valid day (observed)", per_day(n0[0]), per_day(arms["F"]["near"][0]),
                   per_day(n1[0])],
                  ["in-the-money-at-close trades per valid day", per_day(stats["itm"]["control"][0]),
                   per_day(arms["F"]["itm"][0]), per_day(stats["itm"]["candidate"][0])]])
    hours = sorted({t["entryTime"][:5] for t in c + k})
    out += ["", "Entries by time (version 3 vs candidate): " + (", ".join(
        f"{h}: {sum(t['entryTime'][:5] == h for t in c)} vs {sum(t['entryTime'][:5] == h for t in k)}"
        for h in hours) or "none"), ""]

    # fixed horizons
    rows = []
    for h, f in cmp.HORIZONS:
        row = [f"{h} min"]
        for trades in (c, k):
            obs = cmp.observed(trades, f)
            row += [f"{len(obs)}/{len(trades)}", fmt(med([t[f] for t in obs])),
                    fmt(med([cmp.points(t, f) for t in obs]), 1)]
        rows.append(row)
    out += ["Fixed-horizon distances (signed, observed values only)", ""]
    out += table(["Horizon", "v3 observed", "median EM", "median points", "candidate observed", "median EM",
                  "median points"], rows)
    close = lambda trades: fmt(med([t["closeDistanceEm"] for t in cmp.observed(trades, "closeDistanceEm")]))
    out += ["", f"Near-strike at 60 minutes (<= {cmp.NEAR_STRIKE_EM} EM): version 3 {frac(*n0)}, candidate {frac(*n1)}",
            f"In the money at the close: version 3 {frac(*stats['itm']['control'])}, "
            f"candidate {frac(*stats['itm']['candidate'])}",
            f"Median close distance EM: version 3 {close(c)}, candidate {close(k)}", ""]

    # full horizon
    out += ["Full horizon (secondary; later entries have shorter horizons)", ""]
    rows = []
    for text, trades in (("version 3", c), (label, k)):
        breached = cmp.observed(trades, "horizonBreached")
        rows.append([text, frac(sum(t["horizonBreached"] is True for t in breached), len(breached)),
                     fmt(med([t["horizonMaeEm"] for t in cmp.observed(trades, "horizonMaeEm")])),
                     fmt(med([t["horizonMfeEm"] for t in cmp.observed(trades, "horizonMfeEm")])),
                     fmt(med([t["horizonMinDistanceEm"] for t in cmp.observed(trades, "horizonMinDistanceEm")])),
                     fmt(med([t["nearShortBarCount"] for t in cmp.observed(trades, "nearShortBarCount")]), 1)])
    out += table(["Run", "horizon breached", "median MAE EM", "median MFE EM", "median min distance EM",
                  "median near-short bars"], rows)

    # descriptive VIX statistics
    v = stats["vixStats"]
    out += ["", "Descriptive VIX rule statistics (control only, not a criterion)", ""]
    out += table(["Rule", "valid entry-window steps", "TRUE"],
                 [[n, v["steps"], frac(v["true"][n], v["steps"])] for n in ABLATED_VIX])
    out += [""]
    out += table(["Version 3 trades", "trades", "with a 60-min distance", "near-strike at 60 min",
                  "in the money at close", "median 60-min EM"],
                 [[text, s["n"], s["observed60"], frac(*s["near"]), frac(*s["itm"]), fmt(s["med60"])]
                  for text, s in (("own side's VIX rule TRUE at entry", v["ownTrue"]),
                                  ("own side's VIX rule not TRUE at entry", v["notOwnTrue"]))])
    return out


VERDICT_TEXT = {
    "PENDING_VALIDATION": "PENDING_VALIDATION means: the candidate improved entry quality in development (criteria "
                          "1-7), its observed reference near-strike rate is not higher than version 3's, and the "
                          "filter direction (blocked riskier than passing) agreed in the reference period. It does "
                          "not establish a candidate-wide improvement in both periods; it is a candidate for "
                          "validation on unseen data.",
    "REJECTED": "REJECTED establishes only \"keep the version 3 VIX weights at threshold 5\"; the evidence source says "
                "whether that comes from the filter or from the replacements.",
    "INCONCLUSIVE": "INCONCLUSIVE: no clear answer; version 3 is unchanged.",
}


def criterion_result(c):
    if c["pass"]:
        return "PASS"
    if c.get("indeterminate"):
        return "INDETERMINATE"
    return "WRONG DIRECTION" if c["wrong"] else "FAIL"


def render(report):
    table = cmp.table
    ok_all = report["ok"]
    label = "vix"
    out = ["# E007 VIX confirmation ablation", "",
           "Prerequisite: compare the control with the archived version 3 run using "
           "scripts/compare-diagnostic-runs.py", "", "## Checks", "",
           *table(["Check", "Result", "Detail"], [[n, "PASS" if ok else "FAIL", d] for n, ok, d in report["checks"]]),
           "", f"Checks: {'PASS' if ok_all else 'FAIL'}", ""]
    entry = report["candidate"]
    if entry["dev"] is None:
        out += ["Tables skipped: the control or candidate identity run is missing.", ""]
    else:
        for key, name, period in PERIODS:
            out += render_period(name, entry[key], label) + [""]
            if report["hasNetPnl"]:
                out += [f"Simulated P&L, {name} period (secondary, never a criterion)", "",
                        *table(["Pricing", "Version", "Trades", "Net", "Expectancy", "Profit factor",
                                "Max drawdown", "Stops", "Expectancy per valid day"],
                               e3.pnl_rows(report, label, period)), ""]
        out += ["## Criteria", ""]
        for key, name, _ in PERIODS:
            crit = entry[key]["criteria"]
            note = (" (informational: the reference period can only downgrade, by verdict steps 5 and 6)"
                    if key == "ref" else "")
            out += [f"### {name} period, {label}{note}", "", *table(
                ["Criterion", "Result", "Detail"],
                [[n, criterion_result(crit[n]), crit[n]["detail"]] for n in sorted(crit)]), ""]
            if key == "ref":
                ref = entry["ref"]
                n0, n1 = ref["near"]["control"], ref["near"]["candidate"]
                out += [f"Reference step 5, candidate near-strike rate strictly higher than version 3's "
                        f"({n1[0]}/{n1[1]} vs {n0[0]}/{n0[1]}): downgrade: "
                        f"{'yes' if reference_near_higher(ref) else 'no'}",
                        f"Reference step 6, criterion 2 not held strictly in the reference period "
                        f"({ref['criteria'][2]['detail']}): downgrade: {'no' if ref['criteria'][2]['pass'] else 'yes'}",
                        ""]
    out += ["## Verdict", ""]
    if not ok_all:
        out += ["Verdict withheld: a check failed, so no verdict is valid."]
        return "\n".join(out) + "\n"
    if entry["dev"] is None:
        return "\n".join(out) + "\n"
    dev = entry["dev"]
    out += [f"Verdict {label}: {entry['verdict']} ({entry['step']})",
            f"Evidence source {label}: {entry['evidence']} ({entry['evidenceDetail']})", "",
            VERDICT_TEXT[entry["verdict"]]]
    f_near, b_near = dev["arms"]["F"]["near"], dev["arms"]["B"]["near"]
    if (entry["verdict"] == "REJECTED" and dev["filterDirection"] != -1 and f_near[1] and b_near[1]
            and cmp.compare_fractions(*f_near, *b_near) < 0):
        out.append(f"The filter-only arm looks better than version 3 per trade (near-strike {f_near[0]}/{f_near[1]} "
                   f"vs {b_near[0]}/{b_near[1]}) while the candidate is rejected (D012). This does not change the "
                   f"verdict; it would motivate a separate design, not a re-tuning within E007.")
    return "\n".join(out) + "\n"


def load_run(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def main(argv):
    parser = argparse.ArgumentParser(prog="e007-vix-ablation.py", description=__doc__.split("\n")[0])
    parser.add_argument("--control", required=True)
    parser.add_argument("--candidate", action="append", required=True)
    parser.add_argument("--cell", action="append", default=[])
    parser.add_argument("--expect-dev-days", type=int, default=95)
    parser.add_argument("--expect-ref-days", type=int, default=51)
    try:
        args = parser.parse_args(argv)
    except SystemExit:
        return 2
    if len(args.candidate) != 1:
        print("error: give --candidate exactly once", file=sys.stderr)
        return 2
    try:
        control = load_run(args.control)
        candidate = load_run(args.candidate[0])
        cells = [load_run(p) for p in args.cell]
        for path, run in ((args.control, control), (args.candidate[0], candidate)):
            if cmp.scenario_of(run) is not None:
                raise ValueError(f"{path} is an identity run but has a priceScenario")
        for path, run in zip(args.cell, cells):
            if cmp.scenario_of(run) is None:
                raise ValueError(f"{path} is a cell but has no manifest.assumptions.priceScenario")
        report = analyse(control, [candidate], cells, args.expect_dev_days, args.expect_ref_days)
        text = render(report)
    except (OSError, ValueError, KeyError, TypeError, AssertionError) as e:
        print(f"error: {type(e).__name__}: {e}", file=sys.stderr)
        return 2
    print(text)
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
