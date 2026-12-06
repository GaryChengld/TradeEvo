"""MR024 opportunity, path and representative-case diagnostics."""
from collections import Counter, defaultdict

from displacement_market import HORIZONS, dist
from location_metrics import diff, exit_status, path_summary, share


def compatible(mark, donor):
    return (mark["segment"], mark["category"]) == (donor["segment"], donor["category"])


def qualified(mark, role, donor):
    return mark["eligible"] and (role!="E" or mark["qualifies"] is True) and (
        role!="B" or donor is not None and compatible(mark,donor))


def missed(marks, role, admitted, donor):
    if role == "B" and donor is None:
        return "unsupported_template"
    inside = [m for m in marks if 36000 <= m["entry"] < 43200]
    if not inside:
        return "outside_entry_window"
    supported = [m for m in inside if m["support"]]
    if not supported:
        return "insufficient_causal_history"
    eligible = [m for m in supported if role!="E" or m["qualifies"] is True]
    if not eligible:
        return "condition_never_true"
    feasible = [m for m in eligible if m["eligible"]]
    if not feasible:
        return "qualifying_infeasible"
    valid = [m for m in feasible if role!="B" or compatible(m, donor)]
    if not valid:
        return "no_compatible_clock_range"
    if admitted and any(m["entry"] > admitted["entry"] for m in valid):
        return "earlier_cap"
    return "other_eligibility_or_identity"


def opportunities(books, decisions, templates, windows, zones, ft, positions, paths, labels):
    marks = {(r["day"],r["entry"]):r for r in decisions if r["role"]=="E"}
    ws = [w for w in windows if w["side"]=="CALL" and w["status"]=="favorable"]
    zs = [z for z in zones if z["side"]=="CALL" and z["stable"]]
    active = {d for d,t in templates.items() if t["status"]=="supported"}
    wkeys = {(w["day"],t):w["window_id"] for w in ws for t in w["members"]}
    if len(wkeys)!=1184 or len(ws)!=515 or len(zs)!=48 or len({d for d,_ in wkeys})!=129:
        raise ValueError("Call opportunity archive census differs")
    by_day = defaultdict(list)
    for (d,t), wid in wkeys.items():
        by_day[d].append((t,wid))
    audit, later, summary = [], [], {}
    scopes = {"full":set(wkeys),"common_eligible":{k for k in wkeys if marks[k]["eligible"]},
              "template_supported":{k for k in wkeys if k[0] in active}}
    for b,daily in books.items():
        by_admission = {r["day"]:r for r in daily}
        trades = {(r["day"],r["admission"]["entry"]):r for r in daily if r["position"]}
        resolved = {k:r for k,r in trades.items() if r["outcome"]["resolved"]}
        favorable = {k:r for k,r in trades.items() if r["opportunity"]["favorable"]}
        role = daily[0]["role"]
        for w in ws:
            d = w["day"]
            row = by_admission[d]
            ad = row["admission"]
            donor = templates[d]["donor"]
            m = [marks[d,t] for t in w["members"]]
            captured = bool(ad and ad["entry"] in w["members"])
            reason = None if captured else missed(m,role,ad,donor)
            valid = [x for x in m if qualified(x,role,donor)]
            t0 = valid[0]["entry"] if valid else None
            audit.append({"book":b,"day":d,"window":w["window_id"],"marks":w["members"],"captured":captured,
                          "reason":reason,"eligible":sum(x["eligible"] for x in m),"qualified":len(valid),
                          "prior_lifecycle":exit_status(row,t0) if reason=="earlier_cap" and t0 else None})
        views = {}
        for name, subset in scopes.items():
            scope_trades = {k:r for k,r in trades.items() if name!="template_supported" or k[0] in active}
            if name=="common_eligible":
                scope_trades = {k:r for k,r in scope_trades.items() if marks[k]["eligible"]}
            wins = set(favorable)&subset
            ids = {r["position"]["position_id"] for r in scope_trades.values()}
            zone_pool = [z for z in zs if name=="full" or name=="template_supported" and z["day"] in active or
                         name=="common_eligible" and any(m["position_id"] in z["members"] for m in marks.values() if m["eligible"] and m["day"]==z["day"])]
            window_ids = {wkeys[k] for k in subset}
            nr = len(set(resolved)&set(scope_trades))
            views[name] = {"mark_denominator":len(subset),"date_denominator":len({d for d,_ in subset}),
                           "window_denominator":len(window_ids),"stable_denominator":len(zone_pool),
                           "resolved":nr,"favorable":len(wins),"favorable_dates":len({d for d,_ in wins}),
                           "favorable_windows":len({wkeys[k] for k in wins}),
                           "stable_captured":sum(bool(ids.intersection(z["members"])) for z in zone_pool),
                           "precision":share(len(wins),nr),"mark_recall":share(len(wins),len(subset)),
                           "date_recall":share(len({d for d,_ in wins}),len({d for d,_ in subset})),
                           "window_recall":share(len({wkeys[k] for k in wins}),len(window_ids))}
        summary[b] = views | {"robust":sum(r["opportunity"]["robust"] for r in trades.values()),
                              "missed":dict(Counter(r["reason"] for r in audit if r["book"]==b and not r["captured"]))}
        if role != "E":
            continue
        for (d,t), r in trades.items():
            if (d,t) in favorable:
                continue
            ahead = [(u,w) for u,w in by_day[d] if u>t]
            if not ahead:
                continue
            u,w = min(ahead)
            x,y = marks[d,t],marks[d,u]
            q = positions[labels[d,u,"CALL"]["position_id"]]
            delta = lambda k:diff(ft[d,u][k],ft[d,t][k])
            later.append({"day":d,"book":b,"entry":t,"later":u,"window":w,"minutes":(u-t)/60,
                          "position_id":r["position"]["position_id"],"later_identity":q["position"]["position_id"],
                          "cap_only":qualified(y,"E",None),"prior_lifecycle":exit_status(r,u),
                          "later_qualifies":y["qualifies"],"same_episode":bool(x["episode"] and x["episode"]==y["episode"]),
                          "new_episode":bool(y["episode"] and x["episode"]!=y["episode"]),
                          "spot_delta":delta("spot"),"displacement_delta":delta("displacement"),
                          "range15_delta":diff(y["ranges"]["15"],x["ranges"]["15"]),
                          "range30_delta":diff(y["ranges"]["30"],x["ranges"]["30"]),
                          "distance_delta":diff(q["position"]["distance"],r["position"]["distance"]),
                          "risk15_delta":diff((paths[d,u,"CALL"]["paths"].get("15") or {}).get("adverse"),
                                              (r["risk"].get("15") or {}).get("adverse")),
                          "payoff_delta":diff(q["pricing"]["baseline"]["pnl"],r["pnl"])})
    overlap = {}
    for label, pred in (("true",lambda r:r["qualifies"] is True),("true_eligible",lambda r:r["qualifies"] is True and r["eligible"])):
        candidates = {k for k,v in marks.items() if pred(v)}
        wins = candidates & set(wkeys)
        overlap[label] = {"marks":len(candidates),"favorable":len(wins),"windows":len({wkeys[k] for k in wins}),
                          "dates":len({d for d,_ in wins}),"catalog_mark_recall":share(len(wins),1184)}
    return summary, overlap, audit, later


