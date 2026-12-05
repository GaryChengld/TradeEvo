"""Build completed-SPX features, fixed and deadline paths, and market-only contrasts."""

from collections import defaultdict
from statistics import mean

from feature_analysis.association import quantiles
from feature_analysis.features import features_at
from formation_diagnosis.structure import point, signed, tags_for, underlying
from pattern_discovery.market import entry_features
from pattern_discovery.stats import holm
from phase1.data import BAR, clock
from signal_experiments.engine import orders, state

START, CORE, END, DEADLINE = map(clock, ("10:00", "11:00", "12:00", "15:00"))
HORIZONS = (5, 10, 15, 30, 60, 90, 120)
HORIZON_KEYS = (*map(str, HORIZONS), "deadline")
SEGMENTS = tuple(map(clock, ("10:00", "10:15", "10:30", "10:45", "11:00", "11:30", "12:00")))
SIDES = ("PUT", "CALL")


def segment(stamp):
    return next(lower for lower, upper in zip(SEGMENTS, SEGMENTS[1:]) if lower <= stamp < upper)


def observed_levels(prior):
    if prior is None:
        return []
    levels = [level["level"] for level in prior["swing_confirmed"].values()]
    if prior["opening_state"] == "complete":
        levels.extend((prior["opening"]["low"], prior["opening"]["high"]))
    return levels


def boundary(levels, spot, side):
    if side == "PUT":
        return max((level for level in levels if level <= spot), default=None)
    return min((level for level in levels if level >= spot), default=None)


def scheduled_deadline(grid):
    eligible = [(nominal, row) for nominal, row in sorted(grid.items()) if row["at"] < DEADLINE]
    return (eligible[-1][0] if eligible else None,
            next((nominal for nominal, row in reversed(eligible) if row["candle"]), None))


def forward_paths(grid, nominal, deadline_nominal):
    output = underlying(grid, nominal)
    for minutes in (90, 120):
        output.update(underlying(grid, nominal, minutes))
    if deadline_nominal is not None and nominal < deadline_nominal:
        duration = (deadline_nominal - nominal) // 60
        output["deadline"] = underlying(grid, nominal, duration).get(str(duration))
        if output["deadline"]:
            output["deadline"].update(duration_minutes=(grid[deadline_nominal]["at"] - grid[nominal]["at"]) / 60,
                                      endpoint=grid[deadline_nominal]["at"])
    return output


def directional(path, side, level):
    view = signed(path, side, level)
    return {key: view[key] for key in ("signed_return_bp", "adverse_bp", "favorable_bp",
                                       "adverse_minutes", "favorable_minutes")} | {
        "boundary_penetrated": view["strike_penetrated"], "boundary_close_penetrated": view["strike_close_penetrated"]}


def signal_flags(ticks, patterns, config):
    flags, references = {}, {}
    for name, _, target, delay, persist in config["variants"]:
        ready = {item.due for item in orders(ticks, patterns, target, delay, persist, episode=False, end=END)
                 if item.status == "ready"}
        unknown = {item.due for item in orders(ticks, patterns, target, delay, persist, episode=False, end=END)
                   if item.status == "persistence_unknown"}
        eligible = {t + delay * BAR for t in ticks if state(patterns[t], target) is not None and t + delay * BAR < END}
        flags[name], references[name] = ready, eligible - unknown
    return flags, references


def market_rows(day, grid, config):
    # Explicit projection keeps indicator snapshots and option metadata out of both stages' feature payload.
    grid = {t: {"at": row["at"], "candle": row["candle"]} for t, row in grid.items()}
    before_noon = {t: row for t, row in grid.items() if row["at"] < END}
    patterns = {t: entry_features(grid, t, features_at(grid, t, r["at"]))["pattern"]
                for t, r in before_noon.items()}
    ticks = {t: r["at"] for t, r in before_noon.items() if r["at"] >= START}
    flags, refs = signal_flags(sorted(ticks.values()), {at: patterns[t] for t, at in ticks.items()}, config)
    structure = {t: point(grid, t, row["at"]) for t, row in before_noon.items()}
    scheduled, observed = scheduled_deadline(grid)
    result = []
    for t, at in sorted(ticks.items()):
        structure_now = structure[t]
        trail = {str(lag): structure.get(t - lag * 60) for lag in (0, 5, 15)}
        families = tags_for(grid, t, at, trail, patterns)
        spot = structure_now["candle"]["spx"] if structure_now["candle"] else None
        old_levels = observed_levels(trail["15"])
        previous = patterns.get(t - BAR)
        move = structure_now["return_5m_bp"]
        break_tag = families["consolidation_break"]
        result.append({"day": day, "entry": at, "segment": segment(at), "spot": spot,
                       "or_state": structure_now["opening_state"], "or_position": structure_now["or_position"],
                       **{field: structure_now[field] for field in ("return_5m_bp", "return_15m_bp", "return_30m_bp",
                                                                   "range_15m_bp", "near_boundary_bp", "close_minus_vwap_bp")},
                       "repeated": families["repeated_tests"], "break_direction": (1 if move > 0 else -1) if break_tag else
                       (0 if break_tag is False else None), "previous_consolidation": previous == "consolidation",
                       "pattern": patterns[t], "signals": {name: at in flags[name] for name in flags if at in refs[name]},
                       "levels": {side: boundary(old_levels, spot, side) if spot else None for side in SIDES},
                       "paths": forward_paths(grid, t, observed) if spot else {}})
    observations = [{"nominal": t, **row} for t, row in sorted(grid.items()) if row["at"] < DEADLINE]
    coverage = {"day": day, "scheduled": len(ticks), "observed_entry": sum(r["spot"] is not None for r in result),
                "last_scheduled_nominal": scheduled, "last_observed_nominal": observed,
                "missing_tail_bars": (scheduled - observed) // BAR if observed is not None else None,
                "assessed": {h: sum(r["paths"].get(h) is not None for r in result) for h in HORIZON_KEYS}}
    return {"day": day, "rows": result, "observations": observations, "coverage": coverage}


