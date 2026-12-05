"""Deterministic MR006 case selection and annotated observed-price charts."""

from collections import defaultdict

from feature_analysis.inputs import segment
from morning.charts import BOTTOM, COLORS, LEFT, RIGHT, TOP, Chart, clock_axis
from pattern_discovery.stats import ROBUST
from phase1.data import BAR, clock, label


def earliest(rows, stamp="entry"):
    return min(rows, key=lambda r:(r["day"],r[stamp],r.get("candidate_id") or ""), default=None)


def select(trades, audit, pop, setup, contexts, cfg):
    selected = [t for t in trades if t["variant"]=="E01" and t["clock"]=="0" and t["cap"]==1
                and t["pricing"]=="baseline" and t["spread"]==cfg["primary_spread"] and t["policy"]==cfg["primary_policy"]]
    selected.sort(key=lambda r:(r["day"],r["entry"]))
    winners = [r for r in selected if r["resolved"] and r["outcome"]["net_pnl_dollars"]>0]
    losers = [r for r in selected if r["resolved"] and r["outcome"]["net_pnl_dollars"]<0]
    def trade_case(row):
        return {"day":row["day"],"entry":row["entry"],"side":row["side"],"trade":row} if row else None
    missed = [r for r in audit if r["variant"]=="E01" and r["clock"]=="0" and r["cap"]==1
              and r["pricing"]=="baseline" and r["spread"]==cfg["primary_spread"] and r["policy"]==cfg["primary_policy"]
              and r["class"]=="stable_robust" and r["reason"]!="entered"]
    docket = defaultdict(list)
    for r in missed:
        docket[r["day"]].append(r)
    loser_later = [(l, m) for l in losers for m in docket[l["day"]] if m["entry"]>l["entry"]]
    pair = []
    for win in winners:
        a = contexts[win["day"],win["entry"]]["offsets"]["0"]
        for loss in losers:
            b = contexts[loss["day"],loss["entry"]]["offsets"]["0"]
            if (a["opening_state"],a["or_position"],segment(win["entry"])) != (
                    b["opening_state"],b["or_position"],segment(loss["entry"])):
                continue
            fields = ("return_15m_bp","range_15m_bp","close_minus_vwap_bp")
            if any(a[k] is None or b[k] is None for k in fields):
                continue
            similarity = sum(abs(a[k]-b[k]) for k in fields)
            pair.append((similarity,win["day"],win["entry"],loss["day"],loss["entry"],win,loss))
    pair.sort(key=lambda r:r[:5])
    delay = earliest([r for r in setup if r["side"]=="CALL" and r["clock"]=="0" and r["wait"]>0
                      and r["spread"]==cfg["primary_spread"] and r["policy"]==cfg["primary_policy"]
                      and r["later"] in ROBUST and any(r["families"][k] for k in ("up","down","failed_extension","toward_vwap"))])
    daily = defaultdict(list)
    for r in pop:
        daily[r["day"]].append(r)
    no_good = min((d for d, rows in daily.items() if not any(r["original_class"] in ROBUST for r in rows)
                   and any(r["original_class"] not in ROBUST+("unassessable",) for r in rows)
                   and all(contexts[d,r["entry"]]["offsets"]["0"]["candle"] for r in rows)), default=None)
    good = earliest([r for r in winners if r["retrospective_class"] in ROBUST])
    later = min(loser_later,key=lambda r:(r[0]["day"],r[0]["entry"],r[1]["entry"]),default=None)
    old = earliest(missed)
    return {"successful_signal":trade_case(good),"failed_signal":trade_case(earliest(losers)),
            "missed_stable":({"day":old["day"],"entry":old["entry"],"side":"CALL","candidate":old} if old else None),
            "loss_then_opportunity":({**trade_case(later[0]),"later":later[1]["entry"]} if later else None),
            "similar_winner":trade_case(pair[0][5]) if pair else None,
            "similar_loser":trade_case(pair[0][6]) if pair else None,
            "confirmation":({"day":delay["day"],"entry":delay["entry"],"side":"CALL","confirmation":delay} if delay else None),
            "no_robust":({"day":no_good,"entry":clock("10:00")+10,"side":"CALL"} if no_good else None)}


