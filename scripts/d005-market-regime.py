"""D005 market-regime diagnostic, stage A (read only).

Raw inputs, facts F1-F4, the previous-session cross-check and coverage; cuts, flags, binding counts, the H and
version 3 samples, the K1 criteria, selection, the reference check and sensitivity; the checks, the Markdown report
and the CLI (--preview: counts only; no outcome is computed; the raw files are read only for the session open, the
09:55 close and the previous-session inputs). No raw file after d10.LAST_DATA_DATE is read.
"""

import argparse
import importlib.util
import json
import math
import re
import statistics
import sys
from datetime import date as _date, timedelta
from fractions import Fraction
from pathlib import Path


def _load(name, filename):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(filename))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


d10 = _load("d010_realized_volatility", "d010-realized-volatility.py")
d12 = d10.d12

HOLIDAYS = {"2026-04-03", "2026-05-25", "2026-06-19", "2026-07-03", "2026-09-07", "2026-11-26"}
OPEN_TOLERANCE = 0.01  # the two open sources agree within this
CROSS_CHECK_TOLERANCE = 1.0
FACTS = ("F1", "F2", "F3", "F4")
PERIOD_KEYS = ("dev", "ref")

EXPECTED_COVERAGE = {"dev": {"F1": 83, "F2": 91, "F3": 83, "F4": 82}, "ref": {"F1": 51, "F2": 51, "F3": 51, "F4": 50}}
EXPECTED_DISPUTED = {"2026-04-16", "2026-05-20", "2026-07-28", "2026-09-16", "2026-10-02"}

_RAW_NAME = re.compile(r"^(2026-\d{2}-\d{2})\.json$")
_OPEN_BAR = 9 * 3600 + 30 * 60
_BAR_955 = 9 * 3600 + 55 * 60
PREVIEW_NOTE = ("no outcome is computed; the raw files are read only for the session open, the 09:55 close and the "
                "previous-session inputs")


def _finite(value):
    """A finite JSON number (not a boolean), else None."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    value = float(value)
    return value if math.isfinite(value) else None


def _positive(value):
    value = _finite(value)
    return value if value is not None and value > 0 else None


class RawFile(dict):
    """A parsed raw file that remembers its date (the as-of check compares the summary stamp with it)."""
    date = None


def load_raw(raw_dir, date):
    """The parsed raw file of the date. ReadGuardError after the last data date, OSError when missing."""
    if date > d10.LAST_DATA_DATE:
        raise d10.ReadGuardError(f"{date} is after {d10.LAST_DATA_DATE}: its raw file must not be read")
    d10.READ_DATES.append(date)
    with open(Path(raw_dir, f"{date}.json"), encoding="utf-8") as f:
        content = json.load(f)
    raw = RawFile(content if isinstance(content, dict) else {})
    raw.date = date
    return raw


def _dict(value, key):
    child = value.get(key) if isinstance(value, dict) else None
    return child if isinstance(child, dict) else {}


def _bars(spx):
    """(seconds, candle dict) for each dict candle with a parseable time; the values are not checked here (callers
    check the fields they use)."""
    raw = spx.get("candles_5m")
    out = []
    for c in raw if isinstance(raw, list) else []:
        if not isinstance(c, dict):
            continue
        seconds = d12._candle_time(c.get("t"))
        if seconds is not None:
            out.append((seconds, c))
    return out


def _as_of(raw, date):
    """The market_summary when it is a dict stamped on the file date at or before 10:00, else None."""
    summary = raw.get("market_summary")
    if not isinstance(summary, dict):
        return None
    stamp = summary.get("timestamp")
    if not isinstance(stamp, str) or len(stamp) < 16 or stamp[:10] != date or stamp[11:16] > "10:00":
        return None
    return summary


def day_inputs(raw, date=None):
    """The facts' raw inputs of one day's parsed file. The previous-session values need the as-of check."""
    date = date if date is not None else getattr(raw, "date", None)
    spx = _dict(_dict(raw, "market_data"), "spx")
    bars = _bars(spx)
    bar930 = next((_positive(c.get("o")) for s, c in bars if s == _OPEN_BAR and _positive(c.get("o")) is not None),
                  None)
    daily_open = _positive(_dict(spx, "daily_stats").get("o"))
    close955 = None
    for s, c in bars:
        if s != _BAR_955:
            continue
        o, h, l, cl, vwap = (d12._num(c, k) for k in ("o", "h", "l", "c", "vwap"))
        if None not in (o, h, l, cl, vwap) and d10.valid_bar(("09:55", h, l, cl)):
            close955 = cl
            break
    if bar930 is not None:
        opening, source = bar930, "bar"
    elif daily_open is not None:
        opening, source = daily_open, "daily_stats"
    else:
        opening, source = None, None
    summary = _as_of(raw, date)
    previous = _dict(summary, "previous_day") if summary is not None else {}
    prev_spx = _dict(previous, "spx")
    return {"open": opening, "openSource": source, "bar930Open": bar930, "dailyOpen": daily_open,
            "close955": close955, "asOf": summary is not None,
            "prevClose": _finite(prev_spx.get("close")), "prevHigh": _finite(prev_spx.get("daily_high")),
            "prevLow": _finite(prev_spx.get("daily_low")), "prevVix": _finite(previous.get("vix"))}


def prev_session(date):
    """The prior weekday that is not a listed holiday."""
    day = _date.fromisoformat(date)
    while True:
        day -= timedelta(days=1)
        text = day.isoformat()
        if day.weekday() < 5 and text not in HOLIDAYS:
            return text


def cross_check_failed(raw_dir, date, prev_close):
    """True when the previous session's own close differs from prev_close by more than 1.0; None when unknown."""
    if prev_close is None:
        return None
    try:
        raw = load_raw(raw_dir, prev_session(date))
    except (OSError, ValueError):
        return None
    price = _finite(_dict(_dict(_dict(raw, "market_data"), "spx"), "daily_stats").get("price"))
    if price is None:
        return None
    return abs(price - prev_close) > CROSS_CHECK_TOLERANCE