def cases(books, paired, later, episodes, conservative):
    entries = [r for r in books["E01"] if r["position"]]
    core = [r for r in entries if r["feature"]["core"]]
    selected = []

    def ref(r):
        return {"day":r["day"],"entry":r["admission"]["entry"],"book":r["book"],
                "position_id":r["position"]["position_id"],"pnl":r["pnl"]}

    def add(label, pool, rank=lambda r:0):
        records = list(pool)
        selection = min(records,key=lambda r:(rank(r),r["day"],r.get("entry") or 0,r.get("book",""),
                                              r.get("position_id","")),default=None)
        selected.append({"category":label,"support":len(records),"selection":selection})

    p15 = lambda r:r["risk"].get("15") or {}
    add("Profitable core E01",(ref(r) for r in core if (r["pnl"] or 0)>0))
    add("Losing core E01",(ref(r) for r in core if (r["pnl"] or 0)<0))
    add("Favorable later-morning E01",(ref(r) for r in entries if not r["feature"]["core"] and r["opportunity"]["favorable"]))
    add("Rapid adverse continuation",(ref(r) for r in entries if p15(r).get("adverse",0)>10 and p15(r).get("terminal",0)>0))
    add("Limited movement",(ref(r) for r in entries if "adverse" in p15(r) and p15(r)["adverse"]<=5))
    add("Positive payoff despite temporary adverse move",(ref(r) for r in entries if (r["pnl"] or 0)>0 and
                                                         p15(r).get("adverse",0)>10 and p15(r).get("terminal",1)<=0))
    base = [r for r in paired if r["scenario"]=="baseline"]
    for book in ("A","B"):
        for sign,word in ((1,"better"),(-1,"worse")):
            add(f"E01 {word} than {book}",(r for r in base if r["control"]==book and r["category"]=="D02" and
                                         r["delta"]*sign>0),lambda r:-sign*r["delta"])
    for sign,word in ((1,"Profitable"),(-1,"Losing")):
        add(f"{word} reference-only day",(r|{"entry":r["reference_entry"],"book":r["control"]} for r in base
                                         if r["category"]=="D04" and r["reference_pnl"]*sign>0))
    add("Infeasible qualifying mark then admission",(r|{"entry":r["admitted"]} for r in episodes if r.get("earlier_infeasible",0)))
    add("Nonfavorable E01 with later favorable entry",later)
    add("Later favorable mark within original episode",(r for r in later if r["same_episode"]))
    add("Favorable Baseline with Conservative stop",(ref(r) for r in entries if r["opportunity"]["favorable"] and
        conservative[r["day"]]["outcome"]["exit_reason"]=="stop_loss"))
    add("Largest gross stop overshoot",(ref(r)|{"overshoot":r["outcome"]["stop_overshoot"]} for r in entries
                                        if r["outcome"]["stop_overshoot"] is not None),lambda r:-r["overshoot"])
    add("Incomplete opening history",(ref(r) for r in entries if not r["feature"]["opening"]))
    return selected


def path_metrics(records):
    result = {}
    for h in HORIZONS:
        paths = [(r,r["risk"][h]) for r in records if r["risk"].get(h)]
        result[h] = path_summary([v for _,v in paths]) | {
            "peak_minutes":dist([(v["peak_at"]-r["admission"]["entry"])/60 for r,v in paths if v["peak_at"] is not None]),
            "strike_touch":share(sum(v["adverse"]>=r["position"]["distance"] for r,v in paths),len(paths)),
            "strike_penetration":share(sum(v["adverse"]>r["position"]["distance"] for r,v in paths),len(paths)),
            "relative_peak_buffer":dist([v["adverse"]/r["position"]["distance"] for r,v in paths])}
    return result
