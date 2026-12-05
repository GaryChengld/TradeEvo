"""Build MR009 context from exact recorded labels and completed SPX bars."""

from math import isfinite

from feature_analysis.features import features_at
from feature_analysis.inputs import epoch
from morning.replay import at_clock
from phase1.data import BAR, clock

START, CORE, END = map(clock, ("10:00", "11:00", "12:00"))
INDICATORS = ("add", "tick", "vix")
LEVELS = ("gamma_flip", "call_wall", "put_wall")
BETWEEN_DAYS = {"vix_high", "gamma_state", *LEVELS, "combined_gamma"}
CONTEXTS = tuple(f"{name}_{kind}" for name in ("add", "tick")
                 for kind in ("level", "5m", "15m", "agreement", "persistent")) + (
    "vix_contraction", "vix_high", "spx_vix_inverse", "gamma_state", *LEVELS,
    "combined", "combined_gamma")
HEADLINE = {"add_agreement", "tick_persistent", "vix_contraction", "gamma_flip"}
MARKET_FIELDS = ("spx", "vwap", "return_5m_bp", "return_10m_bp", "return_15m_bp", "return_30m_bp",
                 "range_15m_bp", "or_width_bp", "partial_or_width_bp", "close_minus_vwap_bp",
                 "vwap_change_15m_bp")
EXPOSED, REFERENCE, NEUTRAL, OUTSIDE, MISSING = "exposed", "reference", "neutral", "outside", "missing"


def finite(value):
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) and isfinite(value) else None


def sign(value):
    return None if value is None else (value > 0) - (value < 0)


def aligned_row(grid, nominal, at):
    row = grid.get(nominal, {})
    expected = row.get("indicator_available_et")
    if (row.get("indicator_label_et") is None or expected is None
            or clock(row["indicator_label_et"]) != nominal or not nominal <= at_clock(expected) <= at):
        return {}
    return row


def indicator_features(grid, nominal, at):
    tape = [aligned_row(grid, nominal - i * BAR, at) for i in (3, 2, 1, 0)]
    result = {}
    for name in INDICATORS:
        values = [finite(r.get(name)) for r in tape]
        level = values[-1]
        full = all(v is not None for v in values)
        moves = [right - left for left, right in zip(values, values[1:])] if full else []
        change = level - values[0] if full else None
        result[name] = {
            "level": level,
            "change_5m": level - values[-2] if level is not None and values[-2] is not None else None,
            "change_15m": change,
            "slope_15m": change / 15 if full else None,
            "positive_fraction": sum(v > 0 for v in values) / 4 if full else None,
            "negative_fraction": sum(v < 0 for v in values) / 4 if full else None,
            "rising_fraction": sum(v > 0 for v in moves) / 3 if full else None,
            "falling_fraction": sum(v < 0 for v in moves) / 3 if full else None,
            "observed_15m": sum(v is not None for v in values),
        }
        if name == "tick":
            result[name].update(min_15m=min(values) if full else None, max_15m=max(values) if full else None)
    vix = result["vix"]["level"]
    result["vix"].update(review_band=None if vix is None else "lt15" if vix < 15 else "15_to_lt25" if vix < 25 else "ge25",
                         raw=finite(tape[-1].get("vix_raw")),
                         status=grid.get(nominal, {}).get("vix_status") if tape[-1] or
                         grid.get(nominal, {}).get("indicator_available_et") is None else "not_available")
    result["recorded_label"] = tape[-1].get("indicator_label_et")
    result["assumed_available_at"] = tape[-1].get("indicator_available_et")
    return result


def gamma_features(record, day, at, spot):
    marker = record.get("timestamp")
    seconds = epoch(marker, day)
    visible = seconds is not None and seconds <= at
    fields = record.get("fields", {}) if visible else {}
    levels = {name: level if (level := finite(fields.get(name))) is not None and level > 0 else None
              for name in LEVELS}
    lo, hi = (finite(fields.get(f"net_gex_{edge}")) for edge in ("min", "max"))
    state = (1 if lo > 0 else -1 if hi < 0 else 0) if lo is not None and hi is not None and lo <= hi else None
    return {"marker": marker if visible else None, "marker_second": seconds if visible else None,
            "marker_eligible": visible, "state": state, "levels": levels,
            "distance_bp": {name: (spot - level) / spot * 10000 if level is not None and spot else None
                            for name, level in levels.items()}}


