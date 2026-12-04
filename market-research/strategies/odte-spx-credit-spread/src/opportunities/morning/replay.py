"""Reuse uncapped MR001 candidates, and reprice only the capped paths and shock snapshots."""

from collections import defaultdict
from math import isclose

from phase1.data import BAR, clock, label
from phase1.pricing import bounded
from phase1.scan import Mark, candidate_status, evaluate_path, leg_prices

from .audit import candidate_key


def at_clock(value):
    minute = clock(value[:5])
    return minute if len(value) == 5 else minute + int(value[6:])


def liquidation_time(deadline, delay):
    # The nominal completion at the deadline has not passed its capture delay.
    return (deadline - delay) // BAR * BAR + delay


def regimes(settings, delay, close):
    return {
        name: {"entry_before": min(clock(spec["entry_before"]), close),
               "deadline": clock(spec["exit_by"]) if spec["exit_by"] else None,
               "liquidation": liquidation_time(clock(spec["exit_by"]), delay)
               if spec["exit_by"] and clock(spec["exit_by"]) <= close else None}
        for name, spec in settings["scenarios"].items()
    }


def make_marks(observations, close):
    return {
        clock(nominal): Mark(row["at"], row["candle"]["spx"], row["vix"] or 0, clock(nominal))
        for nominal, row in observations.items()
        if row["candle"] and (row["vix"] is not None or row["at"] == close)
    }


def spread_value(prices, mark, row, iv, spot=None, vix=None):
    a, b = leg_prices(prices, mark, row["short_strike"], row["long_strike"], row["direction"], iv, spot, vix)
    return bounded(a - b, row["width"])


def requests_for(mark, row, iv, spot=None, vix=None):
    return (mark.request(row[key], row["direction"], iv, spot, vix) for key in ("short_strike", "long_strike"))


def quote_batch(candidates, marks, observations, settings, price_config, rules, calculator, opened, close):
    liquidations = [rule["liquidation"] for rule in rules.values() if rule["liquidation"] is not None]
    last = max(liquidations)
    factors = {scenario["iv_factor"] for scenario in price_config["scenarios"]}
    candidates_by_strike = defaultdict(list)
    requests = set()
    shock_sizes = settings["risk_shocks_spx_points"]
    bump = min(shock_sizes)
    for row in candidates:
        if "path" not in row:
            continue
        entry = clock(row["entry_label_et"])
        sign = -1 if row["direction"] == "PUT" else 1
        mark = marks[entry]
        if row["assessment"] == "valued":
            for movement in {*[sign * shock for shock in shock_sizes], -sign * bump}:
                requests.update(requests_for(mark, row, 1, mark.spot + movement))
        if mark.at < last:
            candidates_by_strike[row["direction"], row["short_strike"], row["long_strike"]].append((entry, row))

    # Price each unique pair as far as needed by its earliest carried entry.
    for group in candidates_by_strike.values():
        entry, row = min(group, key=lambda pair: pair[0])
        for stamp, mark in marks.items():
            if stamp < entry or mark.at > last:
                continue
            previous = marks.get(stamp - BAR)
            bar = observations[label(stamp)]["candle"]
            for iv in factors:
                requests.update(requests_for(mark, row, iv))
                if stamp > entry and previous:
                    for field in ("high", "low"):
                        requests.update(requests_for(mark, row, iv, bar[field], previous.vix))
    return calculator.price(sorted(requests), opened, close), last


def capped_paths(row, marks, observations, prices, factors, last):
    entry = clock(row["entry_label_et"])
    paths = {iv: [] for iv in factors}
    for stamp, mark in marks.items():
        if stamp < entry or mark.at > last:
            continue
        previous = marks.get(stamp - BAR)
        bar = observations[label(stamp)]["candle"]
        for iv in factors:
            debit = spread_value(prices, mark, row, iv)
            extremes = [
                spread_value(prices, mark, row, iv, bar[field], previous.vix)
                for field in ("high", "low")
            ] if stamp > entry and previous else []
            paths[iv].append((mark.at, stamp, debit, min(extremes, default=None), max(extremes, default=None)))
    actual = [(point[0], point[2]) for point in paths[1]]
    original = [(at_clock(point[0]), point[1]) for point in row["path"] if at_clock(point[0]) <= last]
    if len(actual) != len(original) or any(
        at != prior or not isclose(value, reference, rel_tol=0, abs_tol=1e-10)
        for (at, value), (prior, reference) in zip(actual, original)
    ):
        raise ValueError(f"replayed baseline differs from audited MR001 path: {row['date']} {candidate_key(row)}")
    return paths


