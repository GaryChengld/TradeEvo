#!/usr/bin/env python3
"""Check an entry-start experiment (E005, reusable for E009) and build its tables and verdict.

Usage: python scripts/compare-entry-candidate.py --control V3.json --candidate V4.json
           [--cell FILE ...] [--candidate-entry-start 10:30] [--control-entry-start 10:00]
Exit code: 0 = all checks pass (whatever the verdict), 1 = a check failed, 2 = usage or IO error.

--control and --candidate are the identity-pricing runs (no priceScenario). Each --cell is a pricing-cell
run; its version and priceScenario are read from the file. With cells, every version x {0.6, 0.8, 1.2}
combination must be present exactly once. The rules (criteria 1-5, missing data, reference downgrade) are
fixed in strategies/odte-spx-credit-spread/experiments/E005-entry-start-1030.md.
"""
import argparse
import json
import math
import sys
from collections import Counter
from statistics import median

DEV_PERIOD = ("2026-04-01", "2026-08-31")
REF_PERIOD = ("2026-09-01", "2026-11-24")
PERIODS = [("dev", "Development", DEV_PERIOD), ("ref", "Reference", REF_PERIOD)]
CELL_VALUES = [0.6, 0.8, 1.2]
PNL_VALUES = [0.6, 0.8, 1.0, 1.2]  # 1.0 is the identity run
HORIZONS = [("30", "distanceAt30mEm"), ("60", "distanceAt60mEm"), ("120", "distanceAt120mEm")]
NEAR_STRIKE_EM = 0.5
MIN_COVERAGE = (9, 10)  # at least 90 % of the trades have a 60-minute distance
MIN_PAIRS = 25
MIN_KEPT = (7, 10)  # criterion 4: at least 70 % of the control trades
INITIAL_EM_TOLERANCE = 0.05
# settings that may differ between the runs being compared
FREE_SETTINGS = ("entryStart", "trace", "priceScenario")


# ---------------------------------------------------------------- small helpers

def trades_of(run):
    return run["details"]["trades"]


def version_of(run):
    return run["strategy"].get("version")


def scenario_of(run):
    s = run["manifest"]["assumptions"].get("priceScenario")
    return None if s is None else (s["entryMultiplier"], s["markMultiplier"])


def in_period(t, period):
    return period[0] <= t["date"] <= period[1]


def compare_fractions(k1, n1, k0, n0):
    """Sign of k1/n1 - k0/n0 by cross-multiplication (no rounding): -1, 0 or 1."""
    left, right = k1 * n0, k0 * n1
    return (left > right) - (left < right)


def observed(trades, field):
    return [t for t in trades if t.get(field) is not None]


def med(values):
    return median(values) if values else None


def initial_em(t):
    pts = t["shortStrike"] - t["spxAtEntry"] if t["side"] == "CALL" else t["spxAtEntry"] - t["shortStrike"]
    return pts / t["entryEmPts"]


def initial_pts(t):
    return initial_em(t) * t["entryEmPts"]


def points(t, field):
    return t[field] * t["entryEmPts"]


def max_drawdown(trades):
    peak = cumulative = worst = 0.0
    for t in sorted(trades, key=lambda x: (x["date"], x["entryTime"])):
        cumulative += t["netPnl"]
        peak = max(peak, cumulative)
        worst = max(worst, peak - cumulative)
    return worst


def profit_factor(trades):
    wins = math.fsum(t["netPnl"] for t in trades if t["netPnl"] > 0)
    losses = -math.fsum(t["netPnl"] for t in trades if t["netPnl"] < 0)
    return wins / losses if losses else None


# ---------------------------------------------------------------- matched days and pairs

def pair_stats(pairs, get_value, get_points=None):
    """Paired differences candidate - control over the complete pairs of one metric."""
    complete = [(c, k) for c, k in pairs if k is not None and get_value(c) is not None
                and get_value(k) is not None]
    diffs = [get_value(k) - get_value(c) for c, k in complete]
    pts = [get_points(k) - get_points(c) for c, k in complete] if get_points else []
    return {"n": len(complete), "better": sum(d > 0 for d in diffs), "worse": sum(d < 0 for d in diffs),
            "tie": sum(d == 0 for d in diffs), "median_em": med(diffs),
            "median_pts": med(pts) if get_points else None}


