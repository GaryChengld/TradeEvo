"""Exact scheduled-date partition, paired timing, payoff and exposure."""

from collections import Counter, defaultdict
from itertools import product
from math import isclose

from context_signals.afternoon import summarize
from context_signals.market import DEADLINE, SCOPES, describe, in_scope
from context_signals.reporting import fold_days, outcome_stats
from market_context.analysis import CASES, SPREADS
from pattern_discovery.stats import holm

BOOKS = ("B", "E04")
GROUPS = ("shared", "b_only", "e04_only", "neither", "unresolved")
TIMING = ("same", "later", "earlier")
KEYS = tuple(product(SPREADS, CASES, (1, 2)))


def archive_index(books, trades, attempts, dates):
    indexed, admitted, checks = {}, defaultdict(list), defaultdict(list)
    for row in trades:
        if row["variant"] in BOOKS:
            key = (row["variant"], row["spread"], row["pricing"], row["cap"], row["day"])
            admitted[key].append(row)
    for row in attempts:
        if "decision" in row and row["variant"] in BOOKS:
            checks[(row["variant"], row["spread"], row["pricing"], row["cap"], row["day"])].append(row)
    for row in books:
        if row["variant"] not in BOOKS:
            continue
        key = (row["variant"], row["spread"], row["pricing"], row["cap"], row["day"])
        actual, marks = admitted[key], checks[key]
        total, = fold_days([row["day"]], actual, marks)
        if key in indexed or any(row[name] != total[name] if not isinstance(total[name], float) else
                                  not isclose(row[name], total[name], rel_tol=0, abs_tol=1e-9)
                                  for name in ("trades", "unresolved", "assessed_trades", "assessed_pnl", "day_pnl",
                                               "pnl_floor", "pnl_ceiling", "attempt_decisions",
                                               "attempts_with_eligible_entry_mark")):
            raise ValueError(f"archived daily book mismatch: {key}")
        if len(actual) > key[-2] or [r["position"] for r in actual] != list(range(1, len(actual) + 1)):
            raise ValueError(f"MR010 cap or rank changed: {key}")
        if len(actual) == 2 and (not actual[0]["resolved"] or actual[0]["outcome"]["exit_second"] >= actual[1]["entry"]):
            raise ValueError("overlapping archived positions")
        if [r["due"] for r in marks if r["decision"] == "entered"] != [r["entry"] for r in actual]:
            raise ValueError(f"archived attempts do not match admitted positions: {key}")
        indexed[key] = row
    expected = {(book, *key, day) for book, key, day in product(BOOKS, KEYS, dates)}
    if set(indexed) != expected or set(admitted) - expected or set(checks) - expected:
        raise ValueError("scheduled MR010 universe changed")
    return indexed, admitted, checks


def classify(b, e):
    if b["unresolved"] or e["unresolved"]:
        return "unresolved"
    if b["trades"]:
        return "shared" if e["trades"] else "b_only"
    return "e04_only" if e["trades"] else "neither"


def partitions(dates, indexed):
    for key in KEYS:
        for day in dates:
            b, e = indexed[("B", *key, day)], indexed[("E04", *key, day)]
            group = classify(b, e)
            yield {"spread": key[0], "pricing": key[1], "cap": key[2], "day": day, "group": group,
                   "b_admissions": b["trades"], "e04_admissions": e["trades"],
                   "b_assessed": b["assessed_trades"], "e04_assessed": e["assessed_trades"],
                   "b_resolved_daily": b["day_pnl"], "e04_resolved_daily": e["day_pnl"],
                   "b_known": b["assessed_pnl"], "e04_known": e["assessed_pnl"],
                   "known_delta": e["assessed_pnl"] - b["assessed_pnl"],
                   "delta": e["day_pnl"] - b["day_pnl"] if group != "unresolved" else None,
                   "lower": e["pnl_floor"] - b["pnl_ceiling"], "upper": e["pnl_ceiling"] - b["pnl_floor"]}


def decompose(rows, indexed, trades, blocks):
    splits, effects = [], []
    for key in KEYS:
        g = [r for r in rows if (r["spread"], r["pricing"], r["cap"]) == key]
        meta = dict(zip(("spread", "pricing", "cap"), key, strict=True))
        for label in (*GROUPS, "all"):
            sample = [r for r in g if label == "all" or r["group"] == label]
            split = {"group": label, **meta, "dates": len(sample),
                     **{f"{name}_total": sum(r[name] for r in sample) for name in ("known_delta", "lower", "upper")}}
            for book in BOOKS:
                daily = [indexed[(book, *key, r["day"])] for r in sample]
                entered = [t for r in sample for t in trades[(book, *key, r["day"])]]
                split[book] = outcome_stats(daily, entered)
            splits.append(split)
        valid = [r for r in g if r["delta"] is not None]
        for name, group in (("full", GROUPS), ("day_selection", ("b_only", "e04_only")), ("shared_timing", ("shared",))):
            values = {r["day"]: r["delta"] if r["group"] in group else 0. for r in valid}
            known = sum(r["known_delta"] for r in g if r["group"] in group)
            effects.append({**meta, "effect": name, "known_subtotal": known,
                            "known_per_scheduled": known / len(g), **blocks.paired(values)})
    holm([r for r in effects if (r["spread"], r["pricing"], r["cap"]) == ("d10w10", "baseline", 1)])
    return splits, effects


