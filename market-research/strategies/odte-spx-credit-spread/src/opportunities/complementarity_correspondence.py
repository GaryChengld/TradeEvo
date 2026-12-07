"""Join MR031's committed market freeze to exact archived positions and books."""
from collections import Counter
import json

from complementarity_books import MR019, attach_schedule, diagnose
from complementarity_causal import CATEGORIES, CLOCKS, IDENTITY, SETS, any_known
from complementarity_coverage import core_effect, covered, set_summary
from complementarity_market import joined, load_market, paired_state
from complementarity_source import MARKET_CODE, freeze, parent, save
from complementarity_atlas import render
from context_signals.source import market_inputs
from displacement_market import dist
from displacement_source import keyed
from location_admission import sources, validate_census
from location_analysis import linked, opportunity_tape
from location_metrics import validate_lifecycle
from multi_horizon_correspondence import summarize
from multi_horizon_matches import slr
from pattern_discovery.stats import BlockSummary
from practical_source import rows
from risk_discovery_market import SIDES
from run_mr013_market import artifact
from sequential_selection_source import MR028

CODE = ("complementarity_correspondence.py", "complementarity_books.py", "complementarity_atlas.py")


def archived_positions(dates, index):
    market, mm, source, sm, _ = sources()
    construction = keyed(rows(source, sm, "construction.jsonl.gz"), IDENTITY)
    _, census = validate_census(dates, rows(market, mm, "causal.jsonl.gz"), construction)
    pc, pm, pc_sha = parent(MR019, "revaluation-receipt.json", dates)
    inherited, im, i_sha = parent(MR028, "analysis-receipt.json", dates)
    original = keyed(rows(inherited, im, "pcv2-links.jsonl.gz"), IDENTITY)
    archive, labels = linked(rows(pc, pm, "positions.jsonl.gz"), construction,
                             rows(pc, pm, "opportunity-windows.jsonl.gz"), rows(pc, pm, "robust-zones.jsonl.gz"))
    opportunity_tape(rows(pc, pm, "opportunity-cells.jsonl.gz"), labels)
    selected = {}
    for identity, known in archive.items():
        p = known["position"]
        key = tuple(p[k] for k in IDENTITY)
        market = index[key]
        prior = original[key]
        for scenario, outcome in known["pricing"].items():
            validate_lifecycle(p, outcome, scenario)
        if (identity, p, known["pricing"], labels[key], market["label"]) != (
                prior["id"], prior["position"], prior["pricing"], prior["opportunity"], prior["label"]):
            raise ValueError("original PCV2 geometry, archived lifecycle or MR028 mark differs")
        selected[key] = prior
    if Counter(s for _, _, s in selected) != {"PUT": 2827, "CALL": 2368} or selected.keys() != original.keys():
        raise ValueError("exact PCV2 population differs")
    return selected, construction, census, rows(pc, pm, "fixed-replay.jsonl.gz"), {
        "MR019-S01": pc_sha, "MR028_correspondence": i_sha}


def select_group(group, name):
    return [r for r in group if r[name] is True] if name in SETS else [r for r in group if r["category"] == name]


def construction_report(group, dates, selected, construction, blocks):
    def position(row):
        return selected.get(tuple(row[k] for k in IDENTITY))

    result, ledger, stats, day_coverage = {}, [], {}, []
    for side in SIDES:
        all_rows = [r for r in group if r["side"] == side]
        feasible = [r for r in all_rows if position(r)]
        common = [r for r in feasible if r["history_support"]]
        effect, daily = core_effect(common, blocks, dates)
        day_coverage.extend(r | {"side": side} for r in daily)
        result[side] = {"feasible": set_summary(feasible, dates, blocks),
                        "common": set_summary(common, dates, blocks), "primary": effect, "groups": {}}
        stats[side] = {}
        for name in (*SETS, *CATEGORIES):
            m, p, c = (select_group(g, name) for g in (all_rows, feasible, common))
            hits = [{r["day"] for r in g if slr(r) is True} for g in (m, p, c)]
            frames = [position(r) for r in p]
            result[side]["groups"][name] = {"market_marks": len(m), "feasible_marks": len(p), "common_marks": len(c),
                "slr_marks": [sum(slr(r) is True for r in g) for g in (m, p, c)],
                "slr_dates": list(map(len, hits)), "lost_construction_dates": sorted(hits[0] - hits[1]),
                "lost_history_dates": sorted(hits[1] - hits[2]),
                "feasible_rate": len(p) / len(m) if m else None, "common_rate": len(c) / len(m) if m else None,
                "short_strike_distance": dist([r["position"]["distance"] for r in frames]),
                "relative_buffer": dist([r["relative_buffer"] for r in frames])}
            stats[side][name] = summarize(frames, blocks)
        for r in all_rows:
            key = tuple(r[k] for k in IDENTITY)
            p = position(r)
            cell = construction[key]
            ledger.append({**{k: r[k] for k in (*IDENTITY, *SETS, "category", "history_support")},
                           "position_id": p["id"] if p else None,
                           "geometry": p["position"] if p else None,
                           "relative_buffer": p["relative_buffer"] if p else None,
                           "construction_status": cell["status"], "feasible": p is not None,
                           "common": p is not None and r["history_support"]})
    return result, stats, ledger, day_coverage


