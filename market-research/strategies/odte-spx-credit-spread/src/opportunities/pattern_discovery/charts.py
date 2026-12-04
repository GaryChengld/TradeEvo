"""Objective illustrative cases with the full observed opening period."""

from collections import defaultdict
from statistics import median

from morning.charts import BOTTOM, COLORS, LEFT, RIGHT, TOP, Chart, clock_axis
from phase1.data import BAR, clock, label
from .comparisons import assessed_event, SIDES
from .stats import ROBUST, scope

CASE_PATTERNS = ("continuation", "pullback", "reversal", "consolidation")


def cases(rows, context, future, series):
    groups = defaultdict(dict)
    for row in rows:
        if not scope(row, "primary"):
            continue
        label_ = row["clocks"]["0"]["class"]
        event = assessed_event(row)
        cohort = "robust" if label_ in ROBUST else "failed" if label_ == "unfavorable" and event["net_pnl_dollars"] < 0 else None
        name = context[row["feature_id"]]["pattern"]
        if name in CASE_PATTERNS and cohort:
            key = name, row["side"], cohort
            fid = row["feature_id"]
            if fid not in groups[key] or row["candidate_id"] < groups[key][fid]["candidate_id"]:
                groups[key][fid] = row
    chosen = []
    for name in CASE_PATTERNS:
        for side in SIDES:
            for cohort in ("robust", "failed"):
                group = groups[name, side, cohort]
                if not group:
                    continue
                center = median(context[fid]["range_15m_bp"] for fid in group)
                def rank(row):
                    f = context[row["feature_id"]]
                    opened = sum(t <= clock("10:00") for t, _ in series[row["date"]])
                    supported = len(future[row["feature_id"]])
                    return -opened, -supported, abs(f["range_15m_bp"] - center), row["date"], row["entry_second"]
                row = min(group.values(), key=rank)
                chosen.append({"pattern": name, "side": side, "cohort": cohort, "date": row["date"],
                               "entry_second": row["entry_second"], "candidate_id": row["candidate_id"],
                               "feature_id": row["feature_id"], "eligible_timestamps": len(group),
                               "spread": row["spread"], "policy": row["policy"], "original": row["clocks"]["0"],
                               "delay15": row["clocks"]["15"], "history": context[row["feature_id"]],
                               "observed_30m": future[row["feature_id"]].get("30")})
    return chosen


def case_chart(path, sample, observed):
    pattern, side = sample["pattern"], sample["side"]
    chart = Chart(f"{sample['date']}  |  {side} {pattern}  |  {sample['cohort']}",
                  "Observed SPX completed closes in ET. Entry and exit markers describe retrospectively classified model outcomes.")
    x = clock_axis(chart, list(range(clock("09:30"), clock("13:30") + 1, 1800)))
    chart.rect(x(clock("09:30")), TOP, x(clock("10:00")) - x(clock("09:30")), BOTTOM-TOP, "#e8f0e6")
    chart.text(LEFT + 8, TOP + 18, "Opening Range", 11)
    lo, high = min(v for _, v in observed), max(v for _, v in observed)
    high = high if high != lo else lo + 1
    def y(v):
        return BOTTOM - (v - lo) / (high - lo) * (BOTTOM - TOP - 27)

    for value in (lo, (lo + high) / 2, high):
        chart.line(LEFT, y(value), RIGHT, y(value))
        chart.text(22, y(value) + 3, f"{value:,.1f}", 11)
    for (a, px), (b, py) in zip(observed, observed[1:]):
        if b - a == BAR:
            chart.line(x(a), y(px), x(b), y(py), COLORS[0], 2)
    event = sample["original"]["baseline"]["event"]
    for name, stamp, color in (("Entry", sample["entry_second"], COLORS[3]), ("Modeled exit", event["exit_second"], COLORS[1])):
        chart.line(x(stamp), TOP, x(stamp), BOTTOM, color, 2, True)
        chart.text(x(stamp) + 3, TOP - 4, name, 10)
    chart.text(LEFT, 440, f"{sample['spread']} / {sample['policy']}  |  Entry {label(sample['entry_second'])}  |  "
               f"Modeled net P&L {event['net_pnl_dollars']:+.2f} USD  |  Marked MAE {event['mae_dollars']:.2f} USD", 12)
    chart.save(path)
