"""MR025 post-entry at-risk landmark definitions and bounded exploratory contrasts."""
from collections import Counter, defaultdict
from statistics import mean

from location_metrics import share
from pattern_discovery.stats import chronology
from post_entry_lifecycle import stats
from risk_discovery_market import path, SIGN


def still_open(lifecycle, at):
    if lifecycle["status"]=="entry_ineligible":
        return False
    if lifecycle["end"] is not None:
        return lifecycle["end"]>at
    return lifecycle["last_lifecycle_observed"]>=at


def next_stop(lifecycle, t, minutes):
    end = lifecycle["end"]
    if end is not None and end<=t:
        raise ValueError("a prior exit is not at risk")
    if end is not None:
        return lifecycle["status"]=="stop_loss" and end<=t+minutes*60
    return False if lifecycle["last_lifecycle_observed"]>=t+minutes*60 else None


def warnings(p,fixed,marks,lifecycles,grid,deadline,segment,opening):
    a = []
    for x in marks:
        t = x["at"]
        f = x["feature"]
        support = x["known"]
        open_sc = {s:still_open(q,t) for s,q in lifecycles.items()}
        market = path(grid,t,t+900,f["spot"],p["side"]) if f and deadline and t+900<=deadline else None
        penetration = None
        if market:
            sign = SIGN[p["side"]]
            key = "high" if sign==1 else "low"
            penetration = any(sign*(grid[v[0]//300*300]["candle"][key]-p["short"])>0 for v in market["steps"])
        for s,r in lifecycles.items():
            open_here = open_sc[s] and support
            margin = dict(r["headroom"]).get(t) if open_here else None
            actual15 = next_stop(r,t,15) if open_here else None
            actual30 = next_stop(r,t,30) if open_here else None
            a.append({"day":p["day"],"entry":p["entry"],"side":p["side"],"id":p["position_id"],"scenario":s,
                      "at":t,"landmark":x["landmark"],"feature_known":support,"open":open_here,
                      "joint_open":all(open_sc.values()) and support,
                      "status":"supported" if open_here else "missing_price_observation" if not support
                               else "prior_exit" if r["end"] is not None and r["end"]<=t
                               else "entry_ineligible" if r["status"]=="entry_ineligible" else "lifecycle_censored",
                      "W01":x["W01"] if open_here else None,"W02":x["W02"] if open_here else None,
                      "W03":x["W03"] if open_here else None,"W04":x["W04"] if open_here else None,"W05":margin,
                      "stop15":actual15,"stop30":actual30,
                      "price15":market["adverse"]>10 if market and open_here else None,
                      "penetration15":penetration if open_here else None,
                      "next_adverse":market["adverse"] if market and open_here else None,
                      "lead_minutes":(r["end"]-t)/60 if actual15 else None,
                      "range":f["range30"] if f else None,"clearance":f["clearance"] if f else None,
                      "band":f["band"] if f else "B6","initial":p["distance"],"credit":r["outcome"]["credit"],
                      "opening":opening,"segment":segment})
    return a


def warning_group(r):
    x = r["W01"]
    return "unsupported" if x is None else "positive" if x>=.5 else "negative" if x>=0 else "favorable"


def matched(group):
    treated,refs = [],defaultdict(list)
    for r in group:
        if r["range"] is None:
            continue
        label = warning_group(r)
        if label=="positive":
            treated.append(r)
        elif label=="negative":
            refs[r["day"],r["segment"]].append(r)
    pairs = []
    for x in treated:
        options = []
        for y in refs[x["day"],x["segment"]]:
            d = abs(x["initial"]-y["initial"])
            v = abs(x["range"]-y["range"])
            c = abs(x["credit"]-y["credit"])
            if d<=10 and v<=5 and c<=.1+1e-12:
                options.append((d/10+v/5+c/.1,abs(x["at"]-y["at"]),y["entry"],y["id"],y))
        if options:
            y = min(options,key=lambda t:t[:-1])[-1]
            pairs.append((x,y))
    return pairs


def estimate_diff(first, second, key, blocks):
    grouped = [defaultdict(list),defaultdict(list)]
    for i,g in enumerate((first,second)):
        for r in g:
            if r[key] is not None:
                grouped[i][r["day"]].append(int(r[key]))
    common = {d:[mean(a)-mean(grouped[1][d])] for d,a in grouped[0].items() if d in grouped[1]}
    return {"paired_day_difference":blocks.evaluate(common),
            "positive_equal_date_risk":blocks.evaluate(grouped[0]),
            "negative_equal_date_risk":blocks.evaluate(grouped[1]),
            "positive_pooled":share(sum(x for v in grouped[0].values() for x in v),sum(map(len,grouped[0].values()))),
            "negative_pooled":share(sum(x for v in grouped[1].values() for x in v),sum(map(len,grouped[1].values())))}


def confusion(positive,negative):
    tp = sum(r["stop15"] is True for r in positive)
    fp = sum(r["stop15"] is False for r in positive)
    fn = sum(r["stop15"] is True for r in negative)
    tn = sum(r["stop15"] is False for r in negative)
    return {"TP":tp,"FP":fp,"TN":tn,"FN":fn,"precision":share(tp,tp+fp),"recall":share(tp,tp+fn),
            "specificity":share(tn,tn+fp),"false_positive_rate":share(fp,fp+tn),
            "relative_risk":share((tp/(tp+fp)),fn/(fn+tn)) if tp+fp and fn else None}


def analyze(records,blocks):
    by = defaultdict(list)
    for r in records:
        by[r["side"],r["scenario"],r["landmark"]].append(r)
    summaries,matching = {},[]
    for (side,scenario,land),group in sorted(by.items()):
        eligible = [r for r in group if r["open"]]
        out = {"registered":len(group),"at_risk":len(eligible),"jointly_open":sum(r["joint_open"] for r in eligible),
               "statuses":dict(Counter(r["status"] for r in group)),
               "known":{k:sum(r[k] is not None for r in eligible) for k in
                        ("W01","W02","W03","W04","W05","stop15","stop30","price15","penetration15")}}
        out["by_band"] = {f"B{i}":brief([r for r in eligible if r["band"]==f"B{i}"]) for i in range(7)}
        out["joint_open_diagnostic"] = brief([r for r in eligible if r["joint_open"]])
        out["secondary_conditional_on_buffer_band"] = {
            f"B{i}":{str(flag):{"positions":len(g),"dates":len({r["day"] for r in g}),
                        **{k:stats([r[k] for r in g]) for k in ("W02","W03","W05")}}
                     for flag in (True,False) for g in [[r for r in eligible if r["band"]==f"B{i}" and r["stop15"] is flag]]}
            for i in range(6)}
        out["descriptors_by_actual15"] = {str(k):brief([r for r in eligible if r["stop15"] is k]) for k in (True,False,None)}
        out["descriptors_by_price15"] = {str(k):brief([r for r in eligible if r["price15"] is k]) for k in (True,False,None)}
        if land==15:
            pos,neg,fav = ([r for r in eligible if warning_group(r)==key] for key in ("positive","negative","favorable"))
            cp,cn = ([r for r in g if r["stop15"] is not None] for g in (pos,neg))
            curves = {k:estimate_diff(pos,neg,k,blocks) for k in ("stop15","stop30","price15","penetration15")}
            observed = curves["stop15"]["paired_day_difference"]
            conditioned = matched(eligible)
            paired_data = {k:defaultdict(list) for k in curves}
            for x,y in conditioned:
                matching.append({"side":side,"scenario":scenario,"day":x["day"],"positive":x["id"],"negative":y["id"],
                                 "distance_delta":x["initial"]-y["initial"],"range_delta":x["range"]-y["range"],
                                 "credit_delta":x["credit"]-y["credit"],"clock_delta":x["at"]-y["at"],
                                 "opening_positive":x["opening"],"opening_negative":y["opening"]})
                for k,values in paired_data.items():
                    if x[k] is not None and y[k] is not None:
                        values[x["day"]].append(int(x[k])-int(y[k]))
            support = {"positive_30":len(cp)>=30,"negative_30":len(cn)>=30,"positive_20_dates":len({r["day"] for r in cp})>=20,
                       "negative_20_dates":len({r["day"] for r in cn})>=20,
                       "total_events_30":sum(r["stop15"] for r in cp+cn)>=30}
            assessment = {"separation_10pp":observed["mean"] is not None and observed["mean"]>=.1,
                          "ci_excludes_zero":observed["ci_low"] is not None and observed["ci_low"]>0,
                          "two_periods":sum(v["mean"]>0 for v in observed["chronology"].values())>=2}
            out["primary"] = {"positive":brief(pos),"negative":brief(neg),"favorable":brief(fav),
                              "warning_coverage":share(len(pos),len(eligible)),
                              "negative_including_favorable":confusion(pos,neg+fav),
                              "confusion":confusion(pos,neg),"description":curves,
                              "matched":{"pairs":len(conditioned),"reference_reuse":len(conditioned)-len({y["id"] for _,y in conditioned}),
                                         "distinct_dates":len({x["day"] for x,_ in conditioned}),
                                         "balance":{k:stats([x[k]-y[k] for x,y in conditioned if
                                                             x[k] is not None and y[k] is not None]) for k in
                                                    ("initial","range","credit","at","clearance","opening")},
                                         "estimates":{k:blocks.evaluate(v) for k,v in paired_data.items()}},
                              "support_gates":support,"practical_references":assessment,
                              "classification":"insufficient support" if not all(support.values()) else
                              "supported exploratory association" if all(assessment.values()) else "promising but inconclusive"}
        summaries[f"{side}/{scenario}/{land}"] = out
    return summaries,matching


def brief(group):
    out = {"positions":len(group),"dates":len({r["day"] for r in group})}
    out.update({k:stats([r[k] for r in group]) for k in ("W01","W02","W03","W04","W05","at","entry",
                                                        "lead_minutes","range","initial","credit","clearance","next_adverse")})
    out["complete_opening"] = sum(bool(r["opening"]) for r in group)
    for k in ("stop15","stop30","price15","penetration15"):
        known = [r[k] for r in group if r[k] is not None]
        out[k] = {"events":sum(known),"supported":len(known),"risk":share(sum(known),len(known))}
    return out
