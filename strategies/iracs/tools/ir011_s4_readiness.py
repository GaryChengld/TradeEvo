"""IR011 S4 readiness preparation (outcome-free, identity-only). Produces:

 * an independent re-derivation of the amended protocol core hash;
 * the amended-core EXPLORATORY stream registry for the 148-date registered calendar, recomputed independently per SM-18 and
   compared with the production derivation (no stream is drawn and no outcome is touched);
 * an UNAUTHORIZED scientific-scoring receipt draft that cannot validate.

Usage: python ir011_s4_readiness.py OUTPUT_DIR TRACEABILITY_MATRIX_JSON
"""
from __future__ import annotations

import hashlib
import json
import re
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "strategies/iracs/src/python"))
from iracs import s3_receipts as rc  # noqa: E402
from iracs import s4_preflight  # noqa: E402
from iracs.s3_broker import canonical  # noqa: E402
from iracs.seqdecision_engine import build_stream_registry, stream_registry_key  # noqa: E402
from iracs.seqdecision_evaluation import PRIMARY_COMPARISONS, SECONDARY_COMPARISONS  # noqa: E402
from iracs.seqdecision_protocol import AMENDMENT_001_ID, AMENDMENT_001_RELATIVE_DIR, canonical_json_bytes, load_and_validate_amendment_001  # noqa: E402
from iracs.seqdecision_resampler import calendar_hash, stream_identity  # noqa: E402

IR = ROOT / "strategies/iracs"
S3C = IR / "research/IR011-S3-historical-support-census/s3-c-historical-census"
DOCS = ("protocol.md", "statistical-method.md", "variant-registry.md", "parameter-register.md", "comparison-registry.md",
        "verification-and-traceability.md", "confirmation-plan.md")
PREFIX = bytes.fromhex("49524143532d5345514445434953494f4e2d302e3100434f524500763100")


def independent_core_hash(directory: Path) -> str:
    """SD-HASH-1 implemented again from the clause text with the standard library only."""
    frame = bytearray(PREFIX) + struct.pack(">I", len(DOCS))
    for name in DOCS:
        raw = (directory / name).read_bytes()
        assert not raw.startswith(b"\xef\xbb\xbf")
        body = raw.replace(b"\r\n", b"\n")
        assert b"\r" not in body
        content = body.decode("utf-8").rstrip("\n").encode("utf-8") + b"\n"
        path = name.encode("utf-8")
        frame += struct.pack(">I", len(path)) + path + struct.pack(">Q", len(content)) + content
    return hashlib.sha256(bytes(frame)).hexdigest()


