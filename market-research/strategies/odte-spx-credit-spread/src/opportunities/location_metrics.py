"""Paired schedule, risk and progression calculations for MR021."""
from collections import Counter, defaultdict
from math import fsum, isclose
from statistics import mean

import numpy as np

from day_selection.frequency import N_DRAWS, SEED, empirical, samples
from displacement_market import HORIZONS, dist
from pattern_discovery.stats import BlockSummary, chronology, holm
from unconstrained_analysis import contractual, difference_bounds


def share(n, d):
    return n / d if d else None


def diff(a, b):
    return a - b if None not in (a,b) else None


def summed(values):
    vals = list(values)
    return fsum(vals) if all(x is not None for x in vals) else None


def bounds(frame, scenario):
    if frame["assessment_status"] == "entry_ineligible":
        return 0., 0.
    return contractual(frame, frame["pnl"], scenario)


def validate_lifecycle(p, frame, scenario):
    credit = p[scenario + "_credit"]
    if frame["candidate_id"] != p["position_id"] + "/" + scenario or frame["scenario"] != scenario or frame["credit"] != credit:
        raise ValueError("scenario or entry identity differs")
    if frame["explicit_fee"] != (2 if scenario == "baseline" else 4) or not isclose(frame["planned_stop"], 100 * credit):
        raise ValueError("archived fee or stop convention differs")
    if not isclose(frame["planned_target"], .7 * frame["planned_stop"]) or not isclose(frame["max_risk"], 1000 - 100 * credit):
        raise ValueError("archived target or contractual risk differs")
    if frame["resolved"]:
        event = frame["exit_event"]
        if event["exit_second"] <= p["entry"] or event["reason"] != frame["exit_reason"]:
            raise ValueError("archived exit identity differs")
        gross = (credit - event["debit_points"]) * 100
        if not isclose(gross, frame["gross"], abs_tol=1e-8) or not isclose(frame["pnl"], gross-frame["explicit_fee"], abs_tol=1e-8):
            raise ValueError("archived lifecycle payoff differs")
        if frame["exit_reason"] == "stop_loss" and (not -gross > frame["planned_stop"] or not isclose(
                frame["stop_overshoot"], -gross-frame["planned_stop"], abs_tol=1e-8)):
            raise ValueError("strict Policy D stop or overshoot differs")
        if frame["exit_reason"] == "profit_target" and gross + 1e-8 < frame["planned_target"]:
            raise ValueError("Policy D target differs")
    elif frame["pnl"] is not None:
        raise ValueError("unresolved outcome has numeric payoff")


def exit_status(row, at):
    f = row["outcome"]
    return "no_entry" if not row["position"] else "unresolved" if not f["resolved"] else (
        "open" if f["exit_event"]["exit_second"] >= at else "closed")


def book_row(row, scenario, position=None, outcome=None, feature=None, risk=None, label=None, extreme=None):
    if position:
        validate_lifecycle(position, outcome, scenario)
        low, high = bounds(outcome, scenario)
        state = outcome["assessment_status"]
        pnl = 0. if state == "entry_ineligible" else outcome["pnl"]
    else:
        state = row["status"]
        pnl = None if state in ("warmup","insufficient_donors") else 0.
        low = high = pnl
    return row | {"scenario": scenario, "position": position, "outcome": outcome, "feature": feature,
                  "risk": risk["paths"] if risk else {}, "taxonomy": risk["taxonomy"] if risk else None,
                  "opportunity": label, "extreme": extreme, "state": state, "pnl": pnl, "low": low, "high": high}


