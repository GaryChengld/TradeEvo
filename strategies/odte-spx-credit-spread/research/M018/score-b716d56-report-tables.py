"""A032 report tables for M018, read only from the completed score and coverage records.

No replay, no re-scoring, no signal, price or classification is recomputed: every number below is copied from
score-b716d56.json, except the actual strikes and the identity check, which come from the approved coverage record
coverage-b716d56.json (same identities, recorded before any outcome was read). No run file is read.

Order of checks (the lesson of the M017 report tables): the SHA-256 pins, then the structure, then the identity of
every REMOVED trade against the coverage record and across the four cells, then the grouping (counts, period split,
net sum), then the cell-independent entry facts across the cells. Only after all of them pass is any group-specific
field read for display. Every failure is a controlled stop with no output. A missing or unverified value is shown as
NOT AVAILABLE. Periods: development 2026-04-01..2026-08-31, reference from 2026-09-01 (M011 sec. 4).

Usage: python -B score-b716d56-report-tables.py SCORE.json COVERAGE.json OUT.md   (OUT.md is create-only)
"""
import hashlib
import json
import math
import sys
from pathlib import Path

SCORE_SHA = "922886c9f8ddad069066215db1b1c0be199f5453a0ae5a205c4a6dae59f90186"
COVERAGE_SHA = "17706267857822c40455e42947986d0500d05241d235801d3901405ae9f8af73"
CELLS = ("1-1", "0.6-0.6", "0.6-1.0", "1.0-0.6")
BASE = "1-1"
PERIODS = ("development", "reference", "combined")
FORMAL = ("R2", "R3", "R4", "R5", "R6")
LABELS = ("MIXED", "NO ADVANTAGE")          # ADVANTAGE is unreachable (reference has no REMOVED trade)
IDENTITY = ("date", "side", "entryTime")
STRIKES = ("shortStrike", "longStrike")
# entry facts of the same market trade: they cannot differ between pricing cells
ENTRY_FACTS = ("minutesToExpiration", "minutesToExitBy", "rawSignedDistancePts", "entryEmPts", "remainingEmPts",
               "distanceToEntryEm", "distanceToRemainingEm", "emAgree")
NA = "NOT AVAILABLE"
TOL = 1e-9


class Stop(Exception):
    pass


def stop(msg):
    raise Stop(msg)


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def period(date):
    return "reference" if date >= "2026-09-01" else "development"