def itm_pair_stats(pairs):
    """Close in the money: better = the candidate closes out of the money where the control did not."""
    complete = [(c, k) for c, k in pairs if k is not None and c.get("closeOtm") is not None
                and k.get("closeOtm") is not None]
    return {"n": len(complete),
            "better": sum(1 for c, k in complete if k["closeOtm"] and not c["closeOtm"]),
            "worse": sum(1 for c, k in complete if c["closeOtm"] and not k["closeOtm"]),
            "tie": sum(1 for c, k in complete if c["closeOtm"] == k["closeOtm"])}


def near_counts(trades):
    obs = observed(trades, "distanceAt60mEm")
    return (sum(t["distanceAt60mEm"] <= NEAR_STRIKE_EM for t in obs), len(obs))


def itm_counts(trades):
    obs = observed(trades, "closeOtm")
    return (sum(t["closeOtm"] is False for t in obs), len(obs))


def period_stats(control, candidate, cand_by_date, period, start_time):
    c = [t for t in control if in_period(t, period)]
    k = [t for t in candidate if in_period(t, period)]
    matched = [(t, cand_by_date.get(t["date"])) for t in c if t["entryTime"] < start_time]
    pairs = {h: pair_stats(matched, lambda t, f=f: t.get(f), lambda t, f=f: points(t, f))
             for h, f in HORIZONS}
    pairs["close"] = pair_stats(matched, lambda t: t.get("closeDistanceEm"),
                                lambda t: points(t, "closeDistanceEm") if t.get("closeDistanceEm") is not None else None)
    pairs["itm"] = itm_pair_stats(matched)
    sides = Counter("none" if kt is None else "same" if kt["side"] == ct["side"] else "other"
                    for ct, kt in matched)
    cov = {h: {"control": (len(observed(c, f)), len(c)), "candidate": (len(observed(k, f)), len(k))}
           for h, f in HORIZONS}
    near = {"control": near_counts(c), "candidate": near_counts(k)}
    itm = {"control": itm_counts(c), "candidate": itm_counts(k)}
    init_c, init_k = med([initial_em(t) for t in c]), med([initial_em(t) for t in k])
    # missing data can force INCONCLUSIVE
    enough = lambda cv: cv[1] > 0 and cv[0] * MIN_COVERAGE[1] >= MIN_COVERAGE[0] * cv[1]
    insufficient = (not enough(cov["60"]["control"]) or not enough(cov["60"]["candidate"])
                    or pairs["60"]["n"] < MIN_PAIRS)
    p60 = pairs["60"]
    n0, n1 = near["control"], near["candidate"]
    crit1_cmp = compare_fractions(*n1, *n0) if n0[1] and n1[1] else None
    crit3_cmp = compare_fractions(*itm["candidate"], *itm["control"]) if itm["control"][1] and itm["candidate"][1] else None
    criteria = {
        1: {"pass": crit1_cmp == -1, "wrong": crit1_cmp == 1,
            "detail": f"near-strike {n1[0]}/{n1[1]} vs {n0[0]}/{n0[1]}"},
        2: {"pass": p60["better"] > p60["worse"] and (p60["median_em"] or 0) > 0 and (p60["median_pts"] or 0) > 0,
            "wrong": p60["worse"] > p60["better"],
            "detail": f"better {p60['better']}, worse {p60['worse']}, tie {p60['tie']}, median EM "
                      f"{fmt(p60['median_em'])}, median points {fmt(p60['median_pts'], 1)}"},
        3: {"pass": crit3_cmp is not None and crit3_cmp <= 0, "wrong": False,
            "detail": f"in the money at close {itm['candidate'][0]}/{itm['candidate'][1]} vs "
                      f"{itm['control'][0]}/{itm['control'][1]}"},
        4: {"pass": len(c) > 0 and len(k) * MIN_KEPT[1] >= MIN_KEPT[0] * len(c), "wrong": False,
            "detail": f"{len(k)} of {len(c)} control trades"},
        5: {"pass": init_c is not None and init_k is not None
            and abs(init_k - init_c) <= INITIAL_EM_TOLERANCE + 1e-9, "wrong": False,
            "detail": f"median initial distance {fmt(init_k)} vs {fmt(init_c)} EM"},
    }
    return {"control": c, "candidate": k, "matched": len(matched), "sides": sides, "pairs": pairs,
            "coverage": cov, "near": near, "itm": itm, "init": {"control": init_c, "candidate": init_k},
            "frequency": {"control": len(c), "candidate": len(k)}, "criteria": criteria,
            "insufficient": insufficient}


