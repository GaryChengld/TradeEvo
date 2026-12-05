"""Lightweight MR016 daily atlas with clear observation and hindsight boundaries."""

from collections import defaultdict
from html import escape
from pathlib import PurePosixPath

from displacement_features import SIGN
from displacement_market import flags, risk_value, x
from phase1.data import clock, label

PALETTE = {"PUT":"#137864", "CALL":"#9248a0"}
START, END = clock("09:35"), clock("15:00")
MORNING = (clock("10:00"),clock("12:00"))
LEFT, RIGHT, HEIGHT = 96, 940, 116
PRICE_STATES = {"acceleration":"#a2343a","stable":"#859ab4","deceleration":"#dd9212",
                "near_zero":"#2d768d","opposite":"#2b7451","no_qualifying_move":"#d3dbe1","unknown":"#545b62"}


def x_axis(t):
    return LEFT + (t-START)/(END-START)*(RIGHT-LEFT)


def text(x,y,value,size=12):
    return f'<text x="{x:.2f}" y="{y:.2f}" font-family="sans-serif" font-size="{size}">{escape(str(value))}</text>'


def line(x1,y1,x2,y2,color,width=1):
    return f'<path d="M{x1:.2f},{y1:.2f} L{x2:.2f},{y2:.2f}" fill="none" stroke="{color}" stroke-width="{width}"/>'


def dot(x,y,color,r=2):
    return f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{r}" fill="{color}"/>'


def rectangle(a,b,y,h,color):
    return f'<rect x="{a:.2f}" y="{y}" width="{max(b-a,3):.2f}" height="{h}" fill="{color}"/>'


def panel(index,title,legend,x_scope=(START,END)):
    y=112+index*HEIGHT
    start,end=x_scope
    parts=[f'<rect x="{LEFT}" y="{y+18}" width="{RIGHT-LEFT}" height="68" fill="#f6f8fb"/>',
           text(16,y,title,14),text(16,y+106,legend,11)]
    for t in range(clock("10:00"),END+1,1800):
        if start <= t <= end:
            a=x_axis(t)
            parts.append(line(a,y+19,a,y+84,"#dce4e9"))
            parts.append(text(a-13,y+98,label(t),10))
    return parts,y


def series(parts,y,curves, fixed=None):
    values=[v for points,_,_ in curves for _,v in points if v is not None]
    if not values:
        parts.append(text(LEFT+5,y+56,"Unavailable"))
        return
    low,high=fixed or (min(values),max(values))
    if low==high:
        low,high=low-1,high+1
    parts.extend((text(15,y+29,f"{high:.2f}",10),text(15,y+81,f"{low:.2f}",10)))
    def position(v):
        return y+82 - 59*(v-low)/(high-low)
    for points,color,dashed in curves:
        previous=None
        for t,v in points:
            if v is None:
                previous=None
                continue
            if previous and t-previous[0]<=315:
                parts.append(line(x_axis(previous[0]),position(previous[1]),x_axis(t),position(v),color))
            if dashed or not previous:
                parts.append(dot(x_axis(t),position(v),color,1.5))
            previous=(t,v)
    return position


