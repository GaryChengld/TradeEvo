"""H5 limited screening: possible spot-excursion crossings of the stop and target levels inside five-minute bars while a RUN-001 position
is open. EXPLORATORY - NOT CONFIRMED, MODEL-PRICED.

This is a FIXED-VIX SPOT-EXCURSION SCREENING and nothing more. For each bar that closes at a mark m while a position is open, the held
spread is priced by the existing model at the bar's HIGH and at its LOW, each with the VIX of the bar-close mark m (the only VIX the
files give). If the adjusted debit at either extreme is at or beyond the stop level (2.00 x credit) the stop level "may have been
crossed"; at or below the target level (0.30 x credit), the target level "may have been crossed". It is not an option-price bound:
the VIX, and so the model value, moved inside the bar in a way the files do not show, and spot can touch its extremes in either order.
No touch order, fill, intrabar volatility, exit or P&L is inferred, and no original result is replaced.
"""
from collections import Counter, namedtuple
from decimal import Decimal as D
from pathlib import Path

from . import economic as E
from . import economic_run as R
from .calendar import Session
from .data import extract_raw, validate

LABEL = R.LABEL
Bar = namedtuple("Bar", "high low close vix")
SCENARIOS = {s.name: s for s in E.SCENARIOS}


# ---------------------------------------------------------------------------------------------------------------------
# Bars (approved channels only: candle open/high/low/close and the VIX time series; nothing is imputed)

def bar_day(raw_dir, day):
    """(bars, reasons) for one day. ``bars`` maps a mark minute to Bar(high, low, close, vix) when the bar and the same-time VIX are both
    usable under the registered rules; ``reasons`` maps every other mark minute (09:35 to 15:50) to why it is unusable. A missing file
    makes every mark unusable. Dates after the research cutoff are refused."""
    if day > R.LAST_ALLOWED_DATE:
        raise PermissionError(f"{day} is after {R.LAST_ALLOWED_DATE}; those dates stay sealed")
    marks = range(R.FIRST_MARK, E.DELAYED_LAST + 1, E.GRID)
    path = Path(raw_dir) / f"{day}.json"
    if not path.exists():
        return {}, {m: "SOURCE_FILE_MISSING" for m in marks}
    bars_raw, vix_raw = extract_raw(path.read_bytes())
    prefix = validate(Session(day), E.DELAYED_LAST, bars_raw, vix_raw)
    bars, reasons = {}, {}
    for m in marks:
        b, v = prefix.bars.get(m), prefix.vix.get(m)
        if b is None or b.status != "AVAILABLE":
            reasons[m] = "BAR_" + (b.status if b else "ABSENT")
        elif v is None or v.status != "AVAILABLE":
            reasons[m] = "VIX_" + (v.status if v else "ABSENT")
        else:
            _, high, low, close = b.accepted
            bars[m] = Bar(high, low, close, v.accepted[0])
    return bars, reasons


def market_from_bars(bars):
    """The (close, vix) market view the original run used, derived from the same bars."""
    return {day: {m: (b.close, b.vix) for m, b in by_minute.items()} for day, by_minute in bars.items()}


# ---------------------------------------------------------------------------------------------------------------------
# Pricing requests at the bar extremes

def extreme_id(day, minute, option, strike, which):
    return f"{day}|{minute}|{option}|{strike}|{which}"


def extreme_requests(entries, bars):
    """One leg request per (spread leg, bar, extreme) from the bar after the spread's earliest entry through the 15:45 mark, only where
    the bar and VIX are usable. The spot is the bar's high (H) or low (L); the VIX is the bar-close VIX."""
    earliest = {}
    for item in entries:
        key = R.spread_key(item)
        earliest[key] = min(earliest.get(key, item.minute), item.minute)
    requests = {}
    for key, minute0 in sorted(earliest.items()):
        day, side, short, long = key
        for minute in range(max(minute0 + E.GRID, R.FIRST_MARK), E.DEADLINE + 1, E.GRID):
            bar = bars[day].get(minute)
            if bar is None:
                continue
            for strike in (short, long):
                for which, spot in (("H", bar.high), ("L", bar.low)):
                    rid = extreme_id(day, minute, R.OPTION_TYPE[side], strike, which)
                    requests[rid] = {"id": rid, "minute": minute, "type": R.OPTION_TYPE[side], "strike": str(strike), "spot": str(spot), "vix": str(bar.vix)}
    return list(requests.values())


