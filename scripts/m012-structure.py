"""M012: market structure and trend-based risk diagnosis (exploratory; opened data only).

Design: strategies/odte-spx-credit-spread/research/M012-market-structure-trend-risk.md (revision 2, approved
2026-12-04). Phase 2 implements everything below and tests it on synthetic data only.

  replay     swing points (k = 2), the retained swing sequence, the internal and output structure state,
             evolution events and reset rules (section 3), one record per 5-minute step, as of that step;
  vix / add  as-of values, swing anchors, legs and the confirmation state (section 4);
  Q0         coverage, outcome-free (section 5.1), with the independent second replay on every step;
  Q-A0       structure persistence at ten fixed steps, 60-minute horizon (section 5.2);
  Q-A1       entry quality at v3's entries (section 5.3);
  Q-B        exit risk at v3's stop times, descriptive (section 5.4);
  Q-VA       incremental value of VIX / ADD confirmation (section 5.5).

Inputs (Phase 3 and 4 only): the raw day files of 2026-04-01..11-24, read through guarded readers that refuse any
later date; a pre-extracted entry / stop file (subcommand `extract`) for Q0; the four A024 v3 runs (the base run's
trace gives the engine's facts emDay, spxChange30mEm, openingRangeEm, vixChange30mPct, addChange15m) for scoring.
Every output file is create-only and records the SHA-256 of every input and the script commit.
"""

import argparse
import hashlib
import importlib.util
import json
import math
import statistics
import subprocess
import sys
from collections import Counter
from pathlib import Path


def _load(name, filename):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(filename))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


m11 = _load("m011_v3_diagnosis", "m011-v3-diagnosis.py")
m11x = _load("m011_exploration", "m011-exploration.py")
d10 = m11.d10
d12 = d10.d12

REPO = Path(__file__).resolve().parent.parent
LAST_OPEN = m11.LAST_OPEN                      # 2026-11-24; nothing later is read
SPAN = m11.SPAN
PERIODS = m11.PERIODS
PERIOD_NAMES = ("development", "reference", "combined")
CELLS = m11.CELLS
RUNS = m11.RUNS                                # the four A024 v3 runs
BASE = "1-1"
D015 = m11.D015

BAR = 5
SESSION_OPEN = 9 * 60 + 30                     # the first bar label of a session
GRID = tuple(range(9 * 60 + 35, 15 * 60 + 45 + 1, BAR))   # every step 09:35..15:45
LAST_LABEL = 15 * 60 + 40                      # the last bar inside 15:45
EXIT_BY = 15 * 60 + 45
HIGHLIGHT = ("10:00", "10:30", "11:00", "11:30", "12:00")
K = 2
QA0_STEPS = tuple(range(10 * 60, 14 * 60 + 30 + 1, 30))    # 10:00..14:30, ten steps
HORIZON = 60
MAX_AGE = 10                                   # maxVixAgeMinutes / maxAddAgeMinutes of v3
TOLERANCE = 5                                  # DiagnosticFacts.TOLERANCE_MINUTES
HISTORY_END = 16 * 60
VIX_LIMITS = (5.0, 100.0, 0.5)                 # v3 vixMin, vixMax, maxVixStepChange
MIN_QA0_DAYS = 30
MIN_GROUP = 10
MIN_QVA_DAYS = 10
BREACH_DIFF = 0.15
BOOT_B, BOOT_BLOCK, BOOT_SEED = m11x.BOOT_B, m11x.BOOT_BLOCK, m11x.BOOT_SEED

TREND = ("UP", "DOWN")
RANGES = ("RANGE-EXPANSION", "RANGE-COMPRESSION", "RANGE-EQUAL")
OUTPUTS = TREND + RANGES + ("BROKEN", "UNKNOWN")
NO_BAR, FORMING_REASON = "no current bar", "insufficient swings"
EVENTS = ("FORMATION", "CONTINUATION", "WEAKENING", "RANGE ENTRY", "BREAK", "RECOVERY", "REVERSAL")
UNKNOWNS = ("UNKNOWN (insufficient swings)", "UNKNOWN (no current bar)", "UNKNOWN (day not available)",
            "UNKNOWN (no step record)")
ALIGNMENTS = ("WITH", "AGAINST") + RANGES + ("BROKEN-TOWARD", "BROKEN-AWAY") + UNKNOWNS
FACT_KEYS = ("spx", "vix", "add", "emDay", "spxChange30mEm", "openingRangeEm", "vixChange30mPct", "addChange15m")


def step_of(time_text):
    """The evaluation step of an entry or exit time; it must lie on the 5-minute grid (seconds 0)."""
    sec = d12._seconds(str(time_text))
    if sec is None or sec % (BAR * 60):
        raise ValueError(f"not a 5-minute step: {time_text!r}")
    return sec // 60


def hhmm(minute):
    return f"{minute // 60:02d}:{minute % 60:02d}"


def minute_of(text):
    return d10._minute(text)


def period_of(date):
    return m11.period_of(date)


def _sign(x):
    return (x > 0) - (x < 0)


def _num(v):
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) else None


def _mean(xs):
    xs = [x for x in xs if x is not None]
    return math.fsum(xs) / len(xs) if xs else None


# ---------------------------------------------------------------- guarded readers (no date after 2026-11-24)

READ_POINT_DATES = []
RAW_HASHES = {}                                # date -> SHA-256 of the raw file bytes read


def _guard(date):
    if date > LAST_OPEN:
        raise d10.ReadGuardError(f"{date} is after {LAST_OPEN}: its file must not be read")


def load_candles(raw_dir, date):
    """d010's guarded reader: (label, high, low, close) per bar the engine keeps, file order."""
    return d10.load_candles(raw_dir, date)


def load_content(raw_dir, date):
    _guard(date)
    READ_POINT_DATES.append(date)
    data = Path(raw_dir, f"{date}.json").read_bytes()
    RAW_HASHES[date] = hashlib.sha256(data).hexdigest()
    return json.loads(data.decode("utf-8"))


def raw_binding(dates):
    """Per-date raw-file SHA-256 of the dates loaded and one overall hash over them."""
    files = {d: RAW_HASHES[d] for d in sorted(dates) if d in RAW_HASHES}
    overall = hashlib.sha256("".join(f"{d}:{h}\n" for d, h in files.items()).encode()).hexdigest()
    return {"files": files, "overall": overall}


def day_dates(raw_dir):
    """The dates of SPAN that have a file; later files are listed by name only and never opened."""
    out = []
    for p in sorted(Path(raw_dir).iterdir()):
        name = p.name
        if len(name) == 15 and name.endswith(".json"):
            date = name[:10]
            if SPAN[0] <= date <= SPAN[1]:
                out.append(date)
    return out


def is_closed(content):
    return isinstance(content, dict) and content.get("session") == "closed"


# ---------------------------------------------------------------- bars

def index_bars(candles):
    """{label minute: (high, low, close)} from the first valid bar of each label; a label without one is missing."""
    out = {}
    for c in candles:
        m = minute_of(c[0])
        if m not in out and d10.valid_bar(c):
            out[m] = (c[1], c[2], c[3])
    return out


def swing_check(bars, step):
    """The swing confirmed at `step`: (check, swing). The candidate bar is labelled step - 15; its window is the five
    labels step - 25 .. step - 5. check is SWING, NONE, OUTSIDE (both a swing high and a swing low: not used), GAP (a
    window bar inside the session missing or invalid) or NOT YET (the window starts before the session)."""
    i = step - 3 * BAR
    labels = [i + BAR * j for j in range(-K, K + 1)]
    if labels[0] < SESSION_OPEN:
        return "NOT YET", None
    if any(m not in bars for m in labels):
        return "GAP", None
    h = [bars[m][0] for m in labels]
    lo = [bars[m][1] for m in labels]
    is_high = h[2] > h[0] and h[2] > h[1] and h[2] >= h[3] and h[2] >= h[4]
    is_low = lo[2] < lo[0] and lo[2] < lo[1] and lo[2] <= lo[3] and lo[2] <= lo[4]
    if is_high and is_low:
        return "OUTSIDE", None
    if is_high:
        return "SWING", {"type": "H", "price": h[2], "occurrence": i, "confirmation": step}
    if is_low:
        return "SWING", {"type": "L", "price": lo[2], "occurrence": i, "confirmation": step}
    return "NONE", None


# ---------------------------------------------------------------- the structure replay (section 3)

def _label(swing, previous):
    if previous is None:
        return None
    if swing["price"] == previous["price"]:
        return "EQ"
    if swing["type"] == "H":
        return "HH" if swing["price"] > previous["price"] else "LH"
    return "HL" if swing["price"] > previous["price"] else "LL"


