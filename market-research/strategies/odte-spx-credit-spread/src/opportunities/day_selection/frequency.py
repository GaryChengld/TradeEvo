"""Prespecified frequency-matched subsampling and outcome-removal diagnostics."""

from collections import Counter, defaultdict
from itertools import product

import numpy as np

from context_signals.market import describe, segment
from market_context.analysis import CASES, SPREADS
from pattern_discovery.stats import chronology
from signal_experiments.metrics import chronological_pnl
from .ledger import BOOKS

N_DRAWS = 20_000
SEED = 20261205
METRICS = ("pnl", "expectancy", "win_rate", "profit_factor", "drawdown", "losing_streak")


def resolved(rows):
    return sorted((r for r in rows if r["resolved"]), key=lambda r: (r["day"], r["entry"]))


def pnl(trade):
    return trade["outcome"]["net_pnl_dollars"]


def grouping(row, ref):
    if ref == "R1":
        return "all"
    period = chronology(row["day"])
    return period if ref == "R2" else (period, segment(row["entry"]))


def samples(b, e04, ref, n=N_DRAWS, seed=SEED):
    bins = defaultdict(list)
    for i, row in enumerate(b):
        bins[grouping(row, ref)].append(i)
    counts = Counter(grouping(row, ref) for row in e04)
    support = [{"stratum": key, "available": len(bins.get(key, ())), "required": counts[key]}
               for key in sorted(set(counts) | set(bins))]
    if len(e04) < 20 or any(r["required"] > r["available"] for r in support):
        return None, support
    chosen = np.zeros((n, len(b)), dtype=bool)
    rng = np.random.default_rng(seed)
    for key in sorted(counts):
        pool = np.asarray(bins[key])
        selected = np.argsort(rng.random((n, len(pool))), axis=1)[:, :counts[key]]
        chosen[np.arange(n)[:, None], pool[selected]] = True
    return chosen, support


def outcomes(values, sampled):
    data = values[None, :] * sampled
    n = sampled.sum(axis=1)
    net = data.sum(axis=1)
    pos = np.maximum(data, 0).sum(axis=1)
    neg = -np.minimum(data, 0).sum(axis=1)
    pfs = np.divide(pos, neg, out=np.full_like(net, np.inf), where=neg != 0)
    pfs[(neg == 0) & (pos == 0)] = np.nan
    equity = np.cumsum(data, axis=1)
    peak = np.maximum.accumulate(np.maximum(equity, 0), axis=1)
    count = np.zeros(len(n), dtype=int)
    streak = count.copy()
    for i, value in enumerate(values):
        count = np.where(sampled[:, i], count + 1 if value < 0 else 0, count)
        streak = np.maximum(count, streak)
    return {"pnl": net, "expectancy": np.divide(net, n, out=np.full_like(net, np.nan), where=n > 0),
            "win_rate": np.divide((data > 0).sum(axis=1), n, out=np.full_like(net, np.nan), where=n > 0),
            "profit_factor": pfs, "drawdown": (peak - equity).max(axis=1),
            "losing_streak": streak}


def encoded(x):
    return "+inf" if np.isposinf(x) else None if np.isnan(x) else float(x)


def empirical(values, observed):
    keep = values[~np.isnan(values)]
    if not len(keep):
        return {"n": 0, "observed": encoded(observed)}
    summary = {"n": len(keep), "undefined": len(values) - len(keep), "no_loss": int(np.isposinf(keep).sum())}
    if np.isfinite(keep).all():
        summary.update(describe(keep.tolist()))
    else:
        ordered = np.sort(keep)
        for label, q in (("p05", .05), ("p25", .25), ("median", .5), ("p75", .75), ("p95", .95), ("p99", .99)):
            summary[label] = encoded(ordered[round(q * (len(ordered) - 1))])
    return {**summary, "observed": encoded(observed),
            "observed_midrank": None if np.isnan(observed) else
            float(((keep < observed).sum() + .5 * (keep == observed).sum()) / len(keep))}


