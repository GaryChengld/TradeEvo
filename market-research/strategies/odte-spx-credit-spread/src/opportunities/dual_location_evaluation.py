"""Evaluate MR032 after authenticating the committed outcome-blind schedule."""
from collections import defaultdict
import json

from complementarity_causal import IDENTITY
from complementarity_source import STUDY as MR031
from context_signals.source import market_inputs
from displacement_source import keyed
from dual_location_admission import BOOKS
from dual_location_atlas import render
from dual_location_economics import economics
from dual_location_market import market
from dual_location_opportunities import diagnose
from dual_location_source import frozen, parent, save
from multi_horizon_paths import windows as slr_windows
from pattern_discovery.stats import BlockSummary
from practical_source import rows
from run_mr013_market import artifact
from sequential_selection_source import MR028

CODE = ("dual_location_evaluation.py", "dual_location_market.py", "dual_location_economics.py",
        "dual_location_opportunities.py", "dual_location_atlas.py")


def evaluation_inputs(dates, causal):
    parent_run, mm, mh = parent(MR028, "market-freeze.json", "market", dates)
    if mm["option_outcomes_accessed"]:
        raise ValueError("MR028 future tape is outside the frozen market scope")
    future = rows(parent_run, mm, "future-risk.jsonl.gz")
    risk = keyed(future, IDENTITY)
    windows = rows(parent_run, mm, "slr-windows.jsonl.gz")
    if risk.keys() != causal.keys() or list(slr_windows(future)) != windows:
        raise ValueError("MR028 exact risk clocks or windows differ")
    pc, pm, ph = parent(MR031, "analysis-receipt.json", "correspondence", dates)
    position = keyed(rows(pc, pm, "economic-links.jsonl.gz"), IDENTITY)
    prior_eligible = keyed(rows(pc, pm, "pcv2-feasibility.jsonl.gz"), IDENTITY)
    if len(position) != 5195 or prior_eligible.keys() != causal.keys():
        raise ValueError("exact PCV2 archive scope differs")
    for key, r in causal.items():
        prior = prior_eligible[key]
        p = position.get(key)
        if (prior["position_id"], prior["common"], prior["L"]) != (r["position_id"], r["eligible"], r["qualifies"]):
            raise ValueError("MR031 ancestry or eligible Location identity differs")
        if (p["id"] if p else None) != r["position_id"] or (p and p["position"] != prior["geometry"]):
            raise ValueError("MR031 geometry or exact archived position differs")
    return risk, windows, position, rows(pc, pm, "pcv2-daily-opportunity.jsonl.gz"), {
        "MR028_market": mh, "MR031_archive": ph, "MR031_selection_output": pm["outputs_sha256"]["economic-links.jsonl.gz"]}


def cases(day, paired):
    tests = {
        "Same-side cap blockage": lambda r: r["capture"] == 0 and r["later_class"] in ("same_only", "both"),
        "Opposite-side cap blockage": lambda r: r["capture"] == 0 and r["later_class"] in ("opposite_only", "both"),
        "Both directions blocked": lambda r: r["capture"] == 0 and r["later_class"] == "both",
        "Unknown admitted risk": lambda r: r["id"] and r["capture"] is None,
        "No entry": lambda r: not r["id"],
    }
    result = {k: next(({p: r[p] for p in ("day", "entry", "side")} for r in day if test(r)), None)
              for k, test in tests.items()}
    for name, predicate in (
            ("Different direction improves capture", lambda r: r["structure"] == "different_direction" and r["value"] == 1),
            ("Different direction loses capture", lambda r: r["structure"] == "different_direction" and r["value"] == -1),
            ("Only D01 enters", lambda r: r["structure"] == "candidate_only")):
        found = min((r for r in paired if predicate(r)), key=lambda r: (r["day"], r["candidate_entry"],
                    r["candidate_side"], r["reference"]), default=None)
        result[name] = {"day": found["day"], "entry": found["candidate_entry"],
                        "side": found["candidate_side"], "reference": found["reference"]} if found else None
    return result


def run():
    root, manifest, commit = frozen()
    dates = manifest["dates"]
    causal_rows = rows(root, manifest, "decision-ledger.jsonl.gz")
    causal = keyed(causal_rows, IDENTITY)
    integrity = json.loads(artifact(root, manifest, "integrity.json"))
    schedules = defaultdict(list)
    for r in rows(root, manifest, "admission-ledger.jsonl.gz"):
        schedules[r["book"]].append(r)
    if set(schedules) != set(BOOKS) or any([r["day"] for r in g] != dates for g in schedules.values()):
        raise ValueError("frozen evaluation book schedules differ")
    risk, windows, position, catalog, lineage = evaluation_inputs(dates, causal)
    blocks = BlockSummary(dates)
    result, active, risk_pairs = market(schedules, risk, causal, blocks, integrity)
    econ, econ_rows, econ_pairs = economics(active, position, causal, blocks, manifest["source"])
    candidate_econ = keyed([r for r in econ_rows if r["book"] == "D01"], ("day", "scenario"))
    diagnosis, day, opportunities = diagnose(dates, active["D01"], causal_rows, risk, candidate_econ)
    for r, c in zip(day, catalog, strict=True):
        if r["day"] != c["day"] or r["opportunity_date"] != c["dual"]["L"] or any(
                bool(r["eligible_by_side"][s]) != c[s]["L"] for s in ("PUT", "CALL")):
            raise ValueError("MR031 dual-Location opportunity dates differ")
    if diagnosis["opportunity_dates"] != 127:
        raise ValueError("MR031 127-date side/common-eligibility catalog differs")
    examples = cases(day, risk_pairs)
    opened, audit = market_inputs()
    if opened != dates:
        raise ValueError("atlas calendar differs")
    market_rows = [{k: r[k] for k in ("book", "day", "entry", "side", "status", "id", "capture", "complete")} |
                   {"label": r["risk"]["label"] if r["risk"] else None}
                   for g in active.values() for r in g]
    save("evaluation", dates, CODE, {"admission_commit": commit, "frozen_hashes": manifest["outputs_sha256"],
                                     "source": lineage, "outcome_access": True},
         {"market.json": result, "economics.json": econ, "opportunity-diagnosis.json": diagnosis,
          "progression.json": {"market": result["progression"], "economic": econ["progression"]}, "cases.json": examples},
         {"market-ledger.jsonl.gz": market_rows, "market-paired-days.jsonl.gz": risk_pairs,
          "economic-ledger.jsonl.gz": econ_rows, "economic-paired-days.jsonl.gz": econ_pairs,
          "opportunity-marks.jsonl.gz": opportunities, "opportunity-days.jsonl.gz": day},
         lambda run: render(run, dates, audit, causal_rows, windows, market_rows, econ_rows, examples))


if __name__ == "__main__":
    run()
