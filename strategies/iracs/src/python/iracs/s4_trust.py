"""IR011-S4 trusted-evidence validators for the scoring launcher (Final Execution Controls, delta audit A03).

Delta audit 001 found that the launcher hashed the matrix, preflight and owner record as found. A hash proves which bytes were read, not that the
evidence is complete, passed, bound to this implementation or accepted by the owner. Every validator here parses the evidence and recomputes
what it can from other sealed or pinned sources; none trusts a flag that the evidence states about itself. Outcome-free: no value file is read.

All validators raise ``TrustError``. The launcher turns it into a ``LaunchError`` before it reserves a run id or changes any output.
"""
from __future__ import annotations

import json
import os
import platform
import re
import stat
import subprocess
import sys
from collections.abc import Mapping
from hashlib import sha256
from pathlib import Path
from typing import Callable, Any

from .s3_broker import canonical
from .s3_receipts import ReceiptError, receipt_identity
from .s4_preflight import completeness_blockers
from .s4_receipts import validate_g1_receipt

MATRIX_SCHEMA = "IRACS-IR011-A001-TRACEABILITY-MATRIX-6"
MATRIX_REVISION = 6
REVIEWED_SCHEMA = "IRACS-IR011-S4-REVIEWED-EVIDENCE-1"
PREFLIGHT_SCHEMA = "IRACS-IR011-S4-LOCKED-PREFLIGHT-1"
OWNER_RECORD_SCHEMA = "IRACS-IR011-S4-OWNER-SCORING-AUTHORIZATION-1"
ENVIRONMENT_SCHEMA = "IRACS-IR011-S4-EXECUTION-ENVIRONMENT-1"
_HEX64 = re.compile(r"[0-9a-f]{64}")
_HEX40 = re.compile(r"[0-9a-f]{40}")
OWNER_RECORD_FENCE = re.compile(r"```json\n(.*?)\n```", re.S)


class TrustError(RuntimeError):
    """Evidence is missing, incomplete, failed, forged or bound to something else."""


def _sha(data: bytes) -> str:
    return sha256(data).hexdigest()


def _json(raw: bytes, what: str, *, exact: bool = True) -> Any:
    """Strict JSON. ``exact`` (every scientific or identity document) refuses any non-integer number; a test record's only such field is its
    wall-clock ``seconds``, which no decision uses, so test records are read with ``exact=False`` (non-finite constants are still refused)."""
    def refuse(value):
        raise TrustError(f"{what}: non-exact JSON number {value!r}")
    try:
        return json.loads(raw.decode("utf-8"), parse_float=None if not exact else refuse, parse_constant=refuse)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise TrustError(f"{what} is not valid JSON: {exc}") from None


# ------------------------------------------------------------------------------------------------------------------ traceability matrix
CARRIED = "CARRIED_FROM_REVISION_3"
TEST_RECORD_DIR = "research/IR011-S4-readiness/final-controls/closure-001/test-records"
ASSERTION_EVIDENCE = "research/IR011-S4-readiness/final-controls/closure-001/assertion-evidence.json"


def independent_class(row: Mapping[str, Any]) -> str:
    basis = row.get("independent_basis") or ""
    return "NAMED" if basis.startswith("NAMED") else "CARRIED" if basis.startswith(CARRIED) else "NONE"


def row_fingerprint(row: Mapping[str, Any]) -> dict[str, Any]:
    """The reviewed identity of one matrix row: what clause it is, what it requires, whether it is deferred, how its independent inference is
    established and exactly which tests it cites. Recorded test statuses are evidence, not identity, and are not part of it."""
    evidence = row.get("assertion_evidence") or {}
    return {"unit": row["unit"], "kind": row.get("kind"), "clause_text_sha256": row.get("clause_text_sha256"), "text_status": row.get("text_status"),
            "requires": {k: bool(v) for k, v in sorted(row["requires"].items())}, "deferred": bool(row["state"]["deferred_not_verified"]),
            "independent_class": independent_class(row), "tests": sorted(row.get("test_refs", [])),
            "direct": sorted(e["test"] for e in evidence.get("direct", [])), "independent": sorted(e["test"] for e in evidence.get("independent", []))}


