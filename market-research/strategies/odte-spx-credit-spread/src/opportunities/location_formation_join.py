"""MR029 Stage B correspondence with exact archived positions and admissions."""
from collections import Counter, defaultdict
import json

from context_signals.source import market_inputs
from displacement_market import dist
from displacement_source import keyed
from location_admission import PC_REL, frozen as original_freeze, sources, validate_census
from location_analysis import linked, opportunity_tape
from location_formation_admission import BOOKS, audit_window, book_summaries, later_catalog, layer_summary
from location_formation_atlas import render
from location_formation_source import allocate, from_receipt, save, stage_a_freeze
from location_metrics import validate_lifecycle
from multi_horizon_correspondence import summarize
from multi_horizon_matches import diff, slr
from multi_horizon_source import STUDY as MR028, receipt as old_receipt
from pattern_discovery.stats import BlockSummary
from post_entry_lifecycle import SCENARIOS
from practical_source import rows
from run_mr013_market import artifact
from unconstrained_source import verified
from underlying_risk.source import fingerprints

MR021 = "MR021-session-location-chronological"
CODE = ("location_formation_join.py","location_formation_admission.py","location_formation_atlas.py")


def join_positions(dates, ca, risk):
    m, mm, s, sm, _ = sources()
    cells = keyed(rows(s,sm,"construction.jsonl.gz"),("day","entry","side"))
    validate_census(dates,rows(m,mm,"causal.jsonl.gz"),cells)
    pc, pm = verified(old_receipt(PC_REL.rsplit("/",1)[-1],"revaluation-receipt.json"),"revaluation")
    if pm["dates"] != dates:
        raise ValueError("option archive lies outside authorized study scope")
    archived, labels = linked(rows(pc,pm,"positions.jsonl.gz"),cells,
                              rows(pc,pm,"opportunity-windows.jsonl.gz"),rows(pc,pm,"robust-zones.jsonl.gz"))
    opportunity_tape(rows(pc,pm,"opportunity-cells.jsonl.gz"),labels)
    prior, am = from_receipt(MR028,"analysis-receipt.json")
    parent = keyed([r for r in rows(prior,am,"pcv2-links.jsonl.gz") if r["side"]=="CALL"])
    projected = {}
    for identity, x in archived.items():
        p = x["position"]
        if p["side"] != "CALL":
            continue
        d,t = key = p["day"],p["entry"]
        if (parent[key]["id"],parent[key]["position"],parent[key]["pricing"])!=(identity,p,x["pricing"]):
            raise ValueError("MR028 exact original PCV2 identity or economics differs")
        for scenario in SCENARIOS:
            validate_lifecycle(p,x["pricing"][scenario],scenario)
        mark = ca[key]
        span = mark["ranges"]["30"]
        projected[key] = {"id":identity,"day":d,"entry":t,"side":"CALL","position":p,"pricing":x["pricing"],
                          "label":risk[key]["label"],"state":mark["state"],"episode":mark["episode"],
                          "opportunity":labels[d,t,"CALL"],"relative_buffer":p["distance"]/span if span else None}
    if len(projected)!=2368 or projected.keys()!=parent.keys():
        raise ValueError("Call PCV2 population differs")
    return projected, pm, cells


def original_books(dates, projected, ca, cells):
    ar, am, commit = original_freeze()
    original, om = from_receipt(MR021,"analysis-receipt.json")
    if am["dates"] != dates or om["admission_hashes"] != am["outputs_sha256"] or om["admission_commit"] != commit:
        raise ValueError("MR021 archived analysis does not descend from original frozen admissions")
    schedule = keyed([r for r in rows(ar,am,"schedule.jsonl.gz") if r["side"]=="CALL"],("day","book"))
    decisions = keyed([r for r in rows(ar,am,"decisions.jsonl.gz") if r["book"]==BOOKS[0]])
    episodes = {r["episode"]:r for r in rows(ar,am,"episodes.jsonl.gz") if r["side"]=="CALL"}
    counts = Counter()
    for key, r in decisions.items():
        f = ca[key]
        p = cells[key[0],key[1],"CALL"]["position"]
        if (r["qualifies"],r["location"],r["episode"],r["support"],r["position_id"]) != (
                f["qualifies"],f["location"],f["episode"],f["support"],p["position_id"] if p else None):
            raise ValueError("MR021 exact mark, episode, or construction differs")
        if r["qualifies"] is True:
            counts["qualified"] += 1
            counts["feasible"] += bool(r["position_id"])
            counts["common"] += r["eligible"]
    if counts != {"qualified":1318,"feasible":861,"common":796}:
        raise ValueError("MR021 location and construction counts differ")
    books = defaultdict(list)
    for r in rows(original,om,"books.jsonl.gz"):
        if r["side"] != "CALL":
            continue
        d,b = r["day"],r["book"]
        expected = schedule[d,b]
        if r["admission"] != expected["admission"] or r["status"] != expected["status"]:
            raise ValueError("original admission identity changed")
        if r["admission"]:
            p = projected[d,r["admission"]["entry"]]
            if (r["position"],r["outcome"]) != (p["position"],p["pricing"][r["scenario"]]):
                raise ValueError("original admission lifecycle identity changed")
        books[b,r["scenario"]].append(r)
    if set(books)!= {(b,s) for b in BOOKS for s in SCENARIOS} or any([r["day"] for r in g]!=dates for g in books.values()):
        raise ValueError("Call book dates differ")
    return books,decisions,episodes,dict(counts),commit


