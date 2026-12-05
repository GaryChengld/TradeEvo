"""Frozen same-session matches, descriptive distributions and case selection."""

from collections import Counter, defaultdict
from math import copysign
from statistics import mean

from feature_analysis.association import quantiles
from market_context.features import sign
from opening_range import EDGES, RISK_POINTS, SIGN, SIDES
from pattern_discovery.stats import BlockSummary, holm, share
from phase1.data import clock
from underlying_risk.market import END, HORIZON_KEYS

HYPOTHESES = ("H01", "H02", "H03", "H04", "H05")


def comparison(row, hypothesis, side):
    event = row["events"].get(side)
    if not event:
        return None
    zone = row["region"]
    if hypothesis == "H01":
        if event.get("first"):
            return True
        if zone == "inside" and abs(row["distances"][EDGES[side]]["bp"]) <= 15:
            return False
    elif hypothesis == "H02":
        if event["failure"]:
            return True
        if event.get("approach_after_breakout") is not None and zone == side:
            return False
    elif hypothesis == "H03":
        if event["accepted"]:
            return True
        if event["failure"] and event["age"] == 1:
            return False
    elif hypothesis == "H04":
        if event.get("retest") == "outside":
            return True
        if event.get("approach_after_breakout") is not None and zone == side and not event["interaction"]:
            return False
    elif event["interaction"] and "tests_in_three" in event:
        return event["repeat_test"]
    return None


def match_distance(left, right, side, *, calipers=True):
    if left["segment"] != right["segment"]:
        return None
    clock_cost = abs(left["entry"] - right["entry"]) / 900
    if not calipers:
        return clock_cost
    a, b = left["market"], right["market"]
    ar, br = a["return_15m_bp"], b["return_15m_bp"]
    aw, bw = a["range_15m_bp"], b["range_15m_bp"]
    if None in (ar, br, aw, bw) or sign(ar) != sign(br):
        return None
    key = EDGES[side]
    da, db = (abs(row["distances"][key]["bp"]) for row in (left, right))
    diff = (abs(ar - br) / 15, abs(aw - bw) / 15, abs(da - db) / 10)
    return clock_cost + sum(diff) if max(diff) <= 1 else None


def selected_pairs(rows, paths, hypothesis, side, horizon, *, calipers=True):
    references, exposures = defaultdict(list), []
    for row in rows:
        state = comparison(row, hypothesis, side)
        if state is None or horizon not in paths[row["day"], row["entry"]]:
            continue
        if state:
            exposures.append(row)
        else:
            references[row["day"], row["segment"]].append(row)
    pairs = []
    for event in exposures:
        options = []
        for ref in references[event["day"], event["segment"]]:
            if hypothesis == "H02" and event["events"][side]["age"] != ref["events"][side]["age"]:
                continue
            cost = match_distance(event, ref, side, calipers=calipers)
            if cost is not None:
                options.append((cost, ref["entry"], ref))
        if options:
            _, _, best = min(options, key=lambda r: r[:2])
            pairs.append((event, best))
    return exposures, pairs


def quantities(path, hypothesis, side, *, inward=None):
    side_metrics = path["by_side"][side]
    inward = hypothesis in ("H02", "H05") if inward is None else inward
    d = -1 if inward else 1
    adverse = side_metrics["outward_favorable_bp" if inward else "outward_adverse_bp"]
    favorable = side_metrics["outward_adverse_bp" if inward else "outward_favorable_bp"]
    return {"signed_return_bp": d * side_metrics["outward_return_bp"], "adverse_bp": adverse,
            "favorable_bp": favorable, "up_points": path["up_points"], "down_points": path["down_points"],
            "range_bp": path["range_bp"], "range_points": path["range_points"], "duration": path["duration"],
            "within_or_close": path["inside_close"], "within_or_touch": path["inside_touch"],
            **{k: side_metrics[k] for k in ("penetration_points", "penetration_bp", "midpoint_touched",
                                            "midpoint_progress_points", "opposite_intrabar", "opposite_close", "repeat_breakout")},
            **{"adverse_gt_" + str(k): side_metrics["inward_adverse_exceeds" if inward else "outward_adverse_exceeds"][str(k)]
               for k in RISK_POINTS}}


def distribution(sample):
    return {name: ({"n": len(values), "rate": mean(values)} if isinstance(values[0], bool) else
                   quantiles(values) | {"mean": mean(values)})
            for name in sample[0] for values in [[r[name] for r in sample]]} if sample else {}


