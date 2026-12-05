"""Causal completed-bar structure, ordered sequences, and separate forward outcomes."""

from math import copysign
from statistics import mean

from feature_analysis.features import bp, early_bars, features_at, region
from pattern_discovery.market import entry_features, exact_candles, side_of
from phase1.data import BAR, clock

OFFSETS = (0, 5, 10, 15, 20, 30, 45)
HORIZONS = (5, 10, 15, 30, 60)
SEQUENCES = ("pullback", "extension_stabilizes", "consolidation_break", "repeated_tests",
             "break_return", "vwap_rejection", "pause_continuation", "momentum_loss")
OPEN_END = clock("10:00")
FIRST = clock("09:35")


def observations(grid, lo, hi, now):
    for t in range(lo, hi + 1, BAR):
        r = grid.get(t)
        if r and r["candle"] and r["at"] <= now:
            yield t, r


def swing_levels(grid, t, now):
    confirmed, left_only = {}, {}
    for k in range(FIRST + 2 * BAR, t + 1, BAR):
        left = exact_candles(grid, (k - 2 * BAR, k - BAR, k), now)
        if left is None:
            continue
        right = exact_candles(grid, (k + BAR, k + 2 * BAR), now)
        for key, sign in (("high", 1), ("low", -1)):
            center = left[-1][key]
            if any(sign * center <= sign * p[key] for p in left[:-1]):
                continue
            if right is not None:
                if all(sign * center > sign * p[key] for p in right):
                    confirmed[key] = {"level": center, "pivot": grid[k]["at"], "known": grid[k + 2 * BAR]["at"]}
            elif k > t - 2 * BAR:
                left_only[key] = {"level": center, "pivot": grid[k]["at"]}
    return confirmed, left_only


