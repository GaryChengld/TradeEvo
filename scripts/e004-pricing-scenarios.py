#!/usr/bin/env python3
"""Check the E004 pricing-scenario runs and build the C1-C7 tables.

Usage: python scripts/e004-pricing-scenarios.py CONTROL.json CELL1.json [CELL2.json ...]
Exit code: 0 = all acceptance checks pass, 1 = an acceptance check failed, 2 = usage or IO error.

CONTROL is the version 3 run without priceScenario. Each CELL is a scenario run; its entry and mark
multipliers are read from manifest.assumptions.priceScenario. The rules (tests, ties, empty groups,
ROBUST / SENSITIVE / REVERSED / INCOMPLETE) are fixed in
strategies/odte-spx-credit-spread/experiments/E004-pricing-sensitivity.md.
"""
import json
import math
import sys
from collections import Counter

GRID = [0.6, 0.8, 1.0, 1.2]
ALL_CELLS = [(a, b) for a in GRID for b in GRID]
SYMMETRIC = [(g, g) for g in GRID]
ENTRY_KEYS = ["date", "entryTime", "side", "shortStrike", "longStrike", "entryPrice",
              "callScore", "putScore", "ruleResults"]
DEV_PERIOD = ("2026-04-01", "2026-08-31")
REF_PERIOD = ("2026-09-01", "2026-11-24")
TIE_TOLERANCE = 1e-9  # intrinsic comparison only; the tests themselves use exact comparisons


# ---------------------------------------------------------------- trade helpers

def commission_of(run):
    return run["manifest"]["assumptions"].get("commission", 0)


def trades_of(run):
    return run["details"]["trades"]


def width_of(t):
    return abs(t["longStrike"] - t["shortStrike"])


def intrinsic_at_close(t):
    return min(width_of(t), max(0.0, -t["closeDistancePts"]))


def hold_to_close(t, commission):
    """P&L if the trade were held to the close at its own entry fill (unscaled intrinsic)."""
    return (t["entryFill"] - intrinsic_at_close(t)) * 100 - 2 * commission


def total(values):
    return math.fsum(values)


def expectancy(trades):
    return total(t["netPnl"] for t in trades) / len(trades) if trades else None


def in_period(t, period):
    return period[0] <= t["date"] <= period[1]


def opened_score(t):
    return t["callScore"] if t["side"] == "CALL" else t["putScore"]


def wall_true(t):
    rule = "call-short-above-wall" if t["side"] == "CALL" else "put-short-below-wall"
    return t["ruleResults"].get(rule) == "TRUE"


def gamma_true(t):
    return t["ruleResults"].get("positive-gamma") == "TRUE"


def score_group(t):
    return "5" if opened_score(t) == 5 else ">=6" if opened_score(t) >= 6 else "other"


def max_drawdown(trades):
    peak = cumulative = worst = 0.0
    for t in sorted(trades, key=lambda x: (x["date"], x["entryTime"])):
        cumulative += t["netPnl"]
        peak = max(peak, cumulative)
        worst = max(worst, peak - cumulative)
    return worst


def profit_factor(trades):
    wins = total(t["netPnl"] for t in trades if t["netPnl"] > 0)
    losses = -total(t["netPnl"] for t in trades if t["netPnl"] < 0)
    return wins / losses if losses else None


# ---------------------------------------------------------------- the seven tests
# Each returns (passed, text): True / False, or None when a group is empty (not testable).
# A tie counts as False.

def test_c1(trades):
    if not trades:
        return None, "no trades"
    net = total(t["netPnl"] for t in trades)
    return net > 0, f"net {net:+.2f}"


def test_c2(trades):
    losses = [t for t in trades if t["netPnl"] < 0]
    if not losses:
        return None, "no losing trades"
    unconfirmed = [t for t in losses if t["exitReason"] == "STOP_LOSS"
                   and t["horizonBreached"] is False and t["closeOtm"] is True]
    share = len(unconfirmed) / len(losses)
    return share > 0.5, f"{len(unconfirmed)} of {len(losses)} losses = {share * 100:.1f} %"


def test_c3(trades, commission):
    stops = [t for t in trades if t["exitReason"] == "STOP_LOSS"]
    if not stops:
        return None, "no stops"
    held = total(hold_to_close(t, commission) for t in stops)
    actual = total(t["netPnl"] for t in stops)
    diff = held - actual
    return diff > 0, f"{len(stops)} stops, held {held:+.1f} vs actual {actual:+.1f}, diff {diff:+.1f}"


