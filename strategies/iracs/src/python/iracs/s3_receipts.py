"""IR011-S3-B1 fail-closed validation of the structural inspection and outcome-free census receipts.

A receipt is accepted only when it is authorized (owner identity, UTC time, signature and acknowledgement
all present, none invented here), its identity recomputes, every binding equals the expected value and its
grants are consistent with its class. Draft receipts therefore always fail. In S3-B1 a receipt for
historical artifacts is refused even when well formed: real-artifact execution is not authorized.
"""

from __future__ import annotations

from hashlib import sha256
import json
import re
from typing import Any, Mapping

from .s3_broker import CAPABILITY_CLASSES

STRUCTURAL = "STRUCTURAL_INSPECTION_RECEIPT"
CENSUS = "OUTCOME_FREE_CENSUS_RECEIPT"
SCHEMAS = {STRUCTURAL: "IRACS-IR011-S3-STRUCTURAL-INSPECTION-RECEIPT-0.2",
           CENSUS: "IRACS-IR011-S3-CENSUS-RECEIPT-0.2"}
ALLOWED_GRANTS = {STRUCTURAL: {"STRUCTURAL_METADATA", "GUARD_STATUS"},
                  CENSUS: set(CAPABILITY_CLASSES) - {"STRUCTURAL_METADATA"}}
REQUIRED_BINDINGS = ("protocol_core_hash", "registration_hash", "registration_commit", "s2_implementation_commit",
                     "s3_integration_commit", "artifact_manifest_sha256", "calendar_hash", "traceability_identity",
                     "execution_environment", "artifact_tier")
REQUIRED_RELEASE = {"earlier_dates_only": True, "strictly_before_decision_date": True,
                    "release_available_before_decision": True, "sealed_selection_membership": True,
                    "whole_value_ledger_load_forbidden": True, "chronological_processing": True}
HISTORICAL_EXECUTION_ENABLED = False  # S3-B1 authorizes synthetic verification only
_HEX40 = re.compile(r"^[0-9a-f]{40}$")
_HEX64 = re.compile(r"^[0-9a-f]{64}$")
_UTC = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")


class ReceiptError(ValueError):
    """The receipt does not authorize the requested execution."""


def receipt_identity(receipt: Mapping[str, Any]) -> str:
    body = {k: v for k, v in receipt.items() if k != "receipt_identity_sha256"}
    return sha256(json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
                  .encode("utf-8") + b"\n").hexdigest()


