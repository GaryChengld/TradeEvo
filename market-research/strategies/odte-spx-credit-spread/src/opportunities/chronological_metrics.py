"""Schedule-level MR017 inference, observed tails and robustness diagnostics."""

from collections import Counter, defaultdict
from itertools import product
from math import fsum, isclose
from statistics import mean

import numpy as np

from chronological_source import BOOKS, SCENARIOS, SPREADS
from day_selection.frequency import N_DRAWS, SEED, empirical, outcomes, samples
from displacement_market import dist
from pattern_discovery.stats import BlockSummary, chronology

HORIZONS=("15","30","60","90","120","deadline")
DISTANCES=(5,10,15,20,30)
PAIRS=("A","B")


def rate(n,d):
    return n/d if d else None


def pair_index(rows):
    result=defaultdict(list)
    for row in rows:
        result[row["book"],row["spread"],row["pricing"]].append(row)
    return {k:sorted(v,key=lambda r:r["day"]) for k,v in result.items()}


def book_performance(rows):
    trades=[r for r in rows if r["admission"]]
    resolved=[r for r in trades if r["resolved"]]
    wins=[r["daily_pnl"] for r in resolved if r["daily_pnl"]>0]
    losses=[r["daily_pnl"] for r in resolved if r["daily_pnl"]<0]
    n=len(rows)
    net=fsum(r["daily_pnl"] for r in resolved)
    low=fsum(r["floor"] for r in rows)
    high=fsum(r["ceiling"] for r in rows)
    balance=peak=draw=0.0
    streak=longest=0
    equity=[]
    for row in rows:
        v=row["daily_pnl"]
        if v is not None:
            balance+=v
            peak=max(balance,peak)
            draw=max(draw,peak-balance)
        if row["admission"]:
            streak=streak+1 if v is not None and v<0 else 0
            longest=max(streak,longest)
        equity.append({"day":row["day"],"pnl":v,"known_equity":balance if v is not None else None,
                       "known_drawdown":peak-balance if v is not None else None})
    exit_count=dict(Counter(r["outcome"]["reason"] for r in resolved))
    flagged=Counter(r["unresolved_reason"] for r in trades if not r["resolved"])
    mean_win=mean(wins) if wins else None
    mean_loss=mean(losses) if losses else None
    return {"scheduled":n,"days_with_observable_signal":sum(bool(r["attempts"]) for r in rows),
            "days_with_eligible_signal":sum(any(a["candidate_status"]=="eligible" for a in r["attempts"]) for r in rows),
            "admissions":len(trades),"resolved":len(resolved),"unresolved":len(trades)-len(resolved),
            "unresolved_reasons":dict(flagged),"known_no_trade":n-len(trades),
            "no_trade_reasons":dict(Counter(r["no_trade_reason"] for r in rows if not r["admission"])),
            "attempts":dict(Counter(a["decision"] for r in rows for a in r["attempts"])),
            "signal_day_to_admission":rate(len(trades),sum(bool(r["attempts"]) for r in rows)),
            "trade_coverage":rate(len(trades),n),"wins":len(wins),"losses":len(losses),
            "breakeven":len(resolved)-len(wins)-len(losses),"win_rate":rate(len(wins),len(resolved)),
            "profit_factor":fsum(wins)/-fsum(losses) if losses else "+inf" if wins else None,
            "expected_trade":rate(net,len(resolved)),"known_net":net,"known_per_scheduled":rate(net,n),
            "incomplete_schedule":len(trades)>len(resolved),"schedule_floor":low,"schedule_ceiling":high,
            "absolute_average_win":mean_win,"average_loss":mean_loss,
            "breakeven_win_rate":-mean_loss/(mean_win-mean_loss) if wins and losses else None,
            "maximum_loss":min(losses) if losses else None,"known_drawdown":draw,"known_losing_streak":longest,
            "pnl_distribution":dist([r["daily_pnl"] for r in resolved]),
            "hold_minutes":dist([r["outcome"]["hold_minutes"] for r in resolved]),
            "entry_credit_points":dist([r["admission"]["entry_credit_points"] for r in trades]),
            "strike_distance_points":dist([r["strike_distance_points"] for r in trades]),
            "mae_dollars":dist([r["outcome"]["mae_dollars"] for r in resolved]),
            "exit_counts":exit_count,"stop_rate":rate(exit_count.get("stop_loss",0),len(resolved)),
            "target_rate":rate(exit_count.get("profit_target",0),len(resolved)),
            "liquidation_rate":rate(exit_count.get("deadline_liquidation",0),len(resolved)),
            "position_breach_support":sum(r["outcome"].get("strike",{}).get("bar") is not None for r in resolved),
            "position_strike_penetrations":sum(r["outcome"].get("strike",{}).get("bar") is True for r in resolved),
            "entry_second":dist([r["admission"]["entry"] for r in trades]),
            "first_history_second":dist([r["first_history_timestamp"] for r in rows if "first_history_timestamp" in r]),
            "first_eligible_second":dist([r["first_eligible_timestamp"] for r in rows if "first_eligible_timestamp" in r]),
            "equity":equity}


