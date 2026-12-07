"""Daily atlas for decision-known conditions and retrospective opportunities."""
from collections import defaultdict
from html import escape

from complementarity_causal import CLOCKS
from multi_horizon_atlas import shown
from multi_horizon_paths import PRIMARY
from post_entry_atlas import candles, clock, doc, table
from practical_source import market_profile
from risk_discovery_market import SIDES


def render(root, dates, audit, market, positions, windows, schedules, examples):
    atlas = root / "atlas"
    atlas.mkdir()
    wins, books = defaultdict(list), defaultdict(list)
    for r in windows:
        wins[r["day"]].append(r)
    for r in schedules:
        if r["id"]:
            books[r["day"], r["entry"], r["side"]].append(r["source"] + "/" + r["book"])
    links = []
    for name, case in examples.items():
        label = escape(name)
        links.append(f'<li><a href="{case["day"]}.html">{label} ({case["day"]})</a></li>'
                     if case else f"<li>{label} (absent)</li>")
    for d in dates:
        grid, _ = market_profile(d, audit)
        causal, future = [], []
        for t in CLOCKS:
            for s in SIDES:
                r = market[d, t, s]
                p = positions.get((d, t, s))
                causal.append((clock(t), s, shown(r["location"]), shown(r["displacement_bp"]), r["L"], r["D"],
                               r["category"], r["history_support"], p is not None))
                value = [shown(p["pricing"][k]["pnl"]) for k in ("baseline", "conservative")] if p else ("", "")
                future.append((clock(t), s, r["label"]["slr"], r["label"]["category"],
                               *[shown((r["paths"][h] or {}).get("adverse"), 1) for h in PRIMARY],
                               ", ".join(books[d, t, s]), *value))
        page = ('<p><a href="index.html">All sessions</a></p>' + f"<h1>{d}</h1>" + candles(grid)
                + table("Decision-known market conditions and archived construction",
                        ("Time ET", "Side", "Location", "Displacement (bp)", "L", "D", "Category", "History", "PCV2"), causal)
                + table("Retrospective SLR windows", ("Side", "Start ET", "End ET", "Marks", "Stable"),
                        ((w["side"], clock(w["start"]), clock(w["end"]), w["marks"], w["stable"]) for w in wins[d]))
                + table("Future price outcomes, original admissions and archived modeled USD",
                        ("Time ET", "Side", "SLR", "Path", "A15", "A30", "A60", "A120", "Frozen books", "Baseline", "Conservative"),
                        future))
        (atlas / f"{d}.html").write_text(doc(f"MR031 {d}", page), encoding="utf-8", newline="\n")
    index = "<h1>MR031 daily atlas</h1><h2>Representative cases</h2><ul>" + "".join(links) + "</ul>"
    index += "<h2>Authorized sessions</h2><nav>" + "".join(f'<a href="{d}.html">{d}</a>' for d in dates) + "</nav>"
    (atlas / "index.html").write_text(doc("MR031 daily atlas", index), encoding="utf-8", newline="\n")
    return [f"atlas/{d}.html" for d in dates] + ["atlas/index.html"]
