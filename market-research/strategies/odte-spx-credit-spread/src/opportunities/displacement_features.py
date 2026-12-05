"""Causal MR016 completed-bar, RSI and SPY participation features."""

from collections import Counter
from math import isfinite, sqrt
from statistics import mean, median

from market_context.features import aligned_row, finite
from phase1.data import BAR, clock

SIGN = {"PUT": -1, "CALL": 1}
LOOKBACKS = (5, 10, 15, 20, 30, 45)
PERIODS = (6, 14)
FIRST = clock("09:35")


def volume_status(value):
    if value is None:
        return "missing"
    if isinstance(value, bool) or not isinstance(value, (float, int)) or not isfinite(value):
        return "nonfinite"
    if value < 0:
        return "negative"
    return "valid" if value > 0 else "zero"


def wilder(closes, period):
    result = []
    gain, loss = [], []
    previous = average_gain = average_loss = None
    for close in closes:
        current = None
        if close is None:
            gain.clear()
            loss.clear()
            average_gain = average_loss = None
        elif previous is not None:
            change = close - previous
            up, down = max(change, 0), max(-change, 0)
            if average_gain is None:
                gain.append(up)
                loss.append(down)
                if len(gain) == period:
                    average_gain, average_loss = mean(gain), mean(loss)
            else:
                average_gain = (average_gain * (period - 1) + up) / period
                average_loss = (average_loss * (period - 1) + down) / period
            if average_gain is not None:
                total = average_gain + average_loss
                current = 100 * average_gain / total if total else 50.0
        result.append(current)
        previous = close
    return result


def slope(values):
    center = (len(values) - 1) / 2
    offsets = [5 * (i - center) for i in range(len(values))]
    return sum(x * y for x, y in zip(offsets, values)) / sum(x * x for x in offsets)


def exact(grid, t, minutes, now):
    bars = [grid.get(stamp) for stamp in range(t - minutes * 60, t + BAR, BAR)]
    if any(not row or not row["candle"] or row["at"] > now for row in bars):
        return None
    return bars


def rvol(value, references, calendar_size):
    valid = [v for v in references if volume_status(v) == "valid"]
    med = median(valid) if calendar_size == 20 and len(valid) >= 15 else None
    status = ("calendar_warmup" if calendar_size < 20 else "thin_reference" if med is None
              else volume_status(value))
    return {"reference_median": med, "reference_valid": len(valid), "reference_calendar": calendar_size,
            "status": status, "relative": value / med if status == "valid" else None}


def raw_volume(row):
    return (row.get("candle") or {}).get("spy_volume")


def history_for(grid, reference, date):
    slots = list(range(FIRST, max(grid) + BAR, BAR))
    if any(grid[a]["at"] >= grid[b]["at"] for a, b in zip(sorted(grid), sorted(grid)[1:])):
        raise ValueError("non-monotonic availability cannot be treated as a contiguous RSI history")
    closes = [(grid.get(t, {}).get("candle") or {}).get("spx") for t in slots]
    series = {str(p): wilder(closes, p) for p in PERIODS}
    history = {}
    run = 0
    for i, t in enumerate(slots):
        run = run + 1 if closes[i] is not None else 0
        row = grid.get(t, {})
        v = raw_volume(row)
        volume = rvol(v, [prior.get(t) for prior in reference], len(reference))
        history[t] = {"day": date, "nominal": t, "available_at": row.get("at"), "close": closes[i],
                      "contiguous_closes": run, "rsi": {p: values[i] for p, values in series.items()},
                      "raw": v if volume_status(v) != "nonfinite" else None,
                      "quality": volume_status(v), **volume,
                      "abnormal": None if volume["relative"] is None else volume["relative"] >= 5}
    return history


def price_state(displacement, previous, recent):
    if displacement is None:
        return "unknown"
    if displacement < 10 or previous <= 0:
        return "no_qualifying_move"
    if recent < -.10:
        return "opposite"
    if abs(recent) <= .10:
        return "near_zero"
    delta = recent - previous
    if delta < -.10:
        return "deceleration"
    return "acceleration" if delta > .10 else "stable"


def trend(t, history):
    samples = [history.get(k, {}) for k in range(t - 5 * BAR, t + BAR, BAR)]
    values = {}
    for key in ("raw", "relative"):
        vals = [r.get(key) for r in samples]
        if any(volume_status(x) != "valid" for x in vals):
            values[key] = None
            continue
        early, late = mean(vals[:3]), mean(vals[3:])
        values[key] = {"earlier_mean": early, "recent_mean": late, "mean_30m": mean(vals),
                       "change": late - early, "percent_change": 100 * (late / early - 1),
                       "slope_per_minute": slope(vals)}
    delta = values["relative"]["change"] if values["relative"] else None
    return values | {"decline": None if delta is None else delta < -.10,
                     "state": None if delta is None else "decline" if delta < -.10 else
                     "increase" if delta > .10 else "neutral"}


