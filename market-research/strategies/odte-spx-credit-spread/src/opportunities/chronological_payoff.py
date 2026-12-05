"""MR017 exact post-freeze archive linkage and reporting orchestration."""

from collections import Counter, defaultdict
from itertools import product
from math import isclose
from statistics import mean
import json

from chronological_capture import capture_metrics, grouping, locate, missed, missed_report, select_cases
from chronological_entries import CORE, SEGMENTS
from chronological_metrics import (PAIRS, book_keys, book_performance, contribution, decomposition, frequency,
                                   pair_index, paired_day, paired_risk, paired_summary, sensitivity as compare_entries,
                                   risk_tables, schedule_stability, worst_cases)
from chronological_source import (BOOKS, POLICY, REFERENCE, REL, SCENARIOS, SPREADS, entry_guard, market_features,
                                  market_outcomes, parents, policy_archive, replay_day, result_run)
from context_signals.source import market_inputs, profile
from daily_structure_labels import archive_day
from displacement_market import dist
from displacement_source import keyed
from morning.audit import SHARED_RESEARCH
from morning.replay import liquidation_time
from pattern_discovery.sources import decode_gzip
from pattern_discovery.stats import BlockSummary
from phase1.data import clock
from phase1.scan import candidate_status
from post_open.source import RUN_ID, read_bytes
from realistic_exit.source import frozen as frozen_policy
from run_mr013_market import artifact, digest
from signal_experiments.engine import is_executable
from underlying_risk.source import fingerprints, git_blob

MR015="MR015-daily-opportunity-structure-discovery"
TAPES=("candidate-labels.jsonl.gz","windows.jsonl.gz","original-policy-d-zones.jsonl.gz","daily-profiles.jsonl.gz")
COST={"baseline":2.0,"conservative":4.0}
MULT=100
CODE=("chronological_payoff.py","chronological_capture.py","chronological_metrics.py","chronological_atlas.py",
      "chronological_source.py","daily_structure_labels.py","phase1/scan.py","morning/replay.py",
      "day_selection/frequency.py","feature_analysis/association.py","pattern_discovery/stats.py")


