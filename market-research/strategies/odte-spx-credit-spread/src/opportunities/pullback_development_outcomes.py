"""MR043 archived correspondence after an outcome-blind causal freeze."""

from collections import Counter
from displacement_market import dist
from feature_analysis.association import circular_weights
from multi_horizon_matches import adverse
from multi_horizon_paths import PRIMARY, STAGES
from pattern_discovery.stats import chronology
from pattern_priority_archive import POPULATIONS, SCENARIOS, archive, key, reconcile_frozen_population, unique
from pattern_priority_causal import Mark
from phase1.data import BAR
from stabilization_anatomy_outcomes import estimate
from stabilization_anatomy_timing import opportunity_bounds
from pullback_development_causal import representatives, support

PRACTICAL_SLR = 0.10
TAIL_POINTS = 5
TAIL_RATE = 0.05
MIN_FAVORABLE_DATES = 10
PERIODS = ("Apr–Jun", "Jul–Sep", "Oct–Nov")


def membership_index(saved):
    return unique(((m, w) for w in saved.opportunities for m in w.members),
                  lambda item: (item[0], item[1].population))


def relation(setup, p, saved, index, bounds, available):
    origin, confirmed = setup.origin, setup.confirmation
    onset_positive = saved.labels[origin][p]
    observed = index.get((origin, p))
    initial = observed[1] if observed else None
    if (onset_positive is True) != (initial is not None):
        raise ValueError("origin membership differs from inherited label")
    event = saved.labels[confirmed][p] if confirmed else None
    linked = index.get((confirmed, p))
    final = linked[1] if linked else None
    if (event is True) != (final is not None):
        raise ValueError("confirmation membership differs from inherited label")
    retained = bool(initial and final and initial.identity == final.identity)
    observed_through = max((e.clock for e in setup.events if e.close is not None), default=None)
    end = initial.members[-1].at if initial else None
    left, right = bounds[p, initial.identity] if initial else (None, None)
    # A terminal event at a missing clock cannot extend the observed follow-up.
    limit = confirmed.at if confirmed else observed_through
    missed = bool(initial and not retained and not right and limit is not None and end < limit)
    missed_unresolved = bool(initial and not retained and (right or limit is None or (not confirmed and not missed)))
    later = None
    later_mark = None
    later_status = "not_applicable"
    if confirmed is not None and event is False:
        at = confirmed.at+BAR
        later_status = "none_in_supported_followup"
        while True:
            mark = Mark(confirmed.day, at, confirmed.side)
            if mark not in saved.labels:
                break
            if mark not in available or saved.labels[mark][p] is None:
                later_status = "censored_followup"
                break
            if saved.labels[mark][p] is True:
                later = index[mark, p][1]
                later_mark = mark
                later_status = "later_only"
                break
            at += BAR
    elif confirmed is not None and event is None:
        later_status = "unknown_at_confirmation"
    return {"onset": onset_positive, "onset_window": initial.identity if initial else None,
            "onset_left_censored": left, "onset_right_censored": right,
            "confirmation": event, "confirmation_window": final.identity if final else None,
            "retained": retained, "missed": missed, "missed_unresolved": missed_unresolved,
            "new": bool(final and (onset_positive is False or (initial and not retained))),
            "new_unresolved": bool(final and onset_positive is None),
            "later_only": later.identity if later else None,
            "later_only_mark": later_mark, "later_status": later_status}


def synopsis(mark, cells, saved):
    row, risk = cells[mark], saved.risk[mark]
    if key(risk) != mark or saved.labels[mark]["slr"] is not risk["label"]["slr"]:
        raise ValueError("frozen archive mark or SLR differs")
    return {"position_id": row["position_id"], "classification": row["classification"],
            "construction": saved.construction[mark], "pricing": saved.prices.get(mark, {}),
            "risk": risk, "membership": saved.labels[mark],
            "risk_support": ("complete" if risk["label"]["complete"] else
                             "partial_known_failure" if risk["label"]["slr"] is False else "unknown")}


