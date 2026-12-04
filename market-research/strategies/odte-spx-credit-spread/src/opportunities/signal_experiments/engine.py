"""Scheduled signals and position management without future trade admission data."""

from collections import defaultdict
from dataclasses import dataclass
import math

from phase1.data import BAR


@dataclass(frozen=True)
class Order:
    origin: int
    due: int
    status: str


def state(pattern, target):
    return None if pattern in (None, "missing_history") else pattern == target


def orders(ticks, patterns, target, delay, persistence, *, episode, end):
    latch = False
    result = []
    for t in ticks:
        current = True if target == "time" else state(patterns.get(t), target)
        issue = current and (not episode or target == "time" or not latch)
        if current is not None:
            latch = current
        if not issue:
            continue
        due = t + delay * BAR
        outcome = "ready"
        if due >= end:
            outcome = "entry_cutoff"
        elif persistence and target != "time":
            checks = [state(patterns.get(s), target) for s in range(t + BAR, due + BAR, BAR)]
            if False in checks:
                outcome = "pattern_failed"
            elif None in checks:
                outcome = "persistence_unknown"
        result.append(Order(t, due, outcome))
    return result


@dataclass(frozen=True)
class Quote:
    identity: str
    credit: float
    width: float
    spot: float
    short: float
    long: float


def is_executable(row, clock, pricing):
    if row is None:
        return False
    current = row["clocks"][clock]
    numbers = (current["vix"], row["spot"], row["short"], row["long"], current[pricing]["credit_points"])
    return (all(isinstance(x, (int, float)) and math.isfinite(x) for x in numbers)
            and min(row["short"], row["long"]) > 0
            and 0 < current[pricing]["credit_points"] < row["width"])


def book_inputs(cell_index, clock, pricing, start, end, deadline):
    quotes = {}
    exits = defaultdict(dict)
    for t, row in cell_index.items():
        if is_executable(row, clock, pricing):
            current = row["clocks"][clock][pricing]
            cid = row["candidate_id"]
            quotes[t] = Quote(cid, current["credit_points"], row["width"], row["spot"], row["short"], row["long"])
            event = current["event"]
            if event is not None:
                exit_at = event["exit_second"]
                if not start <= t < end or not t < exit_at < deadline:
                    raise ValueError("archived trade event violates the frozen clock")
                exits[exit_at][cid] = event if current["status"] != "unassessable" else None
    return quotes, exits


def simulate(signal_orders, quotes, event_tape, complete_ticks, cap, cost, *, start, end, deadline, multiplier):
    """Receive only current quotes and events inside the walk. Unknown exits lock the book."""
    due_orders = {order.due: order for order in signal_orders if order.due < end}
    if len(due_orders) != sum(order.due < end for order in signal_orders):
        raise ValueError("a delay variant must emit at most one order per scheduled mark")
    if any(order.origin < start or order.due < order.origin for order in signal_orders):
        raise ValueError("signal outside the frozen entry timing")
    attempts, trades = [], []
    active = None
    for t in complete_ticks:
        if t >= deadline:
            break
        had_active = active is not None
        if had_active and active["candidate_id"] in event_tape.get(t, {}):
            event = event_tape[t][active["candidate_id"]]
            if event is not None:
                active.update(outcome=event, resolved=True)
                active = None
            else:
                active["unresolved_reason"] = "ambiguous_or_gap"
        order = due_orders.get(t)
        if order is None:
            continue
        quote = quotes.get(t)
        if order.status != "ready":
            decision = order.status
        elif had_active:
            decision = "active_position"
        elif len(trades) == cap:
            decision = "daily_cap"
        elif quote is None:
            decision = "entry_mark_unavailable"
        else:
            decision = "entered"
            active = {"entry": t, "origin": order.origin, "candidate_id": quote.identity,
                      "credit_points": quote.credit, "spread_width": quote.width, "spot": quote.spot,
                      "short": quote.short, "long": quote.long, "resolved": False, "outcome": None,
                      "bound_low": (quote.credit - quote.width) * multiplier - cost,
                      "bound_high": quote.credit * multiplier - cost,
                      "unresolved_reason": "exit_mark_unavailable"}
            trades.append(active)
        attempts.append({"origin": order.origin, "due": t, "decision": decision,
                         "executable_mark": quote is not None,
                         "candidate_id": quote.identity if quote else None})
    attempts.extend({"origin": order.origin, "due": order.due, "decision": "entry_cutoff",
                     "executable_mark": False, "candidate_id": None} for order in signal_orders if order.due >= end)
    for trade in trades:
        if trade["resolved"]:
            trade.pop("unresolved_reason")
    return attempts, trades
