"""Render the daily atlas and fixed case views without external plotting dependencies."""

from collections import defaultdict
from html import escape
from math import isfinite

from daily_structure_labels import qualify
from phase1.data import clock, label

COLORS={"PUT":"#286eaa","CALL":"#ab4f29","unknown":"#a6a9b4","unfavorable":"#e2c9c8",
        "vwap":"#8055a5","add":"#287c70","tick":"#3176aa","vix":"#a77026"}
START, STOP=clock("09:30"),clock("15:00")


def svg_begin(width,height):
    return [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}">',
            f'<rect width="{width}" height="{height}" fill="white"/>',
            '<g font-family="Arial,sans-serif" font-size="12" fill="#233448">']


def text(parts,x,y,value,size=12):
    parts.append(f'<text x="{x:.2f}" y="{y:.2f}" font-size="{size}">{escape(str(value))}</text>')


def line(parts,x,y,x2,y2,color,extra=""):
    parts.append(f'<line x1="{x:.2f}" y1="{y:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" stroke="{color}" {extra}/>')


def sequence(parts, rows, x, y, color):
    previous=None
    for t,v in rows:
        if v is None:
            previous=None
            continue
        if previous:
            line(parts,x(previous[0]),y(previous[1]),x(t),y(v),color)
        previous=(t,v)


def finish(path,parts):
    path.write_text("\n".join(parts+["</g></svg>"])+"\n",encoding="utf-8")


