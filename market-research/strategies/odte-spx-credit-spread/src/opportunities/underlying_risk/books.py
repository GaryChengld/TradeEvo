"""Describe actual admission order and selected afternoon positions in frozen books."""

from collections import Counter, defaultdict
from itertools import groupby

from feature_analysis.association import quantiles
from formation_diagnosis.structure import signed, underlying
from pattern_discovery.stats import share
from phase1.data import clock
from realistic_exit.book_report import BOOK, payoff
from signal_experiments.metrics import chronological_pnl
from underlying_risk.market import CORE, END, START

CHECKPOINTS = tuple(map(clock, ("12:00", "13:00", "14:00", "15:00")))
CONTEXT = ("range_15m_bp", "return_5m_bp", "return_30m_bp", "near_boundary_bp", "close_minus_vwap_bp")


def key(row):
    return tuple(row[k] for k in BOOK)


def ordered(trades):
    for _, entries in groupby(sorted(trades, key=lambda row: (row["day"], key(row), row["entry"])),
                              key=lambda row: (row["day"], key(row))):
        previous = None
        for number, trade in enumerate(entries, 1):
            if (number > trade["cap"] or not START <= trade["entry"] < END or
                    (previous is not None and (not previous["resolved"] or
                                               previous["outcome"]["exit_second"] > trade["entry"]))):
                raise ValueError("archived entry order, overlap or trade cap differs")
            yield trade, number
            previous = trade


def checkpoint_state(trade, wall):
    risk = trade["risk"]
    if wall == CHECKPOINTS[-1]:
        if risk["proxy_exit"]:
            return "confirmed"
        if risk["unresolved_cutoff"]:
            return "unresolved"
        return None
    if not risk["open_at"][str(wall)]:
        return None
    return "confirmed" if trade["resolved"] else "unresolved"


def checkpoint_paths(observations):
    grid = {r["nominal"]: r for r in observations}
    last = max(t for t, row in grid.items() if row["candle"])
    result = {}
    for wall in CHECKPOINTS[:-1]:
        nominal = max((t for t, r in grid.items() if r["at"] < wall), default=0)
        if nominal and nominal < last:
            duration = (last - nominal) // 60
            result[wall] = underlying(grid, nominal, duration).get(str(duration))
    return result


def augment(data, trades, rows):
    checkpoints = checkpoint_paths(data["observations"])
    for trade, position in ordered(trades):
        market = rows[trade["entry"]]
        info = {"day": trade["day"], "entry": trade["entry"], "candidate_id": trade["candidate_id"],
                **{field: trade[field] for field in BOOK}, "position": position,
                "resolved": trade["resolved"], "outcome": trade["outcome"], "origin": trade["origin"],
                "bounds": [trade["bound_low"], trade["bound_high"]], "class": trade["retrospective_class"],
                "short": trade["short"], "context": {field: market[field] for field in CONTEXT},
                "or_state": market["or_state"], "repeated": market["repeated"],
                "path_30": market["paths"].get("30"), "path_90": market["paths"].get("90"),
                "path_120": market["paths"].get("120"), "path_deadline": market["paths"].get("deadline")}
        payout = trade["outcome"]
        if payout and payout["exit_second"] > trade["risk"]["liquidation_proxy"]:
            raise ValueError("archived trade has a post-proxy exit")
        if trade["policy_key"] == "D":
            info["afternoon"] = {str(wall): {"state": state, "path": checkpoints.get(wall),
                                             "gamma": trade.get("gamma", {}).get(str(wall))}
                                 for wall in CHECKPOINTS if (state := checkpoint_state(trade, wall))}
        yield info


def outcomes(rows):
    events = [r["outcome"] for r in rows if r["resolved"]]
    return {"positions": len(rows), "days": len({r["day"] for r in rows}), "unresolved": len(rows) - len(events),
            **payoff([r["net_pnl_dollars"] for r in events]),
            "modeled_mae_dollars": quantiles([r["mae_dollars"] for r in events]),
            "holding_minutes": quantiles([r["hold_minutes"] for r in events]),
            "exit_reasons": dict(Counter(r["reason"] for r in events))}


def path_measures(rows, feature, side, strike=False):
    paths = [(r, r.get(feature)) for r in rows if r.get(feature)]
    data = [signed(path, side, r["short"] if strike else None) for r, path in paths]
    strikes = [r["strike_penetrated"] for r in data if r["strike_penetrated"] is not None]
    return {"assessable": len(data), "path_days": len({r["day"] for r, _ in paths}),
            "strike_support": len(strikes), "strike_rate": share(sum(strikes), len(strikes)),
            **{metric: quantiles([r[metric] for r in data]) for metric in
               ("adverse_bp", "favorable_bp", "signed_return_bp")}}


def book_statistics(trades, dates):
    by_book = defaultdict(list)
    for row in trades:
        by_book[key(row)].append(row)
    for book, rows in sorted(by_book.items()):
        meta = dict(zip(BOOK, book))
        for scope, sample in (("primary", rows), ("core", [r for r in rows if r["entry"] < CORE])):
            _, drawdown, _ = chronological_pnl(sample)
            buckets = {"all": sample, "first": [r for r in sample if r["position"] == 1]}
            if meta["cap"] == 2:
                buckets["actual_second"] = [r for r in sample if r["position"] == 2]
            for cohort, group in buckets.items():
                yield {"scope": scope, "cohort": cohort, **meta, **outcomes(group),
                       "no_trade_dates": len(dates) - len({r["day"] for r in group}),
                       "book_drawdown_resolved": drawdown if cohort == "all" else None,
                       "market_paths": {h: path_measures(group, f"path_{h}", meta["side"], strike=True)
                                        for h in ("30", "90", "120", "deadline")}}


def afternoon_statistics(trades):
    groups = defaultdict(list)
    for row in trades:
        if row["policy_key"] != "D":
            continue
        groups[key(row), "entry", "all"].append(row)
        for wall, item in row["afternoon"].items():
            groups[key(row), wall, item["state"]].append(row)
    for (book, wall, state), rows in sorted(groups.items()):
        meta = dict(zip(BOOK, book))
        paths = [{**r, "path_after_wall": r["afternoon"].get(wall, {}).get("path")} for r in rows]
        yield {**meta, "checkpoint": wall, "state": state, **outcomes(rows),
               "opening_complete": sum(r["or_state"] == "complete" for r in rows),
               "repeated_entry": sum(r["repeated"] is True for r in rows),
               "repeated_entry_known": sum(r["repeated"] is not None for r in rows),
               "entry_context": {k: quantiles([r["context"][k] for r in rows]) for k in CONTEXT},
               "entry_to_deadline_spx": path_measures(rows, "path_deadline", meta["side"], strike=True),
               "checkpoint_to_deadline_spx": path_measures(paths, "path_after_wall", meta["side"], strike=True),
               "modeled_gamma": quantiles([r["afternoon"].get(wall, {}).get("gamma") for r in rows])}
