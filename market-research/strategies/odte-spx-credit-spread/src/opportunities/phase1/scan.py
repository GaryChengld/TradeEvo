"""Generate candidates and evaluate observed, oracle, and policy-specific outcomes."""

from dataclasses import dataclass
from math import isfinite

from .data import BAR, clock, label
from .pricing import bounded, strikes


@dataclass(frozen=True)
class Mark:
    at: int
    spot: float
    vix: float
    stamp: int

    def request(self, strike, side, iv, spot=None, vix=None):
        return (self.at, self.spot if spot is None else spot, self.vix if vix is None else vix, strike, side, iv)


def entry_slots(observations, config, close):
    opened = clock(config["session_open"])
    forced = close - config["forced_minutes_before_close"] * 60
    if config["forced_liquidation"] is not None:
        absolute_forced = clock(config["forced_liquidation"])
        if absolute_forced < close:
            forced = absolute_forced
    delay = config["indicator_capture_delay_seconds"]
    return [
        stamp for stamp in observations
        if clock(config["earliest_entry"]) <= stamp <= clock(config["latest_entry"])
        and (stamp - opened) % (config["entry_step_minutes"] * 60) == 0
        and stamp + delay + config["minimum_remaining_minutes"] * 60 <= forced + delay
    ], forced


def leg_prices(prices, mark, short, long, side, iv, spot=None, vix=None):
    return (prices[mark.request(short, side, iv, spot, vix)],
            prices[mark.request(long, side, iv, spot, vix)])


def candidate_status(entry, outcome, quality):
    if outcome is None or not outcome["assessable"] or outcome["ambiguous"]:
        return "unassessable"
    if (
        entry >= quality["minimum_credit_points"]
        and outcome["return_on_risk"] >= quality["minimum_net_return_on_risk"]
        and outcome["mae_dollars"] <= entry * outcome["multiplier"] * quality["maximum_mae_multiple_of_credit"]
        and outcome["hold_minutes"] >= quality["minimum_hold_minutes"]
        and (outcome["mode"] != "oracle" or outcome["hold_minutes"] <= quality["maximum_oracle_hold_minutes"])
    ):
        return "favorable"
    return "unfavorable"