def period_verdict(stats):
    crit = stats["criteria"]
    if stats["insufficient"]:
        return "INCONCLUSIVE"
    if all(crit[n]["pass"] for n in crit):
        return "PENDING_VALIDATION"
    if crit[1]["wrong"] or crit[2]["wrong"]:
        return "REJECTED"
    return "INCONCLUSIVE"


# ---------------------------------------------------------------- checks

def analyse(control, candidate, cells, candidate_start, control_start="10:00"):
    identity = [("control", control), ("candidate", candidate)]
    labelled = identity + [(f"cell v{version_of(r)} a=b={scenario_of(r)}", r) for r in cells]
    runs = [r for _, r in labelled]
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

    # run matrix
    cv, kv = version_of(control), version_of(candidate)
    identity_ok = scenario_of(control) is None and scenario_of(candidate) is None
    if cells:
        expected = [(cv, None), (kv, None)] + [(v, (a, a)) for v in (cv, kv) for a in CELL_VALUES]
        found = Counter((version_of(r), scenario_of(r)) for r in runs)
        matrix_ok = cv != kv and sorted(map(str, found)) == sorted(map(str, expected))             and all(n == 1 for n in found.values())
    else:
        matrix_ok = True  # without cells only the two identity runs are checked
    add("run matrix: identity runs without priceScenario, each version and pricing cell exactly once",
        identity_ok and matrix_ok, f"control v{cv}, candidate v{kv}, {len(cells)} cell files")

    # configuration
    def comparable(run):
        strategy = json.loads(json.dumps(run["strategy"]))
        strategy.pop("version", None)
        for key in FREE_SETTINGS:
            strategy["settings"].pop(key, None)
        return strategy

    reference_config = comparable(control)
    add("strategy configs equal except version, entryStart, trace, priceScenario",
        all(comparable(r) == reference_config for r in runs))
    starts = [(label, r["strategy"]["settings"].get("entryStart"), version_of(r) == kv) for label, r in labelled]
    add(f"entryStart is {candidate_start} in candidate configs and {control_start} in control configs",
        all(s == (candidate_start if is_candidate else control_start) for _, s, is_candidate in starts),
        ", ".join(f"{label}: {s}" for label, s, _ in starts if s != (candidate_start if _ else control_start)))

    # trades
    start_time = candidate_start + ":00"
    missing = [(label, t.get("date")) for label, r in labelled for t in trades_of(r) if t.get("netPnl") is None]
    add("every trade has netPnl", not missing, "; ".join(f"{a} {b}" for a, b in missing[:10]))
    in_periods = all(in_period(t, DEV_PERIOD) or in_period(t, REF_PERIOD) for r in runs for t in trades_of(r))
    add("every trade date is in the development or reference period", in_periods)
    add("at most one trade per date in every run",
        all(len({t["date"] for t in trades_of(r)}) == len(trades_of(r)) for r in runs))

    def candidate_pairs():
        """(control run, candidate run) for the identity runs and for each cell version pair."""
        pairs = [(control, candidate)]
        for r in cells:
            if version_of(r) == cv:
                other = [k for k in cells if version_of(k) == kv and scenario_of(k) == scenario_of(r)]
                if len(other) == 1:
                    pairs.append((r, other[0]))
        return pairs

    pairs = candidate_pairs()
    early = [t["date"] for _, k in pairs for t in trades_of(k) if t["entryTime"] < start_time]
    add(f"every candidate trade opens at or after {candidate_start}", not early and
        all(t["entryTime"] >= start_time for r in runs if version_of(r) == kv for t in trades_of(r)),
        f"{len(early)} earlier trades")
    not_identical, extra_dates = [], []
    for c_run, k_run in pairs:
        k_by_date = {t["date"]: t for t in trades_of(k_run)}
        c_dates = {t["date"] for t in trades_of(c_run)}
        for t in trades_of(c_run):
            if t["entryTime"] >= start_time and k_by_date.get(t["date"]) != t:
                not_identical.append(t["date"])
        extra_dates += [d for d in k_by_date if d not in c_dates]
    add(f"control trades at or after {candidate_start} are identical in the candidate",
        not not_identical, f"differing dates: {sorted(set(not_identical))[:10]}")
    add("candidate has no trade on a date without a control trade", not extra_dates,
        f"dates: {sorted(set(extra_dates))[:10]}")

    # periods and verdict, from the identity runs
    cand_by_date = {t["date"]: t for t in trades_of(candidate)}
    periods = {key: period_stats(trades_of(control), trades_of(candidate), cand_by_date, period, start_time)
               for key, _, period in PERIODS}
    verdict = period_verdict(periods["dev"])
    downgrade = None
    if verdict == "PENDING_VALIDATION":
        ref = periods["ref"]
        if compare_fractions(*ref["near"]["candidate"], *ref["near"]["control"]) > 0 \
                if ref["near"]["control"][1] and ref["near"]["candidate"][1] else False:
            downgrade = "reference near-strike rate is higher than the control's"
        elif ref["pairs"]["60"]["worse"] > ref["pairs"]["60"]["better"]:
            downgrade = "reference 60-minute EM distance is worse on more pairs than better"
        if downgrade:
            verdict = "INCONCLUSIVE"
    return {"checks": checks, "dev": periods["dev"], "ref": periods["ref"], "verdict": verdict,
            "downgrade": downgrade, "control": control, "candidate": candidate, "cells": cells,
            "versions": (cv, kv), "start": candidate_start, "startTime": start_time,
            "hasNetPnl": not missing}


