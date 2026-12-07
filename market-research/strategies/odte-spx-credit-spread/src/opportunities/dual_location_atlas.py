"""MR032 daily atlas using the original candle, clock and table components."""
from collections import defaultdict
from html import escape

from post_entry_atlas import candles, clock, doc, table
from practical_source import market_profile


def render(root, dates, audit, decisions, windows, market, finances, cases):
    folder = root / "atlas"
    folder.mkdir()
    by_day, by_window, by_book = defaultdict(list), defaultdict(list), defaultdict(list)
    payoffs = {(r["day"], r["book"], r["scenario"]): r["pnl"] for r in finances}
    for r in decisions:
        by_day[r["day"]].append(r)
    for r in windows:
        by_window[r["day"]].append(r)
    for r in market:
        by_book[r["day"]].append(r)
    for day in dates:
        grid, _ = market_profile(day, audit)
        body = '<p><a href="index.html">All sessions</a></p>' + f"<h1>{day}</h1>" + candles(grid)
        body += table("Decision-known Location, eligibility and shared-cap actions",
                      ("Time ET", "Side", "Location", "Location qualifies", "Common eligible", "C", "D01"),
                      ((clock(r["entry"]), r["side"], r["location"], r["qualifies"], r["eligible"],
                        r["C"]["reason"], r["D01"]["reason"]) for r in by_day[day]))
        body += table("Frozen admissions and evaluated outcomes",
                      ("Book", "Entry ET", "Side", "Status", "SLR", "Baseline USD", "Conservative USD"),
                      ((r["book"], clock(r["entry"]), r["side"], r["status"],
                        "Yes" if r["capture"] == 1 else "No" if r["id"] and r["capture"] == 0 else None,
                        payoffs[day, r["book"], "baseline"], payoffs[day, r["book"], "conservative"]) for r in by_book[day]))
        body += table("Retrospective SLR windows", ("Side", "Start ET", "End ET", "Marks"),
                      ((r["side"], clock(r["start"]), clock(r["end"]), r["marks"]) for r in by_window[day]))
        (folder / f"{day}.html").write_text(doc(f"MR032 {day}", body), encoding="utf-8", newline="\n")
    links = [f'<li><a href="{r["day"]}.html">{escape(k)} ({r["day"]})</a></li>'
             if r else f"<li>{escape(k)} (absent)</li>" for k, r in cases.items()]
    index = "<h1>MR032 daily atlas</h1><h2>Representative cases</h2><ul>" + "".join(links) + "</ul>"
    index += "<h2>Authorized dates</h2><nav>" + "".join(f'<a href="{d}.html">{d}</a>' for d in dates) + "</nav>"
    (folder / "index.html").write_text(doc("MR032 daily atlas", index), encoding="utf-8", newline="\n")
    return [f"atlas/{d}.html" for d in dates] + ["atlas/index.html"]
