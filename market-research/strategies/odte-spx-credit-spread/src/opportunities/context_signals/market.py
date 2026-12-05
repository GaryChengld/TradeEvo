"""Build the market-only schedule and observed paths from admitted market profiles."""

from collections import defaultdict
from statistics import mean

import numpy as np

from feature_analysis.association import quantiles
from feature_analysis.features import features_at
from formation_diagnosis.structure import signed
from market_context.features import indicator_features, sign
from pattern_discovery.market import entry_features
from phase1.data import BAR, clock
from signal_experiments.engine import orders
from underlying_risk.market import forward_paths, scheduled_deadline

START, CORE, END, DEADLINE = map(clock, ("10:00", "11:00", "12:00", "15:00"))
EDGES = tuple(map(clock, ("10:00", "10:15", "10:30", "10:45", "11:00", "11:30", "12:00")))
SCOPES = {"primary": (START, END), "core": (START, CORE),
          **{str(t): (t, n) for t, n in zip(EDGES, EDGES[1:])}}
HORIZONS = ("5", "15", "30", "60", "90", "120", "deadline")
VARIANTS = ("A", "B", "E01", "E02", "E03", "X03", "E04", "E05")
REFERENCES = {"E01": "E02", "E02": "E01", "E03": "X03", "X03": "E03",
              "E04": "B_without_ADD", "E05": "B_without_VIX", "B": "non_B"}
METRICS = ("adverse_bp", "favorable_bp", "signed_return_bp", "range_bp", "over_10pt", "over_20pt")


def segment(stamp):
    return next(start for start, stop in zip(EDGES, EDGES[1:]) if start <= stamp < stop)


def in_scope(t, scope):
    lo, hi = SCOPES[scope]
    return lo <= t < hi


def both(a, b):
    return None if a is None or b is None else a and b


def flags(consolidation, price_return, add_change, vix_change):
    agree = None if price_return is None or add_change is None else price_return < 0 and add_change < 0
    diverge = None if price_return is None or add_change is None else price_return < 0 and add_change > 0
    contraction = None if vix_change is None else vix_change < 0
    expansion = None if vix_change is None else vix_change > 0
    return {"A": True, "B": consolidation, "E01": agree, "E02": diverge, "E03": contraction, "X03": expansion,
            "E04": both(consolidation, diverge), "E05": both(consolidation, contraction)}


def reference(row, name):
    f = row["signals"]
    if name == "B_without_ADD":
        return both(f["B"], None if f["E02"] is None else not f["E02"])
    if name == "B_without_VIX":
        return both(f["B"], None if f["E03"] is None else not f["E03"])
    if name == "non_B":
        return None if f["B"] is None else not f["B"]
    return f[name]


def schedule(points, name, *, episode):
    ticks = [r["entry"] for r in points]
    states = {r["entry"]: ("true" if r["signals"][name] else "false")
              if r["signals"][name] is not None else None for r in points}
    return orders(ticks, states, "time" if name == "A" else "true", 0, False,
                  episode=episode, end=END)


def point(grid, t):
    at = grid[t]["at"]
    spx = features_at(grid, t, at)
    pattern = entry_features(grid, t, spx)["pattern"]
    context = indicator_features(grid, t, at)
    add = context["add"]["change_15m"]
    vix = context["vix"]["change_15m"]
    return {"entry": at, "nominal": t, "segment": segment(at), "spot": spx["spx"],
            "ret15": spx["return_15m_bp"], "range15": spx["range_15m_bp"], "ret30": spx["return_30m_bp"],
            "vwap_gap": spx["close_minus_vwap_bp"], "or_complete": spx["opening_range_complete"],
            "indicator_label": context["recorded_label"], "indicator_available": context["assumed_available_at"],
            "add_change": add, "vix_change": vix, "add": context["add"]["level"], "vix": context["vix"]["level"],
            "tick": context["tick"]["level"], "pattern": pattern,
            "signals": flags(None if pattern == "missing_history" else pattern == "consolidation",
                             spx["return_15m_bp"], add, vix)}


