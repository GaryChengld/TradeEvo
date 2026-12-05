"""Select objective historical cases and render deterministic standalone SVGs."""

from html import escape
from statistics import median

from phase1.data import clock, label
from phase1.reporting import write_json

COLORS = {"spx": "#1d334c", "vwap": "#aa6b29", "add": "#5662aa", "vix": "#ab5144", "tick": "#26725c"}


def designated(trade):
    return trade["spread"] == "d10w10" and trade["pricing"] == "baseline" and trade["cap"] == 1


def capture_cases(cells, trades):
    chosen = [r for r in trades if designated(r)]
    valid = [r for r in chosen if r["resolved"]]
    cases = []
    for name in ("E01", "E02", "E03"):
        for rule, sign in (("gain", 1), ("loss", -1)):
            opts = [r for r in valid if r["variant"] == name and sign * r["outcome"]["net_pnl_dollars"] > 0]
            if opts:
                midpoint = median(r["outcome"]["net_pnl_dollars"] for r in opts)
                row = min(opts, key=lambda r: (abs(r["outcome"]["net_pnl_dollars"] - midpoint), r["day"], r["entry"]))
                cases.append((f"{name}-median-{rule}", row, row))
    points = {(r["day"], r["entry"]): r for r in cells if r["spread"] == "d10w10"}
    for name in ("E04", "E05"):
        filtered = {(r["day"], r["entry"]) for r in chosen if r["variant"] == name}
        for title, accept in (("excluded-loss", False), ("retained-gain", True)):
            opts = [r for r in valid if r["variant"] == "B" and
                    points[r["day"], r["entry"]]["signals"][name] is accept and
                    (not accept or (r["day"], r["entry"]) in filtered) and
                    (r["outcome"]["net_pnl_dollars"] > 0 if accept else r["outcome"]["net_pnl_dollars"] < 0)]
            if opts:
                row = min(opts, key=lambda r: (r["day"], r["entry"]))
                cases.append((f"{name}-{title}", row, row))
    captured = {r["candidate_id"] for r in chosen if r["variant"] == "E02"}
    missed = [r for r in cells if r["spread"] == "d10w10" and r["candidate_id"] not in captured
              and r["label"]["class"] == "stable_robust"]
    if missed:
        row = min(missed, key=lambda r: (r["day"], r["entry"], r["candidate_id"]))
        cases.append(("E02-missed-stable", row, None))
    return [{"case": name, "day": record["day"], "entry": record["entry"],
             "features": points[record["day"], record["entry"]], "trade": trade} for name, record, trade in cases]


