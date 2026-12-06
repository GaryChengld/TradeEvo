"""MR024 archived scenario book, paired research metrics and publication."""
from collections import Counter, defaultdict
import json
from math import fsum, isclose

from call_displacement_admission import frozen, historical, save
from call_displacement_atlas import atlas
from call_displacement_diagnostics import cases, opportunities, path_metrics
from context_signals.source import market_inputs
from displacement_market import dist
from displacement_source import keyed
from location_admission import MARKET_REL, MARKET_ROOT, PC_REL, run_manifest, sources
from location_analysis import linked, opportunity_tape, scenario_summary
from location_metrics import (book_row, correct_family, diff, frequency, paired, paired_prices, path_summary, performance,
                              share, summarize_pair, summed, verdict)
from pattern_discovery.stats import BlockSummary, chronology
from practical_source import market_profile, rows
from run_mr013_market import artifact
from unconstrained_source import verified
from underlying_risk.source import fingerprints

SCENARIOS = ("baseline","conservative")
CODE = ("call_displacement_outcomes.py", "call_displacement_diagnostics.py", "call_displacement_atlas.py")


def bucket(v):
    return "unknown" if v is None else "<15" if v<15 else "15–<25" if v<25 else ">=25"


def ratios(r):
    f = r["feature"]
    return {"displacement":f["displacement"],"location":f["location"],"range15":f["ranges"]["15"],
            "range30":f["ranges"]["30"],"distance":r["position"]["distance"],"credit":r["outcome"]["credit"],
            "vix":f.get("vix_level"),"relative15":r["position"]["distance"]/f["ranges"]["15"] if f["ranges"]["15"] else None,
            "relative30":r["position"]["distance"]/f["ranges"]["30"] if f["ranges"]["30"] else None,
            "distance_buffer_mr020":r["position"]["distance"]/f["ranges"]["30"] if f["ranges"]["30"] else None,
            "episode_age":r["admission"]["episode_age"]}


def enrich_performance(g):
    row = performance(g)
    selected = [r for r in g if r["position"]]
    resolved = [r["outcome"] for r in selected if r["outcome"]["resolved"]]
    row["geometry"] = {k:dist([r["geometry"][k] for r in selected]) for k in selected[0]["geometry"]} if selected else {}
    row["modeled_dollars"] = {k:dist([x["exit_event"].get(k) for x in resolved]) for k in
                              ("mae_dollars","mfe_dollars")}
    row["actual_holding_path"] = {k:dist([x["holding_market"].get(k) for x in resolved if x["holding_market"]])
                                  for k in ("adverse_points","favorable_points","terminal_adverse_points",
                                            "short_clearance_points","max_consumption")}
    row["actual_holding_touch"] = sum(bool((x["holding_market"] or {}).get("short_touch_at")) for x in resolved)
    row["actual_holding_penetration"] = sum(bool((x["holding_market"] or {}).get("short_cross_at")) for x in resolved)
    row["fee_total"] = fsum(x["explicit_fee"] for x in resolved)
    row["entry_raw_to_adjusted_points"] = dist([r["position"]["raw_credit"]-r["outcome"]["credit"] for r in selected])
    return row


def strata(books, history):
    result = []
    for (b,s), seq in books.items():
        groups = defaultdict(list)
        for r in seq:
            d = r["day"]
            tags = {"period":chronology(d),"month":d[:7],"opening":"complete" if history[d] else "incomplete"}
            if r["position"]:
                f = r["feature"]
                tags |= {"segment":str(f["segment"]),"core":"core" if f["core"] else "extension",
                         "vix":bucket(f.get("vix_level")),"construction":"PCV1-common" if r["pcv1_common"] else "PCV2-new",
                         "taxonomy":r["taxonomy"]}
            for kind,label in tags.items():
                groups[kind,label].append(r)
        result.extend({"book":b,"scenario":s,"stratum":kind,"label":label,
                       "payoff":enrich_performance(g),"risk15":path_summary([r["risk"].get("15") for r in g])}
                      for (kind,label),g in sorted(groups.items()))
    return result


