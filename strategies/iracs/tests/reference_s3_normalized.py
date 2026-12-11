"""Independent reference for the S3-B1 derived counts and quantile ordering.

Written from the owner text only (D1/D2 and section 2 of the S3-B1 task). It uses integer
mantissa/scale arithmetic and cross multiplication. It imports nothing from the iracs package and does
not use Fraction or Decimal.
"""

from __future__ import annotations

from functools import cmp_to_key
import re

_TEXT = re.compile(r"^(0|[1-9][0-9]*)(?:\.([0-9]+))?$")
LIMITS = {15: "0.40", 30: "0.50", 60: "0.80", 120: "1.00"}
HORIZONS = (15, 30, 60, 120)


def parse(text: str) -> tuple[int, int]:
    """Nonnegative plain decimal text -> (mantissa, scale), value = mantissa / 10**scale."""
    match = _TEXT.fullmatch(text)
    if not match:
        raise ValueError("not a plain nonnegative decimal")
    frac = match.group(2) or ""
    return int(match.group(1) + frac), len(frac)


def mul(a, b):
    return a[0] * b[0], a[1] + b[1]


def le(a, b) -> bool:
    return a[0] * 10 ** b[1] <= b[0] * 10 ** a[1]


def cmp(a, b) -> int:
    left, right = a[0] * 10 ** b[1], b[0] * 10 ** a[1]
    return (left > right) - (left < right)


def passes(mae: str, anchor: str, spot: str, isd: str, limit: str) -> bool:
    lhs = mul(parse(mae), parse(spot))
    rhs = mul(mul(parse(limit), parse(isd)), parse(anchor))
    return le(lhs, rhs)


def counts(paths, spot: str, isd: str):
    """paths: list of {"anchor": text, "mae": {15: text, ...}}. Returns (n, {h: m_h}, J)."""
    m = {h: 0 for h in HORIZONS}
    joint = 0
    for path in paths:
        flags = [passes(path["mae"][h], path["anchor"], spot, isd, LIMITS[h]) for h in HORIZONS]
        for h, flag in zip(HORIZONS, flags):
            m[h] += flag
        joint += all(flags)
    return len(paths), m, joint


def order_statistic_index(paths, horizon: int, level: int) -> tuple[int, int, int]:
    """Return (rank k, index of the k-th smallest exact Q, number of paths tied with it). Stable by index."""
    n = len(paths)
    k = (level * (n + 1) + 99) // 100

    def compare(i, j):
        # Q_i < Q_j  <=>  mae_i * anchor_j < mae_j * anchor_i
        a = mul(parse(paths[i]["mae"][horizon]), parse(paths[j]["anchor"]))
        b = mul(parse(paths[j]["mae"][horizon]), parse(paths[i]["anchor"]))
        return cmp(a, b) or (i > j) - (i < j)

    ranked = sorted(range(n), key=cmp_to_key(compare))
    pivot = ranked[k - 1]
    ties = sum(1 for i in range(n) if cmp(
        mul(parse(paths[i]["mae"][horizon]), parse(paths[pivot]["anchor"])),
        mul(parse(paths[pivot]["mae"][horizon]), parse(paths[i]["anchor"]))) == 0)
    return k, pivot, ties
