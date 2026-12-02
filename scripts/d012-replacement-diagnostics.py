#!/usr/bin/env python3
"""D012: why do replacement entries degrade? Read-only diagnostics over the control and six candidate runs.

Usage: python scripts/d012-replacement-diagnostics.py --control C.json --candidate LABEL=FILE (x6) --raw-dir DIR
Exit code: 0 = parity and consistency checks pass, 1 = a check failed (no tables), 2 = usage or IO error.

The plan and the rules are fixed in strategies/odte-spx-credit-spread/diagnostics/D012-replacement-entries.md.
Nothing here changes a run file or the raw data.

The price-path measures are an exact port of the engine (tradeevo-app/.../odtespx):
- entry EM (BacktestReplay.trade): spx x vix / 100 x sqrt(max(1, minutes from entry to 16:00) / (252 x 390)),
  with spx and vix from the entry's trace facts; the minutes are Duration.toMinutes (truncated toward zero);
- fixed horizons (Horizon.fixed): target = entry + h minutes, null when the target is after exitBy (15:45) or the
  EM is not finite and positive; the reference candle is the latest valid bar with label in (entry, target - 5]
  and >= target - 10 (MarketView.CANDLE_DELAY_MINUTES = 5); distance = short - close (call) or close - short (put);
- close distance (Horizon.observe): from the last valid bar of the day, only when its label is in
  [16:00 - 5, 16:00]; out of the money = distance > 0; the EM form is null unless the EM is finite and positive;
- a valid bar is DiagnosticFacts.validBar; candles are parsed as DayData.parse does (a bar is kept only when
  o, h, l, c and vwap are all finite numbers and its time parses).
parity_problems checks this port against every actual trade of a run (tolerance 1e-9, nulls exactly).
"""
import argparse
import importlib.util
import json
import math
import re
import sys
from pathlib import Path
from statistics import median


def _load(name, filename):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(filename))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


cmp = _load("compare_entry_candidate", "compare-entry-candidate.py")
PERIODS = cmp.PERIODS

EXIT_BY = "15:45"  # the runs' exitBy (checked by parity_problems)
CLOSE = "16:00"  # the pricer's expiration time, the engine's close
CANDLE_DELAY = 5  # MarketView.CANDLE_DELAY_MINUTES
HORIZONS = (30, 60, 120)
NEAR_STRIKE_EM = 0.5
TOLERANCE = 1e-9

_TIME = re.compile(r"(\d{2}):(\d{2})(?::(\d{2})(?:\.(\d{1,9}))?)?")


# ---------------------------------------------------------------- times and candles

def _seconds(text):
    """Seconds of the day of a LocalTime text (HH:mm, HH:mm:ss or HH:mm:ss.f), or None when it does not parse."""
    m = _TIME.fullmatch(text)
    if not m:
        return None
    h, mi, s = int(m.group(1)), int(m.group(2)), int(m.group(3) or 0)
    if h > 23 or mi > 59 or s > 59:
        return None
    return h * 3600 + mi * 60 + s


def _candle_time(value):
    """DayData.time: text only, trimmed, full-width colon accepted, one-digit hour padded."""
    if not isinstance(value, str):
        return None
    s = value.strip("".join(chr(i) for i in range(33))).replace("：", ":")  # Java trim(): chars <= ' '
    if len(s) > 1 and s[1] == ":":
        s = "0" + s
    return _seconds(s)


def _num(candle, field):
    """DayData.num: a finite JSON number (not a boolean), else None."""
    v = candle.get(field)
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    v = float(v)
    return v if math.isfinite(v) else None


def _minute(label):
    """Minute of the day of a time text such as "10:10" or "10:10:00" (seconds dropped, as Horizon.minute)."""
    seconds = _seconds(label)
    if seconds is None:
        raise ValueError(f"not a time: {label!r}")
    return seconds // 60


def load_candles(raw_dir, date):
    """The day's 5-minute SPX candles as (label "HH:MM", high, low, close), all bars the engine keeps, file order.

    Validity (validBar) is applied by the measure functions, not here. A closed day has no candles.
    Raises OSError when the file is missing or unreadable.
    """
    with open(Path(raw_dir, f"{date}.json"), encoding="utf-8") as f:
        content = json.load(f)
    md = content.get("market_data") if isinstance(content, dict) else None
    spx = md.get("spx") if isinstance(md, dict) else None
    raw = spx.get("candles_5m") if isinstance(spx, dict) else None
    out = []
    for c in raw if isinstance(raw, list) else []:
        if not isinstance(c, dict):
            continue
        seconds = _candle_time(c.get("t"))
        if seconds is None:
            continue
        o, h, l, cl, vwap = (_num(c, k) for k in ("o", "h", "l", "c", "vwap"))
        if None in (o, h, l, cl, vwap):
            continue
        out.append((f"{seconds // 3600:02d}:{seconds // 60 % 60:02d}", h, l, cl))
    return out


def valid_bar(candle):
    """DiagnosticFacts.validBar on (label, high, low, close)."""
    _, h, l, c = candle
    return (math.isfinite(h) and math.isfinite(l) and math.isfinite(c) and h > 0 and l > 0 and c > 0
            and h >= l and l <= c <= h)


# ---------------------------------------------------------------- the engine's measures

def _is_call(side):
    if side in ("CALL", "BEAR_CALL"):
        return True
    if side in ("PUT", "BULL_PUT"):
        return False
    raise ValueError(f"unknown side: {side!r}")


def entry_em(spx, vix, time):
    """BacktestReplay.trade's entry EM in points; time is the entry time text."""
    diff = _seconds(CLOSE + ":00") - _seconds(time if len(time) > 5 else time + ":00")
    minutes = abs(diff) // 60 * (1 if diff >= 0 else -1)  # Duration.toMinutes truncates toward zero
    minutes_left = float(max(1, minutes))
    return spx * vix / 100 * math.sqrt(minutes_left / (252 * 390.0))


def _distance(call, short, price):
    return short - price if call else price - short


def _reference(candles, entry_min, h):
    """Horizon.fixed's reference candle for horizon h, or None (also None when the target is after exitBy)."""
    target = entry_min + h
    if target > _minute(EXIT_BY):
        return None
    cutoff = target - CANDLE_DELAY
    ref = None
    for c in candles:
        m = _minute(c[0])
        if valid_bar(c) and entry_min < m <= cutoff and m >= cutoff - 5 and (ref is None or m > _minute(ref[0])):
            ref = c
    return ref


def measures(candles, time, side, short, spx, vix):
    """The engine's price-path measures of one (hypothetical) trade.

    EM fields (emPts aside) are None where the engine gives null; d{h}Pts is None exactly where d{h} is.
    closePts is None only without a close bar. move60Pts is the adverse SPX move to the 60-minute reference
    candle, defined as initialPts - d60Pts so that the decomposition is exact in floating point.
    """
    call = _is_call(side)
    em = entry_em(spx, vix, time)
    em_ok = math.isfinite(em) and em > 0
    entry_min = _minute(time)
    out = {"emPts": em, "initialPts": _distance(call, short, spx)}
    for h in HORIZONS:
        ref = _reference(candles, entry_min, h) if em_ok else None
        pts = None if ref is None else _distance(call, short, ref[3])
        out[f"d{h}Pts"] = pts
        out[f"d{h}"] = None if pts is None else pts / em
    last = None
    for c in candles:
        if valid_bar(c) and (last is None or _minute(c[0]) > _minute(last[0])):
            last = c
    close_pts = None
    if last is not None and _minute(CLOSE) - CANDLE_DELAY <= _minute(last[0]) <= _minute(CLOSE):
        close_pts = _distance(call, short, last[3])
    out["closePts"] = close_pts
    out["close"] = None if close_pts is None or not em_ok else close_pts / em
    out["near60"] = None if out["d60"] is None else out["d60"] <= NEAR_STRIKE_EM
    out["itmClose"] = None if close_pts is None else not close_pts > 0
    out["move60Pts"] = None if out["d60Pts"] is None else out["initialPts"] - out["d60Pts"]
    return out


# ---------------------------------------------------------------- checks