def point(grid, t, now):
    row = grid.get(t)
    if not row or row["at"] > now:
        return None
    candles = list(observations(grid, FIRST, t, now))
    opening = region([r for _, r in candles if _ <= OPEN_END])
    candle = row["candle"]
    full = bool(opening and opening["count"] == 6 and t >= OPEN_END)
    spot = candle["spx"] if candle else None
    confirmed, pending = swing_levels(grid, t, now)
    prior = exact_candles(grid, range(t - 6 * BAR, t, BAR), now)
    session = region([r for _, r in candles])
    levels = []
    if full:
        levels.extend((opening["low"], opening["high"]))
    levels.extend(s["level"] for s in confirmed.values())
    recent = features_at(grid, t, now)
    return {"nominal": t, "available_at": row["at"], "candle": candle, "opening": opening,
            "opening_state": "complete" if full else "developing" if t < OPEN_END else "partial" if opening else "absent",
            "or_position": side_of(spot, opening["low"], opening["high"]) if full and spot is not None else None,
            "session_high": session["high"] if session else None, "session_low": session["low"] if session else None,
            "session_observed_bars": len(candles), "session_expected_bars": max(0, (t - FIRST) // BAR + 1),
            "prior_30m_high": max(c["high"] for c in prior) if prior else None,
            "prior_30m_low": min(c["low"] for c in prior) if prior else None,
            "swing_confirmed": confirmed, "left_only_pivots": pending,
            "near_boundary_bp": min((abs(bp(spot, value)) for value in levels), default=None) if spot is not None else None,
            **{key: recent[key] for key in ("return_5m_bp", "return_15m_bp", "return_30m_bp", "range_15m_bp",
                                           "close_minus_vwap_bp", "vwap_change_15m_bp", "efficiency_15m")}}


def trend(a, threshold):
    return a is not None and abs(a) >= threshold


def tags_for(grid, t, now, context, patterns):
    current, previous = context["0"], context["5"]
    result = dict.fromkeys(SEQUENCES)
    latest = current["return_5m_bp"]
    history = exact_candles(grid, range(t - 6 * BAR, t + BAR, BAR), now)
    if history and latest is not None:
        closes = [c["spx"] for c in history]
        prior = bp(closes[-2], closes[0])
        result["pullback"] = bool(trend(prior, 10) and abs(latest) >= 5 and latest * prior < 0)
        result["extension_stabilizes"] = bool(trend(prior, 10) and abs(latest) < 5)
        before_pause = bp(closes[-3], closes[0])
        pause = bp(closes[-2], closes[-3])
        result["pause_continuation"] = bool(trend(before_pause, 10) and abs(pause) < 5
                                            and abs(latest) >= 5 and latest * before_pause > 0)
    # MR004 context includes completed pre-entry observations needed for the prior setup.
    lagged = patterns.get(t - BAR)
    if latest is not None and lagged not in (None, "missing_history"):
        result["consolidation_break"] = lagged == "consolidation" and abs(latest) >= 5
    old = context["15"]
    if old is not None:
        levels = [p["level"] for p in old["swing_confirmed"].values()]
        if old["opening_state"] == "complete":
            levels.extend((old["opening"]["low"], old["opening"]["high"]))
        candles = exact_candles(grid, range(t - 2 * BAR, t + 1, BAR), now)
        if levels and candles:
            result["repeated_tests"] = any(sum(c["low"] <= lv * 1.0005 and c["high"] >= lv * .9995
                                                for c in candles) >= 2 for lv in levels)
    if previous and current["or_position"] is not None and previous["or_position"] is not None:
        result["break_return"] = previous["or_position"] != "inside" and current["or_position"] == "inside"
    short = exact_candles(grid, range(t - 3 * BAR, t + BAR, BAR), now)
    if short:
        moves = [bp(b["spx"], a["spx"]) for a, b in zip(short, short[1:])]
        result["momentum_loss"] = all(x * moves[0] > 0 for x in moves) and abs(moves[0]) > abs(moves[1]) > abs(moves[2])
        if all(c["vwap"] is not None for c in short[1:]):
            distances = [bp(c["spx"], c["vwap"]) for c in short[1:]]
            a, b, c = distances
            result["vwap_rejection"] = a * b > 0 and a * c > 0 and abs(a) > abs(b) and abs(c) > abs(b)
    return result


def context_and_paths(grid, features):
    contexts, forward = {}, {}
    cache = {t: point(grid, t, r["at"]) for t, r in grid.items() if t <= clock("12:00")}
    labels = {}
    for t, r in grid.items():
        if t <= clock("12:00"):
            labels[t] = (features[r["at"]]["pattern"] if r["at"] in features else
                         entry_features(grid, t, features_at(grid, t, r["at"]))["pattern"])
    for at in features:
        t = at // BAR * BAR
        trail = {str(offset): cache.get(t - offset * 60) for offset in OFFSETS}
        sequence = [{"nominal": n, "available_at": row["at"] if row else None,
                     "candle": row["candle"] if row and row["at"] <= at else None}
                    for n in range(t - 45*60, t + BAR, BAR) for row in [grid.get(n)]]
        contexts[at] = {"offsets": trail, "completed_sequence": sequence,
                        "families": tags_for(grid, t, at, trail, labels), "pattern": labels[t]}
        forward[at] = underlying(grid, t)
    return contexts, forward


def underlying(grid, t, end=None):
    start = grid[t]["candle"]
    if not start:
        return {}
    result = {}
    for h in HORIZONS if end is None else (end,):
        grid_range = list(range(t + BAR, t + h * 60 + 1, BAR))
        history = exact_candles(grid, grid_range)
        if not history:
            continue
        hi = max(range(len(history)), key=lambda i: history[i]["high"])
        lo = min(range(len(history)), key=lambda i: history[i]["low"])
        spot = start["spx"]
        result[str(h)] = {"spot": spot, "close_return_bp": bp(history[-1]["spx"], spot),
                          "high": history[hi]["high"], "low": history[lo]["low"],
                          "high_minutes": (hi + 1) * 5, "low_minutes": (lo + 1) * 5,
                          "max_close": max(c["spx"] for c in history), "min_close": min(c["spx"] for c in history)}
    return result


def signed(path, side, strike=None):
    put = side == "PUT"
    high, low, start = path["high"], path["low"], path["spot"]
    extreme = low if put else high
    favorable = bp(high, start) if put else -bp(low, start)
    adverse = -bp(low, start) if put else bp(high, start)
    return {"signed_return_bp": path["close_return_bp"] * (1 if put else -1),
            "favorable_bp": max(0, favorable), "adverse_bp": max(0, adverse),
            "favorable_minutes": (path["high_minutes"] if put else path["low_minutes"]) if favorable > 0 else 0,
            "adverse_minutes": (path["low_minutes"] if put else path["high_minutes"]) if adverse > 0 else 0,
            "closest_strike_points": (extreme - strike) * (1 if put else -1) if strike is not None else None,
            "strike_touched": (extreme <= strike if put else extreme >= strike) if strike is not None else None,
            "strike_penetrated": (extreme < strike if put else extreme > strike) if strike is not None else None,
            "strike_close_penetrated": (path["min_close"] < strike if put else path["max_close"] > strike)
            if strike is not None else None}
