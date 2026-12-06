"""MR018 opportunity formation and frozen shared-date timing diagnostics."""

from collections import Counter, defaultdict
from math import fsum
from statistics import mean

from chronological_capture import grouping
from chronological_entries import range_bucket
from chronological_source import POLICY
from displacement_market import dist
from mechanism_accounting import exact
from mechanism_pairs import paired_effect
from mechanism_paths import available, change, end_mark, path
from phase1.data import BAR, clock
from signal_experiments.engine import is_executable


def catalog(data):
    return grouping(data["windows"],data["profiles"],data["labels"])


def raw_direction(mark):
    return None if mark is None else "positive" if mark>0 else "negative" if mark<0 else "zero"


def context(f,grid=None):
    ctx=f["context"]
    vol=f["participation"]
    rsi=f["momentum"]["6"]["PUT"]
    span=f["directions"]["PUT"]
    gamma=ctx["gamma"]
    indicators=ctx["indicators"]
    return {"spot":f["spot"],"adverse_displacement":span["displacement_30"],
            "native_return_30_bp":f["spx"]["30"]["bp"] if f["spx"]["30"] else None,
            "velocity_bp_min":span["recent_velocity"],"velocity_change_bp_min":span["velocity_delta"],
            "efficiency":span["efficiency"],"pullback_points":span["extension"]["pullback_points"] if span["extension"] else None,
            "observed_session_low":span["extension"]["session_extreme"] if span["extension"] else None,
            "observed_session_high":f["directions"]["CALL"]["extension"]["session_extreme"]
            if f["directions"]["CALL"]["extension"] else None,
            "range_15_bp":f["range_15m_bp"],"vwap_distance_bp":ctx["vwap_distance_bp"],
            "relative_volume":vol["relative"],"relative_volume_change":vol["trends"]["relative"]["change"]
            if vol["trends"]["relative"] else None,
            "rsi6":f["momentum"]["6"]["value"],"rsi6_weakening":rsi["weakening_15m"],
            "vix":indicators["vix"]["level"],"vix_band":indicators["vix"]["review_band"],
            "vix_change":indicators["vix"]["change_15m"],"add":indicators["add"]["level"],
            "add_change":indicators["add"]["change_15m"],"tick":indicators["tick"]["level"],
            "opening_range":"complete" if ctx["opening"] else "incomplete","or_state":ctx["or_state"],
            "gamma":gamma["state"],"session_direction":change(f["spot"],next((r["candle"]["open"] for _,r in
                sorted(grid.items()) if r["at"]<=f["entry"] and r["candle"]),None)) if grid else None}


def shared_interval(grid,early,late,initial,subsequent):
    endpoint=end_mark(grid,early,30)
    if not endpoint or late>=endpoint:
        return None
    late_close=available(grid,late)
    if not late_close or not late_close["candle"]:
        return None
    p=path(grid,late,endpoint,subsequent["spot"],subsequent["short"],subsequent["long"])
    if not p:
        return None
    low=min(late_close["candle"]["spx"],p["low"])
    a,b=(max(0,r["spot"]-low)/r["spot"]*10000 for r in (initial,subsequent))
    return {"duration":p["duration_minutes"],"later":b,"initial":a,"later_minus_initial":b-a,
            "interval_start":late,"interval_end":endpoint}


def origin_age(data,day,t):
    row=data["signals"][day,t]
    aid=row["episode"]
    if aid is None:
        return None
    origin=next(r for _,r in data["signals_by_day"][day] if r["episode"]==aid and r["origin"])
    return (t-origin["entry"])/60