# run field -> port key
PARITY_FIELDS = (("entryEmPts", "emPts"), ("distanceAt30mEm", "d30"), ("distanceAt60mEm", "d60"),
                 ("distanceAt120mEm", "d120"), ("closeDistanceEm", "close"), ("closeDistancePts", "closePts"))


def run_name(run):
    return run.get("runId", "?")


def parity_problems(run, raw_dir):
    """Every difference between the port and the run's own measures, for every actual trade of the run."""
    name = run_name(run)
    problems = []
    exit_by = run["strategy"]["settings"].get("exitBy")
    if exit_by != EXIT_BY:
        problems.append(f"{name}: exitBy is {exit_by}, the port assumes {EXIT_BY}")
    expiration = (((run.get("manifest") or {}).get("assumptions") or {}).get("pricing") or {}).get("time") or {}
    expiration = expiration.get("expiration")
    if expiration != CLOSE:
        problems.append(f"{name}: pricer expiration is {expiration}, the port assumes {CLOSE}")
    cache = {}
    for t in run["details"]["trades"]:
        where = f"{name} {t['date']} {t['entryTime']} {t['side']}"
        if t["date"] not in cache:
            try:
                cache[t["date"]] = load_candles(raw_dir, t["date"])
            except (OSError, ValueError) as e:
                cache[t["date"]] = e
        candles = cache[t["date"]]
        if isinstance(candles, Exception):
            problems.append(f"{where}: raw candles not readable ({candles})")
            continue
        facts = t.get("entryFacts") or {}
        spx, vix = facts.get("spx"), facts.get("vix")
        if not isinstance(spx, (int, float)) or not isinstance(vix, (int, float)):
            problems.append(f"{where}: entryFacts spx/vix missing")
            continue
        for fact, field in (("spx", "spxAtEntry"), ("vix", "vixAtEntry")):
            if facts[fact] != t.get(field):
                problems.append(f"{where}: entryFacts.{fact} {facts[fact]!r} vs {field} {t.get(field)!r}")
        m = measures(candles, t["entryTime"], t["side"], t["shortStrike"], spx, vix)
        for field, key in PARITY_FIELDS:
            run_value, port = t.get(field), m[key]
            if (run_value is None) != (port is None):
                problems.append(f"{where}: {field} run {run_value} vs port {port} (null mismatch)")
            elif run_value is not None and not abs(run_value - port) <= TOLERANCE:
                problems.append(f"{where}: {field} run {run_value!r} vs port {port!r}")
        otm = None if m["itmClose"] is None else not m["itmClose"]
        if t.get("closeOtm") != otm:
            problems.append(f"{where}: closeOtm run {t.get('closeOtm')} vs port {otm}")
    return problems


def strike_problems(control, candidate):
    """Each candidate trade's strikes against the control trace's candidate for its side at its entry time."""
    rows = {(r["date"], r["time"]): r for r in control["details"]["trace"]}
    problems = []
    for t in candidate["details"]["trades"]:
        where = f"{run_name(candidate)} {t['date']} {t['entryTime']} {t['side']}"
        row = rows.get((t["date"], t["entryTime"]))
        if row is None:
            problems.append(f"{where}: no control trace row at this time")
            continue
        cand = (row.get("candidates") or {}).get("call" if _is_call(t["side"]) else "put")
        if cand is None:
            problems.append(f"{where}: the control trace has no {t['side']} candidate at this time")
            continue
        if (cand["shortStrike"], cand["longStrike"]) != (t["shortStrike"], t["longStrike"]):
            problems.append(f"{where}: strikes {t['shortStrike']}/{t['longStrike']} vs control trace "
                            f"{cand['shortStrike']}/{cand['longStrike']}")
    return problems


# ---------------------------------------------------------------- units: day classes per experiment

FAMILIES = {"E009-9a": "E009", "E009-9b": "E009"}  # every other label is its own family
CELLS = ("OO", "RO", "RR", "OR")
NEAR_FIELD = "distanceAt60mEm"


def family_of(label):
    return FAMILIES.get(label, label)


def period_of(date):
    """The key of the period holding the date ("dev", "ref"), or None."""
    return next((key for key, _, (start, end) in PERIODS if start <= date <= end), None)


def trade_key(t):
    return (t["date"], t["entryTime"], t["side"], t["shortStrike"], t["longStrike"])


def minutes_between(first, second):
    """Whole minutes from one time text to a later one (negative when the second is earlier)."""
    full = lambda t: t if len(t) > 5 else t + ":00"
    return (_seconds(full(second)) - _seconds(full(first))) // 60


def _by_date(run, problems):
    out = {}
    for t in run["details"]["trades"]:
        if t["date"] in out:
            problems.append(f"{run_name(run)} {t['date']}: more than one trade on the day")
        out.setdefault(t["date"], t)
    return out


def classify(control, candidate):
    """Every version 3 trade against one candidate run, by date.

    identical: the same (time, side, strikes); replaced: both trade that day, not identically, and the candidate
    enters no earlier; earlier: the candidate enters earlier (reported in problems and kept out of the replacement
    analysis); removed: version 3 only; added: candidate only. Lists are sorted dates; "control" and "candidate"
    map each date to its trade.
    """
    problems = []
    c_by, k_by = _by_date(control, problems), _by_date(candidate, problems)
    both = sorted(set(c_by) & set(k_by))
    identical = [day for day in both if trade_key(c_by[day]) == trade_key(k_by[day])]
    earlier, replaced = [], []
    for day in both:
        if day in identical:
            continue
        ct, kt = c_by[day], k_by[day]
        if minutes_between(ct["entryTime"], kt["entryTime"]) < 0:
            earlier.append(day)
            problems.append(f"{run_name(candidate)} {day}: candidate entry {kt['entryTime']} {kt['side']} is "
                            f"earlier than the version 3 entry {ct['entryTime']} {ct['side']} (excluded from the "
                            f"replacement analysis)")
        else:
            replaced.append(day)
    return {"identical": identical, "replaced": replaced, "earlier": earlier,
            "removed": sorted(set(c_by) - set(k_by)), "added": sorted(set(k_by) - set(c_by)),
            "problems": problems, "control": c_by, "candidate": k_by}


# ---------------------------------------------------------------- replacement pairs and the four cells

def _row_view(row):
    """What a pair keeps of one trace row: time, scores, rule results and facts (None without a row)."""
    if row is None:
        return None
    return {"time": row.get("time"), "callScore": row.get("callScore"), "putScore": row.get("putScore"),
            "ruleResults": row.get("ruleResults"), "facts": row.get("facts")}


def _spec(t):
    return {"time": t["entryTime"], "side": t["side"], "shortStrike": t["shortStrike"],
            "longStrike": t["longStrike"], "spx": t["entryFacts"]["spx"], "vix": t["entryFacts"]["vix"]}


def _hypothetical(row, side):
    """The control trace row's candidate for the named side (CALL or PUT), entered at the row's time with the row's
    spx and vix; None when the row, the candidate or the facts are missing."""
    if row is None:
        return None
    cand = (row.get("candidates") or {}).get("call" if _is_call(side) else "put")
    facts = row.get("facts") or {}
    spx, vix = facts.get("spx"), facts.get("vix")
    if cand is None or not isinstance(spx, (int, float)) or not isinstance(vix, (int, float)):
        return None
    return {"time": row["time"], "side": side, "shortStrike": cand["shortStrike"], "longStrike": cand["longStrike"],
            "spx": spx, "vix": vix}


