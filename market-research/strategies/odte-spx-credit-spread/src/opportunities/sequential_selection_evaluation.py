"""Evaluate frozen E03 using MR028 prices first and archived economics second."""
from collections import defaultdict
import json

from context_signals.source import market_inputs
from displacement_source import keyed
from multi_horizon_paths import describe
from pattern_discovery.stats import BlockSummary
from practical_source import rows
from run_mr013_market import artifact
from sequential_selection_atlas import render
from sequential_selection_diagnostics import cases, diagnose
from sequential_selection_economics import ARCHIVED, economics
from sequential_selection_market import market_results
from sequential_selection_source import MR029, freeze, market_archives, open_receipt, save
from underlying_risk.source import fingerprints

CODE = ("sequential_selection_evaluation.py","sequential_selection_market.py","sequential_selection_diagnostics.py",
        "sequential_selection_economics.py","sequential_selection_atlas.py")


def run():
    a,am,rev=freeze()
    decisions=rows(a,am,"decisions.jsonl.gz")
    admissions=rows(a,am,"admissions.jsonl.gz")
    historical=rows(a,am,"historical-state-estimation.jsonl.gz")
    dates,(r,rm),(f,fm),(s,sm)=market_archives()
    if dates!=am["dates"] or dates[20:]!=am["evaluation_dates"]:
        raise ValueError("common calendar differs from admission freeze")
    schedules={"E03":admissions}
    original=rows(s,sm,"schedule.jsonl.gz")
    for k,b in ARCHIVED.items():
        schedules[b]=[x for x in original if x["book"]==k]
    if any([x["day"] for x in g]!=dates for g in schedules.values()) or sum(
            bool(x["admission"]) for x in schedules["E02"])!=109:
        raise ValueError("historical reference schedule differs")
    risk=keyed([x for x in rows(r,rm,"future-risk.jsonl.gz") if x["side"]=="CALL"])
    causal=keyed(rows(f,fm,"causal-episodes.jsonl.gz"))
    if len(risk)!=3552 or risk.keys()!=causal.keys():
        raise ValueError("Call market/causal identities differ")
    for g in risk.values():
        check=describe(g["paths"])
        if any(g["label"][k]!=v for k,v in check.items() if k!="later_anchor"):
            raise ValueError("MR028 market path outcome differs")
    state_by_day={d:next(x for x in decisions if x["day"]==d) for d in dates}
    blocks=BlockSummary(am["evaluation_dates"])
    market,active,capture_pairs=market_results(schedules,risk,state_by_day,blocks)
    if market["historical_reference_148"]["E02"]["supported_slr"]!=39:
        raise ValueError("frozen E02 all-history SLR differs")
    explanation,rejected,day_rows=diagnose(decisions,active,risk,historical)
    chosen=cases(rejected,day_rows)
    windows=defaultdict(list)
    for w in rows(r,rm,"slr-windows.jsonl.gz"):
        if w["side"]=="CALL":
            windows[w["day"]].append(w)
    # From here only: original archived option construction and payoff lifecycle outcomes.
    payoff,econ_ledger,payoff_pairs=economics(dates,active,causal,risk,blocks)
    parent,pm=open_receipt(MR029,"analysis-receipt.json")
    copied=json.loads(artifact(parent,pm,"diagnosis.json"))["feasibility"]["all_non_slr"]["first_counts"]
    if (copied["exists"],copied["cap_only"],copied["same_episode_common"])!=(63,55,40):
        raise ValueError("original MR029 diagnostic identity differs")
    explanation["MR029_full_history_missed_context"]={"non_slr":70,"later":copied["exists"],
        "cap_only":copied["cap_only"],"same_episode_cap_compatible":copied["same_episode_common"]}
    opened,audit=market_inputs()
    if opened!=dates:
        raise ValueError("atlas does not have exact authorized sessions")
    market_ledger=[{"day":r["day"],"book":book,"entry":r["entry"],"id":r["id"],"status":r["status"],
                    "complete":r["complete"],"capture":r["capture"],"label":r["risk"]["label"] if r["risk"] else None}
                   for book,group in active.items() for r in group]
    save("evaluation",{"dates":dates,"evaluation_dates":blocks.dates,"freeze_commit":rev,
                       "frozen_admission_hashes":am["outputs_sha256"],"code":fingerprints(CODE)},
         {"market-results.json":market,"diagnosis.json":explanation,"economics.json":payoff,"cases.json":chosen},
         {"market-admission-ledger.jsonl.gz":market_ledger,"economic-admission-ledger.jsonl.gz":econ_ledger,
          "paired-capture-days.jsonl.gz":capture_pairs,"paired-payoff-days.jsonl.gz":payoff_pairs,
          "eligible-opportunity-outcomes.jsonl.gz":rejected,"selection-dates.jsonl.gz":day_rows},
         lambda root:render(root,dates,audit,decisions,windows,market_ledger,econ_ledger,chosen))


if __name__=="__main__":
    run()
