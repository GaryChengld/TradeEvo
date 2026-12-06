"""MR021 archived opportunity capture and causal continuation diagnostics."""
from collections import Counter, defaultdict
from html import escape
import json

from displacement_market import dist
from location_metrics import diff, exit_status, share


def extrema(grid, marks, sides):
    candles = sorted((r["at"],r["candle"]) for r in grid.values() if r["candle"])
    observed = {"PUT":None,"CALL":None}
    updates = {s:[] for s in sides}
    cursor = 0
    rows = {}
    for f in sorted(marks,key=lambda r:r["entry"]):
        t = f["entry"]
        while cursor<len(candles) and candles[cursor][0]<=t:
            at,c = candles[cursor]
            for side,k,compare in (("PUT","low",lambda a,b:a<b),("CALL","high",lambda a,b:a>b)):
                if observed[side] is None:
                    observed[side] = c[k]
                elif compare(c[k],observed[side]):
                    observed[side] = c[k]
                    updates[side].append(at)
            cursor += 1
        if observed != {"PUT":f["session_low"],"CALL":f["session_high"]}:
            raise ValueError("independent completed-bar observable extrema differ")
        for side in sides:
            u = updates[side]
            rows[f["day"],t,side] = {"latest_bar_new_extreme":bool(cursor and u and u[-1]==candles[cursor-1][0]),
                                    "since_minutes":(t-u[-1])/60 if u else None,
                                    "updates15":sum(t-900<at<=t for at in u),"updates30":sum(t-1800<at<=t for at in u)}
    return rows


def missed_reason(marks, role, admitted, template):
    if not any(m["location"] is not None for m in marks):
        return "M01"
    qualifying = [m for m in marks if m["qualifies"] is True or role!="E"]
    if not qualifying:
        return "M02"
    inside = [m for m in qualifying if 36000 <= m["entry"] < 43200]
    if not inside:
        return "M05"
    eligible = [m for m in inside if m["eligible"]]
    if not eligible:
        return "M03"
    if role=="B":
        if not template:
            return "M06"
        eligible = [m for m in eligible if (m["segment"],m["category"])==(template["segment"],template["category"])]
        if not eligible:
            return "M03"
    if admitted and any(admitted["entry"]<m["entry"] for m in eligible):
        return "M04"
    return "M06"