def facts_of(inputs, row):
    """F1..F4 from the day's inputs and the 10:00 trace row (None when the row is missing)."""
    facts = {key: None for key in FACTS}
    if row is None:
        return facts
    row_facts = row.get("facts") if isinstance(row.get("facts"), dict) else {}
    em, vix = _positive(row_facts.get("emDay")), _positive(row_facts.get("vix"))
    opening, prev_close = inputs.get("open"), inputs.get("prevClose")
    if em is not None:
        if opening is not None and prev_close is not None:
            facts["F1"] = (opening - prev_close) / em
        if opening is not None and inputs.get("close955") is not None:
            facts["F2"] = (inputs["close955"] - opening) / em
        if inputs.get("prevHigh") is not None and inputs.get("prevLow") is not None:
            facts["F3"] = (inputs["prevHigh"] - inputs["prevLow"]) / em
    prev_vix = inputs.get("prevVix")
    if vix is not None and prev_vix is not None and prev_vix > 0:
        facts["F4"] = vix / prev_vix - 1
    return facts


def _ten_rows(run):
    rows = {}
    trace = run.get("details", {}).get("trace") if isinstance(run, dict) else None
    for row in trace if isinstance(trace, list) else []:
        time = row.get("time")
        if isinstance(time, str) and time[:5] == "10:00" and isinstance(row.get("date"), str):
            rows.setdefault(row["date"], row)
    return rows


def day_facts(run, raw_dir):
    """Facts for every raw file date in the two periods (closed sessions skipped, nothing after the last data date)."""
    rows = _ten_rows(run)
    dates = []
    for path in Path(raw_dir).iterdir():
        match = _RAW_NAME.match(path.name)
        if match and match.group(1) <= d10.LAST_DATA_DATE and d10.period_of(match.group(1)) is not None:
            dates.append(match.group(1))
    out = {}
    for date in sorted(dates):
        raw = load_raw(raw_dir, date)
        if raw.get("session") == "closed":
            continue
        inputs = day_inputs(raw)
        facts = facts_of(inputs, rows.get(date))
        failed = cross_check_failed(raw_dir, date, inputs["prevClose"]) if facts["F1"] is not None else None
        bar, daily = inputs["bar930Open"], inputs["dailyOpen"]
        out[date] = {"period": d10.period_of(date), **facts, "disputed": failed is True,
                     "openMismatch": bar is not None and daily is not None and abs(bar - daily) > OPEN_TOLERANCE}
    return out


def coverage(facts_by_date):
    """Per period, the number of dates where each fact is defined."""
    counts = {key: {fact: 0 for fact in FACTS} for key in PERIOD_KEYS}
    for record in facts_by_date.values():
        for fact in FACTS:
            if record[fact] is not None:
                counts[record["period"]][fact] += 1
    return counts


# ---------------------------------------------------------------- cuts and flags

K1_VARIANTS = ("K1-gap", "K1-range", "K1-vix")
K2_VARIANTS = ("K2-call", "K2-put")
VARIANTS = K1_VARIANTS + K2_VARIANTS
VETOED_SIDE = {"K2-call": "CALL", "K2-put": "PUT"}
TIE_ORDER = ("K1-vix", "K1-range", "K1-gap", "K2-put", "K2-call")

MIN_FLAGGED_DATES = 12
MIN_FLAGGED_TRADES = 8
BREACH_RATIO = 2
MIN_FLAGGED_BREACHES_IF_UNFLAGGED_ZERO = 3
MIN_REF_FLAGGED_DATES = 6

# (evaluable dates, flagged dates, version 3 trades on flagged dates; K2: vetoed side only), development
EXPECTED_DEV_BINDING = {"K1-gap": (83, 28, 21), "K1-range": (83, 28, 23), "K1-vix": (82, 27, 26),
                        "K2-call": (83, 16, 5), "K2-put": (83, 10, 5)}

SIDE_GROUPS = ("ALL", "CALL", "PUT")


