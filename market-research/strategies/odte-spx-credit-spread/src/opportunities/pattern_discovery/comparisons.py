"""Full-population pattern, Opening Range, and fixed-horizon risk comparisons."""

from collections import Counter, defaultdict
from statistics import mean, median

from feature_analysis.association import quantiles
from feature_analysis.inputs import segment
from .market import PATTERNS
from .pricing_clock import HORIZONS
from .stats import ANALYSIS_SCOPES, ROBUST, clock_classes, correlation, counts, holm, scope, share

POPULATIONS = ("stable_robust", "isolated_robust", "baseline_only_failure", "baseline_only_uncertain",
               "unfavorable", "unassessable")
SIDES = ("PUT", "CALL")
RISK_FEATURES = ("range_5m_bp", "range_10m_bp", "range_15m_bp", "range_30m_bp", "rms_15m_bp",
                 "range_contraction_15m", "candle_overlap_15m", "efficiency_15m", "close_minus_vwap_bp")
RISK_METRICS = ("mae_dollars", "net_pnl_dollars", "return_on_risk", "stop_loss", "robust", "underlying_adverse_15m_bp",
                "underlying_adverse_30m_bp", "underlying_adverse_60m_bp", "modeled_mae_15m_dollars",
                "modeled_mae_30m_dollars", "modeled_mae_60m_dollars")
SIGNED_RETURNS = ("return_5m_bp", "return_10m_bp", "return_15m_bp", "return_30m_bp")


def assessed_event(row, case="baseline", clock="0"):
    result = row["clocks"][clock][case]
    return result["event"] if result["status"] != "unassessable" else None


def paired(row, clock="0"):
    return all(row["clocks"][clock][case]["status"] != "unassessable" for case in ("baseline", "conservative"))


def key_controls(row):
    return row["date"], row["side"], row["segment"], row["spread"], row["policy"]


def contrasts(rows, feature, groups, blocks, controls=key_controls, *, delay="0"):
    """Robust prevalence difference on common paired support, date-weighted."""
    strata = defaultdict(lambda: defaultdict(Counter))
    for row in rows:
        value = feature(row)
        if value is not None and paired(row, delay):
            strata[controls(row)][value][row["clocks"][delay]["class"] in ROBUST] += 1
    result = {}
    for target in groups:
        supported = defaultdict(list)
        eligible = 0
        for key, values in strata.items():
            positive = values.get(target, Counter())
            other = sum((v for k, v in values.items() if k != target), Counter())
            n = sum(positive.values())
            eligible += n
            if n and other:
                supported[key[0]].append((positive[True] / n, other[True] / sum(other.values()), n))
        adjusted = {day: [(a - b) for a, b, _ in cells] for day, cells in supported.items()}
        result[target] = {"paired_pattern_cells": eligible,
                          "overlap_pattern_cells": sum(n for cells in supported.values() for _, _, n in cells),
                          "overlap_strata": sum(len(cells) for cells in supported.values()),
                          "mean_reference_robust_rate": mean(mean(b for _, b, _ in v) for v in supported.values())
                          if supported else None, **blocks.evaluate(adjusted)}
    return result