def svg(day,marks,observations,windows,candidates,paths,selected):
    obs=[o for o in observations if o["at"] < END]
    complete=next((r["context"]["opening"] for r in marks if r["context"]["opening"]),None)
    status = "complete Opening Range" if complete else "incomplete Opening Range"
    parts=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 958 1060" role="img">',text(16,27,f"{day}   MR016  |  {status}",22),
           text(16,55,"Panels 1–6 show completed, available observations. Panels 7–8 use future paths or modeled outcomes.",13),
           text(16,78,"East Coast time. Feature gaps are shown as breaks. Put green, Call purple. Candidate panels use d10w10 and Baseline.",12)]
    base,y=panel(0,"1   SPX completed candles, VWAP and complete OR","VWAP blue. Complete range available only after the final opening candle.")
    candle_rows=[o for o in obs if o["candle"]]
    position=series(base,y,[([(o["at"],o["candle"]["vwap"] if o["candle"] else None) for o in obs],"#176ca1",False)],
                    (min(o["candle"]["low"] for o in candle_rows),max(o["candle"]["high"] for o in candle_rows))
                    if candle_rows else None)
    if position:
        for o in candle_rows:
            c=o["candle"]
            a=x_axis(o["at"])
            color="#258366" if c["spx"]>=c["open"] else "#ae4c4b"
            base.append(line(a,position(c["low"]),a,position(c["high"]),color))
            base.append(line(a,position(c["open"]),a,position(c["spx"]),color,3))
        if complete:
            at=next(r["entry"] for r in marks if r["context"]["opening"])
            for k in ("high","low"):
                base.append(line(x_axis(at),position(complete[k]),RIGHT,position(complete[k]),"#bc9013",1))
    parts+=base
    base,y=panel(1,"2   Adverse displacement (bp)","30-minute dark, 15-minute light. Same observed SPX path, opposite adverse signs.")
    series(base,y,[([(r["entry"],x(r,s,h)) for r in marks],PALETTE[s] if h==30 else
                    ("#72b8a6" if s=="PUT" else "#ba8ac2"),h==15) for s in SIGN for h in (15,30)])
    parts+=base
    base,y=panel(2,"3   Adverse velocity and change (bp/min)","Each direction shows recent velocity dots and the recent-minus-earlier line.")
    series(base,y,[([(r["entry"],r["directions"][s][key]) for r in marks],PALETTE[s],key=="recent_velocity")
                   for s in SIGN for key in ("recent_velocity","velocity_delta")])
    for i,s in enumerate(SIGN):
        for r in marks:
            a=x_axis(r["entry"])
            base.append(rectangle(a,a+8,y+71+i*7,6,PRICE_STATES[r["directions"][s]["state"]]))
    parts+=base
    base,y=panel(3,"4   Wilder RSI(6) and RSI(14)","Blue RSI6, orange RSI14. Resets after gaps and at the session boundary.")
    series(base,y,[([(r["entry"],r["momentum"][p]["value"]) for r in marks],color,False)
                   for p,color in (("6","#195981"),("14","#c27510"))],(0,100))
    parts+=base
    base,y=panel(4,"5   SPY volume proxy and same-slot relative volume","Raw proxy in million shares (gray). RVOL dimensionless (orange) on the same numeric scale.")
    series(base,y,[([(o["at"],o["candle"]["spy_volume"]/1e6 if o["candle"] and
                    o["candle"]["spy_volume"] is not None else None) for o in obs],"#667682",False),
                   ([(r["entry"],r["participation"]["relative"]) for r in marks],"#bc6b0c",False)])
    parts+=base
    base,y=panel(5,"6   Potential exhaustion proxies at T","Rows per side: deceleration, RSI weakening, RVOL decline, confirmed climax response. Gray means unknown.")
    for i,s in enumerate(SIGN):
        for j,k in enumerate(("deceleration","weakening","participation","H05")):
            for r in marks:
                visible=flags(r,s)[k]
                a=x_axis(r["entry"])
                base.append(rectangle(a,a+7,y+20+8*(i*4+j),6,PALETTE[s] if visible else
                                      "#868b90" if visible is None else "#e0e6ed"))
    parts+=base
    base,y=panel(6,"7   Hindsight opportunity windows","Solid Put/Call = favorable. Light gray = assessed unfavorable. Dark gray = unavailable. Dots = inherited stable robust.")
    for w in windows:
        s=w["side"]
        start,end=x_axis(w["start"]),x_axis(w["end"])
        base.append(rectangle(start,end+4,y+(34 if s=="PUT" else 58),13,
                              PALETTE[s] if w["status"]=="favorable" else "#f0c9c6" if w["status"]=="unfavorable" else "#868b90"))
    for c in candidates:
        if c["outcomes"]["stable_robust"]:
            base.append(dot(x_axis(c["entry"]),y+(39 if c["side"]=="PUT" else 63),"#071822"))
    parts+=base
    base,y=panel(7,"8   Later observed 30m adverse risk and archived modeled outcome",
                 "Lines use adverse SPX bp (left). Dots use Baseline modeled USD (right). Gaps mark unavailable observations.")
    pnl={(c["entry"],c["side"]):c["outcomes"]["baseline"]["pnl"] for c in candidates}
    series(base,y,[([(r["entry"],p["adverse_bp"] if (p:=risk_value(paths,r,s)) else None) for r in marks],PALETTE[s],False)
                   for s in SIGN])
    extent=max((abs(v) for v in pnl.values() if v is not None),default=0) or 1
    base.extend((text(RIGHT-38,y+28,f"+{extent:.0f}",9),text(RIGHT-38,y+81,f"-{extent:.0f}",9)))
    for s in SIGN:
        for r in marks:
            value=pnl.get((r["entry"],s))
            if value is not None:
                base.append(f'<circle cx="{x_axis(r["entry"]):.2f}" cy="{y+52-29*value/extent:.2f}" r="1.65" fill="{PALETTE[s]}"><title>{value:.2f} USD</title></circle>')
    parts+=base
    for t,s,name in selected:
        a=x_axis(t)
        parts.append(line(a,110,a,1040,PALETTE.get(s,"#6a6e75"),.45))
        parts.append(f'<circle cx="{a:.2f}" cy="110" r="3" fill="{PALETTE.get(s,"#6a6e75")}"><title>{escape(name)} at {label(t)}</title></circle>')
    return "\n".join(parts+["</svg>"])