def shock_metrics(row, mark, prices, settings, price_config):
    if row["assessment"] != "valued":
        return None
    side = -1 if row["direction"] == "PUT" else 1
    bump = min(settings["risk_shocks_spx_points"])
    debit = row["model_entry_credit_points"]
    multiplier = price_config["contract_multiplier"]
    shocks = {
        str(n): spread_value(prices, mark, row, 1, mark.spot + side * n)
        for n in settings["risk_shocks_spx_points"]
    }
    reverse = spread_value(prices, mark, row, 1, mark.spot - side * bump)
    return {
        "entry_credit_points": debit,
        "adverse_debit_change_dollars": {n: (shock - debit) * multiplier for n, shock in shocks.items()},
        "short_position_gamma_dollars_per_spx_point_squared":
            -(shocks[str(bump)] - 2 * debit + reverse) * multiplier / (bump * bump),
    }


def revised_outcomes(row, paths, rule, config, close, forced):
    deadline_mark = rule["liquidation"]
    if "path" not in row or deadline_mark is None:
        return {}, False
    if not paths or not paths[1] or row["entry_second"] >= deadline_mark:
        return {}, True
    has_liquidation_quote = any(pt[0] == deadline_mark for pt in paths[1])
    result = {}
    for scenario in config["scenarios"]:
        path = paths[scenario["iv_factor"]]
        metrics = evaluate_path(path[0][2], row["width"], path, scenario, config, forced, close,
                                liquidation_mark=deadline_mark)
        credit = metrics.get("entry_credit_points")
        metrics["oracle_status"] = candidate_status(credit, metrics["oracle"], config["quality"])
        metrics["fixed_status"] = {
            policy["id"]: candidate_status(credit, metrics["fixed"].get(policy["id"]), config["quality"])
            for policy in config["policies"]
        }
        result[scenario["id"]] = metrics
    return result, not has_liquidation_quote


def result_for(data, policy):
    if policy == "oracle":
        return data.get("oracle"), data.get("oracle_status", "unassessable")
    return data.get("fixed", {}).get(policy), data.get("fixed_status", {}).get(policy, "unassessable")


def clip_hold(row, event, observations, config, policy, baseline_credit, baseline):
    if event is None or baseline_credit is None:
        return {}
    end = event["exit_second"]
    start = row["entry_second"]
    sign = 1 if row["direction"] == "PUT" else -1
    distances = [
        sign * (point["candle"]["spx"] - row["short_strike"])
        for point in observations.values() if start < point["at"] <= end and point["candle"]
    ]
    path = [(at_clock(point[0]), point[1]) for point in row["path"] if at_clock(point[0]) <= end]
    steps = [b[1] - a[1] for a, b in zip(path, path[1:]) if b[0] - a[0] == BAR]
    multiplier = config["contract_multiplier"]
    reference = next((spec for spec in config["policies"] if spec["id"] == policy), None)
    target = reference["profit_target"] if reference else config["profit_targets"][0]
    target_hit = baseline.get("profit_targets_minutes", {}).get(str(target))
    costs = config["scenarios"][0]
    model_exit = next((debit for at, debit in path if at == end), None)
    fee_only = None
    if model_exit is not None and not event["ambiguous"]:
        extra_slippage = costs["slippage_points"] * 2
        credit = bounded(row["model_entry_credit_points"] - extra_slippage, row["width"])
        debit = model_exit if event["reason"] == "best_observed_mark" and end % BAR == 0 else bounded(
            model_exit + extra_slippage, row["width"])
        fee_only = (credit - debit) * multiplier - costs["round_trip_cost"] * 2
    return {
        "marked_short_strike_breach": any(value <= 0 for value in distances) if distances else None,
        "minimum_signed_short_strike_distance": min(distances, default=None),
        "mae_over_entry_credit": event["mae_dollars"] / (baseline_credit * multiplier),
        "five_minute_debit_changes_dollars": [step * multiplier for step in steps],
        "stop_overshoot_dollars": max(0, -event["gross_pnl_dollars"] - baseline_credit * multiplier
                                    * reference["stop_loss"]) if reference and event["reason"] == "stop_loss" else None,
        "profit_target_reached": target_hit is not None and target_hit <= event["hold_minutes"],
        "target_fraction": target,
        "net_pnl_dollars_double_cost_at_same_exit": fee_only,
    }


