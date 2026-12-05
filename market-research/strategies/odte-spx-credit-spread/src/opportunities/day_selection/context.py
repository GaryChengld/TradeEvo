"""Observable staged features and hindsight episode development labels."""

from collections import defaultdict
from itertools import product
from math import erfc, sqrt
from statistics import mean

import numpy as np

from context_signals.market import START, describe
from feature_analysis.features import bp, features_at
from market_context.features import gamma_features, indicator_features
from pattern_discovery.stats import ROBUST, chronology, holm
from phase1.data import BAR, clock

EARLY = ("opening_ret", "opening_width", "vwap_distance", "vwap_slope", "spx_ret15", "spx_range15",
         "add_change", "vix_change")
MATCH = ("opening_ret", "opening_width", "vwap_distance", "vix_level")


def features(grid, day, at, gamma):
    visible = {t: r for t, r in grid.items() if r["at"] <= at}
    bars = [(t, r["candle"]) for t, r in sorted(visible.items())
            if clock("09:30") < t <= START and r["candle"] is not None]
    t = max(visible, default=None)
    spot = features_at(visible, t, at) if t is not None else {}
    ctx = indicator_features(visible, t, at) if t is not None else {}
    opening_close, opening_width, opening_ret, position = (None,) * 4
    if bars:
        opening_close = bars[-1][1]["spx"]
        hi, lo = max(r["high"] for _, r in bars), min(r["low"] for _, r in bars)
        basis = bars[0][1]["open"]
        opening_ret = bp(opening_close, basis)
        opening_width = (hi - lo) / basis * 10000
        close = spot.get("spx")
        if close is not None and hi > lo:
            position = (close - lo) / (hi - lo)
    g = gamma_features(gamma, day, at, spot.get("spx"))
    return {"available_at": at, "last_grid_nominal": t, "last_grid_available": visible[t]["at"] if t is not None else None,
            "observed_or_bars": len(bars), "complete_or": int(len(bars) == 6), "opening_ret": opening_ret,
            "opening_width": opening_width, "opening_close": opening_close, "spot": spot.get("spx"),
            "opening_position": position, "vwap_distance": spot.get("close_minus_vwap_bp"),
            "vwap_slope": spot.get("vwap_change_15m_bp"), "spx_ret15": spot.get("return_15m_bp"),
            "spx_ret5": spot.get("return_5m_bp"), "spx_ret30": spot.get("return_30m_bp"),
            "spx_range15": spot.get("range_15m_bp"), "spx_rms15": spot.get("rms_15m_bp"),
            **{f"{name}_level": ctx.get(name, {}).get("level") for name in ("add", "tick", "vix")},
            **{f"{name}_change": ctx.get(name, {}).get("change_15m") for name in ("add", "tick", "vix")},
            "gamma_sign": g["state"], **g["levels"],
            **{f"{name}_distance_bp": value for name, value in g["distance_bp"].items()},
            "gamma_marker": g["marker"], "gamma_marker_second": g["marker_second"]}


def episodes(points):
    current = None
    groups = []
    uncertain = 0
    for r in points:
        b = r["signals"]["B"]
        e = r["signals"]["E04"]
        if b is False:
            if current:
                current["ended_by_false"] = r["entry"]
            current = None
            continue
        if b is None or e is None:
            uncertain += 1
        if b is True and current is None:
            current = {"number": len(groups) + 1, "start": r["entry"], "ended_by_false": None,
                       "known_b": [], "unknown_b": [], "unknown_e04_in_b": [], "e04": []}
            groups.append(current)
        if current is None:
            continue
        if b is None:
            current["unknown_b"].append(r["entry"])
        else:
            current["known_b"].append(r["entry"])
            if e is True:
                current["e04"].append(r["entry"])
            elif e is None:
                current["unknown_e04_in_b"].append(r["entry"])
    for group in groups:
        first = group["e04"][0] if group["e04"] else None
        group.update(first_e04=first, delay_min=(first - group["start"]) / 60 if first is not None else None,
                     known_count=len(group["known_b"]), continuous_b=not group["unknown_b"],
                     continuous_to_e04=(not any(t < first for t in group["unknown_b"])) if first is not None else None)
    first_group = next((g for g in groups if g["first_e04"] is not None), None)
    if first_group:
        kind = ("later_episode" if first_group["number"] > 1 else
                "initial_mark" if first_group["delay_min"] == 0 else "initial_episode_later")
    else:
        kind = "missing_history" if uncertain else "never_observed"
    return groups, {"episode_count": len(groups), "e04_unassessed_marks": uncertain, "formation": kind,
                    "first_b": groups[0]["start"] if groups else None,
                    "first_e04": first_group["first_e04"] if first_group else None}


