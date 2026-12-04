"""M014 / E021 Phase 3: the one scoring of the opening-range midpoint guard (design section 6) and the fixed group
analysis (design section 10). Runs only after the identity gate (scripts/e021-identity.py) has passed on the same
eight run files; it refuses otherwise.

python scripts/e021-score.py --coverage COVERAGE.json --identity IDENTITY.json \
    --run v3:1-1=RUN.json ... --run v21:1.0-0.6=RUN.json --out PREFIX

Section 6 as registered, with its operational definitions (they decide nothing the design left open beyond naming the
quantity; all are listed in the Pre-run Review):
  2  simulated P&L of the 24 blocked trades (v3's own trades in the v3 runs):
     2a base cell 1-1: blocked net < 0 in development and in reference;
     2b blocked net (both periods) < 0 in at least 3 of the 4 cells;
     2c leave-one-out, base cell: 2a still holds after dropping the blocked trade with the largest loss.
  3  path risk, base cell, blocked (24) against retained covered trades (87): short-strike touch rate (`breached`),
     stop rate (exitReason STOP_LOSS), MAE toward the short strike in emDay (maxMoveTowardShortEm * entryEmPts /
     entryFacts.emDay); Fisher p for the two rates (descriptive); "not worse for the blocked trades" = the blocked
     trades' touch rate, stop rate and median MAE are each at least the retained trades'.
     Also by range type (descriptive).
  4  portfolio, as A020: net, profit factor, expectancy, win rate, average win and loss, max drawdown (recomputed in
     time order for each trade series), worst trade, worst five (sum), trade frequency (trades per valid day); paired
     daily difference over valid days (a day without a trade is 0), 5-day circular block bootstrap (M007's scheme,
     B 20000, seed 20261203), descriptive. Each period and each cell.
  Classification: GO (screen pass for forward validation) if the identity gate passed, 2a, 2b, 2c and 3 hold, and the
  result is not carried by one range type (base cell, both FULL and SHORT blocked nets < 0 over both periods, where
  that type has blocked trades). NO-GO if the blocked net is > 0 in the base cell and in at least 3 of the 4 cells
  (the guard consistently removes profitable trades). Otherwise NO ADVANTAGE.
Section 10, descriptive only: Group A (9, against VWAP) and Group B (15, with VWAP); comparisons A = v3, B = v3
without Group A, C = E021 (v3 without all 24, which equals the v21 run); differences B - A, C - B, C - A.
"""
import argparse
import hashlib
import json
import math
import statistics
import sys
from collections import Counter
from pathlib import Path

import numpy as np

COVERAGE_SHA = "3fca262bf4883a9164064262a820056712cdbf91d654a6d7ca2b6434b447340d"
CELLS = ("1-1", "0.6-0.6", "0.6-1.0", "1.0-0.6")
BASE = "1-1"
PERIODS = {"development": ("2026-04-01", "2026-08-31"), "reference": ("2026-09-01", "2026-11-24")}
PERIOD_NAMES = ("development", "reference", "combined")
TYPES = ("FULL", "SHORT")
STOP = "STOP_LOSS"
BOOT_B, BOOT_BLOCK, BOOT_SEED = 20000, 5, 20261203
GROUP_A = (("2026-04-15", "10:00:00", "CALL"), ("2026-05-11", "10:00:00", "CALL"), ("2026-05-13", "10:05:00", "CALL"),
           ("2026-05-18", "12:25:00", "PUT"), ("2026-06-09", "11:15:00", "PUT"), ("2026-08-04", "14:10:00", "CALL"),
           ("2026-08-13", "10:45:00", "CALL"), ("2026-11-23", "11:05:00", "CALL"), ("2026-11-24", "10:45:00", "PUT"))
GROUP_B = (("2026-04-20", "10:20:00", "CALL"), ("2026-05-06", "12:55:00", "CALL"), ("2026-05-26", "11:05:00", "CALL"),
           ("2026-05-27", "12:40:00", "PUT"), ("2026-06-16", "10:05:00", "CALL"), ("2026-07-15", "10:00:00", "CALL"),
           ("2026-07-16", "10:00:00", "PUT"), ("2026-07-23", "12:30:00", "PUT"), ("2026-07-29", "13:05:00", "PUT"),
           ("2026-08-05", "10:05:00", "CALL"), ("2026-08-31", "10:00:00", "CALL"), ("2026-09-03", "10:00:00", "CALL"),
           ("2026-10-01", "12:30:00", "PUT"), ("2026-10-06", "10:25:00", "CALL"), ("2026-10-09", "10:00:00", "PUT"))


