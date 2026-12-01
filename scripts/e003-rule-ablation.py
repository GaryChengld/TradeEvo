#!/usr/bin/env python3
"""Check the E003 rule-ablation runs and build the tables, criteria 1-6 and a verdict per candidate.

Usage: python scripts/e003-rule-ablation.py --control V3.json --candidate V7.json --candidate V8.json
           --cell FILE [--cell FILE ...]
Exit code: 0 = all checks pass (whatever the verdicts), 1 = a check failed, 2 = usage or IO error.

--control and --candidate are the identity-pricing runs (no priceScenario, trace on). Each --cell is a
pricing-cell run (a = b in {0.6, 0.8, 1.2}). The twelve runs are version 3 (control), 3a (version 7,
positive-gamma weight 0) and 3b (version 8, both wall weights 0), each at identity and in three cells. The rules
(frozen replay, score check, day classification, criteria 1-6, verdict order) are fixed in
strategies/odte-spx-credit-spread/experiments/E003-rule-ablation.md. No verdict is printed unless every check
passes. Shared helpers come from scripts/compare-entry-candidate.py (E005) and scripts/e009-entry-persistence.py.
"""
import argparse
import copy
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
e9 = _load("e009_entry_persistence", "e009-entry-persistence.py")

trades_of, days_of, settings_of, trade_key = e9.trades_of, e9.days_of, e9.settings_of, e9.trade_key
minutes_between, date_in, valid_dates, opened_dates, label_text = (
    e9.minutes_between, e9.date_in, e9.valid_dates, e9.opened_dates, e9.label_text)

PERIODS = cmp.PERIODS
CELLS = cmp.CELL_VALUES
SCENARIOS = [None] + [(a, a) for a in CELLS]
LABELS = ["control", "3a", "3b"]
EXPECTED_VERSIONS = {"control": 3, "3a": 7, "3b": 8}
ABLATED = {"3a": ("positive-gamma",), "3b": ("call-short-above-wall", "put-short-below-wall")}
FREE_SETTINGS = ("trace", "priceScenario")
SIDE_OF_ACTION = {"SCORE_CALL": "call", "SCORE_PUT": "put", "SCORE_BOTH": "both"}
QUALITY_KEYS = ("spx", "vix", "add", "walls")
MIN_REMOVED = 5  # removed trades with a 60-minute distance: criterion 2, verdict steps 2 and 6
MIN_CHANGED_PAIRS = 5  # criterion 3 binds from this many complete 60-minute pairs of changed trades
MIN_TRADES = (1, 2)  # criterion 5: at least 50 % of version 3's trades, by cross-multiplication
NEAR_FIELD = "distanceAt60mEm"
DIRECTION_TEXT = {1: "riskier", -1: "safer", 0: "no difference", None: "not testable"}
RESULT_TEXT = {"TRUE": "yes", "FALSE": "no", "UNKNOWN": "unknown"}


# ---------------------------------------------------------------- labels and rules

def points_of(run):
    return settings_of(run).get("points") or {}


def label_of(run, control):
    """"control", "3a" or "3b" from the points map alone (other differences are caught by the config check)."""
    points, base = points_of(run), points_of(control)
    if points == base:
        return "control"
    for label, names in ABLATED.items():
        expected = dict(base, **{n: 0 for n in names})
        if expected != base and points == expected:
            return label
    return "other"


def rule_sides(strategy):
    """Score rule name -> "call", "put" or "both"."""
    return {r["name"]: SIDE_OF_ACTION[r.get("action")] for r in strategy.get("rules") or []
            if r.get("action") in SIDE_OF_ACTION}


def gate_rules(strategy):
    return [r.get("name") for r in strategy.get("rules") or [] if r.get("action") == "GATE"]


