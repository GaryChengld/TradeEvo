"""Replay independent MR010 books on exact archived Policy D quotes and events."""

from collections import Counter, defaultdict
from itertools import product
from math import isclose

from market_context.analysis import CASES, POLICY, SPREADS, option_measures
from pattern_discovery.stats import ROBUST
from phase1.data import clock
from realistic_exit.replay import check_ledger
from signal_experiments.engine import book_inputs, simulate
from .market import DEADLINE, END, START, VARIANTS, schedule

BOOK = ("variant", "spread", "pricing", "cap")
CONTROLS = {"A": "T-CALL-0", "B": "E01"}
CLOCK = "0"
SIDE = "CALL"


def book_key(row):
    return tuple(row[k] for k in BOOK)


def trade_key(row):
    return row["entry"], row["spread"], row["pricing"]


def eligible(row):
    return row["clock"] == CLOCK and row["side"] == SIDE and row["policy_key"] == "D"


def audit_index(data, archive):
    day = data["day"]
    points = {r["entry"]: r for r in data["points"]}
    by_spread = {spread: {} for spread in SPREADS}
    for row in archive["candidates"]:
        if row["policy_key"] != "D" or row["side"] != SIDE:
            continue
        slot, spread = row["entry_second"], row["spread"]
        if (row["policy"] != POLICY or row["date"] != day or row["spot"] != points[slot]["spot"]
                or slot in by_spread[spread]):
            raise ValueError(f"Policy D spread candidate provenance mismatch on {day}/{slot}")
        by_spread[spread][slot] = row
    if any(set(index) != set(points) for index in by_spread.values()):
        raise ValueError(f"incomplete Call candidate universe on {day}")
    return points, by_spread


def match_control(trades, old):
    check_ledger(trades, old)
    for a, b in zip(trades, old, strict=True):
        if any(b.get(k) != v for k, v in a.items()):
            raise ValueError(f"control ledger fields changed for {a['candidate_id']}")


def original_controls(archive):
    controls = defaultdict(list)
    for row in archive["trade_records"]:
        if eligible(row) and row["variant"] in CONTROLS.values():
            controls[book_key(row)].append(row)
    days = {book_key(r): r for r in archive["book_days"]
            if eligible(r) and r["variant"] in CONTROLS.values() and r["scope"] == "primary"}
    return controls, days


def archived_risk(archive):
    pool = {}
    for row in archive["trade_records"]:
        if eligible(row):
            key = trade_key(row)
            values = {"risk": row["risk"], "gamma": row.get("gamma", {}), "outcome": row["outcome"],
                      "candidate_id": row["candidate_id"]}
            if key in pool and pool[key] != values:
                raise ValueError(f"archived selected position risk conflicts: {row['candidate_id']}")
            pool[key] = values
    return pool


def option_day(data, archive, pricing):
    day = data["day"]
    points, indices = audit_index(data, archive)
    controls, control_days = original_controls(archive)
    risk = archived_risk(archive)
    zones = [r for r in archive["zones"] if r["scope"] == "primary" and r["side"] == SIDE and
             r["policy_key"] == "D" and r["clock"] == CLOCK and r["stable"]]
    deadline = min(data["session_close"], DEADLINE)
    tick_walk = [r["at"] for r in data["observations"] if START <= r["at"] < deadline]
    raw, episodes = ({name: {x.due: x for x in schedule(data["points"], name, episode=rearm)} for name in VARIANTS}
                     for rearm in (False, True))
    rows, attempts, ledgers, checks = [], [], [], []
    for spread in SPREADS:
        for t, cell in indices[spread].items():
            path = points[t]["paths"]
            rows.append({**points[t], "spread": spread, "candidate_id": cell["candidate_id"],
                         "short": cell["short"], "long": cell["long"], "label": option_measures(cell),
                         "strike_paths": {h: int(p["high"] > cell["short"]) for h, p in path.items()}
                         if cell["short"] is not None else {}})
        for price in CASES:
            quotes, exits = book_inputs(indices[spread], CLOCK, price, START, END, deadline)
            for cap, name in product((1, 2), VARIANTS):
                meta = {"day": day, "variant": name, "spread": spread, "pricing": price, "cap": cap,
                        "clock": CLOCK, "policy": POLICY, "policy_key": "D", "side": SIDE}
                result, trades = simulate(list(episodes[name].values()), quotes, exits, tick_walk,
                                          cap, pricing[price]["round_trip_cost"], start=START, end=END,
                                          deadline=deadline, multiplier=pricing["multiplier"])
                for row in result:
                    attempts.append({**meta, **row})
                if name in CONTROLS:
                    key = (CONTROLS[name], spread, price, cap)
                    match_control(trades, controls[key])
                    check = control_days[key]
                    if (check["trades"] != len(trades) or check["unresolved"] != sum(not t["resolved"] for t in trades)
                            or check["attempt_decisions"] != Counter(t["decision"] for t in result)
                            or not isclose(check["assessed_pnl"], sum(t["outcome"]["net_pnl_dollars"]
                                                                      for t in trades if t["resolved"]), abs_tol=1e-9)):
                        raise ValueError(f"control day totals differ on {day}/{key}")
                    checks.append({"day": day, "variant": name, "spread": spread, "pricing": price, "cap": cap,
                                   "trades": len(trades), "attempts": len(result)})
                known = {r["due"]: r for r in result}
                for position, row in enumerate(trades, 1):
                    previous = risk.get((row["entry"], spread, price))
                    if previous and (previous["outcome"] != row["outcome"] or previous["candidate_id"] != row["candidate_id"]):
                        raise ValueError("archived risk outcome provenance differs")
                    ledgers.append({**meta, **row, "position": position,
                                    "label": indices[spread][row["entry"]]["clocks"][CLOCK]["class"],
                                    "risk": previous["risk"] if previous else None, "gamma": previous["gamma"] if previous else {},
                                    "risk_source": "archived" if previous else "observable_only"})
                for t, cell in indices[spread].items():
                    if cell["clocks"][CLOCK]["class"] not in ROBUST:
                        continue
                    if t in known:
                        reason = known[t]["decision"]
                    elif points[t]["signals"][name] is None:
                        reason = "missing_history"
                    elif t not in raw[name]:
                        reason = "pattern_absent"
                    else:
                        reason = "rearm"
                    attempts.append({**meta, "due": t, "candidate_id": cell["candidate_id"], "audit_reason": reason,
                                     "stable": cell["clocks"][CLOCK]["class"] == "stable_robust"})
    return rows, ledgers, attempts, zones, checks


def crosscheck_mr007(trades, archive):
    old = defaultdict(list)
    for row in archive:
        if eligible(row) and row["variant"] in CONTROLS.values():
            details = {"day": row["day"], "entry": row["entry"], "origin": row["origin"],
                       "short": row["short"], "candidate_id": row["candidate_id"], "outcome": row["outcome"],
                       "resolved": row["resolved"], "position": row["position"]}
            old[book_key(row)].append(details)
    new = defaultdict(list)
    for row in trades:
        if row["variant"] in CONTROLS:
            k = (CONTROLS[row["variant"]], row["spread"], row["pricing"], row["cap"])
            new[k].append({field: row[field] for field in ("day", "entry", "origin", "short", "candidate_id",
                                                           "outcome", "resolved", "position")})
    if old != new:
        raise ValueError("MR007 control ledgers do not reconcile")
    return sum(map(len, old.values()))