def comparison(books, template, dates, history):
    blocks = BlockSummary(dates)
    result, daily = {}, []
    for ctrl in ("A","B"):
        active = {d for d in dates if ctrl=="A" or template[d]["status"]=="supported"}
        report = {}
        for s in SCENARIOS:
            a,b = ([r for r in books[book,s] if r["day"] in active] for book in ("E01",ctrl))
            pairs = []
            for x,y in zip(a,b,strict=True):
                p = paired(x,y)
                p["composition"]["displacement"] = diff((x["feature"] or {}).get("displacement"),
                                                         (y["feature"] or {}).get("displacement"))
                pairs.append(p | {"control":ctrl,"scenario":s,"book":"E01","entry":(x["admission"] or {}).get("entry"),
                                  "reference_entry":(y["admission"] or {}).get("entry"),
                                  "candidate_geometry":x.get("geometry"),"reference_geometry":y.get("geometry")})
            daily.extend(pairs)
            summary = summarize_pair(pairs,blocks)
            summary["joint_resolved"] = summarize_pair([p for p in pairs if p["both_resolved"]],blocks)["complete_case"]
            summary["frequency"] = frequency(a,b)
            for category,q in summary["decomposition"].items():
                g = [p for p in pairs if p["category"]==category]
                q.update(lower=summed(p["low"] for p in g),upper=summed(p["high"] for p in g),
                         displacement=dist([p["composition"]["displacement"] for p in g]))
            if not isclose(fsum(q["known"] for q in summary["decomposition"].values()),summary["known"],abs_tol=1e-8):
                raise ValueError("paired schedule decomposition does not reconcile")
            summary["opening"] = {k:summarize_pair([p for p in pairs if history[p["day"]] == v],blocks)
                                  for k,v in (("complete",True),("incomplete",False))}
            report[s] = summary
            if s == "baseline":
                primary = paired_prices(a,b,blocks,tail_ci=True)
                primary["opening"] = {k:paired_prices([r for r in a if history[r["day"]]==v],
                                                      [r for r in b if history[r["day"]]==v],blocks)["all"]["15"]
                                      for k,v in (("complete",True),("incomplete",False))}
                report["risk"] = primary
        result[ctrl] = report
    correct_family([result[k]["baseline"]["complete_case"] for k in ("A","B")])
    correct_family([result[k]["risk"]["all"]["15"]["mean_delta"] for k in ("A","B")])
    candidate = books["E01","baseline"]
    periods = [performance([r for r in candidate if chronology(r["day"])==p]) for p in sorted({chronology(d) for d in dates})]
    gates = verdict(performance(candidate),periods,{ctrl:{"payoff":r["baseline"],"risk":r["risk"]["all"]["15"],
                                                        "conservative":r["conservative"]} for ctrl,r in result.items()})
    return result, gates, daily


def make_books(schedules, positions, cells, ft, risk, labels, stop_archive, dates):
    records, stops = [], []
    books = defaultdict(list)
    for row in schedules:
        admission = row["admission"]
        for scenario in SCENARIOS:
            if admission:
                k = (row["day"],admission["entry"],"CALL")
                result = positions[admission["position_id"]]
                p = result["position"]
                f = result["pricing"][scenario]
                if p!=cells[k]["position"] or scenario=="conservative" and (
                        (f["assessment_status"]!="entry_ineligible") != p["conservative_eligible"]):
                    raise ValueError("archived scenario or selected geometry differs")
                r = book_row(row,scenario,p,f,ft[k[:2]],risk[k],labels[k])
                r.update(geometry=ratios(r),pcv1_common=bool(cells[k]["pcv1"]))
                if f["exit_reason"] in ("stop_loss","profit_target"):
                    mark = stop_archive[p["position_id"],scenario]
                    if mark["reason"]!=f["exit_reason"] or mark["exit"]!=f["exit_event"]["exit_second"]:
                        raise ValueError("MR020 archived stop-buffer mark differs")
                    stops.append(mark | {"book":row["book"],"day":row["day"],"entry":admission["entry"],
                                 "planned_gross_stop":f["planned_stop"],"gross":f["gross"],"net":f["pnl"],
                                 "overshoot":f["stop_overshoot"],"overshoot_relative":f["stop_overshoot_ratio"],
                                 "early15":(r["risk"].get("15") or {}).get("adverse"),
                                 "exit_clearance":(mark["holding"] or {}).get("short_clearance_points"),
                                 "peak_consumption":(mark["holding"] or {}).get("max_consumption"),
                                 "post30_recovery":(mark["post30"] or {}).get("recovery"),
                                 "post30_extension":(mark["post30"] or {}).get("adverse"),
                                 "exit_raw_to_adjusted_points":diff(mark["adjusted_exit_debit"],mark["raw_exit_debit"])})
            else:
                r = book_row(row,scenario)
            records.append(r)
            books[row["book"],scenario].append(r)
    if len(records)!=888 or len(books)!=6 or any([r["day"] for r in g]!=dates for g in books.values()):
        raise ValueError("MR024 scenario schedule differs")
    return books, records, stops


