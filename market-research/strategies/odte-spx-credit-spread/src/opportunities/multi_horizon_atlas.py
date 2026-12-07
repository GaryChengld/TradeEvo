"""Daily MR028 observed-risk atlas using the existing SVG and HTML primitives."""
from collections import defaultdict
from html import escape

from displacement_atlas import dot, line, panel, series, text, x_axis
from multi_horizon_matches import SIDE, membership
from multi_horizon_paths import PRIMARY
from phase1.data import label
from practical_atlas import html_start
from practical_source import market_profile
from risk_discovery_atlas import COL
from risk_discovery_market import SIDES


def shown(value, decimals=2):
    return "Unknown" if value is None else f"{value:.{decimals}f}"


def figure(day, grid, features, risk, windows):
    out = ['<svg xmlns="http://www.w3.org/2000/svg" width="100%" viewBox="0 0 958 1060" role="img">',
           text(16, 27, day + " | SPX morning risk", 22),
           text(16, 55, "Blue = Put. Red = Call. Panels 1–2 use market observations and entry-time features.", 13),
           text(16, 76, "Panels 3–8 use hindsight risk labels and future paths.", 13)]
    bars = [r for r in grid.values() if r["candle"] and 34500 <= r["at"] < 54000]
    q, y = panel(0, "SPX and morning decision marks", "The chart uses five-minute observed bars.")
    limits = min(r["candle"]["low"] for r in bars), max(r["candle"]["high"] for r in bars)
    scale = series(q, y, [([(r["at"], r["candle"]["spx"]) for r in bars], "#344961", False)], limits)
    for r in bars:
        x = x_axis(r["at"])
        b = r["candle"]
        q.extend((line(x, scale(b["low"]), x, scale(b["high"]), "#8897a5"),
                  line(x-1, scale(b["open"]), x+1, scale(b["spx"]), "#344961", 2)))
    for r in features:
        if r["spot"] is not None:
            q.append(dot(x_axis(r["entry"]), scale(r["spot"]), "#225697", 2.2))
    out.extend(q)
    q, y = panel(1, "Entry-known trailing range", "15-minute range in SPX points, before the decision.")
    series(q, y, [([(r["entry"], r["ranges"]["15"]) for r in features], "#344961", True)])
    out.extend(q)

    q, y = panel(2, "Hindsight morning windows", "Solid spans = SLR windows. Pale dots = early-safe delayed-expansion marks.")
    for w in windows:
        z = y + (40 if w["side"] == "PUT" else 65)
        q.append(line(x_axis(w["start"])-1, z, x_axis(w["end"])+2, z, COL[w["side"]], 4))
    for f in features:
        for s in SIDES:
            if risk[day, f["entry"], s]["label"]["delayed"]:
                q.append(dot(x_axis(f["entry"]), y + (40 if s == "PUT" else 65), "#a8732d", 2))
    out.extend(q)
    for i, horizon in enumerate(PRIMARY, 3):
        q, y = panel(i, f"Future {horizon}-minute adverse excursion", "SPX points measured from each morning decision.")
        series(q, y, [([(f["entry"], (risk[day, f["entry"], s]["paths"][horizon] or {}).get("adverse"))
                         for f in features], COL[s], True) for s in SIDES])
        out.extend(q)
    q, y = panel(7, "Observed 120-minute path after the first supported mark", "Signed adverse SPX close displacement after entry.")
    first = next((f for f in features if all(risk[day, f["entry"], s]["paths"]["120"] for s in SIDES)), None)
    if first:
        series(q, y, [([(step[0], step[2]) for step in risk[day, first["entry"], s]["paths"]["120"]["steps"]], COL[s], False)
                      for s in SIDES])
    out.extend(q)
    return "".join(out) + "</svg>"


def details(day, features, risk, selected):
    out = ["<h2>Morning decisions</h2>",
           "<p>C01–C06 are entry-known conditions. P1–P7 and future excursions are hindsight labels. "
           "Payoff is from the archived modeled scenario.</p>",
           "<table><tr><th>Decision</th><th>Side</th><th>Conditions true</th><th>Path class</th>"
           "<th>A15 / A30 / A60 / A120</th><th>Baseline / Conservative USD</th></tr>"]
    for f in features:
        for side in SIDES:
            r = risk[day, f["entry"], side]
            p = selected.get((day, f["entry"], side))
            tags = ", ".join(c for c, s in SIDE.items() if s == side and membership(f, c) is True) or "—"
            paths = " / ".join(shown((r["paths"][h] or {}).get("adverse"), 1) for h in PRIMARY)
            payoff = " / ".join(shown(p["pricing"][s]["pnl"]) for s in ("baseline", "conservative")) if p else "—"
            out.append(f'<tr id="{f["entry"]}-{side}"><td>{label(f["entry"])}</td><td>{side}</td><td>{tags}</td>'
                       f'<td>{r["label"]["category"]}</td><td>{paths}</td><td>{payoff}</td></tr>')
    return "".join(out) + "</table>"


def render(root, dates, audit, features, risk, windows, selected, cases):
    folder = root / "atlas"
    folder.mkdir()
    featured, windowed = defaultdict(list), defaultdict(list)
    for f in features:
        featured[f["day"]].append(f)
    for w in windows:
        windowed[w["day"]].append(w)
    out = [html_start("MR028 Multi-Horizon Market Risk"), "<h1>MR028 daily atlas</h1><h2>Representative cases</h2><ul>"]
    names = []
    for name, case in cases.items():
        title = escape(name)
        if case:
            d = case["day"]
            target = f'#{case["entry"]}-{case["side"]}' if "entry" in case and "side" in case else ""
            out.append(f'<li><a href="{d}.html{target}">{title} · {d}</a></li>')
        else:
            out.append(f"<li>{title} · Absent</li>")
    out.append("</ul><h2>Authorized sessions</h2><ul>")
    for day in dates:
        grid, _ = market_profile(day, audit)
        page = f"atlas/{day}.html"
        body = html_start(day) + f'<p><a href="index.html">All sessions</a></p><h1>{day}</h1>'
        body += figure(day, grid, featured[day], risk, windowed[day])
        body += details(day, featured[day], risk, selected) + "</body></html>"
        (root / page).write_text(body, encoding="utf-8", newline="\n")
        names.append(page)
        out.append(f'<li><a href="{day}.html">{day}</a></li>')
    (folder / "index.html").write_text("".join(out) + "</ul></body></html>", encoding="utf-8", newline="\n")
    return names + ["atlas/index.html"]
