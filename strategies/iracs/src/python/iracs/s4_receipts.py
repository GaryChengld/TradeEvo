"""IR011-S4 receipt classes beyond S3: the G1 outcome-structural receipt and the receipt gate of the scoring path.

Three separate authorities exist and none implies another:
  * G1 outcome-structural receipt: structure of the registered outcome (value-ledger) files only. Carries no value access.
  * the S3 STRUCTURAL and CENSUS receipts (``s3_receipts``).
  * the SCIENTIFIC_SCORING receipt. ``require_scoring_authority`` is its validator (activated by the owner-authorized implementation change
    001): it refuses every receipt that is not an AUTHORIZED scoring receipt bound to the registered owner record, run, grants, field scope
    and independently derived bindings. No such receipt or owner record exists in this repository state, so nothing is granted by it.
    The S3 module keeps its own scope: ``s3_receipts.validate_receipt`` still refuses the scoring class (S3 never scores).
Nothing here invents an owner signature or an approval time: both stay null unless the owner supplies them.
"""
from __future__ import annotations

import re
from collections.abc import Callable, Mapping
from typing import Any

from .s3_receipts import SCORING, WRITTEN_APPROVAL, ReceiptError, receipt_identity
from .seqdecision_protocol import AMENDMENT_001_ID

G1 = "S4_G1_OUTCOME_STRUCTURAL_RECEIPT"
G1_SCHEMA = "IRACS-IR011-S4-G1-OUTCOME-STRUCTURAL-RECEIPT-0.1"
G1_AUTHORITY = "OUTCOME_ARTIFACT_STRUCTURE_ONLY"
G1_GRANTS = frozenset({"OUTCOME_STRUCTURE_READ"})
G1_TRUSTED_EXPECTED = ("protocol_core_hash", "registration_hash", "authorization_record_sha256", "artifact_manifest_sha256",
                       "decision_seal_sha256", "entered_keys_sha256", "calendar_hash")
G1_REQUIRED_BINDINGS = (*G1_TRUSTED_EXPECTED, "amendment_id", "implementation_commit", "baseline_commit", "execution_environment",
                        "artifact_tier", "support_contract")
G1_FORBIDDEN_GRANTS = frozenset({"RELEASED_HISTORICAL_PATH_VALUES", "OUTCOME_VALUES", "SCIENTIFIC_SCORING", "FORECAST_SUPPORT", "GEOMETRY"})
G1_PROHIBITED = ("observedMae value", "mae value", "bp value", "timeToMae value", "anchor value", "per-state counts",
                 "value versus limit or ISD comparison", "monotonicity of values", "SAFE/UNSAFE/UNKNOWN classification",
                 "SEY/UEY", "bootstrap", "verdict", "scientific scoring", "evaluation artifacts", "DELAY5", "value manifest files")
_HEX40, _HEX64 = re.compile(r"^[0-9a-f]{40}$"), re.compile(r"^[0-9a-f]{64}$")


def validate_g1_receipt(receipt: Mapping[str, Any], expected: Mapping[str, Any]) -> frozenset:
    """Return the granted capability classes or raise ReceiptError. Identities in ``expected`` come from trusted records."""
    if receipt.get("class") != G1 or receipt.get("receipt_id_prefix") != G1 or receipt.get("schema") != G1_SCHEMA:
        raise ReceiptError("not a G1 outcome-structural receipt")
    if receipt.get("authority") != G1_AUTHORITY:
        raise ReceiptError("G1 receipt authority differs from its class")
    if receipt.get("status") != "AUTHORIZED":
        raise ReceiptError("receipt is not AUTHORIZED (drafts never authorize anything)")
    auth = receipt.get("authorization") or {}
    if (auth.get("authorized") is not True or auth.get("method") != WRITTEN_APPROVAL or auth.get("signature") is not None
            or auth.get("authorized_at_utc") is not None or auth.get("authorized_at_status") != "NOT_SUPPLIED_BY_OWNER_NOT_INVENTED"
            or not all(isinstance(auth.get(k), str) and auth[k].strip() for k in ("owner_identity", "acknowledgement", "scope"))
            or auth.get("scope") != "STRUCTURAL_INSPECTION_OF_OUTCOME_ARTIFACTS_ONLY"):
        raise ReceiptError("G1 written approval needs owner identity, scope and acknowledgement; signature and time stay null, never invented")
    if receipt.get("receipt_identity_sha256") != receipt_identity(receipt):
        raise ReceiptError("receipt identity does not recompute")
    missing = [n for n in G1_TRUSTED_EXPECTED if n not in expected]
    if missing:
        raise ReceiptError(f"expected identities from the trusted records are missing: {missing}")
    bindings = receipt.get("bindings") or {}
    for name in G1_REQUIRED_BINDINGS:
        if bindings.get(name) in (None, "", {}):
            raise ReceiptError(f"binding {name} is missing")
    if bindings.get("amendment_id") != AMENDMENT_001_ID:
        raise ReceiptError("receipt is not bound to protocol Amendment 001")
    for name, value in expected.items():
        if bindings.get(name) != value:
            raise ReceiptError(f"binding {name} differs from the expected identity")
    for name in (*G1_TRUSTED_EXPECTED[:5], "entered_keys_sha256", "calendar_hash"):
        if not _HEX64.fullmatch(str(bindings[name])):
            raise ReceiptError(f"binding {name} is not a SHA-256")
    for name in ("implementation_commit", "baseline_commit"):
        if not _HEX40.fullmatch(str(bindings[name])):
            raise ReceiptError(f"binding {name} is not a commit id")
    env = bindings["execution_environment"]
    if type(env) is not dict or not env.get("name") or env.get("os_isolation_tested") is not True:
        raise ReceiptError("tested OS-level isolation is required in the execution environment binding")
    if bindings["artifact_tier"] != "HISTORICAL":
        raise ReceiptError("G1 inspects the historical outcome artifacts")
    grants = receipt.get("grants")
    if type(grants) is not list or set(grants) != G1_GRANTS or len(grants) != len(set(grants)) or set(grants) & G1_FORBIDDEN_GRANTS:
        raise ReceiptError("G1 grants must be exactly OUTCOME_STRUCTURE_READ")
    access = receipt.get("access") or {}
    scope = access.get("artifact_scope") or {}
    if (not scope.get("manifest_sha256") or scope.get("manifest_sha256") != bindings["artifact_manifest_sha256"]
            or type(scope.get("files")) is not int or scope["files"] < 1 or scope.get("role") != "records"):
        raise ReceiptError("exact artifact scope is not bound")
    if not access.get("permitted_fields") or not access.get("prohibited_fields") or not set(G1_PROHIBITED) <= set(access["prohibited_fields"]):
        raise ReceiptError("permitted fields and the registered prohibited fields are required")
    for denied in ("evaluation", "delay5", "value_manifest_files", "scoring"):
        if denied not in access.get("denied_artifacts", []):
            raise ReceiptError(f"denied artifact class {denied} is not declared")
    flags = access.get("release_restrictions") or {}
    if flags.get("values_emitted_in_any_output") is not False or flags.get("evaluator_or_classifier_may_load") is not False:
        raise ReceiptError("G1 release restrictions are incomplete")
    return frozenset(grants)