def finite(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def get(d, *keys):
    """Nested read that never raises: None when a level is missing or is not a dict."""
    for k in keys:
        if not isinstance(d, dict) or k not in d:
            return None
        d = d[k]
    return d


def num(x, d=2):
    return f"{x:.{d}f}" if finite(x) else NA


def pct(x, d=1):
    return f"{100 * x:.{d}f} %" if finite(x) else NA


def flag(x):
    return NA if not isinstance(x, bool) else ("yes" if x else "no")


def need_dict(x, what):
    if not isinstance(x, dict):
        stop(f"{what} is missing or not an object: stops")
    return x


def need_list(x, what):
    if not isinstance(x, list):
        stop(f"{what} is missing or not a list: stops")
    return x


def check(score, coverage):
    """Every check before any display. Returns the verified per-cell REMOVED records and the coverage identities."""
    need_dict(score, "the score record")
    need_dict(coverage, "the coverage record")
    if get(score, "provenanceRecord", "coverage", "sha256") != COVERAGE_SHA:
        stop("the score record does not name the approved coverage record: stops")
    if get(score, "code") != get(coverage, "code") or get(score, "code") is None:
        stop("the score and coverage records were made by different code: stops")
    if get(score, "provenanceRecord", "commit") != get(coverage, "provenanceRecord", "commit"):
        stop("the score and coverage records were made at different commits: stops")
    for k in ("inputs", "validDays", "design"):
        if get(score, "provenanceRecord", k) != get(coverage, "provenanceRecord", k):
            stop(f"the score and coverage records differ in {k}: stops")
    if get(coverage, "coverage", "status") != "COMPLETE":
        stop("the coverage record is not COMPLETE: stops")
    if get(score, "classification") not in LABELS:
        stop(f"classification {get(score, 'classification')!r} is not one of {LABELS}: stops")
    if get(score, "r7Role") != "descriptive":
        stop("R7 is not descriptive in the score record: stops")
    crit = need_dict(get(score, "criteria"), "criteria")
    for k in FORMAL:
        if not isinstance(get(crit, k, "pass"), bool):
            stop(f"criterion {k} has no pass value: stops")
    if "pass" in need_dict(crit.get("R7"), "R7"):
        stop("R7 carries a pass value: stops")

    cov_ids = None
    removed = {}
    for c in CELLS:
        ids = need_list(get(coverage, "coverage", "cells", c, "removedIdentities"), f"coverage cell {c} identities")
        for x in ids:
            need_dict(x, f"coverage cell {c} identity")
            if any(k not in x for k in IDENTITY + STRIKES):
                stop(f"coverage cell {c}: an identity lacks a field: stops")
        if cov_ids is None:
            cov_ids = ids
        elif ids != cov_ids:
            stop(f"coverage cell {c}: identities differ from the base cell: stops")
        recs = need_list(get(score, "cells", c, "removedTrades"), f"score cell {c} removedTrades")
        for r in recs:
            need_dict(r, f"score cell {c} REMOVED record")
            if any(k not in r for k in IDENTITY + ("netPnl",)):
                stop(f"score cell {c}: a REMOVED record lacks an identity field or net P&L: stops")
        # identity first: same trades, same order, as the approved coverage record
        if [tuple(r[k] for k in IDENTITY) for r in recs] != [tuple(x[k] for k in IDENTITY) for x in ids]:
            stop(f"score cell {c}: REMOVED identities differ from the coverage record: stops")
        # then the grouping: counts per period, the REMOVED group size and the net sum
        for p in PERIODS:
            members = [r for r in recs if p == "combined" or period(r["date"]) == p]
            blk = need_dict(get(score, "cells", c, "periods", p), f"score cell {c} period {p}")
            if get(blk, "removed", "count") != len(members) or get(blk, "groups", "REMOVED", "count") != len(members):
                stop(f"score cell {c} {p}: the REMOVED count differs from the identities: stops")
            if not all(finite(r["netPnl"]) for r in members):
                stop(f"score cell {c} {p}: a REMOVED net P&L is not a finite number: stops")
            net = get(blk, "removed", "net")
            if not finite(net) or abs(net - math.fsum(r["netPnl"] for r in members)) > TOL:
                stop(f"score cell {c} {p}: the REMOVED net differs from the sum of its trades: stops")
            for side in ("v3", "candidate"):
                if not finite(get(blk, side, "netPnl")):
                    stop(f"score cell {c} {p}: {side} net P&L missing: stops")
            if abs(get(blk, "v3", "netPnl") - get(blk, "candidate", "netPnl") - net) > 1e-6:
                stop(f"score cell {c} {p}: v3 net - candidate net != REMOVED net: stops")
        removed[c] = recs
    for i, x in enumerate(cov_ids):          # entry facts of the same market trade agree across the cells
        for k in ENTRY_FACTS:
            vals = [removed[c][i].get(k) for c in CELLS]
            if any(v != vals[0] for v in vals):
                stop(f"{x['date']}: entry fact {k} differs between the pricing cells: stops")
    return removed, cov_ids


def render(score, removed, ids):
    cl = score["classification"]
    crit = score["criteria"]
    cells = score["cells"]
    L = ["# M018 scoring: report tables (A032)", "",
         f"Source: `score-b716d56.json` sha256 `{SCORE_SHA}`; strikes and identities from `coverage-b716d56.json` "
         f"sha256 `{COVERAGE_SHA}`. No run file read, no replay, no re-scoring. Every check (pins, structure, "
         "identity against the coverage record and across the four cells, grouping, entry facts) passed before any "
         "value was read for display. The four pricing cells re-price the same two market trades: they are not four "
         "independent samples.", "",
         f"**Formal classification: {cl}** (R7 descriptive). Main limitation: INSUFFICIENT REACH.", "",
         "| criterion | pass | detail |", "|---|---|---|"]
    r2 = crit["R2"]
    L.append(f"| R2 base REMOVED net < 0 in every period | {crit['R2']['pass']} | development {r2.get('development')}, "
             f"reference {r2.get('reference')}, combined {r2.get('combined')} |")
    L.append(f"| R3 >= 3 of 4 cells, base included | {crit['R3']['pass']} | improved: {crit['R3'].get('cellsImproved')} |")
    L.append(f"| R4 net without the largest loss < 0 | {crit['R4']['pass']} | "
             f"{num(crit['R4'].get('netWithoutLargestLoss'))} |")
    r5 = crit["R5"]
    L.append(f"| R5 candidate max DD <= v3 max DD | {crit['R5']['pass']} | " + "; ".join(
        f"{p} {num(get(r5, p, 'candidate'))} vs {num(get(r5, p, 'v3'))}" for p in PERIODS) + " |")
    r6 = crit["R6"]
    L.append(f"| R6 >= 89 of 111 retained | {crit['R6']['pass']} | {r6.get('retained')} of {r6.get('total')} |")
    L.append("| R7 path risk | descriptive, not classified | see below |")

    L += ["", "## The REMOVED trades: entry facts (identical in all four cells, checked)", "",
          "| date | period | side | entry | short / long | min. to 16:00 | min. to 15:45 | raw signed dist. (pts) | "
          "entryEmPts (remaining EM to 16:00) | dist. / entry EM | M017 EMrem | dist. / EMrem | EM agree |",
          "|" + "---|" * 13]
    for i, x in enumerate(ids):
        r = removed[BASE][i]
        L.append(f"| {x['date']} | {period(x['date'])} | {x['side']} | {x['entryTime'][:5]} | {x['shortStrike']} / "
                 f"{x['longStrike']} | {r.get('minutesToExpiration', NA)} | {r.get('minutesToExitBy', NA)} | "
                 f"{num(r.get('rawSignedDistancePts'))} | {num(r.get('entryEmPts'))} | "
                 f"{num(r.get('distanceToEntryEm'), 3)} | {num(r.get('remainingEmPts'))} | "
                 f"{num(r.get('distanceToRemainingEm'), 3)} | {flag(r.get('emAgree'))} |")
    L += ["", "entryEmPts and M017's EMrem are the same quantity (remaining expected move from the entry to the 16:00 "
          "close, from the entry SPX and VIX); where they agree they are one measure, not two independent risk "
          "indicators.", "",
          "## Credit and cost, per trade and cell", "",
          "Gross credit = the cell's entry fill + entry slippage (checked against min(width, a x model price)); net "
          "entry credit = the cell's entry fill. Round-trip cost = the uniform assumed burden from the configuration "
          f"({score.get('costBasis')}); it is never deducted from the recorded net P&L again.", "",
          "| date | cell | credit verified | gross credit (USD) | net entry credit (USD) | gross / width | net / width "
          "| round-trip cost (USD) | cost / gross | cost / net | record belowMinCredit |", "|" + "---|" * 11]
    for i, x in enumerate(ids):
        for c in CELLS:
            r = removed[c][i]
            ok = r.get("creditVerified") is True
            v = (lambda k, d=2: num(r.get(k), d) if ok else NA)
            w = (lambda k: pct(r.get(k)) if ok else NA)
            L.append(f"| {x['date']} | {c} | {flag(r.get('creditVerified'))} | {v('grossCreditUsd')} | "
                     f"{v('netCreditUsd')} | {w('grossCreditToWidth')} | {w('netCreditToWidth')} | "
                     f"{num(r.get('roundTripCostUsd'))} | {w('costToGrossCredit')} | {w('costToNetCredit')} | "
                     f"{flag(r.get('belowMinCredit'))} |")
    L += ["", "## Actual holding period (A), per trade and cell", "",
          "Between the entry and the trade's actual exit. touched = the engine's `breached` field. The minimum "
          "distance is a record-derived proxy (raw distance - max move toward the short strike); it does not replace "
          "`breached`.", "",
          "| date | cell | exit reason | hold (min) | net P&L (USD) | MAE (USD) | MFE (USD) | max move toward short "
          "(pts) | (x entry EM) | proxy min. distance (pts) | touched short strike | proxy agrees with touched |",
          "|" + "---|" * 12]
    for i, x in enumerate(ids):
        for c in CELLS:
            r = removed[c][i]
            L.append(f"| {x['date']} | {c} | {r.get('exitReason') or NA} | {r.get('holdMinutes', NA)} | "
                     f"{num(r.get('netPnl'))} | {num(r.get('maeUsd'))} | {num(r.get('mfeUsd'))} | "
                     f"{num(r.get('maxMoveTowardShortPts'))} | {num(r.get('maxMoveTowardShortEm'), 3)} | "
                     f"{num(r.get('recordMinShortStrikeDistancePts'))} | {flag(r.get('touchedShortStrike'))} | "
                     f"{flag(r.get('recordMinDistanceAgreesWithTouch'))} |")
    L += ["", "## Fixed horizon market path (B), per trade", "",
          "The record's distance to the short strike 60 minutes after the entry, in entry EM; this market path may "
          "lie after the trade's exit and is not the trade's holding risk. Near = at most 0.5 EM (A021 C8 distance, "
          "descriptive).", "", "| date | cell | distance at +60 min (x EM) | near strike at +60 min |", "|---|---|---|---|"]
    for i, x in enumerate(ids):
        for c in CELLS:
            r = removed[c][i]
            L.append(f"| {x['date']} | {c} | {num(r.get('distanceAt60mEm'), 3)} | {flag(r.get('nearStrikeAt60m'))} |")

    L += ["", "## Economic effect per cell and period", "",
          "Candidate = v3 without the REMOVED trades (Remove-only). Difference = candidate - v3 = - REMOVED net. "
          "Interval: the scoring's descriptive bootstrap of the mean paired daily difference over all valid days.", "",
          "| cell | period | days | v3 trades | cand. trades | v3 net | cand. net | difference | REMOVED (W/L) | "
          "REMOVED net | mean daily diff. | interval | v3 PF | cand. PF | v3 max DD | cand. max DD | DD change |",
          "|" + "---|" * 17]
    for c in CELLS:
        for p in PERIODS:
            b = cells[c]["periods"][p]
            ci = get(b, "paired", "ci")
            dd_v3, dd_c = get(b, "v3", "maxDrawdown"), get(b, "candidate", "maxDrawdown")
            ddc = dd_c - dd_v3 if finite(dd_v3) and finite(dd_c) else None
            L.append(f"| {c} | {p} | {get(b, 'paired', 'days')} | {get(b, 'v3', 'trades')} | "
                     f"{get(b, 'candidate', 'trades')} | {num(b['v3']['netPnl'])} | {num(b['candidate']['netPnl'])} | "
                     f"{num(b['candidate']['netPnl'] - b['v3']['netPnl'])} | {b['removed']['count']} "
                     f"({get(b, 'removed', 'winners')}/{get(b, 'removed', 'losers')}) | {num(b['removed']['net'])} | "
                     f"{num(get(b, 'paired', 'mean'))} | "
                     f"{NA if not isinstance(ci, list) or len(ci) != 2 else num(ci[0]) + ' .. ' + num(ci[1])} | "
                     f"{num(get(b, 'v3', 'profitFactor'))} | {num(get(b, 'candidate', 'profitFactor'))} | "
                     f"{num(dd_v3)} | {num(dd_c)} | {num(ddc)} |")
    L += ["", "## Concentration and single-trade contribution (combined)", "",
          "| cell | REMOVED net | largest loss | largest win | net without largest loss (R4 in the base cell) | "
          "net without largest win | top-1 share of absolute contribution |", "|" + "---|" * 7]
    for c in CELLS:
        k = cells[c]["periods"]["combined"].get("concentration") or {}
        lo, wi = k.get("largestLoss") or {}, k.get("largestWin") or {}
        L.append(f"| {c} | {num(k.get('net'))} | {lo.get('date', NA)} {num(lo.get('netPnl'))} | "
                 f"{wi.get('date', NA)} {num(wi.get('netPnl'))} | {num(k.get('netWithoutLargestLoss'))} | "
                 f"{num(k.get('netWithoutLargestWin'))} | {pct(k.get('top1AbsShare'))} |")
    L += ["", "## R7 path risk (descriptive, base cell, combined)", "",
          "Rates with their actual denominators; UNKNOWN is never counted as no risk. Fisher's exact test with 2 "
          "REMOVED trades has almost no power and is a description, not evidence.", "",
          "| block | measure | REMOVED hits / known (unknown) | RETAINED hits / known (unknown) | Fisher p |",
          "|---|---|---|---|---|"]
    pr = crit["R7"].get("pathRisk") or {}
    for block, ms in pr.items():
        for name, m in ms.items():
            a, b = m.get("removed") or {}, m.get("retained") or {}
            L.append(f"| {block} | {name} | {a.get('hits')} / {a.get('known')} ({a.get('unknown')}) | {b.get('hits')} / "
                     f"{b.get('known')} ({b.get('unknown')}) | {num(m.get('fisherP'), 3)} |")
    L += ["", "## RETAINED against REMOVED at entry (base cell, combined, descriptive)", "",
          "| measure | RETAINED median (min .. max, valid / unknown) | REMOVED values |", "|---|---|---|"]
    g = cells[BASE]["periods"]["combined"]["groups"]
    for sec, k, d in (("creditAndCost", "grossCreditUsd", 2), ("creditAndCost", "netCreditUsd", 2),
                      ("creditAndCost", "grossCreditToWidth", 4), ("creditAndCost", "costToGrossCredit", 4),
                      ("creditAndCost", "costToNetCredit", 4), ("timeAndDistanceAtEntry", "minutesToExpiration", 0),
                      ("timeAndDistanceAtEntry", "rawSignedDistancePts", 2),
                      ("timeAndDistanceAtEntry", "entryEmPts", 2), ("timeAndDistanceAtEntry", "distanceToEntryEm", 3)):
        s = get(g, "RETAINED", sec, k) or {}
        vals = [r.get(k) for r in removed[BASE]]
        L.append(f"| {k} | {num(s.get('median'), d)} ({num(s.get('min'), d)} .. {num(s.get('max'), d)}, "
                 f"{s.get('valid')} / {s.get('unknown')}) | {', '.join(num(v, d) for v in vals)} |")
    bm = get(g, "RETAINED", "creditAndCost", "belowMinCredit") or {}
    L.append(f"| record belowMinCredit (true / false / unknown) | {bm.get('true')} / {bm.get('false')} / "
             f"{bm.get('unknown')} | {', '.join(flag(r.get('belowMinCredit')) for r in removed[BASE])} |")
    L += ["", f"Flags from the scoring: {score.get('flags')}", ""]
    return "\n".join(L) + "\n"


def main(score_path, coverage_path, out_path):
    out_path = Path(out_path)
    if out_path.exists():
        raise SystemExit(f"{out_path} exists: create-only")
    try:
        if sha(score_path) != SCORE_SHA:
            stop("the score file differs from the recorded scoring output: stops")
        if sha(coverage_path) != COVERAGE_SHA:
            stop("the coverage file differs from the approved coverage record: stops")
        score = json.loads(Path(score_path).read_text(encoding="utf-8"))
        coverage = json.loads(Path(coverage_path).read_text(encoding="utf-8"))
        removed, ids = check(score, coverage)
        text = render(score, removed, ids)
    except Stop as e:
        raise SystemExit(str(e))
    with open(out_path, "x", encoding="utf-8", newline="\n") as f:
        f.write(text)
    print(f"wrote {out_path} sha256 {sha(out_path)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:4]))