# ---------------------------------------------------------------- output

def fmt(x, digits=3):
    return "n/a" if x is None else f"{x:.{digits}f}"


def frac(k, n):
    return f"{k}/{n}" + ("" if n == 0 else f" ({k / n * 100:.1f} %)")


def table(headers, rows):
    return ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)] + \
           ["| " + " | ".join(str(x) for x in row) + " |" for row in rows]


def render_period(name, stats, versions):
    cv, kv = versions
    out = [f"## {name} period", ""]
    c, k = stats["control"], stats["candidate"]
    days = lambda trades: len({t["date"] for t in trades})
    out += ["### Trade frequency", ""]
    out += table(["", f"v{cv} (control)", f"v{kv} (candidate)"],
                 [["trades", len(c), len(k)], ["days with a trade", days(c), days(k)],
                  ["matched days (control entry before the candidate start)", stats["matched"], ""],
                  ["candidate same side / other side / no trade", f"{stats['sides']['same']} / "
                   f"{stats['sides']['other']} / {stats['sides']['none']}", ""]])
    hours = sorted({t["entryTime"][:2] for t in c + k})
    out += ["", "Entries by hour: " + ", ".join(
        f"{h}h: {sum(t['entryTime'][:2] == h for t in c)} vs {sum(t['entryTime'][:2] == h for t in k)}"
        for h in hours), ""]
    out += ["### Initial strike distance", ""]
    out += table(["", f"v{cv}", f"v{kv}"],
                 [["median EM", fmt(stats["init"]["control"]), fmt(stats["init"]["candidate"])],
                  ["median points", fmt(med([initial_pts(t) for t in c]), 1), fmt(med([initial_pts(t) for t in k]), 1)],
                  ["median short delta", fmt(med([abs(t["shortDelta"]) for t in c if t.get("shortDelta") is not None]), 4),
                   fmt(med([abs(t["shortDelta"]) for t in k if t.get("shortDelta") is not None]), 4)]])
    out += ["", "### Fixed-horizon distances (signed, observed values only)", ""]
    rows = []
    for h, f in HORIZONS:
        row = [f"{h} min"]
        for trades, key in ((c, "control"), (k, "candidate")):
            obs = observed(trades, f)
            row += [f"{len(obs)}/{len(trades)}", fmt(med([t[f] for t in obs])), fmt(med([points(t, f) for t in obs]), 1)]
        rows.append(row)
    out += table(["Horizon", "control observed", "median EM", "median points",
                  "candidate observed", "median EM", "median points"], rows)
    out += ["", f"Near-strike at 60 minutes (distance <= {NEAR_STRIKE_EM} EM, observed trades): "
            f"control {frac(*stats['near']['control'])}, candidate {frac(*stats['near']['candidate'])}", "",
            f"In the money at the close: control {frac(*stats['itm']['control'])}, "
            f"candidate {frac(*stats['itm']['candidate'])}", "",
            f"Median close distance EM: control {fmt(med([t['closeDistanceEm'] for t in observed(c, 'closeDistanceEm')]))}, "
            f"candidate {fmt(med([t['closeDistanceEm'] for t in observed(k, 'closeDistanceEm')]))}", ""]
    out += ["### Matched days: paired differences candidate - control (complete pairs only)", ""]
    rows = []
    for key, label in [("30", "30 min"), ("60", "60 min"), ("120", "120 min"), ("close", "close distance")]:
        p = stats["pairs"][key]
        rows.append([label, p["n"], p["better"], p["worse"], p["tie"], fmt(p["median_em"]), fmt(p["median_pts"], 1)])
    p = stats["pairs"]["itm"]
    rows.append(["close in the money", p["n"], p["better"], p["worse"], p["tie"], "n/a", "n/a"])
    out += table(["Metric", "complete pairs", "better", "worse", "tie", "median EM", "median points"], rows)
    out += ["", "### Full horizon (secondary, biased in favour of a later entry)", ""]
    rows = []
    for label, trades in ((f"v{cv}", c), (f"v{kv}", k)):
        breached = observed(trades, "horizonBreached")
        rows.append([label, frac(sum(t["horizonBreached"] is True for t in breached), len(breached)),
                     fmt(med([t["horizonMaeEm"] for t in observed(trades, "horizonMaeEm")])),
                     fmt(med([t["horizonMinDistanceEm"] for t in observed(trades, "horizonMinDistanceEm")])),
                     fmt(med([t["nearShortBarCount"] for t in observed(trades, "nearShortBarCount")]), 1)])
    out += table(["Run", "horizon breached", "median MAE EM", "median min distance EM", "median near-short bars"], rows)
    return out


