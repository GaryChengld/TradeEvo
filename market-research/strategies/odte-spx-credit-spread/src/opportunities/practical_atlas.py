"""An external PCV1 atlas with independently selectable widths."""

from collections import defaultdict
from html import escape

from displacement_atlas import LEFT, RIGHT, dot, line, panel, series, text, x_axis
from phase1.data import label
from practical_selection import NO_BAND
from practical_source import market_profile

COLORS={"PUT":"#315f9e","CALL":"#a44640"}


def case_catalog(rows,pairs):
    result={}
    main=[r for r in rows if r["width"]==10]
    resolved=[r for r in main if r["result"] and r["result"]["pricing"]["baseline"]["resolved"]]
    def base(r):
        return r["result"]["pricing"]["baseline"]
    def hold(r):
        return base(r)["holding_market"] or {}
    def rank(k,rs,key=lambda r:0):
        r=min(rs,key=lambda r:(key(r),r["day"],r["entry"],r.get("side","PUT"),r.get("width",10)),default=None)
        result[k]=None if r is None else {"day":r["day"],"entry":r["entry"],"side":r.get("side","PUT"),
                                          "width":r.get("width",10),"status":r.get("status"),
                                          "spot":r.get("spot"),"position_id":(r["position"] or {}).get("position_id")
                                          if "position" in r else r.get("new_id")}
    for side in ("PUT","CALL"):
        rank(side+"_profit_adverse_terminal",[r for r in resolved if r["side"]==side and base(r)["pnl"]>0
                                               and base(r)["terminal_class"]=="adverse"])
        rank(side+"_stop_without_short_touch",[r for r in resolved if r["side"]==side
               and base(r)["exit_reason"]=="stop_loss" and base(r)["exit_strike_order"]=="no_touch"])
    rank("greatest_short_penetration",[r for r in resolved if hold(r).get("short_cross_at") is not None],
         lambda r:hold(r)["short_clearance_points"])
    rank("profit_after_10_point_adverse_move",[r for r in resolved if base(r)["pnl"]>0 and hold(r).get("adverse_points",-1)>=10])
    e=[r for r in pairs if r["group"]=="E01|P1|baseline" and r["reference"]=="R1" and r["metrics"]["pnl"] is not None]
    rank("old_loss_new_profit",[r for r in e if r["reference_pnl"]<0<r["new_pnl"]])
    rank("old_profit_new_loss",[r for r in e if r["new_pnl"]<0<r["reference_pnl"]])
    rank("greatest_high_VIX_distance",[r for r in main if r["position"] and r["vix"]>=25],
         lambda r:-r["position"]["distance"])
    rank("low_VIX_no_practical_spread",[r for r in main if r["status"]==NO_BAND and r["vix"]<15])
    lookup={(r["day"],r["entry"],r["side"],r["width"]):r for r in rows}
    for w in (5,10):
        rank(f"width_{w}_only",[r for r in rows if r["width"]==w and r["position"] and
                                lookup[r["day"],r["entry"],r["side"],15-w]["status"]==NO_BAND])
    rank("baseline_profit_conservative_stop",[r for r in resolved if base(r)["pnl"]>0 and
                                              r["result"]["pricing"]["conservative"]["exit_reason"]=="stop_loss"])
    rank("largest_gross_stop_overshoot",[r for r in resolved if base(r)["stop_overshoot"] is not None],
         lambda r:-base(r)["stop_overshoot"])
    rank("missing_or_unresolved",[r for r in main if r["status"]!="constructed" and r["status"]!=NO_BAND or
                                  r["result"] and not base(r)["resolved"]])
    return result


def color_for(r):
    return COLORS[r["side"]]


