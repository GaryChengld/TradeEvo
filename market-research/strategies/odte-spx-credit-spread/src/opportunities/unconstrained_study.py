"""MR019-S01 guarded revaluation and external deliverable generation."""

from collections import Counter
from tempfile import TemporaryDirectory

from pattern_discovery.stats import BlockSummary
from practical_source import committed_seed, rows
from unconstrained_analysis import candidate_pairs, replay, summarize, windows_for
from unconstrained_atlas import atlas, cases
from unconstrained_source import publish, registration, selection_guard
from unconstrained_valuation import calculate
from underlying_risk.source import fingerprints

CODE=("unconstrained_study.py","unconstrained_source.py","unconstrained_selection.py","unconstrained_valuation.py",
      "unconstrained_analysis.py","unconstrained_atlas.py","practical_analysis.py","practical_valuation.py",
      "pattern_discovery/stats.py","feature_analysis/association.py","phase1/pricing.py","realistic_exit/policy.py")


def run():
    cfg,_=registration()
    _,phase,_=committed_seed()
    source,selection,commit=selection_guard()
    records=rows(source,selection,"construction.jsonl.gz")
    with TemporaryDirectory(prefix="pcv2-java-") as temp:
        out=calculate(records,selection,cfg,phase,temp)
    cells,values,paths,parity,previous,old_windows,old_fixed,old_books,old_values,dates,audit,features,provenance=out
    census=Counter(r["transition"] for r in cells)
    if len(values)!=5195 or len(paths)!=census["G02"]+census["G03"] or len(cells)!=7104:
        raise ValueError("priced and reused positions do not reconcile")
    blocks=BlockSummary(dates)
    windows,zones=windows_for(cells)
    opportunity,transition,strata,descriptors,gates=summarize(cells,previous,windows,old_windows,zones,dates,blocks,cfg)
    candidates,comparison=candidate_pairs(cells,blocks)
    ledger,pairs,performance=replay(cells,old_fixed,old_books,old_values,dates,blocks)
    admissions={b:sum(r["book"]==b and r["scenario"]=="baseline" and r["entry"] is not None for r in ledger)
                for b in ("E01","A","B")}
    if admissions!={"E01":124,"A":144,"B":63} or len(ledger)!=888:
        raise ValueError("frozen original admissions differ")
    or_days={d for (d,_),r in features.items() if r["context"]["opening"]}
    if len(or_days)!=71:
        raise ValueError("opened OR coverage differs")
    examples=cases(cells,ledger)
    tables={"opportunities.json":opportunity,"market-and-outcomes.json":strata,"descriptor-associations.json":descriptors,
            "comparison.json":comparison,"fixed-replay-summary.json":performance,"foundation.json":gates,
            "representative-cases.json":examples,"recalculation-parity.json":parity}
    streams={"positions.jsonl.gz":values.values(),"new-valuation-paths.jsonl.gz":paths,
             "opportunity-cells.jsonl.gz":({k:v for k,v in r.items() if k not in
                 ("previous_result","result","pcv1","position")} | {
                     "position_id":r["position"]["position_id"] if r["position"] else None,
                     "pcv1_position_id":r["pcv1"]["position_id"] if r["pcv1"] else None,
                     "classification":r["result"]["class"] if r["result"] else None} for r in cells),
             "opportunity-windows.jsonl.gz":windows,"robust-zones.jsonl.gz":zones,"opportunity-transitions.jsonl.gz":transition,
             "same-mark-pairs.jsonl.gz":candidates,"fixed-replay.jsonl.gz":ledger,"fixed-replay-pairs.jsonl.gz":pairs}
    meta={"dates":dates,"attempts":len(cells),"selection_run":source.name,"selection_freeze":commit,
          "selection_outputs":selection["outputs_sha256"],"source":provenance,"source_sha256":fingerprints(CODE),
          "original_admissions":admissions,"original_book_days":len(old_books),"positions":len(values),
          "new_paths":len(paths),"reused":census["G01"],"transitions":dict(census),"OR_complete":len(or_days),
          "OR_incomplete":len(dates)-len(or_days)}
    print("Reconciled frozen admissions, opportunities and supported market comparisons",flush=True)
    return publish("revaluation",meta,tables,streams,
                   lambda root:atlas(root,dates,cells,old_windows,windows,ledger,pairs,examples,features,audit))


if __name__=="__main__":
    run()
