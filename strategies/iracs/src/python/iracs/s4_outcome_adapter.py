"""IR011-S4 outcome-row adapter: the producer's value-ledger cell contract to the label contract of ``classify_outcome`` (SD-SCO-2).

RUN-001 of the G1 structural inspection showed that the real value cells name their lifecycle field ``state`` (vocabulary COMPLETE, PARTIAL)
and the horizon keys ``H15, H30, H60, H120, UNTIL_1545``, while ``classify_outcome`` reads ``status`` (default MISSING). Without this mapping a
fully COMPLETE path would classify UNKNOWN. The mapping is a pure rename plus a closed-vocabulary check; it changes no scientific rule, no
threshold and no value. Only the four gate horizons are passed on: UNTIL_1545 never enters a gate or an outcome (SD-OUT-1..3).

This module is used by the scoring path only. It is not imported by the structural inspector, and it is never run on real data under G1.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

GATE_KEYS = ("H15", "H30", "H60", "H120")
STATE_VOCABULARY = frozenset({"COMPLETE", "PARTIAL"})
CLOCK_MINUTES = tuple(range(600, 720, 5))
SIDES = frozenset({"PCS", "CCS"})


class OutcomeContractError(ValueError):
    """A value row does not have the inspected sealed contract. Fail closed; never coerce."""


def cell_for_classifier(cell: Mapping[str, Any]) -> dict[str, Any]:
    if "status" in cell or "state" not in cell:
        raise OutcomeContractError("value cells carry `state`, never `status`")
    if cell["state"] not in STATE_VOCABULARY:
        raise OutcomeContractError("cell state is outside the inspected closed vocabulary")
    for name in ("observedMae", "mae"):
        if cell.get(name) is not None and type(cell[name]) is not str:
            raise OutcomeContractError(f"{name} must be exact decimal text, never a binary number")
    return {"status": cell["state"], "observedMae": cell.get("observedMae"), "mae": cell.get("mae")}


def outcomes_from_rows(rows: Iterable[Mapping[str, Any]], day: str) -> dict[tuple[str, str, str], dict[str, dict[str, Any]]]:
    """(day, 'HH:MM', side) -> {'H15': cell, ...} for the four gate horizons, ready for ``classify_outcome``."""
    out: dict[tuple[str, str, str], dict[str, dict[str, Any]]] = {}
    for row in rows:
        minute, side = row.get("minute"), row.get("side")
        if row.get("day") != day or type(minute) is not int or minute not in CLOCK_MINUTES or side not in SIDES:
            raise OutcomeContractError("value row identity is outside the registered grid or date")
        horizons = row.get("horizons")
        if type(horizons) is not dict or not set(GATE_KEYS) <= set(horizons):
            raise OutcomeContractError("value row lacks a gate horizon")
        key = (day, f"{minute // 60:02d}:{minute % 60:02d}", side)
        if key in out:
            raise OutcomeContractError("duplicate value row key")
        out[key] = {h: cell_for_classifier(horizons[h]) for h in GATE_KEYS}
    return out
