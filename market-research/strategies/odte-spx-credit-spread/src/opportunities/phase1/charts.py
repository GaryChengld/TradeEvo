"""Render stand-alone SVG diagnostics with one shared Eastern Time axis."""

from html import escape
from math import floor

from .data import clock, label
from .reporting import outcome

WIDTH = 1120
LEFT = 154
RIGHT = 1088


def daily_chart(path, profile, rows, config):
    day = profile["daily"]["date"]
    close = clock(profile["data"]["session_close_et"])
    opened = clock(config["session_open"])
    observations = [(clock(stamp), record) for stamp, record in profile["observations"].items()]
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="1120" height="1110" viewBox="0 0 1120 1110">',
           '<rect width="1120" height="1110" fill="#fff"/>',
           '<g font-family="Arial,sans-serif" font-size="12" fill="#243148">']

    def x(stamp):
        return LEFT + (stamp - opened) / (close - opened) * (RIGHT - LEFT)

    def t(a, b, value, size=12):
        svg.append(f'<text x="{a}" y="{b}" font-size="{size}">{escape(str(value))}</text>')

    def line(x1, y1, x2, y2, color, dashed=False):
        dash = ' stroke-dasharray="4 4"' if dashed else ""
        svg.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{color}"{dash}/>')

    def axis(top, bottom):
        for stamp in range(opened, close + 1, 1800):
            line(x(stamp), top, x(stamp), bottom, "#e3e7ec")
            t(x(stamp) - 15, bottom + 16, label(stamp))
        line(LEFT, bottom, RIGHT, bottom, "#66768a")

    def panel(y, height, series, guides=()):
        axis(y, y + height)
        values = [value for _, data, _ in series for _, value in data if value is not None] + [
            value for _, value in guides]
        if not values:
            t(LEFT, y + 25, "No assessable observations")
            return
        low, high = min(values), max(values)
        if high == low:
            low, high = low - 1, high + 1

        def py(value):
            return y + height - 8 - (value - low) / (high - low) * (height - 16)

        for value in (low, (low + high) / 2, high):
            line(LEFT, py(value), RIGHT, py(value), "#edf0f2")
            t(LEFT - 63, py(value) + 4, f"{value:,.2f}", 10)
        for name, value in guides:
            line(LEFT, py(value), RIGHT, py(value), "#a18969", True)
            t(RIGHT - 106, py(value) - 3, name, 10)
        for name, data, color in series:
            previous = None
            for stamp, value in data:
                if value is None:
                    previous = None
                    continue
                px, yy = x(stamp), py(value)
                if previous:
                    line(previous[0], previous[1], px, yy, color)
                svg.append(f'<circle cx="{px:.1f}" cy="{yy:.1f}" r="1.5" fill="{color}"/>')
                previous = px, yy
        t(LEFT, y - 7, " / ".join(name for name, _, _ in series), 11)

    t(LEFT, 34, f"{day} ET | Retrospective SPX spread opportunity profile", 23)
    t(LEFT, 56, "Model prices; entry windows are retrospective. Gaps are preserved.")
    def bar_values(key):
        return [(stamp, row["candle"].get(key) if row["candle"] else None) for stamp, row in observations]

    opening = next((record["opening_range_observed"] for _, record in observations
                    if record["opening_range_observed"]), None)
    prices = [("SPX close (navy)", bar_values("spx"), "#172b4d"),
              ("VWAP (orange)", bar_values("vwap"), "#c77726")]
    if opening:
        beginning = clock(opening["available_at_et"])
        completeness = "partial" if opening["observed_candles"] < opening["expected_candles"] else "complete"
        for name, color in (("high", "#087f8c"), ("low", "#7f3c8d")):
            prices.append((f"OR {name} ({completeness})",
                           [(stamp, opening[name] if stamp >= beginning else None) for stamp, _ in observations],
                           color))
    panel(87, 145, prices)
    for side, offset, color in (("PUT", 0, "#057a74"), ("CALL", 1, "#7b4caf")):
        for kind, kind_offset in (("oracle", 0), ("fixed", 1)):
            y = 253 + (offset * 2 + kind_offset) * 14
            t(20, y + 8, f"{side} {kind}", 10)
            for window in profile["windows"]:
                if window["direction"] == side and window["mode"] == kind:
                    start = window["entry_start_et"]
                    end = window["entry_end_et"]
                    x1, x2 = x(clock(start[:5])), x(clock(end[:5]))
                    svg.append(f'<rect x="{x1:.1f}" y="{y}" width="{max(1, x2 - x1):.1f}" height="6" fill="{color}" opacity=".55"/>')
            for period in profile["unfavorable_or_unassessable_periods"][f"{side}_{kind}_unfavorable"]:
                line(x(clock(period["start_et"][:5])), y + 9, x(clock(period["end_et"][:5])) + 1, y + 9, "#c84c56")
    t(LEFT, 321, "Window bands: put teal, call violet. Unfavorable periods: red underline.", 11)
    for rep in profile["representative_opportunities"]:
        line(x(rep["representative_entry_second"]), 87, x(rep["representative_entry_second"]), 232, "#268174", True)
        line(x(rep["representative_exit_second"]), 87, x(rep["representative_exit_second"]), 232, "#ce863c", True)

    t(LEFT, 345, "Baseline outcome heatmap (cells are entry timestamps)", 13)
    t(LEFT, 362, "Teal favorable, red negative, blue other valued, gray missing or ambiguous. Hover for P&L and MAE.", 11)
    tracks = list(dict.fromkeys((row["direction"], row["spread_id"]) for row in rows))
    policies = ["oracle", *(p["id"] for p in config["policies"])]
    for i, (side, spread) in enumerate(tracks):
        for j, policy in enumerate(policies):
            y = 370 + (i * len(policies) + j) * 10
            t(16, y + 8, f"{side} {spread} {policy}", 8)
            for row in rows:
                if row["direction"] != side or row["spread_id"] != spread:
                    continue
                event, status = outcome(row, "baseline", policy)
                color = "#b9c1cd" if status == "unassessable" else (
                    "#158778" if status == "favorable" else "#c64c53" if event["net_pnl_dollars"] < 0 else "#79a1cc")
                detail = status if event is None else f"{status}, P&L {event['net_pnl_dollars']:.2f} USD, MAE {event['mae_dollars']:.2f} USD"
                px = x(row["entry_second"])
                w = (RIGHT - LEFT) / (close - opened) * config["entry_step_minutes"] * 60 - 1
                svg.append(f'<rect x="{px:.1f}" y="{y}" width="{w:.1f}" height="9" fill="{color}"><title>{escape(detail)}</title></rect>')

    reps = profile["representative_opportunities"]
    rep = reps[0] if reps else None
    example = next((row for row in rows if rep and row["entry_et"] == rep["representative_entry_et"]
                    and row["direction"] == rep["direction"] and row["spread_id"] == rep["spread_id"]), None)
    if example is None:
        example = next((row for row in rows if row["assessment"] == "valued"), None)
    if example:
        points = [(clock(stamp[:5]) + (int(stamp[6:]) if len(stamp) > 5 else 0), val, pnl)
                  for stamp, val, pnl in example["path"]]
        target = example["model_entry_credit_points"] * config["contract_multiplier"] * config["profit_targets"][0]
        stop = -example["model_entry_credit_points"] * config["contract_multiplier"] * config["loss_thresholds"][0]
        held = [point for point in points if not rep or point[0] <= rep["representative_exit_second"]]
        t(LEFT, 563, f"Example: {example['direction']} {example['short_strike']}/{example['long_strike']} at {example['entry_et']}", 13)
        panel(586, 64, [("Spread mark (points, model)", [(stamp, val) for stamp, val, _ in held], "#8b53a5")])
        panel(683, 77, [("Gross marked P&L (USD)", [(stamp, pnl) for stamp, _, pnl in held], "#126f83")],
              [("target reference", target), ("stop reference", stop),
               ("MFE", max(point[2] for point in held)), ("MAE", min(point[2] for point in held))])
        if rep:
            for stamp, color in ((rep["representative_entry_second"], "#268174"), (rep["representative_exit_second"], "#ce863c")):
                line(x(stamp), 586, x(stamp), 760, color, True)
    else:
        t(LEFT, 581, "No valued candidate trajectory")
    for i, (name, color) in enumerate((("vix", "#087f8c"), ("add", "#7f3c8d"), ("tick", "#bf662e"))):
        panel(806 + i * 85, 55, [(name.upper(), [(stamp, row[name]) for stamp, row in observations], color)])
    gamma = profile["gamma_source"]
    caption = f"Gamma summary source timestamp {gamma['timestamp']}" if gamma else "Gamma snapshot unavailable"
    if gamma and isinstance(gamma["fields"].get("gamma_flip"), (int, float)):
        caption += f" | gamma flip {gamma['fields']['gamma_flip']}"
    t(LEFT, 1071, caption)
    t(LEFT, 1093, "Times are New York (ET). Candle prices are available only after the five-minute bar closes.")
    svg.append("</g></svg>")
    path.write_text("\n".join(svg) + "\n", encoding="utf-8")