def base_class(retained):
    highs = [s for s in retained if s["type"] == "H"]
    lows = [s for s in retained if s["type"] == "L"]
    if len(highs) < 2 or len(lows) < 2:
        return "FORMING"
    hi, lo = highs[-1]["label"], lows[-1]["label"]
    if "EQ" in (hi, lo):
        return "RANGE-EQUAL"
    return {("HH", "HL"): "UP", ("LH", "LL"): "DOWN", ("HH", "LL"): "RANGE-EXPANSION",
            ("LH", "HL"): "RANGE-COMPRESSION"}[(hi, lo)]


class Structure:
    """One day's internal record (section 3.4), updated only by step(), which returns that step's record."""

    def __init__(self, bars, first_step=GRID[0]):
        self.bars = bars
        self.retained = []
        self.internal = "FORMING"
        self.parent = "none"
        self.last_trend = None
        self.protecting = None
        self.brk = None
        self.last_break = None
        self.age = None
        self.state_entry = first_step
        self.paths = []

    # -- retained sequence (section 3.3)
    def _retain(self, swing):
        s = dict(swing)
        last = self.retained[-1] if self.retained else None
        if last is None or last["type"] != s["type"]:
            s["kind"] = "NEW"
            s["label"] = _label(s, next((r for r in reversed(self.retained) if r["type"] == s["type"]), None))
            self.retained.append(s)
        elif (s["price"] > last["price"]) if s["type"] == "H" else (s["price"] < last["price"]):
            s["kind"] = "REPLACEMENT"
            s["replaced"] = {"price": last["price"], "occurrence": last["occurrence"]}
            s["label"] = _label(s, next((r for r in reversed(self.retained[:-1]) if r["type"] == s["type"]), None))
            self.retained[-1] = s
        else:
            s["kind"], s["label"] = "DISCARDED", None
        return s

    def _resolved(self):
        bar = self.brk["bar"]
        return (any(s["type"] == "H" and s["occurrence"] > bar for s in self.retained)
                and any(s["type"] == "L" and s["occurrence"] > bar for s in self.retained))

    def _change(self, new, step, events):
        old = self.internal
        self.paths.append(old)
        self.internal, self.state_entry = new, step
        if old == "BROKEN":
            self.last_break, self.brk = self.brk, None
        if new in TREND:
            direction = "up" if new == "UP" else "down"
            if self.last_trend is None:
                events.append("FORMATION")
            else:
                events.append("RECOVERY" if direction == self.last_trend else "REVERSAL")
            self.last_trend, self.age, self.parent = direction, 0, direction
            return
        self.age = None
        if old in TREND and new == "RANGE-COMPRESSION":
            events.append("WEAKENING")
        elif (old in TREND and new in ("RANGE-EXPANSION", "RANGE-EQUAL")) or (old == "BROKEN" and new in RANGES):
            events.append("RANGE ENTRY")
        if new != "RANGE-COMPRESSION" or old == "BROKEN":
            self.parent = "none"          # ruling: a broken trend is not carried into a resolved range

    def _protect(self):
        if self.internal == "BROKEN" or self.parent == "none":
            self.protecting = None
            return
        want = "L" if self.parent == "up" else "H"
        self.protecting = next((s for s in reversed(self.retained) if s["type"] == want), None)

    def step(self, t):
        self.paths = []
        bar = self.bars.get(t - BAR)
        if bar is None:
            return self._record(t, (), "NO BAR", None)
        events = []
        if self.internal in ("UP", "DOWN", "RANGE-COMPRESSION") and self.parent != "none" and self.protecting:
            close, level = bar[2], self.protecting["price"]
            if (self.parent == "up" and close < level) or (self.parent == "down" and close > level):
                self.brk = {"step": t, "bar": t - BAR, "direction": "down" if self.parent == "up" else "up",
                            "parent": self.parent, "broken": dict(self.protecting)}
                self.paths.append(self.internal)
                self.internal, self.state_entry, self.age = "BROKEN", t, None
                events.append("BREAK")
        check, swing = swing_check(self.bars, t)
        handled = None
        if swing is not None:
            handled = self._retain(swing)
            if handled["kind"] != "DISCARDED":
                if self.internal == "BROKEN":
                    if self._resolved():
                        self._change(base_class(self.retained), t, events)
                else:
                    new = base_class(self.retained)
                    if new != self.internal:
                        self._change(new, t, events)
                    elif new in TREND and handled["kind"] == "NEW":
                        events.append("CONTINUATION")
                        self.age += 1
        self._protect()
        return self._record(t, tuple(events), check, handled)

    def _record(self, t, events, check, handled):
        bar_ok = check != "NO BAR"
        if not bar_ok:
            output, reason = "UNKNOWN", NO_BAR
        elif self.internal == "FORMING":
            output, reason = "UNKNOWN", FORMING_REASON
        else:
            output, reason = self.internal, None
        last = self.retained[-1] if self.retained else None
        require(last is None or last["confirmation"] <= t, "a swing used before its confirmation")
        brk = self.brk if self.internal == "BROKEN" else self.last_break
        return {"step": t, "output": output, "reason": reason, "internal": self.internal, "parent": self.parent,
                "breakDir": self.brk["direction"] if self.internal == "BROKEN" else None,
                "age": self.age if self.internal in TREND else None, "events": events,
                "changedFrom": tuple(self.paths),
                "stateEntry": self.state_entry, "durationMin": t - self.state_entry,
                "protecting": None if self.protecting is None else self.protecting["price"],
                "swingCheck": check, "swing": None if handled is None else dict(handled),
                "lastSwing": None if last is None else dict(last),
                "lastBreak": None if brk is None else {**brk, "broken": dict(brk["broken"])},
                "retained": len(self.retained)}


def replay(candles, steps=GRID):
    """The day's records, one per step, each as of its step."""
    s = Structure(index_bars(candles), steps[0] if steps else GRID[0])
    return [s.step(t) for t in steps]


CHECK_FIELDS = ("output", "reason", "internal", "parent", "breakDir", "age", "events", "swingCheck", "swing",
                "lastSwing", "protecting", "stateEntry", "lastBreak", "changedFrom")


def comparable(record):
    """A main-replay record in the second replay's formats."""
    s, last, brk = record["swing"], record["lastSwing"], record["lastBreak"]
    return {**{f: record[f] for f in CHECK_FIELDS},
            "events": tuple(record["events"]), "changedFrom": tuple(record["changedFrom"]),
            "swing": None if s is None else (s["type"], s["price"], s["occurrence"], s["kind"], s["label"]),
            "lastSwing": None if last is None else (last["type"], last["price"], last["occurrence"], last["label"]),
            "lastBreak": None if brk is None else (brk["step"], brk["bar"], brk["direction"])}


def compare_replays(main, second):
    """Mismatches between the main and the second replay, per step and field."""
    out = []
    if len(main) != len(second):
        return [("length", len(main), len(second))]
    for a, b in zip(main, second):
        ca = comparable(a)
        for f in CHECK_FIELDS:
            va, vb = ca[f], b.get(f)
            if isinstance(vb, list):
                vb = tuple(vb)
            if va != vb:
                out.append((hhmm(a["step"]), f, va, vb))
    return out


# ---------------------------------------------------------------- VIX / ADD (section 4)

def parse_points(content):
    """other_indexes_history as [(second of day, vix or None, add or None)], file order, times before 16:00;
    raises ValueError on an unparsable, duplicate or out-of-order time (a day data error in the engine). Seconds are
    kept, so a point at 10:00:40 is not visible at the 10:00 step (the engine's time <= T)."""
    md = content.get("market_data") if isinstance(content, dict) else None
    raw = md.get("other_indexes_history") if isinstance(md, dict) else None
    out, previous = [], None
    for i, p in enumerate(raw if isinstance(raw, list) else []):
        if not isinstance(p, dict):
            raise ValueError(f"other_indexes_history[{i}] is not an object")
        sec = d12._candle_time(p.get("time"))
        if sec is None:
            raise ValueError(f"other_indexes_history[{i}].time does not parse")
        if sec >= HISTORY_END * 60:
            continue
        if previous is not None and sec <= previous:
            raise ValueError(f"other_indexes_history: duplicate or out-of-order time at index {i}")
        previous = sec
        out.append((sec, d12._num(p, "vix"), d12._num(p, "add")))
    return out


def validate_vix(points, limits=VIX_LIMITS):
    """VixValidation.apply: [(second of day, vix, add, vixUsable)]."""
    lo, hi, step = limits
    out, reference, candidate = [], None, None

    def close(v, r):
        return abs(v / r - 1) <= step

    for t, v, a in points:
        if v is None:
            out.append((t, v, a, False))
            continue
        if v < lo or v > hi:
            check = "OUT_OF_RANGE"
        elif reference is None or close(v, reference):
            check = "ACCEPTED"
        elif candidate is not None and close(v, candidate):
            check = "NEW_LEVEL"
        else:
            check = "JUMP"
        usable = check in ("ACCEPTED", "NEW_LEVEL")
        if usable:
            reference, candidate = v, None
        elif check == "JUMP":
            candidate = v
        out.append((t, v, a, usable))
    return out


def _usable(p, kind):
    return p[3] and p[1] is not None and p[1] > 0 if kind == "vix" else p[2] is not None


