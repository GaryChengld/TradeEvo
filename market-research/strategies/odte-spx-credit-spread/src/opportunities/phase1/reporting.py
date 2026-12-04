"""Summarize candidates without treating overlapping opportunities as account returns."""

from collections import Counter, defaultdict
import csv
import gzip
import io
import json
from statistics import median

from .data import clock, label


def json_text(value):
    return json.dumps(value, ensure_ascii=True, allow_nan=False, separators=(",", ":"))


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=True, allow_nan=False, indent=2) + "\n", encoding="utf-8")


def write_rows(path, rows, fields):
    with path.open("w", newline="", encoding="utf-8") as output:
        writer = csv.DictWriter(output, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: json_text(value) if isinstance(value, (dict, list)) else value
                             for key, value in row.items()})


def write_candidates(path, rows, run_id):
    with path.open("wb") as output, gzip.GzipFile(fileobj=output, mode="wb", filename="", mtime=0) as compressed:
        with io.TextIOWrapper(compressed, encoding="utf-8", newline="\n") as text:
            for row in rows:
                text.write(json_text({"run_id": run_id, **row}) + "\n")


def distribution(values):
    values = sorted(value for value in values if value is not None)
    if not values:
        return {"n": 0}

    def quantile(q):
        pos = q * (len(values) - 1)
        low = int(pos)
        return values[low] + (values[min(low + 1, len(values) - 1)] - values[low]) * (pos - low)

    return {"n": len(values), "min": values[0], "p25": quantile(.25), "median": median(values),
            "p75": quantile(.75), "max": values[-1]}


def adjacent(records, step, time_key):
    if not records:
        return
    group = [records[0]]
    for record in records[1:]:
        if time_key(record) - time_key(group[-1]) != step:
            yield group
            group = []
        group.append(record)
    yield group


def outcome(row, scenario, policy):
    result = row["scenarios"].get(scenario, {})
    if policy == "oracle":
        return result.get("oracle"), result.get("oracle_status", "unassessable")
    return result.get("fixed", {}).get(policy), result.get("fixed_status", {}).get(policy, "unassessable")


def mode(policy):
    return "oracle" if policy == "oracle" else "fixed"


