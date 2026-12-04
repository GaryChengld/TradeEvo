"""M014 / E021 Phase 1: outcome-free coverage count of the fixed opening range (ends with the 09:55 bar, known at 10:00).

Field names: or1000High, or1000Low, or1000Mid, or1000Width, or1000Type (FULL / SHORT), or1000Status, or1000Reason.
They are distinct from the engine's existing openingRange* facts (six bars from the first bar, unchanged).

Subcommands:
  extract  --base-run RUN.json --out EXTRACT.json
      per v3 entry: date, entryTime, side, spx, vwap, spxVsVwapPct, emDay at the entry step (trace facts);
      each day's 10:00 trace step (for emDay); the run's data-error dates. No P&L, exit, strike or later step.
  count    --raw-dir RAW --extracted EXTRACT.json --check CHECK.json --prefix OUT
      the coverage report (OUT.json / OUT.md, create-only), A1..A5, and the comparison with the independent count.

Reads only raw files dated 2026-04-01..2026-11-24, and in them only the bars up to 09:55. Numbers are exact (Decimal).
"""
import argparse
import hashlib
import json
import statistics
import subprocess
import sys
from collections import Counter
from decimal import Decimal
from pathlib import Path

FIRST_DATE, LAST_DATE = "2026-04-01", "2026-11-24"
PERIODS = {"development": ("2026-04-01", "2026-08-31"), "reference": ("2026-09-01", LAST_DATE)}
PERIOD_NAMES = ("development", "reference", "combined")
BASE_RUN = "20261204-011356-60461730"
EXPECTED_ENTRIES = {"development": 69, "reference": 42}
D013A_WITHOUT_0930, D013A_FILES = 77, 148
FULL_LABELS = ("09:30", "09:35", "09:40", "09:45", "09:50", "09:55")
SHORT_LABELS = FULL_LABELS[1:]
FIELDS = ("o", "h", "l", "c", "vwap")
TYPES = ("FULL", "SHORT")
POSITIONS = ("ABOVE", "UPPER", "MID", "LOWER", "BELOW")
A2_MIN_SHARE = Decimal("0.8")
A3_MIN_TOTAL, A3_MIN_PERIOD = 10, 4
A4_MIN_VWAP_AGREE = 5
A5_MAX_SHARE = Decimal("0.5")

READ_DATES = []
RAW_HASHES = {}


class ReadGuardError(Exception):
    pass


def period_of(date):
    for p, (a, b) in PERIODS.items():
        if a <= date <= b:
            return p
    return None


def _dec(x):
    return None if x is None else Decimal(str(x))


def load_raw(raw_dir, date):
    if not (FIRST_DATE <= date <= LAST_DATE):
        raise ReadGuardError(f"{date} is outside {FIRST_DATE}..{LAST_DATE}: not opened")
    data = Path(raw_dir, f"{date}.json").read_bytes()
    READ_DATES.append(date)
    RAW_HASHES[date] = hashlib.sha256(data).hexdigest()
    return json.loads(data.decode("utf-8"), parse_float=Decimal)


def raw_dates(raw_dir):
    out = []
    for p in sorted(Path(raw_dir).iterdir()):
        n = p.name
        if len(n) == 15 and n.endswith(".json") and FIRST_DATE <= n[:10] <= LAST_DATE:
            out.append(n[:10])
    return out


def _label(t):
    if not isinstance(t, str) or len(t) != 5 or t[2] != ":" or not (t[:2] + t[3:]).isdigit():
        return None
    h, m = int(t[:2]), int(t[3:])
    return t if h < 24 and m < 60 else None


def _number(v):
    """A JSON number as Decimal (NaN is not a number); None otherwise."""
    if isinstance(v, bool) or not isinstance(v, (int, float, Decimal)):
        return None
    v = Decimal(v)
    return None if v.is_nan() else v


def valid_bar(rec):
    """Kept by the engine (o, h, l, c, vwap all numbers) and DiagnosticFacts.validBar (h, l, c finite, > 0,
    h >= l, l <= c <= h)."""
    vals = {k: _number(rec.get(k)) for k in FIELDS}
    if any(v is None for v in vals.values()):
        return False
    h, l, c = vals["h"], vals["l"], vals["c"]
    return (h.is_finite() and l.is_finite() and c.is_finite() and h > 0 and l > 0 and c > 0 and h >= l
            and l <= c <= h)


