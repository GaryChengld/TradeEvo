"""Pure SPX/VWAP feature construction using completed bars only."""

from collections import Counter
from math import sqrt

from phase1.data import BAR, clock
from morning.replay import at_clock

OPEN, RANGE_END = clock("09:30"), clock("10:00")
LAGS = (0, 5, 10, 15, 30)
OR_SLOTS = (RANGE_END - OPEN) // BAR
BASIS = 10_000

RANKED = {
    "or_width_bp": "Complete OR high minus low / OR opening price, bp",
    "or_move_bp": "Complete OR close vs opening price, signed bp",
    "or_close_position": "Complete OR close location from low, fraction of range",
    "or_close_vwap_bp": "Complete OR end SPX close vs cumulative SPY-volume VWAP proxy, bp",
    "partial_or_width_bp": "Observed partial OR high minus low / first observed open, bp",
    "partial_or_move_bp": "Observed partial OR last close vs first observed open, signed bp",
    "spot_below_or": "SPX close strictly below the complete OR low",
    "spot_above_or": "SPX close strictly above the complete OR high",
    "or_position": "Current SPX close location from complete OR low, in range-width units",
    "up_break_seen": "At least one completed close above the complete OR since 10:00",
    "down_break_seen": "At least one completed close below the complete OR since 10:00",
    "outside_run_bars": "Consecutive completed bars currently outside on the same side of the complete OR",
    "inside_run_bars": "Consecutive completed post-10:00 bars inside the completed OR",
    "retest_seen": "Observed same-side boundary touch after an outside close, with a subsequent outside close",
    "pullback_seen": "Observed same-side movement toward boundary after a previous outside close",
    "failed_up_seen": "Observed close back inside after a completed close above the complete OR",
    "failed_down_seen": "Observed close back inside after a completed close below the complete OR",
    "inside_15m_range_fraction": "Trailing three-bar high-low range divided by complete OR width, when all three bars stayed inside",
    "close_minus_vwap_bp": "Current SPX close vs cumulative SPY-volume VWAP proxy, bp",
    "vwap_change_15m_bp": "VWAP proxy change over 15 minutes, bp",
    "vwap_change_30m_bp": "VWAP proxy change over 30 minutes, bp",
    "vwap_crossings_15m": "Strict VWAP sign changes across three completed intervals",
    "bar_range_bp": "Current five-minute high-low / close, bp",
    "bar_close_position": "Current close location from candle low as fraction of high-low",
    "return_5m_bp": "Signed close-to-close change over 5 minutes, bp",
    "return_10m_bp": "Signed close-to-close change over 10 minutes, bp",
    "return_15m_bp": "Signed close-to-close change over 15 minutes, bp",
    "return_30m_bp": "Signed close-to-close change over 30 minutes, bp",
    "range_15m_bp": "High minus low of trailing three complete candles / current close, bp",
    "range_30m_bp": "High minus low of trailing six complete candles / current close, bp",
    "rms_15m_bp": "Root mean square of trailing adjacent 5-minute returns over 15 minutes, bp",
    "efficiency_15m": "Signed net SPX movement divided by sum of absolute movements over 15 minutes",
}

CONTEXT_NAMES = ("vix", "add", "tick")
CONTEXT_LAGS = (10, 15)


def bp(value, reference):
    if value is not None and reference:
        return (value - reference) / reference * BASIS
    return None


def ratio(value, denom):
    return value / denom if value is not None and denom else None


def early_bars(observations):
    return [observations[t] for t in sorted(observations) if OPEN < t <= RANGE_END and observations[t]["candle"]]


def region(values):
    if not values:
        return None
    candles = [row["candle"] for row in values]
    high, low = max(c["high"] for c in candles), min(c["low"] for c in candles)
    start, last = candles[0]["open"], candles[-1]["spx"]
    return {"high": high, "low": low, "width": high - low, "open": start, "close": last,
            "close_vwap": candles[-1]["vwap"], "count": len(candles)}


def or_features(observations, now):
    fields = dict.fromkeys(("or_width_bp", "or_move_bp", "or_close_position", "or_close_vwap_bp",
                           "partial_or_width_bp", "partial_or_move_bp"))
    if now < RANGE_END:
        return fields, None
    values = [row for row in early_bars(observations) if row["at"] <= now]
    opening = region(values)
    if opening is None:
        return fields, None
    width, base = opening["width"], opening["open"]
    if opening["count"] == OR_SLOTS:
        fields.update(or_width_bp=ratio(width * BASIS, base), or_move_bp=bp(opening["close"], base),
                      or_close_position=ratio(opening["close"] - opening["low"], width),
                      or_close_vwap_bp=bp(opening["close"], opening["close_vwap"]))
    else:
        fields.update(partial_or_width_bp=ratio(width * BASIS, base), partial_or_move_bp=bp(opening["close"], base))
    return fields, opening


def beyond(value, opening):
    return 1 if value > opening["high"] else -1 if value < opening["low"] else 0