def opportunity_analysis(books, decisions, templates, windows, zones, ft, positions, risks, labels):
    opportunity_rows, later, summaries = [], [], {}
    for book, daily in books.items():
        side,role = daily[0]["side"],daily[0]["role"]
        by_day = {r["day"]:r for r in daily}
        marks = {(r["day"],r["entry"]):r for r in decisions if r["book"]==book}
        ws = [w for w in windows if w["side"]==side and w["status"]=="favorable"]
        zs = [z for z in zones if z["side"]==side and z["stable"]]
        allowed = {m["position_id"] for m in marks.values() if m["eligible"]}
        entries = [r for r in daily if r["position"]]
        ids = {r["position"]["position_id"] for r in entries}
        captured = [r for r in entries if r["opportunity"]["favorable"]]
        for w in ws:
            d = w["day"]
            m = [marks[d,t] for t in w["members"]]
            row = by_day[d]
            a = row["admission"]
            captured_here = bool(a and a["entry"] in w["members"])
            reason = None if captured_here else missed_reason(m,role,a,templates[d,side]["donor"])
            qualified = [x for x in m if x["eligible"] and (role!="E" or x["qualifies"] is True)
                         and (role!="B" or templates[d,side]["donor"] and (x["segment"],x["category"])==(
                             templates[d,side]["donor"]["segment"],templates[d,side]["donor"]["category"]))]
            t0 = qualified[0]["entry"] if qualified else None
            opportunity_rows.append({"book":book,"day":d,"side":side,"window":w["window_id"],"marks":w["members"],
                "captured":captured_here,"reason":reason,"available":any(x["eligible"] for x in m),
                "qualifying":sum(x["qualifies"] is True for x in m),"qualifying_eligible":len(qualified),
                "prior_lifecycle":exit_status(row,t0) if reason=="M04" and t0 else None})
        if role=="E":
            for row in entries:
                d,a = row["day"],row["admission"]["entry"]
                if row["opportunity"]["favorable"]:
                    continue
                forward = sorted((t,w["window_id"]) for w in ws if w["day"]==d for t in w["members"] if t>a)
                if not forward:
                    continue
                t,wid = forward[0]
                m,n = marks[d,a],marks[d,t]
                future = positions[labels[d,t,side]["position_id"]]
                p,f = future["position"],ft[d,t]
                q = row["position"]
                r = risks[d,t,side]["paths"]
                prior = row["feature"]
                later.append({"book":book,"day":d,"side":side,"entry":a,"later":t,"window":wid,"minutes":(t-a)/60,
                              "later_qualifies":n["qualifies"],"same_episode":m["episode"] is not None and m["episode"]==n["episode"],
                              "new_episode":n["episode"] is not None and m["episode"]!=n["episode"],
                              "prior_lifecycle":exit_status(row,t),"cap_only":n["eligible"] and n["qualifies"] is True,
                              "spot_delta":p["spot"]-q["spot"],"distance_delta":p["distance"]-q["distance"],
                              "location_delta":diff(f["location"],prior["location"]),
                              "observed_range_delta":f["session_high"]-f["session_low"]-prior["session_high"]+prior["session_low"],
                              "range30_delta":diff(f["ranges"]["30"],prior["ranges"]["30"]),
                              "displacement_delta":diff(f["dynamics"][side]["displacement_30"],prior["dynamics"][side]["displacement_30"]),
                              "risk15_delta":diff((r.get("15") or {}).get("adverse"),(row["risk"].get("15") or {}).get("adverse")),
                              "payoff_delta":diff(future["pricing"]["baseline"]["pnl"],row["pnl"])})
        grouped = {}
        for scope in ("full","common","template_supported"):
            selected = [w for w in ws if scope=="full" or scope=="template_supported" and
                        (role!="B" or templates[w["day"],side]["status"]=="supported") or scope=="common" and
                        any(marks[w["day"],t]["eligible"] for t in w["members"])]
            scoped_mark_keys = {(w["day"],t) for w in selected for t in w["members"] if scope!="common" or marks[w["day"],t]["eligible"]}
            scope_zones = [z for z in zs if scope=="full" or scope=="template_supported" and (
                role!="B" or templates[z["day"],side]["status"]=="supported") or scope=="common" and allowed.intersection(z["members"])]
            ds = {d for d,_ in scoped_mark_keys}
            grouped[scope] = {"favorable_marks":len(scoped_mark_keys),"favorable_dates":len(ds),"favorable_windows":len(selected),
                              "multi_mark_windows":sum(w["marks"]>1 for w in selected),"stable_windows":len(scope_zones),
                              "mark_recall":share(len(captured),len(scoped_mark_keys)),"date_recall":share(len(captured),len(ds)),
                              "window_recall":share(len(captured),len(selected)),
                              "stable_captured":sum(bool(ids.intersection(z["members"])) for z in scope_zones)}
        known = [r for r in entries if r["outcome"]["resolved"]]
        summaries[book] = grouped | {"favorable":len(captured),"nonfavorable":len(known)-len(captured),
            "unassessed":len(entries)-len(known),"robust":sum(r["opportunity"]["robust"] for r in entries),
            "stable_marks":sum(r["opportunity"]["stable"] for r in entries),"precision":share(len(captured),len(known)),
            "missed":dict(Counter(r["reason"] for r in opportunity_rows if r["book"]==book and not r["captured"])),
            "missed_cap_lifecycle":dict(Counter(r["prior_lifecycle"] for r in opportunity_rows if r["book"]==book and r["reason"]=="M04"))}
    return summaries, opportunity_rows, later


