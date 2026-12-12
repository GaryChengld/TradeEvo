"""IR011-S4 outcome-row adapter: the producer's value-ledger cell contract to the label contract of ``classify_outcome`` (SD-SCO-2).

RUN-001 of the G1 structural inspection showed that the real value cells name their lifecycle field ``state`` (vocabulary COMPLETE, PARTIAL)
and the horizon keys ``H15, H30, H60, H120, UNTIL_1545``, while ``classify_outcome`` reads ``status`` (default MISSING). Without this mapping a
fully COMPLETE path would classify UNKNOWN. The mapping is a pure rename plus a closed-vocabulary check; it changes no scientific rule, no
threshold and no value.

Repair 001 (Audit 001 A04, A07):
  * ``validate_value_rows`` authenticates a whole day before any cell reaches the classifier: exact row and cell field sets, producer schema
    and contract, ordered 24 x 2 grid, the producer's joint-path identity, twin anchor and source, the slot accounting and lifecycle state
    of every cell, exact decimal syntax, monotone observed MAE, ``observedMae == mae`` and the producer's ``bp`` text for COMPLETE cells.
    These are the relations ``risk_values.labels`` produces and ``risk_values.validate_values`` checks; the support-flag cross-check of
    ``validate_values`` is not repeated because the support-flag artifact is not in the registered inventory (stated limitation).
    Any violation is an integrity failure (``OutcomeContractError``): the run stops. A valid PARTIAL cell without a breach is a legitimate
    UNKNOWN outcome, decided later by the registered SD-OUT rule.
  * ``split_day`` returns two physically separate maps: gate cells (four horizons, the only classifier input) and UNTIL_1545 diagnostic
    cells (lifecycle state only). UNTIL_1545 never enters a gate, label or verdict.

This module is used by the scoring path only. It is not imported by the structural inspector, and it is never run on real data under G1.
"""
from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from fractions import Fraction
from typing import Any

from .artifacts import canonical, sha

GATE_KEYS = ("H15", "H30", "H60", "H120")
DIAGNOSTIC_KEY = "UNTIL_1545"
HORIZON_KEYS = (*GATE_KEYS, DIAGNOSTIC_KEY)
HORIZON_END_OFFSETS = {"H15": 15, "H30": 30, "H60": 60, "H120": 120}
SESSION_END_MINUTE = 945  # 15:45, the producer's UNTIL_1545 end
STATE_VOCABULARY = frozenset({"COMPLETE", "PARTIAL"})  # the closed vocabulary G1 RUN-002 observed on every real cell
CLOCK_MINUTES = tuple(range(600, 720, 5))
SIDES = frozenset({"PCS", "CCS"})
PRODUCER_SIDE_ORDER = ("CCS", "PCS")
VALUES_SCHEMA = "IRACS-RISK-VALUES-0.1"
ROW_FIELDS = frozenset({"schema", "day", "minute", "side", "joint", "contract", "source", "anchor", "anchor_status", "horizons"})
CELL_FIELDS = frozenset({"state", "end", "missing", "expected", "valid", "observedMae", "mae", "bp", "timeToMae"})
_DECIMAL = re.compile(r"(?:0|[1-9][0-9]*)(?:\.[0-9]*[1-9])?")
_SHA = re.compile(r"[0-9a-f]{64}")


class OutcomeContractError(ValueError):
    """A value row does not have the inspected sealed contract. Fail closed; never coerce. An integrity failure, never UNKNOWN."""


def cell_for_classifier(cell: Mapping[str, Any]) -> dict[str, Any]:
    if "status" in cell or "state" not in cell:
        raise OutcomeContractError("value cells carry `state`, never `status`")
    if cell["state"] not in STATE_VOCABULARY:
        raise OutcomeContractError("cell state is outside the inspected closed vocabulary")
    for name in ("observedMae", "mae"):
        if cell.get(name) is not None and type(cell[name]) is not str:
            raise OutcomeContractError(f"{name} must be exact decimal text, never a binary number")
    if cell["state"] == "COMPLETE" and cell.get("observedMae") != cell.get("mae"):
        raise OutcomeContractError("a COMPLETE cell must have observedMae equal to mae")
    return {"status": cell["state"], "observedMae": cell.get("observedMae"), "mae": cell.get("mae")}


def _decimal(text: Any, what: str) -> str:
    if type(text) is not str or not _DECIMAL.fullmatch(text):
        raise OutcomeContractError(f"{what} is not exact nonnegative decimal text")
    return text


