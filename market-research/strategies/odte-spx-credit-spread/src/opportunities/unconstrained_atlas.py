"""Separate PCV2 atlas and deterministic comparison case links."""

from collections import defaultdict
from html import escape

from displacement_atlas import LEFT, RIGHT, dot, line, panel, series, text, x_axis
from phase1.data import label
from practical_atlas import html_start
from practical_source import market_profile

SIDE_COLORS={"PUT":"#2d6199","CALL":"#a84747"}


def cases(cells,ledger):
    supported=[r for r in cells if r["result"]]
    new=[r for r in supported if r["transition"]=="G03"]
    changed=[r for r in supported if r["transition"]=="G02"]
    f=lambda r:r["result"]["pricing"]["baseline"]
    risk=lambda r:r["result"]["risk"]["30"]
    out={}
    def choose(name,rows,rank=lambda r:0):
        p=min(rows,key=lambda r:(rank(r),r["day"],r["entry"],r["side"]),default=None)
        out[name]={k:p[k] for k in ("day","entry","side","transition")} if p else None
    for side in ("PUT","CALL"):
        choose("low_vix_added_"+side,[r for r in new if r["vix"]<15 and r["side"]==side])
    choose("added_profit",[r for r in new if (f(r)["pnl"] or 0)>0])
    choose("added_loss",[r for r in new if (f(r)["pnl"] or 0)<0])
    choose("closer_credit_improvement",[r for r in changed if r["position"]["credit_deviation"]<r["pcv1"]["credit_deviation"]])
    cp=[r for r in changed if f(r)["pnl"] is not None and r["previous_result"]["pricing"]["baseline"]["pnl"] is not None]
    delta=lambda r:f(r)["pnl"]-r["previous_result"]["pricing"]["baseline"]["pnl"]
    choose("changed_improves_payoff",[r for r in cp if delta(r)>0])
    choose("changed_worsens_payoff",[r for r in cp if delta(r)<0])
    replays={(r["day"],r["entry"]) for r in ledger if r["book"]=="E01" and r["scenario"]=="baseline"}
    choose("recovered_E01",[r for r in new if r["side"]=="PUT" and (r["day"],r["entry"]) in replays])
    short=[r for r in supported if r["position"]["distance"]<30]
    choose("short_wins_despite_adverse_terminal",[r for r in short if (f(r)["pnl"] or 0)>0 and f(r)["terminal_class"]=="adverse"])
    choose("short_stops_before_touch",[r for r in short if f(r)["exit_reason"]=="stop_loss" and f(r)["exit_strike_order"]=="no_touch"])
    choose("high_vix_distant_unchanged",[r for r in supported if r["transition"]=="G01" and r["vix"]>=25 and
                                         r["position"]["distance"]>50])
    choose("largest_new_adverse_30m",[r for r in new if risk(r)],lambda r:-risk(r)["adverse_points"])
    choose("largest_stop_overshoot",[r for r in supported if f(r)["stop_overshoot"] is not None],
           lambda r:-f(r)["stop_overshoot"])
    choose("baseline_win_conservative_stop",[r for r in supported if (f(r)["pnl"] or 0)>0 and
                    r["result"]["pricing"]["conservative"]["exit_reason"]=="stop_loss"])
    choose("missing_or_unresolved",[r for r in cells if r["transition"]=="G05" or r["result"] and not f(r)["resolved"]])
    return out


