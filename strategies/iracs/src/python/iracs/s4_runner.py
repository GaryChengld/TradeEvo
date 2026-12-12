"""IR011-S4 pure helpers shared by the launcher and the tests: S4 context loading and sealed-decision reuse.

Repair 001 (Audit 001 A01, A03): this module no longer holds any scoring entry point, authority object or publisher. The caller-constructible
``Authority`` and ``execute_authorized`` are removed; the only path that can read outcome values, evaluate with historical labels and publish
is ``s4_launcher.launch`` after its receipt gate. What remains here is pure and opens no file:

  * ``load_s4_context``: the S4 config bound to the Amendment 001 registration.
  * ``rebuild_day_inputs``: day inputs from outcome-free worker day bodies (same construction as the S3-C aggregator).
  * ``verify_sealed_reuse``: parses the exact authenticated seal bytes it hashes and requires the decisions recomputed from the rebuilt inputs
    to equal them (it never compares a separately supplied parsed object).
"""
from __future__ import annotations

import json
from collections.abc import Iterable, Mapping
from hashlib import sha256
from pathlib import Path
from typing import Any

from .s3_broker import canonical
from .s3_census import decision_rows
from .s3_runner import clock_state
from .seqdecision_config import load_s4_engine_config, validate_engine_config
from .seqdecision_policy import DayInput

RESULT_SCHEMA = "IRACS-SEQDECISION-0.1-HISTORICAL-RESULT-1"
DATA_TIER = "EXPLORATORY_HISTORICAL"
STREAM_TIER = "EXPLORATORY"


class SealedReuseError(ValueError):
    """The sealed outcome-free decisions cannot be reproduced from the sealed worker files."""


def load_s4_context(repo_root: str | Path) -> tuple[dict[str, Any], dict[str, Any], str]:
    """(S4 config, Amendment 001 registration record, registration hash). The config must be bound to exactly that registration."""
    from .seqdecision_protocol import canonical_json_bytes, load_and_validate_amendment_001
    registration = load_and_validate_amendment_001(repo_root)
    config = load_s4_engine_config(repo_root)
    registration_hash = sha256(canonical_json_bytes(registration)).hexdigest()
    validate_engine_config(config, registration, scope="S4")
    return config, registration, registration_hash


def rebuild_day_inputs(bodies: Iterable[Mapping[str, Any]], calendar: tuple[str, ...], capability: Mapping[str, bool]) -> tuple[DayInput, ...]:
    """Day inputs from outcome-free worker day bodies (same construction as the S3-C aggregator)."""
    out = []
    for day, body in zip(calendar, bodies, strict=True):
        if body.get("day") != day:
            raise SealedReuseError(f"worker body for {day} belongs to another date")
        geometry = {(g["minute"], g["side"]): g for g in body["geometry"]}
        states = {(r["clock"], r["side"], r["predictor"]): clock_state(r, geometry[(r["clock"], r["side"])], capability[r["predictor"]])
                  for r in body["records"]}
        out.append(DayInput(day, calendar, states, dict(capability)))
    return tuple(out)


def verify_sealed_reuse(data: tuple[DayInput, ...], sealed_file_bytes: bytes, expected_seal_file_sha256: str) -> dict[str, Any]:
    """Authenticate the seal bytes, parse exactly those bytes, and require every recomputed decision to equal the sealed records."""
    if sha256(sealed_file_bytes).hexdigest() != expected_seal_file_sha256:
        raise SealedReuseError("the sealed decision file does not have the expected identity")
    sealed_decisions = json.loads(sealed_file_bytes.decode("utf-8"))
    recomputed = []
    for item in data:
        recomputed.extend(decision_rows(item)[2])
    key = lambda r: (r["day"], r["variant_id"])  # noqa: E731
    recomputed.sort(key=key)
    sealed = sorted(sealed_decisions["records"], key=key)
    if canonical(recomputed) != canonical(sealed):
        raise SealedReuseError("decisions recomputed from the sealed worker files differ from the sealed decision records")
    if tuple(sealed_decisions["calendar"]) != tuple(d.day for d in data):
        raise SealedReuseError("sealed decision calendar differs from the rebuilt calendar")
    return {"records": len(sealed), "dates": len(data), "decisions_equal_sealed": True, "seal_file_sha256": expected_seal_file_sha256}
