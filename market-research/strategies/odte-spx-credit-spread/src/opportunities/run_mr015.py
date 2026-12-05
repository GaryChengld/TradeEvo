"""Join the frozen causal feature tape to retrospectively selected Policy D opportunity labels."""

from collections import Counter, defaultdict
from itertools import product
import json

from daily_structure_analysis import comparisons, path_tables, point, risk_tables, risk_value, taxonomy, times
from daily_structure_atlas import render, select_cases
from daily_structure_labels import SIDES, SPREADS, adjacent, archive_day, profile, qualify
from feature_analysis.association import quantiles
from morning.audit import opened_file
from pattern_discovery.sources import decode_gzip
from phase1.reporting import write_json
from post_open.source import read_bytes
from realistic_exit.source import OUTPUT as POLICY_ROOT
from run_mr009 import MANIFEST_HASHES, POLICY_RUN
from run_mr013_market import artifact, digest, tape
from run_mr015_features import PREREG, STUDY, frozen_features, new_run
from underlying_risk.source import fingerprints

CODE = ("run_mr015.py", "daily_structure_labels.py", "daily_structure_analysis.py", "daily_structure_atlas.py",
        "run_mr014_options.py", "run_mr013_options.py", "pattern_discovery/stats.py", "feature_analysis/association.py",
        "market_context/analysis.py", "run_mr009.py", "run_mr015_features.py")


def keyed(rows):
    index = {(r["day"],r["entry"]):r for r in rows}
    if len(index)!=len(rows):
        raise ValueError("duplicate scheduled market identity")
    return index


def coverage(profiles,windows,adjacent_rows):
    result=[]
    for spread,side in product(SPREADS,SIDES):
        records=[p["spreads"][spread][side] for p in profiles]
        wins=[w for w in windows if (w["spread"],w["side"])==(spread,side) and w["status"]=="favorable"]
        adverse=[w for w in windows if (w["spread"],w["side"])==(spread,side) and w["status"]=="unfavorable"]
        multi=[w for w in wins if w["multi_mark"]]
        result.append({"spread":spread,"side":side,"dates":len(profiles),"assessed_dates":sum(r["counts"]["assessed"]>0 for r in records),
                       "availability":dict(Counter(r["availability"] for r in records)),
                       "favorable_dates":sum(r["counts"]["favorable"]>0 for r in records),
                       "robust_dates":sum(r["counts"]["robust"]>0 for r in records),
                       "stable_dates":sum(r["counts"]["stable_robust"]>0 for r in records),
                       "favorable_marks":sum(w["marks"] for w in wins),"favorable_windows":len(wins),
                       "unfavorable_windows":len(adverse),"multi_windows":len(multi),"multi_dates":len({w["day"] for w in multi}),
                       "window_subtypes":dict(Counter(w["favorable_subtype"] for w in wins)),
                       "span_minutes":quantiles([w["nominal_span_seconds"]/60 for w in wins]),
                       "multi_span_minutes":quantiles([w["nominal_span_seconds"]/60 for w in multi]),
                       "first_favorable_second":quantiles([r["first"]["favorable"] for r in records if r["first"]["favorable"] is not None]),
                       "adjacent":{str(n):{"states":dict(Counter(r["state"] for r in subset)),
                                           "favorable":sum(r["favorable"] is True for r in subset),
                                           "assessed":sum(r["favorable"] is not None for r in subset),
                                           "pnl_difference":quantiles([r["pnl_difference"] for r in subset if r["pnl_difference"] is not None])}
                                   for n in (-10,-5,5,10) for subset in [[r for r in adjacent_rows if
                                        (r["spread"],r["side"],r["offset_minutes"])==(spread,side,n)]]}})
    capacities=[]
    for spread in SPREADS:
        for side in ("ALL",*SIDES):
            for cohort in ("favorable","robust","stable_robust"):
                c=[(p["spreads"][spread] if side=="ALL" else p["spreads"][spread][side])["capacity"][cohort] for p in profiles]
                capacities.append({"spread":spread,"side":side,"population":cohort,"dates":len(c),"one_or_more":sum(r["one"] for r in c),
                                   "two":sum(r["two"] for r in c),"exactly_one":sum(r["one"] and not r["two"] for r in c),
                                   "no_resolved_qualifier":sum(not r["one"] for r in c),
                                   "holding_blocks_all_pairs_on_dates":sum(r["distinct_opportunity_pairs"]>0 and not r["two"] for r in c),
                                   "unresolved_qualifiers":sum(r["unresolved_qualifying"] for r in c)})
    both={spread:sum(all(p["spreads"][spread][side]["counts"]["favorable"] for side in SIDES) for p in profiles)
          for spread in SPREADS}
    return result,capacities,both


