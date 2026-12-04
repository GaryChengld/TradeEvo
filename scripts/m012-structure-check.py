"""Independent re-implementation of the M012 market-structure replay (design sections 3.1-3.6).

Standard library only. One day per call; everything resets each call.
"""
import math


def _minutes(label):
    h, m = label.split(":")
    return int(h) * 60 + int(m)


def _valid(h, l, c):
    if not all(isinstance(x, (int, float)) and math.isfinite(x) for x in (h, l, c)):
        return False
    return h > 0 and l > 0 and c > 0 and h >= l and l <= c <= h


def _swing_at(bars, T):
    """Return (category, swing) for step T; swing is ('H'|'L', price) or None."""
    if T - 25 < 570:
        return "NOT YET", None  # window reaches before the 09:30 open
    w = [bars.get(T - 25 + 5 * j) for j in range(5)]  # labels T-25..T-5
    if any(b is None for b in w):
        return "GAP", None
    hs = [b[0] for b in w]
    ls = [b[1] for b in w]
    hi = hs[2] > hs[0] and hs[2] > hs[1] and hs[2] >= hs[3] and hs[2] >= hs[4]
    lo = ls[2] < ls[0] and ls[2] < ls[1] and ls[2] <= ls[3] and ls[2] <= ls[4]
    if hi and lo:
        return "OUTSIDE", None
    if hi:
        return "SWING", ("H", hs[2])
    if lo:
        return "SWING", ("L", ls[2])
    return "NONE", None


def _base_class(swings):
    hl = [s for s in swings if s["type"] == "H"]
    ll = [s for s in swings if s["type"] == "L"]
    if not hl or not ll or hl[-1]["lab"] is None or ll[-1]["lab"] is None:
        return "FORMING"
    a, b = hl[-1]["lab"], ll[-1]["lab"]
    if a == "EQ" or b == "EQ":
        return "RANGE-EQUAL"
    return {("HH", "HL"): "UP", ("LH", "LL"): "DOWN",
            ("HH", "LL"): "RANGE-EXPANSION", ("LH", "HL"): "RANGE-COMPRESSION"}[(a, b)]


def _last(swings, typ):
    for s in reversed(swings):
        if s["type"] == typ:
            return s
    return None


def replay(candles, steps):
    bars = {}
    for label, h, l, c in candles:
        m = _minutes(label)
        if m not in bars and _valid(h, l, c):
            bars[m] = (h, l, c)  # first VALID bar per label; others are ignored

    swings = []          # retained: dicts type, price, occ, lab
    internal = "FORMING"
    parent = "none"
    last_trend = None
    age = None
    break_dir = None
    break_label = None
    state_entry = steps[0] if steps else None
    last_break = None
    out = []

    def protecting():
        if internal == "BROKEN" or parent == "none":
            return None
        s = _last(swings, "L" if parent == "up" else "H")
        return s["price"] if s else None

    def last_swing():
        s = swings[-1] if swings else None
        return (s["type"], s["price"], s["occ"], s["lab"]) if s else None

    for T in steps:
        latest = bars.get(T - 5)
        if latest is None:
            out.append({"step": T, "output": "UNKNOWN", "reason": "no current bar",
                        "internal": internal, "parent": parent, "breakDir": break_dir,
                        "age": age, "events": (), "swingCheck": "NO BAR", "swing": None,
                        "lastSwing": last_swing(), "protecting": protecting(),
                        "stateEntry": state_entry, "lastBreak": last_break,
                        "changedFrom": ()})
            continue
        events = []
        old = internal
        broke = False
        changed = []
        swing_rec = None

        # (1) break check against protection carried from the previous step
        if internal in ("UP", "DOWN", "RANGE-COMPRESSION") and parent != "none":
            close = latest[2]
            if parent == "up":
                prot = _last(swings, "L")
                if prot is not None and close < prot["price"]:
                    broke, break_dir = True, "down"
            else:
                prot = _last(swings, "H")
                if prot is not None and close > prot["price"]:
                    broke, break_dir = True, "up"
            if broke:
                internal = "BROKEN"
                break_label = T - 5
                age = None
                events.append("BREAK")
                changed.append(old)
                last_break = (T, T - 5, break_dir)

        # (2) swing confirmed at T
        check, sw = _swing_at(bars, T)
        before_swing = internal
        kind = None
        if sw is not None:
            typ, price = sw
            last = swings[-1] if swings else None
            if last is None or last["type"] != typ:
                kind = "NEW"
            elif (typ == "H" and price > last["price"]) or (typ == "L" and price < last["price"]):
                kind = "REPLACEMENT"
            else:
                kind = "DISCARDED"
            swing_rec = (typ, price, T - 15, kind, None)
            if kind != "DISCARDED":
                if kind == "REPLACEMENT":
                    swings.pop()
                prev = _last(swings, typ)
                if prev is None:
                    lab = None
                elif price == prev["price"]:
                    lab = "EQ"
                elif typ == "H":
                    lab = "HH" if price > prev["price"] else "LH"
                else:
                    lab = "HL" if price > prev["price"] else "LL"
                swings.append({"type": typ, "price": price, "occ": T - 15, "lab": lab})
                swing_rec = (typ, price, T - 15, kind, lab)

                if internal == "BROKEN":
                    if (any(s["type"] == "H" and s["occ"] > break_label for s in swings)
                            and any(s["type"] == "L" and s["occ"] > break_label for s in swings)):
                        new = _base_class(swings)
                        internal = new
                        break_dir = None
                        parent = {"UP": "up", "DOWN": "down"}.get(new, "none")
                else:
                    new = _base_class(swings)
                    internal = new
                    if new == "UP":
                        parent = "up"
                    elif new == "DOWN":
                        parent = "down"
                    elif new != "RANGE-COMPRESSION":
                        parent = "none"
                    # RANGE-COMPRESSION keeps parent

        if internal != before_swing:
            changed.append(before_swing)
        if internal != old:
            state_entry = T

        # (3) events from the internal change
        if internal != old and not broke:
            new = internal
            if new in ("UP", "DOWN"):
                d = new.lower()
                if last_trend is None:
                    events.append("FORMATION")
                elif last_trend == d:
                    events.append("RECOVERY")
                else:
                    events.append("REVERSAL")
                last_trend = d
                age = 0
            elif old in ("UP", "DOWN") and new == "RANGE-COMPRESSION":
                events.append("WEAKENING")
            elif old in ("UP", "DOWN") and new in ("RANGE-EXPANSION", "RANGE-EQUAL"):
                events.append("RANGE ENTRY")
            elif old == "BROKEN" and new.startswith("RANGE"):
                events.append("RANGE ENTRY")
            if new not in ("UP", "DOWN"):
                age = None
        elif (not broke and internal == old and internal in ("UP", "DOWN")
              and kind == "NEW"):
            events.append("CONTINUATION")
            age += 1

        if internal == "FORMING":
            output, reason = "UNKNOWN", "insufficient swings"
        else:
            output, reason = internal, None
        out.append({"step": T, "output": output, "reason": reason, "internal": internal,
                    "parent": parent, "breakDir": break_dir if internal == "BROKEN" else None,
                    "age": age if internal in ("UP", "DOWN") else None,
                    "events": tuple(events), "swingCheck": check, "swing": swing_rec,
                    "lastSwing": last_swing(), "protecting": protecting(),
                    "stateEntry": state_entry, "lastBreak": last_break,
                    "changedFrom": tuple(changed)})
    return out