def draw(path, case, market_day):
    rows = market_day["observations"]
    origin = clock("09:30")
    end = clock("15:00")
    left, right = 96, 1084
    colors = COLORS
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1120 790" width="1120" height="790">',
             '<rect width="1120" height="790" fill="white"/>',
             '<g fill="#203047" font-family="Arial,sans-serif" font-size="12">']

    def x(stamp):
        return left + (stamp - origin) / (end - origin) * (right - left)

    def text(a, b, value, size=12):
        parts.append(f'<text x="{a:.2f}" y="{b:.2f}" font-size="{size}">{escape(str(value))}</text>')

    def line(a, b, c, d, color, dash=False):
        style = ' stroke-dasharray="5 3"' if dash else ""
        parts.append(f'<line x1="{a:.2f}" x2="{c:.2f}" y1="{b:.2f}" y2="{d:.2f}" stroke="{color}"{style}/>')

    trade = case["trade"]
    outcome = trade["outcome"] if trade is not None else None
    text(left, 28, f'{case["day"]}    {case["case"]}', 20)
    text(left, 52, f'Decision {label(case["entry"])} ET | shaded area is the Opening Range observation period')
    if outcome:
        text(left, 72, f'Hindsight: {outcome["reason"]} at {label(outcome["exit_second"])} ET, '
                       f'modeled P&L USD {outcome["net_pnl_dollars"]:.2f}, MAE USD {outcome["mae_dollars"]:.2f}')
    else:
        text(left, 72, f'Hindsight: {case["features"]["label"]["class"]}, no E02 entry in this book')
    candle_rows = [(r["at"], r["candle"]) for r in rows if r["candle"]]
    opening = next((r.get("opening_range_observed") for r in rows if r.get("opening_range_observed")), None)
    for field, top, height in (("spx", 104, 255), ("add", 399, 91), ("vix", 530, 91), ("tick", 660, 91)):
        bottom = top + height
        parts.append(f'<rect x="{left}" y="{top}" width="{x(clock("10:00"))-left:.2f}" height="{height}" fill="#e5edf5"/>')
        for t in range(origin, end + 1, 1800):
            line(x(t), top, x(t), bottom, "#dfe5e8")
            if field == "tick":
                text(x(t) - 13, bottom + 19, label(t), 10)
        text(left, top - 8, "SPX OHLC / VWAP proxy" if field == "spx" else field.upper(), 12)
        series = [(r["at"], r.get(field)) for r in rows]
        values = ([r[k] for _, r in candle_rows for k in ("high", "low")] if field == "spx"
                  else [v for _, v in series if v is not None])
        if not values:
            text(left + 15, top + 20, "No accepted observations")
            continue
        if field == "spx":
            values.extend(r["vwap"] for _, r in candle_rows if r["vwap"] is not None)
            if trade is not None:
                values.append(trade["short"])
        low, high = min(values), max(values)
        high = high if high > low else low + 1
        y = lambda value: bottom - 6 - (value - low) / (high - low) * (height - 12)
        for v in (low, (high + low) / 2, high):
            line(left, y(v), right, y(v), "#e6e8ea")
            text(left - 65, y(v) + 3, f"{v:,.2f}", 9)
        if field == "spx":
            for t, c in candle_rows:
                color = "#397361" if c["spx"] >= c["open"] else "#b45d4d"
                line(x(t), y(c["low"]), x(t), y(c["high"]), color)
                start_y, end_y = sorted((y(c["open"]), y(c["spx"])))
                parts.append(f'<rect x="{x(t)-3:.2f}" y="{start_y:.2f}" width="6" height="{max(1,end_y-start_y):.2f}" fill="{color}"/>')
            series = [(r["at"], r["candle"]["vwap"] if r["candle"] else None) for r in rows]
            if opening:
                for tag, boundary in (("ORH", opening["high"]), ("ORL", opening["low"])):
                    line(x(clock("10:00")), y(boundary), right, y(boundary), "#7e8791", True)
                    text(right - 118, y(boundary) - 3, tag + (" partial" if not case["features"]["or_complete"] else ""), 10)
            if trade:
                line(x(case["entry"]), y(trade["short"]), right, y(trade["short"]), "#5d82ae", True)
                text(right - 118, y(trade["short"]) - 3, "Fixed short strike", 10)
        previous = None
        for t, value in series:
            if value is None:
                previous = None
                continue
            if previous:
                line(x(previous[0]), y(previous[1]), x(t), y(value), colors["vwap" if field == "spx" else field])
            previous = t, value
        line(x(case["entry"]), top, x(case["entry"]), bottom, "#203047", True)
        if outcome:
            end_at = outcome["exit_second"]
            line(x(end_at), top, x(end_at), bottom, "#ad4f93", True)
    text(right - 45, 781, "ET", 11)
    parts.append("</g></svg>")
    path.write_text("\n".join(parts) + "\n", encoding="utf-8")


def render(folder, cases, days):
    output = folder / "cases"
    output.mkdir()
    emitted = []
    for item in cases:
        path = output / (item["case"] + ".svg")
        draw(path, item, days[item["day"]])
        emitted.append(path)
    details = [{**item, "observations": days[item["day"]]["observations"]} for item in cases]
    data = folder / "cases.json"
    write_json(data, details)
    return [data, *emitted]