def reviewed_counts(rows: list[Mapping[str, Any]]) -> dict[str, int]:
    live = [r for r in rows if not r["deferred"]]
    independent = [r for r in live if r["requires"].get("independent_inference_verification")]
    return {"rows": len(rows), "deferred_later_rows": len(rows) - len(live),
            "mapping_required": sum(1 for r in live if r["requires"].get("production_code_mapping")),
            "independent_required": len(independent), "independent_named": sum(1 for r in independent if r["independent_class"] == "NAMED"),
            "independent_carried": sum(1 for r in independent if r["independent_class"] == "CARRIED")}


def reviewed_from_matrix(matrix: Mapping[str, Any], *, accepted_matrix: Mapping[str, str], assertion_evidence: Mapping[str, str],
                         required_modules: Mapping[str, list[str]]) -> dict[str, Any]:
    """Build the reviewed evidence inventory from a matrix the owner's reviewer accepted. The inventory is committed with the implementation
    and its digest is pinned in the launcher, so a narrower, edited or renamed matrix can never describe itself into acceptance."""
    rows = sorted((row_fingerprint(r) for r in matrix["units"]), key=lambda r: r["unit"])
    return {"schema": REVIEWED_SCHEMA, "matrix_schema": MATRIX_SCHEMA, "matrix_revision": MATRIX_REVISION, "counts": reviewed_counts(rows),
            "rows": rows, "carry_forward": dict(accepted_matrix), "assertion_evidence": dict(assertion_evidence),
            "required_test_modules": {k: sorted(v) for k, v in sorted(required_modules.items())}}


def load_reviewed(ir: Path, rel: str, pin: str) -> dict[str, Any]:
    """The reviewed inventory, authenticated against its pinned identity before it is parsed."""
    path = ir / rel
    if not path.is_file():
        raise TrustError("the reviewed evidence inventory is missing")
    raw = path.read_bytes()
    if _sha(raw) != pin:
        raise TrustError("the reviewed evidence inventory differs from its pinned identity")
    reviewed = _json(raw, "reviewed evidence inventory")
    if reviewed.get("schema") != REVIEWED_SCHEMA:
        raise TrustError("the reviewed evidence inventory schema differs")
    return reviewed


