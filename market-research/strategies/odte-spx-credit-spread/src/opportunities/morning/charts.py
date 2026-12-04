"""Standalone SVG charts with explicit clocks and risk units."""

from collections import Counter
from html import escape

from phase1.data import clock, label

COLORS = ("#176b87", "#a25835", "#41745b", "#775391")
LEFT, RIGHT, TOP, BOTTOM = 100, 1020, 86, 392


class Chart:
    def __init__(self, title, subtitle, height=470):
        self.parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="{height}" viewBox="0 0 1080 {height}">',
                      f'<rect width="1080" height="{height}" fill="#fff"/>',
                      '<g fill="#172b3e" font-family="Arial,sans-serif" font-size="13">']
        self.text(LEFT, 34, title, 23)
        self.text(LEFT, 57, subtitle, 12)

    def text(self, x, y, value, size=13):
        self.parts.append(f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}">{escape(str(value))}</text>')

    def line(self, x, y, x2, y2, color="#dae3eb", width=1, dash=False):
        style = ' stroke-dasharray="4 3"' if dash else ""
        self.parts.append(f'<line x1="{x:.2f}" x2="{x2:.2f}" y1="{y:.2f}" y2="{y2:.2f}" '
                          f'stroke="{color}" stroke-width="{width}"{style}/>')

    def rect(self, x, y, w, h, color, title=None):
        tip = f"<title>{escape(title)}</title>" if title else ""
        self.parts.append(f'<rect x="{x:.2f}" y="{y:.2f}" width="{w:.2f}" height="{h:.2f}" fill="{color}">{tip}</rect>')

    def dot(self, x, y, color):
        self.parts.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="3" fill="{color}"/>')

    def save(self, path):
        path.write_text("\n".join(self.parts + ["</g></svg>"]) + "\n", encoding="utf-8")


def clock_axis(chart, ticks):
    def x(stamp):
        return LEFT + (stamp - ticks[0]) / (ticks[-1] - ticks[0]) * (RIGHT - LEFT)
    for stamp in ticks:
        chart.line(x(stamp), TOP, x(stamp), BOTTOM)
        chart.text(x(stamp) - 16, BOTTOM + 18, label(stamp))
    return x


def line_chart(path, title, subtitle, series, upper, ylabel, ticks):
    chart = Chart(title, subtitle)
    x = clock_axis(chart, ticks)
    upper = max(1, upper)

    def y(value):
        return BOTTOM - value / upper * (BOTTOM - TOP)

    for i in range(5):
        value = upper * i / 4
        chart.line(LEFT, y(value), RIGHT, y(value))
        chart.text(LEFT - 55, y(value) + 4, f"{value:.1f}")
    chart.text(20, 76, ylabel, 11)
    chart.text(RIGHT - 85, BOTTOM + 42, "Time ET", 11)
    for index, (name, points) in enumerate(series.items()):
        color = COLORS[index % len(COLORS)]
        previous = None
        for stamp, value in sorted(points):
            if value is None:
                previous = None
                continue
            point = (x(stamp), y(value))
            if previous:
                chart.line(*previous, *point, color, 2)
            chart.dot(*point, color)
            previous = point
        chart.text(LEFT + index * 187, 459, name, 11)
        chart.line(LEFT + index * 187 - 21, 455, LEFT + index * 187 - 6, 455, color, 2)
    chart.save(path)


def quantile_chart(path, title, units, rows):
    chart = Chart(title, "Whiskers p05-p95, box p25-p75, line median. Case E assessable fixed-policy cells.")
    lo = min(value["p05"] for _, value in rows)
    hi = max(value["p95"] for _, value in rows)
    if hi == lo:
        hi += 1

    def project(value):
        return LEFT + (value - lo) / (hi - lo) * (RIGHT - LEFT)

    for i in range(5):
        value = lo + (hi - lo) * i / 4
        chart.line(project(value), TOP, project(value), BOTTOM)
        chart.text(project(value) - 15, BOTTOM + 22, f"{value:.2f}")
    for index, (name, value) in enumerate(rows):
        y = TOP + 31 + index * 61
        color = COLORS[index]
        chart.text(LEFT + 4, y - 15, f"{name}, n={value['n']:,}", 12)
        chart.line(project(value["p05"]), y + 6, project(value["p95"]), y + 6, color, 2)
        chart.rect(project(value["p25"]), y, project(value["p75"]) - project(value["p25"]), 12, color)
        chart.line(project(value["median"]), y - 3, project(value["median"]), y + 15, "#132130", 2)
    chart.text(LEFT, BOTTOM + 46, units)
    chart.save(path)


def heatmap(path, daily):
    chart = Chart("Daily morning availability", "Case E, fixed policies. One cell per opened date.", 666)
    colors = {"robust": "#277c69", "baseline": "#67a2be", "no": "#dce9f0", "incomplete": "#d9b771", "excluded": "#b7bac2"}
    for i, row in enumerate(daily):
        y = 103 + i // 22 * 63
        x = LEFT + (i % 22) * 39
        morning = row["cases"]["E"]["fixed"]["primary_morning"]
        category = ("excluded" if not row["opened_analyzable"] else "robust" if morning["robust_morning"] else
                    "baseline" if morning["favorable_morning"] else "incomplete" if morning["insufficient_for_morning_absence"]
                    else "no")
        chart.rect(x, y, 34, 40, colors[category], f"{row['date']} {category}")
        if i % 22 == 0:
            chart.text(20, y + 21, row["date"][5:], 11)
        chart.text(x + 7, y + 25, row["date"][-2:], 10)
    for i, (name, color) in enumerate(colors.items()):
        chart.rect(LEFT + i * 173, 595, 16, 14, color)
        chart.text(LEFT + i * 173 + 23, 606, name)
    chart.save(path)


