"""D013 impact counts (read only; outcome-free).

Counts how much of version 3's official run rests on inputs affected by D013a-d: the missing 09:30 bar (exact
emDay, provable bounds, undetermined steps), the market summary as-of status, the previous-close disagreements and
the trading calendar. From the trace it reads only date, time, decision, reason, ruleResults and facts; it never
reads details.trades. No raw file after d10.LAST_DATA_DATE is read.
"""

import argparse
import importlib.util
import json
import math
import statistics
import sys
from collections import Counter, defaultdict
from datetime import date as _date, datetime, timedelta, timezone
from pathlib import Path


def _load(name, filename):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(filename))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


d005 = _load("d005_market_regime", "d005-market-regime.py")
d10 = d005.d10
d12 = d005.d12

FIRST_DATE = "2026-04-01"
OPEN_MINUTE = 9 * 60 + 30
CANDLE_DELAY = 5  # MarketView: a candle is read at T when its label <= T - 5 minutes
LAST_ENTRY = "15:00:00"  # version 3 entryEnd: walls gate entry steps only
EM_UNIT = math.sqrt(390.0 / (252 * 390))
EXHAUSTION_EM = 0.5
EXHAUSTION_MINUTES = 20
OPEN_TOLERANCE = 0.01
PREV_CLOSE_TOLERANCE = 1.0
CATEGORIES = ("USABLE", "LATE", "NO_WALLS", "WRONG_STAMP", "NOT_OBJECT", "NO_TIMESTAMP", "NO_SUMMARY")
WALLS_ONLY = "DATA_INSUFFICIENT: walls=MISSING"

EXPECTED = {
    "files": 148,
    "start935": 77,
    "firstLabels935": [575],  # one missing bar on every 09:35-start day
    "bar930": 71,
    "categories": {"USABLE": 136, "LATE": 0, "NO_WALLS": 0, "WRONG_STAMP": 5, "NOT_OBJECT": 1, "NO_TIMESTAMP": 2,
                   "NO_SUMMARY": 4},
    "wallsSteps": 671, "wallsOnlySteps": 484, "wallsOtherSteps": 187, "wallsDates": 11,
    "disputed": ["2026-04-16", "2026-05-20", "2026-07-28", "2026-08-19", "2026-09-16", "2026-10-02"],
    "holidaysWithoutFile": 5,
    "otherWithoutFile": 17,  # trading days without a raw file; all in the official run's missingDates
}


# ---------- raw-day classification ----------

