"""MR025 authenticated historical book and cross-study diagnostics."""
from collections import defaultdict
from math import fsum

from chronological_source import entry_guard, market_features, policy_archive, verify_manifest
from location_admission import run_manifest
from location_metrics import diff
from morning.audit import SHARED_RESEARCH
from post_entry_lifecycle import economics, stats
from post_entry_source import REL, historical
from practical_source import rows
from run_mr013_market import artifact
from post_entry_summaries import path_evolution

PREFIX = REL.rsplit("/",1)[0]
MR015 = "MR015-daily-opportunity-structure-discovery"
MR017 = "MR017-put-displacement-chronological"
MR018 = "MR018-put-timing-payoff-diagnosis"
MR021 = "MR021-session-location-chronological"
MR022 = "MR022-conditional-momentum-exhaustion"
MR023 = "MR023-price-movement-development"
MR024 = "MR024-call-displacement-chronological"


def receipt(study, name):
    return historical(PREFIX+"/"+study+"/"+name)


def run_archive(study, name, stage):
    r = receipt(study,name)
    root,m = run_manifest(SHARED_RESEARCH/study/"runs",r,stage)
    return root,m,r["manifest_sha256"]


def prior(dates,pc,pm,positions,lifecycles,fixed,stop_map):
    mf,m16,c16 = market_features()
    _,e17,g17 = entry_guard()
    _,_,h006 = policy_archive(dates)
    lineage = {"MR006-S01":h006,"MR016":c16,"MR017_admission":g17}
    p15,mp15,h15 = run_archive(MR015,"discovery-receipt.json","retrospective_discovery")
    artifact(p15,mp15,"primary-comparisons.json")
    lineage["MR015"]=h15
    r17 = receipt(MR017,"payoff-receipt.json")
    old17,m17 = verify_manifest(r17,"archived_payoffs")
    lineage["MR017"]=r17["manifest_sha256"]
    p18,m18,h18 = run_archive(MR018,"diagnosis-receipt.json","diagnosis")
    artifact(p18,m18,"accounting.json")
    lineage["MR018"]=h18
    if m16["dates"]!=dates or e17["dates"]!=dates:
        raise ValueError("prior market scope differs")
    final = []
    for link,tag in ((MR022,"complete"),(MR023,"complete")):
        root,m,h = run_archive(link,"analysis-receipt.json",tag)
        artifact(root,m,"results.json")
        lineage[link[:5]]=h
    old_rows = rows(old17,m17,"daily-books.jsonl.gz")
    old_id = {}
    prior17 = defaultdict(list)
    for r in old_rows:
        a = r["admission"]
        d,b,pricing = r["day"],r["book"],r["pricing"]
        if r["spread"]=="d10w10":
            old_id[d,b,pricing] = (a["entry"],a["candidate_id"]) if a else (None,None)
        prior17[b,r["spread"],pricing].append({"day":d,"book":b,"scenario":pricing,"entry":a["entry"] if a else None,
            "id":a["candidate_id"] if a else None,"archived_geometry":a,
            "resolved":r["resolved"],"net":r["daily_pnl"],"archive_exit":r["outcome"],"risk":r["risk"],"cap":r["capture"]})
    views = {}
    for (book,spread,s),rs in sorted(prior17.items()):
        entry = [r for r in rs if r["id"]]
        views[f"MR017/{book}/{spread}/{s}"] = {"book_days":len(rs),"admitted":len(entry),"resolved":sum(r["resolved"] for r in entry),
           "known_net":fsum(r["net"] for r in rs if r["net"] is not None),
           "early_adverse_bp":stats([(r["risk"].get("15") or {}).get("adverse_bp") for r in entry]),
           "late_adverse_bp":stats([(r["risk"].get("60") or {}).get("adverse_bp") for r in entry]),
           "stops":sum(bool(r["archive_exit"] and r["archive_exit"]["reason"]=="stop_loss") for r in entry),
           "archived_scope":"Historical spread and pricing, distinct from PCV2"}
        final.extend(r|{"population":"MR017","spread":spread} for r in rs)
    pc_groups = defaultdict(list)
    for r in rows(pc,pm,"fixed-replay.jsonl.gz"):
        t,op = old_id[r["day"],r["book"],r["scenario"]]
        if (t,op)!=(r["entry"],r["original_candidate_id"]):
            raise ValueError("MR019-S01 replay changed MR017 admission identity")
        if r["position_id"]:
            original = lifecycles[r["position_id"],r["scenario"]]
            if original["outcome"]!=r["frame"]:
                raise ValueError("original MR019-S01 replay lifecycle changed")
            pc_groups["MR019-S01",r["book"],r["scenario"]].append(original)
        final.append({k:r[k] for k in ("day","book","scenario","entry","state","original_candidate_id","position_id","daily_pnl")}
                     | {"population":"MR019-S01"})
    prior_pair_diag = {}
    for study,name in ((MR021,"MR021"),(MR024,"MR024")):
        root,m,h = run_archive(study,"analysis-receipt.json","analysis")
        lineage[name]=h
        artifact(root,m,"results.json")
        fr, fm, fh = run_archive(study,"admission-freeze.json","admission")
        lineage[name+"_admission"] = fh
        sr = rows(fr,fm,"schedule.jsonl.gz")
        frozen = {(x["day"],x["book"]):x["admission"] for x in sr}
        stage = rows(root,m,"books.jsonl.gz")
        if set(r["day"] for r in stage)!=set(dates):
            raise ValueError("prior scenario book calendar differs")
        cap_ledger = rows(root,m,"later-opportunities.jsonl.gz")
        views[name+"/cap_diagnostics"] = {"later_identities":len(cap_ledger),"cap_only":sum(r["cap_only"] for r in cap_ledger)}
        books = defaultdict(list)
        for r in stage:
            books[r["book"],r["scenario"]].append(r)
            k = (r["day"],r["book"])
            if r["admission"]!=frozen[k]:
                raise ValueError("archived admission tape changed")
            if not r["position"]:
                continue
            identity = r["position"]["position_id"]
            p = positions[identity]
            x = lifecycles[identity,r["scenario"]]
            if p["position"]!=r["position"] or x["outcome"]!=r["outcome"]:
                raise ValueError(f"{name} candidate or archived outcome changed")
            pc_groups[name,r["book"],r["scenario"]].append(x)
            final.append({"population":name,"day":r["day"],"book":r["book"],"scenario":r["scenario"],
                          "id":identity,"entry":r["admission"]["entry"],"archived_state":r["state"],"pnl":r["pnl"]})
        if name=="MR024":
            if {b:sum(bool(r["position"]) for r in books[b,"baseline"]) for b in ("E01","A","B")}!={"E01":123,"A":144,"B":75}:
                raise ValueError("MR024 book reach differs")
            bidx = {(r["book"],r["scenario"],r["day"]):r for r in stage}
            pair_rows = rows(root,m,"paired-days.jsonl.gz")
            by = defaultdict(list)
            for r in pair_rows:
                side = "CALL"
                left,right = (bidx[b,r["scenario"],r["day"]] for b in ("E01",r["control"]))
                if (r["entry"],r["reference_entry"])!=((left["admission"] or {}).get("entry"),(right["admission"] or {}).get("entry")):
                    raise ValueError("frozen MR024 paired clock changed")
                if r["category"]=="D02":
                    x,y = (lifecycles[v["position"]["position_id"],r["scenario"]] for v in (left,right))
                    st1,st2 = (stop_map.get((v["id"],r["scenario"])) for v in (x,y))
                    q = r | {"risk":{h:diff((fixed[x["id"]]["paths"][h] or {}).get("adverse"),
                                           (fixed[y["id"]]["paths"][h] or {}).get("adverse")) for h in ("15","30","60","120")},
                             "hold_delta":diff(x["outcome"]["hold"],y["outcome"]["hold"]),
                             "geometry_delta":left["position"]["distance"]-right["position"]["distance"],
                             "stop1":bool(st1),"stop2":bool(st2),"target1":x["status"]=="profit_target",
                             "target2":y["status"]=="profit_target","overshoot_delta":diff(
                                 st1["overshoot"] if st1 else None,st2["overshoot"] if st2 else None)}
                else:
                    q = r
                by[r["control"],r["scenario"]].append(q)
            for (control,s),rs in sorted(by.items()):
                different = [r for r in rs if r["category"]=="D02"]
                price_pairs = []
                for r in rs:
                    x,y = (bidx[b,s,r["day"]] for b in ("E01",control))
                    if x["position"] and y["position"]:
                        a,b = (fixed[q["position"]["position_id"]]["paths"]["15"] for q in (x,y))
                        if a and b:
                            price_pairs.append(a["adverse"]-b["adverse"])
                prior_pair_diag[f"{control}/{s}"] = {"applicable_dates":len(rs),"known_relative":fsum(r["known_component"] for r in rs),
                    "price15":stats(price_pairs),"different_entries":len(different),
                    "different_entry_contribution":fsum(r["known_component"] for r in different),
                    "reference_only_contribution":fsum(r["known_component"] for r in rs if r["category"]=="D04"),
                    "early_and_late_risk_delta":{h:stats([r["risk"][h] for r in different]) for h in ("15","30","60","120")},
                    "different_entry_stop_e01":sum(r["stop1"] for r in different),"different_entry_stop_reference":sum(r["stop2"] for r in different),
                    "target_e01":sum(r["target1"] for r in different),"target_reference":sum(r["target2"] for r in different),
                    "geometry_delta":stats([r["geometry_delta"] for r in different]),
                    "hold_delta":stats([r["hold_delta"] for r in different]),"overshoot_delta":stats([r["overshoot_delta"] for r in different])}
                final.extend(r|{"population":"MR024_paired","side":"CALL"} for r in rs)
    for (study,book,s),rs in sorted(pc_groups.items()):
        st = [stop_map[r["id"],s] for r in rs if (r["id"],s) in stop_map]
        views[f"{study}/{book}/{s}"] = {"economics":economics(rs),"fixed_paths":path_evolution(rs,fixed),
                                      "holding_adverse":stats([(r["holding"] or {}).get("adverse") for r in rs]),
                                      "stop_geometry":{g:sum(r["geometry"]==g for r in st) for g in ("G1","G2","G3","G4","G5")},
                                      "no_touch":sum(r["touch"] is False for r in st),
                                      "stop_overshoot":stats([r["overshoot"] for r in st])}
    for study,book in sorted({(d,b) for d,b,s in pc_groups}):
        a = {x["id"]:x for x in pc_groups[study,book,"baseline"]}
        b = {x["id"]:x for x in pc_groups[study,book,"conservative"]}
        common = sorted(a.keys() & b.keys())
        if study!="MR019-S01" and (a.keys()!=b.keys()):
            raise ValueError("same prior PCV2 book scenario geometry differs")
        moves = defaultdict(int)
        for id_ in common:
            moves[a[id_]["status"]+" -> "+b[id_]["status"]]+=1
        views[f"{study}/{book}/scenario_transitions"] = {
            "same_position":len(common),"baseline_only":len(a)-len(common),"conservative_only":len(b)-len(common),
            "states":dict(moves)}
    return views,prior_pair_diag,final,lineage
