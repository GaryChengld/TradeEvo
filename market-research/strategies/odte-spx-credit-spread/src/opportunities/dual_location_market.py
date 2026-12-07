"""MR032 market assessment on the frozen four-book schedule."""
from collections import Counter, defaultdict
from math import fsum

from dual_location_admission import REFERENCES
from location_metrics import correct_family, diff as gap, estimate, passes
from multi_horizon_matches import adverse, binning, diff, tails
from multi_horizon_paths import PRIMARY
from pattern_discovery.stats import chronology
from sequential_selection_market import capture_compare, precision_compare, result, risk_summary


def structure(a, b):
    left, right = a["id"], b["id"]
    if left and right:
        return "same_position" if left == right else "same_side_timing" if a["side"] == b["side"] else "different_direction"
    return "candidate_only" if left else "reference_only" if right else "neither"


def precision_bounds(a, b):
    """Known successes and signed weights for shared unknown identities."""
    sets = [[r for r in group if r["id"]] for group in (a, b)]
    if not all(sets):
        return [None, None]
    terms = defaultdict(list)
    for sign, group in zip((1, -1), sets, strict=True):
        for r in group:
            terms[r["id"]].append((r["capture"], sign / len(group)))
    known, missing = [], []
    for values in terms.values():
        outcomes = {x for x, _ in values}
        if len(outcomes) != 1:
            raise ValueError("shared position has mismatched SLR knownness")
        outcome = outcomes.pop()
        weight = fsum(v for _, v in values)
        if outcome is None:
            missing.append(weight)
        elif outcome == 1:
            known.append(weight)
    return [fsum(known + [fn(x, 0.) for x in missing]) for fn in (min, max)]


def scope_keys(row, causal):
    d, t = row["day"], row["entry"]
    yield "period/" + chronology(d)
    yield "month/" + d[:7]
    first = causal[d, 36010, "PUT"]
    yield "opening/" + ("complete" if first["opening_complete"] else "incomplete")
    if t is not None:
        f = causal[d, t, row["side"]]
        yield "admission/side/" + row["side"]
        yield "admission/core/" + ("core" if t < 39600 else "extension")
        yield "admission/segment/" + str(f["segment"])
        yield "admission/vix/" + binning(f["vix_level"], (15, 25))
        yield "admission/range30/" + binning(f["ranges"]["30"], (10, 20))


def stability(rows, dates, causal):
    groups = defaultdict(list)
    months = sorted({d[:7] for d in dates})
    for r in rows:
        for k in scope_keys(r, causal):
            groups[k].append(r)
        for month in months:
            if not r["day"].startswith(month):
                groups["leave_month/" + month].append(r)
    return {k: risk_summary(g) for k, g in sorted(groups.items())}


def capture_contributions(a, b, paired):
    groups = defaultdict(list)
    for x, y, r in zip(a, b, paired, strict=True):
        kind = structure(x, y)
        groups[kind].append(r | {"structure": kind, "candidate_side": x["side"], "reference_side": y["side"],
                                 "candidate_entry": x["entry"], "reference_entry": y["entry"]})
    parts = {k: {"dates": len(g), "identified": sum(r["value"] is not None for r in g),
                 "known_capture_delta": sum(int(r["candidate_capture"] == 1)-int(r["reference_capture"] == 1) for r in g),
                 "bounds": [sum(r[v] for r in g) for v in ("lower", "upper")],
                 "different_clocks": sum(r["candidate_entry"] != r["reference_entry"] for r in g)}
             for k, g in groups.items()}
    ledger = [r for g in groups.values() for r in g]
    return parts, sorted(ledger, key=lambda r: r["day"])