def pattern_statistics(rows, features, blocks):
    result = []
    for target in ANALYSIS_SCOPES:
        for side in SIDES:
            eligible = [r for r in rows if r["side"] == side and scope(r, target)]
            grouped = defaultdict(list)
            for row in eligible:
                grouped[features[row["feature_id"]]["pattern"]].append(row)
            base = counts(eligible, "0")
            direction_robust = {r["feature_id"] for r in eligible if r["clocks"]["0"]["class"] in ROBUST}
            adjusted = {delay: contrasts(eligible, lambda r: features[r["feature_id"]]["pattern"], PATTERNS, blocks,
                                         delay=delay) for delay in ("0", "5", "10", "15")}
            for name in PATTERNS:
                cells = grouped[name]
                if not cells:
                    continue
                dates = {r["date"] for r in cells}
                distinct = {r["feature_id"] for r in cells}
                accepted = [r for r in cells if assessed_event(r)]
                accepted_times = {r["feature_id"] for r in accepted}
                robust_times = distinct & direction_robust
                events = [assessed_event(r) for r in accepted]
                robust_dates = {r["date"] for r in accepted if r["clocks"]["0"]["class"] in ROBUST}
                current = counts(cells, "0")
                result.append({"scope": target, "side": side, "pattern": name, **current,
                               "distinct_directional_timestamps": len(distinct), "assessable_timestamps": len(accepted_times),
                               "dates": len(dates), "assessable_dates": len({r["date"] for r in accepted}),
                               "robust_dates": len(robust_dates),
                               "robust_date_share_of_all_opened": share(len(robust_dates), len(blocks.dates)),
                               "robust_date_share_of_assessable_pattern_dates":
                                   share(len(robust_dates), len({r["date"] for r in accepted})),
                               "robust_timestamp_coverage": share(len(robust_times), len(direction_robust)),
                               "robust_cell_coverage": share(current["robust"], base["robust"]),
                               "baseline_missing_rate": share(len(cells) - len(events), len(cells)),
                               "pattern_history_missing_count": len(cells) if name == "missing_history" else 0,
                               "stop_loss_rate": share(sum(e["reason"] == "stop_loss" for e in events), len(events)),
                               "net_pnl_dollars": quantiles([e["net_pnl_dollars"] for e in events]),
                               "mae_dollars": quantiles([e["mae_dollars"] for e in events]),
                               "unconditional_reference_rate": base["paired_robust_rate"], **adjusted["0"][name],
                               "clock_sensitivity": {delay: {"rates": counts(cells, delay), "adjusted": lookup[name]}
                                                     for delay, lookup in adjusted.items() if delay != "0"}})
    holm([r for r in result if r["scope"] == "primary" and r["pattern"] != "missing_history"])
    return result


def forward_statistics(rows, features, future):
    result = []
    for target in ANALYSIS_SCOPES:
        included = [r for r in rows if scope(r, target)]
        by_policy = defaultdict(list)
        for row in included:
            by_policy[row["feature_id"], row["side"]].append(row)
        classes = clock_classes(included, "0")
        for side in SIDES:
            groups = defaultdict(list)
            for (fid, direction), population in classes.items():
                if side == direction:
                    groups[features[fid]["pattern"], population].append(fid)
                    groups["all_patterns", population].append(fid)
            for (name, population), ids in sorted(groups.items()):
                for horizon in map(str, HORIZONS):
                    observed = [fid for fid in ids if horizon in future[fid]]
                    factor = 1 if side == "PUT" else -1
                    adverse = side.lower() + "_adverse_bp"
                    moves = [future[fid][horizon]["change_bp"] for fid in observed]
                    stop_counts = [len([r for r in by_policy[fid, side]
                                        if assessed_event(r) and assessed_event(r)["reason"] == "stop_loss"])
                                   for fid in observed]
                    path_metrics = defaultdict(list)
                    for fid in observed:
                        timings = [r["horizons"][horizon] for r in by_policy[fid, side]
                                   if r["clocks"]["0"]["class"] == population and horizon in r["horizons"]]
                        for field in ("marked_mae_dollars", "constant_spot_and_iv_carry_dollars", "incremental_spot_dollars"):
                            values = [r[field] for r in timings if field in r]
                            if values:
                                path_metrics[field].append(median(values))
                    trend_aligned = []
                    recent_aligned = []
                    for fid, move in zip(observed, moves):
                        f = features[fid]
                        for values, key in ((trend_aligned, "prior_trend_25m_bp"), (recent_aligned, "return_5m_bp")):
                            if f[key] not in (0, None):
                                values.append(move * (1 if f[key] > 0 else -1))
                    result.append({"scope": target, "side": side, "pattern": name, "population": population,
                                   "horizon_minutes": horizon, "total_timestamps": len(ids), "observed": len(observed),
                                   "observed_sessions": len({fid.split("/")[0] for fid in observed}),
                                   "missing_intermediate_or_endpoint": len(ids) - len(observed),
                                   "subsequent_spx_change_bp": quantiles(moves),
                                   "trade_signed_spx_change_bp": quantiles([factor * v for v in moves]),
                                   "spx_change_aligned_prior_trend_bp": quantiles(trend_aligned),
                                   "spx_change_aligned_latest_move_bp": quantiles(recent_aligned),
                                   "underlying_adverse_bp": quantiles([future[fid][horizon][adverse] for fid in observed]),
                                   "timestamps_any_policy_stop": sum(n > 0 for n in stop_counts),
                                   **{field: quantiles(v) for field, v in path_metrics.items()}})
    return result