def pairs(control, candidate, label, raw_dir):
    """One record per replaced day of one experiment (earlier entries excluded).

    Cells (each the port's measures, or None when a hypothetical cell is unavailable, listed in "unavailable"):
    OO the version 3 trade; RR the candidate trade; RO the control trace candidate for the original direction at
    the replacement time; OR the control trace candidate for the replacement direction at the original time.
    "cellSpecs" holds each cell's time, side, strikes, spx and vix. The control trace rows at both times and the
    candidate's trace row at the replacement time are kept ("controlOriginal", "controlReplacement",
    "candidateReplacement").
    """
    classes = classify(control, candidate)
    control_rows = {(r["date"], r["time"]): r for r in control["details"]["trace"]}
    candidate_rows = {(r["date"], r["time"]): r for r in candidate["details"]["trace"]}
    out = []
    for day in classes["replaced"]:
        ct, kt = classes["control"][day], classes["candidate"][day]
        candles = load_candles(raw_dir, day)
        original_row = control_rows.get((day, ct["entryTime"]))
        replacement_row = control_rows.get((day, kt["entryTime"]))
        specs = {"OO": _spec(ct), "RO": _hypothetical(replacement_row, ct["side"]), "RR": _spec(kt),
                 "OR": _hypothetical(original_row, kt["side"])}
        cells = {name: None if s is None else measures(candles, s["time"], s["side"], s["shortStrike"], s["spx"],
                                                       s["vix"])
                 for name, s in specs.items()}
        out.append({"date": day, "label": label, "family": family_of(label), "period": period_of(day),
                    "direction": "same" if ct["side"] == kt["side"] else "opposite",
                    "delay": minutes_between(ct["entryTime"], kt["entryTime"]),
                    "original": dict({k: ct[k] for k in ("entryTime", "side", "shortStrike", "longStrike")},
                                     shortDelta=ct.get("shortDelta")),
                    "replacement": dict({k: kt[k] for k in ("entryTime", "side", "shortStrike", "longStrike")},
                                        shortDelta=kt.get("shortDelta")),
                    "cells": cells, "cellSpecs": specs,
                    "unavailable": [name for name in CELLS if cells[name] is None],
                    "controlOriginal": _row_view(original_row), "controlReplacement": _row_view(replacement_row),
                    "candidateReplacement": _row_view(candidate_rows.get((day, kt["entryTime"])))})
    return out


def cell_problems(pair_records):
    """Same-direction pairs must have OR = OO and RO = RR exactly (an unavailable cell is counted elsewhere)."""
    problems = []
    for p in pair_records:
        if p["direction"] != "same":
            continue
        cells = p["cells"]
        for hypothetical, actual in (("OR", "OO"), ("RO", "RR")):
            if cells[hypothetical] is not None and cells[hypothetical] != cells[actual]:
                problems.append(f"{p['label']} {p['date']}: same-direction pair with {hypothetical} != {actual}")
    return problems


# ---------------------------------------------------------------- sample independence

def _replacement_key(p):
    o, r = p["original"], p["replacement"]
    return (p["date"], o["entryTime"], o["side"], o["shortStrike"], o["longStrike"],
            r["entryTime"], r["side"], r["shortStrike"], r["longStrike"])


def distinct_by_date(pair_records):
    """Pair records collapsed within a date: the same version 3 trade and the same replacement (time, side,
    strikes) are one distinct replacement. Each keeps the first record's fields plus "labels" and "families"
    (first-seen order) and "candidateByLabel" (each experiment's candidate trace row at the replacement time)."""
    out, seen = {}, {}
    for p in sorted(pair_records, key=lambda p: p["date"]):
        key = _replacement_key(p)
        record = seen.get(key)
        if record is None:
            record = dict(p, labels=[], families=[], candidateByLabel={})
            seen[key] = record
            out.setdefault(p["date"], []).append(record)
        record["labels"].append(p["label"])
        if p["family"] not in record["families"]:
            record["families"].append(p["family"])
        record["candidateByLabel"][p["label"]] = p["candidateReplacement"]
    return out


def direction_subgroups(distinct):
    """{"same": {date: records}, "opposite": {date: records}}: a mixed date appears in both, each with its own
    replacements only."""
    groups = {"same": {}, "opposite": {}}
    for day, records in distinct.items():
        for r in records:
            groups[r["direction"]].setdefault(day, []).append(r)
    return groups


def mixed_dates(distinct):
    """Dates with both same- and opposite-direction distinct replacements."""
    return sorted(day for day, records in distinct.items() if len({r["direction"] for r in records}) > 1)


def date_values(records_by_date, value):
    """One value per date: the median of value(record) over the date's records that have one (None skipped)."""
    out = {}
    for day, records in records_by_date.items():
        values = [v for v in (value(r) for r in records) if v is not None]
        if values:
            out[day] = median(values)
    return out


def overlap(classes_by_label, period=None):
    """Dates shared between experiments, for each kind (replaced, removed, blocked = replaced + earlier + removed):
    a square matrix in label order, the diagonal being the experiment's own count. Optionally within a period
    (start, end)."""
    labels = list(classes_by_label)
    within = lambda days: {d for d in days if period is None or period[0] <= d <= period[1]}
    sets = {"replaced": {}, "removed": {}, "blocked": {}}
    for label, cls in classes_by_label.items():
        sets["replaced"][label] = within(cls["replaced"])
        sets["removed"][label] = within(cls["removed"])
        sets["blocked"][label] = within(cls["replaced"]) | within(cls.get("earlier", [])) | within(cls["removed"])
    out = {"labels": labels}
    for kind, by_label in sets.items():
        out[kind] = [[len(by_label[a] & by_label[b]) for b in labels] for a in labels]
    return out


# ---------------------------------------------------------------- three arms (B, F, C)

def _near(t):
    return t.get(NEAR_FIELD) is not None and t[NEAR_FIELD] <= NEAR_STRIKE_EM


def _itm(t):
    return t.get("closeOtm") is False


EVENTS = {"near": _near, "itm": _itm}


def _arm(trades):
    return {"trades": len(trades), "near": cmp.near_counts(trades), "itm": cmp.itm_counts(trades)}


def three_arms(control, candidate, period):
    """B = version 3, F = its identical trades (filter only), C = the candidate, within a period (start, end).

    Events (near-strike at 60 minutes, in the money at the close, from the run fields) satisfy
    C - B = (F - B) + (C - F): F - B is minus the events of the blocked version 3 trades (replaced, earlier and
    removed), and C - F (replacement exposure) is the candidate's events on replaced (and earlier) and added days.
    Raises AssertionError if it does not add up. Replacement quality: each replaced day's candidate trade against
    its own version 3 trade (cmp.pair_stats per horizon and close, cmp.itm_pair_stats).
    """
    cls = classify(control, candidate)
    inside = lambda days: [d for d in days if period[0] <= d <= period[1]]
    c_by, k_by = cls["control"], cls["candidate"]
    identical, replaced, earlier = inside(cls["identical"]), inside(cls["replaced"]), inside(cls["earlier"])
    removed, added = inside(cls["removed"]), inside(cls["added"])
    b = [c_by[d] for d in sorted(inside(c_by))]
    f = [c_by[d] for d in identical]
    c = [k_by[d] for d in sorted(inside(k_by))]
    blocked = [c_by[d] for d in sorted(replaced + earlier + removed)]
    decomposition = {}
    for name, event in EVENTS.items():
        count = lambda trades: sum(1 for t in trades if event(t))
        nb, nf, nc = count(b), count(f), count(c)
        on_replaced = count(k_by[d] for d in replaced + earlier)
        on_added = count(k_by[d] for d in added)
        filter_part, replacement_part = -count(blocked), on_replaced + on_added
        if not (nf - nb == filter_part and nc - nf == replacement_part and nc - nb == filter_part + replacement_part):
            raise AssertionError(f"{run_name(candidate)} {name} decomposition does not add up: B {nb}, F {nf}, "
                                 f"C {nc}, blocked events {-filter_part}, C - F parts {on_replaced} + {on_added}")
        decomposition[name] = {"B": nb, "F": nf, "C": nc, "CminusB": nc - nb, "FminusB": filter_part,
                               "CminusF": replacement_part, "replacedDays": on_replaced, "addedDays": on_added}
    quality_pairs = [(c_by[d], k_by[d]) for d in replaced]
    quality = {h: cmp.pair_stats(quality_pairs, lambda t, f=f: t.get(f), lambda t, f=f: cmp.points(t, f))
               for h, f in cmp.HORIZONS}
    quality["close"] = cmp.pair_stats(
        quality_pairs, lambda t: t.get("closeDistanceEm"),
        lambda t: cmp.points(t, "closeDistanceEm") if t.get("closeDistanceEm") is not None else None)
    quality["itm"] = cmp.itm_pair_stats(quality_pairs)
    return {"classes": {"identical": len(identical), "replaced": len(replaced), "removed": len(removed),
                        "added": len(added), "earlier": len(earlier)},
            "arms": {"B": _arm(b), "F": _arm(f), "C": _arm(c)}, "decomposition": decomposition,
            "exposure": {name: part["CminusF"] for name, part in decomposition.items()}, "quality": quality}


