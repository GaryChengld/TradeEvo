"""Deterministic case studies with archived market and modeled-event overlays."""

from html import escape
from itertools import product
from math import sqrt
from statistics import stdev

from context_signals.cases import draw
from phase1.data import clock, label
from phase1.reporting import write_json
from .context import MATCH


def choose(timing, partitions, trades, formations, stages, cells):
    designated = [r for r in timing if r["spread"] == "d10w10" and r["pricing"] == "baseline"]
    d = [r for r in partitions if (r["spread"], r["pricing"], r["cap"]) == ("d10w10", "baseline", 1)]
    f = {r["day"]: r for r in formations}
    early = {r["day"]: r["features"] for r in stages if r["stage"] == "A"}
    rows = designated_trades(trades, [r["day"] for r in d])
    by_day_cells = {(r["day"], r["entry"]): r for r in cells.values() if r["spread"] == "d10w10"}
    cases = []
    for name, match in (
            ("A-same-mark", lambda r: r["class"] == "same"),
            ("B-later-better", lambda r: r["class"] == "later" and r["e04_outcome"]["net_pnl_dollars"] > r["b_outcome"]["net_pnl_dollars"]),
            ("C-later-worse", lambda r: r["class"] == "later" and r["e04_outcome"]["net_pnl_dollars"] < r["b_outcome"]["net_pnl_dollars"])):
        eligible = sorted((r["day"], r["e04_entry"]) for r in designated if match(r))
        cases.append((name, eligible[0][0] if eligible else None, None))
    for name, eligible in (
            ("D-b-only-loser", [r["day"] for r in d if r["group"] == "b_only" and r["b_known"] < 0]),
            ("E-b-only-winner", [r["day"] for r in d if r["group"] == "b_only" and r["b_known"] > 0]),
            ("F-e04-loser", [r["day"] for r in d if (r["e04_resolved_daily"] or 0) < 0]),
            ("G-late-formation", [day for day, row in f.items() if (row["first_e04"] or 0) >= clock("11:30")])):
        cases.append((name, min(eligible, default=None), None))
    supported = [day for day, vector in early.items() if f[day]["first_b"] is not None and
                 vector and all(vector[k] is not None for k in MATCH)]
    scales = {k: (stdev(early[day][k] for day in supported) or 1.) if len(supported) > 1 else 1. for k in MATCH}
    left = [day for day in supported if f[day]["first_e04"] is not None]
    right = [day for day in supported if f[day]["first_e04"] is None]
    pairs = ((sqrt(sum(((early[a][k] - early[b][k]) / scales[k]) ** 2 for k in MATCH)), a, b)
             for a, b in product(left, right))
    close = min(pairs, default=None)
    cases.extend((("H-observed", close[1] if close else None, close[0] if close else None),
                  ("H-unobserved", close[2] if close else None, close[0] if close else None)))
    for name, day, distance in cases:
        if day is None:
            yield {"case": name, "day": None, "support": "absent"}
            continue
        b, e = rows[day]
        entry = next((t for t in (e["entry"] if e else None, b["entry"] if b else None,
                                  f[day]["first_e04"], f[day]["first_b"]) if t is not None), None)
        yield {"case": name, "day": day, "entry": entry, "features": by_day_cells[(day, entry)],
               "trade": e or b, "b_trade": b, "e04_trade": e, "stage_a": early[day], "paired_distance": distance,
               "formation": f[day]}


def designated_trades(trades, dates):
    return {day: tuple(next(iter(trades[(book, "d10w10", "baseline", 1, day)]), None)
                       for book in ("B", "E04")) for day in dates}


def render(folder, cases, market):
    output = folder / "cases"
    output.mkdir()
    charts, details = [], []
    for item in cases:
        if item["day"] is None:
            details.append(item)
            continue
        data = market[item["day"]]
        path = output / f'{item["case"]}.svg'
        draw(path, item, data)
        x = lambda t: 96 + (t - clock("09:30")) / (clock("15:00") - clock("09:30")) * 988
        b = [r["entry"] for r in data["points"] if r["signals"]["B"] is True]
        e = [r["entry"] for r in data["points"] if r["signals"]["E04"] is True]
        overlays = []
        for key, color, marks, y in (("B", "#2b6199", b, 87), ("E04", "#d47b28", e, 93)):
            overlays.append(f'<text x="17" y="{y + 3}" fill="{color}" font-size="9">{key} raw</text>')
            for t in marks:
                overlays.append(f'<circle cx="{x(t):.2f}" cy="{y}" r="2.1" fill="{color}"/>')
            trade = item["b_trade" if key == "B" else "e04_trade"]
            if trade:
                event = trade["outcome"]
                for t in (trade["entry"], event["exit_second"] if event else None):
                    if t is not None:
                        overlays.append(f'<line x1="{x(t):.2f}" x2="{x(t):.2f}" y1="104" y2="359" stroke="{color}" stroke-dasharray="4 4"/>')
                summary = (f'{label(trade["entry"])} to {label(event["exit_second"])} {event["reason"]} '
                           f'USD {event["net_pnl_dollars"]:.2f}' if event else
                           f'{label(trade["entry"])} unresolved')
            else:
                summary = "no admission"
            overlays.append(f'<text x="600" y="{22 if key == "B" else 40}" fill="{color}" font-size="11">{escape(key + " modeled: " + summary)}</text>')
        source = path.read_text(encoding="utf-8")
        path.write_text(source.replace("</g></svg>", "\n".join(overlays) + "\n</g></svg>"), encoding="utf-8")
        charts.append(path)
        details.append({**item, "b_raw": b, "e04_raw": e, "observations": data["observations"]})
    summary = folder / "cases.json"
    write_json(summary, details)
    return [summary, *charts]


def equity_chart(path, curves):
    lines = {book: [r for r in curves if (r["variant"], r["spread"], r["pricing"]) == (book, "d10w10", "baseline")]
             for book in ("B", "E04")}
    values = [r["cumulative"] for rows in lines.values() for r in rows] + [0.]
    lo, hi = min(values), max(values)
    width, height = 1010, 440
    x = lambda i: 82 + 900 * i / max(1, len(lines["B"]) - 1)
    y = lambda v: 380 - (v - lo) / max(1, hi - lo) * 300
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}">',
           '<rect width="1010" height="440" fill="white"/>',
           '<g font-family="Arial,sans-serif" fill="#24354a" font-size="12">',
           '<text x="82" y="30" font-size="21">MR011 cumulative assessed modeled P&amp;L (USD)</text>']
    for val in (lo, (lo + hi) / 2, hi, 0):
        svg.append(f'<line x1="82" x2="982" y1="{y(val):.2f}" y2="{y(val):.2f}" stroke="#dee5ec"/>')
        svg.append(f'<text x="16" y="{y(val)+4:.2f}">{val:,.0f}</text>')
    for k, color, left in (("B", "#2b6199", 700), ("E04", "#b66222", 830)):
        pts = " ".join(f'{x(i):.2f},{y(r["cumulative"]):.2f}' for i, r in enumerate(lines[k]))
        svg.append(f'<polyline points="{pts}" fill="none" stroke="{color}" stroke-width="2"/>')
        svg.append(f'<text x="{left}" y="55" fill="{color}">{k}</text>')
    for i, r in enumerate(lines["B"]):
        if i == 0 or lines["B"][i-1]["day"][:7] != r["day"][:7]:
            svg.append(f'<text x="{x(i):.2f}" y="408">{r["day"][:7]}</text>')
    svg.append("</g></svg>")
    path.write_text("\n".join(svg) + "\n", encoding="utf-8")
