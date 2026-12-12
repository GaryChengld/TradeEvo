"""IR011-S4 G1: build the outcome-structural manifest, entered-key list, trusted expected identities and the G1 receipt.

Nothing outcome-side is opened. The manifest is taken from the sealed census manifest's value-records inventory (sealed sizes and
hashes of the IR010 value ledger), the entered keys come from the sealed RUN-006 decision seal, and the owner approval text is hashed
as written. The owner supplied no signature and no approval time: both stay null.

Usage: python s4_g1_build.py IMPLEMENTATION_COMMIT OUTDIR [ISOLATION_EVIDENCE [REVISION [SUPERSEDED_RECEIPT_IDENTITY]]]
"""
from __future__ import annotations

import json
import subprocess
import sys
from hashlib import sha256
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(REPO / "strategies/iracs/src/python")]
from iracs.s3_receipts import WRITTEN_APPROVAL, receipt_identity  # noqa: E402
from iracs.s3_runner import calendar_hash  # noqa: E402
from iracs.s4_receipts import G1, G1_AUTHORITY, G1_GRANTS, G1_PROHIBITED, G1_SCHEMA, validate_g1_receipt  # noqa: E402
from iracs.seqdecision_protocol import AMENDMENT_001_ID, AMENDMENT_001_RELATIVE_DIR, load_and_validate_amendment_001  # noqa: E402

IRACS = REPO / "strategies/iracs"
CENSUS_MANIFEST = IRACS / "research/IR011-S3-historical-support-census/s3-c-historical-census/census-manifest.json"
S4 = IRACS / "research/IR011-S4-readiness"
G1_DIR = S4 / "g1-outcome-structural"
BASELINE = "216c50434bcf7782a332ae74a7026b830bc1e611"
SEAL_SHA256 = "da0df322c4c259c5da568eeba74325fefd5a8e5e75869497061b95d8530c5154"
SEAL_PATH = Path("C:/Workspaces/sharedData/IRACS/runs/IR011-S3-C-CENSUS-RUN-006/decision-seal.json")
SUPPORT_CONTRACT = "IRACS-DATA-0.2"
REG_COMMIT = "1ca4c2cdee2a28ce0969737f856ca231cf1f784a"


def canonical(value) -> bytes:
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n").encode("utf-8")


def sha(path) -> str:
    return sha256(Path(path).read_bytes()).hexdigest()


def build_manifest(census: dict) -> dict:
    values = {rel: dict(e) for rel, e in census["inventory"]["values"].items() if e["role"] == "records"}
    if sorted(e["day"] for e in values.values()) != sorted(census["calendar"]):
        raise SystemExit("STOP: the sealed value inventory does not cover the registered calendar exactly once")
    manifest = {"schema": "IRACS-IR011-S4-G1-OUTCOME-MANIFEST-0.1", "tier": "HISTORICAL", "scope": "OUTCOME_STRUCTURE_ONLY",
                "roots": {"values": census["roots"]["values"]}, "inventory": {"values": values}, "calendar": list(census["calendar"]),
                "calendar_sha256": census["calendar_sha256"], "parent_census_manifest_sha256": census["manifest_sha256"],
                "support_contract": SUPPORT_CONTRACT, "value_manifest_files_listed": 0, "evaluation_listed": 0, "delay5_listed": 0}
    manifest["manifest_sha256"] = sha256(canonical({k: v for k, v in manifest.items() if k != "manifest_sha256"})).hexdigest()
    return manifest


def entered_keys(seal_path=SEAL_PATH) -> list:
    data = Path(seal_path).read_bytes()
    if sha256(data).hexdigest() != SEAL_SHA256:
        raise SystemExit("STOP: the decision seal differs from the sealed RUN-006 identity")
    records = json.loads(data)["records"]
    return sorted({(r["day"], r["clock"], r["side"]) for r in records if r["action"] == "ENTER"})


