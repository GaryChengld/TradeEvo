"""Population distributions and session-weighted formation comparisons."""

from collections import Counter, defaultdict
from statistics import mean

from feature_analysis.association import quantiles
from feature_analysis.inputs import segment
from pattern_discovery.stats import ROBUST, holm, share
from .audit import FIELDS, book_key
from .structure import HORIZONS, SEQUENCES, signed

STRUCTURE_FIELDS = ("near_boundary_bp", "return_5m_bp", "return_15m_bp", "return_30m_bp",
                    "range_15m_bp", "close_minus_vwap_bp", "vwap_change_15m_bp", "efficiency_15m")


def market_summary(pop, ctx, outcomes):
    groups = defaultdict(list)
    for r in pop:
        for scope in (("primary","core") if r["entry"]<39600 else ("primary",)):
            groups[r["side"],r["population"],scope].append(r)
    tables = []
    for (side,population,scope), group in groups.items():
        groups_at = {(r["day"],r["entry"]) for r in group}
        feats = [ctx[key] for key in groups_at]
        opening = Counter(f["offsets"]["0"]["opening_state"] for f in feats)
        tags = {name: {"yes": sum(f["families"][name] is True for f in feats),
                       "known": sum(f["families"][name] is not None for f in feats)} for name in SEQUENCES}
        for h in map(str,HORIZONS):
            markets = [signed(outcomes[r["day"],r["entry"]][h],side,r["short"])
                       for r in group if h in outcomes[r["day"],r["entry"]]]
            distinct = [signed(outcomes[key][h],side) for key in groups_at if h in outcomes[key]]
            vals = {name:quantiles([f["offsets"]["0"][name] for f in feats]) for name in STRUCTURE_FIELDS}
            tables.append({"side":side,"population":population,"scope":scope,"lookahead_minutes":h,
                           "cells":len(group),"timestamps":len(groups_at),"days":len({r["day"] for r in group}),
                           "opening_coverage":dict(opening),"families":tags,"structure":vals,
                           "observed_cell_horizon":len(markets),"observed_timestamp_horizon":len(distinct),
                           "missing_timestamp_horizon":len(groups_at)-len(distinct),
                           **{k:quantiles([a[k] for a in distinct]) for k in ("signed_return_bp","adverse_bp","favorable_bp",
                                                                               "adverse_minutes","favorable_minutes")},
                           "strike_support":sum(m["strike_penetrated"] is not None for m in markets),
                           "penetrated_bars":sum(m["strike_penetrated"] is True for m in markets),
                           "penetrated_close":sum(m["strike_close_penetrated"] is True for m in markets),
                           "closest_strike_points":quantiles([a["closest_strike_points"] for a in markets])})
    return tables