def view(path):
    risk = signed(path, "CALL")
    return {k: risk[k] for k in ("adverse_bp", "favorable_bp", "signed_return_bp")} | {
        "range_bp": (path["high"] - path["low"]) / path["spot"] * 10000,
        "high": path["high"], "low": path["low"],
        "over_10pt": int(path["high"] > path["spot"] + 10), "over_20pt": int(path["high"] > path["spot"] + 20),
        "duration": path.get("duration_minutes")}


def market_day(day, grid, metadata):
    scheduled, observed = scheduled_deadline(grid)
    points = []
    for t, r in sorted(grid.items()):
        if not START <= r["at"] < END:
            continue
        info = point(grid, t)
        paths = forward_paths(grid, t, observed) if info["spot"] is not None else {}
        points.append(dict(info, day=day, paths={h: view(paths[h]) for h in HORIZONS if paths.get(h)}))
    if [r["nominal"] for r in points] != list(range(START, END, BAR)):
        raise ValueError(f"unexpected schedule for {day}")
    return {"day": day, "points": points, "scheduled_deadline": scheduled, "observed_deadline": observed,
            "session_close": clock(metadata["session_close_et"]),
            "observations": [{"nominal": stamp, **row} for stamp, row in sorted(grid.items()) if row["at"] < DEADLINE]}


def describe(values):
    return ({**quantiles(values), "p99": float(np.quantile(values, .99)), "mean": mean(values)}
            if values else {"n": 0})


def strata(row):
    if row["ret15"] is not None and row["range15"] is not None:
        return row["day"], row["segment"], sign(row["ret15"]), row["range15"] <= 15
    return None


def matched(rows, classify, measure, blocks, *, spread=False):
    groups = defaultdict(lambda: ([], []))
    for r in rows:
        key, flag, outcome = strata(r), classify(r), measure(r)
        if key is not None and flag is not None and outcome is not None:
            groups[(*key, r.get("spread") if spread else None)][0 if flag else 1].append(outcome)
    by_day = defaultdict(list)
    a_count = b_count = 0
    for (day, *_), (a, b) in groups.items():
        if a and b:
            by_day[day].append(mean(a) - mean(b))
            a_count += len(a)
            b_count += len(b)
    return {**blocks.paired({day: mean(v) for day, v in by_day.items()}),
            "matched_exposed": a_count, "matched_reference": b_count}


def market_tables(points, blocks):
    for scope in SCOPES:
        sample = [r for r in points if in_scope(r["entry"], scope)]
        for name in VARIANTS:
            ref = REFERENCES.get(name)
            selected = [r for r in sample if r["signals"][name] is True]
            control = [r for r in sample if ref is not None and reference(r, ref) is True]
            for h in HORIZONS:
                exposed_paths = [r["paths"][h] for r in selected if h in r["paths"]]
                reference_paths = [r["paths"][h] for r in control if h in r["paths"]]
                for metric in METRICS:
                    def group(r):
                        return True if r["signals"][name] is True else False if reference(r, ref) is True else None
                    a = [r[metric] for r in exposed_paths]
                    b = [r[metric] for r in reference_paths]
                    yield {"variant": name, "reference": ref, "scope": scope, "horizon": h, "metric": metric,
                           "scheduled": len(sample), "signal_timestamps": len(selected),
                           "signal_days": len({r["day"] for r in selected}),
                           "signal_unknown": sum(r["signals"][name] is None for r in sample),
                           "reference_timestamps": len(control), "exposed": describe(a), "control": describe(b),
                           "deadline_duration": describe([r["duration"] for r in exposed_paths]) if h == "deadline" else None,
                           **(matched(sample, group, lambda r: r["paths"].get(h, {}).get(metric), blocks) if ref else {})}
