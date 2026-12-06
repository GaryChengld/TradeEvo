"""Run the MR019 revaluation only after the committed construction freeze."""

from tempfile import TemporaryDirectory

from pattern_discovery.stats import BlockSummary
from practical_analysis import analyze, attach, fixed_replay
from practical_atlas import case_catalog, render
from practical_source import (committed_seed, entry_inputs, new_run, publish, rows, stage_guard)
from practical_valuation import full
from underlying_risk.source import fingerprints

CODE=("practical_source.py","practical_selection.py","practical_valuation.py",
      "practical_analysis.py","practical_atlas.py","practical_study.py","phase1/pricing.py",
      "realistic_exit/policy.py","pattern_discovery/pricing_clock.py","feature_analysis/association.py",
      "pattern_discovery/stats.py")


def run():
    cfg,phase,hashes=committed_seed()
    f,m,commit=stage_guard()
    freeze_census=rows(f,m,"construction.jsonl.gz")
    reference=rows(f,m,"r3-construction.jsonl.gz")
    dates=m["dates"]
    joined=freeze_census+reference
    ids=[r["position"]["position_id"] for r in joined if r["position"]]
    if len(freeze_census)!=14208 or len(set(ids))!=len(ids):
        raise ValueError("frozen position identities differ")
    with TemporaryDirectory(prefix="mr019-revaluation-") as temp:
        result,marks,context,checks,_,labels,old_windows,old_zones,old,audit,lineage=full(joined,m,cfg,phase,temp)
    cells,windows,zones=attach(freeze_census,result,context,dates)
    if len(result)!=len(ids) or len(marks)!=len(ids):
        raise ValueError("revaluation is missing frozen selected IDs")
    print("Recomputed independent width opportunity populations",flush=True)
    summary,strata=analyze(cells,windows,zones,labels,dates)
    replay,pairs,replays=fixed_replay(freeze_census,reference,result,old,dates,BlockSummary(dates))
    cases=case_catalog(cells,pairs)
    limit=cfg["minimum_foundation"]
    gate={}
    for k,s in summary.items():
        quality=s["baseline"]
        overlap=next(x for x in s["overlap"] if x["original"]==("d10w10" if k.endswith("|10") else "d10w5"))
        gate[k]={"mark_feasibility":quality["selected"]/quality["scheduled"]>=limit["feasible_mark_share"],
                 "session_support":quality["days"]>=limit["session_support"],
                 "assessment":quality["payoff"]["resolved"]/quality["selected"]>=limit["resolved_share"]
                     if quality["selected"] else False,
                 "opportunity_turnover":(overlap["disagreement"]["equal_date"] or 0)>=limit["overlap_materiality_pp"]/100}
    _,_,features,_,_,_,_=entry_inputs()
    or_dates={r["day"] for r in features.values() if r["context"]["opening"]}
    if len(or_dates)!=71 or len(old_zones)!=567 or len(old_windows)!=4251:
        raise ValueError("prior OR and opportunity identities differ")
    assets=lambda root:render(root,dates,cells,windows,old_windows,{"audit":audit,"features":features},replay,pairs,cases)
    meta={"dates":dates,"scope_cells":len(cells),"selected_PCv1":sum(r["position"] is not None for r in cells),
          "selected_R3":sum(r["position"] is not None for r in reference),"freeze_commit":commit,
          "selection_candidate_hash":m["outputs_sha256"]["construction.jsonl.gz"],"selection_run":f.name,
          "source":lineage,"frozen_inputs_sha256":hashes,"source_sha256":fingerprints(CODE),"calculator":m["calculator"],
          "original_admissions_E01":sum(r["entry"] is not None for r in replay if
                                        (r["book"],r["configuration"],r["scenario"])==("E01","P1","baseline")),
          "original_complete_OR":len(or_dates),"original_incomplete_OR":len(dates)-len(or_dates),
          "original_candidates":len(labels),"original_windows":len(old_windows),"original_zones":len(old_zones),
          "original_book_records":len(old),"reference_parity":len(checks)}
    return publish(new_run(),"revaluation",meta,{"population-report.json":summary,"market-and-clock-strata.json":strata,
                   "fixed-replay-report.json":replays,"parity.json":checks,"cases.json":cases,"foundation.json":gate},
                   {"revalued-positions.jsonl.gz":result.values(),"model-valuation-paths.jsonl.gz":marks,
                    "practical-opportunity-cells.jsonl.gz":({"day":r["day"],"entry":r["entry"],"side":r["side"],
                        "width":r["width"],"window_id":r["window_id"],"context":r["context"],"status":r["status"],
                        "position_id":r["position"]["position_id"] if r["position"] else None,
                        "label":r["result"]["class"] if r["result"] else None} for r in cells),
                    "practical-windows.jsonl.gz":windows,"practical-robust-zones.jsonl.gz":zones,
                    "fixed-replay.jsonl.gz":replay,"fixed-exact-pairs.jsonl.gz":pairs},assets)


if __name__=="__main__":
    run()
