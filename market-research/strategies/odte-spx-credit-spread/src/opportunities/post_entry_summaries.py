"""MR025 side-specific population summaries, chronology and deterministic cases."""
from collections import Counter, defaultdict
from math import fsum

from location_metrics import share
from pattern_discovery.stats import chronology
from post_entry_lifecycle import POST, competing, economics, intervals, stats

SIDES = ("PUT","CALL")
SC = ("baseline","conservative")
STATS = ("planned","actual_gross","actual_net","overshoot","overshoot_to_credit","close_clearance","minimum_ohlc_clearance",
         "prior_clearance","peak_buffer","prior_margin","prior_minutes","stop_interval_market_range",
         "stop_interval_adverse_close","stop_interval_vix_change","modeled_debit_change","deadline_minutes")
OUTCOMES = ("R1","R2","R3_close","R3_ohlc","R4_close","R4_ohlc","R5_close","R5_ohlc","R6")


def inference(rows,key,blocks):
    values = defaultdict(list)
    for r in rows:
        v = key(r)
        if v is not None:
            values[r["day"]].append(v)
    return blocks.evaluate(values)


def path_evolution(group, fixed, taxonomy=False):
    summary = {}
    for h in ("5","10","15","30","45","60","90","120","deadline"):
        paths = [v for r in group if (v:=fixed[r["id"]]["paths"][h])]
        summary[h] = {"support":len(paths),"missing":len(group)-len(paths),
                      **{k:stats([p[k] for p in paths]) for k in ("adverse","favorable","terminal","range",
                                                                "minimum_clearance","peak_consumption")},
                      "penetration":share(sum(p["penetration_at"] is not None for p in paths),len(paths))}
    if taxonomy:
        summary["taxonomy"] = dict(Counter(fixed[r["id"]]["taxonomy"] for r in group))
    return summary


def stop_metrics(stops,recoveries):
    out = {"n":len(stops),"dates":len({r["day"] for r in stops}),"geometry":dict(Counter(r["geometry"] for r in stops)),
           "historical_strike_status":dict(Counter(r["historical_strike_status"] for r in stops)),
           "supported_geometry":sum(r["touch"] is not None for r in stops),
           "touch":sum(r["touch"] is True for r in stops),"strict_penetration":sum(r["penetrated"] is True for r in stops),
           "earlier_penetration":sum(r["prior_penetration"] is True for r in stops),
           "gross_overshoot_total":fsum(r["overshoot"] for r in stops),
           "overshoot_share_of_gross":share(fsum(r["overshoot"] for r in stops),fsum(r["actual_gross"] for r in stops)),
           "taxonomy":dict(Counter(r["taxonomy"] for r in stops)),
           "stop_band":dict(Counter(r["stop_band"] for r in stops)),
           "distributions":{k:stats([r[k] for r in stops]) for k in STATS}}
    groups = {str(h):[recoveries[r["id"],r["scenario"]]["paths"][str(h)] for r in stops] for h in POST}
    out["post_stop"] = {h:{"supported_paths":sum(p["supported"] for p in paths),
                          "outcomes":{k:{"support":len(v),"events":sum(v),"rate":share(sum(v),len(v))}
                                      for k in OUTCOMES for v in [[p[k] for p in paths if p.get(k) is not None]]},
                          "adverse":stats([p.get("adverse") for p in paths]),"favorable":stats([p.get("favorable") for p in paths]),
                          "beyond_prior_extreme":stats([p.get("beyond_adverse_extreme_through_stop") for p in paths])}
                        for h,paths in groups.items()}
    return out


def elapsed_name(v):
    for n in (15,30,60,120):
        if v<=n:
            return "through_"+str(n)
    return "after_120"


def early_band(v):
    return "unknown" if v is None else "0_to_5" if v<=5 else "5_to_10" if v<=10 else "10_to_20" if v<=20 else "over_20"


