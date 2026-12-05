"""Fixed MR014 matching, uncertainty and exploratory context tables."""

from collections import Counter, defaultdict
from statistics import mean

from feature_analysis.association import quantiles
from market_context.features import sign
from opening_range_stats import distribution
from opening_states import AGE_BINS, FOCUS, boundary, market_distribution, measures
from pattern_discovery.stats import BlockSummary, chronology, holm
from underlying_risk.market import HORIZON_KEYS

PRIMARY = {"H01": ("L", "CALL"), "H02": ("U", "PUT"), "H03": ("L", "CALL"), "H04": ("U", "PUT")}
SECONDARY = {f"{k}_{s}": (s, "PUT" if s == "U" else "CALL")
             for s in ("U", "L") for k in ("retest", "retest_strict", "consolidation")}


def exposed(row, name, edge):
    state = row["state"]
    if state is None:
        return None
    if name in ("H01", "H02"):
        return state == edge if state in (edge, "inside") else None
    if state != edge or not row["known_origin"]:
        return None
    if name in ("H03", "H04"):
        age = row["age_bin"]
        return True if age in ("15–25m", "30m+") else False if age == "initial" else None
    if name.startswith("consolidation"):
        pattern = row["pattern"]
        return None if pattern == "missing_history" else pattern == "consolidation"
    if row["age_bin"] == "initial":
        return None
    event = row["events"].get(edge, {})
    if event.get("retest") == "outside":
        return True
    if name.startswith("retest_strict") and event.get("interaction"):
        return None
    return False


def cost(a, b, edge, *, cross=False, vix=False, same_age=False):
    if (a["nominal"] != b["nominal"] if cross else a["segment"] != b["segment"]):
        return None
    if same_age and a["age_bin"] != b["age_bin"]:
        return None
    if vix:
        av, bv = (r["indicators"]["vix"]["review_band"] for r in (a, b))
        if av is None or av != bv:
            return None
    left, right = a["market"], b["market"]
    ar, br = left["return_15m_bp"], right["return_15m_bp"]
    aw, bw = left["range_15m_bp"], right["range_15m_bp"]
    if None in (ar, br, aw, bw) or sign(ar) != sign(br):
        return None
    key = boundary(edge)
    ad, bd = (abs(r["distances"][key]["bp"]) for r in (a, b))
    inputs = [abs(ar - br) / 15, abs(aw - bw) / 15, abs(ad - bd) / 10]
    if cross:
        inputs.append(abs(left["or_width_bp"] - right["or_width_bp"]) / 20)
    if max(inputs) > 1:
        return None
    return sum(inputs) + abs(a["entry"] - b["entry"]) / 900


def populations(rows, paths, horizon, name, edge):
    exposed_rows, refs = [], []
    n_exp, n_ref = 0, 0
    for row in rows:
        treatment = exposed(row, name, edge)
        if treatment is not None:
            n_exp += int(treatment)
            n_ref += int(not treatment)
            if horizon in paths[row["day"], row["entry"]]:
                (exposed_rows if treatment else refs).append(row)
    return exposed_rows, refs, n_exp, n_ref


def match(events, refs, name, edge, *, cross=False, vix=False):
    by_bucket = defaultdict(list)
    def bucket(r):
        return ((chronology(r["day"]), r["nominal"]) if cross else (r["day"], r["segment"]))
    for ref in refs:
        by_bucket[bucket(ref)].append(ref)
    pairs = []
    co_located = 0
    for event in events:
        candidates = [r for r in by_bucket[bucket(event)] if not cross or r["day"] != event["day"]]
        co_located += bool(candidates)
        eligible = []
        for ref in candidates:
            rank = cost(event, ref, edge, cross=cross, vix=vix, same_age=name in SECONDARY)
            if rank is not None:
                eligible.append((rank, ref["day"], ref["entry"], ref))
        if eligible:
            rank, _, _, ref = min(eligible, key=lambda item: item[:3])
            pairs.append((event, ref, rank))
    return pairs, co_located


