"""Descriptive tables for the M016 report, read from the one formal scoring output and the pinned run files.

Recomputes no signal, mark or classification: every number is taken from, or summed over, the per-trade records
of score-c922fa1.json (and each trade's entry fill from its run file). Usage:

    python score-c922fa1-report-tables.py SCORE_JSON RUNS_DIR OUT_MD
"""
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

CELLS = ("1-1", "0.6-0.6", "0.6-1.0", "1.0-0.6")
RUNS = {"1-1": ("20261204-011356-60461730", "55c1a97a4464a612076a897fdfd58d132f2cf7ca4fadd2115aaa4da7515a3b60"),
        "0.6-0.6": ("20261204-011406-c748fa3a", "e8da665d9fd8610f838971e25f3a4f974123783d10d4eb1b6d97ce3f0ce4b131"),
        "0.6-1.0": ("20261204-011415-c2146c24", "6c394e385560a21c078b3e2f6f3c300d2709c0b0e9e36c5b5a430e1c7600965a"),
        "1.0-0.6": ("20261204-011423-543ac7b8", "a06591edb34b7e68c2cfe8e9a461ade189de9603c944df33639ec5f1a5970916")}
SCORE_SHA = None  # recorded in the output, not pinned here


def minute(hhmm):
    h, m = hhmm.split(":")[:2]
    return int(h) * 60 + int(m)


def f(x, d=2):
    return "-" if x is None else f"{x:.{d}f}"


def period(date):
    return "development" if date <= "2026-08-31" else "reference"


def load(score_path, runs_dir):
    score = json.loads(Path(score_path).read_text(encoding="utf-8"))
    fills = {}
    for c, (rid, sha) in RUNS.items():
        p = Path(runs_dir, rid + ".json")
        got = hashlib.sha256(p.read_bytes()).hexdigest()
        if got != sha:
            raise SystemExit(f"run {c}: sha256 {got} is not the pinned {sha}")
        run = json.loads(p.read_text(encoding="utf-8"))
        fills[c] = {(t["date"], t["entryTime"]): t for t in run["details"]["trades"]}
    return score, fills


def cf_net(t, s):
    g = t["signals"][s]
    return t["v3"]["netPnl"] if g is None else g["estPnl"]


def key(t):
    return (t["date"], t["entryTime"])


def economics(ts, s):
    hit = [t for t in ts if t["signals"][s]]
    sl = [t for t in hit if t["v3"]["netPnl"] <= 0]
    win = [t for t in hit if t["v3"]["netPnl"] > 0]
    red = sum(t["signals"][s]["estPnl"] - t["v3"]["netPnl"] for t in sl)
    prof = sum(t["v3"]["netPnl"] for t in win)
    loss = sum(t["signals"][s]["estPnl"] for t in win)
    gains = sorted((t["signals"][s]["estPnl"] - t["v3"]["netPnl"] for t in sl), reverse=True)
    return {"trades": len(hit), "losers": len(sl), "winners": len(win), "lossReduction": red,
            "winnersOriginalProfit": prof, "winnersEarlyExitPnl": loss, "sacrifice": prof - loss,
            "net": red - (prof - loss), "top3": sum(gains[:3]), "top5": sum(gains[:5]),
            "sacrificePerWinner": (prof - loss) / len(win) if win else None,
            "reductionPerLoser": red / len(sl) if sl else None}


def stop_reasons(t, fast):
    """Why C gave no exit before v3's stop, from the trade's recorded first appearances."""
    t0 = minute(t["entryTime"])
    stop = minute(t["v3"]["exit"])
    d = t["diagnostics"]
    out = []
    if stop - t0 <= 10:
        out.append("held ≤ 10 min (no worsening step possible before the stop)")
    if fast and fast.get("oneStep"):
        out.append("loss reached the stop in one 5-minute step (P&L ≥ 0 at the previous step)")
    inv = d["firstThesisInvalidated"]
    wor = d["firstWorseningLoss"]
    if inv is None:
        out.append("held-side score never < 5 on a held step (score ≥ 5 to the stop)")
    if wor is None:
        out.append("no persistent worsening with a loss before the stop")
    if inv is not None and wor is not None:
        out.append(f"both appeared (invalidated {inv}, worsening {wor}) but never on the same held step")
    return out