def cuts_of(facts_by_date):
    """The cuts from development dates only (d10.tercile_cuts): the upper cut of |F1|, F3 and F4; both F2 cuts.
    A cut is None when fewer than two development values exist."""
    dev = [r for r in facts_by_date.values() if r["period"] == "dev"]

    def values(fact, transform=lambda v: v):
        return [transform(r[fact]) for r in dev if r[fact] is not None]

    def upper(cuts):
        return None if cuts is None else cuts[1]

    return {"F1": upper(d10.tercile_cuts(values("F1", abs))), "F2": d10.tercile_cuts(values("F2")),
            "F3": upper(d10.tercile_cuts(values("F3"))), "F4": upper(d10.tercile_cuts(values("F4")))}


def flag(variant, facts, cuts):
    """True when the variant flags the day (strictly beyond its cut), False when not, None when not evaluable."""
    f1, f2 = facts.get("F1"), facts.get("F2")
    if variant == "K1-gap":
        return None if f1 is None or cuts["F1"] is None else abs(f1) > cuts["F1"]
    if variant == "K1-range":
        return None if facts.get("F3") is None or cuts["F3"] is None else facts["F3"] > cuts["F3"]
    if variant == "K1-vix":
        return None if facts.get("F4") is None or cuts["F4"] is None else facts["F4"] > cuts["F4"]
    if variant in K2_VARIANTS:
        if f1 is None or f2 is None or cuts["F2"] is None:
            return None
        lower, upper = cuts["F2"]
        return f1 > 0 and f2 > upper if variant == "K2-call" else f1 < 0 and f2 < lower
    raise ValueError(f"unknown variant {variant}")


def _flags(variant, facts_by_date, cuts, period, exclude):
    """{date: flag} for the period's dates not excluded."""
    return {d: flag(variant, r, cuts) for d, r in facts_by_date.items() if r["period"] == period and d not in exclude}


def binding_counts(run, facts_by_date, cuts, period, exclude=()):
    """Per variant (evaluable dates, flagged dates, version 3 trades on flagged dates). K2 counts only the trades on
    the vetoed side. Counts only: no outcome is read."""
    exclude = set(exclude)
    trades = [t for t in run["details"]["trades"] if t["date"] not in exclude]
    out = {}
    for variant in VARIANTS:
        flags = _flags(variant, facts_by_date, cuts, period, exclude)
        flagged = {d for d, f in flags.items() if f is True}
        side = VETOED_SIDE.get(variant)
        n_trades = sum(t["date"] in flagged and (side is None or t["side"] == side) for t in trades)
        out[variant] = (sum(f is not None for f in flags.values()), len(flagged), n_trades)
    return out


# ---------------------------------------------------------------- samples

def v3_units(run, raw_dir):
    """All version 3 trades in the periods, one unit each via d10._unit: full_horizon from the trade's spxAtEntry
    and entryEmPts, d12.measures from entryFacts.spx and .vix. A trade without a positive entry spx/vix keeps its
    horizon fields and gets near60 None. Returns (units, exclusions) with exclusions {(reason, slot, period): n};
    reasons "outside periods", "invalid spxAtEntry", "raw candles not readable"."""
    units, exclusions, cache = [], {}, {}
    for t in run["details"]["trades"]:
        slot, period = t["entryTime"][:5], d10.period_of(t["date"])
        if period is None:
            d10._count(exclusions, "outside periods", slot, period)
            continue
        if not d10._positive(t.get("spxAtEntry")):
            d10._count(exclusions, "invalid spxAtEntry", slot, period)
            continue
        candles = d10._day_candles(cache, raw_dir, t["date"])
        if isinstance(candles, Exception):
            d10._count(exclusions, "raw candles not readable", slot, period)
            continue
        facts = t.get("entryFacts") if isinstance(t.get("entryFacts"), dict) else {}
        spx, vix = facts.get("spx"), facts.get("vix")
        measured = d10._positive(spx) and d10._positive(vix)
        em_pts = t["entryEmPts"] if d10._positive(t.get("entryEmPts")) else math.nan
        # _unit's measures use the horizon spx; with vix 0 their EM is undefined, so near60 is None
        u = d10._unit(t["date"], period, slot, t["side"], t["entryTime"], None, facts.get("realizedVol30m"),
                      vix if measured else 0.0, t["shortStrike"], t["spxAtEntry"], em_pts, candles)
        if measured:
            u.update(d10.measures(candles, t["entryTime"], t["side"], t["shortStrike"], spx, vix))
        else:
            u["vix"], u["near60"] = (vix if d10._positive(vix) else None), None
        units.append(u)
    return units, exclusions


# ---------------------------------------------------------------- statistics and criteria (K1 only)

def _breach(units):
    """(breaches, complete units): complete True and breached True/False only."""
    done = [u for u in units if u.get("complete") is True and u.get("breached") in (True, False)]
    return sum(u["breached"] is True for u in done), len(done)


def _near60(units):
    seen = [u for u in units if u.get("near60") is not None]
    return sum(u["near60"] is True for u in seen), len(seen)


def _h_counts(units):
    """(units, incomplete units): incomplete are the units not in the breach rate."""
    return len(units), len(units) - _breach(units)[1]


def _v3_counts(units):
    """All units, units without a complete path (not in the breach rate), units without a near60 value."""
    return {"units": len(units), "noBreach": len(units) - _breach(units)[1], "noNear60": len(units) - _near60(units)[1]}


