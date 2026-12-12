"""IR011-S4 receipt-gated production runner: sealed-decision reuse, shared evaluator, result publication, independent verification.

Scoring is disabled in this repository state. ``run_scoring`` is the only public way to score. Its first statement asks
``require_scoring_authority`` for an owner-authorized SCIENTIFIC_SCORING receipt; the S3 validator accepts none, so the outcome loader is never
called, no outcome file is opened and nothing is published. A G1 outcome-structural receipt, an S3 structural receipt, a census receipt and a
draft scoring receipt are all refused by class.

What is complete and tested on invented data:
  * ``rebuild_day_inputs`` / ``verify_sealed_reuse``: day inputs are rebuilt from the sealed outcome-free RUN-006 worker files and the decisions
    recomputed from them must equal the sealed decision file byte for byte in content. RUN-006 is reused, never rerun.
  * ``execute_authorized``: the one shared evaluator (``seqdecision_engine.run_evaluation``) under tier EXPLORATORY, outcomes classified through the
    SD-SCO-2 adapter. Reachable only with an ``Authority`` that ``run_scoring`` creates after the gate.
  * ``publish_result`` and ``verify_published``: create-only publication (a result is never overwritten; each run is a new file) and the
    independent verifier, which imports no ``iracs`` module, run over the published bytes.
"""
from __future__ import annotations

import importlib.util
import json
import os
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from typing import Any

from .s3_broker import canonical
from .s3_census import decision_rows
from .s3_receipts import ReceiptError
from .s3_runner import clock_state
from .s4_outcome_adapter import outcomes_from_rows
from .s4_receipts import require_scoring_authority
from .seqdecision_config import load_s4_engine_config, validate_engine_config
from .seqdecision_engine import build_stream_registry, preflight_day_inputs, run_evaluation
from .seqdecision_policy import DayInput

RESULT_SCHEMA = "IRACS-SEQDECISION-0.1-HISTORICAL-RESULT-1"
DATA_TIER = "EXPLORATORY_HISTORICAL"
STREAM_TIER = "EXPLORATORY"
SCORING_EXECUTION_ENABLED = False


class SealedReuseError(ValueError):
    """The sealed outcome-free decisions cannot be reproduced from the sealed worker files."""


@dataclass(frozen=True)
class Authority:
    """Created only by ``run_scoring`` after the receipt gate. Carries the receipt identity into the result."""
    receipt_identity_sha256: str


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


def verify_sealed_reuse(data: tuple[DayInput, ...], sealed_decisions: Mapping[str, Any], expected_seal_file_sha256: str,
                        sealed_file_bytes: bytes) -> dict[str, Any]:
    """Recompute every decision from the rebuilt inputs and compare it with the sealed RUN-006 decision file."""
    if sha256(sealed_file_bytes).hexdigest() != expected_seal_file_sha256:
        raise SealedReuseError("the sealed decision file does not have the expected identity")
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


def execute_authorized(authority: Authority, data: tuple[DayInput, ...], outcomes: Mapping[tuple[str, str, str], Any], config: Mapping[str, Any],
                       registration: Mapping[str, Any], registration_hash: str, guards: Mapping[str, Mapping[str, str]],
                       reuse: Mapping[str, Any]) -> dict[str, Any]:
    """Shared evaluator under the EXPLORATORY stream tier. Not a public entry point: ``run_scoring`` hands it an Authority."""
    if not isinstance(authority, Authority):
        raise ReceiptError("an Authority created by the receipt gate is required")
    cfg = validate_engine_config(config, registration, scope="S4")
    calendar = data[0].calendar
    registry = build_stream_registry(cfg["protocol_core_hash"], calendar, STREAM_TIER)
    preflight = preflight_day_inputs(data, cfg, registry, STREAM_TIER)
    return run_evaluation(data, outcomes, cfg, registration, registration_hash, registry, guards, preflight=preflight, tier=STREAM_TIER,
                          schema=RESULT_SCHEMA, data_tier=DATA_TIER, historical=True,
                          extra={"scoring_receipt_identity_sha256": authority.receipt_identity_sha256, "sealed_decision_reuse": dict(reuse)})


def run_scoring(receipt: Mapping[str, Any], expected: Mapping[str, Any], *, data: tuple[DayInput, ...], load_outcomes: Callable[[], Mapping],
                config: Mapping[str, Any], registration: Mapping[str, Any], registration_hash: str, guards: Mapping[str, Mapping[str, str]],
                reuse: Mapping[str, Any]) -> dict[str, Any]:
    """The only public scoring entry. The receipt gate runs first; ``load_outcomes`` is not called unless it passes."""
    require_scoring_authority(receipt, expected)  # raises ReceiptError for every receipt that exists in this repository state
    if not SCORING_EXECUTION_ENABLED:
        raise ReceiptError("scientific scoring execution is not enabled in this repository state")
    authority = Authority(receipt["receipt_identity_sha256"])
    return execute_authorized(authority, data, load_outcomes(), config, registration, registration_hash, guards, reuse)


def outcomes_from_value_files(files: Mapping[str, bytes]) -> dict[tuple[str, str, str], Any]:
    """Outcome map for ``classify_outcome`` from staged value records (day -> bytes), through the SD-SCO-2 adapter. Scoring path only."""
    out: dict[tuple[str, str, str], Any] = {}
    for day, raw in sorted(files.items()):
        rows = [json.loads(line) for line in raw.decode("utf-8").splitlines() if line.strip()]
        out.update(outcomes_from_rows(rows, day))
    return out


def publish_result(result: Mapping[str, Any], outdir: str | os.PathLike, run_id: str) -> dict[str, str]:
    """Create-only publication: a new file per run, never an overwrite. Returns the path and SHA-256 of the published bytes."""
    if not run_id or not all(c.isalnum() or c in "-_." for c in run_id):
        raise ValueError("run id must be a simple token")
    out = Path(outdir)
    out.mkdir(parents=True, exist_ok=True)
    data = canonical(result)
    path = out / f"scoring-result-{run_id}.json"
    with open(path, "xb") as handle:  # fails if the file exists
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())
    digest = sha256(data).hexdigest()
    with open(out / f"scoring-result-{run_id}.sha256", "xb") as handle:
        handle.write(f"{digest}  {path.name}\n".encode())
    return {"path": str(path), "sha256": digest}


def verify_published(result_path: str | os.PathLike, verifier_path: str | os.PathLike, *, outcomes: Mapping | None = None,
                     inputs: Mapping | None = None, receipt: Mapping | None = None, root: Path | None = None,
                     profile: str = "EXPLORATORY", only_comparisons=None, skip_bootstrap: bool = False) -> dict[str, Any]:
    """Run the independent verifier (a standalone file that imports no ``iracs`` module) over the published bytes."""
    spec = importlib.util.spec_from_file_location("ir011_independent_verifier", str(verifier_path))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    kwargs: dict[str, Any] = {"outcomes": outcomes, "inputs": inputs, "receipt": receipt, "profile": profile,
                              "only_comparisons": only_comparisons, "skip_bootstrap": skip_bootstrap}
    if root is not None:
        kwargs["root"] = root
    return module.verify(Path(result_path), **kwargs)
