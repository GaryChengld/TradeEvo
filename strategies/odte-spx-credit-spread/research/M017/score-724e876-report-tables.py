"""A031 report tables for M017, read only from the committed-to-be score file and the four pinned v3 runs.

No replay, no re-scoring: every number below is copied from score-724e876.json, except the actual strikes, which
are read from the run files (the trade's own record). The A/B consistency checks stop the script on any material
difference. Periods: development 2026-04-01..2026-08-31, reference from 2026-09-01 (M011 sec. 4).

Usage: python score-724e876-report-tables.py SCORE.json RUNS_DIR OUT.md
"""
import hashlib
import json
import sys
from pathlib import Path

SCORE_SHA = "df2a6303d70b7fdd7c3dcd38186c95d7e37dafed0adcb6e3a8170fd7eb191d89"
CELLS = ("1-1", "0.6-0.6", "0.6-1.0", "1.0-0.6")
HELD = "HELD_PAST_1500"
GROUPS = ("CLOSED_BEFORE_1500", "ENTRY_1500", "V3_EXIT_AT_1500", HELD)
TOL = 1e-9


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def period(date):
    return "reference" if date >= "2026-09-01" else "development"


def f(x, d=2):
    return "-" if x is None else f"{x:.{d}f}"


def pct(n, total):
    return "-" if not total else f"{100 * n / total:.1f}%"


