"""M015: Opening Range boundary behaviour (exploratory; opened data only).

Design: strategies/odte-spx-credit-spread/research/M015-opening-range-boundary-behaviour.md (revision 1). The
implementation phase builds and tests everything below on synthetic data only; no real data is read until the
coverage phase is approved separately.

  replay      per-boundary state machine (section 4): states, events with origin / bar / usable times, order of
              evaluation within a bar, exact mirror (the low side runs the same machine on negated prices);
  facts       values known at a step T (EM60, mirrored distance, VWAP deviation, 30-minute move, VIX / ADD);
  outcomes    M010 timing: start at the close of the bar labelled T, outcome bars T+5 .. T+h (section 8);
  matching    same period, step, side, location and distance tercile; no event of the type up to T; >= 3 days;
  statistics  day-level matched differences; M007 block bootstrap over all eligible days, control days
              resampled with event days; one-sided centred p; Holm over H1-H4; fixed readings (section 9);
  coverage    phase 2, outcome-free (section 7), with the independent second replay on every day;
  score       phase 3, one scoring (H1-H4, Q1, Q2, Q4, Q5, Q6, event age, VIX / ADD descriptive).

Subcommands (none is run in the implementation phase):
  extract   --base-run RUN.json --out EXTRACT.json
  coverage  --raw-dir RAW --extracted EXTRACT.json --prefix OUT
  score     --raw-dir RAW --coverage COVERAGE.json --base-run RUN.json --prefix OUT
"""

import argparse
import importlib.util
import json
import math
import platform
import statistics
import sys
import types
from collections import Counter, namedtuple
from decimal import Decimal
from pathlib import Path

import numpy as np


def _load(name, filename):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(filename))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


m12 = _load("m012_structure", "m012-structure.py")
e21 = _load("e021_coverage", "e021-coverage.py")
m11 = m12.m11
d10 = m12.d10

LAST_OPEN = "2026-11-24"
FIRST_DATE = "2026-04-01"
PERIODS = {"development": ("2026-04-01", "2026-08-31"), "reference": ("2026-09-01", LAST_OPEN)}
PERIOD_NAMES = ("development", "reference", "combined")
BASE_RUN = m11.RUNS["1-1"]
EXPECTED_ENTRIES, EXPECTED_STOPS = 111, 34
A025_BASE_CLASSES = {"M": 22, "L": 12}

BAR = 5
OPEN_STEP = 10 * 60                       # the range is known at 10:00; states start here
FIRST_EVENT_LABEL, LAST_EVENT_LABEL = 10 * 60, 15 * 60 + 55
WINDOW = (10 * 60 + 5, 14 * 60 + 40)      # observation steps of the primaries (60-minute outcome ends at 15:40)
LAST_OUTCOME_LABEL = 15 * 60 + 40
CLOSE_MINUTE = 16 * 60
HORIZONS = (15, 30, 60)
EM_DENOM = 252 * 390
BUCKETS = (("10:05-10:55", 10 * 60 + 5, 10 * 60 + 55), ("11:00-12:55", 11 * 60, 12 * 60 + 55),
           ("13:00-14:40", 13 * 60, 14 * 60 + 40))
AGE_BUCKETS = (("0-25", 0, 25), ("30-85", 30, 85), (">=90", 90, 10 ** 6))
Q5_STEPS = (10 * 60 + 30, 11 * 60 + 30, 12 * 60 + 30, 13 * 60 + 30)

SIDES = ("HIGH", "LOW")
STATES = ("UNTESTED", "TESTED", "PRESSURE", "REJECTED", "BREAK_PENDING", "HELD", "FAILED", "REVERSED")
BEYOND_STATES = ("BREAK_PENDING", "HELD")
EVENTS = ("TEST", "PRESSURE", "REJECTION", "BREAK", "HOLD", "FAILED_BREAKOUT", "RETEST_HELD", "BREAKOUT_REVERSAL")
LOCATIONS = ("INSIDE", "BEYOND", "OPPOSITE")

# Section 6.1: fixed before any data is read.
HYPOTHESES = {
    "H1": {"event": "REJECTION", "location": "INSIDE", "outcome": "U60", "sign": -1, "min": 0.10},
    "H2": {"event": "PRESSURE", "location": "INSIDE", "outcome": "B60", "sign": 1, "min": 0.15},
    "H3": {"event": "HOLD", "location": "BEYOND", "outcome": "U60", "sign": 1, "min": 0.10},
    "H4": {"event": "FAILED_BREAKOUT", "location": "INSIDE", "outcome": "U60", "sign": -1, "min": 0.10},
}
H2_PRIMARY = "matched"                    # change C1 (revision 1); "direct" (PRESSURE vs REJECTION) is descriptive
MIN_DAYS = 10
MIN_CONTROLS = 3
MIN_STRATUM_DAYS = 5
REDUNDANCY = 0.7
ALPHA = 0.025
BOOT_B, BOOT_BLOCK, BOOT_SEED = 20000, 5, 20261203

Bar = namedtuple("Bar", "h l c vwap")


class LookAheadError(Exception):
    """A value was used before it was known."""


def require(condition, what):
    if not condition:
        raise LookAheadError(what)


def hhmm(minute):
    return f"{minute // 60:02d}:{minute % 60:02d}"


def period_of(date):
    for name, (a, b) in PERIODS.items():
        if a <= date <= b:
            return name
    return None


def bucket_of(t):
    for name, a, b in BUCKETS:
        if a <= t <= b:
            return name
    return None


def age_bucket(age):
    for name, a, b in AGE_BUCKETS:
        if a <= age <= b:
            return name
    return None


def _mean(xs):
    xs = [x for x in xs if x is not None]
    return math.fsum(xs) / len(xs) if xs else None


def _median(xs):
    xs = [x for x in xs if x is not None]
    return statistics.median(xs) if xs else None


# ---------------------------------------------------------------- the state machine (section 4)

class BoundarySide:
    """One boundary, written for the high side; the low side runs it on negated prices (section 4.2)."""

    def __init__(self, name, level):
        self.name, self.level = name, level
        self.state, self.since = "UNTESTED", OPEN_STEP
        self.cycle = 0
        self.breaks = 0
        self.last = None                  # (type, usable)
        self.first = {}                   # type -> first usable step of the day
        self.break_bar = self.hold_bar = None
        self._clear_cycle()

    def _clear_cycle(self):
        self.tests, self.ref, self.cycle_origin, self.pullbacks = 0, None, None, []
        self._clear_between()

    def _clear_between(self):
        """Bars strictly between the newest test bar and the next one: lowest low, count, and flags."""
        self.min_low, self.n_between, self.amb_between, self.gap_between = None, 0, False, False

    def _pullback(self, label, test_low):
        """The pullback before a new test bar (section 4.3, without intrabar order). The depth is H minus the lowest
        low of the bars strictly between the two test bars; their order is known. Status:
          INCOMPLETE  a bar between is missing (the depth, if any, is a lower bound);
          AMBIGUOUS   no bar between, an AMBIGUOUS bar between, or either test bar's own low lies below that lowest
                      low: the true depth would need the order of high and low inside a bar (a lower bound, if any);
          CONFIRMED   otherwise."""
        lv = self.level
        depth = None if self.min_low is None else lv - self.min_low
        if self.gap_between:
            status = "INCOMPLETE"
        elif self.n_between == 0 or self.amb_between or min(self.ref[1], test_low) < self.min_low:
            status = "AMBIGUOUS"
        else:
            status = "CONFIRMED"
        return {"depth": depth, "status": status, "barsBetween": self.n_between,
                "minutes": label - self.ref[0] - BAR, "fromBar": self.ref[0], "toBar": label}

    def _set(self, state, t):
        self.state, self.since = state, t

    def _event(self, t, typ, origin, **extra):
        e = {"side": self.name, "type": typ, "bar": t - BAR, "origin": origin, "usable": t, "cycle": self.cycle,
             "tests": self.tests, **extra}
        self.last = (typ, t)
        self.first.setdefault(typ, t)
        return e

    def process(self, t, bar, ambiguous):
        """bar = (high, low, close) in this side's coordinates, or None (missing / invalid). Returns the event or
        None. The first rule of section 4.4 that applies decides; at most one event per bar."""
        if bar is None:                                                       # P0
            if self.state in ("TESTED", "PRESSURE"):
                self.gap_between = True                                       # bookkeeping only, no event
            return None
        h, l, c = bar
        lv, label = self.level, t - BAR
        if c > lv:                                                            # P1
            if self.state == "BREAK_PENDING":
                e = self._event(t, "HOLD", self.break_bar, gapMinutes=label - self.break_bar - BAR)
                self._set("HELD", t)
                self.hold_bar = label
                return e
            if self.state == "HELD":
                return self._event(t, "RETEST_HELD", self.hold_bar) if l <= lv else None
            tests_before = self.tests
            self._clear_cycle()
            self.breaks += 1
            self.break_bar = label
            e = self._event(t, "BREAK", label, testsBefore=tests_before, breakCount=self.breaks)
            self._set("BREAK_PENDING", t)
            return e
        if self.state == "BREAK_PENDING":                                     # P2
            e = self._event(t, "FAILED_BREAKOUT", self.break_bar, gapMinutes=label - self.break_bar - BAR)
            self._set("FAILED", t)
            return e
        if self.state == "HELD":                                              # P3
            e = self._event(t, "BREAKOUT_REVERSAL", self.hold_bar)
            self._set("REVERSED", t)
            return e
        testing = self.state in ("TESTED", "PRESSURE")
        if not ambiguous and h >= lv:                                         # P4
            if testing:
                self.pullbacks.append(self._pullback(label, l))
                self.tests += 1
                self.ref = (label, l)
                self._clear_between()
                e = self._event(t, "PRESSURE", self.cycle_origin, pullbacks=[dict(p) for p in self.pullbacks],
                                shrinking=shrinking(self.pullbacks))
                self._set("PRESSURE", t)
                return e
            self._clear_cycle()
            self.cycle += 1
            self.tests, self.ref, self.cycle_origin = 1, (label, l), label
            e = self._event(t, "TEST", label)
            self._set("TESTED", t)
            return e
        if not ambiguous and testing and c < self.ref[1]:                     # P5
            e = self._event(t, "REJECTION", self.cycle_origin)
            self._clear_cycle()
            self._set("REJECTED", t)
            return e
        if testing:                                                           # P6 (pullback tracking only)
            self.min_low = l if self.min_low is None else min(self.min_low, l)
            self.n_between += 1
            self.amb_between |= ambiguous
        return None

    def snapshot(self):
        return {"state": self.state, "since": self.since, "cycle": self.cycle, "tests": self.tests,
                "breaks": self.breaks, "last": self.last, "first": dict(self.first),
                "pullbacks": [dict(p) for p in self.pullbacks]}