# ---------------------------------------------------------------------------------------------------------------------
# Screening one trade

def screen(entry, scenario, result, bars, reasons, values):
    """Facts about the bars that close while one trade is open (marks T+5 through the exit mark, or through 15:45 for a deadline exit or an
    unresolved trade). A bar that closes at a STOP or TARGET exit is the exit bar and is reported separately: its opposite level is the
    only question it can raise. Bars with no usable candle or VIX, or whose model value cannot be formed, are unassessable and never
    imputed. ``result`` is the original RUN-001 result and is not changed. ``bars`` and ``reasons`` map a day to its per-mark data."""
    credit = result.credit
    stop_level, target_level = E.STOP_MULTIPLE * credit, E.TARGET_FRACTION * credit
    resolved = result.status == "RESOLVED"
    end = result.trigger_minute if resolved else E.DEADLINE
    exit_bar = end if resolved and result.reason in ("STOP", "TARGET") else None
    option = R.OPTION_TYPE[entry.side]
    c = Counter()
    unassessable = Counter()
    first_stop = first_target = None
    exit_opposite = None
    for minute in range(entry.minute + E.GRID, end + 1, E.GRID):
        c["bars_open"] += 1
        bar = bars[entry.day].get(minute)
        if bar is None:
            unassessable[reasons.get(entry.day, {}).get(minute, "UNKNOWN")] += 1
            continue
        marks = [E.make_mark(minute, values.get(extreme_id(entry.day, minute, option, entry.short_strike, which)),
                             values.get(extreme_id(entry.day, minute, option, entry.long_strike, which))) for which in ("H", "L")]
        if any(m.state != "VALID" for m in marks):
            unassessable["PRICING_" + "_".join(sorted({m.state for m in marks if m.state != "VALID"}))] += 1
            continue
        debits = [scenario.debit(m.value)[0] for m in marks]
        stop_possible = max(debits) >= stop_level - E.TOL
        target_possible = min(debits) <= target_level + E.TOL
        if minute == exit_bar:
            c["exit_bar_assessable"] += 1
            exit_opposite = target_possible if result.reason == "STOP" else stop_possible
            continue
        c["bars_assessable"] += 1
        c["stop_possible_bars"] += stop_possible
        c["target_possible_bars"] += target_possible
        c["both_possible_bars"] += stop_possible and target_possible
        if stop_possible and first_stop is None:
            first_stop = minute
        if target_possible and first_target is None:
            first_target = minute
    pre_exit = c["bars_open"] - (1 if exit_bar is not None else 0)
    return {"bars_open": c["bars_open"], "pre_exit_bars": pre_exit, "pre_exit_assessable": c["bars_assessable"],
            "unassessable": dict(sorted(unassessable.items())), "unassessable_bars": sum(unassessable.values()),
            "exit_bar_assessable": bool(c["exit_bar_assessable"]) if exit_bar is not None else None,
            "stop_possible_bars": c["stop_possible_bars"], "target_possible_bars": c["target_possible_bars"], "both_possible_bars": c["both_possible_bars"],
            "first_stop_possible": first_stop, "first_target_possible": first_target,
            "exit_bar_opposite_possible": exit_opposite}


def trade_record(entry, scenario_name, result, screened):
    """One row per trade and scenario for the external detail file and the aggregation. Carries the original result only to classify it."""
    return {"variant": entry.variant, "day": entry.day, "side": entry.side, "entry": entry.minute, "scenario": scenario_name,
            "status": result.status, "reason": result.reason, "net": result.net, "gaps_before_exit": result.gaps_before_exit, **screened}


# ---------------------------------------------------------------------------------------------------------------------
# Aggregation

def money(x):
    return float(round(x, 2))