# ---------------------------------------------------------------- contrasts

LABELS = ("E005", "E009-9a", "E009-9b", "E003a", "E003b", "E007")
FAMILY_ORDER = ("E005", "E009", "E003a", "E003b", "E007")
MIN_DEV_DATES = 10  # rule 1
MIN_REF_DATES = 5  # rule 4
METRICS = ("30", "60", "120", "close")
PRIMARY = "60"
SUBGROUPS = ("same", "opposite")
DELAY_BANDS = ("5-15", "20-60", "> 60")
METRIC_NAMES = {"30": "30 min", "60": "60 min", "120": "120 min", "close": "close",
                "initial": "initial distance", "move60": "adverse move to 60 min"}

# key, title, record group, (cell a, cell b) for a - b, metrics, claimed sign, better sign
CONTRASTS = (
    ("observed-same", "observed RR - OO, same-direction pairs", "same", ("RR", "OO"), METRICS, -1, 1),
    ("observed-opposite", "observed RR - OO, opposite-direction pairs", "opposite", ("RR", "OO"), METRICS, -1, 1),
    ("timing", "timing RO - OO (RO hypothetical), same-direction pairs", "same", ("RO", "OO"), METRICS, -1, 1),
    ("direction-replacement", "direction RR - RO (RO hypothetical), opposite-direction pairs", "opposite",
     ("RR", "RO"), METRICS, -1, 1),
    ("direction-original", "direction OR - OO (OR hypothetical), opposite-direction pairs", "opposite",
     ("OR", "OO"), METRICS, -1, 1),
    ("initial", "C: initial distance RR - OO, all pairs", "all", ("RR", "OO"), ("initial",), -1, 1),
    ("move", "C: adverse move to 60 min RR - OO, all pairs (worse = positive)", "all", ("RR", "OO"), ("move60",),
     1, -1),
)

# Descriptive only (never classified): the timing effect on opposite-direction pairs, with either direction held.
# RR - OO = (RO - OO) + (RR - RO) = (OR - OO) + (RR - OR).
DESCRIPTIVE_CONTRASTS = (
    ("timing-opposite", "timing RO - OO (RO hypothetical), opposite-direction pairs", "opposite", ("RO", "OO"),
     METRICS, -1, 1),
    ("replacement-direction-timing", "RR - OR (OR hypothetical), opposite-direction pairs", "opposite",
     ("RR", "OR"), METRICS, -1, 1),
)
TABLE_CONTRASTS = CONTRASTS + DESCRIPTIVE_CONTRASTS


def cell_metric(cell, metric):
    """(points, EM) of one cell's measure, or None when either is missing. initial and move60 in EM are each divided
    by the cell's own entry EM."""
    if cell is None:
        return None
    if metric in ("initial", "move60"):
        pts = cell["initialPts"] if metric == "initial" else cell["move60Pts"]
        e = cell["emPts"]
        em = None if pts is None or not (math.isfinite(e) and e > 0) else pts / e
    elif metric == "close":
        pts, em = cell["closePts"], cell["close"]
    else:
        pts, em = cell[f"d{metric}Pts"], cell[f"d{metric}"]
    return None if pts is None or em is None else (pts, em)


def difference(a, b, metric):
    """value(record) -> (points, EM) of cell a minus cell b, or None when the pair is incomplete."""
    def value(r):
        x, y = cell_metric(r["cells"][a], metric), cell_metric(r["cells"][b], metric)
        return None if x is None or y is None else (x[0] - y[0], x[1] - y[1])
    return value


def paired_values(records_by_date, value):
    """{date: (points, EM)}: per date, the medians over the date's complete records (one set for both units)."""
    pts = date_values(records_by_date, lambda r: None if value(r) is None else value(r)[0])
    em = date_values(records_by_date, lambda r: None if value(r) is None else value(r)[1])
    return {day: (pts[day], em[day]) for day in pts}


def contrast_values(records_by_date, value):
    """paired_values plus day: None for every date of the group without a complete record (an incomplete date),
    so that contrast counts it."""
    values = paired_values(records_by_date, value)
    return {day: values.get(day) for day, records in records_by_date.items() if records}


def _sign(x):
    return (x > 0) - (x < 0)


def _med(values):
    return median(values) if values else None


def _stats(values, better_sign=1):
    pos, neg = sum(v > 0 for v in values), sum(v < 0 for v in values)
    return {"n": len(values), "nonTied": pos + neg, "pos": pos, "neg": neg, "tie": len(values) - pos - neg,
            "better": pos if better_sign > 0 else neg, "worse": neg if better_sign > 0 else pos,
            "median": _med(values), "medianNonZero": _med([v for v in values if v != 0])}


def contrast(values_by_date, better_sign=1):
    """Per period ("dev", "ref"): points and EM statistics over the dates with a complete value (a None value is an
    incomplete date, counted apart). better = positive unless better_sign is negative (the adverse-move contrast)."""
    out = {}
    for key, _, (start, end) in PERIODS:
        values = [v for day, v in sorted(values_by_date.items()) if start <= day <= end]
        complete = [v for v in values if v is not None]
        out[key] = {"pts": _stats([v[0] for v in complete], better_sign),
                    "em": _stats([v[1] for v in complete], better_sign), "incomplete": len(values) - len(complete)}
    return out


def clear_direction(s):
    """Rule 2: the majority sign when positive and negative dates differ by at least a third of the non-tied dates
    and the median of the non-zero values has that sign; else 0."""
    d = _sign(s["pos"] - s["neg"])
    if d == 0 or 3 * abs(s["pos"] - s["neg"]) < s["nonTied"]:
        return 0
    return d if s["medianNonZero"] is not None and _sign(s["medianNonZero"]) == d else 0


def _word(sign):
    return {1: "positive", -1: "negative", 0: "none"}[sign]


def _counts(s):
    return f"{s['pos']} positive / {s['neg']} negative / {s['tie']} tied, median of non-zero {_f(s['medianNonZero'])}"


def classify_contrast(dev_pts, dev_em, ref_pts, leave_one_out, claimed_sign):
    """The spec's rules 1-5 in the claimed direction -> (label, reason).

    dev_pts, dev_em, ref_pts: contrast statistics; leave_one_out: {family: development points statistics without
    that family}. Labels: supported, inconclusive, inconclusive (development only), not supported, insufficient.
    """
    if dev_pts["nonTied"] < MIN_DEV_DATES:
        return "insufficient", (f"rule 1: {dev_pts['nonTied']} non-tied complete development dates in points "
                                f"(need {MIN_DEV_DATES})")
    if dev_pts["medianNonZero"] == 0:
        return "not supported", f"the development median of the non-zero values is 0 ({_counts(dev_pts)})"
    d = clear_direction(dev_pts)
    if d == -claimed_sign:
        return "not supported", (f"development points clearly {_word(d)} ({_counts(dev_pts)}), opposite to the "
                                 f"claim ({_word(claimed_sign)})")
    if d == 0:
        return "inconclusive", f"rule 2: no clear direction in development points ({_counts(dev_pts)})"
    fails = []
    e = clear_direction(dev_em)
    if e != d:
        fails.append(f"rule 3: points and EM disagree (EM direction {_word(e)}: {_counts(dev_em)})")
    if ref_pts["nonTied"] < MIN_REF_DATES:
        fails.append(f"rule 4: development only ({ref_pts['nonTied']} non-tied reference dates, fewer than "
                     f"{MIN_REF_DATES})")
    else:
        same, other = (ref_pts["pos"], ref_pts["neg"]) if d > 0 else (ref_pts["neg"], ref_pts["pos"])
        if not (same > other and ref_pts["medianNonZero"] is not None and _sign(ref_pts["medianNonZero"]) == d):
            fails.append(f"rule 4: the reference does not agree ({_counts(ref_pts)})")
    for family, s in leave_one_out.items():
        same, other = (s["pos"], s["neg"]) if d > 0 else (s["neg"], s["pos"])
        if not same > other:
            fails.append(f"rule 5: leaving out {family} gives {s['pos']} positive / {s['neg']} negative")
    if fails:
        development_only = ref_pts["nonTied"] < MIN_REF_DATES
        return "inconclusive (development only)" if development_only else "inconclusive", "; ".join(fails)
    return "supported", (f"rules 1-5 hold: development {_counts(dev_pts)}; EM agrees; reference {ref_pts['pos']} "
                         f"positive / {ref_pts['neg']} negative; every leave-one-family-out keeps the direction")


