"""Exact hindsight SLR feasibility and original admission accounting."""
from collections import Counter, defaultdict

from displacement_market import dist
from location_formation_episodes import window_members
from location_metrics import paired, performance
from multi_horizon_matches import adverse, diff, slr, tails
from multi_horizon_paths import PRIMARY
from post_entry_lifecycle import SCENARIOS

BOOKS = ("C-E02", "C-A", "C-B")


def layers(mark, frozen):
    loc = mark["qualifies"] is True
    history = mark["support"]
    feasible = bool(frozen["position_id"])
    common = loc and history and feasible and frozen["eligible"]
    return {"exists": True, "location": loc, "location_history": loc and history,
            "location_feasible": loc and feasible, "location_history_feasible": loc and history and feasible,
            "common": common, "cap_only": common and frozen["decision"] == "cap_consumed"}


def position_state(outcome, clock):
    if not outcome["resolved"]:
        return "unknown"
    exit_at = outcome["exit_event"]["exit_second"]
    return "open" if clock < exit_at else "at_exit" if clock == exit_at else "after_exit"


def difference(a,b):
    return a-b if a is not None and b is not None else None


def link(admission, f, later, r, marks, decisions, positions):
    t = r["entry"]
    x = marks[r["day"], t]
    decision = decisions[r["day"], t]
    pc = positions.get((r["day"],t))
    before = admission["pricing"]
    exact = layers(x, decision)
    if bool(pc) != bool(decision["position_id"]) or pc and pc["id"] != decision["position_id"]:
        raise ValueError("later opportunity and archived construction identity differ")
    return {"day": r["day"], "original_entry": admission["entry"], "entry": t, "minutes": (t-admission["entry"])/60,
            "original_position_id": admission["id"], "position_id": decision["position_id"],
            "episode": x["episode"], "original_episode": f["episode"], "layers": exact,
            "same_episode": bool(x["episode"] and x["episode"]==f["episode"]),
            "later_episode": bool(x["episode"] and x["episode"]!=f["episode"]),
            "window_start": t in later, "location_state": x["qualifies"], "history": x["support"],
            "pcv2_feasible": bool(pc), "original_decision": decision["decision"],
            "location_change": difference(x["location"],f["location"]),
            "range_change": {h:difference(x["ranges"][h],f["ranges"][h]) for h in ("15","30")},
            "distance_change": pc["position"]["distance"]-admission["position"]["distance"] if pc else None,
            "credit_change": {s:difference(pc["pricing"][s]["credit"],before[s]["credit"])
                              if pc else None for s in SCENARIOS},
            "original_open_state": {s:position_state(before[s],t) for s in SCENARIOS},
            "paired_payoff_change": {s:difference(pc["pricing"][s]["pnl"],before[s]["pnl"])
                                     if pc else None for s in SCENARIOS}}


def later_catalog(admissions, windows, risk_groups, marks, decisions, positions):
    rows, summaries = [], []
    starts = defaultdict(set)
    for window in windows:
        starts[window["day"]].add(window["start"])
    for p in admissions:
        if p["label"]["slr"] is not False or not p["label"]["complete"]:
            continue
        d,t = p["day"],p["entry"]
        f = marks[d,t]
        group = [link(p,f,starts[d],r,marks,decisions,positions) for r in risk_groups[d]
                 if r["entry"]>t and slr(r) is True]
        later_starts = [w for w in starts[d] if w>t]
        fields = ("exists","location","location_history","location_feasible","location_history_feasible","common","cap_only")
        first = {k:next((r["entry"] for r in group if r["layers"][k]),None) for k in fields}
        first.update({key:next((r["entry"] for r in group if r[predicate] and r["layers"][layer]),None)
                      for key,predicate,layer in (("same_episode","same_episode","exists"),
                         ("later_episode","later_episode","exists"),
                         ("same_episode_common","same_episode","common"),
                         ("later_episode_common","later_episode","common"))})
        summaries.append({"day":d,"entry":t,"id":p["id"],"episode":f["episode"],
                          "later_window_start":min(later_starts,default=None),"first":first})
        rows.extend(group)
    return rows,summaries