def cross_effect(links):
    def estimates(rows):
        grouped = defaultdict(list)
        for source, _, value in rows:
            grouped[source].append(value)
        return mean(map(mean, grouped.values())) if grouped else None
    dates = sorted({d for source, ref, _ in links for d in (source, ref)})
    chronology_rows = {period: [(a, b, v) for a, b, v in links if chronology(a) == period]
                       for period in dict.fromkeys(chronology(day) for day in dates)}
    return {"mean": estimates(links), "interval": None, "p_value": None,
            "leave_one_date_removed_in_both_roles": quantiles(
                [v for day in dates if (v := estimates([(a, b, x) for a, b, x in links if day not in (a, b)])) is not None]),
            "chronology": {p: {"mean": estimates(rs), "sessions": len({a for a, _, _ in rs}),
                               "reference_sessions": len({b for _, b, _ in rs})} for p, rs in chronology_rows.items()}}


def evaluate_pairs(pairs, paths, horizon, side, blocks, cross):
    group = defaultdict(list)
    for event, ref, _ in pairs:
        a, b = (measures(paths[r["day"], r["entry"]][horizon], side) for r in (event, ref))
        delta = {k: float(a[k]) - float(b[k]) for k in ("adverse_bp", "favorable_bp", "signed_return_bp", "range_bp")}
        for key, value in delta.items():
            group[key].append((event["day"], ref["day"], value))
    if cross:
        return {k: cross_effect(group[k]) for k in ("adverse_bp", "favorable_bp", "signed_return_bp", "range_bp")}
    estimates = {}
    for key in ("adverse_bp", "favorable_bp", "signed_return_bp", "range_bp"):
        daily = defaultdict(list)
        for day, _, value in group[key]:
            daily[day].append(value)
        result = blocks.evaluate(daily)
        if result["sessions"] < 2:
            result.update(ci_low=None, ci_high=None, p_normal_block=None)
        estimates[key] = result
    return estimates


def summarize(rows, paths, dates):
    blocks = BlockSummary(dates)
    result, ledger = [], []
    for scope, subset in (("primary", rows), ("core", [r for r in rows if r["core"]])):
        for name, (edge, side) in (PRIMARY | SECONDARY).items():
            for h in HORIZON_KEYS if name in PRIMARY else ("30",):
                events, refs, n_exp, n_ref = populations(subset, paths, h, name, edge)
                counts = {"exposures": n_exp, "assessed_exposures": len(events),
                          "exposure_dates": len({r["day"] for r in events}),
                          "eligible_references": n_ref, "assessed_references": len(refs),
                          "eligible_reference_dates": len({r["day"] for r in refs})}
                def summarize_group(group):
                    return distribution([measures(paths[r["day"], r["entry"]][h], side) for r in group])
                result.append({"scope": scope, "comparison": name, "edge": edge, "side": side, "horizon": h,
                               "layer": "A", **counts, "events": summarize_group(events), "references": summarize_group(refs)})
                for cross, layer in ((False, "B"), (True, "C")) if h == "30" else ((False, "B"),):
                    for vix in (False, True) if h == "30" and name in PRIMARY else (False,):
                        pairs, co_located = match(events, refs, name, edge, cross=cross, vix=vix)
                        ref_usage = Counter((r["day"], r["entry"]) for _, r, _ in pairs)
                        record = {"scope": scope, "comparison": name, "edge": edge, "side": side, "horizon": h,
                                  "layer": layer, "vix_control": vix, **counts, "precaliper_exposures": co_located,
                                  "pairs": len(pairs), "source_dates": len({r["day"] for r, _, _ in pairs}),
                                  "reference_dates": len({r["day"] for _, r, _ in pairs}),
                                  "distinct_references": len(ref_usage), "maximum_reference_uses": max(ref_usage.values(), default=0),
                                  "cost_distribution": quantiles([rank for _, _, rank in pairs]),
                                  "effects": evaluate_pairs(pairs, paths, h, side, blocks, cross)}
                        if h == "30":
                            reverse = "PUT" if side == "CALL" else "CALL"
                            record["reverse_direction_adverse"] = evaluate_pairs(pairs, paths, h, reverse, blocks, cross)["adverse_bp"]
                            for a, b, rank in pairs:
                                ledger.append({"scope": scope, "comparison": name, "layer": layer, "vix_control": vix,
                                               "day": a["day"], "entry": a["entry"], "ref_day": b["day"], "ref_entry": b["entry"],
                                               "cost": rank})
                        result.append(record)
    main = [r for r in result if r["comparison"] in PRIMARY and (r["scope"], r["horizon"], r["layer"], r.get("vix_control")) ==
            ("primary", "30", "B", False)]
    pvals = [{"p_normal_block": 1.0 if r["effects"]["adverse_bp"]["p_normal_block"] is None
             else r["effects"]["adverse_bp"]["p_normal_block"]} for r in main]
    holm(pvals)
    for r, p in zip(main, pvals, strict=True):
        r["holm_p"] = p["holm_p"]
        r["verdict"] = verdict(r)
    return result, main, ledger