def missed_relationship(data,rows,by_window):
    detailed=[]
    verdict={}
    chosen=[r for r in data["missed"] if r["spread"]=="d10w10" and r["pricing"]=="baseline"]
    for r in chosen:
        day=r["day"]
        w=by_window[r["window_id"],]
        a=rows[day]
        view=data["books"][day,"E01","d10w10","baseline"]
        points=[]
        for identity in w["members"]:
            cell=data["labels"][identity,]
            t=cell["entry"]
            sig=data["signals"][day,t]
            episode=sig["episode"]
            origin=next((s for _,s in data["signals_by_day"][day] if s["episode"]==episode and s["origin"]),None) if episode else None
            quote=data["quotes"][day,origin["entry"],"PUT","d10w10"] if origin else None
            points.append({"entry":t,"id":identity,"adverse_displacement_bp":sig["displacement_30_bp"],
                           "feature_known":sig["qualified"] is not None,"qualifying":sig["qualified"],
                           "origin":sig["origin"],"episode":episode,"age":origin_age(data,day,t),
                           "origin_at":origin["entry"] if origin else None,
                           "origin_quote_available":is_executable(quote,"0","baseline") if quote else None})
        cap="no_prior_admitted_entry"
        if view["admission"] and a["entry"]<r["end"]:
            cap=("already_closed_before_window" if a["resolved"] and a["exit_at"]<r["start"] else
                 "position_overlaps_window" if a["resolved"] else "unresolved_position")
        detailed.append(r|{"members":points,"earlier_position":cap,"earlier_net":a["net"],"earlier_reason":a["exit_reason"]})
    for reason in sorted({r["primary_reason"] for r in detailed}):
        rs=[r for r in detailed if r["primary_reason"]==reason]
        verdict[reason]={"windows":len(rs),"dates":len({r["day"] for r in rs}),
                         "displacement_bp":dist([m["adverse_displacement_bp"] for r in rs for m in r["members"]]),
                         "episode_age":dist([m["age"] for r in rs for m in r["members"]]),
                         "known_origin_quote":sum(m["origin_quote_available"] is not None for r in rs for m in r["members"]),
                         "available_origin_quote":sum(m["origin_quote_available"] is True for r in rs for m in r["members"]),
                         "earlier_position":dict(Counter(r["earlier_position"] for r in rs)),
                         "overlapping_reasons":dict(Counter(k for r in rs for k,v in r["flags"].items() if v))}
    if Counter({k:v["windows"] for k,v in verdict.items()})!=Counter(M01=12,M02=115,M03=41,M05=39):
        raise ValueError("MR017 missed-window exclusive causes differ")
    return detailed,verdict