def require_replayable(run):
    """Usage errors: settings the frozen replay does not model (GATE rules, minimum credit, entries, confirmation)."""
    gates = gate_rules(run["strategy"])
    if gates:
        raise ValueError(f"the control strategy has GATE rules {gates}; the replay does not model gates")
    s = settings_of(run)
    if s.get("enforceMinCredit", False) is not False:
        raise ValueError("the control has enforceMinCredit true; the replay does not model the minimum credit")
    if s.get("maxEntriesPerDay", 1) != 1:
        raise ValueError(f"the control has maxEntriesPerDay {s.get('maxEntriesPerDay')}; the replay assumes 1")
    confirmation = [k for k in e9.CONFIRMATION_KEYS if k in s]
    if confirmation:
        raise ValueError(f"the control has {confirmation}; the replay does not model entry confirmation")


# ---------------------------------------------------------------- scores and the frozen replay

def _split(name, sides):
    side = sides[name]
    return side in ("call", "both"), side in ("put", "both")


def expected_scores(row, points, ablated, sides):
    """The stored scores minus each ablated rule's points on its own side(s) where its stored result is TRUE."""
    call, put = row["callScore"], row["putScore"]
    results = row.get("ruleResults") or {}
    for name in ablated:
        if results.get(name) == "TRUE":
            on_call, on_put = _split(name, sides)
            call -= points[name] if on_call else 0
            put -= points[name] if on_put else 0
    return call, put


def scores_consistent(row, points, sides):
    """Stored scores equal the sum of the weights of the TRUE score rules per side."""
    results = row.get("ruleResults") or {}
    call = put = 0
    for name in sides:
        if results.get(name) == "TRUE":
            on_call, on_put = _split(name, sides)
            call += points.get(name, 0) if on_call else 0
            put += points.get(name, 0) if on_put else 0
    return (row.get("callScore"), row.get("putScore")) == (call, put)


def hms(time):
    return time if time.count(":") == 2 else time + ":00"


def trace_of(run):
    return run["details"].get("trace") or []


def window_rows(run):
    """Control trace rows inside the entry window (inclusive), by date, in time order."""
    s = settings_of(run)
    start, end = hms(s.get("entryStart", "10:00")), hms(s.get("entryEnd", "15:00"))
    by_date = {}
    for r in trace_of(run):
        if start <= r["time"] <= end:
            by_date.setdefault(r["date"], []).append(r)
    for rows in by_date.values():
        rows.sort(key=lambda r: r["time"])
    return by_date


def eligible_entry(row, points, ablated, sides, threshold, slippage):
    """(time, side, shortStrike, longStrike) if the trace row is an eligible entry under the ablated weights, else
    None: valid quality, expected scores, threshold, no tie, the winning side's stored candidate priced above the
    slippage (the frozen procedure of the spec, Checks). The entry window and data-error days are the caller's."""
    quality = row.get("quality") or {}
    if any((quality.get(k) or {}).get("status") != "VALID" for k in QUALITY_KEYS):
        return None
    call, put = expected_scores(row, points, ablated, sides)
    call_ok, put_ok = call >= threshold, put >= threshold
    if not call_ok and not put_ok or call_ok and put_ok and call == put:
        return None
    side = "CALL" if call_ok and (not put_ok or call > put) else "PUT"
    candidate = (row.get("candidates") or {}).get(side.lower())
    if not candidate or candidate.get("price") is None or candidate["price"] - slippage <= 0:
        return None
    return row["time"], side, candidate["shortStrike"], candidate["longStrike"]


def replay_entries(control, ablated):
    """Date -> (entryTime, side, shortStrike, longStrike) or None, by the frozen procedure of the spec (Checks)."""
    require_replayable(control)
    s = settings_of(control)
    points, sides = points_of(control), rule_sides(control["strategy"])
    threshold, slippage = s["scoreThreshold"], s["slippage"]
    errors = {e.get("date") for e in control["details"].get("dataErrors") or []}
    rows_by_date = window_rows(control)
    result = {d: None for d in {d["date"] for d in days_of(control)} | {r["date"] for r in trace_of(control)}}
    for day, rows in rows_by_date.items():
        if day in errors:
            continue
        for r in rows:
            entry = eligible_entry(r, points, ablated, sides, threshold, slippage)
            if entry is not None:
                result[day] = entry
                break
    return result


def entries_of(run):
    return {t["date"]: (t["entryTime"], t["side"], t["shortStrike"], t["longStrike"]) for t in trades_of(run)}