def archives(features,quotes,dates,entry_meta):
    base=REL.rsplit("/",1)[0]
    prior=json.loads(git_blob(REFERENCE,base+"/"+MR015+"/discovery-receipt.json"))
    if not RUN_ID.fullmatch(prior["run_id"]):
        raise ValueError("MR015 run identity differs")
    root=SHARED_RESEARCH/MR015/"runs"/prior["run_id"]
    raw=read_bytes(root/"manifest.json")
    manifest=json.loads(raw)
    if (digest(raw)!=prior["manifest_sha256"] or manifest["dates"]!=dates or manifest["status"]!="completed"
            or manifest["outputs_sha256"]!=prior["outputs_sha256"]):
        raise ValueError("MR015 discovery archive differs")
    loaded=[decode_gzip(artifact(root,manifest,n)) for n in TAPES]
    labels,windows,zones,profiles=loaded
    ids=keyed(labels,("candidate_id",))
    if (len(ids),len(windows),len(zones),len(profiles))!=(21312,4251,567,148):
        raise ValueError("MR015 full universe differs")
    if [p["session_date"] for p in profiles]!=dates or sum(p["candidate_cells"] for p in profiles)!=21312:
        raise ValueError("MR015 schedule differs")
    wh=keyed(windows,("window_id",))
    zh=keyed(zones,("zone_id",))
    if sum(len(w["members"]) for w in windows)!=21312:
        raise ValueError("unexpected archived window coverage")
    for i,r in ids.items():
        w=wh[r["window_id"],]
        if (i[0] not in w["members"] or (r["day"],r["side"],r["spread"])!=(w["day"],w["side"],w["spread"])
                or r["outcomes"]["baseline"]["status"]!=w["status"]):
            raise ValueError("MR015 window membership differs")
        if r["original_zone"]:
            z=zh[r["original_zone"],]
            if i[0] not in z["candidate_ids"] or z["stable"]!=bool(r["outcomes"]["stable_robust"]):
                raise ValueError("inherited stable or isolated robust membership differs")
    days,audit=market_inputs()
    if days!=dates:
        raise ValueError("admitted close calendar differs")
    source,rm,sha=policy_archive(dates)
    if sha!=entry_meta["mr006_s01_manifest_sha256"]:
        raise ValueError("Policy D differs from frozen entry source")
    by_date=defaultdict(list)
    for r in features.values():
        by_date[r["day"]].append(r)
    events={}
    closes={}
    checked=set()
    bound_policy,policy_hash=frozen_policy()
    if [p for p in bound_policy["policies"] if p[0]=="D"] != [["D",POLICY,0.70,1.0,None,"15:00",True]]:
        raise ValueError("MR006-S01 Policy D definition differs")
    for i,day in enumerate(dates,1):
        _,data=profile(day,audit[day])
        closes[day]=clock(data["session_close_et"])
        blob=replay_day(source,rm,day)
        if digest(blob)!=entry_meta["mr006_s01_dates"][day]:
            raise ValueError("archived day differs from entry quote freeze")
        recorded,=decode_gzip(blob)
        cells,old_zones=archive_day(day,by_date[day],recorded)
        for c in cells:
            companion=ids[c["candidate_id"],]
            if c!={k:v for k,v in companion.items() if k!="window_id"}:
                raise ValueError("candidate event mismatch against MR015 source")
        for z in old_zones:
            if z!=zh[z["zone_id"],]:
                raise ValueError("archive zone definition differs")
            checked.add(z["zone_id"])
        for r in recorded["candidates"]:
            if r["policy_key"]!="D":
                continue
            key=(day,r["entry_second"],r["side"],r["spread"])
            entry=quotes[key]
            actual={k:r[k] for k in entry if k!="clocks"}
            actual["clocks"]={"0":{"vix":r["clocks"]["0"]["vix"],**{
                p:{"credit_points":r["clocks"]["0"][p]["credit_points"]} for p in SCENARIOS}}}
            if actual!=entry:
                raise ValueError(f"entry scalars do not match outcome row {key}")
            if key in events:
                raise ValueError("duplicate original candidate outcome")
            events[key]=r
        if i%50==0 or i==len(dates):
            print(f"Reconciled {i}/148 archived outcome dates",flush=True)
    if events.keys()!=quotes.keys() or len(checked)!=567:
        raise ValueError("incomplete original archive reconciliation")
    lineage={"mr015_run":root.name,"mr015_manifest_sha256":digest(raw),
             "mr015_outcomes":{n:manifest["outputs_sha256"][n] for n in TAPES},
             "mr006_s01_manifest_sha256":sha,"policy_spec_sha256":policy_hash,
             "mr001_session_profile_hashes":{d:audit[d]["daily_sha256"] for d in dates}}
    return events,ids,windows,zones,profiles,closes,lineage


