"""MR017 daily capture atlas using the inherited MR015 market projection."""

from collections import defaultdict
from html import escape
from pathlib import PurePosixPath

from chronological_source import BOOKS
from displacement_atlas import LEFT, dot, line, panel, rectangle, series, text, x_axis
from phase1.data import clock, label

COLORS={"A":"#315f9c","B":"#ae7720","E01":"#117354"}


def daily_svg(day,signals,observations,windows,zones,books,cases):
    out=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 958 1070" role="img">',
         text(16,28,f"{day}   MR017  |  Opened archival session",21),
         text(16,54,"Panels 1–6 show recorded observations or frozen causal admissions. Panels 7–8 use hindsight.",12),
         text(16,76,"Control A blue, Control B amber, E01 green. d10w10 Baseline. Eastern Time.",12)]
    obs=[r for r in observations if r["at"]<clock("15:00")]
    observed=[r for r in obs if r["candle"]]
    base,y=panel(0,"1   Completed SPX candles and VWAP","VWAP is blue. Candles use their completed available-at times.")
    bounds=(min(r["candle"]["low"] for r in observed),max(r["candle"]["high"] for r in observed)) if observed else None
    position=series(base,y,[([(r["at"],r["candle"]["spx"] if r["candle"] else None) for r in obs],"#c0cbcf",False),
                            ([(r["at"],r["candle"]["vwap"] if r["candle"] else None) for r in obs],"#176ca1",False)],bounds)
    if position:
        for r in observed:
            c=r["candle"]
            a=x_axis(r["at"])
            color="#258366" if c["spx"]>=c["open"] else "#ae4c4b"
            base.append(line(a,position(c["high"]),a,position(c["low"]),color))
            base.append(line(a,position(c["open"]),a,position(c["spx"]),color,3))
    out+=base
    pts=[(s["entry"],s["displacement_30_bp"]) for s in signals]
    low=min([10]+[v for _,v in pts if v is not None])
    high=max([10]+[v for _,v in pts if v is not None])
    base,y=panel(1,"2   Trailing 30-minute Put adverse displacement (bp)","Positive values indicate prior SPX decline. Missing history is a gap.")
    series(base,y,[(pts,"#1a6e59",True)],(low,high))
    out+=base
    base,y=panel(2,"3   Fixed 10-bp qualifying boundary","The red line marks the threshold. Shaded blocks are qualifying marks.")
    position=series(base,y,[(pts,"#9eabab",False)],(low,high))
    if position:
        base.append(line(x_axis(clock("10:00")),position(10),x_axis(clock("12:00")),position(10),"#a1442c"))
        for s in signals:
            if s["qualified"] is True:
                a=x_axis(s["entry"])
                base.append(rectangle(a,a+8,y+72,7,"#7daf9e"))
    out+=base
    base,y=panel(3,"4   Price-history availability and market-signal origins","Gray = unavailable, light green = known, purple = left-censored origin, dark green = observed crossing.")
    for s in signals:
        a=x_axis(s["entry"])
        base.append(rectangle(a,a+8,y+37,12,"#838b91" if s["qualified"] is None else "#d3e9e0"))
        if s["origin"]:
            base.append(dot(a+3,y+60,"#9042a7" if s["left_censored"] else "#0d552f",3))
    out+=base
    base,y=panel(4,"5   Frozen chronological admissions","A, B and E01 operate separately, with at most one position per day.")
    for i,b in enumerate(BOOKS):
        row=books[b]
        fill=row["admission"]
        track=y+31+i*19
        base.append(text(21,track,b,10))
        base.append(text(45,track,label(fill["entry"]) if fill else row["no_trade_reason"],8))
        if fill:
            base.append(dot(x_axis(fill["entry"]),track,COLORS[b],5))
    out+=base
    base,y=panel(5,"6   Selected short-strike levels (SPX points)","Plotted at admission using the exact archived strike.")
    strikes=[books[b]["admission"]["short"] for b in BOOKS if books[b]["admission"]]
    if strikes:
        lo,hi=min(strikes)-2,max(strikes)+2
        base+= [text(15,y+29,f"{hi:.0f}",10),text(15,y+81,f"{lo:.0f}",10)]
        for b in BOOKS:
            fill=books[b]["admission"]
            if fill:
                a=x_axis(fill["entry"])
                height=y+82-(fill["short"]-lo)/(hi-lo)*59
                base.append(dot(a,height,COLORS[b],3))
                base.append(text(a+6,height,f'{b} {fill["short"]:g}',10))
    else:
        base.append(text(LEFT+4,y+48,"No selected strikes"))
    out+=base
    base,y=panel(6,"7   Hindsight MR015 Put opportunity windows","Green = favorable fixed-spread window. Purple = inherited stable zone with a d10w10 member.")
    for w in windows:
        base.append(rectangle(x_axis(w["start"]),x_axis(w["end"])+5,y+35,12,"#168864"))
    for z in zones:
        base.append(rectangle(x_axis(z["start"]),x_axis(z["end"])+5,y+59,9,"#874aa4"))
    out+=base
    base,y=panel(7,"8   Archived Policy D lifecycle and modeled payoff","A segment connects entry to resolved exit. A dot without a segment marks unresolved payoff.")
    for i,b in enumerate(BOOKS):
        r=books[b]
        fill=r["admission"]
        if not fill:
            continue
        a=x_axis(fill["entry"])
        track=y+30+i*20
        base.append(dot(a,track,COLORS[b],4))
        if r["resolved"]:
            v=x_axis(r["outcome"]["exit_second"])
            base.append(line(a,track,v,track,COLORS[b],3))
            base.append(dot(v,track,COLORS[b],3))
            base.append(text(min(v+5,835),track-3,f'{b}  {r["daily_pnl"]:.2f} USD',10))
        else:
            base.append(text(a+7,track,f'{b}  unresolved',10))
    out+=base
    if cases:
        out.append(text(16,1055,"Case tags  "+", ".join(cases),10))
    return "\n".join(out+["</svg>"])


