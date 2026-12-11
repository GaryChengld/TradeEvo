"""IR011-S3-B2: build the formal STRUCTURAL_INSPECTION_RECEIPT and the trusted expected-identity file.

The expected identities are recomputed from the registered Amendment 001 files, the preserved owner authorization
records and the final manifest, and the implementation commit comes from git. The receipt is then validated against
them. Nothing is invented: the signature is null and the approval time is the one the owner supplied.
Usage: python s3b2_make_receipt.py IMPLEMENTATION_COMMIT OUTDIR
"""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(REPO / "strategies/iracs/src/python")]
from iracs.s3_reasons import reason_map_identity  # noqa: E402
from iracs.s3_receipts import STRUCTURAL, WRITTEN_APPROVAL, draft_receipt, receipt_identity, validate_receipt  # noqa: E402
from iracs.s3_runner import calendar_hash  # noqa: E402
from iracs.s3_structural import authorization_identity  # noqa: E402
from iracs.seqdecision_protocol import (AMENDMENT_001_ID, AMENDMENT_001_RELATIVE_DIR,  # noqa: E402
                                        load_and_validate_amendment_001)

D = REPO / "strategies/iracs/research/IR011-S3-historical-support-census/s3-b2-structural-inspection"
APPROVAL_TIME = "2026-12-11T19:43:00Z"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main(commit, outdir):
    head = subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    if commit != head:
        raise SystemExit(f"STOP: implementation commit {commit} is not HEAD {head}")
    amend = load_and_validate_amendment_001(REPO)
    reg_hash = (REPO / AMENDMENT_001_RELATIVE_DIR / "registration_record.sha256").read_text().strip()
    auth = authorization_identity(D / "owner-authorization-s3-b2-preparation.md", D / "owner-authorization-s3-b2-continuation.md")
    manifest = json.loads((D / "artifact-manifest-final.json").read_bytes())
    calendar = json.loads((REPO / "strategies/iracs/config/authorized-calendar.json").read_bytes())["dates"]
    probe = json.loads((D / "isolation-probe-evidence.json").read_bytes())
    if not probe["all_expectations_met"] or probe["implementation_commit"] != commit or probe["manifest_sha256_real"] != manifest["manifest_sha256"]:
        raise SystemExit("STOP: isolation evidence does not pass for this commit and manifest")
    env = probe["environment"]
    bindings = {
        "protocol_core_hash": amend["protocol_core_hash"], "registration_hash": reg_hash,
        "registration_commit": "1ca4c2cdee2a28ce0969737f856ca231cf1f784a", "amendment_id": AMENDMENT_001_ID,
        "reason_map_identity": reason_map_identity(), "s2_implementation_commit": "4ebc55d0fcbe89be306d6f04b58e2e9b845d57de",
        "s3_integration_commit": commit, "artifact_manifest_sha256": manifest["manifest_sha256"],
        "authorization_record_sha256": auth["authorization_record_sha256"], "calendar_hash": calendar_hash(calendar),
        "traceability_identity": sha(D / "traceability-supplement-s3-b2.md"),
        "execution_environment": {"name": "WSL2 Ubuntu-22.04, native ext4 staging, Landlock and seccomp", "os_isolation_tested": True,
                                  "isolation_evidence_sha256": sha(D / "isolation-probe-evidence.json"), "kernel": env["kernel"],
                                  "landlock_abi": env["landlock_abi"], "filesystem": env["filesystem"], "python": env["python"]},
        "artifact_tier": "HISTORICAL"}
    access = {"field_level_grants": {
                  "forecast": ["day", "minute", "side", "model", "pool", "profile", "limit", "state", "reason", "schema", "inputDigest", "n",
                               "comparable_dates", "selected (shape and arity only)", "quantile cells (witness presence flags and state only)"],
                  "support": ["day", "minute", "schema", "contract", "inputDigest", "eligible", "source_present", "history_complete",
                              "opening_complete", "ready (booleans)", "anchor (presence only)"],
                  "geometry": ["day", "minute", "side", "schema", "state", "reason", "sessionEligibility", "observationContract", "spot and ISD (format class only)"],
                  "control": ["day", "parent", "payload", "phase", "schema of ledger phase records"],
                  "guard": ["registered D02 status strings for R0, REF and REF-ALL aggregate and eight side x horizon cells"]},
              "forbidden_fields": ["any value file or value row", "quantile numeric values, paths and joints", "feature raw values",
                                   "rawNetCredit and any credit field", "calibration inputs and every other evaluation artifact", "DELAY5"],
              "denied_artifacts": ["evaluation", "delay5", "values"],
              "release_restrictions": {"earlier_dates_only": True, "strictly_before_decision_date": True, "release_available_before_decision": True,
                                       "sealed_selection_membership": True, "whole_value_ledger_load_forbidden": True, "chronological_processing": True}}
    receipt = draft_receipt(STRUCTURAL, bindings, ["STRUCTURAL_METADATA", "STRUCTURAL_FIELDS", "GUARD_STATUS"], access=access,
                            purpose="Structural inspection of authorized non-value artifacts only. Historical census and scientific scoring are not authorized.")
    receipt["status"] = "AUTHORIZED"
    receipt["authorization"] = {
        "authorized": True, "method": WRITTEN_APPROVAL, "owner_identity": "Gary Cheng", "authority": "Project Owner",
        "authorized_at_utc": APPROVAL_TIME, "signature": None,
        "acknowledgement": "Explicit owner written approval (S3-B2 authorization and continuation); effective only after conditions A to G of continuation section 3 were met",
        "scope": "STRUCTURAL_INSPECTION_ONLY", "authorization_record_sha256": auth["authorization_record_sha256"],
        "preparation_record_sha256": auth["preparation"], "continuation_record_sha256": auth["continuation"],
        "note": "the record hash is an integrity check, not independent authentication of the owner"}
    receipt["conditions_verified"] = {
        "A_final_manifest_complete": manifest["manifest_sha256"], "B_source_identities_verified": "sealed inventories, S4 input manifest, C-S2 seal and D02 identity pinned and checked by the builders and the runner",
        "C_real_manifest_isolation_passed": probe["all_expectations_met"], "D_committed_implementation": commit,
        "E_protocol_identities_match": [amend["protocol_core_hash"], reg_hash], "F_field_boundaries_enforced": "projection tests and isolation probe",
        "G_other_conditions": "signature null; census, scoring and value access not granted"}
    receipt["receipt_identity_sha256"] = receipt_identity(receipt)
    expected = {k: bindings[k] for k in ("protocol_core_hash", "registration_hash", "authorization_record_sha256", "artifact_manifest_sha256",
                                         "s3_integration_commit", "amendment_id", "reason_map_identity", "calendar_hash")}
    validate_receipt(receipt, STRUCTURAL, expected)
    out = Path(outdir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "structural-inspection-receipt.json").write_bytes(json.dumps(receipt, sort_keys=True, indent=1).encode() + b"\n")
    (out / "trusted-expected-identities.json").write_bytes(json.dumps(expected, sort_keys=True, indent=1).encode() + b"\n")
    print(json.dumps({"receipt_identity_sha256": receipt["receipt_identity_sha256"], "authorization_record_sha256": auth["authorization_record_sha256"]}))


if __name__ == "__main__":
    main(*sys.argv[1:3])
