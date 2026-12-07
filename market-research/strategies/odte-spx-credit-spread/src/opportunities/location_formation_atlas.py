"""Static MR029 daily pages, using inherited HTML and SVG chart helpers."""
from collections import defaultdict
from html import escape

from displacement_atlas import dot, line, panel, series, text, x_axis
from multi_horizon_atlas import shown
from phase1.data import label
from practical_atlas import html_start
from practical_source import market_profile


def svg(day, grid, marks, cases, windows, admission):
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="100%" viewBox="0 0 958 684" role="img">',
             text(14,28,day+" | Call Location and SLR",22),
             text(14,55,"Panels 1–3 show observed or decision-known state.",13),
             text(14,76,"Panel 4 shows hindsight SLR and later compatible opportunities.",13)]
    candles = [r for r in grid.values() if r["candle"] and 34500<=r["at"]<54000]
    chart,y = panel(0,"SPX observed path","Outlined mark is the original E02 admission when available.")
    limits = min(r["candle"]["low"] for r in candles),max(r["candle"]["high"] for r in candles)
    scale = series(chart,y,[([(r["at"],r["candle"]["spx"]) for r in candles],"#3c5673",False)],limits)
    for r in candles:
        x=x_axis(r["at"])
        chart.append(line(x,scale(r["candle"]["low"]),x,scale(r["candle"]["high"]),"#9ab1bd"))
    if admission:
        chart.append(dot(x_axis(admission["entry"]),scale(admission["position"]["spot"]),"#b45738",4))
    parts.extend(chart)
    chart,y = panel(1,"Decision-known Session Location","The upper-quarter boundary is 0.75. Gaps represent unavailable values.")
    series(chart,y,[([(r["entry"],r["location"]) for r in marks],"#195475",True),
                   ([(marks[0]["entry"],.75),(marks[-1]["entry"],.75)],"#a8573a",True)],(0,1))
    parts.extend(chart)
    chart,y = panel(2,"Causal episode age","Minutes since supported fresh origin. Left-censored ages are unknown.")
    series(chart,y,[([(r["entry"],r["observable_age"]) for r in marks],"#245778",True)])
    for r in marks:
        if r["state"]=="left_censored":
            chart.append(dot(x_axis(r["entry"]),y+83,"#9d7a9d"))
    parts.extend(chart)
    chart,y = panel(3,"Hindsight SLR windows and later marks","Green spans are SLR. Orange dots are later common-eligible SLR marks.")
    for w in windows:
        chart.append(line(x_axis(w["start"])-1,y+45,x_axis(w["end"])+2,y+45,
                          "#13675b" if w["captured"] else "#4e9d78",4))
    for r in cases:
        if r["layers"]["common"]:
            chart.append(dot(x_axis(r["entry"]),y+68,"#c0673c",3))
    if admission:
        chart.append(line(x_axis(admission["entry"]),y+22,x_axis(admission["entry"]),y+82,"#273b4b",2))
    parts.extend(chart)
    return "".join(parts)+"</svg>"


def render(root, dates, audit, timeline, risk, windows, admissions, links, books, cases):
    folder = root / "atlas"
    folder.mkdir()
    wday, lday, bday = defaultdict(list),defaultdict(list),defaultdict(list)
    for w in windows:
        wday[w["day"]].append(w)
    for l in links:
        lday[l["day"]].append(l)
    for b in books:
        bday[b["day"]].append(b)
    by_admission = {r["day"]:r for r in admissions}
    out = [html_start("MR029 Call Location SLR"),"<h1>MR029 daily atlas</h1><h2>Representative cases</h2><ul>"]
    for name,c in cases.items():
        name = escape(name)
        if c:
            out.append(f'<li><a href="{c["day"]}.html#{c["entry"]}">{name} · {c["day"]} {label(c["entry"])}</a></li>')
        else:
            out.append(f"<li>{name} · Absent</li>")
    out.append("</ul><h2>Authorized sessions</h2><ul>")
    pages = []
    for day in dates:
        grid,_ = market_profile(day,audit)
        marks = [r for (d,t),r in timeline.items() if d==day]
        admission = by_admission.get(day)
        opportunities = {r["entry"]:r for r in lday[day]}
        body = html_start(day)+f'<p><a href="index.html">All sessions</a></p><h1>{day}</h1>'
        body += svg(day,grid,marks,lday[day],wday[day],admission)
        head = ["<h2>Frozen books</h2><ul>"]
        for b in bday[day]:
            stamp = label(b["entry"]) if b["entry"] else b["status"]
            head.append(f'<li>{b["book"]} · {escape(stamp)}</li>')
        head.append("</ul>")
        if admission:
            b,c = (shown(admission["pricing"][s]["pnl"]) for s in ("baseline","conservative"))
            head.append(f"<p>Archived E02 modeled P&amp;L USD. Baseline {b}. Conservative {c}.</p>")
        body += "".join(head)+"<h2>Morning observations</h2>"
        body += ("<table><tr><th>Clock</th><th>Location</th><th>Causal episode age</th><th>Hindsight risk</th>"
                 "<th>Later SLR eligibility</th><th>Cap-attribution / Baseline state</th></tr>")
        for r in marks:
            t=r["entry"]
            path = risk[day,t]
            info = opportunities.get(t)
            val = path["label"]["category"]
            status = "Outside" if r["qualifies"] is False else r["state"] if r["qualifies"] else "Unknown"
            eligible = ("Common-eligible" if info["layers"]["common"] else
                        "Location only" if info["layers"]["location"] else "Outside or unknown") if info else "—"
            blocked = ("Cap only / "+info["original_open_state"]["baseline"]) if info and info["layers"]["cap_only"] else "—"
            body += (f'<tr id="{t}"><td>{label(t)}</td><td>{shown(r["location"],3)}</td><td>{shown(r["observable_age"],0)}'
                     f' · {escape(status)}</td><td>{val}</td><td>{eligible}</td><td>{blocked}</td></tr>')
        name = f"atlas/{day}.html"
        (root/name).write_text(body+"</table></body></html>",encoding="utf-8",newline="\n")
        pages.append(name)
        out.append(f'<li><a href="{day}.html">{day}</a></li>')
    (folder/"index.html").write_text("".join(out)+"</ul></body></html>",encoding="utf-8",newline="\n")
    return pages+["atlas/index.html"]
