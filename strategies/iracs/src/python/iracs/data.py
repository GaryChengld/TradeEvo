"""Prefix replay of typed raw SPX bars and VIX labels."""
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
import hashlib
import re

from .calendar import Session, clock_text

PRIMARY = "IRACS-DATA-0.2"
DELAY = "IRACS-DATA-0.2-DELAY5"


@dataclass(frozen=True)
class Slot:
    status: str
    raw: tuple = ()
    accepted: tuple = ()
    reason: str | None = None


@dataclass(frozen=True)
class Prefix:
    session: Session
    clock: int
    version: str
    bars: dict
    vix: dict
    audit: tuple[str, ...]


def exact(value):
    if type(value) not in (str, int, Decimal):
        return None
    try:
        number = Decimal(value)
    except InvalidOperation:
        return None
    return number if number.is_finite() else None


def decimal_text(number):
    if not number:
        return "0"
    value = format(number, "f")
    return value.rstrip("0").rstrip(".") if "." in value else value


def clock(text):
    if not isinstance(text, str) or not re.fullmatch(r"[0-9]{2}:[0-9]{2}", text):
        raise ValueError("invalid observation label")
    hour, minute = map(int, text.split(":"))
    if hour >= 24 or minute >= 60:
        raise ValueError("invalid observation label")
    return hour * 60 + minute


def collect(rows, fields, start, stop, delay, audit, kind):
    grouped = {}
    previous = None
    for row in rows:
        try:
            minute = clock(row["time"]) + delay
        except (KeyError, TypeError, ValueError):
            # An unclockable record cannot enter any causal observation or digest.
            continue
        if not start <= minute <= stop or (kind == "BAR" and minute % 5):
            continue
        if previous is not None and minute < previous:
            audit.append(f"{kind}:OUT_OF_ORDER:{clock_text(minute)}")
        previous = minute
        values = tuple(exact(row.get(field)) for field in fields)
        raw = tuple(row.get(field) for field in fields)
        signature = tuple((value, None if value is not None else repr(original))
                          for value, original in zip(values, raw))
        entries = grouped.setdefault(minute, {})
        if signature in entries:
            audit.append(f"{kind}:IDENTICAL_DUPLICATE:{clock_text(minute)}")
        elif entries:
            audit.append(f"{kind}:DUPLICATE_CONFLICT:{clock_text(minute)}")
        entries.setdefault(signature, (values, raw))
    return grouped


def validate(session, minute, bar_rows=(), vix_rows=(), version=PRIMARY):
    if type(minute) is not int or minute % 5 or not 575 <= minute <= session.close:
        raise ValueError("invalid prefix cutoff")
    if version not in (PRIMARY, DELAY):
        raise ValueError("unsupported data contract")
    audit = []
    if session.source_status == "SOURCE_FILE_MISSING" and (bar_rows or vix_rows):
        raise ValueError("missing-source prefix cannot contain observations")
    start = 575
    grouped = collect(bar_rows, ("o", "h", "l", "c"), start, minute, 5, audit, "BAR")
    bars = {}
    for m in range(start, minute + 1, 5):
        entries = grouped.get(m, {})
        if len(entries) > 1:
            bars[m] = Slot("DUPLICATE_CONFLICT", tuple(raw for _, raw in entries.values()),
                           reason="DUPLICATE_CONFLICT")
        elif not entries:
            bars[m] = Slot("BAR_MISSING", reason="BAR_MISSING")
        else:
            (values, raw), = entries.values()
            o, hi, lo, c = values
            valid = all(v is not None and v > 0 for v in values) and lo <= min(o, c) <= max(o, c) <= hi
            bars[m] = Slot("AVAILABLE", raw, values) if valid else Slot("BAR_INVALID", raw, reason="BAR_INVALID")
    vix_stop = minute - (5 if version == DELAY else 0)
    grouped = collect(vix_rows, ("vix",), 570, min(vix_stop, session.close - 1), 0, audit, "VIX")
    reference = candidate = None
    vix = {}
    for m in sorted(set(range(570, vix_stop + 1, 5)) | grouped.keys()):
        entries = grouped.get(m, {})
        if len(entries) > 1:
            slot = Slot("DUPLICATE_CONFLICT", tuple(raw for _, raw in entries.values()),
                        reason="DUPLICATE_CONFLICT")
        elif not entries:
            slot = Slot("ROW_MISSING", reason="ROW_MISSING")
        else:
            ((value,), raw), = entries.values()
            if value is None:
                slot = Slot("VALUE_MISSING", raw, reason="VALUE_MISSING")
            elif not 5 <= value <= 100:
                slot = Slot("OUT_OF_RANGE", raw, reason="OUT_OF_RANGE")
            else:
                numeric = float(value)
                if reference is None or abs(numeric / reference - 1) <= 0.5:
                    slot = Slot("AVAILABLE", raw, (value,))
                elif candidate is not None and abs(numeric / candidate - 1) <= 0.5:
                    slot = Slot("AVAILABLE", raw, (value,), "NEW_LEVEL")
                else:
                    candidate = numeric
                    slot = Slot("STEP_REJECTED", raw, reason="STEP_REJECTED")
                if slot.accepted:
                    reference, candidate = numeric, None
        vix[m] = slot
    return Prefix(session, minute, version, bars, vix, tuple(audit))


def input_digest(prefix):
    session = prefix.session
    lines = ["IRACS-INPUT-DIGEST-1", f"CONTRACT|{prefix.version}", f"DATE|{session.day}",
             f"T|{clock_text(prefix.clock)}",
             "ELIGIBILITY|" + ("ELIGIBLE" if session.eligible else "INELIGIBLE_EARLY_CLOSE"),
             "SOURCE|" + ("PRESENT" if session.source_status == "AVAILABLE" else "MISSING")]
    for minute, slot in prefix.bars.items():
        values = [decimal_text(v) for v in slot.accepted] if slot.accepted else [""] * 4
        lines.append("|".join(("BAR", clock_text(minute), slot.status, *values)))
    for minute, slot in prefix.vix.items():
        value = exact(slot.raw[0]) if slot.raw and slot.status != "DUPLICATE_CONFLICT" else None
        lines.append("|".join(("VIX", clock_text(minute), slot.status,
                               "" if value is None else decimal_text(value))))
    return hashlib.sha256(("\n".join(lines) + "\n").encode()).hexdigest()


def extract_raw(payload, *, source_audit=None):
    """Decode approved channels and optionally audit absent VIX outside inputDigest."""
    import json

    obj = json.loads(payload, parse_float=Decimal)
    market = obj["market_data"]
    if not isinstance(market, dict) or not isinstance(market["spx"], dict):
        raise ValueError("market_data and market_data.spx must be objects")
    candles = market["spx"]["candles_5m"]
    if not isinstance(candles, list) or any(not isinstance(row, dict) for row in candles):
        raise ValueError("market_data.spx.candles_5m must be an array of objects")

    absent_vix = "other_indexes_history" not in market
    history = [] if absent_vix else market["other_indexes_history"]
    if not isinstance(history, list) or any(not isinstance(row, dict) for row in history):
        raise ValueError("market_data.other_indexes_history must be an array of objects")
    if absent_vix and source_audit is not None:
        source_audit.append("VIX_CHANNEL_ABSENT")

    bars = [{"time": row.get("t"), **{key: row.get(key) for key in ("o", "h", "l", "c")}}
            for row in candles]
    vix = [{"time": row.get("time"), "vix": row.get("vix")} for row in history]
    return bars, vix