def render_atlas(root,signals,atlas,windows,zones,labels,groups,cases,mr015_run,mr016_run):
    folder=root/"atlas"
    (folder/"cases").mkdir(parents=True)
    observed={r["day"]:r["observations"] for r in atlas}
    primary={b:{r["day"]:r for r in groups[b,"d10w10","baseline"]} for b in BOOKS}
    daily_zones=defaultdict(list)
    for z in zones:
        if z["side"]=="PUT" and z["stable"] and any(labels[i,]["spread"]=="d10w10" for i in z["candidate_ids"]):
            daily_zones[z["day"]].append(z)
    assets=[]
    links=[]
    case_links=[]
    for day,marks in sorted(signals.items()):
        file=folder/(day+".svg")
        books={b:primary[b][day] for b in BOOKS}
        file.write_text(daily_svg(day,marks,observed[day],windows[day,"d10w10"],daily_zones[day],
                        books,[name for name,date in cases.items() if date==day]),encoding="utf-8",newline="\n")
        assets.append(file.relative_to(root).as_posix())
        links.append(f'<li><a href="{day}.svg">{day}</a> | E01 {escape(books["E01"]["capture"]["relationship"])}</li>')
    head='<!doctype html><html lang="en"><meta charset="utf-8">'
    for name,day in cases.items():
        file=folder/"cases"/(name+".html")
        elements=[head,f"<title>{escape(name)}</title><h1>{escape(name.replace('_',' '))}</h1>",
                  '<a href="../index.html">Atlas index</a>']
        if day:
            elements+=[f'<p>{day} · deterministically selected archival example.</p>',
                       f'<img src="../{day}.svg" alt="MR017 session chart {day}" width="950">']
        else:
            elements.append("<p>No supported example under the preregistered rule.</p>")
        file.write_text("\n".join(elements+["</html>"]),encoding="utf-8",newline="\n")
        assets.append(file.relative_to(root).as_posix())
        case_links.append(f'<li><a href="cases/{name}.html">{escape(name.replace("_"," "))}</a></li>')
    outside=PurePosixPath("../../../..")
    old15=outside/"MR015-daily-opportunity-structure-discovery"/"runs"/mr015_run/"atlas"/"index.html"
    old16=outside/"MR016-directional-displacement-exhaustion"/"runs"/mr016_run/"atlas"/"index.html"
    index=folder/"index.html"
    index.write_text("\n".join([head,"<title>MR017 opportunity atlas</title><h1>MR017 opportunity atlas</h1>",
                                 f'<a href="{old15.as_posix()}">MR015 atlas</a>',
                                 f'<a href="{old16.as_posix()}">MR016 atlas</a>',
                                 "<h2>All scheduled sessions</h2><ul>",*links,
                                 "</ul><h2>Case studies</h2><ul>",*case_links,"</ul></html>"]),
                     encoding="utf-8",newline="\n")
    return [index.relative_to(root).as_posix(),*assets]
