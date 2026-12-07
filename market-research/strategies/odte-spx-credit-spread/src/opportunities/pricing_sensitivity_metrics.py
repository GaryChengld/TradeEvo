"""MR026 paired knownness, factorial estimands, transitions and attribution."""
from collections import Counter, defaultdict
from math import fsum
from statistics import mean

from displacement_market import dist
from location_metrics import share
from pattern_discovery.stats import chronology
from pricing_sensitivity_engine import (HORIZONS, MAP, PAIRS, contrast_bounds, crossing_timing, economics_difference,
                                        event_value, eventual_payoff_bounds, factorial, mark_pattern)

SIDES = ("PUT","CALL")
FIRST = ("profit_target","stop_loss","deadline_liquidation")


def stat(rows,key,blocks):
    by = defaultdict(list)
    for r in rows:
        v = key(r)
        if v is not None:
            by[r["day"]].append(v)
    return blocks.evaluate(by)


def series(values):
    return dist([v for v in values if v is not None])


def horizontal(pos,cross,life,window):
    entry = pos["entry"]
    return {f"{layer}/{h}/{kind}":{n:event_value(view[n],entry,entry+h*60,kind,layer) for n in MAP}
            for h in HORIZONS for kind in ("stop","target") for layer,view in (("crossing",cross),("lifecycle",life))}


def comparison(rs,key,blocks):
    common = [r for r in rs if r["endpoints"][key]["S01"] is not None and r["endpoints"][key]["S02"] is not None]
    delta = lambda r:int(r["endpoints"][key]["S01"])-int(r["endpoints"][key]["S02"])
    observed = stat(common,delta,blocks)
    layer,h,_ = key.split("/")
    by_path = [r for r in common if (r["window_duration"] or 0)>=int(h)]
    path_delta = stat(by_path,delta,blocks)
    bd = [r|{"bounds":contrast_bounds(r["endpoints"][key]["S01"],r["endpoints"][key]["S02"])} for r in rs]
    bounds = [stat(bd,lambda r:r["bounds"][i],blocks) for i in (0,1)]
    fq = {n:{"observed_yes":sum(r["endpoints"][key][n] is True for r in rs),
             "observed_no":sum(r["endpoints"][key][n] is False for r in rs),
             "unknown":sum(r["endpoints"][key][n] is None for r in rs),
             "unsupported_entry":sum(r["endpoints"][key][n] is None and r["life"][n]["status"] in
                                     ("unsupported","invalid") for r in rs),
             "censored_before_horizon":sum(r["endpoints"][key][n] is None and r["life"][n]["status"] not in
                                         ("unsupported","invalid") for r in rs)}
          for n in MAP}
    for f in fq.values():
        f["bounds"]=[share(f["observed_yes"],len(rs)),share(f["observed_yes"]+f["unknown"],len(rs))]
    four = [r|{"factor":f} for r in rs if (f:=factorial(r["endpoints"][key])) is not None]
    primary = path_delta if layer=="crossing" else observed
    path_n = len(by_path) if layer=="crossing" else len(common)
    point = primary["mean"]
    sign = 1 if point is not None and point>=0 else -1
    adequate = {"paired_100":path_n>=100,"dates_30":primary["sessions"]>=30,
                "material_10pp":point is not None and abs(point)>=.10,
                "interval_excludes_zero":primary["ci_low"] is not None and
                    (primary["ci_low"]>0 or primary["ci_high"]<0),
                "two_periods":sum(v["mean"]*sign>0 for v in primary["chronology"].values())>=2}
    full = (bounds[0]["mean"]>=0 if point is not None and point>0 else bounds[1]["mean"]<=0) if rs else False
    return {"registered":len(rs),"known_pairs":len(common),"complete_clock_pairs":len(by_path),
            "known_pair_pooled":mean(delta(r) for r in common) if common else None,
            "known_pair_risks":{n:stat(common,lambda r:int(r["endpoints"][key][n]),blocks) for n in ("S01","S02")},
            "known_pair_risks_complete_prefix":{n:stat(by_path,lambda r:int(r["endpoints"][key][n]),blocks) for n in ("S01","S02")},
            "known_pair":observed,"complete_prefix":path_delta,
            "full_equal_date_bounds":[s["mean"] for s in bounds],
            "full_pooled_bounds":[mean(r["bounds"][i] for r in bd) for i in (0,1)] if rs else [None,None],
            "scenarios":fq,"four_scenario_pairs":len(four),
            "factorial":{k:stat(four,lambda r:r["factor"][k],blocks) for k in
                         ("credit","debit","interaction","combined","credit_only","debit_only")},
            "dominance_refs":adequate,"full_bounds_exclude_opposite":bool(point and full),
            "classification":"full-population directional support" if all(adequate.values()) and full else
            "supported dominance conditional on known comparisons" if all(adequate.values()) else "dominance criteria not met"}


