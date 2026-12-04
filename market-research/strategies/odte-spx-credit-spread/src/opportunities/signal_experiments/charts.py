"""SVG diagnostics for signal identification, modeled portfolios, and cases."""

from collections import Counter
from itertools import cycle

from morning.charts import BOTTOM, COLORS, LEFT, RIGHT, TOP, Chart, clock_axis, line_chart, quantile_chart
from pattern_discovery.stats import ROBUST
from phase1.data import BAR, clock, label


def metric_plot(path, title, subtitle, series, *, horizontal_ticks=(), y_format="{:.0f}"):
    colors = (*COLORS, "#a03967", "#876e20", "#606528", "#405eb3")
    chart = Chart(title, subtitle)
    points = [point for group in series.values() for point in group]
    if not points:
        chart.text(LEFT, TOP + 30, "No assessable observations")
        chart.save(path)
        return
    x0, x1 = min(p[0] for p in points), max(p[0] for p in points)
    y0, y1 = min(0, min(p[1] for p in points)), max(0, max(p[1] for p in points))
    x1 = x1 if x1 > x0 else x0 + 1
    y1 = y1 if y1 > y0 else y0 + 1

    def x(value):
        return LEFT + 25 + (value - x0) / (x1 - x0) * (RIGHT - LEFT - 60)

    def y(value):
        return BOTTOM - (value - y0) / (y1 - y0) * (BOTTOM - TOP - 15)

    for i in range(5):
        value = y0 + (y1 - y0) * i / 4
        chart.line(LEFT, y(value), RIGHT, y(value))
        chart.text(20, y(value)+4, y_format.format(value), 10)
    if not horizontal_ticks:
        horizontal_ticks = [(v, f"{v:.1f}") for v in (x0+(x1-x0)*i/4 for i in range(5))]
    for tick, name in horizontal_ticks:
        chart.line(x(tick), TOP, x(tick), BOTTOM)
        chart.text(x(tick)-10, BOTTOM+18, name, 10)
    for i, ((name, group), color) in enumerate(zip(series.items(), cycle(colors))):
        for first, second in zip(group, group[1:]):
            chart.line(x(first[0]), y(first[1]), x(second[0]), y(second[1]), color, 2)
        for px, py in group:
            if len(group) < 60:
                chart.dot(x(px), y(py), color)
        chart.text(LEFT + (i % 5)*177, 442 + 17*(i//5), name, 10)
        chart.line(LEFT + (i % 5)*177 - 17, 439 + 17*(i//5), LEFT + (i % 5)*177 - 4, 439 + 17*(i//5), color, 2)
    chart.save(path)


def case_svg(out, example, points, label_):
    chart = Chart(f"{example['day']}  |  Call consolidation  |  {label_}",
                  "Observed SPX closes in ET. Entries and exits use archived modeled fixed-policy events.")
    x = clock_axis(chart, list(range(clock("09:30"), clock("13:00") + 1, 1800)))
    lo, hi = min(p for _, p in points), max(p for _, p in points)
    hi = max(hi, lo + 1)
    chart.rect(x(clock("09:30")), TOP, x(clock("10:00"))-x(clock("09:30")), BOTTOM-TOP, "#e9f1e7")
    chart.text(LEFT + 7, TOP + 14, "Opening Range", 10)

    def y(value):
        return BOTTOM - 6 - (value - lo) / (hi - lo) * (BOTTOM - TOP - 20)

    for value in (lo, (lo + hi) / 2, hi):
        chart.line(LEFT, y(value), RIGHT, y(value))
        chart.text(25, y(value)+4, f"{value:,.1f}", 10)
    for (a, p), (b, q) in zip(points, points[1:]):
        if b - a == BAR:
            chart.line(x(a), y(p), x(b), y(q), COLORS[0], 2)
    event = example["outcome"]
    for name, stamp, color in (("Entry", example["entry"], COLORS[3]), ("Exit", event["exit_second"], COLORS[1])):
        chart.line(x(stamp), TOP, x(stamp), BOTTOM, color, 2, True)
        chart.text(x(stamp)+2, TOP-5, name, 10)
    chart.text(LEFT, 444, f"Modeled net P&L {event['net_pnl_dollars']:+.2f} USD   "
               f"Marked MAE {event['mae_dollars']:.2f} USD   {event['reason']}   {example['spread']} / {example['policy']}", 11)
    chart.save(out)


def gallery(path, stats, books, daily, trades, raw, markets, cfg):
    names = [v[0] for v in cfg["variants"]]
    by_signal = {(r["variant"], r["clock"]): r for r in stats if r["scope"] == "primary" and r["unit"] == "cell"}
    designation = lambda r: (r["spread"] == cfg["primary_spread"] and r["policy"] == cfg["primary_policy"] and r["cap"] == 1)
    by_book = {(r["variant"], r["clock"], r["pricing"]): r for r in books if r["scope"] == "primary" and designation(r)}
    freq = {}
    for name in ("E01", "E02", "E03"):
        points = Counter(r["origin"] // 300 * 300 for r in raw if r["variant"] == name)
        freq[name] = [(t, points[t]) for t in range(clock("10:00"), clock("12:00"), 300)]
    line_chart(path/"signal-frequency.svg", "Raw signals by observation time", "Pattern detections before episode re-arming.",
               freq, max(v for group in freq.values() for _, v in group), "Sessions", list(range(clock("10:00"), clock("12:00")+1, 900)))
    index = list(enumerate(names))
    xnames = [(i, n) for i, n in index]
    metric_plot(path/"identification-rate.svg", "Robust opportunity identification", "Original VIX clock. Rates in percent. Raw execution marks.",
                {key: [(i, 100*(by_signal[n,"0"][field] or 0)) for i,n in index]
                 for key,field in (("Precision among paired signals","robust_precision"),("Universe covered","robust_recall"),
                                   ("Stable zones covered","zone_coverage"))}, horizontal_ticks=xnames)
    def scatter(title, subtitle, filename, coords, selected, fmt="{:.0f}"):
        metric_plot(path/filename, title, subtitle, {n:[coords(n)] for n in selected}, y_format=fmt)
    scatter("Robust precision versus coverage", "X is recall and Y is paired signal precision, both in percent, original clock.",
            "precision-vs-coverage.svg", lambda n: tuple(100*(by_signal[n,"0"][k] or 0)
            for k in ("robust_recall","robust_precision")), names, "{:.1f}")
    scatter("Risk and return by experiment", "Designated baseline book. X is assessed-subtotal drawdown in USD. Y is expectancy in USD.",
            "risk-vs-return.svg", lambda n: (by_book[n,"0","baseline"]["maximum_drawdown"],
                                               by_book[n,"0","baseline"]["expectancy"] or 0), names)
    curves, downs = {}, {}
    for exp in ("E01","T-CALL-0","E02","E03"):
        for price in ("baseline","conservative"):
            rows = sorted((r for r in daily if r["variant"]==exp and r["scope"]=="primary"
                           and r["clock"]=="0" and r["pricing"]==price and designation(r)),key=lambda r:r["day"])
            gain = high = 0
            key = f"{exp} {price}"
            curves[key], downs[key] = [], []
            for i, row in enumerate(rows):
                gain += row["assessed_pnl"]
                high = max(high, gain)
                curves[key].append((i,gain))
                downs[key].append((i,gain-high))
    dates = sorted(markets)
    ticks = [(i,d[5:]) for i,d in enumerate(dates) if i==0 or d[:7]!=dates[i-1][:7]]
    metric_plot(path/"cumulative-pnl.svg", "Cumulative modeled P&L", "Designated one-trade books. Assessed subtotals in USD.",
                curves, horizontal_ticks=ticks)
    metric_plot(path/"drawdowns.svg", "Daily close drawdown", "Drawdown from prior assessed-subtotal peak in USD. Book tables also measure trade-level drawdown.",
                downs, horizontal_ticks=ticks)
    distributions = [(ex, by_book[ex,"0","baseline"]["per_trade_pnl"]) for ex in ("E01","E02","E03","T-CALL-0")
                     if by_book[ex,"0","baseline"]["per_trade_pnl"]["n"]]
    if distributions:
        quantile_chart(path/"trade-pnl-distributions.svg", "Assessed fixed-policy modeled trade P&L", "USD per spread", distributions)
    metric_plot(path/"pricing-sensitivity.svg", "Pricing scenario sensitivity", "Designated book assessed expectancy in USD per trade.",
                {f"{price}, VIX {cl}m": [(i,by_book[n,cl,price]["expectancy"] or 0) for i,n in index]
                 for cl in cfg["clocks"] for price in cfg["pricing"]}, horizontal_ticks=xnames)
    delayed = [(0,"E01"),(1,"E04-D1"),(2,"E04-D2"),(3,"E04-P1"),(4,"E04-P2")]
    metric_plot(path/"delay-sensitivity.svg", "Execution delay and persistence", "Robust cell recall by exact delay and clock, in percent.",
                {f"VIX {cl}m": [(i,100*(by_signal[n,cl]["robust_recall"] or 0)) for i,n in delayed] for cl in cfg["clocks"]},
                horizontal_ticks=delayed)
    examples = {}
    eligible = sorted((r for r in trades if r["variant"]=="E01" and designation(r) and r["clock"]=="0"
                       and r["pricing"]=="baseline" and r["resolved"]), key=lambda r:(r["day"],r["entry"]))
    predicates = {"first_robust_gain": lambda r:r["retrospective_class"] in ROBUST and r["outcome"]["net_pnl_dollars"]>0,
                  "first_loss": lambda r:r["outcome"]["net_pnl_dollars"]<0}
    for name, test in predicates.items():
        example = next((r for r in eligible if test(r)),None)
        examples[name] = example
        if example:
            case_svg(path/(name+".svg"), example, markets[example["day"]], name.replace("_"," "))
    return examples