def validated_outcome(source,admitted,pricing,close,quality):
    if (source["policy"]!=POLICY or source["policy_key"]!="D" or not is_executable(source,"0",pricing)
            or any(admitted[k]!=source[k] for k in ("candidate_id","spot","short","long","width","policy"))
            or admitted["entry"]!=source["entry_second"]):
        raise ValueError("admitted identity or eligibility differs from outcome source")
    frame=source["clocks"]["0"][pricing]
    credit=admitted["entry_credit_points"]
    if credit!=frame["credit_points"]:
        raise ValueError("entry credit differs from archived outcome row")
    event=frame["event"]
    if candidate_status(credit,event,quality)!=frame["status"]:
        raise ValueError("Policy D archived quality assessment differs")
    if event:
        debit=event["debit_points"]
        at=event["exit_second"]
        cutoff=min(clock("15:00"),close)
        proxy=liquidation_time(cutoff,10)
        reason=event["reason"]
        if not source["entry_second"]<at<=proxy<cutoff or not 0<=debit<=source["width"]:
            raise ValueError("Policy D archived exit timestamp or debit bound differs")
        if (event["multiplier"]!=MULT or event["mode"]!="fixed" or not isclose(event["gross_pnl_dollars"],
                (credit-debit)*MULT,abs_tol=1e-9) or not isclose(event["net_pnl_dollars"],
                (credit-debit)*MULT-COST[pricing],abs_tol=1e-9)
                or not isclose(event["hold_minutes"],(at-source["entry_second"])/60,abs_tol=1e-9)):
            raise ValueError("Policy D inherited payoff accounting differs")
        if (reason not in ("profit_target","stop_loss","ambiguous_target_and_stop","deadline_liquidation")
                or (at==proxy)!=(reason=="deadline_liquidation")
                or reason=="profit_target" and debit>0.30*credit
                or reason=="stop_loss" and debit<=2*credit
                or reason=="ambiguous_target_and_stop" and not event["ambiguous"]):
            raise ValueError("Policy D lifecycle reason differs")
    if frame["status"]=="unassessable":
        unresolved=("missing_exit_mark" if event is None else "ambiguous_exit" if event["ambiguous"] else
                    "pricing_gap_unassessable")
        return None,event,unresolved
    return event,event,None


def diagnostic_context(feature):
    ctx=feature["context"]
    output={"opening_range":"complete" if ctx["opening"] else "incomplete",
            "or_position":ctx["or_state"] or "unknown","vix_level":ctx["indicators"]["vix"]["review_band"] or "unknown",
            "range_15_bp":feature["range_15m_bp"]}
    labels={"vix_change":ctx["indicators"]["vix"]["change_15m"],"add_level":ctx["indicators"]["add"]["level"],
            "add_change":ctx["indicators"]["add"]["change_15m"],"tick_level":ctx["indicators"]["tick"]["level"],
            "vwap_distance":ctx["vwap_distance_bp"],"reported_gamma":ctx["gamma"]["state"],
            "spx_45m_move":feature["spx"]["45"]["bp"] if feature["spx"]["45"] else None}
    output.update({k:("unknown" if v is None else "positive" if v>0 else "negative" if v<0 else "zero")
                   for k,v in labels.items()})
    return output


def build_views(admits,features,events,labels,market,closes,quality,all_windows,profiles):
    for view in admits:
        a=view["admission"]
        if not a:
            yield view|{"daily_pnl":0.0,"resolved":False,"floor":0.0,"ceiling":0.0,"outcome":None,"risk":{},
                        "unresolved_reason":None,"strike_distance_points":None,"label":None,"context":None,
                        "capture":{"relationship":"no_admission"}}
            continue
        day,p=view["day"],view["pricing"]
        key=day,a["entry"],"PUT",view["spread"]
        source=events[key]
        event,archived,reason=validated_outcome(source,a,p,closes[day],quality)
        label=labels[a["candidate_id"],]
        if label["outcomes"][p]["pnl"]!=(event["net_pnl_dollars"] if event else None):
            raise ValueError("admitted outcome differs from MR015 scalar")
        risk={h:r|{"short_strike_minimum_distance":r["low"]-a["short"],"short_strike_penetrated":r["low"]<a["short"]}
              for h,r in market[day,a["entry"],"PUT"]["paths"].items()}
        entry_meta=features[day,a["entry"]]
        context=diagnostic_context(entry_meta)
        v=entry_meta["directions"]["PUT"]["returns"]["30"]["adverse_bp"]
        context.update(range_minutes_bucket=("lt10" if context["range_15_bp"]<10 else
                       "10_to_lt20" if context["range_15_bp"]<20 else "ge20") if context["range_15_bp"] is not None else "unknown",
                       displacement_bucket="lt0" if v<0 else "0_to_lt10" if v<10 else "10_to_20" if v<=20 else "gt20")
        payoff=event["net_pnl_dollars"] if event else None
        floor=payoff if payoff is not None else (a["entry_credit_points"]-a["width"])*MULT-COST[p]
        ceiling=payoff if payoff is not None else a["entry_credit_points"]*MULT-COST[p]
        result=view|{"resolved":bool(event),"unresolved_reason":reason,"daily_pnl":payoff,"floor":floor,
                     "ceiling":ceiling,"outcome":event,"archived_assessment":source["clocks"]["0"][p]["status"],
                     "archived_event_diagnostic":{"exit_second":archived["exit_second"],"reason":archived["reason"],
                        "assessment":archived["assessable"],"ambiguous":archived["ambiguous"]} if archived else None,
                     "label":label,"risk":risk,"strike_distance_points":a["spot"]-a["short"],"context":context}
        result["capture"]=locate(result,all_windows[day,view["spread"]],profiles)
        yield result