def path_metrics(trades,h):
    supported=[r["risk"][h] for r in trades if h in r["risk"]]
    keys=("adverse_bp","adverse_points","favorable_bp","favorable_points","terminal_adverse_bp",
          "range_points","range_bp","duration","short_strike_minimum_distance")
    return {"admitted":len(trades),"with_path":len(supported),**{
        k:dist([p[k] for p in supported]) for k in keys},
        "strike_penetration":rate(sum(p["short_strike_penetrated"] for p in supported),len(supported)),
        "strict_exceedance":{str(d):rate(sum(p["strict_exceedance"][str(d)] for p in supported),len(supported))
                             for d in DISTANCES}}


def difference(a,b):
    return a-b if None not in (a,b) else None


def partition(e,r):
    if e["daily_pnl"] is None or r["daily_pnl"] is None:
        return "unresolved"
    a,b=e["admission"],r["admission"]
    return ("both_same_timestamp" if a and b and a["entry"]==b["entry"] else "both_different_timestamp"
            if a and b else "experiment_only" if a else "reference_only" if b else "neither")


def paired_day(e,r):
    if e["day"]!=r["day"]:
        raise ValueError("date alignment failed")
    a,b=e["admission"],r["admission"]
    unrealized=e["daily_pnl"] is None or r["daily_pnl"] is None
    same_id=bool(a and b and a["candidate_id"]==b["candidate_id"])
    if same_id and e["daily_pnl"]!=r["daily_pnl"]:
        raise ValueError("same candidate payoff differs")
    ep,rp=e["risk"].get("30",{}),r["risk"].get("30",{})
    return {"day":e["day"],"partition":partition(e,r),"both_traded":bool(a and b),"same_id":same_id,
            "e01_pnl":e["daily_pnl"],"reference_pnl":r["daily_pnl"],
            "known_contribution":(e["daily_pnl"] or 0)-(r["daily_pnl"] or 0),
            "paired_delta":difference(e["daily_pnl"],r["daily_pnl"]),
            "paired_algebraic_zero":same_id and unrealized,
            "floor":0.0 if same_id else e["floor"]-r["ceiling"],
            "ceiling":0.0 if same_id else e["ceiling"]-r["floor"],
            "entry_delta_minutes":(a["entry"]-b["entry"])/60 if a and b else None,
            "entry_credit_delta":difference(a["entry_credit_points"],b["entry_credit_points"]) if a and b else None,
            "strike_distance_delta":difference(e["strike_distance_points"],r["strike_distance_points"]),
            "risk_delta_bp":difference(ep.get("adverse_bp"),rp.get("adverse_bp")),
            "exit_reasons":[r["outcome"]["reason"] if r["outcome"] else None,e["outcome"]["reason"] if e["outcome"] else None]}


def paired_summary(rows,blocks):
    deltas={r["day"]:[r["paired_delta"]] for r in rows if r["paired_delta"] is not None}
    known=fsum(r["known_contribution"] for r in rows)
    result=blocks.evaluate(deltas)
    if result["sessions"]!=len(deltas):
        raise ValueError("paired dates differ from schedule")
    n=len(rows)
    return {"scheduled":n,"jointly_resolved":len(deltas),"common_traded":sum(r["both_traded"] for r in rows),
            "common_traded_jointly_resolved":sum(r["both_traded"] and r["paired_delta"] is not None for r in rows),
            "unresolved_pairs":n-len(deltas),"same_unresolved_cell_zero":sum(r["paired_algebraic_zero"] for r in rows),
            "complete_case":result,"known_contribution":known,"known_contribution_per_scheduled":rate(known,n),
            "floor_per_scheduled":rate(fsum(r["floor"] for r in rows),n),
            "ceiling_per_scheduled":rate(fsum(r["ceiling"] for r in rows),n)}