def economics(synthetic):
    resolved = [r for r in synthetic if r["net"] is not None]
    win,loss = [r["net"] for r in resolved if r["net"]>0],[r["net"] for r in resolved if r["net"]<0]
    stopped = [r for r in resolved if r["status"]=="stop_loss"]
    meanwin,meanloss = mean(win) if win else None,-mean(loss) if loss else None
    return {"pop":len(synthetic),"resolved":len(resolved),"states":dict(Counter(r["status"] for r in synthetic)),
            "known_payoff_contribution":fsum(r["net"] for r in resolved),"resolved_mean":mean(r["net"] for r in resolved) if resolved else None,
            "win_rate":share(len(win),len(resolved)),"avg_win":meanwin,"avg_loss":meanloss,"profit_factor":share(fsum(win),-fsum(loss)),
            "break_even":share(meanloss,meanloss+meanwin) if win and loss else None,"breakeven_count":len(resolved)-len(win)-len(loss),
            "holding_minutes":series(r["elapsed"] for r in resolved),"overshoot":series(r["overshoot"] for r in stopped),
            "overshoot_share":share(fsum(r["overshoot"] for r in stopped),-fsum(r["gross"] for r in stopped)),
            "gross_overshoot_total":fsum(r["overshoot"] for r in stopped)}


def timing(g,ref,second,kind):
    x = [crossing_timing(r["cross"][ref],r["cross"][second],kind) for r in g]
    t = [r["earlier_minutes"] for r in x if r["earlier_minutes"] is not None]
    return {"paired_positions":len(t),"supporting_dates":len({r["day"] for r,z in zip(g,x,strict=True)
                                                              if z["earlier_minutes"] is not None}),
            "earlier":sum(v>0 for v in t),"same":sum(v==0 for v in t),"later":sum(v<0 for v in t),
            **{k:series(v[k] for v in x) for k in ("earlier_minutes","minimum_lead","minimum_delay")}}


def contrasts(g,blocks):
    results = {}
    for a,b in PAIRS:
        label = a+" -> "+b
        transitions = defaultdict(list)
        completed = []
        for r in g:
            u,v = r["life"][a],r["life"][b]
            x = economics_difference(u,v)
            if x is not None:
                completed.append(r|{"money":x})
            transitions[u["status"]+" -> "+v["status"]].append(r|{"delta":x})
        all_complete = {k:{"n":len(v),"share_selected":share(len(v),len(g)),
                           "share_supported":share(len(v),len(completed))} for k,v in transitions.items()
                        if all(s in FIRST for s in k.split(" -> "))}
        results[label] = {"transitions":{k:{"n":len(v),"share_selected":share(len(v),len(g)),
                     "paired_resolved":sum(r["delta"] is not None for r in v),
                     "share_supported":share(len(v),sum(len(g0) for k0,g0 in transitions.items() if "unsupported" not in k0 and
                                                        "invalid" not in k0)) if "unsupported" not in k and "invalid" not in k else None,
                     "timing_delta":series(r["delta"]["timing"] for r in v if r["delta"]),
                     "geometry_distance":series(r["distance"] for r in v),
                     "risk15":series(r["risk15"] for r in v),
                     "known_payoff_mean_delta":series(r["delta"]["net"] for r in v if r["delta"])}
                     for k,v in sorted(transitions.items())},
             "complete_transitions":all_complete,"completed_pairs":len(completed),
             "paired_net_equal_date":stat(completed,lambda r:r["money"]["net"],blocks),
             "same_clock_net":series(r["money"]["net"] for r in completed if r["money"]["same_clock"]),
             "different_clock_net":series(r["money"]["net"] for r in completed if not r["money"]["same_clock"]),
             "same_reason_net":series(r["money"]["net"] for r in completed if r["money"]["same_reason"]),
             "different_reason_net":series(r["money"]["net"] for r in completed if not r["money"]["same_reason"]),
             "component_means":{k:stat(completed,lambda r:r["money"][k],blocks) for k in ("credit","exit_debit","fee")},
             "stop_crossing_timing":timing(g,a,b,"stop"),"target_crossing_timing":timing(g,a,b,"target")}
    return results


