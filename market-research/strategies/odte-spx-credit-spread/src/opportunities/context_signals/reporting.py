"""Identification, chronological P&L, support and preregistered verdicts."""

from collections import Counter, defaultdict
from statistics import mean

from market_context.analysis import CASES, SPREADS
from pattern_discovery.stats import ROBUST, holm, share
from signal_experiments.metrics import by_period, paired_daily, performance
from .afternoon import summarize
from .market import HORIZONS, REFERENCES, SCOPES, VARIANTS, describe, in_scope, matched, reference
from .replay import BOOK, book_key

CONTRASTS = (("E02", "E01"), ("E02", "A"), ("E01", "A"), ("E03", "X03"), ("E04", "B"), ("E05", "B"))
PRIMARY_SPREAD = "d10w10"


def select_scope(rows, scope, field="entry"):
    return [r for r in rows if in_scope(r[field], scope)]


def zone_sets(zones, cells):
    active = {r["candidate_id"] for r in cells}
    return [active.intersection(z["candidate_ids"]) for z in zones if active.intersection(z["candidate_ids"])]


def flags_for_options(rows):
    baseline = [r["label"]["baseline"] for r in rows]
    labels = [r["label"] for r in rows]
    return {"baseline_assessed": any(r["assessable"] for r in baseline),
            "favorable": any(r["favorable"] for r in baseline),
            "profit_assessed": any(r["valid_exit"] for r in baseline),
            "profitable": any(r["pnl"] is not None and r["pnl"] > 0 for r in baseline),
            "paired": any(r["paired"] for r in labels),
            "robust": any(r["class"] in ROBUST for r in labels),
            "stable": any(r["class"] == "stable_robust" for r in labels)}


def identification(cells, zones):
    for scope in SCOPES:
        eligible = select_scope(cells, scope)
        by_stamp = defaultdict(list)
        for row in eligible:
            by_stamp[row["day"], row["entry"]].append(row)
        for unit, spread in (("directional_timestamp", "all"), *(("cell", s) for s in ("all", *SPREADS))):
            sample = eligible if spread == "all" else [r for r in eligible if r["spread"] == spread]
            groups = list(by_stamp.values()) if unit == "directional_timestamp" else [[r] for r in sample]
            data = [(g[0], flags_for_options(g)) for g in groups]
            stable_zones = zone_sets(zones, sample)
            for name in VARIANTS:
                signal_rows = [r for r in sample if r["signals"][name] is True]
                raw = [(r, label) for r, label in data if r["signals"][name] is True]
                outcomes = Counter(k for _, label in raw for k, val in label.items() if val)
                fired = {r["candidate_id"] for r in signal_rows}
                covered = sum(bool(z & fired) for z in stable_zones)
                opportunities = sum(l["robust"] for _, l in data)
                yield {"variant": name, "scope": scope, "unit": unit, "spread": spread,
                       "scheduled": len(data), "raw_signals": len(raw),
                       "signal_timestamps": len({(r["day"], r["entry"]) for r, _ in raw}),
                       "signal_days": len({r["day"] for r, _ in raw}),
                       "unknown": sum(r["signals"][name] is None for r, _ in data),
                       **{k: outcomes[k] for k in ("baseline_assessed", "favorable", "profit_assessed", "profitable", "paired", "robust", "stable")},
                       "favorable_precision": share(outcomes["favorable"], outcomes["baseline_assessed"]),
                       "profitable_precision": share(outcomes["profitable"], outcomes["profit_assessed"]),
                       "robust_precision": share(outcomes["robust"], outcomes["paired"]),
                       "stable_precision": share(outcomes["stable"], outcomes["paired"]),
                       "robust_universe": opportunities, "recall": share(outcomes["robust"], opportunities),
                       "missed_opportunity_rate": share(opportunities - outcomes["robust"], opportunities),
                       "stable_zones": len(stable_zones), "stable_zones_hit": covered,
                       "stable_zone_coverage": share(covered, len(stable_zones))}


