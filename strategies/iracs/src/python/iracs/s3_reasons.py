"""IR011-S3-B1 outcome-free reason-code mapping (owner decision D4).

Maps producer (state, reason) pairs of IRACS-PREDICTION-0.1 to the SD-STA-3 taxonomy. The table is
derived from the producer code (`matching.py`), not from outcomes. Anything not listed fails closed.
"""

from __future__ import annotations

from .seqdecision_inputs import (DATA_MISSING_OR_CLOSED, NO_SUPPORT_NEIGHBOURS, NO_SUPPORT_POOL,
                                 PREDICTION_UNKNOWN)

MAPPING_ID = "IRACS-IR011-S3-REASON-MAP-1"
ESTIMATED = "ESTIMATED"


class ReasonCodeError(ValueError):
    """Unknown or inconsistent source state/reason pair."""


# (producer state, producer reason) -> (taxonomy state, causal input availability)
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
    """Return (normalizedEstimateStatus, reasonCode, causal input availability)."""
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