def audit_window(window, marks, decisions, cap_entry, pricing):
    group = []
    for mark in window_members(window,marks):
        e = decisions[mark["day"],mark["entry"]]
        group.append((mark, e, layers(mark,e)))
    captured = cap_entry is not None and window["start"] <= cap_entry <= window["end"]
    any_layer = {k:any(x[2][k] for x in group) for k in ("location","location_history","location_history_feasible","common","cap_only")}
    unknown = any(x[0]["qualifies"] is None for x in group)
    flags = {"nonqualifying_mark":any(x[0]["qualifies"] is False for x in group),
             "unknown_location":unknown,
             "missing_history_qualified":any(x[0]["qualifies"] is True and not x[0]["support"] for x in group),
             "infeasible_qualified_history":any(x[2]["location_history"] and not x[1]["position_id"] for x in group),
             "other_eligibility_failure":any(x[2]["location_history_feasible"] and not x[2]["common"] for x in group),
             "cap_only":any_layer["cap_only"], "unsupported_identity_or_outcome":False}
    if captured:
        reason = "captured"
    elif not any_layer["location"] and not unknown:
        reason = "location_never_qualified"
    elif not any_layer["location_history"]:
        reason = "insufficient_history"
    elif not any_layer["location_history_feasible"]:
        reason = "pcv2_infeasible"
    elif not any_layer["common"]:
        reason = "other_inherited_eligibility"
    elif any_layer["cap_only"]:
        reason = "cap_consumed"
    elif flags["unsupported_identity_or_outcome"]:
        reason = "unsupported"
    else:
        reason = "other_authenticated"
    cap = [m["entry"] for m,_,facts in group if facts["cap_only"]]
    if cap and (cap_entry is None or any(t <= cap_entry for t in cap)):
        raise ValueError("cap-only window marks must be later than the frozen admission")
    state = {s:dict(Counter(position_state(pricing[s],t) for t in cap)) if pricing else {} for s in SCENARIOS}
    return window | {"captured":captured,"reason":reason,"flags":flags,"layers":any_layer,"cap_only_clocks":cap,
                     "cap_entry":cap_entry,"cap_open_states":state,
                     "original_decisions":dict(Counter(e["decision"] for _,e,_ in group))}


def layer_summary(admissions, links):
    by = defaultdict(list)
    for r in links:
        by[r["day"]].append(r)
    def summarize(group):
        count = Counter()
        minutes, prev = defaultdict(list), defaultdict(Counter)
        for r in group:
            index = {x["entry"]:x for x in by[r["day"]]}
            for k, t in r["first"].items():
                if t is not None:
                    count[k] += 1
                    minutes[k].append((t-r["entry"])/60)
                    for s,v in index[t]["original_open_state"].items():
                        prev[k+"/"+s][v] += 1
        return {"denominator":len(group),"first_counts":{k:count[k] for k in group[0]["first"]},
                "first_delay_minutes":{k:dist(v) for k,v in minutes.items()},
                "first_prior_open_status":{k:dict(v) for k,v in prev.items()},
                "later_slr_marks":sum(len(by[r["day"]]) for r in group)}
    def funnel(g):
        totals = Counter(k for r in g for k, v in r["layers"].items() if v)
        return {"marks":len(g), "layers":dict(totals),
                "same_episode":sum(r["same_episode"] for r in g),
                "later_episode":sum(r["later_episode"] for r in g)}

    window_clock = {r["day"]:r["later_window_start"] for r in admissions}
    cap_clock = {r["day"]:r["first"]["cap_only"] for r in admissions}
    first_cap = [r for r in links if r["entry"]==cap_clock[r["day"]]]
    return {"all_non_slr":summarize(admissions),
            "later_window_start":summarize([r for r in admissions if r["later_window_start"] is not None]),
            "all_later_marks":funnel(links),
            "all_later_window_starts":funnel([r for r in links if r["window_start"]]),
            "first_later_window_starts":funnel([r for r in links if r["entry"]==window_clock[r["day"]]]),
            "first_cap_only_mark_changes":{"location":dist([r["location_change"] for r in first_cap]),
                 "distance":dist([r["distance_change"] for r in first_cap]),
                 "range":{h:dist([r["range_change"][h] for r in first_cap]) for h in ("15","30")},
                 "credit":{s:dist([r["credit_change"][s] for r in first_cap]) for s in SCENARIOS},
                 "paired_payoff":{s:dist([r["paired_payoff_change"][s] for r in first_cap]) for s in SCENARIOS}}}