def cases(books, pairs, later, episodes, scenario):
    admissions = [r for g in books.values() for r in g if r["role"]=="E" and r["position"]]
    kept = []
    def select(label, pool, rank=lambda x:0):
        ordered = sorted(pool,key=lambda x:(rank(x),x["day"],x.get("entry",0),x.get("book","")))
        kept.append({"category":label,"selection":ordered[0] if ordered else None,"support":len(ordered)})
    core = [r for r in admissions if r["feature"]["core"]]
    simple = lambda r: {"day":r["day"],"entry":r["admission"]["entry"],"book":r["book"],"position_id":r["position"]["position_id"],
                         "pnl":r["pnl"],"taxonomy":r["taxonomy"],"overshoot":r["outcome"]["stop_overshoot"]}
    for side in ("PUT","CALL"):
        for label,direction in (("success",1),("failure",-1)):
            select(f"early {side} {label}",[simple(r) for r in core if r["side"]==side and (r["pnl"] or 0)*direction>0])
    for side in ("PUT","CALL"):
        select(f"{side} new extreme and extension",[simple(r) for r in admissions if r["side"]==side and
            r["extreme"]["latest_bar_new_extreme"] and (r["risk"].get("15") or {}).get("adverse",0)>10])
    select("positive despite adverse terminal",[simple(r) for r in admissions if (r["pnl"] or 0)>0 and
                                               r["outcome"]["terminal_class"]=="adverse"])
    select("stop without strike touch",[simple(r) for r in admissions if r["outcome"]["exit_reason"]=="stop_loss" and
                                       r["outcome"]["exit_strike_order"]=="no_touch"])
    baseline = [r for r in pairs if r["scenario"]=="baseline"]
    for name,sgn in (("timing improvement",1),("timing deterioration",-1)):
        select(name,[r for r in baseline if r["control"]=="A" and r["category"]=="D02" and r["delta"]*sgn>0],
               lambda r:-sgn*r["delta"])
    for name,sgn in (("unfavorable reference avoided",-1),("profitable reference date missed",1)):
        select(name,[r for r in baseline if r["control"]=="A" and r["category"]=="D04" and r["reference_pnl"]*sgn>0],
               lambda r:-abs(r["reference_pnl"]))
    select("early cap blocks later favorable",[r for r in later if r["cap_only"]],lambda r:r["minutes"])
    select("infeasible then admitted",[x|{"entry":x["admitted"]} for x in episodes if x.get("earlier_infeasible",0)])
    select("left-censored admitted",[x|{"entry":x["admitted"]} for x in episodes if x["left_censored"] and x["admitted"]])
    for name,sgn in (("beats causal B",1),("trails causal B",-1)):
        select(name,[r for r in baseline if r["control"]=="B" and r["delta"] is not None and r["delta"]*sgn>0],
               lambda r:-sgn*r["delta"])
    select("Baseline win and Conservative stop",[simple(r) for r in admissions if (r["pnl"] or 0)>0 and
            scenario[r["book"],r["day"]]["outcome"]["exit_reason"]=="stop_loss"])
    select("largest candidate stop overshoot",[simple(r) for r in admissions if r["outcome"]["stop_overshoot"] is not None],
           lambda r:-r["overshoot"])
    select("incomplete opening",[simple(r) for r in admissions if not r["feature"]["opening"]])
    select("unresolved admission",[simple(r) for r in admissions if r["pnl"] is None])
    return kept