def require_scoring_authority(receipt: Mapping[str, Any], expected: Mapping[str, Any], *, run_id: str | None = None,
                              schema: str | None = None, grants: list[str] | None = None, field_scope: Mapping[str, Any] | None = None,
                              binding_keys: tuple[str, ...] | None = None,
                              implementation_ok: Callable[[str], bool] | None = None) -> frozenset:
    """The scoring-class validator and the only door to the scoring path. Independent of the launcher's own receipt checks (both must pass).

    A G1, structural, census or decoy receipt is refused by class. A scoring receipt is accepted only when every one of these holds, each
    compared with values the CALLER (the launcher) derived or registered, never with values the receipt supplies:
      * class and schema; status AUTHORIZED; the canonical identity recomputes (a draft or edited receipt fails here);
      * authorization: authorized true, role PROJECT_OWNER, approval EXPLICIT_OWNER_WRITTEN_APPROVAL, and the owner record hash equal to the
        hash of the registered owner record (``expected['owner_authorization_record_sha256']``, which is ABSENT when no record exists);
      * run id (one run), grants (exactly the registered single grant), field scope (equal to the registered scope);
      * the binding set is exactly the registered set and every binding equals the independently derived expectation (the implementation
        commit through ``implementation_ok``: an ancestor with unchanged implementation paths).
    The context keywords are required: without them the receipt cannot be checked and is refused. Nothing here reads a value file."""
    if receipt.get("class") != SCORING:
        raise ReceiptError(f"scoring requires a {SCORING}; a {receipt.get('class')!r} receipt carries no scoring authority")
    if None in (run_id, schema, grants, field_scope, binding_keys):
        raise ReceiptError("the scoring-class validator needs the registered run, schema, grants, field scope and binding set")
    if receipt.get("schema") != schema:
        raise ReceiptError("scoring receipt schema differs from the registered schema")
    if receipt.get("status") != "AUTHORIZED":
        raise ReceiptError("scoring receipt is not AUTHORIZED (drafts never authorize anything)")
    if receipt.get("receipt_identity_sha256") != receipt_identity(receipt):
        raise ReceiptError("scoring receipt identity does not recompute")
    auth = receipt.get("authorization")
    record_hash = expected.get("owner_authorization_record_sha256")
    if (type(auth) is not dict or auth.get("authorized") is not True or auth.get("role") != "PROJECT_OWNER"
            or auth.get("approval") != "EXPLICIT_OWNER_WRITTEN_APPROVAL" or not _HEX64.fullmatch(str(record_hash))
            or auth.get("authorization_record_sha256") != record_hash):
        raise ReceiptError("scoring receipt does not carry the registered owner scoring authorization")
    if receipt.get("run_id") != run_id:
        raise ReceiptError("scoring receipt names another run")
    if type(receipt.get("grants")) is not list or receipt["grants"] != list(grants) or not receipt["grants"]:
        raise ReceiptError("scoring receipt grants differ from the single registered grant")
    if receipt.get("field_scope") != field_scope:
        raise ReceiptError("scoring receipt field scope differs from the registered field scope")
    bindings = receipt.get("bindings")
    if type(bindings) is not dict or set(bindings) != set(binding_keys):
        raise ReceiptError("scoring receipt binding set differs from the registered set")
    for key in binding_keys:
        if key == "implementation_commit":
            if implementation_ok is None or not _HEX40.fullmatch(str(bindings[key])) or not implementation_ok(bindings[key]):
                raise ReceiptError("scoring receipt implementation commit is not the running implementation")
        elif bindings[key] != expected.get(key):
            raise ReceiptError(f"scoring receipt binding {key} differs from the independently derived expectation")
    return frozenset(grants)
