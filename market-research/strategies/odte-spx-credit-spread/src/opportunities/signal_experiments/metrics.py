"""Block uncertainty, identification summaries, and independent variant performance."""

from collections import Counter, defaultdict
from math import erfc, sqrt
from statistics import mean

import numpy as np

from feature_analysis.association import quantiles, circular_weights
from pattern_discovery.stats import chronology, share

BOOK = ("variant", "side", "spread", "policy", "clock", "pricing", "cap")
OUTCOME_FIELDS = ("mae_dollars", "return_on_risk", "hold_minutes")


def key(row, fields=BOOK):
    return tuple(row[f] for f in fields)


def by_period(rows):
    groups = defaultdict(list)
    for row in rows:
        groups[chronology(row["day"])].append(row)
    return groups


class Blocks:
    def __init__(self, dates):
        self.dates = dates
        self.weights = circular_weights(len(dates))
        self.index = {d: i for i, d in enumerate(dates)}

    def paired(self, values):
        x = np.full(len(self.dates), np.nan)
        for date, v in values.items():
            x[self.index[date]] = v
        known = np.isfinite(x)
        if not known.any():
            return {"sessions": 0, "mean": None, "ci_low": None, "ci_high": None, "p_normal_block": None,
                    "chronology": {}}
        n = self.weights @ known
        x0 = np.nan_to_num(x)
        estimates = (self.weights @ x0)[n > 0] / n[n > 0]
        periods = defaultdict(list)
        for date, v in values.items():
            periods[chronology(date)].append(v)
        return {**estimate(x[known].mean(), estimates), "sessions": int(known.sum()),
                "chronology": {p: {"n": len(v), "mean": mean(v)} for p, v in periods.items()}}

    def rate_lift(self, rows):
        x = np.zeros((len(self.dates), 4))
        for r in rows:
            x[self.index[r["day"]]] = r["tp"], r["tp"] + r["fp"], r["tp"] + r["fn"], sum(
                r[k] for k in ("tp", "fp", "fn", "tn"))
        a, b, c, d = x.sum(axis=0)
        if not (b and d):
            return {"mean": None, "ci_low": None, "ci_high": None, "p_normal_block": None}
        aa, bb, cc, dd = (self.weights @ x).T
        valid = (bb > 0) & (dd > 0)
        return estimate(a / b - c / d, aa[valid] / bb[valid] - cc[valid] / dd[valid])


def estimate(value, draws):
    if not len(draws):
        return {"mean": float(value), "ci_low": None, "ci_high": None, "p_normal_block": None}
    low, high = np.quantile(draws, [.025, .975])
    sd = draws.std(ddof=1) if len(draws) > 1 else 0
    return {"mean": float(value), "ci_low": float(low), "ci_high": float(high),
            "p_normal_block": erfc(abs(value) / (sd * sqrt(2))) if sd else None}


def rate_summary(rows):
    tally = Counter()
    for r in rows:
        tally.update({k: r[k] for k in ("tp", "fp", "tn", "fn", "stable_hits", "stable_missed",
                     "signal_ticks", "ticks", "signal_days", "robust_day", "hit_day", "stable_zones", "zones_hit",
                     "baseline_assessed", "baseline_favorable", "raw_origins", "entry_cutoff", "pattern_failed",
                     "persistence_unknown", "overlap_strata", "overlap_candidate_signals")})
    tp, fp, tn, fn = (tally[k] for k in ("tp", "fp", "tn", "fn"))
    return {**tally, "days": len(rows), "paired_reference": tp + fp + tn + fn, "paired_signals": tp + fp,
            "robust_precision": share(tp, tp + fp), "stable_precision": share(tally["stable_hits"], tp + fp),
            "reference_robust_rate": share(tp + fn, tp + fp + tn + fn), "robust_recall": share(tp, tp + fn),
            "stable_recall": share(tally["stable_hits"], tally["stable_hits"] + tally["stable_missed"]),
            "false_positive_rate": share(fp, fp + tn), "false_negative_rate": share(fn, tp + fn),
            "zone_coverage": share(tally["zones_hit"], tally["stable_zones"]),
            "session_opportunity_capture": share(tally["hit_day"], tally["robust_day"]),
            "baseline_favorable_rate": share(tally["baseline_favorable"], tally["baseline_assessed"])}