def misplaced(data,rows,wins,blocks):
    output=[]
    selections=[]
    for day,a in rows.items():
        book=data["books"][day,"E01","d10w10","baseline"]
        if not book["admission"]:
            continue
        earlier=a["entry"]
        grid=data["spx"][day]
        ca=context(data["features"][day,earlier],grid)
        relationship=book["capture"]["relationship"]
        selections.append({"day":day,"entry":earlier,"relationship":relationship,"context":ca,"net":a["net"],
                           "had_later_window":book["capture"].get("daily_cap_prevents_later_window",False)})
        if not book["capture"].get("daily_cap_prevents_later_window"):
            continue
        w=min((w for w in wins[day,"d10w10"] if w["start"]>earlier),key=lambda w:(w["start"],w["window_id"]))
        late=w["start"]
        cell=data["labels"][w["members"][0],]
        if cell["entry"]!=late:
            raise ValueError("not the original first later-window mark")
        q=data["quotes"][day,late,"PUT","d10w10"]
        early_signal=data["signals"][day,earlier]
        late_signal=data["signals"][day,late]
        first=next((data["signals"][day,data["labels"][i,]["entry"]] for i in w["members"]
                    if data["signals"][day,data["labels"][i,]["entry"]]["qualified"] is True),None)
        ep=("unknown_history" if late_signal["qualified"] is None else "nonqualifying" if not late_signal["qualified"]
            else "same_episode" if late_signal["episode"]==early_signal["episode"] else "new_episode")
        first_ep=("same_episode" if first and first["episode"]==early_signal["episode"] else
                  "new_episode" if first else "no_qualifying_mark")
        cb=context(data["features"][day,late],grid)
        path_early=data["forward"][day,earlier,"PUT"]["paths"]
        path_late=data["forward"][day,late,"PUT"]["paths"]
        resolved=cell["outcomes"]["baseline"]["pnl"]
        mid=[m for t,m in data["signals_by_day"][day] if earlier<t<=late]
        exit_status=("already_closed_before_window" if a["resolved"] and a["exit_at"]<late else
                     "overlaps_window" if a["resolved"] else "earlier_trade_unresolved")
        comp=shared_interval(grid,earlier,late,a,q) if q["spot"] is not None else None
        raw_spx=change(cb["spot"],ca["spot"])
        output.append({"day":day,"earlier":earlier,"later":late,"earlier_candidate":a["candidate_id"],
                       "later_candidate":cell["candidate_id"],"window":w["window_id"],"relationship":relationship,
                       "original_episode":early_signal["episode"],"window_start_episode":late_signal["episode"],
                       "first_qualifying":first["entry"] if first else None,"first_qualifying_relationship":first_ep,
                       "evolution_at_window_start":ep,"intervening_no_history":sum(r["qualified"] is None for r in mid),
                       "intervening_origins":sum(r["origin"] for r in mid),"same_episode_active_age":origin_age(data,day,late),
                       "earlier_position":exit_status,"entry_clock_delta_minutes":(late-earlier)/60,
                       "entry_spot_delta":raw_spx,"spx_return_bp":raw_spx/ca["spot"]*10000 if raw_spx is not None else None,
                       "short_delta":change(q["short"],a["short"]),"distance_delta":change(q["spot"]-q["short"],a["actual_short_distance"])
                       if None not in (q["spot"],q["short"]) else None,
                       "credit_delta_dollars":change(q["clocks"]["0"]["baseline"]["credit_points"]*100,a["credit_dollars"])
                       if q["clocks"]["0"]["baseline"]["credit_points"] is not None else None,
                       "later_quote_available":is_executable(q,"0","baseline"),"remaining_minutes_delta":(earlier-late)/60,
                       "fixed_30_adverse_delta":change(path_late.get("30",{}).get("adverse_bp"),path_early.get("30",{}).get("adverse_bp")),
                       "deadline_adverse_delta":change(path_late.get("deadline",{}).get("adverse_bp"),
                                                       path_early.get("deadline",{}).get("adverse_bp")),
                       "shared_interval":comp,"earlier_net":a["net"],"later_net":resolved,"hindsight_pnl_delta":change(resolved,a["net"]),
                       "earlier_context":ca,"later_context":cb,
                       "context_delta":{k:change(cb[k],ca[k]) for k in ("adverse_displacement","native_return_30_bp",
                         "velocity_bp_min","velocity_change_bp_min","efficiency","range_15_bp","vwap_distance_bp",
                         "vix","vix_change","add","add_change","rsi6","rsi6_weakening","relative_volume",
                         "relative_volume_change","observed_session_low","observed_session_high","pullback_points")}})
    if len(output)!=34 or Counter(r["relationship"] for r in output)!=Counter(before_first=30,between=4):
        raise ValueError("MR017 misplaced admission identities differ")
    matches=[]
    comparator=[r for r in selections if r["relationship"]=="inside"]
    if len(comparator)!=61:
        raise ValueError("MR017 captured favorable admissions differ")
    for r in selections:
        if not r["had_later_window"]:
            continue
        ctx=r["context"]
        if None in (ctx["range_15_bp"],ctx["vix"]):
            continue
        supported=[]
        for c in comparator:
            peer=c["context"]
            if c["day"]==r["day"] or r["entry"]//900!=c["entry"]//900 or None in (peer["range_15_bp"],peer["vix"]):
                continue
            dx,dy=abs(ctx["range_15_bp"]-peer["range_15_bp"]),abs(ctx["vix"]-peer["vix"])
            if dx<=5 and dy<=2:
                supported.append((dx/5+dy/2,c["day"],c["entry"],c))
        if supported:
            _,_,_,p=min(supported,key=lambda x:x[:3])
            matches.append({"misplaced_day":r["day"],"captured_day":p["day"],"misplaced_at":r["entry"],
                            "captured_at":p["entry"],"displacement_delta":change(ctx["adverse_displacement"],p["context"]["adverse_displacement"]),
                            "vwap_delta":change(ctx["vwap_distance_bp"],p["context"]["vwap_distance_bp"])})
    tables={"misplaced":len(output),"captured_reference_dates":len(comparator),"compatible_pairs":len(matches),
            "matching_losses":len(output)-len(matches),"reference_reuse":dict(Counter(r["captured_day"] for r in matches)),
            "compatible_displacement_delta":dist([r["displacement_delta"] for r in matches]),
            "compatible_vwap_delta":dist([r["vwap_delta"] for r in matches]),
            "evolution":dict(Counter(r["evolution_at_window_start"] for r in output)),
            "first_qualifying_relationship":dict(Counter(r["first_qualifying_relationship"] for r in output)),
            "position_state":dict(Counter(r["earlier_position"] for r in output)),
            "cohort_definitions":dict(Counter(s["relationship"] for s in selections)),
            "census_elapsed":dist([r["entry_clock_delta_minutes"] for r in output]),
            "hindsight_delta":paired_effect([(r["day"],r["hindsight_pnl_delta"]) for r in output],blocks),
            "fixed_30_bp":paired_effect([(r["day"],r["fixed_30_adverse_delta"]) for r in output],blocks),
            "deadline_bp":paired_effect([(r["day"],r["deadline_adverse_delta"]) for r in output],blocks),
            "common_interval_bp":paired_effect([(r["day"],r["shared_interval"]["later_minus_initial"])
                                                 for r in output if r["shared_interval"]],blocks)}
    return output,selections,matches,tables


