"""Static charts of controlled policy comparisons and focal book drawdown."""

from collections import defaultdict

from morning.charts import BOTTOM, COLORS, LEFT, RIGHT, TOP, Chart

FIGURES = ("A","B","C","D-inclusive","D","Legacy")


def sequence_chart(path,title,subtitle,curves,dates):
    chart = Chart(title,subtitle)
    if not dates:
        chart.save(path)
        return
    n = max(1,len(dates)-1)
    levels = [v for values in curves.values() for v in values]
    low,high = min([0,*levels]),max([0,*levels])
    high = max(high,low+1)
    x = lambda i: LEFT+i/n*(RIGHT-LEFT)
    y = lambda v: BOTTOM-(v-low)/(high-low)*(BOTTOM-TOP-6)
    for i in range(5):
        v=low+(high-low)*i/4
        chart.line(LEFT,y(v),RIGHT,y(v))
        chart.text(8,y(v)+4,f"{v:,.0f}",11)
    for i in range(len(dates)):
        if i==0 or dates[i][:7]!=dates[i-1][:7]:
            chart.line(x(i),TOP,x(i),BOTTOM)
            chart.text(x(i)-14,BOTTOM+18,dates[i][5:],10)
    for j,(name,series) in enumerate(curves.items()):
        color = (*COLORS,"#4d55a5","#555555")[j]
        for i,(a,b) in enumerate(zip(series,series[1:])):
            chart.line(x(i),y(a),x(i+1),y(b),color,2)
        chart.text(LEFT+150*j,450,name,12)
        chart.line(LEFT+150*j-15,447,LEFT+150*j-5,447,color,2)
    chart.save(path)


def gallery(root,days,opportunities):
    for pricing in ("baseline","conservative"):
        focal = defaultdict(list)
        for r in days:
            if (r["variant"],r["scope"],r["spread"],r["clock"],r["pricing"],r["cap"])==(
                    "E01","primary","d10w10","0",pricing,2):
                focal[r["policy_key"]].append(r)
        curves, drawdowns = {}, {}
        for name in FIGURES:
            picked = sorted(focal[name],key=lambda r:r["day"])
            curves[name],drawdowns[name] = [],[]
            total = peak = 0
            for row in picked:
                total += row["assessed_pnl"]
                peak=max(peak,total)
                curves[name].append(total)
                drawdowns[name].append(total-peak)
        dates = sorted(r["day"] for r in focal["A"])
        sequence_chart(root/f"cumulative-{pricing}.svg","Cumulative modeled P&L",
                       f"E01 d10w10, original VIX clock, {pricing}, two-entry cap. Assessed-only USD.",curves,dates)
        sequence_chart(root/f"drawdown-{pricing}.svg","Modeled drawdown at daily close",
                       f"E01 d10w10, original VIX clock, {pricing}, two-entry cap. Assessed-only USD.",drawdowns,dates)
    chart=Chart("Robust opportunities by exit policy",
                "Original VIX clock, Full put and call candidate universe, before applying any signal.")
    primary = {r["policy_key"]:r for r in opportunities if (r["clock"],r["side"],r["scope"])==("0","ALL","primary")}
    core = {r["policy_key"]:r for r in opportunities if (r["clock"],r["side"],r["scope"])==("0","ALL","core")}
    max_size=max(v["robust"] for v in primary.values()) or 1
    for j,name in enumerate(FIGURES):
        y=TOP+44*j
        chart.text(LEFT,y+19,name,12)
        for i,(archive,color) in enumerate(((primary,COLORS[0]),(core,COLORS[2]))):
            n=archive[name]["robust"]
            width=(RIGHT-LEFT-220)*n/max_size
            chart.rect(LEFT+140,y+15*i,width,11,color)
            chart.text(LEFT+147+width,y+15*i+9,f"{n:,}",10)
    chart.text(LEFT,452,"Blue 10:00 to before noon     Green 10:00 to before 11:00",11)
    chart.save(root/"opportunities.svg")
