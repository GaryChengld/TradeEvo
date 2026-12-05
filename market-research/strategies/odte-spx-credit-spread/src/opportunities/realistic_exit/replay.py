"""Replay archived signals under independent exit policies and reconcile old books."""

from collections import Counter, defaultdict
from itertools import product
from math import isclose

from morning.zones import compatible_groups, has_two
from pattern_discovery.stats import ROBUST
from phase1.data import clock
from run_mr005 import as_references, variants_with_controls
from signal_experiments.engine import book_inputs, orders, simulate
from signal_experiments.identification import daily_variant, signal_day
from .valuation import candidate_rows, compact_risk, find_paths, gamma_marks, penetration

BOOK = ("variant","side","spread","policy_key","clock","pricing","cap")


def mark_zones(day, rows, time, key, *, annotate=False):
    out, trades = [], []
    for side in ("PUT","CALL"):
        members = [{"entry":r["entry_second"],"spread":r["spread"],"policy":r["policy"],"row":r}
                   for r in rows if r["side"]==side and (r["clocks"][time]["class"]=="robust"
                   or r["clocks"][time]["class"] in ROBUST)]
        for idx, cluster in enumerate(compatible_groups(members),1):
            slots = sorted({r["entry"] for r in cluster})
            identity = f"{day}/{time}/{key}/{side}/{idx}"
            ids = []
            for r in cluster:
                row = r["row"]
                v = row["clocks"][time]
                if annotate:
                    v["class"] = "stable_robust" if len(slots)>1 else "isolated_robust"
                ids.append(row["candidate_id"])
                trades.append({**r,"zone":identity,"baseline":v["baseline"]["event"],
                               "conservative":v["conservative"]["event"]})
            out.append({"day":day,"side":side,"clock":time,"policy_key":key,"zone_id":identity,
                        "stable":len(slots)>1,"start":slots[0],"end":slots[-1],"n":len(slots),"candidate_ids":ids})
    return out,trades


def day_opportunities(day, rows, policies, clocks, bounds):
    zones_out, reports, zones_by_policy = [], [], {}
    for key in [p.key for p in policies]+["Original-union"]:
        pool = [r for r in rows if r["policy_key"]==key or key=="Original-union" and r["policy_key"] in ("A","Legacy")]
        for time in clocks:
            for scope, end in bounds:
                focal = [r for r in pool if r["entry_second"]<end]
                zones, accepted = mark_zones(day,focal,time,key,annotate=scope=="primary" and key!="Original-union")
                if scope=="primary":
                    zones_by_policy[key,time] = zones
                zones_out += [{**r,"scope":scope} for r in zones]
                for side in ("PUT","CALL","ALL"):
                    choices = [r for r in focal if side=="ALL" or r["side"]==side]
                    spans = [z for z in zones if side=="ALL" or z["side"]==side]
                    stable = [z for z in spans if z["stable"]]
                    robust = [r for r in accepted if side=="ALL" or r["row"]["side"]==side]
                    assess = [r for r in choices if r["clocks"][time]["baseline"]["status"]!="unassessable"]
                    paired = [r for r in assess if r["clocks"][time]["conservative"]["status"]!="unassessable"]
                    reports.append({"day":day,"clock":time,"policy_key":key,"scope":scope,"side":side,
                                    "scheduled":len(choices),"assessable":len(assess),"paired":len(paired),
                                    "favorable":sum(r["clocks"][time]["baseline"]["status"]=="favorable" for r in choices),
                                    "robust":len(robust),"robust_zones":len(spans),"stable_zones":len(stable),
                                    "first_robust":min((r["entry"] for r in robust),default=None),
                                    "first_stable":min((r["start"] for r in stable),default=None),
                                    "two":has_two(robust,robust=True)})
    return zones_out,reports,zones_by_policy


def check_ledger(book, archived):
    if len(book)!=len(archived):
        raise ValueError("archived book admission count changed")
    for a,b in zip(book,archived,strict=True):
        if any(a[k]!=b[k] for k in ("candidate_id","entry","origin","resolved")):
            raise ValueError(f"archived book admission changed for {b['candidate_id']}")
        if a["resolved"] and (a["outcome"]["reason"]!=b["outcome"]["reason"]
                or not isclose(a["outcome"]["net_pnl_dollars"],b["outcome"]["net_pnl_dollars"],rel_tol=0,abs_tol=1e-10)):
            raise ValueError(f"archived book payoff changed {b['candidate_id']}")


def same_entries(reference, book, meta):
    result = []
    for old in reference:
        candidate = book[old["entry"]]
        frame = candidate["clocks"][old["clock"]][old["pricing"]]
        event = frame["event"] if frame["status"]!="unassessable" else None
        if any(candidate[k]!=old[k] for k in ("short","long")) or not isclose(frame["credit_points"],old["credit_points"],
                                                                            rel_tol=0,abs_tol=1e-10):
            raise ValueError("same-entry changed a strike or credit")
        result.append({**meta,"entry":old["entry"],"anchor_id":old["candidate_id"],"candidate_id":candidate["candidate_id"],
                       "old_event":old["outcome"],"event":event,"retrospective_class":candidate["clocks"][old["clock"]]["class"]})
    return result


