"""Reprice the existing paths and isolate fixed-mark and dynamic policy estimands."""

from collections import defaultdict
from itertools import product
from math import isclose

from pattern_discovery.pricing_clock import batch_requests, compact_event, delayed_marks, market_grid, path_for
from phase1.data import clock
from phase1.pricing import bounded
from phase1.scan import evaluate_path
from morning.replay import liquidation_time
from signal_experiments.engine import book_inputs, orders, simulate

COMPONENTS = ("baseline", "entry_only", "exit_only", "cost_only", "slippage_only", "combined")


def scenarios(config):
    cases = {r["id"]: r for r in config["scenarios"]}
    base, stress = cases["baseline"], cases["conservative"]
    axes = {"entry_only": "entry_factor", "exit_only": "exit_factor",
            "cost_only": "round_trip_cost", "slippage_only": "slippage_points"}
    if base["iv_factor"] != stress["iv_factor"] or base["iv_factor"] != 1:
        raise ValueError("expected same inherited IV factor in all decompositions")
    return {"baseline": base, **{label: {**base, field: stress[field]} for label, field in axes.items()},
            "combined": stress}


def fixed_mark(path, exit_time, width, scenario, multiplier):
    """Net of fees and two-sided slippage on an unchanged observed entry and exit."""
    if not path:
        return None
    raw_exit = next((r[2] for r in path[1:] if r[0] == exit_time), None)
    if raw_exit is None:
        return None
    slip = scenario["slippage_points"]
    c = bounded(path[0][2] * scenario["entry_factor"] - slip, width)
    x = bounded(raw_exit * scenario["exit_factor"] + slip, width)
    if not 0 < c < width:
        return None
    return {"adjusted_credit": c, "adjusted_debit": x,
            "net_pnl_dollars": (c - x) * multiplier - scenario["round_trip_cost"]}


def path_index(profile, rows, config, pricer):
    grid = market_grid(profile["observations"])
    opened = clock(config["session_open"])
    close = clock(profile["data"]["session_close_et"])
    forced = clock(profile["daily"]["forced_liquidation_nominal_et"])
    last = liquidation_time(clock("13:00"), config["indicator_capture_delay_seconds"])
    # Named clocks use the shared path requests without MR004's integer-zero carry probes.
    marks = {d: delayed_marks(grid, int(d), config["indicator_capture_delay_seconds"], last)[0]
             for d in ("0", "15")}
    candidates = {(r["entry_second"], r["side"], r["spread"]): r for r in rows if r["short"] is not None}
    inputs = {key: {"direction": row["side"], "short_strike": row["short"], "long_strike": row["long"],
                    "width": row["width"], "entry_et": row["feature_id"].split("/")[-1]}
              for key, row in candidates.items()}
    price = pricer.price(batch_requests(inputs.values(), grid, marks), opened, close)
    output = {}
    for (at, side, spread), order in inputs.items():
        nominal = at // 300 * 300
        for delay, data in marks.items():
            if nominal in data:
                output[at, side, spread, delay] = path_for(order, grid, data, price, nominal)
    return output, close, forced, last, len(price)


