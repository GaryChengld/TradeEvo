"""Stage A market outcomes attached only to committed causal ledgers."""
from collections import Counter, defaultdict
import json

from complementarity_causal import CLOCKS, IDENTITY, SETS, any_known
from complementarity_coverage import core_effect, covered, progression, set_summary, support_group
from complementarity_source import CAUSAL_CODE, MARKET_CODE, freeze, inputs, save
from displacement_market import dist
from displacement_source import keyed
from multi_horizon_matches import adverse, diff, slr, strata, tails
from multi_horizon_paths import PRIMARY, windows as inherited_windows
from pattern_discovery.stats import BlockSummary, holm
from practical_source import rows
from risk_discovery_market import SIDES
from run_mr013_market import artifact

PAIR_STATE = {(False, False): "neither", (True, False): "put_only", (False, True): "call_only", (True, True): "both"}


def paired_state(a, b):
    return "unknown" if None in (a, b) else PAIR_STATE[a, b]


def load_market():
    causal, manifest, commit = freeze("causal", CAUSAL_CODE)
    dates, archive, am, lineage = inputs()
    if dates != manifest["dates"]:
        raise ValueError("market and committed causal dates differ")
    members = rows(causal, manifest, "membership.jsonl.gz")
    market = rows(archive, am, "future-risk.jsonl.gz")
    windows = rows(archive, am, "slr-windows.jsonl.gz")
    if len(market) != 7104 or keyed(market, IDENTITY).keys() != keyed(members, IDENTITY).keys():
        raise ValueError("frozen MR028 outcome clocks differ")
    if list(inherited_windows(market)) != windows:
        raise ValueError("frozen MR028 window identity differs")
    for s, benchmark in zip(SIDES, ((1458, 421, 199), (1363, 470, 192)), strict=True):
        side_windows = [w for w in windows if w["side"] == s]
        if (sum(w["marks"] for w in side_windows), len(side_windows), sum(w["stable"] for w in side_windows)) != benchmark:
            raise ValueError("MR028 opening opportunity census differs")
    return (causal, manifest, commit, dates, lineage, members, market, windows)


def joined(members, outcomes):
    index = keyed(outcomes, IDENTITY)
    return [r | {k: index[tuple(r[c] for c in IDENTITY)][k] for k in ("label", "paths")} for r in members]


def windows_coverage(windows, index):
    for w in windows:
        group = [index[w["day"], t, w["side"]] for t in range(w["start"], w["end"] + 1, 300)]
        if not all(slr(r) is True for r in group) or len(group) != w["marks"]:
            raise ValueError("window does not consist solely of exact SLR marks")
        detail = {}
        for k in SETS:
            entries = [r["entry"] for r in group if r[k] is True]
            detail[k] = {"covers": covered(group, k), "count": len(entries),
                         "first": entries[0] if entries else None, "last": entries[-1] if entries else None,
                         "minutes_to_first": (entries[0] - w["start"]) / 60 if entries else None}
        yield w | {"coverage": detail, "location_displacement": paired_state(
            detail["L"]["covers"], detail["D"]["covers"])}


def overlap(l, d):
    intersection = len(l & d)
    union = len(l | d)
    return {"L": len(l), "D": len(d), "intersection": intersection, "union": union,
            "D_only": len(d - l), "L_only": len(l - d), "jaccard": intersection / union if union else None}