def cohorts(lifecycles, stops, positions, fixed, recoveries, landmarks, blocks):
    outcome, comp, stability = {},{},[]
    stop_map = {(r["id"],r["scenario"]):r for r in stops}
    groups,stop_groups = defaultdict(list),defaultdict(list)
    for r in lifecycles:
        groups[r["side"],r["scenario"]].append(r)
    for r in stops:
        stop_groups[r["side"],r["scenario"]].append(r)
    early_rows = defaultdict(list)
    for w in landmarks:
        if w["landmark"]==15 and w["open"] and w["W04"] is not None and w["W04"]<=5:
            early_rows[w["side"],w["scenario"]].append(w)
    for (side,s), g in groups.items():
        k = side+"/"+s
        sr = stop_groups[side,s]
        comp[k] = {"elapsed":intervals(g),"clock":intervals(g,clock=True),"competing":competing(g)}
        out = {"primary":economics(g),"equal_date_expectancy":inference(g,lambda r:r["outcome"]["pnl"],blocks),
               "equal_date_stop_risk":inference(g,lambda r:int(r["status"]=="stop_loss") if r["outcome"]["resolved"] else None,blocks),
               "early_bands":{},"early_safe_open":{},"opportunity_groups":{},"stops":stop_metrics(sr,recoveries),
               "holding_risk":{metric:stats([(r["holding"] or {}).get(metric) for r in g]) for metric in (
                   "adverse","favorable","terminal","range","peak_at","minimum_clearance","peak_consumption")},
               "holding_samples":{metric:stats([(r["holding_samples"] or {}).get(metric) for r in g]) for metric in (
                   "count","above_quarter","above_half","above_three_quarters","at_or_beyond_one","adverse_close","five_minute_observation_equivalents")},
               "stop_by_elapsed":{},"stop_by_band":{},"stop_by_geometry":{},"stop_by_taxonomy":{}}
        out["stops"]["no_touch_equal_date"] = inference(sr,lambda r:int(not r["touch"]) if r["touch"] is not None else None,blocks)
        out["stops"]["overshoot_equal_date"] = inference(sr,lambda r:r["overshoot"],blocks)
        for name,fn in (("stop_by_elapsed",lambda r:elapsed_name(r["minutes"])),("stop_by_band",lambda r:r["stop_band"]),
                        ("stop_by_geometry",lambda r:r["geometry"]),("stop_by_taxonomy",lambda r:r["taxonomy"])):
            sub = defaultdict(list)
            for r in sr:
                sub[fn(r)].append(r)
            out[name]={v:stop_metrics(rs,recoveries) for v,rs in sorted(sub.items())}
        containers = defaultdict(list)
        gmap = {r["id"]:r for r in g}
        for w in early_rows[side,s]:
            r = gmap[w["id"]]
            tag = "later_stop" if r["status"]=="stop_loss" else "competing_resolved" if r["outcome"]["resolved"] else "censored"
            containers[tag].append(r)
        out["early_safe_open"] = {tag:{"economics":economics(rs),"fixed":path_evolution(rs,fixed),
                                       "holding_adverse":stats([(r["holding"] or {}).get("adverse") for r in rs])}
                                  for tag,rs in sorted(containers.items())}
        history = defaultdict(list)
        for r in g:
            p = positions[r["id"]]
            early = fixed[r["id"]]["paths"]["15"]
            history["early",early_band(early["adverse"] if early else None)].append(r)
            label = r["opportunity"]
            pnl = r["outcome"]["pnl"]
            for name,ok in (("favorable",label["favorable"]),("nonfavorable",not label["favorable"]),
                            ("profitable",pnl is not None and pnl>0),("losing",pnl is not None and pnl<0),
                            ("robust",label["robust"]),("stable",label["stable"])):
                if ok:
                    history["opportunity",name].append(r)
            f = p["entry_feature"]
            vix = f["vix_level"]
            vband = "unknown" if vix is None else "<15" if vix<15 else "15_to_25" if vix<25 else "at_least_25"
            for field,value in (("period",chronology(r["day"])),("month",r["day"][:7]),
                                ("opening","complete" if f["opening"] else "incomplete"),
                                ("geometry","PCV1_common" if p["pcv1_common"] else "PCV2_new"),
                                ("core","core" if f["core"] else "extension"),("segment",str(f["segment"])),("VIX",vband)):
                history[field,value].append(r)
        for (typ,name),rs in sorted(history.items()):
            if typ in ("early","opportunity"):
                out["early_bands" if typ=="early" else "opportunity_groups"][name] = {
                    "economics":economics(rs),"fixed":path_evolution(rs,fixed,taxonomy=True),
                    "stop_timing":stats([stop_map[r["id"],s]["minutes"] for r in rs if (r["id"],s) in stop_map]),
                    "holding_adverse":stats([(r["holding"] or {}).get("adverse") for r in rs])}
            else:
                stability.append({"side":side,"scenario":s,"field":typ,"value":name,
                                  "economics":economics(rs),"supported_dates":len({r["day"] for r in rs}),
                                  "equal_date_expectancy":inference(rs,lambda r:r["outcome"]["pnl"],blocks)})
        out["leave_month_out"] = {m:inference([r for r in g if r["day"][:7]!=m],lambda r:r["outcome"]["pnl"],blocks)
                                  for m in sorted({r["day"][:7] for r in g})}
        outcome[k] = out
    return outcome,comp,stability


