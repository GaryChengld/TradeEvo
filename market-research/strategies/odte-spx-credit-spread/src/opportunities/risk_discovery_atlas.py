"""MR020 daily causal and retrospective layers."""

from collections import defaultdict
from html import escape

from displacement_atlas import LEFT, dot, line, panel, series, text, x_axis
from phase1.data import label
from practical_atlas import html_start
from risk_discovery_market import SIDES

COL={"PUT":"#285f9e","CALL":"#ad4941"}


def cases(cells,risk,shared,onsets,contrasts):
    out={}
    def choose(k,rows,rank=lambda _:0):
        r=min(rows,key=lambda r:(rank(r),r["day"],r["entry"],r.get("side","")),default=None)
        out[k]={q:r.get(q) for q in ("day","entry","side")} if r else None
    for s in SIDES:
        choose("rapid_"+s,[r for r in risk if r["side"]==s and r["paths"]["15"] and r["paths"]["15"]["adverse"]>10],
               lambda r:-r["paths"]["15"]["adverse"])
    for p,n in (("P03","persistent"),("P02","recovery"),("P05","delayed")):
        choose(n,[r for r in risk if r["taxonomy"]==p])
    for state in ("D1","D2","D3","D4"):
        choose("relative_"+state,[r for r in shared if r["risk_state"]==state])
    choose("both_favorable",[r for r in shared if r["matrices"]["baseline"]["favorable"]=="O01"])
    def discord(r,key):
        a,b=r["net"]["baseline"]; h=r["horizons"]["15"]
        return h and None not in (a,b) and (a-b)*h[key]>0 and abs(h[key])>(2 if key=="absolute" else .1)
    for k in ("absolute","relative"):
        choose(k+"_lower_risk_worse_payoff",[r for r in shared if discord(r,k)])
    cp=lambda r:r["consumption"]["15"]["peak"] if r["consumption"]["15"] else None
    choose("short_low_relative",[r for r in cells if r["position"]["distance"]<30 and cp(r) is not None and cp(r)<.25])
    choose("wide_high_relative",[r for r in cells if r["position"]["distance"]>=50 and cp(r) is not None and cp(r)>=.5])
    f=lambda r:r["result"]["pricing"]["baseline"]
    d=lambda r:r["feature"]["dynamics"][r["side"]]["displacement_30"]
    for state in (True,False):
        choose("window_displacement_"+str(state),[r for r in onsets if r["history"]["0"]["dynamics"][r["side"]]["displacement_30"] is not None and
             (r["history"]["0"]["dynamics"][r["side"]]["displacement_30"]>=10)==state])
        choose("put_displacement_"+str(state),[r for r in cells if r["side"]=="PUT" and d(r) is not None and d(r)>=10
                 and f(r)["resolved"] and (f(r)["pnl"]>0)==state])
    choose("stop_without_touch",[r for r in cells if f(r)["exit_reason"]=="stop_loss" and f(r)["exit_strike_order"]=="no_touch"])
    choose("baseline_favorable_stress_stop",[r for r in cells if f(r)["status"]=="favorable" and
                                            r["result"]["pricing"]["conservative"]["exit_reason"]=="stop_loss"])
    choose("final_period_counterexample",[r for r in cells if r["day"]>="2026-10-01" and r["feature"]["location"] is not None
           and (r["feature"]["location"]<=.25 if r["side"]=="PUT" else r["feature"]["location"]>=.75)
           and r["risk"]["15"] and r["risk"]["15"]["adverse"]>20])
    choose("missing_or_unresolved",[r for r in cells if d(r) is None or not f(r)["resolved"]])
    return out


