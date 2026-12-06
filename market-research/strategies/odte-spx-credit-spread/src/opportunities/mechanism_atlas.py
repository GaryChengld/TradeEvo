"""External MR018 diagnosis atlas using archived marks and observations."""

from collections import defaultdict
from html import escape
from pathlib import PurePosixPath

from displacement_atlas import LEFT, RIGHT, dot, line, panel, rectangle, series, text, x_axis
from mechanism_accounting import adjusted
from phase1.data import clock, label

COLORS={"d10w10":"#287656","d10w5":"#276293","d20w10":"#874aa4"}
ARMS={"A":"#276293","B":"#a77527","E01":"#287656"}
WIN=["d10w10","d10w5","d20w10"]


def main_chart(day,data,book,cases,windows,zones):
    s=data["signals_by_day"][day]
    grid=data["spx"][day]
    e=book["E01","d10w10","baseline"]
    a=e["entry"]
    scan=clock("15:00")
    obs=[r for _,r in sorted(grid.items()) if r["at"]<scan]
    lines=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 958 1335" role="img">',
           text(16,28,f"{day}  MR018  |  Put timing and payoff diagnosis",22),
           text(16,53,"Panels 1–4 are observed prices, eligible features or frozen entry identities.",12),
           text(16,75,"Panels 5–10 show archived lifecycle and hindsight diagnostics. No alternate trades are plotted.",12)]
    q,y=panel(0,"1   Completed SPX candles, VWAP and available Opening Range","SPX and VWAP are timestamped at recorded availability. Complete OR lines start at the observed completion.")
    bars=[r for r in obs if r["candle"]]
    bounds=(min(r["candle"]["low"] for r in bars),max(r["candle"]["high"] for r in bars)) if bars else None
    y_for=series(q,y,[([(r["at"],r["candle"]["spx"] if r["candle"] else None) for r in obs],"#bec8c6",False),
                       ([(r["at"],r["candle"]["vwap"] if r["candle"] else None) for r in obs],"#155b9b",False)],bounds)
    if y_for:
        for r in bars:
            c=r["candle"]
            x=x_axis(r["at"])
            col="#2c825c" if c["spx"]>=c["open"] else "#ae4947"
            q+= [line(x,y_for(c["low"]),x,y_for(c["high"]),col),
                 line(x,y_for(c["open"]),x,y_for(c["spx"]),col,2.5)]
        known=next((f for t,m in s if (f:=data["features"][day,t])["context"]["opening"]),None)
        if known:
            for k in ("high","low"):
                value=known["context"]["opening"][k]
                q.append(line(x_axis(known["entry"]),y_for(value),RIGHT,y_for(value),"#ba8a09"))
        else:
            q.append(text(LEFT+4,y+35,"Incomplete Opening Range",10))
    lines+=q
    q,y=panel(1,"2   Frozen 30-minute Put displacement and qualifying episode origins","Red line is 10 bp. Purple dots mark left-censored origins and green dots mark observed crossings.")
    p=[(t,m["displacement_30_bp"]) for t,m in s]
    values=[v for _,v in p if v is not None]+[10]
    y_for=series(q,y,[(p,"#286d5c",True)],(min(values),max(values)))
    if y_for:
        q.append(line(x_axis(clock("10:00")),y_for(10),x_axis(clock("12:00")),y_for(10),"#ae4c3c"))
        for t,m in s:
            if m["origin"]:
                q.append(dot(x_axis(t),y_for(m["displacement_30_bp"]),"#8749aa" if m["left_censored"] else "#287656"))
    lines+=q
    q,y=panel(2,"3   Original chronological admissions","Blue A, amber B, green E01. The selection is copied from MR017.")
    for i,b in enumerate(("A","B","E01")):
        r=book[b,"d10w10","baseline"]
        yy=y+32+i*20
        q.append(text(30,yy,b+" "+(label(r["entry"]) if r["entry"] else "no trade"),10))
        if r["entry"]:
            q.append(dot(x_axis(r["entry"]),yy,ARMS[b],4))
    lines+=q
    q,y=panel(3,"4   Adjusted entry geometry for the three frozen E01 spreads","Original short and long strikes. Width and credit use the exact admitted contracts.")
    for i,spread in enumerate(WIN):
        tr=book["E01",spread,"baseline"]
        if tr["entry"] is not None:
            q.append(text(LEFT+8,y+32+i*20,f'{spread}    short {tr["short"]:g}    long {tr["long"]:g}    credit {tr["credit_dollars"]:.2f} USD'))
    if a is None:
        q.append(text(LEFT+8,y+48,"No E01 admission"))
    lines+=q
    q,y=panel(4,"5   Archived model debit marks (option points)","Colored paths use stored original-clock marks with inherited Baseline adjustments. Gaps break lines.")
    tracks=[]
    for spread in WIN:
        r=book["E01",spread,"baseline"]
        if r["entry"] is None:
            continue
        original=data["raw_paths"][day,r["entry"],"PUT",spread]["marks"]
        vals=[(t,adjusted(v,r["width_dollars"]/100,"baseline",False)) for t,v in original.items() if t<scan]
        tracks.append((vals,COLORS[spread],True))
    series(q,y,tracks)
    lines+=q
    q,y=panel(5,"6   Original Policy D thresholds (adjusted closing debit in points)","Thick green = 30% of adjusted credit target. Red = twice adjusted credit, with strict stop crossing.")
    if a is not None:
        spread="d10w10"
        marks=data["raw_paths"][day,a,"PUT",spread]["marks"]
        st=e["stop_debit_points"]
        tg=e["target_debit_points"]
        vals=[(t,adjusted(v,e["width_dollars"]/100,"baseline",False)) for t,v in marks.items() if t<scan]
        y_for=series(q,y,[(vals,"#667384",False)],(min([tg]+[v for t,v in vals]),max([st]+[v for t,v in vals])))
        if y_for:
            end=e.get("exit_at",e["market"]["available_deadline_proxy"])
            if end:
                for mark,c in ((tg,"#238457"),(st,"#9b3329")):
                    q.append(line(x_axis(a),y_for(mark),x_axis(end),y_for(mark),c,1.5))
    else:
        q.append(text(LEFT+5,y+49,"No E01 admission"))
    lines+=q
    q,y=panel(6,"7   Actual exits and gross stop overshoot","Only actual archived events are marked. Monetary overshoot is actual debit beyond the original gross stop.")
    for i,spread in enumerate(WIN):
        tr=book["E01",spread,"baseline"]
        yy=y+32+i*20
        if tr["resolved"]:
            t=tr["exit_at"]
            q.append(dot(x_axis(t),yy,COLORS[spread],4))
            amt=tr["stop_overshoot"]
            value=f"{amt:.2f} USD overshoot" if amt is not None else tr["exit_reason"]
            q.append(text(LEFT+6,yy,f"{spread} · {label(t)} · {value}",10))
        elif tr["entry"] is not None:
            q.append(text(LEFT+6,yy,spread+" · unresolved",10))
    lines+=q
    q,y=panel(7,"8   Observed favorable and adverse SPX paths (points)","OHLC extremes anchored to E01 entry. Red is adverse. These continue independently of the modeled exit.")
    if a is not None:
        track=[r for r in obs if r["at"]>a]
        downs=[(r["at"],max(0,e["spot"]-r["candle"]["low"]) if r["candle"] else None) for r in track]
        ups=[(r["at"],max(0,r["candle"]["high"]-e["spot"]) if r["candle"] else None) for r in track]
        series(q,y,[(downs,"#a64136",False),(ups,"#237953",False)])
    else:
        q.append(text(LEFT+5,y+49,"No E01 entry anchor"))
    lines+=q
    q,y=panel(8,"9   Hindsight MR015 Put opportunities","Green is Baseline favorable in d10w10. Purple denotes inherited stable robust zones.")
    for r in windows:
        q.append(rectangle(x_axis(r["start"]),x_axis(r["end"])+4,y+35,10,"#1d845d"))
    for r in zones:
        q.append(rectangle(x_axis(r["start"]),x_axis(r["end"])+4,y+59,10,"#8349a3"))
    lines+=q
    q,y=panel(9,"10   Frozen spread and pricing payoff comparison","Known modeled net payoff per single spread. Baseline and Conservative are separate books.")
    for i,spread in enumerate(WIN):
        values=[]
        for pricing in ("baseline","conservative"):
            r=book["E01",spread,pricing]
            values.append("no trade" if r["entry"] is None else "unresolved" if r["net"] is None else f'{r["net"]:.2f} USD')
        q.append(text(LEFT+6,y+31+i*19,f"{spread}    Baseline {values[0]}    Conservative {values[1]}"))
    lines+=q
    if cases:
        lines.append(text(16,1319,"Case tags  "+", ".join(cases),9))
    return "\n".join(lines+["</svg>"])