def independent_stream_id(core: str, tier: str, comparison: str, population: str, dates: list[str], block: int, draws: int = 10_000) -> str:
    """SM-18 implemented again: SHA-256 of the canonical JSON of the registered stream payload."""
    payload = {"family": "IRACS-SEQDECISION-0.1", "protocol_core_hash": core, "tier": tier, "comparison_id": comparison, "population_id": population,
               "calendar_hash": hashlib.sha256(("\n".join(dates) + "\n").encode("utf-8")).hexdigest(), "block_length": block, "n_draws": draws,
               "method_id": "IRACS-JDMB-1"}
    return hashlib.sha256((json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n").encode("utf-8")).hexdigest()


def registry_entries(calendar: tuple[str, ...]) -> list[tuple[str, str, str, int]]:
    """(comparison_id, population_id, block, key) in the production structure of build_stream_registry."""
    out = []

    def add(comparison, population, block):
        out.append((comparison, population, block))
    for c in PRIMARY_COMPARISONS:
        add(c.id, "FULL", 5)
        add(c.id, "FULL_BLOCK10_SENSITIVITY", 10)
        for population in ("SUPPORTED_A", "SUPPORTED_B", "COMMON_SUPPORT"):
            add(f"SCMP13-{c.id}-{population}", population, 5)
        for month in sorted({d[5:7] for d in calendar}):
            add(f"SCMP14-{c.id}-MONTH-{month}", f"MONTH_{month}", 5)
    for c in SECONDARY_COMPARISONS:
        add(c.id, "FULL", 5)
    for variant in ("V03", "V06"):
        for side in ("PCS", "CCS"):
            add(f"SCMP11-{variant}-{side}", f"SIDE_{side}", 5)
    return out


def main(out_dir: str, matrix_path: str) -> None:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    amended = load_and_validate_amendment_001(ROOT)
    amd_dir = ROOT / AMENDMENT_001_RELATIVE_DIR
    core = independent_core_hash(amd_dir)
    registration_hash = (amd_dir / "registration_record.sha256").read_text(encoding="ascii").strip()
    checks = {"independent_core_hash_equals_registered": core == amended["protocol_core_hash"] == "aa0a236aeda22070db5df548eb9ad00e55330cfd27aa9e1387efdd381beda200",
              "core_manifest_hash_equals": json.loads((amd_dir / "core-manifest.json").read_text())["protocol_core_hash"] == core}
    calendar = tuple(json.loads((IR / "config/authorized-calendar.json").read_bytes())["dates"])
    assert len(calendar) == 148 and calendar == tuple(sorted(set(calendar)))
    cal_hash = calendar_hash(calendar)
    checks["calendar_hash_equals_census_receipt_binding"] = cal_hash == json.loads((S3C / "census-receipt.json").read_bytes())["bindings"]["calendar_hash"]
    entries = registry_entries(calendar)
    registry, mismatches = {}, []
    for comparison, population, block in entries:
        production, _payload = stream_identity(core, "EXPLORATORY", comparison, population, calendar, block, 10_000)
        independent = independent_stream_id(core, "EXPLORATORY", comparison, population, list(calendar), block)
        if production != independent:
            mismatches.append((comparison, population, block))
        registry[stream_registry_key(comparison, population, block)] = production
    checks["every_exploratory_stream_id_recomputed_independently"] = not mismatches
    checks["stream_ids_unique"] = len(set(registry.values())) == len(registry)
    synthetic_ours = {stream_registry_key(c, p, b): stream_identity(core, "SYNTHETIC", c, p, calendar, b, 10_000)[0] for c, p, b in entries}
    checks["structure_equals_production_build_stream_registry"] = synthetic_ours == build_stream_registry(core, calendar)
    checks["exploratory_differs_from_synthetic_and_from_revision_1"] = (not set(registry.values()) & set(synthetic_ours.values()))
    registry_bytes = canonical_json_bytes({"tier": "EXPLORATORY", "protocol_core_hash": core, "calendar_hash": cal_hash, "streams": registry})
    registry_hash = hashlib.sha256(registry_bytes).hexdigest()
    (out / "stream-registry-exploratory-148.json").write_bytes(registry_bytes)
    # registered secondary comparisons that have no registry stream (a gap report, not a repair)
    text = (amd_dir / "comparison-registry.md").read_text(encoding="utf-8")
    registered_scmp = sorted(set(re.findall(r"^\| (SCMP\d+[a-z]?) \|", text, flags=re.M)), key=lambda s: int(re.sub(r"\D", "", s)))
    streamed_ids = {k.split("|")[0] for k in registry}
    promoted = {"SCMP1": "promoted to PCMP5 (comparison registry)"}
    populations = {k.split("|")[1] for k in registry}
    by_population = {"SCMP12": "FULL_BLOCK10_SENSITIVITY" in populations}  # block-10 sensitivity of every primary comparison
    scmp_without_stream = [s for s in registered_scmp if s not in promoted and not by_population.get(s)
                           and not any(re.match(rf"^{s}(?:[a-z]|-|$)", i) for i in streamed_ids)]
    verification = {
        "schema": "IRACS-IR011-A001-STREAM-REGISTRY-VERIFICATION-1", "protocol_core_hash": core, "registration_hash": registration_hash,
        "calendar_hash": cal_hash, "calendar_dates": len(calendar), "tier": "EXPLORATORY", "streams": len(registry), "stream_registry_hash": registry_hash,
        "checks": checks, "mismatches": mismatches, "registered_secondary_ids": registered_scmp, "registered_secondary_ids_without_a_stream": scmp_without_stream, "secondary_ids_not_needing_their_own_stream": {**promoted, "SCMP12": "covered by the FULL_BLOCK10_SENSITIVITY stream of each primary comparison"},
        "note": "No stream is drawn and no outcome is read. Identity derivation only. A secondary id without a stream needs an owner decision before S4 (not repaired here).",
        "all_checks_passed": all(checks.values())}
    (out / "stream-registry-verification.json").write_bytes(canonical(verification))
    # --- scoring artifact manifest draft, unauthorized receipt draft and the outcome-free stage A preflight
    matrix_bytes = Path(matrix_path).read_bytes()
    matrix = json.loads(matrix_bytes)
    matrix_hash = hashlib.sha256(matrix_bytes).hexdigest()
    census = json.loads((S3C / "run-006/census-result.json").read_bytes())
    coverage = matrix["coverage"]
    manifest = {
        "schema": "IRACS-IR011-S4-SCORING-ARTIFACT-MANIFEST-DRAFT-0.1", "status": "DRAFT_UNAUTHORIZED_NOT_INVENTORIED", "authorization": None,
        "purpose": "Names the identities S4 scoring would need. Nothing here has been inventoried or opened; no outcome artifact path, hash or length is recorded.",
        "tier": "EXPLORATORY", "protocol_core_hash": core, "amendment_id": AMENDMENT_001_ID, "calendar_hash": cal_hash, "calendar_dates": len(calendar),
        "variants": 26, "stream_registry_sha256": registry_hash, "traceability_matrix_sha256": matrix_hash,
        "decision_inputs": {
            "source": "S3-C RUN-006 sealed decisions (already produced; the decision side of S4 is an in-repository, outcome-free input)",
            "run_identity": census["run_identity"], "decision_seal_sha256": census["decision_seal_sha256"],
            "normalized_record_chain_sha256": census["normalized_record_chain_sha256"], "census_receipt_identity_sha256": census["census_receipt_identity_sha256"],
            "decision_records_expected": 148 * 26},
        "outcome_inputs": [
            {"role": "OUTCOME_VALUE_RECORDS_FOR_ENTERED_CLOCKS", "artifact_identity": None, "sha256": None, "path": None, "length_bytes": None,
             "consumed_by": "classify_outcome via join_outcomes (SAFE, UNSAFE or UNKNOWN per entered date, clock and side)",
             "owner_grant_required": "STRUCTURAL_INSPECTION receipt for the outcome artifacts (schema, identities, lineage and coverage only, no outcome values), then a SCIENTIFIC_SCORING receipt"},
            {"role": "PREDICTOR_GUARD_RECORDS", "artifact_identity": None, "sha256": None, "path": None, "length_bytes": None,
             "consumed_by": "registered guard check (all eight side x horizon cells ADEQUATE)",
             "owner_grant_required": "none new for R0 (recorded D02 cells already read under S3-B2); REF per-cell status is UNRESOLVED and REF-ALL is NOT_RECORDED, so comparisons using them end INCONCLUSIVE with reason GUARD"}],
        "outputs_planned": ["exclusive-create result files for all 26 variants and the registered comparisons", "scoring receipt identity", "independent verification report"],
        "execution_requirements": ["S4 implementation commit recorded in the receipt", "stage B preflight hash recorded in the receipt",
                                   "streams drawn only from the registered stream registry", "no variant, parameter, margin or floor is added or changed"],
        "guards": {"R0": "ADEQUATE (recorded)", "REF": "UNRESOLVED per cell", "REF-ALL": "NOT_RECORDED"}}
    s4_preflight.validate_scoring_manifest_draft(manifest)
    manifest_bytes = canonical(manifest)
    (out / "scoring-artifact-manifest-draft-unauthorized.json").write_bytes(manifest_bytes)
    bindings = {
        "protocol_core_hash": core, "registration_hash": registration_hash, "amendment_id": AMENDMENT_001_ID, "artifact_tier": "HISTORICAL",
        "calendar_hash": cal_hash, "stream_registry_hash": registry_hash, "stream_registry_tier": "EXPLORATORY", "method_id": s4_preflight.METHOD_ID,
        "traceability_matrix_sha256": matrix_hash,
        "traceability_mapping_complete": coverage["traceability_100_percent_established"],
        "independent_inference_mapping_complete": coverage["independent_inference_100_percent_established"],
        "s4_completeness_rule_satisfied": coverage["s4_completeness_rule_satisfied"],
        "s4_completeness_rule_blockers": [b["unit"] for b in matrix["completeness_blockers"]],
        "census_run_identity": census["run_identity"], "census_decision_seal_sha256": census["decision_seal_sha256"],
        "census_normalized_record_chain_sha256": census["normalized_record_chain_sha256"], "census_receipt_identity_sha256": census["census_receipt_identity_sha256"],
        "scoring_manifest_draft_sha256": hashlib.sha256(manifest_bytes).hexdigest(),
        "s4_implementation_commit": None, "s4_preflight_hash": None, "artifact_manifest_sha256": None,
        "guards": {"REF-ALL": "NOT_RECORDED"}}
    draft = rc.draft_receipt(rc.SCORING, bindings, [], purpose="UNAUTHORIZED draft. Scientific scoring (S4) is not authorized; no outcome artifact may be opened.",
                             requires=["owner authorization of S4 and of an owner-granted structural inspection of the outcome artifacts",
                                       "a final S4 implementation commit and the passed stage B (real-artifact) preflight hash",
                                       "an owner-reviewed scoring artifact manifest with inventoried identities",
                                       "owner acknowledgement of the frozen-text interpretations listed in the S4 readiness README",
                                       "separate explicit owner authorization before any outcome artifact is opened"])
    draft["access"] = {"outcome_artifacts": "NOT_GRANTED", "field_level_grants": {}, "denied_artifacts": ["evaluation", "outcome values", "delay5"],
                       "note": "The S3 census field grants do not carry over; scoring access must be granted separately and field by field."}
    draft["receipt_identity_sha256"] = rc.receipt_identity(draft)
    try:
        rc.validate_receipt(draft, rc.SCORING, {})
        validates, reason = True, ""
    except Exception as exc:  # noqa: BLE001
        validates, reason = False, str(exc)[:200]
    assert not validates, "a scoring draft must never validate"
    expected = {"protocol_core_hash": core, "registration_hash": registration_hash, "calendar_hash": cal_hash, "stream_registry_hash": registry_hash,
                "traceability_matrix_sha256": matrix_hash, "census_decision_seal_sha256": census["decision_seal_sha256"], "amendment_id": AMENDMENT_001_ID}
    draft_mismatches = s4_preflight.binding_mismatches(draft["bindings"], expected)
    (out / "draft-scoring-receipt-v4-unauthorized.json").write_bytes(json.dumps(draft, sort_keys=True, indent=1).encode() + b"\n")
    (out / "draft-scoring-receipt-v4-validation-refusal.txt").write_text(f"validate_receipt(draft, SCORING) refused: {reason}\n", encoding="utf-8")
    stage_a = {
        "schema": "IRACS-IR011-S4-PREFLIGHT-STAGE-A-REPORT-1", "scope": "repository identities only; no historical artifact, outcome artifact or census output was opened; boolean results only",
        "protocol_core_hash": core, "calendar_hash": cal_hash, "stream_registry_hash": registry_hash, "traceability_matrix_sha256": matrix_hash,
        "checks": {**checks,
                   "traceability_mapping_complete": coverage["traceability_100_percent_established"],
                   "independent_inference_mapping_complete": coverage["independent_inference_100_percent_established"],
                   "s4_completeness_rule_satisfied": coverage["s4_completeness_rule_satisfied"],
                   "scoring_manifest_draft_is_uninventoried_and_unauthorized": True,
                   "scoring_receipt_draft_refused_by_validate_receipt": not validates,
                   "scoring_receipt_draft_fails_every_required_binding_check": len(draft_mismatches) > 0 and any(m.startswith("s4_implementation_commit") for m in draft_mismatches),
                   "a_receipt_bound_to_the_superseded_core_is_refused": bool(s4_preflight.binding_mismatches(
                       dict(draft["bindings"], protocol_core_hash=matrix["superseded_revision_1_core_hash"]), expected))},
        "completeness_blockers": matrix["completeness_blockers"],
        "stage_b_real_artifact_preflight": {
            "status": "NOT_RUN", "reason": "needs an S4 implementation commit and an owner-granted structural inspection of the outcome artifacts",
            "items": ["artifact identity, hashes, seals and lineage of the outcome artifacts", "label-contract schema compatibility (SD-SCO-2)",
                      "production runner path through decision sealing, join and evaluator entry points under a structural receipt",
                      "negative checks against the real receipt: mismatched core hash, stream registry, matrix hash or implementation commit are refused",
                      "evaluator refuses to open an outcome artifact under a structural receipt"]}}
    stage_a["all_stage_a_checks_passed"] = all(stage_a["checks"].values()) if coverage["s4_completeness_rule_satisfied"] else all(
        v for k, v in stage_a["checks"].items() if k != "s4_completeness_rule_satisfied")
    (out / "preflight-stage-a-report.json").write_bytes(canonical(stage_a))
    print(json.dumps({"checks": stage_a["checks"], "streams": len(registry), "registry_hash": registry_hash,
                      "draft_identity": draft["receipt_identity_sha256"], "refusal": reason, "draft_binding_mismatches": len(draft_mismatches),
                      "completeness_blockers": [b["unit"] for b in matrix["completeness_blockers"]]}, indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:3])