def validate_matrix(raw: bytes, *, ir: Path, pins: Mapping[str, Any], reviewed: Mapping[str, Any],
                    implementation_ok: Callable[[str], bool]) -> dict[str, Any]:
    """The matrix is exactly the reviewed one, complete, and every cited test passed in a record the reviewed rules accept.

    Closure audit FC-A1: the matrix cannot define its own requirements. Its row identities, requirements, deferrals, cited tests and
    independent-inference basis are compared with the reviewed inventory whose digest the launcher pins; carried independent evidence is
    reconciled with the accepted earlier matrix whose digest the inventory pins; and every recorded test run must be a required (platform,
    module) pair, exactly once, at the bound implementation or an ancestor with unchanged implementation paths. The matrix's coverage block
    is compared with the recount and never used as the evidence."""
    matrix = _json(raw, "traceability matrix")
    if matrix.get("schema") != reviewed["matrix_schema"] or matrix.get("revision") != reviewed["matrix_revision"]:
        raise TrustError("traceability matrix is not the reviewed revision")
    if (matrix.get("protocol_core_hash") != pins["protocol_core_hash"]
            or matrix.get("amendment_registration_record_sha256") != pins["registration_hash"]):
        raise TrustError("traceability matrix is bound to another protocol core or registration")
    evidence_ref = reviewed["assertion_evidence"]
    evidence = ir / evidence_ref["path"]
    if (not evidence.is_file() or _sha(evidence.read_bytes()) != evidence_ref["sha256"]
            or matrix.get("assertion_evidence_sha256") != evidence_ref["sha256"]):
        raise TrustError("traceability matrix does not name the reviewed assertion evidence")
    units = matrix.get("units")
    if not isinstance(units, list) or not units:
        raise TrustError("traceability matrix has no rows")
    names = [u.get("unit") for u in units]
    if len(set(names)) != len(names):
        raise TrustError("traceability matrix repeats a row")
    found = {r["unit"]: r for r in (row_fingerprint(u) for u in units)}
    expected = {r["unit"]: r for r in reviewed["rows"]}
    if set(found) != set(expected):
        missing, extra = sorted(set(expected) - set(found)), sorted(set(found) - set(expected))
        raise TrustError(f"traceability matrix rows differ from the reviewed clause inventory: missing {missing[:6]}, unreviewed {extra[:6]}")
    changed = sorted(u for u in expected if found[u] != expected[u])
    if changed:
        raise TrustError(f"traceability matrix rows differ from the reviewed requirements, deferrals or cited tests: {changed[:6]}")
    _carry_forward(units, reviewed, ir)
    records = _locate_test_records(matrix, ir, reviewed, implementation_ok)
    status = _merged_status(records)
    required = mapped = independent_required = independent_ok = deferred = 0
    for row in units:
        state, requires = row["state"], row["requires"]
        if state["deferred_not_verified"]:
            deferred += 1
            continue
        if requires["production_code_mapping"]:
            required += 1
            cited = list(row.get("test_refs", []))
            if state["code_and_test_mapped"] is not True or not cited or any(not _test_passed(t, status) for t in cited):
                raise TrustError(f"matrix row {row['unit']} is not mapped to passing recorded tests")
            mapped += 1
        for key in ("direct", "independent"):
            for entry in (row.get("assertion_evidence") or {}).get(key, []):
                if not _test_passed(entry["test"], status):
                    raise TrustError(f"matrix row {row['unit']}: assertion {entry['test']} has no recorded PASS")
        if requires["independent_inference_verification"]:
            independent_required += 1
            if state["independent_inference_verified"] is not True:
                raise TrustError(f"matrix row {row['unit']} lacks verified independent inference")
            independent_ok += 1
    blockers = completeness_blockers({"units": units, "unmarked_amended_text_requiring_markers_or_owner_decision": []})
    if blockers or matrix.get("completeness_blockers") != []:
        raise TrustError(f"traceability matrix has completeness blockers: {len(blockers)}")
    counts = reviewed["counts"]
    recount = {"rows": len(units), "deferred_later_rows": deferred, "mapping_required": required, "independent_required": independent_required}
    if any(counts.get(k) != v for k, v in recount.items()) or independent_ok != counts["independent_required"] or mapped != counts["mapping_required"]:
        raise TrustError("traceability matrix recount differs from the reviewed counts")
    coverage = matrix.get("coverage", {})
    block = {"rows": len(units), "deferred_later_stage_rows": deferred, "require_code_and_test_mapping": required,
             "code_and_test_mapped_with_passed_tests": mapped, "require_independent_inference_verification": independent_required,
             "independent_inference_verified": independent_ok}
    if any(coverage.get(k) != v for k, v in block.items()):
        raise TrustError("traceability matrix coverage block differs from the recount of its rows")
    return {"rows": len(units), "mapped": mapped, "independent_verified": independent_ok, "deferred_later_rows": deferred,
            "recorded_test_runs": len(records), "reviewed_rows": len(expected), "carried_rows_reconciled": counts["independent_carried"], "blockers": 0}


def _carry_forward(units: list[Mapping[str, Any]], reviewed: Mapping[str, Any], ir: Path) -> None:
    """Every carried independent-inference row is reconciled with the accepted earlier matrix (pinned by digest): the same clause text, the same
    carried basis and a verified state there. Nothing is carried that the accepted matrix does not hold."""
    carried = [u for u in units if independent_class(u) == "CARRIED"]
    if not carried:
        return
    reference = reviewed["carry_forward"]
    path = ir / reference["path"]
    if not path.is_file() or _sha(path.read_bytes()) != reference["sha256"]:
        raise TrustError("the accepted earlier matrix named for carried evidence is missing or differs from its pinned identity")
    accepted = {u["unit"]: u for u in _json(path.read_bytes(), "accepted earlier matrix")["units"]}
    for row in carried:
        old = accepted.get(row["unit"])
        if (old is None or old.get("clause_text_sha256") != row.get("clause_text_sha256") or old.get("independent_basis") != row.get("independent_basis")
                or old.get("independent_implementation_test") != row.get("independent_implementation_test")
                or old.get("s2_final_disposition") != row.get("s2_final_disposition")
                or (old.get("state") or {}).get("independent_inference_verified") is not True):
            raise TrustError(f"matrix row {row['unit']} carries independent evidence that the accepted earlier matrix does not hold")