def capture_value(row,risk):
    if row["status"] in ("warmup","insufficient_donors"):
        return None
    if row["admission"] is None:
        return 0
    v = slr(risk[row["day"],row["admission"]["entry"]])
    return int(v) if v is not None else None


def book_summaries(books,risk,window_by_day,blocks):
    summary, ledger, comparison = {}, [], {}
    for name in BOOKS:
        g = books[name,"baseline"]
        active = [r for r in g if r["admission"]]
        underlying = [risk[r["day"],r["admission"]["entry"]] for r in active]
        capture = [capture_value(r,risk) for r in g]
        known = [r for r in underlying if r["label"]["complete"]]
        later = [sum(w["start"]>r["admission"]["entry"] for w in window_by_day[r["day"]]) for r in active]
        summary[name] = {"scheduled":len(g),"applicable":sum(r["status"] not in ("warmup","insufficient_donors") for r in g),
             "warmup":sum(r["status"]=="warmup" for r in g),"admitted":len(active),"underlying_supported":len(known),
             "slr":sum(r["label"]["slr"] for r in known),"applicable_captured":sum(v==1 for v in capture),
             "unknown_capture_applicable":sum(v is None and r["status"] not in ("warmup","insufficient_donors") for r,v in zip(g,capture)),
             "delayed":sum(r["label"]["delayed"] is True for r in known),
             "early_safe":sum(r["label"]["delayed"] is not None for r in known),
             "categories":dict(Counter(r["label"]["category"] for r in underlying)),
             "horizons":{h:dist([adverse(r,h) for r in underlying]) for h in PRIMARY},
             "later_slr_window":sum(n>0 for n in later),
             "performance":{s:performance([r for r in books[name,s]
                           if r["status"] not in ("warmup","insufficient_donors")]) for s in SCENARIOS}}
        ledger.extend({"day":r["day"],"book":name,"state":r["state"],"status":r["status"],
                       "entry":r["admission"]["entry"] if r["admission"] else None,
                       "id":r["admission"]["position_id"] if r["admission"] else None,
                       "capture":v,"risk":risk[r["day"],r["admission"]["entry"]]["label"] if r["admission"] else None}
                      for r,v in zip(g,capture,strict=True))
    comparisons = []
    for ref in BOOKS[1:]:
        ref_rows = books[ref,"baseline"]
        grouped = defaultdict(list)
        supported_risk = []
        for a,b in zip(books[BOOKS[0],"baseline"],ref_rows,strict=True):
            date_state = paired(a,b)
            xa,xb = capture_value(a,risk),capture_value(b,risk)
            ra,rb = [risk[r["day"],r["admission"]["entry"]] if r["admission"] else None for r in (a,b)]
            if ra and rb:
                supported_risk.append((ra,rb))
            grouped[date_state["category"]].append({"day":a["day"],"capture_a":xa,"capture_b":xb,
                "a":ra["label"] if ra else None,"b":rb["label"] if rb else None})
            comparisons.append(date_state | {"reference":ref,"capture_candidate":xa,"capture_reference":xb})
        comparison[ref] = {"date_groups":{k:{"n":len(v),"candidate_captures":sum(r["capture_a"]==1 for r in v),
                           "reference_captures":sum(r["capture_b"]==1 for r in v)} for k,v in grouped.items()},
                           "shared_underlying":diff(supported_risk,slr,blocks),
                           "shared_adverse":{h:diff(supported_risk,lambda r:adverse(r,h),blocks) for h in PRIMARY},
                           "shared_tails":{h:tails(supported_risk,h,blocks) for h in ("60","120")}}
    return summary,ledger,comparison,comparisons