def render(root,dates,features,risk,positions,shared,grids,windows,zones,examples):
    folder=root/"atlas";folder.mkdir()
    groups=defaultdict(list)
    for f in features:groups[f["day"]].append(f)
    peers={(r["day"],r["entry"]):r for r in shared}
    index=[html_start("MR020 SPX adverse movement"),"<h1>MR020 adverse movement atlas</h1><h2>Representative cases</h2><ul>"]
    for n,v in examples.items():
        safe=escape(n.replace("_"," "))
        index.append(f'<li><a href="{v["day"]}.html">{safe} · {v["day"]} · {label(v["entry"])}</a></li>' if v else
                     f"<li>{safe} · unsupported</li>")
    index.append("</ul><h2>Opened sessions</h2><ul>")
    names=[]
    for d in dates:
        f=groups[d]; ts=[x["entry"] for x in f]
        fig=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 958 1975" role="img">',
             text(16,26,d+"   MR020 adverse movement risk",22),
             text(16,51,"Panels 1–8 use entry-known market information and modeled geometry. Panels 9–15 describe later outcomes.",12),
             text(16,72,"Put is blue. Call is red. Missing marks break traces. Panel 16 shows recorded-availability context.",12)]
        g=[r for r in grids[d].values() if r["candle"] and r["at"]<54000]
        q,y=panel(0,"SPX and VWAP","Completed five-minute bars")
        bounds=min(r["candle"]["low"] for r in g),max(r["candle"]["high"] for r in g)
        scale=series(q,y,[([(r["at"],r["candle"][k]) for r in g],c,False) for k,c in (("spx","#4b5e73"),("vwap","#31816f"))],bounds)
        for r in g:
            x=x_axis(r["at"]); b=r["candle"]
            q.extend([line(x,scale(b["low"]),x,scale(b["high"]),"#718299"),
                      line(x,scale(b["open"]),x,scale(b["spx"]),"#31465e",2)])
        fig+=q
        def draw(i,title,curves):
            q,y=panel(i,title,"Values are tied to the available-at mark")
            series(q,y,curves); fig.extend(q)
        def common(fn,color="#365b7a"):
            return ([(x["entry"],fn(x)) for x in f],color,True)
        def per(fn):
            return [([(t,fn(t,s)) for t in ts],COL[s],True) for s in SIDES]
        def pos(t,s,fn):
            r=positions.get((d,t,s))
            return fn(r) if r else None
        draw(1,"Complete Opening Range",[common(lambda f:(f["opening"] or {}).get(k)) for k in ("high","low")])
        draw(2,"Observable session high and low",[common(lambda f:f[k]) for k in ("session_high","session_low")])
        draw(3,"PCV2 selected short strikes",per(lambda t,s:pos(t,s,lambda r:r["position"]["short"])))
        draw(4,"Actual short-strike distance",per(lambda t,s:pos(t,s,lambda r:r["position"]["distance"])))
        draw(5,"Relative buffer",per(lambda t,s:pos(t,s,lambda r:r["buffer"])))
        draw(6,"Adverse 30-minute displacement",[( [(x["entry"],x["dynamics"][s]["displacement_30"]) for x in f],COL[s],True) for s in SIDES])
        draw(7,"Recent velocity and 15-minute range",[common(lambda f:f["ranges"]["15"])] +
             [([(x["entry"],x["dynamics"][s]["recent_velocity"]) for x in f],COL[s],True) for s in SIDES])
        for i,h in ((8,"15"),(9,"30")):
            draw(i,f"Future adverse excursion at {h} minutes",per(lambda t,s:(risk[d,t,s]["paths"][h] or {}).get("adverse")))
        draw(10,"Peak 15-minute strike consumption",per(lambda t,s:pos(t,s,lambda r:(r["consumption"]["15"] or {}).get("peak"))))
        draw(11,"Realized relative risk state (D1–D5)",[common(lambda f:int(peers[d,f["entry"]]["risk_state"][1]) if (d,f["entry"]) in peers else None)])
        draw(12,"Construction feasibility",per(lambda t,s:int((d,t,s) in positions)))
        q,y=panel(13,"Archived favorable windows and stable robust zones","Solid traces are favorable. Lower thin traces show stable robust coverage.")
        for j,ws in enumerate((windows,zones)):
            for w in ws:
                if w["day"]==d and (w.get("status")=="favorable" if j==0 else w["stable"]):
                    yy=y+(35 if w["side"]=="PUT" else 62)+j*6
                    q.append(line(x_axis(w["start"]),yy,x_axis(w["end"])+3,yy,COL[w["side"]],3))
        fig+=q
        draw(14,"Modeled Baseline exits (1 target, −1 stop)",per(lambda t,s:pos(t,s,lambda r:
            {"stop_loss":-1,"profit_target":1,"deadline_liquidation":0}.get(r["result"]["pricing"]["baseline"]["exit_reason"]))))
        series_list=[common(lambda f:f["indicators"][k]["level"],color) for k,color in
                     (("vix","#76559a"),("add","#215a98"),("tick","#a24943"))]
        draw(15,"VIX, ADD, TICK and reported Gamma category",series_list+[common(lambda f:f["gamma"]["state"],"#45906d")])
        fig.append("</svg>")
        svg=f"atlas/{d}.svg"; page=f"atlas/{d}.html"
        (root/svg).write_text("".join(fig),encoding="utf-8",newline="\n")
        (root/page).write_text(html_start(d)+f'<p><a href="index.html">All sessions</a></p><h1>{d}</h1><img src="{d}.svg" alt="MR020 risk timeline"></body></html>',
                               encoding="utf-8",newline="\n")
        names.extend((svg,page))
        index.append(f'<li><a href="{d}.html">{d}</a></li>')
    (folder/"index.html").write_text("".join(index)+"</ul></body></html>",encoding="utf-8",newline="\n")
    return names+["atlas/index.html"]
