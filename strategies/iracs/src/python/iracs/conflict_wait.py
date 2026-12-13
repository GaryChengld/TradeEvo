"""H2 study: the economic cost and opportunity value of C1 conflict waiting. EXPLORATORY - NOT CONFIRMED, MODEL-PRICED.

When a C1 policy sees both sides admissible at a clock it waits. This module builds, for every such date, paired observations of
four arms from the sealed decisions and sealed geometry, and prices all of them with the frozen economic rules:

    I_PCS  immediate PCS at the first conflict clock      I_CCS  immediate CCS at the same clock
    C1     what the policy actually did (RUN-001's trade, or no trade)          NO_TRADE  zero

The first conflict clock is chosen from the sealed decision trace alone (``first_conflict_clock``), before any market data is read.
Nothing here builds, ranks or tunes a policy. Ex-post best side is a hindsight diagnostic that no one can execute.
"""
from decimal import Decimal as D
import hashlib
import math
from collections import Counter, defaultdict

from . import economic as E
from . import economic_run as R
from .calendar import clock_text

LABEL = R.LABEL
POLICIES = ("V03", "V06", "V11", "V17", "V21")      # the policies that use rule C1
REFERENCE_POLICY = "V03"                            # the one every other C1 policy is compared with in the registered pairs
SIDES = ("PCS", "CCS")
SEED = R.SEED
BLOCK = 5
DRAWS = R.DRAWS


# ---------------------------------------------------------------------------------------------------------------------
# Selection (decisions only: no market data, no outcome)

def first_conflict_clock(record):
    """Earliest clock at which the sealed trace shows both sides admissible, for a supported date; otherwise None.
    A policy that entered before any such clock never reached a conflict and is not an eligible date."""
    if not record["supported"]:
        return None
    by_clock = {}
    for item in record["trace"]:
        by_clock.setdefault(item["clock"], {})[item["side"]] = bool(item["admissible"])
    for clock in sorted(by_clock, key=R.minute_of):
        sides = by_clock[clock]
        if set(sides) == set(SIDES) and all(sides.values()):
            return clock
    return None


def select_conflicts(calendar, decisions, policies=POLICIES):
    """One selection row per (policy, date) with a conflict, in policy then date order. Uses the decision records only."""
    rows = []
    for policy in policies:
        for day in calendar:
            record = decisions[policy][day]
            clock = first_conflict_clock(record)
            if clock is None:
                continue
            if record["conflict_waits"] < 1:
                raise ValueError(f"{policy} {day}: a both-sides-admissible clock without a recorded conflict wait")
            if record["action"] == "ENTER" and R.minute_of(record["clock"]) <= R.minute_of(clock):
                raise ValueError(f"{policy} {day}: the entry is not after the first conflict clock")
            rows.append({"policy": policy, "day": day, "clock": clock, "minute": R.minute_of(clock), "waits": record["conflict_waits"],
                         "c1_action": record["action"], "c1_clock": record["clock"], "c1_side": record["side"]})
    return rows


def selection_digest(selection):
    lines = [f"{s['policy']}|{s['day']}|{s['clock']}|{s['c1_action']}|{s['c1_clock']}|{s['c1_side']}" for s in selection]
    return hashlib.sha256(("IRACS-H2-SELECTION-1\n" + "\n".join(lines) + "\n").encode()).hexdigest()


# ---------------------------------------------------------------------------------------------------------------------
# Arms

def geometry_entry(variant, day, minute, side, geometry):
    """Entry from the sealed geometry row, or a NOT_EXECUTABLE result (same rules as ``economic_run.build_entries``)."""
    row = geometry.get((day, minute, side))
    if row is None:
        return E.TradeResult("NOT_EXECUTABLE", "GEOMETRY_MISSING")
    if row["state"] != "VALID" or row["reason"] != "OK":
        return E.TradeResult("NOT_EXECUTABLE", f"GEOMETRY_{row['state']}_{row['reason']}")
    return E.Entry(variant, day, minute, side, D(row["shortStrike"]), D(row["longStrike"]), D(row["normalizedCredit"]))


