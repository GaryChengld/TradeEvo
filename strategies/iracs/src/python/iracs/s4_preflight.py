"""IR011-S4 pre-scoring gates (outcome-free, no artifact access).

These checks run on parsed identities only. They never open a forecast, value, outcome or evaluation artifact, never compute SAFE,
UNSAFE, a yield or an interval, and never validate or authorize a scoring receipt (that authority stays disabled in ``s3_receipts``).

* ``binding_mismatches``: the negative checks of verification-and-traceability section 4 item 7 (and SM-19 layer binding): a receipt
  that binds a different protocol core hash, registration, stream registry, matrix, method, implementation commit, preflight or
  decision seal than the expected identity is rejected, and so is a missing or malformed binding.
* ``completeness_blockers``: the VT-2 completeness rule (S4 authorization needs every applicable unit mapped to code and a test,
  every inference unit independently verified, nothing partial or unverified, and the real-artifact preflight done). Deferrals to a
  later authorized stage are listed, never counted as verified, and are not blockers of the S4 pre-scoring stage.
* ``validate_scoring_manifest_draft``: a draft manifest must not name an inventoried outcome artifact before an owner grant exists.
"""
from __future__ import annotations

import re
from typing import Any, Mapping

METHOD_ID = "IRACS-JDMB-1"
HEX64 = re.compile(r"^[0-9a-f]{64}$")
HEX40 = re.compile(r"^[0-9a-f]{40}$")
IDENTITY_BINDINGS = ("protocol_core_hash", "registration_hash", "calendar_hash", "stream_registry_hash",
                     "traceability_matrix_sha256", "s4_preflight_hash", "artifact_manifest_sha256", "census_decision_seal_sha256")
COMMIT_BINDINGS = ("s4_implementation_commit",)
LITERAL_BINDINGS = {"amendment_id": None, "method_id": METHOD_ID, "stream_registry_tier": "EXPLORATORY"}


class PreflightError(ValueError):
    """An S4 pre-scoring gate failed."""


def binding_mismatches(bindings: Mapping[str, Any], expected: Mapping[str, Any]) -> list[str]:
    """Return every difference between a receipt's bindings and the trusted expected identities (empty means consistent).

    A binding that is absent, null or not a well-formed identity is a mismatch even when the expectation is also null, so a draft with
    null bindings can never pass.
    """
    problems: list[str] = []
    for key in IDENTITY_BINDINGS:
        got, want = bindings.get(key), expected.get(key)
        if not isinstance(got, str) or not HEX64.match(got):
            problems.append(f"{key}: missing or not a sha256")
        elif not isinstance(want, str) or got != want:
            problems.append(f"{key}: differs from the expected identity")
    for key in COMMIT_BINDINGS:
        got, want = bindings.get(key), expected.get(key)
        if not isinstance(got, str) or not HEX40.match(got):
            problems.append(f"{key}: missing or not a commit identity")
        elif got != want:
            problems.append(f"{key}: differs from the expected identity")
    for key, fixed in LITERAL_BINDINGS.items():
        want = fixed if fixed is not None else expected.get(key)
        if want is None or bindings.get(key) != want:
            problems.append(f"{key}: missing or differs from the registered value")
    return problems