def performance(rows):
    trades = [r for r in rows if r["position"]]
    resolved = [r for r in trades if r["outcome"]["resolved"]]
    stops = [r["outcome"] for r in resolved if r["outcome"]["exit_reason"] == "stop_loss"]
    wins = [r["pnl"] for r in resolved if r["pnl"] > 0]
    losses = [r["pnl"] for r in resolved if r["pnl"] < 0]
    net = fsum(r["pnl"] for r in rows if r["pnl"] is not None)
    balance = peak = drawdown = 0.
    streak = longest = 0
    for r in rows:
        if r["pnl"] is not None:
            balance += r["pnl"]
            peak = max(peak,balance)
            drawdown = max(drawdown,peak-balance)
        if r["position"]:
            streak = streak+1 if r["pnl"] is not None and r["pnl"]<0 else 0
            longest = max(longest,streak)
    exits = Counter(r["outcome"]["exit_reason"] for r in resolved)
    return {"scheduled":len(rows),"supported":sum(r["state"] not in ("warmup","insufficient_donors") for r in rows),
            "admitted":len(trades),"resolved":len(resolved),"unresolved":sum(r["pnl"] is None for r in trades),
            "stressed_infeasible":sum(r["state"] == "entry_ineligible" for r in trades),
            "known_no_admission":sum(r["state"] == "known_no_admission" for r in rows),
            "known_net":net,"expectancy":share(net,len(resolved)),"known_daily":share(net,len(rows)),
            "low":summed(r["low"] for r in rows),"high":summed(r["high"] for r in rows),
            "win_rate":share(len(wins),len(resolved)),"average_win":mean(wins) if wins else None,
            "average_loss":mean(losses) if losses else None,
            "break_even":-mean(losses)/(mean(wins)-mean(losses)) if wins and losses else None,
            "profit_factor":fsum(wins)/-fsum(losses) if losses else "+inf" if wins else None,
            "exit_counts":dict(exits),"stop_rate":share(exits["stop_loss"],len(resolved)),
            "target_rate":share(exits["profit_target"],len(resolved)),
            "deadline_rate":share(exits["deadline_liquidation"],len(resolved)),
            "worst":min(losses,default=None),"loss_p95":dist([-v for v in losses]).get("p95"),
            "drawdown":drawdown,"incomplete_drawdown":any(r["pnl"] is None for r in rows),
            "longest_losing_streak":longest,"hold":dist([r["outcome"]["hold"] for r in resolved]),
            "credit":dist([r["outcome"]["credit"] for r in trades]),"strike_distance":dist([r["position"]["distance"] for r in trades]),
            "entry":dist([r["admission"]["entry"] for r in trades]),"location":dist([r["feature"]["location"] for r in trades]),
            "r30":dist([r["feature"]["ranges"]["30"] for r in trades]),"max_risk":dist([r["outcome"]["max_risk"] for r in trades]),
            "net_credit_ratio":dist([r["outcome"]["net_credit_ratio"] for r in resolved]),
            "net_risk_ratio":dist([r["outcome"]["net_risk_ratio"] for r in resolved]),
            "stop_overshoot":dist([v["stop_overshoot"] for v in stops]),"stop_overshoot_total":fsum(v["stop_overshoot"] for v in stops),
            "stop_overshoot_relative":dist([v["stop_overshoot_ratio"] for v in stops]),
            "stop_planned_gross":dist([v["planned_stop"] for v in stops]),"stop_actual_gross":dist([-v["gross"] for v in stops]),
            "stop_actual_net":dist([-v["pnl"] for v in stops]),"stop_hold":dist([v["hold"] for v in stops]),
            "stop_touch_order":dict(Counter(v["exit_strike_order"] for v in stops)),
            "favorable":sum(r["opportunity"]["favorable"] for r in trades)}


def paired(a,b):
    if a["day"] != b["day"] or a["scenario"] != b["scenario"]:
        raise ValueError("paired date/scenario differs")
    both = bool(a["position"] and b["position"])
    same = both and a["position"]["position_id"] == b["position"]["position_id"]
    if same and a["outcome"] != b["outcome"]:
        raise ValueError("identical payoff identity differs")
    delta = 0. if same else diff(a["pnl"],b["pnl"])
    cat = "D01" if same else "D06" if delta is None else "D02" if both else (
        "D03" if a["position"] else "D04" if b["position"] else "D05")
    low,high = difference_bounds(a["low"],a["high"],b["low"],b["high"],same)
    fields = {}
    if both:
        for key,get in (("clock",lambda r:r["admission"]["entry"]/60),("location",lambda r:r["feature"]["location"]),
                        ("range15",lambda r:r["feature"]["ranges"]["15"]),("range30",lambda r:r["feature"]["ranges"]["30"]),
                        ("credit",lambda r:r["outcome"]["credit"]),("distance",lambda r:r["position"]["distance"])):
            fields[key]=diff(get(a),get(b))
    return {"day":a["day"],"category":cat,"same":same,"both":both,
            "both_resolved":both and a["outcome"]["resolved"] and b["outcome"]["resolved"],
            "candidate_pnl":a["pnl"],"reference_pnl":b["pnl"],"delta":delta,"low":low,"high":high,
            "known_component":(a["pnl"] or 0)-(b["pnl"] or 0),
            "risk15":diff((a["risk"].get("15") or {}).get("adverse"),(b["risk"].get("15") or {}).get("adverse")),
            "composition":fields}


def estimate(blocks, rows, key, favorable=None):
    record = blocks.evaluate({r["day"]:[r[key]] for r in rows if r[key] is not None})
    p = record["p_normal_block"]
    record["directional_p"] = None if favorable is None or p is None else (
        p/2 if record["mean"]*favorable >= 0 else 1-p/2)
    return record