def attribution(pos,window,cross,life,mechanical):
    t = cross["S03"]["stop"]
    mech = next((r for r in mechanical if r["at"]==t),None)
    position_cross = {"combined_first":t,"at_mark":"unsupported","by_clock":"unsupported","prior_target":[]}
    if t is not None and mech:
        position_cross["at_mark"] = mech["pattern"]
        vals = [event_value(cross[n],pos["entry"],t,"stop","crossing") for n in MAP]
        position_cross["by_clock"] = mark_pattern(vals)
        position_cross["prior_target"] = [n for n in MAP if life[n]["status"]=="profit_target" and life[n]["event"]<=t]
    p = pos["original"]
    name = p["baseline"]["status"]
    c = p["conservative"]
    original_ts = c["end"] if c["status"]=="stop_loss" and name!="stop_loss" else None
    original = {"type":name+" -> stop_loss" if original_ts else None,"clock":original_ts,"class":"unsupported",
                "clock_in_prefix":bool(original_ts in window["clock"]),"earlier_baseline_exit":
                    bool(original_ts and p["baseline"]["end"] and p["baseline"]["end"]<original_ts)}
    if original["clock_in_prefix"] and life["S03"]["event"]==original_ts and life["S03"]["status"]=="stop_loss":
        outcome = [event_value(life[n],pos["entry"],original_ts,"stop","lifecycle") for n in MAP]
        original["class"] = mark_pattern(outcome)
        original["mechanical"] = mark_pattern([event_value(cross[n],pos["entry"],original_ts,"stop","crossing") for n in MAP])
        original["prior_target"] = [n for n in MAP if life[n]["status"]=="profit_target" and life[n]["event"]<=original_ts]
    return position_cross,original


def attribution_summary(g):
    classes = ("credit_only","debit_only","either","both_required","reference_already")
    by = defaultdict(list)
    for r in g:
        q = r["original_attribution"]
        if q["type"]:
            by[q["type"]].append(q)
            by["all_conservative_only"].append(q)
    result = {}
    for kind,g0 in sorted(by.items()):
        known = [r for r in g0 if r["class"] in classes]
        c = Counter(r["class"] for r in known)
        unknown = len(g0)-len(known)
        result[kind] = {"original":len(g0),"in_primary_prefix":sum(r["clock_in_prefix"] for r in g0),
                        "original_baseline_earlier":sum(r["earlier_baseline_exit"] for r in g0),
                        "identified":len(known),"unidentified":unknown,"counts":dict(c),
                        "conditional":{k:share(c[k],len(known)) for k in classes},
                        "identification_bounds":{k:[share(c[k],len(g0)),share(c[k]+unknown,len(g0))] for k in classes}}
    return result


def incidence(g):
    out = {}
    for n in MAP:
        events = defaultdict(Counter)
        valid = [r for r in g if r["life"][n]["status"]!="invalid"]
        for r in valid:
            x = r["life"][n]
            events[x["event"]-r["entry"] if x["event"] is not None else
                   ((x["last_supported"]-r["entry"]) if x["last_supported"] is not None else 0)][
                       x["status"] if x["event"] is not None else "censored"]+=1
        at_risk,survival = len(valid),1.
        cif = dict.fromkeys(FIRST,0.)
        trace = []
        for t,c in sorted(events.items()):
            for key in FIRST:
                cif[key]+=survival*c[key]/at_risk
            survival*=1-sum(c[key] for key in FIRST)/at_risk
            trace.append({"minutes":t/60,"at_risk":at_risk,"events":dict(c),"cumulative_incidence":cif.copy()})
            at_risk-=sum(c.values())
        out[n]=trace
    return out


def arithmetic(rows,blocks):
    by = defaultdict(list)
    for r in rows:
        by[r["id"]].append(r)
    fields = ("credit_component","debit_component","combined","target_credit_component","target_debit_component","margin_interaction")
    projected = [{"day":rs[0]["day"],**{k:mean(r[k] for r in rs) for k in fields}} for rs in by.values()]
    return {"marks":len(rows),"positions":len(by),"dates":len({r["day"] for r in projected}),
            "same_mark":{k:stat(projected,lambda r:r[k],blocks) for k in fields},
            "patterns":dict(Counter(r["pattern"] for r in rows)),
            "pattern_positions":{k:len({r["id"] for r in rows if r["pattern"]==k}) for k in sorted({r["pattern"] for r in rows})},
            "four_bits":dict(Counter(r["four_bits"] for r in rows)),
            "snapshots":{n:{"unrestricted":series(r["net_snapshot"][n] for r in rows),
                            "alive_before":series(r["net_snapshot"][n] for r in rows if r["alive_before"] and r["alive_before"][n])}
                         for n in MAP},
            "credit_monotonic_failures":sum(not r["credit_monotone"] for r in rows),
            "debit_monotonic_failures":sum(not r["debit_monotone"] for r in rows)}