def test_c4(trades):
    dev = [t for t in trades if in_period(t, DEV_PERIOD)]
    ref = [t for t in trades if in_period(t, REF_PERIOD)]
    if not dev or not ref:
        return None, "empty period"
    d, r = total(t["netPnl"] for t in dev), total(t["netPnl"] for t in ref)
    return d < 0 and r > 0, f"{d:+.0f} / {r:+.0f}"


def compare_expectancy(first, second, direction):
    """direction +1: first must be greater than second, -1: smaller. Tie fails."""
    if not first or not second:
        return None, "empty group"
    e1, e2 = expectancy(first), expectancy(second)
    return (e1 - e2) * direction > 0, f"{e1:+.2f} vs {e2:+.2f}"


def test_c5(trades):
    first = [t for t in trades if t["entryTime"][:5] == "10:00"]
    later = [t for t in trades if "10:05" <= t["entryTime"][:5] <= "10:55"]
    return compare_expectancy(first, later, -1)


def test_c6(trades):
    return compare_expectancy([t for t in trades if t["side"] == "PUT"],
                              [t for t in trades if t["side"] == "CALL"], +1)


# C7a-f: (id, subgroup name, first-group predicate, second-group predicate, period)
C7_PAIRS = [
    ("wall TRUE vs not TRUE", wall_true, lambda t: not wall_true(t)),
    ("score 5 vs >= 6", lambda t: score_group(t) == "5", lambda t: score_group(t) == ">=6"),
    ("gamma TRUE vs not TRUE", gamma_true, lambda t: not gamma_true(t)),
]
C7_TESTS = {}
for _i, (_label, _first, _second) in enumerate(C7_PAIRS):
    for _j, (_name, _period) in enumerate([("dev", DEV_PERIOD), ("ref", REF_PERIOD)]):
        C7_TESTS["C7" + "abcdef"[2 * _i + _j]] = (f"{_label}, {_name} period", _first, _second, _period)


def c7_difference(trades, test_id):
    """expectancy(first) - expectancy(second) in the test's period, or None when a group is empty."""
    _, first, second, period = C7_TESTS[test_id]
    in_p = [t for t in trades if in_period(t, period)]
    g1, g2 = [t for t in in_p if first(t)], [t for t in in_p if second(t)]
    if not g1 or not g2:
        return None
    return expectancy(g1) - expectancy(g2)


def sign_of(x):
    return None if x is None or x == 0 else (1 if x > 0 else -1)


def c7_baseline_signs(control_trades):
    return {tid: sign_of(c7_difference(control_trades, tid)) for tid in C7_TESTS}


def test_c7(trades, baseline_signs, test_id):
    base = baseline_signs[test_id]
    diff = c7_difference(trades, test_id)
    if base is None or diff is None:
        return None, "empty group or no baseline sign"
    return sign_of(diff) == base, f"diff {diff:+.2f} (baseline sign {base:+d})"


# ---------------------------------------------------------------- classification

def classify(results):
    """results: {(a, b): True / False / None}. Returns (label, (passing, failing, untestable))."""
    values = [results[c] for c in ALL_CELLS]
    counts = (values.count(True), values.count(False), values.count(None))
    sym = [results[c] for c in SYMMETRIC]
    if False in sym:
        return "REVERSED", counts
    if counts[1] == 0 and counts[2] == 0:
        return "ROBUST", counts
    if counts[1] > 0 and all(v is True for v in sym):
        return "SENSITIVE", counts
    return "INCOMPLETE", counts


# ---------------------------------------------------------------- analysis

def scenario_of(run):
    s = run["manifest"]["assumptions"].get("priceScenario")
    return None if s is None else (s["entryMultiplier"], s["markMultiplier"])


def comparable_strategy(run):
    """The strategy object without the two settings that are allowed to differ."""
    strategy = json.loads(json.dumps(run.get("strategy")))
    if isinstance(strategy, dict) and isinstance(strategy.get("settings"), dict):
        strategy["settings"].pop("trace", None)
        strategy["settings"].pop("priceScenario", None)
    return strategy


def entries(run):
    return [tuple(t[k] for k in ENTRY_KEYS) for t in trades_of(run)]


