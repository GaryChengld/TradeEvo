"""Read-only deterministic daily MR025 atlas and exact position index."""
from collections import defaultdict
from html import escape

from post_entry_market import COLUMNS


def txt(x):
    return escape("—" if x is None else f"{x:.2f}" if isinstance(x,float) else str(x))


def clock(t):
    return None if t is None else f"{t//3600:02d}:{t%3600//60:02d}"


def doc(title,body):
    return ('<!doctype html><html lang="en"><meta charset="utf-8"><title>'+escape(title)+'</title>'
            '<style>body{font:15px system-ui;color:#20323a;background:#f7f8f6;margin:2em}main{max-width:1400px;margin:auto}'
            'table{border-collapse:collapse;width:100%;font-size:13px}td,th{padding:.35em;border-bottom:1px solid #cbd8d6;'
            'text-align:right}nav a{display:inline-block;margin:.4em}svg{background:white;width:100%}summary{padding:.7em;'
            'font-weight:600;cursor:pointer}details{border-bottom:1px solid #bac9c8}</style><main>'+body+'</main></html>')


def table(title, cols, data):
    return "<h3>"+escape(title)+"</h3><table><tr>"+"".join("<th>"+txt(k)+"</th>" for k in cols)+"</tr>"+"".join(
        "<tr>"+"".join("<td>"+txt(k)+"</td>" for k in row)+"</tr>" for row in data)+"</table>"


def path(points,xx,yy,color):
    coords = " ".join(f"{xx(t):.2f},{yy(v):.2f}" for t,v in points if v is not None)
    return f'<polyline points="{coords}" fill="none" stroke="{color}" stroke-width="1.8"/>'


def candles(grid):
    prices = sorted((r for r in grid.values() if r["candle"] and 34200<=r["at"]<=54010),key=lambda r:r["at"])
    limits = [r["candle"][k] for r in prices for k in ("low","high","vwap") if r["candle"][k] is not None]
    if not limits:
        return ""
    lo,hi = min(limits),max(limits)
    xx = lambda t:15+(t-34200)*970/19810
    yy = lambda v:205-(v-lo)*190/(hi-lo or 1)
    elements = []
    for r in prices:
        b = r["candle"]
        t = xx(r["at"])
        o,c,h,l = (yy(b[k]) for k in ("open","spx","high","low"))
        color = "#057565" if c<=o else "#a8394c"
        elements.extend((f'<line x1="{t:.2f}" x2="{t:.2f}" y1="{h:.2f}" y2="{l:.2f}" stroke="{color}"/>',
                         f'<rect x="{t-3:.2f}" y="{min(o,c):.2f}" width="6" height="{max(1,abs(o-c)):.2f}" fill="{color}"/>'))
    elements.append(path([(r["at"],r["candle"]["vwap"]) for r in prices],xx,yy,"#596778"))
    return '<svg viewBox="0 0 1000 220" role="img" aria-label="SPX session candles and VWAP">'+"".join(elements)+"</svg>"


def buffer_plot(entry,geometry,exits):
    if not geometry:
        return "<p>Contiguous post-entry SPX path unsupported.</p>"
    times = geometry[-1]["at"]-entry
    a,b = min([0.]+[x["net"] for x in geometry]),max([1.]+[x["peak"] for x in geometry])
    xx = lambda t:20+(t-entry)*948/max(times,300)
    yy = lambda v:170-(v-a)*155/(b-a)
    marks = [path([(entry,0),*[(q["at"],q[k]) for q in geometry]],xx,yy,c)
             for k,c in (("net","#297e7a"),("peak","#a76736"))]
    for q in exits:
        if q["end"] and q["end"]<=geometry[-1]["at"]:
            x = xx(q["end"])
            marks.append(f'<line x1="{x:.2f}" x2="{x:.2f}" y1="10" y2="175" stroke="#596778" stroke-dasharray="4 5"/>')
    return '<svg viewBox="0 0 990 185" role="img" aria-label="Observed net and peak buffer consumption with archived exit markers">'+"".join(marks)+"</svg>"