class ScoreError(Exception):
    pass


ADDED = ("or1000Type", "or1000Status", "or1000Reason", "or1000High", "or1000Low", "or1000Mid", "or1000Width",
         "spxVsOr1000Mid", "or1000Position", "or-mid-block-call", "or-mid-block-put")


def strip(value):
    """A copy without the keys E021 adds to v3's output, at any depth (as the identity gate)."""
    if isinstance(value, dict):
        return {k: strip(v) for k, v in value.items() if k not in ADDED}
    if isinstance(value, list):
        return [strip(v) for v in value]
    return value


def period_of(date):
    for p, (a, b) in PERIODS.items():
        if a <= date <= b:
            return p
    return None


def in_period(date, period):
    return period == "combined" or period_of(date) == period


def key(t):
    return (t["date"], t["entryTime"], t["side"])


# ---------------------------------------------------------------- inputs

def groups(coverage):
    """{key: (group, type)} for the 24 blocked entries; checked against the registered lists."""
    out = {}
    for e in coverage["entryRows"]:
        if e["blocked"]:
            g = "A" if e["vwapAgree"] is False else "B" if e["vwapAgree"] is True else None
            out[(e["date"], e["entryTime"], e["side"])] = (g, e["status"])
    a = sorted(k for k, v in out.items() if v[0] == "A")
    b = sorted(k for k, v in out.items() if v[0] == "B")
    if a != sorted(GROUP_A) or b != sorted(GROUP_B) or len(out) != 24:
        raise ScoreError("the coverage groups differ from the registered Group A / Group B lists")
    return out


def check_identity(identity, run_shas):
    if identity.get("pass") is not True:
        raise ScoreError("the identity gate did not pass: no scoring")
    recorded = {k: v["sha256"] for k, v in (identity.get("runs") or {}).items()}
    if recorded != run_shas:
        raise ScoreError("the run files differ from those the identity gate checked")


def valid_days(run):
    errors = {e.get("date") for e in (run["details"].get("dataErrors") or [])}
    return sorted(set(run.get("dataDates") or []) - errors)


# ---------------------------------------------------------------- measures

def total(xs):
    return math.fsum(xs)


def max_drawdown(trades):
    """Largest peak-to-trough fall of cumulative P&L, trades in time order, starting from 0."""
    peak = cum = worst = 0.0
    for t in sorted(trades, key=lambda x: (x["date"], x["entryTime"])):
        cum += t["netPnl"]
        peak = max(peak, cum)
        worst = max(worst, peak - cum)
    return worst


def portfolio(trades, n_days):
    if any(t.get("netPnl") is None for t in trades):
        return {"trades": len(trades), "unresolved": sum(t.get("netPnl") is None for t in trades)}
    pnl = [t["netPnl"] for t in trades]
    wins = [x for x in pnl if x > 0]
    losses = [x for x in pnl if x < 0]
    gross_loss = -total(losses)
    return {"trades": len(trades), "unresolved": 0, "netPnl": total(pnl),
            "profitFactor": total(wins) / gross_loss if gross_loss else None,
            "expectancy": total(pnl) / len(pnl) if pnl else None,
            "winRate": len(wins) / len(pnl) if pnl else None,
            "avgWin": total(wins) / len(wins) if wins else None,
            "avgLoss": total(losses) / len(losses) if losses else None,
            "maxDrawdown": max_drawdown(trades),
            "worstTrade": min(pnl) if pnl else None,
            "worstFive": total(sorted(pnl)[:5]) if pnl else None,
            "tradeFrequency": len(trades) / n_days if n_days else None}


def diff_metrics(x, y):
    """y - x for every numeric metric both have."""
    return {k: (None if x.get(k) is None or y.get(k) is None else y[k] - x[k])
            for k in x if k != "unresolved" and isinstance(x.get(k), (int, float))}


def day_pnl(trades, days):
    by = {}
    for t in trades:
        by[t["date"]] = by.get(t["date"], 0.0) + t["netPnl"]
    return [by.get(d, 0.0) for d in days]