def hold_all(run):
    """All-trade hold-to-close P&L at full precision, rounded once to cents."""
    commission = commission_of(run)
    return round(total(hold_to_close(t, commission) for t in trades_of(run)), 2)


def analyse(control, cells):
    runs = [control] + cells
    scenarios = [scenario_of(c) for c in cells]
    by_cell = {s: c for s, c in zip(scenarios, cells)}
    checks = []

    def add(name, ok, detail=""):
        checks.append((name, bool(ok), detail))

    def same(name, values):
        # a missing (null) value must fail: absent fields would otherwise all compare equal
        distinct = {json.dumps(v, sort_keys=True) for v in values}
        present = all(v is not None for v in values)
        add(name, present and len(distinct) == 1,
            "" if present and len(distinct) == 1 else "value missing" if not present
            else f"{len(distinct)} different values")

    same("same engine commit in all runs", [r["manifest"].get("engineCommit") for r in runs])
    add("all runs from a clean tree", all(r["manifest"].get("engineDirty") is False for r in runs))
    same("same data hash in all runs", [r["manifest"].get("dataHash") for r in runs])
    same("same pricing hash in all runs", [r["manifest"]["assumptions"].get("pricingHash") for r in runs])
    add("control has no priceScenario", scenario_of(control) is None)

    counts = Counter(scenarios)
    add("exactly the 16 grid cells, no duplicates",
        sorted(counts) == sorted(ALL_CELLS) and all(n == 1 for n in counts.values()),
        f"{len(cells)} cell files, {sum(1 for n in counts.values() if n > 1)} duplicated")

    control_strategy = comparable_strategy(control)
    add("same strategy config",
        control_strategy is not None and all(comparable_strategy(c) == control_strategy for c in cells),
        "ignoring settings.trace and settings.priceScenario")

    missing_values = [(label, t.get("date"), field)
                      for label, run in [("control", control)] + [(str(s), c) for s, c in by_cell.items()]
                      for t in trades_of(run) for field in ("netPnl", "closeDistancePts") if t.get(field) is None]
    add("every trade has netPnl and closeDistancePts", not missing_values,
        "; ".join(f"{label} {date} {field}" for label, date, field in missing_values[:10]))
    if missing_values:  # the checks and tables below need these values
        return {"checks": checks, "holdAll": {}, "control": control, "cellRuns": by_cell, "tests": {}}

    control_entries = entries(control)
    differing = [s for s, c in by_cell.items() if entries(c) != control_entries]
    add("entries equal the control in every cell", not differing, f"differing cells: {sorted(differing)}")

    identity = by_cell.get((1.0, 1.0))
    add("(1.0, 1.0) cell equals the control trade for trade",
        identity is not None and trades_of(identity) == trades_of(control))

    hold = {s: hold_all(c) for s, c in by_cell.items()}
    add("hold-to-close at a = 0.6 is 7.05",
        all(v == 7.05 for s, v in hold.items() if s[0] == 0.6) and any(s[0] == 0.6 for s in hold),
        ", ".join(f"{s}: {v}" for s, v in sorted(hold.items()) if s[0] == 0.6))
    add("hold-to-close equal across b for each a",
        all(len({v for s, v in hold.items() if s[0] == a}) <= 1 for a in GRID),
        ", ".join(f"a={a}: {sorted({v for s, v in hold.items() if s[0] == a})}" for a in GRID))

    bad_settled = []
    for run in runs:
        for t in trades_of(run):
            if t["exitReason"] == "SETTLED_AT_CLOSE" and abs(t["exitFill"] - intrinsic_at_close(t)) > TIE_TOLERANCE:
                bad_settled.append((t["date"], t["entryTime"]))
    add("SETTLED_AT_CLOSE exits equal the close intrinsic", not bad_settled, f"{bad_settled}")

    # C1-C7 per cell and for the control (baseline)
    base_signs = c7_baseline_signs(trades_of(control))

    def run_tests(run):
        trades, commission = trades_of(run), commission_of(run)
        out = {"C1": test_c1(trades), "C2": test_c2(trades), "C3": test_c3(trades, commission),
               "C4": test_c4(trades), "C5": test_c5(trades), "C6": test_c6(trades)}
        for tid in C7_TESTS:
            out[tid] = test_c7(trades, base_signs, tid)
        return out

    baseline = run_tests(control)
    cell_tests = {s: run_tests(c) for s, c in by_cell.items()}
    tests = {}
    for tid in baseline:
        results = {c: (cell_tests[c][tid][0] if c in cell_tests else None) for c in ALL_CELLS}
        tests[tid] = {"baseline": baseline[tid],
                      "cells": {c: cell_tests[c][tid] for c in cell_tests},
                      "class": classify(results)}
    return {"checks": checks, "holdAll": hold, "control": control, "cellRuns": by_cell, "tests": tests}


