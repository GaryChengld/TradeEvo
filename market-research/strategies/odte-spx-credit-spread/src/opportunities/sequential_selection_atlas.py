"""MR030 daily causal decisions and retrospective context using inherited chart helpers."""
from collections import defaultdict
from html import escape

from displacement_atlas import dot, line, panel, series, text, x_axis
from multi_horizon_atlas import shown
from phase1.data import label
from practical_atlas import html_start
from practical_source import market_profile


def chart(day,grid,observations,windows):
    parts=['<svg xmlns="http://www.w3.org/2000/svg" width="100%" viewBox="0 0 958 684" role="img">',
           text(14,28,day+" | MR030 Call sequential selection",22),
           text(14,55,"Panels 1–3 show decision-known information. Panel 4 uses future underlying prices.",13)]
    candles=[r for r in grid.values() if r["candle"] and 34500<=r["at"]<54000]
    q,y=panel(0,"Observed SPX","Admission window is 10:00–12:00 ET.")
    lo,hi=min(r["candle"]["low"] for r in candles),max(r["candle"]["high"] for r in candles)
    scale=series(q,y,[([(r["at"],r["candle"]["spx"]) for r in candles],"#345776",False)],(lo,hi))
    for r in candles:
        x=x_axis(r["at"])
        q.append(line(x,scale(r["candle"]["low"]),x,scale(r["candle"]["high"]),"#91aab5"))
    parts.extend(q)
    q,y=panel(1,"Decision-known observed Location","The orange trace marks the original upper-quarter boundary.")
    span=[(observations[0]["entry"],.75),(observations[-1]["entry"],.75)]
    series(q,y,[([(r["entry"],r["location"]) for r in observations],"#245578",True),(span,"#a65630",True)],(0,1))
    parts.extend(q)
    q,y=panel(2,"Past-only state SLR estimates on eligible marks","Green: admitted. Orange: rejected by threshold. Gray dots: missing estimate.")
    span=[(observations[0]["entry"],.5),(observations[-1]["entry"],.5)]
    viz=[r for r in observations if r["eligible"]]
    line_scale=series(q,y,[([(r["entry"],r["probability"]) for r in viz],"#26557b",True),(span,"#a65630",True)],(0,1))
    for r in viz:
        p=r["probability"]
        why=r["reason"]
        if why in ("ADMITTED","LOW_ESTIMATED_SLR_PROBABILITY","INSUFFICIENT_STATE_SUPPORT"):
            col={"ADMITTED":"#13775a","LOW_ESTIMATED_SLR_PROBABILITY":"#be642f","INSUFFICIENT_STATE_SUPPORT":"#5e6a74"}[why]
            q.append(dot(x_axis(r["entry"]),line_scale(p) if p is not None else y+83,col,4))
    parts.extend(q)
    q,y=panel(3,"Hindsight Call SLR windows","Teal bars are archived SLR windows. Dark line marks E03's frozen observation.")
    for w in windows:
        q.append(line(x_axis(w["start"])-1,y+56,x_axis(w["end"])+2,y+56,"#317e71",4))
    for r in viz:
        if r["admitted_id"]:
            x=x_axis(r["entry"])
            q.append(line(x,y+21,x,y+83,"#214a63",2))
    parts.extend(q)
    return "".join(parts)+"</svg>"


def render(root,dates,audit,decisions,window_index,market,economics,cases):
    folder=root/"atlas"
    folder.mkdir()
    dday,bday,eday=defaultdict(list),defaultdict(list),defaultdict(list)
    for r in decisions:
        dday[r["day"]].append(r)
    for r in market:
        bday[r["day"]].append(r)
    for r in economics:
        eday[r["day"]].append(r)
    index=[html_start("MR030 Sequential Opportunity Selection"),"<h1>MR030 daily atlas</h1><h2>Representative dates</h2><ul>"]
    for key,r in cases.items():
        if r:
            index.append(f'<li><a href="{r["day"]}.html#{r["entry"]}">{escape(key)} · {r["day"]} {label(r["entry"])}</a></li>')
        else:
            index.append(f"<li>{escape(key)} · Absent</li>")
    index.append("</ul><h2>Authorized dates</h2><ul>")
    names=[]
    for day in dates:
        grid,_=market_profile(day,audit)
        g=dday[day]
        body=html_start(day)+f'<p><a href="index.html">All sessions</a></p><h1>{day}</h1>'
        body+=chart(day,grid,g,window_index[day])
        body+="<h2>Common-calendar book evaluation</h2>"
        if not bday[day]:
            body+="<p>Warmup date, excluded from the evaluation calendar.</p>"
        else:
            body+="<table><tr><th>Book</th><th>Frozen time or status</th><th>SLR</th><th>Baseline P&amp;L</th><th>Conservative P&amp;L</th></tr>"
            ep={(r["book"],r["scenario"]):r["pnl"] for r in eday[day]}
            for r in bday[day]:
                b=r["book"]
                when=label(r["entry"]) if r["entry"] else r["status"]
                v="—" if r["id"] is None else "Unknown" if r["capture"] is None else "Yes" if r["capture"] else "No"
                body+=(f'<tr><td>{b}</td><td>{when}</td><td>{v}</td><td>{shown(ep[b,"baseline"])}</td>'
                       f'<td>{shown(ep[b,"conservative"])}</td></tr>')
            body+="</table>"
        body+=("<h2>Causal morning decisions</h2><table><tr><th>Time</th><th>Location</th><th>State / age</th>"
               "<th>Original eligible</th><th>History marks / dates</th><th>Historical p</th><th>E03 action</th></tr>")
        for row in g:
            t=row["entry"]
            state=row["state"] or "—"
            body+=(f'<tr id="{t}"><td>{label(t)}</td><td>{shown(row["location"],3)}</td><td>{state} / {shown(row["age"],0)}</td>'
                   f'<td>{"Yes" if row["eligible"] else "No"}</td><td>{row["state_observations"]} / {row["state_dates"]}</td>'
                   f'<td>{shown(row["probability"],3)}</td><td>{row["reason"]}</td></tr>')
        name=f"atlas/{day}.html"
        (root/name).write_text(body+"</table></body></html>",encoding="utf-8",newline="\n")
        names.append(name)
        index.append(f'<li><a href="{day}.html">{day}</a></li>')
    (folder/"index.html").write_text("".join(index)+"</ul></body></html>",encoding="utf-8",newline="\n")
    return names+["atlas/index.html"]
