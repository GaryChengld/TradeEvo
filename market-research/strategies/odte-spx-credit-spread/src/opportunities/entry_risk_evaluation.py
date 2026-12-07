"""Evaluate the exact MR033 freeze against original market and economic outcomes."""
from collections import defaultdict
import json

from complementarity_causal import IDENTITY
from context_signals.source import market_inputs
from displacement_source import keyed
from dual_location_evaluation import evaluation_inputs
from entry_risk_atlas import render
from entry_risk_diagnosis import diagnose
from entry_risk_results import economics, market, REFS
from entry_risk_source import MR032, frozen, parent, save
from pattern_discovery.stats import BlockSummary
from practical_source import rows
from run_mr013_market import artifact

CODE = ("entry_risk_evaluation.py", "entry_risk_results.py", "entry_risk_diagnosis.py", "entry_risk_atlas.py")


def outcomes(dates, causal, source):
    original, om, revision = parent(MR032, "analysis-receipt.json", "evaluation")
    if (om["admission_commit"], om["frozen_hashes"], om["dates"]) != (
            source["MR032_admission_commit"], source["MR032_admission_outputs"], dates):
        raise ValueError("MR032 exact archived reference outcomes differ")
    risk, windows, position, _, lineage = evaluation_inputs(dates, causal)
    historical = [r for r in rows(original, om, "economic-ledger.jsonl.gz") if r["book"] in REFS]
    context = {name: {k: report["books"][k] for k in ("A", "B")}
               for name in ("market", "economics")
               for report in [json.loads(artifact(original, om, name + ".json"))]}
    return risk, windows, position, historical, context, lineage | {"MR032_evaluation_receipt_commit": revision}


def representatives(days, quality):
    cases = {}
    for category in ("A", "B", "C", "D", "E", "F", "G", "neither"):
        r = next((r for r in days if r["category"] == category), None)
        cases["Deferral " + category] = {"day": r["day"], "entry": r["d01_entry"] or r["d02_entry"]} if r else None
    for condition in ("RISK_WARNING", "NO_WARNING", "UNKNOWN"):
        r = min((r for r in quality if r["state"] == condition), key=lambda z: (z["day"], z["entry"], z["side"]), default=None)
        cases[condition] = {k: r[k] for k in ("day", "entry", "side")} if r else None
    return cases


def run():
    root, m, commit = frozen()
    dates = m["dates"]
    causal_rows = rows(root, m, "causal-entry-risk.jsonl.gz")
    decisions = rows(root, m, "decisions.jsonl.gz")
    causal = keyed(causal_rows, IDENTITY)
    integrity = json.loads(artifact(root, m, "integrity.json"))
    schedules = defaultdict(list)
    for r in rows(root, m, "admission-ledger.jsonl.gz"):
        schedules[r["book"]].append(r)
    if set(schedules) != set((*REFS, "D02")) or any([r["day"] for r in g] != dates for g in schedules.values()):
        raise ValueError("registered frozen schedule differs")
    risk, windows, archive, history, context, lineage = outcomes(dates, causal, m["source"])
    blocks = BlockSummary(dates)
    mk, active, compared = market(schedules, risk, causal, blocks, integrity)
    econ, money, currency_pairs = economics(active, archive, causal, blocks, history)
    analysis, days, marks = diagnose(active, decisions, causal, risk, blocks)
    if analysis["net_capture_difference"] != mk["books"]["D02"]["supported_slr"] - mk["books"]["D01"]["supported_slr"]:
        raise ValueError("market and warning diagnosis disagree")
    case = representatives(days, marks)
    scope, audit = market_inputs()
    if scope != dates:
        raise ValueError("atlas scope differs")
    outcomes_ledger = [{k: r[k] for k in ("book", "day", "side", "entry", "id", "status", "complete", "capture")}
                      for g in active.values() for r in g]
    save("evaluation", dates, CODE, {"admission_commit": commit, "admission_outputs": m["outputs_sha256"], "source": lineage},
         {"market.json": mk, "economics.json": econ, "warning-diagnosis.json": analysis, "historical-A-B.json": context,
          "gates.json": {"market": mk["progression"], "economic": econ["progression"]}, "cases.json": case},
         {"market-ledger.jsonl.gz": outcomes_ledger, "market-paired-days.jsonl.gz": compared, "economics-ledger.jsonl.gz": money,
          "economic-paired-days.jsonl.gz": currency_pairs, "warning-marks.jsonl.gz": marks, "deferral-days.jsonl.gz": days},
         lambda run: render(run, dates, audit, decisions, windows, outcomes_ledger, money, case))


if __name__ == "__main__":
    run()