def _median_pts(units):
    values = [u["minDistPts"] for u in units if u.get("complete") is True and u.get("minDistPts") is not None]
    return statistics.median(values) if values else None


def k1_stats(variant, h_units, v3, facts_by_date, cuts, period, exclude=()):
    """The K1 variant's statistics for one period. Dates whose flag is None (or without facts) are in neither group
    and are counted in not_evaluable_dates; excluded dates are left out everywhere."""
    if variant not in K1_VARIANTS:
        raise ValueError(f"k1_stats handles the K1 variants only, not {variant}")
    exclude = set(exclude)
    flags = _flags(variant, facts_by_date, cuts, period, exclude)
    h_units = [u for u in h_units if u["period"] == period and u["date"] not in exclude]
    v3 = [u for u in v3 if u["period"] == period and u["date"] not in exclude]
    unit_dates = {u["date"] for u in h_units + v3}
    not_evaluable = {d for d, f in flags.items() if f is None} | {d for d in unit_dates if d not in flags}
    h_groups = {"flagged": [u for u in h_units if flags.get(u["date"]) is True],
                "unflagged": [u for u in h_units if flags.get(u["date"]) is False]}
    v3_groups = {"flagged": [u for u in v3 if flags.get(u["date"]) is True],
                 "other": [u for u in v3 if flags.get(u["date"]) is False]}

    def by_side(fn, us):
        return {"ALL": fn(us), "CALL": fn([u for u in us if u["side"] == "CALL"]),
                "PUT": fn([u for u in us if u["side"] == "PUT"])}

    return {
        "flagged_dates": sum(f is True for f in flags.values()),
        "evaluable_dates": sum(f is not None for f in flags.values()),
        "not_evaluable_dates": len(not_evaluable),
        "flagged_trades": len(v3_groups["flagged"]),
        "h": {g: by_side(_breach, us) for g, us in h_groups.items()},
        "h_units": {g: by_side(_h_counts, us) for g, us in h_groups.items()},
        "h_median_pts": {g: _median_pts(us) for g, us in h_groups.items()},
        "v3": {g: {"breach": _breach(us), "near60": _near60(us)} for g, us in v3_groups.items()},
        "v3_units": {g: _v3_counts(us) for g, us in v3_groups.items()},
    }


def _rate(pair):
    """The exact rate of (events, n), None when n == 0."""
    events, n = pair
    return Fraction(events, n) if n else None


def _higher(a, b):
    """a's rate > b's rate; an undefined rate is never higher."""
    ra, rb = _rate(a), _rate(b)
    return ra is not None and rb is not None and ra > rb


def classify_k1(stats):
    """(result, reason): INSUFFICIENT, NOT SUPPORTED, SUPPORTED or INCONCLUSIVE, the first matching row deciding."""
    h_f, h_u = stats["h"]["flagged"], stats["h"]["unflagged"]
    if stats["flagged_dates"] < MIN_FLAGGED_DATES:
        return "INSUFFICIENT", f"flagged dates {stats['flagged_dates']} < {MIN_FLAGGED_DATES}"
    if stats["flagged_trades"] < MIN_FLAGGED_TRADES:
        return "INSUFFICIENT", f"version 3 trades on flagged dates {stats['flagged_trades']} < {MIN_FLAGGED_TRADES}"
    for group, rates in (("flagged", h_f), ("unflagged", h_u)):
        if rates["ALL"][1] == 0:
            return "INSUFFICIENT", f"no complete H unit in the {group} group"
    if not _higher(h_f["ALL"], h_u["ALL"]):
        return "NOT SUPPORTED", "H flagged breach rate <= unflagged rate"
    (fb, fn), (ub, un) = h_f["ALL"], h_u["ALL"]
    if ub == 0:
        if fb < MIN_FLAGGED_BREACHES_IF_UNFLAGGED_ZERO:
            return "INCONCLUSIVE", (f"A1: unflagged breaches 0 and flagged breaches {fb} < "
                                    f"{MIN_FLAGGED_BREACHES_IF_UNFLAGGED_ZERO}")
    elif not Fraction(fb, fn) >= BREACH_RATIO * Fraction(ub, un):
        return "INCONCLUSIVE", f"A1: flagged breach rate < {BREACH_RATIO} x unflagged rate"
    for side in ("CALL", "PUT"):
        if not _higher(h_f[side], h_u[side]):
            return "INCONCLUSIVE", f"A1: {side} flagged breach rate not above the unflagged rate (or undefined)"
    med_f, med_u = stats["h_median_pts"]["flagged"], stats["h_median_pts"]["unflagged"]
    if med_f is None or med_u is None or not med_f < med_u:
        return "INCONCLUSIVE", "A2: flagged median minimum distance not below the unflagged median (or undefined)"
    v_f, v_o = stats["v3"]["flagged"], stats["v3"]["other"]
    if not _higher(v_f["breach"], v_o["breach"]):
        return "INCONCLUSIVE", "A3: version 3 flagged breach rate not above the other trades' (or undefined)"
    if not _higher(v_f["near60"], v_o["near60"]):
        return "INCONCLUSIVE", "A3: version 3 flagged near60 rate not above the other trades' (or undefined)"
    return "SUPPORTED", "A1-A3 met"