def build_arms(selection, decisions, geometry):
    """(policy, day) -> {"I_PCS": item, "I_CCS": item, "C1": item}; an item is an Entry, a TradeResult or ``E.no_trade``."""
    arms = {}
    for s in selection:
        p, day = s["policy"], s["day"]
        record = decisions[p][day]
        if record["action"] == "ENTER":
            c1 = geometry_entry(f"{p}-C1", day, R.minute_of(record["clock"]), record["side"], geometry)
        else:
            c1 = E.no_trade(record["reason"])
        arms[(p, day)] = {"I_PCS": geometry_entry(f"{p}-I-PCS", day, s["minute"], "PCS", geometry),
                          "I_CCS": geometry_entry(f"{p}-I-CCS", day, s["minute"], "CCS", geometry), "C1": c1}
    return arms


def arm_entries(arms):
    """Flat dict of every executable Entry, for the shared pricing request builder."""
    return {(p, day, arm): item for (p, day), group in arms.items() for arm, item in group.items() if isinstance(item, E.Entry)}


def simulate_arms(arms, market, values):
    """(policy, day, scenario name) -> {arm: TradeResult}, zero-delay fills, for both frozen scenarios."""
    out = {}
    for (p, day), group in sorted(arms.items()):
        for scenario in E.SCENARIOS:
            res = {}
            for arm, item in group.items():
                res[arm] = E.simulate(item, R.marks_for(item, market, values), scenario, 0) if isinstance(item, E.Entry) else item
            out[(p, day, scenario.name)] = res
    return out


# ---------------------------------------------------------------------------------------------------------------------
# Numbers

def money(x):
    return None if x is None else float(round(x, 2))


def pct(a, b):
    return None if not b else round(100.0 * a / b, 1)