def render(root,features,observations,windows,candidates,paths,market_cases,option_cases,parent_run):
    target=root/"atlas"
    cases_root=target/"cases"
    cases_root.mkdir(parents=True)
    days=defaultdict(list)
    wins=defaultdict(list)
    cells=defaultdict(list)
    ann=defaultdict(list)
    by_day={r["day"]:r["observations"] for r in observations}
    ids={c["candidate_id"]:c for c in candidates}
    for f in features.values():
        days[f["day"]].append(f)
    for w in windows:
        if w["spread"]=="d10w10":
            wins[w["day"]].append(w)
    for c in candidates:
        if c["spread"]=="d10w10":
            cells[c["day"]].append(c)
    assets=[]
    case_links=[]
    groups={"market_only":{k:[v] if v else [] for k,v in market_cases.items()},
            "retrospective_option":{k:[(ids[i]["day"],ids[i]["entry"],ids[i]["side"]) for i in v] if v else []
                                    for k,v in option_cases.items()}}
    for stage, cases in groups.items():
        for name, records in cases.items():
            for day,t,s in records:
                ann[day].append((t,s,name))
            case_links.append((stage,name,records))
    day_links=[]
    for day, marks in sorted(days.items()):
        file=target/(day+".svg")
        file.write_text(svg(day,marks,by_day[day],wins[day],cells[day],paths,ann[day]),encoding="utf-8",newline="\n")
        assets.append(file.relative_to(root).as_posix())
        counts={s:sum(w["side"]==s and w["status"]=="favorable" for w in wins[day]) for s in SIGN}
        day_links.append(f'<li><a href="{day}.svg">{day}</a> — Put {counts["PUT"]}, Call {counts["CALL"]} favorable windows</li>')
    head='<!doctype html><html lang="en"><meta charset="utf-8">'
    case_index=[]
    for stage,name,records in case_links:
        slug=stage+"-"+name
        file=cases_root/(slug+".html")
        body=[head,f"<title>{escape(name)}</title><h1>{escape(name)}</h1>",f"<p>{escape(stage.replace('_',' '))}</p>",
              '<a href="../index.html">Return to atlas index</a>']
        if not records:
            body.append("<p>No qualifying case with the preregistered support.</p>")
        for day,t,s in records:
            p=paths.get((day,t,s),{}).get("paths",{}).get("30")
            modeled=next((r["outcomes"]["baseline"]["pnl"] for r in cells[day] if r["entry"]==t and r["side"]==s),None)
            annotations=f" | Observed subsequent 30m adverse movement {p['adverse_bp']:.2f} bp" if p else ""
            annotations+=f" | Outcome-conditioned modeled P&L {modeled:.2f} USD" if modeled is not None and stage=="retrospective_option" else ""
            body+= [f"<h2>{day} {label(t)} {s or ''}{annotations}</h2>",
                    f'<img src="../{day}.svg" alt="MR016 annotated session {day}" width="950">']
        file.write_text("\n".join(body+["</html>"]),encoding="utf-8",newline="\n")
        assets.append(file.relative_to(root).as_posix())
        case_index.append(f'<li><a href="cases/{slug}.html">{escape(stage+": "+name)}</a></li>')
    parent=PurePosixPath("../../../..")/"MR015-daily-opportunity-structure-discovery"/"runs"/parent_run/"atlas"/"index.html"
    index=target/"index.html"
    index.write_text("\n".join([head,"<title>MR016 opportunity atlas</title><h1>MR016 opportunity atlas</h1>",
                                 f'<p><a href="{parent.as_posix()}">Original MR015 atlas</a></p>',
                                 "<p>Market charts show completed observations. Opportunity windows and later outcomes use hindsight.</p>",
                                 "<h2>Sessions</h2><ul>",*day_links,"</ul><h2>Frozen and retrospective cases</h2><ul>",
                                 *case_index,"</ul></html>"]),encoding="utf-8",newline="\n")
    return [index.relative_to(root).as_posix(),*assets]