def verdict(row):
    if row["source_dates"] < 20 or row["pairs"] < 30:
        return "insufficient_support"
    stat = row["effects"]["adverse_bp"]
    effect = stat["mean"]
    directional = row["comparison"] in ("H01", "H02")
    stable = sum(r["mean"] * effect > 0 and r["sessions"] >= 5 for r in stat["chronology"].values()) >= 2
    if abs(effect) >= 5 and row["holm_p"] < .05 and stable:
        return "contradictory" if directional and effect > 0 else "supported_exploratory"
    low, high = stat["ci_low"], stat["ci_high"]
    if (low > -5 if directional else low > -5 and high < 5):
        return "not_supported_at_practical_size"
    return "inconclusive"


def state_tables(rows, lookup):
    groups = defaultdict(list)
    for r in rows:
        if r["state"] is None:
            continue
        for scope in ("primary", "core") if r["core"] else ("primary",):
            for group in ("all", r["age_bin"]):
                groups[scope, r["state"], group].append(r)
    for (scope, state, age), group in sorted(groups.items()):
        for output in market_distribution(group, lookup):
            yield {"scope": scope, "state": state, "age": age, **output}


def transition_tables(rows, lookup):
    for origin in FOCUS:
        for finish in FOCUS:
            if origin == finish:
                continue
            transition = f"{origin}_to_{finish}"
            group = [r for r in rows if r["transition"] == transition]
            for output in market_distribution(group, lookup):
                yield {"transition": transition, **output}


def context_tables(rows):
    groups = defaultdict(list)
    for r in rows:
        if r["state"] is not None:
            groups[r["state"], r["age_bin"]].append(r)
            groups[r["state"], "all"].append(r)
    for (state, age), group in sorted(groups.items()):
        fields = {"vwap_distance_bp": [r["market"]["close_minus_vwap_bp"] for r in group],
                  "vwap_slope_bp": [r["market"]["vwap_change_15m_bp"] for r in group],
                  "spx_return_15m_bp": [r["market"]["return_15m_bp"] for r in group],
                  "spx_range_15m_bp": [r["market"]["range_15m_bp"] for r in group],
                  "gamma_flip_distance_bp": [r["gamma"]["distance_bp"]["gamma_flip"] for r in group]}
        for indicator in ("vix", "add", "tick"):
            for field in ("level", "change_15m", "positive_fraction", "negative_fraction"):
                fields[f"{indicator}_{field}"] = [r["indicators"][indicator][field] for r in group]
        yield {"state": state, "age": age, "rows": len(group), "dates": len({r["day"] for r in group}),
               "fields": {name: quantiles([x for x in values if x is not None]) for name, values in fields.items()},
               "consolidation": dict(Counter(r["pattern"] for r in group)),
               "add_spx_relation": dict(Counter(str(r["indicators"]["add"]["spx_relation_15m"]) for r in group)),
               "gamma_states": dict(Counter(str(r["gamma"]["state"]) for r in group))}


def retest_tables(rows, lookup):
    for edge in ("U", "L"):
        for subtype in ("inside", "outside", "outside_no_retest"):
            selection = []
            for r in rows:
                event = r["events"].get(edge, {})
                valid = event.get("retest") == subtype
                if subtype == "outside_no_retest":
                    valid = r["state"] == edge and r["age_bin"] not in ("initial", "unknown") and event.get("retest") is None
                if valid:
                    selection.append(r)
            for age in ("all", *AGE_BINS):
                group = [r for r in selection if age == "all" or
                         (r["prior_age_bin"] if subtype == "inside" else r["age_bin"]) == age]
                for output in market_distribution(group, lookup, horizons=("30",)):
                    yield {"edge": edge, "subtype": subtype, "age": age, **output}