def opening_range(content):
    """or1000 fields of one day from its raw content."""
    md = content.get("market_data") if isinstance(content, dict) else None
    spx = md.get("spx") if isinstance(md, dict) else None
    raw = spx.get("candles_5m") if isinstance(spx, dict) else None
    by_label = {}
    for rec in raw if isinstance(raw, list) else []:
        lab = _label(rec.get("t")) if isinstance(rec, dict) else None
        if lab is not None:
            by_label.setdefault(lab, []).append(rec)
    out = {"has0930": "09:30" in by_label, "or1000Type": None, "or1000Status": "UNKNOWN", "or1000Reason": None,
           "or1000High": None, "or1000Low": None, "or1000Mid": None, "or1000Width": None, "labels": []}
    if "09:30" in by_label:
        typ, labels = "FULL", FULL_LABELS
    elif "09:35" in by_label:
        typ, labels = "SHORT", SHORT_LABELS
    else:
        out["or1000Reason"] = "NO_OPENING_BAR"
        return out
    out["or1000Type"] = typ
    for lab in labels:
        recs = by_label.get(lab)
        if not recs:
            out["or1000Reason"] = "MISSING_BAR"
            return out
        if len(recs) > 1 or not valid_bar(recs[0]):
            out["or1000Reason"] = "INVALID_BAR"
            return out
    bars = [by_label[lab][0] for lab in labels]
    assert max(labels) <= "09:55"
    high, low = max(_number(b["h"]) for b in bars), min(_number(b["l"]) for b in bars)
    out.update(labels=list(labels), or1000High=high, or1000Low=low)
    if high == low:
        out["or1000Reason"] = "ZERO_WIDTH"
        return out
    out.update(or1000Status=typ, or1000Mid=(high + low) / 2, or1000Width=high - low)
    return out


def position(spx, day):
    hi, lo, mid = day["or1000High"], day["or1000Low"], day["or1000Mid"]
    if spx > hi:
        return "ABOVE"
    if spx > mid:
        return "UPPER"
    if spx == mid:
        return "MID"
    return "LOWER" if spx >= lo else "BELOW"


def vwap_agree(side, pct):
    if pct is None or pct == 0:
        return None
    return pct < 0 if side == "CALL" else pct > 0


def _sign(x):
    return (x > 0) - (x < 0)


def classify_entry(e, days, excluded):
    spx, pct = _dec(e.get("spx")), _dec(e.get("spxVsVwapPct"))
    row = {"date": e["date"], "entryTime": e["entryTime"], "side": e["side"], "status": "UNKNOWN", "reason": None,
           "position": None, "blocked": False, "vwapAgree": vwap_agree(e["side"], pct),
           "period": period_of(e["date"])}
    day = days.get(e["date"])
    if e["date"] in excluded:
        row["reason"] = "EXCLUDED_DAY"
    elif e["entryTime"] < "10:00:00":
        row["reason"] = "NOT_YET"
    elif day is None or day["or1000Status"] == "UNKNOWN":
        row["reason"] = "NO_OPENING_BAR" if day is None else day["or1000Reason"]
    elif spx is None:
        row["reason"] = "NO_SPX"
    else:
        row["status"] = day["or1000Status"]
        row["position"] = position(spx, day)
        mid = day["or1000Mid"]
        row["blocked"] = (e["side"] == "CALL" and spx > mid) or (e["side"] == "PUT" and spx < mid)
        vwap, em = _dec(e.get("vwap")), _dec(e.get("emDay"))
        row["orSide"] = _sign(spx - mid)
        row["vwapSide"] = None if pct is None else _sign(pct)
        if vwap is not None:
            row["midMinusVwap"] = mid - vwap
            row["midMinusVwapEm"] = (mid - vwap) / em if em else None
    if day is not None:
        row["type"] = day["or1000Type"]
    return row


# ---------------------------------------------------------------- extraction