def shrinking(pullbacks):
    """Descriptive flag of a test cycle's pullbacks: NOT_APPLICABLE with fewer than two (three tests), UNKNOWN if
    any is not CONFIRMED, else SHRINKING when every depth is strictly smaller than the one before, NOT_SHRINKING
    otherwise. Never TRUE by default."""
    if len(pullbacks) < 2:
        return "NOT_APPLICABLE"
    if any(p["status"] != "CONFIRMED" for p in pullbacks):
        return "UNKNOWN"
    d = [p["depth"] for p in pullbacks]
    return "SHRINKING" if all(b < a for a, b in zip(d, d[1:])) else "NOT_SHRINKING"


def location_of(bar, high, low):
    if bar is None:
        return "UNKNOWN"
    if bar.c > high:
        return "ABOVE"
    if bar.c < low:
        return "BELOW"
    return "INSIDE"


def side_location(location, side):
    """Mirrored location of one side: BEYOND its own boundary, OPPOSITE (beyond the other), INSIDE, UNKNOWN."""
    if location in ("INSIDE", "UNKNOWN"):
        return location
    own = "ABOVE" if side == "HIGH" else "BELOW"
    return "BEYOND" if location == own else "OPPOSITE"


def range_complete(day):
    r = day.get("range") or {}
    return r.get("or1000Status") in ("FULL", "SHORT")


def replay(day):
    """One record per step 10:00, 10:05 .. 16:00, each as of that step. day: {"range": M014 fields, "bars":
    {label minute: Bar}}. A day whose range is not COMPLETE has no records."""
    if not range_complete(day):
        return []
    high, low = day["range"]["or1000High"], day["range"]["or1000Low"]
    bars = day["bars"]
    sides = {"HIGH": BoundarySide("HIGH", high), "LOW": BoundarySide("LOW", -low)}
    two_sided, first_breaks = None, {}
    records = [{"step": OPEN_STEP, "valid": True, "location": location_of(bars.get(OPEN_STEP - BAR), high, low),
                "ambiguous": False, "twoSided": None, "twoSidedInfo": None, "events": [],
                **{s: sides[s].snapshot() for s in SIDES}}]
    for t in range(FIRST_EVENT_LABEL + BAR, LAST_EVENT_LABEL + BAR + 1, BAR):
        b = bars.get(t - BAR)
        events, amb = [], False
        if b is None:
            for s in SIDES:
                require(sides[s].process(t, None, False) is None, "an event from a missing bar")   # P0
        else:
            amb = b.h >= high and b.l <= low
            for s, coords in (("HIGH", (b.h, b.l, b.c)), ("LOW", (-b.l, -b.h, -b.c))):
                e = sides[s].process(t, coords, amb)
                if e is not None:
                    events.append(e)
                    if e["type"] == "BREAK":
                        first_breaks.setdefault(s, {"side": s, "bar": e["bar"], "usable": e["usable"]})
        if two_sided is None and len(first_breaks) == 2:
            two_sided = t                                  # known only from the second side's first break on
            first, second = sorted(first_breaks.values(), key=lambda x: x["usable"])
            two_info = {"available": t, "first": first, "second": second}
            require(second["usable"] == t, "TWO_SIDED before the second side's break was usable")
        loc = location_of(b, high, low)
        if b is not None:
            require((loc == "ABOVE") == (sides["HIGH"].state in BEYOND_STATES), f"high side state at {hhmm(t)}")
            require((loc == "BELOW") == (sides["LOW"].state in BEYOND_STATES), f"low side state at {hhmm(t)}")
        for e in events:
            require(e["usable"] == t and e["bar"] == t - BAR and e["origin"] <= e["bar"], "event times")
        records.append({"step": t, "valid": b is not None, "location": loc, "ambiguous": amb, "twoSided": two_sided,
                        "twoSidedInfo": None if two_sided is None else dict(two_info), "events": events,
                        **{s: sides[s].snapshot() for s in SIDES}})
    return records


def day_events(records):
    return [e for r in records for e in r["events"]]


# ---------------------------------------------------------------- loading (guarded; phase 2 and 3 only)

READ_DATES = []
RAW_HASHES = {}


class ReadGuardError(Exception):
    pass


def guard(date):
    if not (FIRST_DATE <= date <= LAST_OPEN):
        raise ReadGuardError(f"{date} is outside {FIRST_DATE}..{LAST_OPEN}: not opened")


def parse_bars(content, problems=None):
    """{label minute: Bar} of the valid SPX 5-minute bars (M014's valid_bar). A label seen twice is invalid: no copy
    is chosen and none is merged; the bar is missing. With a list, each dropped record is appended to `problems` as
    {"label", "reason": DUPLICATE_LABEL | INVALID_BAR | UNPARSABLE_LABEL, "records"}."""
    problems = [] if problems is None else problems
    md = content.get("market_data") if isinstance(content, dict) else None
    spx = md.get("spx") if isinstance(md, dict) else None
    raw = spx.get("candles_5m") if isinstance(spx, dict) else None
    by_label = {}
    for i, rec in enumerate(raw if isinstance(raw, list) else []):
        lab = e21._label(rec.get("t")) if isinstance(rec, dict) else None
        if lab is None:
            problems.append({"label": None, "index": i, "reason": "UNPARSABLE_LABEL", "records": 1})
            continue
        by_label.setdefault(lab, []).append(rec)
    out = {}
    for lab, recs in sorted(by_label.items()):
        if len(recs) > 1:
            problems.append({"label": lab, "reason": "DUPLICATE_LABEL", "records": len(recs)})
        elif not e21.valid_bar(recs[0]):
            problems.append({"label": lab, "reason": "INVALID_BAR", "records": 1})
        else:
            r = recs[0]
            out[int(lab[:2]) * 60 + int(lab[3:])] = Bar(*(e21._number(r[k]) for k in ("h", "l", "c", "vwap")))
    return out


def load_day(raw_dir, date):
    guard(date)
    data = Path(raw_dir, f"{date}.json").read_bytes()
    READ_DATES.append(date)
    RAW_HASHES[date] = m12.hashlib.sha256(data).hexdigest()
    content = json.loads(data.decode("utf-8"), parse_float=Decimal)
    if isinstance(content, dict) and content.get("session") == "closed":
        return {"status": "closed"}
    problems = []
    day = {"status": "ok", "date": date, "range": e21.opening_range(content), "bars": parse_bars(content, problems),
           "barProblems": problems}
    try:
        day["points"] = m12.validate_vix(m12.parse_points(json.loads(data.decode("utf-8"))))
    except ValueError as err:
        day["points"], day["pointsError"] = [], str(err)
    if not range_complete(day):
        day["status"] = f"range UNKNOWN ({day['range'].get('or1000Reason')})"
    return day


def raw_dates(raw_dir):
    out = []
    for p in sorted(Path(raw_dir).iterdir()):
        n = p.name
        if len(n) == 15 and n.endswith(".json") and FIRST_DATE <= n[:10] <= LAST_OPEN:
            out.append(n[:10])
    return out


# ---------------------------------------------------------------- facts at T (section 6.3, 8)

def em60(spx, vix):
    return spx * vix / 100 * math.sqrt(60 / EM_DENOM)


def em_remaining(spx, vix, t):
    return spx * vix / 100 * math.sqrt(max(1, CLOSE_MINUTE - t) / EM_DENOM)


def facts_at(day, t):
    """Values known at step T, or None without a valid latest bar. Only bars labelled <= T - 5 and history points
    at or before T are read. Price facts (S_T, VWAP and the exact side of the close against VWAP: +1 above, 0 equal,
    -1 below) need only the bar; the EM-scaled facts are UNKNOWN (None) when VIX is unknown at T. Behaviour
    detection (the replay) does not use this function at all."""
    bars, points = day["bars"], day.get("points") or []
    b = bars.get(t - BAR)
    if b is None:
        return None
    s = float(b.c)
    vix = m12.asof(points, t, "vix")
    out = {"spx": s, "vix": vix, "vwap": float(b.vwap), "vwapSign": (b.c > b.vwap) - (b.c < b.vwap),
           "em60": None, "emRem": None}
    if vix is None:
        return out
    em = em60(s, vix)
    out.update(em60=em, emRem=em_remaining(s, vix, t))
    prev = bars.get(t - 35)
    out["mom30"] = None if prev is None else (s - float(prev.c)) / em
    out["vwapDev"] = (s - out["vwap"]) / em
    v30 = m12.asof(points, t - 30, "vix")
    out["vixChange30mPct"] = None if v30 is None else (vix / v30 - 1) * 100
    add, add15 = m12.asof(points, t, "add"), m12.asof(points, t - 15, "add")
    out["add"] = add
    out["addChange15m"] = None if add is None or add15 is None else add - add15
    closes = [bars.get(m) for m in range(t - 35, t, BAR)]
    if all(c is not None for c in closes):
        r2 = math.fsum(math.log(float(b2.c) / float(b1.c)) ** 2 for b1, b2 in zip(closes, closes[1:]))
        out["rv30Em"] = s * math.sqrt(r2) / em
    else:
        out["rv30Em"] = None
    high, low = float(day["range"]["or1000High"]), float(day["range"]["or1000Low"])
    out["widthEm"] = (high - low) / em
    return out


def side_facts(f, day, side):
    """Mirrored per-side values: distance to this side's boundary (positive toward the inside), VWAP deviation and
    30-minute move signed toward this side."""
    if f is None or f.get("em60") is None:
        return None
    s, em = f["spx"], f["em60"]
    high, low = float(day["range"]["or1000High"]), float(day["range"]["or1000Low"])
    sign = 1 if side == "HIGH" else -1
    dist = (high - s) / em if side == "HIGH" else (s - low) / em
    return {"dist": dist, "vwapDev": sign * f["vwapDev"], "vwapSide": sign * f["vwapSign"],
            "mom30": None if f["mom30"] is None else sign * f["mom30"],
            "vix": f["vix"], "vixChange30mPct": f["vixChange30mPct"], "add": f["add"],
            "addChange15m": f["addChange15m"], "rv30Em": f["rv30Em"], "widthEm": f["widthEm"], "em60": em,
            "emRem": f["emRem"], "spx": s}


# ---------------------------------------------------------------- outcomes (section 8)