def correct_family(rows):
    for r in rows:
        r["holm_input"] = r["directional_p"] if r["directional_p"] is not None else 1.
    holm(rows,"holm_input")
    for r in rows:
        if r["directional_p"] is None:
            r["holm_p"] = None


def path_summary(paths):
    ps = [p for p in paths if p]
    return {"n":len(ps),**{k:dist([p[k] for p in ps]) for k in ("adverse","adverse_bp","favorable","terminal","recovery","range","efficiency")},
            "strict_exceedance":{str(level):share(sum(p["adverse"]>level for p in ps),len(ps)) for level in (5,10,15,20,30)},
            "first_exceedance_seconds":{str(level):dist([p["first"][str(level)]-(p["end"]-p["duration"]*60) for p in ps
                              if p["first"][str(level)] is not None]) for level in (5,10,15,20,30)}}


def paired_prices(a, b, blocks, tail_ci=False):
    calendars = {"all":lambda x,y:True,"jointly_resolved":lambda x,y:x["outcome"]["resolved"] and y["outcome"]["resolved"],
                 "core":lambda x,y:x["admission"]["entry"]<39600 and y["admission"]["entry"]<39600}
    result = {}
    for label, condition in calendars.items():
        result[label] = {}
        for h in HORIZONS:
            g = [(x["day"], x["risk"][h], y["risk"][h]) for x,y in zip(a,b,strict=True)
                 if x["risk"].get(h) and y["risk"].get(h) and condition(x,y)]
            e,r = (path_summary([q[i] for q in g]) for i in (1,2))
            data = [{"day":d,"points":x["adverse"]-y["adverse"],"rapid":int(x["adverse"]>10)-int(y["adverse"]>10),
                     "gt20":int(x["adverse"]>20)-int(y["adverse"]>20)} for d,x,y in g]
            values = {"n":len(g),"experiment":e,"reference":r,
                      "p95_bp_delta":diff(e["adverse_bp"].get("p95"),r["adverse_bp"].get("p95")),
                      "mean_delta":estimate(blocks,data,"points",-1),
                      "rapid_delta":estimate(blocks,data,"rapid"),
                      "gt20_delta":estimate(blocks,data,"gt20")}
            if label=="all" and h=="15" and g and tail_ci:
                indices = {d:i for i,d in enumerate(blocks.dates)}
                ids = [indices[d] for d,_,_ in g]
                ea = [x["adverse_bp"] for _,x,_ in g]
                ra = [y["adverse_bp"] for _,_,y in g]
                samples_ = [w for w in blocks.weights[:,ids].astype(int) if w.sum()]
                d = [float(np.quantile(np.repeat(ea,w),.95)-np.quantile(np.repeat(ra,w),.95)) for w in samples_]
                values["p95_bp_delta_ci"] = np.quantile(d,[.025,.975]).tolist()
            result[label][h] = values
    return result


def frequency(a,b):
    e = [r for r in a if r["position"]]
    ref = [r for r in b if r["position"]]
    val = lambda x: [{"day":r["day"],"entry":r["admission"]["entry"]} for r in x]
    observed = fsum(r["pnl"] or 0 for r in e)
    out = {}
    for mode in ("R1","R2"):
        masks,support = samples(val(ref),val(e),mode,n=N_DRAWS,seed=SEED)
        row = {"candidate_admitted":len(e),"reference_admitted":len(ref),"support":support,"known_candidate_net":observed,
               "candidate_null":sum(x["pnl"] is None for x in e),"reference_null":sum(x["pnl"] is None for x in ref),"seed":SEED}
        if masks is not None:
            arr = lambda k: np.array([r[k] or 0 for r in ref],dtype=float)
            net = masks @ arr("pnl")
            row |= {"draws":N_DRAWS,"known_net":empirical(net,observed),"lower":dist((masks@arr("low")).tolist()),
                    "upper":dist((masks@arr("high")).tolist()),"unresolved_in_draw":dist(
                        (masks @ np.array([r["pnl"] is None for r in ref],dtype=int)).tolist())}
        else:
            row["draws"] = 0
        out[mode] = row
    return out