def run_extract(base_run, out):
    if Path(out).exists():
        raise FileExistsError(out)
    data = Path(base_run).read_bytes()
    run = json.loads(data.decode("utf-8"), parse_float=Decimal)
    if run.get("runId") != BASE_RUN or run.get("status") != "COMPLETED":
        raise ValueError("not the completed A024 base run")
    det = run["details"]
    facts = {}
    for r in det["trace"]:
        key = (r["date"], r["time"])
        if key in facts:
            raise ValueError(f"duplicate trace step {key}")
        facts[key] = r.get("facts") or {}

    def four(f):
        return {k: (None if f.get(k) is None else str(f.get(k))) for k in ("spx", "vwap", "spxVsVwapPct", "emDay")}

    entries = []
    for t in det["trades"]:
        if t["date"] > LAST_DATE:
            raise ValueError("a trade after the seal")
        f = facts.get((t["date"], t["entryTime"]))
        if f is None:
            raise ValueError(f"no trace step at entry {t['date']} {t['entryTime']}")
        entries.append({"date": t["date"], "entryTime": t["entryTime"], "side": t["side"], **four(f)})
    counts = Counter(period_of(e["date"]) for e in entries)
    if dict(counts) != EXPECTED_ENTRIES:
        raise ValueError(f"entries by period {dict(counts)} differ from {EXPECTED_ENTRIES}")
    steps = [{"date": d, "time": tm, **four(f)} for (d, tm), f in sorted(facts.items())
             if tm == "10:00:00"]
    excluded = [{"date": e.get("date"), "reason": e.get("message") or e.get("error") or str(e)}
                for e in det.get("dataErrors") or []]
    ex = {"source": {"runId": run["runId"], "sha256": hashlib.sha256(data).hexdigest()},
          "excludedDates": excluded, "entries": entries, "steps": steps}
    Path(out).write_bytes(json.dumps(ex, indent=1).encode("utf-8"))
    return ex


# ---------------------------------------------------------------- report