def outcomes(day, t, side, em, spx=None, horizons=HORIZONS):
    """Mirrored outcomes of an observation at T; None for a horizon (UNRESOLVED) if any outcome bar is missing.
    The start is the close of the bar labelled T; outcome bars are labelled T + 5 .. T + h. U, D and R are in
    EM60(T) units; with spx = S_T also in percent of S_T (UPct, DPct, RPct)."""
    bars = day["bars"]
    start = bars.get(t)
    high, low = day["range"]["or1000High"], day["range"]["or1000Low"]
    out = {}
    ends = {f"{h}": t + h for h in horizons}
    if t + BAR <= LAST_OUTCOME_LABEL:
        ends["close"] = LAST_OUTCOME_LABEL
    for key, end in ends.items():
        labels = list(range(t + BAR, end + 1, BAR))
        if start is None or not labels or any(m not in bars for m in labels):
            out[key] = None
            continue
        require(min(labels) > t, "an outcome bar at or before the step")
        s0 = float(start.c)
        hi = max(float(bars[m].h) for m in labels)
        lo = min(float(bars[m].l) for m in labels)
        last = float(bars[labels[-1]].c)
        up, down = max(0.0, hi - s0) / em, max(0.0, s0 - lo) / em
        if side == "HIGH":
            beyond = any(bars[m].c > high for m in labels)
            out[key] = {"U": up, "D": down, "R": (last - s0) / em, "B": int(beyond)}
        else:
            beyond = any(bars[m].c < low for m in labels)
            out[key] = {"U": down, "D": up, "R": (s0 - last) / em, "B": int(beyond)}
        if spx:
            out[key].update({f"{k}Pct": out[key][k] * em / spx * 100 for k in ("U", "D", "R")})
    return out


def outcome_value(obs, key):
    """U60 or B60 of an observation, or None (UNRESOLVED)."""
    o = (obs.get("outcomes") or {}).get("60")
    if o is None:
        return None
    return o["U"] if key == "U60" else float(o["B"])


# ---------------------------------------------------------------- observations and matching (section 6.2)

def observations(days, with_outcomes):
    """One observation per (day, side, step) in WINDOW with a valid latest bar and a known EM60; plus the counts of
    steps left out. days: {date: day with "records"}."""
    obs, skipped = [], Counter()
    for date in sorted(days):
        day = days[date]
        if day.get("status") != "ok" or period_of(date) is None:
            continue
        by_step = {r["step"]: r for r in day["records"]}
        for t in range(WINDOW[0], WINDOW[1] + 1, BAR):
            r = by_step[t]
            f = facts_at(day, t)
            if f is None:
                skipped["no current bar"] += 2
                continue
            if f["em60"] is None:
                skipped["VIX unknown"] += 2
                continue
            for side in SIDES:
                snap = r[side]
                for typ, u in snap["first"].items():
                    require(u <= t, "an event used before its usable step")
                o = {"date": date, "period": period_of(date), "t": t, "bucket": bucket_of(t), "side": side,
                     "type": day["range"]["or1000Status"], "location": side_location(r["location"], side),
                     "state": snap["state"], "stateAge": t - snap["since"], "last": snap["last"],
                     "eventAge": None if snap["last"] is None else t - snap["last"][1], "first": snap["first"],
                     "now": [e["type"] for e in r["events"] if e["side"] == side],
                     "nowEvents": [e for e in r["events"] if e["side"] == side], "twoSided": r["twoSided"],
                     "facts": side_facts(f, day, side)}
                if with_outcomes:
                    o["outcomes"] = outcomes(day, t, side, f["em60"], f["spx"])
                obs.append(o)
    return obs, skipped


def tercile_cutpoints(obs):
    """{location: {bucket: [q1, q2]}} from development observations only (both sides, mirrored)."""
    acc = {}
    for o in obs:
        if o["period"] == "development" and o["location"] in LOCATIONS:
            acc.setdefault(o["location"], {}).setdefault(o["bucket"], []).append(o["facts"]["dist"])
    return {loc: {b: [float(q) for q in np.quantile(np.asarray(v, float), [1 / 3, 2 / 3])] for b, v in per.items()}
            for loc, per in acc.items()}


def tercile(o, cuts):
    q = (cuts.get(o["location"]) or {}).get(o["bucket"])
    if q is None:
        return None
    d = o["facts"]["dist"]
    return 0 if d <= q[0] else (1 if d <= q[1] else 2)


def event_observations(obs, event):
    """The first occurrence of `event` per side per day, observed at its usable step (inside WINDOW)."""
    return [o for o in obs if event in o["now"] and o["first"].get(event) == o["t"]]


def matched_sets(obs, hyp, cuts, outcome_key=None):
    """Per event observation: its matched controls (section 6.2). With outcome_key, observations whose outcome is
    UNRESOLVED are left out (counted). Returns (items, counts)."""
    h = HYPOTHESES[hyp]
    index = {}
    for o in obs:
        key = (o["period"], o["t"], o["side"], o["location"], tercile(o, cuts))
        index.setdefault(key, []).append(o)
    items, counts = [], Counter()
    for e in event_observations(obs, h["event"]):
        counts["events"] += 1
        if e["location"] != h["location"]:
            counts["event location differs"] += 1
            continue
        y = None if outcome_key is None else outcome_value(e, outcome_key)
        if outcome_key is not None and y is None:
            counts["event unresolved"] += 1
            continue
        key = (e["period"], e["t"], e["side"], e["location"], tercile(e, cuts))
        controls = []
        for c in index.get(key, []):
            if c["date"] == e["date"] or c["first"].get(h["event"]) is not None:
                continue
            require(c["t"] == e["t"], "a control at another step")
            yc = None if outcome_key is None else outcome_value(c, outcome_key)
            if outcome_key is not None and yc is None:
                counts["control unresolved"] += 1
                continue
            controls.append((c["date"], yc, c))
        if len({d for d, _, _ in controls}) < MIN_CONTROLS:
            counts["fewer than 3 controls"] += 1
            continue
        items.append({"date": e["date"], "period": e["period"], "side": e["side"], "y": y, "event": e,
                      "controls": controls})
    return items, counts


# ---------------------------------------------------------------- statistics (section 9.1)