def figure(day,grid,cells,old,new,opening,ledger):
    p=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 958 1500" role="img">',
       text(16,29,f"{day}   PCV1 and PCV2 width 10",22),
       text(16,55,"Entry-known marks and model-implied strikes appear in panels 1 to 9.",12),
       text(16,76,"Panels 10 to 12 show later market observations, hindsight labels and modeled replay results.",12)]
    candles=[r for r in grid.values() if r["candle"] and r["at"]<54000]
    q,y=panel(0,"1  Completed SPX candles and VWAP","Session marks use the archived availability convention. Blue is VWAP.")
    bounds=(min(r["candle"]["low"] for r in candles),max(r["candle"]["high"] for r in candles))
    yy=series(q,y,[([(r["at"],r["candle"]["vwap"]) for r in candles],"#155b9b",False),
                   ([(r["at"],r["candle"]["spx"]) for r in candles],"#bcc4c8",False)],bounds)
    for r in candles:
        c=r["candle"]
        x=x_axis(r["at"])
        col="#257655" if c["spx"]>=c["open"] else "#a8534a"
        q.extend([line(x,yy(c["low"]),x,yy(c["high"]),col),line(x,yy(c["open"]),x,yy(c["spx"]),col,2)])
    p+=q
    q,y=panel(1,"2  Opening Range after completion","Complete range lines begin at the available-at time of the final opening bar.")
    if opening:
        series(q,y,[([(36010,opening[k]),(36310,opening[k])],"#b48824",True) for k in ("high","low")])
    else:
        q.append(text(LEFT+4,y+39,"Complete Opening Range unavailable"))
    p+=q
    for i,side in ((2,"PUT"),(3,"CALL")):
        q,y=panel(i,f"{i+1}  {side} selected short strikes","Dark is PCV2. Light is PCV1. Where identical, the dots overlap.")
        g=[r for r in cells if r["side"]==side]
        series(q,y,[([(r["entry"],r[k]["short"] if r[k] else None) for r in g],color,True)
                    for k,color in (("pcv1","#aeb9c4"),("position",SIDE_COLORS[side]))])
        p+=q
    for i,title,field in ((4,"Actual short distance (SPX points)","distance"),(5,"Adjusted Baseline credit (option points)","baseline_credit")):
        q,y=panel(i,f"{i+1}  {title}","Blue Put and red Call. Light dots are the original PCV1 selections.")
        series(q,y,[([(r["entry"],r[k][field] if r[k] else None) for r in cells if r["side"]==s],col,True)
                    for s,c in SIDE_COLORS.items() for k,col in (("pcv1","#aeb9c4"),("position",c))])
        p+=q
    for i,title,check in ((6,"Construction feasibility",lambda r:r["position"] is not None),
                          (7,"Newly feasible construction",lambda r:r["transition"]=="G03"),
                          (8,"Changed short strike",lambda r:r["transition"]=="G02")):
        q,y=panel(i,f"{i+1}  {title}","Put upper row, Call lower. Gray is not selected and × is missing input.")
        for r in cells:
            x=x_axis(r["entry"]); adj=y+(42 if r["side"]=="PUT" else 64)
            q.append(text(x,adj,"×",11) if r["transition"]=="G05" else dot(x,adj,SIDE_COLORS[r["side"]] if check(r) else "#c8d0da",2))
        p+=q
    q,y=panel(9,"10  Observed 30-minute adverse movement (points)","Paths are described from the selected timing and may extend after a modeled exit.")
    series(q,y,[([(r["entry"],r["result"]["risk"]["30"]["adverse_points"] if r["result"] and r["result"]["risk"]["30"]
                   else None) for r in cells if r["side"]==s],c,True) for s,c in SIDE_COLORS.items()])
    p+=q
    q,y=panel(10,"11  Hindsight Baseline favorable windows","Within each side the first row is PCV1 and the second PCV2.")
    for j,windows in enumerate((old,new)):
        for w in windows:
            if w["status"]=="favorable":
                yy=y+(36 if w["side"]=="PUT" else 66)+j*6
                q.append(line(x_axis(w["start"]),yy,x_axis(w["end"])+3,yy,SIDE_COLORS[w["side"]],3))
    p+=q
    q,y=panel(11,"12  Frozen MR017 admissions","Replay outcomes under both scenarios are in the table below.")
    for i,r in enumerate(v for v in ledger if v["scenario"]=="baseline"):
        yy=y+31+i*20
        q.append(text(LEFT+5,yy,r["book"],10))
        if r["entry"]:
            q.append(dot(x_axis(r["entry"]),yy,"#30697e",4))
    p+=q
    p.append("</svg>")
    return "".join(p)


