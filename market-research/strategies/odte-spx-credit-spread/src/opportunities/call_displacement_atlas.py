"""Lightweight deterministic MR024 daily atlas."""
from collections import defaultdict
from html import escape


def text(value):
    return escape("—" if value is None else f"{value:.2f}" if isinstance(value,float) else str(value))


def clock(t):
    return None if t is None else f"{t//3600:02d}:{t%3600//60:02d}"


def page(title, body):
    return ('<!doctype html><html lang="en"><meta charset="utf-8"><title>'+escape(title)+'</title>'
            '<style>body{font:15px system-ui;color:#203137;margin:2em}main{max-width:1300px;margin:auto}'
            'table{border-collapse:collapse;width:100%;font-size:13px}td,th{padding:.35em;border-bottom:1px solid #cbd8d6;'
            'text-align:right}nav a{display:inline-block;margin:.4em}svg{background:#f1f6f5;width:100%}</style>'
            '<main>'+body+'</main></html>')


def table(headers, records):
    return "<table><tr>"+"".join("<th>"+text(x)+"</th>" for x in headers)+"</tr>"+"".join(
        "<tr>"+"".join("<td>"+text(x)+"</td>" for x in r)+"</tr>" for r in records)+"</table>"


def chart(grid, features, admissions):
    candles = sorted((r for r in grid.values() if r["candle"] and 34200<=r["at"]<43200),key=lambda r:r["at"])
    bounds = [r["candle"][k] for r in candles for k in ("low","high","vwap") if r["candle"][k] is not None]
    if not bounds:
        return ""
    lo,hi = min(bounds),max(bounds)
    xx = lambda t:30+(t-34200)*915/9000
    yy = lambda v:250-227*(v-lo)/(hi-lo or 1)
    bp = [f["displacement"] for f in features if f["displacement"] is not None]+[10]
    bmin,bmax = min(bp),max(bp)
    by = lambda v:380-100*(v-bmin)/(bmax-bmin or 1)
    svg = []
    for r in candles:
        o,c,h,l = (yy(r["candle"][k]) for k in ("open","spx","high","low"))
        x = xx(r["at"])
        color = "#087961" if c<=o else "#a83e55"
        svg.append(f'<line x1="{x:.2f}" x2="{x:.2f}" y1="{h:.2f}" y2="{l:.2f}" stroke="{color}"/>')
        svg.append(f'<rect x="{x-4:.2f}" y="{min(o,c):.2f}" width="8" height="{max(1,abs(c-o)):.2f}" fill="{color}"/>')
    def poly(vals,y,color):
        points = " ".join(f"{xx(t):.2f},{y(v):.2f}" for t,v in vals)
        return f'<polyline points="{points}" fill="none" stroke="{color}" stroke-width="2"/>'
    svg.append(poly([(r["at"],r["candle"]["vwap"]) for r in candles if r["candle"]["vwap"] is not None],yy,"#46556d"))
    opening = next((f["opening"] for f in features if isinstance(f["opening"],dict)),None)
    if opening:
        for h in ("high","low"):
            if opening.get(h) is not None:
                svg.append(poly([(36000,opening[h]),(42900,opening[h])],yy,"#8e4b88"))
    svg.append(poly([(36000,10),(42900,10)],by,"#af7332"))
    for a,b in zip(features,features[1:]):
        if a["displacement"] is not None and b["displacement"] is not None:
            svg.append(poly([(r["entry"],r["displacement"]) for r in (a,b)],by,"#216b89"))
    for i,r in enumerate(admissions):
        x = xx(r["admission"]["entry"])
        svg.append(f'<line x1="{x:.2f}" x2="{x:.2f}" y1="22" y2="381" stroke="#526b67" stroke-dasharray="4 5"/>')
        svg.append(f'<text x="{x+3:.2f}" y="{28+18*i}" font-size="13">{r["book"]}</text>')
    return '<svg viewBox="0 0 970 390" role="img" aria-label="SPX candles, VWAP, opening range and 30-minute Call displacement">'+"".join(svg)+"</svg>"