def admission_diagnostics(books, ca, projected, episodes, decisions):
    g = []
    for row in books[BOOKS[0],"baseline"]:
        adm = row["admission"]
        if adm is None:
            continue
        d,t = key = row["day"],adm["entry"]
        p,f = projected[key],ca[key]
        historical = episodes[f["episode"]]
        if decisions[key]["decision"] != "admitted" or historical["admitted"] != t or historical["first_eligible"] != t:
            raise ValueError("historical E02 admission must be the recorded first eligible in its episode")
        g.append(p | {"observable_age":f["observable_age"],"observed_elapsed":f["observed_elapsed"],"origin":f["origin"],
                      "first_common_eligible":True,"first_pc_feasible":historical["first_feasible"]==t,
                      "earlier_qualified_infeasible":historical["earlier_infeasible"]})
    if len(g)!=109 or sum(slr(r) is True for r in g)!=39 or not all(r["label"]["complete"] for r in g):
        raise ValueError("historical E02 MR028 SLR reconciliation differs")
    return g


def economic_groups(projected, pairs, risk, blocks):
    groups = defaultdict(list)
    for r in projected.values():
        label = r["label"]
        if r["state"]:
            groups["episode/"+r["state"]].append(r)
        groups["category/"+label["category"]].append(r)
        if label["complete"]:
            groups["slr" if label["slr"] else "non_slr"].append(r)
            groups["early_safe" if label["early_safe"] else "not_early_safe"].append(r)
        else:
            groups["unsupported_future"].append(r)
    links = [(projected[p["day"],p["later"]],projected[p["day"],p["origin"]]) for p in pairs
             if p["future_supported"] and (p["day"],p["later"]) in projected and (p["day"],p["origin"]) in projected]
    return {"groups":{k:summarize(v,blocks) for k,v in sorted(groups.items())},
            "primary_pair_both_feasible":len(links),"primary_pair_both_feasible_slr":diff(links,slr,blocks),
            "primary_pair_payoff":{s:diff(links,lambda r:r["pricing"][s]["pnl"],blocks) for s in SCENARIOS}}


def example_cases(causal,risk,ep,adm,pairs,links):
    result = {}
    def choose(k,g,clock="entry"):
        r = min(g,key=lambda x:(x["day"],x[clock],x.get("id") or x.get("episode") or ""),default=None)
        result[k] = ({"day":r["day"],"entry":r[clock],"episode":r.get("episode"),"id":r.get("position_id",r.get("id"))}
                     if r else None)
    choose("fresh +15 supported pair",(r for r in pairs if r["future_supported"]),"origin")
    choose("short-lived fresh episode",(r for r in ep if r["origin"]=="fresh" and r["duration_minutes"]<15),"start")
    choose("left-censored episode",(r for r in causal if r["state"]=="left_censored"))
    choose("unknown Location",(r for r in causal if r["qualifies"] is None))
    choose("SLR at observed origin",(r for r in ep if r["formation"]=="origin_slr"),"start")
    choose("SLR developed after known non-SLR origin",(r for r in ep if r["formation"]=="later_after_known_non_slr_origin"),"first_slr")
    choose("early-safe delayed expansion in Location",(r for r in causal if r["episode"]
                                                     and risk[r["day"],r["entry"]]["label"]["delayed"] is True))
    choose("frozen non-SLR E02 admission",(r for r in adm if r["label"]["slr"] is False))
    choose("later SLR outside Location",(r for r in links if r["location_state"] is False))
    choose("later qualifying SLR, infeasible",(r for r in links if r["layers"]["location_history"] and not r["pcv2_feasible"]))
    for state in ("open","after_exit"):
        choose("cap-only later SLR / "+state,(r for r in links if r["layers"]["cap_only"]
                                               and r["original_open_state"]["baseline"]==state))
    return result


