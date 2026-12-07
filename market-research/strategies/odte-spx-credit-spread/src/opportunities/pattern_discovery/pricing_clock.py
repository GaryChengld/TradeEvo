"""Replay frozen spreads with exact-lag VIX on unchanged valuation clocks."""

from collections import Counter, defaultdict
from math import isclose

from morning.zones import compatible_groups
from phase1.data import BAR, clock, label
from phase1.pricing import bounded, strikes
from phase1.scan import Mark, candidate_status, evaluate_path, leg_prices
from post_open.source import DEADLINE, EXTENDED, PRIMARY, START
from morning.replay import liquidation_time

DELAYS = (0, 5, 10, 15)
HORIZONS = (5, 10, 15, 30, 60)
PRICING_CASES = ("baseline", "conservative")
OUTPUT_FIELDS = ("net_pnl_dollars", "mae_dollars", "return_on_risk", "reason", "exit_second", "hold_minutes")


def market_grid(observations):
    return {clock(t): row for t, row in observations.items()}


def delayed_marks(grid, delay, capture_seconds, last):
    reasons = Counter()
    marks = {}
    for stamp, row in sorted(grid.items()):
        if row["at"] > last:
            continue
        source_stamp = stamp - delay * 60
        source = grid.get(source_stamp, {})
        if not row["candle"]:
            reasons["missing_candle"] += 1
        elif source.get("vix") is None:
            reasons[source.get("vix_status", "no_source_slot")] += 1
        elif source_stamp + delay * 60 + capture_seconds > row["at"]:
            reasons["not_yet_released"] += 1
        else:
            marks[stamp] = Mark(row["at"], row["candle"]["spx"], source["vix"], stamp)
            reasons["available"] += 1
    return marks, dict(reasons)


def priced_row(row, grid, spreads, config):
    candle = grid[clock(row["entry_et"][:5])]["candle"]
    if not candle:
        return row
    spec = spreads[row["spread_id"]]
    short, long = strikes(candle["spx"], row["direction"], spec["distance"], spec["width"], config["strike_step"])
    if row["short_strike"] is not None and (short, long, candle["spx"]) != (
            row["short_strike"], row["long_strike"], row["entry_spx"]):
        raise ValueError(f"strike rules disagree with the frozen parent: {row['candidate_ref']}")
    return {**row, "short_strike": short, "long_strike": long, "entry_spx": candle["spx"]}


def pair_requests(mark, row, spot=None, vix=None):
    return (mark.request(row[key], row["direction"], 1.0, spot, vix) for key in ("short_strike", "long_strike"))


def batch_requests(rows, grid, marks_by_delay):
    requests = set()
    for delay, marks in marks_by_delay.items():
        earliest = {}
        for row in rows:
            stamp = clock(row["entry_et"][:5])
            if stamp not in marks or row["short_strike"] is None:
                continue
            mark = marks[stamp]
            key = (row["direction"], row["short_strike"], row["long_strike"])
            if key not in earliest or stamp < earliest[key][0]:
                earliest[key] = stamp, row
            if delay == 0:
                for horizon in (15, 30, 60):
                    end = marks.get(stamp + horizon * 60)
                    if end:
                        requests.update(pair_requests(end, row, mark.spot, mark.vix))
                        requests.update(pair_requests(end, row, end.spot, mark.vix))
        for earliest_stamp, row in earliest.values():
            for stamp, mark in marks.items():
                if stamp < earliest_stamp:
                    continue
                requests.update(pair_requests(mark, row))
                previous = marks.get(stamp - BAR)
                if stamp > earliest_stamp and previous:
                    for extreme in ("high", "low"):
                        requests.update(pair_requests(mark, row, grid[stamp]["candle"][extreme], previous.vix))
    return sorted(requests)


def value(mark, row, prices, spot=None, vix=None):
    a, b = leg_prices(prices, mark, row["short_strike"], row["long_strike"], row["direction"], 1.0, spot, vix)
    return bounded(a - b, row["width"])


def path_for(row, grid, marks, prices, entry, *, interval_available=None):
    path = []
    for stamp, mark in marks.items():
        if stamp < entry:
            continue
        before = marks.get(stamp - BAR)
        range_values = [value(mark, row, prices, grid[stamp]["candle"][k], before.vix)
                        for k in ("high", "low")] if stamp > entry and before and (interval_available is None or interval_available(stamp)) else []
        path.append((mark.at, stamp, value(mark, row, prices), min(range_values, default=None),
                     max(range_values, default=None)))
    return path


def compact_event(data, cfg, policy):
    event = data.get("fixed", {}).get(policy)
    credit = data.get("entry_credit_points")
    status = candidate_status(credit, event, cfg["quality"])
    return {"status": status, "credit_points": credit,
            "event": {field: event[field] for field in OUTPUT_FIELDS} if event is not None else None}


def check_original(actual, expected):
    for name in PRICING_CASES:
        now = actual[name]
        if now["status"] != expected["scenario_status"][name]:
            raise ValueError(f"zero-delay status failed to reproduce parent: {now['status']} vs {expected['scenario_status'][name]}")
        old_event = expected[name]
        if (now["event"] is None) != (old_event is None):
            raise ValueError("zero-delay event existence changed")
        if old_event:
            for key, result in now["event"].items():
                old = old_event[key]
                if (isinstance(result, float) and not isclose(result, old, rel_tol=0, abs_tol=1e-10)
                        or not isinstance(result, float) and result != old):
                    raise ValueError(f"zero-delay {key} changed: {result} vs {old}")
    credit = actual["baseline"]["credit_points"]
    prior = expected["baseline_entry_credit_points"]
    if (credit is None) != (prior is None) or (credit is not None and not isclose(credit, prior, abs_tol=1e-10)):
        raise ValueError("zero-delay credit changed")