def completeness_blockers(matrix: Mapping[str, Any]) -> list[dict[str, str]]:
    """Every reason the traceability matrix does not yet satisfy the S4 completeness rule (VT-2)."""
    blockers: list[dict[str, str]] = []
    for unit in matrix["units"]:
        name, state, req = unit["unit"], unit["state"], unit["requires"]
        if state["deferred_not_verified"]:
            continue  # a registered later-stage obligation: reported separately, not an S4 pre-scoring blocker, never counted as verified
        if req["production_code_mapping"] and not state["code_and_test_mapped"]:
            blockers.append({"unit": name, "blocker": "NOT_MAPPED_TO_CODE_AND_TEST"})
        if req["independent_inference_verification"] and not state["independent_inference_verified"]:
            blockers.append({"unit": name, "blocker": "INDEPENDENT_INFERENCE_NOT_VERIFIED"})
        if state["needs_reverification"]:
            blockers.append({"unit": name, "blocker": "NEEDS_REVERIFICATION"})
        residual = unit.get("owner_grant_required")
        if residual:
            blockers.append({"unit": name, "blocker": f"OWNER_GRANT_REQUIRED: {residual}"})
        if req["real_artifact_structural_preflight"] and not unit.get("real_artifact_evidence"):
            blockers.append({"unit": name, "blocker": "REAL_ARTIFACT_PREFLIGHT_OUTSTANDING"})
    for unit in matrix.get("unmarked_amended_text_requiring_markers_or_owner_decision", []):
        blockers.append({"unit": unit, "blocker": "AMENDED_TEXT_WITHOUT_REGISTERED_MARKER"})
    return blockers


def completeness_gate(matrix: Mapping[str, Any]) -> None:
    blockers = completeness_blockers(matrix)
    if blockers:
        raise PreflightError(f"S4 completeness rule not met: {len(blockers)} blocker(s), first {blockers[0]}")


def validate_scoring_manifest_draft(manifest: Mapping[str, Any]) -> None:
    """A draft manifest may name roles and required identities; it must not carry an inventoried outcome artifact."""
    if manifest.get("status") != "DRAFT_UNAUTHORIZED_NOT_INVENTORIED":
        raise PreflightError("scoring manifest is not an unauthorized, uninventoried draft")
    for item in manifest.get("outcome_inputs", []):
        if any(item.get(field) is not None for field in ("artifact_identity", "sha256", "path", "length_bytes")):
            raise PreflightError(f"outcome input {item.get('role')} is inventoried without an owner grant")
        if not item.get("owner_grant_required"):
            raise PreflightError(f"outcome input {item.get('role')} does not name its required owner grant")
    if manifest.get("authorization") not in (None, {}):
        raise PreflightError("a draft manifest carries no authorization")


def validate_scoring_manifest_inventoried(manifest: Mapping[str, Any]) -> None:
    """An inventoried manifest names the exact outcome artifacts (path, SHA-256, length, date) but grants nothing: value access stays NOT_GRANTED,
    there is no authorization, and every outcome input still names the scoring receipt it needs."""
    if manifest.get("status") != "INVENTORIED_UNAUTHORIZED_NO_SCORING_ACCESS":
        raise PreflightError("scoring manifest is not an inventoried, unauthorized manifest")
    if manifest.get("authorization") not in (None, {}):
        raise PreflightError("an inventoried manifest carries no authorization")
    calendar = manifest.get("calendar_dates")
    for section in ("decision_inputs", "outcome_inputs"):
        files = (manifest.get(section) or {}).get("files")
        if not isinstance(files, list) or not files:
            raise PreflightError(f"{section} lists no files")
        days = []
        for entry in files:
            if not (isinstance(entry.get("sha256"), str) and HEX64.match(entry["sha256"]) and isinstance(entry.get("length_bytes"), int)
                    and entry["length_bytes"] > 0 and entry.get("path") and entry.get("day")):
                raise PreflightError(f"{section} entry without path, date, SHA-256 and length: {entry.get('path')}")
            if entry["day"] != "ALL":  # run-level files (the seal, the record chain) carry no date
                days.append(entry["day"])
        if len(set(days)) != len(days):
            raise PreflightError(f"{section} lists a date twice")
        if section == "outcome_inputs" and len(days) != calendar:
            raise PreflightError("outcome inputs do not cover the registered calendar exactly once")
    outcome = manifest["outcome_inputs"]
    if outcome.get("value_access") != "NOT_GRANTED" or not outcome.get("scoring_receipt_required"):
        raise PreflightError("outcome inputs must state value access NOT_GRANTED and the scoring receipt they require")
    if not HEX64.match(str(outcome.get("inventory_sha256", ""))):
        raise PreflightError("outcome inventory identity is missing")