def main(score_path, runs_dir, out_md):
    score, fills = load(score_path, runs_dir)
    m = score["measures"]
    L = ["# M016 report tables (descriptive, from score-c922fa1.json)", "",
         f"- Score JSON sha256 `{hashlib.sha256(Path(score_path).read_bytes()).hexdigest()}`.",
         "- No signal, mark or classification is recomputed; values are sums over the scored per-trade records.", ""]

    L += ["## 1. Loss reduction and profit sacrifice (combined period)", "",
          "| cell | signal | early exits | v3 losers / winners exited | loss reduction | winners' v3 profit | "
          "winners' early-exit P&L | P&L sacrifice | net | top-3 / top-5 loss reductions | per loser / per winner |",
          "|---|---|---|---|---|---|---|---|---|---|---|"]
    for c in CELLS:
        ts = score["trades"][c]
        for s in "ABC":
            e = economics(ts, s)
            L.append(f"| {c} | {s} | {e['trades']} | {e['losers']} / {e['winners']} | {f(e['lossReduction'])} | "
                     f"{f(e['winnersOriginalProfit'])} | {f(e['winnersEarlyExitPnl'])} | {f(e['sacrifice'])} | "
                     f"{f(e['net'])} | {f(e['top3'])} / {f(e['top5'])} | {f(e['reductionPerLoser'])} / "
                     f"{f(e['sacrificePerWinner'])} |")

    L += ["", "## 2. By period (C, net = loss reduction − sacrifice)", "",
          "| cell | period | C exits | losers / winners | loss reduction | sacrifice | net |", "|---|---|---|---|---|---|---|"]
    for c in CELLS:
        for p in ("development", "reference"):
            ts = [t for t in score["trades"][c] if period(t["date"]) == p]
            e = economics(ts, "C")
            L.append(f"| {c} | {p} | {e['trades']} | {e['losers']} / {e['winners']} | {f(e['lossReduction'])} | "
                     f"{f(e['sacrifice'])} | {f(e['net'])} |")

    L += ["", "## 3. What C adds to A and to B (base cell and each cell; trades by set)", "",
          "| cell | set | trades | v3 losers / winners | net improvement vs v3 |", "|---|---|---|---|---|"]
    for c in CELLS:
        ts = score["trades"][c]
        sets = {"C": lambda t: t["signals"]["C"], "B not C": lambda t: t["signals"]["B"] and not t["signals"]["C"],
                "A not C": lambda t: t["signals"]["A"] and not t["signals"]["C"]}
        for name, sel in sets.items():
            sig = "C" if name == "C" else name[0]
            xs = [t for t in ts if sel(t)]
            net = sum(cf_net(t, sig) - t["v3"]["netPnl"] for t in xs)
            lw = Counter(t["v3"]["netPnl"] > 0 for t in xs)
            L.append(f"| {c} | {name} | {len(xs)} | {lw[False]} / {lw[True]} | {f(net)} |")
        both = [t for t in ts if t["signals"]["C"]]
        later_a = sum(1 for t in both if minute(t["signals"]["C"]["trigger"]) > minute(t["signals"]["A"]["trigger"]))
        later_b = sum(1 for t in both if minute(t["signals"]["C"]["trigger"]) > minute(t["signals"]["B"]["trigger"]))
        L.append(f"| {c} | C later than A / B on the same trade | {len(both)} | {later_a} / {later_b} | - |")

    L += ["", "## 4. Cross-cell consistency of C's triggered trades", "",
          "| pair | both | only first | only second |", "|---|---|---|---|"]
    sets = {c: {key(t) for t in score["trades"][c] if t["signals"]["C"]} for c in CELLS}
    for i, a in enumerate(CELLS):
        for b in CELLS[i + 1:]:
            L.append(f"| {a} vs {b} | {len(sets[a] & sets[b])} | {len(sets[a] - sets[b])} | {len(sets[b] - sets[a])} |")

    L += ["", "## 5. Path at the triggers (SPX direction over the same 10 minutes; VIX change co-observed)", "",
          "| cell | signal | triggers | TOWARD / UNCHANGED / AWAY / UNKNOWN | VIX rose | VIX rose and TOWARD | "
          "median SPX move toward (pts) | median VIX change |", "|---|---|---|---|---|---|---|---|"]
    for c in CELLS:
        for s in "ABC":
            hits = [t["signals"][s] for t in score["trades"][c] if t["signals"][s]]
            dirs = Counter(h["pathDirection"] for h in hits)
            vr = [h for h in hits if h["vixChange10"] is not None and h["vixChange10"] > 0]
            mv = sorted(-h["rawDistanceChange10"] for h in hits if h["rawDistanceChange10"] is not None)
            vc = sorted(h["vixChange10"] for h in hits if h["vixChange10"] is not None)
            med = (lambda xs: xs[len(xs) // 2] if xs else None)
            L.append(f"| {c} | {s} | {len(hits)} | {dirs['TOWARD']} / {dirs['UNCHANGED']} / {dirs['AWAY']} / "
                     f"{dirs['UNKNOWN']} | {len(vr)} | {sum(1 for h in vr if h['pathDirection'] == 'TOWARD')} | "
                     f"{f(med(mv))} | {f(med(vc))} |")

    L += ["", "## 6. Held-side conditions at the trigger (base cell)", ""]
    ts = score["trades"]["1-1"]
    for s in ("A", "C"):
        hits = [t for t in ts if t["signals"][s]]
        lost, new, kept = Counter(), Counter(), Counter()
        clr, t5 = [], []
        for t in hits:
            cnd = t["signals"][s]["conditions"]
            lost.update(cnd["lost"]); new.update(cnd["new"]); kept.update(cnd["kept"])
            if cnd["clr"] is not None:
                clr.append(cnd["clr"])
            if minute(t["signals"][s]["trigger"]) - minute(t["entryTime"]) == 5:
                t5.append(t)
        rec = Counter()
        for t in hits:
            per = t["diagnostics"]["persistence"]["firstThesisInvalidated"]
            rec[("recovered to HOLDS" if per and per["endedAt"] is not None else "not recovered") + " / v3 "
                + t["v3"]["reason"]] += 1
        L += [f"### {s} ({len(hits)} triggers)", "",
              f"- Items lost at the trigger (TRUE at entry, FALSE now): {dict(lost.most_common())}.",
              f"- Items newly TRUE at the trigger: {dict(new.most_common())}.",
              f"- Items kept: {dict(kept.most_common())}.",
              f"- Triggers with at least one new item: {sum(1 for t in hits if t['signals'][s]['conditions']['new'])}; "
              f"with no item lost (score < 5 from points never TRUE at entry is impossible, so 0 expected): "
              f"{sum(1 for t in hits if not t['signals'][s]['conditions']['lost'])}.",
              f"- CLR at the trigger: n {len(clr)}, min {f(min(clr) if clr else None)}, median "
              f"{f(sorted(clr)[len(clr) // 2] if clr else None)}, max {f(max(clr) if clr else None)}.",
              f"- Triggers at entry + 5 min: {len(t5)} (v3 outcome {dict(Counter(t['v3']['reason'] for t in t5))}).",
              f"- Thesis after its first invalidation, over v3's held steps: {dict(rec)}.", ""]
    allinv = [t for t in ts if t["diagnostics"]["firstThesisInvalidated"]]
    rec = Counter()
    for t in allinv:
        per = t["diagnostics"]["persistence"]["firstThesisInvalidated"]
        rec[("recovered" if per and per["endedAt"] is not None else "not recovered") + " / v3 " + t["v3"]["reason"]] += 1
    L += [f"- All {len(allinv)} trades with an INVALIDATED held step: {dict(rec)}.", ""]

    L += ["## 7. v3's worst trades and the signals (each cell)", ""]
    fast = {c: {(x["date"], x["entryTime"]): x for x in m["cells"][c]["fastStops"]} for c in CELLS}
    for c in CELLS:
        ts = sorted(score["trades"][c], key=lambda t: t["v3"]["netPnl"])[:10]
        L += [f"### {c}", "", "| # | date | side | entry | score | entry fill | first INVALIDATED | first worsening loss | "
              "first C | first BROKEN-TOWARD | v3 exit | v3 net | A net (min earlier) | B net (min earlier) | "
              "C net (min earlier) | C loss reduced | C path | why no C before the stop |",
              "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
        for i, t in enumerate(ts, 1):
            d = t["diagnostics"]
            fill = fills[c][key(t)]["entryFill"]

            def sig(s):
                g = t["signals"][s]
                return "-" if g is None else f"{f(g['estPnl'])} ({g['minutesEarlier']})"
            g = t["signals"]["C"]
            why = "" if g else "; ".join(stop_reasons(t, fast[c].get(key(t)))) if t["v3"]["reason"] == "STOP_LOSS" \
                else ("" if g else "not a stop")
            L.append(f"| {i} | {t['date']} | {t['side']} | {t['entryTime'][:5]} | {t['entryScore']} | {f(fill, 3)} | "
                     f"{d['firstThesisInvalidated'] or '-'} | {d['firstWorseningLoss'] or '-'} | {d['firstC'] or '-'} | "
                     f"{d['firstBrokenToward'] or '-'} | {t['v3']['exit']} {t['v3']['reason']} | {f(t['v3']['netPnl'])} | "
                     f"{sig('A')} | {sig('B')} | {sig('C')} | "
                     f"{'-' if g is None else f(g['estPnl'] - t['v3']['netPnl'])} | "
                     f"{'-' if g is None else g['pathDirection']} | {why} |")
        L.append("")

    L += ["## 8. Why C gave no exit before each v3 stop (all stops, each cell)", ""]
    for c in CELLS:
        stops = [t for t in score["trades"][c] if t["v3"]["reason"] == "STOP_LOSS"]
        miss = [t for t in stops if not t["signals"]["C"]]
        cnt = Counter()
        for t in miss:
            for r in stop_reasons(t, fast[c].get(key(t))):
                cnt[r.split(" (")[0] if r.startswith("both") else r] += 1
        L.append(f"- {c}: {len(stops)} stops, C before the stop on {len(stops) - len(miss)}; reasons on the other "
                 f"{len(miss)} (a trade can have several): {dict(cnt.most_common())}.")

    L += ["", "## 9. Each scheme's own worst trades (combined period)", ""]
    for c in CELLS:
        L += [f"### {c}", "", "| scheme | worst 5 (date entry: net, changed from v3?) | worst-5 sum | worst-10 sum |",
              "|---|---|---|---|"]
        for s in ("v3", "A", "B", "C"):
            rows = sorted(score["trades"][c], key=lambda t: t["v3"]["netPnl"] if s == "v3" else cf_net(t, s))
            val = (lambda t: t["v3"]["netPnl"]) if s == "v3" else (lambda t: cf_net(t, s))
            top = ", ".join(f"{t['date']} {t['entryTime'][:5]}: {f(val(t))}"
                            + ("" if s == "v3" else (" (early)" if t["signals"][s] else " (v3)")) for t in rows[:5])
            L.append(f"| {s} | {top} | {f(sum(val(t) for t in rows[:5]))} | {f(sum(val(t) for t in rows[:10]))} |")
        L.append("")

    L += ["## 10. BROKEN-TOWARD timing (base cell, descriptive)", ""]
    ts = score["trades"]["1-1"]
    bt = [t for t in ts if t["diagnostics"]["firstBrokenToward"]]

    def rel(t, k):
        b, o = minute(t["diagnostics"]["firstBrokenToward"]), t["diagnostics"][k]
        return "never" if o is None else "before" if b < minute(o) else "same" if b == minute(o) else "after"
    stops = [t for t in bt if t["v3"]["reason"] == "STOP_LOSS"]
    L += [f"- Trades with BROKEN-TOWARD on a held step: {len(bt)} (v3 {dict(Counter(t['v3']['reason'] for t in bt))}).",
          f"- vs first INVALIDATED: {dict(Counter(rel(t, 'firstThesisInvalidated') for t in bt))}.",
          f"- vs first worsening loss: {dict(Counter(rel(t, 'firstWorseningLoss') for t in bt))}.",
          f"- vs first C: {dict(Counter(rel(t, 'firstC') for t in bt))}.",
          f"- Stops among them: {len(stops)}; minutes from first BROKEN-TOWARD to the stop: "
          f"{sorted(minute(t['v3']['exit']) - minute(t['diagnostics']['firstBrokenToward']) for t in stops)}.",
          f"- Recovered (ended during the trade): "
          f"{sum(1 for t in bt if (t['diagnostics']['persistence'].get('firstBrokenToward') or {}).get('endedAt') is not None)}.",
          ""]
    Path(out_md).write_text("\n".join(L) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main(*sys.argv[1:4])
