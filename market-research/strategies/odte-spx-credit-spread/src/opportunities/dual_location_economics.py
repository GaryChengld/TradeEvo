"""MR032 archived scenario evaluation using MR021/MR030 accounting."""
from collections import defaultdict
from math import fsum, isclose

from displacement_source import keyed
from dual_location_admission import ORIGINAL, REFERENCES
from dual_location_market import scope_keys, structure
from dual_location_source import parent
from location_metrics import book_row, correct_family, paired, passes, summarize_pair
from pattern_discovery.stats import chronology
from post_entry_lifecycle import SCENARIOS
from practical_source import rows
from sequential_selection_economics import economic_summary
from sequential_selection_source import MR021


def exit_status(row, clock):
    if not row or not row["outcome"]["resolved"]:
        return "unknown_exit"
    exit_clock = row["outcome"]["exit_event"]["exit_second"]
    return "while_open" if clock < exit_clock else "after_exit" if clock > exit_clock else "at_exit"


def gates(candidate, periods, pairs):
    ab = {"resolved_40": candidate["resolved"] >= 40, "dates_35": candidate["admitted"] >= 35,
          "resolution_90pct": bool(candidate["admitted"] and candidate["resolved"]/candidate["admitted"] >= .90),
          "net_positive": candidate["known_net"] > 0, "expectancy_10": passes(candidate["expectancy"], lambda x: x >= 10),
          "lower_bound_positive": passes(candidate["low"], lambda x: x > 0),
          "two_positive_periods": sum(p["known_net"] > 0 for p in periods) >= 2}
    rel = {}
    for ref, r in pairs.items():
        b = r["baseline"]
        e = b["complete_case"]
        rel[ref] = {"joint_resolved_25": b["joint_resolved_trades"] >= 25, "schedule_identified_110": e["sessions"] >= 110,
                    "mean_15": passes(e["mean"], lambda x: x >= 15), "positive_ci": passes(e["ci_low"], lambda x: x > 0),
                    "lower_bound_15": passes(b["lower_daily"], lambda x: x >= 15),
                    "holm": passes(e["holm_p"], lambda x: x < .05), "conservative_positive": r["conservative"]["known"] > 0}
    enough = all(ab[k] for k in ("resolved_40", "dates_35", "resolution_90pct")) and all(
        q["joint_resolved_25"] and q["schedule_identified_110"] for q in rel.values())
    advance = all(ab.values()) and all(all(q.values()) for q in rel.values())
    return {"status": "INSUFFICIENT SUPPORT" if not enough else "PASS" if advance else "FAIL",
            "absolute": ab, "relative": rel}


def partition(pairs):
    out = defaultdict(list)
    for r in pairs:
        out[r["structure"]].append(r)
    return {k: {"dates": len(v), "identified_dates": sum(x["delta"] is not None for x in v),
                "joint_resolved": sum(x["both_resolved"] for x in v),
                "known_component": fsum(x["known_component"] for x in v),
                "same_clock": sum(x["candidate_entry"] == x["reference_entry"] and
                                  x["candidate_entry"] is not None for x in v)}
            for k, v in out.items()}


def economic_stability(group, dates, causal):
    bins = defaultdict(list)
    months = sorted({d[:7] for d in dates})
    for row in group:
        for k in scope_keys(row, causal):
            bins[k].append(row)
        for m in months:
            if not row["day"].startswith(m):
                bins["leave_month/" + m].append(row)
    return {k: economic_summary(g) for k, g in sorted(bins.items())}


def economics(active, archive, causal, blocks, source):
    root, m, sha = parent(MR021, "analysis-receipt.json", "analysis")
    if (m["admission_hashes"], m["admission_commit"]) != (source["MR021_admission_hashes"], source["MR021_admission_commit"]):
        raise ValueError("MR021 original economics lineage differs")
    original = keyed([r for r in rows(root, m, "books.jsonl.gz") if r["book"] in ORIGINAL.values()],
                     ("book", "scenario", "day"))
    books, evaluation = defaultdict(list), []
    for name, group in active.items():
        for r in group:
            day, side, at = r["day"], r["side"], r["entry"]
            p = archive[day, at, side] if r["id"] else None
            if p and p["id"] != r["id"]:
                raise ValueError("admitted position does not match exact archived PCV2 identity")
            for scenario in SCENARIOS:
                x = book_row(r, scenario, p["position"], p["pricing"][scenario], causal[day, at, side],
                             r["risk"], p["opportunity"]) if p else book_row(r, scenario)
                if name in ORIGINAL:
                    ref = original[ORIGINAL[name], scenario, day]
                    fields = ("admission", "status", "position", "outcome", "pnl", "low", "high")
                    if any(ref[k] != x[k] for k in fields):
                        raise ValueError("frozen MR021 admission, payoff or bound changed")
                books[name, scenario].append(x)
                evaluation.append({k: x[k] for k in ("day", "book", "side", "entry", "id", "status", "scenario",
                                                     "state", "pnl", "low", "high", "position", "outcome")})
    per_book = {}
    for (name, scenario), group in books.items():
        summary = economic_summary(group)
        summary["unresolved_including_ineligible"] = summary["admitted"] - summary["resolved"]
        summary["direction"] = {}
        for s in ("PUT", "CALL"):
            side = economic_summary([r for r in group if r["side"] == s])
            side["known_per_all_scheduled_dates"] = side["known_net"] / len(blocks.dates)
            summary["direction"][s] = side
        per_book.setdefault(name, {})[scenario] = summary

    comparison, ledger = {}, []
    for ref in REFERENCES:
        comparison[ref] = {}
        for scenario in SCENARIOS:
            g = []
            a, b = (books[k, scenario] for k in ("D01", ref))
            for x, y in zip(a, b, strict=True):
                g.append(paired(x, y) | {"structure": structure(x, y), "reference": ref, "scenario": scenario,
                    "candidate_id": x["id"], "reference_id": y["id"], "candidate_entry": x["entry"],
                    "reference_entry": y["entry"], "candidate_side": x["side"], "reference_side": y["side"]})
            r = summarize_pair(g, blocks)
            p = partition(g)
            known = per_book["D01"][scenario]["known_net"] - per_book[ref][scenario]["known_net"]
            if not (isclose(r["known"], known, abs_tol=1e-8)
                    and isclose(fsum(x["known_component"] for x in p.values()), known, abs_tol=1e-8)
                    and sum(x["dates"] for x in p.values()) == len(blocks.dates)):
                raise ValueError("paired payoff components do not reconcile")
            comparison[ref][scenario] = r | {"direction_timing_decomposition": p}
            ledger.extend(g)
    correct_family([comparison[k]["baseline"]["complete_case"] for k in REFERENCES])
    baseline = books["D01", "baseline"]
    periods = [economic_summary([r for r in baseline if chronology(r["day"]) == k])
               for k in sorted({chronology(d) for d in blocks.dates})]
    decision = gates(per_book["D01"]["baseline"], periods, comparison)
    decision["candidate_conservative_known_net_positive"] = per_book["D01"]["conservative"]["known_net"] > 0
    return {"books": per_book, "comparisons": comparison, "progression": decision, "MR021_economics": sha,
            "stability": {k + "/" + s: economic_stability(g, blocks.dates, causal) for (k, s), g in books.items()}}, evaluation, ledger
