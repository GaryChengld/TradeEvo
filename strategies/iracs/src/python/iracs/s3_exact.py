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
    """Q in basis points = MAE x 10000 / anchor as an exact rational (SD-STA-1; may not terminate as a decimal).

    Built from integers with the Fraction constructor: no rounded division and no binary float.
    """
    if anchor <= 0 or mae < 0:
        raise ExactError("anchor must be positive and MAE nonnegative")
    return Fraction(mae.numerator * 10_000 * anchor.denominator, mae.denominator * anchor.numerator)


def terminates_as_decimal(value: Fraction) -> bool:
    d = value.denominator
    for p in (2, 5):
        while d % p == 0:
            d //= p
    return d == 1


def required_rank(level: int, n: int) -> int:
    return (level * (n + 1) + 99) // 100


VALID, LOCAL_ABSENCE, INTEGRITY = "VALID", "LOCAL_ABSENCE", "INTEGRITY_VIOLATION"
STATUS_CLASS = {"CONSISTENT": VALID, "CONSISTENT_UNSUPPORTED": LOCAL_ABSENCE, "ORDER_MISMATCH": LOCAL_ABSENCE,
                "RANK_MISMATCH": INTEGRITY, "WITNESS_NOT_IN_SELECTED_SET": INTEGRITY,
                "WITNESS_STATE_MISMATCH": INTEGRITY, "WITNESS_VALUE_MISMATCH": INTEGRITY, "JOINT_MISMATCH": INTEGRITY}


def bp_diagnostic(stored_bp: Any, target: Fraction) -> str:
    """Rounded or float basis-point text versus the exact Q. Diagnostic only (SD-STA-1): never decides."""
    try:
        bp = exact_decimal(stored_bp, "stored bp")
    except ExactError:
        return "UNPARSEABLE"
    return "MATCH" if abs(bp - target) <= target * BP_RELATIVE_TOLERANCE else "MISMATCH"


def witness_check(level: int, entries: Sequence[tuple[tuple[str, str, str], Fraction]],
                  stored: Mapping[str, Any]) -> dict[str, Any]:
    """Compare a sealed quantile witness with the exact ordering (SD-STA-1 a, b, e). Never replaces the witness.

    entries: (selected path identity, exact Q) in selection order. stored: the sealed level record. The result
    carries a status, its SD-STA-7 class and the exact order-statistic value. Equal exact values share an order
    statistic, so a witness is consistent when its exact value equals the exact value at the registered rank,
    whichever tied path the producer picked.
    """
    n = len(entries)
    k = required_rank(level, n)

    def out(status: str, target: Fraction | None = None, **extra: Any) -> dict[str, Any]:
        return {"status": status, "class": STATUS_CLASS[status], "expected_rank": k,
                "exact_value": None if target is None else _fx(target), **extra}
    if k > n:
        ok = stored.get("state") == "UNKNOWN" and stored.get("path") is None and stored.get("bp") is None
        return out("CONSISTENT_UNSUPPORTED" if ok else "WITNESS_STATE_MISMATCH")
    if stored.get("rank") != k:
        return out("RANK_MISMATCH")
    ordered = sorted(enumerate(entries), key=lambda item: (item[1][1], item[0]))
    target = ordered[k - 1][1][1]
    path = stored.get("path")
    witness = tuple(path) if isinstance(path, (list, tuple)) else None
    values = [q for ident, q in entries if ident == witness]
    if stored.get("state") != "SUPPORTED" or len(values) != 1:
        return out("WITNESS_NOT_IN_SELECTED_SET", target)
    if values[0] != target:
        return out("ORDER_MISMATCH", target, witness_value=_fx(values[0]))
    return out("CONSISTENT", target, terminating_decimal=terminates_as_decimal(target),
               bp_diagnostic=bp_diagnostic(stored.get("bp"), target),
               tie_width=sum(1 for _i, (_ident, q) in enumerate(entries) if q == target))


def _fx(value: Fraction) -> str:
    return f"{value.numerator}/{value.denominator}"
