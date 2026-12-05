"""Aggregate separate pricing estimands and explicit nonadditivity."""

from collections import Counter, defaultdict
from statistics import mean

from feature_analysis.association import quantiles
from pattern_discovery.stats import share
from .friction import COMPONENTS

KEYS = ("variant", "side", "spread", "policy", "clock", "cap")


def key(row):
    return tuple(row[k] for k in KEYS)


def trade_stats(values, events, unresolved):
    gains = [v for v in values if v > 0]
    losses = [-v for v in values if v < 0]
    c = Counter(r["reason"] for r in events)
    return {"assessed": len(values), "unresolved": unresolved, "net_pnl":sum(values),
            "expectancy":mean(values) if values else None,
            "profit_factor":share(sum(gains),sum(losses)),
            "average_win":mean(gains) if gains else None,"average_loss":mean(losses) if losses else None,
            "target_rate":share(c["profit_target"],len(events)),"stop_rate":share(c["stop_loss"],len(events)),
            "holding":quantiles([r["hold_minutes"] for r in events]),"exit_counts":dict(c)}


def summarize(portfolio, trades, fixed, blocks):
    books, fills, anchors = defaultdict(list), defaultdict(list), defaultdict(list)
    for row in portfolio:
        books[key(row),row["component"]].append(row)
    for row in trades:
        fills[key(row),row["component"]].append(row)
    for row in fixed:
        anchors[key(row)].append(row)
    rows, interactions = [], []
    for tags, _ in sorted(books):
        if _ != "baseline":
            continue
        meta = dict(zip(KEYS,tags))
        base_days = {r["day"]:r for r in books[tags,"baseline"]}
        base_fills = defaultdict(set)
        for r in fills[tags,"baseline"]:
            base_fills[r["day"]].add(r["entry"])
        anchored = anchors[tags]
        raw_base = {r["day"]:0.0 for r in base_days.values()}
        for r in anchored:
            raw_base[r["day"]] += r["components"]["baseline"]["net_pnl_dollars"]
        p_by, f_by = {}, {}
        for component in COMPONENTS:
            sample = fills[tags,component]
            events = [r["outcome"] for r in sample if r["resolved"]]
            days = books[tags,component]
            admitting = defaultdict(set)
            for r in sample:
                admitting[r["day"]].add(r["entry"])
            p_by[component] = {r["day"]:r["assessed_pnl"] for r in days}
            common = {r["day"]:r["assessed_pnl"]-base_days[r["day"]]["assessed_pnl"] for r in days
                      if not r["unresolved"] and not base_days[r["day"]]["unresolved"]}
            rows.append({**meta,"estimand":"chronological","component":component,
                         "admissions":len(sample),"changed_admission_days":sum(base_fills[d]!=admitting[d] for d in base_days),
                         "lost_baseline_entries":sum(len(base_fills[d]-admitting[d]) for d in base_days),
                         "new_entries":sum(len(admitting[d]-base_fills[d]) for d in base_days),
                         "paired_daily_change":blocks.paired(common),
                         **trade_stats([e["net_pnl_dollars"] for e in events],events,len(sample)-len(events))})
            known = [r for r in anchored if r["components"][component] is not None]
            f_by[component] = {d:0.0 for d in raw_base}
            per_day = {d:0.0 for d in raw_base}
            for r in known:
                val = r["components"][component]["net_pnl_dollars"]
                f_by[component][r["day"]] += val
                per_day[r["day"]] += val-r["components"]["baseline"]["net_pnl_dollars"]
            missing = {r["day"] for r in anchored if r["components"][component] is None}
            rows.append({**meta,"estimand":"same_marks","component":component,"admissions":len(anchored),
                         "changed_admission_days":0,"lost_baseline_entries":0,"new_entries":0,
                         "baseline_unresolved_excluded":sum(r["unresolved"] for r in base_days.values()),
                         "paired_daily_change":blocks.paired({d:v for d,v in per_day.items() if d not in missing}),
                         **trade_stats([r["components"][component]["net_pnl_dollars"] for r in known],
                                        known,len(anchored)-len(known))})
        for label, series in (("same_marks",f_by),("chronological",p_by)):
            residues = {d:series["combined"][d]-series["baseline"][d]-
                        sum(series[term][d]-series["baseline"][d] for term in COMPONENTS[1:-1])
                        for d in base_days}
            interactions.append({**meta,"estimand":label,"aggregate_assessed_interaction":sum(residues.values()),
                                 "by_day_assessed_interaction":blocks.paired(residues)})
    return rows, interactions