def _validate_cell(cell: Any, key: str, minute: int, anchor: str | None) -> None:
    if type(cell) is not dict or set(cell) != CELL_FIELDS:
        raise OutcomeContractError("value cell field set differs from the producer contract")
    state = cell["state"]
    if state not in STATE_VOCABULARY:
        raise OutcomeContractError("cell state is outside the inspected closed vocabulary")
    end = minute + HORIZON_END_OFFSETS[key] if key in HORIZON_END_OFFSETS else SESSION_END_MINUTE
    grid = list(range(minute + 5, end + 1, 5))
    missing = cell["missing"]
    if (cell["end"] != end or type(cell["end"]) is not int or type(missing) is not list or any(type(m) is not int for m in missing)
            or missing != sorted(set(missing)) or not set(missing) <= set(grid)
            or type(cell["expected"]) is not int or cell["expected"] != len(grid)
            or type(cell["valid"]) is not int or cell["valid"] != len(grid) - len(missing)):
        raise OutcomeContractError("slot accounting differs from the producer contract")
    if anchor is None or not cell["valid"]:
        raise OutcomeContractError("a COMPLETE or PARTIAL cell requires a valid anchor and a valid slot")
    if state != ("PARTIAL" if missing else "COMPLETE"):
        raise OutcomeContractError("cell state disagrees with its own slot accounting")
    _decimal(cell["observedMae"], "observedMae")
    if state == "COMPLETE":
        mae = _decimal(cell["mae"], "mae")
        if cell["observedMae"] != mae:
            raise OutcomeContractError("a COMPLETE cell must have observedMae equal to mae")
        if cell["bp"] != repr((float(mae) / float(anchor)) * 10000):
            raise OutcomeContractError("COMPLETE bp is not the producer representation of mae")
        ttm = cell["timeToMae"]
        if mae == "0":
            if ttm is not None:
                raise OutcomeContractError("timeToMae must be null for a zero MAE")
        elif type(ttm) is not int or ttm % 5 or not 5 <= ttm <= end - minute:
            raise OutcomeContractError("timeToMae is outside the producer grid")
    elif cell["mae"] is not None or cell["bp"] is not None or cell["timeToMae"] is not None:
        raise OutcomeContractError("a PARTIAL cell carries exact-MAE fields")


def validate_value_rows(rows: list[Mapping[str, Any]], day: str, contract: str) -> None:
    """Authenticate one day of producer value rows (Audit 001 A04). Raises ``OutcomeContractError`` on any deviation."""
    expected_keys = [(m, side) for m in CLOCK_MINUTES for side in PRODUCER_SIDE_ORDER]
    if [(r.get("minute"), r.get("side")) for r in rows] != expected_keys:
        raise OutcomeContractError("value rows are not the complete ordered 24 x 2 grid")
    for first, second in zip(rows[::2], rows[1::2]):
        if (first["joint"], first["anchor"], first["source"]) != (second["joint"], second["anchor"], second["source"]):
            raise OutcomeContractError("twin rows of one path differ in joint, anchor or source")
    for row in rows:
        if type(row) is not dict or set(row) != ROW_FIELDS or type(row["minute"]) is not int:
            raise OutcomeContractError("value row field set differs from the producer contract")
        if row["schema"] != VALUES_SCHEMA or row["day"] != day or row["contract"] != contract:
            raise OutcomeContractError("value row schema, day or contract differs")
        if type(row["source"]) is not str or not _SHA.fullmatch(row["source"]):
            raise OutcomeContractError("value row source is not a SHA-256 identity")
        if row["joint"] != sha(canonical([VALUES_SCHEMA, day, row["minute"], contract, row["source"]])):
            raise OutcomeContractError("value row joint identity is not the producer derivation")
        anchor = row["anchor"]
        if anchor is not None:
            _decimal(anchor, "anchor")
            if anchor == "0":
                raise OutcomeContractError("anchor must be positive")
        horizons = row["horizons"]
        if type(horizons) is not dict or set(horizons) != set(HORIZON_KEYS):
            raise OutcomeContractError("value row horizon set differs from the producer contract")
        previous = None
        for key in HORIZON_KEYS:
            _validate_cell(horizons[key], key, row["minute"], anchor)
            observed = horizons[key]["observedMae"]
            if previous is not None and Fraction(observed) < previous:
                raise OutcomeContractError("observed MAE is not monotone across horizons")
            previous = Fraction(observed)


def split_day(rows: Iterable[Mapping[str, Any]], day: str) -> tuple[dict, dict]:
    """(gate cells for ``classify_outcome``, UNTIL_1545 diagnostic states), both keyed by (day, 'HH:MM', side). Call after validation."""
    gate: dict[tuple[str, str, str], dict[str, dict[str, Any]]] = {}
    diagnostic: dict[tuple[str, str, str], dict[str, Any]] = {}
    for row in rows:
        key = (day, f"{row['minute'] // 60:02d}:{row['minute'] % 60:02d}", row["side"])
        if key in gate:
            raise OutcomeContractError("duplicate value row key")
        gate[key] = {h: cell_for_classifier(row["horizons"][h]) for h in GATE_KEYS}
        diagnostic[key] = {"state": row["horizons"][DIAGNOSTIC_KEY]["state"]}
    return gate, diagnostic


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