def groups_for(rows, horizon, attributes, metric, same_setup=False):
    strata = defaultdict(list)
    for row in rows:
        if same_setup and not row["previous_consolidation"]:
            continue
        flag, side, sign = attributes(row)
        path = row["paths"].get(horizon)
        if flag is not None and path:
            strata[row["day"], row["segment"]].append((flag, path, row["levels"], side, sign))
    paired = defaultdict(list)
    exposures, controls = [], []
    seen_control = set()
    n_comparable = 0
    for (day, segment_), records in strata.items():
        negative = [r for r in records if not r[0]]
        positives = defaultdict(list)
        for flag, path, levels, side, sign in records:
            if flag:
                positives[side, sign].append(metric(path, side, sign, levels[side]))
        for (side, sign), event_samples in positives.items():
            reference_samples = [metric(path, side, sign, levels[side]) for _, path, levels, _, _ in negative]
            if event_samples and reference_samples:
                n_comparable += len(negative)
            for dest, samples in ((exposures, event_samples), (controls, reference_samples)):
                dest.extend(x for x in samples if x is not None)
            event_known = [x for x in event_samples if x is not None]
            reference_known = [x for x in reference_samples if x is not None]
            if event_known and reference_known:
                seen_control.add((day, segment_, side, sign))
                effect = mean(event_known) - mean(reference_known)
                paired[day].extend([effect] * len(event_known))
    return {"event_distribution": quantiles(exposures), "reference_distribution": quantiles(controls),
            "supported_strata": len(seen_control), "reference_path_uses": n_comparable}, paired


def metrics():
    return {"adverse_bp": lambda p, s, d, l: signed(p, s)["adverse_bp"],
            "favorable_bp": lambda p, s, d, l: signed(p, s)["favorable_bp"],
            "signed_return_bp": lambda p, s, d, l: d * p["close_return_bp"],
            "boundary_penetrated": lambda p, s, d, l: signed(p, s, l)["strike_penetrated"]}


def comparisons(rows, config, blocks):
    tests = []
    for side, direction in (("PUT", 1), ("CALL", -1)):
        tests.append((f"H01_{side}", lambda r, s=side, d=direction: (r["repeated"], s, d), False))
    for mode in ("joint", "up", "down"):
        def status(row, mode=mode):
            d = row["break_direction"]
            if d is None or (mode == "up" and d == -1) or (mode == "down" and d == 1):
                return None, "PUT", 1
            return d != 0, "CALL" if d == -1 else "PUT", d or 1
        tests += [(f"H02_{mode}", status, False), (f"H02_{mode}_same_setup", status, True)]
    for name, side, *_ in config["variants"]:
        tests.append((name, lambda r, name=name, s=side: (r["signals"].get(name), s, 1 if s=="PUT" else -1), False))
    results, primary = [], []
    for scope, selected in (("primary", rows), ("core", [r for r in rows if r["entry"] < CORE])):
        for name, classify, require_setup in tests:
            for horizon in HORIZON_KEYS:
                for field, measure in metrics().items():
                    summary, paired = groups_for(selected, horizon, classify, measure, require_setup)
                    line = {"scope": scope, "comparison": name, "horizon": horizon, "measure": field,
                            **summary, **blocks.evaluate(paired)}
                    results.append(line)
                    if scope == "primary" and horizon == "30" and ((name, field) in
                            (("H01_PUT", "adverse_bp"), ("H02_joint", "signed_return_bp"))):
                        primary.append(line)
    holm(primary)
    for row in primary:
        sign = -1 if row["comparison"] == "H01_PUT" else 1
        agreement = sum(x["mean"] * sign > 0 for x in row["chronology"].values())
        row["verdict"] = ("supported_for_further_testing" if row["sessions"] >= 20 and row.get("holm_p", 1) < 0.05
                          and row["mean"] * sign > 0 and agreement >= 2 else
                          "contrary" if row["sessions"] >= 20 and row.get("holm_p", 1) < 0.05
                          and row["mean"] * sign < 0 else "inconclusive")
    return results