def _q(xs):
    xs = sorted(xs)
    if not xs:
        return None
    n = len(xs)
    return {"n": n, "min": str(xs[0]), "q25": str(xs[(n - 1) // 4]), "median": str(xs[(n - 1) // 2]),
            "q75": str(xs[(3 * (n - 1)) // 4]), "max": str(xs[-1]),
            "mean": str(round(sum(xs) / n, 4))}


def _sel(rows, period):
    return [r for r in rows if period == "combined" or r["period"] == period]


def summarise(days, entries, steps, excluded, emday):
    rep = {"scope": {}, "days": {}, "entries": {}, "blocked": {}, "positions": {}, "vwap": {}, "width": {},
           "midVwap": {}}
    files = sorted(days)
    valid = [d for d in files if d not in excluded]
    rep["scope"] = {"files": len(files), "validDays": len(valid),
                    "excluded": [{"date": d, "reason": excluded[d]} for d in sorted(excluded)],
                    "filesWithout0930": sum(1 for d in files if not days[d]["has0930"]),
                    "filesWith0930": sum(1 for d in files if days[d]["has0930"])}
    for scope, dates in (("files (148, D013a scope)", files), ("valid days (146, v3 scope)", valid)):
        rep["days"][scope] = {}
        for p in PERIOD_NAMES:
            sel = [d for d in dates if p == "combined" or period_of(d) == p]
            c = Counter(days[d]["or1000Status"] if days[d]["or1000Status"] != "UNKNOWN"
                        else f"UNKNOWN ({days[d]['or1000Reason']}; type {days[d]['or1000Type']})" for d in sel)
            rep["days"][scope][p] = {"total": len(sel), **dict(sorted(c.items()))}
    for p in PERIOD_NAMES:
        es = _sel(entries, p)
        cov = [e for e in es if e["status"] in TYPES]
        blk = [e for e in cov if e["blocked"]]
        rep["entries"][p] = {"entries": len(es), "covered": len(cov),
                             "coveredByType": dict(Counter(e["status"] for e in cov)),
                             "unknownByReason": dict(Counter(e["reason"] for e in es if e["status"] == "UNKNOWN"))}
        rep["blocked"][p] = {
            "blocked": len(blk), "shareOfCovered": str(round(Decimal(len(blk)) / len(cov), 4)) if cov else None,
            "byType": {t: {"covered": sum(e["status"] == t for e in cov),
                           "blocked": sum(e["status"] == t for e in blk),
                           "blockedVwapAgree": sum(e["status"] == t and e["vwapAgree"] is True for e in blk)}
                       for t in TYPES},
            "bySide": {s: {"covered": sum(e["side"] == s for e in cov), "blocked": sum(e["side"] == s for e in blk)}
                       for s in ("CALL", "PUT")},
            "byTimeBucket": dict(Counter("10:00" if e["entryTime"] == "10:00:00" else
                                         "10:05-10:55" if e["entryTime"] < "11:00:00" else "11:00+" for e in blk)),
            "entryTimes": dict(sorted(Counter(e["entryTime"][:5] for e in blk).items())),
            "at1000": sum(e["entryTime"] == "10:00:00" for e in blk),
            "vwapAgree": dict(Counter(str(e["vwapAgree"]) for e in blk))}
        rep["positions"][p] = {t: dict(Counter(e["position"] for e in cov if e["status"] == t)) for t in TYPES}
        rep["vwap"][p] = {t: dict(Counter(
            ("same side" if e["orSide"] == e["vwapSide"] else "opposite side")
            if e["orSide"] and e["vwapSide"] else "tie or missing" for e in cov if e["status"] == t)) for t in TYPES}
        rep["vwap"][p]["v3SideVsVwap (all entries)"] = dict(Counter(str(e["vwapAgree"]) for e in es))
        rep["midVwap"][p] = {t: {"points": _q([e["midMinusVwap"] for e in cov if e["status"] == t
                                               and e.get("midMinusVwap") is not None]),
                                 "emDay": _q([e["midMinusVwapEm"] for e in cov if e["status"] == t
                                              and e.get("midMinusVwapEm") is not None]),
                                 "absEmDay": _q([abs(e["midMinusVwapEm"]) for e in cov if e["status"] == t
                                                 and e.get("midMinusVwapEm") is not None])} for t in TYPES}
        vd = [d for d in valid if (p == "combined" or period_of(d) == p) and days[d]["or1000Status"] in TYPES]
        rep["width"][p] = {t: {"points": _q([days[d]["or1000Width"] for d in vd if days[d]["or1000Status"] == t]),
                               "emDay": _q([days[d]["or1000Width"] / emday[d] for d in vd
                                            if days[d]["or1000Status"] == t and emday.get(d)])} for t in TYPES}
    return rep


def criteria(rep, days, check_problems):
    e, b, sc = rep["entries"], rep["blocked"], rep["scope"]
    a = {}
    full_ok = all(not d["labels"] or max(d["labels"]) <= "09:55" for d in days.values())
    a1 = (sc["files"] == D013A_FILES and sc["filesWithout0930"] == D013A_WITHOUT_0930 and full_ok
          and not check_problems)
    a["A1"] = {"pass": a1, "files": sc["files"], "without0930": sc["filesWithout0930"],
               "with0930": sc["filesWith0930"], "noBarAfter0955": full_ok,
               "independentCount": "agrees" if not check_problems else check_problems[:5]}
    need = {p: int((A2_MIN_SHARE * EXPECTED_ENTRIES[p]).to_integral_value(rounding="ROUND_CEILING"))
            for p in ("development", "reference")}
    a["A2"] = {"pass": all(e[p]["covered"] >= need[p] for p in need),
               **{p: f"{e[p]['covered']} of {e[p]['entries']} (need {need[p]})" for p in need}}
    a["A3"] = {"pass": b["combined"]["blocked"] >= A3_MIN_TOTAL
               and all(b[p]["blocked"] >= A3_MIN_PERIOD for p in ("development", "reference")),
               **{p: b[p]["blocked"] for p in PERIOD_NAMES}}
    agree = int(b["combined"]["vwapAgree"].get("True", 0))
    a["A4"] = {"pass": agree >= A4_MIN_VWAP_AGREE, "blockedVwapAgree": agree}
    cov = e["combined"]["covered"]
    a["A5"] = {"pass": cov > 0 and Decimal(b["combined"]["blocked"]) <= A5_MAX_SHARE * cov,
               "blocked": b["combined"]["blocked"], "covered": cov}
    a["all"] = all(v["pass"] for v in a.values())
    return a


def compare_check(days, entries, check):
    problems = []
    cdays = check.get("days") or {}
    if sorted(cdays) != sorted(days):
        problems.append(f"day sets differ: {sorted(set(cdays) ^ set(days))[:5]}")
    for d in sorted(set(cdays) & set(days)):
        mine, other = days[d], cdays[d]
        pairs = (("status", mine["or1000Status"], other.get("status")),
                 ("reason", mine["or1000Reason"], other.get("reason")),
                 ("has0930", mine["has0930"], other.get("has0930")),
                 ("high", mine["or1000High"], _dec(other.get("high"))),
                 ("low", mine["or1000Low"], _dec(other.get("low"))))
        for name, a, b in pairs:
            if a != b:
                problems.append(f"{d} {name}: main {a} / check {b}")
    for d in sorted(set(RAW_HASHES) & set(check.get("rawSha256") or {})):
        if RAW_HASHES[d] != check["rawSha256"][d]:
            problems.append(f"{d} raw sha256 differs")
    ce = check.get("entries") or []
    if len(ce) != len(entries):
        problems.append(f"entry counts differ: {len(entries)} / {len(ce)}")
    for mine, other in zip(entries, ce):
        for k in ("date", "entryTime", "side", "status", "reason", "position", "blocked", "vwapAgree"):
            if mine[k] != other.get(k):
                problems.append(f"{mine['date']} {mine['entryTime']} {k}: main {mine[k]} / check {other.get(k)}")
    return problems


def _git(*args):
    try:
        p = subprocess.run(["git", *args], capture_output=True, text=True, check=False)
        return p.returncode, p.stdout.strip()
    except OSError:
        return -1, ""


def provenance(paths):
    _, head = _git("rev-parse", "HEAD")
    _, status = _git("status", "--porcelain")
    return {"gitHead": head, "workingTree": "clean" if not status else "uncommitted changes (scripts not committed "
            "in Phase 1 by the user's instruction)",
            "scripts": {Path(p).name: hashlib.sha256(Path(p).read_bytes()).hexdigest() for p in paths},
            "python": sys.version.split()[0]}


def render(rep):
    L = ["# M014 / E021 Phase 1: outcome-free coverage of the fixed opening range", "",
         f"Git HEAD `{rep['provenance']['gitHead']}`; working tree: {rep['provenance']['workingTree']}.", ""]
    for n, h in rep["provenance"]["scripts"].items():
        L.append(f"- `{n}` sha256 `{h}`")
    for n, h in rep["inputs"].items():
        L.append(f"- input `{n}` sha256 `{h}`")
    L += [f"- raw files: {len(rep['rawFiles']['files'])}, overall sha256 `{rep['rawFiles']['overall']}`; "
          f"read dates {rep['readDates'][0]} .. {rep['readDates'][-1]}", "",
          "No P&L, exit, strike or M/L label was read; no bar after 09:55 and no trace step after the entry was used.", "",
          "## Acceptance criteria (fixed before the count)", "", "| # | result | detail |", "|---|---|---|"]
    for k, v in rep["criteria"].items():
        if k != "all":
            L.append(f"| {k} | {'PASS' if v['pass'] else 'FAIL'} | "
                     f"{json.dumps({x: y for x, y in v.items() if x != 'pass'}, default=str)} |")
    L += ["", f"**Overall: {'ALL PASS' if rep['criteria']['all'] else 'STOP (a criterion failed)'}**", "",
          "## Scope", "", f"- files {rep['scope']['files']} (D013a scope); valid days {rep['scope']['validDays']} "
          f"(v3 scope); without a 09:30 bar {rep['scope']['filesWithout0930']}, with {rep['scope']['filesWith0930']}",
          f"- excluded from the v3 scope: {json.dumps(rep['scope']['excluded'])}", ""]
    for title, key in (("Days by range status", "days"), ("v3 entries", "entries"), ("Blocked entries", "blocked"),
                       ("Position of covered entries", "positions"), ("OR side vs VWAP side at covered entries", "vwap"),
                       ("OR Mid minus VWAP at covered entries", "midVwap"), ("OR Width", "width")):
        L += [f"## {title}", ""]
        for k, v in rep[key].items():
            L.append(f"- {k}: {json.dumps(v, default=str)}")
        L.append("")
    L += ["## Blocked entries (list)", "", "| date | time | side | type | position | v3 side with VWAP |",
          "|---|---|---|---|---|---|"]
    for e in rep["entryRows"]:
        if e["blocked"]:
            L.append(f"| {e['date']} | {e['entryTime'][:5]} | {e['side']} | {e['status']} | {e['position']} | "
                     f"{e['vwapAgree']} |")
    return "\n".join(L) + "\n"


def run_count(raw_dir, extracted, check_path, prefix, script_paths):
    out_json, out_md = Path(prefix + ".json"), Path(prefix + ".md")
    if out_json.exists() or out_md.exists():
        raise FileExistsError("outputs exist; nothing is overwritten")
    ex = json.loads(Path(extracted).read_bytes().decode("utf-8"))
    if ex["source"]["runId"] != BASE_RUN:
        raise ValueError("extracted file is not from the base run")
    excluded = {e["date"]: e["reason"] for e in ex["excludedDates"]}
    days = {d: opening_range(load_raw(raw_dir, d)) for d in raw_dates(raw_dir)}
    entries = [classify_entry(e, days, excluded) for e in ex["entries"]]
    emday = {}
    for s in ex["steps"]:
        if s["time"] == "10:00:00" and s["emDay"] is not None:
            emday[s["date"]] = Decimal(s["emDay"])
    check = json.loads(Path(check_path).read_bytes().decode("utf-8"))
    problems = compare_check(days, entries, check)
    rep = summarise(days, entries, ex["steps"], excluded, emday)
    files = dict(sorted(RAW_HASHES.items()))
    rep.update({"provenance": provenance(script_paths),
                "inputs": {Path(extracted).name: hashlib.sha256(Path(extracted).read_bytes()).hexdigest(),
                           Path(check_path).name: hashlib.sha256(Path(check_path).read_bytes()).hexdigest()},
                "rawFiles": {"files": files, "overall": hashlib.sha256(
                    "".join(f"{d}:{h}\n" for d, h in files.items()).encode()).hexdigest()},
                "readDates": sorted(set(READ_DATES)),
                "criteria": criteria({**rep}, days, problems), "checkProblems": problems,
                "dayRows": {d: {k: v for k, v in r.items() if k != "labels"} for d, r in days.items()},
                "entryRows": entries})
    if max(rep["readDates"]) > LAST_DATE:
        raise ReadGuardError("a date after the seal was read")
    text = render(rep)
    payload = json.dumps(rep, indent=1, default=str).encode("utf-8")
    if out_json.exists() or out_md.exists():
        raise FileExistsError("outputs appeared during the run")
    out_json.write_bytes(payload)
    out_md.write_bytes(text.encode("utf-8"))
    return rep


def main(argv=None):
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("extract")
    e.add_argument("--base-run", required=True)
    e.add_argument("--out", required=True)
    c = sub.add_parser("count")
    c.add_argument("--raw-dir", required=True)
    c.add_argument("--extracted", required=True)
    c.add_argument("--check", required=True)
    c.add_argument("--prefix", required=True)
    a = ap.parse_args(argv)
    if a.cmd == "extract":
        ex = run_extract(a.base_run, a.out)
        print(f"entries {len(ex['entries'])}, steps {len(ex['steps'])}, excluded {ex['excludedDates']}")
    else:
        here = Path(__file__).resolve().parent
        rep = run_count(a.raw_dir, a.extracted, a.check, a.prefix,
                        [here / "e021-coverage.py", here / "e021-coverage-check.py"])
        print(json.dumps(rep["criteria"], default=str))


if __name__ == "__main__":
    main()