def _locate_test_records(matrix: Mapping[str, Any], ir: Path, reviewed: Mapping[str, Any],
                         implementation_ok: Callable[[str], bool]) -> list[dict[str, Any]]:
    base = ir / TEST_RECORD_DIR
    by_hash = {_sha(p.read_bytes()): p for p in sorted(base.rglob("record-*.json"))} if base.is_dir() else {}
    out, pairs = [], []
    for entry in matrix.get("test_records", []):
        path = by_hash.get(entry.get("sha256"))
        if path is None:
            raise TrustError("a test record named by the matrix is not in the retained test-records directory")
        record = _json(path.read_bytes(), "test record", exact=False)
        totals = record.get("totals", {})
        if totals.get("FAIL") or totals.get("ERROR") or record.get("implementation_paths_modified_since_head") is not False:
            raise TrustError(f"test record {path.name} reports a failure or a modified implementation tree")
        if any(v in ("ERROR", "FAIL") for v in record.get("tests", {}).values()):
            raise TrustError(f"test record {path.name} holds a failed test")
        head = record.get("head")
        if not isinstance(head, str) or not implementation_ok(head):
            raise TrustError(f"test record {path.name} was taken at {str(head)[:12]}, not the bound implementation or an ancestor with unchanged paths")
        modules = record.get("modules") or []
        if len(modules) != 1:
            raise TrustError(f"test record {path.name} does not name exactly one test module")
        pairs.append((str(record.get("platform")), modules[0]))
        out.append(record)
    required = {(platform, module) for platform, modules in reviewed["required_test_modules"].items() for module in modules}
    if len(set(pairs)) != len(pairs) or set(pairs) != required:
        missing, extra = sorted(required - set(pairs)), sorted(set(pairs) - required)
        raise TrustError(f"the matrix cites test records other than the reviewed set: missing {missing[:5]}, unreviewed {extra[:5]}, "
                         f"duplicates {len(pairs) - len(set(pairs))}")
    return out


def _merged_status(records: list[Mapping[str, Any]]) -> dict[str, set[str]]:
    seen: dict[str, set[str]] = {}
    for record in records:
        for test, state in record["tests"].items():
            seen.setdefault(test, set()).add(state)
    return seen


def _test_passed(ref: str, status: Mapping[str, set[str]]) -> bool:
    parts = ref.split("::")
    file, method, cls = parts[0], parts[-1], (parts[1] if len(parts) == 3 else None)
    hits = [s for key, s in status.items() if key.split("::")[0] == file and key.split("::")[-1] == method
            and (cls is None or key.split("::")[1] == cls)]
    return bool(hits) and all("FAIL" not in s and "ERROR" not in s for s in hits) and any("PASS" in s for s in hits)


# ------------------------------------------------------------------------------------------------------------------ preflight
def _same_implementation(bound: Any, trusted: Mapping[str, Any], implementation_ok: Callable[[str], bool] | None) -> bool:
    """The bound commit is the running commit, or an ancestor of it with the implementation paths unchanged since (later commits add only
    documents, such as this evidence or the owner's record). The decision is the launcher's, never the document's."""
    return bound == trusted.get("implementation_commit") or bool(implementation_ok and isinstance(bound, str) and implementation_ok(bound))


PROTECTED_ROOTS = ("run006", "values", "runs", "work")