def session_chart(path, day, bars, features, windows, picks, cells, highlights=()):
    width,height=1160,810
    left,right=92,1124
    x=lambda t:left+(t-START)*(right-left)/(STOP-START)
    out=svg_begin(width,height)
    opening=next((r["opening"] for r in features if r["opening"]),None)
    text(out,left,28,f"{day}  •  {'Complete Opening Range' if opening else 'Incomplete Opening Range'}",21)
    text(out,left,49,"Observable market history (completed candles and recorded indicator labels)")
    text(out,left,67,"Put = blue · Call = orange · Dark line = archived stable robust · Gray = unassessable · Pale red = assessed unfavorable")
    bars=[r for r in bars if START<=r["at"]<=STOP]
    for field,top,h in (("spx",84,230),("add",355,65),("tick",451,65),("vix",547,65)):
        bottom=top+h
        out.append(f'<rect x="{left}" y="{top}" width="{x(clock("10:00"))-left:.2f}" height="{h}" fill="#edf0f4"/>')
        for t in range(START,STOP+1,1800):
            line(out,x(t),top,x(t),bottom,"#dae4eb")
            if field=="vix":
                text(out,x(t)-15,bottom+17,label(t),10)
        if field=="spx":
            series=[(r["at"],r["candle"]["vwap"] if r["candle"] else None) for r in bars]
            vals=[r["candle"][k] for r in bars if r["candle"] for k in ("high","low")]
            text(out,left+8,top+15,"SPX candles / VWAP (purple) / OR boundaries (gray dashed) / reported Gamma (purple dashed)",10)
        else:
            series=[(r["at"],r["indicators"][field]) for r in bars]
            vals=[]
            text(out,left,top-6,field.upper(),11)
        vals.extend(v for _,v in series if v is not None and isfinite(v))
        if not vals:
            text(out,left+12,top+25,"No accepted observations")
            continue
        lo,hi=min(vals),max(vals)
        y=lambda v: bottom-5-(v-lo)*(h-10)/(hi-lo or 1)
        for v in (lo,(lo+hi)/2,hi):
            line(out,left,y(v),right,y(v),"#e1e8ef")
            text(out,12,y(v)+3,f"{v:,.2f}",10)
        if field=="spx":
            for r in bars:
                c=r["candle"]
                if not c:
                    continue
                t=x(r["at"])
                color="#29796a" if c["spx"]>=c["open"] else "#a64c43"
                line(out,t,y(c["low"]),t,y(c["high"]),color)
                a,b=sorted((y(c["open"]),y(c["spx"])))
                out.append(f'<rect x="{t-2.2:.2f}" y="{a:.2f}" width="4.4" height="{max(1,b-a):.2f}" fill="{color}"/>')
            if opening:
                for k in ("high","low"):
                    line(out,x(opening["available_at"]),y(opening[k]),right,y(opening[k]),"#627387",'stroke-dasharray="5 3"')
            for name in ("gamma_flip","call_wall","put_wall"):
                accepted=[(r["entry"],r["gamma"]["levels"][name]) for r in features if r["gamma"]["levels"].get(name) is not None]
                for t,v in accepted:
                    if lo<=v<=hi:
                        line(out,x(t),y(v),x(t)+4,y(v),"#9b6eb9")
                if accepted:
                    text(out, left+{"gamma_flip":25,"call_wall":230,"put_wall":445}[name],top+31,
                         f'{name.replace("_"," ")} {accepted[0][1]:.1f} at {label(accepted[0][0])}',9)
        sequence(out,series,x,y,COLORS["vwap" if field=="spx" else field])
        for t in highlights:
            line(out,x(t),top,x(t),bottom,"#182838",'stroke-dasharray="4 3"')
    text(out,left,656,"Hindsight opportunity timeline · d10w10 / Policy D / Baseline, 10:00–12:00")
    for side,top in (("PUT",677),("CALL",732)):
        text(out,24,top+14,side,11)
        for w in windows:
            if w["side"]!=side:
                continue
            style=COLORS[side] if w["status"]=="favorable" else COLORS["unfavorable" if w["status"]=="unfavorable" else "unknown"]
            start,stop=x(w["start"]),x(min(w["end"]+300,clock("12:00")))
            out.append(f'<rect x="{start:.2f}" y="{top}" width="{max(1,stop-start):.2f}" height="14" fill="{style}"/>')
        for c in cells:
            if c["side"]==side and qualify(c,"stable_robust"):
                line(out,x(c["entry"]),top+17,x(c["entry"]+240),top+17,"#253547",'stroke-width="2"')
        grouped=defaultdict(list)
        for key,c in picks[side].items():
            if c:
                grouped[c["entry"]].append(key[-1])
        for n,(stamp,types) in enumerate(sorted(grouped.items())):
            line(out,x(stamp),top+15,x(stamp),top+24,"#233448")
            text(out,x(stamp)-3,top+33+9*(n%2),"/".join(types),9)
    text(out,left,798,"ET · R1–R6 refer to the documented retrospective representatives. Timeline widths show entry marks.")
    finish(path,out)


