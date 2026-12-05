"""Causal Opening Range states and separately calculated SPX outcomes."""

from collections import Counter
from math import isfinite

from feature_analysis.features import bp, completed, or_features, ratio
from market_context.features import point
from phase1.data import BAR, clock
from underlying_risk.market import CORE, END, HORIZON_KEYS, START, forward_paths, scheduled_deadline, segment

OR_MARKS = tuple(range(clock("09:35"), START + BAR, BAR))
SIDES = ("U", "L")
SIGN = {"U": 1, "L": -1}
EDGES = {"U": "high", "L": "low"}
RISK_POINTS = (5, 10, 15, 20, 30)


def opening_range(grid):
    observed = {t: grid[t] for t in OR_MARKS if grid.get(t, {}).get("candle")}
    known = max((row["at"] for row in observed.values()), default=None)
    if len(observed) < len(OR_MARKS):
        return None, sorted(set(OR_MARKS) - observed.keys())
    _, opening = or_features(observed, known)
    return opening | {"midpoint": (opening["high"] + opening["low"]) / 2, "available_at": known}, []


def region(close, opening):
    if close > opening["high"]:
        return "U"
    if close < opening["low"]:
        return "L"
    return "inside"


def interacts(bar, level):
    return bar["low"] <= level * 1.0005 and bar["high"] >= level * .9995