def validate_preflight(raw: bytes, *, trusted_public: Mapping[str, Any], environment_sha256: str, package_sha256: str,
                       scoring_execution_enabled: bool, registered_run_id: str, spec: Mapping[str, Any],
                       implementation_ok: Callable[[str], bool] | None = None) -> dict[str, Any]:
    """A locked, outcome-free production dry launch that PASSED every step and is bound to this package and environment. It does not bind
    the matrix: the receipt binds both.

    The preflight must record the scoring-flag state of the implementation that validates it (``scoring_execution_enabled``, the running
    launcher's value, passed by the caller). The flag is part of the bound package, so a preflight of another build is refused twice. What the
    preflight must always show is that it read no outcome: zero value files read, zero opened, and no scoring started.

    Closeout AC-A2: it is admission evidence for the one registered run only. It must name ``registered_run_id``, record that no bootstrap and no
    census rerun happened, record the operator's denial for every protected root, and its measured environment (which carries the measured
    deployment) must hash to the identity the launcher measured itself, name the registered service account, and agree with the bound
    ``execution_environment_sha256`` and the package block."""
    report = _json(raw, "preflight")
    if report.get("schema") != PREFLIGHT_SCHEMA or report.get("status") != "PASS":
        raise TrustError("preflight is not a PASSed locked preflight")
    boundary = report.get("boundary")
    if (report.get("mode") != "PRODUCTION" or report.get("value_files_read") != 0 or type(report.get("value_files_read")) is not int
            or type(boundary) is not dict or boundary.get("value_files_opened") != 0 or type(boundary.get("value_files_opened")) is not int
            or boundary.get("scoring_started") is not False or boundary.get("outcomes_classified") is not False):
        raise TrustError("preflight is not an outcome-free production dry launch (no value read, no scoring started)")
    if type(scoring_execution_enabled) is not bool or report.get("scoring_execution_enabled") is not scoring_execution_enabled:
        raise TrustError("preflight records another scoring-flag state than the implementation that validates it")
    if report.get("run_id_checked") != registered_run_id or not isinstance(registered_run_id, str):
        raise TrustError("preflight is not for the registered run")
    if boundary.get("bootstrap_run") is not False or boundary.get("census_rerun") is not False:
        raise TrustError("preflight records a bootstrap run or a census rerun inside the dry boundary")
    if report.get("admission") != "FIXED_ROOTS" or (report.get("checks", {}).get("environment", {}).get("measured") or {}).get("admission") != "FIXED_ROOTS":
        raise TrustError("preflight is a diagnostic override run, not fixed-root admission under the dedicated account")
    for step in ("trusted_expectations", "decision_inputs", "value_manifest", "guard_projection", "g1_lineage", "confinement_probes",
                 "environment", "package"):
        block = report.get("checks", {}).get(step)
        if not isinstance(block, dict) or block.get("passed") is not True:
            raise TrustError(f"preflight step {step} did not pass")
    bound = report.get("bindings", {})
    for key, value in (("execution_environment_sha256", environment_sha256), ("execution_package_sha256", package_sha256)):
        if bound.get(key) != value:
            raise TrustError(f"preflight is bound to another {key}")
    for key in ("protocol_core_hash", "registration_hash", "calendar_hash", "stream_registry_hash", "census_decision_seal_sha256",
                "value_inventory_sha256", "guard_projection_sha256", "g1_receipt_identity_sha256", "implementation_commit", "config_sha256",
                "verifier_sha256", "reference_resampler_sha256", "execution_roots_sha256", "field_scope_sha256", "run006_inventory_sha256",
                "normalized_record_chain_sha256", "scoring_manifest_sha256", "value_contract", "amendment_id", "method_id"):
        same = (_same_implementation(bound.get(key), trusted_public, implementation_ok) if key == "implementation_commit"
                else bound.get(key) == trusted_public.get(key))
        if not same:
            raise TrustError(f"preflight binding {key} differs from the trusted expectation")
    probes = report["checks"]["confinement_probes"]
    if probes.get("decoy_only") is not True or probes.get("unexpected_allowed") != 0 or not probes.get("denied", 0) or probes.get("failed") != 0:
        raise TrustError("confinement probes are missing, not decoy-only, or allowed a denied access")
    deployment = report["checks"].get("deployment")
    if not isinstance(deployment, dict) or deployment.get("passed") is not True or deployment.get("operator_denied") is not True:
        raise TrustError("preflight does not record the dedicated-account deployment admission and the operator denial")
    account = spec["service_account"]
    denial = deployment.get("denial")
    paths = denial.get("paths") if isinstance(denial, dict) else None
    if (deployment.get("admission") != "FIXED_ROOTS" or deployment.get("service_account") != account["name"] or not isinstance(paths, list)
            or denial.get("all_denied") is not True or sorted(str(row.get("root")) for row in paths) != sorted(PROTECTED_ROOTS)
            or any(row.get("denied") is not True for row in paths)
            or type(denial.get("operator_uid")) is not int or denial["operator_uid"] in (0, account["uid"])):
        raise TrustError("preflight does not record the denial of a named non-service operator for every protected root")
    environment = report["checks"]["environment"]
    measured = environment.get("measured")
    if not isinstance(measured, dict) or environment_identity(measured) != environment_sha256 \
            or environment.get("identity_sha256") != environment_sha256 or bound.get("execution_environment_sha256") != environment_sha256:
        raise TrustError("the preflight's measured environment is not the environment the launcher measured and the report binds")
    measured_account = (measured.get("deployment") or {}).get("service_account") or {}
    if any(measured_account.get(k) != account[k] for k in ("name", "uid", "gid")):
        raise TrustError("the measured deployment does not name the registered service account")
    if report["checks"]["package"].get("identity_sha256") != package_sha256:
        raise TrustError("the preflight's package block is not the package the launcher measured")
    return {"checks": len(report["checks"]), "denied_probe_accesses": probes["denied"]}


