"""Causal entry features and separately keyed observed forward SPX outcomes."""

from math import sqrt
from statistics import mean

from feature_analysis.features import bp, early_bars, region
from phase1.data import BAR, clock
from post_open.source import START, EXTENDED
from .pricing_clock import HORIZONS, market_grid

PATTERNS = ("consolidation", "continuation", "pullback", "reversal", "stabilization", "sideways_other", "missing_history")


def side_of(value, lo, hi):
    return "above" if value > hi else "below" if value < lo else "inside"


def exact_candles(grid, slots, cutoff=None):
    selected = [grid.get(stamp, {}) for stamp in slots]
    if any(not r.get("candle") or (cutoff is not None and r["at"] > cutoff) for r in selected):
        return None
    return [r["candle"] for r in selected]


def normalized_range(candles, price):
    return (max(c["high"] for c in candles) - min(c["low"] for c in candles)) / price * 10_000


def overlap(a, b):
    union = max(a["high"], b["high"]) - min(a["low"], b["low"])
    intersect = max(0, min(a["high"], b["high"]) - max(a["low"], b["low"]))
    return intersect / union if union else 1.0


def pattern(r30, r5, r15_width, trend):
    if any(v is None for v in (r30, r5, r15_width, trend)):
        return "missing_history"
    if abs(r30) <= 10 and abs(r5) < 5 and r15_width <= 15:
        return "consolidation"
    if abs(trend) < 10:
        return "sideways_other"
    if abs(r5) < 5:
        return "stabilization"
    if trend * r5 > 0:
        return "continuation"
    return "pullback" if abs(r5) < abs(trend) else "reversal"


def entry_features(grid, t, snapshot):
    candle = grid[t]["candle"]
    opening = region([row for row in early_bars(grid) if row["at"] <= grid[t]["at"]])
    values = {**snapshot, "pattern": "missing_history", "prior_trend_25m_bp": None, "range_5m_bp": None,
              "range_10m_bp": None, "range_contraction_15m": None, "candle_overlap_15m": None,
              "opening_quality": "complete" if snapshot["opening_range_complete"] else "partial" if opening else "absent",
              "dynamic_or": "missing", "vwap_side": "missing", "vwap_slope": "missing", "recent_direction": "missing"}
    if candle is None:
        return values
    at, spot = grid[t]["at"], candle["spx"]
    for key, number in (("vwap_side", snapshot["close_minus_vwap_bp"]), ("vwap_slope", snapshot["vwap_change_15m_bp"]),
                        ("recent_direction", snapshot["return_5m_bp"])):
        if number is not None:
            values[key] = side_of(number, 0, 0)
    if opening:
        values["dynamic_or"] = side_of(spot, opening["low"], opening["high"])
    latest5 = exact_candles(grid, [t], at)
    latest10 = exact_candles(grid, range(t - BAR, t + 1, BAR), at)
    latest15 = exact_candles(grid, range(t - 2 * BAR, t + 1, BAR), at)
    earlier15 = exact_candles(grid, range(t - 5 * BAR, t - 2 * BAR, BAR), at)
    trend = exact_candles(grid, range(t - 6 * BAR, t, BAR), at)
    values["range_5m_bp"] = normalized_range(latest5, spot)
    if latest10:
        values["range_10m_bp"] = normalized_range(latest10, spot)
    if latest15:
        values["candle_overlap_15m"] = mean(overlap(a, b) for a, b in zip(latest15, latest15[1:]))
        if earlier15:
            width = normalized_range(earlier15, spot)
            values["range_contraction_15m"] = normalized_range(latest15, spot) / width if width else None
    if trend:
        values["prior_trend_25m_bp"] = bp(trend[-1]["spx"], trend[0]["spx"])
    values["pattern"] = pattern(values["return_30m_bp"], values["return_5m_bp"], values["range_15m_bp"],
                                values["prior_trend_25m_bp"])
    return values


def forward(grid, t):
    """Future SPX is used only in this outcome payload."""
    start = grid[t]["candle"]
    if not start:
        return {}
    spot = start["spx"]
    result = {}
    for h in HORIZONS:
        segment = exact_candles(grid, range(t + BAR, t + h * 60 + 1, BAR))
        if segment:
            result[str(h)] = {"change_bp": bp(segment[-1]["spx"], spot),
                              "put_adverse_bp": max(0, -bp(min(c["low"] for c in segment), spot)),
                              "call_adverse_bp": max(0, bp(max(c["high"] for c in segment), spot))}
    return result


def build_market(profiles, features):
    contexts, outcomes, chart_data = {}, {}, {}
    for day, profile in profiles:
        grid = market_grid(profile["observations"])
        chart_data[day] = [[stamp, row["candle"]["spx"]] for stamp, row in grid.items()
                           if row["candle"] and stamp <= clock("13:30")]
        for stamp, row in grid.items():
            if not START <= row["at"] < EXTENDED:
                continue
            key = day + "/" + row["at_et"]
            if key in features:
                contexts[key] = entry_features(grid, stamp, features[key]["snapshots"]["0"])
                outcomes[key] = forward(grid, stamp)
    return contexts, outcomes, chart_data