def conditioned(cells, blocks):
    for scope in SCOPES:
        sample = select_scope(cells, scope)
        for name, ref in REFERENCES.items():
            group = lambda r: True if r["signals"][name] is True else False if reference(r, ref) is True else None
            for outcome in ("favorable", "profitable", "robust", "stable", "pnl"):
                def value(row):
                    labels = row["label"]
                    b = labels["baseline"]
                    if outcome in ("robust", "stable"):
                        return int(labels["class"] in ROBUST if outcome == "robust" else labels["class"] == "stable_robust") if labels["paired"] else None
                    return (b[outcome] if outcome != "profitable" else int(b["pnl"] > 0) if b["pnl"] is not None else None)
                yield {"scope": scope, "variant": name, "reference": ref, "outcome": outcome,
                       **matched(sample, group, value, blocks, spread=True)}
        exposed = [r for r in sample if r["signals"]["E02"] is True]
        yield {"scope": scope, "variant": "E02", "reference": "A_unconditional", "outcome": "favorable",
               "unconditional_e02": describe([r["label"]["baseline"]["favorable"] for r in exposed
                                               if r["label"]["baseline"]["assessable"]]),
               "unconditional_a": describe([r["label"]["baseline"]["favorable"] for r in sample
                                             if r["label"]["baseline"]["assessable"]])}


def actual_identification(entered, sample, zones):
    by_id = {r["candidate_id"]: r["label"] for r in sample}
    robust = {k for k, r in by_id.items() if r["class"] in ROBUST}
    stable = {k for k in robust if by_id[k]["class"] == "stable_robust"}
    known = {r["candidate_id"] for r in entered if by_id[r["candidate_id"]]["paired"]}
    captured = {r["candidate_id"] for r in entered}
    favorable_known = [by_id[k]["baseline"] for k in captured if by_id[k]["baseline"]["assessable"]]
    profitable = sum(r["resolved"] and r["outcome"]["net_pnl_dollars"] > 0 for r in entered)
    zones_hit = sum(bool(captured & z) for z in zones)
    return {"actual_entry_recall": share(len(captured & robust), len(robust)),
            "actual_missed_opportunity_rate": share(len(robust - captured), len(robust)),
            "actual_stable_recall": share(len(captured & stable), len(stable)), "robust_universe": len(robust),
            "actual_robust_precision": share(len(captured & robust), len(known)),
            "actual_stable_precision": share(len(captured & stable), len(known)),
            "actual_baseline_favorable_precision": share(sum(r["favorable"] for r in favorable_known), len(favorable_known)),
            "actual_profitable_precision": share(profitable, sum(r["resolved"] for r in entered)),
            "actual_stable_zone_coverage": share(zones_hit, len(zones)), "stable_zones": len(zones), "zones_hit": zones_hit}


def day_metrics(day, trades, attempts):
    resolved = [r for r in trades if r["resolved"]]
    pnl = sum(r["outcome"]["net_pnl_dollars"] for r in resolved)
    unknown = [r for r in trades if not r["resolved"]]
    return {"day": day, "trades": len(trades), "assessed_trades": len(resolved), "unresolved": len(unknown),
            "assessed_pnl": pnl, "day_pnl": pnl if not unknown else None,
            "pnl_floor": pnl + sum(r["bound_low"] for r in unknown),
            "pnl_ceiling": pnl + sum(r["bound_high"] for r in unknown),
            "attempt_decisions": dict(Counter(r["decision"] for r in attempts)),
            "attempts_with_eligible_entry_mark": sum(r["executable_mark"] for r in attempts),
            **dict.fromkeys(("robust_hits", "stable_hits", "eligible_robust", "eligible_stable", "label_assessable_trades",
                             "stable_zones", "zones_hit"), 0)}


def fold_days(dates, trades, attempts=()):
    t, a = defaultdict(list), defaultdict(list)
    for row in trades:
        t[row["day"]].append(row)
    for row in attempts:
        a[row["day"]].append(row)
    return [day_metrics(day, t[day], a[day]) for day in dates]


def outcome_stats(dailies, trades):
    p = performance(dailies, trades)
    # Opportunity counts are calculated separately using exact candidate IDs.
    for key in ("robust_hits", "stable_hits", "eligible_robust", "eligible_stable", "label_assessable_trades",
                "stable_zones", "zones_hit", "trade_robust_precision", "trade_robust_coverage", "trade_stable_zone_coverage"):
        p.pop(key, None)
    known = [r["day_pnl"] for r in dailies if r["day_pnl"] is not None]
    good = [r["outcome"] for r in trades if r["resolved"]]
    p.update(average_daily_pnl=mean(known) if known else None,
             observed_subtotal_per_scheduled_session=share(p["assessed_pnl"], len(dailies)),
             median_daily_pnl=p["daily_pnl"].get("median"),
             deadline_frequency=share(sum(r["reason"] == "deadline_liquidation" for r in good), len(good)),
             empirical_break_even_win_rate=1 / (1 + p["win_loss_ratio"]) if p["win_loss_ratio"] else None,
             p99_loss=describe([-r["net_pnl_dollars"] for r in good if r["net_pnl_dollars"] < 0]).get("p99"))
    return p