def decomposition(rows):
    labels=("both_same_timestamp","both_different_timestamp","reference_only","experiment_only","neither","unresolved")
    out={}
    for label in labels:
        group=[r for r in rows if r["partition"]==label]
        q=lambda k:dist([r[k] for r in group])
        out[label]={"dates":len(group),"resolved_pairs":sum(r["paired_delta"] is not None for r in group),
                    "e01_known":fsum(r["e01_pnl"] for r in group if r["e01_pnl"] is not None),
                    "reference_known":fsum(r["reference_pnl"] for r in group if r["reference_pnl"] is not None),
                    "known_difference":fsum(r["known_contribution"] for r in group),
                    "skipped_reference_winners":sum(r["reference_pnl"]>0 for r in group) if label=="reference_only" else 0,
                    "skipped_reference_losses":sum(r["reference_pnl"]<0 for r in group) if label=="reference_only" else 0,
                    "risk_delta":q("risk_delta_bp"),"timing_minutes":q("entry_delta_minutes"),
                    "entry_credit":q("entry_credit_delta"),"strike_distance":q("strike_distance_delta"),
                    "exit_reason_pairs":dict(Counter(" / ".join(x or "none" for x in r["exit_reasons"]) for r in group))}
    if not isclose(fsum(r["known_contribution"] for r in rows),fsum(v["known_difference"] for v in out.values()),abs_tol=1e-9):
        raise ValueError("P&L partition does not reconcile")
    return out


def frequency(e01,reference):
    e=[r for r in e01 if r["resolved"]]
    a=[r for r in reference if r["resolved"]]
    vals=lambda q:np.array([r["daily_pnl"] for r in q],dtype=float)
    base=outcomes(vals(e),np.ones((1,len(e)),dtype=bool)) if e else {}
    def dated(rows):
        return [{"day":r["day"],"entry":r["admission"]["entry"]} for r in rows]
    records=[]
    for model in ("R1","R2"):
        chosen,support=samples(dated(a),dated(e),model)
        row={"model":model,"resolved_experiment":len(e),"resolved_reference":len(a),"supported":chosen is not None,
             "support":support,"draws":0,"seed":SEED}
        if chosen is not None:
            distributions=outcomes(vals(a),chosen)
            row.update(draws=N_DRAWS,metrics={m:empirical(v,base[m][0]) for m,v in distributions.items()})
        records.append(row)
    return records


def risk_tables(rows):
    trades=[r for r in rows if r["admission"]]
    populations={"all":trades,"resolved":[r for r in trades if r["resolved"]]}
    for p in dict.fromkeys(chronology(r["day"]) for r in rows):
        populations[p]=[r for r in trades if chronology(r["day"])==p]
    return {name:{h:path_metrics(group,h) for h in HORIZONS} for name,group in populations.items()}


def paired_risk(e,a,blocks):
    populations=defaultdict(list)
    for x,y in zip(e,a,strict=True):
        if x["admission"] and y["admission"]:
            populations["common_admitted"].append((x,y))
            populations[chronology(x["day"])].append((x,y))
            if x["resolved"] and y["resolved"]:
                populations["common_resolved"].append((x,y))
    summaries={}
    for name,rows in populations.items():
        output={}
        for h in HORIZONS:
            g=[(x,y) for x,y in rows if h in x["risk"] and h in y["risk"]]
            a_dist,b_dist=(path_metrics([r[i] for r in g],h) for i in (0,1))
            point={r[0]["day"]:[r[0]["risk"][h]["adverse_bp"]-r[1]["risk"][h]["adverse_bp"]] for r in g}
            ea,ra=a_dist["adverse_bp"].get("p95"),b_dist["adverse_bp"].get("p95")
            output[h]={"experiment":a_dist,"reference":b_dist,"paired_adverse_bp":blocks.evaluate(point),
                       "p95_delta_bp":difference(ea,ra),"gt20_delta":difference(a_dist["strict_exceedance"]["20"],
                                                                               b_dist["strict_exceedance"]["20"])}
        summaries[name]=output
    return summaries


def contribution(rows):
    known=[r for r in rows if r["resolved"]]
    positive=sorted(((r["daily_pnl"],r["day"]) for r in known if r["daily_pnl"]>0), key=lambda p:(-p[0],p[1]))
    negative=sorted((r["daily_pnl"],r["day"]) for r in known if r["daily_pnl"]<0)
    values={r["day"]:r["daily_pnl"] for r in known}
    net=fsum(values.values())
    gross=fsum(p for p,_ in positive)
    return {"net":net,"gross_positive":gross,"top_wins":{str(k):{"total":fsum(v for v,_ in positive[:k]),
              "gross_win_share":rate(fsum(v for v,_ in positive[:k]),gross),"dates":[d for _,d in positive[:k]]}
              for k in (1,3,5,10)},"top_losses":negative[:10],
            "drop_winners":{str(k):net-fsum(v for v,_ in positive[:k]) for k in (1,3,5)},
            "leave_one_day_out":{r["day"]:net-values.get(r["day"],0) for r in rows},
            "leave_one_month_out":{m:net-fsum(v for d,v in values.items() if d.startswith(m))
                                   for m in sorted({r["day"][:7] for r in rows})}}


