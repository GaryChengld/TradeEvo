"""MR030 Stage C, reusing exact MR021 contractual economics."""
from collections import defaultdict

from displacement_market import dist
from location_admission import frozen as original_admission_freeze
from location_formation_join import join_positions
from location_metrics import (book_row, correct_family, paired, paired_prices, performance, share,
                              summarize_pair, verdict)
from pattern_discovery.stats import chronology
from post_entry_lifecycle import SCENARIOS
from practical_source import rows
from sequential_selection_market import REFS
from sequential_selection_source import MR021, open_receipt

ARCHIVED = {"C-E02":"E02","C-A":"A","C-B":"B"}
PAYOFF = ("joint_resolved_25","common_schedule_110","schedule_mean_15","positive_ci",
          "paired_bound_15","payoff_holm","conservative_positive")


def economic_summary(rows):
    p=performance(rows)
    outcomes=[r["outcome"]["exit_event"] for r in rows if r["position"] and r["outcome"]["resolved"]]
    return p | {"mae":dist([r["mae_dollars"] for r in outcomes]),
                "mfe":dist([r["mfe_dollars"] for r in outcomes]),
                "scheduled_contribution_known":share(p["known_net"],p["scheduled"]),
                "scheduled_contribution_bounds":[share(p[k],p["scheduled"]) if p[k] is not None else None
                                                for k in ("low","high")]}


def economics(dates,active,causal,risk,blocks):
    projected, pm, _=join_positions(dates,causal,risk)
    _, am, commit=original_admission_freeze()
    a, m=open_receipt(MR021,"analysis-receipt.json")
    if m["admission_commit"]!=commit or m["admission_hashes"]!=am["outputs_sha256"]:
        raise ValueError("MR021 economics does not descend from exact reference admissions")
    calendar=set(blocks.dates)
    outcomes={}
    for r in rows(a,m,"books.jsonl.gz"):
        if r["book"] in ARCHIVED:
            b=ARCHIVED[r["book"]]
            if r["day"] in calendar:
                k=(b,r["scenario"],r["day"])
                if k in outcomes:
                    raise ValueError("duplicate frozen reference outcome")
                outcomes[k]=r
    if len(outcomes)!=128*len(REFS)*len(SCENARIOS):
        raise ValueError("original references no longer cover the common calendar")
    books=defaultdict(list)
    supplied=[]
    for b,g in active.items():
        for r in g:
            day,at=r["day"],r["entry"]
            p=projected[day,at] if r["id"] else None
            if p and p["id"]!=r["id"]:
                raise ValueError("economic join candidate identity differs")
            for scenario in SCENARIOS:
                if b=="E03":
                    schedule={k:r[k] for k in ("day","book","side","role","admission","status")}
                    x=book_row(schedule,scenario,p["position"],p["pricing"][scenario],causal[day,at],
                               risk[day,at],p["opportunity"]) if p else book_row(schedule,scenario)
                else:
                    x=outcomes[b,scenario,day]
                    if x["admission"]!=r["admission"] or x["status"]!=r["status"]:
                        raise ValueError("original archived reference schedule changed")
                    if p and (p["position"],p["pricing"][scenario])!=(x["position"],x["outcome"]):
                        raise ValueError("reference PCV2 geometry or lifecycle differs")
                books[b,scenario].append(x)
                supplied.append({"book":b,"day":day,"scenario":scenario,"entry":at,"id":r["id"],"state":x["state"],
                                 "pnl":x["pnl"],"contractual_low":x["low"],"contractual_high":x["high"],
                                 "position":p["position"] if p else None,"outcome":x["outcome"]})
    per_book={b:{s:economic_summary(books[b,s]) for s in SCENARIOS} for b in active}
    comparisons, pairing_data, by_date = {},{},[]
    for ref in REFS:
        paired_summary={}
        for s in SCENARIOS:
            a,b=books["E03",s],books[ref,s]
            pp=[paired(x,y) for x,y in zip(a,b,strict=True)]
            paired_summary[s]=summarize_pair(pp,blocks)
            paired_summary[s]["shared_admitted"]=summarize_pair([r for r in pp if r["both"]],blocks)
            by_date.extend(r|{"reference":ref,"scenario":s} for r in pp)
        comparisons[ref]=paired_summary
        inherited_risk=paired_prices(books["E03","baseline"],books[ref,"baseline"],blocks)["all"]["15"]
        # MR030 uses only the inherited economic fields. Do not run a second risk family.
        inherited_risk["mean_delta"]["holm_p"]=None
        pairing_data[ref]={"payoff":paired_summary["baseline"],"conservative":paired_summary["conservative"],
                           "risk":inherited_risk}
    correct_family([comparisons[r]["baseline"]["complete_case"] for r in REFS])
    baseline=books["E03","baseline"]
    periods=[performance([r for r in baseline if chronology(r["day"])==p]) for p in sorted({chronology(d) for d in calendar})]
    v=verdict(per_book["E03"]["baseline"],periods,pairing_data)
    absolute=v["absolute"]
    relative={ref:{key:v["comparison"][ref][key] for key in PAYOFF} for ref in REFS}
    support=all(absolute[k] for k in ("resolved_40","dates_35","assessed_90pct")) and all(
        r["joint_resolved_25"] and r["common_schedule_110"] for r in relative.values())
    all_pass=all(absolute.values()) and all(all(r.values()) for r in relative.values())
    progression={"status":"INSUFFICIENT SUPPORT" if not support else "PASS" if all_pass else "FAIL",
                 "absolute":absolute,"relative":relative,"support":support}
    return ({"books":per_book,"comparisons":comparisons,"progression":progression,
             "PCV2_archive_hash":pm["outputs_sha256"]["positions.jsonl.gz"],
             "reference_admission_commit":commit},supplied,by_date)