def atlas(root, dates, grids, fday, templates, decisions, records, opportunities, zones, later, cases, risk):
    folder = root/"atlas"
    folder.mkdir()
    links = " ".join(f'<a href="{d}.html">{d}</a>' for d in dates)
    selected = []
    for c in cases:
        r = c["selection"]
        link = f' <a href="{r["day"]}.html">{r["day"]} {clock(r.get("entry")) or ""}</a>' if r else " — absent"
        selected.append("<li>"+text(c["category"])+link+"</li>")
    (folder/"index.html").write_text(page("MR024 daily atlas","<h1>MR024 daily atlas</h1><nav>"+links+
        "</nav><h2>Preregistered cases</h2><ol>"+"".join(selected)+"</ol>"),encoding="utf-8")
    groups = []
    for source in (decisions,records,opportunities,zones,later):
        grouped = defaultdict(list)
        for r in source:
            grouped[r["day"]].append(r)
        groups.append(grouped)
    for d in dates:
        dm, dr, dw, dz, dl = (g[d] for g in groups)
        f = fday[d]
        entries = [r for r in dr if r["position"] and r["scenario"]=="baseline"]
        t = templates[d]
        donor = t["donor"] or {}
        body = f'<a href="index.html">All sessions and cases</a><h1>MR024 {d}</h1><h2>Decision-time market observations</h2>'
        body += chart(grids[d],f,entries)+"<p>Blue displacement. Amber 10 bp threshold. Slate VWAP.</p>"
        m = {r["entry"]:r for r in dm if r["role"]=="E"}
        body += table(("Clock","Opening range state","Displacement bp","Episode","Range15","Range30","PCV2 feasible","Common eligible"),
                      [(clock(r["entry"]),r.get("or_state") if r["opening"] else "Incomplete",r["displacement"],
                        m[r["entry"]]["episode"],r["ranges"]["15"],r["ranges"]["30"],bool(m[r["entry"]]["position_id"]),
                        m[r["entry"]]["eligible"]) for r in f])
        body += "<h2>Frozen admissions and causal Control B template</h2>"
        body += table(("Status","Donor day","Clock segment","Range category","Donor count"),
                      [(t["status"],donor.get("day"),clock(donor.get("segment")),donor.get("category"),len(t["donors"]))])
        body += table(("Book","Status","Entry","Short strike","Long strike"),
                      [(r["book"],r["status"],clock((r["admission"] or {}).get("entry")),
                        (r["position"] or {}).get("short"),(r["position"] or {}).get("long")) for r in dr if r["scenario"]=="baseline"])
        body += "<h2>Future observed SPX risk</h2>"
        body += table(("Clock","5 min","15 min","30 min","60 min","120 min","Deadline"),
                      [(clock(r["entry"]),*((p.get(h) or {}).get("adverse") for h in ("5","15","30","60","120","deadline")))
                        for r in f for p in [risk[d,r["entry"],"CALL"]["paths"]]])
        body += "<h2>Archived modeled lifecycles</h2>"
        body += table(("Book","Scenario","Status","Exit reason","Exit time","Net USD"),
                      [(r["book"],r["scenario"],r["state"],(r["outcome"] or {}).get("exit_reason"),
                        clock(((r["outcome"] or {}).get("exit_event") or {}).get("exit_second")),r["pnl"]) for r in dr])
        body += "<h2>Hindsight opportunity catalog</h2>"
        body += table(("Book","Window","First","Last","Captured","Missed reason"),
                      [(w["book"],w["window"],clock(w["marks"][0]),clock(w["marks"][-1]),w["captured"],w["reason"]) for w in dw])
        body += table(("Stable zone","Start","End","Marks"),
                      [(z["zone_id"],clock(z["start"]),clock(z["end"]),z["marks"]) for z in dz if z["stable"] and z["side"]=="CALL"])
        body += table(("Nonfavorable E01","First later favorable","Cap alone","Same episode","Modeled payoff difference"),
                      [(clock(r["entry"]),clock(r["later"]),r["cap_only"],r["same_episode"],r["payoff_delta"]) for r in dl])
        (folder/f"{d}.html").write_text(page(f"MR024 {d}",body),encoding="utf-8")
    return ["atlas/index.html",*(f"atlas/{d}.html" for d in dates)]
