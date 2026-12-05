"""Report modeled performance, afternoon exposure and controlled policy differences."""

from collections import Counter, defaultdict
from statistics import mean

from feature_analysis.association import quantiles
from pattern_discovery.stats import share
from phase1.data import clock
from run_mr005 import variants_with_controls
from signal_experiments.metrics import chronological_pnl, paired_daily
from .replay import BOOK

CONTRASTS = (("A","B"),("B","C"),("C","D-inclusive"),("D-inclusive","D"),("A","D"),("Legacy","D"))


def key(r):
    return tuple(r[k] for k in BOOK)


def group_per_book(records):
    groups = defaultdict(list)
    for r in records:
        groups[key(r)].append(r)
    return groups


def payoff(values):
    wins,losses = [x for x in values if x>0],[-x for x in values if x<0]
    win, loss = mean(wins) if wins else None,mean(losses) if losses else None
    return {"assessed":len(values),"wins":len(wins),"losses":len(losses),"ties":len(values)-len(wins)-len(losses),
            "win_rate":share(len(wins),len(values)),"average_win":win,"average_loss":loss,
            "win_loss_ratio":win/loss if win and loss else None,
            "break_even_win_rate_non_tie":loss/(win+loss) if win and loss else None,
            "profit_factor":share(sum(wins),sum(losses)),"net_expectancy":share(sum(values),len(values)),
            "estimated_net_pnl":sum(values)}


def book_summary(days, records):
    trades = [r for r in records if r["resolved"]]
    outcomes = [r["outcome"] for r in trades]
    _, drawdown, streak = chronological_pnl(trades)
    counters = Counter(r["reason"] for r in outcomes)
    result = payoff([r["net_pnl_dollars"] for r in outcomes])
    sums = Counter()
    decisions = Counter()
    for r in days:
        sums.update({k:r[k] for k in ("label_assessable_trades","robust_hits","stable_hits","eligible_robust",
                                      "eligible_stable","stable_zones","zones_hit")})
        decisions.update(r["attempt_decisions"])
    return {"trades":len(records),"trading_days":sum(r["trades"]>0 for r in days),"zero_trade_days":sum(r["trades"]==0 for r in days),
            "unresolved_exits":len(records)-len(trades),"unresolved_days":sum(r["unresolved"]>0 for r in days),
            "maximum_drawdown":drawdown,"maximum_consecutive_losses":streak,
            "assessed_day_pnl":quantiles([r["day_pnl"] for r in days]),"pnl_floor":sum(r["pnl_floor"] for r in days),
            "pnl_ceiling":sum(r["pnl_ceiling"] for r in days),"exit_reasons":dict(counters),
            "profit_target_rate":share(counters["profit_target"],len(trades)),"stop_rate":share(counters["stop_loss"],len(trades)),
            "stop_overshoot":quantiles([r["risk"]["stop_overshoot_dollars"] for r in records]),
            "attempt_decisions":dict(decisions),"trade_robust_precision":share(sums["robust_hits"],sums["label_assessable_trades"]),
            "trade_robust_coverage":share(sums["robust_hits"],sums["eligible_robust"]),
            "trade_stable_coverage":share(sums["stable_hits"],sums["eligible_stable"]),
            "zone_coverage":share(sums["zones_hit"],sums["stable_zones"]),**sums,**result,
            **{k:quantiles([r[k] for r in outcomes]) for k in ("net_pnl_dollars","mae_dollars","mfe_dollars","hold_minutes")}}


def afternoon(records):
    vals = [r["risk"] for r in records]
    later = [r["incremental_after_13"] for r in vals if r["incremental_after_13"] is not None]
    late_spot = [r["afternoon_strike"] for r in vals if r["afternoon_strike"] is not None]
    striking = [r["strike"] for r in vals]
    ns = lambda coll,k: sum(r[k] is not None for r in coll)
    known = lambda coll,k: sum(r[k] is True for r in coll)
    return {"positions":len(records),
            **{f"open_at_{t//3600:02d}":sum(r["open_at"][str(t)] for r in vals)
               for t in (clock("12:00"),clock("13:00"),clock("14:00"))},
            "at_deadline_proxy":sum(r["proxy_exit"] or r["unresolved_cutoff"] for r in vals),
            "proxy_exit":sum(r["proxy_exit"] for r in vals),"unresolved_at_cutoff":sum(r["unresolved_cutoff"] for r in vals),
            "after_13_pair_support":len(later),"profit_after_13":sum(x for x in later if x>0),
            "loss_after_13":sum(x for x in later if x<0),"net_after_13":sum(later),
            "added_mae_after_13":quantiles([r["added_mae_after_13"] for r in vals]),
            "checkpoint_adverse_after_13":quantiles([r["checkpoint_adverse_after_13"] for r in vals]),
            "stop_after_13":sum(r["stop_after_13"] for r in vals),"stop_after_14":sum(r["stop_after_14"] for r in vals),
            "afternoon_bar_strike_breaches":known(late_spot,"bar"),"afternoon_close_strike_breaches":known(late_spot,"close"),
            "afternoon_strike_support":ns(late_spot,"bar"),"bar_strike_breaches":known(striking,"bar"),
            "strike_support":ns(striking,"bar"),"gamma":{str(t//3600):{"requested":sum(str(t) in r.get("gamma",{}) for r in records),
                        **quantiles([r.get("gamma",{}).get(str(t)) for r in records])}
                                            for t in (clock("13:00"),clock("14:00"),clock("15:00"))}}


