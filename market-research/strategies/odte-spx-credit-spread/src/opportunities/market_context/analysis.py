"""Report observed SPX risk and archived Policy D outcomes without replaying trades."""

from collections import Counter, defaultdict
from math import erfc, sqrt
from statistics import mean

import numpy as np

from feature_analysis.association import quantiles
from formation_diagnosis.structure import signed, underlying
from pattern_discovery.stats import BlockSummary, chronology, holm, share
from phase1.data import BAR
from .features import (BETWEEN_DAYS, CONTEXTS, CORE, EXPOSED, HEADLINE, LEVELS, MARKET_FIELDS, MISSING,
                       NEUTRAL, OUTSIDE, REFERENCE, sign)

SIDES = ("PUT", "CALL")
SPREADS = ("d10w5", "d10w10", "d20w10")
HORIZONS = ("5", "10", "15", "30", "60")
POLICY = "credit70-stop100-deadline1500"
CASES = ("baseline", "conservative")
MARKET_MEASURES = ("signed_return_bp", "adverse_bp", "favorable_bp")
OPTION_MEASURES = ("favorable", "losing", "stop", "pnl", "mae")
ROBUST_MEASURES = ("stable_robust", "isolated_robust")


def market_outcomes(grid, feature):
    all_paths = underlying(grid, feature["nominal"])
    outcome = {}
    for horizon in HORIZONS:
        path = all_paths.get(horizon)
        if path is None:
            continue
        levels = {}
        spot = path["spot"]
        end = feature["nominal"] + int(horizon) * 60
        candles = [grid[t]["candle"] for t in range(feature["nominal"] + BAR, end + 1, BAR)]
        last = candles[-1]["spx"]
        for name, level in feature["gamma"]["levels"].items():
            if level is None:
                continue
            levels[name] = {"touch": any(c["low"] <= level <= c["high"] for c in candles),
                            "cross_to_other_side": (path["low"] < level if spot > level else path["high"] > level
                                                    if spot < level else None),
                            "close_side": sign(last - level)}
        outcome[horizon] = {
            **{side: {k: value for k, value in signed(path, side).items() if k in MARKET_MEASURES}
               for side in SIDES}, "levels": levels}
    return outcome


def option_measures(cell):
    labels = cell["clocks"]["0"]
    result = {k: None for k in ROBUST_MEASURES}
    for name in CASES:
        item = labels[name]
        status = item["status"]
        event = item["event"]
        assessed = status != "unassessable"
        if assessed and (not event or not event["assessable"]):
            raise ValueError(f"Policy D marks inconsistent with assessment for {cell['candidate_id']}")
        valid_exit = bool(event and event["assessable"] and not event["ambiguous"])
        result[name] = {"assessable": assessed, "valid_exit": valid_exit, "status": status,
                        "favorable": int(status == "favorable") if assessed else None,
                        "losing": int(event["net_pnl_dollars"] < 0) if valid_exit else None,
                        "stop": int(event["reason"] == "stop_loss") if valid_exit else None,
                        "stop_reason": event["reason"] if event else None,
                        "pnl": event["net_pnl_dollars"] if valid_exit else None,
                        "mae": event["mae_dollars"] if valid_exit else None}
    result["paired"] = all(result[name]["assessable"] for name in CASES)
    result["class"] = labels["class"]
    if result["paired"]:
        for name in ROBUST_MEASURES:
            result[name] = int(labels["class"] == name)
    elif labels["class"] in ROBUST_MEASURES:
        raise ValueError("robust cell must have both pricing cases assessable")
    return result


def link_options(day, points, candidates):
    indexed = {r["entry"]: r for r in points}
    output = {}
    for cell in candidates:
        if cell["policy_key"] != "D":
            continue
        ident = (cell["entry_second"], cell["side"], cell["spread"])
        if (ident in output or cell["date"] != day or cell["policy"] != POLICY or ident[0] not in indexed
                or ident[1] not in SIDES or ident[2] not in SPREADS
                or cell["spot"] != indexed[ident[0]]["market"]["spx"]):
            raise ValueError(f"Policy D entry provenance differs: {day}/{ident}")
        output[ident] = {"day": day, "entry": ident[0], "side": ident[1], "spread": ident[2],
                         "candidate_id": cell["candidate_id"], "short": cell["short"], "long": cell["long"],
                         "outcomes": option_measures(cell)}
    if set(output) != {(t, s, w) for t in indexed for s in SIDES for w in SPREADS}:
        raise ValueError(f"Policy D candidate universe differs on {day}")
    return output