def engine_candles(raw):
    """(minute of day, candle) for each candle DayData keeps: a parseable time and finite o, h, l, c, vwap."""
    spx = d005._dict(d005._dict(raw, "market_data"), "spx")
    out = []
    for seconds, c in d005._bars(spx):
        if all(d12._num(c, k) is not None for k in ("o", "h", "l", "c", "vwap")):
            out.append((seconds // 60, c))
    return out


def first_label(raw):
    cs = engine_candles(raw)
    return cs[0][0] if cs else None


def official_open(raw):
    spx = d005._dict(d005._dict(raw, "market_data"), "spx")
    return d005._positive(d005._dict(spx, "daily_stats").get("o"))


def _nth_sunday(year, month, n):
    day = _date(year, month, 1)
    day += timedelta(days=(6 - day.weekday()) % 7)
    return day + timedelta(weeks=n - 1)


def ny_time(text):
    """The New York wall-clock time of an ISO time with an offset (US rule since 2007), else None."""
    if not isinstance(text, str):
        return None
    if len(text) < 19 or text[10] != "T" or text != text.strip():
        return None  # OffsetDateTime.parse needs the extended ISO form with a T separator
    try:
        t = datetime.fromisoformat(text)
    except ValueError:
        return None
    if t.tzinfo is None:
        return None
    utc = t.astimezone(timezone.utc)
    start = datetime.combine(_nth_sunday(utc.year, 3, 2), datetime.min.time(), timezone.utc) + timedelta(hours=7)
    end = datetime.combine(_nth_sunday(utc.year, 11, 1), datetime.min.time(), timezone.utc) + timedelta(hours=6)
    offset = -4 if start <= utc < end else -5
    return utc.astimezone(timezone(timedelta(hours=offset)))


def summary_category(raw, date):
    """The engine's view of the morning summary of a file (see CATEGORIES)."""
    summary = raw.get("market_summary") if isinstance(raw, dict) else None
    if summary is None:
        return "NO_SUMMARY"
    if not isinstance(summary, dict):
        return "NOT_OBJECT"
    local = ny_time(summary.get("timestamp"))
    if local is None:
        return "NO_TIMESTAMP"
    clock = local.strftime("%H:%M:%S")
    if local.date().isoformat() != date or clock > LAST_ENTRY:
        return "WRONG_STAMP"
    if clock > "10:00:00":
        return "LATE"
    gex = d005._dict(summary, "gex_data")
    if d005._finite(gex.get("call_wall")) is None or d005._finite(gex.get("put_wall")) is None:
        return "NO_WALLS"
    return "USABLE"


def prev_close_disputed(raw_dir, date, raw):
    """True when previous_day.spx.close differs from the previous session's daily_stats.price by more than 1.0;
    None when either value or the previous file is missing."""
    summary = raw.get("market_summary") if isinstance(raw, dict) else None
    close = d005._finite(d005._dict(d005._dict(summary, "previous_day"), "spx").get("close"))
    if close is None:
        return None
    prev = d005.prev_session(date)
    if prev < FIRST_DATE:
        return None
    try:
        prev_raw = d005.load_raw(raw_dir, prev)
    except (OSError, ValueError):
        return None
    price = d005._finite(d005._dict(d005._dict(d005._dict(prev_raw, "market_data"), "spx"), "daily_stats")
                        .get("price"))
    if price is None:
        return None
    return abs(price - close) > PREV_CLOSE_TOLERANCE


# ---------- D013a step classification ----------

def _minute(time_text):
    seconds = d12._candle_time(time_text)
    if seconds is None:
        raise ValueError(f"not a time: {time_text!r}")
    return seconds // 60


def last_read_label(raw, time_text):
    """Label (minute) of the last engine candle read at step T, or None."""
    cutoff = _minute(time_text) - CANDLE_DELAY
    labels = [x for x, _ in engine_candles(raw) if x <= cutoff]
    return labels[-1] if labels else None


def _num(facts, key):
    return d005._finite(facts.get(key))


def step_class(row, raw):
    """The D013a classification of one trace row of a 09:35-start day; None when the row has no SPX facts."""
    facts = row.get("facts") or {}
    price = _num(facts, "spx")
    if price is None:
        return None
    out = {"emRatio": None, "call": "NOT_EVALUABLE", "put": "NOT_EVALUABLE",
           "vwap": _num(facts, "spxVsVwapPct") is not None}
    o = official_open(raw)
    vix_open = d005._positive(facts.get("vixOpen"))
    high, low = _num(facts, "dayHigh"), _num(facts, "dayLow")
    msh, msl = _num(facts, "minutesSinceHigh"), _num(facts, "minutesSinceLow")
    last = last_read_label(raw, row["time"])
    if None in (o, vix_open, high, low, msh, msl, last):
        return out
    em_new = o * vix_open / 100 * EM_UNIT
    em_old = d005._positive(facts.get("emDay"))
    out["emRatio"] = em_new / em_old if em_old is not None else None
    first = first_label(raw)
    # the missing bars run from 09:30 to the bar before the first valid one; a new extreme in any of them is at
    # least (first - 5) minutes old at the last read candle
    since_missing = last - (first - CANDLE_DELAY)
    msh_lo = since_missing if o > high else msh
    msl_lo = since_missing if o < low else msl
    rally_lo = (price - min(low, o)) / em_new
    drop_lo = (max(high, o) - price) / em_new
    proven = "PROVABLY_TRUE"
    out["call"] = proven if rally_lo >= EXHAUSTION_EM and msh_lo >= EXHAUSTION_MINUTES else "UNDETERMINED"
    out["put"] = proven if drop_lo >= EXHAUSTION_EM and msl_lo >= EXHAUSTION_MINUTES else "UNDETERMINED"
    return out


# ---------- analysis ----------

def _weekdays(first, last):
    day, end = _date.fromisoformat(first), _date.fromisoformat(last)
    while day <= end:
        if day.weekday() < 5:
            yield day.isoformat()
        day += timedelta(days=1)


def _read_candles(raw, time_text):
    cutoff = _minute(time_text) - CANDLE_DELAY
    return [c for x, c in engine_candles(raw) if x <= cutoff]


def _parity(rows_by_date, raws):
    problems = []
    for date, rows in sorted(rows_by_date.items()):
        raw = raws.get(date)
        if raw is None:
            problems.append(f"{date}: trace rows but no raw file")
            continue
        cs = engine_candles(raw)
        for row in rows:
            facts = row.get("facts") or {}
            read = _read_candles(raw, row["time"])
            pairs = [("spxOpen", cs[0][1]["o"] if cs else None),
                     ("dayHigh", max((c["h"] for c in read), default=None)),
                     ("dayLow", min((c["l"] for c in read), default=None))]
            for key, value in pairs:
                fact = _num(facts, key)
                if fact is not None and (value is None or abs(fact - float(value)) > 1e-9):
                    problems.append(f"{date} {row['time']} {key}: trace {fact}, raw {value}")
    return problems


def _scored(row):
    """An entry step where the scores decided: an entry, or a no-trade below the threshold."""
    return row.get("decision") == "OPEN" or (row.get("reason") or "").startswith("BELOW_THRESHOLD")


def analyse(run, raw_dir, expected=None, first=None, last=None):
    """The D013 counts and their checks. Reads the trace (date, time, decision, reason, ruleResults, facts), the
    manifest's missingDates and the raw files of the range; never details.trades."""
    expected = EXPECTED if expected is None else expected
    first = FIRST_DATE if first is None else first
    last = d10.LAST_DATA_DATE if last is None else last
    if last > d10.LAST_DATA_DATE:
        raise d10.ReadGuardError(f"range ends {last}, after {d10.LAST_DATA_DATE}")
    del d10.READ_DATES[:]
    check = d12._check
    checks = []

    weekdays = list(_weekdays(first, last))
    raws, closed = {}, []
    for date in weekdays:
        if not Path(raw_dir, f"{date}.json").is_file():
            continue
        raw = d005.load_raw(raw_dir, date)
        if raw.get("session") == "closed":
            closed.append(date)
        else:
            raws[date] = raw
    holidays = sorted(x for x in d005.HOLIDAYS if first <= x <= last)
    no_file = [x for x in weekdays if x not in raws and x not in closed]
    holidays_without = [x for x in no_file if x in holidays]
    other_without = [x for x in no_file if x not in holidays]

    trace = run["details"]["trace"]
    rows_by_date = defaultdict(list)
    late_rows = []
    for row in trace:
        if row["date"] > last:
            late_rows.append(row["date"])
        elif row["date"] >= first:
            rows_by_date[row["date"]].append(row)

    # D013a
    starts = {date: first_label(raw) for date, raw in raws.items()}
    no_candles = sorted(d for d, s in starts.items() if s is None)
    days935 = sorted(d for d, s in starts.items() if s is not None and s != OPEN_MINUTE)
    days930 = sorted(d for d, s in starts.items() if s == OPEN_MINUTE)
    open_problems = []
    for date in days930:
        o, bar = official_open(raws[date]), engine_candles(raws[date])[0][1]["o"]
        if o is None or abs(o - float(bar)) > OPEN_TOLERANCE:
            open_problems.append(f"{date}: daily_stats.o {o}, 09:30 o {bar}")
    decisions, call, put, vwap = Counter(), Counter(), Counter(), Counter()
    no_spx, entries, scored, ratios = 0, 0, 0, {}
    for date in days935:
        for row in rows_by_date.get(date, []):
            decisions[row.get("decision")] += 1
            entries += row.get("decision") == "OPEN"
            if not _scored(row):
                continue
            scored += 1
            out = step_class(row, raws[date])
            if out is None:
                no_spx += 1
                continue
            rules = row.get("ruleResults") or {}
            call[(rules.get("call-up-exhaustion", "ABSENT"), out["call"])] += 1
            put[(rules.get("put-down-exhaustion", "ABSENT"), out["put"])] += 1
            if out["vwap"]:
                for name in ("call-below-vwap", "put-above-vwap"):
                    vwap[(name, rules.get(name, "ABSENT"))] += 1
            if out["emRatio"] is not None:
                ratios.setdefault(date, out["emRatio"])
    shifts = [abs(r - 1) * 100 for r in ratios.values()]
    d013a = {"days": days935, "bar930": days930, "noCandles": no_candles, "decisions": dict(decisions),
             "entries": entries, "scored": scored, "noSpx": no_spx, "call": call, "put": put, "vwap": vwap, "emDays": len(ratios),
             "emShiftMedianPct": statistics.median(shifts) if shifts else None,
             "emShiftMaxPct": max(shifts) if shifts else None}

    # D013b
    categories = {c: [] for c in CATEGORIES}
    for date, raw in raws.items():
        categories[summary_category(raw, date)].append(date)
    walls = {}
    for date, rows in rows_by_date.items():
        for row in rows:
            reason = row.get("reason") or ""
            if reason.startswith("DATA_INSUFFICIENT") and "walls=MISSING" in reason:
                only, other = walls.get(date, (0, 0))
                walls[date] = (only + 1, other) if reason == WALLS_ONLY else (only, other + 1)
    not_usable = sorted(d for c, ds in categories.items() if c != "USABLE" for d in ds)
    d013b = {"categories": categories, "walls": dict(sorted(walls.items())),
             "noTrace": [d for d in not_usable if d not in rows_by_date]}

    # D013c
    disputed = sorted(d for d, raw in raws.items() if prev_close_disputed(raw_dir, d, raw))
    d013c = {"dates": disputed, "rows": {d: len(rows_by_date.get(d, [])) for d in disputed}}

    d013d = {"weekdays": len(weekdays), "files": len(raws), "closed": closed, "holidays": holidays,
             "holidaysWithoutFile": holidays_without, "otherWithoutFile": other_without,
             "manifestMissing": list((run.get("manifest") or {}).get("missingDates") or [])}

    def equal(name, got, want):
        checks.append(check(name, [] if got == want else [f"got {got}, expected {want}"], f"{got}"))

    checks.append(check("data range", [f"trace row on {x}, after {last}" for x in sorted(set(late_rows))],
                        f"trace and raw files within {first}..{last}"))
    equal("trading-day files", len(raws), expected["files"])
    equal("09:35-start days", len(days935), expected["start935"])
    equal("09:30-bar days", len(days930), expected["bar930"])
    checks.append(check("days without engine candles", no_candles, "none"))
    equal("first candle of 09:35-start days", sorted({starts[x] for x in days935}),
          expected.get("firstLabels935", sorted({starts[x] for x in days935})))
    checks.append(check("official open = 09:30 open", open_problems, f"{len(days930)} days agree"))
    equal("summary categories", {c: len(v) for c, v in categories.items()}, expected["categories"])
    only = sum(x for x, _ in walls.values())
    other = sum(y for _, y in walls.values())
    equal("walls-missing steps (only, other, total, dates)", (only, other, only + other, len(walls)),
          (expected["wallsOnlySteps"], expected["wallsOtherSteps"], expected["wallsSteps"], expected["wallsDates"]))
    equal("walls-missing dates = non-USABLE dates with trace", sorted(walls),
          [d for d in not_usable if d in rows_by_date])
    equal("previous-close disagreements", disputed, expected["disputed"])
    equal("holidays without a file", len(holidays_without), expected["holidaysWithoutFile"])
    equal("other weekdays without a file", len(other_without), expected["otherWithoutFile"])
    manifest_missing = set(d013d["manifestMissing"])
    checks.append(check("weekdays without a file are in the manifest missingDates",
                        [x for x in no_file if x not in manifest_missing],
                        f"{len(no_file)} weekdays without a file, all listed"))
    checks.append(check("trace parity (spxOpen, dayHigh, dayLow)", _parity(rows_by_date, raws),
                        f"{sum(len(r) for r in rows_by_date.values())} rows"))
    checks.append(check("raw files read", [x for x in sorted(set(d10.READ_DATES)) if x > d10.LAST_DATA_DATE],
                        f"{len(set(d10.READ_DATES))} dates read, none after {d10.LAST_DATA_DATE}"))
    ok = all(status == "PASS" for _, status, _ in checks)
    return {"ok": ok, "checks": checks, "first": first, "last": last,
            "d013a": d013a, "d013b": d013b, "d013c": d013c, "d013d": d013d}


# ---------- report ----------

def _short(dates):
    return ", ".join(d[5:] for d in dates) if dates else "none"


def _pct(x):
    return "-" if x is None else f"{x:.3f} %"


def _rule_table(lines, title, counter):
    lines += [f"**{title}** (rows by original result and corrected status):", "",
              "| Original | PROVABLY_TRUE | UNDETERMINED | NOT_EVALUABLE |", "|---|---|---|---|"]
    for orig in sorted({o for o, _ in counter}):
        cells = " | ".join(str(counter.get((orig, s), 0)) for s in ("PROVABLY_TRUE", "UNDETERMINED", "NOT_EVALUABLE"))
        lines.append(f"| {orig} | {cells} |")
    lines.append("")


def render(report):
    lines = ["# D013 impact counts", "",
             f"Range {report['first']}..{report['last']}. Outcome-free: no trade outcome is read.", "",
             "## Checks", "", "| Check | Status | Detail |", "|---|---|---|"]
    lines += [f"| {n} | {s} | {d} |" for n, s, d in report["checks"]]
    lines.append("")
    if not report["ok"]:
        lines.append("A check failed; no tables are printed.")
        return "\n".join(lines)
    a, b, c, d = report["d013a"], report["d013b"], report["d013c"], report["d013d"]
    decisions = ", ".join(f"{k} {v}" for k, v in sorted(a["decisions"].items()))
    lines += ["## D013a - missing 09:30 bar", "",
              f"- 09:35-start days: {len(a['days'])}; days with a 09:30 bar: {len(a['bar930'])}.",
              f"- Version 3 trace rows on 09:35-start days: {sum(a['decisions'].values())} ({decisions}); entries "
              f"(OPEN) among them: {a['entries']}.",
              f"- The rule tables below count only the {a['scored']} scored entry steps (OPEN or "
              f"BELOW_THRESHOLD), where the scores decided; rows without SPX facts among them: {a['noSpx']}.",
              f"- **Exact:** emDay with the official open on {a['emDays']} days; |change| median "
              f"{_pct(a['emShiftMedianPct'])}, max {_pct(a['emShiftMaxPct'])}.",
              "- **Bounds:** corrected day high >= max(observed high, O); corrected day low <= min(observed low, O). "
              "The open is not the bar's high or low.",
              "- **Undetermined:** the missing bar's extremes are unbounded, and every version 3 step is at 10:00 or "
              "later (at least 20 minutes after the missing bar), so a corrected exhaustion rule can be proven TRUE "
              "but never FALSE. UNDETERMINED rows are counted, not estimated.", ""]
    _rule_table(lines, "call-up-exhaustion", a["call"])
    _rule_table(lines, "put-down-exhaustion", a["put"])
    lines += ["**VWAP rules** (UNDETERMINED until the collector documents the VWAP start; rows by original result):",
              "", "| Rule | Original | Rows |", "|---|---|---|"]
    lines += [f"| {r} | {o} | {n} |" for (r, o), n in sorted(a["vwap"].items())]
    lines += ["", "## D013b - market summary as of the morning", "", "| Category | Dates | Count |", "|---|---|---|"]
    lines += [f"| {k} | {'-' if k == 'USABLE' else _short(sorted(v))} | {len(v)} |"
              for k, v in b["categories"].items()]
    only = sum(x for x, _ in b["walls"].values())
    other = sum(y for _, y in b["walls"].values())
    lines += ["", "Entry-window steps with walls MISSING (walls are a required entry input):", "",
              "| Date | Walls only | With another input |", "|---|---|---|"]
    lines += [f"| {k} | {x} | {y} |" for k, (x, y) in b["walls"].items()]
    rows_c = ", ".join(f"{k[5:]} {v}" for k, v in c["rows"].items()) or "none"
    lines += [f"| Total | {only} | {other} |", "",
              f"Non-usable dates without trace rows: {_short(b['noTrace'])}. These steps are the affected range, "
              "not the steps that would trade after a repair.", "",
              "## D013c - previous close", "",
              f"Dates where `previous_day.spx.close` differs from the previous session's close by more than 1 point: "
              f"{_short(c['dates'])} ({len(c['dates'])}). Trace rows on them: {rows_c}. Version 3 does not read "
              "`previous_day`.", "",
              "## D013d - calendar", "",
              f"- Weekdays in range: {d['weekdays']}; trading-day files: {d['files']}; closed-session files: "
              f"{len(d['closed'])}.",
              f"- Listed holidays without a file: {_short(d['holidaysWithoutFile'])}; other weekdays without a file: "
              f"{_short(d['otherWithoutFile'])}.",
              f"- Run manifest missingDates: {_short(d['manifestMissing'])}."]
    return "\n".join(lines)


def main(argv):
    parser = argparse.ArgumentParser(prog="d013-impact-counts.py", description=__doc__.split("\n")[0])
    parser.add_argument("--control", required=True)
    parser.add_argument("--raw-dir", required=True)
    try:
        args = parser.parse_args(argv)
    except SystemExit as e:
        return 0 if e.code == 0 else 2
    try:
        if not Path(args.raw_dir).is_dir():
            raise ValueError(f"--raw-dir is not a directory: {args.raw_dir}")
        with open(args.control, encoding="utf-8") as f:
            run = json.load(f)
        report = analyse(run, args.raw_dir)
        text = render(report)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, d10.ReadGuardError) as e:
        print(f"error: {type(e).__name__}: {e}", file=sys.stderr)
        return 2
    print(text)
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