def aggregate_chart(path, side, groups, by_id, ordered, unit):
    out=svg_begin(920,495)
    text(out,72,28,f"{side} · pre-entry SPX at favorable and unfavorable window starts",19)
    units = {"bp":"basis points","points":"SPX points","scale_units":"trailing-range units"}
    text(out,72,54,f"Entry-aligned {units[unit]} · equal-date median and IQR · up to 50 deterministic examples per group",11)
    quantities=[record[unit]["equal_date_distribution"] for group in groups for record in group["aligned_paths"]
                if record[unit]["equal_date_distribution"]["n"]]
    bounds=[r[x] for r in quantities for x in ("p05","p95")]+[-1,1]
    lo,hi=min(bounds),max(bounds)
    x=lambda k:72+(k+45)*800/45
    y=lambda p:431-(p-lo)*340/(hi-lo)
    for bp in (lo,0,hi):
        line(out,72,y(bp),872,y(bp),"#cad8e4")
        text(out,10,y(bp)+4,f"{bp:+.1f}",10)
    for offset in range(-45,1,5):
        line(out,x(offset),91,x(offset),431,"#e6edf2")
        text(out,x(offset)-10,456,offset,10)
    out.append('<defs><clipPath id="plot"><rect x="72" y="76" width="800" height="360"/></clipPath></defs><g clip-path="url(#plot)">')
    for group in groups:
        favorable=group["population"]=="favorable_start"
        color=COLORS[side] if favorable else "#8b6b77"
        for key in group["example_overlay_ids"]:
            row=by_id[key]
            values=ordered[row["day"],row["entry"]]["observations"]
            previous=None
            for mark in values:
                if mark[unit] is None:
                    previous=None
                    continue
                pair=(x(mark["offset_minutes"]),y(mark[unit]))
                if previous:
                    line(out,*previous,*pair,color,'opacity=".12"')
                previous=pair
        support=[(x(r["offset_minutes"]),r[unit]["equal_date_distribution"]) for r in group["aligned_paths"]
                 if r[unit]["equal_date_distribution"]["n"]]
        b=" ".join(f'{t:.2f},{y(q["p25"]):.2f}' for t,q in support)
        b+=" "+" ".join(f'{t:.2f},{y(q["p75"]):.2f}' for t,q in reversed(support))
        out.append(f'<polygon points="{b}" fill="{color}" opacity=".17"/>')
        for (a,l),(b,r) in zip(support,support[1:]):
            line(out,a,y(l["median"]),b,y(r["median"]),color,'stroke-width="3"')
    out.append("</g>")
    text(out,72,480,"Minutes to entry · dark colored median = favorable, muted median = unfavorable")
    finish(path,out)


def select_cases(cells, profiles, features, hard, taxonomy):
    by_id={r["candidate_id"]:r for r in cells}
    pool=sorted((r for r in cells if r["spread"]=="d10w10"),key=lambda r:(r["day"],r["entry"],r["side"]))
    out={}
    def case(name, match):
        chosen=next((r for r in pool if match(r)),None)
        out[name]=None if chosen is None else {"day":chosen["day"],"candidates":[chosen["candidate_id"]]}
    for side in ("PUT","CALL"):
        for label_ in ("favorable","stable_robust","unfavorable"):
            case(f"{side}_{label_}",lambda r:r["side"]==side and qualify(r,label_))
    for name in ("stabilize_up","stabilize_down"):
        case(name,lambda r:name in features[r["day"],r["entry"]]["structures"] and qualify(r,"favorable"))
    for name in ("favorable","unfavorable"):
        case(f"{name}_consolidation",lambda r:qualify(r,name) and "consolidation" in features[r["day"],r["entry"]]["structures"])
    pair=min((h for h in hard if h["spread"]=="d10w10"),key=lambda h:(h["distance"],h["day"],by_id[h["candidate"]]["entry"],h["candidate"]),default=None)
    out["hard_negative_pair"]=None if pair is None else {"day":pair["day"],"candidates":[pair["candidate"],pair["reference"]],"match":pair}
    reversal=min((r for r in taxonomy if r["spread"]=="d10w10" and r["contrasts"]["baseline"]["weighting_reversal"]),
                 key=lambda r:(r["side"],r["structure"]),default=None)
    if reversal:
        day=reversal["contrasts"]["baseline"]["first_assessed_date"]
        keys=[r["candidate_id"] for r in pool if r["day"]==day and r["side"]==reversal["side"] and qualify(r,"assessed") and
              (reversal["structure"]=="all" or reversal["structure"] in features[r["day"],r["entry"]]["structures"])]
        out["weighting_reversal"]={"day":day,"candidates":keys,"side":reversal["side"],"structure":reversal["structure"],
                                   "weights":reversal["outcomes"]["baseline_pnl"]}
    else:
        out["weighting_reversal"]=None
    twice=next((p for p in profiles if p["spreads"]["d10w10"]["capacity"]["favorable"]["two"]),None)
    out["two_non_overlapping"]=None if twice is None else {"day":twice["session_date"],
                                                            "candidates":twice["spreads"]["d10w10"]["capacity"]["favorable"]["witness"]}
    empty=next((p for p in profiles if not any(p["spreads"]["d10w10"][s]["counts"]["favorable"] for s in ("PUT","CALL"))),None)
    out["no_favorable"]=None if empty is None else {"day":empty["session_date"],"candidates":[]}
    return out