def strata(point, spread, mode):
    market = point["market"]
    base = (point["entry"] // (3 * BAR), spread)
    if mode == "time":
        return base
    ret = sign(market["return_15m_bp"])
    width = market["range_15m_bp"]
    if ret is None or width is None:
        return None
    result = (*base, ret, width <= 15)
    if mode == "tight":
        vwap = sign(market["close_minus_vwap_bp"])
        return (*result, vwap, market["or_region"]) if vwap is not None and market["or_region"] else None
    return result


class Contrasts:
    def __init__(self, dates):
        self.blocks = BlockSummary(dates)
        self.positions = dict(zip(dates, range(len(dates)), strict=True))

    def compare(self, records, *, between=False):
        strata_days = defaultdict(lambda: defaultdict(lambda: ([], [])))
        for key, day, exposed, value in records:
            if between:
                key = (chronology(day), *key)
            strata_days[key][day][0 if exposed else 1].append(value)
        if between:
            return self.cross_days(strata_days)
        differences = defaultdict(list)
        support = Counter()
        for days in strata_days.values():
            for day, (a, b) in days.items():
                if a and b:
                    differences[day].append(mean(a) - mean(b))
                    support.update(strata=1, exposed_n=len(a), reference_n=len(b))
        result = self.blocks.evaluate(differences)
        return {**result, **support, "supported": result["sessions"] >= 10,
                "contrast_type": "same_session"}

    def cross_days(self, strata_days):
        groups = [(key, days) for key, days in strata_days.items()
                  if any(a for a, _ in days.values()) and any(b for _, b in days.values())]
        out = {"contrast_type": "between_session", "strata": len(groups), "sessions": 0,
               "mean": None, "ci_low": None, "ci_high": None, "p_normal_block": None,
               "chronology": {}, "supported": False}
        if not groups:
            return out
        dates = self.blocks.dates
        values = np.zeros((len(dates), len(groups), 2))
        observed = np.zeros_like(values)
        counts = Counter()
        for j, (_, days) in enumerate(groups):
            for day, arms in days.items():
                for i, arm in enumerate(arms):
                    if arm:
                        pos = self.positions[day]
                        values[pos, j, i] = mean(arm)
                        observed[pos, j, i] = 1
                        counts["exposed_n" if i == 0 else "reference_n"] += len(arm)
        arm_days = np.any(observed, axis=1)
        effective = np.any(arm_days, axis=1)
        full = values.sum(axis=0) / observed.sum(axis=0)
        effects = full[:, 0] - full[:, 1]
        weights = self.blocks.weights
        total = (weights @ observed.reshape(len(dates), -1)).reshape(-1, len(groups), 2)
        sums = (weights @ values.reshape(len(dates), -1)).reshape(-1, len(groups), 2)
        paired = np.all(total > 0, axis=2)
        rates = np.divide(sums, total, out=np.zeros_like(sums), where=total > 0)
        n = paired.sum(axis=1)
        boot = (((rates[:, :, 0] - rates[:, :, 1]) * paired).sum(axis=1))[n > 0] / n[n > 0]
        est = float(effects.mean())
        sd = float(boot.std(ddof=1)) if len(boot) > 1 else 0
        periods = defaultdict(list)
        for (key, _), effect in zip(groups, effects, strict=True):
            periods[key[0]].append(float(effect))
        return {**out, **counts, "sessions": int(effective.sum()), "mean": est,
                "ci_low": float(np.quantile(boot, .025)) if len(boot) else None,
                "ci_high": float(np.quantile(boot, .975)) if len(boot) else None,
                "p_normal_block": erfc(abs(est) / (sd * sqrt(2))) if sd else None,
                "exposed_days_adjusted": int(arm_days[:, 0].sum()),
                "reference_days_adjusted": int(arm_days[:, 1].sum()), "supported": bool(min(arm_days.sum(axis=0)) >= 10),
                "chronology": {p: {"strata": len(v), "mean": mean(v),
                                   "sessions": int(sum(active and chronology(day) == p
                                                       for day, active in zip(dates, effective, strict=True)))}
                               for p, v in periods.items()}}


def comparison(sample, event, side, metric, contrasts, modes):
    groups = defaultdict(list)
    observed = defaultdict(list)
    group_days = defaultdict(set)
    for point, spread, outcomes in sample:
        flag = point["flags"][side][event]
        groups[flag].append(point)
        value = outcomes.get(metric)
        if flag in (EXPOSED, REFERENCE) and value is not None:
            observed[flag].append((point, spread, value))
            group_days[flag].add(point["day"])
    counts = {flag: len(groups[flag]) for flag in (EXPOSED, REFERENCE, MISSING, NEUTRAL, OUTSIDE)}
    a, b = ([r[2] for r in observed[key]] for key in (EXPOSED, REFERENCE))
    summary = {**counts, "contrast": event, "side": side, "metric": metric,
               "scheduled": len(sample), "exposed_dates": len(group_days[EXPOSED]),
               "reference_dates": len(group_days[REFERENCE]), "exposed_outcome_missing": counts[EXPOSED] - len(a),
               "reference_outcome_missing": counts[REFERENCE] - len(b),
               "exposed_outcomes": quantiles(a), "reference_outcomes": quantiles(b),
               "exposed_mean": mean(a) if a else None, "reference_mean": mean(b) if b else None,
               "unadjusted_difference": mean(a) - mean(b) if a and b else None}
    for mode in modes:
        records = ((key, point["day"], flag == EXPOSED, value)
                   for flag, entries in observed.items() for point, spread, value in entries
                   if (key := strata(point, spread, mode)) is not None)
        yield {**summary, "adjustment": mode, **contrasts.compare(records, between=event in BETWEEN_DAYS)}


def market_tables(points, paths, contrasts):
    for side in SIDES:
        for scope in ("primary", "core"):
            chosen = [r for r in points if scope == "primary" or r["entry"] < CORE]
            for horizon in HORIZONS:
                sample = [(r, None, paths[r["day"], r["entry"]].get(horizon, {}).get(side, {})) for r in chosen]
                for event in CONTEXTS:
                    for field in MARKET_MEASURES:
                        modes = ("price", "time", "tight") if horizon == "30" else ("price",)
                        for row in comparison(sample, event, side, field, contrasts, modes):
                            yield {"scope": scope, "horizon": horizon, **row}


def option_tables(points, cells, contrasts):
    for side in SIDES:
        for scope in ("primary", "core"):
            choices = [r for r in cells if r["side"] == side and (scope == "primary" or r["entry"] < CORE)]
            for pricing in ("baseline", "baseline_paired", "conservative_paired", "conservative", "robust"):
                sample = []
                for cell in choices:
                    outcomes = cell["outcomes"]
                    if pricing == "robust":
                        view = outcomes
                    elif pricing.endswith("_paired") and not outcomes["paired"]:
                        view = {}
                    else:
                        view = outcomes[pricing.split("_")[0]]
                        if pricing.endswith("_paired") and not all(outcomes[case]["valid_exit"] for case in CASES):
                            view = {k: v for k, v in view.items() if k == "favorable"}
                    sample.append((points[cell["day"], cell["entry"]], cell["spread"], view))
                for event in CONTEXTS:
                    for field in ROBUST_MEASURES if pricing == "robust" else OPTION_MEASURES:
                        modes = ("price", "time", "tight") if pricing == "baseline" and field in ("favorable", "pnl") else ("price",)
                        for row in comparison(sample, event, side, field, contrasts, modes):
                            yield {"scope": scope, "pricing": pricing, **row}


def headline(market, options):
    rows = [{"target": "SPX", **r} for r in market if r["horizon"] == "30" and r["metric"] == "adverse_bp"]
    rows.extend({"target": "Policy D", **r} for r in options if r["pricing"] == "baseline" and r["metric"] == "favorable")
    family = [r for r in rows if r["scope"] == "primary" and r["adjustment"] == "price" and r["contrast"] in HEADLINE]
    holm(family)
    return family


def feature_values(point):
    features = {f"spx_{k}": point["market"][k] for k in MARKET_FIELDS}
    features.update({f"or_{key}": int(point["market"]["or_region"] == key) if point["market"]["or_region"] else None
                     for key in ("above", "inside", "below", "incomplete")})
    for name in ("add", "tick", "vix"):
        features.update({f"{name}_{k}": v for k, v in point["indicators"][name].items()
                         if k not in ("status", "raw", "review_band")})
    features["gamma_state"] = point["gamma"]["state"]
    features.update({f"distance_{k}_bp": v for k, v in point["gamma"]["distance_bp"].items()})
    return features


def statistics(sample, values, fields):
    for field in fields:
        present = [(row["day"], value) for row in sample if (value := values[row["day"], row["entry"]][field]) is not None]
        yield {"feature": field, "scheduled": len(sample), "days": len({r["day"] for r in sample}),
               "observed_days": len({day for day, _ in present}), "missing": len(sample) - len(present),
               **quantiles([value for _, value in present])}


def coverage(points, cells):
    values = {(r["day"], r["entry"]): feature_values(r) for r in points}
    names = next(iter(values.values())).keys()
    for scope in ("primary", "core"):
        eligible = [r for r in points if scope == "primary" or r["entry"] < CORE]
        for row in statistics(eligible, values, names):
            yield {"scope": scope, "unit": "timestamp", "side": None, "spread": None, "population": "all", **row}
        for side in SIDES:
            by_group = defaultdict(list)
            for cell in cells:
                if cell["side"] != side or (scope == "core" and cell["entry"] >= CORE):
                    continue
                baseline = cell["outcomes"]["baseline"]
                cls = cell["outcomes"]["class"]
                groups = {"all", cls}
                groups.update(k for k in ("favorable", "losing", "stop") if baseline[k])
                for group in groups:
                    by_group[group].append(cell)
            for group, sample in sorted(by_group.items()):
                unique = {(r["day"], r["entry"]): r for r in sample}
                for unit, by_spread in (("directional_timestamp", {"all": list(unique.values())}),
                                        ("cell", {"all": sample, **{s: [r for r in sample if r["spread"] == s] for s in SPREADS}})):
                    for spread, matching in by_spread.items():
                        for row in statistics(matching, values, names):
                            yield {"scope": scope, "unit": unit, "side": side, "spread": spread,
                                   "population": group, **row}


def gamma_paths(points, paths):
    for name in LEVELS:
        for period in ("primary", "core"):
            for horizon in HORIZONS:
                groups = defaultdict(list)
                for point in points:
                    if period == "core" and point["entry"] >= CORE:
                        continue
                    distance = point["gamma"]["distance_bp"][name]
                    if distance is None:
                        continue
                    band = "near" if abs(distance) <= 10 else "far"
                    side = "above" if distance > 0 else "below" if distance < 0 else "at"
                    out = paths[point["day"], point["entry"]].get(horizon, {}).get("levels", {}).get(name)
                    groups[band, side].append((point["day"], out))
                for (band, side), group in sorted(groups.items()):
                    evaluated = [(day, out) for day, out in group if out is not None]
                    details = [o for _, o in evaluated]
                    crossed = [o["cross_to_other_side"] for o in details if o["cross_to_other_side"] is not None]
                    yield {"level": name, "scope": period, "horizon": horizon, "band": band, "entry_side": side,
                           "eligible": len(group), "eligible_days": len({d for d, _ in group}),
                           "assessable": len(details), "assessable_days": len({d for d, _ in evaluated}),
                           "touch_rate": share(sum(o["touch"] for o in details), len(details)),
                           "strict_cross_rate": share(sum(crossed), len(crossed)),
                           "cross_assessable": len(crossed), "close_above": sum(o["close_side"] > 0 for o in details),
                           "close_below": sum(o["close_side"] < 0 for o in details)}


def spread_tables(points, cells, contrasts):
    """Expose spread-specific baseline and conservative results on shared support."""
    for side in SIDES:
        for spread in SPREADS:
            entries = [r for r in cells if r["side"] == side and r["spread"] == spread]
            for scope in ("primary", "core"):
                eligible = [r for r in entries if scope == "primary" or r["entry"] < CORE]
                for pricing in CASES:
                    sample = [(points[r["day"], r["entry"]], spread, r["outcomes"][pricing]
                               if r["outcomes"]["paired"] else {}) for r in eligible]
                    for event in CONTEXTS:
                        for field in ("favorable", "pnl"):
                            for row in comparison(sample, event, side, field, contrasts, ("price",)):
                                yield {"scope": scope, "pricing": pricing, "spread": spread, **row}