def evaluate_path(entry, width, path, scenario, config, forced, expiration, *, liquidation_mark=None):
    """A path element contains mark time, nominal time, model debit, and optional OHLC stress debit range."""
    multiplier = config["contract_multiplier"]
    slippage = scenario["slippage_points"]
    credit = bounded(entry * scenario["entry_factor"] - slippage, width)
    if not 0 < credit < width:
        return {"assessment": "non_positive_credit_or_risk", "oracle": None, "fixed": {}}
    entry_at = path[0][0]
    pricing_marks = []
    greatest_gap = 0
    previous_time = entry_at
    for at, stamp, debit, min_debit, max_debit in path[1:]:
        if liquidation_mark is not None and at > liquidation_mark:
            break
        def adjusted(value):
            return value if at == expiration else bounded(value * scenario["exit_factor"] + slippage, width)

        greatest_gap = max(greatest_gap, at - previous_time)
        previous_time = at
        priced = adjusted(debit)
        gross = (credit - priced) * multiplier
        proxy = None if min_debit is None else [adjusted(min_debit), adjusted(max_debit)]
        pricing_marks.append((at, stamp, priced, gross, greatest_gap, proxy))

    max_gap = config["quality"]["maximum_observation_gap_minutes"] * 60
    cost = scenario["round_trip_cost"]
    risk = (width - credit) * multiplier

    def record(index, mode, reason, *, adjusted_debit=None, ambiguous=False, assessable=True):
        at, stamp, debit, gross, gap, _ = pricing_marks[index]
        values = [(entry_at, 0.0)] + [(row[0], row[3]) for row in pricing_marks[:index + 1]]
        if adjusted_debit is not None:
            debit = adjusted_debit
            gross = (credit - debit) * multiplier
            values.append((at, gross))
        favorable = max(values, key=lambda row: row[1])
        adverse = min(values, key=lambda row: row[1])
        net = gross - cost
        return {
            "mode": mode, "exit_et": label(at), "exit_nominal_et": label(stamp), "exit_second": at,
            "reason": reason, "hold_minutes": (at - entry_at) / 60,
            "debit_points": debit, "gross_pnl_dollars": gross, "net_pnl_dollars": net,
            "return_on_credit": net / (credit * multiplier), "return_on_risk": net / risk,
            "mfe_dollars": favorable[1], "mae_dollars": -adverse[1],
            "minutes_to_mfe": (favorable[0] - entry_at) / 60, "minutes_to_mae": (adverse[0] - entry_at) / 60,
            "largest_pricing_gap_minutes": gap / 60, "ambiguous": ambiguous,
            "assessable": assessable and gap <= max_gap, "multiplier": multiplier,
        }

    oracle = None
    full_path = None
    if pricing_marks:
        best = max(range(len(pricing_marks)), key=lambda i: pricing_marks[i][3])
        oracle = record(best, "oracle", "best_observed_mark")
        full_path = record(len(pricing_marks) - 1, "path", "last_observed_mark")

    fixed = {}
    for policy in config["policies"]:
        target = credit * policy["profit_target"] * multiplier
        loss = credit * policy["stop_loss"] * multiplier
        deadline = entry_at + policy["max_hold_minutes"] * 60
        result = None
        for i, (at, stamp, debit, gross, _, proxy) in enumerate(pricing_marks):
            if at >= expiration:
                break
            if at == liquidation_mark:
                result = record(i, "fixed", "deadline_liquidation")
            elif at >= deadline or stamp >= forced:
                reason = "forced_liquidation" if stamp >= forced and forced <= deadline else "maximum_hold"
                result = record(i, "fixed", reason)
            elif proxy is not None and (credit - min(proxy[0], debit)) * multiplier >= target and (
                (credit - max(proxy[1], debit)) * multiplier <= -loss
            ):
                result = record(i, "fixed", "ambiguous_target_and_stop", adjusted_debit=max(proxy[1], debit),
                                ambiguous=True)
            elif gross <= -loss:
                result = record(i, "fixed", "stop_loss")
            elif gross >= target:
                result = record(i, "fixed", "profit_target")
            if result is not None:
                break
        fixed[policy["id"]] = result

    threshold_hits = {}
    for key, fractions, sign in (
        ("profit_targets_minutes", config["profit_targets"], 1),
        ("loss_thresholds_minutes", config["loss_thresholds"], -1),
    ):
        threshold_hits[key] = {
            str(fraction): next(((row[0] - entry_at) / 60 for row in pricing_marks
                                 if sign * row[3] >= fraction * credit * multiplier), None)
            for fraction in fractions
        }

    close_value = next((row[2] for row in pricing_marks if row[0] == expiration), None)
    forced_value = next((row[2] for row in pricing_marks if row[1] == forced), None)
    return {
        "entry_credit_points": credit, "oracle": oracle, "fixed": fixed, "path_metrics": full_path,
        "assessment": "valued" if pricing_marks else "no_subsequent_pricing_mark",
        "session_close": {"debit_points": close_value, "net_pnl_dollars": (credit - close_value) * multiplier - cost}
        if close_value is not None else None,
        "forced_mark": {"debit_points": forced_value, "net_pnl_dollars": (credit - forced_value) * multiplier - cost}
        if forced_value is not None else None,
        **threshold_hits,
    }


