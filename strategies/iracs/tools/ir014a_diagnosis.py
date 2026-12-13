"""IR014-A RUN-001 economic diagnosis. EXPLORATORY - NOT CONFIRMED, MODEL-PRICED.

Reads ONLY existing artifacts: RUN-001's trades.jsonl, daily.jsonl, results.json and manifest.json (hash-checked against the
manifest) and the sealed S3-C decision records that RUN-001 itself used (hash-checked). It prices nothing, simulates nothing,
reads no market data and opens no date. It writes into a NEW directory. It does not select, rank or tune anything.
"""
import argparse
import hashlib
import json
import sys
from collections import Counter, defaultdict
from decimal import Decimal as D
from pathlib import Path

LABEL = "EXPLORATORY - NOT CONFIRMED, MODEL-PRICED"
VARIANTS = ("V01", "V03", "V06", "V11", "V17", "V21")
SCENARIOS = ("BASELINE", "CONSERVATIVE")
# Structural credit boundaries from the frozen specification (S12): the credit at which the target becomes impossible or the
# stop is already met at unchanged value. They are not thresholds to optimise; they are the specification's own landmarks.
BOUNDS = [(D(0), D(13) / D(120), "1: r < 13/120 (0.1083): Baseline and Conservative target impossible; Conservative stop met at entry"),
          (D(13) / D(120), D(13) / D(48), "2: 13/120 <= r < 13/48 (0.2708): Conservative target impossible; Conservative stop met at entry"),
          (D(13) / D(48), D("0.375"), "3: 13/48 <= r <= 0.375: Conservative stop met at entry (unchanged market value)"),
          (D("0.375"), D("0.5"), "4: 0.375 < r < 0.5"),
          (D("0.5"), D(100), "5: r >= 0.5 (highest sealed credit 0.69)")]


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def money(x):
    return None if x is None else float(round(x, 2))


def pct(a, b):
    return None if not b else round(100.0 * float(a) / float(b), 1)


# ---------------------------------------------------------------------------------------------------------------------
# Loading

def load(run_dir, decision_seal, expected_manifest_sha, expected_seal_sha):
    run = Path(run_dir)
    if sha(run / "manifest.json") != expected_manifest_sha:
        raise SystemExit("RUN-001 manifest differs from the published one")
    manifest = json.loads((run / "manifest.json").read_text())
    for name, digest in manifest["outputs"].items():
        if sha(run / name) != digest:
            raise SystemExit(f"RUN-001 artifact {name} differs from its manifest hash")
    if sha(decision_seal) != expected_seal_sha or manifest["inputs"]["decision_seal_sha256"] != expected_seal_sha:
        raise SystemExit("decision seal differs from the one RUN-001 used")
    trades = defaultdict(dict)          # (variant, scenario, fill) -> day -> row
    for line in (run / "trades.jsonl").read_text().splitlines():
        r = json.loads(line)
        trades[(r["variant"], r["scenario"], r["fill"])][r["day"]] = r
    daily = defaultdict(dict)           # (variant, scenario, fill) -> day -> row
    calendar = []
    for line in (run / "daily.jsonl").read_text().splitlines():
        r = json.loads(line)
        daily[(r["variant"], r["scenario"], r["fill"])][r["day"]] = r
    calendar = sorted(daily[("V01", "BASELINE", "ZERO_DELAY")])
    seal = json.loads(Path(decision_seal).read_bytes())
    decisions = {(r["variant_id"], r["day"]): r for r in seal["records"] if r["variant_id"] in VARIANTS + ("V00",)}
    return manifest, trades, daily, calendar, decisions


def dec(x):
    return None if x is None else D(x)


def has_trade(row):
    return row["status"] in ("RESOLVED", "UNRESOLVED")


# ---------------------------------------------------------------------------------------------------------------------
# D1 / D2: paired daily and trade-level differences

def category(a, b):
    ta, tb = has_trade(a), has_trade(b)
    if not ta and not tb:
        return "NEITHER_TRADES"
    if ta and not tb:
        return "ONLY_A_TRADES"
    if tb and not ta:
        return "ONLY_B_TRADES"
    if a["entry"] == b["entry"] and a["side"] == b["side"]:
        return "SAME_TRADE"
    if a["side"] == b["side"]:
        return "SAME_SIDE_DIFFERENT_CLOCK"
    return "DIFFERENT_SIDE"


def parts(trade):
    """(market, adjustment, fee) of a resolved trade row, zeros otherwise."""
    if trade is None or trade["status"] != "RESOLVED":
        return D(0), D(0), D(0)
    return D(trade["market"]), D(trade["adjustment"]), -D(trade["fee"])