def daily_feasible(dates, markets, selected):
    for d in dates:
        side = {}
        for s in SIDES:
            group = [markets[d, at, s] for at in CLOCKS]
            common = [r for r in group if r["history_support"] and (d, r["entry"], s) in selected]
            side[s] = {"any_slr": any_known(r["label"]["slr"] for r in common),
                       **{k: covered(common, k) for k in SETS}}
        yield {"day": d, **side, "dual": {k: any_known(side[s][k] for s in SIDES) for k in (*SETS, "any_slr")},
               "direction": paired_state(*(side[s]["U"] for s in SIDES))}


def cases(group, cross, daily, selected, books):
    result = {}
    def first(name, candidates):
        chosen = min(candidates, default=None)
        result[name] = dict(zip(("day", "entry", "side"), chosen, strict=True)) if chosen else None
    for s in SIDES:
        for c in CATEGORIES:
            for known in (True, False):
                first(f"{s} {c} {'SLR' if known else 'non-SLR'}",
                      (tuple(r[k] for k in IDENTITY) for r in group
                       if r["side"] == s and r["category"] == c and slr(r) is known))
        first(f"{s} incremental date", ((r["day"], r["entry"], s) for r in group
              if r["side"] == s and r["category"] == "D_ONLY" and slr(r) is True
              and r["day"] in {d["day"] for d in daily if d[s]["L"] is False and d[s]["U"] is True}))
    first("both qualify, one SLR", ((r["day"], r["entry"], r["outcome"].split("_")[0].upper()) for r in cross
          if r["qualification"] == "both" and r["outcome"] in ("put_only", "call_only")))
    first("SLR with archived Baseline loss", (k for k, p in selected.items()
          if slr(p) is True and p["pricing"]["baseline"]["resolved"] and p["pricing"]["baseline"]["pnl"] < 0))
    first("SLR lost at construction", (tuple(r[k] for k in IDENTITY) for r in group
          if slr(r) is True and r["U"] is True and tuple(r[k] for k in IDENTITY) not in selected))
    first("complementary SLR after prior admission", ((r["day"], r["future_or_no_entry"]["common"][0], r["side"])
          for r in books if r["admitted_slr"] is False and r["future_or_no_entry"]["common"]))
    return result


def run():
    market_root, mm, commit = freeze("market", MARKET_CODE)
    _, cm, causal_commit, dates, _, membership, future, windows = load_market()
    if mm["dates"] != dates or mm["causal_commit"] != causal_commit or mm["causal_hashes"] != cm["outputs_sha256"]:
        raise ValueError("market and causal freeze lineage differs")
    group = joined(membership, future)
    index = keyed(group, IDENTITY)
    selected, construction, census, replay, lineage = archived_positions(dates, index)
    schedules, book_lineage = attach_schedule(dates, selected, replay)
    book_rows, book_summary = diagnose(schedules, index, selected)
    bc = BlockSummary(dates)
    feasibility, economics, positions, paired_days = construction_report(group, dates, selected, construction, bc)
    completed_days = list(daily_feasible(dates, index, selected))
    market = json.loads(artifact(market_root, mm, "market-results.json"))
    gates = {}
    for s in SIDES:
        primary = feasibility[s]["primary"]
        gain = primary["coverage"]["mean"]
        lower, upper = primary["coverage_bounds"]
        verdict = market["sides"][s]["market_gates"] | {"G07": gain > 0 and lower > 0}
        gates[s] = {"gates": verdict, "passes": all(verdict.values()), "G07": {"point": gain, "bounds": [lower, upper],
                    "incremental_dates": primary["U_dates"] - primary["L_dates"],
                    "L_dates": primary["L_dates"], "U_dates": primary["U_dates"]}}
    cross = rows(market_root, mm, "shared-clock.jsonl.gz")
    daily = rows(market_root, mm, "daily-opportunity.jsonl.gz")
    sample_cases = cases(group, cross, daily, selected, book_rows)
    opened, audit = market_inputs()
    if opened != dates:
        raise ValueError("atlas scope differs")
    save("correspondence", dates, CODE,
         {"pcv2-results.json": {"census": census, "feasibility": feasibility,
                               "dual_dates": dict(Counter(r["direction"] for r in completed_days)),
                               "dual_coverage": {k: dict(Counter(str(r["dual"][k]) for r in completed_days))
                                                 for k in (*SETS, "any_slr")}},
          "economic-correspondence.json": economics, "frozen-books.json": book_summary,
          "gates.json": gates, "cases.json": sample_cases},
         {"pcv2-feasibility.jsonl.gz": positions,
          "economic-links.jsonl.gz": (r | {"category": index[key]["category"]} for key, r in selected.items()),
          "pcv2-paired-days.jsonl.gz": paired_days, "pcv2-daily-opportunity.jsonl.gz": completed_days,
          "frozen-book-diagnosis.jsonl.gz": book_rows},
         metadata={"market_freeze_commit": commit, "market_hashes": mm["outputs_sha256"],
                   "archive_lineage": lineage | book_lineage, "option_outcomes_accessed": True},
         render=lambda root: render(root, dates, audit, index, selected, windows, schedules, sample_cases))


if __name__ == "__main__":
    run()