def peaks(values, stamps, grid, direction):
    found = []
    for i in range(2, len(stamps) - 2):
        center = values[i]
        neighborhood = values[i-2:i] + values[i+1:i+3]
        if center is not None and all(x is not None and direction * center > direction * x for x in neighborhood):
            found.append({"value": center, "nominal": stamps[i], "pivot_at": grid[stamps[i]]["at"],
                          "confirmed_at": grid[stamps[i+2]]["at"]})
    return found[-2:]


def momentum(t, grid, history):
    record = history[t]
    stamps = list(range(t - (record["contiguous_closes"] - 1) * BAR, t + BAR, BAR)) if record["close"] else []
    result = {}
    candle_values = {side: [(grid[k]["candle"]["high"] if side == "CALL" else grid[k]["candle"]["low"])
                            for k in stamps] for side in SIGN}
    swings = {side: peaks(candle_values[side], stamps, grid, sign) for side, sign in SIGN.items()}
    for period in map(str, PERIODS):
        samples = [history[k]["rsi"][period] for k in stamps]
        current = record["rsi"][period]
        changes = {str(n): current - samples[-(n // 5 + 1)]
                   if current is not None and len(samples) > n // 5 and samples[-(n // 5 + 1)] is not None else None
                   for n in (5, 10, 15)}
        recent = samples[-4:]
        complete = len(recent) == 4 and all(v is not None for v in recent)
        state = "upper" if current is not None and current >= 70 else "lower" if current is not None and current <= 30 else (
            "middle" if current is not None else None)
        prior = samples[-2] if len(samples) > 1 else None
        oscillator = {name: peaks(samples, stamps, grid, d) for name, d in (("peaks", 1), ("troughs", -1))}
        item = {"value": current, "changes": changes, "slope_15m": slope(recent) if complete else None,
                "min_15m": min(recent) if complete else None, "max_15m": max(recent) if complete else None,
                "state_70_30": state, "exit_upper": prior >= 70 and current < 70 if None not in (prior, current) else None,
                "exit_lower": prior <= 30 and current > 30 if None not in (prior, current) else None,
                "initialization": "available" if current is not None else "warmup_or_gap",
                "oscillator": oscillator, "oscillator_changes": {
                    k: v[-1]["value"] - v[-2]["value"] if len(v) == 2 else None for k, v in oscillator.items()}}
        for side, sign in SIGN.items():
            aligned = [p | {"rsi": history[p["nominal"]]["rsi"][period]} for p in swings[side]]
            valid = len(aligned) == 2 and all(p["rsi"] is not None for p in aligned)
            item[side] = {"weakening_15m": -sign * changes["15"] if changes["15"] is not None else None,
                          "price_swings": aligned,
                          "divergence": (sign * (aligned[1]["value"] - aligned[0]["value"]) > 0 and
                                         sign * (aligned[1]["rsi"] - aligned[0]["rsi"]) < 0) if valid else None}
        result[period] = item
    return result


def climax(t, now, grid, history, sign):
    here = history[t]["relative"]
    current = grid[t]["candle"]
    direction = "high" if sign > 0 else "low"
    response = None
    reference_complete = here is not None and bool(current)
    for lag in (1, 2):
        raw = exact(grid, t, lag * 5, now)
        origin = t - lag * BAR
        rel = history.get(origin, {}).get("relative")
        if not raw or rel is None:
            reference_complete = False
            continue
        bar = raw[0]["candle"]
        move = sign * (bar["spx"] - bar["open"])
        if rel < 2 or move <= 0:
            continue
        extreme = sign * bar[direction]
        for i, row in enumerate(raw[1:], 1):
            next_extreme = sign * row["candle"][direction]
            extension = max(0, next_extreme - extreme)
            if extension < move:
                if row["at"] == now:
                    response = {"climax_at": raw[0]["at"], "confirmation_at": now, "relative": rel,
                                "climax_move_points": move, "extension_points": extension,
                                "elapsed_minutes": (now - raw[0]["at"]) / 60, "confirmation_bar": i}
                break
            extreme = max(extreme, next_extreme)
        if response:
            break
    return {"current": (here >= 2 and sign * (current["spx"] - current["open"]) > 0) if current and here is not None else None,
            "response": response, "response_observable": reference_complete or response is not None}


def extended(t, grid, now, spot, closes, side):
    sign = SIGN[side]
    field = "high" if sign == 1 else "low"
    bars = [(k, sign * r["candle"][field]) for k, r in sorted(grid.items())
            if k <= t and r["at"] <= now and r["candle"]]
    if not bars:
        return None
    extreme = float("-inf")
    recent_extensions = []
    for k, n in bars:
        if n > extreme:
            if k > t - 6 * BAR and isfinite(extreme):
                recent_extensions.append((k, n - extreme))
            extreme_at, extreme = k, n
    earlier = [value for k, value in recent_extensions if k <= t - 3 * BAR]
    recent = [value for k, value in recent_extensions if k > t - 3 * BAR]
    test_threshold = spot * .0005
    return {"session_extreme": extreme * sign, "minutes_since_extreme": (now - grid[extreme_at]["at"]) / 60,
            "pullback_points": extreme - sign * spot, "extensions_points": recent_extensions,
            "earlier_count": len(earlier), "recent_count": len(recent),
            "earlier_extension_points": sum(earlier), "recent_extension_points": sum(recent),
            "reduced": bool(sum(earlier) > 0 and sum(recent) < sum(earlier)) if closes else None,
            "near_extreme_tests_30m": sum(extreme - value <= test_threshold for k, value in bars if k > t - 6 * BAR),
            "adjacent_extreme_extensions_points": [max(0, b - a) for (_, a), (_, b) in zip(bars[-7:], bars[-6:])]
            if closes else None}


def build_day(day, source, grid, history, mr015_paths):
    vix_open = grid.get(clock("09:30"))
    opening = aligned_row(grid, clock("09:30"), vix_open["at"]) if vix_open else {}
    value = finite(opening.get("vix"))
    first = next((row for k, row in sorted(grid.items()) if k >= FIRST and row["candle"]), None)
    for row in sorted(source, key=lambda r: r["entry"]):
        t, now, spot = (row[k] for k in ("nominal", "entry", "spot"))
        candle = grid[t]["candle"]
        if grid[t]["at"] != now or (candle["spx"] if candle else None) != spot:
            raise ValueError(f"MR015 decision differs {day} {now}")
        em = (first["candle"]["open"] * value / 100 / sqrt(252) if first and first["at"] <= now
              and value is not None and value > 0 and vix_open["at"] <= now else None)
        p = {}
        trails = {}
        for h in LOOKBACKS:
            ordered = exact(grid, t, h, now)
            inherited = row["price"][str(h)]
            if bool(ordered) != bool(inherited):
                raise ValueError("MR015 trailing path support mismatch")
            if not ordered:
                p[str(h)] = None
                continue
            closes = [x["candle"]["spx"] for x in ordered]
            change = closes[-1] - closes[0]
            bp = change / spot * 10000
            if inherited["return"]["bp"] != bp:
                raise ValueError("MR015 basis-point convention differs")
            suffix = mr015_paths[day, now]["observations"][-(h//5+1):]
            if [obs["candle"]["spx"] for obs in suffix] != closes or any(
                    obs["available_at"] > now for obs in suffix):
                raise ValueError("MR015 ordered path causality or close mismatch")
            p[str(h)] = {"points": change, "bp": bp, "unsigned_bp": abs(bp), "expected_move": change/em if em else None}
            trails[str(h)] = closes
        m = momentum(t, grid, history)
        v = trend(t, history)
        directions = {}
        for side, sign in SIGN.items():
            rets = {h: {"adverse_bp": sign * d["bp"], "mr015_favorable_bp": -sign * d["bp"],
                        "adverse_points": sign * d["points"], "adverse_expected_move": sign * d["expected_move"]
                        if d["expected_move"] is not None else None} if d else None for h, d in p.items()}
            closes = trails.get("30")
            earlier = (sign * (closes[3]-closes[0]) / spot * 10000 / 15) if closes else None
            recent = (sign * (closes[-1]-closes[3]) / spot * 10000 / 15) if closes else None
            travel = sum(abs(b-a) for a, b in zip(closes, closes[1:])) if closes else None
            displacement = rets["30"]["adverse_bp"] if closes else None
            directions[side] = {"returns": rets, "displacement_30": displacement, "earlier_velocity": earlier,
                                "recent_velocity": recent, "velocity_delta": recent - earlier if closes else None,
                                "efficiency": sign * (closes[-1]-closes[0]) / travel if travel else None,
                                "slope_bp_per_minute": sign * slope(closes) / spot * 10000 if closes else None,
                                "state": price_state(displacement, earlier, recent),
                                "extension": extended(t, grid, now, spot, closes, side) if spot else None,
                                "climax": climax(t, now, grid, history, sign)}
        context = {k: row[k] for k in ("opening","or_state","or_age_seconds","or_episode","or_transition","or_events",
                                       "vwap","vwap_distance_bp","vwap_slope_bp","indicators","gamma","pattern","swings")}
        yield {"schema_version": "1.0.0", "day": day, "entry": now, "nominal": t, "spot": spot, "segment": row["segment"],
               "core": row["core"], "spx": p, "directions": directions, "momentum": m, "participation": history[t] | {"trends": v, "decline": v["decline"]},
               "context": context, "range_15m_bp": row["range_15m_bp"], "range_ratio_15m": row["range_ratio_15m"],
               "structural_closes_max": 1 + (t-FIRST)//BAR, "contiguous_closes": history[t]["contiguous_closes"],
               "expected_move_points": em, "expected_move_opening_vix": value if em else None,
               "expected_move_open_is_first_slot": first["at"] == grid[FIRST]["at"] if first and FIRST in grid else False}


def volume_audit(history, duplicate_labels):
    return {"slots": len(history), "quality": dict(Counter(r["quality"] for r in history.values())),
            "rvol_quality": dict(Counter(r["status"] for r in history.values())),
            "abnormal_positive": sum(r["abnormal"] is True for r in history.values()),
            "duplicate_candle_start_labels": duplicate_labels}