def episodes(data,by_key):
    rows=[]
    age_rows=defaultdict(list)
    for day,marks in data["signals_by_day"].items():
        grouped=defaultdict(list)
        for _,mark in marks:
            if mark["qualified"] is True:
                grouped[mark["episode"]].append(mark)
        for episode,items in grouped.items():
            first=items[0]
            if not first["origin"]:
                raise ValueError("MR017 frozen episode has no true origin")
            e=data["books"][day,"E01","d10w10","baseline"]["admission"]
            w={"day":day,"episode":episode,"origin":first["entry"],"left_censored":first["left_censored"],
               "end":items[-1]["entry"],"duration":(items[-1]["entry"]-first["entry"])/60,"marks":len(items),
               "origin_admitted":bool(e and e["entry"]==first["entry"]),"timeline":[]}
            for r in items:
                at=r["entry"]
                age=(at-first["entry"])/60
                cell=by_key[day,at]
                q=data["quotes"][day,at,"PUT","d10w10"]
                base=cell["outcomes"]["baseline"]
                element={"entry":at,"age":age,
                         "age_band":"age_0" if age==0 else "age_5_10" if age<=10 else "age_15_25" if age<=25 else "age_ge30",
                         "quote_eligible":is_executable(q,"0","baseline"),"status":base["status"],
                         "favorable":base["status"]=="favorable" if base["assessable"] else None,
                         "favorable_window":cell["window_id"] if base["status"]=="favorable" else None,
                         "stable_robust":cell["outcomes"]["stable_robust"],"zone":cell["original_zone"]}
                w["timeline"].append(element)
                age_rows[element["age_band"]].append((day,episode,element))
            hits=[r for r in w["timeline"] if r["favorable"] is True]
            w.update(first_favorable=hits[0]["entry"] if hits else None,favorable_marks=len(hits),
                     favorable_overlap_seconds=sum(b["entry"]-a["entry"] for a,b in zip(w["timeline"],w["timeline"][1:])
                                                  if a["favorable"] is True and b["favorable"] is True and
                                                  b["entry"]-a["entry"]==BAR),
                     assessed_marks=sum(r["favorable"] is not None for r in w["timeline"]),
                     later_eligible=any(r["quote_eligible"] for r in w["timeline"][1:]),
                     stable_marks=sum(r["stable_robust"]==1 for r in w["timeline"]))
            rows.append(w)
    if len(rows)!=264 or sum(r["marks"] for r in rows)!=837 or len({r["day"] for r in rows})!=131:
        raise ValueError("MR017 episode census differs")
    summary={}
    for age,values in age_rows.items():
        dates=defaultdict(list)
        episode=defaultdict(list)
        knows=[]
        for day,num,r in values:
            x=r["favorable"]
            if x is not None:
                dates[day].append(x)
                episode[day,num].append(x)
                knows.append(x)
        summary[age]={"marks":len(values),"assessed":len(knows),"supported_dates":len(dates),
                      "supported_episodes":len(episode),"pooled_rate":mean(knows) if knows else None,
                      "equal_date_rate":mean(mean(v) for v in dates.values()) if dates else None,
                      "equal_episode_rate":mean(mean(v) for v in episode.values()) if episode else None}
    return rows,{"chronological_mark_census":sum(r["marks"] for r in rows),"origin_count":len(rows),
                 "days":len({r["day"] for r in rows}),"left_censored":sum(r["left_censored"] for r in rows),
                 "episodes_overlap_favorable":sum(r["favorable_marks"]>0 for r in rows),
                 "episodes_overlap_stable":sum(r["stable_marks"]>0 for r in rows),
                 "origin_favorable":sum(r["timeline"][0]["favorable"] is True for r in rows),
                 "origin_unavailable_but_later_eligible":sum(not r["timeline"][0]["quote_eligible"] and r["later_eligible"] for r in rows),
                 "late_overlap_after_unfavorable_origin":sum(r["timeline"][0]["favorable"] is False and r["favorable_marks"]>0 for r in rows),
                 "age_bands":summary}