def enriched_profiles(profiles,labels,windows,features,observed):
    by_day=defaultdict(list)
    for r in labels:
        by_day[r["day"]].append(r)
    sample_windows=defaultdict(list)
    cells={r["candidate_id"]:r for r in labels}
    for w in windows:
        if w["status"]=="favorable":
            sample_windows[w["day"],w["side"],w["spread"]].append(w)
    for p in profiles:
        day=p["session_date"]
        for spread,side in product(SPREADS,SIDES):
            subgroup=p["spreads"][spread][side]
            rows=[r for r in by_day[day] if (r["spread"],r["side"])==(spread,side)]
            favorable=[r for r in rows if qualify(r,"favorable")]
            subgroup["pre_entry_structures"]={
                w["window_id"]: point(cells[w["members"][0]],features)["structures"]
                for w in sample_windows[day,side,spread]}
            subgroup["observed_30m_risk_bp"]={tag:quantiles([v for r in group if (v:=risk_value(r,observed,"30","adverse_bp")) is not None])
                                              for tag,group in (("favorable",favorable),("unfavorable",[r for r in rows if qualify(r,"unfavorable")]))}
            paired=[r for r in rows if r["outcomes"]["paired"]]
            subgroup["paired_pricing"]={"assessed":len(paired),
                                        **{k:sum(r["outcomes"][k]["favorable"] or 0 for r in paired)
                                           for k in ("baseline","conservative")}}
    return profiles


