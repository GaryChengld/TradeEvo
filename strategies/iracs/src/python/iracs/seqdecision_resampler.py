"""IRACS-JDMB-1 joint date-level moving-block index generation."""

from __future__ import annotations

from hashlib import sha256
from math import ceil
from typing import Callable, Iterable

from .seqdecision_protocol import METHOD_ID, PROTOCOL_FAMILY, canonical_json_bytes


def calendar_hash(ordered_dates: Iterable[str]) -> str:
    dates = tuple(ordered_dates)
    if not dates or dates != tuple(sorted(set(dates))):
        raise ValueError("calendar must be nonempty, unique, and ascending")
    data = ("\n".join(dates) + "\n").encode("utf-8")
    return sha256(data).hexdigest()


def stream_identity(protocol_core_hash: str, tier: str, comparison_id: str,
                    population_id: str, ordered_dates: Iterable[str],
                    block_length: int, n_draws: int = 10_000) -> tuple[str, dict]:
    if tier not in {"EXPLORATORY", "CONFIRMATORY", "SYNTHETIC"}:
        raise ValueError("unknown stream tier")
    dates = tuple(ordered_dates)
    payload = {
        "family": PROTOCOL_FAMILY,
        "protocol_core_hash": protocol_core_hash,
        "tier": tier,
        "comparison_id": comparison_id,
        "population_id": population_id,
        "calendar_hash": calendar_hash(dates),
        "block_length": block_length,
        "n_draws": n_draws,
        "method_id": METHOD_ID,
    }
    stream_id = sha256(canonical_json_bytes(payload)).hexdigest()
    return stream_id, payload


def sampled_block_start(stream_id: bytes, draw: int, block_number: int,
                        n: int, block_length: int,
                        digest: Callable[[bytes], bytes] = lambda b: sha256(b).digest()) -> int:
    """Return the one-based uniform start using the normative 64-bit rejection rule."""
    if len(stream_id) != 32:
        raise ValueError("stream_id must contain 32 bytes")
    if n < block_length or block_length < 1:
        raise ValueError("calendar size must be at least the positive block length")
    if not 0 <= draw < 2**64 or not 0 <= block_number < 2**32:
        raise ValueError("draw/block counter is out of range")
    choices = n - block_length + 1
    limit = (2**64 // choices) * choices
    for attempt in range(64):
        if attempt >= 2**32:
            raise ValueError("attempt counter is out of range")
        digest_bytes = digest(stream_id + draw.to_bytes(8, "big") +
                              block_number.to_bytes(4, "big") + attempt.to_bytes(4, "big"))
        if len(digest_bytes) < 8:
            raise ValueError("digest function returned fewer than eight bytes")
        value = int.from_bytes(digest_bytes[:8], "big")
        if value < limit:
            return 1 + value % choices
    raise RuntimeError("IRACS-JDMB-1 rejection sampling exceeded 64 attempts")


def draw_indices(n: int, block_length: int, stream_id_hex: str,
                 n_draws: int = 10_000) -> tuple[tuple[int, ...], ...]:
    if n < block_length or block_length not in {5, 10}:
        raise ValueError("registered block length must be 5 or 10 and N >= block length")
    if n_draws != 10_000:
        raise ValueError("registered draw count is exactly 10,000")
    try:
        stream = bytes.fromhex(stream_id_hex)
    except ValueError as exc:
        raise ValueError("stream identity must be lowercase SHA-256 hex") from exc
    if len(stream) != 32 or stream.hex() != stream_id_hex:
        raise ValueError("stream identity must be canonical lowercase SHA-256 hex")
    block_count = ceil(n / block_length)
    all_draws = []
    for r in range(n_draws):
        sequence: list[int] = []
        for j in range(block_count):
            start = sampled_block_start(stream, r, j, n, block_length) - 1
            sequence.extend(range(start, start + block_length))
        all_draws.append(tuple(sequence[:n]))
    if len(all_draws) != n_draws:
        raise RuntimeError("registered draw was lost")
    return tuple(all_draws)


def order_statistic_rank(tail_numerator: int, tail_denominator: int,
                         n_draws: int = 10_000) -> int:
    if n_draws != 10_000:
        raise ValueError("registered draw count is exactly 10,000")
    numerator = tail_numerator * (n_draws + 1)
    return (numerator + tail_denominator - 1) // tail_denominator


def interval_from_all_draws(values: Iterable, lower_rank: int, upper_rank: int) -> dict:
    items = tuple(values)
    if len(items) != 10_000:
        raise ValueError("all 10,000 registered draws must be retained")
    if any(value is None for value in items):
        return {"status": "UNDEFINED", "interval": None, "draw_count": len(items)}
    ordered = sorted(items)
    if not (1 <= lower_rank <= upper_rank <= len(ordered)):
        raise ValueError("order-statistic rank is out of range")
    return {"status": "DEFINED", "interval": (ordered[lower_rank - 1], ordered[upper_rank - 1]),
            "draw_count": len(items)}