def interpret(date, profile, candidates, feature, cfg, pricing, study, policies, calculator, archive):
    grid,close,forced,marks,quotes,paths,requests = find_paths(profile,candidates,pricing,policies,calculator)
    rows, scenarios = candidate_rows(candidates,paths,pricing,policies,close,forced)
    start,core,end = map(clock,(study["entry_start"],study["core_end"],study["entry_end"]))
    bounds = (("primary",end),("core",core))
    zones,opps,zone_lookup = day_opportunities(date,rows,policies,cfg["clocks"],bounds)
    variants,_ = variants_with_controls(cfg)
    ticks = sorted(feature)
    labels = {t:feature[t]["pattern"] for t in ticks}
    tick_walk = sorted(r["at"] for r in grid.values() if start<=r["at"])
    scheduled = {}
    for name,side,target,delay,persistent in variants:
        all_signals = orders(ticks,labels,target,delay,persistent,episode=False,end=end)
        rearmed = orders(ticks,labels,target,delay,persistent,episode=True,end=end)
        scheduled[name] = all_signals,rearmed,as_references(all_signals,ticks,labels,target,delay)
    by_book = defaultdict(dict)
    focal = defaultdict(list)
    breaches = {}
    for row in rows:
        by_book[row["side"],row["spread"],row["policy_key"]][row["entry_second"]] = row
        focal[row["policy_key"]].append(row)
        for val in row["clocks"].values():
            for price in scenarios:
                event = val[price]["event"]
                if event and val[price]["status"]!="unassessable":
                    key = (row["entry_second"],event["exit_second"],row["side"],row["short"])
                    if key not in breaches:
                        breaches[key] = penetration(grid,*key)
                    event["strike"] = breaches[key]
    ledger, book_days, signals, paired = [],[],[],[]
    multiplier = pricing["contract_multiplier"]
    risks = {}
    for policy in policies:
        cutoff = policy.cutoff(close)
        tapes = {(side,spread,time,price):book_inputs(by_book[side,spread,policy.key],time,price,start,end,cutoff)
                 for side,spread,time,price in product(("PUT","CALL"),cfg["spreads"],cfg["clocks"],cfg["pricing"])}
        for variant,side,_,_,_ in variants:
            raw,attempt,known = scheduled[variant]
            for time in cfg["clocks"]:
                all_zones = [r for r in zone_lookup[policy.key,time] if r["stable"]]
                for scope, bound in bounds:
                    reports = signal_day(focal[policy.key],raw,known,all_zones,date,variant,side,time,scope,start,bound)
                    signals += [{**r,"policy_key":policy.key} for r in reports]
                for spread,price,cap in product(cfg["spreads"],cfg["pricing"],cfg["caps"]):
                    orders_,tape = tapes[side,spread,time,price]
                    group = by_book[side,spread,policy.key]
                    meta = {"day":date,"variant":variant,"side":side,"spread":spread,"clock":time,"pricing":price,
                            "cap":cap,"policy":policy.identity,"policy_key":policy.key}
                    attempts,trades = simulate(attempt,orders_,tape,tick_walk,cap,scenarios[price]["round_trip_cost"],
                                               start=start,end=end,deadline=cutoff,multiplier=multiplier)
                    old = archive[variant,side,spread,policy.identity,time,price,cap]
                    if policy.key in ("A","Legacy"):
                        check_ledger(trades,old)
                    anchor = archive[variant,side,spread,"half-credit-60m",time,price,cap]
                    paired += same_entries(anchor,group,meta)
                    for t in trades:
                        at = t["entry"]
                        r = group[at]
                        path = paths[at,side,spread,time]
                        risk_key = at,side,spread,time,price,policy.key
                        if risk_key not in risks:
                            risks[risk_key] = compact_risk(t,r,path,scenarios[price],grid,policy,close,pricing)
                        ledger.append({**meta,**t,"risk":risks[risk_key],
                                       "retrospective_class":r["clocks"][time]["class"]})
                    for scope,bound in bounds:
                        day = daily_variant(date,meta,trades,group.values(),all_zones,bound)
                        decisions = [a for a in attempts if scope=="primary" or a["due"]<bound]
                        day.update(scope=scope,attempt_decisions=dict(Counter(a["decision"] for a in decisions)))
                        book_days.append(day)
    gamma = gamma_marks(ledger,quotes,marks,scenarios,calculator,close,clock(pricing["session_open"]),
                        study["gamma_bump_points"],multiplier)
    return {"candidates":rows,"zones":zones,"opportunity_days":opps,"signal_days":signals,"trade_records":ledger,
            "book_days":book_days,"same_entries":paired},{"path_requests":requests,"gamma_requests":gamma}