def absolute(marks, endpoints, dates, weights=None):
    marks = tuple(sorted(set(marks)))
    def metric(get, interval=False):
        return estimate(((m, get(endpoints[m])) for m in marks), dates, weights if interval else None)
    populations = {}
    for p in POPULATIONS:
        counts = Counter(endpoints[m]["membership"][p] for m in marks)
        populations[p] = {"positive": counts[True], "negative": counts[False], "unknown": counts[None],
                          "estimate": metric(lambda r: r["membership"][p], True)}
    return {"marks": len(marks), "dates": len({m.day for m in marks}), "populations": populations,
            "states": dict(Counter(endpoints[m]["risk_support"] for m in marks)),
            "delayed": {k: metric(lambda r: r["risk"]["label"][k])
                        for k in ("early_safe","delayed","delayed_unconditional")},
            "adverse": {h: dist(adverse(endpoints[m]["risk"], h) for m in marks) for h in PRIMARY},
            "increments": {f"{a}_{b}": metric(lambda r: r["risk"]["label"]["incremental_peaks"][f"{a}_{b}"])
                           for a,b in STAGES},
            "above_30_at_120": metric(lambda r: exceed(r, "120", 30)),
            "construction": {"position": sum(endpoints[m]["position_id"] is not None for m in marks),
                             "no_exact_position": sum(endpoints[m]["position_id"] is None for m in marks)},
            "pricing": {s: {"position": sum(s in endpoints[m]["pricing"] for m in marks),
                            "resolved_payoff": metric(lambda r: r["pricing"].get(s, {}).get("pnl"))}
                        for s in SCENARIOS}}


def exceed(row, h, level):
    value = adverse(row["risk"], h)
    return None if value is None else value > level


def paired_summary(rows, endpoints, dates, weights):
    pairs = [(r["onset"], r["confirmation"]) for r in rows
             if all(endpoints[m]["risk"]["label"]["complete"] for m in (r["onset"], r["confirmation"]))]
    def slr(m):
        return int(endpoints[m]["membership"]["slr"])
    deltas = [(b, slr(b)-slr(a)) for a,b in pairs]
    paired = estimate(deltas, dates, weights)
    periods = {p: estimate([(m, s) for m,s in deltas if chronology(m.day) == p], dates) for p in PERIODS}
    def tail(h):
        before, after = (dist(adverse(endpoints[p[i]]["risk"],h) for p in pairs) for i in (0,1))
        return {"setup_p95": before.get("p95"), "confirmation_p95": after.get("p95"),
                "change": after["p95"]-before["p95"] if pairs else None}
    return {"support": support(b for _,b in pairs), "difference": paired, "by_period": periods,
            "paired_setup_slr": estimate(((b, slr(a)) for a,b in pairs), dates, weights),
            "paired_confirmation_slr": estimate(((b, slr(b)) for _,b in pairs), dates, weights),
            "60_p95": tail("60"), "120_p95": tail("120"),
            "strict_above_30_pp": estimate(((b, int(exceed(endpoints[b], "120", 30))
                                           -int(exceed(endpoints[a], "120", 30))) for a,b in pairs), dates),
            "excluded_confirmation_marks": [r["confirmation"] for r in rows
                                            if (r["onset"], r["confirmation"]) not in pairs]}


def progression(primary, favorable_dates):
    difference = primary["difference"]
    interval = difference["nominal_95_interval"]
    guards = {
        "outcome_support": primary["support"]["passes"],
        "slr_practical": difference["equal_date"] is not None and difference["equal_date"] >= PRACTICAL_SLR,
        "interval_above_zero": interval is not None and interval[0] > 0,
        "positive_periods": sum(p["equal_date"] is not None and p["equal_date"] > 0
                                for p in primary["by_period"].values()) >= 2,
        "ten_favorable_dates": favorable_dates >= MIN_FAVORABLE_DATES,
    }
    for name in ("60_p95", "120_p95"):
        v = primary[name]["change"]
        guards[name] = v is not None and v < TAIL_POINTS
    strict = primary["strict_above_30_pp"]["equal_date"]
    guards["strict_above_30_pp"] = strict is not None and strict < TAIL_RATE
    state = ("insufficient_outcome_support" if not guards["outcome_support"] else
             "eligible_for_case_and_human_review" if all(guards.values()) else "do_not_advance")
    return {"gates": guards, "favorable_confirmation_dates": favorable_dates, "status": state}


def case_panel(rows, endpoints):
    ordered = sorted(rows, key=lambda r: r["identity"])
    pools = {}
    for p in PERIODS:
        for value in (True, False):
            pools[f"{p}/confirmation_slr_{value}"] = [r for r in ordered if r["confirmation"] is not None
                and chronology(r["onset"].day) == p and endpoints[r["confirmation"]]["membership"]["slr"] is value]
    for name in ("retained", "missed", "new"):
        pools[name] = [r for r in ordered if r["opportunities"]["favorable"][name]]
    for name in ("invalidated", "expired", "censored"):
        pools[name] = [r for r in ordered if r["state"] == name]
    return {name: {"eligible": len(pool), "selected": pool[0]["identity"] if pool else None}
            for name,pool in pools.items()}


