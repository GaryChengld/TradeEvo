"""Decision-known L1 features and IR005 matching representations."""
from dataclasses import dataclass
from fractions import Fraction
from math import isfinite

from .data import DELAY, input_digest

VERSION = "IRACS-FEATURES-0.4"
GROUPS = (
    ("VIXLevel",), ("Range15m", "Range30m"),
    ("SessionLocationObserved",), ("Displacement15m", "Displacement30m"),
    ("B1", "B2"), ("RangeEvolution",),
    ("MinutesSinceHigh", "MinutesSinceLow", "HighExtension15m", "LowExtension15m"),
)
MODELS = {"REF": (), "REF-ALL": (), "R0": GROUPS[:2], "R1": GROUPS[:4], "R2": GROUPS}
POINT_FEATURES = {"Range15m", "Range30m", "Displacement15m", "Displacement30m",
                  "Segment1", "Segment2", "Segment3", "B1", "B2", "HighExtension15m", "LowExtension15m"}


@dataclass(frozen=True)
class Features:
    day: str
    minute: int
    version: str
    digest: str
    eligible: bool
    source_present: bool
    anchor: Fraction | None
    opening_complete: bool
    history_complete: bool
    missing_slots: tuple
    raw: dict
    representation: dict
    intermediate_missing: dict
    required_vix_time: int
    actual_vix_time: int | None
    feature_reasons: dict

    def ready(self, model):
        return (self.eligible and self.source_present and self.anchor is not None
                and all(self.representation.get(name) is not None for group in MODELS[model] for name in group))


def build(prefix):
    t = prefix.clock
    bars = {m: tuple(map(Fraction, slot.accepted)) for m, slot in prefix.bars.items() if slot.accepted}
    missing = tuple(m for m in prefix.bars if m not in bars)
    anchor = bars[t][3] if t in bars else None
    vix_time = t - (5 if prefix.version == DELAY else 0)
    vix = prefix.vix[vix_time]
    raw = {"TimeOfDay": t - 570, "VIXLevel": Fraction(vix.accepted[0]) if vix.accepted else None}
    reasons = {} if vix.accepted else {"VIXLevel": vix.status}

    def spread(end, width):
        slots = range(end - width + 5, end + 1, 5)
        if not all(m in bars for m in slots):
            return None
        return max(bars[m][1] for m in slots) - min(bars[m][2] for m in slots)

    raw["Range15m"], raw["Range30m"] = spread(t, 15), spread(t, 30)
    former = spread(t - 15, 15)
    raw["RangeEvolution"] = raw["Range15m"] / former if former and raw["Range15m"] is not None else None
    if former == 0:
        reasons["RangeEvolution"] = "ZERO_PREVIOUS_RANGE"

    def displacement(end, start):
        return bars[end][3] - bars[start][3] if end in bars and start in bars else None

    for horizon in (15, 30):
        raw[f"Displacement{horizon}m"] = displacement(t, t - horizon)
    points = (t - 30, t - 20, t - 10, t)
    segments = tuple(displacement(end, start) for start, end in zip(points, points[1:]))
    if None in segments:
        segments = (None, None, None)
    raw.update(zip(("Segment1", "Segment2", "Segment3"), segments))
    s1, s2, s3 = segments
    raw["B1"] = None if s1 is None else s2 - s1
    raw["B2"] = None if s1 is None else s3 - s2
    for name in ("SessionLocationObserved", "MinutesSinceHigh", "MinutesSinceLow", "HighExtension15m", "LowExtension15m"):
        raw[name] = None
    if anchor is not None:
        hi = max(row[1] for row in bars.values())
        lo = min(row[2] for row in bars.values())
        if hi > lo:
            raw["SessionLocationObserved"] = (anchor - lo) / (hi - lo)
        else:
            reasons["SessionLocationObserved"] = "ZERO_SESSION_RANGE"
        raw["MinutesSinceHigh"] = t - max(m for m, row in bars.items() if row[1] == hi)
        raw["MinutesSinceLow"] = t - max(m for m, row in bars.items() if row[2] == lo)
        old = [row for m, row in bars.items() if m <= t - 15]
        if old and raw["Range15m"] is not None:
            raw["HighExtension15m"] = hi - max(row[1] for row in old)
            raw["LowExtension15m"] = min(row[2] for row in old) - lo
    if anchor is None:
        for name in ("SessionLocationObserved", "MinutesSinceHigh", "MinutesSinceLow"):
            reasons[name] = "NO_ANCHOR"
    for name, value in raw.items():
        if value is None:
            reasons.setdefault(name, "MISSING_REQUIRED_SLOT")

    representation = {}
    for name, value in raw.items():
        if name in POINT_FEATURES:
            value = (float(value) / float(anchor)) * 10000 if value is not None and anchor is not None else None
        if value is None:
            representation[name] = None
        else:
            number = float(value)
            if not isfinite(number):
                raise ValueError("nonfinite feature representation")
            representation[name] = number

    def gaps(start, end):
        return sum(m not in bars for m in range(start + 5, end, 5))

    intermediate = {f"Displacement{h}m": gaps(t - h, t) for h in (15, 30)}
    intermediate.update({f"Segment{i}": gaps(start, end)
                         for i, (start, end) in enumerate(zip(points, points[1:]), 1)})
    return Features(prefix.session.day, t, prefix.version, input_digest(prefix), prefix.session.eligible,
                    prefix.session.source_status == "AVAILABLE", anchor, 575 in bars, not missing, missing,
                    raw, representation, intermediate, vix_time, vix_time if vix.accepted else None, reasons)

def _plain(value):
    if value is None or type(value) is int:
        return value
    # Point values originate from exact decimal prices; only those values and
    # VIX use this formatter. Ratios are diagnostic binary64 strings.
    n, d = value.numerator, value.denominator
    integer, remainder = divmod(abs(n), d)
    digits = []
    while remainder:
        digit, remainder = divmod(remainder * 10, d)
        digits.append(str(digit))
    return ("-" if n < 0 else "") + str(integer) + ("." + "".join(digits) if digits else "")


def record(features):
    raw = {name: (repr(features.representation[name]) if value is not None else None)
           if name in {"SessionLocationObserved", "RangeEvolution"} else _plain(value)
           for name, value in features.raw.items()}
    return {"schema": VERSION, "day": features.day, "minute": features.minute, "contract": features.version,
            "inputDigest": features.digest, "eligible": features.eligible, "source_present": features.source_present,
            "anchor": _plain(features.anchor), "opening_complete": features.opening_complete,
            "history_complete": features.history_complete, "missing_slots": features.missing_slots,
            "required_vix_time": features.required_vix_time, "actual_vix_time": features.actual_vix_time,
            "raw": raw, "representation": {k: None if v is None else repr(v)
                                          for k, v in features.representation.items()},
            "intermediate_missing": features.intermediate_missing, "feature_reasons": features.feature_reasons,
            "ready": {name: features.ready(name) for name in MODELS}}