def scan(day, observations, inventory, config, calculator):
    close = clock(inventory["session_close_et"])
    opened = clock(config["session_open"])
    entries, forced = entry_slots(observations, config, close)
    marks = {}
    for stamp, row in observations.items():
        if row["candle"] and (row["vix"] is not None or stamp == close):
            # At expiry the calculator uses intrinsic payoff and ignores volatility.
            marks[stamp] = Mark(row["at"], row["candle"]["spx"], row["vix"] or 0, stamp)

    candidates = []
    requests = set()
    iv_factors = sorted({scenario["iv_factor"] for scenario in config["scenarios"]})
    for stamp in entries:
        mark = marks.get(stamp)
        for side in ("PUT", "CALL"):
            for spread in config["spreads"]:
                row = {"date": day, "entry_label_et": label(stamp), "entry_et": observations[stamp]["at_et"],
                       "entry_second": observations[stamp]["at"], "direction": side, "spread_id": spread["id"],
                       "width": spread["width"], "requested_distance": spread["distance"], "scenarios": {}}
                candidates.append((stamp, row))
                if mark is None:
                    row["assessment"] = "missing_bar" if observations[stamp]["candle"] is None else "missing_or_invalid_vix"
                    continue
                short, long = strikes(mark.spot, side, spread["distance"], spread["width"], config["strike_step"])
                if min(short, long) <= 0:
                    row["assessment"] = "invalid_strikes"
                    continue
                row.update({"entry_spx": mark.spot, "short_strike": short, "long_strike": long,
                            "distance_to_short_points": abs(mark.spot - short),
                            "distance_to_long_points": abs(mark.spot - long)})
                for tick, point in marks.items():
                    if tick < stamp:
                        continue
                    previous_mark = marks.get(tick - BAR)
                    candle = observations[tick]["candle"]
                    for strike in (short, long):
                        for iv in iv_factors:
                            requests.add(point.request(strike, side, iv))
                            if tick > stamp and tick < close and previous_mark is not None:
                                for extreme in (candle["high"], candle["low"]):
                                    requests.add(point.request(strike, side, iv, extreme, previous_mark.vix))

    priced = calculator.price(sorted(requests), opened, close)
    for stamp, row in candidates:
        if "assessment" in row:
            continue
        side, short, long, width = (row[key] for key in ("direction", "short_strike", "long_strike", "width"))
        paths = {}
        for iv in iv_factors:
            points = []
            for tick, point in marks.items():
                if tick < stamp:
                    continue
                short_leg, long_leg = leg_prices(priced, point, short, long, side, iv)
                debit = bounded(short_leg - long_leg, width)
                extremes = []
                previous_mark = marks.get(tick - BAR)
                if tick > stamp and tick < close and previous_mark is not None:
                    candle = observations[tick]["candle"]
                    for price in (candle["high"], candle["low"]):
                        first, second = leg_prices(priced, point, short, long, side, iv, price, previous_mark.vix)
                        extremes.append(bounded(first - second, width))
                points.append((point.at, tick, debit, min(extremes, default=None), max(extremes, default=None)))
            paths[iv] = points

        mark = marks[stamp]
        short_leg, long_leg = leg_prices(priced, mark, short, long, side, 1)
        baseline_entry = paths[1][0][2]
        observed = [bar["candle"] for tick, bar in observations.items() if tick > stamp and bar["candle"] is not None]
        sign = 1 if side == "PUT" else -1
        close_distance = [sign * (bar["spx"] - short) for bar in observed]
        ohlc_distance = [sign * (bar["low" if side == "PUT" else "high"] - short) for bar in observed]
        row.update({
            "entry_legs_points": {"short": short_leg, "long": long_leg},
            "model_entry_credit_points": baseline_entry,
            "maximum_theoretical_profit_dollars": baseline_entry * config["contract_multiplier"],
            "maximum_theoretical_loss_dollars": (width - baseline_entry) * config["contract_multiplier"],
            "min_signed_distance_to_short_at_spx_closes": min(close_distance, default=None),
            "min_signed_distance_to_short_ohlc_proxy": min(ohlc_distance, default=None),
            "short_breach_at_spx_close": any(distance <= 0 for distance in close_distance) if close_distance else None,
            "long_breach_at_spx_close": any(distance <= -width for distance in close_distance) if close_distance else None,
            "possible_short_breach_ohlc": any(distance <= 0 for distance in ohlc_distance) if ohlc_distance else None,
            "possible_long_breach_ohlc": any(distance <= -width for distance in ohlc_distance) if ohlc_distance else None,
            "path": [[label(at), debit, (baseline_entry - debit) * config["contract_multiplier"]]
                     for at, _, debit, _, _ in paths[1]],
        })
        for scenario in config["scenarios"]:
            path = paths[scenario["iv_factor"]]
            result = evaluate_path(path[0][2], width, path, scenario, config, forced, close)
            result["oracle_status"] = candidate_status(result.get("entry_credit_points"), result["oracle"],
                                                       config["quality"])
            result["fixed_status"] = {
                policy["id"]: candidate_status(result.get("entry_credit_points"), result["fixed"].get(policy["id"]),
                                                config["quality"]) for policy in config["policies"]
            }
            row["scenarios"][scenario["id"]] = result
        row["assessment"] = row["scenarios"]["baseline"]["assessment"]

    return [row for _, row in candidates], {
        "scheduled_entry_timestamps": len(entries),
        "candidate_entry_timestamps_with_pricing_inputs": sum(stamp in marks for stamp in entries),
        "observation_resolution_minutes": BAR // 60,
        "entry_step_minutes": config["entry_step_minutes"],
        "forced_liquidation_nominal_et": label(forced),
        "available_pricing_marks": len(marks),
        "unique_java_price_requests": len(requests),
    }