def scenarios(transitions, common, blocks):
    result = {}
    for side in SIDES:
        seq = [r for r in transitions if r["side"]==side]
        groups = defaultdict(list)
        for r in seq:
            groups[r["baseline"]+" -> "+r["conservative"]].append(r)
        numerical = ("net","credit","exit_debit","fees","exit_minutes")
        jointly = [r for r in seq if r["accounting"]]
        groups_out = {k:{"n":len(v),"dates":len({r["day"] for r in v}),"joint_resolved":sum(r["accounting"] is not None for r in v),
                         "pnl_delta":stats([r["accounting"]["net"] for r in v if r["accounting"]]),
                         "net_deterioration_contribution_per_joint_resolved":share(
                             fsum(r["accounting"]["net"] for r in v if r["accounting"]),len(jointly)),
                         **{x:stats([r[x] for r in v]) for x in ("risk15","risk30","risk60","distance","stop_threshold_delta")}}
                      for k,v in sorted(groups.items())}
        common_by_id = defaultdict(list)
        for r in common:
            if r["side"]==side:
                common_by_id[r["id"]].append(r)
        pos_mean = [{"day":rs[0]["day"],**{k:fsum(x[k] for x in rs)/len(rs) for k in
                    ("delta_margin","delta_debit","threshold_component")}} for rs in common_by_id.values()]
        result[side] = {"population":len(seq),"jointly_resolved":len(jointly),
                        "transition":groups_out,
                        "profitable_to_losing":sum(r["baseline_pnl"]>0 and r["conservative_pnl"]<0 for r in jointly),
                        "losing_to_profitable":sum(r["baseline_pnl"]<0 and r["conservative_pnl"]>0 for r in jointly),
                        "both_stop_earlier_under_stress":sum(r["accounting"]["exit_minutes"]<0 and
                          r["baseline"]==r["conservative"]=="stop_loss" for r in jointly),
                        "payoff_components_equal_date":{k:inference(jointly,lambda r:r["accounting"][k],blocks) for k in numerical},
                        "payoff_components_pooled":{k:stats([r["accounting"][k] for r in jointly]) for k in numerical},
                        "raw_adjustment_support":{k:stats([r["accounting"].get(k) for r in jointly]) for k in
                                                  ("raw_exit_difference","exit_adjustments_difference","baseline_entry_adjustment",
                                                   "conservative_entry_adjustment")},
                        "common_marks":sum(len(g) for g in common_by_id.values()),"common_positions":len(common_by_id),
                        "common_dates":len({r["day"] for r in pos_mean}),
                        "common_mark_components_equal_date":{k:inference(pos_mean,lambda r:r[k],blocks) for k in
                                                            ("delta_margin","delta_debit","threshold_component")}}
    return result


def buffer_summary(states,fixed):
    output = {}
    for side in SIDES:
        rows = [r for r in states if r["side"]==side]
        counts,trans = Counter(),Counter()
        for r in rows:
            counts.update(r["samples"])
            trans.update(r["transitions"])
        recovery = {}
        for v in (".25",".50",".75","1."):
            key = str(float(v))
            recovery[key] = {}
            for horizon in ("15","30","60","90","120","deadline"):
                values = [(r["recovery"][key],p["end"]) for r in rows if (p:=fixed[r["id"]]["paths"][horizon])]
                entered = [(r,t) for r,t in values if r["first"] is not None and r["first"]<=t]
                restored = [(r,t) for r,t in entered if r["restored_at"] is not None and r["restored_at"]<=t]
                again = [(r,t) for r,t in restored if r["reexpanded_at"] is not None and r["reexpanded_at"]<=t]
                recovery[key][horizon] = {"supported":len(values),"entered":len(entered),"restored":len(restored),
                                          "reexpanded":len(again),"restore_rate":share(len(restored),len(entered)),
                                          "reexpansion_rate":share(len(again),len(restored))}
        output[side] = {"five_minute_samples":dict(counts),"transitions":dict(trans),"recovery":recovery}
    return output