def _value(p, kind):
    return p[1] if kind == "vix" else p[2]


def asof(points, t, kind):
    """The latest usable value with time at or before the step t (minutes), or None when missing or STALE: its
    age in whole minutes (Duration.toMinutes, truncated) above MAX_AGE, as MarketView."""
    cutoff, found = t * 60, None
    for p in points:
        if p[0] > cutoff:
            break
        if _usable(p, kind):
            found = p
    if found is None or (cutoff - found[0]) // 60 > MAX_AGE:
        return None
    return _value(found, kind)


def anchor_value(points, anchor, kind):
    """The last usable value with time in [anchor - 5, anchor] (the engine's reference rule)."""
    found = None
    for p in points:
        if (anchor - TOLERANCE) * 60 <= p[0] <= anchor * 60 and _usable(p, kind):
            found = p
    return None if found is None else _value(found, kind)


def leg(points, start, t, kind, start_value):
    """Net change and path efficiency from start_value (at `start`) to the as-of value at t, on the 5-minute grid.
    VIX net in percent of the start value, ADD in points. Efficiency None if any grid value is UNKNOWN or 0 / 0."""
    if start_value is None or t < start:
        return {"net": None, "eff": None}
    values = [start_value] + [asof(points, m, kind) for m in range(start + BAR, t + 1, BAR)]
    end = values[-1]
    if end is None:
        return {"net": None, "eff": None}
    net = (end - start_value) / start_value * 100 if kind == "vix" else end - start_value
    eff = None
    if all(v is not None for v in values):
        path = math.fsum(abs(b - a) for a, b in zip(values, values[1:]))
        eff = abs(end - start_value) / path if path > 0 else None
    return {"net": net, "eff": eff}


def swing_anchor(swing):
    return swing["occurrence"] + BAR


class LookAheadError(Exception):
    """A value was used before it was known."""


def require(condition, what):
    if not condition:
        raise LookAheadError(what)


def current_leg(points, record, kind):
    last = record["lastSwing"]
    if last is None:
        return {"net": None, "eff": None}
    require(last["confirmation"] <= record["step"], "swing anchor used before its confirmation")
    a = swing_anchor(last)
    return leg(points, a, record["step"], kind, anchor_value(points, a, kind))


def since_leg(points, start, t, kind):
    return leg(points, start, t, kind, asof(points, start, kind))


def confirmation(direction, vix_net, add_net):
    """CONFIRMED (both strictly in the direction), NONE (both strictly against), CONFLICT (any other known case,
    a change of exactly 0 included), UNKNOWN."""
    if direction not in ("up", "down") or vix_net is None or add_net is None:
        return "UNKNOWN"
    s = 1 if direction == "up" else -1
    vix_for, vix_against = s * vix_net < 0, s * vix_net > 0
    add_for, add_against = s * add_net > 0, s * add_net < 0
    if vix_for and add_for:
        return "CONFIRMED"
    if vix_against and add_against:
        return "NONE"
    return "CONFLICT"


def completed_legs(points, swings):
    """Net change and efficiency between consecutive retained swings' anchors."""
    out = []
    for a, b in zip(swings, swings[1:]):
        row = {"from": hhmm(a["occurrence"]), "to": hhmm(b["occurrence"])}
        for kind in ("vix", "add"):
            row[kind] = leg(points, swing_anchor(a), swing_anchor(b), kind,
                            anchor_value(points, swing_anchor(a), kind))
        out.append(row)
    return out


# ---------------------------------------------------------------- engine facts from the trace