def stop_summary(books, marks):
    report = {}
    for (b,s),g in books.items():
        rows_ = [x for x in marks if x["book"]==b and x["scenario"]==s and x["reason"]=="stop_loss"]
        elapsed = [(x["exit"]-x["entry"])/60 for x in rows_]
        report[b+"/"+s] = {"entries":sum(bool(r["position"]) for r in g),
                           "resolved":sum(bool(r["outcome"] and r["outcome"]["resolved"]) for r in g),
                           "stops":len(rows_),"within_minutes":{str(x):sum(v<=x for v in elapsed) for x in (15,30,60)},
                           "later_than_60_minutes":sum(v>60 for v in elapsed),
                           "after_1300":sum(x["exit"]>46800 for x in rows_),"after_1400":sum(x["exit"]>50400 for x in rows_),
                           "observable_minutes":dist(elapsed),
                           "by_field":{k:dist([r.get(k) for r in rows_]) for k in
                                       ("overshoot","overshoot_relative","planned_gross_stop","gross","net","early15",
                                        "exit_clearance","peak_consumption")},
                           "archived_numeric_fields":{k:dist([r.get(k) for r in rows_]) for k in sorted({
                               k for r in rows_ for k,v in r.items() if type(v) in (int,float) and k not in ("entry","exit")})}}
    return report