def shared_dates(data,groups,blocks,wins):
    a,b,e=({r["day"]:r for r in groups[x,"d10w10","baseline"]} for x in ("A","B","E01"))
    all_rows=[]
    views={}
    skipped=[]
    for arm,reference in (("A",a),("B",b)):
        grouped=defaultdict(list)
        pairs=[r for r in data["paired"] if r["reference"]==arm and r["spread"]=="d10w10" and r["pricing"]=="baseline"]
        for p in pairs:
            day=p["day"]
            x,y=e[day],reference[day]
            result=dict(p)
            if x["entry"] is not None and y["entry"] is not None:
                grid=data["spx"][day]
                earlier=context(data["features"][day,y["entry"]],grid)
                later=context(data["features"][day,x["entry"]],grid)
                result|={"reference_context":earlier,"experiment_context":later,
                         "context_delta":{k:change(later[k],earlier[k]) for k in
                             ("spot","range_15_bp","vix","vwap_distance_bp","adverse_displacement")},
                         "exit_delta_seconds":change(x.get("exit_at"),y.get("exit_at")),
                         "absolute_short_delta":change(x["short"],y["short"]),
                         "stop_overshoot_delta":change(x["stop_overshoot"],y["stop_overshoot"]),
                         "remaining_clock_delta_minutes":(y["entry"]-x["entry"])/60}
                result["context_comparable"]=(abs(p["entry_delta_minutes"])<=15 and
                    None not in (result["context_delta"]["range_15_bp"],result["context_delta"]["vix"])
                    and abs(result["context_delta"]["range_15_bp"])<=5 and abs(result["context_delta"]["vix"])<=2)
            grouped[p["partition"]].append(result)
            all_rows.append(result)
            if arm=="A" and p["partition"]=="reference_only":
                at=y["entry"]
                skipped.append({"day":day,"reference_entry":at,"reference_outcome":y["exit_reason"],"reference_pnl":y["net"],
                                "context":context(data["features"][day,at],data["spx"][day]),
                                "underlying_30":y["market"]["paths"]["30"],"underlying_deadline":y["market"]["paths"]["deadline"],
                                "e01_non_admission":data["books"][day,"E01","d10w10","baseline"]["no_trade_reason"],
                                "e01_origins":[k for _,k in data["signals_by_day"][day] if k["origin"]],
                                "e01_quote_attempts":data["books"][day,"E01","d10w10","baseline"]["attempts"],
                                "later_favorable_windows":[w["window_id"] for w in wins[day,"d10w10"] if w["start"]>at],
                                "reference_favorable":data["books"][day,"A","d10w10","baseline"]["capture"].get("favorable")})
        different=grouped["both_different_timestamp"]
        comparable=[r for r in different+grouped["both_same_timestamp"] if r["context_comparable"]]
        if arm=="A" and (len(different),len(grouped["both_same_timestamp"]),len(grouped["unresolved"]))!=(87,34,4):
            raise ValueError("MR017 timing partitions changed")
        fields={"spot":lambda r:r["context_delta"]["spot"],
                "absolute_short":lambda r:r["absolute_short_delta"],
                "credit":lambda r:r["entry_credit_delta"],
                "future_risk_outcome_conditioned":lambda r:r["risk_delta_bp"]}
        direction={}
        for k,selector in fields.items():
            direction[k]={sense:{"dates":len(rs),"known_delta":fsum(r["known_contribution"] for r in rs),
                                 "paired_net":paired_effect([(r["day"],r["paired_delta"]) for r in rs],blocks),
                                 "risk_delta":dist([r["risk_delta_bp"] for r in rs])}
                          for sense in ("positive","negative","zero","unknown")
                          for rs in [[r for r in different if (raw_direction(selector(r)) or "unknown")==sense]]}
        summ=lambda rs:{"dates":len(rs),"known_delta":fsum(r["known_contribution"] for r in rs),
                       "paired_net":paired_effect([(r["day"],r["paired_delta"]) for r in rs],blocks)}
        views[arm]={"partition":{k:summ(rs) for k,rs in grouped.items()},"different_timing_directional_groups":direction,
                    "comparable_context":summ(comparable),
                    "comparable_context_risk":paired_effect([(r["day"],r["risk_delta_bp"]) for r in comparable],blocks),
                    "post_warmup":summ([r for r in pairs if r["day"] in data["dates"][20:]]) if arm=="B" else None,
                    "shared_different":summ(different),
                    "same_date_risk":paired_effect([(r["day"],r["risk_delta_bp"]) for r in different+grouped["both_same_timestamp"]],blocks),
                    "different_timing_deltas":{k:dist([r["context_delta"][k] for r in different])
                                                for k in ("spot","range_15_bp","vix","vwap_distance_bp","adverse_displacement")},
                    "timing_minutes":dist([r["entry_delta_minutes"] for r in different])}
        views[arm]["clock_composition"]={x:{f:dist([r[x][f] for r in different+grouped["both_same_timestamp"]])
                                            for f in ("vix","range_15_bp","adverse_displacement")}
                                          for x in ("reference_context","experiment_context")}
    if len(skipped)!=19 or sum(r["reference_pnl"]>0 for r in skipped)!=17:
        raise ValueError("skipped-date census differs from MR017")
    exact(fsum(r["reference_pnl"] for r in skipped),-views["A"]["partition"]["reference_only"]["known_delta"],
          "skipped-date contribution")
    views["skipped_A"]={"dates":len(skipped),"wins":sum(r["reference_pnl"]>0 for r in skipped),
                        "known_reference_pnl":fsum(r["reference_pnl"] for r in skipped),
                        "reason":dict(Counter(r["e01_non_admission"] for r in skipped)),
                        "exit_reason":dict(Counter(r["reference_outcome"] for r in skipped)),
                        "dates_later_favorable":sum(bool(r["later_favorable_windows"]) for r in skipped),
                        "dates_original_favorable":sum(r["reference_favorable"] is True for r in skipped),
                        "reference_adverse_bp":dist([r["underlying_30"]["adverse_bp"] for r in skipped if r["underlying_30"]])}
    return all_rows,skipped,views