def boot_counts(n, b=BOOT_B, block=BOOT_BLOCK, seed=BOOT_SEED):
    """Day multiplicities (b x n) of M007's 5-day circular block bootstrap (the same draws as its interval)."""
    nb = -(-n // block)
    starts = np.random.default_rng(seed).integers(0, n, size=(b, nb))
    idx = ((starts[:, :, None] + np.arange(block)) % n).reshape(b, nb * block)[:, :n]
    flat = (idx + np.arange(b)[:, None] * n).ravel()
    return np.bincount(flat, minlength=b * n).reshape(b, n).astype(float)


def point_stat(items):
    """(theta, event days): mean over event days of the mean (event - control mean) difference."""
    per_day = {}
    for it in items:
        ys = [y for _, y, _ in it["controls"]]
        per_day.setdefault(it["date"], []).append(it["y"] - math.fsum(ys) / len(ys))
    if not per_day:
        return None, 0
    return math.fsum(math.fsum(v) / len(v) for v in per_day.values()) / len(per_day), len(per_day)


def bootstrap(items, day_order, sign, b=BOOT_B):
    """Basic 95 % interval and one-sided centred p of theta, resampling all eligible days (event and control days
    together) in calendar order."""
    theta, n_days = point_stat(items)
    if theta is None:
        return {"theta": None, "days": 0, "ci": None, "p": None, "valid": 0}
    pos = {d: i for i, d in enumerate(day_order)}
    counts = boot_counts(len(day_order), b=b)
    by_day = {}
    for it in items:
        ci = np.array([pos[d] for d, _, _ in it["controls"]])
        yc = np.array([y for _, y, _ in it["controls"]], float)
        sub = counts[:, ci]
        den = sub.sum(axis=1)
        distinct = (sub > 0).sum(axis=1)
        with np.errstate(invalid="ignore", divide="ignore"):
            mean = np.where(distinct >= MIN_CONTROLS, sub @ yc / den, np.nan)
        by_day.setdefault(it["date"], []).append(it["y"] - mean)
    num, den = np.zeros(b), np.zeros(b)
    for d, diffs in by_day.items():
        arr = np.vstack(diffs)
        ok = ~np.isnan(arr)
        cnt = ok.sum(axis=0)
        stat = np.where(cnt > 0, np.nansum(np.where(ok, arr, 0.0), axis=0) / np.maximum(cnt, 1), np.nan)
        w = counts[:, pos[d]] * (cnt > 0)
        num += np.where(cnt > 0, w * np.nan_to_num(stat), 0.0)
        den += w
    valid = den > 0
    stars = num[valid] / den[valid]
    if not len(stars):
        return {"theta": theta, "days": n_days, "ci": None, "p": None, "valid": 0}
    lo_q, hi_q = np.quantile(stars, [0.025, 0.975])
    p = (1 + int(np.sum(sign * (stars - theta) >= sign * theta))) / (len(stars) + 1)
    return {"theta": theta, "days": n_days, "ci": (2 * theta - float(hi_q), 2 * theta - float(lo_q)), "p": p,
            "valid": int(len(stars))}


def holm(pvalues):
    """Holm step-down adjusted p-values for {name: p} (None counts as 1); m = the number of names."""
    names = sorted(pvalues, key=lambda k: (1.0 if pvalues[k] is None else pvalues[k], k))
    m, out, running = len(names), {}, 0.0
    for i, k in enumerate(names):
        p = 1.0 if pvalues[k] is None else pvalues[k]
        running = max(running, min(1.0, (m - i) * p))
        out[k] = running
    return out


def _rank(xs):
    order = sorted(range(len(xs)), key=lambda i: xs[i])
    ranks = [0.0] * len(xs)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and xs[order[j + 1]] == xs[order[i]]:
            j += 1
        for k in range(i, j + 1):
            ranks[order[k]] = (i + j) / 2 + 1
        i = j + 1
    return ranks


def spearman(x, y):
    pairs = [(a, b) for a, b in zip(x, y) if a is not None and b is not None]
    if len(pairs) < 3:
        return None
    rx, ry = _rank([a for a, _ in pairs]), _rank([b for _, b in pairs])
    mx, my = _mean(rx), _mean(ry)
    sxy = math.fsum((a - mx) * (b - my) for a, b in zip(rx, ry))
    sxx = math.fsum((a - mx) ** 2 for a in rx)
    syy = math.fsum((b - my) ** 2 for b in ry)
    return None if sxx == 0 or syy == 0 else sxy / math.sqrt(sxx * syy)


def redundancy(items):
    """Per period: Spearman between the indicator (event 1, distinct control 0) and the mirrored VWAP deviation and
    30-minute move, over the matched set (section 7.3)."""
    out = {}
    for p in ("development", "reference"):
        rows, seen = [], set()
        for it in (i for i in items if i["period"] == p):
            rows.append((1, it["event"]["facts"]))
            for d, _, c in it["controls"]:
                key = (d, c["t"], c["side"])
                if key not in seen:
                    seen.add(key)
                    rows.append((0, c["facts"]))
        ind = [r[0] for r in rows]
        out[p] = {"vwapDev": spearman(ind, [r[1]["vwapDev"] for r in rows]),
                  "mom30": spearman(ind, [r[1]["mom30"] for r in rows]), "n": len(rows)}
    return out


def not_estimable(red):
    return any(v is not None and abs(v) >= REDUNDANCY for p in red.values() for k, v in p.items() if k != "n")


def side_conflict(sides, h):
    """True if both sides have >= MIN_DAYS event days and one side's estimate is against the hypothesis by at least
    the minimum effect."""
    if any(sides[s]["days"] < MIN_DAYS or sides[s]["theta"] is None for s in SIDES):
        return None
    return any(h["sign"] * sides[s]["theta"] <= -h["min"] for s in SIDES)


def reading(res, h, adjusted_p):
    """The fixed reading of section 9.1 (the first rule that applies)."""
    per = res["periods"]
    if per["development"]["days"] < MIN_DAYS or per["reference"]["days"] < MIN_DAYS:
        return "INSUFFICIENT EVIDENCE", None
    if res["notEstimable"]:
        return "NOT ESTIMABLE", None
    s = h["sign"]
    both = all(per[p]["theta"] is not None and s * per[p]["theta"] > 0 for p in ("development", "reference"))
    comb = per["combined"]["theta"]
    if (adjusted_p is not None and adjusted_p <= ALPHA and comb is not None and s * comb >= h["min"] - 1e-12
            and both and not res["sideConflict"]):
        return "SUPPORTED", None
    return "NO SIGNAL", ("direction consistent, not established" if both else None)


def evaluate(items, day_orders, h, b=BOOT_B):
    """Estimates per period (bootstrap) and per side (points), redundancy, side conflict."""
    periods = {}
    for p in PERIOD_NAMES:
        sel = items if p == "combined" else [i for i in items if i["period"] == p]
        periods[p] = bootstrap(sel, day_orders[p], h["sign"], b=b)
    sides = {}
    for s in SIDES:
        theta, n = point_stat([i for i in items if i["side"] == s])
        sides[s] = {"theta": theta, "days": n}
    red = redundancy(items)
    return {"periods": periods, "sides": sides, "redundancy": red, "notEstimable": not_estimable(red),
            "sideConflict": side_conflict(sides, h), "items": len(items),
            "controlsPerEvent": _median([len(i["controls"]) for i in items]), "benchmarks": benchmarks(items)}


BENCHMARK_FACTS = ("vwapDev", "mom30", "vix", "vixChange30mPct", "add", "addChange15m", "rv30Em", "widthEm", "dist")


def benchmarks(items):
    """Section 6.3, reported with every primary result: the event and matched-control outcome means (day-level),
    and the mean of each value at T over the events and over their distinct controls; time bucket and range type
    counts of the events."""
    ev = [it["event"] for it in items]
    seen, ctl = set(), []
    for it in items:
        for d, _, c in it["controls"]:
            key = (d, c["t"], c["side"])
            if key not in seen:
                seen.add(key)
                ctl.append(c)
    per_day_e, per_day_c = {}, {}
    for it in items:
        per_day_e.setdefault(it["date"], []).append(it["y"])
        per_day_c.setdefault(it["date"], []).append(_mean([y for _, y, _ in it["controls"]]))
    return {"eventMean": _mean([_mean(v) for v in per_day_e.values()]),
            "controlMean": _mean([_mean(v) for v in per_day_c.values()]),
            "facts": {k: {"events": _mean([o["facts"].get(k) for o in ev]),
                          "controls": _mean([c["facts"].get(k) for c in ctl])} for k in BENCHMARK_FACTS},
            "buckets": dict(Counter(o["bucket"] for o in ev)), "types": dict(Counter(o["type"] for o in ev))}


def day_orders(obs):
    """Eligible days per period (calendar order): days with at least one observation."""
    out = {p: sorted({o["date"] for o in obs if o["period"] == p}) for p in ("development", "reference")}
    out["combined"] = out["development"] + out["reference"]
    return out


def primaries(obs, cuts, b=BOOT_B):
    """H1-H4 with Holm over the family (m = 4) and the fixed readings."""
    orders = day_orders(obs)
    res, counts = {}, {}
    for name, h in HYPOTHESES.items():
        items, counts[name] = matched_sets(obs, name, cuts, h["outcome"])
        res[name] = evaluate(items, orders, h, b=b)
    raw = {}
    for name, h in HYPOTHESES.items():
        per = res[name]["periods"]
        stopped = (per["development"]["days"] < MIN_DAYS or per["reference"]["days"] < MIN_DAYS
                   or res[name]["notEstimable"])
        raw[name] = None if stopped else per["combined"]["p"]
    adj = holm(raw)
    for name, h in HYPOTHESES.items():
        res[name]["pRaw"], res[name]["pHolm"] = raw[name], adj[name]
        res[name]["reading"], res[name]["note"] = reading(res[name], h, adj[name])
        res[name]["counts"] = dict(counts[name])
    return res


def direct_h2(obs):
    """Revision 0's H2, descriptive: day-level B60 rate after the first PRESSURE minus after the first REJECTION."""
    out = {}
    for typ in ("PRESSURE", "REJECTION"):
        per_day = {}
        for o in event_observations(obs, typ):
            if o["location"] == "INSIDE" and outcome_value(o, "B60") is not None:
                per_day.setdefault(o["date"], []).append(outcome_value(o, "B60"))
        out[typ] = {"days": len(per_day), "rate": _mean([_mean(v) for v in per_day.values()])}
    a, b = out["PRESSURE"]["rate"], out["REJECTION"]["rate"]
    out["difference"] = None if a is None or b is None else a - b
    return out


# ---------------------------------------------------------------- Q4 strata (section 9.2)

def medians(obs):
    """Development medians for the strata: OR width (per range type) and VIX level."""
    dev = [o for o in obs if o["period"] == "development"]
    width = {t: _median([o["facts"]["widthEm"] for o in dev if o["type"] == t]) for t in ("FULL", "SHORT")}
    return {"widthEm": width, "vix": _median([o["facts"]["vix"] for o in dev])}


def stratum_keys(o, med):
    f = o["facts"]
    w = med["widthEm"].get(o["type"])
    # vwapSide: is the latest close strictly on the boundary's side of VWAP (above VWAP for the high side)? Exact
    # Decimal comparison; a close equal to VWAP goes to "at or away". Values equal to a median go to the lower
    # group. A missing value is the group UNKNOWN, reported but not part of the ROBUST reading.
    vs = f.get("vwapSide")
    return {"vwapSide": UNKNOWN if vs is None else ("close toward boundary" if vs > 0 else "close at or away"),
            "mom30": UNKNOWN if f["mom30"] is None else ("toward" if f["mom30"] > 0 else "away or flat"),
            "width": UNKNOWN if w is None else ("wide" if f["widthEm"] > w else "narrow"),
            "vix": UNKNOWN if med["vix"] is None else ("high" if f["vix"] > med["vix"] else "low"),
            "bucket": o["bucket"], "type": o["type"]}


UNKNOWN = "UNKNOWN"


def robustness(items, med):
    out = {}
    keys = ("vwapSide", "mom30", "width", "vix", "bucket", "type")
    for k in keys:
        groups = {}
        for it in items:
            groups.setdefault(stratum_keys(it["event"], med)[k], []).append(it)
        out[k] = {str(v): dict(zip(("theta", "days"), point_stat(g))) for v, g in groups.items()}
    signs = [(_sign(v["theta"])) for per in out.values() for g, v in per.items()
             if g != UNKNOWN and v["days"] >= MIN_STRATUM_DAYS and v["theta"] is not None]
    verdict = None if not signs else ("ROBUST" if len(set(signs)) == 1 and signs[0] != 0 else "NOT ROBUST")
    return {"strata": out, "reading": verdict}


def _sign(x):
    return (x > 0) - (x < 0)


# ---------------------------------------------------------------- descriptive questions (section 9.3, 9.4)

def resolutions(events):
    """One side's day of events -> test cycles (start bucket, tests, resolution), breaks (bucket, resolution) and
    holds (bucket, retested, reversed). Open patterns at the day's end are 'unresolved'."""
    cycles, breaks, holds = [], [], []
    cyc = brk = hold = None
    for e in events:
        typ, b = e["type"], bucket_of(e["usable"]) or "other"
        if typ == "TEST":
            cyc = {"bucket": b, "tests": 1}
        elif typ == "PRESSURE":
            cyc["tests"] += 1
        elif typ == "REJECTION":
            cycles.append((cyc["bucket"], cyc["tests"], "REJECTION"))
            cyc = None
        elif typ == "BREAK":
            if cyc is not None:
                cycles.append((cyc["bucket"], cyc["tests"], "BREAK"))
                cyc = None
            brk = {"bucket": b}
        elif typ in ("HOLD", "FAILED_BREAKOUT"):
            breaks.append((brk["bucket"], typ))
            brk = None
            if typ == "HOLD":
                hold = {"bucket": b, "retest": False}
        elif typ == "RETEST_HELD":
            hold["retest"] = True
        elif typ == "BREAKOUT_REVERSAL":
            holds.append((hold["bucket"], hold["retest"], True))
            hold = None
    if cyc is not None:
        cycles.append((cyc["bucket"], cyc["tests"], "unresolved"))
    if brk is not None:
        breaks.append((brk["bucket"], "unresolved"))
    if hold is not None:
        holds.append((hold["bucket"], hold["retest"], False))
    return cycles, breaks, holds


def q1(days):
    """Resolution of test cycles, breaks and holds; state durations (phase 3 only)."""
    cycles, breaks, holds, durations = Counter(), Counter(), Counter(), {}
    for date, day in sorted(days.items()):
        if day.get("status") != "ok":
            continue
        typ, per = day["range"]["or1000Status"], period_of(date)
        recs = day["records"]
        for side in SIDES:
            cs, bs, hs = resolutions([e for e in day_events(recs) if e["side"] == side])
            for b, tests, res in cs:
                cycles[(typ, per, b, res, min(tests, 3))] += 1
            for b, res in bs:
                breaks[(typ, per, b, res)] += 1
            for b, retest, rev in hs:
                holds[(typ, per, b, retest, rev)] += 1
            prev = None
            for r in recs:
                s = r[side]
                if prev is not None and (s["state"], s["since"]) != (prev["state"], prev["since"]):
                    durations.setdefault(prev["state"], []).append(r["step"] - prev["since"])
                prev = s
            if prev is not None:
                durations.setdefault(prev["state"], []).append(LAST_EVENT_LABEL + BAR - prev["since"])
    return {"cycles": _keyed(cycles), "breaks": _keyed(breaks), "holds": _keyed(holds),
            "durations": {k: {"n": len(v), "median": _median(v), "mean": _mean(v)} for k, v in durations.items()}}


def _keyed(counter):
    return [{"key": list(k), "n": n} for k, n in sorted(counter.items(), key=lambda kv: [str(x) for x in kv[0]])]


def q2(obs):
    """Outcomes after the first event of each type per side and day (WINDOW), by side; day means."""
    out = {}
    for typ in EVENTS:
        ev = event_observations(obs, typ)
        for side in SIDES + ("both",):
            sel = [o for o in ev if side == "both" or o["side"] == side]
            row = {"days": len({o["date"] for o in sel})}
            for hz in tuple(str(h) for h in HORIZONS) + ("close",):
                for m in ("U", "D", "R", "B"):
                    per_day = {}
                    for o in sel:
                        v = (o["outcomes"].get(hz) or {}).get(m) if o.get("outcomes") else None
                        if v is not None:
                            per_day.setdefault(o["date"], []).append(v)
                    vals = [_mean(v) for v in per_day.values()]
                    row[f"{m}{hz}"] = {"mean": _mean(vals), "median": _median(vals), "days": len(vals)}
            out[f"{typ}/{side}"] = row
    return out


def companions(obs, days):
    """Section 6.1's descriptive companions (no reading). Pullback shrinkage: every PRESSURE observed in the window,
    U60 and B60 day means by its shrinking flag (all four values reported, NOT_APPLICABLE and UNKNOWN included).
    TWO_SIDED: days by period, range type and the time bucket at which it became available (the second side's first
    break); it never marks an earlier step."""
    acc = {}
    for o in obs:
        for e in o["nowEvents"]:
            if e["type"] != "PRESSURE":
                continue
            s = e["shrinking"]
            for key in ("U60", "B60"):
                v = outcome_value(o, key)
                if v is not None:
                    acc.setdefault((s, key), {}).setdefault(o["date"], []).append(v)
    shrink = [{"shrinking": s, "outcome": k, "days": len(d), "events": sum(len(v) for v in d.values()),
               "mean": _mean([_mean(v) for v in d.values()])} for (s, k), d in sorted(acc.items())]
    two = Counter()
    for date, day in sorted(days.items()):
        if day.get("status") != "ok" or period_of(date) is None:
            continue
        step = day["records"][-1]["twoSided"] if day["records"] else None
        two[(period_of(date), day["range"]["or1000Status"],
             "no" if step is None else (bucket_of(step) or "after 14:40"))] += 1
    return {"pullbackShrinkage": shrink, "pullbacks": pullback_table(obs, days), "twoSided": _keyed(two)}


def pullback_table(obs, days):
    """The newest pullback of every PRESSURE observed in the window, by status and test count: count, median depth
    in points, EM60(T) and OR-width units (only where a depth exists), median minutes and bars between."""
    acc = {}
    for o in obs:
        for e in o["nowEvents"]:
            if e["type"] != "PRESSURE":
                continue
            p = e["pullbacks"][-1]
            r = days[o["date"]]["range"]
            width = float(r["or1000High"] - r["or1000Low"])
            d = None if p["depth"] is None else float(p["depth"])
            acc.setdefault((p["status"], min(e["tests"], 4)), []).append(
                (d, None if d is None else d / o["facts"]["em60"], None if d is None else d / width, p["minutes"],
                 p["barsBetween"]))
    return [{"status": s, "tests": f"{t}+" if t == 4 else t, "n": len(v),
             "medianDepthPts": _median([x[0] for x in v]), "medianDepthEm60": _median([x[1] for x in v]),
             "medianDepthWidth": _median([x[2] for x in v]), "medianMinutes": _median([x[3] for x in v]),
             "medianBarsBetween": _median([x[4] for x in v])} for (s, t), v in sorted(acc.items())]


def event_age_table(obs):
    """Mean U60 (day means) by state x State Age bucket, every observation step; descriptive."""
    acc = {}
    for o in obs:
        v = outcome_value(o, "U60")
        if v is None:
            continue
        acc.setdefault((o["state"], age_bucket(o["stateAge"])), {}).setdefault(o["date"], []).append(v)
    return [{"state": s, "age": a, "days": len(d), "meanU60": _mean([_mean(v) for v in d.values()])}
            for (s, a), d in sorted(acc.items())]


def vix_add_classes(e, event_type, points):
    """The event-anchored and fixed-window confirmation classes at an event observation (toward the boundary: up
    for the high side). The anchor is the end of the event's origin bar; only points at or before T are read."""
    ev = next(x for x in e["nowEvents"] if x["type"] == event_type)
    anchor = ev["origin"] + BAR
    require(anchor <= e["t"], "an anchor after the step")
    nets = {k: m12.leg(points, anchor, e["t"], k, m12.anchor_value(points, anchor, k))["net"] for k in ("vix", "add")}
    direction = "up" if e["side"] == "HIGH" else "down"
    f = e["facts"]
    return {"anchored": m12.confirmation(direction, nets["vix"], nets["add"]),
            "fixed": m12.confirmation(direction, f["vixChange30mPct"], f["addChange15m"]),
            "vixNet": nets["vix"], "addNet": nets["add"]}


def vix_add_descriptive(items, event_type, days):
    """By confirmation class: count, mean outcome and mean matched difference; descriptive only (section 9.3)."""
    rows = {}
    for it in items:
        e = it["event"]
        cls = vix_add_classes(e, event_type, days[e["date"]].get("points") or [])
        ys = [y for _, y, _ in it["controls"]]
        diff = it["y"] - math.fsum(ys) / len(ys)
        for kind in ("anchored", "fixed"):
            rows.setdefault((kind, cls[kind]), []).append((it["y"], diff))
    return [{"kind": k, "class": c, "n": len(v), "meanY": _mean([a for a, _ in v]),
             "meanDiff": _mean([b for _, b in v])} for (k, c), v in sorted(rows.items())]


def strike_distances(entries):
    """Section 9.4, fixed in phase 2 from the base-cell entries (outcome-free): the standardized median
    |K - S| / entryEmPts and the points median, with the standardized tercile cutpoints."""
    std = [abs(float(e["shortStrike"]) - float(e["spx"])) / float(e["entryEmPts"]) for e in entries]
    pts = [abs(float(e["shortStrike"]) - float(e["spx"])) for e in entries]
    return {"k": statistics.median(std), "kPts": statistics.median(pts),
            "terciles": [float(q) for q in np.quantile(np.asarray(std, float), [1 / 3, 2 / 3])]}


def protected_entry(e, day):
    """At entry: SPX < H < short strike (CALL) or short strike < Lo < SPX (PUT)."""
    high, low = float(day["range"]["or1000High"]), float(day["range"]["or1000Low"])
    s, k = float(e["spx"]), float(e["shortStrike"])
    return s < high < k if e["side"] == "CALL" else k < low < s


def q5a(entries, days, dist):
    """v3 entries (outcome fields joined in phase 3): protected vs not, within strike-distance terciles."""
    groups = {}
    for e in entries:
        day = days.get(e["date"])
        if day is None or day.get("status") != "ok":
            continue
        k_std = abs(float(e["shortStrike"]) - float(e["spx"])) / float(e["entryEmPts"])
        q = dist["terciles"]
        terc = 0 if k_std <= q[0] else (1 if k_std <= q[1] else 2)
        step = m12.step_of(e["entryTime"])
        prot = protected_entry(e, day)
        through = None
        if prot:
            labels = [m for m in range(step, LAST_OUTCOME_LABEL + 1, BAR) if m in day["bars"]]
            lvl = day["range"]["or1000High"] if e["side"] == "CALL" else day["range"]["or1000Low"]
            through = any((day["bars"][m].c > lvl) if e["side"] == "CALL" else (day["bars"][m].c < lvl)
                          for m in labels)
        key = (terc, prot, e["side"], "10:00" if step == OPEN_STEP else (bucket_of(step) or "after 14:40"))
        groups.setdefault(key, []).append({"maxMove": e.get("maxMoveTowardShortEm"), "d60": e.get("distanceAt60mEm"),
                                           "stop": e.get("exitReason") == m11.STOP, "through": through})
    return [{"tercile": k[0], "protected": k[1], "side": k[2], "time": k[3], "n": len(v),
             "meanMaxMove": _mean([x["maxMove"] for x in v]), "meanD60": _mean([x["d60"] for x in v]),
             "stopRate": _mean([float(x["stop"]) for x in v]),
             "throughRate": _mean([float(x["through"]) for x in v if x["through"] is not None])}
            for k, v in sorted(groups.items(), key=lambda kv: [str(x) for x in kv[0]])]


def q5b(days, dist):
    """Market level at Q5_STEPS: hypothetical strikes S_T +- k * EMrem(T) (standardized) and S_T +- kPts; protected =
    INSIDE with the boundary strictly between S_T and the strike; strike reached within 60 minutes / to 15:40."""
    acc = {}
    for date, day in sorted(days.items()):
        if day.get("status") != "ok":
            continue
        by_step = day["byStep"]
        for t in Q5_STEPS:
            f = facts_at(day, t)
            if f is None or f["em60"] is None or by_step[t]["location"] != "INSIDE":
                continue
            high, low = float(day["range"]["or1000High"]), float(day["range"]["or1000Low"])
            s = f["spx"]
            for version, dist_pts in (("standardized", dist["k"] * f["emRem"]), ("points", dist["kPts"])):
                for side in SIDES:
                    strike = s + dist_pts if side == "HIGH" else s - dist_pts
                    prot = s < high < strike if side == "HIGH" else strike < low < s
                    row = {}
                    for key, end in (("60", t + 60), ("close", LAST_OUTCOME_LABEL)):
                        labels = list(range(t + BAR, end + 1, BAR))
                        if any(m not in day["bars"] for m in labels):
                            row[key] = None
                            continue
                        if side == "HIGH":
                            row[key] = max(float(day["bars"][m].h) for m in labels) >= strike
                        else:
                            row[key] = min(float(day["bars"][m].l) for m in labels) <= strike
                    acc.setdefault((version, hhmm(t), side, prot), []).append(row)
    out = []
    for (version, step, side, prot), rows in sorted(acc.items(), key=lambda kv: [str(x) for x in kv[0]]):
        # one observation per day in a row (one step, one side), so the row's units are distinct days; the same day
        # appears in other rows, and rows are not independent of each other
        r = {"version": version, "step": step, "side": side, "protected": prot, "days": len(rows)}
        for key in ("60", "close"):
            vals = [x[key] for x in rows if x[key] is not None]
            r[f"reach{key}"] = {"n": len(vals), "hits": sum(vals), "missing": len(rows) - len(vals),
                                "rate": _mean([float(v) for v in vals])}
        out.append(r)
    for r in out:
        other = next((x for x in out if (x["version"], x["step"], x["side"]) == (r["version"], r["step"], r["side"])
                      and x["protected"] != r["protected"]), None)
        if r["protected"] and other:
            for key in ("60", "close"):
                a, b = r[f"reach{key}"], other[f"reach{key}"]
                r[f"fisher{key}"] = m12.fisher(a["hits"], a["n"] - a["hits"], b["hits"], b["n"] - b["hits"])
    return out


Q6_GROUPS = {"BREAK_PENDING": "BROKEN-TOWARD", "HELD": "BROKEN-TOWARD", "TESTED": "TESTING", "PRESSURE": "TESTING",
             "REJECTED": "RESOLVED-AWAY", "FAILED": "RESOLVED-AWAY", "REVERSED": "RESOLVED-AWAY",
             "UNTESTED": "UNTESTED"}


def stop_states(stops, days):
    """The threatened side's state at each stop step (states only; classes are not read here)."""
    out = []
    for s in stops:
        day = days.get(s["date"])
        side = "HIGH" if s["side"] == "CALL" else "LOW"
        if day is None or day.get("status") != "ok":
            out.append({**s, "group": "UNKNOWN (day)"})
            continue
        step = m12.step_of(s["stopTime"])
        r = day["byStep"].get(step)
        if r is None or not r["valid"]:
            out.append({**s, "group": "UNKNOWN (no current bar)"})
            continue
        snap = r[side]
        out.append({**s, "state": snap["state"], "stateAge": step - snap["since"], "last": snap["last"],
                    "eventAge": None if snap["last"] is None else step - snap["last"][1],
                    "location": side_location(r["location"], side), "twoSided": r["twoSided"] is not None,
                    "group": Q6_GROUPS[snap["state"]]})
    return out


def q6(stop_rows):
    """M vs L by group, with a descriptive Fisher p for BROKEN-TOWARD vs the other identified groups (phase 3;
    classes joined). Every stop is kept; UNKNOWN groups are counted and left out of the Fisher table only."""
    table = Counter((r["group"], r["cls"]) for r in stop_rows)
    known = {(g, k): n for (g, k), n in table.items() if not g.startswith(UNKNOWN)}
    a = known.get(("BROKEN-TOWARD", "L"), 0)
    b = known.get(("BROKEN-TOWARD", "M"), 0)
    c = sum(n for (g, k), n in known.items() if g != "BROKEN-TOWARD" and k == "L")
    d = sum(n for (g, k), n in known.items() if g != "BROKEN-TOWARD" and k == "M")
    return {"table": [{"group": g, "cls": k, "n": n} for (g, k), n in sorted(table.items())],
            "stops": len(stop_rows), "identified": sum(known.values()),
            "unidentified": len(stop_rows) - sum(known.values()),
            "fisherTable": {"brokenTowardL": a, "brokenTowardM": b, "otherL": c, "otherM": d},
            "brokenTowardFisherP": m12.fisher(a, b, c, d)}


# ---------------------------------------------------------------- extraction, coverage and scoring

ENTRY_FIELDS = {"date", "entryTime", "side", "spx", "shortStrike", "entryEmPts"}
STOP_FIELDS = {"date", "entryTime", "side", "stopTime"}


def extract(run):
    """Phase 2 input: entries (entry attributes only) and stops (times only); the run's data-error dates."""
    trades = (run.get("details") or {}).get("trades") or []
    entries = [{"date": t["date"], "entryTime": t["entryTime"], "side": t["side"], "spx": t["spxAtEntry"],
                "shortStrike": t["shortStrike"], "entryEmPts": t["entryEmPts"]} for t in trades]
    stops = [{"date": t["date"], "entryTime": t["entryTime"], "side": t["side"], "stopTime": t["exitTime"]}
             for t in trades if t.get("exitReason") == m11.STOP]
    errors = sorted({e.get("date") for e in (run.get("details") or {}).get("dataErrors") or []})
    return {"entries": entries, "stops": stops, "dataErrors": errors}


def extracted_problems(ex):
    out = []
    extra = set(ex) - {"entries", "stops", "dataErrors", "source"}
    if extra:
        out.append(f"unexpected keys {sorted(extra)}")
    for key, allowed in (("entries", ENTRY_FIELDS), ("stops", STOP_FIELDS)):
        for row in ex.get(key) or []:
            if set(row) != allowed:
                out.append(f"{key}: fields {sorted(row)}")
                break
    return out


def prepare(days, second=None):
    """Replay every usable day; with the second replay, compare every event and step (section 5)."""
    mismatches = {}
    for date, day in days.items():
        if day.get("status") != "ok":
            continue
        day["records"] = replay(day)
        day["byStep"] = {r["step"]: r for r in day["records"]}
        if second is not None:
            diff = compare_second(day, second)
            if diff:
                mismatches[date] = diff[:5]
    return mismatches


def compare_second(day, second):
    main = day["records"]
    other = second.replay(day)
    out = []
    ev_main = [(e["side"], e["type"], e["bar"], e["origin"], e["usable"]) for e in day_events(main)]
    ev_other = [(e["side"], e["type"], e["bar"], e["origin"], e["usable"]) for e in other["events"]]
    if ev_main != ev_other:
        out.append(("events", ev_main[:3], ev_other[:3]))
    pb_main = [(e["side"], e["bar"], tuple((p["depth"], p["status"], p["barsBetween"], p["minutes"])
                                          for p in e["pullbacks"]), e["shrinking"])
               for e in day_events(main) if e["type"] == "PRESSURE"]
    pb_other = [(e["side"], e["bar"], tuple(e["pullbacks"]), e["shrinking"]) for e in other["events"]
                if e["type"] == "PRESSURE"]
    if pb_main != pb_other:
        out.append(("pullbacks", pb_main[:2], pb_other[:2]))
    info = main[-1]["twoSidedInfo"] if main else None
    mine = None if info is None else (info["available"], info["first"]["side"], info["first"]["usable"],
                                      info["second"]["side"], info["second"]["usable"])
    if mine != other.get("twoSidedInfo"):
        out.append(("twoSided", mine, other.get("twoSidedInfo")))
    for r in main:
        o = other["steps"].get(r["step"])
        mine = (r["location"], r["HIGH"]["state"], r["HIGH"]["since"], r["LOW"]["state"], r["LOW"]["since"],
                r["twoSided"])
        if o != mine:
            out.append((hhmm(r["step"]), mine, o))
    return out


def load_second():
    return _load("m015_or_boundary_check", "m015-or-boundary-check.py")


def day_class(day):
    """FULL / SHORT for a usable day; otherwise its status (closed, engine data error, range UNKNOWN (reason))."""
    return day["range"]["or1000Status"] if day.get("status") == "ok" else day.get("status")


def range_coverage(days):
    """1. Opening range: day classes by period; dropped bar records (date, label, reason); missing and AMBIGUOUS
    bars at the event labels 10:00-15:55; days whose VIX / ADD history could not be parsed."""
    classes = Counter((period_of(d) or "outside", day_class(day)) for d, day in days.items())
    problems = [{"date": d, **p} for d, day in sorted(days.items()) for p in day.get("barProblems") or []]
    missing, amb, hist = Counter(), Counter(), []
    for d, day in sorted(days.items()):
        if day.get("pointsError"):
            hist.append({"date": d, "error": day["pointsError"]})
        if day.get("status") != "ok":
            continue
        missing[period_of(d)] += sum(1 for m in range(FIRST_EVENT_LABEL, LAST_EVENT_LABEL + 1, BAR)
                                     if m not in day["bars"])
        amb[period_of(d)] += sum(1 for r in day["records"] if r["ambiguous"])
    return {"days": _keyed(classes), "droppedBarRecords": problems, "missingEventBars": dict(missing),
            "ambiguousBars": dict(amb), "historyErrors": hist}


def event_coverage(days):
    """2. Events: count and distinct days by type x side x period x range type; first usable time per type x side x
    period; usable time of day (design buckets and clock hours); minutes from origin to usable (the event's age when
    it becomes usable); VIX / ADD availability at the usable step; pullback and shrinking flags of PRESSURE;
    TWO_SIDED availability."""
    rows, first, hours, buckets, lag, vix_add, pb, shrink, two = ({}, {}, Counter(), Counter(), {}, Counter(),
                                                                  Counter(), Counter(), Counter())
    for date, day in sorted(days.items()):
        if day.get("status") != "ok":
            continue
        per, typ = period_of(date), day["range"]["or1000Status"]
        pts = day.get("points") or []
        for e in day_events(day["records"]):
            key = (e["type"], e["side"], per, typ)
            r = rows.setdefault(key, {"events": 0, "days": set()})
            r["events"] += 1
            r["days"].add(date)
            k2 = (e["type"], e["side"], per)
            first[k2] = min(first.get(k2, 10 ** 6), e["usable"])
            hours[(e["type"], f"{e['usable'] // 60:02d}h")] += 1
            buckets[(e["type"], bucket_of(e["usable"]) or ("after 14:40" if e["usable"] > WINDOW[1] else "-"))] += 1
            lag.setdefault(e["type"], []).append(e["usable"] - e["origin"])
            vix_add[(e["type"], m12.asof(pts, e["usable"], "vix") is not None,
                     m12.asof(pts, e["usable"], "add") is not None)] += 1
            if e["type"] == "PRESSURE":
                pb.update(p["status"] for p in e["pullbacks"][-1:])
                shrink[e["shrinking"]] += 1
        info = day["records"][-1]["twoSidedInfo"] if day["records"] else None
        two[(per, typ, "no" if info is None else (bucket_of(info["available"]) or "after 14:40"))] += 1
    return {"rows": [{"key": list(k), "events": v["events"], "days": len(v["days"])}
                     for k, v in sorted(rows.items())],
            "firstUsable": [{"key": list(k), "time": hhmm(v)} for k, v in sorted(first.items())],
            "byHour": _keyed(hours), "byBucket": _keyed(buckets),
            "originToUsableMinutes": {k: {"n": len(v), "median": _median(v), "max": max(v)}
                                      for k, v in sorted(lag.items())},
            "vixAddAtUsable": _keyed(vix_add), "pullbackStatus": dict(pb), "shrinkingFlags": dict(shrink),
            "twoSidedDays": _keyed(two)}


def entry_coverage(entries, days):
    """3. v3 entries: per entry, the state of the threatened side (CALL: OR High; PUT: OR Low) and of the other
    side, the latest event and its age, and which event types were already usable at the entry step (usable <=
    entry step), split 10:00 / later and CALL / PUT."""
    states, avail, latest, n = Counter(), Counter(), Counter(), Counter()
    for e in entries:
        day = days.get(e["date"])
        step = m12.step_of(e["entryTime"])
        tg = "10:00" if step == OPEN_STEP else "after 10:00"
        n[(tg, e["side"])] += 1
        if day is None or day.get("status") != "ok":
            states[(tg, e["side"], "day not usable", "-")] += 1
            continue
        own = "HIGH" if e["side"] == "CALL" else "LOW"
        other = "LOW" if own == "HIGH" else "HIGH"
        r = day["byStep"][step]
        states[(tg, e["side"], r[own]["state"], r[other]["state"])] += 1
        for which, side in (("own", own), ("other", other)):
            for typ, u in r[side]["first"].items():
                require(u <= step, "an event counted at an entry before it was usable")
                avail[(tg, e["side"], which, typ)] += 1
        last = r[own]["last"]
        latest[(tg, e["side"], "none" if last is None else last[0],
                "-" if last is None else age_bucket(step - last[1]))] += 1
    return {"entries": _keyed(n), "states": _keyed(states), "eventsUsableAtEntry": _keyed(avail),
            "latestOwnSideEvent": _keyed(latest)}


def first_event_funnel(days, obs, event):
    """Every side-day's first event of a type -> why it is or is not an observation (outside the window, VIX
    unknown at T); the end-of-day record is used only to count, never to mark an earlier step."""
    seen = {(o["date"], o["side"]) for o in event_observations(obs, event)}
    out = Counter()
    for date, day in sorted(days.items()):
        if day.get("status") != "ok" or period_of(date) is None or not day["records"]:
            continue
        for side in SIDES:
            u = day["records"][-1][side]["first"].get(event)
            if u is None:
                continue
            if not WINDOW[0] <= u <= WINDOW[1]:
                out["outside 10:05-14:40"] += 1
            elif (date, side) in seen:
                out["observation"] += 1
            else:
                f = facts_at(day, u)
                out["VIX unknown at T" if f is not None and f["em60"] is None else "other"] += 1
    return dict(out)


def control_coverage(items):
    """5. Events and controls of one hypothesis by period and side; control reuse; the controls' states."""
    by = {}
    reuse = Counter()
    states = Counter()
    for it in items:
        k = (it["period"], it["side"])
        r = by.setdefault(k, {"events": 0, "eventDays": set(), "controlObs": 0, "controlDays": set()})
        r["events"] += 1
        r["eventDays"].add(it["date"])
        r["controlObs"] += len(it["controls"])
        for d, _, c in it["controls"]:
            r["controlDays"].add(d)
            reuse[d] += 1
            states[c["state"]] += 1
    per = [{"period": p, "side": s, "events": v["events"], "eventDays": len(v["eventDays"]),
            "controlObservations": v["controlObs"], "distinctControlDays": len(v["controlDays"])}
           for (p, s), v in sorted(by.items())]
    uses = list(reuse.values())
    return {"byPeriodSide": per, "controlsPerEvent": {"min": min((len(i["controls"]) for i in items), default=None),
                                                       "median": _median([len(i["controls"]) for i in items])},
            "controlDayReuse": {"days": len(uses), "median": _median(uses), "max": max(uses, default=None)},
            "controlStates": dict(states)}


def coverage(days, extracted):
    """Phase 2, outcome-free (section 7). No outcome, transition or duration is computed."""
    obs, skipped = observations(days, with_outcomes=False)
    cuts = tercile_cutpoints(obs)
    matching = {}
    for name, h in HYPOTHESES.items():
        items, counts = matched_sets(obs, name, cuts)
        per = {p: len({i["date"] for i in items if i["period"] == p}) for p in ("development", "reference")}
        red = redundancy(items)
        short = [p for p, n in per.items() if n < MIN_DAYS]
        stop = ("INSUFFICIENT EVIDENCE" if short else "NOT ESTIMABLE" if not_estimable(red) else "proceed")
        matching[name] = {"event": h["event"], "location": h["location"], "eventDays": per,
                          "periodsBelowMinimum": short, "funnel": first_event_funnel(days, obs, h["event"]),
                          "counts": dict(counts), "controls": control_coverage(items), "redundancy": red,
                          "redundancyTriggered": not_estimable(red), "stopRule": stop,
                          "eligibleForScoring": stop == "proceed"}
    rows = stop_states(extracted["stops"], days)
    stops = Counter(r["group"] for r in rows)
    return {"rangeCoverage": range_coverage(days), "skippedSteps": dict(skipped), "observations": len(obs),
            "eventCoverage": event_coverage(days), "entryCoverage": entry_coverage(extracted["entries"], days),
            "positionMonitoring": "not in the approved coverage scope (section 7.1); not computed",
            "terciles": cuts, "medians": medians(obs), "matching": matching,
            "atStops": {"groups": dict(stops), "stops": len(rows),
                        "identified": sum(n for g, n in stops.items() if not g.startswith(UNKNOWN))},
            "strikeDistance": strike_distances(extracted["entries"])}


def score(days, cov, base_run, stop_class, b=BOOT_B):
    """Phase 3: one scoring with the coverage's fixed cutpoints, medians and strike distances. stop_class(trade)
    gives A025's class of a stop; it is called here and nowhere else."""
    obs, skipped = observations(days, with_outcomes=True)
    cuts, med = cov["terciles"], cov["medians"]
    prim = primaries(obs, cuts, b=b)
    robust, vixadd = {}, {}
    for name, h in HYPOTHESES.items():
        items, _ = matched_sets(obs, name, cuts, h["outcome"])
        robust[name] = robustness(items, med)
        vixadd[name] = vix_add_descriptive(items, h["event"], days)
    trades = base_run["details"]["trades"]
    entries = [{"date": t["date"], "entryTime": t["entryTime"], "side": t["side"], "spx": t["spxAtEntry"],
                "shortStrike": t["shortStrike"], "entryEmPts": t["entryEmPts"],
                "maxMoveTowardShortEm": t.get("maxMoveTowardShortEm"),
                "distanceAt60mEm": t.get("distanceAt60mEm"), "exitReason": t.get("exitReason")} for t in trades]
    stops = [t for t in trades if t.get("exitReason") == m11.STOP]
    rows = stop_states([{"date": t["date"], "entryTime": t["entryTime"], "side": t["side"], "stopTime": t["exitTime"]}
                        for t in stops], days)
    for r, t in zip(rows, stops):
        r["cls"] = stop_class(t)
    classes = dict(Counter(r["cls"] for r in rows))
    return {"skippedSteps": dict(skipped), "observations": len(obs), "primaries": prim, "directH2": direct_h2(obs),
            "h2Primary": H2_PRIMARY, "companions": companions(obs, days),
            "robustness": robust, "vixAdd": vixadd, "q1": q1(days), "q2": q2(obs), "eventAge": event_age_table(obs),
            "q5a": q5a(entries, days, cov["strikeDistance"]), "q5b": q5b(days, cov["strikeDistance"]),
            "q6": q6(rows), "q6Stops": rows, "stopClasses": classes}


def load_days(raw_dir, data_errors):
    days = {}
    for date in raw_dates(raw_dir):
        days[date] = load_day(raw_dir, date)
        if date in data_errors:
            days[date] = {"status": "engine data error"}
    return days


def check_read_dates():
    late = [d for d in READ_DATES if d > LAST_OPEN]
    if late:
        raise ReadGuardError(f"dates after {LAST_OPEN} were read: {late[:3]}")


def run_extract(base_run_path, out_path):
    run = m12._read_json(base_run_path)
    if run.get("runId") != BASE_RUN or run.get("status") != "COMPLETED":
        raise ValueError(f"expected the completed base run {BASE_RUN}")
    ex = extract(run)
    if (len(ex["entries"]), len(ex["stops"])) != (EXPECTED_ENTRIES, EXPECTED_STOPS):
        raise ValueError("unexpected entry or stop counts")
    ex["source"] = {"runId": run["runId"], "sha256": m12.sha256(base_run_path)}
    m11._write_new(out_path, json.dumps(ex, indent=2, sort_keys=True) + "\n")
    return ex


def run_coverage(raw_dir, extracted_path, prefix, require_clean=True):
    """Every provenance check runs before any raw file is read; any failure stops the run with no output."""
    prov = m12.provenance()
    m12.check_provenance(prov, require_clean)
    code = code_binding()
    ex = m12._read_json(extracted_path)
    problems = extracted_problems(ex)
    if problems:
        raise ValueError("; ".join(problems))
    if (ex.get("source") or {}).get("runId") != BASE_RUN:
        raise ValueError(f"the extracted input does not come from the base run {BASE_RUN}")
    days = load_days(raw_dir, set(ex["dataErrors"]))
    mismatches = prepare(days, load_second())
    if mismatches:
        raise ValueError(f"second replay mismatches on {len(mismatches)} days: coverage stops")
    check_read_dates()
    checked = sum(1 for d in days.values() if d.get("status") == "ok")
    name = Path(extracted_path).name
    inputs = {name: m12.sha256(extracted_path), "extractedSource": ex.get("source")}
    raw = _raw_binding()
    rep = {"provenance": prov, "code": code, "inputs": inputs, "rawFiles": raw,
           "provenanceRecord": provenance_record(prov, code, raw, ex.get("source"),
                                                 {"coverageInput": {"name": name, "sha256": inputs[name]}}),
           "readGuard": {"lastOpen": LAST_OPEN, "maxDateRead": max(READ_DATES)},
           "readDates": sorted(set(READ_DATES)), "secondReplay": {"daysChecked": checked, "mismatchDays": 0},
           **coverage(days, ex)}
    require_same_code(code)
    m12.write_outputs(prefix, rep, render_coverage)
    return rep


def provenance_record(prov, code, raw, base_run, extra):
    """One block with everything a run is bound to: commit, design, scripts (path and full SHA-256, sorted), raw
    data, base run, the run's own inputs, and the Python / numpy versions (metadata, not checked)."""
    return {"commit": prov.get("commit"), "clean": prov.get("clean"), "autocrlf": prov.get("autocrlf"),
            "design": code["design"], "scripts": code["scripts"],
            "rawData": {"files": len(raw["files"]), "overall": raw["overall"]},
            "baseRun": base_run, **extra, "environment": environment()}


SCRIPTS_DIR = Path(__file__).resolve().parent
REPO = SCRIPTS_DIR.parent
DESIGN = REPO / "strategies" / "odte-spx-credit-spread" / "research" / "M015-opening-range-boundary-behaviour.md"


def _rel(path):
    return Path(path).resolve().relative_to(REPO).as_posix()


def project_script_files(roots):
    """Every project script (a .py file in scripts/) reachable from the given modules through module-level module
    references, followed transitively. Helpers here are loaded with importlib and never registered in sys.modules,
    so sys.modules cannot be used to find them."""
    files, seen, stack = set(), set(), list(roots)
    while stack:
        mod = stack.pop()
        if id(mod) in seen:
            continue
        seen.add(id(mod))
        f = getattr(mod, "__file__", None)
        if not f or Path(f).resolve().parent != SCRIPTS_DIR:
            continue
        files.add(Path(f).resolve())
        stack.extend(v for v in vars(mod).values() if isinstance(v, types.ModuleType))
    return files


def code_binding():
    """Repo-relative path and SHA-256 of the design document and of every script file the run loads: this script,
    the second replay and all helpers they load (directly or through other helpers), sorted by path."""
    roots = [v for v in globals().values() if isinstance(v, types.ModuleType)] + [load_second()]
    files = project_script_files(roots) | {Path(__file__).resolve()}
    return {"design": {"path": _rel(DESIGN), "sha256": m12.sha256(DESIGN) if DESIGN.exists() else None},
            "scripts": [{"path": _rel(f), "sha256": m12.sha256(f)} for f in sorted(files, key=_rel)]}


def environment():
    return {"python": platform.python_version(), "numpy": np.__version__}


def require_same_code(start):
    """The scripts and the design must be unchanged at the end of a run, and no further script may have been
    loaded during it."""
    if code_binding() != start:
        raise ValueError("the design or a script changed, or another script was loaded, during the run: stops")


def _raw_binding():
    files = {d: RAW_HASHES[d] for d in sorted(RAW_HASHES)}
    overall = m12.hashlib.sha256("".join(f"{d}:{h}\n" for d, h in files.items()).encode()).hexdigest()
    return {"files": files, "overall": overall}


def run_score(raw_dir, coverage_path, base_run_path, prefix, require_clean=True):
    """Every provenance check runs before any raw file is read; any failure stops the run with no output."""
    prov = m12.provenance()
    m12.check_provenance(prov, require_clean)
    cov = m12._read_json(coverage_path)
    cprov = cov.get("provenance") or {}
    if require_clean and not cprov.get("ok"):
        raise ValueError("the coverage report's provenance was not confirmed")
    problem = m12.same_scripts(cprov.get("commit"), prov["commit"])
    if problem:
        raise ValueError(problem)
    code = code_binding()
    if code != cov.get("code"):
        raise ValueError("the design or a script differs from the coverage run: scoring stops")
    run = m12._read_json(base_run_path)
    if run.get("runId") != BASE_RUN:
        raise ValueError(f"expected the base run {BASE_RUN}")
    base_sha = m12.sha256(base_run_path)
    source = (cov.get("inputs") or {}).get("extractedSource") or {}
    if source.get("runId") != BASE_RUN or source.get("sha256") != base_sha:
        raise ValueError("the base run differs from the one the coverage input was extracted from: scoring stops")
    errors = {e.get("date") for e in run["details"].get("dataErrors") or []}
    days = load_days(raw_dir, errors)
    if prepare(days, load_second()):
        raise ValueError("second replay mismatches: scoring stops")
    raw = _raw_binding()
    if raw["files"] != (cov.get("rawFiles") or {}).get("files"):
        raise ValueError("the raw files differ from those the coverage read")

    def stop_class(t):
        return m11.stop_class(t, t["exitTime"], m12.load_candles(raw_dir, t["date"]), t["date"])["cls"]

    rep = score(days, cov, run, stop_class)
    if rep["stopClasses"] != A025_BASE_CLASSES:
        raise ValueError(f"stop classes {rep['stopClasses']} differ from A025's {A025_BASE_CLASSES}")
    check_read_dates()
    cov_sha = m12.sha256(coverage_path)
    record = provenance_record(prov, code, raw, {"runId": BASE_RUN, "sha256": base_sha},
                               {"coverage": {"name": Path(coverage_path).name, "sha256": cov_sha,
                                             "commit": cprov.get("commit")},
                                "coverageInput": (cov.get("provenanceRecord") or {}).get("coverageInput")})
    out = {"provenance": prov, "coverageCommit": cprov.get("commit"), "code": code, "provenanceRecord": record,
           "inputs": {Path(coverage_path).name: cov_sha, Path(base_run_path).name: base_sha},
           "rawFiles": raw, "readDates": sorted(set(READ_DATES) | set(d10.READ_DATES)), **rep}
    require_same_code(code)
    m12.write_outputs(prefix, out, render_score)
    return out


def _f(x, digits=3):
    return "-" if x is None else f"{x:.{digits}f}"


def _table(head, rows):
    return ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)] + \
        ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]


