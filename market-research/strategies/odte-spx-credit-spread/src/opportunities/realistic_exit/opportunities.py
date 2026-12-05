"""Summarize eligibility, robust-zone coverage and exact opportunity turnover."""

from collections import Counter, defaultdict

from feature_analysis.association import quantiles
from pattern_discovery.stats import ROBUST, share
from phase1.data import clock

BASELINES = (("A","B"),("B","C"),("C","D-inclusive"),("D-inclusive","D"),("A","D"),("Original-union","D"))


def tally_days(rows):
    grouped = defaultdict(list)
    columns = ("policy_key","clock","side","scope")
    for r in rows:
        grouped[tuple(r[k] for k in columns)].append(r)
    report = []
    for key, group in grouped.items():
        totals = {k:sum(r[k] for r in group) for k in ("scheduled","assessable","paired","favorable","robust",
                                                       "robust_zones","stable_zones")}
        report.append({**dict(zip(columns,key)),**totals,"opened_days":len(group),
                       "assessable_days":sum(r["assessable"]>0 for r in group),
                       "paired_days":sum(r["paired"]>0 for r in group),
                       "robust_days":sum(r["robust"]>0 for r in group),
                       "stable_days":sum(r["stable_zones"]>0 for r in group),
                       "two_nonoverlap_days":sum(r["two"] for r in group),
                       "favorable_rate":share(totals["favorable"],totals["assessable"]),
                       "robust_rate_paired":share(totals["robust"],totals["paired"]),
                       "robust_rate_assessable":share(totals["robust"],totals["assessable"]),
                       "first_robust_seconds":quantiles([r["first_robust"] for r in group]),
                       "first_stable_seconds":quantiles([r["first_stable"] for r in group])})
    return report


def underlying_id(row):
    return row["candidate_id"].rsplit("/",1)[0]


def joint_class(group,time):
    labels = [r["clocks"][time]["class"] for r in group]
    precedence = (*ROBUST,"baseline_only_failure","baseline_only_uncertain","unfavorable","unassessable")
    return next(name for name in precedence if name in labels)


def accumulate(rows,zones,args,values,changes,comparators):
    groups = defaultdict(dict)
    for r in rows:
        groups[r["policy_key"]][underlying_id(r)] = r
    for scope,cutoff in (("primary",clock(args["entry_end"])),("core",clock(args["core_end"]))):
        for clock_ in ("0","15"):
            zone_sets = defaultdict(list)
            for z in zones:
                if z["scope"]==scope and z["clock"]==clock_ and z["stable"]:
                    zone_sets[z["policy_key"],z["side"]].append({s.rsplit("/",1)[0] for s in z["candidate_ids"]})
            for base,new in BASELINES:
                for ident,row in groups[new].items():
                    if row["entry_second"]>=cutoff:
                        continue
                    original = ([groups[tag][ident] for tag in ("A","Legacy")]
                                if base=="Original-union" else [groups[base][ident]])
                    a = joint_class(original,clock_)
                    b = row["clocks"][clock_]["class"]
                    for side in (row["side"],"ALL"):
                        c = changes[scope,clock_,side,base,new]
                        c["candidate_count"] += 1
                        c["original_robust"] += a in ROBUST
                        c["new_robust"] += b in ROBUST
                        c["retained"] += a in ROBUST and b in ROBUST
                        c["lost"] += a in ROBUST and b not in ROBUST
                        c["lost_unassessable"] += a in ROBUST and b=="unassessable"
                        c["gained"] += a not in ROBUST and b in ROBUST
                        c["changed_class"] += a!=b
                for side in ("PUT","CALL","ALL"):
                    sides = (side,) if side!="ALL" else ("PUT","CALL")
                    first = [z for s in sides for z in zone_sets[base,s]]
                    last = [z for s in sides for z in zone_sets[new,s]]
                    combined = {u for z in last for u in z}
                    overlap = sum(bool(z & combined) for z in first)
                    changes[scope,clock_,side,base,new].update(
                        {"original_stable_zones":len(first),"new_stable_zones":len(last),"overlapping_original_zones":overlap})
            for tag,identities in groups.items():
                for ident,r in identities.items():
                    if r["entry_second"]>=cutoff:
                        continue
                    scenario = r["clocks"][clock_]
                    for price in ("baseline","conservative"):
                        bucket = scenario[price]
                        event = bucket["event"]
                        if bucket["status"]!="unassessable":
                            for side in (r["side"],"ALL"):
                                values[scope,clock_,side,tag,price].append((event,scenario["class"] in ROBUST))
                        if tag=="D":
                            other = groups["D-inclusive"][ident]["clocks"][clock_][price]
                            for side in (r["side"],"ALL"):
                                target = comparators[scope,clock_,side,price]
                                target["candidates"] += 1
                                target["assessment_changed"] += bucket["status"]!=other["status"]
                                left, right = event, other["event"]
                                key = lambda e: (e["exit_second"],e["reason"],e["net_pnl_dollars"]) if e else None
                                target["events_changed"] += key(left)!=key(right)
                                if right and right["reason"]=="stop_loss":
                                    target["inclusive_exact_stop"] += right["debit_points"]==2*other["credit_points"]


def summarize_changes(change,comparator,values):
    turnover, stop, events = [],[],[]
    for (scope,clock_,side,base,new), counts in change.items():
        turnover.append({"scope":scope,"clock":clock_,"side":side,"reference":base,"candidate":new,**counts,
                         "retention_rate":share(counts["retained"],counts["original_robust"])})
    for (scope,clock_,side,price), counts in comparator.items():
        stop.append({"scope":scope,"clock":clock_,"side":side,"pricing":price,**counts})
    for (scope,clock_,side,policy,price), group in values.items():
        for subset in ("assessed","robust_paired"):
            rows = [r for r,b in group if subset=="assessed" or b]
            events.append({"scope":scope,"clock":clock_,"side":side,"policy_key":policy,"pricing":price,
                           "population":subset,"count":len(rows),
                           **{k:quantiles([r[k] for r in rows]) for k in ("net_pnl_dollars","mae_dollars","mfe_dollars","hold_minutes")},
                           "short_strike_bar_breach":sum(r["strike"]["bar"] is True for r in rows),
                           "short_strike_close_breach":sum(r["strike"]["close"] is True for r in rows),
                           "breach_support":sum(r["strike"]["bar"] is not None for r in rows)})
    return turnover,stop,events