def leave_one_family_out(records_by_date, value, better_sign=1):
    """{family: development points statistics} with the family's labels removed from each distinct replacement's
    label list (a replacement left without a label is dropped) and the date values recomputed."""
    out = {}
    for family in FAMILY_ORDER:
        kept = {}
        for day, records in records_by_date.items():
            rest = [dict(r, labels=[lab for lab in r["labels"] if family_of(lab) != family]) for r in records]
            rest = [r for r in rest if r["labels"]]
            if rest:
                kept[day] = rest
        out[family] = contrast(contrast_values(kept, value), better_sign)["dev"]["pts"]
    return out


def delay_band(minutes):
    """Entries are on 5-minute steps: up to 15 minutes, 16-60, over 60."""
    return DELAY_BANDS[0] if minutes <= 15 else DELAY_BANDS[1] if minutes <= 60 else DELAY_BANDS[2]


def record_groups(pair_records):
    """{"all", "same", "opposite"}: distinct replacements by date (a mixed date is in both direction groups)."""
    distinct = distinct_by_date(pair_records)
    return dict(all=distinct, **direction_subgroups(distinct))


def contrast_set(groups, specs=TABLE_CONTRASTS):
    """{key: {metric: contrast}} with each period's count of complete records ("records")."""
    out = {}
    for key, _, group, (a, b), metrics, _, better in specs:
        out[key] = {}
        for metric in metrics:
            value = difference(a, b, metric)
            c = contrast(contrast_values(groups[group], value), better)
            for pkey, _, (start, end) in PERIODS:
                c[pkey]["records"] = sum(1 for day, records in groups[group].items() if start <= day <= end
                                         for r in records if value(r) is not None)
            out[key][metric] = c
    return out


def classifications(groups):
    rows = []
    for key, title, group, (a, b), metrics, claimed, better in CONTRASTS:
        metric = PRIMARY if PRIMARY in metrics else metrics[0]
        value = difference(a, b, metric)
        c = contrast(contrast_values(groups[group], value), better)
        leave = leave_one_family_out(groups[group], value, better)
        label, reason = classify_contrast(c["dev"]["pts"], c["dev"]["em"], c["ref"]["pts"], leave, claimed)
        rows.append({"key": key, "title": title, "metric": metric, "claimed": claimed, "contrast": c,
                     "leave": leave, "label": label, "reason": reason})
    return rows


# ---------------------------------------------------------------- descriptive tables

FACT_FIELDS = ("spxVsVwapPct", "vixChange", "add", "gammaRegime", "change30mPct", "realizedVol30m")


def _in(period_key, day):
    return period_of(day) == period_key


def counterfactual_medians(groups):
    """{group: {period: {metric: {cell: (median points, median EM, dates)}}}} over unique dates."""
    out = {}
    for group in SUBGROUPS:
        out[group] = {}
        for pkey, _, _ in PERIODS:
            out[group][pkey] = {}
            for metric in METRICS:
                row = {}
                for cell in CELLS:
                    values = {day: v for day, v in paired_values(
                        groups[group], lambda r, c=cell: cell_metric(r["cells"][c], metric)).items() if _in(pkey, day)}
                    row[cell] = (_med([v[0] for v in values.values()]), _med([v[1] for v in values.values()]),
                                 len(values))
                out[group][pkey][metric] = row
    return out


def strike_decomposition(groups):
    """{group: {period: rows}}: unique-date medians of the 60-minute difference RR - OO and its two parts, and of each
    actual cell's initial distance, adverse move and short delta."""
    parts = (("distance at 60 min RR - OO", "60"), ("initial distance RR - OO", "initial"),
             ("adverse move to 60 min RR - OO", "move60"))
    out = {}
    for group in ("all",) + SUBGROUPS:
        out[group] = {}
        for pkey, _, _ in PERIODS:
            rows = []
            for name, metric in parts:
                values = [v for day, v in paired_values(groups[group], difference("RR", "OO", metric)).items()
                          if _in(pkey, day)]
                rows.append((name, len(values), _med([v[0] for v in values]), _med([v[1] for v in values])))
            for cell, side in (("OO", "original"), ("RR", "replacement")):
                for name, metric in ((f"{cell} initial distance", "initial"), (f"{cell} adverse move to 60 min",
                                                                                "move60")):
                    values = [v for day, v in paired_values(
                        groups[group], lambda r, c=cell, m=metric: cell_metric(r["cells"][c], m)).items()
                        if _in(pkey, day)]
                    rows.append((name, len(values), _med([v[0] for v in values]), _med([v[1] for v in values])))
                deltas = [v for day, v in date_values(
                    groups[group], lambda r, s=side: None if r[s].get("shortDelta") is None else abs(r[s]["shortDelta"])
                ).items() if _in(pkey, day)]
                rows.append((f"{cell} |short delta|", len(deltas), _med(deltas), None))
            out[group][pkey] = rows
    return out


def rule_changes(before, after):
    """(TRUE<->FALSE changes, other changes) between two trace rows' rule results, as "rule T->F" texts."""
    b = (before or {}).get("ruleResults") or {}
    a = (after or {}).get("ruleResults") or {}
    flips, other = [], []
    for name in list(b) + [n for n in a if n not in b]:
        x, y = b.get(name), a.get(name)
        if x == y:
            continue
        if {x, y} == {"TRUE", "FALSE"}:
            flips.append(f"{name} {x[0]}->{y[0]}")
        else:
            other.append(f"{name} {x or '-'}->{y or '-'}")
    return flips, other


def favourable_after(record, metric):
    """SPX change after the replacement time (to the 60-minute candle or the close, from the actual replacement
    trade's path) in the original trade's favourable direction: positive = SPX continued in the original trade's
    favour. None when the path value is missing."""
    rr = record["cells"]["RR"]
    adverse = rr["move60Pts"] if metric == "60" else (
        None if rr["closePts"] is None else rr["initialPts"] - rr["closePts"])
    if adverse is None:
        return None
    change = adverse if _is_call(record["replacement"]["side"]) else -adverse  # SPX up = positive
    return -change if _is_call(record["original"]["side"]) else change


def _scores(row):
    return "missing row" if row is None else f"{row.get('callScore')}/{row.get('putScore')}"


def direction_rows(distinct):
    """One descriptive row per distinct replacement (all labels kept)."""
    rows = []
    for day in sorted(distinct):
        for r in distinct[day]:
            co, cr = r["controlOriginal"], r["controlReplacement"]
            fo, fr = (co or {}).get("facts") or {}, (cr or {}).get("facts") or {}
            flips, other = rule_changes(co, cr)
            em = r["cells"]["OO"]["emPts"]
            move = None if not isinstance(fo.get("spx"), (int, float)) or not isinstance(fr.get("spx"), (int, float)) \
                else fr["spx"] - fo["spx"]
            rows.append({"date": day, "period": r["period"], "direction": r["direction"], "labels": r["labels"],
                         "original": r["original"], "replacement": r["replacement"], "delay": r["delay"],
                         "controlOriginal": _scores(co), "controlReplacement": _scores(cr),
                         "candidate": ", ".join(f"{lab} {_scores(r['candidateByLabel'].get(lab))}"
                                                for lab in r["labels"]),
                         "flips": flips, "otherChanges": other, "spxMovePts": move,
                         "spxMoveEm": None if move is None else move / em,
                         "facts": {f: (fo.get(f), fr.get(f)) for f in FACT_FIELDS},
                         "continued60": favourable_after(r, "60"), "continuedClose": favourable_after(r, "close")})
    return rows