def group_stats(rows):
    """Counts for one group of trade records (a variant, a side, a scenario or a combination)."""
    n = len(rows)
    by_exit = Counter(r["reason"] if r["status"] == "RESOLVED" else "UNRESOLVED" for r in rows)
    stop_trades = [r for r in rows if r["stop_possible_bars"]]
    target_trades = [r for r in rows if r["target_possible_bars"]]
    both_trades = [r for r in rows if r["both_possible_bars"]]
    full = [r for r in rows if r["bars_open"] and not r["unassessable_bars"]]
    none_assessable = [r for r in rows if r["bars_open"] and r["pre_exit_assessable"] == 0 and not r["exit_bar_assessable"]]
    reasons = Counter()
    for r in rows:
        reasons.update(r["unassessable"])
    targets = [r for r in rows if r["status"] == "RESOLVED" and r["reason"] == "TARGET"]
    stops = [r for r in rows if r["status"] == "RESOLVED" and r["reason"] == "STOP"]
    gap_targets = [r for r in targets if r["gaps_before_exit"] > 0]
    exposed_targets = [r for r in targets if r["stop_possible_bars"]]
    resolved_net = sum((r["net"] for r in rows if r["status"] == "RESOLVED"), D(0))
    return {
        "trades": n, "original_exits": dict(sorted(by_exit.items())),
        "bars_open": sum(r["bars_open"] for r in rows), "pre_exit_bars": sum(r["pre_exit_bars"] for r in rows),
        "pre_exit_bars_assessable": sum(r["pre_exit_assessable"] for r in rows),
        "unassessable_bars": sum(r["unassessable_bars"] for r in rows), "unassessable_by_reason": dict(sorted(reasons.items())),
        "pre_exit_bars_with_possible_stop_crossing": sum(r["stop_possible_bars"] for r in rows),
        "pre_exit_bars_with_possible_target_crossing": sum(r["target_possible_bars"] for r in rows),
        "pre_exit_bars_with_both_levels_possible": sum(r["both_possible_bars"] for r in rows),
        "trades_with_possible_stop_crossing": len(stop_trades), "trades_with_possible_target_crossing": len(target_trades),
        "trades_with_a_bar_where_both_levels_possible": len(both_trades),
        "trades_fully_assessable": len(full), "trades_with_any_unassessable_bar": sum(1 for r in rows if r["unassessable_bars"]),
        "trades_with_no_assessable_bar": len(none_assessable),
        "target_exits": len(targets), "target_exits_with_possible_earlier_stop_crossing": len(exposed_targets),
        "stop_exits": len(stops), "stop_exits_with_possible_earlier_target_crossing": sum(1 for r in stops if r["target_possible_bars"]),
        "stop_exits_with_possible_earlier_stop_crossing": sum(1 for r in stops if r["stop_possible_bars"]),
        "deadline_or_unresolved_with_possible_stop_crossing": sum(1 for r in rows if not (r["status"] == "RESOLVED" and r["reason"] in ("STOP", "TARGET")) and r["stop_possible_bars"]),
        "deadline_or_unresolved_with_possible_target_crossing": sum(1 for r in rows if not (r["status"] == "RESOLVED" and r["reason"] in ("STOP", "TARGET")) and r["target_possible_bars"]),
        "exit_bar_opposite_level_possible": sum(1 for r in rows if r["exit_bar_opposite_possible"]),
        "exit_bar_assessable": sum(1 for r in rows if r["exit_bar_assessable"]),
        "gap_exposed_trades": sum(1 for r in rows if r["gaps_before_exit"] > 0),
        "gap_exposed_target_exits": len(gap_targets),
        "gap_exposed_target_exits_with_possible_stop_crossing": sum(1 for r in gap_targets if r["stop_possible_bars"]),
        "original_net_of_resolved_trades": money(resolved_net),
        "original_net_of_target_exits_with_possible_stop_crossing": money(sum((r["net"] for r in exposed_targets), D(0))),
        "original_net_of_gap_exposed_target_exits": money(sum((r["net"] for r in gap_targets), D(0)))}


def aggregate(records, variants, sides=("PCS", "CCS")):
    """scenario -> variant -> {"ALL": stats, "PCS": stats, "CCS": stats}. The net figures are the ORIGINAL RUN-001 results of the
    classified trades; they are exposure sizes, not a revised performance."""
    out = {}
    for scenario in SCENARIOS:
        out[scenario] = {}
        for variant in variants:
            rows = [r for r in records if r["scenario"] == scenario and r["variant"] == variant]
            out[scenario][variant] = {"ALL": group_stats(rows), **{s: group_stats([r for r in rows if r["side"] == s]) for s in sides}}
    return out


def record_row(r):
    """JSON-ready copy of a trade record."""
    return {**r, "net": None if r["net"] is None else E.money(r["net"])}