def render_coverage(rep):
    prov, code = rep["provenance"], rep["code"]
    rc, ec, en = rep["rangeCoverage"], rep["eventCoverage"], rep["entryCoverage"]
    L = ["# M015 Phase 2 coverage (outcome-free)", "",
         "No outcome, excursion, breakout rate, strike touch, P&L, transition or duration is computed here.", "",
         "## Provenance", "",
         f"- Commit `{prov['commit']}`; clean {prov['clean']}; core.autocrlf `{prov['autocrlf']}`; ok {prov['ok']}.",
         f"- Design: `{code['design']['path']}` sha256 `{code['design']['sha256']}`.",
         f"- Scripts ({len(code['scripts'])}):", *[f"  - `{x['path']}` sha256 `{x['sha256']}`" for x in code["scripts"]],
         f"- Inputs: {rep['inputs']}.", f"- Environment: {rep['provenanceRecord']['environment']}.",
         f"- Raw files: {len(rep['rawFiles']['files'])}, overall SHA-256 `{rep['rawFiles']['overall']}`.",
         f"- Read guard: last open {rep['readGuard']['lastOpen']}, latest date read {rep['readGuard']['maxDateRead']}.",
         f"- Second replay: {rep['secondReplay']}.", "", "## 1. Opening range", ""]
    L += _table(("period", "class", "days"), [(*r["key"], r["n"]) for r in rc["days"]])
    L += ["", f"Dropped bar records: {len(rc['droppedBarRecords'])} {rc['droppedBarRecords'][:20]}",
          f"Missing bars 10:00-15:55 on usable days: {rc['missingEventBars']}; AMBIGUOUS bars: {rc['ambiguousBars']};"
          f" history errors: {rc['historyErrors']}.", f"Steps skipped for observations: {rep['skippedSteps']}; "
          f"observations (side-steps 10:05-14:40): {rep['observations']}.", "", "## 2. Events", ""]
    L += _table(("type", "side", "period", "range", "events", "days"),
                [(*r["key"], r["events"], r["days"]) for r in ec["rows"]])
    L += ["", "First usable time:", ""]
    L += _table(("type", "side", "period", "first usable"), [(*r["key"], r["time"]) for r in ec["firstUsable"]])
    L += ["", "Usable time of day (clock hour):", ""]
    L += _table(("type", "hour", "events"), [(*r["key"], r["n"]) for r in ec["byHour"]])
    L += ["", "Minutes from origin to usable (age at availability):", ""]
    L += _table(("type", "n", "median", "max"), [(k, v["n"], v["median"], v["max"])
                                                 for k, v in ec["originToUsableMinutes"].items()])
    L += ["", f"VIX / ADD known at the usable step (type, VIX, ADD): {ec['vixAddAtUsable']}",
          f"Newest pullback status at PRESSURE: {ec['pullbackStatus']}; shrinking flags: {ec['shrinkingFlags']}.",
          f"TWO_SIDED (period, range, bucket when available): {ec['twoSidedDays']}", "",
          "## 3. v3 entries (state and events usable at the entry step)", ""]
    L += _table(("time", "side", "entries"), [(*r["key"], r["n"]) for r in en["entries"]])
    L += [""]
    L += _table(("time", "side", "own side state", "other side state", "entries"),
                [(*r["key"], r["n"]) for r in en["states"]])
    L += [""]
    L += _table(("time", "side", "boundary", "event usable at entry", "entries"),
                [(*r["key"], r["n"]) for r in en["eventsUsableAtEntry"]])
    L += [""]
    L += _table(("time", "side", "latest own-side event", "its age", "entries"),
                [(*r["key"], r["n"]) for r in en["latestOwnSideEvent"]])
    L += ["", f"## 4. Position monitoring", "", rep["positionMonitoring"] + ".", "",
          "## 5-7. Matched controls, redundancy and eligibility", "", f"Tercile cutpoints (development only): "
          f"{rep['terciles']}", ""]
    rows = []
    for name, m in rep["matching"].items():
        red = m["redundancy"]
        rho = "; ".join(f"{p}: VWAP {_f(v['vwapDev'])}, mom {_f(v['mom30'])}, n {v['n']}" for p, v in red.items())
        rows.append((name, m["event"], m["funnel"], m["counts"], f"{m['eventDays']['development']} / "
                     f"{m['eventDays']['reference']}", m["controls"]["controlsPerEvent"],
                     m["controls"]["controlDayReuse"], rho, m["stopRule"]))
    L += _table(("H", "event", "first-event funnel", "matching counts", "event days dev / ref",
                 "controls per event", "control-day reuse", "Spearman rho", "stop rule"), rows)
    for name, m in rep["matching"].items():
        L += ["", f"{name} by period and side:", ""]
        L += _table(("period", "side", "events", "event days", "control obs", "control days"),
                    [(r["period"], r["side"], r["events"], r["eventDays"], r["controlObservations"],
                      r["distinctControlDays"]) for r in m["controls"]["byPeriodSide"]])
        L += ["", f"Control states at T: {m['controls']['controlStates']}"]
    L += ["", f"At the base-cell stops (states only, no M/L): {rep['atStops']}", "",
          f"Strike distance (Q5, outcome-free): {rep['strikeDistance']}", ""]
    return "\n".join(L) + "\n"