def continuation_summary(groups):
    """{group: {period: {metric: counts}}}: continued / reversed / flat / n/a over distinct replacements and over
    unique dates (date median)."""
    out = {}
    for group in SUBGROUPS:
        out[group] = {}
        for pkey, _, _ in PERIODS:
            out[group][pkey] = {}
            for metric in ("60", "close"):
                recs = [favourable_after(r, metric) for day, records in groups[group].items() if _in(pkey, day)
                        for r in records]
                dates = [v for day, v in date_values(groups[group], lambda r, m=metric: favourable_after(r, m)).items()
                         if _in(pkey, day)]
                count = lambda vs: (sum(v is not None and v > 0 for v in vs), sum(v is not None and v < 0 for v in vs),
                                    sum(v == 0 for v in vs if v is not None), sum(v is None for v in vs))
                out[group][pkey][metric] = {"replacements": count(recs), "dates": count(dates),
                                            "median": _med([v for v in dates])}
    return out


def rule_change_counts(groups):
    """{group: {period: {rule change text: distinct replacements}}} for TRUE<->FALSE changes."""
    out = {}
    for group in SUBGROUPS:
        out[group] = {}
        for pkey, _, _ in PERIODS:
            counts = {}
            for day, records in sorted(groups[group].items()):
                if not _in(pkey, day):
                    continue
                for r in records:
                    for flip in rule_changes(r["controlOriginal"], r["controlReplacement"])[0]:
                        counts[flip] = counts.get(flip, 0) + 1
            out[group][pkey] = dict(sorted(counts.items(), key=lambda kv: (-kv[1], kv[0])))
    return out


# ---------------------------------------------------------------- analysis

PARITY_VALUES = len(PARITY_FIELDS) + 1  # the six measures and closeOtm, per trade
MAX_LISTED = 30


def _check(name, problems, detail_ok):
    if not problems:
        return (name, "PASS", detail_ok)
    listed = "; ".join(problems[:MAX_LISTED]) + (f"; ... and {len(problems) - MAX_LISTED} more"
                                                 if len(problems) > MAX_LISTED else "")
    return (name, "FAIL", f"{len(problems)} problem(s): {listed}")


def analyse(control, candidates, raw_dir, paths=None):
    """The whole report. candidates: {label: run} in LABELS order. When a check fails, "ok" is False and the report
    holds the inputs and the checks only."""
    paths = paths or {}
    report = {"inputs": [("control", "", run_name(control), paths.get("control", ""))] +
                        [(lab, family_of(lab), run_name(run), paths.get(lab, "")) for lab, run in candidates.items()],
              "rawDir": str(raw_dir), "checks": [], "notes": NOTES}
    checks = report["checks"]
    trades = 0
    for lab, run in [("control", control)] + list(candidates.items()):
        n = len(run["details"]["trades"])
        trades += n
        checks.append(_check(f"parity {lab} ({run_name(run)})", parity_problems(run, raw_dir),
                             f"{n} trades, {n * PARITY_VALUES} values"))
    strike_trades = 0
    for lab, run in candidates.items():
        strike_trades += len(run["details"]["trades"])
        checks.append(_check(f"strikes {lab}", strike_problems(control, run),
                             f"{len(run['details']['trades'])} trades match the control trace's candidates"))
    classes = {}
    for lab, run in candidates.items():
        classes[lab] = classify(control, run)
        checks.append(_check(f"units {lab}", list(dict.fromkeys(classes[lab]["problems"])),
                             "one trade per day; no candidate entry earlier than version 3's"))
    report["parity"] = {"runs": 1 + len(candidates), "trades": trades, "values": trades * PARITY_VALUES,
                        "strikeTrades": strike_trades}
    report["ok"] = all(status != "FAIL" for _, status, _ in checks)
    if not report["ok"]:
        return report

    by_label = {lab: pairs(control, run, lab, raw_dir) for lab, run in candidates.items()}
    all_pairs = [p for lab in candidates for p in by_label[lab]]
    same = sum(p["direction"] == "same" for p in all_pairs)
    checks.append(_check("cells: same-direction pairs have OR = OO and RO = RR (hypothetical cells)",
                         cell_problems(all_pairs), f"{same} same-direction pair records"))
    arms = {}
    arm_problems = []
    for lab, run in candidates.items():
        arms[lab] = {}
        for pkey, _, period in PERIODS:
            try:
                arms[lab][pkey] = three_arms(control, run, period)
            except AssertionError as e:
                arm_problems.append(str(e))
    checks.append(_check("three arms: C - B = (F - B) + (C - F)", arm_problems, "adds up for every experiment and "
                                                                                 "period"))
    missing = [f"{p['label']} {p['date']} {p['replacement']['entryTime']}" for p in all_pairs
               if p["candidateReplacement"] is None]
    checks.append(("candidate trace rows at the replacement time", "WARN" if missing else "PASS",
                   f"{len(missing)} of {len(all_pairs)} pair records without the candidate's trace row"
                   + (": " + "; ".join(missing[:MAX_LISTED]) if missing else "")))
    unavailable = {cell: sum(cell in p["unavailable"] for p in all_pairs) for cell in ("RO", "OR")}
    checks.append(("unavailable hypothetical cells RO / OR", "WARN" if any(unavailable.values()) else "PASS",
                   f"RO (hypothetical) {unavailable['RO']}, OR (hypothetical) {unavailable['OR']} of "
                   f"{len(all_pairs)} pair records (left out of the contrasts that need them)"))
    report["ok"] = all(status != "FAIL" for _, status, _ in checks)
    if not report["ok"]:
        return report

    groups = record_groups(all_pairs)
    report["overlap"] = {pkey: overlap(classes, period) for pkey, _, period in PERIODS}
    report["arms"] = arms
    report["units"] = {pkey: {"pairRecords": {lab: sum(_in(pkey, p["date"]) for p in by_label[lab])
                                              for lab in candidates},
                              "distinct": sum(len(rs) for day, rs in groups["all"].items() if _in(pkey, day)),
                              "dates": sum(_in(pkey, day) for day in groups["all"]),
                              "same": sum(_in(pkey, day) for day in groups["same"]),
                              "opposite": sum(_in(pkey, day) for day in groups["opposite"]),
                              "mixed": sum(_in(pkey, day) for day in mixed_dates(groups["all"]))}
                       for pkey, _, _ in PERIODS}
    report["perExperiment"] = {lab: contrast_set(record_groups(by_label[lab])) for lab in candidates}
    report["pooled"] = contrast_set(groups)
    timing = next(spec for spec in CONTRASTS if spec[0] == "timing")
    report["bands"] = {band: contrast_set({"same": {day: [r for r in rs if delay_band(r["delay"]) == band]
                                                    for day, rs in groups["same"].items()}}, [timing])["timing"]
                       for band in DELAY_BANDS}
    report["counterfactual"] = counterfactual_medians(groups)
    report["decomposition"] = strike_decomposition(groups)
    report["directionRows"] = direction_rows(groups["all"])
    report["continuation"] = continuation_summary(groups)
    report["ruleChanges"] = rule_change_counts(groups)
    report["classification"] = classifications(groups)
    return report