def block_bootstrap_ci(xs, b=BOOT_B, block=BOOT_BLOCK, seed=BOOT_SEED):
    """Basic 95 % interval for the mean from the 5-day circular block bootstrap (M007's scheme, as M011)."""
    if not xs:
        return None
    d = np.asarray(xs, float)
    n = len(d)
    nb = -(-n // block)
    starts = np.random.default_rng(seed).integers(0, n, size=(b, nb))
    idx = ((starts[:, :, None] + np.arange(block)) % n).reshape(b, nb * block)[:, :n]
    means = d[idx].mean(axis=1)
    lo_q, hi_q = np.quantile(means, [0.025, 0.975])
    m = float(d.mean())
    return [2 * m - float(hi_q), 2 * m - float(lo_q)]


def paired(x_trades, y_trades, days):
    """Paired daily difference y - x over the valid days (no trade = 0)."""
    dx, dy = day_pnl(x_trades, days), day_pnl(y_trades, days)
    d = [b - a for a, b in zip(dx, dy)]
    return {"days": len(d), "changedDays": sum(1 for v in d if v != 0), "sum": total(d),
            "mean": total(d) / len(d) if d else None, "ci95": block_bootstrap_ci(d)}


def mae_em(t):
    em = (t.get("entryFacts") or {}).get("emDay")
    if t.get("maxMoveTowardShortEm") is None or not t.get("entryEmPts") or not em:
        return None
    return t["maxMoveTowardShortEm"] * t["entryEmPts"] / em


def fisher(a, b, c, d):
    """Two-sided Fisher exact p for [[a, b], [c, d]] (descriptive; as M012)."""
    n1, n2, k, n = a + b, c + d, a + c, a + b + c + d
    if n == 0:
        return None

    def p(x):
        return math.comb(n1, x) * math.comb(n2, k - x) / math.comb(n, k)

    observed = p(a)
    lo, hi = max(0, k - n2), min(k, n1)
    return min(1.0, math.fsum(p(x) for x in range(lo, hi + 1) if p(x) <= observed * (1 + 1e-9)))


def path(trades):
    maes = [m for m in (mae_em(t) for t in trades) if m is not None]
    n = len(trades)
    touch = sum(bool(t.get("breached")) for t in trades)
    stop = sum(t.get("exitReason") == STOP for t in trades)
    return {"n": n, "touch": touch, "touchRate": touch / n if n else None, "stop": stop,
            "stopRate": stop / n if n else None, "maeN": len(maes),
            "maeMedian": statistics.median(maes) if maes else None,
            "maeMean": total(maes) / len(maes) if maes else None}


def path_compare(blocked, retained):
    b, r = path(blocked), path(retained)
    return {"blocked": b, "retained": r,
            "fisherTouch": fisher(b["touch"], b["n"] - b["touch"], r["touch"], r["n"] - r["touch"]),
            "fisherStop": fisher(b["stop"], b["n"] - b["stop"], r["stop"], r["n"] - r["stop"])}


def group_report(trades):
    if any(t.get("netPnl") is None for t in trades):
        return {"n": len(trades), "unresolved": True}
    pnl = [t["netPnl"] for t in trades]
    wins = [x for x in pnl if x > 0]
    losses = [x for x in pnl if x < 0]
    net = total(pnl)
    return {"n": len(trades), "net": net, "contribution": -net, "wins": len(wins), "losses": len(losses),
            "avgWin": total(wins) / len(wins) if wins else None,
            "avgLoss": total(losses) / len(losses) if losses else None, **{k: v for k, v in path(trades).items()
                                                                           if k != "n"}}


# ---------------------------------------------------------------- criteria

def _net(trades):
    if any(t.get("netPnl") is None for t in trades):
        return None
    return total(t["netPnl"] for t in trades)


def _neg(x):
    return x is not None and x < 0


def criteria(blocked_by_cell, base_retained, typ):
    """blocked_by_cell: {cell: [v3 trades blocked]}; base_retained: retained covered v3 trades, base cell;
    typ: {key: FULL/SHORT}."""
    base = blocked_by_cell[BASE]
    per = {p: _net([t for t in base if period_of(t["date"]) == p]) for p in ("development", "reference")}
    c2a = all(_neg(v) for v in per.values())
    cells = {c: _net(ts) for c, ts in blocked_by_cell.items()}
    c2b = sum(_neg(v) for v in cells.values()) >= 3
    resolved = [t for t in base if t.get("netPnl") is not None]
    worst = min(resolved, key=lambda t: t["netPnl"]) if resolved else None
    loo_trades = [t for t in base if t is not worst] if worst is not None and worst["netPnl"] < 0 else list(base)
    loo = {p: _net([t for t in loo_trades if period_of(t["date"]) == p]) for p in ("development", "reference")}
    c2c = len(resolved) == len(base) and all(_neg(v) for v in loo.values())
    pc = path_compare(base, base_retained)
    b, r = pc["blocked"], pc["retained"]
    c3 = (b["n"] > 0 and r["n"] > 0 and b["maeMedian"] is not None and r["maeMedian"] is not None
          and b["touchRate"] >= r["touchRate"] and b["stopRate"] >= r["stopRate"] and b["maeMedian"] >= r["maeMedian"])
    by_type = {ty: _net([t for t in base if typ[key(t)] == ty]) for ty in TYPES}
    one_type = not all(_neg(v) for ty, v in by_type.items() if any(typ[key(t)] == ty for t in base))
    go = c2a and c2b and c2c and c3 and not one_type
    no_go = (cells[BASE] is not None and cells[BASE] > 0 and sum(v is not None and v > 0 for v in cells.values()) >= 3)
    return {"c2a": {"pass": c2a, "blockedNetBase": per},
            "c2b": {"pass": c2b, "blockedNetByCell": cells, "negativeCells": sum(_neg(v) for v in cells.values())},
            "c2c": {"pass": c2c, "dropped": None if worst is None else key(worst), "blockedNetBaseAfterDrop": loo},
            "c3": {"pass": c3, **pc},
            "rangeType": {"carriedByOneType": one_type, "blockedNetBaseByType": by_type},
            "classification": "GO" if go else "NO-GO" if no_go else "NO ADVANTAGE"}


# ---------------------------------------------------------------- scoring

def score(coverage, runs):
    """runs: {(label, cell): run}. The identity gate has already passed on these runs."""
    grp = groups(coverage)
    covered = {(e["date"], e["entryTime"], e["side"]): e["status"] for e in coverage["entryRows"]
               if e["status"] in TYPES}
    typ = covered
    days_all = valid_days(runs[("v3", BASE)])
    v3 = {c: runs[("v3", c)]["details"]["trades"] for c in CELLS}
    v21 = {c: runs[("v21", c)]["details"]["trades"] for c in CELLS}
    for c in CELLS:
        found = {key(t) for t in v3[c]} & set(grp)
        if found != set(grp):
            raise ScoreError(f"cell {c}: v3 lacks blocked trades {sorted(set(grp) - found)[:3]}")
        expect_c = sorted((t for t in v3[c] if key(t) not in grp), key=key)
        if [strip(t) for t in sorted(v21[c], key=key)] != expect_c:
            raise ScoreError(f"cell {c}: v21 differs from v3 without the 24 (identity)")
    blocked = {c: [t for t in v3[c] if key(t) in grp] for c in CELLS}
    retained_base = [t for t in v3[BASE] if key(t) not in grp and key(t) in covered]
    rep = {"criteria": criteria(blocked, retained_base, typ), "groups": {}, "comparison": {}, "pathByType": {}}
    sets = {"A": [k for k, v in grp.items() if v[0] == "A"], "B": [k for k, v in grp.items() if v[0] == "B"],
            "all": list(grp)}
    for g, keys in sets.items():
        ks = set(keys)
        rep["groups"][g] = {}
        for c in CELLS:
            ts = [t for t in v3[c] if key(t) in ks]
            rep["groups"][g][c] = {p: {ty: group_report([t for t in ts if in_period(t["date"], p)
                                                         and (ty == "all" or typ[key(t)] == ty)])
                                       for ty in ("all",) + TYPES} for p in PERIOD_NAMES}
        nets = [rep["groups"][g][c]["combined"]["all"].get("net") for c in CELLS]
        rep["groups"][g]["signs"] = ["-" if x is not None and x < 0 else "+" if x is not None and x > 0 else "0"
                                     for x in nets]
    group_a = set(sets["A"])
    for c in CELLS:
        rep["comparison"][c] = {}
        for p in PERIOD_NAMES:
            days = [d for d in days_all if in_period(d, p)]
            a = [t for t in v3[c] if in_period(t["date"], p)]
            b = [t for t in a if key(t) not in group_a]
            cc = [t for t in v21[c] if in_period(t["date"], p)]
            m = {"A": portfolio(a, len(days)), "B": portfolio(b, len(days)), "C": portfolio(cc, len(days))}
            rep["comparison"][c][p] = {
                "metrics": m, "validDays": len(days),
                "B-A": diff_metrics(m["A"], m["B"]), "C-B": diff_metrics(m["B"], m["C"]),
                "C-A": diff_metrics(m["A"], m["C"]),
                "pairedDaily": {"B-A": paired(a, b, days), "C-B": paired(b, cc, days), "C-A": paired(a, cc, days)}}
    for ty in TYPES:
        rep["pathByType"][ty] = path_compare([t for t in blocked[BASE] if typ[key(t)] == ty],
                                             [t for t in retained_base if typ[key(t)] == ty])
    return rep


# ---------------------------------------------------------------- output

def _f(x, nd=2):
    if x is None:
        return "—"
    if isinstance(x, float):
        return f"{x:.{nd}f}"
    return str(x)


def render(rep):
    cr = rep["criteria"]
    L = ["# E021 scoring (design §6) and group analysis (design §10)", "",
         f"**Classification: {cr['classification']}** (a screen result on opened data, not adoption).", "",
         "| criterion | pass | detail |", "|---|---|---|",
         f"| 2a base cell: blocked net < 0 in both periods | {cr['c2a']['pass']} | "
         f"{ {k: _f(v) for k, v in cr['c2a']['blockedNetBase'].items()} } |",
         f"| 2b blocked net < 0 in ≥ 3 of 4 cells | {cr['c2b']['pass']} | "
         f"{ {k: _f(v) for k, v in cr['c2b']['blockedNetByCell'].items()} } |",
         f"| 2c leave-one-out (largest loss dropped) | {cr['c2c']['pass']} | dropped {cr['c2c']['dropped']}; "
         f"{ {k: _f(v) for k, v in cr['c2c']['blockedNetBaseAfterDrop'].items()} } |",
         f"| 3 path risk not worse for the blocked trades | {cr['c3']['pass']} | blocked "
         f"{json.dumps(cr['c3']['blocked'], default=str)}; retained {json.dumps(cr['c3']['retained'], default=str)}; "
         f"Fisher touch {_f(cr['c3']['fisherTouch'], 3)}, stop {_f(cr['c3']['fisherStop'], 3)} |",
         f"| not carried by one range type | {not cr['rangeType']['carriedByOneType']} | "
         f"{ {k: _f(v) for k, v in cr['rangeType']['blockedNetBaseByType'].items()} } |", ""]
    L += ["## Groups (descriptive)", ""]
    for g in ("A", "B", "all"):
        L.append(f"- Group {g}: signs of the combined net by cell {dict(zip(CELLS, rep['groups'][g]['signs']))}")
        for c in CELLS:
            for p in PERIOD_NAMES:
                L.append(f"  - {c} {p}: {json.dumps(rep['groups'][g][c][p], default=str)}")
    L += ["", "## Comparison A = v3, B = v3 without Group A, C = E021 (descriptive)", ""]
    for c in CELLS:
        for p in PERIOD_NAMES:
            x = rep["comparison"][c][p]
            L.append(f"- {c} {p} (valid days {x['validDays']}):")
            for k in ("A", "B", "C"):
                L.append(f"  - {k}: {json.dumps(x['metrics'][k], default=str)}")
            for k in ("B-A", "C-B", "C-A"):
                L.append(f"  - {k}: {json.dumps(x[k], default=str)}; paired daily "
                         f"{json.dumps(x['pairedDaily'][k], default=str)}")
    L += ["", "## Path risk by range type, base cell (descriptive)", ""]
    for ty, v in rep["pathByType"].items():
        L.append(f"- {ty}: {json.dumps(v, default=str)}")
    return "\n".join(L) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--coverage", required=True)
    ap.add_argument("--identity", required=True)
    ap.add_argument("--run", action="append", default=[], help="LABEL:CELL=RUN.json")
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    out_json, out_md = Path(a.out + ".json"), Path(a.out + ".md")
    if out_json.exists() or out_md.exists():
        sys.exit("outputs exist; nothing is overwritten")
    cov_bytes = Path(a.coverage).read_bytes()
    if hashlib.sha256(cov_bytes).hexdigest() != COVERAGE_SHA:
        sys.exit("the coverage file is not the approved one")
    shas, runs = {}, {}
    for spec in a.run:
        k, path_ = spec.split("=", 1)
        data = Path(path_).read_bytes()
        shas[k] = hashlib.sha256(data).hexdigest()
        label, cell = k.split(":", 1)
        runs[(label, cell)] = data
    try:
        check_identity(json.loads(Path(a.identity).read_bytes().decode("utf-8")), shas)
        runs = {k: json.loads(v.decode("utf-8")) for k, v in runs.items()}   # P&L is read only after the gate
        rep = score(json.loads(cov_bytes.decode("utf-8")), runs)
    except ScoreError as e:
        sys.exit(f"STOP: {e}")
    rep["inputs"] = {"coverageSha256": COVERAGE_SHA, "identitySha256": hashlib.sha256(
        Path(a.identity).read_bytes()).hexdigest(), "runs": shas,
        "script": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    out_json.write_bytes(json.dumps(rep, indent=1, default=str).encode("utf-8"))
    out_md.write_bytes(render(rep).encode("utf-8"))
    print(rep["criteria"]["classification"])


if __name__ == "__main__":
    main()
