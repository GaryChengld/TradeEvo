"""MR018 completed-bar SPX path and archived option mark diagnostics."""

from collections import Counter, defaultdict
from math import fsum

from displacement_market import dist
from market_context.features import aligned_row
from mechanism_accounting import SCENARIO, adjusted, exact
from morning.replay import liquidation_time
from phase1.data import BAR, clock

FIXED=(5,10,15,30,60,90,120)
AFTER=(15,30,60)
DISTANCES=(5,10,15,20,30)


def calendar(grid):
    return {r["at"]:t for t,r in grid.items()}


def available(grid,at):
    t=at//BAR*BAR
    if t in grid and grid[t]["at"]==at:
        return grid[t]
    return None


def path(grid,start,end,reference,short,long):
    """Anchored path after start. Missing any intervening nominal slot invalidates the slice."""
    first=available(grid,start)
    last=available(grid,end) if end is not None else None
    if not first or not last or start>=end or not first["candle"]:
        return None
    future=[grid.get(t) for t in range(start//BAR*BAR+BAR,end//BAR*BAR+BAR,BAR)]
    if not future or any(not r or not r["candle"] for r in future):
        return None
    with_bar=[(r["at"],r["candle"]) for r in future]
    high=max(with_bar,key=lambda p:p[1]["high"])
    low=min(with_bar,key=lambda p:p[1]["low"])
    gains=max(0,high[1]["high"]-reference)
    losses=max(0,reference-low[1]["low"])
    first_true=lambda cond:next((at for at,c in with_bar if cond(c)),None)
    close=with_bar[-1][1]["spx"]
    return {"start":start,"end":end,"duration_minutes":(end-start)/60,"bars":len(with_bar),
            "entry_reference_spx":reference,"terminal_spx":close,"terminal_return_points":close-reference,
            "terminal_return_bp":(close-reference)/reference*10000,"high":high[1]["high"],"low":low[1]["low"],
            "adverse_points":losses,"favorable_points":gains,"adverse_bp":losses/reference*10000,
            "favorable_bp":gains/reference*10000,"range_points":high[1]["high"]-low[1]["low"],
            "range_bp":(high[1]["high"]-low[1]["low"])/reference*10000,
            "first_adverse_at":first_true(lambda c:c["low"]<reference),
            "first_favorable_at":first_true(lambda c:c["high"]>reference),
            "peak_adverse_at":low[0] if losses>0 else None,"peak_favorable_at":high[0] if gains>0 else None,
            "short_touch_at":first_true(lambda c:c["low"]<=short),
            "short_cross_at":first_true(lambda c:c["low"]<short),
            "long_touch_at":first_true(lambda c:c["low"]<=long),
            "long_cross_at":first_true(lambda c:c["low"]<long),
            "short_clearance_points":low[1]["low"]-short,"long_clearance_points":low[1]["low"]-long,
            "short_penetration_depth":max(0,short-low[1]["low"]),
            "strict_exceedance":{str(d):losses>d for d in DISTANCES}}


def end_mark(grid,entry,minutes):
    target=entry//BAR*BAR+minutes*60
    row=grid.get(target)
    return row["at"] if row else None


def vix(grid,t):
    return aligned_row(grid,t//BAR*BAR,t).get("vix")


def taxonomy(future):
    a,b,c=(future.get(str(n)) for n in (15,30,60))
    if None in (a,b,c):
        return "P08_unsupported"
    if c["adverse_points"]>=10 and c["favorable_points"]>=10:
        return "P06_wide_two_sided"
    if a["adverse_points"]>=10 and a["terminal_return_points"]<=-5:
        return "P01_immediate_adverse"
    if a["favorable_points"]>=5 and c["adverse_points"]>=10 and c["terminal_return_points"]<0:
        return "P02_favorable_then_adverse"
    if a["adverse_points"]<5 and c["adverse_points"]>=10:
        return "P03_later_expansion"
    if b["adverse_points"]>=10 and c["terminal_return_points"]>=0:
        return "P04_adverse_then_recovery"
    if c["adverse_points"]<10 and c["favorable_points"]<10:
        return "P05_limited"
    return "P07_mixed"


def holding_band(value):
    return next((str(n) for n in (5,10,15,30,60,120) if value<=n),"gt120")


def post_stop(grid,a,exit_at,proxy,option_path,width,pricing):
    row=available(grid,exit_at)
    if not row or not row["candle"]:
        return {"status":"unobserved_stop_spx"}
    stop_spot=row["candle"]["spx"]
    paths={str(n):path(grid,exit_at,end_mark(grid,exit_at,n),stop_spot,a["short"],a["long"]) for n in AFTER}
    paths["deadline"]=path(grid,exit_at,proxy,stop_spot,a["short"],a["long"])
    for v in paths.values():
        if v is None:
            continue
        post=[r for t,r in sorted(grid.items()) if exit_at<r["at"]<=v["end"] and r["candle"]]
        v.update({"close_above_short":next((r["at"] for r in post if r["candle"]["spx"]>a["short"]),None),
                  "close_at_or_above_original_entry":next((r["at"] for r in post if r["candle"]["spx"]>=a["spot"]),None),
                  "option_mark_at_end":adjusted(option_path[v["end"]],width,pricing,False)
                  if v["end"] in option_path else None})
    primary=paths["30"]
    if primary:
        recovery=primary["favorable_points"]>=10
        continued=primary["adverse_points"]>=10
        kind="both" if recovery and continued else "recovery_only" if recovery else "continuation_only" if continued else "neither"
    else:
        kind="unsupported"
    return {"status":"observed","stop_spx":stop_spot,"thirty_minute_response":kind,"paths":paths}


def formation(grid,a,summary,raw,hold,proxy):
    end=summary["exit_at"]
    at=a["entry"]
    p=summary["pricing"]
    width=a["width"]
    stop=summary["stop_debit_points"]
    trail=sorted((t,v) for t,v in raw.items() if at<=t<=end)
    debits=[(t,adjusted(v,width,p,False)) for t,v in trail]
    prev=next(((t,v) for t,v in reversed(debits) if t<end),None)
    onset=next((t for t,v in debits if t>at and v>a["entry_credit_points"]),None)
    trigger=next((t for t,v in debits if t>at and v>stop),None)
    orig=available(grid,end)
    if end in raw and trigger!=end:
        raise ValueError("original-clock archived path has a stop before the resolved Policy D stop")
    out={"first_observed_gross_loss":onset,"first_observed_threshold_close":trigger,"archived_stop_at":end,
         "raw_event_mark_supported":end in raw,"current_vix":vix(grid,end),
         "vix_change_since_entry":change(vix(grid,end),vix(grid,at)),
         "remaining_proxy_minutes":(proxy-end)/60 if proxy is not None else None,
         "actual_spx_at_stop":orig["candle"]["spx"] if orig and orig["candle"] else None,
         "own_holding_path":hold,
         "strike_order":("no_supported_holding_path" if not hold else "no_cross_by_stop" if not hold["short_cross_at"] else
                         "crossed_on_prior_bar" if hold["short_cross_at"]<end else "same_bar_order_unknown"),
         "pre_stop_option_mark_supported":prev is not None and end in raw}
    if not out["pre_stop_option_mark_supported"]:
        return out
    prior,d=prev
    dt=(end-prior)/60
    earlier=available(grid,prior)
    base=earlier["candle"]["spx"] if earlier and earlier["candle"] else None
    price=out["actual_spx_at_stop"]
    move=change(price,base)
    after=path(grid,prior,end,base,a["short"],a["long"]) if base is not None else None
    debit=summary["adjusted_debit_dollars"]/100
    jump=debit-d
    c=a["entry_credit_points"]
    out.update({"prior_at":prior,"elapsed_minutes":dt,"missing_intervening_option_slots":
                (end//BAR*BAR-prior//BAR*BAR)//BAR-1,"prior_close_debit_points":d,
                "trigger_debit_points":debit,"debit_change_points":jump,"prior_stop_buffer_points":stop-d,
                "spx_move_points":move,"observed_intervening_range_points":after["range_points"] if after else None,
                "vix_change_last_interval":change(vix(grid,end),vix(grid,prior)),
                "short_distance_at_stop":price-a["short"] if price is not None else None,
                "flags":{"large_last_interval_decline":move is not None and move<=-10,
                         "large_debit_small_endpoint":move is not None and abs(move)<5 and jump>=.25*c,
                         "option_gap":dt>5,"gradual":after is not None and dt<=5 and jump<.25*c and summary["hold_minutes"]>15}})
    return out


def change(a,b):
    return a-b if None not in (a,b) else None


def market_diagnosis(row,account,grid,raw,close,forward):
    a=row["admission"]
    if not a:
        return {"paths":{},"holding":None,"taxonomy":None}
    at=a["entry"]
    proxies=[r["at"] for _,r in sorted(grid.items()) if r["at"]<=liquidation_time(min(close,clock("15:00")),10) and r["candle"]]
    proxy=proxies[-1] if proxies else None
    future={str(n):path(grid,at,end_mark(grid,at,n),a["spot"],a["short"],a["long"]) for n in FIXED}
    future["deadline"]=path(grid,at,proxy,a["spot"],a["short"],a["long"])
    for h,old in forward.items():
        if not future[h]:
            raise ValueError("an authenticated MR016 supported path cannot be reconstructed")
        for metric in ("adverse_bp","favorable_bp","range_points"):
            exact(future[h][metric],old[metric],"MR016 path parity")
        if future[h]["end"]!=old["end_at"]:
            raise ValueError("MR016 endpoint changed")
    outcome=row["outcome"]
    end=outcome["exit_second"] if outcome else None
    holding=path(grid,at,end,a["spot"],a["short"],a["long"]) if end else None
    stop=account["exit_reason"]=="stop_loss"
    actual_time=outcome["hold_minutes"] if outcome else None
    prefix=[v for t,v in sorted(raw.items()) if at<=t and (proxy is None or t<=proxy)]
    return {"paths":future,"holding":holding,"taxonomy":taxonomy(future),"stop_formation":
            formation(grid,a,account,raw,holding,proxy) if stop else None,
            "post_stop":post_stop(grid,a,end,proxy,raw,a["width"],row["pricing"]) if stop else None,
            "holding_band":holding_band(actual_time) if actual_time is not None else None,
            "at_risk":{str(w): None if end is None else at<w<=end for w in map(clock,("12:00","13:00","14:00"))},
            "fixed_outlasts_exit":{h: v["end"]>end if v and end else None for h,v in future.items()},
            "option_points_in_archive_to_proxy":len(prefix),"available_deadline_proxy":proxy,
            "observed_position_mae_minutes":(holding["peak_adverse_at"]-at)/60 if holding and holding["peak_adverse_at"] else
            0 if holding else None}


def market_summary(trades):
    admitted=[r for r in trades if r["entry"] is not None]
    stops=[r for r in admitted if r["exit_reason"]=="stop_loss"]
    resolved=[r for r in admitted if r["resolved"]]
    sets=defaultdict(list)
    for r in admitted:
        risk=r["market"]
        sets["all"].append(r)
        sets[risk["taxonomy"]].append(r)
        if r["resolved"]:
            sets["resolved"].append(r)
            sets[r["exit_reason"]].append(r)
            sets["winner" if r["net"]>0 else "loser" if r["net"]<0 else "zero"].append(r)
    def path_distribution(paths):
        okay=[p for p in paths if p]
        return {"supported":len(okay),"adverse_points":dist([p["adverse_points"] for p in okay]),
                "adverse_bp":dist([p["adverse_bp"] for p in okay]),"favorable_points":dist([p["favorable_points"] for p in okay]),
                "favorable_bp":dist([p["favorable_bp"] for p in okay]),"terminal_bp":dist([p["terminal_return_bp"] for p in okay]),
                "range":dist([p["range_points"] for p in okay]),"duration":dist([p["duration_minutes"] for p in okay]),
                "touches":sum(p["short_touch_at"] is not None for p in okay),
                "crosses":sum(p["short_cross_at"] is not None for p in okay),
                "strict_exceedance_counts":{str(n):sum(p["strict_exceedance"][str(n)] for p in okay) for n in DISTANCES}}
    hold_bands={}
    for bound in ("5","10","15","30","60","120","gt120"):
        subset=[r for r in resolved if r["market"]["holding_band"]==bound]
        losses=[r for r in subset if r["net"]<0]
        hold_bands[bound]={"resolved":len(subset),"stops":sum(r["exit_reason"]=="stop_loss" for r in subset),
                           "known_losses":fsum(r["net"] for r in losses),"known_net":fsum(r["net"] for r in subset)}
    formation_rows=[r["market"]["stop_formation"] for r in stops]
    recoveries=[r["market"]["post_stop"] for r in stops]
    return {"admitted":len(admitted),"resolved":len(resolved),"known_stop_events":len(stops),
            "cumulative_stop_times":{str(n):{"count":sum(r["hold_minutes"]<=n for r in stops),
                                            "known_net":fsum(r["net"] for r in stops if r["hold_minutes"]<=n)}
                                     for n in FIXED},"holding_bands":hold_bands,
            "stop_formation":{"pre_stop_mark_support":sum(r["pre_stop_option_mark_supported"] for r in formation_rows),
                "earliest_threshold_mark_support":sum(r["first_observed_threshold_close"] is not None for r in formation_rows),
                "debit_change_points":dist([r.get("debit_change_points") for r in formation_rows]),
                "prior_stop_buffer_points":dist([r.get("prior_stop_buffer_points") for r in formation_rows]),
                "spx_move_points":dist([r.get("spx_move_points") for r in formation_rows]),
                "vix_change":dist([r.get("vix_change_last_interval") for r in formation_rows]),
                "strike_order":dict(Counter(r["strike_order"] for r in formation_rows)),
                "flags":dict(Counter(k for r in formation_rows for k,v in r.get("flags",{}).items() if v))},
            "post_stop":{"classified":dict(Counter(r.get("thirty_minute_response","unobserved") for r in recoveries)),
                         "paths":{h:path_distribution([r.get("paths",{}).get(h) for r in recoveries])
                                  for h in (*map(str,AFTER),"deadline")},
                         "recovery_counts":{h:{"supported":len(okay),"close_above_short":sum(r["close_above_short"] is not None for r in okay),
                                               "close_at_or_above_entry":sum(r["close_at_or_above_original_entry"] is not None for r in okay),
                                               "later_original_option_marks":sum(r["option_mark_at_end"] is not None for r in okay)}
                                            for h in (*map(str,AFTER),"deadline") for okay in [[r["paths"][h] for r in recoveries
                                                                                             if r.get("paths",{}).get(h)]]}},
            "cohorts":{k:{"dates":len({r["day"] for r in v}),"known_net":fsum(r["net"] for r in v if r["net"] is not None),
                          "stops":sum(r["exit_reason"]=="stop_loss" for r in v),
                          "targets":sum(r["exit_reason"]=="profit_target" for r in v),
                          "stop_rate":sum(r["exit_reason"]=="stop_loss" for r in v)/sum(r["resolved"] for r in v)
                          if any(r["resolved"] for r in v) else None,
                          "overshoot":dist([r["stop_overshoot"] for r in v]),
                          "hold":dist([r.get("hold_minutes") for r in v]),
                          "modeled_time_mae":dist([r.get("time_mae") for r in v]),
                          "observed_time_mae":dist([r["market"]["observed_position_mae_minutes"] for r in v]),
                          "tail_loss":dist([r["net"] for r in v if r["net"] is not None and r["net"]<0]),
                          "survivors":{str(w):sum(r["market"]["at_risk"][str(w)] is True for r in v)
                                       for w in map(clock,("12:00","13:00","14:00"))},
                          "holding":path_distribution([r["market"]["holding"] for r in v]),
                          "fixed":{h:path_distribution([r["market"]["paths"].get(h) for r in v])|
                                     {"extends_beyond_exit":sum(r["market"]["fixed_outlasts_exit"].get(h) is True for r in v)}
                                     for h in (*map(str,FIXED),"deadline")}} for k,v in sets.items()}}