def conditioned(rows):
    return {r["day"]: r["conditioned_signal_rate"] - r["conditioned_reference_rate"] for r in rows
            if r["conditioned_signal_rate"] is not None}


def signal_summary(days, blocks):
    groups = defaultdict(list)
    fields = ("variant", "side", "clock", "scope", "unit")
    for row in days:
        groups[key(row, fields)].append(row)
    result = []
    for tags, rows in groups.items():
        data = {**dict(zip(fields, tags)), **rate_summary(rows),
                "unconditional_lift": blocks.rate_lift(rows), "subperiods": {
                    p: rate_summary(v) for p, v in by_period(rows).items()}}
        if data["unit"] == "cell":
            used = [r for r in rows if r["conditioned_signal_rate"] is not None]
            data.update(conditioned_lift=blocks.paired(conditioned(used)),
                        conditioned_signal_rate=mean(r["conditioned_signal_rate"] for r in used) if used else None,
                        conditioned_reference_rate=mean(r["conditioned_reference_rate"] for r in used) if used else None)
        result.append(data)
    return result


def chronological_pnl(trades):
    seq = sorted((t for t in trades if t["resolved"]), key=lambda t: (t["day"], t["outcome"]["exit_second"]))
    pnl = peak = drawdown = 0
    streak = worst = 0
    for t in seq:
        value = t["outcome"]["net_pnl_dollars"]
        pnl += value
        peak = max(peak, pnl)
        drawdown = max(drawdown, peak - pnl)
        streak = streak + 1 if value < 0 else 0
        worst = max(worst, streak)
    return pnl, drawdown, worst


def performance(days, trades):
    good = [r for r in trades if r["resolved"]]
    pnl_items = [r["outcome"]["net_pnl_dollars"] for r in good]
    wins = [p for p in pnl_items if p > 0]
    losses = [-p for p in pnl_items if p < 0]
    pnl, dd, worst = chronological_pnl(trades)
    count = len(pnl_items)
    unresolved = len(trades) - count
    daily = quantiles([r["day_pnl"] for r in days if r["day_pnl"] is not None])
    observed = {k: quantiles([r["outcome"][k] for r in good]) for k in OUTCOME_FIELDS}
    sums = Counter()
    decisions = Counter()
    for r in days:
        decisions.update(r["attempt_decisions"])
        sums.update({k: r[k] for k in ("robust_hits", "stable_hits", "eligible_robust", "eligible_stable",
                                     "label_assessable_trades", "stable_zones", "zones_hit")})
    return {"trades": len(trades), "assessed_trades": count, "unresolved_trades": unresolved,
            "attempt_decisions": dict(decisions),
            "attempts_with_eligible_entry_mark": sum(r["attempts_with_eligible_entry_mark"] for r in days),
            "days": len(days), "trade_days": sum(r["trades"] > 0 for r in days),
            "assessed_trade_days": sum(r["assessed_trades"] > 0 for r in days),
            "zero_trade_days": sum(r["trades"] == 0 for r in days),
            "unresolved_days": sum(r["unresolved"] > 0 for r in days),
            "winning_trades": len(wins), "losing_trades": len(losses), "breakeven_trades": count - len(wins) - len(losses),
            "win_rate": share(len(wins), count), "average_win": mean(wins) if wins else None,
            "average_loss_magnitude": mean(losses) if losses else None,
            "win_loss_ratio": mean(wins) / mean(losses) if wins and losses else None,
            "profit_factor": share(sum(wins), sum(losses)), "expectancy": share(pnl, count),
            "assessed_pnl": pnl, "terminal_pnl_floor": sum(r["pnl_floor"] for r in days),
            "terminal_pnl_ceiling": sum(r["pnl_ceiling"] for r in days),
            "maximum_drawdown": dd, "maximum_consecutive_losses": worst,
            "stop_frequency": share(sum(t["outcome"]["reason"] == "stop_loss" for t in good), count),
            "target_frequency": share(sum(t["outcome"]["reason"] == "profit_target" for t in good), count),
            "daily_pnl": daily, "per_trade_pnl": quantiles(pnl_items), "tail_loss_magnitude": quantiles(losses),
            "entry_seconds": quantiles([r["entry"] for r in trades]),
            "exit_seconds": quantiles([r["outcome"]["exit_second"] for r in good]),
            **observed, **sums, "trade_robust_precision": share(sums["robust_hits"], sums["label_assessable_trades"]),
            "trade_robust_coverage": share(sums["robust_hits"], sums["eligible_robust"]),
            "trade_stable_zone_coverage": share(sums["zones_hit"], sums["stable_zones"])}