def pnl_rows(report, period):
    cv, kv = report["versions"]
    by_key = {(version_of(r), scenario_of(r)): r for r in [report["control"], report["candidate"]] + report["cells"]}
    rows = []
    for a in (PNL_VALUES if report["cells"] else [1.0]):  # without cell files only identity pricing exists
        for v in (cv, kv):
            run = by_key.get((v, None if a == 1.0 else (a, a)))
            if run is None:
                rows.append([f"a=b={a}", f"v{v}", "missing", "", "", "", "", ""])
                continue
            t = [x for x in trades_of(run) if in_period(x, period)]
            net = math.fsum(x["netPnl"] for x in t)
            pf = profit_factor(t)
            rows.append([f"a=b={a}", f"v{v}", len(t), f"{net:+.2f}", f"{net / len(t):+.2f}" if t else "n/a",
                         "n/a" if pf is None else f"{pf:.2f}", f"{max_drawdown(t):.1f}",
                         sum(x["exitReason"] == "STOP_LOSS" for x in t)])
    return rows


def render(report):
    cv, kv = report["versions"]
    ok_all = all(ok for _, ok, _ in report["checks"])
    out = [f"# Entry experiment: v{kv} (entryStart {report['start']}) against v{cv}", "", "## Checks", "",
           *table(["Check", "Result", "Detail"], [[n, "PASS" if ok else "FAIL", d] for n, ok, d in report["checks"]]),
           "", f"Checks: {'PASS' if ok_all else 'FAIL'}", ""]
    for key, name, _ in PERIODS:
        out += render_period(name, report[key], report["versions"]) + [""]
    if report["hasNetPnl"]:
        out += ["## Simulated P&L (secondary, never a criterion)", ""]
        for key, name, period in PERIODS:
            out += [f"### {name} period", "", *table(
                ["Pricing", "Version", "Trades", "Net", "Expectancy", "Profit factor", "Max drawdown", "Stops"],
                pnl_rows(report, period)), ""]
    out += ["## Criteria", ""]
    for key, name, _ in PERIODS:
        crit = report[key]["criteria"]
        out += [f"### {name} period", "", *table(
            ["Criterion", "Result", "Detail"],
            [[n, "PASS" if crit[n]["pass"] else "WRONG DIRECTION" if crit[n]["wrong"] else "FAIL", crit[n]["detail"]]
             for n in sorted(crit)]), ""]
    dev = report["dev"]
    out += ["## Verdict", ""]
    if dev["insufficient"]:
        p60 = dev["pairs"]["60"]
        out.append(f"Development data insufficient: 60-minute coverage {frac(*dev['coverage']['60']['control'])} control, "
                   f"{frac(*dev['coverage']['60']['candidate'])} candidate, {p60['n']} complete pairs "
                   f"(need 90 % and {MIN_PAIRS}).")
    if report["downgrade"]:
        out.append(f"Downgraded from PENDING_VALIDATION: {report['downgrade']}.")
    ref_pts = report["ref"]["pairs"]["60"]["median_pts"]
    if ref_pts is not None and ref_pts < 0:
        out.append("Reported, not a downgrade: the reference median paired 60-minute difference in points is negative.")
    out += [f"Verdict: {report['verdict']}"]
    if not ok_all:
        out.append("A check failed: this verdict is not valid.")
    return "\n".join(out) + "\n"


