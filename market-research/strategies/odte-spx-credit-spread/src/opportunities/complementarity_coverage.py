"""MR031 matched-universe coverage and compatible full-schedule bounds."""
from collections import defaultdict
from itertools import accumulate, product
from statistics import mean

from complementarity_causal import CATEGORIES, SETS, any_known
from displacement_market import dist
from location_metrics import estimate
from multi_horizon_matches import adverse, slr
from multi_horizon_paths import PRIMARY

PERIODS = (("Apr-Jun", 4, 6), ("Jul-Sep", 7, 9), ("Oct-Nov", 10, 11))


def possible(flag):
    return (False, True) if flag is None else (flag,)


def capture_options(group):
    states = {(False, False)}
    for row in group:
        available = {(l and y, (l or d) and y)
                     for l, d, y in product(possible(row["L"]), possible(row["D"]), possible(row["label"]["slr"]))}
        states = {(a or l, b or u) for (a, b), (l, u) in product(states, available)}
    return sorted(states)


def precision_limits(group, name):
    fixed = [r["label"]["slr"] for r in group if r[name] is True]
    optional = [r["label"]["slr"] for r in group if r[name] is None]
    if not fixed and not optional:
        return None
    lower_add = sum(v is not True for v in optional)
    upper_add = sum(v is not False for v in optional)
    lower = fixed.count(True) / (len(fixed) + lower_add) if fixed or lower_add else 1.
    upper = (len(fixed) - fixed.count(False) + upper_add) / (len(fixed) + upper_add) if fixed or upper_add else 0.
    return lower, upper


def quality_limit(days):
    required, optional = [], []
    for group in days:
        l, u = (precision_limits(group, name) for name in ("L", "U"))
        if l is None:
            continue
        if all(r["L"] is True or r["D"] is False for r in group):
            bound = (0., 0.)
        else:
            bound = (u[0] - l[1], u[1] - l[0])
        (required if any(r["L"] is True for r in group) else optional).append(bound)
    if not required and not optional:
        return [None, None]
    limits = []
    for i, fn in ((0, min), (1, max)):
        n = len(required)
        subtotal = sum(x[i] for x in required)
        steps = [x[i] for x in optional]
        sample = [subtotal / n] if n else []
        sample.extend((subtotal + total) / j for j, total in enumerate(
            accumulate(sorted(steps, reverse=i == 1)), start=n + 1))
        limits.append(fn(sample))
    return limits


def set_summary(group, dates, blocks):
    supported_slr = [r for r in group if slr(r) is True]
    answer = {}
    for k in (*SETS, *CATEGORIES):
        qualified = [r for r in group if (r[k] is True if k in SETS else r["category"] == k)]
        complete = [r for r in qualified if r["label"]["complete"]]
        lows = [r for r in complete if slr(r) is True]
        outcomes = defaultdict(list)
        for r in complete:
            outcomes[r["day"]].append(int(slr(r)))
        conditional = [r["label"]["delayed"] for r in complete if r["label"]["delayed"] is not None]
        answer[k] = {"qualified": len(qualified), "qualifying_dates": len({r["day"] for r in qualified}),
                     "supported": len(complete), "known_failure_partial": sum(
                         not r["label"]["complete"] and r["label"]["slr"] is False for r in qualified),
                     "unknown_outcomes": sum(r["label"]["slr"] is None for r in qualified),
                     "slr": len(lows), "slr_dates": len({r["day"] for r in lows}),
                     "slr_date_coverage": len({r["day"] for r in lows}) / len(dates),
                     "slr_mark_recall": len(lows) / len(supported_slr) if supported_slr else None,
                     "precision": len(lows) / len(complete) if complete else None,
                     "precision_date": blocks.evaluate(outcomes),
                     "delayed_unconditional": sum(r["label"]["delayed_unconditional"] for r in complete) / len(complete)
                     if complete else None,
                     "early_safe": len(conditional),
                     "delayed_conditional": mean(conditional) if conditional else None,
                     "adverse": {h: dist([adverse(r, h) for r in complete]) for h in PRIMARY},
                     "over30_120": mean(adverse(r, "120") > 30 for r in complete) if complete else None}
    return answer


