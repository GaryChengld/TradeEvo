"""MR033 daily atlas built from the shared read-only chart and table helpers."""
from collections import defaultdict
from html import escape

from post_entry_atlas import candles, clock, doc, table
from practical_source import market_profile


def render(root, dates, audit, decisions, windows, outcomes, money, cases):
    atlas = root / "atlas"
    atlas.mkdir()
    tape, w, o = defaultdict(list), defaultdict(list), defaultdict(list)
    for r in decisions:
        tape[r["day"]].append(r)
    for r in windows:
        w[r["day"]].append(r)
    for r in outcomes:
        o[r["day"]].append(r)
    dollars = {(r["day"], r["book"], r["scenario"]): r["pnl"] for r in money}
    for day in dates:
        grid, _ = market_profile(day, audit)
        body = f'<p><a href="index.html">All sessions</a></p><h1>{day}</h1>' + candles(grid)
        body += table("Causal entry risk and decisions", ("Clock", "Side", "Location", "D01 eligible", "Buffer", "Range30",
                      "Ratio", "Risk state", "Direction lock", "Decision"),
                      ((clock(r["entry"]), r["side"], r["location"], r["original_eligible"], r["initial_buffer"],
                        r["range30"], r["buffer_ratio"], r["risk_state"], r["lock_after"], r["reason"]) for r in tape[day]))
        body += table("Frozen admissions and retrospective assessments", ("Book", "Entry", "Side", "SLR capture",
                       "Baseline USD", "Conservative USD"), ((r["book"], clock(r["entry"]), r["side"], r["capture"],
                       dollars[day, r["book"], "baseline"], dollars[day, r["book"], "conservative"]) for r in o[day]))
        body += table("Retrospective SLR windows", ("Side", "Start", "End", "Marks"),
                      ((r["side"], clock(r["start"]), clock(r["end"]), r["marks"]) for r in w[day]))
        (atlas / f"{day}.html").write_text(doc(f"MR033 {day}", body), encoding="utf-8", newline="\n")
    links = "".join(f'<li><a href="{v["day"]}.html">{escape(k)} ({v["day"]})</a></li>'
                    if v else f"<li>{escape(k)} (absent)</li>" for k, v in cases.items())
    index = "<h1>MR033 daily atlas</h1><h2>Representative cases</h2><ul>" + links + "</ul>"
    index += "<h2>Authorized dates</h2><nav>" + "".join(f'<a href="{d}.html">{d}</a>' for d in dates) + "</nav>"
    (atlas / "index.html").write_text(doc("MR033 daily atlas", index), encoding="utf-8", newline="\n")
    return [f"atlas/{d}.html" for d in dates] + ["atlas/index.html"]