def or_path(observations, now, opening, candle, previous_three):
    names = ("spot_below_or", "spot_above_or", "or_position", "up_break_seen", "down_break_seen",
             "outside_run_bars", "inside_run_bars", "retest_seen", "pullback_seen", "failed_up_seen", "failed_down_seen",
             "inside_15m_range_fraction")
    values = dict.fromkeys(names)
    if not opening or opening["count"] != OR_SLOTS or not candle:
        return values
    spot = candle["spx"]
    state = beyond(spot, opening)
    values.update(spot_below_or=int(state == -1), spot_above_or=int(state == 1),
                  or_position=ratio(spot - opening["low"], opening["width"]))
    post_grid = range(RANGE_END + BAR, max((t for t, row in observations.items() if row["at"] <= now),
                                           default=RANGE_END) + 1, BAR)
    post = [row.get("candle") if row.get("at", now + 1) <= now else None
            for row in (observations.get(t, {}) for t in post_grid)]
    if any(bar is None for bar in post):
        return values
    visited = Counter()
    run = 0
    previous = None
    last = 0
    for bar in post:
        price = bar["spx"]
        new = beyond(price, opening)
        visited[new] += 1
        run = run + 1 if new == last else 1
        if new == last and new:
            if (price - previous) * new < 0:
                visited["pullback"] += 1
            if (new == 1 and bar["low"] <= opening["high"]) or (new == -1 and bar["high"] >= opening["low"]):
                visited["retest"] += 1
        if last and not new:
            visited[f"failed{last}"] += 1
        previous, last = price, new
    values.update(up_break_seen=int(bool(visited[1])), down_break_seen=int(bool(visited[-1])),
                  outside_run_bars=run if last else 0, inside_run_bars=run if not last else 0,
                  retest_seen=int(bool(visited["retest"])), pullback_seen=int(bool(visited["pullback"])),
                  failed_up_seen=int(bool(visited["failed1"])), failed_down_seen=int(bool(visited["failed-1"])))
    if previous_three and now >= RANGE_END + 3 * BAR:
        low, high = min(c["low"] for c in previous_three), max(c["high"] for c in previous_three)
        values["inside_15m_range_fraction"] = (
            ratio(high - low, opening["width"]) if low >= opening["low"] and high <= opening["high"] else None)
    return values


def completed(observations, stamp, steps, available):
    items = [observations.get(stamp - i * BAR, {}) for i in reversed(range(steps))]
    if any(not row.get("candle") or row["at"] > available for row in items):
        return None
    return [row["candle"] for row in items]


def features_at(observations, stamp, available):
    features, opening = or_features(observations, available)
    one = completed(observations, stamp, 1, available)
    c = one[0] if one else {}
    spot, vwap = c.get("spx"), c.get("vwap")
    features.update(spx=spot, vwap=vwap, close_minus_vwap_bp=bp(spot, vwap),
                    opening_range_observed_bars=opening["count"] if opening else 0,
                    opening_range_complete=bool(opening and opening["count"] == OR_SLOTS),
                    bar_range_bp=ratio((c["high"] - c["low"]) * BASIS, spot) if c else None,
                    bar_close_position=ratio(spot - c["low"], c["high"] - c["low"]) if c else None)
    contiguous = {}
    for minutes in (5, 10, 15, 30):
        series = completed(observations, stamp, minutes // 5 + 1, available)
        contiguous[minutes] = series
        features[f"return_{minutes}m_bp"] = bp(spot, series[0]["spx"]) if series else None
        if minutes in (15, 30):
            features[f"vwap_change_{minutes}m_bp"] = bp(vwap, series[0]["vwap"]) if series else None
            features[f"range_{minutes}m_bp"] = ratio(
                (max(c["high"] for c in series[1:]) - min(c["low"] for c in series[1:])) * BASIS, spot
            ) if series else None
    short = contiguous[15]
    steps = [b["spx"] - a["spx"] for a, b in zip(short, short[1:])] if short else None
    moves = [bp(b["spx"], a["spx"]) for a, b in zip(short, short[1:])] if short else None
    distances = [c["spx"] - c["vwap"] for c in short] if short and all(c["vwap"] is not None for c in short) else None
    features["rms_15m_bp"] = sqrt(sum(value * value for value in moves) / len(moves)) if moves else None
    features["efficiency_15m"] = ratio(sum(steps), sum(abs(value) for value in steps)) if steps else None
    features["vwap_crossings_15m"] = sum(a * b < 0 for a, b in zip(distances, distances[1:])) if distances else None
    features.update(or_path(observations, available, opening, c, short[1:] if short else None))
    return features


def snapshot_stack(observations, nominal, actual):
    return {str(lag): features_at(observations, nominal - lag * 60, actual - lag * 60) for lag in LAGS}


def indicator_context(observations, nominal, delay):
    """Publication-clock sensitivity only. This is deliberately separate from causal features."""
    latest = nominal - delay * 60
    ret = {"assumed_source_label_delay_minutes": delay}
    for field in CONTEXT_NAMES:
        spot = observations.get(latest, {}).get(field)
        prev = observations.get(latest - 15 * 60, {}).get(field)
        opening = observations.get(OPEN + BAR, {}).get(field)
        opening_last = observations.get(RANGE_END, {}).get(field) if latest >= RANGE_END else None
        ret[field] = spot
        ret[field + "_change_15m"] = spot - prev if spot is not None and prev is not None else None
        ret[field + "_or_change"] = opening_last - opening if opening_last is not None and opening is not None else None
        ret[field + "_since_or"] = spot - opening_last if spot is not None and opening_last is not None else None
    return ret


def feature_dictionary():
    return {
        "lag_minutes": LAGS, "safe_primary_fields": RANKED,
        "unranked_descriptors": {"spx": "Last completed SPX close, points", "vwap": "Cumulative SPY-volume VWAP proxy",
                                  "opening_range_observed_bars": "Completed observed candles in OR",
                                  "opening_range_complete": "All six opening candles observed"},
        "availability": "Use at-or-before the audited modeled mark. Exact lag slots, no forward filling. OR features appear at completed range availability.",
        "separate_non_primary_context": {"indicator_lag_sensitivities_minutes": CONTEXT_LAGS,
            "gamma": "Recorded publication timestamp and numeric walls where available; actual receipt not verified."},
    }