# ------------------------------------------------------------------------------------------------------------------ G1 lineage
def validate_g1_lineage(ir: Path, *, pins: Mapping[str, Any], inventory: list[Mapping[str, Any]], paths: Mapping[str, str]) -> dict[str, Any]:
    """Recompute the retained G1 lineage: receipt, its trusted expectations, the manifest, entered keys, isolation evidence and the
    structural result. The stored identity string is not enough: each document is validated and cross-checked against the others and
    against the value inventory that this scoring run will read."""
    base = ir / paths["g1_dir"]
    receipt = _json((base / "g1-structural-receipt.json").read_bytes(), "G1 receipt")
    manifest_raw = (base / "g1-outcome-manifest.json").read_bytes()
    manifest = _json(manifest_raw, "G1 manifest")
    keys_raw = (base / "g1-entered-keys.json").read_bytes()
    keys = _json(keys_raw, "G1 entered keys")
    result_raw = (base / paths["g1_result"]).read_bytes()
    if pins.get("g1_result_sha256") is not None and _sha(result_raw) != pins["g1_result_sha256"]:
        raise TrustError("G1 structural result bytes differ from the accepted RUN-002 result identity")
    result = _json(result_raw, "G1 structural result")
    probe_raw = (base / "g1-isolation-probe-evidence.json").read_bytes()
    probe = _json(probe_raw, "G1 isolation probe evidence")
    owner_record = ir / "research/IR011-S4-readiness/g1-outcome-structural/owner-authorization-g1.md"
    expected = {
        "protocol_core_hash": pins["protocol_core_hash"], "registration_hash": pins["registration_hash"],
        "authorization_record_sha256": _sha(canonical({"g1_owner_authorization": _sha(owner_record.read_bytes())})),
        "artifact_manifest_sha256": _sha(canonical({k: v for k, v in manifest.items() if k != "manifest_sha256"})),
        "decision_seal_sha256": pins["census_decision_seal_sha256"],
        "entered_keys_sha256": _sha(canonical(keys["keys"])), "calendar_hash": pins["calendar_hash"],
    }
    try:
        validate_g1_receipt(receipt, expected)
    except ReceiptError as exc:
        raise TrustError(f"G1 receipt does not validate against recomputed expectations: {exc}") from None
    if receipt["receipt_identity_sha256"] != pins["g1_receipt_identity_sha256"] or receipt["receipt_identity_sha256"] != receipt_identity(receipt):
        raise TrustError("G1 receipt identity is not the pinned identity")
    if manifest.get("manifest_sha256") != expected["artifact_manifest_sha256"] or manifest.get("scope") != "OUTCOME_STRUCTURE_ONLY":
        raise TrustError("G1 manifest identity or scope differs")
    g1_files = {e["day"]: (e["sha256"], e["bytes"]) for e in manifest["inventory"]["values"].values() if e["role"] == "records"}
    if g1_files != {e["day"]: (e["sha256"], e["length_bytes"]) for e in inventory}:
        raise TrustError("G1 inspected a different set of value files than this scoring run will read")
    env = receipt["bindings"]["execution_environment"]
    if env.get("isolation_evidence_sha256") != _sha(probe_raw) or probe.get("all_expectations_met") is not True or probe.get("failed"):
        raise TrustError("G1 isolation probe evidence is not the evidence bound by the receipt, or an expectation failed")
    if (result.get("schema") != "IRACS-IR011-S4-G1-OUTCOME-STRUCTURAL-RESULT-0.1"
            or result.get("manifest_sha256") != manifest["manifest_sha256"]
            or result.get("receipt_identity_sha256") != receipt["receipt_identity_sha256"]
            or result.get("forbidden_modules_loaded") != [] or result.get("other_files_staged") != 0
            or result.get("staged", {}).get("files") != len(inventory)):
        raise TrustError("G1 structural result is not complete, or is bound to another receipt or manifest")
    inspection = result.get("inspection", {})
    if pins.get("g1_check_keys") is not None and sorted(inspection.get("checks", {})) != sorted(pins["g1_check_keys"]):
        raise TrustError("G1 structural inspection does not carry exactly the accepted check set")
    if inspection.get("findings") != [] or inspection.get("outcome_values_emitted") is not False or not all(inspection.get("checks", {}).values()):
        raise TrustError("G1 structural inspection reports findings or a failed check")
    return {"receipt_identity_sha256": receipt["receipt_identity_sha256"], "manifest_sha256": manifest["manifest_sha256"],
            "files_inspected": len(inventory), "checks_passed": len(inspection["checks"]), "findings": 0}