def pair_table(a, b, scenario, fill, daily, trades, decisions, dates):
    out = []
    for day in dates:
        ra, rb = daily[(a, scenario, fill)][day], daily[(b, scenario, fill)][day]
        if ra["net_low"] != ra["net_high"] or rb["net_low"] != rb["net_high"]:
            raise SystemExit(f"unresolved trade on {day}: this diagnosis needs fully resolved pairs")
        ta, tb = trades[(a, scenario, fill)].get(day), trades[(b, scenario, fill)].get(day)
        pa, pb = parts(ta), parts(tb)
        da, db = dec(ra["net_low"]), dec(rb["net_low"])
        out.append({"day": day, "category": category(ra, rb), "diff": da - db, "net_a": da, "net_b": db,
                    "a": ra, "b": rb, "trade_a": ta, "trade_b": tb,
                    "d_market": pa[0] - pb[0], "d_adjustment": pa[1] - pb[1], "d_fee": pa[2] - pb[2],
                    "waits_a": decisions[(a, day)]["conflict_waits"], "waits_b": decisions[(b, day)]["conflict_waits"]})
    return out


def summarize_pair(table):
    total = sum((r["diff"] for r in table), D(0))
    cats = {}
    for name in ("SAME_TRADE", "SAME_SIDE_DIFFERENT_CLOCK", "DIFFERENT_SIDE", "ONLY_A_TRADES", "ONLY_B_TRADES", "NEITHER_TRADES"):
        rows = [r for r in table if r["category"] == name]
        s = sum((r["diff"] for r in rows), D(0))
        cats[name] = {"dates": len(rows), "sum_diff": money(s), "mean_diff": None if not rows else money(s / len(rows)),
                      "dates_a_better": sum(1 for r in rows if r["diff"] > 0), "dates_b_better": sum(1 for r in rows if r["diff"] < 0),
                      "sign_test_two_sided_p": sign_test_p(sum(1 for r in rows if r["diff"] > 0), sum(1 for r in rows if r["diff"] < 0)),
                      "net_a": money(sum((r["net_a"] for r in rows), D(0))), "net_b": money(sum((r["net_b"] for r in rows), D(0))),
                      "diff_market": money(sum((r["d_market"] for r in rows), D(0))),
                      "diff_adjustment": money(sum((r["d_adjustment"] for r in rows), D(0))),
                      "diff_fees": money(sum((r["d_fee"] for r in rows), D(0)))}
    diffs = sorted((r["diff"] for r in table), reverse=True)
    nz = [x for x in diffs if x != 0]
    pos = [x for x in diffs if x > 0]
    neg = sorted(x for x in diffs if x < 0)
    conc = {"dates": len(table), "dates_with_nonzero_difference": len(nz), "dates_a_better": len(pos), "dates_b_better": len(neg),
            "sign_test_two_sided_p": sign_test_p(len(pos), len(neg)),
            "total_diff": money(total), "sum_of_positive_dates": money(sum(pos, D(0))), "sum_of_negative_dates": money(sum(neg, D(0))),
            "median_nonzero_diff": None if not nz else money(sorted(nz)[len(nz) // 2] if len(nz) % 2 else (sorted(nz)[len(nz) // 2 - 1] + sorted(nz)[len(nz) // 2]) / 2)}
    for k in (1, 3, 5):
        conc[f"top{k}_positive_dates_sum"] = money(sum(pos[:k], D(0)))
        conc[f"total_without_top{k}_positive_dates"] = money(total - sum(pos[:k], D(0)))
        conc[f"total_without_top{k}_by_absolute_value"] = money(total - sum(sorted(diffs, key=abs, reverse=True)[:k], D(0)))
        conc[f"worst{k}_negative_dates_sum"] = money(sum(neg[:k], D(0)))
    conc["share_of_total_from_top3_positive_dates_pct"] = pct(sum(pos[:3], D(0)), total) if total else None
    conc["largest_single_date_share_of_total_pct"] = pct(pos[0], total) if pos and total else None
    months = defaultdict(lambda: [0, D(0)])
    for r in table:
        months[r["day"][:7]][0] += 1
        months[r["day"][:7]][1] += r["diff"]
    return {"total_diff": money(total), "categories": cats, "concentration": conc,
            "by_month": {m: {"dates": v[0], "sum_diff": money(v[1])} for m, v in sorted(months.items())}}


def sign_test_p(better, worse):
    """Exact two-sided sign-test p-value on the dates that differ (ties dropped), p = 2 x P(X >= max) under Binomial(n, 1/2), capped at 1.
    Descriptive only: no multiplicity adjustment, and the dates are one sample of one period."""
    n = better + worse
    if not n:
        return None
    from math import comb
    k = max(better, worse)
    return round(min(1.0, 2 * sum(comb(n, i) for i in range(k, n + 1)) / 2 ** n), 4)


def top_dates(table, k=5):
    ordered = sorted(table, key=lambda r: r["diff"], reverse=True)
    pick = [r for r in ordered[:k] if r["diff"] > 0] + [r for r in ordered[::-1][:k] if r["diff"] < 0]

    def side(row):
        return {"entry": row["entry"], "side": row["side"], "status": row["status"], "reason": row["reason"], "net": money(dec(row["net_low"]))}
    return [{"day": r["day"], "category": r["category"], "diff": money(r["diff"]), "a": side(r["a"]), "b": side(r["b"])} for r in pick]


def trade_attributes(table):
    """Credit, clock, strike and exit-reason changes on the dates where both policies trade but not the same trade."""
    out = {}
    for name in ("SAME_SIDE_DIFFERENT_CLOCK", "DIFFERENT_SIDE"):
        rows = [r for r in table if r["category"] == name]
        mean = lambda xs: None if not xs else round(float(sum(xs, D(0)) / len(xs)), 4)
        exits = Counter((r["trade_b"]["reason"], r["trade_a"]["reason"]) for r in rows)
        flips = Counter(("B win" if r["net_b"] > 0 else "B loss") + " -> " + ("A win" if r["net_a"] > 0 else "A loss") for r in rows)
        out[name] = {"dates": len(rows),
                     "mean_raw_credit_a": mean([D(r["trade_a"]["raw_credit"]) for r in rows]), "mean_raw_credit_b": mean([D(r["trade_b"]["raw_credit"]) for r in rows]),
                     "mean_clock_shift_minutes_a_minus_b": None if not rows else round(sum(_minutes(r["a"]["entry"]) - _minutes(r["b"]["entry"]) for r in rows) / len(rows), 1),
                     "a_enters_earlier_dates": sum(1 for r in rows if _minutes(r["a"]["entry"]) < _minutes(r["b"]["entry"])),
                     "a_enters_later_dates": sum(1 for r in rows if _minutes(r["a"]["entry"]) > _minutes(r["b"]["entry"])),
                     "mean_short_strike_shift_a_minus_b": mean([D(r["trade_a"]["short_strike"]) - D(r["trade_b"]["short_strike"]) for r in rows]) if name == "SAME_SIDE_DIFFERENT_CLOCK" else None,
                     "exit_reason_b_to_a": {f"{k[0]} -> {k[1]}": v for k, v in sorted(exits.items())},
                     "outcome_b_to_a": dict(sorted(flips.items()))}
    return out


def _minutes(clock):
    h, m = clock.split(":")
    return int(h) * 60 + int(m)


def conflict_view(table):
    out = defaultdict(lambda: [0, D(0)])
    for r in table:
        key = ("B had conflict wait" if r["waits_b"] else "B no conflict wait") + " / " + r["category"]
        out[key][0] += 1
        out[key][1] += r["diff"]
    return {k: {"dates": v[0], "sum_diff": money(v[1])} for k, v in sorted(out.items())}


def gate_view(table, decisions, a):
    """Why policy A's decision differs from B's, from A's sealed per-clock trace (decisions only): was B's entry admissible for A?"""
    out = defaultdict(lambda: [0, D(0)])
    for r in table:
        if r["category"] == "SAME_TRADE":
            key = "same trade"
        elif r["category"] in ("ONLY_B_TRADES", "SAME_SIDE_DIFFERENT_CLOCK", "DIFFERENT_SIDE"):
            tb = r["trade_b"]
            item = next((t for t in decisions[(a, r["day"])]["trace"] if t["clock"] == tb["entry"] and t["side"] == tb["side"]), None)
            why = "B's entry not in A's trace" if item is None else ("B's entry vetoed: " + str(item["reason"]) if not item["admissible"] else "B's entry admissible for A")
            key = f"{r['category']}; {why}"
        else:
            entry_item = next((t for t in decisions[(a, r["day"])]["trace"] if t["clock"] == r["a"]["entry"] and t["side"] == r["a"]["side"]), None)
            key = f"{r['category']}; A entry recovery={None if entry_item is None else entry_item['recovery']}"
        out[key][0] += 1
        out[key][1] += r["diff"]
    return {k: {"dates": v[0], "sum_diff": money(v[1])} for k, v in sorted(out.items())}


def admissible_sides(decision, clock):
    """Sides admissible at ``clock`` in a sealed decision trace, or None when the policy never reached that clock."""
    items = [t for t in decision["trace"] if t["clock"] == clock]
    return "clock not reached" if not items else "+".join(sorted(t["side"] for t in items if t["admissible"])) or "no side"


def clock_state_view(table, decisions, a, b):
    """At the clock where A entered, which sides were admissible for A and for B? Separates an ordinary entry from a conflict
    that B waited out (both sides admissible for B) and a gate that A applied (one side admissible for A only)."""
    out = defaultdict(lambda: [0, D(0)])
    for r in table:
        if r["category"] in ("SAME_TRADE", "NEITHER_TRADES", "ONLY_B_TRADES"):
            continue
        clock = r["a"]["entry"]
        key = f"{r['category']}; at A's entry clock: A admits {admissible_sides(decisions[(a, r['day'])], clock)}, B admits {admissible_sides(decisions[(b, r['day'])], clock)}"
        out[key][0] += 1
        out[key][1] += r["diff"]
    return {k: {"dates": v[0], "sum_diff": money(v[1])} for k, v in sorted(out.items())}


# ---------------------------------------------------------------------------------------------------------------------
# D3: credit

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


def spearman(x, y):
    if len(x) < 3:
        return None
    rx, ry = rank(x), rank(y)
    mx, my = sum(rx) / len(rx), sum(ry) / len(ry)
    sxy = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    sxx, syy = sum((a - mx) ** 2 for a in rx), sum((b - my) ** 2 for b in ry)
    return None if not sxx or not syy else round(sxy / (sxx * syy) ** 0.5, 3)


def bucketize(rows):
    """Assign each row to exactly one landmark bucket by raw credit r: [0, 13/120), [13/120, 13/48), [13/48, 0.375], (0.375, 0.5), [0.5, inf)."""
    out = {label: [] for _, _, label in BOUNDS}
    for r in rows:
        c = D(r["raw_credit"])
        for lo, hi, label in BOUNDS:
            inside = (lo <= c <= hi) if hi == D("0.375") else (lo < c < hi) if lo == D("0.375") else (lo <= c < hi)
            if inside:
                out[label].append(r)
                break
        else:
            raise SystemExit(f"raw credit {c} falls in no bucket")
    return out


def credit_block(rows):
    resolved = [r for r in rows if r["status"] == "RESOLVED"]
    n = len(resolved)
    net = [D(r["net"]) for r in resolved]
    stops = [r for r in resolved if r["reason"] == "STOP"]
    return {"trades": len(rows), "resolved": n, "unresolved": len(rows) - n,
            "stops": len(stops), "stop_pct": pct(len(stops), n), "targets": sum(1 for r in resolved if r["reason"] == "TARGET"),
            "deadline": sum(1 for r in resolved if r["reason"] == "DEADLINE"),
            "stops_mechanical": sum(1 for r in stops if r["stop_class"] == "MECHANICAL_UNCHANGED_VALUE"),
            "stops_adjustment_assisted": sum(1 for r in stops if r["stop_class"] == "ADJUSTMENT_ASSISTED"),
            "stops_market": sum(1 for r in stops if r["stop_class"] == "MARKET"),
            "stop_met_at_unchanged_value_at_entry": sum(1 for r in rows if r["stop_at_unchanged_value"]),
            "target_structurally_impossible": sum(1 for r in rows if r["target_impossible"]),
            "total_net": money(sum(net, D(0))), "mean_net": None if not n else money(sum(net, D(0)) / n),
            "win_rate_pct": pct(sum(1 for x in net if x > 0), n),
            "market": money(sum((D(r["market"]) for r in resolved), D(0))),
            "adjustments": money(sum((D(r["adjustment"]) for r in resolved), D(0))),
            "fees": money(-sum((D(r["fee"]) for r in resolved), D(0))),
            "mean_raw_credit": None if not rows else round(float(sum((D(r["raw_credit"]) for r in rows), D(0)) / len(rows)), 4),
            "friction_per_trade": None if not n else money(-(sum((D(r["adjustment"]) for r in resolved), D(0)) - sum((D(r["fee"]) for r in resolved), D(0))) / n),
            "friction_pct_of_mean_credit_dollars": None if not n else pct(-(sum((D(r["adjustment"]) for r in resolved), D(0)) - sum((D(r["fee"]) for r in resolved), D(0))) / n,
                                                                          100 * sum((D(r["raw_credit"]) for r in resolved), D(0)) / n)}


def credit_diagnosis(trades):
    out = {}
    for scenario in SCENARIOS:
        sets = {v: list(trades[(v, scenario, "ZERO_DELAY")].values()) for v in VARIANTS}
        pooled = {}
        for v in VARIANTS:
            for r in sets[v]:
                pooled[(r["day"], r["entry"], r["side"])] = r        # identical (day, clock, side) rows are identical trades
        sets["UNIQUE_ENTRIES_ALL_VARIANTS"] = list(pooled.values())
        for name, rows in sets.items():
            credits = sorted(D(r["raw_credit"]) for r in rows)
            q = lambda p: credits[min(len(credits) - 1, int(p * (len(credits) - 1)))]
            entry = {"n": len(rows), "raw_credit": {"min": float(credits[0]), "p10": float(q(0.10)), "p25": float(q(0.25)), "median": float(q(0.5)),
                                                   "p75": float(q(0.75)), "p90": float(q(0.90)), "max": float(credits[-1])},
                     "buckets": {}}
            entry["buckets"] = {label: credit_block(group) for label, group in bucketize(rows).items()}
            resolved = [r for r in rows if r["status"] == "RESOLVED"]
            entry["spearman_credit_vs_net"] = spearman([float(r["raw_credit"]) for r in resolved], [float(r["net"]) for r in resolved])
            entry["spearman_credit_vs_stop"] = spearman([float(r["raw_credit"]) for r in resolved], [1.0 if r["reason"] == "STOP" else 0.0 for r in resolved])
            entry["all"] = credit_block(rows)
            out.setdefault(scenario, {})[name] = entry
    return out


# ---------------------------------------------------------------------------------------------------------------------
# D4: missing marks

def gap_block(rows):
    resolved = [r for r in rows if r["status"] == "RESOLVED"]
    n = len(resolved)
    net = [D(r["net"]) for r in resolved]
    wins, losses = [x for x in net if x > 0], [x for x in net if x < 0]
    marks = sum(max(1, (_minutes(r["fill_time"]) - _minutes(r["entry"])) // 5) for r in resolved)      # scheduled 5-minute marks, gaps included
    gaps = sum(r["gaps_before_exit"] for r in resolved)
    return {"trades": len(rows), "resolved": n, "unresolved": len(rows) - n, "total_net": money(sum(net, D(0))),
            "mean_net": None if not n else money(sum(net, D(0)) / n), "win_rate_pct": pct(len(wins), n),
            "gross_profit": money(sum(wins, D(0))), "gross_loss": money(sum(losses, D(0))),
            "stops": sum(1 for r in resolved if r["reason"] == "STOP"), "targets": sum(1 for r in resolved if r["reason"] == "TARGET"),
            "deadline": sum(1 for r in resolved if r["reason"] == "DEADLINE"),
            "mean_holding_minutes": None if not n else round(sum(_minutes(r["fill_time"]) - _minutes(r["entry"]) for r in resolved) / n, 1),
            "mean_gaps": None if not rows else round(sum(r["gaps_before_exit"] for r in rows) / len(rows), 2),
            "scheduled_marks_to_exit": marks, "gaps_before_exit": gaps,
            "gap_rate_per_scheduled_mark_pct": pct(gaps, marks),
            "stop_exits_per_observed_mark_pct": pct(sum(1 for r in resolved if r["reason"] == "STOP"), marks - gaps)}


def fill_depth(rows):
    """How deep below the target level (or above the stop level) the exit fill landed, as debit / scenario credit."""
    targets = [D(r["fill_debit"]) / D(r["credit"]) for r in rows if r["status"] == "RESOLVED" and r["reason"] == "TARGET"]
    stops = [D(r["fill_debit"]) / D(r["credit"]) for r in rows if r["status"] == "RESOLVED" and r["reason"] == "STOP"]
    q = lambda xs, p: None if not xs else round(float(sorted(xs)[min(len(xs) - 1, int(p * (len(xs) - 1)))]), 3)
    tgt_net = [D(r["net"]) for r in rows if r["status"] == "RESOLVED" and r["reason"] == "TARGET"]
    return {"target_fills": len(targets), "target_debit_over_credit": {"min": q(targets, 0), "median": q(targets, 0.5), "p90": q(targets, 0.9), "max": q(targets, 1)},
            "target_fills_at_or_below_0.15_of_credit": sum(1 for x in targets if x <= D("0.15")),
            "gross_profit_from_targets": money(sum((x for x in tgt_net if x > 0), D(0))),
            "stop_fills": len(stops), "stop_debit_over_credit": {"min": q(stops, 0), "median": q(stops, 0.5), "p90": q(stops, 0.9), "max": q(stops, 1)}}


def expected_hidden_stops(rows):
    """If the missing marks were like the observed ones (an assumption, not a finding), the expected number of stops hidden in the gaps
    is the number of gaps before exit times the stop-exit rate per observed mark."""
    b = gap_block(rows)
    gaps, rate = b["gaps_before_exit"], b["stop_exits_per_observed_mark_pct"]
    return {"gaps_before_exit": gaps, "stop_exits_per_observed_mark_pct": rate,
            "expected_hidden_stops_if_gaps_were_ordinary_marks": None if rate is None else round(gaps * rate / 100, 2)}


def stress_hidden_stops(rows):
    """Illustrative arithmetic only: replace each gap-exposed target or deadline exit by the SMALLEST loss a stop could have caused
    (stop debit exactly 2.00 x credit, i.e. net = -100 x credit - fee). A real hidden stop could lose more; this is not a result."""
    exposed = [r for r in rows if r["status"] == "RESOLVED" and r["gaps_before_exit"] > 0 and r["reason"] in ("TARGET", "DEADLINE")]
    total = sum((D(r["net"]) for r in rows if r["status"] == "RESOLVED"), D(0))
    damage = [(D(r["net"]) - (-D(100) * D(r["credit"]) - D(r["fee"]))) for r in exposed]
    flipped = total - sum(damage, D(0))
    mean_damage = None if not damage else sum(damage, D(0)) / len(damage)
    return {"exposed_target_or_deadline_trades": len(exposed), "total_as_reported": money(total),
            "total_if_all_replaced_by_minimum_stop_loss": money(flipped),
            "mean_damage_per_replacement": None if mean_damage is None else money(mean_damage),
            "replacements_needed_to_erase_total": None if not mean_damage or total <= 0 else round(float(total / mean_damage), 1)}


def gap_diagnosis(trades):
    out = {}
    for scenario in SCENARIOS:
        for fill in ("ZERO_DELAY",):
            for v in VARIANTS:
                rows = list(trades[(v, scenario, fill)].values())
                exposed = [r for r in rows if r["gaps_before_exit"] > 0]
                free = [r for r in rows if r["gaps_before_exit"] == 0]
                block = {"all": gap_block(rows), "gap_exposed": gap_block(exposed), "gap_free": gap_block(free),
                         "gap_exposed_1_gap": gap_block([r for r in rows if r["gaps_before_exit"] == 1]),
                         "gap_exposed_2_or_more": gap_block([r for r in rows if r["gaps_before_exit"] >= 2]),
                         "fill_depth": fill_depth(rows), "fill_depth_gap_exposed": fill_depth(exposed), "fill_depth_gap_free": fill_depth(free),
                         "expected_hidden_stops_under_random_missingness": expected_hidden_stops(rows),
                         "illustrative_hidden_stop_stress": stress_hidden_stops(rows)}
                out.setdefault(scenario, {})[v] = block
    return out


# ---------------------------------------------------------------------------------------------------------------------
# D5: concentration and stability

def drawdown_detail(daily_rows, calendar, field="cum_low"):
    peak = D(0)
    peak_day = None
    worst = (D(0), None, None)
    cum = D(0)
    path = []
    for day in calendar:
        cum = dec(daily_rows[day][field])
        path.append((day, cum))
        if cum >= peak:
            peak, peak_day = cum, day
        elif peak - cum > worst[0]:
            worst = (peak - cum, peak_day, day)
    end = path[-1][1]
    return {"max_drawdown": money(worst[0]), "peak_date": worst[1], "trough_date": worst[2], "final_cumulative": money(end),
            "peak_value": money(dict(path)[worst[1]]) if worst[1] else 0.0,
            "highest_cumulative": money(max([c for _, c in path] + [D(0)])), "lowest_cumulative": money(min([c for _, c in path] + [D(0)]))}


def concentration(rows, daily_rows, calendar):
    resolved = [r for r in rows if r["status"] == "RESOLVED"]
    net = sorted((D(r["net"]) for r in resolved), reverse=True)
    wins, losses = [x for x in net if x > 0], sorted(x for x in net if x < 0)
    total = sum(net, D(0))
    gp, gl = sum(wins, D(0)), sum(losses, D(0))
    out = {"trades": len(resolved), "total_net": money(total), "gross_profit": money(gp), "gross_loss": money(gl),
           "average_win": None if not wins else money(gp / len(wins)), "average_loss": None if not losses else money(gl / len(losses)),
           "payoff_ratio": None if not wins or not losses else round(float((gp / len(wins)) / (-gl / len(losses))), 3),
           "win_rate_pct": pct(len(wins), len(net)),
           "break_even_win_rate_at_this_payoff_pct": None if not wins or not losses else round(100 * float((-gl / len(losses)) / ((gp / len(wins)) + (-gl / len(losses)))), 1)}
    for k in (1, 3, 5):
        out[f"top{k}_winners_sum"] = money(sum(wins[:k], D(0)))
        out[f"total_without_top{k}_winners"] = money(total - sum(wins[:k], D(0)))
        out[f"worst{k}_losers_sum"] = money(sum(losses[:k], D(0)))
        out[f"total_without_worst{k}_losers"] = money(total - sum(losses[:k], D(0)))
    out["top5_winners_share_of_gross_profit_pct"] = pct(sum(wins[:5], D(0)), gp)
    out["worst5_losers_share_of_gross_loss_pct"] = pct(sum(losses[:5], D(0)), gl)
    pick = lambda r: {"day": r["day"], "entry": r["entry"], "side": r["side"], "reason": r["reason"], "net": money(D(r["net"])), "raw_credit": float(round(D(r["raw_credit"]), 4))}
    out["largest_winners"] = [pick(r) for r in sorted(resolved, key=lambda r: D(r["net"]), reverse=True)[:5]]
    out["largest_losers"] = [pick(r) for r in sorted(resolved, key=lambda r: D(r["net"]))[:5]]
    months = defaultdict(lambda: [0, D(0)])
    sides = defaultdict(lambda: [0, D(0), 0])
    for r in resolved:
        months[r["day"][:7]][0] += 1
        months[r["day"][:7]][1] += D(r["net"])
        sides[r["side"]][0] += 1
        sides[r["side"]][1] += D(r["net"])
        sides[r["side"]][2] += 1 if D(r["net"]) > 0 else 0
    out["monthly"] = {m: {"trades": v[0], "total_net": money(v[1])} for m, v in sorted(months.items())}
    out["by_side"] = {s: {"trades": v[0], "total_net": money(v[1]), "win_rate_pct": pct(v[2], v[0])} for s, v in sorted(sides.items())}
    out["months_positive"] = sum(1 for v in months.values() if v[1] > 0)
    out["months_with_trades"] = len(months)
    by_exit = defaultdict(lambda: [0, D(0)])
    for r in resolved:
        by_exit[r["reason"]][0] += 1
        by_exit[r["reason"]][1] += D(r["net"])
    out["by_exit"] = {k: {"trades": v[0], "total_net": money(v[1])} for k, v in sorted(by_exit.items())}
    out["drawdown_adverse_series"] = drawdown_detail(daily_rows, calendar, "cum_low")
    out["drawdown_favourable_series"] = drawdown_detail(daily_rows, calendar, "cum_high")
    n_res = len(net)
    if n_res:
        p_hat = len(wins) / n_res
        out["win_rate_standard_error_pct"] = round(100 * (p_hat * (1 - p_hat) / n_res) ** 0.5, 1)
        be = out["break_even_win_rate_at_this_payoff_pct"]
        out["win_rate_minus_break_even_pp"] = None if be is None else round(100 * p_hat - be, 1)
    return out


# ---------------------------------------------------------------------------------------------------------------------
# Extra controls: gap exposure by holding time, conflict wait, entry clock

def gap_by_holding(trades):
    """Gap-exposed vs gap-free outcomes inside the same holding-time stratum, because exposure grows with the number of marks seen."""
    out = {}
    edges = [(0, 30, "<= 30 min"), (31, 60, "31-60 min"), (61, 120, "61-120 min"), (121, 10_000, "> 120 min")]
    for scenario in SCENARIOS:
        for v in VARIANTS:
            rows = [r for r in trades[(v, scenario, "ZERO_DELAY")].values() if r["status"] == "RESOLVED"]
            blocks = {}
            for lo, hi, label in edges:
                stratum = [r for r in rows if lo <= _minutes(r["fill_time"]) - _minutes(r["entry"]) <= hi]
                blocks[label] = {k: {"n": len(g), "total_net": money(sum((D(r["net"]) for r in g), D(0))), "win_rate_pct": pct(sum(1 for r in g if D(r["net"]) > 0), len(g)),
                                     "stops": sum(1 for r in g if r["reason"] == "STOP")}
                                 for k, g in (("gap_exposed", [r for r in stratum if r["gaps_before_exit"] > 0]), ("gap_free", [r for r in stratum if r["gaps_before_exit"] == 0]))}
            out.setdefault(scenario, {})[v] = blocks
    return out


def split_trades(trades, decisions, key):
    out = {}
    for scenario in SCENARIOS:
        for v in VARIANTS:
            groups = defaultdict(list)
            for r in trades[(v, scenario, "ZERO_DELAY")].values():
                if r["status"] == "RESOLVED":
                    groups[key(decisions[(v, r["day"])], r)].append(r)
            out.setdefault(scenario, {})[v] = {g: {"trades": len(rows), "total_net": money(sum((D(r["net"]) for r in rows), D(0))), "mean_net": money(sum((D(r["net"]) for r in rows), D(0)) / len(rows)),
                                                    "win_rate_pct": pct(sum(1 for r in rows if D(r["net"]) > 0), len(rows)), "stop_pct": pct(sum(1 for r in rows if r["reason"] == "STOP"), len(rows))}
                                               for g, rows in sorted(groups.items())}
    return out


def clock_bucket(decision, row):
    m = _minutes(row["entry"])
    return "a: 10:00-10:14" if m < 615 else "b: 10:15-10:29" if m < 630 else "c: 10:30-10:59" if m < 660 else "d: 11:00-11:55"


def wait_bucket(decision, row):
    return "no conflict wait" if decision["conflict_waits"] == 0 else "one conflict wait" if decision["conflict_waits"] == 1 else "two or more conflict waits"


# ---------------------------------------------------------------------------------------------------------------------

def run(run_dir, decision_seal, manifest_sha, seal_sha):
    manifest, trades, daily, calendar, decisions = load(run_dir, decision_seal, manifest_sha, seal_sha)
    support = {v: {d: decisions[(v, d)]["supported"] for d in calendar} for v in VARIANTS}
    result = {"label": LABEL, "run001_manifest_sha256": manifest_sha, "calendar_dates": len(calendar), "pairs": {}, "credit": credit_diagnosis(trades),
              "gaps": gap_diagnosis(trades), "gaps_by_holding_time": gap_by_holding(trades),
              "by_conflict_wait": split_trades(trades, decisions, wait_bucket), "by_entry_clock": split_trades(trades, decisions, clock_bucket), "concentration": {}}
    detail = {}
    for a, b in (("V06", "V03"), ("V21", "V03"), ("V17", "V03"), ("V03", "V11")):
        dates = [d for d in calendar if support[a][d] and support[b][d]]
        for scenario in SCENARIOS:
            table = pair_table(a, b, scenario, "ZERO_DELAY", daily, trades, decisions, dates)
            block = summarize_pair(table)
            block["common_support_dates"] = len(dates)
            block["trade_changes"] = trade_attributes(table)
            block["conflict_view"] = conflict_view(table)
            block["top_dates"] = top_dates(table)
            block["gate_view"] = gate_view(table, decisions, a)
            block["clock_state_view"] = clock_state_view(table, decisions, a, b)
            result["pairs"].setdefault(f"{a}_vs_{b}", {})[scenario] = block
            detail[f"{a}_vs_{b}|{scenario}"] = [{"day": r["day"], "category": r["category"], "diff": money(r["diff"]),
                                                  "a_entry": r["a"]["entry"], "a_side": r["a"]["side"], "a_reason": r["a"]["reason"], "a_net": money(r["net_a"]),
                                                  "b_entry": r["b"]["entry"], "b_side": r["b"]["side"], "b_reason": r["b"]["reason"], "b_net": money(r["net_b"])} for r in table]
    for scenario in SCENARIOS:
        for v in VARIANTS:
            rows = list(trades[(v, scenario, "ZERO_DELAY")].values())
            result["concentration"].setdefault(scenario, {})[v] = concentration(rows, daily[(v, scenario, "ZERO_DELAY")], calendar)
    return result, detail


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--run-dir", required=True)
    ap.add_argument("--decision-seal", required=True)
    ap.add_argument("--expected-manifest-sha256", required=True)
    ap.add_argument("--expected-decision-seal-sha256", required=True)
    ap.add_argument("--output-dir", required=True, help="must not exist")
    args = ap.parse_args(argv)
    out = Path(args.output_dir)
    out.mkdir(parents=True, exist_ok=False)
    result, detail = run(args.run_dir, args.decision_seal, args.expected_manifest_sha256, args.expected_decision_seal_sha256)
    files = {"diagnosis.json": json.dumps(result, indent=1, sort_keys=True).encode(),
             "pair-dates.json": json.dumps(detail, indent=1, sort_keys=True).encode()}
    for name, data in files.items():
        with open(out / name, "xb") as handle:
            handle.write(data)
    manifest = {"label": LABEL, "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                "inputs": {"run001_manifest_sha256": args.expected_manifest_sha256, "decision_seal_sha256": args.expected_decision_seal_sha256},
                "outputs": {k: hashlib.sha256(v).hexdigest() for k, v in files.items()}}
    with open(out / "manifest.json", "xb") as handle:
        handle.write(json.dumps(manifest, indent=1, sort_keys=True).encode())
    print(json.dumps(manifest, indent=1, sort_keys=True))


if __name__ == "__main__":
    main()