def atlas(root,data,groups,cases):
    folder=root/"atlas"
    (folder/"cases").mkdir(parents=True)
    roots=data["evidence"]
    m15=roots["prior_archive"]["mr015_run"]
    m17=roots["mr017_payoff"]
    old=PurePosixPath("../../../..")
    parent_paths=[old/"MR015-daily-opportunity-structure-discovery"/"runs"/m15/"atlas"/"index.html",
                  old/"MR017-put-displacement-chronological"/"runs"/m17/"atlas"/"index.html"]
    by_book=defaultdict(dict)
    for key,days in groups.items():
        for row in days:
            by_book[row["day"]][key]=row
    win=defaultdict(list)
    stable=defaultdict(list)
    for row in data["windows"]:
        if (row["side"],row["spread"],row["status"])==("PUT","d10w10","favorable"):
            win[row["day"]].append(row)
    for z in data["zones"]:
        if z["side"]=="PUT" and z["stable"] and any(data["labels"][i,]["spread"]=="d10w10" for i in z["candidate_ids"]):
            stable[z["day"]].append(z)
    tags=defaultdict(list)
    for name,day in cases.items():
        if day:
            tags[day].append(name)
    names=[]
    date_links=[]
    case_links=[]
    html='<!doctype html><html lang="en"><meta charset="utf-8">'
    for day in data["dates"]:
        file=folder/(day+".svg")
        file.write_text(main_chart(day,data,by_book[day],tags[day],win[day],stable[day]),encoding="utf-8",newline="\n")
        names.append(file.relative_to(root).as_posix())
        date_links.append(f'<li><a href="{day}.svg">{day}</a></li>')
    for name,day in cases.items():
        page=folder/"cases"/(name+".html")
        details=[html,f"<title>{escape(name)}</title><h1>{escape(name.replace('_',' '))}</h1>",
                 '<a href="../index.html">Atlas index</a>']
        details+=([f'<p>{day} · preregistered deterministic selection</p>',
                   f'<img src="../{day}.svg" alt="MR018 diagnosis for {day}" width="950">'] if day else
                  ["<p>No supported example with this case definition.</p>"])
        page.write_text("\n".join(details+["</html>"]),encoding="utf-8",newline="\n")
        names.append(page.relative_to(root).as_posix())
        case_links.append(f'<li><a href="cases/{name}.html">{escape(name.replace("_"," "))}</a></li>')
    index=folder/"index.html"
    index.write_text("\n".join([html,"<title>MR018 diagnosis atlas</title><h1>MR018 Put diagnosis atlas</h1>",
                                 *[f'<a href="{p.as_posix()}">Inherited {s} atlas</a>'
                                   for p,s in zip(parent_paths,("MR015","MR017"),strict=True)],
                                 "<h2>Scheduled dates</h2><ul>",*date_links,"</ul><h2>Cases</h2><ul>",
                                 *case_links,"</ul></html>"]),encoding="utf-8",newline="\n")
    return [index.relative_to(root).as_posix(),*names]