# ------------------------------------------------------------------------------------------------------------------ owner record
def parse_owner_authorization(raw: bytes) -> dict[str, Any]:
    """The owner scoring authorization record: markdown carrying exactly one fenced JSON object that names one run and what it is bound to."""
    blocks = OWNER_RECORD_FENCE.findall(raw.decode("utf-8"))
    if len(blocks) != 1:
        raise TrustError("owner scoring authorization record must carry exactly one fenced JSON object")
    record = _json(blocks[0].encode("utf-8"), "owner scoring authorization")
    if record.get("schema") != OWNER_RECORD_SCHEMA:
        raise TrustError("owner scoring authorization record schema differs")
    return record


def validate_owner_authorization(raw: bytes, *, trusted: Mapping[str, Any], run_id: str, field_scope_sha256: str, grants: list[str],
                                 implementation_ok: Callable[[str], bool] | None = None,
                                 bound_keys: tuple[str, ...] | None = None) -> dict[str, Any]:
    """The record is the owner's, for this one run, and names exactly the bindings the launcher derived independently."""
    record = parse_owner_authorization(raw)
    if (record.get("authority") != "PROJECT_OWNER" or record.get("approval") != "EXPLICIT_OWNER_WRITTEN_APPROVAL"
            or record.get("run_id") != run_id or record.get("single_run") is not True or record.get("grants") != grants
            or record.get("field_scope_sha256") != field_scope_sha256):
        raise TrustError("owner record is not an explicit owner approval of this one run with the registered grants and field scope")
    required = tuple(bound_keys) if bound_keys else (
        "implementation_commit", "execution_package_sha256", "execution_environment_sha256", "traceability_matrix_sha256", "preflight_sha256",
        "scoring_manifest_sha256", "guard_projection_sha256", "g1_receipt_identity_sha256", "value_inventory_sha256", "verifier_sha256",
        "config_sha256", "execution_roots_sha256", "reference_resampler_sha256", "protocol_core_hash", "registration_hash", "calendar_hash",
        "stream_registry_hash", "census_decision_seal_sha256", "run006_inventory_sha256")
    for key in required:
        same = (_same_implementation(record.get(key), trusted, implementation_ok) if key == "implementation_commit"
               else record.get(key) == trusted.get(key))
        if not same:
            raise TrustError(f"owner record binding {key} differs from the independently derived expectation")
    return record


# ------------------------------------------------------------------------------------------------------------------ environment
def filesystem_type(path: Path) -> str:
    """Type of the filesystem holding ``path``, from the kernel mount table (the longest mount point that prefixes the real path)."""
    real = os.path.realpath(path)
    best, kind = "", "unknown"
    with open("/proc/self/mounts", encoding="utf-8") as handle:
        for line in handle:
            parts = line.split()
            mount = parts[1].replace("\\040", " ")
            if (real == mount or real.startswith(mount.rstrip("/") + "/")) and len(mount) >= len(best):
                best, kind = mount, parts[2]
    return kind


