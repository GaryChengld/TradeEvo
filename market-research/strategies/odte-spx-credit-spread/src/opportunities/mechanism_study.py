"""MR018 diagnostics only. Run on the immutable MR017 admitted archive."""

from collections import Counter, defaultdict
from itertools import product
from math import fsum
from statistics import median

from chronological_source import BOOKS, SCENARIOS, SPREADS
from mechanism_accounting import accounting, accounting_tables, asymmetry, exact, period_groups
from mechanism_pairs import pair_suite
from mechanism_paths import market_diagnosis, market_summary
from mechanism_source import load, registered, write_run
from mechanism_timing import timing_suite
from pattern_discovery.stats import BlockSummary, chronology
from underlying_risk.source import fingerprints

CODE=("mechanism_source.py","mechanism_accounting.py","mechanism_paths.py","mechanism_pairs.py","mechanism_timing.py",
      "mechanism_study.py","mechanism_atlas.py","chronological_payoff.py","chronological_source.py",
      "feature_analysis/association.py","pattern_discovery/stats.py")


def grouped_books(data):
    groups=defaultdict(list)
    for key in sorted(data["books"]):
        view=data["books"][key]
        a=view["admission"]
        day=view["day"]
        ident=(day,a["entry"],"PUT",view["spread"]) if a else None
        raw=data["raw_paths"][ident] if a else {"status":None,"marks":{}}
        calculated=accounting(view,raw)
        forward=data["forward"][day,a["entry"],"PUT"]["paths"] if a else {}
        calculated["market"]=market_diagnosis(view,calculated,data["spx"][day],raw["marks"],data["closes"][day],forward)
        groups[key[1:]].append(calculated)
    if len(groups)!=18 or any(len(v)!=148 for v in groups.values()):
        raise ValueError("18 complete frozen book ledgers required")
    return groups


def choose(groups,paired,streams):
    label="E01","d10w10","baseline"
    primary=groups[label]
    stops=[r for r in primary if r["exit_reason"]=="stop_loss"]
    middle=median(r["stop_overshoot"] for r in stops)
    examples={}
    def pick(name,records,rank=lambda r:0):
        values=[(rank(r),r["day"],r) for r in records]
        examples[name]=min(values,key=lambda x:x[:2])[1] if values else None
    pick("01_largest_stop_overshoot",stops,lambda r:-r["stop_overshoot"])
    pick("02_typical_stop_overshoot",stops,lambda r:abs(r["stop_overshoot"]-middle))
    pick("03_earliest_immediate_continuation_stop",[r for r in stops if r["market"]["taxonomy"]=="P01_immediate_adverse"],
         lambda r:r["hold_minutes"])
    pick("04_latest_stop",stops,lambda r:-r["hold_minutes"])
    post=[r for r in stops if r["market"]["post_stop"].get("paths",{}).get("30")]
    for num,state,metric in (("05","substantial_recovery","favorable_points"),("06","continued_adverse","adverse_points")):
        pick(num+"_"+state,[r for r in post if r["market"]["post_stop"]["paths"]["30"][metric]>=10],
             lambda r:-r["market"]["post_stop"]["paths"]["30"][metric])
    spread=paired["spread|E01|d20w10|baseline"]
    both=[r for r in spread if r["both_resolved"]]
    pick("07_near_stop_far_win",[r for r in both if r["reference_reason"]=="stop_loss" and r["alternate_state"]=="win"])
    pick("08_far_loss_near_win",[r for r in both if r["alternate_state"]=="loss" and r["reference_state"]=="win"])
    pick("09_both_stop_different_payoff",[r for r in both if r["alternate_reason"]==r["reference_reason"]=="stop_loss"
                                         and abs(r["paired_net"])>=50],lambda r:-abs(r["paired_net"]))
    pick("10_both_win_different_payoff",[r for r in both if r["alternate_state"]==r["reference_state"]=="win"
                                        and abs(r["paired_net"])>=50],lambda r:-abs(r["paired_net"]))
    stress=paired["price|E01|d10w10|conservative"]
    pick("11_baseline_target_conservative_stop",[r for r in stress if r["reference_reason"]=="profit_target"
                                                 and r["alternate_reason"]=="stop_loss"])
    pick("12_earlier_conservative_stop",[r for r in stress if r["reference_reason"]==r["alternate_reason"]=="stop_loss"
                                        and r["deltas"]["exit_at"]<0])
    miss=streams["misplaced.jsonl.gz"]
    for num,k in (("13","same_episode"),("14","new_episode"),("15","nonqualifying")):
        pick(num+"_later_window_"+k,[r for r in miss if r["evolution_at_window_start"]==k])
    pick("16_successful_first_origin",[r for r in streams["selection-populations.jsonl.gz"] if r["relationship"]=="inside"])
    skip=streams["skipped-date-detail.jsonl.gz"]
    pick("17_skipped_profitable_reference",[r for r in skip if r["reference_pnl"]>0])
    pick("18_skipped_losing_reference",[r for r in skip if r["reference_pnl"]<0])
    timing=[r for r in streams["shared-date-timing.jsonl.gz"] if r["reference"]=="A" and
            r["partition"]=="both_different_timestamp"]
    pick("19_largest_lower_spot_timing_gain",[r for r in timing if r["context_delta"]["spot"]<0 and r["paired_delta"]>0],
         lambda r:-r["paired_delta"])
    pick("20_largest_shared_timing_deterioration",[r for r in timing if r["paired_delta"]<0],lambda r:r["paired_delta"])
    tail=[r for r in primary if r["entry"] is not None and "Jul" in chronology(r["day"]) and r["market"]["paths"]["30"]]
    pick("21_largest_mid_period_adverse",tail,lambda r:-r["market"]["paths"]["30"]["adverse_bp"])
    pick("22_unresolved_or_missing_path",[r for r in primary if r["entry"] is not None and
                                         (not r["resolved"] or not r["market"]["paths"]["30"])])
    return examples