def formation(pop, ctx, forward, blocks):
    results = []
    for clock in ("0","15"):
        for side in ("PUT","CALL"):
            rows = [r for r in pop if r["side"]==side]
            for scope in ("primary","core"):
                focal = [r for r in rows if scope=="primary" or r["entry"]<39600]
                for refined in (False,True):
                    for event in ("near_boundary","or_inside",*SEQUENCES):
                        strata = defaultdict(lambda: [[],[]])
                        cell_count = Counter()
                        for r in focal:
                            state = r["clock_statuses"][clock]
                            case = state["class"]
                            assessed = all(state[name]["status"]!="unassessable" for name in ("baseline","conservative"))
                            c = ctx[r["day"],r["entry"]]
                            f = c["offsets"]["0"]
                            if event=="near_boundary":
                                value = f["near_boundary_bp"]
                                flag = value <= 5 if value is not None else None
                            elif event=="or_inside":
                                value = f["or_position"]
                                flag = value=="inside" if value is not None else None
                            else:
                                flag = c["families"][event]
                            cell_count["scheduled"] += 1
                            cell_count["unknown_feature"] += flag is None
                            if flag is None or not assessed:
                                continue
                            base = (r["day"],segment(r["entry"]),r["spread"],r["policy"])
                            if refined:
                                credit = state["baseline"]["credit_points"]
                                if credit is None:
                                    continue
                                base += (sum(credit>x for x in (.30,.60,1.0)), int(r["expiry_minutes"]//15))
                            path = forward[r["day"],r["entry"]].get("30")
                            path_outcome = signed(path,side) if path else {}
                            model = state["baseline"]["event"]["net_pnl_dollars"]
                            strata[base][0 if flag else 1].append((case in ROBUST,path_outcome.get("signed_return_bp"),
                                                                 path_outcome.get("adverse_bp"),model,model>0))
                        by_day = defaultdict(list)
                        main = [v for v in strata.values()]
                        for key,(a,b) in strata.items():
                            if not a or not b:
                                continue
                            delta = []
                            for index in range(5):
                                av,bv = [x[index] for x in a if x[index] is not None], [x[index] for x in b if x[index] is not None]
                                delta.append(mean(av)-mean(bv) if av and bv else None)
                            by_day[key[0]].append(delta)
                        effects = []
                        for i in range(5):
                            dates = {d: mean(s[i] for s in group if s[i] is not None) for d,group in by_day.items()
                                     if any(s[i] is not None for s in group)}
                            effects.append(blocks.paired(dates))
                        a_total = sum(len(a) for a,_ in main)
                        a_good = sum(sum(x[0] for x in a) for a,_ in main)
                        b_total = sum(len(b) for _,b in main)
                        b_good = sum(sum(x[0] for x in b) for _,b in main)
                        results.append({"clock":clock,"side":side,"scope":scope,"event":event,
                                        "reference":"plus_credit_expiry" if refined else "time_configuration",
                                        **cell_count,"tagged_assessable":a_total,"comparison_assessable":b_total,
                                        "tagged_robust":a_good,"tagged_precision":share(a_good,a_total),
                                        "robust_coverage_on_known":share(a_good,a_good+b_good),
                                        "common_tagged":sum(len(a) for a,b in main if a and b),
                                        "common_strata":sum(bool(a and b) for a,b in main),
                                        **effects[0],"signed_return_30m":effects[1],"adverse_30m":effects[2],
                                        "baseline_pnl":effects[3],"baseline_win":effects[4]})
    holm([r for r in results if r["scope"]=="primary" and r["clock"]=="0"
          and r["reference"]=="time_configuration" and r["event"] in SEQUENCES])
    return results


def payoff(stats):
    by_book = defaultdict(list)
    output = []
    for trade in stats:
        by_book[book_key(trade)].append(trade)
    for tags, group in by_book.items():
        for scope in ("primary","core"):
            rows = [r for r in group if scope=="primary" or r["entry"]<39600]
            metrics = {**dict(zip(FIELDS,tags)),"scope":scope,"side":group[0]["side"],"entries":len(rows)}
            subsets = defaultdict(list)
            for r in rows:
                subsets["all","all"].append(r)
                subsets["exit",r["event"]["reason"] if r["event"] else "unassessable_exit"].append(r)
                subsets["P&L",r["status"]].append(r)
                subsets["label",r["retrospective_class"] or "unassessable"].append(r)
            for (group_type,category), events in subsets.items():
                resolved = [r for r in events if r["event"]]
                pnl = [r["event"]["net_pnl_dollars"] for r in resolved]
                wins, losses = [x for x in pnl if x>0], [-x for x in pnl if x<0]
                output.append({**metrics,"group":group_type,"category":category,"count":len(events),
                               "assessed":len(pnl),"total_pnl":sum(pnl),"expectancy":mean(pnl) if pnl else None,
                               "win_rate_non_tie":share(len(wins),len(wins)+len(losses)),
                               "break_even_win_rate":mean(losses)/(mean(wins)+mean(losses)) if wins and losses else None,
                               "average_win":mean(wins) if wins else None,"average_loss":mean(losses) if losses else None,
                               "profit_factor":share(sum(wins),sum(losses)),
                               "assessed_pnl":quantiles(pnl),
                               "hold_minutes":quantiles([r["event"]["hold_minutes"] for r in resolved]),
                               "stop_overshoot":quantiles([r["stop_overshoot_dollars"] for r in events]),
                               "entry_credit":quantiles([r["credit"] for r in events]),
                               "strike_distance":quantiles([r["short_distance"] for r in events]),
                               "descriptors":{key:{"yes":sum(r["descriptors"][key] is True for r in events),
                                                  "known":sum(r["descriptors"][key] is not None for r in events)}
                                              for key in events[0]["descriptors"]}})
    return output