def day_records(data, gamma, cells):
    day = data["day"]
    grid = {r["nominal"]: r for r in data["observations"]}
    groups, labels = episodes(data["points"])
    snapshots = {}

    def at(t):
        if t not in snapshots:
            snapshots[t] = features(grid, day, t, gamma)
        return snapshots[t]

    members, comparisons = {}, []
    for group in groups:
        first, confirm = group["start"], group["first_e04"]
        group["day"] = day
        group["first_b_features"] = at(first)
        group["first_e04_features"] = at(confirm) if confirm is not None else None
        for t in group["known_b"]:
            members[(day, t)] = {"number": group["number"], "age_min": (t - first) / 60,
                                 "delay_min": group["delay_min"]}
        for spread, records in cells.items():
            initial, later = records[first], records[confirm] if confirm is not None else None
            comparisons.append({"day": day, "episode": group["number"], "spread": spread,
                                "first_b": first, "first_e04": confirm,
                                "initial_id": initial["candidate_id"], "later_id": later["candidate_id"] if later else None,
                                "initial": initial["label"], "later": later["label"] if later else None})
    marks = {"A": START, "B": labels["first_b"], "C": labels["first_e04"]}
    stages = [{"day": day, "stage": stage, "features": at(t) if t is not None else None} for stage, t in marks.items()]
    return groups, {"day": day, **labels}, stages, members, comparisons


def episode_quality(rows):
    for spread, price in product(sorted({r["spread"] for r in rows}), ("baseline", "conservative")):
        all_rows = [r for r in rows if r["spread"] == spread]
        available = [r for r in all_rows if r["later"] is not None]
        supported = [r for r in available if r["initial"][price]["assessable"] and r["later"][price]["assessable"]]
        paired = [r for r in available if r["initial"]["paired"] and r["later"]["paired"]]
        pairs = [r for r in supported if r["initial"][price]["pnl"] is not None and r["later"][price]["pnl"] is not None]
        yield {"spread": spread, "pricing": price, "episodes": len(all_rows),
               "developed_e04": len(available), "paired_assessable": len(supported), "paired_robust_support": len(paired),
               "initial_favorable": sum(r["initial"][price]["favorable"] for r in supported),
               "e04_favorable": sum(r["later"][price]["favorable"] for r in supported),
               "initial_robust": sum(r["initial"]["class"] in ROBUST for r in paired),
               "e04_robust": sum(r["later"]["class"] in ROBUST for r in paired),
               "initial_pnl": describe([r["initial"][price]["pnl"] for r in pairs]),
               "e04_pnl": describe([r["later"][price]["pnl"] for r in pairs]),
               "delta_pnl": describe([r["later"][price]["pnl"] - r["initial"][price]["pnl"] for r in pairs])}