def elapsed_age(stamp, start):
    return min(3, (stamp - start) // BAR)


def distances(spot, opening):
    return {name: {"points": spot - opening[name], "bp": bp(spot, opening[name]),
                   "range_fraction": ratio(spot - opening[name], opening["width"])}
            for name in ("high", "low", "midpoint")}


def valid_candle(row, nominal):
    bar = row.get("candle")
    if not bar:
        return
    if not isinstance(row["at"], int) or row["at"] < nominal:
        raise ValueError(f"invalid available-at for completed candle {nominal}")
    values = [bar[k] for k in ("open", "high", "low", "spx")]
    if not all(isinstance(x, (int, float)) and isfinite(x) and x > 0 for x in values):
        raise ValueError(f"invalid SPX OHLC at {nominal}")
    if not bar["low"] <= min(bar["open"], bar["spx"]) <= max(bar["open"], bar["spx"]) <= bar["high"]:
        raise ValueError(f"inconsistent SPX OHLC at {nominal}")


def session(day, grid, gamma):
    opening, missing = opening_range(grid)
    features, episodes, paths = [], [], []
    seen = Counter()
    gap = False
    last_region = last_close = current = None
    last_high = last_low = None
    recent = []
    slots = sorted(grid.items())
    primary = [(t, raw) for t, raw in slots if START <= raw["at"] < END]
    if [t for t, _ in primary] != list(range(START, END, BAR)):
        raise ValueError(f"unexpected MR013 primary clock on {day}")
    if any(right[1]["at"] <= left[1]["at"] for left, right in zip(slots, slots[1:])):
        raise ValueError(f"out-of-order available-at clock on {day}")
    for t, raw in slots:
        valid_candle(raw, t)
    scheduled, deadline = scheduled_deadline(grid)
    for t, raw in slots:
        at = raw["at"]
        if at >= END:
            break
        bar = raw.get("candle")
        if bar:
            last_high = max(last_high, bar["high"]) if last_high is not None else bar["high"]
            last_low = min(last_low, bar["low"]) if last_low is not None else bar["low"]
        if at < START:
            continue
        row = point(grid, t, raw, gamma, day)
        available_opening = opening if opening and opening["available_at"] <= at else None
        row.update(segment=segment(at), core=at < CORE, opening_complete=bool(available_opening),
                   opening=None, region=None, events={},
                   session_high_so_far=last_high, session_low_so_far=last_low)
        market = row["market"]
        market["close_minus_vwap_points"] = bar["spx"] - bar["vwap"] if bar and bar["vwap"] is not None else None
        for lag in (5, 10, 15, 30):
            history = completed(grid, t, lag // 5 + 1, at)
            market[f"return_{lag}m_points"] = bar["spx"] - history[0]["spx"] if history else None
            if lag in (15, 30):
                market[f"range_{lag}m_points"] = (max(h["high"] for h in history[1:]) -
                                                  min(h["low"] for h in history[1:])) if history else None
        spot = market["spx"]
        row["session_high_gap_bp"] = bp(last_high, spot) if spot else None
        row["session_low_gap_bp"] = bp(last_low, spot) if spot else None
        if opening and opening["available_at"] <= at:
            row["opening"] = opening
            row["seconds_since_opening"] = at - opening["available_at"]
            if bar:
                row["region"] = region(bar["spx"], opening)
                row["distances"] = distances(bar["spx"], opening)
        state = row["region"]
        if t == START:
            last_region = state
        elif opening and state is None:
            gap = True
            if current is not None:
                current.update(termination="missing", end_at=at)
            current = None
            recent.clear()
            last_region = None
        elif state is not None:
            previous = current
            edge_event = {s: {} for s in SIDES}
            recent.append((bar, state))
            recent = recent[-3:]
            for s in SIDES:
                level = opening[EDGES[s]]
                direction = SIGN[s]
                trigger = edge_event[s]
                wick = bar["low" if s == "U" else "high"]
                extreme = bar["high" if s == "U" else "low"]
                trigger.update(penetration=direction * (extreme - level) > 0,
                               interaction=interacts(bar, level), breakout=False, failure=False,
                               accepted=False, repeat_test=False)
                if previous is not None and previous["side"] == s:
                    age = elapsed_age(t, previous["nominal"])
                    trigger.update(prior_episode_start=previous["entry"], age=age)
                    if previous["known_origin"]:
                        approaching = direction * (wick - last_close) < 0
                        trigger.update(approach_after_breakout=approaching,
                                       failure=state == "inside", accepted=state == s and age == 1,
                                       retest=("outside" if state == s else "inside")
                                       if approaching and trigger["interaction"] and state in (s, "inside") else None)
                if len(recent) == 3 and all(zone == "inside" for _, zone in recent):
                    count = sum(interacts(c, level) for c, _ in recent)
                    trigger.update(tests_in_three=count, repeat_test=trigger["interaction"] and count >= 2,
                                   close_away=direction * (bar["spx"] - last_close) < 0)
            if state != last_region:
                if current is not None:
                    current.update(termination="inside" if state == "inside" else "opposite", end_at=at)
                    current = None
                if state in SIDES:
                    seen[state] += 1
                    kind = "left_censored" if last_region is None else "opposite" if last_region in SIDES else (
                        "first" if seen[state] == 1 and not gap else "subsequent" if seen[state] > 1 else "first_after_gap"
                    )
                    known = last_region is not None
                    current = {"day": day, "side": state, "entry": at, "nominal": t, "ordinal": seen[state],
                               "kind": kind, "known_origin": known, "termination": "noon", "end_at": END,
                               "clocks": {}}
                    episodes.append(current)
                    edge_event[state].update(breakout=known, breakout_kind=kind,
                                             first=known and seen[state] == 1 and not gap)
            for s, trigger in edge_event.items():
                owner = previous if previous and previous["side"] == s else current if current and current["side"] == s else None
                if owner is not None:
                    for name in ("accepted", "retest", "failure"):
                        if trigger.get(name):
                            owner["clocks"].setdefault(name, []).append(at)
            row["events"] = edge_event
            row["episode"] = {"side": current["side"], "start": current["entry"], "ordinal": current["ordinal"],
                              "outside_streak": (t - current["nominal"]) // BAR + 1,
                              "known_origin": current["known_origin"]} if current else None
            last_region = state
        last_close = bar["spx"] if bar else None
        features.append(row)
        if bar:
            future = forward_paths(grid, t, deadline)
            paths.append({"day": day, "entry": at,
                          "paths": {h: outcome(p, grid, t, h, opening if row["opening"] else None)
                                    for h, p in future.items() if p is not None}})
        else:
            paths.append({"day": day, "entry": at, "paths": {}})
    return {"day": day, "opening": opening, "missing_opening": missing, "features": features,
            "episodes": episodes, "scheduled_deadline_nominal": scheduled, "observed_deadline_nominal": deadline,
            "paths": paths}


def outcome(path, grid, nominal, horizon, opening):
    terminal = (next(t for t, row in grid.items() if row["at"] == path["endpoint"])
                if horizon == "deadline" else nominal + int(horizon) * 60)
    candles = [grid[t]["candle"] for t in range(nominal + BAR, terminal + BAR, BAR)]
    spot = path["spot"]
    up = max(0, path["high"] - spot)
    down = max(0, spot - path["low"])
    result = path | {"end_spot": candles[-1]["spx"], "up_points": up, "down_points": down,
                     "up_bp": up / spot * 10000, "down_bp": down / spot * 10000,
                     "range_points": path["high"] - path["low"],
                     "range_bp": (path["high"] - path["low"]) / spot * 10000,
                     "duration": (grid[terminal]["at"] - grid[nominal]["at"]) / 60,
                     "end_at": grid[terminal]["at"],
                     "by_side": {}}
    if opening:
        closes = [region(c["spx"], opening) for c in candles]
        result.update(inside_close="inside" in closes,
                      inside_touch=any(c["low"] <= opening["high"] and c["high"] >= opening["low"] for c in candles))
        for s in SIDES:
            d = SIGN[s]
            opposite = "L" if s == "U" else "U"
            level = opening[EDGES[s]]
            away = max(0, (path["high"] if s == "U" else path["low"]) * d - level * d)
            toward = d * ((path["low"] if s == "U" else path["high"]) - opening["midpoint"]) <= 0
            tape = [region(spot, opening), *closes]
            result["by_side"][s] = {"outward_return_bp": d * path["close_return_bp"],
                                    "penetration_points": away, "penetration_bp": away / level * 10000,
                                    "midpoint_touched": toward,
                                    "midpoint_progress_points": d * (spot - candles[-1]["spx"]),
                                    "opposite_intrabar": path["low"] < opening["low"] if s == "U" else path["high"] > opening["high"],
                                    "opposite_close": opposite in closes,
                                    "repeat_breakout": any(b == s and a != s for a, b in zip(tape, tape[1:])),
                                    "outward_adverse_bp": result["down_bp" if s == "U" else "up_bp"],
                                    "outward_favorable_bp": result["up_bp" if s == "U" else "down_bp"],
                                    "outward_adverse_exceeds": {str(k): (down if s == "U" else up) > k for k in RISK_POINTS},
                                    "inward_adverse_exceeds": {str(k): (up if s == "U" else down) > k for k in RISK_POINTS}}
    return result