def run():
    a, am, freeze = frozen()
    dates = am["dates"]
    m, mm, s, sm, _ = sources()
    if mm["dates"]!=dates or sm["dates"]!=dates or (
            am["inputs"]["causal.jsonl.gz"],am["inputs"]["construction.jsonl.gz"]) != (
            mm["outputs_sha256"]["causal.jsonl.gz"],sm["outputs_sha256"]["construction.jsonl.gz"]):
        raise ValueError("MR024 admission input sources differ")
    cells = keyed(rows(s,sm,"construction.jsonl.gz"),("day","entry","side"))
    market = keyed(rows(a,am,"causal.jsonl.gz"),("day","entry"))
    risk = keyed(rows(m,mm,"risk.jsonl.gz"),("day","entry","side"))
    if set(risk)!=set(cells):
        raise ValueError("MR020 exact risk identities differ")
    p, pm = verified(historical(PC_REL+"/revaluation-receipt.json"),"revaluation")
    if pm["dates"]!=dates:
        raise ValueError("MR024 option archive calendar differs")
    windows = rows(p,pm,"opportunity-windows.jsonl.gz")
    zones = rows(p,pm,"robust-zones.jsonl.gz")
    positions, labels = linked(rows(p,pm,"positions.jsonl.gz"),cells,windows,zones)
    opportunity_tape(rows(p,pm,"opportunity-cells.jsonl.gz"),labels)
    j, jm = run_manifest(MARKET_ROOT,historical(MARKET_REL+"/joined-receipt.json"),"joined")
    stop_archive = {(r["id"],r["scenario"]):r for r in rows(j,jm,"stop-buffer.jsonl.gz")}
    schedules = rows(a,am,"schedule.jsonl.gz")
    decisions = rows(a,am,"decisions.jsonl.gz")
    episodes = rows(a,am,"episodes.jsonl.gz")
    templates = {r["day"]:r for r in rows(a,am,"templates.jsonl.gz")}
    books, records, stops = make_books(schedules,positions,cells,market,risk,labels,stop_archive,dates)
    baseline = {b:g for (b,s),g in books.items() if s=="baseline"}
    fday = defaultdict(list)
    for (d,t),f in market.items():
        fday[d].append(f)
    history = {d:bool(fday[d][0]["opening"]) for d in dates}
    comparisons, gates, pairs = comparison(books,templates,dates,history)
    opportunity, exposure, missed, later = opportunities(baseline,decisions,templates,windows,zones,market,positions,risk,labels)
    scenario, transitions = scenario_summary(books)
    represent = cases(baseline,pairs,later,episodes,{r["day"]:r for r in books["E01","conservative"]})
    observed, audit = market_inputs()
    if observed!=dates or any(audit[d]["daily_sha256"]!=am["inputs"]["profiles"][d] for d in dates):
        raise ValueError("atlas profile lineage differs")
    grids = {d:market_profile(d,audit)[0] for d in dates}
    perf = {}
    for (b,s),g in books.items():
        applicable = [r for r in g if b!="B" or templates[r["day"]]["status"]=="supported"]
        perf.setdefault(b,{})[s] = enrich_performance(applicable) | {"full_148":enrich_performance(g),
                                                                      "fixed_paths":path_metrics(applicable)}
    matched_templates = [r for r in templates.values() if r["donor"]]
    donor_usage = dict(Counter(t["donor"]["day"] for t in matched_templates))
    by_template = dict(Counter(str((t["donor"]["segment"],t["donor"]["category"])) for t in matched_templates))
    template_summary = {"donor_counts":dist([len(t["donors"]) for t in matched_templates]),
                        "donor_usage":donor_usage,"selected_pairs":by_template,
                        "feasible_match_days":sum(r["position"] is not None for r in baseline["B"])}
    summary = {"template_balance":template_summary,"source":json.loads(artifact(a,am,"source-and-admissions.json")), "books":perf, "comparisons":comparisons,
               "gates":gates, "opportunity":opportunity, "raw_exposure":exposure, "scenario":scenario,
               "later":{"dates":len(later),"cap_only":sum(r["cap_only"] for r in later),
                        "same_episode":sum(r["same_episode"] for r in later),"new_episode":sum(r["new_episode"] for r in later),
                        "lifecycle":dict(Counter(r["prior_lifecycle"] for r in later)),
                        "elapsed":dist([r["minutes"] for r in later])},
               "episodes":{"admission_origin":dict(Counter(r["origin"] for r in episodes if r["admitted"])),
                           "admission_age":dist([r.get("admission_age_minutes") for r in episodes]),
                           "at_origin":sum(r.get("admission_age_minutes")==0 for r in episodes),
                           "earlier_infeasible":sum(bool(r.get("earlier_infeasible")) for r in episodes),
                           "first_supported":sum(bool(r.get("first_supported_morning")) for r in episodes),
                           "later_episode":sum(bool(r.get("later_episode")) for r in episodes)},
               "stops":stop_summary(books,stops)}
    meta = {"dates":dates,"admission_commit":freeze,"admission_hashes":am["outputs_sha256"],"code":fingerprints(CODE),
            "inputs":{"market_risk":mm["outputs_sha256"]["risk.jsonl.gz"],"valuation":pm["outputs_sha256"],
                      "stops":jm["outputs_sha256"]["stop-buffer.jsonl.gz"],"parents":am["parents"]}}
    save("analysis",meta,{"results.json":summary,"strata.json":strata(books,history),"cases.json":represent},
         {"books.jsonl.gz":records,"paired-days.jsonl.gz":pairs,"missed-window-audit.jsonl.gz":missed,
          "later-opportunities.jsonl.gz":later,"scenario-transitions.jsonl.gz":transitions,"stop-marks.jsonl.gz":stops},
         lambda root:atlas(root,dates,grids,fday,templates,decisions,records,missed,zones,later,represent,risk))


if __name__ == "__main__":
    run()