def quantiles(values):
    xs = sorted(values)
    if not xs:
        return {"min": None, "p10": None, "p25": None, "median": None, "p75": None, "p90": None, "max": None}
    q = lambda p: xs[min(len(xs) - 1, int(p * (len(xs) - 1)))]
    mid = xs[len(xs) // 2] if len(xs) % 2 else (xs[len(xs) // 2 - 1] + xs[len(xs) // 2]) / 2
    return {"min": money(xs[0]), "p10": money(q(0.10)), "p25": money(q(0.25)), "median": money(mid), "p75": money(q(0.75)),
            "p90": money(q(0.90)), "max": money(xs[-1])}


def sign_test_p(better, worse):
    """Exact two-sided sign test on the dates that differ. Descriptive only (unadjusted, one sample of one period)."""
    n = better + worse
    if not n:
        return None
    k = max(better, worse)
    return round(min(1.0, 2 * sum(math.comb(n, i) for i in range(k, n + 1)) / 2 ** n), 4)


def spearman(x, y):
    if len(x) < 3:
        return None

    def rank(values):
        order = sorted(range(len(values)), key=lambda i: values[i])
        ranks = [0.0] * len(values)
        i = 0
        while i < len(order):
            j = i
            while j + 1 < len(order) and values[order[j + 1]] == values[order[i]]:
                j += 1
            for k in range(i, j + 1):
                ranks[order[k]] = (i + j) / 2 + 1
            i = j + 1
        return ranks
    rx, ry = rank(x), rank(y)
    mx, my = sum(rx) / len(rx), sum(ry) / len(ry)
    sxy = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    sxx, syy = sum((a - mx) ** 2 for a in rx), sum((b - my) ** 2 for b in ry)
    return None if not sxx or not syy else round(sxy / (sxx * syy) ** 0.5, 3)


def is_resolved(r):
    return r.status in ("RESOLVED", "NO_TRADE")


def net(r):
    """Dollar net of a resolved or no-trade result."""
    return r.net if r.status == "RESOLVED" else D(0)


def components(r):
    """(market, adjustment, -fee) so that they add to net; zeros for no-trade."""
    return (r.market, r.adjustment, -r.fee) if r.status == "RESOLVED" else (D(0), D(0), D(0))


# ---------------------------------------------------------------------------------------------------------------------
# Distributions per arm

def arm_stats(results):
    """Distribution of one arm over the conflict dates. Totals carry the contractual bounds of unresolved trades; the other
    statistics use resolved trades only (they are scenario results, not bounds)."""
    n = len(results)
    traded = [r for r in results if r.status in ("RESOLVED", "UNRESOLVED")]
    resolved = [r for r in results if r.status == "RESOLVED"]
    nets = [r.net for r in resolved]
    wins, losses = [x for x in nets if x > 0], [x for x in nets if x < 0]
    low, high = sum((r.net_low for r in results), D(0)), sum((r.net_high for r in results), D(0))
    exposed = [r for r in resolved if r.gaps_before_exit > 0]
    free = [r for r in resolved if r.gaps_before_exit == 0]
    return {"dates": n, "trades": len(traded), "no_trade": sum(1 for r in results if r.status == "NO_TRADE"),
            "not_executable": sum(1 for r in results if r.status == "NOT_EXECUTABLE"),
            "unresolved": len(traded) - len(resolved), "total_low": money(low), "total_high": money(high),
            "mean_per_date_low": None if not n else money(low / n), "mean_per_date_high": None if not n else money(high / n),
            "resolved_trades": len(resolved), "mean_per_resolved_trade": None if not nets else money(sum(nets, D(0)) / len(nets)),
            "net_quantiles_resolved": quantiles(nets), "win_rate_pct": pct(len(wins), len(nets)),
            "stops": sum(1 for r in resolved if r.reason == "STOP"), "targets": sum(1 for r in resolved if r.reason == "TARGET"),
            "deadline_exits": sum(1 for r in resolved if r.reason == "DEADLINE"),
            "stop_rate_pct": pct(sum(1 for r in resolved if r.reason == "STOP"), len(resolved)),
            "gross_profit": money(sum(wins, D(0))), "gross_loss": money(sum(losses, D(0))),
            "market_pnl": money(sum((r.market for r in resolved), D(0))), "scenario_adjustments": money(sum((r.adjustment for r in resolved), D(0))),
            "fees": money(-sum((r.fee for r in resolved), D(0))),
            "friction_per_resolved_trade": None if not resolved else money(-sum((r.adjustment - r.fee for r in resolved), D(0)) / len(resolved)),
            "gap_exposed_resolved": len(exposed), "gap_exposed_total": money(sum((r.net for r in exposed), D(0))),
            "gap_free_resolved": len(free), "gap_free_total": money(sum((r.net for r in free), D(0))),
            "gaps_before_exit": sum(r.gaps_before_exit for r in traded)}


# ---------------------------------------------------------------------------------------------------------------------
# Paired differences

def paired(a_results, b_results, days):
    """A minus B on identical dates. Bounds: the low series pairs A adverse with B favourable, the high series the reverse
    (the registered paired-difference rule). The distribution statistics use the dates on which both are resolved or no-trade."""
    low = [a.net_low - b.net_high for a, b in zip(a_results, b_results)]
    high = [a.net_high - b.net_low for a, b in zip(a_results, b_results)]
    both = [(a, b) for a, b in zip(a_results, b_results) if is_resolved(a) and is_resolved(b)]
    diffs = [net(a) - net(b) for a, b in both]
    n = len(a_results)
    better, worse = sum(1 for x in diffs if x > 0), sum(1 for x in diffs if x < 0)
    out = {"dates": n, "dates_both_resolved": len(both), "total_low": money(sum(low, D(0))), "total_high": money(sum(high, D(0))),
           "mean_per_date_low": None if not n else money(sum(low, D(0)) / n), "mean_per_date_high": None if not n else money(sum(high, D(0)) / n),
           "resolved_dates_total": money(sum(diffs, D(0))), "resolved_dates_mean": None if not diffs else money(sum(diffs, D(0)) / len(diffs)),
           "difference_quantiles_resolved": quantiles(diffs), "dates_a_better": better, "dates_b_better": worse,
           "dates_equal": len(diffs) - better - worse, "sign_test_two_sided_p": sign_test_p(better, worse)}
    order = sorted(range(n), key=lambda i: days[i])
    bl = E.block_bootstrap_mean([low[i] for i in order], BLOCK, DRAWS, SEED)
    bh = bl if low == high else E.block_bootstrap_mean([high[i] for i in order], BLOCK, DRAWS, SEED)
    out["bootstrap_mean_low_series"], out["bootstrap_mean_high_series"] = bl, bh
    return out


def component_difference(pairs):
    """Sum over resolved pairs (a, b) of a minus b, split into market P&L, scenario adjustments and fees."""
    m = a = f = D(0)
    for x, y in pairs:
        cx, cy = components(x), components(y)
        m += cx[0] - cy[0]
        a += cx[1] - cy[1]
        f += cx[2] - cy[2]
    return {"market": money(m), "adjustments": money(a), "fees": money(f), "net": money(m + a + f)}


# ---------------------------------------------------------------------------------------------------------------------
# Decomposition: C1 - M = timing + direction + missed opportunity, exactly, on fully resolved dates

def decompose(obs):
    """M = mean of the two immediate sides. For a date on which C1 entered side S later: timing = C1 - I_S and direction =
    (I_S - I_other) / 2, so timing + direction = C1 - M. For a date with no C1 entry: missed opportunity = 0 - M."""
    parts = {"timing": D(0), "direction": D(0), "missed": D(0)}
    entering = noentry = hits = misses = ties = 0
    unresolved_dates = 0
    by_wait = defaultdict(lambda: [0, D(0)])
    for o in obs:
        r = o["results"]
        if not (is_resolved(r["I_PCS"]) and is_resolved(r["I_CCS"]) and is_resolved(r["C1"])):
            unresolved_dates += 1
            continue
        m = (net(r["I_PCS"]) + net(r["I_CCS"])) / 2
        if r["C1"].status == "RESOLVED":
            side = o["c1_side"]
            same, other = r["I_PCS" if side == "PCS" else "I_CCS"], r["I_CCS" if side == "PCS" else "I_PCS"]
            timing, direction = net(r["C1"]) - net(same), (net(same) - net(other)) / 2
            parts["timing"] += timing
            parts["direction"] += direction
            entering += 1
            hits += net(same) > net(other)
            misses += net(same) < net(other)
            ties += net(same) == net(other)
            wait = R.minute_of(o["c1_clock"]) - o["minute"]
            group = "5 min" if wait == 5 else "10 min" if wait == 10 else "15 to 30 min" if wait <= 30 else "more than 30 min"
            by_wait[group][0] += 1
            by_wait[group][1] += timing
        else:
            parts["missed"] += -m
            noentry += 1
    total = sum(parts.values(), D(0))
    return {"dates_decomposed": entering + noentry, "dates_with_an_unresolved_arm": unresolved_dates,
            "c1_entered_later": entering, "c1_no_entry": noentry,
            "timing_total": money(parts["timing"]), "direction_total": money(parts["direction"]), "missed_opportunity_total": money(parts["missed"]),
            "total_c1_minus_mean_of_immediate_sides": money(total),
            "timing_mean_per_entering_date": None if not entering else money(parts["timing"] / entering),
            "direction_mean_per_entering_date": None if not entering else money(parts["direction"] / entering),
            "missed_mean_per_no_entry_date": None if not noentry else money(parts["missed"] / noentry),
            "c1_side_was_better_immediate_side_dates": hits, "c1_side_was_worse_immediate_side_dates": misses, "equal_dates": ties,
            "timing_by_wait_length": {k: {"dates": v[0], "timing_total": money(v[1]), "timing_mean": money(v[1] / v[0])} for k, v in sorted(by_wait.items())}}


def hindsight(obs):
    """NON-EXECUTABLE. The better immediate side chosen after the outcome. It exists only to size the spread between the
    two sides; no rule can use it."""
    rows = [o["results"] for o in obs if is_resolved(o["results"]["I_PCS"]) and is_resolved(o["results"]["I_CCS"]) and is_resolved(o["results"]["C1"])]
    best = [max(net(r["I_PCS"]), net(r["I_CCS"])) for r in rows]
    worst = [min(net(r["I_PCS"]), net(r["I_CCS"])) for r in rows]
    c1 = [net(r["C1"]) for r in rows]
    n = len(rows)
    return {"NON_EXECUTABLE_HINDSIGHT_DIAGNOSTIC": True, "dates": n,
            "ex_post_best_side_total": money(sum(best, D(0))), "ex_post_worst_side_total": money(sum(worst, D(0))),
            "c1_total": money(sum(c1, D(0))), "c1_minus_best_total": money(sum(c1, D(0)) - sum(best, D(0))),
            "c1_minus_worst_total": money(sum(c1, D(0)) - sum(worst, D(0))),
            "mean_best_minus_worst_per_date": None if not n else money((sum(best, D(0)) - sum(worst, D(0))) / n),
            "pcs_better_dates": sum(1 for r in rows if net(r["I_PCS"]) > net(r["I_CCS"])),
            "ccs_better_dates": sum(1 for r in rows if net(r["I_CCS"]) > net(r["I_PCS"])),
            "equal_dates": sum(1 for r in rows if net(r["I_CCS"]) == net(r["I_PCS"]))}


# ---------------------------------------------------------------------------------------------------------------------
# Geometry, credit, clocks

def credit_view(obs):
    """Credit and strike differences, described, never attributed (they follow clock and side)."""
    mean = lambda xs: None if not xs else round(float(sum(xs, D(0)) / len(xs)), 4)
    asym = [o["entries"]["I_PCS"].raw_credit - o["entries"]["I_CCS"].raw_credit for o in obs
            if isinstance(o["entries"]["I_PCS"], E.Entry) and isinstance(o["entries"]["I_CCS"], E.Entry)]
    entering = [o for o in obs if isinstance(o["entries"]["C1"], E.Entry) and isinstance(o["entries"][("I_PCS" if o["c1_side"] == "PCS" else "I_CCS")], E.Entry)]
    side_now = lambda o: o["entries"]["I_PCS" if o["c1_side"] == "PCS" else "I_CCS"]
    side_other = lambda o: o["entries"]["I_CCS" if o["c1_side"] == "PCS" else "I_PCS"]
    delta = [o["entries"]["C1"].raw_credit - side_now(o).raw_credit for o in entering]
    pairs = [(float(d), float(net(o["results"]["C1"]) - net(o["results"]["I_PCS" if o["c1_side"] == "PCS" else "I_CCS"])))
             for d, o in zip(delta, entering) if is_resolved(o["results"]["C1"]) and is_resolved(o["results"]["I_PCS" if o["c1_side"] == "PCS" else "I_CCS"])]
    return {"conflict_dates_with_both_immediate_entries": len(asym), "mean_raw_credit_pcs_minus_ccs_at_conflict_clock": mean(asym),
            "dates_pcs_credit_higher": sum(1 for x in asym if x > 0), "dates_ccs_credit_higher": sum(1 for x in asym if x < 0),
            "entering_dates": len(entering),
            "mean_raw_credit_c1_side_at_conflict_clock": mean([side_now(o).raw_credit for o in entering]),
            "mean_raw_credit_other_side_at_conflict_clock": mean([side_other(o).raw_credit for o in entering]),
            "mean_raw_credit_c1_entry": mean([o["entries"]["C1"].raw_credit for o in entering]),
            "mean_credit_change_from_waiting": mean(delta),
            "dates_credit_rose": sum(1 for x in delta if x > 0), "dates_credit_fell": sum(1 for x in delta if x < 0),
            "mean_short_strike_change_same_side": mean([o["entries"]["C1"].short_strike - side_now(o).short_strike for o in entering]),
            "spearman_credit_change_vs_timing_effect": spearman([p[0] for p in pairs], [p[1] for p in pairs]),
            "c1_side_credit_higher_than_other_side_dates": sum(1 for o in entering if side_now(o).raw_credit > side_other(o).raw_credit) if all(isinstance(side_other(o), E.Entry) for o in entering) else None}


def clock_view(obs):
    by = Counter()
    for o in obs:
        by[o["clock"]] += 1
    waits = Counter()
    for o in obs:
        if o["c1_clock"] is not None:
            waits[R.minute_of(o["c1_clock"]) - o["minute"]] += 1
    return {"first_conflict_clock_counts": dict(sorted(by.items())),
            "c1_wait_minutes_counts": {str(k): v for k, v in sorted(waits.items())},
            "c1_entered": sum(waits.values()), "c1_no_entry": len(obs) - sum(waits.values())}


def exit_transitions(obs):
    """Immediate same side -> C1 exit reason, on dates where C1 entered and both resolved (description)."""
    out = Counter()
    for o in obs:
        r = o["results"]
        if r["C1"].status != "RESOLVED":
            continue
        same = r["I_PCS" if o["c1_side"] == "PCS" else "I_CCS"]
        if same.status == "RESOLVED":
            out[f"{same.reason} -> {r['C1'].reason}"] += 1
    return dict(sorted(out.items()))


# ---------------------------------------------------------------------------------------------------------------------
# One policy, one scenario

def analyze(obs):
    """All distributions and paired differences for one policy and one scenario. ``obs`` is a list ordered by date."""
    days = [o["day"] for o in obs]
    col = lambda arm: [o["results"][arm] for o in obs]
    zero = [E.no_trade("NO_TRADE_ARM")] * len(obs)
    avg_pairs = [(o["results"]["I_PCS"], o["results"]["I_CCS"]) for o in obs]
    out = {"conflict_dates": len(obs), "arms": {arm: arm_stats(col(arm)) for arm in ("I_PCS", "I_CCS", "C1")},
           "paired": {"C1_minus_I_PCS": paired(col("C1"), col("I_PCS"), days), "C1_minus_I_CCS": paired(col("C1"), col("I_CCS"), days),
                      "C1_minus_NO_TRADE": paired(col("C1"), zero, days), "I_PCS_minus_NO_TRADE": paired(col("I_PCS"), zero, days),
                      "I_CCS_minus_NO_TRADE": paired(col("I_CCS"), zero, days), "I_PCS_minus_I_CCS": paired(col("I_PCS"), col("I_CCS"), days)},
           "decomposition": decompose(obs), "hindsight": hindsight(obs), "credit_and_geometry": credit_view(obs),
           "clocks": clock_view(obs), "exit_transitions_same_side_immediate_to_c1": exit_transitions(obs)}
    entering = [o for o in obs if o["results"]["C1"].status == "RESOLVED"
                and o["results"]["I_PCS" if o["c1_side"] == "PCS" else "I_CCS"].status == "RESOLVED"]
    pairs = [(o["results"]["C1"], o["results"]["I_PCS" if o["c1_side"] == "PCS" else "I_CCS"]) for o in entering]
    out["components_c1_minus_same_side_immediate"] = component_difference(pairs)
    both_sides = [o for o in obs if o["results"]["I_PCS"].status == "RESOLVED" and o["results"]["I_CCS"].status == "RESOLVED"]
    out["components_i_pcs_minus_i_ccs"] = component_difference([(o["results"]["I_PCS"], o["results"]["I_CCS"]) for o in both_sides])
    # C1 minus the mean of the two immediate sides, with the contractual bounds over every date (unresolved included)
    low = [o["results"]["C1"].net_low - (o["results"]["I_PCS"].net_high + o["results"]["I_CCS"].net_high) / 2 for o in obs]
    high = [o["results"]["C1"].net_high - (o["results"]["I_PCS"].net_low + o["results"]["I_CCS"].net_low) / 2 for o in obs]
    out["c1_minus_mean_of_immediate_sides_all_dates"] = {"total_low": money(sum(low, D(0))), "total_high": money(sum(high, D(0))),
                                                         "mean_per_date_low": None if not obs else money(sum(low, D(0)) / len(obs)),
                                                         "mean_per_date_high": None if not obs else money(sum(high, D(0)) / len(obs))}
    return out


def unique_conflict_clocks(observations_by_scenario):
    """Distribution of the two immediate sides over the unique (date, first conflict clock) pairs pooled across policies."""
    out = {}
    for scenario, obs in observations_by_scenario.items():
        seen = {}
        for o in obs:
            seen.setdefault((o["day"], o["clock"]), o)
        rows = [seen[k] for k in sorted(seen)]
        out[scenario] = {"unique_conflict_clocks": len(rows), "I_PCS": arm_stats([o["results"]["I_PCS"] for o in rows]),
                         "I_CCS": arm_stats([o["results"]["I_CCS"] for o in rows])}
    return out


def observation_rows(selection, arms, results):
    """Per policy, date and scenario rows for the external detail file (per-date P&L stays out of the repository)."""
    rows = []
    for s in selection:
        for scenario in E.SCENARIOS:
            res = results[(s["policy"], s["day"], scenario.name)]
            row = {"policy": s["policy"], "day": s["day"], "scenario": scenario.name, "first_conflict_clock": s["clock"],
                   "waits": s["waits"], "c1_action": s["c1_action"], "c1_clock": s["c1_clock"], "c1_side": s["c1_side"]}
            for arm in ("I_PCS", "I_CCS", "C1"):
                r, item = res[arm], arms[(s["policy"], s["day"])][arm]
                row[arm] = {"status": r.status, "reason": r.reason, "net": None if r.net is None else money(r.net), "net_low": money(r.net_low),
                            "net_high": money(r.net_high), "gaps": r.gaps_before_exit,
                            "raw_credit": money(item.raw_credit) if isinstance(item, E.Entry) else None,
                            "short_strike": str(item.short_strike) if isinstance(item, E.Entry) else None}
            rows.append(row)
    return rows


def observations(selection, arms, results, scenario):
    """List of per-date observations of one scenario, in selection order, grouped by policy by the caller."""
    out = []
    for s in selection:
        group = arms[(s["policy"], s["day"])]
        out.append({"policy": s["policy"], "day": s["day"], "clock": s["clock"], "minute": s["minute"], "c1_side": s["c1_side"],
                    "c1_clock": s["c1_clock"], "entries": group, "results": results[(s["policy"], s["day"], scenario)]})
    return out


def study(selection, arms, results):
    """Full aggregate: per policy and scenario, plus the pooled unique conflict clocks."""
    out = {"label": LABEL, "policies": {}, "reference_policy": REFERENCE_POLICY}
    pooled = {}
    for scenario in E.SCENARIOS:
        obs_all = observations(selection, arms, results, scenario.name)
        pooled[scenario.name] = obs_all
        for policy in POLICIES:
            obs = [o for o in obs_all if o["policy"] == policy]
            out["policies"].setdefault(policy, {})[scenario.name] = analyze(obs)
    out["pooled_unique_conflict_clocks"] = unique_conflict_clocks(pooled)
    return out