NOTES = (
    "Price paths only: no profit or loss is computed or shown. RO and OR are hypothetical cells (spreads the strategy did not "
    "open); their figures describe price paths, not what the strategy should have done.",
    "Differences are a - b; better = positive (further from the short strike), except the adverse-move contrast "
    "where worse = positive. Points and EM are side by side; EM terms use each cell's own entry EM.",
    "Pooled contrasts: identical replacements collapsed within a date (labels kept), one value per date = the median "
    "over the date's distinct replacements; a mixed-direction date is in both direction groups with its own "
    "replacements. Per-experiment contrasts use that experiment's pairs (one per date). Development and reference "
    "are never combined.",
    "Classification (rules 1-5 of the D012 plan) applies to the pooled unique-date contrasts at the 60-minute horizon "
    "(C: initial distance; adverse move to the 60-minute candle). Rule 1 counts non-tied complete development dates "
    "in points. 'Not supported' = development points have a clear direction (rule 2) opposite to the claim, or the "
    "median of the non-zero values is 0; a majority the other way without the one-third margin is inconclusive. "
    "Leave-one-family-out removes the family's labels from each distinct replacement and drops replacements left "
    "without a label. Per-experiment and delay-band tables are descriptive, not classified.",
    "Delay bands: up to 15 minutes is shown as 5-15, 16-60 as 20-60 (entries are on 5-minute steps).",
    "The opposite-direction rows 'timing RO - OO' and 'RR - OR' are descriptive (never classified): "
    "RR - OO = (RO - OO) + (RR - RO) = (OR - OO) + (RR - OR), all with hypothetical cells.",
    "Deviation from the plan: the plan reports and excludes an earlier candidate entry; this script fails closed "
    "instead (the units check fails, exit 1, no tables). No earlier entries exist in the inputs.",
)


# ---------------------------------------------------------------- output

def _f(x, digits=3):
    return "n/a" if x is None else f"{x:.{digits}f}"


def _table(headers, rows):
    return cmp.table(headers, rows) + [""]


def _period_name(pkey):
    return next(name for key, name, _ in PERIODS if key == pkey)


def _contrast_rows(cset, specs=TABLE_CONTRASTS, pkey="dev"):
    rows = []
    for key, title, _, _, metrics, _, _ in specs:
        for metric in metrics:
            c = cset[key][metric][pkey]
            p, e = c["pts"], c["em"]
            rows.append([title, METRIC_NAMES[metric], c.get("records", ""), p["n"], c["incomplete"], p["nonTied"],
                         p["better"], p["worse"], p["tie"], _f(p["median"], 2), _f(p["medianNonZero"], 2),
                         e["better"], e["worse"], _f(e["median"]), _f(e["medianNonZero"])])
    return rows


CONTRAST_HEADERS = ["Contrast", "Horizon", "complete pairs", "dates", "incomplete dates", "non-tied", "better",
                    "worse", "tie", "median pts", "median non-zero pts", "better EM", "worse EM", "median EM",
                    "median non-zero EM"]


def _render_arms(lab, arms):
    out = []
    for pkey, name, _ in PERIODS:
        a = arms[pkey]
        out += [f"#### {lab}: {name}", ""]
        out += _table(["identical", "replaced", "removed", "added", "earlier"],
                      [[a["classes"][k] for k in ("identical", "replaced", "removed", "added", "earlier")]])
        out += _table(["Arm", "trades", "near-strike at 60 min", "in the money at the close"],
                      [[arm, a["arms"][arm]["trades"], cmp.frac(*a["arms"][arm]["near"]),
                        cmp.frac(*a["arms"][arm]["itm"])] for arm in ("B", "F", "C")])
        out += ["Events, C - B = (F - B) + (C - F):", ""]
        out += _table(["Event", "B", "F", "C", "C - B", "F - B", "C - F", "C - F on replaced days",
                       "C - F on added days"],
                      [[ev, x["B"], x["F"], x["C"], x["CminusB"], x["FminusB"], x["CminusF"], x["replacedDays"],
                        x["addedDays"]] for ev, x in a["decomposition"].items()])
        q = a["quality"]
        out += ["Replacement quality (each replacement against its own version 3 trade, candidate - version 3):", ""]
        out += _table(["Metric", "complete pairs", "better", "worse", "tie", "median EM", "median points"],
                      [[f"{h} min" if h != "close" else "close", q[h]["n"], q[h]["better"], q[h]["worse"],
                        q[h]["tie"], _f(q[h]["median_em"]), _f(q[h]["median_pts"], 2)]
                       for h in ("30", "60", "120", "close")] +
                      [["close in the money", q["itm"]["n"], q["itm"]["better"], q["itm"]["worse"], q["itm"]["tie"],
                        "n/a", "n/a"]])
    return out


def _render_overlap(report):
    out = ["### Overlap matrices (dates shared between experiments; diagonal = the experiment's own count)", ""]
    for pkey, name, _ in PERIODS:
        ov = report["overlap"][pkey]
        for kind in ("replaced", "removed", "blocked"):
            out += [f"{name}, {kind}" + (" (replaced + earlier + removed)" if kind == "blocked" else "") + ":", ""]
            out += _table([""] + ov["labels"], [[lab] + row for lab, row in zip(ov["labels"], ov[kind])])
    return out


def _render_units(report):
    out = ["### Replacement units", ""]
    rows = []
    for pkey, name, _ in PERIODS:
        u = report["units"][pkey]
        rows.append([name, ", ".join(f"{lab} {n}" for lab, n in u["pairRecords"].items()),
                     sum(u["pairRecords"].values()), u["distinct"], u["dates"], u["same"], u["opposite"],
                     u["mixed"]])
    out += _table(["Period", "pair records per experiment", "pair records", "distinct replacements", "unique dates",
                   "dates with same-direction", "dates with opposite-direction", "Mixed-direction dates"], rows)
    out += ["Mixed-direction dates contribute to both direction groups (their own replacements only); the two groups "
            "are not independent.", ""]
    return out


def _render_counterfactual(report):
    out = ["## D. Counterfactual cells (RO and OR hypothetical)", "",
           "Unique-date medians of each cell's distance to its short strike (points / EM). OO and RR are the actual "
           "trades; RO hypothetical = the original direction at the replacement time, OR hypothetical = the "
           "replacement direction at the original time, both from the control trace's candidates. Price paths only.",
           ""]
    for group in SUBGROUPS:
        for pkey, name, _ in PERIODS:
            out += [f"### {group}-direction pairs: {name}", ""]
            rows = []
            for metric in METRICS:
                cells = report["counterfactual"][group][pkey][metric]
                row = [METRIC_NAMES[metric]]
                for cell in CELLS:
                    pts, em, n = cells[cell]
                    row += [n, _f(pts, 2), _f(em)]
                rows.append(row)
            headers = ["Horizon"]
            for cell in CELLS:
                tag = f"{cell} hypothetical" if cell in ("RO", "OR") else cell
                headers += [f"{tag} dates", f"{tag} pts", f"{tag} EM"]
            out += _table(headers, rows)
    return out


def _render_decomposition(report):
    out = ["## C. Strikes: initial distance and adverse move", "",
           "Per record, distance at 60 min = initial distance - adverse move to the 60-minute candle (exact). The "
           "rows are unique-date medians (medians do not add up). Actual trades only (OO, RR).", ""]
    for group in ("all",) + SUBGROUPS:
        for pkey, name, _ in PERIODS:
            out += [f"### {group} pairs: {name}", ""]
            out += _table(["Measure", "dates", "median pts", "median EM"],
                          [[n, k, _f(p, 4 if "delta" in n else 2), _f(e)]
                           for n, k, p, e in report["decomposition"][group][pkey]])
    return out


def _fact(pair):
    def one(v):
        return "n/a" if v is None else (f"{v:.3f}" if isinstance(v, float) else str(v))
    return f"{one(pair[0])} -> {one(pair[1])}"