def window_records(rows, config):
    step = config["entry_step_minutes"] * 60
    policies = ["oracle", *(policy["id"] for policy in config["policies"])]
    favorable = defaultdict(list)
    by_entry = defaultdict(list)
    for row in rows:
        side = row["direction"]
        by_entry[side, row["entry_second"]].append(row)
        for policy in policies:
            result, status = outcome(row, "baseline", policy)
            if status == "favorable":
                favorable[side, row["spread_id"], policy].append((row, result))

    windows = []
    isolated = []
    for (side, spread, policy), candidates in favorable.items():
        for group in adjacent(candidates, step, lambda item: item[0]["entry_second"]):
            start, end = group[0][0], group[-1][0]
            profits = [event["net_pnl_dollars"] for _, event in group]
            middle = median(profits)
            rep_row, rep_event = min(group, key=lambda item: (abs(item[1]["net_pnl_dollars"] - middle),
                                                              item[0]["entry_second"]))
            best = max(group, key=lambda item: item[1]["net_pnl_dollars"])
            worst = min(group, key=lambda item: item[1]["net_pnl_dollars"])
            size = len(group)
            by_scenario = {
                scenario["id"]: sum(outcome(row, scenario["id"], policy)[1] == "favorable" for row, _ in group) / size
                for scenario in config["scenarios"]
            }
            by_policy = {
                name: sum(outcome(row, "baseline", name)[1] == "favorable" for row, _ in group) / size
                for name in policies
            }
            by_spread = {
                spec["id"]: sum(outcome(other, "baseline", policy)[1] == "favorable"
                                for row, _ in group for other in by_entry[side, row["entry_second"]]
                                if other["spread_id"] == spec["id"]) / size
                for spec in config["spreads"]
            }
            targets = {}
            stops = {}
            for threshold in config["profit_targets"]:
                targets[str(threshold)] = sum(
                    (hit := row["scenarios"]["baseline"].get("profit_targets_minutes", {}).get(str(threshold)))
                    is not None and hit <= event["hold_minutes"] for row, event in group) / size
            for threshold in config["loss_thresholds"]:
                stops[str(threshold)] = sum(
                    (hit := row["scenarios"]["baseline"].get("loss_thresholds_minutes", {}).get(str(threshold)))
                    is not None and hit <= event["hold_minutes"] for row, event in group) / size
            window = {
                "date": start["date"], "direction": side, "spread_id": spread, "mode": mode(policy),
                "policy": policy, "entry_start_et": start["entry_et"], "entry_end_et": end["entry_et"],
                "entry_span_minutes": (end["entry_second"] - start["entry_second"]) / 60,
                "eligible_entries": size, "representative_entry_et": rep_row["entry_et"],
                "representative_entry_second": rep_row["entry_second"], "representative_exit_et": rep_event["exit_et"],
                "representative_exit_second": rep_event["exit_second"], "representative_exit_reason": rep_event["reason"],
                "representative_net_pnl_dollars": rep_event["net_pnl_dollars"],
                "representative_mae_dollars": rep_event["mae_dollars"],
                "best_entry_et": best[0]["entry_et"], "worst_entry_et": worst[0]["entry_et"],
                "worst_net_pnl_dollars": worst[1]["net_pnl_dollars"], "median_net_pnl_dollars": middle,
                "exit_start_et": label(min(event["exit_second"] for _, event in group)),
                "exit_end_et": label(max(event["exit_second"] for _, event in group)),
                "net_pnl_dollars": distribution(profits),
                "mae_dollars": distribution(event["mae_dollars"] for _, event in group),
                "holding_minutes": distribution(event["hold_minutes"] for _, event in group),
                "return_on_risk": distribution(event["return_on_risk"] for _, event in group),
                "return_on_credit": distribution(event["return_on_credit"] for _, event in group),
                "entry_spx": rep_row["entry_spx"], "distance_to_short_points": rep_row["distance_to_short_points"],
                "profit_target_attainment_within_hold": targets, "stop_threshold_attainment_within_hold": stops,
                "fixed_policy_stop_rate": (sum(event["reason"] == "stop_loss" for _, event in group) / size)
                if policy != "oracle" else None,
                "spread_favorable_fractions": by_spread, "policy_favorable_fractions": by_policy,
                "scenario_favorable_fractions": by_scenario,
                "pricing_sensitive": any(rate < 1 for name, rate in by_scenario.items() if name != "baseline"),
            }
            (windows if size >= config["quality"]["minimum_window_observations"] else isolated).append(window)
    ordering = lambda row: (row["mode"], row["direction"], row["entry_start_et"], row["spread_id"], row["policy"])
    return sorted(windows, key=ordering), sorted(isolated, key=ordering)


def select_representatives(windows):
    ranked = sorted(windows, key=lambda row: (
        -row["scenario_favorable_fractions"].get("conservative", 0),
        -row["eligible_entries"], -row["return_on_risk"]["median"],
        row["representative_entry_second"], row["mode"], row["direction"], row["spread_id"], row["policy"],
    ))
    selected = []
    for window in ranked:
        start, end = window["representative_entry_second"], window["representative_exit_second"]
        if all(end <= prior["representative_entry_second"] or start >= prior["representative_exit_second"]
               for prior in selected):
            selected.append(window)
        if len(selected) == 2:
            break
    return sorted(selected, key=lambda row: row["representative_entry_second"])


def periods(rows, config):
    grouped = defaultdict(list)
    for row in rows:
        for policy in ("oracle", *(spec["id"] for spec in config["policies"])):
            grouped[row["direction"], mode(policy), row["entry_second"]].append(outcome(row, "baseline", policy)[1])
    result = {}
    for direction in ("PUT", "CALL"):
        for name in ("oracle", "fixed"):
            series = {
                stamp: ("unfavorable" if "unfavorable" in statuses else "unassessable")
                for (side, kind, stamp), statuses in grouped.items()
                if side == direction and kind == name and "favorable" not in statuses
            }
            for quality in ("unfavorable", "unassessable"):
                result[f"{direction}_{name}_{quality}"] = [
                    {"start_et": label(interval[0]), "end_et": label(interval[-1]), "count": len(interval)}
                    for interval in adjacent(sorted(stamp for stamp, status in series.items() if status == quality),
                                             config["entry_step_minutes"] * 60, lambda stamp: stamp)
                ]
    return result