def cases(positions, fixed, lifecycles, stops, later, common, transitions, warning):
    result = []
    order = lambda r:(r["day"],r["entry"],r["id"],r.get("scenario",""),r.get("at",0))
    def add(title,g,rank=lambda r:0):
        g = list(g)
        r = min(g,key=lambda x:(rank(x),*order(x)),default=None)
        result.append({"category":title,"support":len(g),"identity":{x:r[x] for x in
                       ("day","entry","id","side","scenario","at","stop") if x in r} if r else None})
    a15 = lambda r:fixed[r["id"]]["paths"]["15"]["adverse"]
    tf = lambda r:fixed[r["id"]]["taxonomy"]
    add("Limited risk then target",(r for r in lifecycles if r["status"]=="profit_target" and a15(r)<=5))
    add("Rapid continuation and early stop",(r for r in stops if tf(r)=="P03" and r["minutes"]<=15))
    add("Gradual persistent adverse movement",(r for r in lifecycles if tf(r)=="P04" and r["holding"]))
    add("Limited initial risk and late stop",(r for r in stops if a15(r)<=5 and r["minutes"]>60))
    add("Wide two-sided move and stop",(r for r in stops if tf(r)=="P06"))
    add("Temporary substantial adversity then profit",(r for r in lifecycles if
         (r["outcome"]["pnl"] or 0)>0 and a15(r)>10 and fixed[r["id"]]["paths"]["30"]["terminal"]<=2))
    for desc,fn in (("No observed strike touch",lambda r:r["geometry"]=="G3"),
                    ("Observed strict penetration",lambda r:r["penetrated"] is True),
                    ("Stop bar ordering ambiguous",lambda r:r["geometry"]=="G4")):
        add(desc,(r for r in stops if fn(r)))
    add("Largest gross overshoot",stops,lambda r:-r["overshoot"])
    add("Smallest gross overshoot",stops,lambda r:r["overshoot"])
    add("Continued post-stop adversity",(r for r in later if r["paths"]["30"].get("R1")))
    add("Rapid favorable post-stop recovery",(r for r in later if r["paths"]["15"].get("R3_ohlc")))
    add("Post-stop recovery to original entry",(r for r in later if r["paths"]["30"].get("R4_close")))
    add("Baseline target and Conservative stop",(r for r in transitions if r["baseline"]=="profit_target"
                                                and r["conservative"]=="stop_loss"))
    add("Different stop times on identical geometry",(r for r in transitions if r["baseline"]==r["conservative"]=="stop_loss"
                                                    and r["accounting"]["exit_minutes"]!=0))
    add("Largest common-mark stop margin change",common,lambda r:-abs(r["delta_margin"]))
    add("Same risk path with different scenario payoff",(r for r in transitions if r["accounting"] and
        abs(r["accounting"]["net"])>=100),lambda r:-abs(r["accounting"]["net"]))
    w15 = [w for w in warning if w["landmark"]==15 and w["open"]]
    add("Half-buffer warning followed by stop",(w for w in w15 if w["W01"]>=.5 and w["stop15"]))
    by_life = {(r["id"],r["scenario"]):r for r in lifecycles}
    add("Half-buffer warning followed by target",(w for w in w15 if w["W01"]>=.5 and
        by_life[w["id"],w["scenario"]]["status"]=="profit_target"))
    add("Warning negative followed by stop",(w for w in w15 if 0<=w["W01"]<.5 and w["stop15"]))
    add("Limited morning adversity and afternoon stop",(r for r in stops if a15(r)<=5 and r["stop"]>=46800))
    add("Incomplete opening history",(r for r in lifecycles if not positions[r["id"]]["entry_feature"]["opening"]))
    add("Unsupported valuation or observed horizon",(r for r in lifecycles if not r["outcome"]["resolved"] or
        fixed[r["id"]]["paths"]["deadline"] is None))
    return result
