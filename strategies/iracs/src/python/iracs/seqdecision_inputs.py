"""Outcome-free adapters and exact predictor state for IR011 policies."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, time
from decimal import Decimal, InvalidOperation
from fractions import Fraction
import re
from typing import Any, Mapping


HORIZONS = (15, 30, 60, 120)
QUANTILE_LEVELS = {15: 90, 30: 80, 60: 90, 120: 90}
GEOMETRY_UNPRICEABLE = "GEOMETRY_UNPRICEABLE"
DATA_MISSING_OR_CLOSED = "DATA_MISSING_OR_CLOSED"
NO_SUPPORT_POOL = "NO_SUPPORT_POOL"
NO_SUPPORT_NEIGHBOURS = "NO_SUPPORT_NEIGHBOURS"
PREDICTION_UNKNOWN = "PREDICTION_UNKNOWN"
EVOLUTION_UNAVAILABLE = "EVOLUTION_UNAVAILABLE"


def _decimal(value: Any, name: str) -> Decimal:
    if isinstance(value, float):
        raise TypeError(f"binary float is forbidden for {name}")
    try:
        result = value if isinstance(value, Decimal) else Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"invalid exact decimal for {name}") from exc
    if not result.is_finite():
        raise ValueError(f"non-finite decimal for {name}")
    return result


@dataclass(frozen=True, order=True)
class NeighborIdentity:
    historical_date: str
    historical_clock: str
    input_digest: str

    @property
    def key(self) -> tuple[str, str]:
        return self.historical_date, self.historical_clock


@dataclass(frozen=True)
class ClockState:
    day: str
    clock: str
    side: str
    predictor: str
    session_valid: bool
    geometry_state: str
    spot: Decimal | None
    isd: Decimal | None
    estimate_status: str
    estimate_reason: str | None
    causal_available: bool
    n: int | None
    joint_pass_count: int | None
    marginal_pass_counts: Mapping[int, int]
    quantiles_bp: Mapping[tuple[int, int], Decimal]
    selected_neighbors: tuple[NeighborIdentity, ...]
    quantiles_complete: bool
    quantile_missing_permitted: bool = False

    @property
    def taxonomy_state(self) -> str | None:
        """First applicable registered outcome-free state, in protocol order."""
        if not self.session_valid:
            return DATA_MISSING_OR_CLOSED
        if self.geometry_state != "VALID":
            return GEOMETRY_UNPRICEABLE
        if self.estimate_status == NO_SUPPORT_POOL:
            return NO_SUPPORT_POOL
        if self.estimate_status == NO_SUPPORT_NEIGHBOURS:
            return NO_SUPPORT_NEIGHBOURS
        if self.estimate_status != "ESTIMATED":
            return PREDICTION_UNKNOWN
        return None

    @property
    def geometry_valid(self) -> bool:
        return self.session_valid and self.geometry_state == "VALID"

    @property
    def isdbp(self) -> Fraction:
        if not self.geometry_valid or self.spot is None or self.isd is None or self.spot <= 0:
            raise ValueError("ISDbp requires valid geometry and positive spot")
        return Fraction(self.isd) * 10_000 / Fraction(self.spot)


def adapt_clock_state(
    *, day: str, clock: str, side: str, predictor: str,
    geometry: Mapping[str, Any], prediction: Mapping[str, Any] | None,
) -> ClockState:
    """Join one geometry and one predictor record without opening outcomes."""
    date.fromisoformat(day)
    time.fromisoformat(clock)
    if side not in {"PCS", "CCS"}:
        raise ValueError("side must be PCS or CCS")
    if predictor not in {"R0", "REF", "RALL"}:
        raise ValueError("predictor is not in the registered plug-in set")
    session_valid = bool(geometry.get("session_valid", True))
    geo_state = str(geometry.get("state", "MISSING"))
    spot = _decimal(geometry["spot"], "spot") if geometry.get("spot") is not None else None
    isd = _decimal(geometry["ISD"], "ISD") if geometry.get("ISD") is not None else None
    if geo_state == "VALID" and (spot is None or isd is None or spot <= 0 or isd <= 0):
        raise ValueError("VALID geometry requires positive exact spot and ISD")

    pred = prediction or {}
    est_status = str(pred.get("normalizedEstimateStatus", pred.get("status", "MISSING")))
    reason = pred.get("reason")
    n = pred.get("n")
    joint = pred.get("J", pred.get("jointPassCount"))
    marginal_raw = pred.get("marginalPassingCounts", pred.get("marginalPassCounts", {}))
    quantile_raw = pred.get("quantilesBp", pred.get("quantiles", {}))
    if est_status == "ESTIMATED":
        if not isinstance(n, int) or isinstance(n, bool) or n <= 0:
            raise ValueError("ESTIMATED record requires positive integer n")
        if not isinstance(joint, int) or isinstance(joint, bool) or not 0 <= joint <= n:
            raise ValueError("ESTIMATED record requires integer J in [0,n]")
    marginal: dict[int, int] = {}
    for horizon in HORIZONS:
        value = marginal_raw.get(horizon, marginal_raw.get(f"H{horizon}",
                                  marginal_raw.get(f"m{horizon}")))
        if value is None:
            continue
        if not isinstance(value, int) or isinstance(value, bool) or not 0 <= value <= (n or 0):
            raise ValueError(f"invalid marginal pass count at H{horizon}")
        marginal[horizon] = value

    quantiles: dict[tuple[int, int], Decimal] = {}
    for key, value in quantile_raw.items():
        if isinstance(key, str):
            numbers = [int(part) for part in re.findall(r"\d+", key)]
            if len(numbers) == 1 and isinstance(value, Mapping):
                horizon = numbers[0]
                if horizon not in HORIZONS:
                    raise ValueError(f"unregistered quantile horizon in key: {key}")
                for probability_key, probability_value in value.items():
                    probability_digits = [int(part) for part in re.findall(r"\d+", str(probability_key))]
                    if len(probability_digits) != 1 or probability_digits[0] not in {80, 90}:
                        raise ValueError(f"unregistered quantile probability in key: {probability_key}")
                    pair = (probability_digits[0], horizon)
                    if pair in quantiles:
                        raise ValueError(f"duplicate exact quantile record: {pair}")
                    quantiles[pair] = _decimal(probability_value, f"Q({pair[0]},{horizon})")
                continue
            if len(numbers) != 2:
                raise ValueError(f"invalid quantile key: {key}")
            level = next((number for number in numbers if number in {80, 90}), None)
            horizon = next((number for number in numbers if number in HORIZONS), None)
            if level is None or horizon is None:
                raise ValueError(f"unregistered exact quantile key: {key}")
        else:
            if not isinstance(key, (tuple, list)) or len(key) != 2:
                raise ValueError(f"invalid exact quantile key: {key}")
            level, horizon = int(key[0]), int(key[1])
        if level not in {80, 90} or horizon not in HORIZONS:
            raise ValueError(f"unregistered exact quantile key: {key}")
        if (level, horizon) in quantiles:
            raise ValueError(f"duplicate exact quantile record: {(level, horizon)}")
        quantiles[(level, horizon)] = _decimal(value, f"Q({level},{horizon})")
    required = {(QUANTILE_LEVELS[h], h) for h in HORIZONS}
    quantiles_complete = required.issubset(quantiles)
    missing_permitted = pred.get("quantileMissingPermitted", False)
    if type(missing_permitted) is not bool:
        raise ValueError("quantileMissingPermitted must be a boolean schema declaration")

    neighbors = []
    seen: dict[tuple[str, str], str] = {}
    for item in pred.get("selectedNeighborIdentity", pred.get("selectedPathIdentities", [])):
        hist_day = str(item.get("date", item.get("historical_date", item.get("historicalDate"))))
        hist_clock = str(item.get("clock", item.get("historical_clock", item.get("historicalClock"))))
        date.fromisoformat(hist_day)
        time.fromisoformat(hist_clock)
        digest = str(item.get("inputDigest", item.get("input_digest", "")))
        if len(digest) != 64 or any(ch not in "0123456789abcdef" for ch in digest):
            raise ValueError("selected path inputDigest must be lowercase SHA-256 hex")
        key = (hist_day, hist_clock)
        if key in seen:
            if seen[key] != digest:
                raise ValueError("same selected path identity has conflicting inputDigest")
            raise ValueError("duplicate selected path identity")
        seen[key] = digest
        neighbors.append(NeighborIdentity(hist_day, hist_clock, digest))
    if est_status == "ESTIMATED" and len(neighbors) != n:
        raise ValueError("selected path identity count must equal n")
    return ClockState(
        day=day, clock=clock, side=side, predictor=predictor,
        session_valid=session_valid, geometry_state=geo_state, spot=spot, isd=isd,
        estimate_status=est_status, estimate_reason=reason,
        causal_available=bool(pred.get("causalAvailable", pred.get("causal_available", False))),
        n=n, joint_pass_count=joint, marginal_pass_counts=marginal,
        quantiles_bp=quantiles, selected_neighbors=tuple(neighbors),
        quantiles_complete=quantiles_complete,
        quantile_missing_permitted=missing_permitted,
    )


def missing_clock_state(day: str, clock: str, side: str, predictor: str) -> ClockState:
    return ClockState(day, clock, side, predictor, False, "MISSING", None, None,
                      "MISSING", "DATA_MISSING_OR_CLOSED", False, None, None,
                      {}, {}, (), False)

