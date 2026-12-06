"""MR018 exact accounting of the existing archived Policy D exits."""

from collections import Counter, defaultdict
from math import fsum, isclose
from statistics import mean
import json

from chronological_source import SCENARIOS
from displacement_market import dist
from mechanism_source import REF, STRATEGY
from phase1.pricing import bounded, strikes
from pattern_discovery.stats import chronology
from underlying_risk.source import git_blob

CONFIG=json.loads(git_blob(REF,STRATEGY+"/config/phase-01.json"))
SCENARIO={r["id"]:r for r in CONFIG["scenarios"] if r["id"] in SCENARIOS}
SPREAD={r["id"]:r for r in CONFIG["spreads"]}
MULT=CONFIG["contract_multiplier"]
TOL=1e-7


def close(value,expected):
    return isclose(value,expected,abs_tol=TOL,rel_tol=0)


def exact(value,expected,context):
    if not close(value,expected):
        raise ValueError(f"{context} did not reconcile: {value} vs {expected}")


def adjusted(raw,width,pricing,entry):
    s=SCENARIO[pricing]
    key="entry_factor" if entry else "exit_factor"
    return bounded(raw*s[key]+(-1 if entry else 1)*s["slippage_points"],width)


def overshoot_band(value):
    if value<=.10:
        return "0_to_10pct"
    if value<=.25:
        return "gt10_to_25pct"
    if value<=.50:
        return "gt25_to_50pct"
    if value<=1:
        return "gt50_to_100pct"
    return "gt100pct"


def accounting(row,raw):
    a=row["admission"]
    state={"schema_version":"1.0.0","day":row["day"],"book":row["book"],"spread":row["spread"],
           "pricing":row["pricing"],"status":row["admission_status"],"policy":row["policy"],
           "entry":a["entry"] if a else None,"candidate_id":a["candidate_id"] if a else None,
           "resolved":row["resolved"],"unresolved_reason":row["unresolved_reason"],
           "known_daily_pnl":row["daily_pnl"],"floor":row["floor"],"ceiling":row["ceiling"],
           "exit_reason":None,"gross":None,"net":None,"marks_status":None,
           "stop_overshoot":None,"net_over_credit":None,"net_over_risk":None}
    if not a:
        if row["daily_pnl"]!=0:
            raise ValueError("known no-admission did not have zero daily payoff")
        return state
    deal=SPREAD[row["spread"]]
    expected=strikes(a["spot"],"PUT",deal["distance"],deal["width"],CONFIG["strike_step"])
    if (a["short"],a["long"])!=expected or a["width"]!=deal["width"]:
        raise ValueError("archived Put rounding or strike identity changed")
    policy=row["pricing"]
    width=a["width"]*MULT
    c=a["entry_credit_points"]*MULT
    max_risk=width-c
    fee=SCENARIO[policy]["round_trip_cost"]
    mark=raw["marks"].get(a["entry"])
    if mark is not None:
        exact(adjusted(mark,a["width"],policy,True),a["entry_credit_points"],"raw/adjusted entry credit")
    state.update({"credit_dollars":c,"width_dollars":width,"max_contractual_loss":max_risk,
                  "short":a["short"],"long":a["long"],"spot":a["spot"],"multiplier":MULT,
                  "actual_short_distance":a["spot"]-a["short"],"actual_long_distance":a["spot"]-a["long"],
                  "credit_over_width":c/width,"credit_over_risk":c/max_risk,
                  "credit_points_per_short_distance":a["entry_credit_points"]/(a["spot"]-a["short"]),
                  "target_reference":.70*c,"stop_reference":c,"stop_debit_points":2*a["entry_credit_points"],
                  "target_debit_points":.30*a["entry_credit_points"],"fee_convention":fee,
                  "raw_credit_points":mark,"marks_status":raw["status"]})
    if not row["resolved"]:
        if row["daily_pnl"] is not None:
            raise ValueError("unresolved admission cannot carry a numerical payoff")
        return state
    event=row["outcome"]
    if event["multiplier"]!=MULT:
        raise ValueError("archived multiplier changed")
    debit=event["debit_points"]*MULT
    gross=event["gross_pnl_dollars"]
    net=event["net_pnl_dollars"]
    exact(c-debit,gross,"gross adjusted credit less debit")
    exact(gross-fee,net,"net explicit fees")
    exact(net,row["daily_pnl"],"frozen daily trade P&L")
    exit_reason=event["reason"]
    raw_exit=raw["marks"].get(event["exit_second"])
    if raw_exit is not None:
        exact(adjusted(raw_exit,a["width"],policy,False),event["debit_points"],"raw/adjusted resolved exit")
    overshoot=None
    target=None
    if exit_reason=="stop_loss":
        if not debit>2*c:
            raise ValueError("Policy D strict stop threshold is not met")
        overshoot=-gross-c
    if exit_reason=="profit_target":
        target=gross-.70*c
        if target<-TOL:
            raise ValueError("Policy D target payoff falls below the gross reference")
    raw_gross=factor=slippage=None
    if None not in (mark,raw_exit):
        x=SCENARIO[policy]
        pre=(bounded(mark*x["entry_factor"],a["width"])-bounded(raw_exit*x["exit_factor"],a["width"]))*MULT
        raw_gross=(mark-raw_exit)*MULT
        factor=pre-raw_gross
        slippage=gross-pre
        exact(fsum((raw_gross,factor,slippage,-fee)),net,"raw mark to net reconciliation")
    state.update({"exit_at":event["exit_second"],"exit_reason":exit_reason,"hold_minutes":event["hold_minutes"],
                  "raw_debit_points":raw_exit,"adjusted_debit_dollars":debit,"gross":gross,"net":net,"fee":fee,
                  "gross_residual":gross-(c-debit),"net_residual":net-(gross-fee),"original_mark_gross":raw_gross,
                  "joint_price_factor_component":factor,"embedded_slippage_component":slippage,
                  "target_deviation":target,"stop_overshoot":overshoot,
                  "stop_overshoot_credit":overshoot/c if overshoot is not None else None,
                  "stop_overshoot_width":overshoot/width if overshoot is not None else None,
                  "stop_band":overshoot_band(overshoot/c) if overshoot is not None else None,
                  "net_over_credit":net/c,"net_over_risk":net/max_risk,"mae":event["mae_dollars"],
                  "mfe":event["mfe_dollars"],"time_mae":event["minutes_to_mae"],"time_mfe":event["minutes_to_mfe"],
                  "largest_option_gap_minutes":event["largest_pricing_gap_minutes"],
                  "realized_strike_penetration":event.get("strike",{}).get("bar")})
    return state