def context_and_clocks(groups,signals):
    context=[]
    clocks=[]
    for key,rows in groups.items():
        names=defaultdict(list)
        book,spread,pricing=key
        fills=[r for r in rows if r["admission"]]
        for r in fills:
            for field,value in r["context"].items():
                if field!="range_15_bp":
                    names[field,value].append(r)
        for (field,value),ss in names.items():
            record=book_performance(ss)
            record.pop("equity")
            context.append({"book":book,"spread":spread,"pricing":pricing,"field":field,"stratum":value,
                            "mean_market_risk":dist([r["risk"].get("30",{}).get("adverse_bp") for r in ss]),
                            "favorable_captures":sum(r["capture"].get("favorable") is True for r in ss),
                            "performance":record})
        segments=list(zip(SEGMENTS,SEGMENTS[1:]))+[(SEGMENTS[0],CORE),(SEGMENTS[0],SEGMENTS[-1])]
        for lo,hi in segments:
            subset=[r for r in fills if lo<=r["admission"]["entry"]<hi]
            raw=[s for day in signals.values() for s in day if lo<=s["entry"]<hi]
            record=book_performance(subset)
            record.pop("equity")
            clocks.append({"book":book,"spread":spread,"pricing":pricing,"from":lo,"before":hi,
                "scheduled_market_marks":len(raw),"unknown_history":sum(m["qualified"] is None for m in raw),
                "market_E01_qualifying_marks":sum(m["qualified"] is True for m in raw),
                "market_E01_origins":sum(m["origin"] for m in raw),
                "book_signal_attempts":sum(lo<=x["entry"]<hi for r in rows for x in r["attempts"]),
                "risk30_bp":dist([r["risk"].get("30",{}).get("adverse_bp") for r in subset]),
                "favorable_captures":sum(r["capture"].get("favorable",False) for r in subset),"trades":record})
    return context,clocks


def verdict(primary,book,capture,risks,stability,concentration):
    observed=primary["complete_case"]
    tail=risks.get("common_admitted",{}).get("30",{})
    p95=tail.get("p95_delta_bp")
    gt20=tail.get("gt20_delta")
    excluding_final=next(r for r in stability if r["scope"]=="exclude_period" and r["group"].startswith("Oct"))
    gates={"enough_resolved_trades":book["resolved"]>=40,"enough_trade_dates":book["admissions"]>=35,
           "enough_joint_schedule":primary["jointly_resolved"]>=110,
           "enough_common_traded":primary["common_traded_jointly_resolved"]>=25,
           "positive_known_baseline_pnl":book["known_net"]>0,
           "expectancy_at_least_10":(book["expected_trade"] or 0)>=10,
           "schedule_floor_improvement_15":primary["floor_per_scheduled"]>=15,
           "paired_interval_positive":observed["ci_low"] is not None and observed["ci_low"]>0,
           "opportunity_day_capture_at_least_20pct":(capture["opportunity_day_capture"] or 0)>=.20,
           "tail_acceptable":None not in (p95,gt20) and p95<5 and gt20<.10,
           "positive_paired_without_oct_nov":(excluding_final["paired"]["complete_case"]["mean"] or 0)>0,
           "positive_without_three_winners":concentration["drop_winners"]["3"]>0}
    adverse=(p95 is not None and p95>=5 or gt20 is not None and gt20>=.10 or
             observed["ci_high"] is not None and observed["ci_high"]<0 and observed["mean"]<=-15)
    if not all(list(gates.values())[:4]):
        status="Insufficient Support"
    elif adverse:
        status="Contradictory or Adverse"
    elif all(gates.values()):
        status="Supported Exploratory Candidate"
    elif (book["expected_trade"] or 0)>0 and (observed["mean"] or 0)>0:
        status="Promising but Inconclusive"
    else:
        status="Not Practically Supported"
    return {"verdict":status,"gates":gates,"common_admitted_p95_difference_bp":p95,
            "common_admitted_strict_gt20_difference":gt20}