def atlas(root, dates, grid, features, decisions, books, templates, opp, risks, cells, zones, cases_):
    folder = root/"atlas"
    folder.mkdir()
    css = """body{font:15px system-ui;margin:2em;color:#17252c;background:#f4f7f5}main{max-width:1300px;margin:auto}
table{border-collapse:collapse;width:100%;font-size:12px}th,td{padding:5px;border-bottom:1px solid #ccd7d2;text-align:right}
a{color:#15585e}svg{background:white;width:100%;border:1px solid #ccd7d2}h2{margin-top:1.7em}nav a{display:inline-block;margin:4px}"""
    def html_doc(title,body):
        return '<!doctype html><html lang="en"><meta charset="utf-8"><title>'+escape(title)+'</title><style>'+css+'</style><main>'+body+'</main></html>'
    def txt(el):
        return escape("—" if el is None else f"{el:.2f}" if isinstance(el,float) else str(el))
    def clock(v):
        return f"{v//3600:02d}:{v%3600//60:02d}:{v%60:02d}"
    def tbl(head, rows_):
        return "<table><tr>"+"".join("<th>"+txt(v)+"</th>" for v in head)+"</tr>"+"".join(
            "<tr>"+"".join("<td>"+txt(v)+"</td>" for v in row)+"</tr>" for row in rows_)+"</table>"
    def path(day):
        m = [r for r in grid[day].values() if r["candle"] and 34200<=r["at"]<43200]
        f = features[day]
        points = [v for r in m for v in (r["candle"]["high"],r["candle"]["low"],r["candle"]["vwap"]) if v is not None]
        if not points:
            return ""
        lo,hi=min(points),max(points)
        xx=lambda t:20+(t-34200)*930/9000
        yy=lambda v:245-225*(v-lo)/(hi-lo or 1)
        lines=[]
        for r in m:
            o,c,h,l=(r["candle"][k] for k in ("open","spx","high","low"))
            x=xx(r["at"])
            color="#267c68" if c>=o else "#b34755"
            lines += [f'<line x1="{x:.2f}" x2="{x:.2f}" y1="{yy(h):.2f}" y2="{yy(l):.2f}" stroke="{color}"/>',
                      f'<rect x="{x-4:.2f}" y="{min(yy(o),yy(c)):.2f}" width="8" height="{max(1,abs(yy(o)-yy(c))):.2f}" fill="{color}"/>']
        for name,color in (("session_low","#8e4b88"),("session_high","#8e4b88"),("q25","#1a8294"),("q75","#c37b27"),("vwap","#555")):
            series = [(r["at"],r["candle"]["vwap"]) for r in m] if name=="vwap" else [
                (q["entry"],q[name] if name in q else q["session_low"]+(q["session_high"]-q["session_low"])*int(name[1:])/100)
                for q in f if q["session_high"] is not None]
            plot=" ".join(f"{xx(t):.2f},{yy(v):.2f}" for t,v in series if v is not None)
            lines.append(f'<polyline points="{plot}" fill="none" stroke="{color}" stroke-width="2"/>')
        return '<svg viewBox="0 0 970 260" role="img" aria-label="Available regular-session candles, VWAP and observable dynamic boundaries">'+"".join(lines)+"</svg>"
    links = " ".join(f'<a href="{d}.html">{d}</a>' for d in dates)
    case_links = "".join("<li>"+txt(c["category"])+(f' <a href="{c["selection"]["day"]}.html">{c["selection"]["day"]}</a>'
                         if c["selection"] else " — absent")+"</li>" for c in cases_)
    (folder/"index.html").write_text(html_doc("MR021 daily atlas","<h1>MR021 daily atlas</h1><nav>"+links+"</nav><h2>Representative cases</h2><ol>"+case_links+"</ol>"),encoding="utf-8")
    for d in dates:
        views = [r for r in books if r["day"]==d]
        opps = [r for r in opp if r["day"]==d]
        q = [m for m in decisions if m["day"]==d]
        body = f'<a href="index.html">All sessions and cases</a><h1>MR021 {d}</h1>'
        body += "<h2>Completed SPX candles and causal session boundaries</h2>"+path(d)
        body += "<p>Gray VWAP. Purple observed extrema. Teal lower quarter. Amber upper quarter.</p>"
        body += tbl(("Clock","Location","Observed low","Observed high","VWAP distance","Opening state","15m range","30m range","VIX","ADD","TICK","Gamma"),
                    [(clock(f["entry"]),f["location"],f["session_low"],f["session_high"],f.get("vwap_distance"),
                      f.get("or_state") if f["opening"] else "Incomplete",f["ranges"]["15"],f["ranges"]["30"],f.get("vix_level"),
                      f.get("add_level"),f.get("tick_level"),f.get("gamma")) for f in features[d]])
        body += "<h2>Frozen daily templates and admission decisions</h2>"+tbl(("Side","Support","Donor date","Segment","Range band","Donors"),
            [(t["side"],t["status"],(t["donor"] or {}).get("day"),(t["donor"] or {}).get("segment"),
              (t["donor"] or {}).get("category"),len(t["donors"])) for t in templates if t["day"]==d])
        body += tbl(("Book","Clock","Common support","Quarter condition","Episode","PCV2 short","PCV2 long","Decision"),
            [(m["book"],clock(m["entry"]),m["support"],m["qualifies"],m["episode"],(cells[d,m["entry"],m["side"]]["position"] or {}).get("short"),
              (cells[d,m["entry"],m["side"]]["position"] or {}).get("long"),m["decision"]) for m in q])
        body += "<h2>Future market risk and archived modeled outcomes</h2>"+tbl(("Book","Scenario","Status","Admitted","Stop/target","Outcome clock","Net USD","15m adverse","30m adverse"),
            [(r["book"],r["scenario"],r["state"],clock(r["admission"]["entry"]) if r["admission"] else None,
              (r["outcome"] or {}).get("exit_reason"),clock(r["outcome"]["exit_event"]["exit_second"]) if r["outcome"] and r["outcome"]["exit_event"] else None,
              r["pnl"],(r["risk"].get("15") or {}).get("adverse"),(r["risk"].get("30") or {}).get("adverse")) for r in views])
        body += "<h3>Fixed market paths on all scheduled timestamps</h3>"+tbl(
            ("Side","Clock","15-minute adverse SPX points","30-minute adverse SPX points"),
            [(s,clock(f["entry"]),(risks[d,f["entry"],s]["paths"].get("15") or {}).get("adverse"),
              (risks[d,f["entry"],s]["paths"].get("30") or {}).get("adverse"))
             for f in features[d] for s in ("PUT","CALL")])
        body += "<h2>Retrospective favorable and robust opportunity labels</h2>"+tbl(("Book","Window","First mark","Last mark","Captured","Reason","Prior lifecycle"),
            [(w["book"],w["window"].split("/")[-1],clock(w["marks"][0]),clock(w["marks"][-1]),w["captured"],w["reason"],w["prior_lifecycle"]) for w in opps])
        body += "<h3>Archived robust zones</h3>"+tbl(("Side","Start","End","Marks","Stable"),
            [(z["side"],clock(z["start"]),clock(z["end"]),z["marks"],z["stable"]) for z in zones if z["day"]==d])
        (folder/f"{d}.html").write_text(html_doc(f"MR021 {d}",body),encoding="utf-8")
    return ["atlas/index.html"]+[f"atlas/{d}.html" for d in dates]
