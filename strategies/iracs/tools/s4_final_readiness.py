"""IR011-S4 final readiness artifacts: the inventoried scoring artifact manifest and the UNAUTHORIZED scientific-scoring receipt draft.

Nothing outcome-side is opened. Outcome input identities come from the sealed census manifest value inventory (sealed size and SHA-256),
exactly the list G1 inspected structurally. Decision input identities come from the sealed RUN-006 inventory. The receipt stays a draft: its
authorization is null, its grants are empty, and `validate_receipt` refuses it. Every identity binding is filled with the real value, so that
the single thing missing is the owner's scoring authorization.

Usage: python s4_final_readiness.py IMPLEMENTATION_COMMIT OUTDIR MATRIX_JSON STAGE_B_REPORT G1_R2_DIR
"""
from __future__ import annotations

import json
import subprocess
import sys
from hashlib import sha256
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(REPO / "strategies/iracs/src/python")]
from iracs import s3_receipts as rc  # noqa: E402
from iracs import s4_preflight  # noqa: E402
from iracs.s3_broker import canonical  # noqa: E402
from iracs.seqdecision_protocol import AMENDMENT_001_ID, AMENDMENT_001_RELATIVE_DIR, load_and_validate_amendment_001  # noqa: E402

IR = REPO / "strategies/iracs"
RUN006 = Path("C:/Workspaces/sharedData/IRACS/runs/IR011-S3-C-CENSUS-RUN-006")
S3C = IR / "research/IR011-S3-historical-support-census/s3-c-historical-census"
S4 = IR / "research/IR011-S4-readiness"


def sha(path) -> str:
    return sha256(Path(path).read_bytes()).hexdigest()