def summarize_pair(rows,blocks):
    pack = lambda g: {"days":len(g),"joint_resolved_trades":sum(r["both_resolved"] for r in g),
                      "candidate_known":fsum(r["candidate_pnl"] or 0 for r in g),"reference_known":fsum(r["reference_pnl"] or 0 for r in g),
                      "known":fsum(r["known_component"] for r in g),"delta":dist([r["delta"] for r in g]),
                      "unidentified":sum(r["delta"] is None for r in g),"risk15":dist([r["risk15"] for r in g]),
                      "composition":{k:dist([r["composition"].get(k) for r in g]) for k in
                                     ("clock","location","range15","range30","credit","distance")}}
    n = len(rows)
    comp = pack(rows)
    order = sorted(rows,key=lambda x:(x["known_component"], x["day"]))
    omit = lambda key: {k:share(fsum(r["known_component"] for r in rows if key(r)!=k),sum(key(r)!=k for r in rows))
                        for k in sorted({key(r) for r in rows})}
    return comp | {"applicable_dates":n,"complete_case":estimate(blocks,rows,"delta",1),"known_daily":share(comp["known"],n),
                   "lower_daily":share(summed(r["low"] for r in rows),n),"upper_daily":share(summed(r["high"] for r in rows),n),
                   "exact_unresolved_cancellations":sum(r["same"] and r["candidate_pnl"] is None for r in rows),
                   "decomposition":{k:pack([r for r in rows if r["category"]==k]) for k in ("D01","D02","D03","D04","D05","D06")},
                   "by_period": {p:pack([r for r in rows if chronology(r["day"])==p]) for p in sorted({chronology(r["day"]) for r in rows})},
                   "by_month": {p:pack([r for r in rows if r["day"][:7]==p]) for p in sorted({r["day"][:7] for r in rows})},
                   "leave_one_date_out":omit(lambda r:r["day"]),"leave_one_month_out":omit(lambda r:r["day"][:7]),
                   "lowest_five":[[r["day"],r["known_component"]] for r in order[:5]],
                   "highest_five":[[r["day"],r["known_component"]] for r in reversed(order[-5:])]}


def passes(value, fn):
    return value is not None and fn(value)


def verdict(candidate, periods, paired_results):
    ab = {"resolved_40":candidate["resolved"]>=40, "dates_35":candidate["admitted"]>=35,
          "assessed_90pct":bool(candidate["admitted"] and candidate["resolved"]/candidate["admitted"]>=.90),
          "net_positive":candidate["known_net"]>0,
          "expectancy_10":passes(candidate["expectancy"],lambda v:v>=10),
          "lower_bound_positive":passes(candidate["low"],lambda v:v>0),
          "two_positive_periods":sum(r["known_net"]>0 for r in periods)>=2}
    compared = {}
    material = contradictory = False
    for name,c in paired_results.items():
        p,r = c["payoff"],c["risk"]
        b,q = p["complete_case"],r["mean_delta"]
        tail = passes(r["p95_bp_delta"],lambda v:v>=5) or passes(r["gt20_delta"]["mean"],lambda v:v>=.10)
        compared[name] = {
            "joint_resolved_25":p["joint_resolved_trades"]>=25,"common_schedule_110":b["sessions"]>=110,
            "schedule_mean_15":passes(b["mean"],lambda v:v>=15),"positive_ci":passes(b["ci_low"],lambda v:v>0),
            "paired_bound_15":passes(p["lower_daily"],lambda v:v>=15),
            "payoff_holm":passes(b["holm_p"],lambda v:v<.05),"conservative_positive":c["conservative"]["known"]>0,
            "risk_pairs_30":r["n"]>=30,"risk_dates_20":q["sessions"]>=20,
            "risk_reduction_2":passes(q["mean"],lambda v:v<=-2),"risk_negative_ci":passes(q["ci_high"],lambda v:v<0),
            "rapid_reduction_5pp":passes(r["rapid_delta"]["mean"],lambda v:v<=-.05),
            "tail_acceptable":r["p95_bp_delta"] is not None and not tail,
            "risk_periods_2":sum(v["mean"]<0 for v in q["chronology"].values())>=2,
            "risk_holm":passes(q["holm_p"],lambda v:v<.05)}
        material |= compared[name]["schedule_mean_15"] or compared[name]["risk_reduction_2"]
        contradictory |= (compared[name]["schedule_mean_15"] and c["conservative"]["known"]<0) or (
            tail and (compared[name]["schedule_mean_15"] or passes(candidate["expectancy"],lambda v:v>0)))
    support = all(ab[k] for k in ("resolved_40","dates_35","assessed_90pct")) and all(
        row[k] for row in compared.values() for k in ("joint_resolved_25","common_schedule_110","risk_pairs_30","risk_dates_20"))
    state = ("V05" if not support else "V01" if all(ab.values()) and all(all(g.values()) for g in compared.values())
             else "V04" if contradictory else "V02" if material or ab["expectancy_10"] else "V03")
    return {"verdict":state,"absolute":ab,"comparison":compared}