def outcome_accounting(rows):
    resolved=[r for r in rows if r["resolved"]]
    n=len(resolved)
    net=fsum(r["net"] for r in resolved)
    wins=[r["net"] for r in resolved if r["net"]>0]
    losses=[-r["net"] for r in resolved if r["net"]<0]
    zeros=n-len(wins)-len(losses)
    pw=len(wins)/n if n else None
    pl=len(losses)/n if n else None
    aw=mean(wins) if wins else None
    al=mean(losses) if losses else None
    expectation=((pw or 0)*(aw or 0)-(pl or 0)*(al or 0)) if n else None
    if n:
        exact(expectation,net/n,"unconditional empirical expectancy")
    win_ratio=aw/al if aw is not None and al is not None else None
    details={}
    for goal in (0,10):
        if win_ratio is None or not pw or not pl:
            details[str(goal)]=None
            continue
        win_freq=(goal+(pw+pl)*al)/(aw+al)
        target_win=(goal+pl*al)/pw
        target_loss=(pw*aw-goal)/pl
        details[str(goal)]={"expectancy_gap":goal-expectation,"total_gap":(goal-expectation)*n,
                            "required_win_frequency":win_freq,"win_frequency_change":win_freq-pw,
                            "required_mean_win":target_win,"mean_win_change":target_win-aw,
                            "required_mean_loss":target_loss,"mean_loss_reduction":al-target_loss}
    return {"scheduled":len(rows),"admitted":sum(r["entry"] is not None for r in rows),"resolved":n,
            "unresolved":sum(r["entry"] is not None and not r["resolved"] for r in rows),
            "wins":len(wins),"losses":len(losses),"zeros":zeros,"win_rate":pw,"loss_rate":pl,"mean_win":aw,
            "mean_absolute_loss":al,"win_distribution":dist(wins),"absolute_loss_distribution":dist(losses),
            "sum_wins":fsum(wins),"sum_losses_negative":-fsum(losses),
            "profit_factor":fsum(wins)/fsum(losses) if losses else "+inf" if wins else None,
            "win_to_loss_ratio":win_ratio,"known_net":net,"resolved_expectancy":expectation,
            "empirical_breakeven_win_rate":details["0"]["required_win_frequency"] if details["0"] else None,
            "break_even_requirements":details,"simple_fee_free_breakeven":1/1.7}


def asymmetry(alt,ref):
    a,b=map(outcome_accounting,(alt,ref))
    terms={}
    for sense,sign,prob,magnitude in (("win",1,"win_rate","mean_win"),("loss",-1,"loss_rate","mean_absolute_loss")):
        if None in (a[prob],b[prob],a[magnitude],b[magnitude]):
            return None
        terms[sense+"_frequency"]=sign*(a[prob]-b[prob])*(a[magnitude]+b[magnitude])/2
        terms[sense+"_magnitude"]=sign*(a[magnitude]-b[magnitude])*(a[prob]+b[prob])/2
    observed=a["resolved_expectancy"]-b["resolved_expectancy"]
    exact(fsum(terms.values()),observed,"symmetric win/loss expectancy decomposition")
    return {"alternate_n":a["resolved"],"reference_n":b["resolved"],"difference":observed,**terms}


