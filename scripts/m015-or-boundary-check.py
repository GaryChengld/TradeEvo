"""M015 second replay: a separate minimal implementation of the boundary state machine (design section 4).

It shares no code with m015-or-boundary.py. The low side is written out explicitly (no price negation), so the
comparison also checks the main replay's mirror. Output per day:
  {"events": [{"side", "type", "bar", "origin", "usable"}], "steps": {step: (location, high state, high since,
   low state, low since, two-sided step)}}
"""

OPEN = 600          # 10:00
FIRST_BAR, LAST_BAR = 600, 955


def _new():
    return {"state": "UNTESTED", "since": OPEN, "ref_low": None, "ref_high": None, "cycle_origin": None,
            "break_bar": None, "hold_bar": None, "breaks": 0}


def _beyond_high(c, H):
    return c > H


def _beyond_low(c, L):
    return c < L


def _step_high(s, label, bar, H, whole):
    """High side, the rules of section 4.4 in order. Returns (type, origin) or None."""
    h, l, c = bar.h, bar.l, bar.c
    t = label + 5
    if _beyond_high(c, H):
        if s["state"] == "BREAK_PENDING":
            s.update(state="HELD", since=t, hold_bar=label)
            return "HOLD", s["break_bar"]
        if s["state"] == "HELD":
            return ("RETEST_HELD", s["hold_bar"]) if l <= H else None
        s.update(state="BREAK_PENDING", since=t, break_bar=label, ref_low=None, cycle_origin=None)
        s["breaks"] += 1
        return "BREAK", label
    if s["state"] == "BREAK_PENDING":
        s.update(state="FAILED", since=t)
        return "FAILED_BREAKOUT", s["break_bar"]
    if s["state"] == "HELD":
        s.update(state="REVERSED", since=t)
        return "BREAKOUT_REVERSAL", s["hold_bar"]
    if whole:
        return None
    if h >= H:
        if s["state"] in ("TESTED", "PRESSURE"):
            s.update(state="PRESSURE", since=t, ref_low=l)
            return "PRESSURE", s["cycle_origin"]
        s.update(state="TESTED", since=t, ref_low=l, cycle_origin=label)
        return "TEST", label
    if s["state"] in ("TESTED", "PRESSURE") and c < s["ref_low"]:
        origin = s["cycle_origin"]
        s.update(state="REJECTED", since=t, ref_low=None, cycle_origin=None)
        return "REJECTION", origin
    return None


def _step_low(s, label, bar, L, whole):
    """Low side, written out: a test is low <= L, a break a close below L, a rejection a close above the reference
    test bar's high."""
    h, l, c = bar.h, bar.l, bar.c
    t = label + 5
    if _beyond_low(c, L):
        if s["state"] == "BREAK_PENDING":
            s.update(state="HELD", since=t, hold_bar=label)
            return "HOLD", s["break_bar"]
        if s["state"] == "HELD":
            return ("RETEST_HELD", s["hold_bar"]) if h >= L else None
        s.update(state="BREAK_PENDING", since=t, break_bar=label, ref_high=None, cycle_origin=None)
        s["breaks"] += 1
        return "BREAK", label
    if s["state"] == "BREAK_PENDING":
        s.update(state="FAILED", since=t)
        return "FAILED_BREAKOUT", s["break_bar"]
    if s["state"] == "HELD":
        s.update(state="REVERSED", since=t)
        return "BREAKOUT_REVERSAL", s["hold_bar"]
    if whole:
        return None
    if l <= L:
        if s["state"] in ("TESTED", "PRESSURE"):
            s.update(state="PRESSURE", since=t, ref_high=h)
            return "PRESSURE", s["cycle_origin"]
        s.update(state="TESTED", since=t, ref_high=h, cycle_origin=label)
        return "TEST", label
    if s["state"] in ("TESTED", "PRESSURE") and c > s["ref_high"]:
        origin = s["cycle_origin"]
        s.update(state="REJECTED", since=t, ref_high=None, cycle_origin=None)
        return "REJECTION", origin
    return None


def _pullbacks(events, bars, H, L):
    """Pullbacks of every PRESSURE, computed afterwards from the event bars and the candles (design section 4.3, no
    intrabar order): (depth, status, bars between, minutes) per pullback, and the cycle's shrinking flag."""
    for side in ("HIGH", "LOW"):
        tests, pbs = [], []
        for e in (x for x in events if x["side"] == side):
            if e["type"] == "TEST":
                tests, pbs = [e["bar"]], []
                continue
            if e["type"] in ("REJECTION", "BREAK"):
                tests, pbs = [], []
                continue
            if e["type"] != "PRESSURE":
                continue
            p, n = tests[-1], e["bar"]
            between = list(range(p + 5, n, 5))
            present = [bars[x] for x in between if x in bars]
            if side == "HIGH":
                extreme = min((b.l for b in present), default=None)
                depth = None if extreme is None else H - extreme
                deeper = extreme is not None and min(bars[p].l, bars[n].l) < extreme
            else:
                extreme = max((b.h for b in present), default=None)
                depth = None if extreme is None else extreme - L
                deeper = extreme is not None and max(bars[p].h, bars[n].h) > extreme
            if len(present) < len(between):
                status = "INCOMPLETE"
            elif not present or deeper or any(b.h >= H and b.l <= L for b in present):
                status = "AMBIGUOUS"
            else:
                status = "CONFIRMED"
            pbs = pbs + [(depth, status, len(present), n - p - 5)]
            e["pullbacks"] = pbs
            tests.append(n)
            if len(pbs) < 2:
                e["shrinking"] = "NOT_APPLICABLE"
            elif any(x[1] != "CONFIRMED" for x in pbs):
                e["shrinking"] = "UNKNOWN"
            else:
                e["shrinking"] = ("SHRINKING" if all(b[0] < a[0] for a, b in zip(pbs, pbs[1:]))
                                  else "NOT_SHRINKING")


def replay(day):
    r = day["range"]
    if r.get("or1000Status") not in ("FULL", "SHORT"):
        return {"events": [], "steps": {}}
    H, L = r["or1000High"], r["or1000Low"]
    bars = day["bars"]
    hi, lo = _new(), _new()
    events, steps, two = [], {}, None

    def where(bar):
        if bar is None:
            return "UNKNOWN"
        return "ABOVE" if bar.c > H else ("BELOW" if bar.c < L else "INSIDE")

    steps[OPEN] = (where(bars.get(OPEN - 5)), "UNTESTED", OPEN, "UNTESTED", OPEN, None)
    for label in range(FIRST_BAR, LAST_BAR + 1, 5):
        bar = bars.get(label)
        if bar is not None:
            whole = bar.h >= H and bar.l <= L
            for name, fn, st, lvl in (("HIGH", _step_high, hi, H), ("LOW", _step_low, lo, L)):
                ev = fn(st, label, bar, lvl, whole)
                if ev is not None:
                    events.append({"side": name, "type": ev[0], "bar": label, "origin": ev[1], "usable": label + 5})
        if two is None and hi["breaks"] and lo["breaks"]:
            two = label + 5
        steps[label + 5] = (where(bar), hi["state"], hi["since"], lo["state"], lo["since"], two)
    _pullbacks(events, bars, H, L)
    info = None
    if two is not None:
        firsts = {}
        for e in events:
            if e["type"] == "BREAK":
                firsts.setdefault(e["side"], e["usable"])
        (s1, u1), (s2, u2) = sorted(firsts.items(), key=lambda kv: kv[1])
        info = (two, s1, u1, s2, u2)
    return {"events": events, "steps": steps, "twoSidedInfo": info}