def render_score(rep):
    rec = rep.get("provenanceRecord") or {}
    lines = ["# M015 Phase 3 scoring", "", f"Commit `{rep['provenance']['commit']}`; coverage commit "
             f"`{rep.get('coverageCommit')}`.", ""]
    if rec:
        lines += [f"- Design: `{rec['design']['path']}` sha256 `{rec['design']['sha256']}`.",
                  f"- Scripts ({len(rec['scripts'])}):", *[f"  - `{x['path']}` sha256 `{x['sha256']}`"
                                                          for x in rec["scripts"]],
                  f"- Raw data: {rec['rawData']}; base run: {rec['baseRun']}; coverage: {rec['coverage']}; "
                  f"coverage input: {rec['coverageInput']}; environment: {rec['environment']}.", ""]
    lines += ["| Hypothesis | reading | theta dev / ref / combined | 95 % interval (combined) | p raw / Holm | "
              "event days dev / ref |", "|---|---|---|---|---|---|"]
    for name, r in rep["primaries"].items():
        per = r["periods"]
        ci = per["combined"]["ci"]
        lines.append(f"| {name} | {r['reading']}{' (' + r['note'] + ')' if r['note'] else ''} | "
                     f"{_f(per['development']['theta'])} / {_f(per['reference']['theta'])} / "
                     f"{_f(per['combined']['theta'])} | {'-' if ci is None else f'{ci[0]:.3f}..{ci[1]:.3f}'} | "
                     f"{_f(r['pRaw'], 4)} / {_f(r['pHolm'], 4)} | {per['development']['days']} / "
                     f"{per['reference']['days']} |")
    return "\n".join(lines) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("extract")
    a.add_argument("--base-run", required=True)
    a.add_argument("--out", required=True)
    a = sub.add_parser("coverage")
    a.add_argument("--raw-dir", required=True)
    a.add_argument("--extracted", required=True)
    a.add_argument("--prefix", required=True)
    a = sub.add_parser("score")
    a.add_argument("--raw-dir", required=True)
    a.add_argument("--coverage", required=True)
    a.add_argument("--base-run", required=True)
    a.add_argument("--prefix", required=True)
    args = ap.parse_args(argv)
    if args.cmd == "extract":
        run_extract(args.base_run, args.out)
    elif args.cmd == "coverage":
        run_coverage(args.raw_dir, args.extracted, args.prefix)
    else:
        run_score(args.raw_dir, args.coverage, args.base_run, args.prefix)


if __name__ == "__main__":
    main(sys.argv[1:])