# ---------------------------------------------------------------- output

def mark(result):
    return {True: "PASS", False: "FAIL", None: "n/a"}[result]


def describe_test(tid):
    if tid in C7_TESTS:
        return C7_TESTS[tid][0]
    return {"C1": "net P&L > 0", "C2": "unconfirmed stops are > 50 % of losses",
            "C3": "holding stopped trades beats stopping them",
            "C4": "development period < 0 and reference period > 0",
            "C5": "10:00 expectancy < 10:05-10:55 expectancy", "C6": "PUT expectancy > CALL expectancy"}[tid]


def metrics_row(label, run, hold_value):
    trades, days = trades_of(run), len(run["details"].get("days", []))
    n = len(trades)
    net = total(t["netPnl"] for t in trades)
    dd = max_drawdown(trades)
    pf = profit_factor(trades)
    stops = sum(1 for t in trades if t["exitReason"] == "STOP_LOSS")
    return (f"| {label} | {n} | {net:+.2f} | {net / n if n else 0:+.2f} | "
            f"{net / days if days else 0:+.2f} | {'n/a' if pf is None else f'{pf:.2f}'} | {dd:.1f} | "
            f"{'n/a' if dd == 0 else f'{net / dd:+.3f}'} | {stops} | {hold_value:+.2f} |")


def render(report):
    out = ["# E004 pricing scenarios", "", "## Acceptance checks", "", "| Check | Result | Detail |", "|---|---|---|"]
    for name, ok, detail in report["checks"]:
        out.append(f"| {name} | {'PASS' if ok else 'FAIL'} | {detail} |")
    ok_all = all(ok for _, ok, _ in report["checks"])
    out += ["", f"Acceptance checks: {'PASS' if ok_all else 'FAIL'}", ""]
    if not report["tests"]:
        out += ["Tables skipped: the run data is incomplete (see the failed checks)."]
        return "\n".join(out) + "\n"
    out += ["## C1 reported values (not tested)", "",
            "| Cell | Trades | Net P&L | Expectancy | Per valid day | Profit factor | Max drawdown | Net / DD | Stops | All-trade hold-to-close |",
            "|---|---|---|---|---|---|---|---|---|---|"]
    control = report["control"]
    out.append(metrics_row("control", control, hold_all(control)))
    for cell in sorted(report["cellRuns"]):
        out.append(metrics_row(f"a={cell[0]} b={cell[1]}", report["cellRuns"][cell], report["holdAll"][cell]))
    for tid, test in report["tests"].items():
        label, counts = test["class"][0], test["class"][1]
        out += ["", f"## {tid}  {describe_test(tid)}", "",
                f"Baseline (control): {mark(test['baseline'][0])}, {test['baseline'][1]}", "",
                f"Classification: **{label}** (pass {counts[0]}, fail {counts[1]}, not testable {counts[2]})", "",
                "| a \\ b | " + " | ".join(str(b) for b in GRID) + " |", "|---|" + "---|" * len(GRID)]
        for a in GRID:
            row = []
            for b in GRID:
                result = test["cells"].get((a, b))
                row.append("missing" if result is None else mark(result[0]) if result[0] is None else f"{mark(result[0])} ({result[1]})")
            out.append(f"| {a} | " + " | ".join(row) + " |")
    return "\n".join(out) + "\n"


def load_run(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def main(argv):
    if len(argv) < 2:
        print(__doc__, file=sys.stderr)
        return 2
    try:
        control = load_run(argv[0])
        cells = [load_run(p) for p in argv[1:]]
        for path, cell in zip(argv[1:], cells):
            if scenario_of(cell) is None:
                print(f"error: {path} has no manifest.assumptions.priceScenario", file=sys.stderr)
                return 2
        report = analyse(control, cells)
    except (OSError, ValueError, KeyError, TypeError) as e:
        print(f"error: {type(e).__name__}: {e}", file=sys.stderr)
        return 2
    print(render(report))
    return 0 if all(ok for _, ok, _ in report["checks"]) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