def load_run(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def parse_time(text):
    h, m = text.split(":")
    if len(h) != 2 or len(m) != 2 or not (h + m).isdigit():
        raise ValueError(f"time must be HH:MM, got {text!r}")
    return text


def main(argv):
    parser = argparse.ArgumentParser(prog="compare-entry-candidate.py", description=__doc__.split("\n")[0])
    parser.add_argument("--control", required=True)
    parser.add_argument("--candidate", required=True)
    parser.add_argument("--cell", action="append", default=[])
    parser.add_argument("--candidate-entry-start", default="10:30")
    parser.add_argument("--control-entry-start", default="10:00")
    try:
        args = parser.parse_args(argv)
    except SystemExit:
        return 2
    try:
        starts = (parse_time(args.candidate_entry_start), parse_time(args.control_entry_start))
        control, candidate = load_run(args.control), load_run(args.candidate)
        cells = [load_run(p) for p in args.cell]
        for path, run in [(args.control, control), (args.candidate, candidate)]:
            if scenario_of(run) is not None:
                raise ValueError(f"{path} is an identity run but has a priceScenario")
        for path, run in zip(args.cell, cells):
            if scenario_of(run) is None:
                raise ValueError(f"{path} is a cell but has no manifest.assumptions.priceScenario")
        report = analyse(control, candidate, cells, *starts)
    except (OSError, ValueError, KeyError, TypeError) as e:
        print(f"error: {type(e).__name__}: {e}", file=sys.stderr)
        return 2
    print(render(report))
    return 0 if all(ok for _, ok, _ in report["checks"]) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
