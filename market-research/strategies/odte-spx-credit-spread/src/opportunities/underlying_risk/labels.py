"""Compare frozen A, D and legacy opportunity labels on matched SPX observations."""

from collections import Counter, defaultdict
from statistics import mean

from feature_analysis.association import quantiles
from formation_diagnosis.structure import signed
from pattern_discovery.stats import FAVORABLE, ROBUST, share
from underlying_risk.market import CORE, HORIZON_KEYS, directional

POLICIES = {"A": "half-credit-60m", "D": "credit70-stop100-deadline1500",
            "Legacy": "three-quarter-credit-120m"}
CLOCKS = ("0", "15")
STRATA = ("day", "segment", "spread")


def classify(clock_labels):
    cls = clock_labels["class"]
    paired = all(clock_labels[case]["status"] != "unassessable" for case in ("baseline", "conservative"))
    if cls in ROBUST and not paired:
        raise ValueError("robust label without paired pricing support")
    return {"label": cls, "paired": paired, "robust": cls in ROBUST,
            "baseline_assessable": clock_labels["baseline"]["status"] != "unassessable",
            "baseline_favorable": cls in FAVORABLE}


def population(old, new, comparator):
    if not (old["paired"] and new["paired"]):
        return "unassessable"
    if old["robust"] and new["robust"]:
        return "both_robust"
    if old["robust"]:
        return f"{comparator}_only_robust"
    if new["robust"]:
        return "D_only_robust"
    if old["baseline_favorable"] or new["baseline_favorable"]:
        return "baseline_only"
    return "unfavorable"


def join_day(day, candidates, market):
    cells = defaultdict(dict)
    for row in candidates:
        key = row["policy_key"]
        if key not in POLICIES:
            continue
        at, side, spread = ident = (row["entry_second"], row["side"], row["spread"])
        context = market[at]
        if (row["date"] != day or row["policy"] != POLICIES[key] or key in cells[ident]
                or row["spot"] != context["spot"]):
            raise ValueError(f"candidate lineage differs on {day}/{ident}/{key}")
        cells[ident][key] = row
    if {entry for entry, _, _ in cells} != set(market):
        raise ValueError("frozen candidate tape has different entry slots")
    for (at, side, spread), rows in sorted(cells.items()):
        if set(rows) != set(POLICIES) or len({(row["short"], row["long"]) for row in rows.values()}) != 1:
            raise ValueError("policies did not share the exact same spread")
        yield {"day": day, "entry": at, "side": side, "spread": spread, "short": rows["D"]["short"],
               "candidate_ids": {key: row["candidate_id"] for key, row in rows.items()},
               "labels": {clock: {key: classify(row["clocks"][clock]) for key, row in rows.items()} for clock in CLOCKS},
               "market": market[at]}


def paired_rows(joined, clock, comparator):
    for cell in joined:
        frame = cell["labels"][clock]
        a, d = frame[comparator], frame["D"]
        yield {**cell, "population": population(a, d, comparator), "common": a["paired"] and d["paired"],
               "old_robust": a["robust"], "new_robust": d["robust"]}


def collapse(rows, comparator):
    by_slot = defaultdict(list)
    for r in rows:
        by_slot[r["day"], r["entry"], r["side"]].append(r)
    for group in by_slot.values():
        supported = [r for r in group if r["common"]]
        old = any(r["old_robust"] for r in supported)
        new = any(r["new_robust"] for r in supported)
        any_baseline = any(r["population"] == "baseline_only" for r in supported)
        shared = any(r["population"] == "both_robust" for r in supported)
        lost_to_support = any(r["old_robust"] or r["new_robust"] for r in group if not r["common"])
        summary = {"paired": bool(supported) and not (lost_to_support and not (old and new)),
                   "baseline_favorable": any_baseline}
        kind = population({**summary, "robust": old}, {**summary, "robust": new}, comparator)
        yield {**group[0], "spread": None, "short": None, "population": kind, "common": summary["paired"],
               "old_robust": old, "new_robust": new, "shared_robust_configuration": shared}


def describe_paths(rows, side, *, include_strike=False):
    for horizon in HORIZON_KEYS:
        sample = [(r, r["market"]["paths"][horizon]) for r in rows if r["market"]["paths"].get(horizon)]
        values = [directional(path, side, row["market"]["levels"][side]) for row, path in sample]
        boundaries = [r["boundary_penetrated"] for r in values if r["boundary_penetrated"] is not None]
        strikes = ([signed(path, side, row["short"])["strike_penetrated"] for row, path in sample
                    if row["short"] is not None] if include_strike else [])
        yield {"horizon": horizon, "assessable": len(values), "path_sessions": len({r["day"] for r, _ in sample}),
               "market_boundary_n": len(boundaries), "market_boundary_rate": share(sum(boundaries), len(boundaries)),
               "option_strike_n": len(strikes), "option_strike_rate": share(sum(strikes), len(strikes)),
               **{metric: quantiles([r[metric] for r in values]) for metric in
                  ("adverse_bp", "favorable_bp", "signed_return_bp")}}