def paired_daily(rows, controls, blocks):
    by_date = {r["day"]: r for r in controls}
    pairs = [(r, by_date[r["day"]]) for r in rows]
    diffs = {a["day"]: a["day_pnl"] - b["day_pnl"] for a, b in pairs
             if a["day_pnl"] is not None and b["day_pnl"] is not None}
    return {**blocks.paired(diffs), "possible_dates": len(pairs), "resolved_share": share(len(diffs), len(pairs)),
            "sum_delta_floor": sum(a["pnl_floor"] - b["pnl_ceiling"] for a, b in pairs),
            "sum_delta_ceiling": sum(a["pnl_ceiling"] - b["pnl_floor"] for a, b in pairs)}


def performance_summary(all_days, trades, variants, blocks, core_end):
    buckets = defaultdict(list)
    sessions = defaultdict(list)
    for row in trades:
        buckets[key(row)].append(row)
    for row in all_days:
        sessions[key(row), row["scope"]].append(row)
    out = []
    for (tags, scope), rows in sessions.items():
        cumulative = peak = 0
        for row in rows:
            cumulative += row["assessed_pnl"]
            peak = max(peak, cumulative)
            row["assessed_running_pnl"] = cumulative
            row["assessed_daily_drawdown"] = peak - cumulative
        selected = buckets[tags]
        if scope == "core":
            selected = [r for r in selected if r["entry"] < core_end]
        by_day = defaultdict(list)
        for row in selected:
            by_day[row["day"]].append(row)
        meta = dict(zip(BOOK, tags))
        summary = {**meta, "scope": scope, **performance(rows, selected), "subperiods": {
            period: performance(group, [t for r in group for t in by_day[r["day"]]])
            for period, group in by_period(rows).items()}}
        if tags[0] in variants:
            controls = sessions[(variants[tags[0]], *tags[1:]), scope]
            summary["paired_vs_time_control"] = paired_daily(rows, controls, blocks)
            if tags[0].startswith("E04"):
                summary["paired_vs_E01"] = paired_daily(rows, sessions[("E01", *tags[1:]), scope], blocks)
        out.append(summary)
    return out


def delay_summary(records):
    groups = defaultdict(list)
    for r in records:
        fields = r["variant"], r["clock"], r["spread"], r["policy"]
        groups[fields, "all_raw"].append(r)
        if r["episode_origin"]:
            groups[fields, "rearmed_origins"].append(r)
    out = []
    for ((exp, clock, spread, policy), cohort), rows in groups.items():
        from pattern_discovery.stats import ROBUST
        joint = [r for r in rows if r["origin_label"] is not None and r["execution_label"] is not None]
        old = [r for r in rows if r["origin_label"] in ROBUST]
        retained = sum(r["execution_label"] in ROBUST for r in old)
        fields = ["baseline_pnl_change", "conservative_pnl_change", "baseline_credit_change",
                  "conservative_credit_change", "baseline_mae_change", "conservative_mae_change"]
        out.append({"variant": exp, "clock": clock, "spread": spread, "policy": policy, "cohort": cohort,
                    "origins": len(rows), "joint_label_assessment": len(joint), "origin_robust": len(old),
                    "origin_robust_retained": retained, "retention": share(retained, len(old)),
                    "reason_counts": dict(Counter(r["status"] for r in rows)),
                    **{field: quantiles([r[field] for r in rows if r[field] is not None]) for field in fields}})
    return out