def risk_difference(stats):
    """The H flagged ALL breach rate minus the unflagged rate (exact)."""
    return _rate(stats["h"]["flagged"]["ALL"]) - _rate(stats["h"]["unflagged"]["ALL"])


def select(dev_stats):
    """The SUPPORTED K1 variant with the largest risk difference (exact ties by TIE_ORDER), or None."""
    supported = [v for v, s in dev_stats.items() if classify_k1(s)[0] == "SUPPORTED"]
    if not supported:
        return None
    return min(supported, key=lambda v: (-risk_difference(dev_stats[v]), TIE_ORDER.index(v)))


def reference_check(stats):
    """(result, reason) of the reference stats computed with the development cuts."""
    if stats["flagged_dates"] < MIN_REF_FLAGGED_DATES:
        return "DEVELOPMENT ONLY", f"flagged reference dates {stats['flagged_dates']} < {MIN_REF_FLAGGED_DATES}"
    for group in ("flagged", "unflagged"):
        if stats["h"][group]["ALL"][1] == 0:
            return "INSUFFICIENT", f"no complete H unit in the {group} reference group"
    if _higher(stats["h"]["flagged"]["ALL"], stats["h"]["unflagged"]["ALL"]):
        return "PASS", "H flagged breach rate > unflagged rate"
    return "FAIL", "H flagged breach rate <= unflagged rate"


def sensitivity(variant, h_units, v3, facts_by_date, cuts):
    """(passed, reason): with the disputed dates removed everywhere and the cuts unchanged, the development stats
    must be SUPPORTED and the reference check must PASS."""
    disputed = {d for d, r in facts_by_date.items() if r.get("disputed")}
    dev = classify_k1(k1_stats(variant, h_units, v3, facts_by_date, cuts, "dev", exclude=disputed))
    ref = reference_check(k1_stats(variant, h_units, v3, facts_by_date, cuts, "ref", exclude=disputed))
    passed = dev[0] == "SUPPORTED" and ref[0] == "PASS"
    return passed, (f"without {len(disputed)} disputed dates: development {dev[0]} ({dev[1]}); "
                    f"reference {ref[0]} ({ref[1]})")


# ---------------------------------------------------------------- analysis

PREVIEW_KEYS = ("cuts", "coverage", "notEvaluable", "disputed", "binding", "hDates")


def h_dates(run, facts_by_date, cuts, period="dev"):
    """Per variant, the flagged dates of the period that have a 10:00 trace row with both candidates (trace only,
    no candles). Rows without a date or time text are skipped."""
    both = set()
    for row in run["details"].get("trace") or []:
        if not isinstance(row, dict) or not isinstance(row.get("date"), str) or not isinstance(row.get("time"), str):
            continue
        cands = row.get("candidates") or {}
        if row["time"][:5] == "10:00" and cands.get("call") is not None and cands.get("put") is not None:
            both.add(row["date"])
    return {v: len({d for d, f in _flags(v, facts_by_date, cuts, period, ()).items() if f is True} & both)
            for v in VARIANTS}


def not_evaluable(facts_by_date, cuts):
    """Per variant and period, the number of dates whose flag is None."""
    return {v: {p: sum(f is None for f in _flags(v, facts_by_date, cuts, p, ()).values()) for p in PERIOD_KEYS}
            for v in VARIANTS}


def h_median_em(variant, h_units, facts_by_date, cuts, period):
    """The median minimum distance in EM of the complete H units, flagged and unflagged."""
    flags = _flags(variant, facts_by_date, cuts, period, ())
    out = {}
    for group, wanted in (("flagged", True), ("unflagged", False)):
        values = [u["minDistEm"] for u in h_units if u["period"] == period and flags.get(u["date"]) is wanted
                  and u.get("complete") is True and u.get("minDistEm") is not None]
        out[group] = statistics.median(values) if values else None
    return out


def safe_risk_difference(stats):
    """risk_difference, or None when either H ALL rate is undefined."""
    h = stats["h"]
    if h["flagged"]["ALL"][1] == 0 or h["unflagged"]["ALL"][1] == 0:
        return None
    return risk_difference(stats)


def _k2_step1(binding):
    return [f"{v}: flagged dates {binding[v][1]}, vetoed-side trades {binding[v][2]} meet step 1"
            for v in K2_VARIANTS if binding[v][1] >= MIN_FLAGGED_DATES and binding[v][2] >= MIN_FLAGGED_TRADES]


def development_run(run):
    """A shallow copy of the run with only development-period trades and trace rows. With --development-only the
    price-path outcomes (and the parity checks that compute them) are built from it, so no reference-period outcome is
    computed (D015 re-scoring: the reference check is the user's decision)."""
    details = dict(run["details"])
    details["trades"] = [t for t in run["details"]["trades"] if d10.period_of(t["date"]) == "dev"]
    details["trace"] = [r for r in run["details"].get("trace") or []
                        if isinstance(r.get("date"), str) and d10.period_of(r["date"]) == "dev"]
    return dict(run, details=details)