def side_overlap(group, windows):
    report = {}
    supported_slr = [r for r in group if slr(r) is True]
    levels = {"marks": (group, ("day", "entry")), "slr_marks": (supported_slr, ("day", "entry")),
              "qualifying_dates": (group, ("day",)), "slr_dates": (supported_slr, ("day",))}
    for name, (population, keys) in levels.items():
        report[name] = overlap(*({tuple(r[k] for k in keys) for r in population if r[c] is True} for c in ("L", "D")))
    for name, select in (("all_windows", windows), ("single_windows", [w for w in windows if w["marks"] == 1]),
                         ("multi_windows", [w for w in windows if w["marks"] > 1]),
                         ("stable_windows", [w for w in windows if w["stable"]])):
        report[name] = overlap(*({(w["day"], w["start"]) for w in select if w["coverage"][k]["covers"] is True}
                                 for k in ("L", "D")))
        report[name].update(total=len(select), both_same_mark=sum(w["coverage"]["I"]["covers"] is True for w in select),
                            unknown={k: sum(w["coverage"][k]["covers"] is None for w in select) for k in SETS},
                            recalled={k: sum(w["coverage"][k]["covers"] is True for w in select) for k in SETS},
                            known_missed=sum(w["coverage"]["U"]["covers"] is False for w in select))
    return report


def cross_direction(dates, index):
    for day in dates:
        for t in CLOCKS:
            p, c = (index[day, t, s] for s in SIDES)
            q, y = (p["U"], c["U"]), (slr(p), slr(c))
            yield {"day": day, "entry": t, "qualification": paired_state(*q), "outcome": paired_state(*y),
                   "put_qualified": q[0], "call_qualified": q[1], "put_slr": y[0], "call_slr": y[1],
                   "put_covered": covered([p], "U"), "call_covered": covered([c], "U"),
                   "hindsight_either_slr": any_known(y),
                   "opposite_slr_when_only_qualifier_not_slr":
                       ((q == (True, False) and y == (False, True)) or (q == (False, True) and y == (True, False)))
                       if None not in (*q, *y) else None}


def scheduled_days(dates, index):
    for day in dates:
        sides = {}
        for side in SIDES:
            g = [index[day, t, side] for t in CLOCKS]
            sides[side] = {"any_slr": any_known(r["label"]["slr"] for r in g),
                           **{k: covered(g, k) for k in SETS}}
        yield {"day": day, **sides, "dual": {k: any_known(sides[s][k] for s in SIDES) for k in (*SETS, "any_slr")},
               "union_direction": paired_state(*(sides[s]["U"] for s in SIDES))}


def analyze_matches(links, index, audit, blocks):
    groups, ledger = defaultdict(list), []
    for p in links:
        day, side = p["day"], p["side"]
        a, b = (index[day, p[k], side] for k in ("exposed", "reference"))
        group = p["comparison"]
        complete = a["label"]["complete"] and b["label"]["complete"]
        ledger.append(p | {"complete": complete, "exposed_slr": slr(a), "reference_slr": slr(b)})
        if complete:
            groups[group].append((a, b))
    results = {}
    for group, counts in audit.items():
        supported = groups[group]
        refs = Counter((b["day"], b["entry"]) for _, b in supported)
        results[group] = counts | {"complete": len(supported), "outcome_loss": counts["matched"] - len(supported),
            "supported_reference_reuse": len(supported) - len(refs),
            "range_balance": {h: dist([a["ranges"][h] - b["ranges"][h] for a, b in supported]) for h in ("15", "30")},
            "slr": diff(supported, slr, blocks),
            "delayed": diff(supported, lambda r: r["label"]["delayed_unconditional"], blocks),
            "adverse": {h: diff(supported, lambda r: adverse(r, h), blocks) for h in PRIMARY},
            "tails": {h: tails(supported, h, blocks) for h in ("60", "120")}}
    return ledger, results


def stability(group, dates, blocks):
    strata_groups = defaultdict(list)
    months = sorted({d[:7] for d in dates})
    for r in group:
        feature = r | {"opening": r["opening_complete"]}
        for k, value in strata(feature).items():
            strata_groups[k, value].append(r)
        for month in months:
            if r["day"][:7] != month:
                strata_groups["leave_month", month].append(r)
    result = defaultdict(dict)
    for (kind, value), rows in sorted(strata_groups.items()):
        if kind in ("month", "opening", "leave_month"):
            calendar = [d for d in dates if any(r["day"] == d for r in rows)]
        else:
            calendar = dates
        effect, _ = core_effect(rows, blocks, calendar)
        result[kind][value] = effect | {"scheduled_marks": len(rows), "supported_marks": len(support_group(rows)),
                                       "observed_dates": len({r["day"] for r in rows})}
    return dict(result)


