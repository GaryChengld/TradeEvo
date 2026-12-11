"""IR011-S3-B1 exact arithmetic for derived risk counts and quantile witnesses.

Only exact rational arithmetic is used. Binary floats are rejected as inputs and never used as
fallback. Pure functions: no file access.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction
import re
from typing import Any, Mapping, Sequence

from .seqdecision_policy import LIMITS

HORIZONS = (15, 30, 60, 120)
QUANTILE_LEVELS = {15: 90, 30: 80, 60: 90, 120: 90}
_DECIMAL_TEXT = re.compile(r"^-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]{1,3})?$")
BP_RELATIVE_TOLERANCE = Fraction(1, 10 ** 12)


class ExactError(ValueError):
    """Exactness, type or completeness violation. The run must stop."""


def exact_decimal(text: Any, name: str) -> Fraction:
    if type(text) is not str or not _DECIMAL_TEXT.fullmatch(text):
        raise ExactError(f"{name} must be exact decimal text (floats and other types are rejected)")
    return Fraction(Decimal(text))


@dataclass(frozen=True)
class PathValue:
    """One released historical selected path: exact anchor and exact MAE at the four gate horizons."""
    day: str
    minute: str
    side: str
    anchor: Fraction
    mae: Mapping[int, Fraction]
    joint: str | None = None


def path_passes(mae: Fraction, anchor: Fraction, spot: Fraction, isd: Fraction, limit: Fraction) -> bool:
    """MAE_i,h * S_current <= a_h * ISD_current * S_i (exact, inclusive)."""
    if anchor <= 0 or spot <= 0 or isd <= 0 or mae < 0:
        raise ExactError("anchor, spot and ISD must be positive and MAE nonnegative")
    return mae * spot <= limit * isd * anchor


def derive_counts(paths: Sequence[PathValue], spot: Fraction, isd: Fraction,
                  expected_n: int) -> tuple[int, dict[int, int], int]:
    """Return (n, {h: m_h}, J). The path count must equal the registered selected count."""
    if len(paths) != expected_n or expected_n <= 0:
        raise ExactError("selected-path count differs from the registered n")
    limits = {h: Fraction(LIMITS[h]) for h in HORIZONS}
    marginal = {h: 0 for h in HORIZONS}
    joint = 0
    for path in paths:
        if set(path.mae) != set(HORIZONS):
            raise ExactError("a selected path lacks one of the four gate horizons")
        flags = [path_passes(path.mae[h], path.anchor, spot, isd, limits[h]) for h in HORIZONS]
        for h, flag in zip(HORIZONS, flags):
            marginal[h] += int(flag)
        joint += int(all(flags))
    return expected_n, marginal, joint


def exact_q(mae: Fraction, anchor: Fraction) -> Fraction:
    """Q in basis points = MAE / anchor x 10000 as an exact rational (may not terminate as a decimal)."""
    if anchor <= 0 or mae < 0:
        raise ExactError("anchor must be positive and MAE nonnegative")
    return mae * 10_000 / anchor


def terminates_as_decimal(value: Fraction) -> bool:
    d = value.denominator
    for p in (2, 5):
        while d % p == 0:
            d //= p
    return d == 1


def required_rank(level: int, n: int) -> int:
    return (level * (n + 1) + 99) // 100


def witness_check(level: int, entries: Sequence[tuple[tuple[str, str, str], Fraction]],
                  stored: Mapping[str, Any]) -> dict[str, Any]:
    """Compare a sealed quantile witness with the exact ordering. Never replaces the witness.

    entries: (selected path identity, exact Q) in selection order. stored: the sealed level record with
    rank, state, path, bp. Returns a status and the exact order-statistic value.
    """
    n = len(entries)
    k = required_rank(level, n)
    if k > n:
        ok = stored.get("state") == "UNKNOWN" and stored.get("path") is None and stored.get("bp") is None
        return {"status": "CONSISTENT_UNSUPPORTED" if ok else "WITNESS_STATE_MISMATCH",
                "expected_rank": k, "exact_value": None}
    if stored.get("rank") != k:
        return {"status": "RANK_MISMATCH", "expected_rank": k, "exact_value": None}
    ordered = sorted(enumerate(entries), key=lambda item: (item[1][1], item[0]))
    target = ordered[k - 1][1][1]
    path = stored.get("path")
    witness = tuple(path) if isinstance(path, (list, tuple)) else None
    values = [q for ident, q in entries if ident == witness]
    if stored.get("state") != "SUPPORTED" or len(values) != 1:
        return {"status": "WITNESS_NOT_IN_SELECTED_SET", "expected_rank": k, "exact_value": _fx(target)}
    if values[0] != target:
        return {"status": "ORDER_MISMATCH", "expected_rank": k, "exact_value": _fx(target),
                "witness_value": _fx(values[0])}
    try:
        bp = exact_decimal(stored.get("bp"), "stored bp")
    except ExactError:
        return {"status": "BP_UNPARSEABLE", "expected_rank": k, "exact_value": _fx(target)}
    if abs(bp - target) > target * BP_RELATIVE_TOLERANCE:
        return {"status": "BP_INCONSISTENT", "expected_rank": k, "exact_value": _fx(target)}
    return {"status": "CONSISTENT", "expected_rank": k, "exact_value": _fx(target),
            "terminating_decimal": terminates_as_decimal(target)}


def _fx(value: Fraction) -> str:
    return f"{value.numerator}/{value.denominator}"