def chart(day,grid,rows,windows,old,OR,width,admissions):
    output=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 958 1170" role="img">']
    output.extend((text(16,29,f"{day}  |  PCV1 width {width}",22),
                   text(16,55,"Put is blue. Call is red. Panels 1–4 use decision-time inputs and modeled entry quotes.",12),
                   text(16,76,"Panels 5–9 contain subsequent observations, modeled outcomes and hindsight labels.",12)))
    q,y=panel(0,"Completed SPX candles and VWAP","OR shows the complete 09:30–10:00 range where supported.")
    bars=[r for r in grid.values() if r["at"]<54000]
    known=[r for r in bars if r["candle"]]
    bounds=(min(r["candle"]["low"] for r in known),max(r["candle"]["high"] for r in known)) if known else None
    transform=series(q,y,[([(r["at"],r["candle"]["vwap"] if r["candle"] else None) for r in bars],"#155b9b",False)],bounds)
    if transform:
        for r in known:
            c=r["candle"]
            xx=x_axis(r["at"])
            col="#3a7254" if c["spx"]>=c["open"] else "#b8594d"
            q+= [line(xx,transform(c["low"]),xx,transform(c["high"]),col),
                 line(xx,transform(c["open"]),xx,transform(c["spx"]),col,2)]
        if OR:
            for k in ("high","low"):
                q.append(line(x_axis(36010),transform(OR[k]),RIGHT,transform(OR[k]),"#aa8425"))
        else:
            q.append(text(LEFT+4,y+38,"Complete Opening Range unavailable",10))
    output+=q
    for i,title,key in ((1,"Model-implied short and long strikes","short"),(2,"Actual selected short-strike distance (SPX points)","distance"),
                         (3,"Adjusted Baseline entry credit (option points)","baseline_credit"),
                         (4,"Observed 30-minute adverse excursion (points)","risk"),
                         (5,"Policy D Baseline net model payoff (USD)","payoff")):
        q,y=panel(i,title,"Gray crosses identify unavailable or infeasible selected values. Each dot is one scheduled mark.")
        parts=[]
        for side,col in COLORS.items():
            rr=[r for r in rows if r["side"]==side]
            def pluck(r,field):
                if not r["position"]:
                    return None
                if field=="risk":
                    p=r["result"]["risk"]["30"]
                    return p["adverse_points"] if p else None
                if field=="payoff":
                    return r["result"]["pricing"]["baseline"]["pnl"]
                return r["position"][field]
            parts.append(([(r["entry"],pluck(r,key)) for r in rr],col,True))
            if key=="short":
                parts.append(([(r["entry"],pluck(r,"long")) for r in rr],"#76828f",True))
        series(q,y,parts)
        for r in rows:
            if r["position"] is None:
                q.append(text(x_axis(r["entry"]),y+(33 if r["side"]=="PUT" else 44),"×",9))
        if key=="distance":
            put=[r["position"]["baseline_credit"] for r in rows if r["side"]=="PUT" and r["position"]]
            call=[r["position"]["baseline_credit"] for r in rows if r["side"]=="CALL" and r["position"]]
            q.append(text(LEFT+4,y+91,"Mean adjusted credits   "+", ".join((
                    f"Put {sum(put)/len(put):.3f}" if put else "Put unavailable",
                    f"Call {sum(call)/len(call):.3f}" if call else "Call unavailable")),10))
        output+=q
    for i,title,labels in ((6,"PCV1 hindsight opportunity windows",windows),(7,"Original MR015 hindsight windows",old)):
        q,y=panel(i,title,"Solid means Baseline favorable. Dark markers show PCV1 stable robust membership.")
        for w in labels:
            yy=y+(35 if w["side"]=="PUT" else 63)
            if w["status"]=="favorable":
                q.append(line(x_axis(w["start"]),yy,x_axis(w["end"])+3,yy,COLORS[w["side"]],5))
            elif w["status"]=="unfavorable":
                q.append(line(x_axis(w["start"]),yy,x_axis(w["end"])+3,yy,"#b0b7bd",2))
        if i==6:
            for r in rows:
                if r["result"] and r["result"]["class"]=="stable_robust":
                    q.append(dot(x_axis(r["entry"]),y+(39 if r["side"]=="PUT" else 67),"#101c35",2))
        output+=q
    q,y=panel(8,"Original E01, Control A and Control B fixed entry times","The HTML table below gives paired dispositions and archived payoffs.")
    for i,book in enumerate(("E01","A","B")):
        old_admission=next((r for r in admissions if r["book"]==book and r["configuration"]=="P1"),None)
        yy=y+30+i*19
        q.append(text(LEFT+6,yy,book,10))
        if old_admission and old_admission["entry"]:
            q.append(dot(x_axis(old_admission["entry"]),yy,"#3a586e",4))
    output+=q
    output.append("</svg>")
    return "".join(output)


def html_start(title):
    return ("<!doctype html><html lang='en'><meta charset='utf-8'><title>"+escape(title)+"</title>"
            "<style>body{font:16px system-ui,sans-serif;margin:24px auto;padding:0 20px;max-width:950px;"
            "color:#172433;background:#f7f9fb}button{cursor:pointer;margin:0 8px 10px 0;padding:8px 14px}"
            "table{width:100%;border-collapse:collapse;background:white}td,th{padding:8px;text-align:left;"
            "border-bottom:1px solid #dce1e7}img{width:100%;display:block;margin:auto;background:white}"
            "[hidden]{display:none}a{color:#195189}details{margin:16px 0}</style><body>")


