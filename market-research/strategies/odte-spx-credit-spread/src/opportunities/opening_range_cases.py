"""Candlestick case charts with an explicitly retrospective outcome overlay."""

from html import escape

from morning.replay import at_clock
from phase1.data import clock, label

PALETTE = {"vwap": "#8d5fb1", "add": "#247966", "tick": "#3478ac", "vix": "#a36526"}
LEFT, RIGHT = 88, 1054


def render(path, name, case, observations, opening, horizon, labels):
    start, stop = clock("09:30"), clock("13:00")
    tape = [r for r in observations if start <= r["at"] <= stop]
    event, endpoint = case["entry"], horizon["end_at"]
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="1090" height="704" viewBox="0 0 1090 704">',
             '<rect width="1090" height="704" fill="white"/>',
             '<g font-family="Arial,sans-serif" font-size="12" fill="#203247">']

    def x(at):
        return LEFT + (RIGHT - LEFT) * (at - start) / (stop - start)

    def txt(a, b, value, size=12):
        parts.append(f'<text x="{a:.2f}" y="{b:.2f}" font-size="{size}">{escape(str(value))}</text>')

    def line(a, b, c, d, color, dashed=False):
        dash = ' stroke-dasharray="5 3"' if dashed else ""
        parts.append(f'<line x1="{a:.2f}" y1="{b:.2f}" x2="{c:.2f}" y2="{d:.2f}" stroke="{color}"{dash}/>')

    def shade(a, b, y, height, color):
        parts.append(f'<rect x="{x(a):.2f}" y="{y}" width="{x(b)-x(a):.2f}" height="{height}" fill="{color}"/>')

    txt(LEFT, 27, f'{case["day"]}  |  {name.replace("_", " ")}', 21)
    txt(LEFT, 48, f'Black line: decision {label(event)} ET   |   Blue band: subsequent 30m   |   '
                  f'Outward SPX return over band: {case["outward_return_bp"]:+.2f} bp')
    txt(LEFT, 68, "Hindsight overlay for d10w10 at this mark (model estimates, no trade admission)")
    for i, side in enumerate(("PUT", "CALL")):
        cell = labels[side]
        baseline = cell["outcomes"]["baseline"]
        value = f'USD {baseline["pnl"]:+.2f}, {baseline["reason"]}' if baseline["pnl"] is not None else "unresolved"
        txt(LEFT + 478 * i, 86, f'{side}: {value}  |  {cell["outcomes"]["class"]}', 11)

    candles = [(r["at"], r["candle"]) for r in tape if r["candle"]]
    for field, top, height in (("spx", 108, 255), ("add", 387, 78), ("tick", 484, 78), ("vix", 581, 78)):
        bottom = top + height
        shade(start, clock("10:00"), top, height, "#e9ecef")
        shade(event, endpoint, top, height, "#e3f1fc")
        for t in range(start, stop + 1, 1800):
            line(x(t), top, x(t), bottom, "#dbe5ed")
            if field == "vix":
                txt(x(t) - 12, bottom + 18, label(t), 10)
        txt(LEFT, top - 5, "SPX (points)  |  VWAP proxy (purple)  |  ORH/ORL (gray dashed)"
            if field == "spx" else field.upper())
        if field == "spx":
            series = [(r["at"], r["candle"]["vwap"] if r["candle"] else None) for r in tape]
            values = [c[k] for _, c in candles for k in ("high", "low")]
        else:
            series = [(at_clock(r["indicator_available_et"]), r["context"][field])
                      if r["indicator_available_et"] is not None else (r["at"], None) for r in tape]
            values = []
        values += [v for _, v in series if v is not None]
        if values:
            low, high = min(values), max(values)
            if high == low:
                high += 1
            y = lambda v: bottom - 6 - (v - low) / (high - low) * (height - 12)
            for v in (low, (low + high) / 2, high):
                line(LEFT, y(v), RIGHT, y(v), "#dbe5ed")
                txt(8, y(v) + 3, f"{v:,.2f}", 10)
            if field == "spx":
                for t, c in candles:
                    color = "#247966" if c["spx"] >= c["open"] else "#b65345"
                    line(x(t), y(c["low"]), x(t), y(c["high"]), color)
                    upper, lower = sorted((y(c["open"]), y(c["spx"])))
                    parts.append(f'<rect x="{x(t)-2.3:.2f}" y="{upper:.2f}" width="4.6" height="{max(1,lower-upper):.2f}" fill="{color}"/>')
                for fieldname in ("high", "low"):
                    level = opening[fieldname]
                    line(x(opening["available_at"]), y(level), RIGHT, y(level), "#637281", True)
            previous = None
            for t, value in series:
                if value is None or not start <= t <= stop:
                    previous = None
                    continue
                if previous is not None:
                    line(x(previous[0]), y(previous[1]), x(t), y(value), PALETTE["vwap" if field == "spx" else field])
                previous = t, value
        else:
            txt(LEFT + 12, top + 30, "No accepted observations")
        line(x(event), top, x(event), bottom, "#203247", True)
    txt(LEFT, 692, "ET   |   Candle clock is completed-bar availability   |   Indicator receipt times are unverified", 10)
    parts.append("</g></svg>")
    path.write_text("\n".join(parts) + "\n", encoding="utf-8")