def analyse(run, raw_dir, path="", preview=False, development_only=False):
    """The whole report. When a check fails, "ok" is False and the report holds the inputs and the checks only. In
    preview no outcome is computed; the raw files are read only for the session open, the 09:55 close and the
    previous-session inputs."""
    del d10.READ_DATES[:]
    report = {"inputs": [("control", d12.run_name(run), path, len(run["details"]["trades"]),
                          len(run["details"].get("trace") or []))],
              "rawDir": str(raw_dir), "preview": preview, "developmentOnly": development_only, "checks": []}
    checks = report["checks"]
    dates = d10._run_dates(run)
    late = [x for x in dates if x > d10.LAST_DATA_DATE]
    checks.append(d12._check("data range", [f"{x}: after {d10.LAST_DATA_DATE}, its raw file would be needed"
                                            for x in late],
                             f"last trade and trace date {dates[-1] if dates else '-'} <= {d10.LAST_DATA_DATE}"))
    if late:
        report["ok"] = False
        return report
    try:
        _analyse_checked(report, run, raw_dir, preview, development_only)
    except d10.ReadGuardError as e:
        checks.append(d12._check("raw files read", [str(e)], ""))
        report["ok"] = False
    if not report["ok"]:
        for key in PREVIEW_KEYS + ("stageA",):
            report.pop(key, None)
    return report


def _analyse_checked(report, run, raw_dir, preview, development_only=False):
    checks = report["checks"]
    name = d12.run_name(run)
    outcome_run = development_run(run) if development_only else run
    n_trades = len(outcome_run["details"]["trades"])
    if preview:
        checks.append((f"parity trades ({name})", "SKIP", f"preview: {PREVIEW_NOTE}"))
        checks.append((f"parity measures ({name})", "SKIP", f"preview: {PREVIEW_NOTE}"))
    else:
        checks.append(d12._check(f"parity trades ({name})", d10.parity_problems(outcome_run, raw_dir),
                                 f"{n_trades} trades, the port reproduces the horizon fields"))
        checks.append(d12._check(f"parity measures ({name})", d12.parity_problems(outcome_run, raw_dir),
                                 f"{n_trades} trades, the D012 port reproduces the fixed-horizon measures"))
    facts = day_facts(run, raw_dir)
    checks.append(d12._check("session open sources agree", [f"{d}: 09:30 candle open and daily_stats.o differ"
                                                            for d, r in sorted(facts.items()) if r["openMismatch"]],
                             f"{len(facts)} dates, no openMismatch"))
    cuts = cuts_of(facts)
    cov = coverage(facts)
    binding = binding_counts(run, facts, cuts, "dev")
    disputed = {d for d, r in facts.items() if r["disputed"]}
    checks.append(d12._check("coverage", [] if cov == EXPECTED_COVERAGE else
                             [f"coverage {cov} != expected {EXPECTED_COVERAGE}"], "as expected"))
    checks.append(d12._check("development binding counts",
                             [f"{v}: {binding[v]} != expected {EXPECTED_DEV_BINDING.get(v)}" for v in VARIANTS
                              if binding[v] != EXPECTED_DEV_BINDING.get(v)], "as expected"))
    checks.append(d12._check("disputed dates", [] if disputed == EXPECTED_DISPUTED else
                             [f"disputed {sorted(disputed)} != expected {sorted(EXPECTED_DISPUTED)}"],
                             f"{len(disputed)} dates as expected"))
    checks.append(d12._check("K2 variants INSUFFICIENT at step 1", _k2_step1(binding),
                             f"each has fewer than {MIN_FLAGGED_DATES} flagged dates or fewer than "
                             f"{MIN_FLAGGED_TRADES} vetoed-side trades"))
    h_units = v3 = None
    if preview:
        checks.append(("version 3 trades on flagged dates (V3 sample)", "SKIP", f"preview: {PREVIEW_NOTE}"))
    else:
        h_units, h_ex = d10.s3_units(outcome_run, raw_dir)
        v3, v3_ex = v3_units(outcome_run, raw_dir)
        report["exclusions"] = {"H": h_ex, "V3": v3_ex}
        problems = []
        for v in K1_VARIANTS:
            got = k1_stats(v, h_units, v3, facts, cuts, "dev")["flagged_trades"]
            if got != EXPECTED_DEV_BINDING[v][2]:
                problems.append(f"{v}: {got} V3 units on flagged dates != expected {EXPECTED_DEV_BINDING[v][2]}")
        checks.append(d12._check("version 3 trades on flagged dates (V3 sample)", problems,
                                 "every K1 variant's flagged trades are in the V3 sample"))
    read = sorted(set(d10.READ_DATES))
    checks.append(d12._check("raw files read", [f"{x} is after {d10.LAST_DATA_DATE}" for x in read
                                                if x > d10.LAST_DATA_DATE],
                             f"{len(read)} dates read, none after {d10.LAST_DATA_DATE}"))
    report["ok"] = all(c[1] in ("PASS", "SKIP") for c in checks)
    if not report["ok"]:
        report.pop("exclusions", None)
        return
    report.update(cuts=cuts, coverage=cov, notEvaluable=not_evaluable(facts, cuts), disputed=sorted(disputed),
                  binding=binding, hDates=h_dates(run, facts, cuts))
    if preview:
        return
    report["stageA"] = stage_a(h_units, v3, facts, cuts, disputed, development_only)