def run():
    causal, cm, rev, dates, lineage, membership, market, windows = load_market()
    group = joined(membership, market)
    index = keyed(group, IDENTITY)
    blocks = BlockSummary(dates)
    wk = list(windows_coverage(windows, index))
    cross = list(cross_direction(dates, index))
    daily = list(scheduled_days(dates, index))
    prep_audit = json.loads(artifact(causal, cm, "matching-audit.json"))
    match_rows, matched = analyze_matches(rows(causal, cm, "match-identities.jsonl.gz"), index, prep_audit, blocks)
    sides, date_pairs = {}, []
    for side in SIDES:
        side_rows = [r for r in group if r["side"] == side]
        common = support_group(side_rows)
        effect, calendar = core_effect(side_rows, blocks, dates)
        date_pairs.extend(r | {"side": side} for r in calendar)
        sides[side] = {"full": set_summary(side_rows, dates, blocks), "common": set_summary(common, dates, blocks),
                       "overlap": side_overlap(side_rows, [w for w in wk if w["side"] == side]),
                       "common_overlap": side_overlap(common, []), "primary": effect,
                       "stability": stability(side_rows, dates, blocks)}
    family = [sides[s]["primary"]["coverage"] for s in SIDES]
    for p in family:
        p["holm_input"] = p["directional_p"] if p["directional_p"] is not None else 1.
    holm(family, "holm_input")
    for s in SIDES:
        row = sides[s]
        row["gate_evidence"], row["market_gates"] = progression(row["primary"], row["common"])
    group_cross = {}
    for q in ("neither", "put_only", "call_only", "both", "unknown"):
        subset = [r for r in cross if r["qualification"] == q]
        group_cross[q] = {"marks": len(subset), "outcomes": dict(Counter(r["outcome"] for r in subset)),
                          "put_slr": sum(r["put_slr"] is True for r in subset),
                          "call_slr": sum(r["call_slr"] is True for r in subset),
                          "opposite_saves": sum(r["opposite_slr_when_only_qualifier_not_slr"] is True for r in subset)}
    report = {"sides": sides, "cross": group_cross, "dual_dates": dict(Counter(r["union_direction"] for r in daily)),
              "dual_date_coverage": {k: dict(Counter(str(r["dual"][k]) for r in daily)) for k in (*SETS, "any_slr")},
              "side_condition_overlap_matrix": {
                  f"{s}/{k} vs {t}/{j}": overlap(
                      {(r["day"], r["entry"]) for r in group if r["side"] == s and r[k] is True},
                      {(r["day"], r["entry"]) for r in group if r["side"] == t and r[j] is True})
                  for s in SIDES for k in ("L", "D") for t in SIDES for j in ("L", "D")}}
    save("market", dates, MARKET_CODE,
         {"market-results.json": report, "matched-results.json": matched},
         {"side-coverage.jsonl.gz": (r | {"slr_complete": r["label"]["complete"], "slr": r["label"]["slr"],
                                         "delayed": r["label"]["delayed_unconditional"],
                                         "path_category": r["label"]["category"]}
                                    for r in ({k: r[k] for k in (*IDENTITY, *SETS, "category", "label")} for r in group)),
          "matched-outcomes.jsonl.gz": match_rows, "shared-clock.jsonl.gz": cross, "windows.jsonl.gz": wk,
          "daily-opportunity.jsonl.gz": daily, "paired-coverage-days.jsonl.gz": date_pairs},
         metadata={"future_risk_accessed": True, "option_outcomes_accessed": False,
                   "causal_commit": rev, "causal_hashes": cm["outputs_sha256"], "lineage": lineage})


if __name__ == "__main__":
    run()