def run():
    a,am,freeze = stage_a_freeze()
    dates = am["dates"]
    causal = rows(a,am,"causal-episodes.jsonl.gz")
    ca = keyed(causal)
    risk = keyed(rows(a,am,"opportunity-formation.jsonl.gz"))
    windows = rows(a,am,"slr-window-correspondence.jsonl.gz")
    ep = rows(a,am,"episode-formation.jsonl.gz")
    pair = rows(a,am,"pair-outcomes.jsonl.gz")
    projected,pm,cells = join_positions(dates,ca,risk)
    books,decisions,episodes,census,admission_commit = original_books(dates,projected,ca,cells)
    admission = admission_diagnostics(books,ca,projected,episodes,decisions)
    by_admit = {r["day"]:r for r in admission}
    rg,wg = defaultdict(list),defaultdict(list)
    for r in risk.values():
        rg[r["day"]].append(r)
    for w in windows:
        wg[w["day"]].append(w)
    links,later = later_catalog(admission,windows,rg,ca,decisions,projected)
    if len(later)!=70 or sum(x["later_window_start"] is not None for x in later)!=63:
        raise ValueError("MR028 historical later-window count differs")
    missed = [audit_window(w,ca,decisions,by_admit[w["day"]]["entry"] if w["day"] in by_admit else None,
                            by_admit[w["day"]]["pricing"] if w["day"] in by_admit else None) for w in windows]
    if sum(w["captured"] for w in missed)!=39:
        raise ValueError("E02 exact archived SLR window capture differs")
    blocks = BlockSummary(dates)
    metrics,book_tape,comparison,book_pairs = book_summaries(books,risk,wg,blocks)
    if metrics["C-B"]["warmup"]!=20:
        raise ValueError("original Control B warmup differs")
    econ = economic_groups(projected,pair,risk,blocks)
    cases = example_cases(causal,risk,ep,admission,pair,links)
    scope,audit = market_inputs()
    if scope!=dates:
        raise ValueError("verified atlas dates differ")
    cap = [r for r in links if r["layers"]["cap_only"]]
    cap_marks = {s:dict(Counter(r["original_open_state"][s] for r in cap)) for s in SCENARIOS}
    cap_windows = {s:dict(Counter(k for w in missed if w["reason"]=="cap_consumed" for k in w["cap_open_states"][s]))
                   for s in SCENARIOS}
    result = {"census":census | {"selected_call_positions":len(projected)},
              "admission":{"total":len(admission),"slr":39,"non_slr":70,
                           "first_pc_feasible":sum(r["first_pc_feasible"] for r in admission),
                           "state":dict(Counter(r["state"] for r in admission)),
                           "age":dist([r["observable_age"] for r in admission]),
                           "earlier_pc_infeasible":sum(r["earlier_qualified_infeasible"]>0 for r in admission)},
              "feasibility":layer_summary(later,links),"cap_only_after_non_slr":cap_marks,
              "missed_window_reasons":dict(Counter(w["reason"] for w in missed)),
              "missed_window_flags":dict(Counter(k for w in missed if not w["captured"] for k,v in w["flags"].items() if v)),
              "missed_cap_window_open_states":cap_windows,"frozen_books":metrics,"book_comparisons":comparison}
    save(allocate(),"correspondence",{"dates":dates,"market_freeze":freeze,"market_hashes":am["outputs_sha256"],
                                      "MR021_admission_commit":admission_commit,"code":fingerprints(CODE),
                                      "PCV2_positions":pm["outputs_sha256"]["positions.jsonl.gz"]},
         {"diagnosis.json":result,"economics.json":econ,"cases.json":cases},
         {"admission-diagnosis.jsonl.gz":admission,"later-feasibility.jsonl.gz":links,
          "later-first-per-layer.jsonl.gz":later,"missed-windows.jsonl.gz":missed,
          "frozen-books.jsonl.gz":book_tape,"book-comparison-days.jsonl.gz":book_pairs},
         chart=lambda root:render(root,dates,audit,ca,risk,missed,admission,links,book_tape,cases))


if __name__=="__main__":
    run()