def material(tables,pairs,market,opportunity,timing):
    base=tables["E01|d10w10|baseline"]["periods"]["all"]
    profit=base["payoff"]
    overshoot=-base["bridge"]["components"]["stop_overshoot_negative"]
    cost=profit["break_even_requirements"]["10"]["total_gap"]
    spread=pairs["spread|E01|d20w10|baseline"]
    price=pairs["price|E01|d10w10|conservative"]
    cadence=market["E01|d10w10|baseline"]["all"]
    return {"E01_break_even_gap":profit["break_even_requirements"]["0"]["total_gap"],"E01_plus_10_gap":cost,
            "M1_timing":{"evidence_type":"same_date_association_and_hindsight_cost",
                         "A_different_entry":timing["A"]["shared_different"],
                         "B_price_context":timing["B"]["comparable_context"],"hindsight_later":opportunity["hindsight_delta"]},
            "M2_position":{"evidence_type":"paired_association","resolved":spread["resolved_pairs"],
                           "d20w10_pair_delta":spread["resolved_pair_delta"],
                           "d20w10_schedule_bounds":spread["full_schedule_difference_bounds"],"periods":spread["periods"]},
            "M3_exit":{"evidence_type":"exact_accounting_and_observed_path",
                       "stop_reference_and_overshoot":base["bridge"]["components"],
                       "overshoot":overshoot,"share_of_plus_10_gap":overshoot/cost if cost else None,
                       "pre_stop_mark_support":cadence["stop_formation"]["pre_stop_mark_support"],
                       "supports":base["bridge"]["overshoot"]["n"],"mechanical_net":base["bridge"]["mechanical_accounting_sensitivity"]},
            "M4_pricing":{"evidence_type":"exact_scenario_arithmetic_and_lifecycle_association",
                          "scenario_difference":price["resolved_pair_delta"],"lifecycle":price["exit_lifecycle"]},
            "M5_state":{"evidence_type":"hindsight_overlaps","same_episode_start":opportunity["evolution"],
                        "first_qualifying_relationship":opportunity["first_qualifying_relationship"]},
            "M6_unidentified":{"evidence_type":"unidentified_incremental_causality",
                               "limits":["archived close marks","unknown intrabar order","reused exploratory dates",
                                         "overlapping timing, spread, stop and scenario mechanisms"]}}


def run():
    registered()
    data=load()
    groups=grouped_books(data)
    print("Reconciled admitted trades, mark sequences and observed risk",flush=True)
    by_date=defaultdict(list)
    for (day,t),row in data["signals"].items():
        by_date[day].append((t,row))
    data["signals_by_day"]={d:sorted(v) for d,v in by_date.items()}
    blocks=BlockSummary(data["dates"])
    ledger={"|".join(k):v for k,v in groups.items()}
    summaries=accounting_tables(ledger,data["prior_books"])
    main=("E01","d10w10","baseline")
    base=groups[main]
    pp=summaries["|".join(main)]["periods"]["all"]["payoff"]
    if (pp["admitted"],pp["resolved"],pp["wins"],pp["losses"])!=(124,121,72,49):
        raise ValueError("MR017 designated population differs")
    if Counter(r["exit_reason"] for r in base if r["resolved"])!=Counter(profit_target=64,stop_loss=43,deadline_liquidation=14):
        raise ValueError("MR017 designated exit profile differs")
    market={name:{p:market_summary(v) for p,v in period_groups(rows).items()} for name,rows in ledger.items()}
    details,pairs,index=pair_suite(groups,blocks)
    print("Computed accounting bridges and exact-entry pair tables",flush=True)
    timing,tables=timing_suite(data,groups,blocks)
    print("Reconciled frozen opportunity and timing diagnostics",flush=True)
    examples=choose(groups,index,timing)
    priority=material(summaries,pairs,market,tables["opportunity-formation.json"],tables["shared-date-summary.json"])
    asym={k:asymmetry(base,groups[k,"d10w10","baseline"]) for k in ("A","B")}
    windows=Counter((r["book"],r["spread"],r["pricing"],r["capture"].get("relationship","unknown"))
                    for r in data["books"].values())
    meta={"source":data["evidence"],"source_sha256":fingerprints(CODE),"dates":data["dates"],"scheduled":148,
          "mark_count":3552,"candidate_count":21312,"windows":4251,"robust_zones":567,"book_day_count":2664,
          "original_E01_admissions_per_book":124,"archived_option_mark_support":dict(Counter(
              r["status"] for r in data["raw_paths"].values())), "new_admissions":0,"repriced":0}
    tables.update({"accounting.json":summaries,"reference-expectancy-asymmetry.json":asym,
                   "market-paths.json":market,"exact-entry-pair-summary.json":pairs,
                   "opportunity-counts.json":[{"book":k[0],"spread":k[1],"price":k[2],"relationship":k[3],"dates":v}
                                              for k,v in windows.items()],
                   "mechanism-evidence.json":priority,"case-selection.json":examples})
    tapes=timing|{"trade-accounting-paths.jsonl.gz":[r for v in groups.values() for r in v],
                  "exact-entry-pairs.jsonl.gz":details}
    from mechanism_atlas import atlas
    return write_run(meta,tables,tapes,lambda root:atlas(root,data,groups,examples))


if __name__=="__main__":
    print(run())