def contexts(rows,data):
    result=[]
    for key,trades in rows.items():
        buckets=defaultdict(list)
        for t in trades:
            if t["entry"] is None:
                continue
            f=data["features"][t["day"],t["entry"]]
            q=context(f,data["spx"][t["day"]])
            cuts={k:raw_direction(q[k]) for k in ("vix_change","add","add_change","tick","vwap_distance_bp","gamma","session_direction")}
            d=q["adverse_displacement"]
            cuts.update(vix_level=q["vix_band"],opening_range=q["opening_range"],or_state=q["or_state"],
                        range=range_bucket(q["range_15_bp"]),displacement="lt0" if d<0 else "0_to_lt10" if d<10 else
                        "10_to_20" if d<=20 else "gt20")
            for field,value in cuts.items():
                buckets[field,value or "unknown"].append(t)
        for (field,value),records in buckets.items():
            result.append({"book":key[0],"spread":key[1],"pricing":key[2],"field":field,"value":value,
                           "admitted":len(records),"resolved":sum(r["resolved"] for r in records),
                           "known_net":fsum(r["net"] for r in records if r["net"] is not None),
                           "stops":sum(r["exit_reason"]=="stop_loss" for r in records),
                           "fixed_30_adverse":dist([r["market"]["paths"]["30"]["adverse_bp"] for r in records
                                                    if r["market"]["paths"]["30"]])})
    return result


def timing_suite(data,groups,blocks):
    wins,_=catalog(data)
    idx={r["day"]:r for r in groups["E01","d10w10","baseline"]}
    by_key={(r["day"],r["entry"]):r for r in data["labels"].values() if r["side"]=="PUT" and r["spread"]=="d10w10"}
    wh=keyed_local(data["windows"])
    result,selection,matches,formation=misplaced(data,idx,wins,blocks)
    detail,missed_summary=missed_relationship(data,idx,wh)
    phases,episode_summary=episodes(data,by_key)
    pairs,skip,clock_summary=shared_dates(data,groups,blocks,wins)
    return ({"misplaced.jsonl.gz":result,"selection-populations.jsonl.gz":selection,"compatible-context-pairs.jsonl.gz":matches,
             "missed-opportunity-detail.jsonl.gz":detail,"displacement-episodes.jsonl.gz":phases,
             "shared-date-timing.jsonl.gz":pairs,"skipped-date-detail.jsonl.gz":skip},
            {"opportunity-formation.json":formation,"missed-opportunity-summary.json":missed_summary,
             "displacement-episode-summary.json":episode_summary,"shared-date-summary.json":clock_summary,
             "market-context-strata.json":contexts(groups,data)})


def keyed_local(windows):
    return {(w["window_id"],):w for w in windows}