def contrast(positive, negative, blocks):
    a, b = ([v for _, v in arm] for arm in (positive, negative))
    result = {"n_losing": len(a), "n_winning": len(b), "delta": None, "standardized": None,
              "ci_low": None, "ci_high": None, "p_normal_block": None, "chronology": {}}
    if min(len(a), len(b)) < 2:
        return result
    sd = sqrt(((len(a) - 1) * np.var(a, ddof=1) + (len(b) - 1) * np.var(b, ddof=1)) / (len(a) + len(b) - 2))
    delta = mean(a) - mean(b)
    raw = np.zeros((len(blocks.dates), 4))
    indices = {d: i for i, d in enumerate(blocks.dates)}
    for j, group in enumerate((positive, negative)):
        for d, value in group:
            raw[indices[d], j * 2:j * 2 + 2] = (value, 1)
    xa, na, xb, nb = (blocks.weights @ raw).T
    keep = (na > 0) & (nb > 0)
    draws = xa[keep] / na[keep] - xb[keep] / nb[keep]
    sigma = draws.std(ddof=1) if len(draws) > 1 else 0
    periods = {}
    for tag in dict.fromkeys(chronology(d) for d in blocks.dates):
        left, right = [[v for d, v in arm if chronology(d) == tag] for arm in (positive, negative)]
        periods[tag] = {"losing_n": len(left), "winning_n": len(right), "delta": mean(left) - mean(right) if left and right else None}
    return {**result, "delta": delta, "standardized": delta / sd if sd else None,
            "ci_low": float(np.quantile(draws, .025)) if len(draws) else None,
            "ci_high": float(np.quantile(draws, .975)) if len(draws) else None,
            "p_normal_block": erfc(abs(delta) / (sigma * sqrt(2))) if sigma else None, "chronology": periods}


def characteristics(stages, formations, partition, blocks):
    labels = {r["day"]: r for r in formations}
    ledger = {r["day"]: r for r in partition if (r["spread"], r["pricing"], r["cap"]) == ("d10w10", "baseline", 1)}
    by_stage = defaultdict(list)
    groups = defaultdict(list)
    for row in stages:
        d, stage, f = row["day"], row["stage"], row["features"]
        source, book = labels[d], ledger[d]
        by_stage[stage].append((d, f, book))
        for category in (book["group"],
                         "no_b_signal" if source["first_b"] is None else "b_signal",
                         "e04_observed" if source["first_e04"] is not None else source["formation"],
                         "b_win" if (book["b_resolved_daily"] or 0) > 0 else
                         "b_loss" if (book["b_resolved_daily"] or 0) < 0 else "b_other"):
            groups[(stage, category)].append(f)
    distribution = []
    for (stage, name), data in sorted(groups.items()):
        fields = sorted({k for r in data if r for k, v in r.items() if isinstance(v, (int, float)) and
                         k not in ("available_at", "last_grid_available", "last_grid_nominal", "gamma_marker_second")})
        for field in fields:
            present = [r[field] for r in data if r and r[field] is not None]
            distribution.append({"stage": stage, "cohort": name, "field": field, "scheduled": len(data),
                                 "stage_available": sum(r is not None for r in data), **describe(present)})
    tests = []
    for stage, key in product(("A", "B"), EARLY):
        sample = [(d, f[key], row["b_resolved_daily"]) for d, f, row in by_stage[stage]
                  if f and f[key] is not None and row["group"] == "b_only"]
        left = [(d, v) for d, v, pnl in sample if pnl < 0]
        right = [(d, v) for d, v, pnl in sample if pnl > 0]
        tests.append({"stage": stage, "field": key, "enough_support": min(len(left), len(right)) >= 12,
                      **contrast(left, right, blocks)})
    holm(tests + [{"p_normal_block": 1.} for r in tests if r["p_normal_block"] is None])
    for r in tests:
        delta = r["delta"]
        signs = (v["delta"] * delta > 0 for v in r["chronology"].values()
                 if min(v["losing_n"], v["winning_n"]) >= 4 and delta is not None)
        r["passed"] = (r["enough_support"] and r["standardized"] is not None and abs(r["standardized"]) >= .35
                       and (r["ci_low"] > 0 or r["ci_high"] < 0) and r.get("holm_p", 1) < .05 and sum(signs) >= 2)
    return distribution, tests
