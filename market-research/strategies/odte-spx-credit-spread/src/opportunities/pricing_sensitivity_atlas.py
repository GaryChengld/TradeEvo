"""Standalone bounded archive sensitivity atlas, one page per authorized day."""
from collections import defaultdict

from post_entry_atlas import candles, clock, doc, table, txt
from pricing_sensitivity_engine import MAP


def link(r):
    return r["day"]+".html#"+r["id"].rsplit("/",1)[-1]


def plot(position,marks,window):
    if not marks:
        return "<p>No supported common adjusted valuation marks.</p>"
    c = position["position"]
    at = c["entry"]
    cap = window["historical_common_end"] or at+300
    width = max(c["baseline_credit"]*2,c["conservative_credit"]*2,
                *[max(m["debit_baseline"],m["debit_conservative"]) for m in marks],.1)
    xx = lambda t:22+(t-at)*925/max(cap-at,300)
    yy = lambda x:190-172*x/width
    body = []
    for credit,color in (("baseline","#55575f"),("conservative","#9c6748")):
        for threshold,stroke in ((2*c[credit+"_credit"],"4 3"),(.30*c[credit+"_credit"],"2 5")):
            end = window["last"] or min(x["at"] for x in marks)
            body.append(f'<line x1="{xx(at):.2f}" x2="{xx(end):.2f}" y1="{yy(threshold):.2f}" y2="{yy(threshold):.2f}"'
                        f' stroke="{color}" stroke-dasharray="{stroke}"/>')
        for r in marks:
            x,y = xx(r["at"]),yy(r["debit_"+credit])
            body.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="2.2" fill="{color}" opacity="{1 if r["primary"] else .35}"/>')
    return ('<svg viewBox="0 0 960 205" role="img" aria-label="Archived common adjusted debit dots and Policy D reference thresholds">'
            +"".join(body)+"</svg>")


def render(root,dates,grids,positions,windows,index,arithmetic,stops,cases):
    folder = root/"atlas"
    folder.mkdir()
    by_day, marks, post = defaultdict(list),defaultdict(list),defaultdict(list)
    for r in positions.values():
        by_day[r["day"]].append(r)
    for r in arithmetic:
        marks[r["id"]].append(r)
    for r in stops:
        post[r["id"]].append(r)
    index_html = "<h1>MR026 pricing and stop threshold sensitivity</h1><nav>"+" ".join(
        f'<a href="{d}.html">{d}</a>' for d in dates)+"</nav><h2>Preregistered cases</h2><ol>"
    for r in cases:
        x = r["identity"]
        index_html += "<li>"+txt(r["label"])+(f' <a href="{link(x)}">{x["day"]} {x["side"]} {clock(x["entry"])}</a>'
                                             if x else " — no supported example")+"</li>"
    (folder/"index.html").write_text(doc("MR026 sensitivity atlas",index_html+"</ol>"),encoding="utf-8")
    for d in dates:
        body = '<nav><a href="index.html">All sessions and cases</a></nav><h1>MR026 '+d+"</h1>"+candles(grids[d])
        body += "<p>SPX and VWAP. Every position below retains the exact original morning entry and strikes.</p>"
        for p in sorted(by_day[d],key=lambda q:(q["entry"],q["side"],q["id"])):
            id_ = p["id"]
            raw = p["position"]
            z,w = index[id_],windows[id_]
            body += (f'<details id="{id_.rsplit("/",1)[-1]}"><summary>{clock(p["entry"])} {p["side"]} '
                     f'{raw["short"]}/{raw["long"]} · {len(w["clock"])} contiguous marks</summary>')
            body += table("Selected geometry and common support",("Entry SPX","Short","Long","Initial clearance",
                          "Baseline credit","Conservative credit","Common marks","First / last supported","Boundary"),
                          [(raw["spot"],raw["short"],raw["long"],raw["distance"],raw["baseline_credit"],raw["conservative_credit"],
                            w["common_count"],f'{clock(w["first"]) or "—"} / {clock(w["last"]) or "—"}',w["reason"])])
            body += table("Original archived outcomes",("Source","Exit clock","Status","Archived net"),
                [(n,clock(x["end"]),x["status"],x["outcome"]["pnl"]) for n,x in p["original"].items()])
            body += "<h3>Archived adjusted debit observations</h3><p>Slate Baseline, rust Conservative. Faint marks lie beyond the contiguous prefix. Dashed upper stop and lower target levels end at the support boundary.</p>"
            body += plot(p,marks[id_],w)
            body += table("Supported same-mark arithmetic",("Time","Primary","Baseline debit","Conservative debit","Credit margin",
                           "Debit margin","Combined margin","Credit target margin","Debit target margin","Mechanical stop flags"),
                          [(clock(x["at"]),x["primary"],x["debit_baseline"],x["debit_conservative"],x["credit_component"],
                            x["debit_component"],x["combined"],x["target_credit_component"],x["target_debit_component"],x["four_bits"])
                           for x in marks[id_]])
            body += table("Synthetic component lifecycles and censoring",("Combination","Debit source","Credit","Stop debit",
                           "Target debit","First mechanical stop","First mechanical target","Modeled status","Event","Censor at","Net USD"),
                          [(n,MAP[n][1],x["credit"],2*x["credit"],.30*x["credit"],clock(z["cross"][n]["stop"]),
                            clock(z["cross"][n]["target"]),x["status"],clock(x["event"]),clock(x["censor"]),x["net"])
                           for n,x in z["life"].items()])
            body += table("Observed SPX around supported modeled triggers",
                          ("Combination","Trigger","Close clearance","Minimum clearance","Strike status","Supported horizon",
                           "Further adverse SPX","Favorable SPX","Recovered to entry"),
                          [(x["scenario"],clock(x["at"]),x["observed"]["close_clearance"],x["observed"]["minimum_clearance"],
                            x["observed"]["geometry"],h,q["adverse"],q["favorable"],q["close_recovered_to_entry"])
                           for x in post[id_] for h,q in x["post"].items() if q])
            body += "</details>"
        (folder/f"{d}.html").write_text(doc(f"MR026 {d}",body),encoding="utf-8")
    return ["atlas/index.html",*[f"atlas/{d}.html" for d in dates]]