def payoff_bridge(rows):
    rr=[r for r in rows if r["resolved"]]
    reason=defaultdict(list)
    for r in rr:
        reason[r["exit_reason"]].append(r)
    targets=reason["profit_target"]
    stops=reason["stop_loss"]
    other=[r for r in rr if r["exit_reason"] not in ("profit_target","stop_loss")]
    known=fsum(r["net"] for r in rr)
    terms={"target_reference_gross":fsum(r["target_reference"] for r in targets),
           "target_payoff_deviation":fsum(r["target_deviation"] for r in targets),
           "stop_reference_gross":-fsum(r["stop_reference"] for r in stops),
           "stop_overshoot_negative":-fsum(r["stop_overshoot"] for r in stops),
           "deadline_gross":fsum(r["gross"] for r in other if r["exit_reason"]=="deadline_liquidation"),
           "other_gross":fsum(r["gross"] for r in other if r["exit_reason"]!="deadline_liquidation"),
           "explicit_fees_negative":-fsum(r["fee"] for r in rr)}
    delta=known-fsum(terms.values())
    exact(delta,0,"exclusive exit-reason accounting bridge")
    known_mark=[r for r in rr if r["original_mark_gross"] is not None]
    return {"known_net":known,"resolved":len(rr),"components":terms,"residual":delta,
            "mechanical_accounting_sensitivity":known-terms["stop_overshoot_negative"],
            "mark_accounting":{"resolved_supported":len(known_mark),"original_mark_gross":fsum(r["original_mark_gross"] for r in known_mark),
                               "joint_price_factor":fsum(r["joint_price_factor_component"] for r in known_mark),
                               "embedded_slippage":fsum(r["embedded_slippage_component"] for r in known_mark),
                               "explicit_fees":fsum(r["fee"] for r in known_mark)},
            "overshoot":dist([r["stop_overshoot"] for r in stops]),
            "overshoot_credit_fraction":dist([r["stop_overshoot_credit"] for r in stops]),
            "overshoot_width_fraction":dist([r["stop_overshoot_width"] for r in stops]),
            "overshoot_bands":dict(Counter(r["stop_band"] for r in stops)),
            "top_overshoots":[[r["day"],r["stop_overshoot"]] for r in
                               sorted(stops,key=lambda r:(-r["stop_overshoot"],r["day"]))[:10]],
            "reason":{k:{"count":len(v),"net":fsum(r["net"] for r in v),"gross":fsum(r["gross"] for r in v),
                         "fees":fsum(r["fee"] for r in v),"wins":sum(r["net"]>0 for r in v),
                         "losses":sum(r["net"]<0 for r in v),"zero":sum(r["net"]==0 for r in v),
                         "payoff":dist([r["net"] for r in v]),"credit":dist([r["credit_dollars"] for r in v]),
                         "hold":dist([r["hold_minutes"] for r in v]),"mae":dist([r["mae"] for r in v]),
                         "mfe":dist([r["mfe"] for r in v]),"strike_crossings":sum(r["realized_strike_penetration"] is True for r in v),
                         "strike_support":sum(r["realized_strike_penetration"] is not None for r in v)}
                      for k,v in reason.items() if v}}


def period_groups(rows):
    grouped={"all":rows}
    for period in dict.fromkeys(chronology(r["day"]) for r in rows):
        grouped[period]=[r for r in rows if chronology(r["day"])==period]
    for month in dict.fromkeys(r["day"][:7] for r in rows):
        grouped[month]=[r for r in rows if r["day"].startswith(month)]
    return grouped


def accounting_tables(groups,prior):
    result={}
    for key,rows in groups.items():
        all_support=outcome_accounting(rows)
        old=prior[key]
        exact(all_support["known_net"],old["known_net"],"MR017 known aggregate P&L")
        if all_support["admitted"]!=old["admissions"] or any(
                all_support[k]!=old[k] for k in ("scheduled","resolved","unresolved","wins","losses")):
            raise ValueError("MR017 aggregate population changed")
        actual_cap=[r["max_contractual_loss"] for r in rows if r["entry"] is not None]
        result[key]={"MR017_drawdown_over_largest_trade_risk":old["known_drawdown"]/max(actual_cap) if actual_cap else None,
                     "periods":{p:{"payoff":outcome_accounting(v),"bridge":payoff_bridge(v)} for p,v in period_groups(rows).items()}}
    return result