def core_effect(group, blocks, dates):
    per_day, full_days = defaultdict(list), defaultdict(list)
    for row in group:
        full_days[row["day"]].append(row)
        if row["category"] != "UNKNOWN" and row["label"]["complete"]:
            per_day[row["day"]].append(row)
    daily, quality, tails = [], {}, {}
    for day in dates:
        rows = per_day[day]
        l, u = ([r for r in rows if r[k] is True] for k in ("L", "U"))
        n0, n1 = (sum(slr(r) for r in g) for g in (l, u))
        possible_pairs = capture_options(full_days[day])
        daily.append({"day": day, "L": bool(n0), "U": bool(n1), "gain": int(bool(n1)) - int(bool(n0)),
                      "L_marks": n0, "U_marks": n1, "possible_capture_pairs": possible_pairs,
                      "bounds": [fn(int(b) - int(a) for a, b in possible_pairs) for fn in (min, max)]})
        if l and u:
            quality[day] = [mean(slr(r) for r in u) - mean(slr(r) for r in l)]
            tails[day] = [mean(adverse(r, "120") > 30 for r in u) - mean(adverse(r, "120") > 30 for r in l)]
    q = blocks.evaluate(quality)
    tail_rate = blocks.evaluate(tails)
    periods = {}
    for name, start, end in PERIODS:
        selected = [r for r in daily if start <= int(r["day"][5:7]) <= end]
        n = len(selected)
        periods[name] = {"days": n, "L": sum(r["L"] for r in selected), "U": sum(r["U"] for r in selected),
                         "gain": mean(r["gain"] for r in selected) if n else None,
                         "bounds": [mean(r["bounds"][i] for r in selected) for i in (0, 1)] if n else [None, None]}
    return {"coverage": estimate(blocks, daily, "gain", 1),
            "L_dates": sum(r["L"] for r in daily), "U_dates": sum(r["U"] for r in daily),
            "coverage_bounds": [mean(r["bounds"][i] for r in daily) for i in (0, 1)],
            "coverage_absolute_bounds": {k: [mean(fn(int(p[i]) for p in r["possible_capture_pairs"])
                                          for r in daily) for fn in (min, max)] for i, k in enumerate(("L", "U"))},
            "quality": q, "quality_bounds": quality_limit(full_days.values()),
            "tail_rate": tail_rate, "periods": periods}, daily


def support_group(group):
    return [r for r in group if r["category"] != "UNKNOWN" and r["label"]["complete"]]


def progression(effect, summary):
    d, u, l = (summary[k] for k in ("D_ONLY", "U", "L"))
    c, q = effect["coverage"], effect["quality"]
    def difference(h):
        a, b = (s["adverse"][h].get("p95") for s in (u, l))
        return a - b if a is not None and b is not None else None

    ratio = (u["slr"] - l["slr"]) / l["slr"] if l["slr"] else None
    tails = {"p95_60": difference("60"), "p95_120": difference("120"),
             "strict_over30_120": effect["tail_rate"]["mean"]}
    evidence = {
        "G01_marks": d["supported"], "G01_dates": d["precision_date"]["sessions"],
        "G02_gain": c["mean"], "G02_ci_low": c["ci_low"], "G02_holm": c["holm_p"],
        "G03_relative_mark_gain": ratio, "G04_quality": q["mean"], "G04_quality_lower": effect["quality_bounds"][0],
        "G06_positive_periods": sum(p["gain"] is not None and p["gain"] > 0 for p in effect["periods"].values()),
        **tails,
    }
    def meets(key, predicate):
        return evidence[key] is not None and predicate(evidence[key])

    return evidence, {
        "G01": meets("G01_marks", lambda x: x >= 50) and meets("G01_dates", lambda x: x >= 30),
        "G02": all(meets(k, fn) for k, fn in (("G02_gain", lambda x: x >= .05),
                                              ("G02_ci_low", lambda x: x > 0), ("G02_holm", lambda x: x < .05))),
        "G03": meets("G03_relative_mark_gain", lambda x: x >= .10),
        "G04": all(meets(k, lambda x: x >= -.05) for k in ("G04_quality", "G04_quality_lower")),
        "G05": all(meets(k, lambda x: x < b) for k, b in (("p95_60", 5), ("p95_120", 5), ("strict_over30_120", .05))),
        "G06": evidence["G06_positive_periods"] >= 2,
    }


def covered(group, name):
    return any_known(all_known for all_known in (
        False if r["label"]["slr"] is False or r[name] is False
        else True if r["label"]["slr"] is True and r[name] is True else None for r in group))