def stage_a(h_units, v3, facts, cuts, disputed, development_only=False):
    """Development statistics of the K1 variants, the selection, and for the winner only the reference check and
    the sensitivity check; the outcome line."""
    k1, dev_stats = {}, {}
    for v in K1_VARIANTS:
        s = k1_stats(v, h_units, v3, facts, cuts, "dev")
        dev_stats[v] = s
        k1[v] = {"stats": s, "classification": classify_k1(s), "riskDifference": safe_risk_difference(s),
                 "medianEm": h_median_em(v, h_units, facts, cuts, "dev")}
    winner = select(dev_stats)
    out = {"k1": k1, "winner": winner, "reference": None, "sensitivity": None}
    if winner is None:
        out["outcome"] = "NOTHING ADVANCES (no K1 variant is SUPPORTED in development)"
        return out
    if development_only:
        out["outcome"] = (f"DEVELOPMENT ONLY: {winner} SUPPORTED in development; reference check not run "
                          "(user decision)")
        return out
    ref = k1_stats(winner, h_units, v3, facts, cuts, "ref")
    check = reference_check(ref)
    out["reference"] = {"stats": ref, "check": check, "riskDifference": safe_risk_difference(ref),
                        "medianEm": h_median_em(winner, h_units, facts, cuts, "ref")}
    if check[0] != "PASS":
        out["outcome"] = f"NOTHING ADVANCES (reference check of {winner}: {check[0]}, {check[1]})"
        return out
    passed, reason = sensitivity(winner, h_units, v3, facts, cuts)
    out["sensitivity"] = {"passed": passed, "reason": reason, "disputed": sorted(disputed)}
    out["outcome"] = (f"ADVANCE {winner} to the E013 design" if passed
                      else f"NOTHING ADVANCES (sensitivity of {winner} failed: {reason})")
    return out


# ---------------------------------------------------------------- output

PERIOD_NAMES = {"dev": "Development", "ref": "Reference"}
_f, _table, _rate_text = d10._f, d10._table, d10._rate


def _rd_text(rd):
    return "n/a" if rd is None else f"{rd} ({float(rd):+.3f})"


def _stats_lines(variant, s, rd, median_em, period):
    out = [f"H breach rates (hypothetical spreads, 10:00 candidates, complete paths; {PERIOD_NAMES[period].lower()}, "
           f"{variant}): {s['flagged_dates']} flagged of {s['evaluable_dates']} evaluable dates, "
           f"{s['not_evaluable_dates']} not evaluable", ""]
    out += _table(["Group (hypothetical)"] + list(SIDE_GROUPS) + [f"{k} units (incomplete)" for k in SIDE_GROUPS],
                  [[g] + [_rate_text(s["h"][g][k]) for k in SIDE_GROUPS]
                   + ["{} ({})".format(*s["h_units"][g][k]) for k in SIDE_GROUPS] for g in ("flagged", "unflagged")])
    out += [f"Risk difference (H ALL, flagged minus unflagged, hypothetical): {_rd_text(rd)}", ""]
    out += ["Median minimum distance (H, hypothetical, complete paths):", ""]
    out += _table(["Group (hypothetical)", "points", "EM"],
                  [[g, _f(s["h_median_pts"][g], 2), _f(median_em[g])] for g in ("flagged", "unflagged")])
    out += [f"Version 3 trades ({s['flagged_trades']} on flagged dates):", ""]
    out += _table(["Group", "breach rate (complete)", "near-strike at 60 min", "units",
                   "units without a complete path", "units without a near60 value"],
                  [[g, _rate_text(s["v3"][g]["breach"]), _rate_text(s["v3"][g]["near60"])]
                   + [s["v3_units"][g][k] for k in ("units", "noBreach", "noNear60")] for g in ("flagged", "other")])
    return out


def _exclusion_rows(exclusions):
    return [[sample, reason, slot, "outside periods" if period == "none" else PERIOD_NAMES.get(period, period), n]
            for sample, ex in exclusions.items() for (reason, slot, period), n in sorted(ex.items())]