def render(root,dates,grids,positions,fixed,geometry,lifecycles,recoveries,cases,warning):
    folder = root/"atlas"
    folder.mkdir()
    by_date, warns = defaultdict(list),defaultdict(list)
    for r in positions.values():
        by_date[r["day"]].append(r)
    for r in warning:
        warns[r["id"]].append(r)
    def detail_link(r):
        return r["day"]+".html#"+r["id"].rsplit("/",1)[-1]
    index = "<h1>MR025 post-entry risk atlas</h1><nav>"+" ".join(f'<a href="{d}.html">{d}</a>' for d in dates)+"</nav>"
    index += "<h2>Preregistered cases</h2><ol>"
    for c in cases:
        identity = c["identity"]
        index += "<li>"+txt(c["category"])+(f' <a href="{detail_link(identity)}">{identity["day"]} {identity["side"]} {clock(identity["entry"])}</a>'
                                           if identity else " — no supported case")+"</li>"
    (folder/"index.html").write_text(doc("MR025 post-entry risk atlas",index+"</ol>"),encoding="utf-8")
    for d in dates:
        body = '<nav><a href="index.html">All sessions and cases</a></nav><h1>'+d+"</h1>"+candles(grids[d])
        body += "<p>SPX and VWAP through the observation deadline. Open a position to see exact entry geometry and archived outcomes.</p>"
        for p in by_date[d]:
            id_ = p["id"]
            raw = p["position"]
            observed = [dict(zip(COLUMNS,row)) for row in geometry[id_]["steps"]]
            life = [lifecycles[id_,s] for s in ("baseline","conservative")]
            body += (f'<details id="{id_.rsplit("/",1)[-1]}"><summary>{clock(p["entry"])} {p["side"]} '
                     f'{raw["short"]}/{raw["long"]} · {life[0]["status"]} / {life[1]["status"]}</summary>')
            body += table("Entry position",("Spot","Short","Long","Initial buffer","Baseline credit","Conservative credit","Opening supported"),
                          [(raw["spot"],raw["short"],raw["long"],raw["distance"],raw["baseline_credit"],
                            raw["conservative_credit"],bool(p["entry_feature"]["opening"]))])
            body += "<h3>Observed post-entry strike buffer</h3><p>Teal net consumption. Amber peak consumption. Dashed archived exit observations.</p>"
            body += buffer_plot(p["entry"],observed,life)
            body += table("Supported causal observation samples",
                ("Clock","SPX","Remaining buffer","Net","Peak","5m change","15m change","30m change","15m range","30m range","VIX"),
                [(clock(x["at"]),*(x[k] for k in ("spot","clearance","net","peak","d5","d15","d30","range15","range30","vix")))
                 for x in observed])
            body += table("Fixed observed future SPX paths",
                ("Horizon","Observations through","Adverse","Favorable","Minimum clearance","Strict penetration"),
                [(h,clock(q.get("end")),q.get("adverse"),q.get("favorable"),q.get("minimum_clearance"),clock(q.get("penetration_at")))
                 for h,value in fixed[id_]["paths"].items() for q in [value or {}]])
            body += table("Actual archived model outcomes",
                ("Scenario","Status","Exit","Holding min","Target debit","Stop reference debit","Exit debit","Net USD","Opportunity label"),
                [(r["scenario"],r["status"],clock(r["end"]),r["outcome"]["hold"],.30*r["outcome"]["credit"],
                  2*r["outcome"]["credit"],(r["outcome"]["exit_event"] or {}).get("debit_points"),r["outcome"]["pnl"],
                  r["opportunity"]["window_id"]) for r in life])
            body += table("Supported archived valuation marks",
                ("Scenario","Clock","Adjusted model debit","Stop margin points"),
                [(r["scenario"],clock(at),2*r["outcome"]["credit"]-head,-head) for r in life for at,head in r["headroom"]])
            body += table("Post-entry warning landmarks, conditional on being open",
                ("Scenario","Elapsed minutes","Support","Net buffer use","15m change","Buffer / range","Observed 15m adverse","Headroom"),
                [(r["scenario"],r["landmark"],r["status"],*(r[k] for k in ("W01","W02","W03","W04","W05"))) for r in warns[id_]])
            body += table("Post-stop market behavior",
                ("Scenario","Horizon","Support","More adverse","Favorable","Entry recovery, close","Entry recovery, OHLC"),
                [(r["scenario"],h,q["supported"],q.get("adverse"),q.get("favorable"),q.get("R4_close"),q.get("R4_ohlc"))
                 for r in life for h,q in recoveries.get((id_,r["scenario"]),{}).get("paths",{}).items()])
            body += "</details>"
        (folder/f"{d}.html").write_text(doc(f"MR025 {d}",body),encoding="utf-8")
    return ["atlas/index.html",*[f"atlas/{d}.html" for d in dates]]
