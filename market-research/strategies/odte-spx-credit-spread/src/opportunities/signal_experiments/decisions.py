"""Apply the frozen MR005 advancement and failure criteria to reported evidence."""

from collections import defaultdict

from pattern_discovery.stats import holm, share
from .metrics import conditioned


def positive(value):
    return value is not None and value > 0


def decide(stats, books, days, cfg, blocks):
    signals = {(r["variant"], r["clock"]): r for r in stats if r["scope"] == "primary" and r["unit"] == "cell"}
    sims = {(r["variant"], r["clock"], r["pricing"], r["spread"], r["policy"]): r
            for r in books if r["scope"] == "primary" and r["cap"] == 1}

    def designated(exp, clock, price):
        return sims[exp, clock, price, cfg["primary_spread"], cfg["primary_policy"]]

    def effect(exp, clock):
        return signals[exp, clock]["conditioned_lift"]

    def advantage(row):
        return row["paired_vs_time_control"]["mean"]

    def resolved(row):
        return (row["paired_vs_time_control"]["resolved_share"] or 0) >= .95

    def support(row):
        return row["assessed_trades"] >= 50 and row["assessed_trade_days"] >= 30

    a, b = (conditioned([r for r in days if r["variant"] == exp and r["clock"] == "0"
                         and r["scope"] == "primary" and r["unit"] == "cell"]) for exp in ("E01", "E02"))
    symmetry = blocks.paired({d: b[d] - a[d] for d in a.keys() & b.keys()})
    primary = [{"comparison": "E01_conditioned", **effect("E01", "0")},
               {"comparison": "E01_baseline_daily", **designated("E01", "0", "baseline")["paired_vs_time_control"]}]
    secondary = [{"comparison": exp, **effect(exp, "0")} for exp in ("E02", "E03", "E04-D1", "E04-D2", "E04-P1", "E04-P2")]
    secondary.append({"comparison": "E02_minus_E01", **symmetry})
    holm(primary)
    holm(secondary)
    decisions = {}

    for exp, control in (("E01", "T-CALL-0"), ("E02", "T-PUT-0")):
        init = signals[exp, "0"]
        base = designated(exp, "0", "baseline")
        stress = {c: designated(exp, c, "conservative") for c in cfg["clocks"]}
        concordant = {c: sum(positive(advantage(sims[exp, c, "conservative", s, policy]))
                             for s in cfg["spreads"] for policy in cfg["policies"]) for c in cfg["clocks"]}
        sig = primary if exp == "E01" else [r for r in secondary if r["comparison"] == exp]
        criteria = {
            "raw_dates_and_coverage": init["signal_days"] >= 30 and (init["robust_recall"] or 0) >= .15,
            "conservative_trade_count_and_dates": all(support(r) for r in stress.values()),
            "at_least_95_percent_resolved_paired_days": all(resolved(r) for r in [base, *stress.values()]),
            "conditioned_lift": (effect(exp, "0")["mean"] or 0) >= .02 and positive(effect(exp, "0")["ci_low"]),
            "baseline_positive_paired_interval": positive(base["paired_vs_time_control"]["ci_low"]),
            "holm_pass": all(r.get("holm_p", 1) <= .05 for r in sig),
            "conservative_pnl_and_pf": all(positive(advantage(r)) and (r["profit_factor"] or 0) > 1 for r in stress.values()),
            "four_of_six_conservative_variants": all(n >= 4 for n in concordant.values()),
            "conservative_drawdown": all(stress[c]["maximum_drawdown"] <=
                                         designated(control, c, "conservative")["maximum_drawdown"] for c in cfg["clocks"])}
        decline = (all(not positive(effect(exp, c)["mean"]) and not positive(advantage(stress[c])) for c in cfg["clocks"])
                   or all(stress[c]["assessed_pnl"] < 0 and not positive(advantage(stress[c])) for c in cfg["clocks"]))
        decisions[exp] = {"status": "Advance to independent validation" if all(criteria.values()) else
                          "Not supported" if decline else "Further exploratory research required",
                          "criteria": criteria, "positive_conservative_variants": concordant}

    e03 = {"adequate_support": signals["E03", "0"]["signal_days"] >= 30 and (signals["E03", "0"]["robust_recall"] or 0) >= .05,
           "negative_primary_lift": effect("E03", "0")["mean"] is not None and effect("E03", "0")["mean"] <= -.02,
           "negative_delayed_clock_lift": positive(-(effect("E03", "15")["mean"] or 0)),
           "holm_pass": next(r for r in secondary if r["comparison"] == "E03").get("holm_p", 1) < .05}
    decisions["E03"] = {"status": "Advance to independent validation" if all(e03.values()) else
                         "Not supported" if all(effect("E03", c)["mean"] is not None and effect("E03", c)["mean"] >= 0
                                                for c in cfg["clocks"]) else "Further exploratory research required",
                         "criteria": e03, "role": "low-prevalence comparison"}
    delayed = ("E04-D1", "E04-D2")
    retention = {k: share(signals[k, "0"]["robust_recall"] or 0, signals["E01", "0"]["robust_recall"]) for k in delayed}
    books_delayed = [designated(v, c, "conservative") for v in delayed for c in cfg["clocks"]]
    e04 = {"E01_advance": decisions["E01"]["status"] == "Advance to independent validation",
           "retention_75_percent": all(r is not None and r >= .75 for r in retention.values()),
           "minimum_conservative_sample": all(support(r) for r in books_delayed),
           "conservative_daily_differences_positive": all(positive(advantage(r)) for r in books_delayed)}
    decline = (all(not positive(advantage(r)) for r in books_delayed)
               and all(x is not None and x <= .75 for x in retention.values()))
    decisions["E04"] = {"status": "Advance to independent validation" if all(e04.values()) else
                        "Not supported" if decline else "Further exploratory research required",
                        "criteria": e04, "raw_recall_relative_to_E01": retention}
    return {"decisions": decisions, "primary_holm": primary, "secondary_holm": secondary}
