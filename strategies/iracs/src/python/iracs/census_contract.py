"""Typed effective configuration and matching-role inputs."""
from dataclasses import dataclass
from math import isfinite

from .calendar import CLOCKS
from .features import MODELS, VERSION
from .matching import LIMITS, PROFILES

AVAILABILITY = "IRACS-AVAILABILITY-MARK-0.2"
REPRESENTATION = "IRACS-REPRESENTATION-0.2-BP-ORDER"
FAMILIES = {"ALL": tuple(MODELS), "R0_REF": ("R0", "REF"), "R1_R0": ("R1", "R0"),
            "R2_R1": ("R2", "R1")}
FEATURE_NAMES = ("TimeOfDay", "VIXLevel", "Range15m", "Range30m", "SessionLocationObserved",
                 "Displacement15m", "Displacement30m", "Segment1", "Segment2", "Segment3",
                 "B1", "B2", "RangeEvolution", "MinutesSinceHigh", "MinutesSinceLow",
                 "HighExtension15m", "LowExtension15m")


def configuration():
    return {"schema": "IRACS-SUPPORT-CONFIG-0.1", "models": list(MODELS), "pools": ["SHARED", "OWN"],
            "profiles": {p: list(values) for p, values in PROFILES.items()},
            "limits": ["0.75", "1.00", "1.25"], "families": {k: list(v) for k, v in FAMILIES.items()},
            "shared_required": "R2", "representation": REPRESENTATION}


def validate_config(value):
    if value not in (configuration(), delay_configuration(), validation_configuration(),
                     forecast_configuration(validation_configuration()),forecast_configuration(delay_configuration())):
        raise ValueError("effective census configuration does not match the frozen matrix")
    return value


def delay_configuration():
    return {**configuration(), "profiles": {"B": list(PROFILES["B"])}, "limits": ["1.00"]}


def validation_configuration():
    return {**configuration(), "profiles": {"B": list(PROFILES["B"])}}


def forecast_configuration(value):
    return {**value,"pools":["SHARED"]}


def digest(value):
    if type(value) is not str or len(value) != 64 or any(c not in "0123456789abcdef" for c in value):
        raise ValueError("invalid SHA-256 identity")
    return value


FEATURE_KEYS = {"schema", "day", "minute", "contract", "inputDigest", "eligible", "source_present", "anchor",
                "opening_complete", "history_complete", "missing_slots", "required_vix_time", "actual_vix_time",
                "raw", "representation", "intermediate_missing", "feature_reasons", "ready"}


@dataclass(frozen=True)
class MatchingFeatures:
    day: str
    minute: int
    version: str
    digest: str
    eligible: bool
    source_present: bool
    anchor: str | None
    opening_complete: bool
    history_complete: bool
    representation: dict

    def ready(self, model):
        return (self.eligible and self.source_present and self.anchor is not None and
                all(self.representation[name] is not None for group in MODELS[model] for name in group))


def decode(row):
    if set(row) != FEATURE_KEYS or row["schema"] != VERSION or type(row["minute"]) is not int:
        raise ValueError("invalid L1 fields")
    if any(type(row[key]) is not bool for key in ("eligible", "source_present", "opening_complete", "history_complete")):
        raise ValueError("invalid L1 state")
    anchor = row["anchor"]
    if anchor is not None and (type(anchor) is not str or not isfinite(float(anchor)) or float(anchor) <= 0):
        raise ValueError("invalid L1 anchor")
    if set(row["representation"]) != set(FEATURE_NAMES) or set(row["raw"]) != set(FEATURE_NAMES):
        raise ValueError("invalid L1 feature set")
    if any(type(v) not in (int, str, type(None)) for v in row["raw"].values()):
        raise ValueError("invalid nested raw feature value")
    if (not all(type(i) is int for i in row["missing_slots"])
            or not all(type(v) is int for v in row["intermediate_missing"].values())
            or not all(type(k) is str and type(v) is str for k, v in row["feature_reasons"].items())
            or type(row["required_vix_time"]) is not int
            or type(row["actual_vix_time"]) not in (type(None), int)):
        raise ValueError("invalid L1 diagnostics")
    representation = {}
    for key, value in row["representation"].items():
        if value is not None and (type(value) is not str or not isfinite(float(value))):
            raise ValueError("invalid feature representation")
        representation[key] = None if value is None else float(value)
    result = MatchingFeatures(row["day"], row["minute"], row["contract"], digest(row["inputDigest"]),
                              row["eligible"], row["source_present"], anchor, row["opening_complete"],
                              row["history_complete"], representation)
    if set(row["ready"]) != set(MODELS) or any(type(v) is not bool or v != result.ready(k)
                                             for k, v in row["ready"].items()):
        raise ValueError("inconsistent model readiness")
    return result


def validate_features(rows, day, contract):
    if [row.get("minute") for row in rows] != list(CLOCKS):
        raise ValueError("L1 must cover the exact clock grid")
    if any(row["day"] != day or row["contract"] != contract for row in rows):
        raise ValueError("L1 identity mismatch")
    return [decode(row) for row in rows]


def decision_keys(config):
    return [(model, pool, profile, str(float(limit))) for pool in config["pools"]
            for model in config["models"] for profile in sorted(config["profiles"]) for limit in config["limits"]]


def validate_availability(rows, day, config):
    keys = decision_keys(config)
    if [r["minute"] for r in rows] != list(CLOCKS):
        raise ValueError("availability must cover the exact decision grid")
    for row in rows:
        if (set(row) != {"schema", "day", "minute", "inputDigest", "opening_complete", "availability"}
                or row["schema"] != AVAILABILITY or row["day"] != day
                or type(row["opening_complete"]) is not bool):
            raise ValueError("invalid availability identity")
        digest(row["inputDigest"])
        if [tuple(d[k] for k in ("model", "pool", "profile", "limit")) for d in row["availability"]] != keys:
            raise ValueError("availability decisions do not match effective configuration")