def render(report):
    out = ["# D005 market regime, stage A", "", "## Inputs", ""]
    out += _table(["Run", "Run ID", "File", "Trades", "Trace rows"], [list(r) for r in report["inputs"]])
    mode = ("preview (counts only)" if report["preview"]
            else "development only" if report.get("developmentOnly") else "full")
    out += [f"Raw files: {report['rawDir']}; mode: {mode}", "",
            "## Checks", ""]
    out += _table(["Check", "Result", "Detail"], [list(c) for c in report["checks"]])
    out += [f"Checks: {'PASS' if report['ok'] else 'FAIL'}", ""]
    if not report["ok"]:
        out += ["A check failed: no tables are produced."]
        return "\n".join(out) + "\n"
    cuts = report["cuts"]
    out += ["## Coverage", "", "Dates with each fact defined:", ""]
    out += _table(["Period"] + list(FACTS), [[PERIOD_NAMES[p]] + [report["coverage"][p][f] for f in FACTS]
                                             for p in PERIOD_KEYS])
    f2 = cuts["F2"]
    out += ["Cuts (development values only):", ""]
    out += _table(["Fact", "lower cut", "upper cut"],
                  [["F1 gap (absolute value)", "", _f(cuts["F1"], 4)],
                   ["F2 opening move", "n/a" if f2 is None else _f(f2[0], 4), "n/a" if f2 is None else _f(f2[1], 4)],
                   ["F3 previous range", "", _f(cuts["F3"], 4)], ["F4 overnight VIX change", "", _f(cuts["F4"], 4)]])
    out += ["Not-evaluable dates per variant:", ""]
    out += _table(["Variant"] + [PERIOD_NAMES[p] for p in PERIOD_KEYS],
                  [[v] + [report["notEvaluable"][v][p] for p in PERIOD_KEYS] for v in VARIANTS])
    out += [f"Disputed dates ({len(report['disputed'])}): {', '.join(report['disputed']) or 'none'}", ""]
    out += ["## Binding preview (development, counts only)", ""]
    rows = []
    for v in VARIANTS:
        ev, fl, tr = report["binding"][v]
        step1 = "INSUFFICIENT" if fl < MIN_FLAGGED_DATES or tr < MIN_FLAGGED_TRADES else "passes"
        if v in K2_VARIANTS:
            step1 += " (outcomes not computed)"
        rows.append([v, ev, fl, report["hDates"][v], f"{tr}" + (f" ({VETOED_SIDE[v].lower()}s)"
                                                                if v in K2_VARIANTS else ""), step1])
    out += _table(["Variant", "evaluable dates", "flagged dates", "flagged dates in H (both 10:00 candidates)",
                   "version 3 trades on flagged dates", "step 1"], rows)
    if report["preview"]:
        out += [f"Preview: {PREVIEW_NOTE}."]
        return "\n".join(out) + "\n"
    a = report["stageA"]
    out += ["## Development statistics (K1)", "",
            "H is the paired hypothetical sample (the 10:00 call and put candidates); every H spread is "
            "hypothetical. Exclusions (rows):", ""]
    ex_rows = _exclusion_rows(report["exclusions"])
    out += _table(["Sample", "Reason", "Slot", "Period", "rows"], ex_rows) if ex_rows else ["No exclusions.", ""]
    for v in K1_VARIANTS:
        k = a["k1"][v]
        out += [f"### {v}", ""] + _stats_lines(v, k["stats"], k["riskDifference"], k["medianEm"], "dev")
        out += _table(["Classification", "Reason"], [list(k["classification"])])
    out += ["## Selection", ""]
    winner = a["winner"]
    out += [f"Winner: {winner}" if winner else "Winner: none (no K1 variant is SUPPORTED in development)", ""]
    if winner and a["reference"] is None:
        out += ["## Reference check", "", "Not run: development-only mode; whether to run it is the user's decision.",
                ""]
    elif winner:
        r = a["reference"]
        out += [f"## Reference check ({winner}, development cuts)", ""]
        out += _stats_lines(winner, r["stats"], r["riskDifference"], r["medianEm"], "ref")
        out += _table(["Reference check", "Reason"], [list(r["check"])])
        out += [f"## Sensitivity ({winner})", ""]
        s = a["sensitivity"]
        if s is None:
            out += ["Not run: the reference check did not pass.", ""]
        else:
            out += [f"Disputed dates removed ({len(s['disputed'])}): {', '.join(s['disputed']) or 'none'}", ""]
            out += _table(["Sensitivity", "Detail"], [["PASS" if s["passed"] else "FAIL", s["reason"]]])
    out += ["## Outcome", "", a["outcome"]]
    return "\n".join(out) + "\n"


# ---------------------------------------------------------------- CLI

def main(argv):
    parser = argparse.ArgumentParser(prog="d005-market-regime.py", description=__doc__.split("\n")[0])
    parser.add_argument("--control", required=True)
    parser.add_argument("--raw-dir", required=True)
    parser.add_argument("--preview", action="store_true", help=f"counts only: {PREVIEW_NOTE}")
    parser.add_argument("--development-only", action="store_true",
                        help="build outcomes for the development period only; no reference check (D015 re-scoring)")
    try:
        args = parser.parse_args(argv)
    except SystemExit as e:
        return 0 if e.code == 0 else 2
    try:
        if not Path(args.raw_dir).is_dir():
            raise ValueError(f"--raw-dir is not a directory: {args.raw_dir}")
        with open(args.control, encoding="utf-8") as f:
            run = json.load(f)
        report = analyse(run, args.raw_dir, args.control, preview=args.preview,
                         development_only=args.development_only)
        text = render(report)
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
        print(f"error: {type(e).__name__}: {e}", file=sys.stderr)
        return 2
    print(text)
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