def validate_config(config):
    def positive(value):
        return isinstance(value, (int, float)) and not isinstance(value, bool) and isfinite(value) and value > 0

    def multiple(value, base):
        return positive(value) and value % base == 0

    step = config["strike_step"]
    if not positive(step):
        raise ValueError("strike step must be positive")
    opened, close = clock(config["session_open"]), clock(config["session_close"])
    if (opened >= close or (close - opened) % BAR
        or not clock(config["earliest_entry"]) < clock(config["latest_entry"])
        or any(not opened < clock(value) <= close or (clock(value) - opened) % BAR
               for value in config["early_closes"].values())):
        raise ValueError("invalid session or entry clocks")
    if not 0 <= config["indicator_capture_delay_seconds"] < BAR:
        raise ValueError("indicator delay must fit inside a bar")
    for name in ("entry_step_minutes", "opening_range_minutes", "forced_minutes_before_close"):
        if not multiple(config[name], BAR // 60):
            raise ValueError(f"{name} must be a positive five-minute multiple")
    if config["forced_liquidation"] is not None:
        forced = clock(config["forced_liquidation"])
        if not opened < forced < close or (forced - opened) % BAR:
            raise ValueError("forced liquidation must align to a candle completion before the regular close")
    if not positive(config["minimum_remaining_minutes"]) or not positive(config["contract_multiplier"]):
        raise ValueError("holding time and contract multiplier must be positive")
    for key in ("spreads", "policies", "scenarios"):
        ids = [row["id"] for row in config[key]]
        if not ids or len(set(ids)) != len(ids):
            raise ValueError(f"{key} must have unique IDs")
    if any(not multiple(item["width"], step) or not positive(item["distance"]) for item in config["spreads"]):
        raise ValueError("spread width must be a positive strike-grid multiple and distance must be positive")
    if any(not all(positive(policy[key]) for key in ("profit_target", "stop_loss", "max_hold_minutes"))
           or policy["profit_target"] > 1 for policy in config["policies"]):
        raise ValueError("invalid fixed exit policy")
    baseline = next((row for row in config["scenarios"] if row["id"] == "baseline"), None)
    if not baseline or any(baseline[key] != 1 for key in ("entry_factor", "exit_factor", "iv_factor")):
        raise ValueError("baseline scenario must use the unchanged calculator and spread marks")
    for scenario in config["scenarios"]:
        if (not all(positive(scenario[key]) for key in ("entry_factor", "exit_factor", "iv_factor"))
                or not all(number_is_cost(scenario[key]) for key in ("slippage_points", "round_trip_cost"))):
            raise ValueError("invalid pricing sensitivity scenario")


def number_is_cost(value):
    return isinstance(value, (float, int)) and not isinstance(value, bool) and isfinite(value) and value >= 0