def common_horizons(path, row, cfg, marks, prices):
    if not path:
        return {}
    start, nominal, initial, _, _ = path[0]
    by_stamp = {point[1]: point[2] for point in path}
    baseline = next(case for case in cfg["scenarios"] if case["id"] == "baseline")
    cost = baseline["slippage_points"]
    width = row["width"]
    base_credit = bounded(initial - cost, width)
    mult = cfg["contract_multiplier"]
    result = {}
    for h in HORIZONS:
        stamps = range(nominal + BAR, nominal + h * 60 + 1, BAR)
        if not all(stamp in by_stamp for stamp in stamps):
            continue
        end_mark = marks[nominal + h * 60]
        metrics = {"marked_mae_dollars": max(0.0, max(bounded(by_stamp[k] + cost, width) - base_credit
                                                     for k in stamps) * mult)}
        if h in (15, 30, 60):
            initial_mark = marks[nominal]
            flat = value(end_mark, row, prices, initial_mark.spot, initial_mark.vix)
            actual = value(end_mark, row, prices, end_mark.spot, initial_mark.vix)
            metrics.update(constant_spot_and_iv_carry_dollars=(initial - flat) * mult,
                           incremental_spot_dollars=(flat - actual) * mult)
        result[str(h)] = metrics
    return result


def qualify(baseline, stress):
    if baseline == "unassessable":
        return "unassessable"
    if baseline != "favorable":
        return "unfavorable"
    return {"favorable": "robust", "unfavorable": "baseline_only_failure",
            "unassessable": "baseline_only_uncertain"}[stress]


def add_zones(rows):
    zones = []
    for delay in map(str, DELAYS):
        for scope, stop in (("primary", PRIMARY), ("extended", EXTENDED)):
            groups = defaultdict(list)
            for row in rows:
                if row["entry_second"] < stop and row["clocks"][delay]["class"] in {"robust", "stable_robust", "isolated_robust"}:
                    groups[row["side"]].append({"entry": row["entry_second"], "spread": row["spread"],
                                                "policy": row["policy"], "row": row})
            for side, group in sorted(groups.items()):
                for entries in compatible_groups(group):
                    times = sorted({item["entry"] for item in entries})
                    stable = len(times) > 1
                    ids = []
                    for item in entries:
                        row = item["row"]
                        ids.append(row["candidate_id"])
                        if (scope == "primary") == (row["entry_second"] < PRIMARY):
                            row["clocks"][delay]["class"] = "stable_robust" if stable else "isolated_robust"
                    zones.append({"clock": delay, "scope": scope, "side": side, "date": entries[0]["row"]["date"],
                                  "stable": stable, "start": times[0], "end": times[-1], "size": len(times),
                                  "candidate_ids": ids})
    return zones


def replay(profile, source_rows, calc, cfg):
    grid = market_grid(profile["observations"])
    close = clock(profile["data"]["session_close_et"])
    forced = clock(profile["daily"]["forced_liquidation_nominal_et"])
    last = liquidation_time(DEADLINE, cfg["indicator_capture_delay_seconds"])
    spreads = {row["id"]: row for row in cfg["spreads"]}
    rows = [priced_row(row, grid, spreads, cfg) for row in source_rows if START <= row["entry_second"] < EXTENDED]
    by_delay, missing = {}, {}
    for delay in DELAYS:
        by_delay[delay], missing[str(delay)] = delayed_marks(grid, delay, cfg["indicator_capture_delay_seconds"], last)
    requests = batch_requests(rows, grid, by_delay)
    prices = calc.price(requests, clock(cfg["session_open"]), close)
    metrics = {}
    cases = {case["id"]: case for case in cfg["scenarios"] if case["id"] in PRICING_CASES}
    if any(case["iv_factor"] != 1 for case in cases.values()) or set(cases) != set(PRICING_CASES):
        raise ValueError("unexpected fixed pricing cases")
    for source in rows:
        entry = clock(source["entry_et"][:5])
        scenarios = {}
        for delay, marks in by_delay.items():
            path = path_for(source, grid, marks, prices, entry) if entry in marks and source["short_strike"] else []
            scenarios[delay] = {
                name: evaluate_path(path[0][2], source["width"], path, rules, cfg, forced, close,
                                    liquidation_mark=last) if path else {}
                for name, rules in cases.items()
            }
            if delay == 0:
                fixed_horizons = common_horizons(path, source, cfg, marks, prices)
        for policy, expected in source["events"].items():
            cell = {"candidate_id": source["candidate_ref"] + "/" + policy,
                    "feature_id": source["date"] + "/" + source["entry_et"], "date": source["date"],
                    "side": source["direction"], "spread": source["spread_id"], "policy": policy,
                    "entry_second": source["entry_second"], "spot": source["entry_spx"], "width": source["width"],
                    "short": source["short_strike"], "long": source["long_strike"],
                    "distance": abs(source["entry_spx"] - source["short_strike"]) if source["short_strike"] else None,
                    "expiry_minutes": (close - source["entry_second"]) / 60,
                    "requested_distance": spreads[source["spread_id"]]["distance"], "horizons": fixed_horizons,
                    "clocks": {}}
            for delay, result in scenarios.items():
                out = {name: compact_event(result[name], cfg, policy) for name in cases}
                if delay == 0:
                    check_original(out, expected)
                mark = by_delay[delay].get(entry)
                cell["clocks"][str(delay)] = {**out, "vix": mark.vix if mark else None,
                    "class": qualify(out["baseline"]["status"], out["conservative"]["status"])}
            metrics[cell["candidate_id"]] = cell
    result = list(metrics.values())
    zones = add_zones(result)
    return result, zones, {"pricing_requests": len(requests), "valuation_marks": missing, "deadline_mark": label(last)}