def summaries(cells, trades, audit, zones, dates):
    t_by, a_by, r_by = defaultdict(list), defaultdict(list), defaultdict(list)
    for t in trades:
        t_by[book_key(t)].append(t)
    for row in audit:
        (r_by if "audit_reason" in row else a_by)[book_key(row)].append(row)
    result, dailies, capture, afternoon = [], {}, [], []
    for name in VARIANTS:
        for spread in SPREADS:
            cell_rows = [r for r in cells if r["spread"] == spread]
            for price in CASES:
                for cap in (1, 2):
                    key = name, spread, price, cap
                    meta = dict(zip(BOOK, key, strict=True))
                    raw, actual, check = a_by[key], t_by[key], r_by[key]
                    for scope in SCOPES:
                        sample = select_scope(actual, scope)
                        intent = select_scope(raw, scope, "due")
                        daily = fold_days(dates, sample, intent)
                        if scope == "primary":
                            dailies[key] = daily
                        eligible = select_scope(cell_rows, scope)
                        active_zones = zone_sets(zones, eligible)
                        reasons = Counter(r["audit_reason"] for r in select_scope(check, scope, "due"))
                        stats = actual_identification(sample, eligible, active_zones)
                        if sum(reasons.values()) != stats["robust_universe"]:
                            raise ValueError(f"capture denominator failed for {key}/{scope}")
                        entered = sum(r["label"] in ROBUST for r in sample)
                        if entered != reasons["entered"]:
                            raise ValueError("robust entry audit does not reconcile")
                        capture.append({**meta, "scope": scope, "loss_reasons": dict(reasons),
                                        "raw_recall": share(stats["robust_universe"] - reasons["pattern_absent"] - reasons["missing_history"],
                                                            stats["robust_universe"]), **stats})
                        line = {**meta, "scope": scope, "position": "all", **outcome_stats(daily, sample), **stats}
                        if scope == "primary":
                            by_day = defaultdict(list)
                            for row in sample:
                                by_day[row["day"]].append(row)
                            line["periods"] = {period: outcome_stats(group, [t for r in group for t in by_day[r["day"]]])
                                               for period, group in by_period(daily).items()}
                            active = sorted((abs(x["assessed_pnl"]), x["day"], x["assessed_pnl"]) for x in daily)
                            line["largest_five_abs_days"] = active[-5:][::-1]
                            afternoon.append({**meta, **summarize(sample)})
                            for rank in range(1, cap + 1):
                                positions = [r for r in sample if r["position"] == rank]
                                result.append({**meta, "scope": scope, "position": str(rank),
                                               **outcome_stats(fold_days(dates, positions), positions)})
                        result.append(line)
    return result, dailies, capture, afternoon


def comparisons(dailies, blocks):
    output = []
    for name, ref in CONTRASTS:
        for spread in SPREADS:
            for pricing in CASES:
                for cap in (1, 2):
                    a, b = (dailies[x, spread, pricing, cap] for x in (name, ref))
                    paired = paired_daily(a, b, blocks)
                    n = paired["sessions"]
                    output.append({"variant": name, "reference": ref, "spread": spread, "pricing": pricing, "cap": cap,
                                   "scheduled_difference": paired["mean"] * n / len(a) if n else None,
                                   "both_active_assessed": sum(x["assessed_trades"] > 0 and y["assessed_trades"] > 0
                                                               for x, y in zip(a, b, strict=True)), **paired})
    primary = [r for r in output if r["spread"] == PRIMARY_SPREAD and r["pricing"] == "baseline" and r["cap"] == 1]
    secondary = [r for r in primary if (r["variant"], r["reference"]) != CONTRASTS[0]]
    holm(secondary)
    return output


def expectancy_interval(trades, blocks):
    arms = defaultdict(list)
    for trade in trades:
        if trade["resolved"]:
            arms[trade["day"]].append(trade["outcome"]["net_pnl_dollars"])
    if not arms:
        return {}
    import numpy as np
    data = np.array([(sum(arms[day]), len(arms[day])) for day in blocks.dates], dtype=float)
    payouts, n = (blocks.weights @ data).T
    est = payouts[n > 0] / n[n > 0]
    return {"lower": float(np.quantile(est, .025)), "upper": float(np.quantile(est, .975))}