def trade_flag(value, direction):
    s = sign(value)
    if s is None:
        return MISSING
    return EXPOSED if s == direction else REFERENCE if s == -direction else NEUTRAL


def agreement(price_return, change, direction):
    ps, cs = sign(price_return), sign(change)
    if ps is None or cs is None:
        return MISSING
    if not ps or not cs:
        return NEUTRAL
    return trade_flag(change, direction) if ps == direction else OUTSIDE


def persistent(values, direction):
    yes, no = (values["positive_fraction"], values["negative_fraction"])[::direction]
    if yes is None:
        return MISSING
    return EXPOSED if yes >= .75 else REFERENCE if no >= .75 else NEUTRAL


def proximity(distance):
    if distance is None:
        return MISSING
    return EXPOSED if abs(distance) <= 10 else REFERENCE


def flags(market, indicators, gamma, side):
    d = 1 if side == "PUT" else -1
    ret = market["return_15m_bp"]
    labels = {}
    for name in ("add", "tick"):
        values = indicators[name]
        labels.update({f"{name}_{kind}": trade_flag(values[key], d)
                       for kind, key in (("level", "level"), ("5m", "change_5m"), ("15m", "change_15m"))})
        labels[f"{name}_agreement"] = agreement(ret, values["change_15m"], d)
        labels[f"{name}_persistent"] = persistent(values, d)
    vix = indicators["vix"]
    labels["vix_contraction"] = trade_flag(vix["change_15m"], -1)
    labels["vix_high"] = {None: MISSING, "ge25": EXPOSED, "15_to_lt25": REFERENCE,
                          "lt15": OUTSIDE}[vix["review_band"]]
    labels["spx_vix_inverse"] = agreement(ret, -vix["change_15m"] if vix["change_15m"] is not None else None, d)
    labels["gamma_state"] = trade_flag(gamma["state"], 1)
    labels.update({name: proximity(value) for name, value in gamma["distance_bp"].items()})
    price = (sign(ret), sign(market["close_minus_vwap_bp"]), market["or_region"])
    legs = (labels["add_15m"], labels["tick_persistent"], labels["spx_vix_inverse"])
    boundary = "below" if d == 1 else "above"
    if None in price or market["or_region"] == "incomplete" or MISSING in legs:
        labels["combined"] = MISSING
    elif price[:2] != (d, d) or price[2] == boundary:
        labels["combined"] = OUTSIDE
    else:
        labels["combined"] = EXPOSED if all(leg == EXPOSED for leg in legs) else REFERENCE
    labels["combined_gamma"] = (labels["gamma_flip"] if labels["combined"] == EXPOSED else
                               MISSING if labels["combined"] == MISSING else OUTSIDE)
    return labels


def point(grid, nominal, row, gamma_record, day):
    at = row["at"]
    full = features_at(grid, nominal, at)
    market = {key: full[key] for key in MARKET_FIELDS}
    market["or_region"] = ("incomplete" if not full["opening_range_complete"] else None if market["spx"] is None else
                           "above" if full["spot_above_or"] else "below" if full["spot_below_or"] else "inside")
    market["opening_range_observed_bars"] = full["opening_range_observed_bars"]
    indicators = indicator_features(grid, nominal, at)
    gamma = gamma_features(gamma_record, day, at, market["spx"])
    d = sign(market["return_15m_bp"])
    for name in ("add", "tick", "vix"):
        g = sign(indicators[name]["change_15m"])
        indicators[name]["spx_relation_15m"] = None if d is None or g is None else d * g
    return {"day": day, "entry": at, "nominal": nominal, "market": market, "indicators": indicators, "gamma": gamma,
            "flags": {side: flags(market, indicators, gamma, side) for side in ("PUT", "CALL")}}