def summarize(all_days,trades,anchors,blocks,config,core_end):
    _, controls = variants_with_controls(config)
    by_book = group_per_book(trades)
    original_anchored = group_per_book(anchors)
    by_day = defaultdict(list)
    for r in all_days:
        by_day[key(r),r["scope"]].append(r)
    performance,risk,fixed,same_delta,chrono_delta = [],[],[],[],[]
    for (tags,scope), days in by_day.items():
        m = {"scope":scope,**dict(zip(BOOK,tags))}
        records = by_book[tags]
        if scope=="core":
            records = [r for r in records if r["entry"]<core_end]
        values = book_summary(days,records)
        if tags[0] in controls:
            control = (controls[tags[0]],*tags[1:])
            values["paired_vs_time_control"] = paired_daily(days,by_day[control,scope],blocks)
        performance.append({**m,**values})
        risk.append({**m,**afternoon(records)})
        if scope=="primary":
            actual = original_anchored[tags]
            assessed = [r for r in actual if r["event"]]
            paired = [r for r in assessed if r["old_event"]]
            differences = [r["event"]["net_pnl_dollars"]-r["old_event"]["net_pnl_dollars"] for r in paired]
            fixed.append({**m,"original_entries":len(actual),"unresolved_new":len(actual)-len(assessed),
                          "paired_support":len(paired),"paired_delta_total":sum(differences),
                          "paired_delta":quantiles(differences),
                          "reference_unresolved":sum(r["old_event"] is None for r in actual),
                          "exit_reasons":dict(Counter(r["event"]["reason"] for r in assessed)),
                          **payoff([r["event"]["net_pnl_dollars"] for r in assessed])})
        for a,b in CONTRASTS:
            if tags[3]!=b:
                continue
            previous = (*tags[:3],a,*tags[4:])
            base_days = by_day[previous,scope]
            after = by_book[tags]
            prior = by_book[previous]
            new_ids = {(r["day"],r["entry"]) for r in after if scope=="primary" or r["entry"]<core_end}
            old_ids = {(r["day"],r["entry"]) for r in prior if scope=="primary" or r["entry"]<core_end}
            effects = paired_daily(days,base_days,blocks)
            chrono_delta.append({**m,"reference":a,"new_entries":len(new_ids-old_ids),"lost_entries":len(old_ids-new_ids),
                                 "subtotal_delta":sum(r["assessed_pnl"] for r in days)-sum(r["assessed_pnl"] for r in base_days),
                                 **effects})
            if scope=="primary":
                aa={(r["day"],r["entry"]):r for r in original_anchored[previous]}
                bb={(r["day"],r["entry"]):r for r in original_anchored[tags]}
                if aa.keys()!=bb.keys():
                    raise ValueError("same-entry anchored samples differ")
                finite = [(old,bb[k]) for k,old in aa.items() if old["event"] and bb[k]["event"]]
                delta = [right["event"]["net_pnl_dollars"]-left["event"]["net_pnl_dollars"] for left,right in finite]
                same_delta.append({**m,"reference":a,"anchor_count":len(aa),"paired_support":len(finite),
                                   "delta_total":sum(delta),"delta_distribution":quantiles(delta),
                                   "earlier_exits":sum(r["event"]["exit_second"]<l["event"]["exit_second"] for l,r in finite),
                                   "later_exits":sum(r["event"]["exit_second"]>l["event"]["exit_second"] for l,r in finite)})
    return performance,risk,fixed,same_delta,chrono_delta