def entry_differences(run, replay):
    entries = entries_of(run)
    return [f"{d}: run {entries.get(d)} vs replay {replay.get(d)}"
            for d in sorted(set(entries) | set(replay)) if entries.get(d) != replay.get(d)]


def score_mismatches(control, candidate, ablated):
    """"date time" for every timestamp in both traces where the candidate's stored scores differ from expected."""
    points, sides = points_of(control), rule_sides(control["strategy"])
    by_key = {(r["date"], r["time"]): r for r in trace_of(control)}
    out = []
    for r in trace_of(candidate):
        c = by_key.get((r["date"], r["time"]))
        if c is not None and (r.get("callScore"), r.get("putScore")) != expected_scores(c, points, ablated, sides):
            out.append(f"{r['date']} {r['time']}")
    return out


# ---------------------------------------------------------------- checks

def checks(control, candidates, cells, expect_dev_days=None, expect_ref_days=None):
    """All checks of the spec (Checks); returns the check list and the (label, scenario) -> [runs] index."""
    require_replayable(control)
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
    add("run matrix: version 3, 3a and 3b, each at identity pricing and in the three cells, exactly once",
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
        for name in ABLATED.get(label, ()):
            if name in settings.get("points", {}):
                settings["points"][name] = base_points.get(name)
        return strategy

    reference = comparable(control, "control")
    add("strategy configs equal except version, the ablated weights, trace and priceScenario",
        all(comparable(r, label) == reference for label, _, r in labelled))
    wrong_versions = [f"{label} v{r['strategy'].get('version')}" for label, _, r in labelled
                      if label not in EXPECTED_VERSIONS or r["strategy"].get("version") != EXPECTED_VERSIONS[label]]
    add("version 3 (control), 3a = version 7 (positive-gamma 0), 3b = version 8 (both wall weights 0)",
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

    # stored scores and the replay
    points, sides = base_points, rule_sides(control["strategy"])
    control_trace = trace_of(control)
    inconsistent = [f"{r['date']} {r['time']}" for r in control_trace if not scores_consistent(r, points, sides)]
    add("control trace: stored scores equal the weights applied to the stored rule results",
        control_trace and not inconsistent, "no trace" if not control_trace else "; ".join(inconsistent[:6]))
    diff = entry_differences(control, replay_entries(control, ()))
    add("replay with version 3's weights reproduces every version 3 trade (date, time, side, strikes)",
        control_trace and not diff, "no trace" if not control_trace else "; ".join(diff[:6]))
    for label in ("3a", "3b"):
        cand = run_of(label, None)
        if cand is None:
            continue
        diff = entry_differences(cand, replay_entries(control, ABLATED[label]))
        add(f"{label} entries equal the replay of the control trace on every day", control_trace and not diff,
            "no control trace" if not control_trace else "; ".join(diff[:6]))
        cand_trace = trace_of(cand)
        bad = score_mismatches(control, cand, ABLATED[label])
        add(f"{label} score check: stored scores equal the expected scores at every common timestamp",
            cand_trace and not bad, "no trace" if not cand_trace else "; ".join(bad[:6]))
        missing_rules = [f"{r['date']} {r['time']}" for r in cand_trace
                         if any((r.get("ruleResults") or {}).get(n) not in ("TRUE", "FALSE", "UNKNOWN")
                                for n in ABLATED[label])]
        weights = [n for n in ABLATED[label] if points_of(cand).get(n) != 0]
        add(f"{label}: the ablated rules are still evaluated (in every trace row's ruleResults) and earn 0",
            cand_trace and not missing_rules and not weights,
            "no trace" if not cand_trace else "; ".join(missing_rules[:6] + [f"{n} weight not 0" for n in weights]))

    # per pricing cell: what each ablation may change
    def kept_same_or_earlier(ct, bt):
        """Kept earlier, or at the same time as the same trade (side and strikes)."""
        return bt is not None and (bt["entryTime"] < ct["entryTime"]
                                   or bt["entryTime"] == ct["entryTime"] and trade_key(bt) == trade_key(ct))

    def ablated_true(t, label):
        return any((t.get("ruleResults") or {}).get(n) == "TRUE" for n in ABLATED[label])

    added, earlier, not_identical, not_kept = [], [], [], []
    for s in SCENARIOS:
        c = run_of("control", s)
        if c is None:
            continue
        c_by = {t["date"]: t for t in trades_of(c)}
        a, b = run_of("3a", s), run_of("3b", s)
        if a is not None:
            a_by = {t["date"]: t for t in trades_of(a)}
            for t in trades_of(a):
                ct = c_by.get(t["date"])
                if ct is None:
                    added.append(f"{label_text(s)} {t['date']}")
                elif t["entryTime"] < ct["entryTime"]:
                    earlier.append(f"{label_text(s)} {t['date']}")
            not_identical += [f"{label_text(s)} {ct['date']}" for ct in trades_of(c) if not ablated_true(ct, "3a")
                              and (ct["date"] not in a_by or trade_key(a_by[ct["date"]]) != trade_key(ct))]
        if b is not None:
            b_by = {t["date"]: t for t in trades_of(b)}
            not_kept += [f"{label_text(s)} {ct['date']}" for ct in trades_of(c) if not ablated_true(ct, "3b")
                         and not kept_same_or_earlier(ct, b_by.get(ct["date"]))]
    add("3a has no trade on a version 3 no-trade date (same pricing cell)", not added, "; ".join(added[:6]))
    add("3a entry not earlier than version 3's on matched dates (same pricing cell)", not earlier,
        "; ".join(earlier[:6]))
    add("3a: every version 3 trade without positive-gamma TRUE at its entry step is identical in 3a",
        not not_identical, "; ".join(not_identical[:6]))
    add("3b: every version 3 trade without a wall rule TRUE at its entry step is kept, earlier or at the same time "
        "as the same trade (side and strikes)", not not_kept, "; ".join(not_kept[:6]))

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

def covered(cv):
    """At least 90 % of the trades have the value (cmp.MIN_COVERAGE), by cross-multiplication."""
    return cv[1] > 0 and cv[0] * cmp.MIN_COVERAGE[1] >= cmp.MIN_COVERAGE[0] * cv[1]


def group_stats(trades):
    obs = cmp.observed(trades, NEAR_FIELD)
    return {"n": len(trades), "near": cmp.near_counts(trades), "itm": cmp.itm_counts(trades),
            "med60": cmp.med([t[NEAR_FIELD] for t in obs]), "observed60": len(obs)}


def removed_check(groups):
    """Criterion 2 in one period: (direction, holds, text); direction +1 riskier, -1 safer, 0 tie, None untestable."""
    r, i = groups["removed"], groups["identical"]
    if r["observed60"] < MIN_REMOVED:
        return None, False, f"{r['observed60']} removed trades with a 60-minute distance (need {MIN_REMOVED})"
    if i["observed60"] == 0:
        return None, False, "no identical trade with a 60-minute distance"
    rn, kn = r["near"], i["near"]
    direction = cmp.compare_fractions(*rn, *kn)
    rates = f"removed near-strike {rn[0]}/{rn[1]} vs identical {kn[0]}/{kn[1]}"
    medians = f"median 60-minute EM {cmp.fmt(r['med60'])} vs {cmp.fmt(i['med60'])}"
    if direction == 0:
        return 0, False, f"tie: {rates}"
    if direction < 0:
        return -1, False, f"reversal (removed trades safer): {rates}"
    if not r["med60"] < i["med60"]:
        return 1, False, f"removed median not lower: {rates}, {medians}"
    return 1, True, f"{rates}, {medians}"


def period_stats(control, candidate, period):
    """Day classes, removed against identical, changed pairs, replacement split and criteria 1-6 for one period."""
    c_by = {t["date"]: t for t in trades_of(control) if date_in(t["date"], period)}
    k_by = {t["date"]: t for t in trades_of(candidate) if date_in(t["date"], period)}
    valid = valid_dates(control, period)
    both = sorted(set(c_by) & set(k_by))
    identical = [d for d in both if trade_key(c_by[d]) == trade_key(k_by[d])]
    changed = [d for d in both if trade_key(c_by[d]) != trade_key(k_by[d])]
    removed, added = sorted(set(c_by) - set(k_by)), sorted(set(k_by) - set(c_by))
    classes = {"identical": len(identical), "changed": len(changed), "removed": len(removed), "added": len(added),
               "none": len(valid - set(c_by) - set(k_by))}
    c, k = [c_by[d] for d in sorted(c_by)], [k_by[d] for d in sorted(k_by)]
    pairs_list = [(c_by[d], k_by[d]) for d in changed]
    removed_trades, added_trades = [c_by[d] for d in removed], [k_by[d] for d in added]
    groups = {"removed": group_stats(removed_trades), "identical": group_stats([c_by[d] for d in identical]),
              "added": group_stats(added_trades)}

    pairs = {h: cmp.pair_stats(pairs_list, lambda t, f=f: t.get(f), lambda t, f=f: cmp.points(t, f))
             for h, f in cmp.HORIZONS}
    pairs["close"] = cmp.pair_stats(
        pairs_list, lambda t: t.get("closeDistanceEm"),
        lambda t: cmp.points(t, "closeDistanceEm") if t.get("closeDistanceEm") is not None else None)
    pairs["itm"] = cmp.itm_pair_stats(pairs_list)
    delays = [minutes_between(a["entryTime"], b["entryTime"]) for a, b in pairs_list]
    sides = Counter("same" if b["side"] == a["side"] else "other" for a, b in pairs_list)
    cand_near = cmp.near_counts([b for _, b in pairs_list])[0]
    v3_near = cmp.near_counts([a for a, _ in pairs_list])[0]
    added_near = groups["added"]["near"][0]
    replacement = {"candNear": cand_near, "v3Near": v3_near, "addedNear": added_near,
                   "diff": cand_near + added_near - v3_near}

    cov = {h: {"control": (len(cmp.observed(c, f)), len(c)), "candidate": (len(cmp.observed(k, f)), len(k))}
           for h, f in cmp.HORIZONS}
    near = {"control": cmp.near_counts(c), "candidate": cmp.near_counts(k)}
    itm = {"control": cmp.itm_counts(c), "candidate": cmp.itm_counts(k)}
    init = {"control": cmp.med([cmp.initial_em(t) for t in c]), "candidate": cmp.med([cmp.initial_em(t) for t in k])}

    fmt = cmp.fmt
    n0, n1 = near["control"], near["candidate"]
    crit1 = cmp.compare_fractions(*n1, *n0) if n0[1] and n1[1] else None
    direction, holds2, text2 = removed_check(groups)
    p60 = pairs["60"]
    binds3 = p60["n"] >= MIN_CHANGED_PAIRS
    i0, i1 = itm["control"], itm["candidate"]
    crit4 = cmp.compare_fractions(*i1, *i0) if i0[1] and i1[1] else None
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
    }
    return {"control": c, "candidate": k, "classes": classes, "groups": groups, "changedPairs": pairs,
            "changedTrades": pairs_list, "removedTrades": removed_trades, "addedTrades": added_trades,
            "changedSides": sides, "delays": delays, "replacement": replacement, "near": near, "itm": itm,
            "init": init, "coverage": cov, "criteria": criteria, "removedDirection": direction,
            "validDays": len(valid)}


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
    observed60 = dev["groups"]["removed"]["observed60"]
    if observed60 < MIN_REMOVED:
        return "INCONCLUSIVE", f"step 2: {observed60} removed trades with a 60-minute distance (need {MIN_REMOVED})"
    crit = dev["criteria"]
    reasons = []
    if crit[1]["wrong"]:
        n0, n1 = dev["near"]["control"], dev["near"]["candidate"]
        reasons.append(f"candidate near-strike {n1[0]}/{n1[1]} strictly higher than version 3's {n0[0]}/{n0[1]}")
    if dev["removedDirection"] == -1:
        reasons.append(f"removed trades strictly safer than the identical ones ({crit[2]['detail']})")
    if reasons:
        return "REJECTED", "step 3: " + "; ".join(reasons)
    failing = [n for n in sorted(crit) if not crit[n]["pass"]]
    if failing:
        return "INCONCLUSIVE", "step 4: " + "; ".join(f"criterion {n} not met ({crit[n]['detail']})" for n in failing)
    if reference_near_higher(ref):
        n0, n1 = ref["near"]["control"], ref["near"]["candidate"]
        return "INCONCLUSIVE", (f"step 5: reference near-strike {n1[0]}/{n1[1]} strictly higher than version 3's "
                                f"{n0[0]}/{n0[1]}")
    if not ref["criteria"][2]["pass"]:
        return "INCONCLUSIVE", f"step 6: criterion 2 does not hold strictly in the reference period: " \
                               f"{ref['criteria'][2]['detail']}"
    return "PENDING_VALIDATION", f"steps 1-6 passed; reference agreement: {ref['criteria'][2]['detail']}"


def evidence_source(dev):
    """Where the adverse evidence came from: "removed", "replacement", "both" or "neither"."""
    removed = dev["removedDirection"] == -1
    p60 = dev["changedPairs"]["60"]
    replacement = dev["replacement"]["diff"] > 0 or p60["worse"] > p60["better"]
    return {(True, True): "both", (True, False): "removed", (False, True): "replacement",
            (False, False): "neither"}[(removed, replacement)]


def analyse(control, candidates, cells, expect_dev_days=None, expect_ref_days=None):
    """Checks, period statistics per candidate and, only when every check passes, the verdicts."""
    check_list, index = checks(control, candidates, cells, expect_dev_days, expect_ref_days)
    ok_all = all(ok for _, ok, _ in check_list)
    ctrl = (index.get(("control", None)) or [None])[0]
    result = {}
    for cand in candidates:
        label = label_of(cand, control)
        entry = {"run": cand, "dev": None, "ref": None, "verdict": None, "step": None, "evidence": None}
        if ctrl is not None and cmp.scenario_of(cand) is None:
            entry["dev"] = period_stats(ctrl, cand, PERIODS[0][2])
            entry["ref"] = period_stats(ctrl, cand, PERIODS[1][2])
            if ok_all:
                entry["verdict"], entry["step"] = verdict_for(entry["dev"], entry["ref"])
                entry["evidence"] = evidence_source(entry["dev"])
        result[label] = entry
    runs = [control] + list(candidates) + list(cells)
    return {"checks": check_list, "ok": ok_all, "candidates": result, "control": control, "runs": index,
            "hasNetPnl": all(t.get("netPnl") is not None for r in runs for t in trades_of(r))}


# ---------------------------------------------------------------- output

def render_period(name, stats, label):
    fmt, frac, table, med = cmp.fmt, cmp.frac, cmp.table, cmp.med
    out = [f"### {name} period, {label}", ""]
    cl = stats["classes"]
    c, k = stats["control"], stats["candidate"]
    out += table(["Day class", "Days"], [["identical", cl["identical"]], ["changed", cl["changed"]],
                                         ["removed (version 3 only)", cl["removed"]],
                                         ["added (candidate only" + (", must be 0)" if label == "3a" else ")"),
                                          cl["added"]],
                                         ["no trade", cl["none"]]])

    # removed against identical
    g = stats["groups"]
    out += ["", "Removed against identical trades (version 3 outcomes)", ""]
    rows = [[text, g[key]["n"], g[key]["observed60"], frac(*g[key]["near"]), frac(*g[key]["itm"]),
             fmt(g[key]["med60"])]
            for key, text in (("removed", "removed"), ("identical", "identical"),
                              ("added", "added (candidate outcomes)"))]
    out += table(["Group", "trades", "with a 60-min distance", "near-strike at 60 min", "in the money at close",
                  "median 60-min EM"], rows)
    out += ["", f"Removed trades against identical ones: {DIRECTION_TEXT[stats['removedDirection']]} "
                f"({stats['criteria'][2]['detail']})", ""]

    # changed trades
    delays = Counter(stats["delays"])
    out += ["Entry delay of changed trades (minutes, candidate - version 3): " + (
        ", ".join(f"{d}: {n}" for d, n in sorted(delays.items())) or "none")
            + f"; median {fmt(med(stats['delays']), 1)}",
            f"Changed trades, same / other side: {stats['changedSides']['same']} / {stats['changedSides']['other']}",
            "", "Changed trades, paired differences candidate - version 3 (complete pairs only)", ""]
    rows = []
    for key, text in e9.HORIZON_KEYS:
        p = stats["changedPairs"][key]
        rows.append([text, p["n"], p["better"], p["worse"], p["tie"], fmt(p["median_em"]), fmt(p["median_pts"], 1)])
    p = stats["changedPairs"]["itm"]
    rows.append(["close in the money", p["n"], p["better"], p["worse"], p["tie"], "n/a", "n/a"])
    out += table(["Metric", "complete pairs", "better", "worse", "tie", "median EM", "median points"], rows)

    # replacement split
    r = stats["replacement"]
    rn = g["removed"]["near"][0]
    n0, n1 = stats["near"]["control"], stats["near"]["candidate"]
    out += ["", f"Replacement trades: near-strike on changed days candidate {r['candNear']} vs version 3 "
                f"{r['v3Near']}, added trades {r['addedNear']}: difference {r['diff']:+d}",
            f"Removed trades: version 3 near-strike {rn}. Candidate-wide near-strike count difference "
            f"{n1[0] - n0[0]:+d} = replacement {r['diff']:+d} - removed {rn} (identical trades are equal in both)", ""]

    # rule binding
    names = ABLATED.get(label, ())
    out += ["Rule binding (version 3 entry step of each removed or changed trade)", ""]
    rows = []
    entries = [(t, None) for t in stats["removedTrades"]] + list(stats["changedTrades"])
    for ct, kt in sorted(entries, key=lambda e: e[0]["date"]):
        results = ct.get("ruleResults") or {}
        rows.append([ct["date"], "removed" if kt is None else "changed", ct["entryTime"], ct["side"],
                     ct.get("callScore", "n/a"), ct.get("putScore", "n/a")]
                    + [RESULT_TEXT.get(results.get(n), "n/a") for n in names]
                    + ["none" if kt is None else f"{kt['entryTime']} {kt['side']}"])
    out += table(["Date", "Class", "v3 entry", "v3 side", "call score", "put score"]
                 + [f"{n} TRUE" for n in names] + ["candidate entry"], rows)

    # direction and strikes
    sides = lambda trades: f"{sum(t['side'] == 'CALL' for t in trades)} / {sum(t['side'] == 'PUT' for t in trades)}"
    delta = lambda trades: fmt(med([abs(t["shortDelta"]) for t in trades if t.get("shortDelta") is not None]), 4)
    out += ["", "Direction and strikes", ""]
    out += table(["", "version 3", label],
                 [["call / put trades", sides(c), sides(k)],
                  ["side changes on changed days", "", f"{stats['changedSides']['other']} of {cl['changed']}"],
                  ["median initial distance EM", fmt(stats["init"]["control"]), fmt(stats["init"]["candidate"])],
                  ["median initial distance points", fmt(med([cmp.initial_pts(t) for t in c]), 1),
                   fmt(med([cmp.initial_pts(t) for t in k]), 1)],
                  ["median short delta", delta(c), delta(k)]])

    # frequency
    days = stats["validDays"]
    per_day = lambda x: fmt(x / days if days else None)
    out += ["", "Frequency", ""]
    out += table(["", "version 3", label],
                 [["trades", len(c), len(k)],
                  ["days with a trade", len({t['date'] for t in c}), len({t['date'] for t in k})],
                  ["trades per valid day", per_day(len(c)), per_day(len(k))],
                  ["near-strike trades per valid day", per_day(n0[0]), per_day(n1[0])]])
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
    return out


def pnl_rows(report, label, period):
    """E009's P&L rows (unchanged) plus the expectancy per valid day of the same run and period."""
    rows = []
    keys = [(None if a == 1.0 else (a, a), text) for a in cmp.PNL_VALUES for text in ("control", label)]
    for row, (scenario, text) in zip(e9.pnl_rows(report, label, period), keys):
        runs = report["runs"].get((text, scenario))
        if not runs:
            rows.append(row + [""])
            continue
        days = len(valid_dates(runs[0], period))
        net = math.fsum(t["netPnl"] for t in trades_of(runs[0]) if date_in(t["date"], period))
        rows.append(row + [f"{net / days:+.2f}" if days else "n/a"])
    return rows


def render(report):
    table = cmp.table
    ok_all = report["ok"]
    out = ["# E003 rule ablation", "",
           "Prerequisite: compare the control with the archived version 3 run using "
           "scripts/compare-diagnostic-runs.py", "", "## Checks", "",
           *table(["Check", "Result", "Detail"], [[n, "PASS" if ok else "FAIL", d] for n, ok, d in report["checks"]]),
           "", f"Checks: {'PASS' if ok_all else 'FAIL'}", ""]
    for label, entry in report["candidates"].items():
        out += [f"# Candidate {label}", ""]
        if entry["dev"] is None:
            out += ["Tables skipped: the control or candidate identity run is missing.", ""]
            continue
        for key, name, period in PERIODS:
            out += render_period(name, entry[key], label) + [""]
            if report["hasNetPnl"]:
                out += [f"Simulated P&L, {name} period (secondary, never a criterion)", "",
                        *table(["Pricing", "Version", "Trades", "Net", "Expectancy", "Profit factor",
                                "Max drawdown", "Stops", "Expectancy per valid day"],
                               pnl_rows(report, label, period)), ""]
        out += ["## Criteria", ""]
        for key, name, _ in PERIODS:
            crit = entry[key]["criteria"]
            note = (" (informational: the reference period can only downgrade, by verdict steps 5 and 6)"
                    if key == "ref" else "")
            out += [f"### {name} period, {label}{note}", "", *table(
                ["Criterion", "Result", "Detail"],
                [[n, "PASS" if crit[n]["pass"] else "WRONG DIRECTION" if crit[n]["wrong"] else "FAIL",
                  crit[n]["detail"]] for n in sorted(crit)]), ""]
            if key == "ref":
                ref = entry["ref"]
                n0, n1 = ref["near"]["control"], ref["near"]["candidate"]
                out += [f"Reference step 5, candidate near-strike rate strictly higher than version 3's "
                        f"({n1[0]}/{n1[1]} vs {n0[0]}/{n0[1]}): downgrade: "
                        f"{'yes' if reference_near_higher(ref) else 'no'}",
                        f"Reference step 6, criterion 2 not held strictly in the reference period "
                        f"({ref['criteria'][2]['detail']}): downgrade: {'no' if ref['criteria'][2]['pass'] else 'yes'}",
                        ""]
    out += ["## Verdicts", ""]
    if not ok_all:
        out += ["Verdict withheld: a check failed, so no verdict is valid."]
        return "\n".join(out) + "\n"
    for label, entry in report["candidates"].items():
        dev = entry["dev"]
        if dev is None:
            continue
        p60 = dev["changedPairs"]["60"]
        out += [f"Verdict {label}: {entry['verdict']} ({entry['step']})",
                f"Evidence source {label}: {entry['evidence']} (removed trades against the identical ones: "
                f"{DIRECTION_TEXT[dev['removedDirection']]}; replacement trades: near-strike difference "
                f"{dev['replacement']['diff']:+d}, "
                f"changed 60-minute pairs better {p60['better']}, worse {p60['worse']})"]
        if entry["verdict"] == "REJECTED":
            out.append(f"{label}: REJECTED establishes only \"keep the version 3 weight at threshold 5\".")
        out.append("")
    return "\n".join(out) + "\n"


def load_run(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def main(argv):
    parser = argparse.ArgumentParser(prog="e003-rule-ablation.py", description=__doc__.split("\n")[0])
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
        text = render(report)
    except (OSError, ValueError, KeyError, TypeError) as e:
        print(f"error: {type(e).__name__}: {e}", file=sys.stderr)
        return 2
    print(text)
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