def atlas(root,dates,cells,old,new,ledger,pairs,examples,features,audit):
    folder=root/"atlas"
    folder.mkdir()
    groups=defaultdict(list)
    for r in cells:
        groups[r["day"]].append(r)
    old_by,new_by,books=defaultdict(list),defaultdict(list),defaultdict(list)
    for w in old:
        old_by[w["day"]].append(w)
    for w in new:
        new_by[w["day"]].append(w)
    for q in ledger:
        books[q["day"]].append(q)
    refs=defaultdict(dict)
    for r in pairs:
        refs[r["day"],r["book"],r["scenario"]][r["reference"]]=r["reference_daily"]
    index=[html_start("PCV2 opportunity atlas"),"<h1>PCV2 opportunity atlas</h1><h2>Representative cases</h2><ul>"]
    for name,r in examples.items():
        n=escape(name.replace("_"," "))
        index.append(f'<li><a href="{r["day"]}.html">{n} · {r["day"]} · {label(r["entry"])}</a></li>'
                     if r else f"<li>{n} · unavailable</li>")
    index.append("</ul><h2>Opened sessions</h2><table><tr><th>Date</th><th>PCV1 feasible</th><th>PCV2 feasible</th></tr>")
    paths=[]
    for d in dates:
        grid,_=market_profile(d,audit)
        or_=next((features[d,r["entry"]]["context"]["opening"] for r in groups[d]
                  if features[d,r["entry"]]["context"]["opening"]),None)
        name=f"atlas/{d}.svg"
        (root/name).write_text(figure(d,grid,groups[d],old_by[d],new_by[d],or_,books[d]),encoding="utf-8",newline="\n")
        paths.append(name)
        h=[html_start(d+" PCV2"),f'<p><a href="index.html">All sessions</a></p><h1>{d}</h1>',
           f'<img src="{d}.svg" alt="{d} PCV1 and PCV2 timeline">',
           "<h2>Frozen entry replays</h2><table><tr><th>Book</th><th>Scenario</th><th>Entry</th><th>Status</th>"
           "<th>R1</th><th>R2</th><th>R3</th><th>PCV1</th><th>PCV2</th></tr>"]
        for r in books[d]:
            old_refs=refs[d,r["book"],r["scenario"]]
            amounts=[old_refs[q] for q in ("R1","R2","R3","P1")]+[r["daily_pnl"]]
            final="</td><td>".join(f"{v:.2f}" if v is not None else "unresolved" for v in amounts)
            h.append(f'<tr><td>{r["book"]}</td><td>{r["scenario"]}</td><td>{label(r["entry"]) if r["entry"] else "—"}</td>'
                     f'<td>{escape(r["state"])}</td><td>{final}</td></tr>')
        h.append("</table><details><summary>Decision and modeled outcomes</summary><table><tr><th>Time</th><th>Side</th>"
                 "<th>Geometry transition</th><th>Short / long</th><th>Distance</th><th>Credit</th><th>Baseline USD</th></tr>")
        for cell in groups[d]:
            g=cell["position"]
            values=["—"]*4
            if g:
                pn=cell["result"]["pricing"]["baseline"]["pnl"]
                values=[f'{g["short"]} / {g["long"]}',f'{g["distance"]:.2f}',f'{g["baseline_credit"]:.3f}',
                        f"{pn:.2f}" if pn is not None else "unresolved"]
            x="</td><td>".join(values)
            h.append(f'<tr><td>{label(cell["entry"])}</td><td>{cell["side"]}</td><td>{cell["transition"]}</td><td>{x}</td></tr>')
        h.append("</table></details></body></html>")
        name=f"atlas/{d}.html"
        (root/name).write_text("".join(h),encoding="utf-8",newline="\n")
        paths.append(name)
        a,b=(sum(bool(c[k]) for c in groups[d]) for k in ("pcv1","position"))
        index.append(f'<tr><td><a href="{d}.html">{d}</a></td><td>{a}</td><td>{b}</td></tr>')
    index.append("</table></body></html>")
    (folder/"index.html").write_text("".join(index),encoding="utf-8",newline="\n")
    return paths+["atlas/index.html"]