def render(root,dates,cells,windows,prior,features,replay,pair,cases):
    folder=root/"atlas"
    folder.mkdir()
    grouped=defaultdict(list)
    pc_windows=defaultdict(list)
    old=defaultdict(list)
    for r in cells:
        grouped[r["day"],r["width"]].append(r)
    for w in windows:
        pc_windows[w["day"],w["width"]].append(w)
    for w in prior:
        if w["spread"] in ("d10w10","d10w5"):
            old[w["day"],10 if w["spread"]=="d10w10" else 5].append(w)
    d_group=defaultdict(list)
    for r in replay:
        if r["scenario"]=="baseline":
            d_group[r["day"]].append(r)
    old_index={(r["day"],r["group"]):r for r in pair if r["reference"]=="R1"}
    case_by_day=defaultdict(list)
    for name,r in cases.items():
        if r:
            case_by_day[r["day"]].append((name,r["entry"]))
    idx=[html_start("MR019 Practical Credit Configuration"),"<h1>MR019 practical credit atlas</h1>",
         "<p>Each date shows independent widths and separate hindsight labels. Entry marks are model-implied quotes.</p>",
         "<h2>Representative cases</h2><ul>"]
    for name,r in cases.items():
        label_=escape(name.replace("_"," "))
        idx.append(f'<li><a href="{r["day"]}.html">{label_} · {r["day"]} · {label(r["entry"])}</a></li>'
                   if r else f"<li>{label_} · no supported case</li>")
    idx.append("</ul><h2>Opened sessions</h2><table><tr><th>Session</th><th>10-point positions</th>"
               "<th>5-point positions</th><th>10-point favorable marks</th></tr>")
    assets=[]
    for day in dates:
        grid,_=market_profile(day,features["audit"])
        opening=next((f["context"]["opening"] for (d,_),f in features["features"].items()
                      if d==day and f["context"]["opening"]),None)
        for w in (10,5):
            name=f"atlas/{day}-w{w}.svg"
            (root/name).write_text(chart(day,grid,grouped[day,w],pc_windows[day,w],old[day,w],opening,w,d_group[day]),encoding="utf-8",newline="\n")
            assets.append(name)
        case_text="".join(f"<li>{escape(n.replace('_',' '))} · {label(at)} ET</li>" for n,at in case_by_day[day])
        h=[html_start(day+" PCV1"),f'<p><a href="index.html">All sessions</a></p><h1>{day}</h1>',
           f"<ul>{case_text}</ul>" if case_text else "",
           "<button type='button' onclick=\"view(10)\">10-point spread</button>"
           "<button type='button' onclick=\"view(5)\">5-point spread</button>",
           f'<img id="w10" src="{day}-w10.svg" alt="{day} PCV1 ten-point width chart">'
           f'<img id="w5" hidden src="{day}-w5.svg" alt="{day} PCV1 five-point width chart">',
           "<script>function view(w){for(const k of [10,5])document.getElementById('w'+k).hidden=k!==w}</script>",
           "<h2>Original fixed entries and modeled Baseline payoff</h2>"
           "<table><tr><th>Book</th><th>Entry ET</th><th>Construction</th><th>Status</th><th>New USD</th><th>Original d10w10 USD</th></tr>"]
        for r in d_group[day]:
            old_value=old_index.get((day,r["book"]+"|"+r["configuration"]+"|baseline"),{}).get("reference_pnl")
            pnl=lambda x:f"{x:.2f}" if x is not None else "unresolved"
            h.append("<tr><td>"+r["book"]+"</td><td>"+(label(r["entry"]) if r["entry"] else "—")+
                     "</td><td>"+r["configuration"]+"</td><td>"+escape(r["state"])+"</td><td>"+
                     (pnl(r["daily_pnl"]) if r["position_id"] else "—")+"</td><td>"+
                     (pnl(old_value) if r["entry"] else "—")+"</td></tr>")
        h.append("</table><details><summary>Exact morning construction and outcome rows</summary><table>"
                 "<tr><th>Time</th><th>Side/width</th><th>Status</th><th>Short / long</th>"
                 "<th>Distance</th><th>Credit</th><th>Model P&L</th><th>Opportunity</th></tr>")
        for w in (10,5):
            for r in grouped[day,w]:
                p=r["position"]
                shown="</td><td>".join([f'{p["short"]} / {p["long"]}',f'{p["distance"]:.2f}',
                       f'{p["baseline_credit"]:.3f}',pnl(r["result"]["pricing"]["baseline"]["pnl"]),
                       r["result"]["class"]]) if p else "</td><td>".join(["—"]*5)
                h.append(f'<tr><td>{label(r["entry"])}</td><td>{r["side"]} / {w}</td><td>{escape(r["status"])}</td><td>{shown}</td></tr>')
        h.append("</table></details></body></html>")
        name="atlas/"+day+".html"
        (root/name).write_text("".join(h),encoding="utf-8",newline="\n")
        assets.append(name)
        counts=[sum(bool(r["position"]) for r in grouped[day,w]) for w in (10,5)]
        n=sum(w["marks"] for w in pc_windows[day,10] if w["status"]=="favorable")
        idx.append(f'<tr><td><a href="{day}.html">{day}</a></td><td>{counts[0]}</td><td>{counts[1]}</td><td>{n}</td></tr>')
    idx.append("</table></body></html>")
    (folder/"index.html").write_text("".join(idx),encoding="utf-8",newline="\n")
    return assets+["atlas/index.html"]