def timing_rows(partition, admitted, attempts, cells):
    for row in partition:
        if row["group"] != "shared" or row["cap"] != 1:
            continue
        day, spread, price = row["day"], row["spread"], row["pricing"]
        b, e = (admitted[(book, spread, price, 1, day)][0] for book in BOOKS)
        shift = (e["entry"] - b["entry"]) / 60
        if shift == 0 and (b["candidate_id"] != e["candidate_id"] or b["outcome"] != e["outcome"]
                           or b["credit_points"] != e["credit_points"]):
            raise ValueError("identical archived entry produced different values")
        earlier_audit = attempts[("B", spread, price, 1, day)] if shift < 0 else None
        yield {"day": day, "spread": spread, "pricing": price,
               "class": "same" if shift == 0 else "later" if shift > 0 else "earlier", "delay_min": shift,
               "b_attempts_if_earlier": earlier_audit, "b_outcome": b["outcome"], "e04_outcome": e["outcome"],
               "b_entry": b["entry"], "e04_entry": e["entry"], "b_spot": b["spot"], "e04_spot": e["spot"],
               "b_short": b["short"], "e04_short": e["short"], "b_long": b["long"], "e04_long": e["long"],
               "b_distance": b["short"] - b["spot"], "e04_distance": e["short"] - e["spot"],
               "b_credit": b["credit_points"], "e04_credit": e["credit_points"],
               "b_liquidation_minutes": (DEADLINE - b["entry"]) / 60,
               "e04_liquidation_minutes": (DEADLINE - e["entry"]) / 60,
               "b_paths": cells[b["candidate_id"]]["paths"], "e04_paths": cells[e["candidate_id"]]["paths"],
               "b_strike_paths": cells[b["candidate_id"]]["strike_paths"], "e04_strike_paths": cells[e["candidate_id"]]["strike_paths"]}


def timing_stats(rows, blocks):
    for spread, price, label in product(SPREADS, CASES, (*TIMING, "shared", "changed")):
        selected = [r for r in rows if r["spread"] == spread and r["pricing"] == price and
                    (label == "shared" or r["class"] == label or label == "changed" and r["class"] != "same")]
        lookup = {
            "pnl": lambda r, b: r[f"{b}_outcome"]["net_pnl_dollars"],
            "mae": lambda r, b: r[f"{b}_outcome"]["mae_dollars"],
            "mfe": lambda r, b: r[f"{b}_outcome"]["mfe_dollars"],
            "hold": lambda r, b: r[f"{b}_outcome"]["hold_minutes"],
        }
        for field in ("entry", "spot", "short", "long", "distance", "credit", "liquidation_minutes"):
            lookup[field] = lambda r, b, field=field: r[f"{b}_{field}"]
        for name, calc in lookup.items():
            a, b = ([calc(r, side.lower()) for r in selected] for side in BOOKS)
            diffs = {r["day"]: v - u for r, u, v in zip(selected, a, b, strict=True)}
            yield {"spread": spread, "pricing": price, "class": label, "measure": name,
                   "dates": len(selected), "b": describe(a), "e04": describe(b), "paired_sum": sum(diffs.values()),
                   **blocks.paired(diffs)}


def trade_analysis(trades, dates, episode_keys, cells):
    for book, key in product(BOOKS, KEYS):
        sample = [t for date in dates for t in trades[(book, *key, date)]]
        meta = {"variant": book, "spread": key[0], "pricing": key[1], "cap": key[2]}
        for bucket in SCOPES:
            group = [r for r in sample if in_scope(r["entry"], bucket)]
            for rank in ("all", 1, 2) if bucket == "primary" and key[2] == 2 else ("all",):
                chosen = group if rank == "all" else [r for r in group if r["position"] == rank]
                assessed = [r for r in chosen if r["resolved"]]
                day = fold_days(dates, chosen)
                eps = [episode_keys.get((r["day"], r["entry"])) for r in chosen]
                yield {**meta, "scope": bucket, "position": rank, **outcome_stats(day, chosen),
                       "credit": describe([r["credit_points"] for r in chosen]),
                       "actual_distance": describe([r["short"] - r["spot"] for r in chosen]),
                       "remaining_minutes": describe([(DEADLINE - r["entry"]) / 60 for r in chosen]),
                       "vix": describe([v for r in chosen if (v := cells[r["candidate_id"]]["vix"]) is not None]),
                       "modeled_mfe": describe([r["outcome"]["mfe_dollars"] for r in assessed]),
                       "stop_overshoot": describe([v for r in chosen if (v := r["risk"]["stop_overshoot_dollars"]) is not None]),
                       "episode_age_min": describe([e["age_min"] for e in eps if e]),
                       "episode_e04_delay_min": describe([e["delay_min"] for e in eps if e and e["delay_min"] is not None]),
                       "episode_number": dict(Counter(e["number"] for e in eps if e)),
                       "biggest_days": sorted(({"day": r["day"], "pnl": r["assessed_pnl"]} for r in day if r["trades"]),
                                              key=lambda r: (-abs(r["pnl"]), r["day"]))[:5]}


def afternoon_rows(trades, dates, partitions_):
    groups = {(r["spread"], r["pricing"], r["cap"], r["day"]): r["group"] for r in partitions_}
    for book, key, cohort in product(BOOKS, KEYS, ("all", "shared", "b_only", "e04_only")):
        sample = [t for date in dates if cohort == "all" or groups[(*key, date)] == cohort
                  for t in trades[(book, *key, date)]]
        yield {"variant": book, "spread": key[0], "pricing": key[1], "cap": key[2], "date_group": cohort, **summarize(sample)}