def retention_summary(rows):
    return {p: {f: _coverage([r for r in rows if r["opportunities"][p][f]], p, f)
                for f in ("retained", "missed", "missed_unresolved", "new", "new_unresolved", "later_only")}
            for p in POPULATIONS}


def _coverage(rows, p, field):
    key_name = ("later_only" if field == "later_only" else "confirmation_window" if field.startswith("new")
                else "onset_window")
    mark_name = "onset" if key_name == "onset_window" else "confirmation"
    marks = {r["opportunities"][p]["later_only_mark"] if field == "later_only" else r[mark_name] for r in rows}
    return {"setups": len(rows), "marks": len(marks), "dates": len({m.day for m in marks}),
            "windows": len({r["opportunities"][p][key_name] for r in rows})}


def evaluate(causal, frozen_sha256, load_archive, *, require_historical_census=True):
    if causal.freeze() != frozen_sha256 or representatives(causal.setups) != causal.representatives:
        raise ValueError("causal freeze or outcome-blind representatives differ")
    causal_gate = support(m for m,_ in causal.representatives)
    if not causal_gate["passes"]:
        return {"causal_support": causal_gate, "status": "insufficient_causal_support"}
    inputs = load_archive()
    saved = archive(*inputs)
    if require_historical_census:
        reconcile_frozen_population(saved, causal.dates)
    cells = unique(inputs[1], key)
    available = set(causal.supported_marks)
    if not available <= set(saved.labels):
        raise ValueError("causal and outcome mark inventories differ")
    index, bounds = membership_index(saved), opportunity_bounds(saved, inputs[6])
    reps = dict(causal.representatives)
    endpoints = {}
    rows = []
    for s in causal.setups:
        a, b = s.origin, s.confirmation
        for m in (a,b) if b else (a,):
            if m not in endpoints:
                endpoints[m] = synopsis(m, cells, saved)
        rows.append({"identity": s.identity, "polarity": s.polarity, "origin_type": s.origin_type,
                     "state": s.terminal.state, "reason": s.terminal.reason, "onset": a, "confirmation": b,
                     "primary": b is not None and reps.get(b) == s.identity,
                     "elapsed_seconds": b.at-a.at if b else None,
                     "spx_close_change": s.terminal.close-s.events[0].close if b else None,
                     "opportunities": {p: relation(s,p,saved,index,bounds,available) for p in POPULATIONS}})
    weights = circular_weights(len(causal.dates))
    primary = paired_summary([r for r in rows if r["primary"]], endpoints, causal.dates, weights)
    favored = {m.day for m in reps if endpoints[m]["membership"]["favorable"] is True}
    absolute_by_polarity = {}
    opportunity_summary = {}
    for polarity in (-1,1):
        group = [r for r in rows if r["polarity"] == polarity]
        eligible = [r for r in group if r["origin_type"] != "left_censored"]
        confirmed = [r for r in eligible if r["confirmation"] is not None]
        marks = {r["confirmation"] for r in confirmed}
        absolute_by_polarity[str(polarity)] = {
            "eligible_setups": len(eligible), "censored_origins": len(group)-len(eligible),
            "states": dict(Counter(r["state"] for r in eligible)),
            "confirmed_setups": len(confirmed), "confirmation_marks": len(marks),
            "confirmation_dates": len({m.day for m in marks}),
            "latency_seconds": dist(r["elapsed_seconds"] for r in confirmed),
            "spx_close_change": dist(r["spx_close_change"] for r in confirmed),
            "onset": absolute([r["onset"] for r in eligible], endpoints, causal.dates, weights),
            "confirmed_setup_onset": absolute([r["onset"] for r in confirmed], endpoints, causal.dates),
            "nonconfirmed_setup_onset": absolute([r["onset"] for r in eligible if r["confirmation"] is None],
                                                 endpoints, causal.dates),
            "confirmation": absolute(marks, endpoints, causal.dates, weights),
        }
        opportunity_summary[str(polarity)] = retention_summary(eligible)
    return {"causal_support": causal_gate, "primary": primary, "progression": progression(primary, len(favored)),
            "absolute_by_polarity": absolute_by_polarity, "opportunities_by_polarity": opportunity_summary,
            "setups": rows, "endpoint_ledger": [{"mark": m, **endpoints[m]} for m in sorted(endpoints)],
            "representative_cases": case_panel([r for r in rows if r["polarity"] == -1], endpoints)}
