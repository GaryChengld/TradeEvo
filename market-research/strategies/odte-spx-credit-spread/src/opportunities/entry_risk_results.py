"""Market and archived scenario estimates for MR033."""
from collections import Counter, defaultdict
from math import fsum, isclose

from displacement_source import keyed
from dual_location_economics import economic_stability, gates as economic_gates, partition
from dual_location_market import capture_contributions, precision_bounds, stability, structure
from location_metrics import book_row, correct_family, diff as gap, estimate, paired, passes, summarize_pair
from multi_horizon_matches import adverse, diff, tails
from multi_horizon_paths import PRIMARY
from pattern_discovery.stats import chronology
from post_entry_lifecycle import SCENARIOS
from sequential_selection_economics import economic_summary
from sequential_selection_market import capture_compare, precision_compare, result, risk_summary

REFS = ("D01", "C")
CANDIDATE = "D02"


def market_gates(summaries, compare, integrity):
    can, ref = summaries[CANDIDATE], summaries["D01"]
    m = compare["D01"]
    cap, precision = m["capture"], m["precision"]
    gates = {
        "G01_support": {"assessed_50": can["supported"] >= 50,
                        "coverage_90pct": passes(can["assessment"], lambda v: v >= .90)},
        "G02_trading_coverage": {"retained_136": can["admissions"] >= 136,
                                 "decline_at_most_5pp": ref["admissions"] - can["admissions"] <= .05 * can["scheduled"]},
        "G03_capture": {"gain_5pp": cap["scheduled_known_difference"] >= .05,
                        "positive_ci": passes(cap["ci_low"], lambda v: v > 0),
                        "directional_p": passes(cap["directional_p"], lambda v: v < .05),
                        "identified_lower_5pp": cap["bounds"][0] >= .05},
        "G04_precision": {"point_nonnegative": passes(precision["mean"], lambda v: v >= 0),
                          "bound_nonnegative": passes(precision["bounds"][0], lambda v: v >= 0)},
        "G05_delayed_expansion": {"increase_under_5pp": passes(m["delayed_delta"], lambda v: v < .05)},
        "G06_tails": {k: passes(v, lambda x: x < (.05 if k == "over30_120" else 5))
                       for k, v in m["tails"].items()},
        "G07_stability": {"two_positive_periods": sum(p["mean"] > 0 for p in cap["chronology"].values()) >= 2},
        "G08_integrity": {k: integrity[k] == 0 for k in ("disabled_veto_mismatches", "direction_lock_violations",
                                                        "cap_violations", "position_identity_violations")} |
                        {"outcome_blind": not integrity["future_information_accessed"], "dates": integrity["dates"] == 148},
    }
    enough = all(gates["G01_support"].values()) and ref["supported"] > 0 and cap["sessions"] > 0
    return {"status": "INSUFFICIENT SUPPORT" if not enough else "PASS" if all(all(g.values()) for g in gates.values())
            else "FAIL", "gates": gates}


def market(schedules, risk, causal, blocks, integrity):
    active = {}
    for name, group in schedules.items():
        view = {(r["day"], r["admission"]["entry"]): risk[r["day"], r["admission"]["entry"], r["side"]]
                for r in group if r["admission"]}
        active[name] = [result(r, view) for r in group]
    books = {k: risk_summary(g) | {"side_counts": dict(Counter(r["side"] for r in g if r["id"])),
             "by_side": {s: risk_summary([r for r in g if r["side"] == s]) for s in ("PUT", "CALL")}}
             for k, g in active.items()}
    comparison, ledger = {}, []
    for ref in REFS:
        a, b = active[CANDIDATE], active[ref]
        x, y = books[CANDIDATE], books[ref]
        c, paired_days = capture_compare(a, b, blocks)
        c |= estimate(blocks, paired_days, "value", 1 if ref == "D01" else None)
        parts, rows = capture_contributions(a, b, paired_days)
        known = x["supported_slr"] - y["supported_slr"]
        if sum(r["known_capture_delta"] for r in parts.values()) != known:
            raise ValueError("capture partitions do not reconcile")
        if ref == "D01" and ({"different_direction", "candidate_only"} & parts.keys()):
            raise ValueError("D02 changed a D01 direction or admitted on an extra date")
        c |= {"scheduled_known_difference": known / len(blocks.dates), "structure_decomposition": parts,
              "trading_coverage_difference": gap(x["coverage"], y["coverage"])}
        precision = precision_compare(a, b, blocks, x, y)
        precision["bounds"] = precision_bounds(a, b)
        same_days = [(i["risk"], j["risk"]) for i, j in zip(a, b, strict=True) if i["complete"] and j["complete"]]
        comparison[ref] = {"capture": c, "precision": precision,
                           "delayed_delta": gap(x["delayed_unconditional"], y["delayed_unconditional"]),
                           "tails": {"p95_" + h: gap(x["complete_horizon_adverse"][h].get("p95"),
                                     y["complete_horizon_adverse"][h].get("p95")) for h in ("60", "120")} |
                                    {"over30_120": gap(x["strict_over30_120"], y["strict_over30_120"])},
                           "paired_adverse": {h: diff(same_days, lambda r: adverse(r, h), blocks) for h in PRIMARY},
                           "paired_tails": {h: tails(same_days, h, blocks) for h in ("60", "120")}}
        ledger.extend(r | {"reference": ref} for r in rows)
    return {"books": books, "comparisons": comparison, "progression": market_gates(books, comparison, integrity),
            "stability": {k: stability(g, blocks.dates, causal) for k, g in active.items()}}, active, ledger