def make_receipt(manifest: dict, keys: list, commit: str, env: dict, auth_hash: str, amend: dict, reg_hash: str, calendar: list,
                 revision: int = 1, supersedes: str | None = None) -> tuple[dict, dict]:
    bindings = {"protocol_core_hash": amend["protocol_core_hash"], "registration_hash": reg_hash, "registration_commit": REG_COMMIT,
                "amendment_id": AMENDMENT_001_ID, "baseline_commit": BASELINE, "implementation_commit": commit,
                "artifact_manifest_sha256": manifest["manifest_sha256"], "authorization_record_sha256": auth_hash,
                "decision_seal_sha256": SEAL_SHA256, "entered_keys_sha256": sha256(canonical(keys)).hexdigest(),
                "calendar_hash": calendar_hash(calendar), "support_contract": SUPPORT_CONTRACT,
                "execution_environment": env, "artifact_tier": "HISTORICAL"}
    receipt = {
        "schema": G1_SCHEMA, "receipt_id_prefix": G1, "class": G1, "status": "AUTHORIZED", "authority": G1_AUTHORITY,
        "authorization": {"authorized": True, "method": WRITTEN_APPROVAL, "owner_identity": "Gary Cheng", "authority": "Project Owner",
                          "authorized_at_utc": None, "authorized_at_status": "NOT_SUPPLIED_BY_OWNER_NOT_INVENTED", "signature": None,
                          "acknowledgement": "Owner decision 1 of the task 'Complete IR011-S4 readiness for independent audit': G1 is granted for "
                                             "structural-only inspection of the registered outcome artifacts",
                          "scope": "STRUCTURAL_INSPECTION_OF_OUTCOME_ARTIFACTS_ONLY", "authorization_record_sha256": auth_hash,
                          "note": "the record hash is an integrity check, not independent authentication of the owner"},
        "bindings": bindings, "grants": sorted(G1_GRANTS),
        "access": {
            "artifact_scope": {"role": "records", "files": len(manifest["inventory"]["values"]), "manifest_sha256": manifest["manifest_sha256"],
                               "artifact": "IR010-001 value ledger, one records file per registered date", "dates": len(calendar)},
            "permitted_fields": ["file identity as sealed", "row and key counts, key-grid equality", "field and vocabulary names",
                                 "type and decimal-syntax class of observedMae, mae, bp and timeToMae (never the value)",
                                 "presence pattern: mae and bp present iff COMPLETE, observedMae present iff COMPLETE or PARTIAL",
                                 "existence of the (day, clock, side) row for each entered decision key", "contract, schema and joint-identity equality"],
            "prohibited_fields": list(G1_PROHIBITED),
            "denied_artifacts": ["evaluation", "delay5", "value_manifest_files", "scoring"],
            "release_restrictions": {"values_emitted_in_any_output": False, "evaluator_or_classifier_may_load": False,
                                     "report_whitelist_enforced_by": "iracs.s4_outcome_structure.assert_structural_only"}},
        "revision": revision, "supersedes_receipt_identity_sha256": supersedes,
        "purpose": "Resolve SD-SCO-2 by real-artifact structure only. No outcome value is computed, compared, classified or reported."}
    receipt["receipt_identity_sha256"] = receipt_identity(receipt)
    expected = {k: bindings[k] for k in ("protocol_core_hash", "registration_hash", "authorization_record_sha256", "artifact_manifest_sha256",
                                         "decision_seal_sha256", "entered_keys_sha256", "calendar_hash")}
    return receipt, expected


def main(commit: str, outdir: str, isolation_evidence: str | None = None, revision: str = "1", supersedes: str | None = None) -> None:
    head = subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    if commit != head:
        raise SystemExit(f"STOP: implementation commit {commit} is not HEAD {head}")
    amend = load_and_validate_amendment_001(REPO)
    reg_hash = (REPO / AMENDMENT_001_RELATIVE_DIR / "registration_record.sha256").read_text().strip()
    census = json.loads(CENSUS_MANIFEST.read_bytes())
    manifest = build_manifest(census)
    keys = [list(k) for k in entered_keys()]
    record = G1_DIR / "owner-authorization-g1.md"
    auth_hash = sha256(canonical({"g1_owner_authorization": sha(record)})).hexdigest()
    env = {"name": "WSL2 Ubuntu-22.04, native ext4 staging, Landlock and seccomp", "os_isolation_tested": True}
    if isolation_evidence:
        ev = json.loads(Path(isolation_evidence).read_bytes())
        if not ev["all_expectations_met"] or ev["implementation_commit"] != commit:
            raise SystemExit("STOP: the isolation evidence does not pass for this commit")
        env.update(isolation_evidence_sha256=sha(isolation_evidence), kernel=ev["environment"]["kernel"],
                   landlock_abi=ev["environment"]["landlock_abi"], filesystem=ev["environment"]["filesystem"])
    else:
        env["os_isolation_tested"] = False
    receipt, expected = make_receipt(manifest, keys, commit, env, auth_hash, amend, reg_hash, census["calendar"], int(revision), supersedes)
    if env["os_isolation_tested"]:
        validate_g1_receipt(receipt, expected)
    out = Path(outdir)
    out.mkdir(parents=True, exist_ok=True)
    for name, obj in (("g1-outcome-manifest.json", manifest), ("g1-entered-keys.json", {"count": len(keys), "keys": keys}),
                      ("g1-structural-receipt.json", receipt), ("g1-trusted-expected-identities.json", expected)):
        (out / name).write_bytes(json.dumps(obj, sort_keys=True, indent=1).encode() + b"\n")
    print(json.dumps({"receipt_identity_sha256": receipt["receipt_identity_sha256"], "manifest_sha256": manifest["manifest_sha256"],
                      "entered_keys": len(keys), "validated": env["os_isolation_tested"]}))


if __name__ == "__main__":
    main(*sys.argv[1:6])
