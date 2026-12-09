"""L2-SUPPORT consumes validity states only. It has no price-bearing schema."""
from dataclasses import dataclass

from .calendar import CLOCKS, Session
from .data import DELAY, PRIMARY

VERSION = "IRACS-SUPPORT-0.1"
HORIZONS = ("H15", "H30", "H60", "H120", "UNTIL_1545")
SLOT_STATUS = {"AVAILABLE", "BAR_INVALID", "BAR_MISSING", "DUPLICATE_CONFLICT"}


@dataclass(frozen=True)
class Validity:
    session: Session
    version: str
    slots: dict


def project(prefix):
    if prefix.clock != prefix.session.close:
        raise ValueError("projection requires the complete scheduled slot grid")
    return {"schema": VERSION, "day": prefix.session.day, "close": prefix.session.close,
            "source": prefix.session.source_status, "contract": prefix.version,
            "slots": [[m, slot.status] for m, slot in prefix.bars.items()]}


def read_validity(obj, allowed_dates):
    if type(obj) is not dict or set(obj) != {"schema", "day", "close", "source", "contract", "slots"}:
        raise ValueError("unknown validity fields")
    if obj["schema"] != VERSION or obj["day"] not in allowed_dates or obj["contract"] not in (PRIMARY, DELAY):
        raise ValueError("unsupported projection identity")
    session = Session(obj["day"], obj["close"], obj["source"])
    if type(obj["slots"]) is not list:
        raise ValueError("invalid slot grid")
    slots = {}
    for pair in obj["slots"]:
        if type(pair) is not list or len(pair) != 2 or type(pair[0]) is not int or type(pair[1]) is not str:
            raise ValueError("invalid or price-bearing slot")
        m, status = pair
        if m in slots or status not in SLOT_STATUS:
            raise ValueError("duplicate slot or unsupported state")
        slots[m] = status
    if tuple(slots) != tuple(range(575, session.close + 1, 5)):
        raise ValueError("incomplete or unordered slot grid")
    if session.source_status != "AVAILABLE" and any(s != "BAR_MISSING" for s in slots.values()):
        raise ValueError("inconsistent missing source")
    return Validity(session, obj["contract"], slots)


def build(validity, minute):
    if minute not in CLOCKS:
        raise ValueError("unscheduled decision clock")
    anchor = validity.slots.get(minute) == "AVAILABLE"
    horizons = {}
    for name, end in zip(HORIZONS, (minute + 15, minute + 30, minute + 60, minute + 120, 945)):
        required = tuple(range(minute + 5, end + 1, 5))
        absent = [m for m in required if validity.slots.get(m) != "AVAILABLE"]
        count = len(required) - len(absent)
        if end > validity.session.close or minute >= validity.session.close:
            state = "NOT_APPLICABLE"
        elif not anchor or not count:
            state = "UNKNOWN"
        elif absent:
            state = "PARTIAL"
        else:
            state = "COMPLETE"
        horizons[name] = {"expected": len(required), "valid": count, "missing": absent, "state": state}
    return {"schema": VERSION, "day": validity.session.day, "minute": minute, "contract": validity.version,
            "session_close": validity.session.close,
            "anchor_valid": anchor, "horizons": horizons,
            "joint_primary": all(horizons[h]["state"] == "COMPLETE" for h in HORIZONS[:4])}