def economics(active, archive, causal, blocks, historical):
    groups, tapes = defaultdict(list), []
    cols = ("day", "book", "side", "entry", "id", "status", "scenario", "state", "pnl", "low", "high", "position", "outcome")
    historical = keyed(historical, ("book", "day", "scenario"))
    if len(historical) != len(REFS)*len(blocks.dates)*len(SCENARIOS):
        raise ValueError("reference economic calendar differs")
    for book, days in active.items():
        for r in days:
            k = (r["day"], r["entry"], r["side"])
            p = archive[k] if r["id"] else None
            if p and p["id"] != r["id"]:
                raise ValueError("archived option geometry identity differs")
            for scenario in SCENARIOS:
                econ = book_row(r, scenario, p["position"], p["pricing"][scenario], causal[k], r["risk"],
                                p["opportunity"]) if p else book_row(r, scenario)
                row = {n: econ[n] for n in cols}
                if book in REFS and row != historical[book, r["day"], scenario]:
                    raise ValueError("MR032 archived economic reference differs")
                groups[book, scenario].append(econ)
                tapes.append(row)
    books = defaultdict(dict)
    for (book, scenario), g in groups.items():
        books[book][scenario] = economic_summary(g) | {"direction": {
            s: economic_summary([r for r in g if r["side"] == s]) for s in ("PUT", "CALL")}}
    comparisons, paired_rows = {}, []
    for ref in REFS:
        comparisons[ref] = {}
        for scenario in SCENARIOS:
            a, b = groups[CANDIDATE, scenario], groups[ref, scenario]
            pp = [paired(x, y) | {"structure": structure(x, y), "reference": ref, "scenario": scenario,
                   "candidate_entry": x["entry"], "reference_entry": y["entry"], "candidate_id": x["id"],
                   "reference_id": y["id"], "candidate_side": x["side"], "reference_side": y["side"]}
                  for x, y in zip(a, b, strict=True)]
            q, parts = summarize_pair(pp, blocks), partition(pp)
            if ref == "D01" and ({"different_direction", "candidate_only"} & parts.keys()):
                raise ValueError("unexpected D02 direction or date")
            total_known = books[CANDIDATE][scenario]["known_net"] - books[ref][scenario]["known_net"]
            if (not isclose(fsum(r["known_component"] for r in parts.values()), total_known, abs_tol=1e-8)
                    or not isclose(q["known"], total_known, abs_tol=1e-8) or len(pp) != len(blocks.dates)):
                raise ValueError("paired economic components do not reconcile")
            comparisons[ref][scenario] = q | {"direction_timing_decomposition": parts}
            paired_rows.extend(pp)
    correct_family([comparisons[k]["baseline"]["complete_case"] for k in REFS])
    periods = [economic_summary([r for r in groups[CANDIDATE, "baseline"] if chronology(r["day"]) == p])
               for p in sorted({chronology(d) for d in blocks.dates})]
    status = economic_gates(books[CANDIDATE]["baseline"], periods, comparisons)
    status["candidate_conservative_known_net_positive"] = books[CANDIDATE]["conservative"]["known_net"] > 0
    return {"books": dict(books), "comparisons": comparisons, "progression": status,
            "stability": {k + "/" + s: economic_stability(g, blocks.dates, causal) for (k, s), g in groups.items()}}, tapes, paired_rows