def daily_example(path, profile, example):
    row, event = example["row"], example["event"]["baseline"]
    chart = Chart(f"{example['date']} {row['direction']} morning example",
                  f"Completed SPX candles. {example['policy']} modeled net P&L {event['net_pnl_dollars']:,.0f} USD.")
    observed = [(point["at"], point["candle"]["spx"]) for point in profile["observations"].values()
                if point["candle"] is not None and point["at"] < clock("14:00")]
    low, high = min(price for _, price in observed), max(price for _, price in observed)
    high = high if high > low else low + 1
    x = clock_axis(chart, list(range(clock("09:30"), clock("14:00") + 1, 1800)))

    def y(price):
        return BOTTOM - (price - low) / (high - low) * (BOTTOM - TOP)

    for price in (low, (low + high) / 2, high):
        chart.line(LEFT, y(price), RIGHT, y(price))
        chart.text(LEFT - 77, y(price) + 4, f"{price:,.1f}")
    for (a, before), (b, after) in zip(observed, observed[1:]):
        if b - a <= 300:
            chart.line(x(a), y(before), x(b), y(after), COLORS[0], 2)
    for mark, name, color in ((row["entry_second"], "Entry", COLORS[2]), (event["exit_second"], "Exit", COLORS[1])):
        if mark <= clock("14:00"):
            chart.line(x(mark), TOP, x(mark), BOTTOM, color, 2, True)
            chart.text(x(mark) + 4, TOP + 15, name + " " + label(mark), 11)
    chart.text(LEFT, BOTTOM + 43, f"Strikes {row['short_strike']}/{row['long_strike']} | MAE {event['mae_dollars']:,.0f} USD | {event['reason']}")
    chart.save(path)


def charts(directory, summary, study, get_profile):
    ticks = list(range(clock("09:30"), clock("16:00") + 1, 1800))
    for name, field in (("favorable", "favorable_rate_given_assessable"), ("robust", "robust_rate_given_paired")):
        series = {
            f"{m} {side}": [(r["bin_second"], 100 * r[field] if r[field] is not None else None)
                           for r in summary["time_bins"] if r["mode"] == m and r["direction"] == side]
            for m in ("fixed", "oracle") for side in ("PUT", "CALL")
        }
        line_chart(directory / f"{name}-rate-by-time.svg", f"Full-day {name} candidate rate",
                   "Case E, 15-minute bins. Baseline uses assessable cells; robust uses jointly assessable cells.",
                   series, 100, "Rate %", ticks)

    cumulative = {
        f"{m} {quality.removeprefix('first_')}": [
            (clock(r["before_et"]), 100 * r["coverage"]) for r in summary["cumulative"]
            if r["mode"] == m and r["quality"] == quality and r["dimension"] == "any" and r["coverage"] is not None]
        for m in ("fixed", "oracle") for quality in ("first_baseline", "first_robust")
    }
    line_chart(directory / "cumulative-first-opportunity.svg", "First qualifying opportunity coverage",
               f"Unique dates, strictly before each cutoff. Denominator {summary['opened_analyzable_days']} opened analyzable days.",
               cumulative, 100, "Days %", ticks)
    for name, key, units in (("mae", "mae_dollars", "Marked MAE, USD"),
                             ("return-on-risk", "return_on_risk", "Net return on modeled maximum risk (fraction)")):
        rows = [(key_name.replace("_", " "), summary["pooled_risk"][key_name]["distributions"][key])
                for key_name in ("morning/all", "after_1400/all", "morning/robust", "after_1400/robust")
                if key_name in summary["pooled_risk"]]
        if rows:
            quantile_chart(directory / f"morning-vs-late-{name}.svg", "Morning vs. after 14:00 " + name, units, rows)
    selections = {}
    ticks = list(range(clock("09:30"), clock("13:00") + 1, 1800))
    for method, rows in study.selections.items():
        for field, name in (("entry_second", "entries"), ("latest_scenario_exit_second", "later exits")):
            counts = Counter(r[field] // 900 * 900 for r in rows)
            selections[method + " " + name] = [(stamp, counts[stamp]) for stamp in range(ticks[0], ticks[-1] + 1, 900)]
    line_chart(directory / "morning-entry-exit-distribution.svg", "Representative morning entry and exit times",
               "Scenario B, robust selections only, 15-minute bins, at most two per date.", selections,
               max((v for pts in selections.values() for _, v in pts), default=1), "Trade count", ticks)
    heatmap(directory / "daily-morning-availability.svg", study.daily)
    for (side, quality), example in study.examples.items():
        daily_example(directory / f"{example['date']}-{side.lower()}-{quality}.svg", get_profile(example["date"]), example)