def return_profiles(rows, features):
    results = []
    for target in ANALYSIS_SCOPES:
        selected = [r for r in rows if scope(r, target)]
        classes = clock_classes(selected, "0")
        for side in SIDES:
            for population in POPULATIONS:
                ids = [fid for (fid, direction), tag in classes.items() if direction == side and tag == population]
                for field in SIGNED_RETURNS:
                    values = [features[fid][field] for fid in ids if features[fid][field] is not None]
                    results.append({"scope": target, "side": side, "population": population, "feature": field,
                                    "timestamps": len(ids), "sessions": len({fid.split("/")[0] for fid in ids}),
                                    "missing": len(ids) - len(values), **quantiles(values)})
    return results


def signed_bucket(value, bounds):
    if value is None:
        return None
    return sum(value > edge for edge in bounds)


def or_contexts(rows, features, blocks):
    margins, standardized = [], []
    for target in ANALYSIS_SCOPES:
        for side in SIDES:
            selected = [r for r in rows if scope(r, target) and r["side"] == side]
            for status in ("complete", "partial", "absent"):
                subset = [r for r in selected if features[r["feature_id"]]["opening_quality"] == status]
                groups = defaultdict(list)
                for row in subset:
                    f = features[row["feature_id"]]
                    width = f["or_width_bp"] if status == "complete" else f["partial_or_width_bp"]
                    flags = {"joint": [f["dynamic_or"], f["vwap_side"], f["vwap_slope"], f["recent_direction"]],
                             "width": [signed_bucket(width, (20, 40))],
                             "persistence": [f["outside_run_bars"]],
                             "returned_inside": [f["failed_up_seen"], f["failed_down_seen"]],
                             "pullback_retest": [f["pullback_seen"], f["retest_seen"]],
                             "stabilization": [f["pattern"] == "stabilization", f["dynamic_or"]]}
                    for name, values in flags.items():
                        groups[name, tuple(values)].append(row)
                for (name, values), group in groups.items():
                    margins.append({"scope": target, "side": side, "opening_quality": status, "dimension": name,
                                    "state": values, "timestamps": len({r["feature_id"] for r in group}),
                                    "sessions": len({r["date"] for r in group}),
                                    **counts(group, "0")})
                if status == "absent":
                    continue

                def refined(row):
                    feature = features[row["feature_id"]]
                    return (*key_controls(row), signed_bucket(feature["return_5m_bp"], (-10, -3, 3, 10)),
                            signed_bucket(feature["close_minus_vwap_bp"], (-20, -5, 5, 20)))

                def state(row):
                    f = features[row["feature_id"]]
                    return (f["dynamic_or"] if f["dynamic_or"] != "missing" and f["return_5m_bp"] is not None
                            and f["close_minus_vwap_bp"] is not None else None)

                for method, keys in (("time_configuration", key_controls), ("plus_market_context", refined)):
                    for delay in ("0", "15"):
                        adj = contrasts(subset, state, ("above", "inside", "below"), blocks, keys, delay=delay)
                        standardized.extend({"scope": target, "side": side, "opening_quality": status,
                                             "controls": method, "delay": delay, "position": name, **value}
                                            for name, value in adj.items())
    return margins, standardized