def run():
    er,em,freeze=entry_guard()
    fr,fm,fcommit=market_features()
    mr,mm,mcommit=market_outcomes()
    dates=em["dates"]
    if dates!=fm["dates"] or dates!=mm["dates"] or fcommit!=em["feature_freeze"] or fcommit!=mm["feature_freeze"]:
        raise ValueError("MR017 inputs disagree")
    decode=lambda root,meta,n:decode_gzip(artifact(root,meta,n))
    features=keyed(decode(fr,fm,"causal-features.jsonl.gz"))
    market=keyed(decode(mr,mm,"market-risk.jsonl.gz"),("day","entry","side"))
    quotes=keyed(decode(er,em,"entry-quotes.jsonl.gz"),("date","entry_second","side","spread"))
    admissions=decode(er,em,"book-admissions.jsonl.gz")
    if len(admissions)!=148*3*3*2 or len(keyed(admissions,("day","book","spread","pricing")))!=len(admissions):
        raise ValueError("admitted schedule does not match full book matrix")
    signals=keyed(decode(er,em,"market-signals.jsonl.gz"))
    if len(features)!=3552 or len(market)!=7104 or len(quotes)!=21312 or signals.keys()!=features.keys():
        raise ValueError("MR017 frozen census differs")
    by_date=defaultdict(list)
    for s in signals.values():
        by_date[s["day"]].append(s)

    # First use of historical exits or opportunity labels follows the committed admission gate.
    events,labels,windows,zones,profiles,closes,lineage=archives(features,quotes,dates,em)
    all_windows,profiles_by_date=grouping(windows,profiles,labels)
    config_path=REL.split("/studies/")[0]+"/config/phase-01.json"
    config_bytes=git_blob(REFERENCE,config_path)
    config=json.loads(config_bytes)
    if config["contract_multiplier"]!=MULT or {p["id"]:p["round_trip_cost"] for p in config["scenarios"]
                                                  if p["id"] in SCENARIOS}!=COST:
        raise ValueError("archived accounting settings differ")
    daily=list(build_views(admissions,features,events,labels,market,closes,config["quality"],all_windows,profiles_by_date))
    group=pair_index(daily)
    blocks=BlockSummary(dates)
    opportunities={}
    books={}
    risks={}
    conc={}
    stability={}
    misses=[]
    sensitivity=[]
    compare=[]
    pairs_export=[]
    for key in book_keys():
        ledger=group[key]
        book,spread,price=key
        assert [r["day"] for r in ledger]==dates
        code="|".join(key)
        books[code]=book_performance(ledger)
        risks[code]=risk_tables(ledger)
        opportunities[code]=capture_metrics(ledger,all_windows,zones,labels)
        conc[code]=contribution(ledger)
        stability[code]=schedule_stability(ledger,[],dates)
        if price=="baseline":
            stress=group[book,spread,"conservative"]
            sensitivity.append({"book":book,"spread":spread,"pair":"pricing",**compare_entries(ledger,stress)})
        if spread=="d10w10":
            for alternate in ("d10w5","d20w10"):
                sensitivity.append({"book":book,"spread":spread,"alternate":alternate,"pricing":price,"pair":"spread",
                                    **compare_entries(ledger,group[book,alternate,price],pricing=False)})
        if book=="E01":
            for r in ledger:
                for window in all_windows[r["day"],spread]:
                    m=missed(r,window,signals,labels,features)
                    if m:
                        misses.append(m|{"date_not_captured":not r["capture"].get("favorable")})
            for reference in PAIRS:
                ref=group[reference,spread,price]
                pp=[paired_day(a,b) for a,b in zip(ledger,ref,strict=True)]
                estimates=paired_summary(pp,blocks)
                risk=paired_risk(ledger,ref,blocks)
                sets=schedule_stability(ledger,pp,dates)
                paired_defs={"reference":reference,"spread":spread,"pricing":price}
                active=[row for row in pp if row["both_traded"] and row["paired_delta"] is not None]
                comparison=paired_defs|{"daily":estimates,"date_partition":decomposition(pp),"risks":risk,
                    "common_resolved_traded":paired_summary(active,BlockSummary([r["day"] for r in active])) if active else None,
                    "post_control_B_warmup":paired_summary(pp[20:],BlockSummary(dates[20:])) if reference=="B" else None,
                    "frequency_diagnostics":frequency(ledger,ref),"stability":sets,
                    "reference_active_and_assessed":reference=="A" or estimates["common_traded_jointly_resolved"]>=30 and
                    estimates["jointly_resolved"]>=110,
                    "leave_one_date_out":{p["day"]:mean(v) if (v:=[q["paired_delta"] for q in pp
                         if q is not p and q["paired_delta"] is not None]) else None for p in pp}}
                if reference=="A" and spread=="d10w10" and price=="baseline":
                    decision=verdict(estimates,books[code],opportunities[code],risk,sets,conc[code])
                compare.append(comparison)
                pairs_export.extend(r|paired_defs for r in pp)
    context,clocks=context_and_clocks(group,by_date)
    primary=group["E01","d10w10","baseline"]
    ref=group["A","d10w10","baseline"]
    cases=select_cases(primary,ref,[r for r in misses if r["spread"]=="d10w10" and r["pricing"]=="baseline"],by_date)
    parent,pm,_,rows=parents()
    atlas=rows("atlas-observations.jsonl.gz")
    from chronological_atlas import render_atlas
    stage={"dates":dates,"entry_freeze":freeze,"entry_run":er.name,"feature_freeze":fcommit,"market_freeze":mcommit,
           "entry_manifest_sha256":digest(read_bytes(er/"manifest.json")),
           "market_risk_sha256":mm["outputs_sha256"]["market-risk.jsonl.gz"],"config_sha256":digest(config_bytes),
           "source_sha256":fingerprints(CODE),"marks":len(features),"candidate_identities":len(events),
           "windows":len(windows),"zones":len(zones),"archive":lineage}
    tables={"books.json":books,"paired-comparisons.json":compare,"market-risk.json":risks,
            "opportunity-capture.json":opportunities,"missed-opportunities.json":missed_report(misses),
            "stability.json":stability,"concentration.json":conc,"context.json":context,"entry-clock.json":clocks,
            "sensitivity.json":sensitivity,"cases.json":cases,"verdict.json":decision,
            "tail-cases.json":{"|".join(k):worst_cases(v) for k,v in group.items()}}
    streams={"daily-books.jsonl.gz":daily,"paired-days.jsonl.gz":pairs_export,"missed-windows.jsonl.gz":misses}
    mr016_receipt=json.loads(git_blob(REFERENCE,REL.rsplit("/",1)[0]+"/MR016-directional-displacement-exhaustion/option-receipt.json"))
    render=lambda out:render_atlas(out,by_date,atlas,all_windows,zones,labels,group,cases,lineage["mr015_run"],
                                   mr016_receipt["run_id"])
    return result_run("archived_payoffs",stage,tables,streams,render)


if __name__=="__main__":
    print(run())