def progression(books, comparisons, integrity):
    e = books["D01"]
    ok = lambda value, fn: passes(value, fn)
    support = {"assessed_50": e["supported"] >= 50, "coverage_90pct": ok(e["assessment"], lambda x: x >= .90)}
    admission = {"cap": integrity["cap_violations"] == 0, "parity": integrity["parity_mismatches"] == 0,
                 "leakage": not integrity["future_labels_opened"], "scope": integrity["dates"] == 148,
                 "mutual_exclusivity": integrity["same_clock_location_collisions"] == 0}
    results = {}
    for name, r in comparisons.items():
        c, p = r["capture"], r["precision"]
        results[name] = {
            "G02": {"gain_5pp": ok(c["scheduled_known_difference"], lambda x: x >= .05),
                    "positive_ci": ok(c["ci_low"], lambda x: x > 0), "holm": ok(c["holm_p"], lambda x: x < .05),
                    "bound_5pp": c["bounds"][0] >= .05},
            "G03": {"point": ok(p["mean"], lambda x: x >= -.05), "bound": ok(p["bounds"][0], lambda x: x >= -.05)},
            "G04": {"delayed": ok(r["delayed_delta"], lambda x: x < .05)},
            "G05": {k: ok(v, lambda x: x < (.05 if k == "over30_120" else 5)) for k, v in r["tails"].items()},
            "G06": {"positive_periods": sum(v["mean"] > 0 for v in c["chronology"].values()) >= 2},
        }
    checks = all(all(g.values()) for v in results.values() for g in v.values()) and all(admission.values())
    enough = all(support.values()) and all(books[r]["supported"] > 0 and comparisons[r]["capture"]["sessions"] > 0
                                           for r in REFERENCES)
    return {"status": "INSUFFICIENT SUPPORT" if not enough else "PASS" if checks else "FAIL",
            "G01": support, "G07": admission, "reference_gates": results}


def market(schedules, risk, causal, blocks, integrity):
    active = {}
    for k, group in schedules.items():
        risk_view = {(r["day"], r["admission"]["entry"]): risk[r["day"], r["admission"]["entry"], r["side"]]
                     for r in group if r["admission"]}
        active[k] = [result(r, risk_view) for r in group]
    summaries = {k: risk_summary(g) | {"side_counts": dict(Counter(r["side"] for r in g if r["id"]))}
                 for k, g in active.items()}
    by_reference, ledger = {}, []
    for ref in REFERENCES:
        a, b = active["D01"], active[ref]
        x, y = summaries["D01"], summaries[ref]
        cap, daily = capture_compare(a, b, blocks)
        cap |= estimate(blocks, daily, "value", 1)
        decomposition, paired = capture_contributions(a, b, daily)
        n = len(blocks.dates)
        known = x["supported_slr"] - y["supported_slr"]
        if sum(g["known_capture_delta"] for g in decomposition.values()) != known:
            raise ValueError("captured opportunities do not reconcile")
        cap |= {"scheduled_known_difference": known / n, "structure_decomposition": decomposition,
                "calendar_gain": (x["admissions"]-y["admissions"])/n}
        p = precision_compare(a, b, blocks, x, y)
        p["bounds"] = precision_bounds(a, b)
        paired_paths = [(i["risk"], j["risk"]) for i, j in zip(a, b, strict=True) if i["complete"] and j["complete"]]
        by_reference[ref] = {"capture": cap, "precision": p,
            "delayed_delta": gap(x["delayed_unconditional"], y["delayed_unconditional"]),
            "tails": {"p95_" + h: gap(x["complete_horizon_adverse"][h].get("p95"), y["complete_horizon_adverse"][h].get("p95"))
                      for h in ("60", "120")} | {"over30_120": gap(x["strict_over30_120"], y["strict_over30_120"])},
            "shared_admission_adverse": {h: diff(paired_paths, lambda r: adverse(r, h), blocks) for h in PRIMARY},
            "shared_admission_tail": {h: tails(paired_paths, h, blocks) for h in ("60", "120")}}
        ledger.extend(r | {"reference": ref} for r in paired)
    correct_family([by_reference[k]["capture"] for k in REFERENCES])
    return {"books": summaries, "comparisons": by_reference,
            "stability": {k: stability(g, blocks.dates, causal) for k, g in active.items()},
            "progression": progression(summaries, by_reference, integrity)}, active, ledger