def daily_replay(profile, candidates, calculator, settings, cfg):
    opened = clock(cfg["session_open"])
    close = clock(profile["data"]["session_close_et"])
    forced = clock(profile["daily"]["forced_liquidation_nominal_et"])
    observations = profile["observations"]
    marks = make_marks(observations, close)
    rules = regimes(settings, cfg["indicator_capture_delay_seconds"], close)
    prices, last = quote_batch(candidates, marks, observations, settings, cfg, rules, calculator, opened, close)
    factors = sorted({scenario["iv_factor"] for scenario in cfg["scenarios"]})
    policies = ["oracle", *(policy["id"] for policy in cfg["policies"])]
    source = profile["candidate_path"]
    rows = []
    prefix_verified = 0
    for row in candidates:
        stamp = row["entry_second"]
        available = "path" in row
        paths = capped_paths(row, marks, observations, prices, factors, last) if available and stamp < last else None
        prefix_verified += paths is not None
        shock = shock_metrics(row, marks[clock(row["entry_label_et"])], prices, settings, cfg) if available else None
        c = {key: row.get(key) for key in ("date", "entry_et", "entry_second", "entry_label_et", "direction", "spread_id",
                                          "width", "short_strike", "long_strike", "entry_spx", "distance_to_short_points")}
        c.update({"candidate_ref": f"{source}#{row['entry_et']}/{row['direction']}/{row['spread_id']}",
                  "seconds_to_expiration": close - stamp, "shock": shock, "cases": {}})
        # Cases C and D have the same liquidation clock. They differ only by entry admission.
        caps = {
            stop: revised_outcomes(row, paths, rule, cfg, close, forced)
            for stop, rule in {rule["liquidation"]: rule for rule in rules.values() if rule["deadline"]
                               and stamp < rule["entry_before"]}.items()
        }
        reference = {}
        for case, rule in rules.items():
            if stamp >= rule["entry_before"]:
                continue
            scenarios, missing_liquidation = caps[rule["liquidation"]] if rule["deadline"] else (row["scenarios"], False)
            baseline = scenarios.get("baseline", {})
            conservative = scenarios.get("conservative", {})
            events = {}
            for policy in policies:
                if not rule["deadline"] and policy in reference:
                    events[policy] = reference[policy]
                    continue
                event, status = result_for(baseline, policy)
                stressed, stressed_status = result_for(conservative, policy)
                states = {scenario["id"]: result_for(scenarios.get(scenario["id"], {}), policy)[1]
                          for scenario in cfg["scenarios"]}
                shock_event = {scenario["id"]: result_for(scenarios.get(scenario["id"], {}), policy)[0]
                               for scenario in cfg["scenarios"]}
                credit = baseline.get("entry_credit_points")
                metrics = clip_hold(row, event, observations, cfg, policy, credit, baseline) if available else {}
                missing = bool(rule["deadline"] and policy != "oracle" and event is None
                               and missing_liquidation and baseline.get("entry_credit_points") is not None)
                data = {
                    "status": status, "paired_assessable": status != "unassessable" and stressed_status != "unassessable",
                    "robust": status == stressed_status == "favorable", "baseline": event, "conservative": stressed,
                    "scenario_status": states, "scenario_model_pnl_dollars":
                        {name: result["net_pnl_dollars"] if result else None for name, result in shock_event.items()},
                    "baseline_entry_credit_points": credit, "missing_liquidation": missing, "holding_metrics": metrics,
                }
                events[policy] = data
                if not rule["deadline"]:
                    reference[policy] = data
            c["cases"][case] = events
        rows.append(c)
    return rows, {"reconstructed_baseline_prefixes": prefix_verified,
                  "java_unique_requests": len(prices),
                  "latest_scheduled_marks": {name: label(rule["liquidation"]) if rule["liquidation"] else None
                                             for name, rule in rules.items()}}