class Summary:
    def __init__(self, config):
        self.config = config
        self.daily = []
        self.windows = []
        self.representatives = []
        self.outcomes = defaultdict(Counter)
        self.sensitivity = defaultdict(Counter)
        self.metrics = defaultdict(lambda: defaultdict(list))
        self.bins = defaultdict(set)

    def observe(self, day, rows, windows, isolated, reps, scans, inventory):
        policies = ["oracle", *(policy["id"] for policy in self.config["policies"])]
        counts = defaultdict(Counter)
        for row in rows:
            for policy in policies:
                name, side = mode(policy), row["direction"]
                base_event, base_status = outcome(row, "baseline", policy)
                key = (name, side)
                counts[key][base_status] += 1
                self.outcomes[key][base_status] += 1
                if base_event is not None:
                    counts[key]["valued_outcomes"] += 1
                    self.outcomes[key]["valued_outcomes"] += 1
                    self.outcomes[key][base_event["reason"]] += 1
                    for metric in ("net_pnl_dollars", "mae_dollars", "hold_minutes", "return_on_risk"):
                        self.metrics[key][metric].append(base_event[metric])
                for scenario in self.config["scenarios"]:
                    event, status = outcome(row, scenario["id"], policy)
                    sensitivity = self.sensitivity[name, side, row["spread_id"], policy, scenario["id"]]
                    sensitivity[status] += 1
                    if event is not None:
                        sensitivity["valued_outcomes"] += 1
                        sensitivity[f"exit_{event['reason']}"] += 1
                        sensitivity["net_pnl_sum_for_mean"] += event["net_pnl_dollars"]
                    if base_status == "favorable":
                        sensitivity["baseline_favorable"] += 1
                        sensitivity["baseline_favorable_retained"] += status == "favorable"
        for window in windows:
            lo = clock(window["entry_start_et"][:5]) // 1800
            hi = clock(window["entry_end_et"][:5]) // 1800
            for slot in range(lo, hi + 1):
                self.bins[window["mode"], window["direction"], slot].add(day)
        self.windows.extend(windows)
        self.representatives.extend(reps)
        counts_json = {f"{name}_{side.lower()}": dict(counts[name, side])
                       for name in ("oracle", "fixed") for side in ("PUT", "CALL")}
        candidates = Counter(row["direction"] for row in rows if row["assessment"] == "valued")
        daily = {
            "date": day, **scans, "close_et": inventory["session_close_et"],
            "missing_candles": len(inventory["missing_candle_labels"]),
            "missing_vix_marks": len(inventory["vix_unavailable_marks"]),
            "data_incomplete": bool(inventory["missing_candle_labels"] or inventory["vix_unavailable_marks"]),
            "evaluated_put_candidates": candidates["PUT"], "evaluated_call_candidates": candidates["CALL"],
            "scheduled_candidates": len(rows), "isolated_favorable_entries": len(isolated),
            "representatives": len(reps),
            **{f"{name}_{side.lower()}_windows": sum(w["mode"] == name and w["direction"] == side for w in windows)
               for name in ("oracle", "fixed") for side in ("PUT", "CALL")},
            **{f"{name}_{side.lower()}_{status}": counts[name, side][status]
               for name in ("oracle", "fixed") for side in ("PUT", "CALL")
               for status in ("favorable", "unfavorable", "unassessable")},
        }
        self.daily.append(daily)
        return counts_json, daily

    def finish(self, directory, run_id, scope):
        modes = ("oracle", "fixed")
        sides = ("PUT", "CALL")
        windows = [{"run_id": run_id, **row} for row in self.windows]
        reps = [{"run_id": run_id, **row} for row in self.representatives]
        daily = [{"run_id": run_id, **row} for row in self.daily]
        window_fields = (
            "run_id", "date", "direction", "spread_id", "mode", "policy", "entry_start_et", "entry_end_et",
            "entry_span_minutes", "eligible_entries", "representative_entry_et", "representative_entry_second",
            "representative_exit_et", "representative_exit_second", "representative_exit_reason",
            "representative_net_pnl_dollars", "representative_mae_dollars", "best_entry_et", "worst_entry_et",
            "worst_net_pnl_dollars", "median_net_pnl_dollars", "exit_start_et", "exit_end_et", "net_pnl_dollars",
            "mae_dollars", "holding_minutes", "return_on_risk", "return_on_credit", "entry_spx",
            "distance_to_short_points", "profit_target_attainment_within_hold", "stop_threshold_attainment_within_hold",
            "fixed_policy_stop_rate", "spread_favorable_fractions", "policy_favorable_fractions",
            "scenario_favorable_fractions", "pricing_sensitive",
        )
        write_rows(directory / "opportunity_windows.csv", windows, window_fields)
        write_rows(directory / "representative_daily_opportunities.csv", reps, window_fields)
        write_rows(directory / "daily_opportunity_summary.csv", daily, tuple(daily[0]) if daily else ("run_id", "date"))
        bins = [
            {"run_id": run_id, "mode": name, "direction": side, "bin_et": label(slot * 1800),
             "days_with_window": len(self.bins[name, side, slot]), "analyzed_days": len(daily),
             "day_fraction": len(self.bins[name, side, slot]) / len(daily) if daily else None}
            for name in modes for side in sides for slot in range(
                clock(self.config["session_open"]) // 1800, clock(self.config["session_close"]) // 1800)
        ]
        write_rows(directory / "intraday_opportunity_distribution.csv", bins, tuple(bins[0]))
        sensitivities = []
        for (name, side, spread, policy, scenario), count in sorted(self.sensitivity.items()):
            valued = count["valued_outcomes"]
            sensitivities.append({
                "run_id": run_id, "mode": name, "direction": side, "spread_id": spread, "policy": policy,
                "scenario": scenario, "favorable": count["favorable"], "unfavorable": count["unfavorable"],
                "unassessable": count["unassessable"], "valued_outcomes": valued,
                "mean_net_pnl_of_overlapping_candidates": count["net_pnl_sum_for_mean"] / valued if valued else None,
                "baseline_favorable": count["baseline_favorable"],
                "baseline_favorable_retained": count["baseline_favorable_retained"],
                "exit_counts": {key.removeprefix("exit_"): value for key, value in count.items()
                                if key.startswith("exit_")},
            })
        write_rows(directory / "pricing_sensitivity_summary.csv", sensitivities,
                   tuple(sensitivities[0]) if sensitivities else ("run_id", "mode", "direction"))
        summary = {
            "run_id": run_id, **scope,
            "analyzed_days": len(daily), "incomplete_analyzed_days": sum(row["data_incomplete"] for row in daily),
            "complete_analyzed_days": sum(not row["data_incomplete"] for row in daily),
            "scheduled_entry_timestamps": sum(row["scheduled_entry_timestamps"] for row in daily),
            "priced_entry_timestamps": sum(row["candidate_entry_timestamps_with_pricing_inputs"] for row in daily),
            "scheduled_candidates": sum(row["scheduled_candidates"] for row in daily),
            "evaluated_put_candidates": sum(row["evaluated_put_candidates"] for row in daily),
            "evaluated_call_candidates": sum(row["evaluated_call_candidates"] for row in daily),
            "windows": len(windows), "isolated": sum(row["isolated_favorable_entries"] for row in daily),
            "days_with_any_window": len({row["date"] for row in windows}),
            "days_without_any_window": len(daily) - len({row["date"] for row in windows}),
            "representative_opportunities": len(reps),
            "mode_summaries": {},
        }
        for name in modes:
            mode_windows = [row for row in windows if row["mode"] == name]
            by_side = {}
            for side in sides:
                side_windows = [row for row in mode_windows if row["direction"] == side]
                by_side[side] = {
                    "windows": len(side_windows), "days_with_window": len({row["date"] for row in side_windows}),
                    "candidate_outcomes": dict(self.outcomes[name, side]),
                    "candidate_distributions": {
                        metric: distribution(values) for metric, values in self.metrics[name, side].items()},
                    "window_duration_minutes": distribution(row["entry_span_minutes"] for row in side_windows),
                    "median_window_holding_minutes": distribution(row["holding_minutes"]["median"] for row in side_windows),
                }
            days = len({row["date"] for row in mode_windows})
            summary["mode_summaries"][name] = {
                "windows": len(mode_windows), "days_with_window": days,
                "days_without_window": len(daily) - days, "sides": by_side,
            }
        write_json(directory / "summary.json", summary)
        return summary