def analyses(rows, paths, dates):
    blocks = BlockSummary(dates)
    output, ledger = [], []
    for scope, sample in (("primary", rows), ("core", [r for r in rows if r["core"]])):
        for hypothesis in HYPOTHESES:
            for side in SIDES:
                scheduled = [r for r in sample if comparison(r, hypothesis, side) is True]
                for horizon in HORIZON_KEYS:
                    for mode in (("calipers", "time_context") if horizon == "30" else ("calipers",)):
                        exposures, pairs = selected_pairs(sample, paths, hypothesis, side, horizon,
                                                          calipers=mode == "calipers")
                        stats, reference, event_stats = defaultdict(list), [], []
                        for event, ref in pairs:
                            day = event["day"]
                            a = quantities(paths[day, event["entry"]][horizon], hypothesis, side)
                            b = quantities(paths[day, ref["entry"]][horizon], hypothesis, side)
                            metric = "adverse_bp" if hypothesis == "H05" else "signed_return_bp"
                            stats[day].append(a[metric] - b[metric])
                            event_stats.append(a)
                            reference.append(b)
                            ledger.append({"scope": scope, "hypothesis": hypothesis, "side": side, "horizon": horizon,
                                           "mode": mode, "day": day, "event_at": event["entry"], "reference_at": ref["entry"]})
                        estimate = blocks.evaluate(stats)
                        if estimate["sessions"] < 2:
                            estimate.update(ci_low=None, ci_high=None, p_normal_block=None)
                        output.append({"scope": scope, "hypothesis": hypothesis, "side": side, "horizon": horizon, "mode": mode,
                                       "scheduled_events": len(scheduled), "assessed_events": len(exposures),
                                       "assessed_dates": len({r["day"] for r in exposures}), "pairs": len(pairs),
                                       "distinct_references": len({(r["day"], r["entry"]) for _, r in pairs}),
                                       "all_events": distribution([quantities(paths[r["day"], r["entry"]][horizon],
                                                                               hypothesis, side) for r in exposures]),
                                       "matched_events": distribution(event_stats), "matched_references": distribution(reference),
                                       **estimate})
    primary = [r for r in output if (r["scope"], r["horizon"], r["mode"]) == ("primary", "30", "calipers")]
    family = [{"p_normal_block": r["p_normal_block"] if r["p_normal_block"] is not None else 1.0} for r in primary]
    holm(family)
    for row, test in zip(primary, family, strict=True):
        row["holm_p"] = test["holm_p"]
        row["verdict"] = verdict(row)
    return output, ledger, primary


def verdict(row):
    if row["sessions"] < 20 or row["pairs"] < 30:
        return "insufficient_support"
    effect = row["mean"]
    stable = sum(p["sessions"] >= 5 and p["mean"] * effect > 0 for p in row["chronology"].values()) >= 2
    if abs(effect) >= 5 and row["holm_p"] < .05 and stable:
        return ("higher_adverse_risk" if effect > 0 else "lower_adverse_risk") if row["hypothesis"] == "H05" else (
            "supported_descriptively" if effect > 0 else "contradictory")
    if row["hypothesis"] == "H05":
        excluded = row["ci_low"] > -5 and row["ci_high"] < 5
    else:
        excluded = row["ci_high"] < 5
    return "not_supported_at_practical_size" if excluded else "inconclusive"


def episode_tables(episodes, paths, rows):
    dates = {(r["day"], r["entry"]): r for r in rows}
    for side in SIDES:
        known = [r for r in episodes if r["side"] == side and r["known_origin"]]
        enrolled = [r for r in known if "30" in paths[r["day"], r["entry"]]
                    and paths[r["day"], r["entry"]]["30"]["end_at"] < END]
        def classification(r):
            end = paths[r["day"], r["entry"]]["30"]["end_at"]
            return r["termination"] if r["end_at"] <= end else "outside_at_30"
        groups = Counter(classification(r) for r in enrolled)
        follow = [r for r in known if r["termination"] in ("inside", "opposite")]
        yield {"side": side, "starts": len(known), "dates": len({r["day"] for r in known}),
               "core_starts": sum(dates[r["day"], r["entry"]]["core"] for r in known),
               "first_starts": sum(dates[r["day"], r["entry"]]["events"][side].get("first", False) for r in known),
               "end_types_all": dict(Counter(r["termination"] for r in known)),
               "ending_minutes": {kind: quantiles([(r["end_at"] - r["entry"]) / 60 for r in follow if r["termination"] == kind])
                                  for kind in ("inside", "opposite")},
               "30m_eligible": len(enrolled), "30m_dates": len({r["day"] for r in enrolled}),
               "30m_counts": dict(groups), "30m_failure_rate": share(groups["inside"], len(enrolled)),
               "acceptance_episodes": sum(bool(r["clocks"].get("accepted")) for r in known),
               "retest_episodes": sum(bool(r["clocks"].get("retest")) for r in known),
               "time_to_first_retest": quantiles([(r["clocks"]["retest"][0] - r["entry"]) / 60
                                                  for r in known if r["clocks"].get("retest")])}