def schedule_stability(rows,pairs,dates):
    result=[]
    groups=[("period",str(p),[d for d in dates if chronology(d)==p]) for p in dict.fromkeys(chronology(d) for d in dates)]
    groups += [("exclude_period",str(p),[d for d in dates if chronology(d)!=p]) for p in
               dict.fromkeys(chronology(d) for d in dates)]
    groups += [("month",p,[d for d in dates if d.startswith(p)]) for p in sorted({d[:7] for d in dates})]
    groups += [("exclude_month",p,[d for d in dates if not d.startswith(p)]) for p in sorted({d[:7] for d in dates})]
    for kind,p,schedule in groups:
        subset=set(schedule)
        chosen=[r for r in rows if r["day"] in subset]
        comparison=[r for r in pairs if r["day"] in subset]
        result.append({"scope":kind,"group":p,"book":book_performance(chosen),
                       "risk_30":path_metrics([r for r in chosen if r["admission"]],"30"),
                       "favorable_captured":sum(r["capture"].get("favorable") is True for r in chosen),
                       "paired":paired_summary(comparison,BlockSummary(schedule)) if pairs else None})
    return result


def book_keys():
    return product(BOOKS,SPREADS,SCENARIOS)


def sensitivity(primary,alternate,*,pricing=True):
    key="candidate_id" if pricing else "entry"
    matched=[(a,b) for a,b in zip(primary,alternate,strict=True) if a["admission"] and b["admission"]
             and a["admission"][key]==b["admission"][key]]
    resolved=[(a,b) for a,b in matched if a["resolved"] and b["resolved"]]
    return {"match_admitted":len(matched),"paired_resolved":len(resolved),
            "same_scheduled_signal_timestamps":all([x["entry"] for x in a["attempts"]]==[x["entry"] for x in b["attempts"]]
                                                    for a,b in zip(primary,alternate,strict=True)),
            "eligible_attempts_primary":sum(x["candidate_status"]=="eligible" for a in primary for x in a["attempts"]),
            "eligible_attempts_alternate":sum(x["candidate_status"]=="eligible" for a in alternate for x in a["attempts"]),
            "eligible_disagreements":sum((x["candidate_status"]=="eligible")!=(y["candidate_status"]=="eligible")
                                         for a,b in zip(primary,alternate,strict=True)
                                         for x,y in zip(a["attempts"],b["attempts"],strict=True)),
            "different_admission":sum(bool(a["admission"] or b["admission"]) for a,b in zip(primary,alternate,strict=True))-len(matched),
            "alternate_minus_primary":dist([b["daily_pnl"]-a["daily_pnl"] for a,b in resolved]),
            "paired_stop_delta":rate(sum((b["outcome"]["reason"]=="stop_loss")-(a["outcome"]["reason"]=="stop_loss")
                                         for a,b in resolved),len(resolved)),
            "paired_credit_delta":dist([b["admission"]["entry_credit_points"]-a["admission"]["entry_credit_points"]
                                       for a,b in matched])}


def worst_cases(rows):
    admitted=[r for r in rows if r["admission"]]
    def case(row):
        path=row["risk"].get("30",{})
        return {"date":row["day"],"entry":row["admission"]["entry"],"pnl":row["daily_pnl"],
                "exit":row["outcome"]["reason"] if row["outcome"] else row["unresolved_reason"],
                "observed_adverse_bp":path.get("adverse_bp"),"terminal_adverse_bp":path.get("terminal_adverse_bp"),
                "short_strike_penetrated":path.get("short_strike_penetrated")}
    losses=sorted((r for r in admitted if r["resolved"] and r["daily_pnl"]<0),key=lambda r:(r["daily_pnl"],r["day"]))
    adverse=sorted((r for r in admitted if "30" in r["risk"]),key=lambda r:(-r["risk"]["30"]["adverse_bp"],r["day"]))
    terminal=sorted(adverse,key=lambda r:(-r["risk"]["30"]["terminal_adverse_bp"],r["day"]))
    return {"largest_losses":[case(r) for r in losses[:10]],"largest_adverse_paths":[case(r) for r in adverse[:10]],
            "strongest_adverse_continuation":[case(r) for r in terminal[:10]],
            "stops_by_month":dict(Counter(r["day"][:7] for r in admitted if r["resolved"] and
                                        r["outcome"]["reason"]=="stop_loss"))}