def verdicts(performance_rows, paired, market, trades, blocks):
    designate = lambda r: r["spread"] == PRIMARY_SPREAD and r["pricing"] == "baseline" and r["cap"] == 1
    perf = {r["variant"]: r for r in performance_rows if designate(r) and r["scope"] == "primary" and r["position"] == "all"}
    cmp = {(r["variant"], r["reference"]): r for r in paired if designate(r)}
    risk = {r["variant"]: r for r in market if r["scope"] == "primary" and r["horizon"] == "30" and r["metric"] == "adverse_bp"}
    for name, ref in (CONTRASTS[i] for i in (0, 2, 3, 4, 5)):
        a, b, contrast = perf[name], perf[ref], cmp[name, ref]
        r = risk[name]
        coverage = share(r["exposed"]["n"], r["signal_timestamps"])
        support = (contrast["sessions"] >= 110 and contrast["both_active_assessed"] >= 25 and
                   min(a["assessed_trades"], b["assessed_trades"]) >= 40 and
                   min(a["assessed_trade_days"], b["assessed_trade_days"]) >= 35)
        statistical_p = contrast["p_normal_block"] if (name, ref) == CONTRASTS[0] else contrast.get("holm_p")
        gates = {"adequate_support": support, "expectancy_ge_10": a["expectancy"] is not None and a["expectancy"] >= 10,
                 "practical_15": contrast["scheduled_difference"] is not None and contrast["scheduled_difference"] >= 15,
                 "positive_ci_and_family_test": contrast["ci_low"] is not None and contrast["ci_low"] > 0 and
                 statistical_p is not None and statistical_p < .05,
                 "positive_subperiods": sum(v["mean"] > 0 and v["n"] >= 15 for v in contrast["chronology"].values()) >= 2,
                 "market_coverage_ge_90pct": coverage is not None and coverage >= .9,
                 "e02_time_only_positive": name != "E02" or (cmp["E02", "A"]["mean"] or 0) > 0}
        verdict = ("Inconclusive due to insufficient support" if not support else
                   "Not supported" if a["expectancy"] <= 0 or contrast["mean"] <= 0 else
                   "Candidate for independent validation" if all(gates.values()) else "Further exploratory research required")
        book = [t for t in trades if t["variant"] == name and designate(t)]
        yield {"variant": name, "reference": ref, "verdict": verdict, "risk_coverage": coverage,
               "absolute_expectancy": a["expectancy"], "expectancy_interval": expectancy_interval(book, blocks),
               "primary_p": statistical_p, "checks": gates}


def strike_paths(cells, trades):
    selected = defaultdict(set)
    for r in trades:
        selected[book_key(r)].add(r["candidate_id"])
    for name in VARIANTS:
        for spread in SPREADS:
            sample = [r for r in cells if r["spread"] == spread]
            groups = [("raw", None, None, [r for r in sample if r["signals"][name] is True])]
            groups += [("admitted", price, cap, [r for r in sample if r["candidate_id"] in selected[name, spread, price, cap]])
                       for price in CASES for cap in (1, 2)]
            for unit, price, cap, rows in groups:
                for h in HORIZONS:
                    signed = [r["strike_paths"][h] for r in rows if h in r["strike_paths"]]
                    yield {"variant": name, "spread": spread, "unit": unit, "pricing": price, "cap": cap, "horizon": h,
                           "scheduled": len(rows), "assessed": len(signed), "short_strike_penetration": share(sum(signed), len(signed))}


def rank_comparisons(trades):
    grouped = defaultdict(list)
    for trade in trades:
        grouped[book_key(trade)].append(trade)
    for name in VARIANTS:
        for spread in SPREADS:
            for price in CASES:
                one = grouped[name, spread, price, 1]
                first = [r for r in grouped[name, spread, price, 2] if r["position"] == 1]
                second = [r for r in grouped[name, spread, price, 2] if r["position"] == 2]
                get = lambda arr: {r["day"]: (r["entry"], r["outcome"], r["resolved"]) for r in arr}
                first_diff = get(one) != get(first)
                if first_diff:
                    raise ValueError("daily cap changed the first admission or exit")
                shared = [r["outcome"]["net_pnl_dollars"] for r in second if r["resolved"]]
                yield {"variant": name, "spread": spread, "pricing": price, "first_trade_changes": 0,
                       "second_trades": len(second), "second_unresolved": len(second) - len(shared),
                       "second_pnl": sum(shared), "second_expectancy": share(sum(shared), len(shared)),
                       "second_win_rate": share(sum(v > 0 for v in shared), len(shared))}
