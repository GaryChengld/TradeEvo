"""IR011-S3-B1 outcome-free reason-code mapping (owner decision D4).

Maps producer (state, reason) pairs of IRACS-PREDICTION-0.1 to the SD-STA-3 taxonomy. The table is
derived from the producer code (`matching.py`), not from outcomes. Anything not listed fails closed.

Producer semantics checked against `matching.py` (S3-B1 amendment pass): the producer tests, in this order,
validity (ERROR), eligibility (INELIGIBLE/EARLY_CLOSE), source presence (SOURCE_MISSING), anchor (NO_ANCHOR), model
feature readiness (FEATURE_UNAVAILABLE), supported pool size (INSUFFICIENT_SUPPORTED_DATES), constant-feature
support (OUTSIDE_CONSTANT_SUPPORT: some pool feature has zero scale and the current value differs from it) and
comparable neighbours (INSUFFICIENT_COMPARABLE_DATES). So the last three reasons all occur only when the CURRENT
inputs are complete. The boolean below therefore means "current inputs expected complete"; it is never used alone:
the adapter cross-checks it against the released support record, and the registered supported-population flag
additionally requires a valid estimate (SD-EST-6, SD-EST-10).
"""

from __future__ import annotations

from .seqdecision_inputs import (DATA_MISSING_OR_CLOSED, NO_SUPPORT_NEIGHBOURS, NO_SUPPORT_POOL,
                                 PREDICTION_UNKNOWN)

MAPPING_ID = "IRACS-IR011-S3-REASON-MAP-2"
ESTIMATED = "ESTIMATED"


class ReasonCodeError(ValueError):
    """Unknown or inconsistent source state/reason pair."""


# (producer state, producer reason) -> (taxonomy state, current inputs expected complete)
REASON_MAP = {
    ("INELIGIBLE", "EARLY_CLOSE"): (DATA_MISSING_OR_CLOSED, False),
    ("UNKNOWN", "SOURCE_MISSING"): (DATA_MISSING_OR_CLOSED, False),
    ("UNKNOWN", "NO_ANCHOR"): (PREDICTION_UNKNOWN, False),
    ("UNKNOWN", "FEATURE_UNAVAILABLE"): (PREDICTION_UNKNOWN, False),
    ("UNKNOWN", "OUTSIDE_CONSTANT_SUPPORT"): (PREDICTION_UNKNOWN, True),
    ("UNKNOWN", "INSUFFICIENT_SUPPORTED_DATES"): (NO_SUPPORT_POOL, True),
    ("UNKNOWN", "INSUFFICIENT_COMPARABLE_DATES"): (NO_SUPPORT_NEIGHBOURS, True),
}


def map_source_status(state: object, reason: object, selected_count: int) -> tuple[str, str | None, bool]:
    """Return (normalizedEstimateStatus, reasonCode, current inputs expected complete)."""
    if state == "SUPPORTED":
        if reason is not None or selected_count <= 0:
            raise ReasonCodeError("SUPPORTED requires no reason and a nonempty selected set")
        return ESTIMATED, None, True
    if selected_count != 0:
        raise ReasonCodeError("a non-SUPPORTED record must not carry selected paths")
    key = (state, reason)
    if key not in REASON_MAP:
        raise ReasonCodeError(f"unmapped producer status {state!r}/{reason!r} (ERROR and INTEGRITY fail closed)")
    taxonomy, causal = REASON_MAP[key]
    return taxonomy, str(reason), causal


def reason_map_identity() -> str:
    """SHA-256 identity of the registered mapping (id, entries and the SUPPORTED rule)."""
    import json
    from hashlib import sha256
    payload = {"id": MAPPING_ID, "supported": ["SUPPORTED", None, ESTIMATED, True],
               "entries": sorted([list(k) + [v[0], v[1]] for k, v in REASON_MAP.items()])}
    return sha256((json.dumps(payload, sort_keys=True, separators=(",", ":")) + "\n").encode()).hexdigest()