def trace_facts(run):
    """{(date, minute): {fact: value or None}} from the run's trace (the engine's own facts at each step)."""
    out = {}
    for r in (run.get("details") or {}).get("trace") or []:
        sec = d12._seconds(str(r.get("time", "")))
        if sec is None or not isinstance(r.get("date"), str):
            continue
        f = r.get("facts") or {}
        out[(r["date"], sec // 60)] = {k: _num(f.get(k)) for k in FACT_KEYS}
    return out


# ---------------------------------------------------------------- statistics

def block_ci(values):
    """Basic 95 % interval of the mean, M007's 5-day circular block bootstrap over the values in calendar order."""
    return m11x.block_bootstrap_ci(values) if values else None


def fisher(a, b, c, d):
    """Two-sided Fisher exact p for [[a, b], [c, d]] (descriptive)."""
    n1, n2, k, n = a + b, c + d, a + c, a + b + c + d
    if n == 0:
        return None

    def p(x):
        return math.comb(n1, x) * math.comb(n2, k - x) / math.comb(n, k)

    observed = p(a)
    lo, hi = max(0, k - n2), min(k, n1)
    return min(1.0, math.fsum(p(x) for x in range(lo, hi + 1) if p(x) <= observed * (1 + 1e-9)))


def by_period(day_values):
    """{period: [(date, value)] in calendar order} from {date: value}; combined holds both periods."""
    out = {p: [] for p in PERIOD_NAMES}
    for date in sorted(day_values):
        v = day_values[date]
        if v is None or period_of(date) is None:
            continue
        out[period_of(date)].append((date, v))
        out["combined"].append((date, v))
    return out


def summarise(day_values):
    """Per period: eligible days, mean daily value and the basic 95 % interval."""
    out = {}
    for p, rows in by_period(day_values).items():
        vals = [v for _, v in rows]
        out[p] = {"days": len(vals), "mean": _mean(vals), "ci": block_ci(vals)}
    return out


def excludes_zero(ci, sign):
    """The interval lies wholly on the side of `sign` (+1 above 0, -1 below 0)."""
    return ci is not None and ((sign > 0 and ci[0] > 0) or (sign < 0 and ci[1] < 0))


def signal(summary, min_days):
    """SIGNAL / WEAK / NONE / INSUFFICIENT EVIDENCE from same sign in both periods, combined interval excluding 0
    and at least min_days eligible days per period."""
    dev, ref, comb = summary["development"], summary["reference"], summary["combined"]
    if dev["days"] < min_days or ref["days"] < min_days:
        return "INSUFFICIENT EVIDENCE"
    sd, sr = _sign(dev["mean"]), _sign(ref["mean"])
    if sd == 0 or sd != sr:
        return "NONE"
    if excludes_zero(comb["ci"], sd):
        return "SIGNAL"
    return "WEAK"


def momentum_reading(diff_summary, structure_summary):
    """Reading of a paired difference (structure minus 30-minute momentum); never a SIGNAL. Only a difference in the
    direction of the structure's own combined effect reads as stronger than momentum; the other sign reads as
    weaker than (different from) momentum."""
    dev, ref, comb = diff_summary["development"], diff_summary["reference"], diff_summary["combined"]
    sd, sr = _sign(dev["mean"] or 0), _sign(ref["mean"] or 0)
    if sd == 0 or sd != sr or not excludes_zero(comb["ci"], sd):
        return "NOT DISTINGUISHABLE FROM 30-MINUTE MOMENTUM"
    own = _sign(structure_summary["combined"]["mean"] or 0)
    if own != 0 and sd == own:
        return "STRONGER THAN 30-MINUTE MOMENTUM (in the structure's own direction)"
    return "WEAKER THAN OR DIFFERENT FROM 30-MINUTE MOMENTUM"


# ---------------------------------------------------------------- Q-A0 rows (section 5.2)

def _direction(record):
    if record["output"] == "UP":
        return 1
    if record["output"] == "DOWN":
        return -1
    if record["output"] == "BROKEN":
        return 1 if record["breakDir"] == "up" else -1
    return None


def path_measures(bars, t, p, em60, d):
    """C, X_trend, X_counter, A for direction d (+1 / -1); the horizon bars are labelled t .. t + 55."""
    labels = range(t, t + HORIZON, BAR)
    hi = max(bars[m][0] for m in labels)
    lo = min(bars[m][1] for m in labels)
    x_up, x_down = max(0.0, hi - p) / em60, max(0.0, p - lo) / em60
    c = d * (bars[t + HORIZON - BAR][2] - p) / em60
    x_trend, x_counter = (x_up, x_down) if d > 0 else (x_down, x_up)
    return {"C": c, "Xtrend": x_trend, "Xcounter": x_counter, "A": x_trend - x_counter}


def qa0_row(date, record, bars, facts, points):
    t = record["step"]
    row = {"date": date, "step": t, "output": record["output"], "reason": record["reason"],
           "breakDir": record["breakDir"], "excluded": None}
    em = None if facts is None else facts.get("emDay")
    p = bars.get(t - BAR)
    if em is None or em <= 0:
        row["excluded"] = "no emDay"
    elif p is None:
        row["excluded"] = "no P_T"
    elif any(m not in bars for m in range(t, t + HORIZON, BAR)):
        row["excluded"] = "outcome bar missing or invalid"
    if row["excluded"]:
        return row
    em60, p = em * math.sqrt(HORIZON / 390), p[2]
    labels = range(t, t + HORIZON, BAR)
    require(min(labels) >= t, "an outcome bar before the step")
    hi, lo = max(bars[m][0] for m in labels), min(bars[m][1] for m in labels)
    row["magnitude"] = max(max(0.0, hi - p), max(0.0, p - lo)) / em60
    d = _direction(record)
    if d is not None:
        row.update(path_measures(bars, t, p, em60, d))
    mom = facts.get("spxChange30mEm")
    d_mom = _sign(mom) if mom is not None else 0
    row["dMom"] = d_mom or None
    row["noMomentum"] = not d_mom
    if d_mom:
        m = path_measures(bars, t, p, em60, d_mom)
        row["Cmom"], row["Amom"] = m["C"], m["A"]
    row["openingRangeEm"] = facts.get("openingRangeEm")
    if record["output"] in TREND:
        direction = "up" if d > 0 else "down"
        vix, add = current_leg(points, record, "vix"), current_leg(points, record, "add")
        row["conf"] = confirmation(direction, vix["net"], add["net"])
        row["vixLegNet"], row["addLegNet"] = vix["net"], add["net"]
        row["vixSinceChange"] = since_leg(points, record["stateEntry"], t, "vix")["net"]
        row["addSinceChange"] = since_leg(points, record["stateEntry"], t, "add")["net"]
        row["confFixed"] = confirmation(direction, facts.get("vixChange30mPct"), facts.get("addChange15m"))
        row["vixLevel"], row["addLevel"] = facts.get("vix"), facts.get("add")
    return row


def day_values(rows, key, outputs=TREND):
    """{date: mean of key over the day's eligible rows whose output is in outputs}."""
    acc = {}
    for r in rows:
        if r["excluded"] is None and r["output"] in outputs and r.get(key) is not None:
            acc.setdefault(r["date"], []).append(r[key])
    return {d: _mean(v) for d, v in acc.items()}


def paired_day_values(rows, a, b, outputs=TREND):
    acc = {}
    for r in rows:
        if r["excluded"] is None and r["output"] in outputs and r.get(a) is not None and r.get(b) is not None:
            acc.setdefault(r["date"], []).append(r[a] - r[b])
    return {d: _mean(v) for d, v in acc.items()}


def qa0(rows):
    out = {"tests": {}, "readings": {}, "byDirection": {}, "broken": {}, "magnitude": {}, "perStep": {},
           "exclusions": {p: dict(Counter(r["excluded"] for r in v if r["excluded"])) for p, v in _split(rows).items()},
           "noMomentum": {p: sum(1 for r in v if r["excluded"] is None and r["output"] in TREND and r.get("noMomentum"))
                          for p, v in _split(rows).items()}}
    for key, name in (("C", "Q-A0-C"), ("A", "Q-A0-A")):
        s = summarise(day_values(rows, key))
        out["tests"][name] = {"summary": s, "answer": signal(s, MIN_QA0_DAYS)}
        diff = summarise(paired_day_values(rows, key, key + "mom"))
        out["readings"][f"{key} - {key}_mom"] = {"summary": diff, "reading": momentum_reading(diff, s)}
        up, down = summarise(day_values(rows, key, ("UP",))), summarise(day_values(rows, key, ("DOWN",)))
        one_side = any(_sign(up[p]["mean"] or 0) * _sign(down[p]["mean"] or 0) < 0 for p in ("development",
                                                                                             "reference"))
        out["byDirection"][key] = {"UP": up, "DOWN": down,
                                   "reading": "DRIVEN BY ONE SIDE" if one_side else "NOT ONE-SIDED"}
        out["broken"][key] = summarise(day_values(rows, key, ("BROKEN",)))
    for state in OUTPUTS:
        sub = [r for r in rows if r["excluded"] is None and r["output"] == state]
        out["magnitude"][state] = {p: {"steps": len(v), "mean": _mean([r["magnitude"] for r in v])}
                                   for p, v in _split(sub).items()}
    for t in QA0_STEPS:
        sub = [r for r in rows if r["step"] == t]
        per = {}
        for p, v in _split(sub).items():
            ok = [r for r in v if r["excluded"] is None]
            trend = [r for r in ok if r["output"] in TREND]
            per[p] = {"steps": len(v), "eligible": len(ok), "states": dict(Counter(r["output"] for r in v)),
                      "C": _mean([r.get("C") for r in trend]), "A": _mean([r.get("A") for r in trend]),
                      "C-Cmom": _mean([r["C"] - r["Cmom"] for r in trend if r.get("Cmom") is not None]),
                      "A-Amom": _mean([r["A"] - r["Amom"] for r in trend if r.get("Amom") is not None])}
        out["perStep"][hhmm(t)] = per
    return out


def _split(rows):
    out = {p: [] for p in PERIOD_NAMES}
    for r in rows:
        p = period_of(r["date"])
        if p:
            out[p].append(r)
            out["combined"].append(r)
    return out


# ---------------------------------------------------------------- Q-VA (section 5.5)

def qva(rows, conf_key="conf"):
    """Stratified day statistic: per day and stratum (state x openingRangeEm at or below / above the period median)
    with both CONFIRMED and NOT CONFIRMED steps, the difference of their means; the day value is the equal-weight
    mean over its strata. Counts are distinct days."""
    trend = [r for r in rows if r["excluded"] is None and r["output"] in TREND]
    excluded = Counter()
    medians = {}
    for p in ("development", "reference"):
        vals = [r["openingRangeEm"] for r in trend if period_of(r["date"]) == p and r.get("openingRangeEm") is not None]
        medians[p] = statistics.median(vals) if vals else None
    out = {"medians": medians, "tests": {}}
    for key in ("C", "A"):
        cells = {}
        for r in trend:
            p = period_of(r["date"])
            if r.get("openingRangeEm") is None or medians.get(p) is None:
                excluded["no openingRangeEm"] += key == "C"
                continue
            if r[conf_key] == "UNKNOWN":
                excluded["confirmation UNKNOWN"] += key == "C"
                continue
            stratum = (r["output"], "low" if r["openingRangeEm"] <= medians[p] else "high")
            group = "CONFIRMED" if r[conf_key] == "CONFIRMED" else "NOT CONFIRMED"
            cells.setdefault((r["date"], stratum), {"CONFIRMED": [], "NOT CONFIRMED": []})[group].append(r[key])
        per_day = {}
        for (date, _), g in cells.items():
            if g["CONFIRMED"] and g["NOT CONFIRMED"]:
                per_day.setdefault(date, []).append(_mean(g["CONFIRMED"]) - _mean(g["NOT CONFIRMED"]))
        s = summarise({d: _mean(v) for d, v in per_day.items()})
        out["tests"][f"Q-VA-{key}"] = {"summary": s, "answer": signal(s, MIN_QVA_DAYS)}
    out["excluded"] = dict(excluded)
    levels = {}
    for g in ("CONFIRMED", "NOT CONFIRMED", "UNKNOWN"):
        sub = [r for r in trend if (r[conf_key] == g if g != "NOT CONFIRMED" else r[conf_key] in ("NONE", "CONFLICT"))]
        levels[g] = {"steps": len(sub), "vix": _mean([r.get("vixLevel") for r in sub]),
                     "add": _mean([r.get("addLevel") for r in sub])}
    out["levels"] = levels
    return out


# ---------------------------------------------------------------- alignment, Q-A1 (section 5.3)

def alignment(record, side):
    o = record["output"]
    if o == "UNKNOWN":
        return f"UNKNOWN ({record['reason']})"
    if o in RANGES:
        return o
    toward = "up" if side == "CALL" else "down"
    if o == "BROKEN":
        return "BROKEN-TOWARD" if record["breakDir"] == toward else "BROKEN-AWAY"
    trend = "up" if o == "UP" else "down"
    return "AGAINST" if trend == toward else "WITH"


def _toward(side, high, low, spx):
    return max(0.0, high - spx) if side == "CALL" else max(0.0, spx - low)


def breach(bars, side, short, first, last=LAST_LABEL):
    """TRUE if any present, valid bar labelled first..last reaches the short strike; FALSE only if every bar is
    present and none does; otherwise UNRESOLVED (None)."""
    labels = range(first, last + 1, BAR)
    if any(m in bars and (bars[m][0] >= short if side == "CALL" else bars[m][1] <= short) for m in labels):
        return True
    return False if all(m in bars for m in labels) else None


def entry_outcomes(t, bars, candles, facts):
    """Price-path outcomes of one v3 entry (t is a trade dict)."""
    step = step_of(t["entryTime"])
    side, short, spx = t["side"], t["shortStrike"], t.get("spxAtEntry")
    em = None if facts is None else facts.get("emDay")
    em_ok = em is not None and em > 0
    out = {"step": step, "breach": breach(bars, side, short, step)}
    labels = list(range(step, LAST_LABEL + 1, BAR))
    initial = None if spx is None else (short - spx if side == "CALL" else spx - short)
    out["initialEm"] = initial / em if em_ok and initial is not None else None
    if spx is not None and em_ok and all(m in bars for m in labels):
        mae = max(_toward(side, bars[m][0], bars[m][1], spx) for m in labels)
        out["maeEm"] = mae / em
        out["cushionUsed"] = mae / initial if initial and initial > 0 else None
    else:
        out["maeEm"] = out["cushionUsed"] = None
    ref = step + HORIZON - BAR
    if step + HORIZON <= EXIT_BY and ref in bars and em_ok:
        close = bars[ref][2]
        out["d60EmDay"] = (short - close if side == "CALL" else close - short) / em
    else:
        out["d60EmDay"] = None
    engine = None
    if spx is not None and t.get("vixAtEntry") is not None:
        engine = d12.measures(candles, t["entryTime"], side, short, spx, t["vixAtEntry"])["d60"]
    out["d60Engine"] = engine
    field = t.get("distanceAt60mEm")
    out["d60Parity"] = (engine is None and field is None) or (
        engine is not None and field is not None and abs(engine - field) <= 1e-9)
    out["minutesLeft"] = EXIT_BY - step
    out["vix"] = t.get("vixAtEntry")
    out["openingRangeEm"] = None if facts is None else facts.get("openingRangeEm")
    return out


def qa1_answer(rates):
    """rates: {period: {group: (breaches, resolved)}} for AGAINST and WITH."""
    for p in ("development", "reference"):
        for g in ("AGAINST", "WITH"):
            if rates[p][g][1] < MIN_GROUP:
                return "INSUFFICIENT EVIDENCE"

    def rate(p, g):
        b, n = rates[p][g]
        return b / n

    if not all(rate(p, "AGAINST") > rate(p, "WITH") for p in ("development", "reference")):
        return "NONE"
    return "SIGNAL" if rate("combined", "AGAINST") - rate("combined", "WITH") >= BREACH_DIFF else "WEAK"


def qa1(entries):
    """entries: [{date, side, group, age, outcome fields, pnl: {cell: netPnl}}]."""
    groups = {}
    for e in entries:
        groups.setdefault(e["group"], []).append(e)
    rates = {p: {} for p in PERIOD_NAMES}
    table = {}
    for g in ALIGNMENTS:
        rows = groups.get(g, [])
        per = {}
        for p, v in _split(rows).items():
            res = [e for e in v if e["breach"] is not None]
            b = sum(1 for e in res if e["breach"])
            rates[p][g] = (b, len(res))
            per[p] = {"entries": len(v), "resolved": len(res), "unresolved": len(v) - len(res), "breaches": b,
                      "rate": b / len(res) if res else None,
                      "maeEm": _mean([e["maeEm"] for e in v]), "d60EmDay": _mean([e["d60EmDay"] for e in v]),
                      "d60Missing": sum(1 for e in v if e["d60EmDay"] is None),
                      "cushionUsed": _mean([e["cushionUsed"] for e in v]),
                      "initialEm": _mean([e["initialEm"] for e in v]),
                      "minutesLeft": _mean([e["minutesLeft"] for e in v]),
                      "step": _mean([e["step"] for e in v]), "vix": _mean([e["vix"] for e in v]),
                      "openingRangeEm": _mean([e["openingRangeEm"] for e in v]),
                      "sides": dict(Counter(e["side"] for e in v)),
                      "pnl": {c: math.fsum(e["pnl"][c] for e in v if e["pnl"].get(c) is not None) for c in CELLS}}
        table[g] = per
    ages = {g: {p: dict(Counter(e["age"] for e in v)) for p, v in _split(groups.get(g, [])).items()}
            for g in ("WITH", "AGAINST")}
    answer = qa1_answer(rates)
    comb = rates["combined"]
    p = fisher(comb["AGAINST"][0], comb["AGAINST"][1] - comb["AGAINST"][0], comb["WITH"][0],
               comb["WITH"][1] - comb["WITH"][0])
    splits = {}
    for p_name in ("development", "reference"):
        v = [e for e in entries if period_of(e["date"]) == p_name]
        for cov in ("vix", "openingRangeEm"):
            vals = [e[cov] for e in v if e[cov] is not None]
            med = statistics.median(vals) if vals else None
            splits.setdefault(cov, {})[p_name] = {
                "median": med,
                "high": dict(Counter(e["group"] for e in v if med is not None and e[cov] is not None
                                     and e[cov] > med)),
                "low": dict(Counter(e["group"] for e in v if med is not None and e[cov] is not None
                                    and e[cov] <= med))}
    return {"groups": table, "ages": ages, "answer": answer, "fisherCombined": p, "covariateSplits": splits}


# ---------------------------------------------------------------- Q-B (section 5.4)

def persistence(bars, side, entry_step, stop_step):
    """Consecutive completed bars (labelled entry .. stop - 5) closing toward the strike, counted back from the
    latest; the SPX path efficiency from the entry close to the stop close; None where a bar is missing."""
    labels = list(range(entry_step - BAR, stop_step, BAR))
    s = 1 if side == "CALL" else -1
    run = 0
    for a, b in zip(reversed(labels[:-1]), reversed(labels[1:])):
        if a not in bars or b not in bars or s * (bars[b][2] - bars[a][2]) <= 0:
            break
        run += 1
    eff = None
    if all(m in bars for m in labels) and len(labels) > 1:
        closes = [bars[m][2] for m in labels]
        path = math.fsum(abs(y - x) for x, y in zip(closes, closes[1:]))
        eff = abs(closes[-1] - closes[0]) / path if path > 0 else None
    return {"towardRun": run, "pathEff": eff}


def qb_stop(t, records, bars, candles, facts_entry, points):
    """Known-at-the-stop information of one v3 stop and (afterwards) its A025 class."""
    by_step = {r["step"]: r for r in records}
    entry, stop = step_of(t["entryTime"]), step_of(t["exitTime"])
    side = t["side"]
    rs, re_ = by_step.get(stop), by_step.get(entry)
    hold = [r for r in records if entry < r["step"] <= stop]
    swings = [r["swing"] for r in hold if r["swing"] and r["swing"]["kind"] != "DISCARDED"]
    counter = "LH" if side == "CALL" else "HL"
    em = None if facts_entry is None else facts_entry.get("emDay")
    p0, p1 = bars.get(entry - BAR), bars.get(stop - BAR)
    moved = None
    if p0 and p1 and em and em > 0:
        moved = (p1[2] - p0[2]) * (1 if side == "CALL" else -1) / em
    lb = rs["lastBreak"] if rs else None
    toward = "up" if side == "CALL" else "down"
    state_dir = None
    if rs and rs["output"] in TREND:
        state_dir = "up" if rs["output"] == "UP" else "down"
    elif rs and rs["output"] == "BROKEN":
        state_dir = rs["breakDir"]
    require(all(r["step"] <= stop for r in hold), "a record after the stop")
    vix_leg = current_leg(points, rs, "vix") if rs else {"net": None, "eff": None}
    add_leg = current_leg(points, rs, "add") if rs else {"net": None, "eff": None}
    events = [(hhmm(r["step"]), e) for r in hold for e in r["events"]]
    changes, prev = [], re_
    for r in hold:
        if prev is not None and r["internal"] != prev["internal"]:
            changes.append((hhmm(r["step"]), prev["internal"], r["internal"]))
        prev = r
    seq = []
    for s in swings:
        if s["kind"] == "REPLACEMENT" and seq and seq[-1]["type"] == s["type"]:
            seq[-1] = s
        else:
            seq.append(s)
    since = rs["stateEntry"] if rs else None
    align_stop = alignment(rs, side) if rs else "UNKNOWN (no step record)"
    flags = {
        "AGAINST at stop": align_stop == "AGAINST",
        "WITH at stop while price moved toward the strike": align_stop == "WITH" and moved is not None and moved > 0,
        "BROKEN-TOWARD at stop": align_stop == "BROKEN-TOWARD",
        "counter-swing formed since entry (may indicate a pause)": any(s["label"] == counter for s in swings),
        "RECOVERY or REVERSAL during the hold": any(e in ("RECOVERY", "REVERSAL") for _, e in events),
        "RANGE at stop": align_stop in RANGES,
        "UNKNOWN at stop": align_stop.startswith("UNKNOWN"),
    }
    out = {"date": t["date"], "side": side, "entry": hhmm(entry), "stop": hhmm(stop),
           "alignEntry": alignment(re_, side) if re_ else "UNKNOWN (no step record)", "alignStop": align_stop,
           "outputEntry": re_["output"] if re_ else None, "outputStop": rs["output"] if rs else None,
           "events": events, "stateChanges": changes,
           "lastBreak": None if lb is None else {"step": hhmm(lb["step"]), "direction": lb["direction"],
                                                 "towardStrike": lb["direction"] == toward,
                                                 "minutesBeforeStop": stop - lb["step"]},
           "swingsSinceEntry": [(hhmm(s["occurrence"]), s["type"], s["label"], s["kind"]) for s in swings],
           "movedTowardEm": moved, **persistence(bars, side, entry, stop),
           "vixLeg": vix_leg, "addLeg": add_leg,
           "vixSinceEntry": since_leg(points, entry, stop, "vix"), "addSinceEntry": since_leg(points, entry, stop, "add"),
           "vixSinceStateChange": since_leg(points, since, stop, "vix") if since is not None else None,
           "addSinceStateChange": since_leg(points, since, stop, "add") if since is not None else None,
           "completedLegsSinceEntry": completed_legs(points, seq),
           "confirmation": confirmation(state_dir, vix_leg["net"], add_leg["net"]), "flags": flags}
    return out


def qb_summary(stops):
    """L share by flag (L against M only), with a descriptive Fisher p; every class counted."""
    out = {"classes": dict(Counter(s["cls"] for s in stops)), "flags": {}}
    for flag in (stops[0]["flags"] if stops else {}):
        a = sum(1 for s in stops if s["flags"][flag] and s["cls"] == "L")
        b = sum(1 for s in stops if s["flags"][flag] and s["cls"] == "M")
        c = sum(1 for s in stops if not s["flags"][flag] and s["cls"] == "L")
        d = sum(1 for s in stops if not s["flags"][flag] and s["cls"] == "M")
        out["flags"][flag] = {"with": {"L": a, "M": b}, "without": {"L": c, "M": d}, "fisherP": fisher(a, b, c, d)}
    return out


# ---------------------------------------------------------------- extraction and Q0 (section 5.1)

def extract(run):
    """The Q0 input: base-cell entries (date, entry time, side) and stops (date, entry time, side, stop time).
    Nothing else is copied; exit reasons are read only to identify stops."""
    trades = (run.get("details") or {}).get("trades") or []
    entries = [{"date": t["date"], "entryTime": t["entryTime"], "side": t["side"]} for t in trades]
    stops = [{"date": t["date"], "entryTime": t["entryTime"], "side": t["side"], "stopTime": t["exitTime"]}
             for t in trades if t.get("exitReason") == m11.STOP]
    return {"entries": entries, "stops": stops}


EXTRACT_KEYS = ({"date", "entryTime", "side"}, {"date", "entryTime", "side", "stopTime"})


def extracted_problems(ex):
    out = []
    if set(ex) - {"entries", "stops", "source"}:
        out.append(f"unexpected keys {sorted(set(ex) - {'entries', 'stops', 'source'})}")
    for key, allowed in zip(("entries", "stops"), EXTRACT_KEYS):
        for row in ex.get(key) or []:
            if set(row) != allowed:
                out.append(f"{key}: fields {sorted(row)}")
                break
    return out


def gap_lengths(bars):
    """(leading, inner): the number of bars missing from 09:30 before the first valid bar, and the lengths (in
    bars) of missing runs between the first and the last valid bar inside 09:30..15:40."""
    labels = [m for m in range(SESSION_OPEN, LAST_LABEL + 1, BAR)]
    present = [m for m in labels if m in bars]
    if not present:
        return len(labels), []
    leading = (present[0] - SESSION_OPEN) // BAR
    out, run = [], 0
    for m in range(present[0], present[-1] + 1, BAR):
        if m in bars:
            if run:
                out.append(run)
            run = 0
        else:
            run += 1
    return leading, out


def q0(days, extracted):
    """days: {date: {"status": "ok" | reason, "records": [...], "points": [...] or None, "bars": {...}}}."""
    rep = {"days": {p: Counter() for p in PERIOD_NAMES}, "perStep": {}, "firstKnown": {}, "firstTrend": {},
           "atEntries": {}, "atStops": {}, "statesAtEntries": {}, "statesAtStops": {}, "swingChecks": {}, "anchors": {}, "gaps": {}, "events": {},
           "unknownReasons": {}}
    for date, d in days.items():
        for p in (period_of(date), "combined"):
            rep["days"][p][d["status"]] += 1
    ok = {date: d for date, d in days.items() if d["status"] == "ok"}
    for p in PERIOD_NAMES:
        sel = {date: d for date, d in ok.items() if p == "combined" or period_of(date) == p}
        per = {}
        for t in GRID:
            c = Counter()
            for d in sel.values():
                r = d["byStep"][t]
                c[r["output"] if r["output"] != "UNKNOWN" else f"UNKNOWN ({r['reason']})"] += 1
            per[hhmm(t)] = dict(c)
        rep["perStep"][p] = per
        first, first_trend = Counter(), Counter()
        reasons, checks, events, anchors, gaps = Counter(), Counter(), Counter(), Counter(), Counter()
        for d in sel.values():
            known = next((r["step"] for r in d["records"] if r["output"] != "UNKNOWN"), None)
            trend = next((r["step"] for r in d["records"] if r["output"] in TREND), None)
            first[hhmm(known) if known else "never"] += 1
            first_trend[hhmm(trend) if trend else "never"] += 1
            for r in d["records"]:
                if r["output"] == "UNKNOWN":
                    reasons[r["reason"]] += 1
                check = r["swingCheck"]
                if check == "GAP" and r["step"] - 5 * BAR < min(d["bars"]):
                    check = "GAP (window reaches before the day's first bar)"
                checks[check] += 1
                for e in r["events"]:
                    events[e] += 1
                if r["lastSwing"] is not None:
                    a = swing_anchor(r["lastSwing"])
                    for kind in ("vix", "add"):
                        pts = d["points"]
                        if pts is None:
                            anchors[f"{kind}: no usable history"] += 1
                            continue
                        anchors[f"{kind} anchor {'present' if anchor_value(pts, a, kind) is not None else 'missing'}"] += 1
                        anchors[f"{kind} at step {'present' if asof(pts, r['step'], kind) is not None else 'missing or stale'}"] += 1
            leading, inner = gap_lengths(d["bars"])
            gaps[f"leading missing bars: {leading}"] += 1
            for g in inner:
                gaps[f"inner gap of {g} bars"] += 1
        rep["firstKnown"][p] = dict(first)
        rep["firstTrend"][p] = dict(first_trend)
        rep["unknownReasons"][p] = dict(reasons)
        rep["swingChecks"][p] = dict(checks)
        rep["events"][p] = dict(events)
        rep["anchors"][p] = dict(anchors)
        rep["gaps"][p] = dict(gaps)
        for key, rows, time_key in (("atEntries", extracted["entries"], "entryTime"),
                                    ("atStops", extracted["stops"], "stopTime")):
            c, states = Counter(), Counter()
            for row in rows:
                if p != "combined" and period_of(row["date"]) != p:
                    continue
                d = ok.get(row["date"])
                if d is None:
                    c["day not available"] += 1
                    continue
                r = d["byStep"].get(step_of(row[time_key]))
                c["step not on grid" if r is None else alignment(r, row["side"])] += 1
                states["step not on grid" if r is None else
                       (r["output"] if r["output"] != "UNKNOWN" else f"UNKNOWN ({r['reason']})")] += 1
            rep[key][p] = dict(c)
            rep["statesAt" + key[2:]][p] = dict(states)
    return rep


# ---------------------------------------------------------------- day loading (Phase 3 and 4)

def load_day(raw_dir, date, second=None):
    """{"status", "records", "byStep", "bars", "points", "candles", "mismatches"} for one date (guarded readers)."""
    try:
        content = load_content(raw_dir, date)
    except (OSError, ValueError) as e:
        return {"status": f"unreadable ({type(e).__name__})"}
    if is_closed(content):
        return {"status": "closed"}
    try:
        candles = load_candles(raw_dir, date)
    except (OSError, ValueError) as e:
        return {"status": f"unreadable ({type(e).__name__})"}
    bars = index_bars(candles)
    if not bars:
        return {"status": "no valid bars"}
    try:
        points = validate_vix(parse_points(content))
    except ValueError:
        points = None
    records = replay(candles)
    mismatches = None if second is None else compare_replays(records, second.replay(candles, list(GRID)))
    return {"status": "ok", "records": records, "byStep": {r["step"]: r for r in records}, "bars": bars,
            "points": points, "candles": candles, "mismatches": mismatches}


def load_second():
    return _load("m012_structure_check", "m012-structure-check.py")


# ---------------------------------------------------------------- provenance and output

def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _git(*args):
    r = subprocess.run(["git", "-C", str(REPO), *args], capture_output=True, text=True)
    return r.returncode, r.stdout.strip()


def provenance():
    """Script commit, a clean tree and core.autocrlf=false; anything git cannot confirm counts as not ok."""
    rc1, commit = _git("rev-parse", "HEAD")
    rc2, status = _git("status", "--porcelain")
    _, autocrlf = _git("config", "--get", "core.autocrlf")
    ok = rc1 == 0 and rc2 == 0 and len(commit) == 40 and status == "" and autocrlf == "false"
    return {"commit": commit if rc1 == 0 else "", "clean": rc2 == 0 and status == "", "autocrlf": autocrlf, "ok": ok}


def same_scripts(q0_commit, commit):
    """None if scripts/ is identical at Q0's commit and at the scoring commit (documents may change in between);
    otherwise the reason scoring must stop."""
    if not q0_commit:
        return "the Q0 report has no commit"
    if q0_commit == commit:
        return None
    rc, _ = _git("diff", "--quiet", q0_commit, commit, "--", "scripts/")
    if rc != 0:
        return f"scripts/ differs between Q0's commit {q0_commit[:7]} and {commit[:7]} (or git failed): scoring stops"
    return None


def check_provenance(prov, require_clean):
    if require_clean and not prov["ok"]:
        raise ValueError(f"provenance not confirmed (commit {prov['commit']!r}, clean {prov['clean']}, "
                         f"core.autocrlf {prov['autocrlf']!r}): a clean clone with core.autocrlf=false is required")


def _jsonable(x):
    if isinstance(x, dict):
        return {str(k): _jsonable(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_jsonable(v) for v in x]
    if isinstance(x, float) and not math.isfinite(x):
        return None
    return x


def write_outputs(prefix, report, render):
    text = json.dumps(_jsonable(report), indent=2, sort_keys=True) + "\n"
    md = render(report)
    for suffix in (".json", ".md"):
        if Path(f"{prefix}{suffix}").exists():
            raise FileExistsError(f"{prefix}{suffix} exists: outputs are create-only")
    m11._write_new(f"{prefix}.json", text)
    m11._write_new(f"{prefix}.md", md)


def check_read_dates(dates):
    late = [d for d in dates if d > LAST_OPEN]
    if late:
        raise d10.ReadGuardError(f"dates after {LAST_OPEN} were read: {late[:3]}")


def _f(x, digits=3):
    return "-" if x is None else f"{x:.{digits}f}"


def render_q0(rep):
    lines = ["# M012 Q0 coverage (outcome-free)", "", f"Script commit `{rep['provenance']['commit']}`; inputs:"]
    lines += [f"- `{k}` sha256 `{v}`" for k, v in rep["inputs"].items()]
    lines += ["", f"Second replay: {rep['secondReplay']['mismatchedDays']} days with mismatches "
                  f"(of {rep['secondReplay']['daysChecked']}).", "", "## Days", ""]
    for p in PERIOD_NAMES:
        lines.append(f"- {p}: " + ", ".join(f"{k} {v}" for k, v in sorted(rep["q0"]["days"][p].items())))
    for p in PERIOD_NAMES:
        lines += ["", f"## Output state by step ({p})", "", "| step | " + " | ".join(OUTPUTS[:-1]) + " | UNKNOWN |",
                  "|---|" + "---|" * len(OUTPUTS)]
        for t, c in rep["q0"]["perStep"][p].items():
            unknown = sum(v for k, v in c.items() if k.startswith("UNKNOWN"))
            mark = " **" if t in HIGHLIGHT else ""
            lines.append(f"| {t}{mark} | " + " | ".join(str(c.get(s, 0)) for s in OUTPUTS[:-1]) + f" | {unknown} |")
    for key, title in (("firstKnown", "First known state step"), ("firstTrend", "First UP or DOWN step"),
                       ("atEntries", "Alignment at v3's entries"), ("atStops", "Alignment at v3's stop steps"),
                       ("unknownReasons", "UNKNOWN reasons (steps)"), ("swingChecks", "Swing checks (steps)"),
                       ("anchors", "VIX / ADD anchor and as-of coverage"), ("gaps", "Gap lengths (bars)"),
                       ("events", "Events")):
        lines += ["", f"## {title}", ""]
        for p in PERIOD_NAMES:
            lines.append(f"- {p}: " + ", ".join(f"{k} {v}" for k, v in sorted(rep["q0"][key][p].items(),
                                                                                key=lambda kv: str(kv[0]))))
    return "\n".join(lines) + "\n"


def render_score(rep):
    lines = ["# M012 scoring (Q-A0, Q-A1, Q-B, Q-VA)", "", f"Script commit `{rep['provenance']['commit']}`; inputs:"]
    lines += [f"- `{k}` sha256 `{v}`" for k, v in rep["inputs"].items()]
    lines += ["", f"Second replay: {rep['secondReplay']['mismatches']} mismatches at observation steps.", "",
              "## SIGNAL tests (five, all fixed in the design)", "", "| test | answer | dev days | dev mean | "
              "ref days | ref mean | combined 95 % interval |", "|---|---|---|---|---|---|---|"]
    tests = {**rep["qa0"]["tests"], **rep["qva"]["tests"]}
    for name, t in tests.items():
        s = t["summary"]
        ci = s["combined"]["ci"]
        lines.append(f"| {name} | {t['answer']} | {s['development']['days']} | {_f(s['development']['mean'])} | "
                     f"{s['reference']['days']} | {_f(s['reference']['mean'])} | "
                     f"{'-' if ci is None else f'{ci[0]:.3f} .. {ci[1]:.3f}'} |")
    lines.append(f"| Q-A1 | {rep['qa1']['answer']} | | | | | Fisher (combined, descriptive) "
                 f"{_f(rep['qa1']['fisherCombined'])} |")
    lines += ["", "A SIGNAL is an exploratory screen on opened data. It is not independent validation and does not "
              "authorize a candidate.", "", "## Q-A0 readings (not SIGNAL tests)", ""]
    for name, r in rep["qa0"]["readings"].items():
        lines.append(f"- {name}: {r['reading']} (dev {_f(r['summary']['development']['mean'])}, ref "
                     f"{_f(r['summary']['reference']['mean'])})")
    for key, r in rep["qa0"]["byDirection"].items():
        lines.append(f"- {key} by direction: {r['reading']} (UP dev {_f(r['UP']['development']['mean'])}, ref "
                     f"{_f(r['UP']['reference']['mean'])}; DOWN dev {_f(r['DOWN']['development']['mean'])}, ref "
                     f"{_f(r['DOWN']['reference']['mean'])})")
    lines += ["", "## Q-A0 per step (all ten steps)", "", "| step | period | steps | eligible | C | A | C-Cmom | A-Amom |",
              "|---|---|---|---|---|---|---|---|"]
    for t, per in rep["qa0"]["perStep"].items():
        for p in PERIOD_NAMES:
            v = per[p]
            lines.append(f"| {t} | {p} | {v['steps']} | {v['eligible']} | {_f(v['C'])} | {_f(v['A'])} | "
                         f"{_f(v['C-Cmom'])} | {_f(v['A-Amom'])} |")
    lines += ["", "## Q-A1 groups", "", "| group | period | entries | resolved | breaches | rate | MAE/emDay | "
              "d60/emDay | initial/emDay | minutes left | VIX |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    for g, per in rep["qa1"]["groups"].items():
        for p in PERIOD_NAMES:
            v = per[p]
            if v["entries"]:
                lines.append(f"| {g} | {p} | {v['entries']} | {v['resolved']} | {v['breaches']} | {_f(v['rate'])} | "
                             f"{_f(v['maeEm'])} | {_f(v['d60EmDay'])} | {_f(v['initialEm'])} | "
                             f"{_f(v['minutesLeft'], 0)} | {_f(v['vix'], 1)} |")
    lines += ["", "## Q-B (descriptive only; M and L are later price-path labels)", "",
              f"Classes: {rep['qb']['summary']['classes']}", "", "| flag | with L/M | without L/M | Fisher p |",
              "|---|---|---|---|"]
    for flag, v in rep["qb"]["summary"]["flags"].items():
        lines.append(f"| {flag} | {v['with']['L']}/{v['with']['M']} | {v['without']['L']}/{v['without']['M']} | "
                     f"{_f(v['fisherP'])} |")
    lines += ["", "No SIGNAL and no exit rule follows from Q-B."]
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------- drivers

def _read_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


EXPECTED_ENTRIES, EXPECTED_STOPS = 111, 34       # A024 / A025: v3's base cell


def run_extract(base_run_path, out_path):
    run = _read_json(base_run_path)
    if run.get("runId") != RUNS[BASE]:
        raise ValueError(f"expected the base run {RUNS[BASE]}, got {run.get('runId')}")
    problems = ([] if run.get("status") == "COMPLETED" else [f"status {run.get('status')}"]) + \
        m11._seal_problems("base run", run)
    if problems:
        raise ValueError("; ".join(problems))
    counts = extract(run)
    if (len(counts["entries"]), len(counts["stops"])) != (EXPECTED_ENTRIES, EXPECTED_STOPS):
        raise ValueError(f"expected {EXPECTED_ENTRIES} entries and {EXPECTED_STOPS} stops, got "
                         f"{len(counts['entries'])} and {len(counts['stops'])}")
    ex = {"source": {"runId": run["runId"], "sha256": sha256(base_run_path)}, **extract(run)}
    m11._write_new(out_path, json.dumps(ex, indent=2, sort_keys=True) + "\n")
    return ex


def run_q0(raw_dir, extracted_path, prefix, require_clean=True):
    prov = provenance()
    check_provenance(prov, require_clean)
    ex = _read_json(extracted_path)
    problems = extracted_problems(ex)
    if (ex.get("source") or {}).get("runId") != RUNS[BASE]:
        problems.append(f"the extracted file is not from the base run {RUNS[BASE]}")
    if problems:
        raise ValueError("; ".join(problems))
    second = load_second()
    days = {date: load_day(raw_dir, date, second) for date in day_dates(raw_dir)}
    bad = [date for date, d in days.items() if d.get("mismatches")]
    if bad:
        raise ValueError(f"second replay mismatches on {', '.join(bad[:5])}: Q0 stops")
    rep = {"provenance": prov, "inputs": {Path(extracted_path).name: sha256(extracted_path)},
           "rawFiles": raw_binding(days),
           "readDates": sorted(set(d10.READ_DATES) | set(READ_POINT_DATES)),
           "secondReplay": {"daysChecked": sum(1 for d in days.values() if d["status"] == "ok"),
                            "mismatchedDays": len(bad)},
           "q0": q0(days, ex)}
    check_read_dates(rep["readDates"])
    write_outputs(prefix, rep, render_q0)
    return rep


def score(days, runs, facts):
    """Q-A0, Q-VA, Q-A1 and Q-B from loaded days, the four runs and the base trace facts."""
    rows = []
    for date, d in sorted(days.items()):
        if d["status"] != "ok":
            continue
        for t in QA0_STEPS:
            rows.append(qa0_row(date, d["byStep"][t], d["bars"], facts.get((date, t)), d["points"] or []))
    base = runs[BASE]["details"]["trades"]
    pnl = {c: {m11._entry_key(t): t.get("netPnl") for t in runs[c]["details"]["trades"]} for c in CELLS}
    entries = []
    for t in base:
        d = days.get(t["date"])
        step = step_of(t["entryTime"])
        if d is None or d["status"] != "ok":
            entries.append({"date": t["date"], "side": t["side"], "group": "UNKNOWN (day not available)",
                            "age": None, "breach": None,
                            "maeEm": None, "d60EmDay": None, "cushionUsed": None, "initialEm": None,
                            "minutesLeft": EXIT_BY - step, "step": step, "vix": t.get("vixAtEntry"),
                            "openingRangeEm": None, "d60Parity": None,
                            "pnl": {c: pnl[c].get(m11._entry_key(t)) for c in CELLS}})
            continue
        rec = d["byStep"][step]
        o = entry_outcomes(t, d["bars"], d["candles"], facts.get((t["date"], step)))
        entries.append({"date": t["date"], "side": t["side"], "group": alignment(rec, t["side"]),
                        "age": rec["age"], **o, "pnl": {c: pnl[c].get(m11._entry_key(t)) for c in CELLS}})
    def stop_rows(trades):
        rows_, unavailable = [], 0
        for t in trades:
            d = days.get(t["date"])
            if d is None or d["status"] != "ok":
                unavailable += 1
                continue
            row = qb_stop(t, d["records"], d["bars"], d["candles"], facts.get((t["date"], step_of(t["entryTime"]))),
                          d["points"] or [])
            row["cls"] = m11.stop_class(t, t["exitTime"], d["candles"], t["date"])["cls"]   # read only here
            rows_.append(row)
        return rows_, unavailable

    def stop_key(t):
        return (t["date"], t["entryTime"], t["side"], t["exitTime"])

    base_stops = [t for t in base if t.get("exitReason") == m11.STOP]
    seen, others, cells_of = {stop_key(t) for t in base_stops}, [], {}
    for c in CELLS[1:]:
        for t in runs[c]["details"]["trades"]:
            if t.get("exitReason") == m11.STOP and stop_key(t) not in seen:
                if stop_key(t) not in cells_of:
                    others.append(t)
                cells_of.setdefault(stop_key(t), []).append(c)
    stops, unavailable = stop_rows(base_stops)
    other_rows, other_unavailable = stop_rows(others)
    for row, t in zip(other_rows, [t for t in others if days.get(t["date"], {}).get("status") == "ok"]):
        row["cells"] = cells_of[stop_key(t)]
    a0 = qa0(rows)
    return {"qa0": a0, "qva": qva(rows), "qvaFixedBenchmark": qva(rows, "confFixed"),
            "qa1": qa1(entries), "d60ParityFailures": sum(1 for e in entries if e.get("d60Parity") is False),
            "qb": {"stops": stops, "summary": qb_summary(stops), "stopsUnavailable": unavailable,
                   "otherCellStops": other_rows, "otherCellSummary": qb_summary(other_rows),
                   "otherCellStopsUnavailable": other_unavailable}}


A025_BASE_CLASSES = {"M": 22, "L": 12}         # A025 (approved): the 34 base-cell stops


def run_score(raw_dir, run_paths, d015_path, prefix, q0_path, bound_paths, require_clean=True):
    """bound_paths: {name: path} of the A025 and A026 result files, bound by SHA-256."""
    prov = provenance()
    check_provenance(prov, require_clean)
    q0_rep = _read_json(q0_path)
    q0_prov = q0_rep.get("provenance") or {}
    if require_clean and not q0_prov.get("ok"):
        raise ValueError("the Q0 report's provenance was not confirmed")
    scripts_problem = same_scripts(q0_prov.get("commit"), prov["commit"])
    if scripts_problem:
        raise ValueError(scripts_problem)
    runs = {c: _read_json(run_paths[c]) for c in CELLS}
    d015 = _read_json(d015_path)
    problems = m11.run_problems(runs, d015) + m11.entry_identity_problems(runs)
    if problems:
        raise ValueError("; ".join(problems))
    second = load_second()
    days = {date: load_day(raw_dir, date, second) for date in day_dates(raw_dir)}
    errors = {e.get("date") for e in runs[BASE]["details"].get("dataErrors") or []}
    for date in errors:
        if date in days:
            days[date] = {"status": "engine data error (D015)"}
    mismatches = sum(len([m for m in (d.get("mismatches") or []) if minute_of(m[0]) in QA0_STEPS])
                     for d in days.values())
    if any(d.get("mismatches") for d in days.values()):
        raise ValueError("second replay mismatches: scoring stops")
    raw = raw_binding([d for d, v in days.items() if d in RAW_HASHES])
    if raw["files"] != (q0_rep.get("rawFiles") or {}).get("files"):
        raise ValueError("the raw files differ from those Q0 read")
    report = score(days, runs, trace_facts(runs[BASE]))
    if report["qb"]["summary"]["classes"] != A025_BASE_CLASSES:
        raise ValueError(f"base stop classes {report['qb']['summary']['classes']} differ from A025's "
                         f"{A025_BASE_CLASSES}: scoring stops")
    rep = {"provenance": prov, "q0Commit": q0_prov.get("commit"),
           "inputs": {**{Path(run_paths[c]).name: sha256(run_paths[c]) for c in CELLS},
                                          Path(d015_path).name: sha256(d015_path),
                                          Path(q0_path).name: sha256(q0_path),
                                          **{name: sha256(path) for name, path in bound_paths.items()}},
           "rawFiles": raw,
           "readDates": sorted(set(d10.READ_DATES) | set(READ_POINT_DATES)),
           "secondReplay": {"mismatches": mismatches}, **report}
    check_read_dates(rep["readDates"])
    write_outputs(prefix, rep, render_score)
    return rep


def main(argv):
    parser = argparse.ArgumentParser(prog="m012-structure.py", description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("extract", help="write the Q0 entry / stop file from the base v3 run")
    e.add_argument("--base-run", required=True)
    e.add_argument("--out", required=True)
    q = sub.add_parser("q0", help="Phase 3: coverage, outcome-free")
    q.add_argument("--raw-dir", required=True)
    q.add_argument("--extracted", required=True)
    q.add_argument("--prefix", required=True)
    s = sub.add_parser("score", help="Phase 4: one scoring")
    s.add_argument("--raw-dir", required=True)
    s.add_argument("--runs-dir", required=True, help="directory holding <runId>.json for the four A024 runs and D015")
    s.add_argument("--prefix", required=True)
    s.add_argument("--q0", required=True, help="the Q0 report (.json) from the same commit")
    s.add_argument("--a025-result", required=True)
    s.add_argument("--a026-result", required=True)
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return 0 if exc.code == 0 else 2
    try:
        if args.cmd == "extract":
            run_extract(args.base_run, args.out)
        elif args.cmd == "q0":
            run_q0(args.raw_dir, args.extracted, args.prefix)
        else:
            paths = {c: str(Path(args.runs_dir, f"{RUNS[c]}.json")) for c in CELLS}
            run_score(args.raw_dir, paths, str(Path(args.runs_dir, f"{D015}.json")), args.prefix, args.q0,
                      {"A025 result": args.a025_result, "A026 result": args.a026_result})
    except (OSError, ValueError, KeyError, d10.ReadGuardError, LookAheadError) as exc:
        print(f"error: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