def turnover(joined):
    for clock in CLOCKS:
        for comparator in ("A", "Legacy"):
            pairs = list(paired_rows(joined, clock, comparator))
            for unit, sample in (("cell", pairs), ("directional_timestamp", list(collapse(pairs, comparator)))):
                by_pop = defaultdict(list)
                for row in sample:
                    for scope in ("primary", "core") if row["entry"] < CORE else ("primary",):
                        by_pop[scope, row["side"], row["population"]].append(row)
                for (scope, side, name), rows in sorted(by_pop.items()):
                    yield from ({"clock": clock, "comparator": comparator, "unit": unit, "scope": scope,
                                 "side": side, "population": name, "count": len(rows),
                                 "days": len({r["day"] for r in rows}),
                                 "shared_robust_configuration": sum(r.get("shared_robust_configuration", False) for r in rows),
                                 "unknown_with_robust": sum(r["old_robust"] or r["new_robust"] for r in rows)
                                 if name == "unassessable" else 0,
                                 **out} for out in describe_paths(rows, side, include_strike=unit == "cell"))


def conditioned(rows, key, event, outcome, control):
    pool = defaultdict(lambda: ([], []))
    for r in rows:
        reference = event(r)
        value = outcome(r)
        if reference is not None and value is not None and (reference or control(r)):
            pool[key(r)][0 if reference else 1].append(value)
    pair = defaultdict(list)
    for (day, *_), (events, refs) in pool.items():
        if events and refs:
            pair[day].extend([mean(events) - mean(refs)] * len(events))
    return pair


def market_contrasts(joined, blocks):
    for clock in CLOCKS:
        for comparator in ("A", "Legacy"):
            pairs = list(paired_rows(joined, clock, comparator))
            for unit, rows in (("cell", pairs), ("directional_timestamp", list(collapse(pairs, comparator)))):
                for side in ("CALL", "PUT"):
                    by_side = [r for r in rows if r["side"] == side]
                    for scope, sample in (("primary", by_side), ("core", [r for r in by_side if r["entry"] < CORE])):
                        for name in ("both_robust", f"{comparator}_only_robust", "D_only_robust"):
                            for horizon in ("30", "90", "120", "deadline"):
                                for metric in ("adverse_bp", "signed_return_bp"):
                                    def value(r):
                                        path = r["market"]["paths"].get(horizon)
                                        return signed(path, side)[metric] if path else None
                                    strata = lambda r: (r["day"], r["market"]["segment"], r["spread"])
                                    groups = conditioned(sample, strata, lambda r: r["population"] == name,
                                                         value, lambda r: r["population"] == "unfavorable")
                                    yield {"clock": clock, "comparator": comparator, "unit": unit, "scope": scope,
                                           "side": side, "population": name, "horizon": horizon, "metric": metric,
                                           **blocks.evaluate(groups)}


def association(joined, config, blocks):
    variants = {side: [name for name, direction, *_ in config["variants"] if direction == side]
                for side in ("CALL", "PUT")}
    for clock in CLOCKS:
        for side in variants:
            rows = [r for r in joined if r["side"] == side]
            groups = {"repeated": lambda r: r["market"]["repeated"],
                      "break": lambda r: bool(r["market"]["break_direction"])
                      if r["market"]["break_direction"] is not None else None}
            groups.update({name: (lambda r, name=name: r["market"]["signals"].get(name)) for name in variants[side]})
            for scope, sample in (("primary", rows), ("core", [r for r in rows if r["entry"] < CORE])):
                for name, detect in groups.items():
                    for policy in POLICIES:
                        label = lambda r: r["labels"][clock][policy]
                        values = {flag: Counter() for flag in (True, False)}
                        for r in sample:
                            flag = detect(r)
                            if flag is not None:
                                f = label(r)
                                values[flag].update(scheduled=1, paired=int(f["paired"]), robust=int(f["robust"]))
                        eligible = [r for r in sample if label(r)["paired"]]
                        strata = lambda r: (r["day"], r["market"]["segment"], r["spread"])
                        paired = conditioned(eligible, strata, detect, lambda r: int(label(r)["robust"]), lambda _: True)
                        yield {"clock": clock, "scope": scope, "policy": policy, "side": side, "tag": name,
                               "event": dict(values[True]), "reference": dict(values[False]),
                               **blocks.evaluate(paired)}