def strata(g,blocks):
    by = defaultdict(list)
    for r in g:
        for k,v in r["strata"].items():
            by[k,v].append(r)
        by["period",chronology(r["day"])].append(r)
        by["month",r["day"][:7]].append(r)
    for month in sorted({r["day"][:7] for r in g}):
        by["omit_month",month]=[r for r in g if r["day"][:7]!=month]
    out = []
    for (field,value),rs in sorted(by.items()):
        a,b = "crossing/15/stop","lifecycle/30/stop"
        result = {}
        for key in (a,b):
            pairs = [r for r in rs if all(r["endpoints"][key][n] is not None for n in ("S01","S02"))
                     and (key==b or (r["window_duration"] or 0)>=15)]
            d = lambda r:int(r["endpoints"][key]["S01"])-int(r["endpoints"][key]["S02"])
            result[key] = {"pairs":len(pairs),"delta":stat(pairs,d,blocks)}
        out.append({"field":field,"value":value,"positions":len(rs),"complete":sum(r["complete"] for r in rs),
                    "censored":sum(r["mixed_unresolved"] for r in rs),"primary":result})
    return out


def finite_economic_bounds(g):
    scenarios = {n:[eventual_payoff_bounds(r["life"][n],r["width"]) for r in g] for n in MAP}
    result = {}
    for a,b in PAIRS:
        lo,hi = [],[]
        for x,y in zip(scenarios[a],scenarios[b],strict=True):
            if None not in (*x,*y):
                lo.append(y[0]-x[1])
                hi.append(y[1]-x[0])
        result[a+" -> "+b]={"conditional_envelope": [mean(lo),mean(hi)] if lo else [None,None],
                             "eligible_positions":len(lo),"all_registered_realized_payoffs_known":bool(g) and
                                            all(r["life"][a]["net"] is not None and r["life"][b]["net"] is not None for r in g)}
    return result


def summarize(g, marks, blocks, include_strata=True):
    out = {"selected":len(g),"support":dict(Counter(
        k for r in g for k,v in (("P0",True),("P1",r["paired_credit"]),("P2",r["common_count"]>0),("P3",bool(r["window_duration"])),
                  ("P4",r["original_joint"]),("P5",r["original_baseline"]=="profit_target"),("P6",r["original_baseline"]=="stop_loss"),
                  ("P7",r["original_conservative"]=="stop_loss"),
                  ("P8",r["original_baseline"]=="profit_target" and r["original_conservative"]=="stop_loss"),
                  ("P9",r["original_baseline"]=="deadline_liquidation" and r["original_conservative"]=="stop_loss"),
                  ("P10",r["complete"]),("P11",r["mixed_unresolved"]),("P12",r["frozen_book"])) if v)),
           "window_duration":series(r["window_duration"] for r in g),
           "position_crossing_attribution":dict(Counter(r["position_crossing"]["by_clock"] for r in g)),
           "position_crossing_at_mark":dict(Counter(r["position_crossing"]["at_mark"] for r in g)),
           "lifecycle_combined_stop_attribution":dict(Counter(r["lifecycle_crossing_class"] for r in g)),
           "position_crossing_prior_target":sum(bool(r["position_crossing"]["prior_target"]) for r in g),
           "original_stop_attribution":attribution_summary(g),
           "lifecycle":{n:economics([r["life"][n] for r in g]) | {"equal_date_resolved":stat(g,lambda r:r["life"][n]["net"],blocks)} for n in MAP},
           "transitions":contrasts(g,blocks),"conditional_modeled_payoff_bounds":finite_economic_bounds(g),"incidence":incidence(g),
           "horizons":{key:comparison(g,key,blocks) for key in (g[0]["endpoints"] if g else [])}}
    if marks is not None:
        out["arithmetic"]=arithmetic(marks,blocks)
    complete = [r|{"factor":f} for r in g if (f:=factorial({n:r["life"][n]["net"] for n in MAP})) is not None]
    out["payoff_factorial"] = {"fully_resolved":len(complete),
              "effects":{k:stat(complete,lambda r:r["factor"][k],blocks) for k in
                         ("credit","debit","interaction","combined","credit_only","debit_only")}}
    if include_strata:
        out["strata"]=strata(g,blocks)
    return out