def retest_tables(rows, paths):
    for side in SIDES:
        for subtype in ("inside", "outside"):
            group = [r for r in rows if r["events"].get(side, {}).get("retest") == subtype]
            for horizon in HORIZON_KEYS:
                assessed = [r for r in group if horizon in paths[r["day"], r["entry"]]]
                yield {"side": side, "subtype": subtype, "horizon": horizon, "events": len(group),
                       "assessed": len(assessed), "dates": len({r["day"] for r in assessed}),
                       "outcomes": distribution([quantities(paths[r["day"], r["entry"]][horizon], "H04", side,
                                                            inward=subtype == "inside") for r in assessed])}


def context_tables(rows, paths):
    for s in SIDES:
        for kind, metric in (("ADD", "spx_relation_15m"), ("TICK", "persistence"), ("VIX", "change_15m")):
            classified = defaultdict(list)
            for row in rows:
                if not row["events"].get(s, {}).get("first") or "30" not in paths[row["day"], row["entry"]]:
                    continue
                indicators = row["indicators"]
                if kind == "TICK":
                    value = indicators["tick"]["positive_fraction"]
                    label = ("unknown" if value is None else
                             "same" if indicators["tick"]["positive_fraction" if s == "U" else "negative_fraction"] >= .75 else
                             "opposite" if indicators["tick"]["negative_fraction" if s == "U" else "positive_fraction"] >= .75 else "neutral")
                else:
                    value = indicators[kind.lower()][metric]
                    names = {1: "agreement", -1: "divergence"} if kind == "ADD" else {1: "expansion", -1: "contraction"}
                    label = "unknown" if value is None else names.get(sign(value), "neutral")
                for bucket in ("all", row["segment"]):
                    classified[bucket, label].append(row)
            for (bucket, label), group in classified.items():
                outcomes = [quantities(paths[r["day"], r["entry"]]["30"], "H01", s) for r in group]
                yield {"side": s, "context": kind, "segment": bucket, "label": label,
                       "events": len(group), "dates": len({r["day"] for r in group}),
                       **{key: quantiles([r[key] for r in outcomes]) | {"mean": mean(r[key] for r in outcomes)}
                          for key in ("signed_return_bp", "adverse_bp")}}


def choose_cases(rows, paths):
    result = {}
    for side in SIDES:
        supported = []
        definitions = (("continuation", lambda e, y: e.get("first") and y > 0),
                       ("failed", lambda e, y: e.get("failure") and y != 0),
                       ("retest_continuation", lambda e, y: e.get("retest") == "outside" and y > 0),
                       ("retest_reversal", lambda e, y: e.get("retest") == "outside" and y < 0),
                       ("rejection", lambda e, y: e.get("repeat_test") and e.get("close_away") and y != 0))
        for name, criterion in definitions:
            result[f"{side}_{name}"] = None
        for row in rows:
            event = row["events"].get(side)
            path = paths[row["day"], row["entry"]].get("30")
            if not event or not path:
                continue
            y = path["by_side"][side]["outward_return_bp"]
            for name, criterion in definitions:
                key = f"{side}_{name}"
                if result[key] is None and criterion(event, y):
                    result[key] = {"day": row["day"], "entry": row["entry"], "side": side, "outward_return_bp": y}
            if event.get("first") and y != 0:
                supported.append((row, y))
        pairs = []
        for a, ay in supported:
            if ay <= 0:
                continue
            for b, by in supported:
                if by >= 0 or a["day"] == b["day"]:
                    continue
                score = match_distance(a, b, side)
                if score is not None:
                    pairs.append((score, a["day"], a["entry"], b["day"], b["entry"], ay, by))
        if pairs:
            _, ad, at, bd, bt, ay, by = min(pairs)
            result[f"{side}_contradiction_positive"] = {"day": ad, "entry": at, "side": side, "outward_return_bp": ay}
            result[f"{side}_contradiction_negative"] = {"day": bd, "entry": bt, "side": side, "outward_return_bp": by}
        else:
            result[f"{side}_contradiction_positive"] = result[f"{side}_contradiction_negative"] = None
    return result
