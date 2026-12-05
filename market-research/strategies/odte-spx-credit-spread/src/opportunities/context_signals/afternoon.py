"""Reuse archived position risk and recover only missing post-13:00 path metrics."""

from collections import Counter
from math import isclose

from pattern_discovery.pricing_clock import delayed_marks, pair_requests, path_for
from phase1.data import BAR, clock
from realistic_exit.book_report import afternoon
from realistic_exit.policy import Policy, prepare
from realistic_exit.valuation import compact_risk, penetration
from .market import DEADLINE
from .replay import POLICY, SIDE, trade_key

WALLS = tuple(map(clock, ("12:00", "13:00", "14:00")))
D = Policy("D", POLICY, .70, 1., None, "15:00", True)


def observable_risk(trade, grid, close, config):
    outcome = trade["outcome"]
    end = outcome["exit_second"] if outcome else min(close, DEADLINE)
    at, short = trade["entry"], trade["short"]
    proxy = D.proxy(close, config["indicator_capture_delay_seconds"])
    open_at = {str(wall): at < wall <= end for wall in WALLS}
    return {"open_at": open_at, "liquidation_proxy": proxy,
            "proxy_exit": bool(outcome and outcome["reason"] == "deadline_liquidation"),
            "unresolved_cutoff": outcome is None,
            "stop_after_13": bool(outcome and outcome["reason"] == "stop_loss" and end > WALLS[1]),
            "stop_after_14": bool(outcome and outcome["reason"] == "stop_loss" and end > WALLS[2]),
            "incremental_after_13": None, "added_mae_after_13": None, "checkpoint_adverse_after_13": None,
            "stop_overshoot_dollars": max(0.0, (outcome["debit_points"] - 2 * trade["credit_points"])
                                                         * config["contract_multiplier"])
            if outcome and outcome["reason"] == "stop_loss" else None,
            "strike": penetration(grid, at, min(end, proxy), SIDE, short),
            "afternoon_strike": penetration(grid, at, min(end, proxy), SIDE, short, after=WALLS[1])
            if open_at[str(WALLS[1])] else None}


def missing_risk(data, trades, cfg, cases, calc_factory):
    grid = {r["nominal"]: r for r in data["observations"]}
    close = data["session_close"]
    pending = [r for r in trades if r["risk"] is None]
    unique = {trade_key(t): t for t in pending}
    needed = [t for t in unique.values() if t["resolved"] and t["outcome"]["exit_second"] > WALLS[1]]
    requests, paths, cache = set(), {}, {}
    marks, _ = delayed_marks(grid, 0, cfg["indicator_capture_delay_seconds"],
                             D.proxy(close, cfg["indicator_capture_delay_seconds"]))
    for trade in needed:
        start = trade["entry"] // BAR * BAR
        end = trade["outcome"]["exit_second"]
        strikes = {"direction": SIDE, "short_strike": trade["short"], "long_strike": trade["long"],
                   "width": trade["spread_width"]}
        segment = {s: mark for s, mark in marks.items() if s >= start and mark.at <= end}
        for stamp, mark in segment.items():
            requests.update(pair_requests(mark, strikes))
            before = segment.get(stamp - BAR)
            if before:
                for extreme in ("high", "low"):
                    requests.update(pair_requests(mark, strikes, grid[stamp]["candle"][extreme], before.vix))
        paths[trade_key(trade)] = start, strikes, segment
    if requests:
        prices = calc_factory().price(sorted(requests), clock(cfg["session_open"]), close)
        for t in needed:
            key = trade_key(t)
            start, strikes, segment = paths[key]
            path = path_for(strikes, grid, segment, prices, start)
            scenario = cases[t["pricing"]]
            credit, _ = prepare(path, scenario, t["spread_width"],
                                cfg["quality"]["maximum_observation_gap_minutes"] * 60, cfg["contract_multiplier"])
            if credit is None or not isclose(credit, t["credit_points"], rel_tol=0, abs_tol=1e-10):
                raise ValueError("recovered afternoon pricing differs at entry")
            cache[key] = compact_risk(t, {"side": SIDE}, path, scenario, grid, D, close, cfg)
    for t in pending:
        key = trade_key(t)
        if key in cache:
            t["risk"] = cache[key]
            t["risk_source"] = "repriced_path"
        else:
            t["risk"] = observable_risk(t, grid, close, cfg)
    return len(requests), len(cache)


def summarize(rows):
    result = afternoon(rows)
    for hour, mark in zip((12, 13, 14), WALLS, strict=True):
        result[f"unresolved_open_at_{hour}"] = sum(
            not row["resolved"] and row["risk"]["open_at"][str(mark)] for row in rows)
    result["risk_sources"] = dict(Counter(r["risk_source"] for r in rows))
    return result