def render(root, profiles, windows, feature_rows, observations, cells, cases, path_rows, ordered):
    by_day=defaultdict(list)
    for r in cells:
        if r["spread"]=="d10w10":
            by_day[r["day"]].append(r)
    by_window=defaultdict(list)
    for w in windows:
        if w["spread"]=="d10w10":
            by_window[w["day"]].append(w)
    by_id={r["candidate_id"]:r for r in cells}
    assets=[]
    (root/"atlas").mkdir()
    links=[]
    def args(day):
        p=next(p for p in profiles if p["session_date"]==day)
        picks={s:{k:by_id.get(v) for k,v in p["spreads"]["d10w10"][s]["representatives"].items()} for s in ("PUT","CALL")}
        return observations[day],feature_rows[day],by_window[day],picks,by_day[day]
    for p in profiles:
        day=p["session_date"]
        dest=f"atlas/{day}.svg"
        assets.append(dest)
        session_chart(root/dest, day,*args(day))
        put,call=(p["spreads"]["d10w10"][s]["counts"]["favorable"] for s in ("PUT","CALL"))
        status=p["coverage"]["opening_status"]
        links.append((day,put,call,status))
    order=sorted(links,key=lambda r:(-int(bool(r[1]))-int(bool(r[2])),r[0]))
    rows=[]
    for day,put,call,status in order:
        rows.append(f'<tr><td><a href="{day}.svg">{day}</a></td><td>{put}</td><td>{call}</td><td>{status}</td></tr>')
    categories=[]
    for name,case in cases.items():
        if case is None:
            categories.append(f'<li>{escape(name)} · missing in sampled archive</li>')
            continue
        day=case["day"]
        dest=f"atlas/case-{name}.svg"
        session_chart(root/dest,day,*args(day),highlights=tuple(sorted({by_id[k]["entry"] for k in case["candidates"]})))
        assets.append(dest)
        categories.append(f'<li><a href="case-{name}.svg">{escape(name)}</a> · {day}</li>')
    for side in ("PUT","CALL"):
        series=[p for p in path_rows if (p["spread"],p["side"])==("d10w10",side) and p["population"] in ("favorable_start","unfavorable_start")]
        for unit in ("bp","points","scale_units"):
            dest=f"atlas/paths-{side}-{unit}.svg"
            aggregate_chart(root/dest,side,series,by_id,ordered,unit)
            assets.append(dest)
    index=['<!doctype html><html lang="en"><meta charset="UTF-8"><title>MR015 Daily Opportunity Atlas</title>',
           '<style>body{font:15px system-ui;color:#233448;margin:2rem;max-width:65rem}td,th{padding:.4rem 1rem;border-bottom:1px solid #ddd}</style>',
           '<h1>MR015 Daily Opportunity Atlas</h1><p>148 opened sessions, grouped by presence of favorable d10w10 marks and then by date. All option annotations use hindsight.</p>',
           '<h2>Pre-entry paths</h2><ul>',
           *[f'<li><a href="paths-{s}-{u}.svg">{s} · {label_}</a></li>' for s in ("PUT","CALL")
             for u,label_ in (("bp","basis points"),("points","SPX points"),("scale_units","trailing-range units"))], '</ul>',
           '<h2>Representative cases</h2><ul>',*categories,'</ul><h2>Sessions</h2><table>',
           '<thead><tr><th>Date</th><th>Put favorable marks</th><th>Call favorable marks</th><th>Opening Range</th></tr></thead><tbody>',
           *rows,'</tbody></table></html>']
    (root/"atlas/index.html").write_text("\n".join(index)+"\n",encoding="utf-8")
    return [*assets,"atlas/index.html"]