def _render_direction(report):
    out = ["## B. Direction change between the version 3 entry step and the replacement step", "",
           "Descriptive. Scores are call/put. Control scores (version 3 weights) at both times and each experiment's "
           "own candidate scores at the replacement time. Rules: TRUE/FALSE changes between the two control rows. "
           "Facts: value at the original time -> value at the replacement time. SPX move = replacement - original "
           "(points; EM of the original entry). Continued = SPX change after the replacement time in the original "
           "trade's favourable direction (positive = continued), to the 60-minute candle and to the close, from the "
           "actual replacement's path.", ""]
    out += ["### SPX after the replacement time", ""]
    rows = []
    for group in SUBGROUPS:
        for pkey, name, _ in PERIODS:
            for metric in ("60", "close"):
                s = report["continuation"][group][pkey][metric]
                rows.append([group, name, METRIC_NAMES[metric], *s["replacements"], *s["dates"], _f(s["median"], 2)])
    out += _table(["Pairs", "Period", "To", "replacements continued", "reversed", "flat", "n/a", "dates continued",
                   "reversed", "flat", "n/a", "median pts (dates)"], rows)
    out += ["### Rules that changed TRUE/FALSE (distinct replacements)", ""]
    for group in SUBGROUPS:
        for pkey, name, _ in PERIODS:
            counts = report["ruleChanges"][group][pkey]
            out += [f"{group}-direction, {name}: " + (", ".join(f"{k} {v}" for k, v in counts.items()) or "none"), ""]
    for group in ("opposite", "same"):
        for pkey, name, _ in PERIODS:
            out += [f"### {group}-direction replacements: {name}", ""]
            rows = []
            for r in report["directionRows"]:
                if r["direction"] != group or r["period"] != pkey:
                    continue
                o, k = r["original"], r["replacement"]
                rows.append([r["date"], ", ".join(r["labels"]), f"{o['entryTime'][:5]} {o['side']} {o['shortStrike']:g}",
                             f"{k['entryTime'][:5]} {k['side']} {k['shortStrike']:g}", r["delay"],
                             r["controlOriginal"], r["controlReplacement"], r["candidate"],
                             ", ".join(r["flips"]) or "none", ", ".join(r["otherChanges"]) or "none",
                             _f(r["spxMovePts"], 2), _f(r["spxMoveEm"]),
                             *(_fact(r["facts"][f]) for f in FACT_FIELDS),
                             _f(r["continued60"], 2), _f(r["continuedClose"], 2)])
            out += _table(["Date", "Experiments", "Original", "Replacement", "Delay", "control scores original",
                           "control scores replacement", "candidate scores replacement", "rules TRUE/FALSE changed",
                           "other rule changes", "SPX move pts", "SPX move EM", *FACT_FIELDS, "continued 60 min pts",
                           "continued close pts"], rows) if rows else ["none", ""]
    return out


def _render_classification(report):
    out = ["## Classification (rules 1-5; pooled unique dates; 60-minute horizon)", ""]
    rows = []
    for c in report["classification"]:
        dev, em, ref = c["contrast"]["dev"]["pts"], c["contrast"]["dev"]["em"], c["contrast"]["ref"]["pts"]
        leave = ", ".join(f"{fam} {s['pos']}/{s['neg']}" for fam, s in c["leave"].items())
        rows.append([c["title"], METRIC_NAMES[c["metric"]], _word(c["claimed"]),
                     f"{dev['pos']}/{dev['neg']}/{dev['tie']}, {_f(dev['medianNonZero'], 2)}",
                     f"{em['pos']}/{em['neg']}/{em['tie']}, {_f(em['medianNonZero'])}",
                     f"{ref['pos']}/{ref['neg']}/{ref['tie']}, {_f(ref['medianNonZero'], 2)}", leave,
                     c["label"], c["reason"]])
    out += _table(["Contrast", "Measure", "claimed sign", "development pts +/-/tie, median non-zero",
                   "development EM +/-/tie, median non-zero", "reference pts +/-/tie, median non-zero",
                   "leave-one-family-out development pts +/-", "Result", "reason"], rows)
    return out


def render(report):
    out = ["# D012 replacement diagnostics", "", "## Inputs", ""]
    out += _table(["Run", "Family", "Run ID", "File"], [list(row) for row in report["inputs"]])
    out += [f"Raw candles: {report['rawDir']}", ""]
    p = report["parity"]
    out += [f"Parity summary: {p['runs']} runs, {p['trades']} trades, {p['values']} values checked (the port against "
            f"each run's entry EM, distances at 30/60/120 min, close distance in EM and points and closeOtm; "
            f"tolerance {TOLERANCE:g}, nulls exactly); strikes checked for {p['strikeTrades']} candidate trades.", ""]
    out += ["## Checks", ""]
    out += _table(["Check", "Result", "Detail"], [list(c) for c in report["checks"]])
    out += [f"Checks: {'PASS' if report['ok'] else 'FAIL'}", ""]
    if not report["ok"]:
        out += ["A check failed: no tables are produced."]
        return "\n".join(out) + "\n"
    out += ["## Method notes", ""] + [f"- {n}" for n in report["notes"]] + [""]
    out += ["## F. Sample independence", ""] + _render_units(report) + _render_overlap(report)
    out += ["## E. Three arms per experiment (B = version 3, F = filter only, C = candidate)", "",
            "Events from the run fields: near-strike at 60 minutes, in the money at the close. "
            "C - B = (F - B) + (C - F); replacement exposure = C - F.", ""]
    for lab, arms in report["arms"].items():
        out += [f"### {lab}", ""] + _render_arms(lab, arms)
    out += ["## Contrasts per experiment (pairs, one per date; descriptive)", ""]
    for lab, cset in report["perExperiment"].items():
        for pkey, name, _ in PERIODS:
            out += [f"### {lab}: {name}", ""] + _table(CONTRAST_HEADERS, _contrast_rows(cset, pkey=pkey))
    out += ["## Pooled contrasts (unique dates)", "",
            "complete pairs = distinct replacement records with a complete value; dates = unique dates with a "
            "complete value.", ""]
    for pkey, name, _ in PERIODS:
        out += [f"### {name}", ""] + _table(CONTRAST_HEADERS, _contrast_rows(report["pooled"], pkey=pkey))
    timing = [spec for spec in CONTRASTS if spec[0] == "timing"]
    timing_all = timing + [spec for spec in DESCRIPTIVE_CONTRASTS if spec[0] == "timing-opposite"]
    out += ["## A. Timing (RO - OO, direction held; RO hypothetical)", "",
            "Pooled unique dates, repeated from the tables above (RO hypothetical). Same-direction pairs: RO = RR, so this is the "
            "observed difference (classified below). Opposite-direction pairs: RR - OO = (RO - OO) + (RR - RO); "
            "descriptive, not classified.", ""]
    for pkey, name, _ in PERIODS:
        out += [f"### Timing: {name}", ""] + _table(CONTRAST_HEADERS, _contrast_rows(report["pooled"], timing_all,
                                                                                      pkey))
    out += ["### Timing by delay band (same-direction pairs, RO - OO with RO hypothetical; descriptive)", ""]
    for band in DELAY_BANDS:
        for pkey, name, _ in PERIODS:
            out += [f"Delay {band} min, {name}:", ""]
            out += _table(CONTRAST_HEADERS, _contrast_rows({"timing": report["bands"][band]}, timing, pkey))
    out += _render_counterfactual(report) + _render_decomposition(report) + _render_direction(report)
    out += _render_classification(report)
    return "\n".join(out) + "\n"


# ---------------------------------------------------------------- CLI

def main(argv):
    parser = argparse.ArgumentParser(prog="d012-replacement-diagnostics.py", description=__doc__.split("\n")[0])
    parser.add_argument("--control", required=True)
    parser.add_argument("--candidate", action="append", default=[], metavar="LABEL=FILE")
    parser.add_argument("--raw-dir", required=True)
    try:
        args = parser.parse_args(argv)
    except SystemExit:
        return 2
    try:
        files = {}
        for item in args.candidate:
            lab, sep, path = item.partition("=")
            if not sep or lab not in LABELS:
                raise ValueError(f"--candidate must be LABEL=FILE with LABEL one of {', '.join(LABELS)}: {item!r}")
            if lab in files:
                raise ValueError(f"--candidate {lab} given twice")
            files[lab] = path
        missing = [lab for lab in LABELS if lab not in files]
        if missing:
            raise ValueError(f"missing --candidate for {', '.join(missing)}")
        if not Path(args.raw_dir).is_dir():
            raise ValueError(f"--raw-dir is not a directory: {args.raw_dir}")
        control = cmp.load_run(args.control)
        candidates = {lab: cmp.load_run(files[lab]) for lab in LABELS}
        report = analyse(control, candidates, args.raw_dir, dict(files, control=args.control))
        text = render(report)
    except (OSError, ValueError, KeyError, TypeError) as e:
        print(f"error: {type(e).__name__}: {e}", file=sys.stderr)
        return 2
    print(text)
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