def validate_receipt(receipt: Mapping[str, Any], kind: str, expected: Mapping[str, Any], *,
                     structural_identity: str | None = None) -> frozenset:
    """Return the granted capability classes or raise ReceiptError."""
    if kind not in SCHEMAS:
        raise ReceiptError("unknown receipt class")
    if receipt.get("schema") != SCHEMAS[kind] or receipt.get("receipt_id_prefix") != kind or receipt.get("class") != kind:
        raise ReceiptError("receipt schema, class or identifier prefix mismatch")
    if receipt.get("status") != "AUTHORIZED":
        raise ReceiptError("receipt is not AUTHORIZED (drafts never authorize anything)")
    auth = receipt.get("authorization") or {}
    if auth.get("authorized") is not True or not all(
            isinstance(auth.get(k), str) and auth[k].strip() for k in
            ("owner_identity", "authorized_at_utc", "signature", "acknowledgement")):
        raise ReceiptError("owner identity, time, signature and acknowledgement are all required")
    if not _UTC.fullmatch(auth["authorized_at_utc"]):
        raise ReceiptError("authorization time must be a UTC timestamp")
    if receipt.get("receipt_identity_sha256") != receipt_identity(receipt):
        raise ReceiptError("receipt identity does not recompute")
    bindings = receipt.get("bindings") or {}
    for name in REQUIRED_BINDINGS:
        if bindings.get(name) in (None, "", {}):
            raise ReceiptError(f"binding {name} is missing")
    for name, value in expected.items():
        if bindings.get(name) != value:
            raise ReceiptError(f"binding {name} differs from the expected identity")
    for name in ("protocol_core_hash", "registration_hash", "artifact_manifest_sha256", "calendar_hash"):
        if not _HEX64.fullmatch(str(bindings[name])):
            raise ReceiptError(f"binding {name} is not a SHA-256")
    for name in ("registration_commit", "s2_implementation_commit", "s3_integration_commit"):
        if not _HEX40.fullmatch(str(bindings[name])):
            raise ReceiptError(f"binding {name} is not a commit id")
    env = bindings["execution_environment"]
    if type(env) is not dict or not env.get("name") or env.get("os_isolation_tested") is not True:
        raise ReceiptError("tested OS-level isolation is required in the execution environment binding")
    tier = bindings["artifact_tier"]
    if tier not in ("SYNTHETIC", "HISTORICAL"):
        raise ReceiptError("artifact tier must be SYNTHETIC or HISTORICAL")
    if tier == "HISTORICAL" and not HISTORICAL_EXECUTION_ENABLED:
        raise ReceiptError("S3-B1 does not authorize real historical artifact execution")
    grants = receipt.get("grants")
    if (type(grants) is not list or not grants or len(set(grants)) != len(grants) or
            not set(grants) <= ALLOWED_GRANTS[kind]):
        raise ReceiptError("grants are empty, duplicated or outside what this receipt class may carry")
    if kind == STRUCTURAL and "RELEASED_HISTORICAL_PATH_VALUES" in grants:
        raise ReceiptError("a structural receipt can never grant path-value access")
    if kind == CENSUS:
        if "RELEASED_HISTORICAL_PATH_VALUES" not in grants or not {"FORECAST_SUPPORT", "GEOMETRY"} <= set(grants):
            raise ReceiptError("a census receipt must grant forecast, geometry and released path values")
        if not structural_identity or receipt.get("structural_receipt_identity") != structural_identity:
            raise ReceiptError("census receipt does not bind a passed structural receipt")
        if not _HEX64.fullmatch(str(receipt.get("preflight_hash", ""))):
            raise ReceiptError("census receipt does not bind a passed preflight hash")
    access = receipt.get("access") or {}
    if (not access.get("field_level_grants") or not access.get("forbidden_fields") or
            "evaluation" not in access.get("denied_artifacts", []) or "delay5" not in access.get("denied_artifacts", [])):
        raise ReceiptError("field-level grants, forbidden fields and denied artifacts are required")
    release = access.get("release_restrictions") or {}
    if any(release.get(k) is not v for k, v in REQUIRED_RELEASE.items()):
        raise ReceiptError("release restrictions are incomplete")
    return frozenset(grants)


def draft_receipt(kind: str, bindings: Mapping[str, Any], grants: list[str], **extra: Any) -> dict[str, Any]:
    """Build an UNAUTHORIZED draft. Authorization fields are null; nothing is invented."""
    receipt = {
        "schema": SCHEMAS[kind], "receipt_id_prefix": kind, "class": kind, "status": "DRAFT_UNAUTHORIZED",
        "authorization": {"authorized": False, "owner_identity": None, "authorized_at_utc": None,
                          "signature": None, "acknowledgement": None},
        "bindings": dict(bindings), "grants": list(grants),
        "access": {
            "field_level_grants": {
                "forecast": ["schema", "day", "minute", "side", "inputDigest", "n", "selected", "model", "pool",
                             "profile", "limit", "state", "reason", "comparable_dates",
                             "quantiles.<h>.<p>.{rank,state,path,joint,bp,mae,anchor}"],
                "support": ["day", "minute", "inputDigest", "eligible", "source_present"],
                "geometry": ["day", "minute", "side", "state", "spot", "ISD"],
                "values": ["day", "minute", "side", "joint", "anchor", "horizons.15|30|60|120.{state,mae}"],
                "guard": ["recorded status cells per model and side x horizon"]},
            "forbidden_fields": ["horizons.*.observedMae", "horizons.*.bp", "horizons.*.timeToMae",
                                 "horizons.UNTIL_1545 in any gate or decision", "rawNetCredit and credit fields",
                                 "any value row of the decision date or later", "calibration inputs"],
            "denied_artifacts": ["evaluation", "delay5"],
            "release_restrictions": dict(REQUIRED_RELEASE)},
        **extra}
    receipt["receipt_identity_sha256"] = receipt_identity(receipt)
    return receipt
