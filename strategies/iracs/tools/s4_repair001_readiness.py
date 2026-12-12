"""IR011-S4 Repair 001 readiness artifacts (Audit 001 A01, A03, A04, A06). Outcome-free; scientific scoring stays unauthorized.

Steps, run in this order after the implementation commit (the launcher refuses an implementation tree with uncommitted changes):

  manifest   write the scoring artifact manifest whose outcome entries are exactly the sealed value inventory, in calendar order
             (the launcher's fixed path). No value file is opened.
  dry-launch run ``s4_launcher.dry_launch("PRODUCTION", ...)`` on the real roots: trusted expectations, RUN-006 authentication, the
             evaluator's decision phase equal to the sealed decisions, manifest equality, containment and on-disk lengths by ``lstat``,
             guard projection and structural preflight. It stops before the first value read and records 0 value reads.
  receipt    write draft receipt v6 (UNAUTHORIZED): every binding is the launcher's trusted expectation; status, authorization, owner
             record and grant are absent, so the launcher refuses it. The refusal text is written beside it.

Usage: python s4_repair001_readiness.py manifest|dry-launch|receipt
"""
from __future__ import annotations

import json
import sys
from hashlib import sha256
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(REPO / "strategies/iracs/src/python")]
from iracs import s4_launcher as L  # noqa: E402
from iracs.s3_broker import canonical  # noqa: E402
from iracs.s3_receipts import ReceiptError, receipt_identity  # noqa: E402

IR = REPO / "strategies/iracs"
SHARED = Path("C:/Workspaces/sharedData/IRACS")
ROOTS = L.Roots(run006=SHARED / "runs/IR011-S3-C-CENSUS-RUN-006", values=SHARED / "inputs/IR010-001", runs=SHARED / "runs/IR011-S4-SCORING")
FINAL = IR / "research/IR011-S4-readiness/repair-001/final"
RUN_ID = "S4-RUN-001"


def write_new(path: Path, data: bytes) -> str:
    """Create-only: an existing artifact is never overwritten (a new revision gets a new name)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "xb") as handle:
        handle.write(data)
    return sha256(data).hexdigest()


def manifest() -> dict:
    census = json.loads((IR / L.REPO_PATHS["census_manifest"]).read_bytes())
    calendar = tuple(census["calendar"])
    entries = L.value_inventory(census, calendar)
    if sha256(canonical(entries)).hexdigest() != L.PRODUCTION_PINS["value_inventory_sha256"]:
        raise SystemExit("STOP: sealed value inventory differs from its pinned identity")
    body = {
        "schema": "IRACS-IR011-S4-SCORING-ARTIFACT-MANIFEST-2", "status": "INVENTORIED_UNAUTHORIZED_NO_SCORING_ACCESS", "authorization": None,
        "purpose": ("Exact identities S4 scoring would consume (Repair 001). Built from the sealed census value inventory only; no value file "
                    "was opened. Inventory is not authorization."),
        "tier": "EXPLORATORY", "calendar_hash": L.PRODUCTION_PINS["calendar_hash"], "calendar_dates": len(calendar),
        "decision_inputs": {"source": "S3-C RUN-006 sealed outcome-free decisions (reused, never rerun)",
                            "inventory_sha256": L.PRODUCTION_PINS["run006_inventory_sha256"],
                            "decision_seal_sha256": L.PRODUCTION_PINS["census_decision_seal_sha256"],
                            "normalized_record_chain_sha256": L.PRODUCTION_PINS["normalized_record_chain_sha256"],
                            "authenticated_by": "s4_launcher.authenticate_decision_inputs (hash and length before parsing)"},
        "outcome_inputs": {"source": "IR010-001 value ledger records (the files inspected structurally under G1)",
                           "root": "inputs/IR010-001 under the shared IRACS data directory", "contract": L.PRODUCTION_PINS["value_contract"],
                           "inventory_sha256": L.PRODUCTION_PINS["value_inventory_sha256"], "value_access": "NOT_GRANTED",
                           "field_scope_requested": L.FIELD_SCOPE, "files": entries},
        "guard_projection_sha256": L.PRODUCTION_PINS["guard_projection_sha256"],
        "launcher": "iracs.s4_launcher.launch (the only path that reads values; disabled: SCORING_EXECUTION_ENABLED = False)",
        "publication": "private staging, separate-process pinned verifier (profile EXPLORATORY, every check), completion seal only after PASS",
    }
    digest = write_new(IR / L.REPO_PATHS["scoring_manifest"], canonical(body))
    return {"scoring_manifest_sha256": digest, "entries": len(entries)}


def dry_launch() -> dict:
    report = L.dry_launch("PRODUCTION", None, RUN_ID, ROOTS)
    if report["value_files_read"] or L.value_reads():
        raise SystemExit("STOP: a value file was read")
    report["roots"] = {"run006": "runs/IR011-S3-C-CENSUS-RUN-006", "values": "inputs/IR010-001", "runs": "runs/IR011-S4-SCORING (not created)"}
    report["boundary"] = {"value_files_opened": 0, "value_file_metadata": "lstat only (size, type, link and reparse attributes)",
                          "outcomes_classified": False, "bootstrap_run": False, "scoring_started": False, "census_rerun": False}
    digest = write_new(IR / L.REPO_PATHS["preflight"], json.dumps(report, sort_keys=True, indent=1).encode() + b"\n")
    return {"preflight_sha256": digest, "receipt": report["receipt"], "value_files_read": report["value_files_read"]}


def receipt() -> dict:
    trusted = L.derive_trusted("PRODUCTION", ROOTS)
    draft = {"schema": L.RECEIPT_SCHEMA, "class": L.RECEIPT_CLASS["PRODUCTION"], "status": "DRAFT_UNAUTHORIZED", "run_id": RUN_ID,
             "authorization": None, "grants": [], "field_scope": L.FIELD_SCOPE, "bindings": L.public_trusted(trusted),
             "requires": ["an owner scoring authorization record at the launcher's fixed path, whose SHA-256 the receipt binds",
                          "status AUTHORIZED, authorization {authorized, PROJECT_OWNER, EXPLICIT_OWNER_WRITTEN_APPROVAL, record hash}",
                          f"grants {list(L.GRANTS)}",
                          "a separate owner-authorized change that sets SCORING_EXECUTION_ENABLED and enables the S3 scoring-class validator"],
             "purpose": "UNAUTHORIZED draft v6. Scientific scoring is not authorized; no outcome value may be read."}
    draft["receipt_identity_sha256"] = receipt_identity(draft)
    try:
        L.authenticate_receipt("PRODUCTION", draft, trusted, RUN_ID)
        raise SystemExit("STOP: the draft receipt was accepted")
    except ReceiptError as exc:
        reason = str(exc)
    digest = write_new(FINAL / "draft-scoring-receipt-v6-unauthorized.json", json.dumps(draft, sort_keys=True, indent=1).encode() + b"\n")
    write_new(FINAL / "draft-scoring-receipt-v6-launcher-refusal.txt",
              f"s4_launcher.authenticate_receipt(PRODUCTION, draft v6) refused: {reason}\n".encode())
    absent = [k for k, v in draft["bindings"].items() if v == "ABSENT"]
    return {"draft_receipt_sha256": digest, "receipt_identity_sha256": draft["receipt_identity_sha256"], "refusal": reason,
            "absent_bindings": absent}


if __name__ == "__main__":
    print(json.dumps({"manifest": manifest, "dry-launch": dry_launch, "receipt": receipt}[sys.argv[1]](), indent=1))