def main(score_path, runs_dir, out_path):
    out_path = Path(out_path)
    if out_path.exists():
        raise SystemExit(f"{out_path} exists: create-only")
    if sha(score_path) != SCORE_SHA:
        raise SystemExit("the score file differs from the recorded scoring output: stops")
    score = json.loads(Path(score_path).read_text(encoding="utf-8"))
    rec = score["provenanceRecord"]
    runs = {}
    for c in CELLS:
        x = rec["inputs"]["runs"][c]
        p = Path(runs_dir) / f"{x['runId']}.json"
        if sha(p) != x["sha256"]:
            raise SystemExit(f"run {c} differs from the recorded sha: stops")
        runs[c] = {(t["date"], t["entryTime"]): t for t in json.loads(p.read_text(encoding="utf-8"))["details"]["trades"]}

    problems, notes = [], []
    meas = score["measures"]
    for c in CELLS:
        trades = score["trades"][c]
        if len(trades) != 111:
            problems.append(f"{c}: {len(trades)} trades")
        for t in trades:
            a, b = t["A"], t["B"]
            if (a is None) != (b is None):
                problems.append(f"{c} {t['date']}: A executed {a is not None}, B executed {b is not None}")
                continue
            if a is None:
                continue
            if a["exit"] != b["trigger"]:
                problems.append(f"{c} {t['date']}: exit time A {a['exit']} B {b['trigger']}")
            if a["netPnl"] != b["netPnl"]:
                problems.append(f"{c} {t['date']}: net P&L A {a['netPnl']} B {b['netPnl']}")
            # net = (entry fill - exit fill) * 100 - fees, same entry fill and fees: equal net <=> equal exit fill
            if abs(a["netPnl"] - t["state1500"]["estPnl"]) > TOL:
                problems.append(f"{c} {t['date']}: A net differs from the 15:00 estimated net (exit fill)")
            if t["group"] != HELD:
                problems.append(f"{c} {t['date']}: executed outside {HELD}")
        va, vb = meas["cells"][c]["variants"]["A"], meas["cells"][c]["variants"]["B"]
        for p in ("development", "reference", "combined"):
            for k in ("paired", "metrics", "benefitCost"):
                if va["periods"][p][k] != vb["periods"][p][k]:
                    problems.append(f"{c} {p}: {k} differs between A and B")
            ee_a, ee_b = va["periods"][p]["earlyExits"], vb["periods"][p]["earlyExits"]
            if ee_a != ee_b:
                problems.append(f"{c} {p}: early exits differ between A and B")
            ba = meas["cells"][c]["BminusA"][p]
            if ba["mean"] != 0.0 or ba["ci"] != [0.0, 0.0]:
                problems.append(f"{c} {p}: B - A {ba}")
            for name, pop in meas["cells"][c]["populations"].items():
                if pop[p]["A"] != pop[p]["B"]:
                    problems.append(f"{c} {p}: population {name} differs between A and B")
        if meas["meansByVariant"]["A"][c] != meas["meansByVariant"]["B"][c]:
            problems.append(f"{c}: D differs between A and B")
    if problems:
        raise SystemExit("A/B material difference: stops\n" + "\n".join(problems[:20]))
    notes.append("A and B: same executed trades, same exit times, identical net P&L per trade (so identical exit "
                 "fills: same entry fill, fees and fill model), A's net equals the 15:00 estimated net (A's exit fill "
                 "is the 15:00 estimated exit fill), identical metrics, paired daily differences, benefit/cost, early "
                 "exits and populations in every cell and period; B - A = 0 with interval [0, 0] everywhere.")

    L = ["# M017 scoring: report tables (A031)", "",
         f"Source: `score-724e876.json` sha256 `{SCORE_SHA}`; actual strikes from the four pinned run files. No "
         "replay and no re-scoring. Continuation value = v3 net - A net (positive: holding past 15:00 earned more "
         "than leaving at 15:00).", "", "## A/B consistency", "", f"PASSED. {notes[0]}", "",
         "## Groups (denominator: all 111 trades of the cell)", "",
         "| cell | " + " | ".join(GROUPS) + " | total |", "|---|---|---|---|---|---|"]
    for c in CELLS:
        cnt = {g: sum(1 for t in score["trades"][c] if t["group"] == g) for g in GROUPS}
        L.append(f"| {c} | " + " | ".join(f"{cnt[g]} ({pct(cnt[g], 111)})" for g in GROUPS) + f" | {sum(cnt.values())} |")
    L += ["", f"A and B statistics below use the cell's {HELD} trades as the conditional denominator.", "",
          "## Affected trades, one row per cell", "",
          "| date | period | cell | side | entry | entry fill | short / long | SPX 15:00 | VIX 15:00 | mark 15:00 | "
          "est. net 15:00 | P&L group | raw signed dist. | EMrem | D3 | remaining profit potential | v3 exit | "
          "v3 reason | v3 net | A net | B net | continuation |", "|" + "---|" * 22]
    held = []
    for c in CELLS:
        for t in score["trades"][c]:
            if t["group"] != HELD:
                continue
            rt = runs[c][(t["date"], t["entryTime"])]
            s = t["state1500"]
            held.append((c, t, rt))
            L.append(f"| {t['date']} | {period(t['date'])[:3]} | {c} | {t['side']} | {t['entryTime'][:5]} | "
                     f"{f(s['entryFill'], 4)} | {rt['shortStrike']:.0f} / {rt['longStrike']:.0f} | {f(s['spx'])} | "
                     f"{f(s['vix'])} | {f(s['mark'], 4)} | {f(s['estPnl'])} | {s['pnlGroup']} | {f(s['rawDistance'])} | "
                     f"{f(s['emRemaining'])} | {f(s['d3'], 3)} | {f(s['remainingProfitPotential'])} | "
                     f"{t['v3']['exit']} | {t['v3']['reason']} | {f(t['v3']['netPnl'])} | {f(t['A']['netPnl'])} | "
                     f"{f(t['B']['netPnl'])} | {f(t['continuation']['value'])} |")
    L += ["", "## Realized late-session risk proxy (original v3 path only, 15:00 to v3's exit)", "",
          "| date | cell | minutes held after 15:00 | steps | max adverse mark (USD) | max favorable mark (USD) | "
          "max single-step adverse (USD) | max adverse SPX move (pts) | touched short strike | unvalued minutes | "
          "continuation |", "|" + "---|" * 11]
    for c, t, rt in held:
        k = t["risk"]
        hh, mm = map(int, t["v3"]["exit"].split(":"))
        L.append(f"| {t['date']} | {c} | {hh * 60 + mm - 900} | {k['steps']} | {f(k['maxAdverseMarkUsd'])} | "
                 f"{f(k['maxFavorableMarkUsd'])} | {f(k['maxStepAdverseUsd'])} | {f(k['maxAdverseMovePts'])} | "
                 f"{k['touchedShortStrike']} | {k['unvaluedMinutesBeforeAnchor']} | {f(t['continuation']['value'])} |")
    L += ["", "## Continuation value per cell: gains and losses of holding past 15:00", "",
          f"| cell | {HELD} | holding gained (count, USD) | holding lost (count, USD) | net continuation | "
          "v3 losers among them | profit at 15:00: remaining potential / realized continuation | loss at 15:00: "
          "est. loss / recovered | breakeven band at 15:00 |", "|" + "---|" * 9]
    for c in CELLS:
        rows = [t for cc, t, _ in held if cc == c]
        g = [t["continuation"]["value"] for t in rows if t["continuation"]["value"] > 0]
        lo = [t["continuation"]["value"] for t in rows if t["continuation"]["value"] < 0]
        prof = [t for t in rows if t["state1500"]["pnlGroup"] == "PROFIT"]
        loss = [t for t in rows if t["state1500"]["pnlGroup"] == "LOSS"]
        be = [t for t in rows if t["state1500"]["pnlGroup"] == "BREAKEVEN"]

        def pr(ts):
            return "; ".join(f"{t['date']}: {f(t['state1500']['remainingProfitPotential'])} / "
                             f"{f(t['continuation']['value'])}" for t in ts) or "-"

        def ls(ts):
            return "; ".join(f"{t['date']}: {f(t['state1500']['estPnl'])} / {f(t['continuation']['value'])}"
                             for t in ts) or "-"
        L.append(f"| {c} | {len(rows)} | {len(g)}, {f(sum(g))} | {len(lo)}, {f(sum(lo))} | "
                 f"{f(sum(t['continuation']['value'] for t in rows))} | "
                 f"{sum(1 for t in rows if t['v3']['netPnl'] <= 0)} | {pr(prof)} | {ls(loss)} | "
                 f"{'; '.join(t['date'] + ': est. ' + f(t['state1500']['estPnl']) + ', cont. ' + f(t['continuation']['value']) for t in be) or '-'} |")
    L += ["", "## Distinct original trades (one market observation each, whatever the number of cells)", "",
          "| date | side | entry | cells held past 15:00 |", "|---|---|---|---|"]
    distinct = {}
    for c, t, _ in held:
        distinct.setdefault((t["date"], t["side"], t["entryTime"]), []).append(c)
    for (d, sd, e), cs in sorted(distinct.items()):
        L.append(f"| {d} | {sd} | {e[:5]} | {', '.join(cs)} |")
    L += ["", f"{len(distinct)} distinct trades.", "", "## Classification inputs (mean paired daily difference, USD per "
          "valid day; 95 % interval descriptive only)", "", "| cell | period | days | D (A = B) - v3 | interval |",
          "|---|---|---|---|---|"]
    for c in CELLS:
        for p in ("development", "reference", "combined"):
            pr_ = meas["cells"][c]["variants"]["A"]["periods"][p]["paired"]
            L.append(f"| {c} | {p} | {pr_['days']} | {f(pr_['mean'])} | {f(pr_['ci'][0])} .. {f(pr_['ci'][1])} |")
    L += ["", f"Classification: A {meas['classification']['A']}; B {meas['classification']['B']}; B vs A "
          f"{meas['dynamicValue']} (B - A combined {meas['BminusACombined']})."]
    out_path.write_bytes(("\n".join(L) + "\n").encode("utf-8"))
    print(f"wrote {out_path} sha256 {sha(out_path)}")


if __name__ == "__main__":
    main(*sys.argv[1:4])