def render(path, name, sample, market, contexts, zones, curves):
    date, t, side = sample["day"],sample["entry"],sample["side"]
    chart = Chart(f"{date}  |  {name.replace('_',' ')}",
                  "Observed SPX and VWAP in ET. Orange windows and modeled trade outcomes describe hindsight.",
                  height=660)
    x = clock_axis(chart,list(range(clock("09:30"),clock("13:00")+1,1800)))
    actual = [(at,c) for at,c in market if c]
    lo,hi = min(c["low"] for _,c in actual),max(c["high"] for _,c in actual)
    high = max(lo+1,hi)
    y = lambda v:BOTTOM-8-(v-lo)/(high-lo)*(BOTTOM-TOP-18)
    chart.rect(x(clock("09:30")),TOP,x(clock("10:00"))-x(clock("09:30")),BOTTOM-TOP,"#eaf0e7")
    for zone in zones:
        if zone["scope"]=="primary" and zone["clock"]=="0" and zone["side"]==side and zone["stable"]:
            chart.rect(x(zone["start"]),TOP,max(2,x(zone["end"])-x(zone["start"])),BOTTOM-TOP,"#fbebd9")
    for value in (lo,(lo+high)/2,high):
        chart.line(LEFT,y(value),RIGHT,y(value))
        chart.text(20,y(value)+4,f"{value:,.0f}",11)
    for at,c in actual:
        color = COLORS[2] if c["spx"]>=c["open"] else COLORS[1]
        chart.line(x(at),y(c["low"]),x(at),y(c["high"]),color)
        a,b = sorted((y(c["open"]),y(c["spx"])))
        chart.rect(x(at)-2,a,4,max(1,b-a),color)
    for (a,p),(b,q) in zip(actual,actual[1:]):
        if b-a==BAR and p["vwap"] is not None and q["vwap"] is not None:
            chart.line(x(a),y(p["vwap"]),x(b),y(q["vwap"]),COLORS[0],2)
    for (a,p),(b,q) in zip(sorted(contexts.items()),sorted(contexts.items())[1:]):
        if b-a!=BAR:
            continue
        frame = p["offsets"]["0"]
        if frame["opening_state"]=="complete":
            for k in ("high","low"):
                chart.line(x(a),y(frame["opening"][k]),x(b),y(frame["opening"][k]),"#697a6e",1,True)
        for value in frame["swing_confirmed"].values():
            chart.line(x(a),y(value["level"]),x(b),y(value["level"]),COLORS[3],1,True)
    trade = sample.get("trade")
    conf = sample.get("confirmation")
    marks = [("Evaluation",t,COLORS[2])]
    if trade:
        marks.append(("Detected",trade["origin"],COLORS[0]))
        if trade["resolved"]:
            marks.append(("Modeled exit",trade["outcome"]["exit_second"],COLORS[1]))
    if conf:
        marks.append(("Setup",conf["origin"],COLORS[0]))
    if sample.get("later"):
        marks.append(("Later robust window",sample["later"],COLORS[1]))
    for j,(caption,at,color) in enumerate(marks):
        chart.line(x(at),TOP,x(at),BOTTOM,color,2,True)
        chart.text(x(at)+3,TOP-5+13*(j%2),caption,10)
    chart.text(LEFT,442,"Blue VWAP    Gray completed Opening Range    Purple previously confirmed swings",11)
    path_data = curves.get((t,side),[])
    if path_data:
        values = [(at,(path_data[0][1]-v)*100) for at,v in path_data]
        low, high = min(0,min(v for _,v in values)),max(0,max(v for _,v in values))
        high = max(high,low+1)
        py = lambda value:610-(value-low)/(high-low)*126
        chart.line(LEFT,py(0),RIGHT,py(0))
        for (a,p),(b,q) in zip(values,values[1:]):
            if b-a==BAR:
                chart.line(x(a),py(p),x(b),py(q),COLORS[0],2)
        chart.text(LEFT,471,"Modeled spread mark change, USD before fills and fees",11)
        chart.text(20,py(low)+4,f"{low:+.0f}",10)
        chart.text(20,py(high)+4,f"{high:+.0f}",10)
    if trade and trade["resolved"]:
        chart.text(LEFT,638,f"Archived net P&L {trade['outcome']['net_pnl_dollars']:+.2f} USD, {trade['outcome']['reason']}",11)
    chart.save(path)
