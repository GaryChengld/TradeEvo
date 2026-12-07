"""Deterministic original and candidate gross-profit atlas for all frozen dates."""
from html import escape

from post_entry_atlas import clock, doc, path, table


def chart(tape, causal, audit, credit):
    points = [(r["at"], None if r["close_debit"] is None else 100*(1-r["close_debit"]/credit))
              for r in tape]
    low = min([-100., *(v for _,v in points if v is not None)])
    high = max([100., *(v for _,v in points if v is not None)])
    left, right = tape[0]["at"], tape[-1]["at"]
    xx = lambda t: 58 + 804*(t-left)/max(1,right-left)
    yy = lambda v: 32 + 223*(high-v)/(high-low)
    svg = ['<svg viewBox="0 0 890 288" role="img" aria-label="Supported gross-profit percentage by observation clock">']
    for value, label in ((50,"50% activation"),(25,"25% protection"),(70,"70% target"),(-100,"−100% stop")):
        svg.append(f'<path d="M58 {yy(value)}H862" stroke="#8b9998" stroke-dasharray="4 4"/>'
                   f'<text x="58" y="{yy(value)-3}" fill="#243b44" font-size="11">{label}</text>')
    for i, row in enumerate(tape):
        at, val = points[i]
        if not row["supported"]:
            svg.append(f'<path d="M{xx(at)} 32V255" stroke="#e7b197" stroke-width="3"/>')
        if i and row["supported"] and tape[i-1]["supported"] and val is not None and points[i-1][1] is not None:
            svg.append(path(points[i-1:i+1],xx,yy,"#48667d"))
        if val is not None:
            svg.append(f'<circle cx="{xx(at)}" cy="{yy(val)}" r="2" fill="#345362"/>')
    markers = {"ACTIVATED":"#009177","PROFIT_PROTECTION":"#a33068",
               "PROTECTION_DISABLED_UNSUPPORTED_HISTORY":"#c85526"}
    for row in causal:
        if row["action"] in markers:
            svg.append(f'<path d="M{xx(row["at"])} 18V255" stroke="{markers[row["action"]]}" stroke-width="2">'
                       f'<title>{row["action"]} {clock(row["at"])}</title></path>')
    if audit["original_exit_at"] is not None:
        x=xx(audit["original_exit_at"])
        svg.append(f'<path d="M{x} 18V255" stroke="#1f273f" stroke-dasharray="2 3">'
                   f'<title>Original Policy D exit {clock(audit["original_exit_at"])}</title></path>')
    svg.append(f'<text x="58" y="277" font-size="12">Entry {clock(left)}</text>'
               f'<text x="862" y="277" text-anchor="end" font-size="12">{clock(right)}</text></svg>')
    return "".join(svg)


def render(root, dates, admissions, diagnostics, traces, paired, cases):
    folder = root / "atlas"
    folder.mkdir()
    for day in dates:
        entry = admissions[day]
        body=f'<nav><a href="index.html">All sessions</a></nav><h1>{day}</h1>'
        if not entry:
            body += "<p>No original entry</p>"
        else:
            at, side, ident = entry
            body += f'<p>Frozen {side} entry at {clock(at)}</p>'
            for scenario in ("baseline","conservative"):
                key = ident,scenario
                audit, path_rows = diagnostics[key]
                trace, pair = traces[key]["observations"], paired[day,scenario]
                causal = {r["at"]:r for r in trace}
                body += f'<h2>{scenario.title()}</h2>'
                body += table("Original and candidate outcomes", ("D01 reason","D01 clock","D01 net",
                              "D04 reason","D04 clock","D04 net","Diagnosis"),
                             [(audit["original_exit_reason"],clock(audit["original_exit_at"]),pair["D01_pnl"],
                               audit["candidate_exit_reason"],clock(audit["candidate_exit_at"]),pair["D04_pnl"],
                               pair["category"])])
                body += '<p>Green marks activation, purple marks protection, orange marks permanent disable or missing interval support, and the dashed dark marker identifies the original exit. Observations after the D04 exit belong to the original holding only.</p>'
                body += chart(path_rows,trace,audit,pair["credit"])
                body += table("Scheduled valuation observations through original holding",
                              ("Available at","D01 close debit","Gross profit %","Required interval","D04 action","D04 state","Missing reasons"),
                              ((clock(r["at"]),r["close_debit"],None if r["close_debit"] is None else
                                100*(1-r["close_debit"]/pair["credit"]),r["interval"],
                                causal[r["at"]]["action"] if r["at"] in causal else None,
                                causal[r["at"]]["state"] if r["at"] in causal else None,
                                ", ".join(r["missing_reasons"])) for r in path_rows))
        (folder/f"{day}.html").write_text(doc(f"MR038 {day}",body), encoding="utf-8",newline="\n")
    body = "<h1>MR038 Profit Protection atlas</h1><h2>Representative cases</h2><ul>"
    body += "".join(f'<li>{escape(k)} <a href="{day}.html">{day}</a></li>' if day else
                    f"<li>{escape(k)} (absent)</li>" for k,day in cases.items())
    body += "</ul><h2>Authorized sessions</h2><nav>"
    body += "".join(f'<a href="{day}.html">{day}</a>' for day in dates)+"</nav>"
    (folder/"index.html").write_text(doc("MR038 Profit Protection atlas",body), encoding="utf-8",newline="\n")
    return ["atlas/index.html",*[f"atlas/{day}.html" for day in dates]]