def measure_environment(*, runs: Path, work: Path, admission: str = "DECOY", deployment: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """The exact execution environment, measured. Linux x86-64, Landlock ABI >= 3, libseccomp, unprivileged, native ext4 for the run
    directory and the private work area (rename and hard-link semantics are proven there, not on a drive mount).

    ``admission`` says what the measurement admits: ``FIXED_ROOTS`` (production under the dedicated account: ``deployment`` is the measured
    account, ownership, permission and mount block), ``DIAGNOSTIC_OVERRIDE`` (operator-chosen roots, never admission evidence) or ``DECOY``."""
    import ctypes
    if sys.platform != "linux" or platform.machine() != "x86_64":
        raise TrustError("the locked execution environment is Linux x86-64")
    libc = ctypes.CDLL(None, use_errno=True)
    abi = libc.syscall(444, 0, 0, 1)
    if abi < 3:
        raise TrustError("Landlock ABI 3 or newer is required")
    try:
        seccomp = ctypes.CDLL("libseccomp.so.2")
        seccomp.seccomp_version.restype = ctypes.c_void_p
    except OSError:
        raise TrustError("libseccomp is required") from None
    if os.geteuid() == 0:
        raise TrustError("the locked launch must not run as root")
    interpreter = Path(os.path.realpath(sys.executable))
    for label, path in (("runs", runs), ("work", work)):
        if filesystem_type(path) != "ext4":
            raise TrustError(f"the {label} directory is not on native ext4: {filesystem_type(path)}")
    return {"schema": ENVIRONMENT_SCHEMA, "platform": sys.platform, "machine": platform.machine(), "kernel": platform.release(),
            "python": platform.python_version(), "python_executable_sha256": _sha(interpreter.read_bytes()),
            "landlock_abi": abi, "libseccomp": True, "filesystem": "ext4", "unprivileged": True,
            "isolation": "Landlock ABI 3 filesystem rules plus seccomp socket and tracing denial, no_new_privs",
            "admission": admission, "deployment": dict(deployment) if deployment is not None else None}


def environment_identity(environment: Mapping[str, Any]) -> str:
    return _sha(canonical(dict(environment)))


def _git(ir: Path, *args: str) -> str:
    out = subprocess.run(["git", "-C", str(ir), *args], capture_output=True, text=True, check=False)
    if out.returncode:
        raise TrustError(f"git {' '.join(args[:2])}: {(out.stderr or out.stdout).strip()[:160]}")
    return out.stdout.strip()


def package_files(ir: Path) -> list[str]:
    """Repository-relative (to ``ir``) paths of the immutable execution package: every source module, the verifier and its reference
    resampler, the S4 configuration and the registered protocol documents."""
    names = [f"src/python/iracs/{p.name}" for p in sorted((ir / "src/python/iracs").glob("*.py"))]
    names += ["tests/verify_ir011_synthetic_result.py", "tests/reference_jdmb.py", "config/ir011-seqdecision-s4-exploratory.json"]
    docs = ir / "research/IR011-S1-protocol-preparation"
    names += [p.relative_to(ir).as_posix() for p in sorted(docs.rglob("*")) if p.is_file()]
    return names


def package_identity(ir: Path, commit: str | None = None) -> tuple[str, list[dict[str, str]]]:
    """Identity of the execution package bytes. With ``commit`` the bytes are the committed blobs of that commit (production: the receipt
    names the commit and the working tree is also required to equal it); without it, the working-tree files (decoy tests)."""
    rows = []
    for rel in package_files(ir):
        if commit is not None and _HEX40.fullmatch(commit):
            blob = subprocess.run(["git", "-C", str(ir), "show", f"{commit}:./{rel}"], capture_output=True, check=False)
            if blob.returncode:
                raise TrustError(f"execution package file is not in commit {commit[:12]}: {rel}")
            data = blob.stdout
            if data != (ir / rel).read_bytes() and _normalise(data) != _normalise((ir / rel).read_bytes()):
                raise TrustError(f"working-tree package file differs from its committed bytes: {rel}")
        else:
            data = (ir / rel).read_bytes()
        rows.append({"path": rel, "sha256": _sha(_normalise(data))})
    return _sha(canonical(rows)), rows


def _normalise(data: bytes) -> bytes:
    """Line endings are not code: an NTFS checkout may convert them. Identity is taken over LF-normalised bytes."""
    return data.replace(b"\r\n", b"\n")


def mode_octal(path: Path) -> int:
    return stat.S_IMODE(os.lstat(path).st_mode)