def main(commit: str, outdir: str, matrix_path: str, stage_b_path: str, g1_dir: str) -> dict:
    head = subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    if commit != head or subprocess.run(["git", "-C", str(REPO), "status", "--porcelain", "--", "strategies/iracs/src", "strategies/iracs/tools",
                                         "strategies/iracs/config"], capture_output=True, text=True).stdout.strip():
        raise SystemExit("STOP: the implementation commit is not HEAD, or src, tools or config differ from it")
    out, g1 = Path(outdir), Path(g1_dir)
    out.mkdir(parents=True, exist_ok=True)
    amended = load_and_validate_amendment_001(REPO)
    core = amended["protocol_core_hash"]
    registration_hash = (REPO / AMENDMENT_001_RELATIVE_DIR / "registration_record.sha256").read_text(encoding="ascii").strip()
    matrix = json.loads(Path(matrix_path).read_bytes())
    coverage = matrix["coverage"]
    if not coverage["s4_completeness_rule_satisfied"]:
        raise SystemExit("STOP: the traceability completeness rule is not satisfied")
    stage_b = json.loads(Path(stage_b_path).read_bytes())
    if not stage_b["all_passed"]:
        raise SystemExit("STOP: the Stage B preflight did not pass")
    registry = json.loads((S4 / "stream-registry-exploratory-148.json").read_bytes())
    census = json.loads((RUN006 / "census-result.json").read_bytes())
    g1_manifest = json.loads((g1 / "g1-outcome-manifest.json").read_bytes())
    g1_receipt = json.loads((g1 / "g1-structural-receipt.json").read_bytes())
    g1_run = json.loads((g1 / "run-002/outcome-structural-result.json").read_bytes())
    listed = {}
    for line in (RUN006 / "inventory.sha256").read_text().splitlines():
        digest, name = line.split(" *./", 1)
        listed[name] = digest
    decision_files = [{"path": name, "day": name.split("day-")[1][:10] if "day-" in name else "ALL", "sha256": digest,
                       "length_bytes": (RUN006 / name).stat().st_size, "role": "WORKER_DAY" if name.startswith("workers/") else "RUN_LEVEL"}
                      for name, digest in sorted(listed.items()) if name.startswith("workers/") and name.endswith(".json") and "/day-" in name]
    run_level = [{"path": n, "day": "ALL", "sha256": listed[n], "length_bytes": (RUN006 / n).stat().st_size, "role": "RUN_LEVEL"}
                 for n in ("decision-seal.json", "normalized-records.jsonl", "census-result.json", "census-complete.json")]
    values = [{"path": rel, "day": e["day"], "sha256": e["sha256"], "length_bytes": e["bytes"], "role": "VALUE_RECORDS"}
              for rel, e in sorted(g1_manifest["inventory"]["values"].items(), key=lambda kv: kv[1]["day"])]
    calendar = len(g1_manifest["calendar"])
    manifest = {
        "schema": "IRACS-IR011-S4-SCORING-ARTIFACT-MANIFEST-1", "status": "INVENTORIED_UNAUTHORIZED_NO_SCORING_ACCESS", "authorization": None,
        "purpose": "Exact identities S4 scoring would consume. Inventoried from sealed inventories only; no value file was opened to build it. Inventory is not authorization.",
        "tier": "EXPLORATORY", "protocol_core_hash": core, "amendment_id": AMENDMENT_001_ID, "calendar_hash": g1_receipt["bindings"]["calendar_hash"],
        "calendar_dates": calendar, "variants": 26, "stream_registry_sha256": sha(S4 / "stream-registry-exploratory-148.json"),
        "decision_inputs": {"source": "S3-C RUN-006 sealed outcome-free decisions (reused, never rerun)", "run_identity": census["run_identity"],
                            "root": "runs/IR011-S3-C-CENSUS-RUN-006 under the shared IRACS data directory", "decision_seal_sha256": census["decision_seal_sha256"],
                            "normalized_record_chain_sha256": census["normalized_record_chain_sha256"],
                            "census_receipt_identity_sha256": census["census_receipt_identity_sha256"], "decision_records_expected": 148 * 26,
                            "files": [*run_level, *decision_files], "stage_b_reuse_verified": stage_b["checks"]["sealed_decision_reuse"]["pass"]},
        "outcome_inputs": {"source": "IR010-001 value ledger records (the artifacts inspected structurally under G1)", "root": g1_manifest["roots"]["values"],
                           "role": "OUTCOME_VALUE_RECORDS_FOR_ENTERED_CLOCKS", "consumed_by": "s4_outcome_adapter then classify_outcome via join_outcomes",
                           "parent_census_manifest_sha256": g1_manifest["parent_census_manifest_sha256"], "g1_manifest_sha256": g1_manifest["manifest_sha256"],
                           "g1_receipt_identity_sha256": g1_receipt["receipt_identity_sha256"], "g1_structural_result_sha256": sha(g1 / "run-002/outcome-structural-result.json"),
                           "inventory_sha256": sha256(canonical(values)).hexdigest(), "value_access": "NOT_GRANTED",
                           "access_granted_so_far": "STRUCTURE_ONLY (G1): no value, no state count, no classification",
                           "scoring_receipt_required": "SCIENTIFIC_SCORING_RECEIPT with owner authorization, field-level value grant and release restrictions",
                           "contract": {"row_schema": "IRACS-RISK-VALUES-0.1", "contract": "IRACS-DATA-0.2", "horizon_keys": ["H15", "H30", "H60", "H120", "UNTIL_1545"],
                                        "cell_state_field": "state", "state_vocabulary": ["COMPLETE", "PARTIAL"], "adapter": "iracs.s4_outcome_adapter"},
                           "files": values},
        "guards": {"source": "SEALED_D02_PROJECTION_ACCEPTED_BY_OWNER (S3-C)", "R0": "8/8 ADEQUATE", "REF": "8/8 ADEQUATE (sealed projection; see owner decisions)",
                   "REF-ALL": "NOT_RECORDED (so PCMP1 can only end INCONCLUSIVE, reason GUARD)"},
        "lineage": {"c_s4_primary_input_manifest": "15e7058748208e07783bf9e72a3da28d7b6408701763a4fa67eb011bd254b791"},
        "outputs_planned": ["exclusive-create result file per run (publish_result)", "independent verification report (verify_published, profile EXPLORATORY)",
                            "scoring receipt identity echoed in the result"],
        "execution_requirements": ["implementation commit recorded in the receipt", "Stage B preflight hash recorded in the receipt",
                                   "streams drawn only from the registered EXPLORATORY registry", "no variant, parameter, margin or floor added or changed"]}
    s4_preflight.validate_scoring_manifest_inventoried(manifest)
    manifest_bytes = canonical(manifest)
    manifest_hash = sha256(manifest_bytes).hexdigest()
    (out / "scoring-artifact-manifest-inventoried-unauthorized.json").write_bytes(manifest_bytes)
    matrix_hash = sha(matrix_path)
    bindings = {
        "protocol_core_hash": core, "registration_hash": registration_hash, "amendment_id": AMENDMENT_001_ID, "artifact_tier": "HISTORICAL",
        "calendar_hash": manifest["calendar_hash"], "stream_registry_hash": manifest["stream_registry_sha256"], "stream_registry_tier": "EXPLORATORY",
        "method_id": s4_preflight.METHOD_ID, "traceability_matrix_sha256": matrix_hash, "traceability_mapping_complete": coverage["traceability_100_percent_established"],
        "independent_inference_mapping_complete": coverage["independent_inference_100_percent_established"],
        "s4_completeness_rule_satisfied": coverage["s4_completeness_rule_satisfied"], "s4_completeness_rule_blockers": [],
        "census_run_identity": census["run_identity"], "census_decision_seal_sha256": census["decision_seal_sha256"],
        "census_normalized_record_chain_sha256": census["normalized_record_chain_sha256"], "census_receipt_identity_sha256": census["census_receipt_identity_sha256"],
        "scoring_manifest_sha256": manifest_hash, "artifact_manifest_sha256": manifest_hash, "s4_implementation_commit": commit,
        "s4_preflight_hash": sha(stage_b_path), "g1_receipt_identity_sha256": g1_receipt["receipt_identity_sha256"],
        "g1_structural_result_sha256": manifest["outcome_inputs"]["g1_structural_result_sha256"], "guards": {"REF-ALL": "NOT_RECORDED"}}
    draft = rc.draft_receipt(rc.SCORING, bindings, [], purpose="UNAUTHORIZED draft. Scientific scoring is not authorized; no outcome value may be read.",
                             requires=["explicit owner authorization of scientific scoring (identity, UTC time, signature or written-approval record)",
                                       "owner review of the inventoried scoring manifest and of the interpretation decisions listed in the handoff",
                                       "owner decision on the REF guard basis (see handoff)",
                                       "a scoring-receipt validator and an enabled execution switch, both added only by that authorization"])
    draft["access"] = {"outcome_artifacts": "NOT_GRANTED", "field_level_grants": {}, "denied_artifacts": ["evaluation", "outcome values", "delay5"],
                       "requested_but_not_granted": {"values": ["horizons.H15|H30|H60|H120.state", "horizons.H15|H30|H60|H120.observedMae", "horizons.H15|H30|H60|H120.mae"],
                                                     "never_requested": ["horizons.UNTIL_1545 in any gate or outcome", "evaluation artifacts", "DELAY5", "rawNetCredit"]},
                       "note": "G1 granted structure only. Scoring access must be granted separately and field by field."}
    draft["receipt_identity_sha256"] = rc.receipt_identity(draft)
    try:
        rc.validate_receipt(draft, rc.SCORING, {})
        reason = ""
    except Exception as exc:  # noqa: BLE001
        reason = str(exc)[:200]
    if not reason:
        raise SystemExit("STOP: a scoring draft validated")
    expected = {"protocol_core_hash": core, "registration_hash": registration_hash, "calendar_hash": manifest["calendar_hash"],
                "stream_registry_hash": bindings["stream_registry_hash"], "traceability_matrix_sha256": matrix_hash,
                "s4_preflight_hash": bindings["s4_preflight_hash"], "artifact_manifest_sha256": manifest_hash,
                "census_decision_seal_sha256": census["decision_seal_sha256"], "s4_implementation_commit": commit, "amendment_id": AMENDMENT_001_ID}
    mismatches = s4_preflight.binding_mismatches(draft["bindings"], expected)
    (out / "draft-scoring-receipt-v5-unauthorized.json").write_bytes(json.dumps(draft, sort_keys=True, indent=1).encode() + b"\n")
    (out / "draft-scoring-receipt-v5-validation-refusal.txt").write_text(f"validate_receipt(draft, SCORING) refused: {reason}\n", encoding="utf-8")
    summary = {"schema": "IRACS-IR011-S4-FINAL-READINESS-0.1", "implementation_commit": commit, "scoring_manifest_sha256": manifest_hash,
               "draft_receipt_identity_sha256": draft["receipt_identity_sha256"], "draft_binding_mismatches": mismatches, "refusal": reason,
               "traceability_matrix_sha256": matrix_hash, "stage_b_report_sha256": bindings["s4_preflight_hash"],
               "units": coverage["units"], "completeness_blockers": coverage["s4_completeness_rule_blockers"]}
    (out / "final-readiness-summary.json").write_bytes(canonical(summary))
    return summary


if __name__ == "__main__":
    print(json.dumps(main(*sys.argv[1:6]), indent=1))