def dynamic_rows(rows, paths, config, close, forced, last, cases):
    valuations = {}
    by_book = defaultdict(dict)
    for row in rows:
        tags = row["entry_second"], row["side"], row["spread"]
        for time in ("0", "15"):
            reference = row["clocks"][time]
            path = paths.get((*tags, time))
            for label, price in cases.items():
                lookup = (*tags, time, label)
                if lookup not in valuations:
                    valuations[lookup] = (evaluate_path(path[0][2], row["width"], path, price, config,
                                                        forced, close, liquidation_mark=last) if path else {})
                data = valuations[lookup]
                outcome = compact_event(data, config, row["policy"])
                event = data.get("fixed", {}).get(row["policy"])
                if event is not None:
                    outcome["event"].update(debit_points=event["debit_points"],
                                            gross_pnl_dollars=event["gross_pnl_dollars"])
                if label in ("baseline", "combined"):
                    case = "baseline" if label == "baseline" else "conservative"
                    before = reference[case]
                    current_credit = outcome["credit_points"]
                    old_credit = before["credit_points"]
                    if ((current_credit is None) != (old_credit is None)
                            or current_credit is not None and not isclose(current_credit, old_credit, abs_tol=1e-10)):
                        raise ValueError(f"endpoint credit differs {row['candidate_id']}")
                    if before["status"] != outcome["status"] or (before["event"] is None) != (event is None):
                        raise ValueError(f"endpoint assessability differs {row['candidate_id']}")
                    if before["event"]:
                        for name, value in before["event"].items():
                            actual = outcome["event"][name]
                            if not (isclose(value, actual, rel_tol=0, abs_tol=1e-10)
                                    if isinstance(value, float) else value == actual):
                                raise ValueError(f"endpoint event differs {row['candidate_id']}/{name}/{time}/{label}")
                key = row["side"], row["spread"], row["policy"], time, label
                by_book[key][tags[0]] = {**row, "clocks": {time: {"vix": reference["vix"], label: outcome}}}
    return by_book


def diagnose_day(date, profile, rows, features, config, pricing, calculator, original):
    cases = scenarios(pricing)
    paths, close, forced, last, requests = path_index(profile, rows, pricing, calculator)
    dynamics = dynamic_rows(rows, paths, pricing, close, forced, last, cases)
    start, end, deadline = map(clock, ("10:00", "12:00", "13:00"))
    ticks = sorted(features)
    complete = [r["at"] for r in profile["observations"].values() if start <= r["at"] < deadline]
    state = {at: row["pattern"] for at, row in features.items()}
    mult = pricing["contract_multiplier"]
    books, trades, fixed = [], [], []
    for name, side, target, delay, persistence in config["variants"]:
        alerts = orders(ticks, state, target, delay, persistence, episode=True, end=end)
        for spread, policy, time, label in product(config["spreads"], config["policies"], config["clocks"], cases):
            quote, tape = book_inputs(dynamics[side, spread, policy, time, label], time, label, start, end, deadline)
            for cap in config["caps"]:
                meta = {"day": date, "variant": name, "side": side, "spread": spread, "policy": policy,
                        "clock": time, "cap": cap, "component": label}
                attempts, book = simulate(alerts, quote, tape, complete, cap, cases[label]["round_trip_cost"],
                                            start=start, end=end, deadline=deadline, multiplier=mult)
                assessed = sum(t["outcome"]["net_pnl_dollars"] for t in book if t["resolved"])
                books.append({**meta, "admissions": len(book), "assessed_pnl": assessed,
                              "unresolved": sum(not t["resolved"] for t in book)})
                for t in book:
                    trades.append({**meta, **t})
                if label in ("baseline", "combined"):
                    archived = original[name, spread, policy, time, cap,
                                        "baseline" if label == "baseline" else "conservative"]
                    identity = lambda t: (t["candidate_id"], t["origin"], t["entry"], t["resolved"])
                    if list(map(identity, archived)) != list(map(identity, book)):
                        raise ValueError(f"endpoint chronology changed {date}/{meta}")
                if label == "baseline":
                    for trade in book:
                        if not trade["resolved"]:
                            continue
                        event = trade["outcome"]
                        path = paths[trade["entry"], side, spread, time]
                        equivalents = {n: fixed_mark(path, event["exit_second"], trade["spread_width"], s, mult)
                                       for n, s in cases.items()}
                        if not isclose(equivalents["baseline"]["net_pnl_dollars"], event["net_pnl_dollars"],
                                       rel_tol=0, abs_tol=1e-10):
                            raise ValueError("fixed baseline mark does not reproduce archived exit")
                        fixed.append({**meta, "entry": trade["entry"], "candidate_id": trade["candidate_id"],
                                      "exit": event["exit_second"], "reason": event["reason"],
                                      "hold_minutes": event["hold_minutes"], "components": equivalents})
    curves = [{"day": date, "entry": t, "side": side, "marks": [[p[0], p[2]] for p in path]}
              for (t, side, spread, time), path in paths.items() if spread == "d10w10" and time == "0"]
    return books, trades, fixed, curves, requests
