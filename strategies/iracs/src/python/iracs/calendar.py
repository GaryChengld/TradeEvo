"""Authorized session identities and the regular decision grid."""
from dataclasses import dataclass
from datetime import date, datetime, time
import hashlib
from pathlib import Path
import json
from zoneinfo import ZoneInfo

CLOCKS = tuple(range(600, 720, 5))
WALL_ZONE = "America/New_York"
AUTHORIZED_DIGEST = "c9663ba89908304fee6288cc2c06011cbfe41a529431667e3677b5cd6c2dda3f"


def clock_text(minute):
    return f"{minute // 60:02d}:{minute % 60:02d}"


def exchange_time(day, minute, zone=None):
    zone = zone if zone is not None else ZoneInfo(WALL_ZONE)
    if getattr(zone, "key", None) != WALL_ZONE:
        raise ValueError("expected America/New_York zone rules")
    return datetime.combine(date.fromisoformat(day), time(minute // 60, minute % 60), zone)


def check_dates(dates):
    if tuple(sorted(set(dates))) != tuple(dates):
        raise ValueError("calendar must be sorted and unique")
    if any(date.fromisoformat(day).isoformat() != day for day in dates):
        raise ValueError("noncanonical date")
    return tuple(dates)


def authorized_calendar(contract: Path):
    obj = json.loads(contract.read_text(encoding="utf-8"))
    if set(obj) != {"schema", "zone", "dates"} or obj["schema"] != "IRACS-CALENDAR-0.1" or obj["zone"] != WALL_ZONE:
        raise ValueError("unexpected calendar contract")
    dates = check_dates(obj["dates"])
    digest = hashlib.sha256(("\n".join(dates) + "\n").encode()).hexdigest()
    if len(dates) != 148 or digest != AUTHORIZED_DIGEST:
        raise ValueError("unauthorized calendar")
    return dates


@dataclass(frozen=True)
class Session:
    day: str
    close: int = 960
    source_status: str = "AVAILABLE"

    def __post_init__(self):
        check_dates((self.day,))
        if type(self.close) is not int or not 575 <= self.close <= 960 or self.close % 5:
            raise ValueError("invalid regular-session cutoff")
        if self.source_status not in ("AVAILABLE", "SOURCE_FILE_MISSING"):
            raise ValueError("invalid source status")

    @property
    def eligible(self):
        return self.close == 960

    def scheduled(self, zone=None):
        for minute in CLOCKS:
            yield (self.day, minute, exchange_time(self.day, minute, zone).isoformat(),
                   "ELIGIBLE" if self.eligible else "INELIGIBLE_EARLY_CLOSE",
                   self.source_status)


def validate_source_identity(day, authorized_dates, source_name, expected_sha, payload):
    """Trusted provisioning checks source bytes. Downstream functions never receive this hash."""
    if day not in authorized_dates or source_name != f"{day}.json":
        raise ValueError("unauthorized source identity")
    if payload is None:
        return "SOURCE_FILE_MISSING", None
    if hashlib.sha256(payload).hexdigest() != expected_sha:
        raise ValueError("source hash mismatch")
    obj = json.loads(payload)
    if obj["timestamp"][:10] != day:
        raise ValueError("source date mismatch")
    return "AVAILABLE", expected_sha