def run():
    feature_root, feature_manifest, freeze = frozen_features()
    # Explicitly outcome-guided from here. The commit gate precedes the first replay read.
    parent_folder=POLICY_ROOT/"runs"/POLICY_RUN
    raw=read_bytes(parent_folder/"replay-manifest.json")
    parent=json.loads(raw)
    dates=feature_manifest["dates"]
    if (digest(raw)!=MANIFEST_HASHES["mr006_s01"] or parent["opened_dates"]!=dates or sorted(parent["dates"])!=dates
            or parent["run_id"]!=POLICY_RUN or parent["status"]!="completed" or parent["study"]!="MR006-S01"):
        raise ValueError("Policy D replay no longer matches the fixed opened set")
    out=new_run()
    state={"stage":"retrospective_discovery","status":"started","study":STUDY,"run_id":out.name,"dates":dates,
           "preregistration":PREREG,"feature_freeze":freeze,"feature_run":feature_root.name,"option_parent":POLICY_RUN,
           "feature_manifest_sha256":digest(read_bytes(feature_root/"manifest.json")),"option_manifest_sha256":digest(raw),
           "source_sha256":fingerprints(CODE)}
    manifest=out/"manifest.json"
    write_json(manifest,state)
    print(f"MR015 discovery run {out.name}",flush=True)
    try:
        def source(name):
            return decode_gzip(artifact(feature_root,feature_manifest,name))
        features=keyed(source("features.jsonl.gz"))
        ordered=keyed(source("pre-entry-paths.jsonl.gz"))
        observed={k:r["paths"] for k,r in keyed(source("observed-forward-paths.jsonl.gz")).items()}
        observation_days={r["day"]:r["observations"] for r in source("atlas-observations.jsonl.gz")}
        if not len(features)==3552 or features.keys()!=ordered.keys() or features.keys()!=observed.keys() or sorted(observation_days)!=dates:
            raise ValueError("frozen market identity mismatch")
        by_day=defaultdict(list)
        for r in features.values():
            by_day[r["day"]].append(r)
        all_labels,all_zones,daily,windows,reps=[],[],[],[],[]
        for i,day in enumerate(dates,1):
            blob=read_bytes(opened_file(parent_folder,"replay-days",day,".jsonl.gz"))
            audit=parent["dates"][day]
            if digest(blob)!=audit["sha256"]:
                raise ValueError(f"changed outcome artifact for {day}")
            archive,=decode_gzip(blob)
            if len(archive["candidates"])!=audit["candidates"] or len(by_day[day])!=24:
                raise ValueError(f"unexpected candidate or feature schedule for {day}")
            cells,zones=archive_day(day,by_day[day],archive)
            session,runs,ranks=profile(day,cells,by_day[day])
            all_labels.extend(cells)
            all_zones.extend(zones)
            daily.append(session)
            windows.extend(runs)
            reps.extend(ranks)
            if i%50==0 or i==len(dates):
                print(f"Authenticated outcomes and built profiles on {i}/{len(dates)} dates",flush=True)
        idx={r["candidate_id"]:r for r in all_labels}
        if len(idx)!=len(all_labels) or len(idx)!=21312 or len(daily)!=148:
            raise ValueError("MR015 exact candidate universe mismatch")
        next_to=list(adjacent(windows,all_labels,idx))
        day_counts,capacities,both=coverage(daily,windows,next_to)
        comparison,primary,matched,hard=comparisons(all_labels,windows,features,dates)
        recurring=list(taxonomy(all_labels,windows,features,observed,dates))
        paths=list(path_tables(windows,reps,idx,features,ordered))
        cases=select_cases(all_labels,daily,features,hard,recurring)
        window_index={w["window_id"]:w for w in windows}
        zone_index={z["zone_id"]:z for z in all_zones}
        case_details={n:{"selection":case,"examples":[{"candidate_id":key,
                                                       "hindsight_window":window_index[idx[key]["window_id"]],
                                                       "inherited_zone":zone_index.get(idx[key]["original_zone"]),
                                                       "modeled_outcomes":idx[key]["outcomes"],
                                                       "pre_entry":ordered[idx[key]["day"],idx[key]["entry"]],
                                                       "observable_features":point(idx[key],features),
                                                       "later_observed_path_30m":observed[idx[key]["day"],idx[key]["entry"]].get("30")}
                                                      for key in case["candidates"]]} if case else None for n,case in cases.items()}
        tables={"daily-coverage.json":day_counts,"capacity-summary.json":capacities,"both-directions.json":both,
                "primary-comparisons.json":primary,"reference-comparisons.json":comparison,"recurring-structures.json":recurring,
                "path-and-context-summary.json":paths,"observed-risk-summary.json":list(risk_tables(all_labels,observed,windows)),
                "clock-segment-summary.json":list(times(all_labels,windows,features,observed)),
                "representative-cases.json":case_details}
        files={"daily-profiles.jsonl.gz":enriched_profiles(daily,all_labels,windows,features,observed),
               "candidate-labels.jsonl.gz":all_labels,"original-policy-d-zones.jsonl.gz":all_zones,
               "windows.jsonl.gz":windows,"representatives.jsonl.gz":reps,"adjacent-window-marks.jsonl.gz":next_to,
               "hard-negatives.jsonl.gz":hard,"matched-references.jsonl.gz":matched}
        for name,value in tables.items():
            write_json(out/name,value)
        for name,value in files.items():
            tape(out/name,value)
        assets=render(out,daily,windows,by_day,observation_days,all_labels,cases,paths,ordered)
        if fingerprints(CODE)!=state["source_sha256"]:
            raise ValueError("MR015 analysis source changed during execution")
        state.update(status="completed",slots=len(features),cells=len(idx),sessions=len(daily),original_zones=len(all_zones),
                     windows=len(windows),atlas_assets=len(assets),outputs_sha256={
                         name:digest(read_bytes(out/name)) for name in (*tables,*files,*assets)})
    except BaseException as error:
        state.update(status="failed",error=str(error))
        raise
    finally:
        write_json(manifest,state)
    return out


if __name__=="__main__":
    print(run())