def references(trades, indexed, dates, blocks, stream):
    summaries = []
    for spread, price in product(SPREADS, CASES):
        ledgers = {book: [r for day in dates for r in trades[(book, spread, price, 1, day)]] for book in BOOKS}
        b, e = (resolved(ledgers[book]) for book in BOOKS)
        observed = outcomes(np.array([pnl(r) for r in e]), np.ones((1, len(e)), dtype=bool))
        row = {"spread": spread, "pricing": price, "valid_b": len(b), "valid_e04": len(e), "scheduled": len(dates)}
        for ref in ("R1", "R2", "R3"):
            selected, support = samples(b, e, ref)
            stats = {**row, "reference": ref, "support": support, "supported": selected is not None, "draws": 0}
            if selected is not None:
                draws = outcomes(np.array([pnl(r) for r in b]), selected)
                stats.update(draws=N_DRAWS, seed=SEED,
                             metrics={k: empirical(v, observed[k][0]) for k, v in draws.items()})
                data = np.column_stack([draws[f] for f in METRICS])
                stream.write_matrix(spread, price, ref, data)
            summaries.append(stats)
        active_dates = {r["day"] for r in e}
        views = {}
        for book in BOOKS:
            by_day = {day: indexed[(book, spread, price, 1, day)] for day in dates if day in active_dates}
            keep = [r for r in resolved(ledgers[book]) if r["day"] in active_dates]
            net = sum(pnl(r) for r in keep)
            stats = outcomes(np.array([pnl(r) for r in keep]), np.ones((1, len(keep)), dtype=bool)) if keep else {}
            views[book] = {"resolved_trades": len(keep), "known_net": net, "per_scheduled_day": net / len(dates),
                           "metrics": {k: encoded(v[0]) for k, v in stats.items()},
                           "zeros_on_e04_dates": sum(r["trades"] == 0 for r in by_day.values()),
                           "unresolved_on_e04_dates": sum(r["unresolved"] > 0 for r in by_day.values()),
                           "floor": sum(r["pnl_floor"] for r in by_day.values()),
                           "ceiling": sum(r["pnl_ceiling"] for r in by_day.values())}
        diffs = {}
        for day in sorted(active_dates):
            left, right = (indexed[(book, spread, price, 1, day)]["day_pnl"] for book in BOOKS)
            if left is not None and right is not None:
                diffs[day] = right - left
        summaries.append({**row, "reference": "R4", "conditioned_dates": len(active_dates), "books": views,
                          "paired": blocks.paired(diffs)})
    return summaries


def cohort_payoff(rows):
    values = [pnl(r) for r in rows]
    pos, neg = sum(v for v in values if v > 0), -sum(v for v in values if v < 0)
    net, draw, streak = chronological_pnl(rows)
    return {"assessed": len(rows), "pnl": net, "expectancy": net / len(rows) if rows else None,
            "win_rate": sum(v > 0 for v in values) / len(rows) if rows else None,
            "profit_factor": pos / neg if neg else "+inf" if pos else None,
            "drawdown": draw, "losing_streak": streak}


def concentration(trades, dates):
    reports, curves, stresses = [], [], []
    for book, spread, price in product(BOOKS, SPREADS, CASES):
        key = {"variant": book, "spread": spread, "pricing": price}
        rows = resolved([r for day in dates for r in trades[(book, spread, price, 1, day)]])
        winners = sorted((r for r in rows if pnl(r) > 0), key=lambda r: (-pnl(r), r["day"], r["entry"]))
        losers = sorted((r for r in rows if pnl(r) < 0), key=lambda r: (pnl(r), r["day"], r["entry"]))
        net, gross = sum(map(pnl, rows)), sum(map(pnl, winners))
        limits = {}
        for n in (1, 3, 5, 10):
            subtotal = sum(map(pnl, winners[:n]))
            limits[str(n)] = {"count": len(winners[:n]), "winning_pnl": subtotal, "gross_win_share": subtotal / gross if gross else None,
                              "net_pnl_share": subtotal / net if net > 0 else None}
        reports.append({**key, "scenario": "all", "trade_distribution": describe(list(map(pnl, rows))),
                        "winner_contributions": limits, "largest_losses": [(r["day"], pnl(r)) for r in losers[:10]],
                        **cohort_payoff(rows)})
        for label, select in (("month", lambda d: d[:7]), ("period", chronology)):
            for tag in sorted({select(day) for day in dates}):
                sample = [r for r in rows if select(r["day"]) == tag]
                reports.append({**key, "scenario": label, "cohort": tag, **cohort_payoff(sample)})
        positions = {r["day"]: r for r in rows}
        balance = peak = 0.
        last_peak = 0
        peak_dd = 0
        for index, day in enumerate(dates, 1):
            row = positions.get(day)
            cash = pnl(row) if row else 0.
            balance += cash
            if balance >= peak:
                peak_dd = max(peak_dd, index - last_peak - 1)
                peak, last_peak = balance, index
            duration = index - last_peak
            peak_dd = max(peak_dd, duration)
            curves.append({**key, "day": day, "known_pnl": cash, "unresolved": any(
                not r["resolved"] for r in trades[(book, spread, price, 1, day)]),
                "cumulative": balance, "drawdown": peak - balance, "underwater_sessions": duration,
                "max_underwater_sessions": peak_dd})
        for n in (1, 3, 5):
            exclude = {r["day"] for r in winners[:n]}
            stresses.append({**key, "stress": "remove_winners", "removed": n,
                             **cohort_payoff([r for r in rows if r["day"] not in exclude])})
        for label, tags, tag_of in (("leave_session", dates, lambda d: d),
                                   ("leave_month", sorted({d[:7] for d in dates}), lambda d: d[:7])):
            for omitted in tags:
                stresses.append({**key, "stress": label, "removed": omitted,
                                 **cohort_payoff([r for r in rows if tag_of(r["day"]) != omitted])})
    return reports, curves, stresses
