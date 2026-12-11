"""IR011-S3-C: build the formal OUTCOME_FREE_CENSUS_RECEIPT and the trusted expected-identity file.

Identities come from the registered Amendment 001 files, the S3-C owner authorization record, the census manifest, git, the
isolation evidence and the recorded preflight evidence. The signature is null and the approval time is the one the owner
supplied (recorded as an anomaly in the authorization record). The census receipt authorizes the dedicated census path only;
it can never authorize scoring.
Usage: python s3c_make_receipt.py IMPLEMENTATION_COMMIT
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(REPO / "strategies/iracs/src/python")]
from iracs.s3_reasons import reason_map_identity  # noqa: E402
from iracs.s3_receipts import CENSUS, REQUIRED_RELEASE, WRITTEN_APPROVAL, draft_receipt, receipt_identity, validate_receipt  # noqa: E402
from iracs.s3_runner import calendar_hash  # noqa: E402
from iracs.seqdecision_protocol import AMENDMENT_001_ID, AMENDMENT_001_RELATIVE_DIR, load_and_validate_amendment_001  # noqa: E402

B2 = REPO / "strategies/iracs/research/IR011-S3-historical-support-census/s3-b2-structural-inspection"
C = REPO / "strategies/iracs/research/IR011-S3-historical-support-census/s3-c-historical-census"
APPROVAL_TIME = "2026-12-11T19:00:01Z"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main(commit):
    head = subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    if commit != head:
        raise SystemExit(f"STOP: implementation commit {commit} is not HEAD {head}")
    pre = json.loads((C / "preflight-evidence.json").read_bytes())
    if not pre["all_passed"] or pre["implementation_commit"] != commit:
        raise SystemExit("STOP: the recorded preflight did not pass for this implementation commit")
    amend = load_and_validate_amendment_001(REPO)
    reg_hash = (REPO / AMENDMENT_001_RELATIVE_DIR / "registration_record.sha256").read_text().strip()
    manifest = json.loads((C / "census-manifest.json").read_bytes())
    structural = json.loads((B2 / "structural-inspection-receipt.json").read_bytes())
    calendar = json.loads((REPO / "strategies/iracs/config/authorized-calendar.json").read_bytes())["dates"]
    iso = json.loads((C / "isolation-probe-evidence.json").read_bytes())
    auth_sha = sha(C / "owner-authorization-s3-c.md")
    supp_sha = sha(C / "owner-authorization-s3-c-supplement-2.md")
    if pre["identities"]["supplement_record_sha256"] != supp_sha:
        raise SystemExit("STOP: the preflight does not bind the supplemental authorization record")
    supp3_sha = sha(C / "owner-authorization-s3-c-supplement-3.md")
    if pre["identities"]["supplement_3_record_sha256"] != supp3_sha:
        raise SystemExit("STOP: the preflight does not bind the streaming-repair authorization record")
    env = iso["environment"]
    bindings = {
        "protocol_core_hash": amend["protocol_core_hash"], "registration_hash": reg_hash,
        "registration_commit": "1ca4c2cdee2a28ce0969737f856ca231cf1f784a", "amendment_id": AMENDMENT_001_ID,
        "reason_map_identity": reason_map_identity(), "s2_implementation_commit": "4ebc55d0fcbe89be306d6f04b58e2e9b845d57de",
        "s3_integration_commit": commit, "artifact_manifest_sha256": manifest["manifest_sha256"],
        "authorization_record_sha256": auth_sha, "supplement_record_sha256": supp_sha, "calendar_hash": calendar_hash(calendar),
        "traceability_identity": pre["identities"]["traceability_identity"], "guard_projection_sha256": pre["identities"]["guard_projection_sha256"],
        "structural_manifest_sha256": pre["identities"]["structural_manifest"],
        "execution_environment": {"name": "WSL2 Ubuntu-22.04, native ext4 staging, trusted chronological coordinator and one Landlock/seccomp worker per decision date",
                                  "os_isolation_tested": True, "isolation_evidence_sha256": sha(C / "isolation-probe-evidence.json"),
                                  "kernel": env["kernel"], "landlock_abi": env["landlock_abi"], "filesystem": env["filesystem"], "python": env["python"]},
        "artifact_tier": "HISTORICAL"}
    access = {"field_level_grants": {
                  "forecast": ["day", "minute", "side", "model", "pool", "profile", "limit", "state", "reason", "inputDigest", "n", "selected", "quantile witnesses for derivation"],
                  "support": ["day", "minute", "inputDigest", "eligible", "source_present", "ready", "anchor presence"],
                  "geometry": ["day", "minute", "side", "state", "spot", "ISD"],
                  "values": ["strictly earlier released dates only: anchor and mae at H15, H30, H60, H120, UNTIL_1545, joint, source, contract for sealed selected paths"],
                  "guard": ["sealed D02 projection statuses only; the raw D02 source is never reopened"]},
              "forbidden_fields": ["current-date and later-date value files", "rawNetCredit and any credit field", "observedMae", "evaluation artifacts including D02 raw source",
                                   "DELAY5", "any outcome"],
              "denied_artifacts": ["evaluation", "delay5", "current_or_later_date_values", "control_ledgers"],
              "release_restrictions": dict(REQUIRED_RELEASE)}
    receipt = draft_receipt(CENSUS, bindings, ["FORECAST_SUPPORT", "GEOMETRY", "RELEASED_HISTORICAL_PATH_VALUES"], access=access,
                            structural_receipt_identity=structural["receipt_identity_sha256"], preflight_hash=sha(C / "preflight-evidence.json"),
                            purpose="One outcome-free historical census over the registered 148-date calendar. Scientific scoring is not authorized.")
    receipt["status"] = "AUTHORIZED"
    receipt["authorization"] = {
        "authorized": True, "method": WRITTEN_APPROVAL, "owner_identity": "Gary Cheng", "authority": "Project Owner",
        "authorized_at_utc": APPROVAL_TIME, "signature": None,
        "acknowledgement": "Explicit owner written approval (IR011-S3-C instruction and supplement); conditional on every preflight check passing",
        "scope": "OUTCOME_FREE_CENSUS_ONLY", "authorization_record_sha256": auth_sha, "supplement_record_sha256": supp_sha,
        "supplement_3_record_sha256": supp3_sha, "supplement_approval_time": None, "supplement_3_approval_time": None,
        "note": "the record hash is an integrity check, not independent authentication of the owner; the approval time precedes the S3-B2 approval and is recorded as supplied"}
    receipt["conditions_verified"] = {"preflight_hash": receipt["preflight_hash"], "isolation": iso["all_expectations_met"], "implementation_commit": commit,
                                      "scoring": "not authorized and not reachable"}
    receipt["receipt_identity_sha256"] = receipt_identity(receipt)
    expected = {k: bindings[k] for k in ("protocol_core_hash", "registration_hash", "authorization_record_sha256", "artifact_manifest_sha256",
                                         "s3_integration_commit", "amendment_id", "reason_map_identity", "calendar_hash", "traceability_identity",
                                         "guard_projection_sha256", "supplement_record_sha256")}
    expected["preflight_hash"] = receipt["preflight_hash"]
    exp_for_validation = {k: v for k, v in expected.items() if k != "preflight_hash"}
    validate_receipt(receipt, CENSUS, exp_for_validation, structural_identity=structural["receipt_identity_sha256"])
    (C / "census-receipt.json").write_bytes(json.dumps(receipt, sort_keys=True, indent=1).encode() + b"\n")
    (C / "trusted-expected-identities-census.json").write_bytes(json.dumps(expected, sort_keys=True, indent=1).encode() + b"\n")
    print(json.dumps({"receipt_identity_sha256": receipt["receipt_identity_sha256"], "preflight_hash": receipt["preflight_hash"], "authorization_record_sha256": auth_sha}))


if __name__ == "__main__":
    main(sys.argv[1])
